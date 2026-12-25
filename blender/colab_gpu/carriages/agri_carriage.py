"""Bespoke Snowpiercer-style Blender 4.3 Colab GPU builder for 07 · Hydroponic Agriculture (agri).

Google Colab GPU only (Cycles OptiX/CUDA). Do not run Cycles locally on CPU.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/carriages/agri_carriage.py -- --bake-res 1024 --samples 96

Spatial & cutaway contract (glTF export_yup=True), identical to build_3d_carriages.py:
  - Length X in [0.0, 18.0] m
  - LOWER_Z = 0.45, UPPER_Z = 4.05, ROOF_Z = 7.65, DECK_H = 3.60
  - Wall_PosZ (Three.js +Z) at Blender Y = -3.55
  - Wall_NegZ (Three.js -Z) at Blender Y = +3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at X = 0 and X = 18
  - Top-level cutaway nodes: Wall_PosZ, Wall_NegZ, Roof_Shell, Chassis, Lower_Floor, Upper_Deck

Design: vaulted reinforced curved glass greenhouse dome over the upper deck, caged by dark
gunmetal arch ribs; armored lower steel skirt with recessed inspection ports; soft emerald
glow from interior grow-light strips and misty foliage silhouettes; heavy 3-axle bogies with
faint orange kinetic heat-actuator dampers.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Optional, Tuple

import bmesh
import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
COLAB_DIR = SCRIPT_DIR.parent
if str(COLAB_DIR) not in sys.path:
    sys.path.insert(0, str(COLAB_DIR))

from gpu_utils import (  # noqa: E402
    MODELS_3D_DIR,
    bake_ao_lightmap_gpu,
    configure_cycles_gpu,
    export_glb,
    make_pbr_mat,
    parse_script_args,
    reset_scene,
    update_manifest,
)

CAR_ID = "agri"
CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60 m
DOOR_HALF_Y = 1.15

# Greenhouse vault: semicircular barrel springing at the upper-deck sill, crown at ROOF_Z.
SPRING_Z = UPPER_Z + 0.05  # 4.10
VAULT_R = ROOF_Z - SPRING_Z  # 3.55
# Arc parameter t in [0, pi]: t=0 -> Y=-R (Wall_PosZ side), t=pi/2 -> crown, t=pi -> Y=+R.
SIDE_SPLIT_T = math.radians(52.0)

DEFAULT_SPEC = {"color": (0.14, 0.20, 0.14), "glow": (0.66, 0.85, 0.54), "index": 6}


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def add_box(
    name: str,
    loc: tuple,
    size: tuple,
    mat: bpy.types.Material,
    parent=None,
    bevel: float = 0.0,
    rot: tuple = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.data.materials.append(mat)
    if parent is not None:
        parent_keep_world(ob, parent)
    return ob


def add_cylinder(
    name: str,
    loc: tuple,
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    parent=None,
    rot: tuple = (0.0, 0.0, 0.0),
    verts: int = 20,
    radius2: Optional[float] = None,
) -> bpy.types.Object:
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(
            vertices=verts, radius1=radius, radius2=radius2, depth=depth, location=loc, rotation=rot
        )
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        parent_keep_world(ob, parent)
    return ob


def add_torus(
    name: str,
    loc: tuple,
    major: float,
    minor: float,
    mat: bpy.types.Material,
    parent=None,
    rot: tuple = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major,
        minor_radius=minor,
        major_segments=16,
        minor_segments=6,
        location=loc,
        rotation=rot,
    )
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        parent_keep_world(ob, parent)
    return ob


def add_ico(name: str, loc: tuple, radius: float, scale: tuple, mat: bpy.types.Material, parent=None) -> bpy.types.Object:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=radius, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    if parent is not None:
        parent_keep_world(ob, parent)
    return ob


def parent_keep_world(ob: bpy.types.Object, parent) -> None:
    """Parent ob while keeping the world-space coordinates it was authored with.

    Plain `ob.parent = parent` leaves matrix_parent_inverse at identity, so a parent
    placed away from the origin (e.g. the Chassis box at X=9) offsets every child by
    the parent's location. Setting the inverse cancels that offset.
    """
    if parent is None:
        return
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()


def add_empty(name: str) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    return empty


def _finish_mesh(name: str, bm: "bmesh.types.BMesh", mat, parent) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if parent is not None:
        parent_keep_world(ob, parent)
    return ob


def arc_point(t: float, radius: float, spring_z: float = SPRING_Z) -> Tuple[float, float]:
    """(y, z) on the vault arc. t=0 is the Y=-R springing, t=pi the Y=+R springing."""
    return (-radius * math.cos(t), spring_z + radius * math.sin(t))


def add_arc_shell(
    name: str,
    x0: float,
    x1: float,
    t0: float,
    t1: float,
    radius: float,
    thickness: float,
    mat,
    parent=None,
    segments: int = 16,
    spring_z: float = SPRING_Z,
) -> bpy.types.Object:
    """Extruded arc strip along X with radial thickness (glass panes / curved plates)."""
    bm = bmesh.new()
    ts = [t0 + (t1 - t0) * i / segments for i in range(segments + 1)]
    rings = []  # rings[xi][layer][ti]
    for x in (x0, x1):
        layers = []
        for r in (radius - thickness * 0.5, radius + thickness * 0.5):
            layer = []
            for t in ts:
                y, z = arc_point(t, r, spring_z)
                layer.append(bm.verts.new((x, y, z)))
            layers.append(layer)
        rings.append(layers)
    n = len(ts)
    for i in range(n - 1):
        inner0, outer0 = rings[0][0], rings[0][1]
        inner1, outer1 = rings[1][0], rings[1][1]
        bm.faces.new((outer0[i], outer0[i + 1], outer1[i + 1], outer1[i]))
        bm.faces.new((inner0[i + 1], inner0[i], inner1[i], inner1[i + 1]))
    # end caps along X (and radial end caps at t0 and t1)
    for xi, flip in ((0, False), (1, True)):
        inner, outer = rings[xi][0], rings[xi][1]
        for i in range(n - 1):
            quad = (inner[i], outer[i], outer[i + 1], inner[i + 1])
            bm.faces.new(quad[::-1] if flip else quad)
    bm.faces.new((rings[0][0][0], rings[0][1][0], rings[1][1][0], rings[1][0][0]))
    bm.faces.new((rings[0][1][-1], rings[0][0][-1], rings[1][0][-1], rings[1][1][-1]))
    return _finish_mesh(name, bm, mat, parent)


def add_arc_rib(
    name: str,
    xc: float,
    t0: float,
    t1: float,
    radius: float,
    width_x: float,
    depth_r: float,
    mat,
    parent=None,
    segments: int = 16,
    spring_z: float = SPRING_Z,
) -> bpy.types.Object:
    """Rectangular-section structural rib following the vault arc, centered on radius."""
    return _arc_bar(name, xc, t0, t1, radius, width_x, depth_r, mat, parent, segments, spring_z)


def _arc_bar(name, xc, t0, t1, radius, width_x, depth_r, mat, parent, segments, spring_z):
    bm = bmesh.new()
    ts = [t0 + (t1 - t0) * i / segments for i in range(segments + 1)]
    sections = []
    for t in ts:
        corners = []
        for dx in (-width_x * 0.5, width_x * 0.5):
            for dr in (-depth_r * 0.5, depth_r * 0.5):
                y, z = arc_point(t, radius + dr, spring_z)
                corners.append(bm.verts.new((xc + dx, y, z)))
        # order: (-dx,-dr), (-dx,+dr), (+dx,+dr), (+dx,-dr)
        sections.append((corners[0], corners[1], corners[3], corners[2]))
    for i in range(len(ts) - 1):
        a, b = sections[i], sections[i + 1]
        for k in range(4):
            k2 = (k + 1) % 4
            bm.faces.new((a[k], a[k2], b[k2], b[k]))
    bm.faces.new(sections[0][::-1])
    bm.faces.new(sections[-1])
    return _finish_mesh(name, bm, mat, parent)


def add_long_bar(
    name: str,
    x0: float,
    x1: float,
    t: float,
    radius: float,
    width_t: float,
    depth_r: float,
    mat,
    parent=None,
    spring_z: float = SPRING_Z,
) -> bpy.types.Object:
    """Longitudinal purlin running along X, sitting on the arc at angle t."""
    y, z = arc_point(t, radius, spring_z)
    # Tangent angle of the arc in the YZ plane; rotate the bar about X so its width follows the tangent.
    tangent = math.atan2(math.cos(t), math.sin(t))
    return add_box(
        name,
        ((x0 + x1) * 0.5, y, z),
        (x1 - x0, width_t, depth_r),
        mat,
        parent,
        rot=(tangent, 0.0, 0.0),
    )


# ---------------------------------------------------------------------------
# Carriage parts
# ---------------------------------------------------------------------------

def build_chassis(trim_mat, hull_mat, bake: List[bpy.types.Object]) -> bpy.types.Object:
    chassis = add_box("Chassis", (CAR_LEN * 0.5, 0.0, 0.16), (CAR_LEN - 0.08, HALF_W * 1.98, 0.44), trim_mat, bevel=0.02)
    bake.append(chassis)
    for sgn_y in (-1.0, 1.0):
        bake.append(
            add_box(
                f"Chassis_IceSkirt_{'N' if sgn_y < 0 else 'P'}",
                (CAR_LEN * 0.5, sgn_y * (HALF_W - 0.02), 0.02),
                (CAR_LEN - 10.4, 0.22, 0.62),
                hull_mat,
                chassis,
                rot=(sgn_y * 0.18, 0.0, 0.0),
            )
        )
    # Center sill and cross bearers under the floor
    bake.append(add_box("Chassis_CenterSill", (CAR_LEN * 0.5, 0.0, -0.12), (CAR_LEN - 0.4, 0.42, 0.22), trim_mat, chassis))
    for bx in (1.2, 5.6, 9.0, 12.4, 16.8):
        bake.append(add_box(f"Chassis_Bearer_{bx}", (bx, 0.0, -0.08), (0.28, HALF_W * 1.9, 0.18), trim_mat, chassis))
    # Couplers below the gangway, clear of the portal opening
    for cx, tag in ((-0.32, "Rear"), (CAR_LEN + 0.32, "Front")):
        bake.append(add_box(f"Chassis_Coupler_{tag}", (cx, 0.0, 0.02), (0.64, 0.46, 0.30), trim_mat, chassis, bevel=0.02))
    return chassis


def build_bogie(name: str, cx: float, mats: dict) -> bpy.types.Object:
    """Heavy articulated 3-axle bogie with coil springs and glowing kinetic heat-actuator dampers."""
    bogie = add_empty(name)
    trim, steel, wheel, heat = mats["trim"], mats["steel"], mats["wheel"], mats["heat"]
    frame_half = 1.55  # half-length of bogie along X
    side_y = 1.98  # armored side frames outboard of the +/-1.62 m gauge

    add_box(f"{name}_Bolster", (cx, 0.0, -0.02), (0.70, side_y * 2 + 0.3, 0.26), trim, bogie, bevel=0.02)
    add_cylinder(f"{name}_Pivot", (cx, 0.0, 0.16), 0.42, 0.16, steel, bogie, verts=20)
    for sgn_y in (-1.0, 1.0):
        sy = sgn_y * side_y
        add_box(f"{name}_SideFrame_{sgn_y}", (cx, sy, -0.14), (frame_half * 2 + 0.3, 0.22, 0.62), trim, bogie, bevel=0.02)
        # Axle boxes
        for ai, ax in enumerate((cx - 1.25, cx, cx + 1.25)):
            add_box(f"{name}_AxleBox_{sgn_y}_{ai}", (ax, sy + sgn_y * 0.16, -0.22), (0.46, 0.22, 0.40), steel, bogie, bevel=0.015)
            # Coil springs: stacked rings above each axle box
            for si in range(4):
                add_torus(
                    f"{name}_Spring_{sgn_y}_{ai}_{si}",
                    (ax, sy, 0.02 + si * 0.075),
                    0.15,
                    0.035,
                    steel,
                    bogie,
                )
        # Kinetic heat-actuator dampers: inclined glowing cylinders between side frame and chassis
        for di, (dx, tilt) in enumerate(((-0.62, 0.42), (0.62, -0.42))):
            add_cylinder(
                f"{name}_HeatActuator_{sgn_y}_{di}",
                (cx + dx, sgn_y * (side_y - 0.34), -0.02),
                0.085,
                0.62,
                heat,
                bogie,
                rot=(sgn_y * 0.30, tilt, 0.0),
                verts=12,
            )
            add_cylinder(
                f"{name}_HeatActuatorMount_{sgn_y}_{di}",
                (cx + dx * 1.25, sgn_y * (side_y - 0.30), -0.30),
                0.11,
                0.12,
                steel,
                bogie,
                rot=(sgn_y * 0.30, tilt, 0.0),
                verts=12,
            )
        # Under-glow strip so the faint orange reads in the kicked-up snow
        add_box(f"{name}_HeatGlow_{sgn_y}", (cx, sgn_y * (side_y - 0.55), -0.40), (2.6, 0.06, 0.05), heat, bogie)

    # Three axles with wheels
    for ai, ax in enumerate((cx - 1.25, cx, cx + 1.25)):
        add_cylinder(f"{name}_Axle_{ai}", (ax, 0.0, -0.22), 0.11, 3.55, steel, bogie, rot=(math.pi / 2, 0, 0), verts=12)
        for sgn_y in (-1.0, 1.0):
            wy = sgn_y * 1.62  # wide-gauge rails at Y = +/-1.62
            add_cylinder(
                f"{name}_Wheel_{ai}_{sgn_y}",
                (ax, wy, -0.22),
                0.56,
                0.16,
                wheel,
                bogie,
                rot=(math.pi / 2, 0, 0),
                verts=24,
            )
            add_cylinder(
                f"{name}_WheelHub_{ai}_{sgn_y}",
                (ax, wy + sgn_y * 0.10, -0.22),
                0.20,
                0.08,
                steel,
                bogie,
                rot=(math.pi / 2, 0, 0),
                verts=12,
            )
    # Brake rigging
    for sgn_y in (-1.0, 1.0):
        add_box(f"{name}_BrakeBeam_{sgn_y}", (cx, sgn_y * 1.40, -0.02), (2.9, 0.08, 0.10), steel, bogie)
    return bogie


def build_lower_side_wall(name: str, y_pos: float, sgn_y: float, mats: dict, bake: List) -> bpy.types.Object:
    """Armored lower steel skirt hull (below the greenhouse sill) with recessed inspection ports."""
    parent = add_empty(name)
    hull, trim, steel, dark, brass = mats["hull"], mats["trim"], mats["steel"], mats["dark"], mats["brass"]
    cx = CAR_LEN * 0.5
    out = sgn_y  # outward direction along Y

    skirt_bottom = 0.30
    sill_z = SPRING_Z
    skirt_h = sill_z - skirt_bottom
    skirt_cz = (sill_z + skirt_bottom) * 0.5
    plate = add_box(f"{name}_skirt", (cx, y_pos, skirt_cz), (CAR_LEN, 0.24, skirt_h), hull, parent, bevel=0.025)
    bake.append(plate)

    # Heavy sill beam where the glass vault springs, plus a lower rub rail
    sill = add_box(f"{name}_sill", (cx, y_pos + out * 0.06, sill_z - 0.10), (CAR_LEN + 0.04, 0.34, 0.26), trim, parent, bevel=0.02)
    rail = add_box(f"{name}_rubrail", (cx, y_pos + out * 0.05, skirt_bottom + 0.16), (CAR_LEN + 0.02, 0.32, 0.22), trim, parent, bevel=0.02)
    band = add_box(f"{name}_band", (cx, y_pos + out * 0.13, LOWER_Z + 1.72), (CAR_LEN + 0.02, 0.05, 0.08), brass, parent)
    bake.extend([sill, rail, band])

    # Vertical armor ribs
    rib_xs = [0.0 + 0.17] + [1.5 + i * 2.5 for i in range(7)] + [CAR_LEN - 0.17]
    for i, rx in enumerate(rib_xs):
        rib = add_box(f"{name}_rib_{i}", (rx, y_pos + out * 0.05, skirt_cz), (0.26, 0.34, skirt_h - 0.05), trim, parent, bevel=0.02)
        bake.append(rib)

    # Recessed inspection ports: dark inset panel framed by a proud steel rim, two rows
    port_xs = [2.75 + i * 2.5 for i in range(6)]
    rows = ((LOWER_Z + 0.78, 0.62), (UPPER_Z - 0.62, 0.78))
    for pi, px in enumerate(port_xs):
        for ri, (pz, ph) in enumerate(rows):
            pw = 1.55 if ri == 0 else 1.35
            inset = add_box(
                f"{name}_port_{pi}_{ri}",
                (px, y_pos + out * 0.07, pz),
                (pw, 0.10, ph),
                dark,
                parent,
            )
            bake.append(inset)
            # frame: top, bottom, left, right lips
            fy = y_pos + out * 0.15
            lips = (
                ((px, fy, pz + ph * 0.5 + 0.04), (pw + 0.16, 0.08, 0.08)),
                ((px, fy, pz - ph * 0.5 - 0.04), (pw + 0.16, 0.08, 0.08)),
                ((px - pw * 0.5 - 0.04, fy, pz), (0.08, 0.08, ph)),
                ((px + pw * 0.5 + 0.04, fy, pz), (0.08, 0.08, ph)),
            )
            for li, (lloc, lsize) in enumerate(lips):
                bake.append(add_box(f"{name}_portframe_{pi}_{ri}_{li}", lloc, lsize, steel, parent))
            # hinge nubs
            bake.append(add_box(f"{name}_porthinge_{pi}_{ri}", (px - pw * 0.5 + 0.12, fy + out * 0.02, pz), (0.10, 0.06, 0.16), brass, parent))

    # Rivet rows along sill and rub rail
    for ri, rz in enumerate((sill_z - 0.10, skirt_bottom + 0.16)):
        for k in range(18):
            rx = 0.5 + k * (CAR_LEN - 1.0) / 17.0
            add_cylinder(
                f"{name}_rivet_{ri}_{k}",
                (rx, y_pos + out * 0.24, rz),
                0.035,
                0.04,
                steel,
                parent,
                rot=(math.pi / 2, 0, 0),
                verts=8,
            )
    return parent


def _vault_zone_parent(t_mid: float, roof, wall_pos, wall_neg):
    if t_mid < SIDE_SPLIT_T:
        return wall_pos
    if t_mid > math.pi - SIDE_SPLIT_T:
        return wall_neg
    return roof


def build_greenhouse(roof, wall_pos, wall_neg, mats: dict, bake: List) -> None:
    """Vaulted glass dome split across the cutaway nodes, caged by gunmetal arch ribs."""
    glass, rib, steel, snow = mats["glass"], mats["rib"], mats["steel"], mats["snow"]
    x0, x1 = 0.10, CAR_LEN - 0.10

    zones = (
        ("SideN", 0.0, SIDE_SPLIT_T, wall_pos),
        ("Crown", SIDE_SPLIT_T, math.pi - SIDE_SPLIT_T, roof),
        ("SideP", math.pi - SIDE_SPLIT_T, math.pi, wall_neg),
    )
    for zname, t0, t1, parent in zones:
        add_arc_shell(
            f"Greenhouse_Glass_{zname}",
            x0,
            x1,
            t0,
            t1,
            VAULT_R,
            0.05,
            glass,
            parent,
            segments=10,
        )

    # Structural arch ribs spaced cleanly along the 18 m length
    rib_count = 9
    rib_xs = [0.22 + i * (CAR_LEN - 0.44) / (rib_count - 1) for i in range(rib_count)]
    for i, rx in enumerate(rib_xs):
        for zname, t0, t1, parent in zones:
            piece = add_arc_rib(
                f"Greenhouse_ArchRib_{i}_{zname}",
                rx,
                t0,
                t1,
                VAULT_R + 0.07,
                0.16,
                0.14,
                rib,
                parent,
                segments=8,
            )
            bake.append(piece)

    # Longitudinal purlins / glazing bars
    purlin_ts = [math.radians(d) for d in (14, 32, 52, 72, 90, 108, 128, 148, 166)]
    for pi, t in enumerate(purlin_ts):
        parent = _vault_zone_parent(t, roof, wall_pos, wall_neg)
        bar = add_long_bar(
            f"Greenhouse_Purlin_{pi}",
            0.06,
            CAR_LEN - 0.06,
            t,
            VAULT_R + 0.06,
            0.09,
            0.10,
            steel,
            parent,
        )
        bake.append(bar)

    # Reinforced crown spine along the ridge, with a light snow cap
    spine = add_long_bar("Roof_CrownSpine", 0.0, CAR_LEN, math.pi / 2, VAULT_R + 0.16, 0.46, 0.16, rib, roof)
    cap = add_long_bar("Roof_CrownSnow", 0.4, CAR_LEN - 0.4, math.pi / 2, VAULT_R + 0.27, 0.34, 0.07, snow, roof)
    bake.extend([spine, cap])

    # End arch frames of the dome (sit on the end bulkheads)
    for ex, tag in ((0.12, "Rear"), (CAR_LEN - 0.12, "Front")):
        for zname, t0, t1, parent in zones:
            frame = add_arc_rib(
                f"Greenhouse_EndArch_{tag}_{zname}",
                ex,
                t0,
                t1,
                VAULT_R + 0.05,
                0.24,
                0.22,
                rib,
                parent,
                segments=8,
            )
            bake.append(frame)


def build_roof_fittings(roof, mats: dict, bake: List) -> None:
    trim, steel = mats["trim"], mats["steel"]
    # Small armored service hatches and mist vents on the crown shoulders
    for i, hx in enumerate((4.5, 9.0, 13.5)):
        for sgn in (-1.0, 1.0):
            t = math.pi / 2 - sgn * math.radians(24.0)
            y, z = arc_point(t, VAULT_R + 0.14)
            hatch = add_box(
                f"Roof_Vent_{i}_{sgn}",
                (hx, y, z),
                (0.9, 0.55, 0.12),
                trim,
                roof,
                rot=(math.atan2(math.cos(t), math.sin(t)), 0.0, 0.0),
                bevel=0.02,
            )
            bake.append(hatch)
            vy, vz = arc_point(t, VAULT_R + 0.26)
            bake.append(add_cylinder(f"Roof_VentCap_{i}_{sgn}", (hx, vy, vz), 0.12, 0.14, steel, roof, verts=10))


def add_vault_bulkhead(name: str, x_end: float, mat, thickness: float = 0.22) -> bpy.types.Object:
    """Upper-deck end bulkhead whose top follows the greenhouse vault arc.

    Fills the end above the upper deck (Z = UPPER_Z) up to the vault arc, leaving the
    open 2.30 m centered gangway portal (Y in [-1.15, +1.15]) below the door header
    height (UPPER_Z + 2.75). The outer radius sits just inside the glass inner face.
    """
    radius = VAULT_R - 0.04  # glass inner face is at VAULT_R - 0.025
    z_bottom = UPPER_Z
    door_top = UPPER_Z + 2.75
    segments = 40

    # Outline in (Y, Z), counter-clockwise, starting at the bottom of the -Y side.
    outline: List[Tuple[float, float]] = [(-radius, z_bottom), (-DOOR_HALF_Y, z_bottom), (-DOOR_HALF_Y, door_top)]
    # Up the -Y jamb, across the door header underside, and down the +Y jamb.
    outline.append((DOOR_HALF_Y, door_top))
    outline.append((DOOR_HALF_Y, z_bottom))
    outline.append((radius, z_bottom))
    outline.append((radius, SPRING_Z))
    # Arc from +Y springing (t = pi) over the crown to -Y springing (t = 0).
    for i in range(1, segments):
        t = math.pi * (1.0 - i / segments)
        outline.append(arc_point(t, radius))
    outline.append((-radius, SPRING_Z))

    bm = bmesh.new()
    x_a = x_end - thickness * 0.5
    x_b = x_end + thickness * 0.5
    ring_a = [bm.verts.new((x_a, y, z)) for y, z in outline]
    ring_b = [bm.verts.new((x_b, y, z)) for y, z in outline]
    fa = bm.faces.new(ring_a)
    fb = bm.faces.new(ring_b)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ring_a[i], ring_a[j], ring_b[j], ring_b[i]))
    # Concave outline (door notch): triangulate the end caps cleanly.
    bmesh.ops.triangulate(bm, faces=[fa, fb])
    return _finish_mesh(name, bm, mat, None)


def build_bulkheads(mats: dict, bake: List) -> None:
    """End bulkheads with open 2.30 m gangway portals on both decks at X=0 and X=18."""
    inner, trim, brass, hull = mats["inner"], mats["trim"], mats["brass"], mats["hull"]
    side_w = HALF_W - DOOR_HALF_Y
    for x_end in (0.0, CAR_LEN):
        for fz in (LOWER_Z, UPPER_Z):
            if fz == UPPER_Z:
                # Upper deck: clip the end bulkhead to the semicircular greenhouse vault
                # so the square corners never poke outside the curved glass dome.
                bake.append(add_vault_bulkhead(f"BulkVault_{x_end}", x_end, inner))
                add_box(f"TrimL_{x_end}_{fz}", (x_end, -DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)
                add_box(f"TrimR_{x_end}_{fz}", (x_end, DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)
                continue
            h = DECK_H - 0.05
            bake.append(add_box(f"BulkL_{x_end}_{fz}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner))
            bake.append(add_box(f"BulkR_{x_end}_{fz}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner))
            header_h = h - 2.75
            bake.append(
                add_box(
                    f"BulkH_{x_end}_{fz}",
                    (x_end, 0.0, fz + 2.75 + header_h * 0.5),
                    (0.24, DOOR_HALF_Y * 2 + 0.14, header_h),
                    trim,
                )
            )
            add_box(f"TrimL_{x_end}_{fz}", (x_end, -DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)
            add_box(f"TrimR_{x_end}_{fz}", (x_end, DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)
        # Armored outer end plate band on the lower skirt, outside the portal
        for sgn in (-1.0, 1.0):
            bake.append(
                add_box(
                    f"EndPlate_{x_end}_{sgn}",
                    (x_end, sgn * (DOOR_HALF_Y + side_w * 0.5), LOWER_Z + 1.6),
                    (0.10, side_w - 0.1, 0.18),
                    hull,
                )
            )


def build_interior(roof, mats: dict, bake: List) -> None:
    """Hydroponic racks, misty foliage silhouettes and emerald grow-light strips on the upper deck,
    nutrient tanks and pipework on the lower deck. Center aisle |Y| < 1.15 stays clear."""
    tray, leaf, leaf_dark, grow, tank, pipe, steel = (
        mats["tray"],
        mats["leaf"],
        mats["leaf_dark"],
        mats["grow"],
        mats["tank"],
        mats["pipe"],
        mats["steel"],
    )
    # Upper deck: two tiers of hydroponic racks along each side
    for sgn in (-1.0, 1.0):
        for tier, (ry, rz) in enumerate(((2.75, UPPER_Z + 0.55), (2.95, UPPER_Z + 1.55))):
            rack = add_box(f"Agri_Rack_{sgn}_{tier}", (CAR_LEN * 0.5, sgn * ry, rz), (CAR_LEN - 1.6, 0.95, 0.14), tray, bevel=0.01)
            bake.append(rack)
            for k in range(11):
                px = 1.4 + k * (CAR_LEN - 2.8) / 10.0
                h = 0.55 + 0.18 * ((k * 7 + tier * 3) % 4) / 3.0
                foliage = add_ico(
                    f"Agri_Foliage_{sgn}_{tier}_{k}",
                    (px, sgn * ry, rz + 0.07 + h * 0.45),
                    0.34,
                    (1.25, 0.95, h / 0.55),
                    leaf if (k + tier) % 2 == 0 else leaf_dark,
                )
                bake.append(foliage)
            # rack uprights
            for ux in (1.0, 6.3, 11.7, 17.0):
                bake.append(add_box(f"Agri_RackPost_{sgn}_{tier}_{ux}", (ux, sgn * (ry + 0.42), rz - 0.45), (0.08, 0.08, 0.9), steel))
        # Hanging vines from the vault springing
        for k in range(7):
            vx = 1.8 + k * 2.4
            vy, vz = arc_point(math.radians(18.0) if sgn < 0 else math.pi - math.radians(18.0), VAULT_R - 0.25)
            bake.append(add_cylinder(f"Agri_Vine_{sgn}_{k}", (vx, vy, vz - 0.55), 0.07, 1.1, leaf_dark, verts=6, radius2=0.16))

    # Grow-light strips hung under the crown, emissive emerald
    for li, lx in enumerate((2.6, 5.8, 9.0, 12.2, 15.4)):
        for sgn in (-1.0, 1.0):
            strip = add_box(f"Agri_GrowLight_{li}_{sgn}", (lx, sgn * 1.35, ROOF_Z - 0.62), (2.2, 0.22, 0.07), grow)
            add_box(f"Agri_GrowLightHood_{li}_{sgn}", (lx, sgn * 1.35, ROOF_Z - 0.55), (2.3, 0.30, 0.06), steel, strip)
            add_cylinder(f"Agri_GrowLightDrop_{li}_{sgn}", (lx, sgn * 1.35, ROOF_Z - 0.30), 0.02, 0.46, steel, strip, verts=6)
    # Lower-deck ceiling lamps (underside of upper deck), soft green
    for lx in (3.5, 9.0, 14.2):
        add_box(f"Agri_LowerLamp_{lx}", (lx, 0.0, UPPER_Z - 0.20), (2.0, 0.30, 0.08), grow)

    # Lower deck: nutrient tanks and distribution pipes along the sides
    for sgn in (-1.0, 1.0):
        for ti, tx in enumerate((3.2, 9.0, 14.8)):
            tk = add_cylinder(
                f"Agri_NutrientTank_{sgn}_{ti}",
                (tx, sgn * 2.55, LOWER_Z + 0.95),
                0.62,
                1.9,
                tank,
                verts=18,
            )
            bake.append(tk)
            bake.append(add_torus(f"Agri_TankBand_{sgn}_{ti}", (tx, sgn * 2.55, LOWER_Z + 1.45), 0.63, 0.04, steel))
        bake.append(
            add_cylinder(
                f"Agri_Pipe_{sgn}",
                (CAR_LEN * 0.5, sgn * 3.15, LOWER_Z + 2.35),
                0.09,
                CAR_LEN - 0.8,
                pipe,
                rot=(0.0, math.pi / 2, 0.0),
                verts=10,
            )
        )
        for ti, tx in enumerate((3.2, 9.0, 14.8)):
            bake.append(add_cylinder(f"Agri_DropPipe_{sgn}_{ti}", (tx, sgn * 3.05, LOWER_Z + 2.05), 0.05, 0.6, pipe, verts=8))


def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = dict(spec or {})
    base_color = tuple(spec.get("color", DEFAULT_SPEC["color"]))
    glow = tuple(spec.get("glow", DEFAULT_SPEC["glow"]))

    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    # Armored gunmetal, slightly tinted by the agri hull color
    hull_rgb = tuple(0.55 * c + 0.45 * g for c, g in zip((0.20, 0.22, 0.24), base_color[:3]))
    mats = {
        "hull": make_pbr_mat("agri_hull", hull_rgb, metallic=0.72, roughness=0.50),
        "inner": make_pbr_mat("agri_inner", (0.26, 0.25, 0.22), metallic=0.14, roughness=0.78),
        "trim": make_pbr_mat("agri_trim", (0.10, 0.12, 0.14), metallic=0.80, roughness=0.40),
        "rib": make_pbr_mat("agri_rib", (0.13, 0.15, 0.17), metallic=0.84, roughness=0.36),
        "steel": make_pbr_mat("agri_steel", (0.36, 0.39, 0.42), metallic=0.88, roughness=0.34),
        "dark": make_pbr_mat("agri_recess", (0.05, 0.06, 0.07), metallic=0.55, roughness=0.62),
        "brass": make_pbr_mat("agri_brass", (0.72, 0.58, 0.30), metallic=0.88, roughness=0.30),
        "snow": make_pbr_mat("agri_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92),
        "wheel": make_pbr_mat("agri_wheel", (0.08, 0.08, 0.09), metallic=0.70, roughness=0.48),
        "glass": make_pbr_mat(
            "agri_greenhouse_glazing",
            (0.42, 0.86, 0.56),
            metallic=0.05,
            roughness=0.12,
            emit=(0.36, 0.92, 0.50),
            emit_strength=1.35,
            alpha=0.38,
        ),
        "grow": make_pbr_mat("agri_growlight", (0.55, 1.0, 0.62), emit=(0.45, 1.0, 0.55), emit_strength=4.0),
        "leaf": make_pbr_mat("agri_foliage", (0.10, 0.30, 0.12), metallic=0.0, roughness=0.80, emit=(0.18, 0.55, 0.22), emit_strength=0.35),
        "leaf_dark": make_pbr_mat("agri_foliage_dark", (0.05, 0.18, 0.08), metallic=0.0, roughness=0.85),
        "tray": make_pbr_mat("agri_tray", (0.30, 0.32, 0.30), metallic=0.45, roughness=0.55),
        "tank": make_pbr_mat("agri_tank", (0.34, 0.40, 0.36), metallic=0.60, roughness=0.42),
        "pipe": make_pbr_mat("agri_pipe", (0.42, 0.46, 0.40), metallic=0.75, roughness=0.36),
        "heat": make_pbr_mat("agri_heat_actuator", (1.0, 0.45, 0.10), emit=(1.0, 0.42, 0.08), emit_strength=2.2),
        "glow": make_pbr_mat("agri_glow", glow, emit=glow, emit_strength=3.0),
    }

    bake: List[bpy.types.Object] = []

    chassis = build_chassis(mats["trim"], mats["hull"], bake)
    bake.append(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), mats["inner"]))
    bake.append(add_box("Upper_Deck", (CAR_LEN * 0.5, 0.0, UPPER_Z - 0.08), (CAR_LEN, HALF_W * 1.92, 0.16), mats["inner"]))

    wall_pos = build_lower_side_wall("Wall_PosZ", -HALF_W, -1.0, mats, bake)
    wall_neg = build_lower_side_wall("Wall_NegZ", HALF_W, 1.0, mats, bake)
    roof = add_empty("Roof_Shell")

    build_greenhouse(roof, wall_pos, wall_neg, mats, bake)
    build_roof_fittings(roof, mats, bake)
    build_bulkheads(mats, bake)
    build_interior(roof, mats, bake)

    build_bogie("Bogie_Front", CAR_LEN - 3.6, mats)
    build_bogie("Bogie_Rear", 3.6, mats)

    # Soft emerald interior fill so the greenhouse reads lit from within
    for li, lx in enumerate((4.5, 9.0, 13.5)):
        ld = bpy.data.lights.new(f"AgriFill_{li}", "POINT")
        ld.energy = 420.0
        ld.color = (0.45, 1.0, 0.55)
        ld.shadow_soft_size = 1.2
        lo = bpy.data.objects.new(f"AgriFill_{li}", ld)
        lo.location = (lx, 0.0, UPPER_Z + 2.2)
        bpy.context.scene.collection.objects.link(lo)
    ld = bpy.data.lights.new("WarmKey", "AREA")
    ld.energy = 1200.0
    ld.size = 7.0
    lo = bpy.data.objects.new("WarmKey", ld)
    lo.location = (9.0, 0.0, 3.1)
    bpy.context.scene.collection.objects.link(lo)

    if bake_res > 0:
        bake_ao_lightmap_gpu(bake, "agri_ao", res=bake_res, samples=bake_samples)

    out_path = MODELS_3D_DIR / "carriages" / f"{CAR_ID}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    gen_tag = f"colab-cycles-{str(gpu_info['device_type']).lower()}"
    update_manifest("carriages", CAR_ID, generated_by=gen_tag, schema_version=2)
    print(f"[Agri] Exported {out_path} (chassis={chassis.name})", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 07 Hydroponic Agriculture carriage (Colab GPU)")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    print("[Carriage v2] Building Snowpiercer agri greenhouse...", flush=True)
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
