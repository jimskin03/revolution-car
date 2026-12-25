"""Headless Blender 4.3 Cycles GPU builder for 10 · Armored Nuclear Locomotive (loco).

Bespoke Snowpiercer-inspired redesign of The Last Meridian's lead engine:
  - Sloped, faceted dark-gunmetal ice-breaker wedge prow
  - Massive serrated V-shaped snow-ram plow at the front keel (tip X ~= 24.5)
  - Twin warm-white halogen headlight housings embedded in the prow
  - Panoramic frost-rimmed upper cockpit windshield in the sloped crown
  - Flush ram-air cryo-radiator intake louvers on the angled flanks
  - Amber-orange nuclear reactor heat vents behind vertical armored grates (lower sides)
  - Heavy dorsal spine, roof antenna / sensor mast, frosted snow accumulation
  - Triple-axle armored bogies (Bogie_Front, Bogie_Rear) with hydraulic pistons and
    glowing orange kinetic heat-actuator dampers

Spatial & cutaway contract (glTF export_yup=True, Blender (X, Y, Z) -> Three.js (X, Z, -Y)):
  - CAR_LEN = 18.0, main walkable interior X in [0.0, 18.0]; prow + plow reach X ~= 24.5
  - HALF_W = 3.55, LOWER_Z = 0.45, UPPER_Z = 4.05, ROOF_Z = 7.65, DECK_H = 3.60
  - Wall_PosZ (Three.js +Z) at Blender Y = -3.55; Wall_NegZ (Three.js -Z) at Blender Y = +3.55
  - Roof_Shell, Chassis, Lower_Floor, Upper_Deck keep their top-level names
  - X = 0.0: open 2.30m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks -> exec

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/carriages/loco_carriage.py -- --samples 96 --bake-res 1024

Writes models/3d/carriages/loco.glb and registers "loco" with carriageVersion 2.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
PARENT_DIR = SCRIPT_DIR.parent
if str(PARENT_DIR) not in sys.path:
    sys.path.insert(0, str(PARENT_DIR))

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

CAR_ID = "loco"
CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60m
DOOR_HALF_Y = 1.15

# Locomotive prow layout
BODY_FRONT = 16.6  # side armor ends here; the wedge prow overlaps from here forward
NOSE_START = 16.2  # rear of the wedge prow shell
PROW_TIP_X = 24.5  # snow-ram plow tip
UPPER_DECK_END = 16.4  # upper deck stops short of the cockpit slope (matches runtime 17.2 max)

DEFAULT_SPEC: Dict[str, object] = {
    "color": (0.19, 0.17, 0.14),
    "glow": (1.00, 0.72, 0.30),
    "index": 9,
}

Vec3 = Tuple[float, float, float]


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def _finish(ob: bpy.types.Object, name: str, mat, parent, bevel: float = 0.0) -> bpy.types.Object:
    ob.name = name
    if bevel > 0.0 and ob.type == "MESH":
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
        bpy.context.view_layer.objects.active = ob
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception as exc:  # pragma: no cover - depends on Blender context
            print(f"[Loco] Bevel skipped on {name}: {exc}", flush=True)
    if mat is not None:
        ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_box(
    name: str,
    loc: Vec3,
    size: Vec3,
    mat,
    parent=None,
    bevel: float = 0.0,
    rot: Vec3 = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _finish(ob, name, mat, parent, bevel)


def add_cylinder(
    name: str,
    loc: Vec3,
    radius: float,
    depth: float,
    mat,
    parent=None,
    rot: Vec3 = (0.0, 0.0, 0.0),
    verts: int = 16,
    radius2: Optional[float] = None,
) -> bpy.types.Object:
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(
            vertices=verts, radius1=radius, radius2=radius2, depth=depth, location=loc, rotation=rot
        )
    return _finish(bpy.context.active_object, name, mat, parent)


def add_empty(name: str, loc: Vec3 = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.location = loc
    bpy.context.scene.collection.objects.link(empty)
    return empty


def add_mesh(name: str, verts: Sequence[Vec3], faces: Sequence[Sequence[int]], mat, parent=None) -> bpy.types.Object:
    """Create a mesh from explicit vertices/faces with outward-consistent normals."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.validate(verbose=False)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def _rot_matrix(rot: Vec3) -> Matrix:
    return Euler(rot, "XYZ").to_matrix().to_4x4()


def local_point(center: Vec3, rot: Vec3, offset: Vec3) -> Vec3:
    p = Vector(center) + _rot_matrix(rot).to_3x3() @ Vector(offset)
    return (p.x, p.y, p.z)


# ---------------------------------------------------------------------------
# Lofted faceted hull: stations are (x, half_width, z_bottom, z_top[, crown_inset])
# Cross-section is an octagon-like faceted ring so the armor reads as plated facets.
# ---------------------------------------------------------------------------

def _ring(x: float, hw: float, zb: float, zt: float, inset: float, chamfer: float) -> List[Vec3]:
    h = max(0.05, zt - zb)
    c = min(chamfer, hw * 0.45, h * 0.45)
    top_hw = max(0.05, hw - inset)
    return [
        (x, -hw + c, zb),
        (x, hw - c, zb),
        (x, hw, zb + c),
        (x, hw, zt - c),
        (x, top_hw, zt),
        (x, -top_hw, zt),
        (x, -hw, zt - c),
        (x, -hw, zb + c),
    ]


def loft_stations(
    name: str,
    stations: Sequence[Tuple[float, float, float, float, float]],
    mat,
    parent=None,
    chamfer: float = 0.35,
    cap_start: bool = True,
    cap_end: bool = True,
) -> bpy.types.Object:
    verts: List[Vec3] = []
    rings: List[List[int]] = []
    for st in stations:
        x, hw, zb, zt, inset = st
        ring = _ring(x, hw, zb, zt, inset, chamfer)
        idx = []
        for v in ring:
            idx.append(len(verts))
            verts.append(v)
        rings.append(idx)
    faces: List[Tuple[int, ...]] = []
    n = 8
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append((a[i], a[j], b[j], b[i]))
    if cap_start:
        faces.append(tuple(reversed(rings[0])))
    if cap_end:
        faces.append(tuple(rings[-1]))
    return add_mesh(name, verts, faces, mat, parent)


def interp_station(stations: Sequence[Tuple[float, float, float, float, float]], x: float):
    """Linear interpolation of (half_width, z_bottom, z_top, inset) at x."""
    if x <= stations[0][0]:
        return stations[0][1:]
    if x >= stations[-1][0]:
        return stations[-1][1:]
    for a, b in zip(stations, stations[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / max(1e-6, b[0] - a[0])
            return tuple(a[k] + (b[k] - a[k]) * t for k in range(1, 5))
    return stations[-1][1:]


# ---------------------------------------------------------------------------
# Side walls (separable cutaway nodes)
# ---------------------------------------------------------------------------

def build_side_wall(name: str, sgn_y: float, mats: Dict[str, bpy.types.Material], bake: List[bpy.types.Object]) -> bpy.types.Object:
    """Armored locomotive flank. sgn_y = -1 -> Wall_PosZ at Y=-3.55; +1 -> Wall_NegZ at Y=+3.55."""
    parent = add_empty(name)
    y_pos = sgn_y * HALF_W
    wall_len = BODY_FRONT
    cx = wall_len * 0.5
    hull = mats["hull"]
    plate = mats["plate"]
    trim = mats["trim"]
    stripe = mats["stripe"]
    brass = mats["brass"]
    glass = mats["glass"]
    reactor = mats["reactor"]
    snow = mats["snow"]

    def yb(offset: float) -> float:
        return y_pos + sgn_y * offset

    # Main armored hull bands
    bake.append(add_box(f"{name}_skirt", (cx, y_pos, LOWER_Z + 0.62), (wall_len, 0.26, 1.24), hull, parent, bevel=0.025))
    bake.append(add_box(f"{name}_mid", (cx, y_pos, UPPER_Z - 0.16), (wall_len, 0.28, 1.36), plate, parent, bevel=0.025))
    bake.append(add_box(f"{name}_top", (cx, y_pos, ROOF_Z - 0.92), (wall_len, 0.26, 0.66), hull, parent, bevel=0.02))

    # Belt stripe + brass pinline between decks
    bake.append(add_box(f"{name}_stripe", (cx, yb(0.15), UPPER_Z + 0.12), (wall_len + 0.04, 0.10, 0.32), stripe, parent))
    bake.append(add_box(f"{name}_pin", (cx, yb(0.16), UPPER_Z - 0.10), (wall_len + 0.04, 0.12, 0.06), brass, parent))

    # Inward-canted Snowpiercer tumblehome eave
    eave_tilt = sgn_y * math.atan2(0.42, 0.72)
    bake.append(
        add_box(
            f"{name}_eave",
            (cx, y_pos - sgn_y * 0.21, ROOF_Z - 0.36),
            (wall_len + 0.02, 0.26, 0.84),
            trim,
            parent,
            bevel=0.02,
            rot=(eave_tilt, 0.0, 0.0),
        )
    )

    # Heavy vertical armor ribs with bolt heads
    rib_xs = [0.0, 2.75, 5.5, 8.25, 11.0, 13.75, BODY_FRONT]
    for i, rx in enumerate(rib_xs):
        rib_h = ROOF_Z - LOWER_Z - 0.68
        bake.append(add_box(f"{name}_rib_{i}", (rx, yb(0.05), LOWER_Z + rib_h * 0.5), (0.40, 0.40, rib_h), trim, parent, bevel=0.02))
        bake.append(
            add_box(
                f"{name}_ribeave_{i}",
                (rx, y_pos - sgn_y * 0.18, ROOF_Z - 0.36),
                (0.40, 0.40, 0.88),
                trim,
                parent,
                bevel=0.02,
                rot=(eave_tilt, 0.0, 0.0),
            )
        )
        for bz in (LOWER_Z + 0.35, UPPER_Z + 0.55, ROOF_Z - 1.05):
            bake.append(add_cylinder(f"{name}_bolt_{i}_{bz:.2f}", (rx, yb(0.27), bz), 0.055, 0.05, stripe, parent, rot=(math.pi / 2, 0, 0), verts=8))

    # Overlapping faceted armor plates between ribs (slight outward tilt gives a plated, chiseled look)
    for i, (x0, x1) in enumerate(zip(rib_xs, rib_xs[1:])):
        mx = (x0 + x1) * 0.5
        pw = (x1 - x0) - 0.55
        bake.append(add_box(f"{name}_plate_lo_{i}", (mx, yb(0.15), LOWER_Z + 0.62), (pw, 0.06, 1.05), plate, parent, rot=(sgn_y * 0.04, 0, 0)))
        bake.append(add_box(f"{name}_plate_up_{i}", (mx, yb(0.15), ROOF_Z - 0.92), (pw, 0.06, 0.50), plate, parent, rot=(-sgn_y * 0.05, 0, 0)))

    # Narrow armored slit windows (warm interior glow) on both decks, between ribs
    slit_centers = [4.125, 6.875, 9.625, 12.375]
    for idx, sx in enumerate(slit_centers):
        for deck, wz in (("lo", LOWER_Z + 2.25), ("up", UPPER_Z + 1.95)):
            add_box(f"{name}_win_{deck}_{idx}", (sx, yb(0.15), wz), (1.55, 0.06, 0.46), glass, parent)
            bake.append(add_box(f"{name}_winframe_{deck}_{idx}", (sx, yb(0.13), wz + 0.31), (1.75, 0.08, 0.10), trim, parent))
            bake.append(add_box(f"{name}_winsill_{deck}_{idx}", (sx, yb(0.16), wz - 0.30), (1.75, 0.12, 0.10), stripe, parent))

    # Nuclear reactor heat vents: amber glow recessed behind heavy vertical armored grates (lower sides)
    for vi, vx in enumerate((6.875, 12.375)):
        add_box(f"{name}_reactor_glow_{vi}", (vx, yb(0.10), LOWER_Z + 0.62), (2.05, 0.05, 0.92), reactor, parent)
        bake.append(add_box(f"{name}_ventframe_top_{vi}", (vx, yb(0.20), LOWER_Z + 1.14), (2.30, 0.14, 0.12), trim, parent))
        bake.append(add_box(f"{name}_ventframe_bot_{vi}", (vx, yb(0.20), LOWER_Z + 0.10), (2.30, 0.14, 0.12), trim, parent))
        for gi in range(7):
            gx = vx - 0.90 + gi * 0.30
            bake.append(add_box(f"{name}_ventgrate_{vi}_{gi}", (gx, yb(0.21), LOWER_Z + 0.62), (0.09, 0.12, 0.98), stripe, parent, bevel=0.01))

    # Frosted snow ledge along the belt line
    add_box(f"{name}_snowledge", (cx, yb(0.20), UPPER_Z + 0.31), (wall_len * 0.92, 0.16, 0.07), snow, parent, bevel=0.02)
    return parent


# ---------------------------------------------------------------------------
# Bogies
# ---------------------------------------------------------------------------

def build_bogie(name: str, bx: float, mats: Dict[str, bpy.types.Material], bake: List[bpy.types.Object]) -> bpy.types.Object:
    """Heavy triple-axle armored bogie with massive wheels, hydraulic pistons and glowing heat actuators."""
    parent = add_empty(name, (bx, 0.0, 0.0))
    trim = mats["trim"]
    plate = mats["plate"]
    stripe = mats["stripe"]
    brass = mats["brass"]
    wheel = mats["wheel"]
    actuator = mats["actuator"]
    snow = mats["snow"]

    # Children of the bogie empty at (bx, 0, 0) are placed in local coordinates.
    bolster = add_box(f"{name}_bolster", (0.0, 0.0, -0.02), (4.6, 4.3, 0.42), trim, parent, bevel=0.03)
    bake.append(bolster)
    center_pin = add_cylinder(f"{name}_centerpin", (0.0, 0.0, 0.26), 0.42, 0.22, stripe, parent, verts=16)
    bake.append(center_pin)

    for sgn in (-1.0, 1.0):
        side = "L" if sgn < 0 else "R"
        frame = add_box(f"{name}_frame_{side}", (0.0, sgn * 2.12, -0.16), (4.95, 0.30, 0.78), plate, parent, bevel=0.03)
        bake.append(frame)
        # Armored side skirt plate over the wheels
        skirt = add_box(f"{name}_armor_{side}", (0.0, sgn * 2.30, -0.30), (4.70, 0.08, 0.95), trim, parent, bevel=0.02, rot=(sgn * 0.06, 0, 0))
        bake.append(skirt)
        # Equalizer beam
        eq = add_box(f"{name}_equalizer_{side}", (0.0, sgn * 2.34, -0.52), (3.9, 0.10, 0.16), stripe, parent)
        bake.append(eq)
        for bi, bxx in enumerate((-1.9, -0.65, 0.65, 1.9)):
            bolt = add_cylinder(f"{name}_fbolt_{side}_{bi}", (bxx, sgn * 2.36, -0.02), 0.06, 0.05, brass, parent, rot=(math.pi / 2, 0, 0), verts=8)
            bake.append(bolt)

        # Hydraulic suspension pistons (vertical) between bogie frame and chassis
        for pi, px in enumerate((-1.55, 1.55)):
            body = add_cylinder(f"{name}_hydbody_{side}_{pi}", (px, sgn * 2.05, 0.10), 0.15, 0.46, stripe, parent, verts=12)
            rod = add_cylinder(f"{name}_hydrod_{side}_{pi}", (px, sgn * 2.05, 0.36), 0.08, 0.22, brass, parent, verts=10)
            bake.extend([body, rod])

        # Glowing orange kinetic heat-actuator dampers (angled), converting rolling energy into heat
        for di, dx in enumerate((-0.62, 0.62)):
            tilt = 0.55 if dx > 0 else -0.55
            damp = add_cylinder(
                f"{name}_actuator_{side}_{di}",
                (dx, sgn * 2.40, 0.02),
                0.13,
                0.95,
                actuator,
                parent,
                rot=(0.0, tilt, 0.0),
                verts=12,
            )
            coil_a = add_cylinder(f"{name}_actuatorcap_{side}_{di}_a", (dx - math.sin(tilt) * 0.50, sgn * 2.40, 0.02 + math.cos(tilt) * 0.50), 0.17, 0.10, trim, parent, rot=(0.0, tilt, 0.0), verts=12)
            coil_b = add_cylinder(f"{name}_actuatorcap_{side}_{di}_b", (dx + math.sin(tilt) * 0.50, sgn * 2.40, 0.02 - math.cos(tilt) * 0.50), 0.17, 0.10, trim, parent, rot=(0.0, tilt, 0.0), verts=12)
            bake.extend([coil_a, coil_b])
            # actuator itself intentionally excluded from AO bake so its emission stays clean

        # Snow packed on the bogie armor top edge
        add_box(f"{name}_snow_{side}", (0.0, sgn * 2.30, 0.20), (4.2, 0.12, 0.05), snow, parent)

    # Triple axle: massive wheels (radius 0.62) on rails at Y = +/-1.62
    wheel_r = 0.62
    wheel_z = -0.16
    for ai, ax in enumerate((-1.35, 0.0, 1.35)):
        axle = add_cylinder(f"{name}_axle_{ai}", (ax, 0.0, wheel_z), 0.13, 4.25, trim, parent, rot=(math.pi / 2, 0, 0), verts=10)
        bake.append(axle)
        for sgn in (-1.0, 1.0):
            side = "L" if sgn < 0 else "R"
            w = add_cylinder(f"{name}_wheel_{ai}_{side}", (ax, sgn * 1.62, wheel_z), wheel_r, 0.24, wheel, parent, rot=(math.pi / 2, 0, 0), verts=24)
            flange = add_cylinder(f"{name}_flange_{ai}_{side}", (ax, sgn * 1.48, wheel_z), wheel_r + 0.07, 0.05, trim, parent, rot=(math.pi / 2, 0, 0), verts=24)
            hub = add_cylinder(f"{name}_hub_{ai}_{side}", (ax, sgn * 1.76, wheel_z), 0.22, 0.10, brass, parent, rot=(math.pi / 2, 0, 0), verts=12)
            bake.extend([w, flange, hub])
        # Axle box journals outside the frames
        for sgn in (-1.0, 1.0):
            side = "L" if sgn < 0 else "R"
            jb = add_box(f"{name}_journal_{ai}_{side}", (ax, sgn * 2.12, wheel_z + 0.05), (0.46, 0.34, 0.42), stripe, parent, bevel=0.02)
            bake.append(jb)
    return parent


# ---------------------------------------------------------------------------
# Prow, plow, cockpit
# ---------------------------------------------------------------------------

# Lower wedge prow stations: (x, half_width, z_bottom, z_top, crown_inset)
LOWER_PROW: List[Tuple[float, float, float, float, float]] = [
    (NOSE_START, 3.55, -0.05, 4.70, 0.10),
    (18.00, 3.52, -0.08, 4.45, 0.18),
    (19.60, 3.38, -0.10, 3.85, 0.30),
    (21.00, 3.05, -0.08, 3.05, 0.42),
    (22.10, 2.55, 0.00, 2.25, 0.50),
    (22.90, 1.95, 0.10, 1.55, 0.45),
]

# Upper sloped crown stations (the ice-breaker wedge roof sweeping down to the prow)
UPPER_CROWN: List[Tuple[float, float, float, float, float]] = [
    (15.40, 3.50, 4.55, 8.05, 0.55),
    (16.80, 3.48, 4.40, 7.85, 0.70),
    (18.20, 3.40, 4.20, 7.05, 0.95),
    (19.60, 3.22, 3.70, 5.95, 1.15),
    (20.90, 2.90, 2.95, 4.70, 1.25),
    (21.90, 2.45, 2.15, 3.45, 1.10),
    (22.60, 1.95, 1.50, 2.35, 0.80),
]


def crown_top_at(x: float, y: float) -> Tuple[float, float]:
    """Return (surface z, local slope dz/dx) on the upper crown top at (x, y)."""
    hw, zb, zt, inset = interp_station(UPPER_CROWN, x)
    top_hw = max(0.05, hw - inset)
    # crown top is flat between -top_hw..top_hw, chamfered toward the sides
    z = zt
    if abs(y) > top_hw:
        z = zt - (abs(y) - top_hw) * 0.6
    # slope
    dx = 0.05
    _, _, zt2, _ = interp_station(UPPER_CROWN, min(UPPER_CROWN[-1][0], x + dx))
    _, _, zt1, _ = interp_station(UPPER_CROWN, max(UPPER_CROWN[0][0], x - dx))
    slope = (zt2 - zt1) / (2 * dx)
    return z, slope


def build_prow(mats: Dict[str, bpy.types.Material], bake: List[bpy.types.Object]) -> bpy.types.Object:
    prow = add_empty("Loco_Prow")
    hull = mats["hull"]
    plate = mats["plate"]
    trim = mats["trim"]
    stripe = mats["stripe"]
    brass = mats["brass"]
    snow = mats["snow"]
    glass = mats["glass"]
    frost = mats["frost"]
    head = mats["headlight"]
    reactor = mats["reactor"]

    lower = loft_stations("Loco_SnowpiercerProw", LOWER_PROW, hull, prow, chamfer=0.38)
    bake.append(lower)
    crown = loft_stations("Loco_WedgeCrown", UPPER_CROWN, plate, prow, chamfer=0.42)
    bake.append(crown)

    # Faceted armor plates laid over the crown slope (overlapping chevron plates)
    for i, (x0, x1) in enumerate(((15.7, 16.9), (18.9, 19.9), (20.1, 21.0), (21.2, 22.0))):
        mx = (x0 + x1) * 0.5
        hw, zb, zt, inset = interp_station(UPPER_CROWN, mx)
        top_hw = max(0.2, hw - inset)
        z, slope = crown_top_at(mx, 0.0)
        pitch = math.atan(slope)  # negative: nose dips toward +X
        seg_len = (x1 - x0) / max(0.2, math.cos(pitch))
        bake.append(
            add_box(
                f"Loco_CrownPlate_{i}",
                (mx, 0.0, z + 0.05),
                (seg_len, top_hw * 1.9, 0.08),
                hull if i % 2 == 0 else trim,
                prow,
                bevel=0.015,
                rot=(0.0, -pitch, 0.0),
            )
        )

    # ---- Panoramic frost-rimmed upper cockpit windshield set into the sloped crown ----
    wx0, wx1 = 17.05, 18.75
    wmx = (wx0 + wx1) * 0.5
    z, slope = crown_top_at(wmx, 0.0)
    pitch = math.atan(slope)
    glass_len = (wx1 - wx0) / max(0.2, math.cos(pitch))
    hw, zb, zt, inset = interp_station(UPPER_CROWN, wmx)
    top_hw = max(0.2, hw - inset)
    glass_w = top_hw * 1.85
    n_up = Vector((math.sin(-pitch) * -1.0, 0.0, math.cos(pitch)))  # outward normal of sloped top
    # normal of plane tilted by pitch about Y: rotate (0,0,1) by rot_y = -pitch
    n_up = _rot_matrix((0.0, -pitch, 0.0)).to_3x3() @ Vector((0.0, 0.0, 1.0))
    base = Vector((wmx, 0.0, z))
    gpos = base + n_up * 0.07
    add_box("Loco_Cockpit_glass", (gpos.x, gpos.y, gpos.z), (glass_len, glass_w, 0.06), glass, prow, rot=(0.0, -pitch, 0.0))
    # Mullions
    for mi, my in enumerate((-glass_w / 6.0, glass_w / 6.0)):
        mp = base + n_up * 0.11 + Vector((0.0, my, 0.0))
        bake.append(add_box(f"Loco_Cockpit_mullion_{mi}", (mp.x, mp.y, mp.z), (glass_len + 0.05, 0.12, 0.10), trim, prow, rot=(0.0, -pitch, 0.0)))
    # Armored windshield frame
    for fi, (fx_off, fy_off, fs) in enumerate(
        (
            (-glass_len * 0.5 - 0.10, 0.0, (0.22, glass_w + 0.44, 0.16)),
            (glass_len * 0.5 + 0.10, 0.0, (0.22, glass_w + 0.44, 0.16)),
            (0.0, -glass_w * 0.5 - 0.11, (glass_len + 0.44, 0.22, 0.16)),
            (0.0, glass_w * 0.5 + 0.11, (glass_len + 0.44, 0.22, 0.16)),
        )
    ):
        fp = base + n_up * 0.10 + _rot_matrix((0.0, -pitch, 0.0)).to_3x3() @ Vector((fx_off, fy_off, 0.0))
        bake.append(add_box(f"Loco_Cockpit_frame_{fi}", (fp.x, fp.y, fp.z), fs, trim, prow, bevel=0.015, rot=(0.0, -pitch, 0.0)))
    # Frost rims: pale frosted ice crust creeping in from the frame edges
    for ri, (fx_off, fy_off, fs) in enumerate(
        (
            (-glass_len * 0.5 + 0.10, 0.0, (0.20, glass_w - 0.05, 0.03)),
            (glass_len * 0.5 - 0.10, 0.0, (0.20, glass_w - 0.05, 0.03)),
            (0.0, -glass_w * 0.5 + 0.10, (glass_len - 0.05, 0.20, 0.03)),
            (0.0, glass_w * 0.5 - 0.10, (glass_len - 0.05, 0.20, 0.03)),
        )
    ):
        rp = base + n_up * 0.115 + _rot_matrix((0.0, -pitch, 0.0)).to_3x3() @ Vector((fx_off, fy_off, 0.0))
        add_box(f"Loco_Cockpit_frost_{ri}", (rp.x, rp.y, rp.z), fs, frost, prow, rot=(0.0, -pitch, 0.0))
    # Armored brow visor overhanging the windshield
    bz, bslope = crown_top_at(wx0 - 0.25, 0.0)
    bpitch = math.atan(bslope)
    bake.append(add_box("Loco_Cockpit_brow", (wx0 - 0.25, 0.0, bz + 0.20), (0.75, glass_w + 0.9, 0.18), trim, prow, bevel=0.02, rot=(0.0, -bpitch - 0.12, 0.0)))
    add_box("Loco_Cockpit_brow_snow", (wx0 - 0.30, 0.0, bz + 0.33), (0.70, glass_w + 0.7, 0.07), snow, prow, bevel=0.02, rot=(0.0, -bpitch - 0.12, 0.0))

    # ---- Angled cheek armor + flush ram-air cryo-radiator louvers on the flanks ----
    for sgn in (-1.0, 1.0):
        side = "L" if sgn < 0 else "R"
        # Cheek plate following the prow taper
        cheek = add_box(
            f"Loco_Cheek_{side}",
            (19.15, sgn * 3.30, 2.35),
            (5.4, 0.22, 3.0),
            plate,
            prow,
            bevel=0.03,
            rot=(sgn * 0.10, -0.20, -sgn * 0.16),
        )
        bake.append(cheek)
        # Flush ram-air cryo-radiator intake: recessed dark slot with horizontal louvers
        slot_rot = (sgn * 0.10, -0.20, -sgn * 0.16)
        slot_c = (19.25, sgn * 3.40, 3.05)
        add_box(f"Loco_RamAir_slot_{side}", local_point(slot_c, slot_rot, (0.0, sgn * 0.06, 0.0)), (3.6, 0.06, 1.25), trim, prow, rot=slot_rot)
        for li in range(6):
            lz = -0.50 + li * 0.20
            lp = local_point(slot_c, slot_rot, (0.0, sgn * 0.10, lz))
            bake.append(add_box(f"Loco_RamAir_louver_{side}_{li}", lp, (3.5, 0.07, 0.08), stripe, prow, rot=(slot_rot[0] + sgn * 0.35, slot_rot[1], slot_rot[2])))
        for ei, ex in enumerate((-1.9, 1.9)):
            ep = local_point(slot_c, slot_rot, (ex, sgn * 0.10, 0.0))
            bake.append(add_box(f"Loco_RamAir_frame_{side}_{ei}", ep, (0.14, 0.10, 1.40), trim, prow, rot=slot_rot))
        # Brass chevron trim sweeping along the cheek
        ch_p = local_point((19.1, sgn * 3.36, 1.25), (sgn * 0.10, -0.20, -sgn * 0.16), (0.0, sgn * 0.10, 0.0))
        bake.append(add_box(f"Loco_Cheek_chevron_{side}", ch_p, (5.0, 0.08, 0.18), brass, prow, rot=(sgn * 0.10, -0.30, -sgn * 0.16)))

        # Lower prow reactor de-icer heat grilles (amber) behind vertical grates
        gp = (21.05, sgn * 2.62, 1.35)
        grot = (0.0, -0.25, -sgn * 0.42)
        add_box(f"Loco_ProwGlow_{side}", gp, (1.5, 0.06, 0.62), reactor, prow, rot=grot)
        for gi in range(5):
            gx = -0.56 + gi * 0.28
            gpp = local_point(gp, grot, (gx, sgn * 0.06, 0.0))
            bake.append(add_box(f"Loco_ProwGrate_{side}_{gi}", gpp, (0.08, 0.08, 0.70), stripe, prow, rot=grot))

        # Hydraulic stabilizer cylinders along the prow flank
        bake.append(
            add_cylinder(
                f"Loco_Stabilizer_{side}",
                (20.3, sgn * 2.55, 1.05),
                0.14,
                3.0,
                stripe,
                prow,
                rot=(0.0, math.pi * 0.5 - 0.30, 0.0),
                verts=10,
            )
        )

    # ---- Twin blinding warm-white halogen headlight housings embedded in the prow ----
    # Mounted on the front face of the wedge (crown lip ends at X ~= 22.6), inboard of the
    # V-plow blades, so the twin lenses face +X and are not buried inside the crown shell.
    lamp_rot = (0.0, math.pi / 2 - 0.18, 0.0)  # cylinder axis aimed forward (+X), slightly up
    lamp_axis = _rot_matrix(lamp_rot).to_3x3() @ Vector((0.0, 0.0, 1.0))
    for sgn in (-1.0, 1.0):
        side = "L" if sgn < 0 else "R"
        base = Vector((22.62, sgn * 0.82, 1.92))
        housing = add_cylinder(
            f"Loco_Headlight_housing_{side}", tuple(base), 0.46, 0.62, trim, prow, rot=lamp_rot, verts=20
        )
        bake.append(housing)
        rim_c = base + lamp_axis * 0.30
        rim = add_cylinder(f"Loco_Headlight_rim_{side}", tuple(rim_c), 0.50, 0.10, stripe, prow, rot=lamp_rot, verts=20)
        bake.append(rim)
        lens_c = base + lamp_axis * 0.37
        add_cylinder(f"Loco_Headlight_lens_{side}", tuple(lens_c), 0.40, 0.06, head, prow, rot=lamp_rot, verts=20)
        # Armored hood over each lamp
        hood_c = base + Vector((-0.05, 0.0, 0.56))
        hood = add_box(
            f"Loco_Headlight_hood_{side}", tuple(hood_c), (0.80, 1.00, 0.12), plate, prow, bevel=0.015, rot=(0.0, -0.45, 0.0)
        )
        bake.append(hood)

    # ---- Massive serrated V-shaped snow-ram plow at the front keel ----
    plow = add_empty("Loco_SnowRamPlow")
    plow.parent = prow
    blade_mat = trim
    for sgn in (-1.0, 1.0):
        side = "L" if sgn < 0 else "R"
        # Blade runs from the center tip (24.5, 0) back-outward to (~21.0, +/-3.45)
        tip = Vector((PROW_TIP_X - 0.05, 0.0))
        rear = Vector((21.0, sgn * 3.45))
        d = rear - tip
        length = d.length
        yaw = math.atan2(d.y, d.x)  # direction from tip to rear
        mid = (tip + rear) * 0.5
        rot = (sgn * 0.10, -0.18, yaw)
        blade = add_box(f"Loco_Plow_{side}", (mid.x, mid.y, 0.62), (length, 0.30, 2.30), blade_mat, plow, bevel=0.03, rot=rot)
        bake.append(blade)
        # Serrated horizontal ice-cleaver ribs
        for ri in range(4):
            rz = -0.35 + ri * 0.52
            rp = local_point((mid.x, mid.y, 0.62), rot, (0.0, sgn * 0.17, rz))
            bake.append(add_box(f"Loco_Plow_rib_{side}_{ri}", rp, (length + 0.05, 0.10, 0.13), stripe, plow, rot=rot))
        # Serrated teeth along the bottom leading edge
        teeth = 7
        for ti in range(teeth):
            t = (ti + 0.5) / teeth
            p = tip + d * t
            # outward normal of blade (pointing forward)
            fwd = Vector((-math.sin(yaw), math.cos(yaw))) * (1.0 if sgn > 0 else -1.0)
            # ensure forward component positive in +X
            if fwd.x < 0:
                fwd = -fwd
            tp = Vector((p.x, p.y)) + fwd * 0.22
            tooth = add_box(
                f"Loco_Plow_tooth_{side}_{ti}",
                (tp.x, tp.y, -0.42),
                (0.34, 0.26, 0.42),
                stripe,
                plow,
                rot=(0.0, 0.0, yaw),
                bevel=0.02,
            )
            bake.append(tooth)
        # Snow packed on the plow top edge
        sp = local_point((mid.x, mid.y, 0.62), rot, (-0.1, -sgn * 0.05, 1.18))
        add_box(f"Loco_Plow_snow_{side}", sp, (length * 0.85, 0.34, 0.10), snow, plow, rot=rot, bevel=0.02)

    # Central ramming keel spine
    keel = add_box("Loco_PlowKeel", (23.25, 0.0, 0.70), (2.9, 0.50, 2.70), stripe, plow, bevel=0.03, rot=(0.0, -0.42, 0.0))
    bake.append(keel)
    ram_tip = add_cylinder("Loco_PlowRamTip", (24.15, 0.0, -0.05), 0.34, 0.9, trim, plow, rot=(0.0, math.pi / 2 - 0.42, 0.0), verts=8, radius2=0.12)
    bake.append(ram_tip)
    # Plow support arms back to the prow
    for sgn in (-1.0, 1.0):
        side = "L" if sgn < 0 else "R"
        bake.append(add_box(f"Loco_PlowArm_{side}", (21.6, sgn * 1.35, 0.55), (2.2, 0.26, 0.34), trim, plow, rot=(0.0, 0.0, -sgn * 0.25)))
    return prow


# ---------------------------------------------------------------------------
# Roof
# ---------------------------------------------------------------------------

def build_roof(mats: Dict[str, bpy.types.Material], bake: List[bpy.types.Object]) -> bpy.types.Object:
    roof = add_empty("Roof_Shell")
    trim = mats["trim"]
    stripe = mats["stripe"]
    plate = mats["plate"]
    snow = mats["snow"]
    brass = mats["brass"]
    hull = mats["hull"]

    roof_len = BODY_FRONT + 0.1
    cx = roof_len * 0.5
    crown_w = (HALF_W - 0.36) * 2.0
    bake.append(add_box("Roof_Slab", (cx, 0.0, ROOF_Z + 0.12), (roof_len, crown_w, 0.28), trim, roof, bevel=0.04))
    # Heavy dorsal spine
    bake.append(add_box("Roof_Spine", (cx, 0.0, ROOF_Z + 0.50), (roof_len + 0.08, 2.45, 0.66), stripe, roof, bevel=0.03))
    bake.append(add_box("Roof_SpineCap", (cx, 0.0, ROOF_Z + 0.86), (roof_len + 0.12, 2.80, 0.18), trim, roof, bevel=0.02))
    # Armored spine ribs
    for i, rx in enumerate((1.2, 4.0, 6.8, 9.6, 12.4, 15.2)):
        bake.append(add_box(f"Roof_SpineRib_{i}", (rx, 0.0, ROOF_Z + 0.52), (0.26, 2.62, 0.74), plate, roof, bevel=0.015))
    # Frosted snow accumulation on both roof shoulders
    for sgn in (-1.0, 1.0):
        add_box(f"Roof_Snow_{sgn}", (cx * 0.96, sgn * (HALF_W - 1.38), ROOF_Z + 0.31), (roof_len * 0.90, 1.45, 0.15), snow, roof, bevel=0.03)
        add_box(f"Roof_SnowDrift_{sgn}", (cx * 0.7, sgn * (HALF_W - 0.95), ROOF_Z + 0.30), (roof_len * 0.35, 0.55, 0.10), snow, roof, bevel=0.03)

    # Reactor heat exhaust stacks on the spine (amber glow inside dark cowls)
    for si, sx in enumerate((4.0, 7.2)):
        bake.append(add_cylinder(f"Roof_Stack_{si}", (sx, 0.0, ROOF_Z + 1.25), 0.48, 0.70, trim, roof, verts=16))
        bake.append(add_cylinder(f"Roof_StackLip_{si}", (sx, 0.0, ROOF_Z + 1.62), 0.56, 0.10, stripe, roof, verts=16))
        add_cylinder(f"Roof_StackGlow_{si}", (sx, 0.0, ROOF_Z + 1.60), 0.40, 0.04, mats["reactor"], roof, verts=16)

    # Roof antenna / sensor mast
    mx = 11.2
    bake.append(add_cylinder("Roof_MastBase", (mx, 0.0, ROOF_Z + 1.05), 0.26, 0.22, trim, roof, verts=12))
    bake.append(add_cylinder("Roof_Mast", (mx, 0.0, ROOF_Z + 2.35), 0.07, 2.5, stripe, roof, verts=8))
    bake.append(add_box("Roof_MastCross_0", (mx, 0.0, ROOF_Z + 3.05), (0.06, 1.30, 0.06), stripe, roof))
    bake.append(add_box("Roof_MastCross_1", (mx, 0.0, ROOF_Z + 2.55), (0.06, 0.90, 0.06), stripe, roof))
    bake.append(add_cylinder("Roof_MastTip", (mx, 0.0, ROOF_Z + 3.68), 0.05, 0.22, brass, roof, verts=8, radius2=0.01))
    # Sensor dish on a gimbal
    dx = 13.9
    bake.append(add_cylinder("Roof_DishMount", (dx, 0.0, ROOF_Z + 1.15), 0.18, 0.42, trim, roof, verts=10))
    dish = add_cylinder("Roof_SensorDish", (dx + 0.05, 0.0, ROOF_Z + 1.55), 0.62, 0.10, plate, roof, rot=(0.0, math.pi / 2 - 0.55, 0.0), verts=20, radius2=0.50)
    bake.append(dish)
    bake.append(add_cylinder("Roof_DishFeed", (dx + 0.42, 0.0, ROOF_Z + 1.78), 0.04, 0.55, stripe, roof, rot=(0.0, math.pi / 2 - 0.55, 0.0), verts=6))
    # Whip antennas
    for wi, wy in enumerate((-0.9, 0.9)):
        bake.append(add_cylinder(f"Roof_Whip_{wi}", (2.0, wy, ROOF_Z + 1.75), 0.025, 1.6, stripe, roof, rot=(wy * 0.12, 0.18, 0.0), verts=6))
    return roof


# ---------------------------------------------------------------------------
# Main builder
# ---------------------------------------------------------------------------

def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = dict(DEFAULT_SPEC, **(spec or {}))
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    base_color = tuple(spec.get("color", DEFAULT_SPEC["color"]))  # type: ignore[arg-type]
    glow_color = tuple(spec.get("glow", DEFAULT_SPEC["glow"]))  # type: ignore[arg-type]
    gunmetal = (0.16, 0.18, 0.21)
    hull_color = tuple(0.55 * g + 0.45 * b for g, b in zip(gunmetal, base_color[:3]))

    mats: Dict[str, bpy.types.Material] = {
        "hull": make_pbr_mat("loco_hull", hull_color, metallic=0.78, roughness=0.46),
        "plate": make_pbr_mat("loco_hull_plate", tuple(c * 0.82 for c in hull_color), metallic=0.82, roughness=0.42),
        "inner": make_pbr_mat("loco_inner", (0.28, 0.23, 0.19), metallic=0.14, roughness=0.78),
        "trim": make_pbr_mat("loco_trim", (0.09, 0.11, 0.13), metallic=0.80, roughness=0.40),
        "stripe": make_pbr_mat("loco_stripe", (0.36, 0.40, 0.45), metallic=0.88, roughness=0.32),
        "brass": make_pbr_mat("loco_brass", (0.78, 0.60, 0.28), metallic=0.88, roughness=0.30),
        "snow": make_pbr_mat("loco_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92),
        "frost": make_pbr_mat("loco_frost", (0.80, 0.88, 0.94), metallic=0.0, roughness=0.70, alpha=0.72),
        "glass": make_pbr_mat("loco_glass", (0.68, 0.84, 0.94), metallic=0.28, roughness=0.12, alpha=0.30),
        "glow": make_pbr_mat("loco_glow", glow_color, emit=glow_color, emit_strength=3.0),
        "wheel": make_pbr_mat("loco_wheel", (0.12, 0.12, 0.13), metallic=0.90, roughness=0.36),
        "actuator": make_pbr_mat("loco_actuator_glow", (1.0, 0.45, 0.10), emit=(1.0, 0.42, 0.08), emit_strength=2.6),
        "reactor": make_pbr_mat("loco_reactor_glow", (1.0, 0.55, 0.16), emit=(1.0, 0.48, 0.10), emit_strength=3.4),
        "headlight": make_pbr_mat("loco_headlight", (1.0, 0.95, 0.82), emit=(1.0, 0.93, 0.78), emit_strength=12.0),
    }
    hull = mats["hull"]
    inner = mats["inner"]
    trim = mats["trim"]
    brass = mats["brass"]
    stripe = mats["stripe"]

    bake_targets: List[bpy.types.Object] = []

    # Armored chassis extending under the prow
    chassis_len = 22.6
    bake_targets.append(add_box("Chassis", (chassis_len * 0.5 - 0.2, 0.0, 0.18), (chassis_len, HALF_W * 1.98, 0.48), trim, bevel=0.02))
    for sgn_y in (-1.0, 1.0):
        bake_targets.append(
            add_box(f"IceSkirt_{sgn_y}", (CAR_LEN * 0.5, sgn_y * (HALF_W - 0.04), 0.06), (CAR_LEN - 10.6, 0.24, 0.72), trim, rot=(sgn_y * 0.18, 0, 0))
        )
        # Armored underframe side girders
        bake_targets.append(add_box(f"UnderGirder_{sgn_y}", (8.6, sgn_y * 2.55, -0.02), (9.6, 0.18, 0.36), mats["plate"]))

    # Floors (walkable tops at LOWER_Z and UPPER_Z)
    bake_targets.append(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), inner))
    bake_targets.append(add_box("Upper_Deck", (UPPER_DECK_END * 0.5, 0.0, UPPER_Z - 0.08), (UPPER_DECK_END, HALF_W * 1.92, 0.16), inner))

    # Separable side walls for the smart cutaway
    wall_pos = build_side_wall("Wall_PosZ", -1.0, mats, bake_targets)
    wall_neg = build_side_wall("Wall_NegZ", 1.0, mats, bake_targets)

    # Roof shell with dorsal spine, stacks, mast
    roof = build_roof(mats, bake_targets)

    # Rear bulkhead at X = 0.0 with open 2.30m gangway portals on BOTH decks (-> exec)
    x_end = 0.0
    for fz in (LOWER_Z, UPPER_Z):
        h = DECK_H - 0.05
        side_w = HALF_W - DOOR_HALF_Y
        bake_targets.append(add_box(f"BulkL_{x_end}_{fz}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner))
        bake_targets.append(add_box(f"BulkR_{x_end}_{fz}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner))
        header_h = h - 2.75
        bake_targets.append(add_box(f"BulkH_{x_end}_{fz}", (x_end, 0.0, fz + 2.75 + header_h * 0.5), (0.24, DOOR_HALF_Y * 2 + 0.14, header_h), trim))
        add_box(f"TrimL_{x_end}_{fz}", (x_end, -DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)
        add_box(f"TrimR_{x_end}_{fz}", (x_end, DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)
        # Armored outer gangway frame on the rear face
        for sgn in (-1.0, 1.0):
            bake_targets.append(add_box(f"GangwayPost_{x_end}_{fz}_{sgn}", (-0.14, sgn * (DOOR_HALF_Y + 0.10), fz + 1.40), (0.10, 0.16, 2.80), stripe))
        bake_targets.append(add_box(f"GangwayHeader_{x_end}_{fz}", (-0.14, 0.0, fz + 2.84), (0.10, DOOR_HALF_Y * 2 + 0.36, 0.16), stripe))

    # Ceiling lamp strips (runtime hides Lamp_* and drives its own lighting)
    for lx in (3.5, 9.0, 14.0):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.09), mats["glow"])

    # Triple-axle armored bogies
    build_bogie("Bogie_Rear", 3.6, mats, bake_targets)
    build_bogie("Bogie_Front", CAR_LEN - 3.6, mats, bake_targets)

    # Wedge prow, cockpit, headlights, snow-ram plow
    build_prow(mats, bake_targets)

    # Warm interior key light (helps the AO bake read interior depth)
    ld = bpy.data.lights.new("WarmKey", "AREA")
    ld.energy = 1600.0
    ld.size = 7.0
    lo = bpy.data.objects.new("WarmKey", ld)
    lo.location = (9.0, 0.0, 3.1)
    bpy.context.scene.collection.objects.link(lo)

    if bake_res > 0:
        bake_ao_lightmap_gpu(bake_targets, f"{CAR_ID}_ao", res=bake_res, samples=bake_samples)

    out_path = MODELS_3D_DIR / "carriages" / f"{CAR_ID}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    gen_tag = f"colab-cycles-{str(gpu_info['device_type']).lower()}"
    update_manifest("carriages", CAR_ID, generated_by=gen_tag, schema_version=2)
    print(f"[Loco] Bespoke armored nuclear locomotive exported -> {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the bespoke Snowpiercer armored nuclear locomotive (loco).")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    print("[Carriage v2] Building bespoke Snowpiercer loco...", flush=True)
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
