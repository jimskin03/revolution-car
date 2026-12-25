"""Headless Blender 4.3 Cycles GPU builder for 05 - Industrial (foundry / fabrication car).

Bespoke Snowpiercer-inspired exterior for The Last Meridian:
  - Heavy foundry hull: thick riveted armored side plates, structural steel cage ribs,
    narrow recessed furnace-amber foundry windows, brass pressure valves.
  - Exposed external steam manifolds, insulated cryo-pipe runs, horizontal pressure
    vessels strapped to the outer ribs, vertical exhaust smokestacks and an upper
    steel catwalk with guardrails on the roof.
  - Heavy articulated triple-axle bogies (Bogie_Front / Bogie_Rear) with coil springs
    and faint-orange glowing kinetic heat-actuator dampers.

Usage on Google Colab GPU (never bake Cycles locally on CPU):
  blender -b -P blender/colab_gpu/carriages/industrial_carriage.py -- --samples 96 --bake-res 1024

Spatial & cutaway contract (glTF export_yup=True, identical to build_3d_carriages.py):
  - Length X in [0.0, 18.0] m, CAR_LEN = 18.0, HALF_W = 3.55
  - Lower deck floor top Z = 0.45, upper mezzanine top Z = 4.05, roof Z = 7.65
  - Wall_PosZ (Three.js +Z) at Blender Y = -3.55; Wall_NegZ (Three.js -Z) at Y = +3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at BOTH ends
  - Top-level names: Wall_PosZ, Wall_NegZ, Roof_Shell, Chassis, Lower_Floor, Upper_Deck
  - All exterior dressing on a side is parented to that side's wall empty so the
    MeridianScene3D smart cutaway hides it together with the wall.
  - Exports models/3d/carriages/industrial.glb, schema v2 ("carriageVersion": 2).
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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

CAR_ID = "industrial"

CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60 m
DOOR_HALF_Y = 1.15

DEFAULT_SPEC: Dict[str, object] = {"color": (0.19, 0.16, 0.14), "glow": (0.91, 0.69, 0.48), "index": 4}

WALL_T = 0.30  # thick armored side plate
Vec3 = Tuple[float, float, float]


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------
def _finish(ob: bpy.types.Object, name: str, mat: bpy.types.Material, parent: Optional[bpy.types.Object], smooth: bool) -> bpy.types.Object:
    ob.name = name
    if ob.data is not None:
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        if smooth:
            for poly in ob.data.polygons:
                poly.use_smooth = True
    if parent is not None:
        ob.parent = parent
    return ob


def add_box(name: str, loc: Vec3, size: Vec3, mat: bpy.types.Material, parent=None, bevel: float = 0.0, rot: Vec3 = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(ob, name, mat, parent, False)


def add_cyl(name: str, loc: Vec3, radius: float, depth: float, mat: bpy.types.Material, parent=None,
            rot: Vec3 = (0.0, 0.0, 0.0), verts: int = 20, radius2: Optional[float] = None, smooth: bool = True) -> bpy.types.Object:
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth, location=loc, rotation=rot)
    return _finish(bpy.context.active_object, name, mat, parent, smooth)


def add_sphere(name: str, loc: Vec3, radius: float, mat: bpy.types.Material, parent=None, segments: int = 16) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=max(6, segments // 2), radius=radius, location=loc)
    return _finish(bpy.context.active_object, name, mat, parent, True)


def add_torus(name: str, loc: Vec3, major: float, minor: float, mat: bpy.types.Material, parent=None,
              rot: Vec3 = (0.0, 0.0, 0.0), major_seg: int = 20, minor_seg: int = 8) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=major_seg,
                                    minor_segments=minor_seg, location=loc, rotation=rot)
    return _finish(bpy.context.active_object, name, mat, parent, True)


def add_empty(name: str) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    return empty


# Axis rotations (Blender cylinders/cones are Z-aligned by default)
ROT_X = (0.0, math.pi / 2.0, 0.0)   # align axis with X
ROT_Y = (math.pi / 2.0, 0.0, 0.0)   # align axis with Y


def add_pipe_x(name: str, x0: float, x1: float, y: float, z: float, radius: float, mat, parent=None, verts: int = 16):
    return add_cyl(name, ((x0 + x1) * 0.5, y, z), radius, abs(x1 - x0), mat, parent, rot=ROT_X, verts=verts)


def add_pipe_y(name: str, x: float, y0: float, y1: float, z: float, radius: float, mat, parent=None, verts: int = 16):
    return add_cyl(name, (x, (y0 + y1) * 0.5, z), radius, abs(y1 - y0), mat, parent, rot=ROT_Y, verts=verts)


def add_pipe_z(name: str, x: float, y: float, z0: float, z1: float, radius: float, mat, parent=None, verts: int = 16):
    return add_cyl(name, (x, y, (z0 + z1) * 0.5), radius, abs(z1 - z0), mat, parent, verts=verts)


def add_valve(name: str, loc: Vec3, axis: str, mat_brass, mat_pipe, parent=None, wheel_r: float = 0.20) -> List[bpy.types.Object]:
    """Brass pressure valve: body + bonnet + hand-wheel, oriented along 'x', 'y' or 'z'."""
    x, y, z = loc
    out: List[bpy.types.Object] = []
    if axis == "y":
        out.append(add_cyl(f"{name}_body", loc, 0.15, 0.30, mat_pipe, parent, rot=ROT_Y, verts=12))
        sgn = 1.0 if y >= 0.0 else -1.0
        stem_end = y + sgn * 0.34
        out.append(add_pipe_y(f"{name}_stem", x, y, stem_end, z, 0.045, mat_brass, parent, verts=8))
        out.append(add_torus(f"{name}_wheel", (x, stem_end, z), wheel_r, 0.035, mat_brass, parent, rot=ROT_X, major_seg=16))
        out.append(add_box(f"{name}_spoke", (x, stem_end, z), (wheel_r * 2.0, 0.03, 0.035), mat_brass, parent))
    elif axis == "z":
        out.append(add_cyl(f"{name}_body", loc, 0.15, 0.30, mat_pipe, parent, verts=12))
        stem_end = z + 0.34
        out.append(add_pipe_z(f"{name}_stem", x, y, z, stem_end, 0.045, mat_brass, parent, verts=8))
        out.append(add_torus(f"{name}_wheel", (x, y, stem_end), wheel_r, 0.035, mat_brass, parent, major_seg=16))
        out.append(add_box(f"{name}_spoke", (x, y, stem_end), (wheel_r * 2.0, 0.035, 0.03), mat_brass, parent))
    else:
        out.append(add_cyl(f"{name}_body", loc, 0.15, 0.30, mat_pipe, parent, rot=ROT_X, verts=12))
        stem_end = x + 0.34
        out.append(add_pipe_x(f"{name}_stem", x, stem_end, y, z, 0.045, mat_brass, parent, verts=8))
        out.append(add_torus(f"{name}_wheel", (stem_end, y, z), wheel_r, 0.035, mat_brass, parent, rot=ROT_Y, major_seg=16))
    return out


def add_spring(name: str, loc: Vec3, radius: float, height: float, mat, parent=None, coils: int = 5) -> List[bpy.types.Object]:
    """Coil suspension spring approximated by stacked toroidal coils."""
    x, y, z = loc
    out = []
    step = height / float(coils)
    for i in range(coils):
        out.append(add_torus(f"{name}_coil_{i}", (x, y, z + step * (i + 0.5)), radius, step * 0.36, mat, parent, major_seg=14, minor_seg=6))
    return out


# ---------------------------------------------------------------------------
# Side walls (armored foundry hull + external machinery), one cutaway group per side
# ---------------------------------------------------------------------------
RIB_XS = (0.0, 3.0, 6.0, 9.0, 12.0, 15.0, 18.0)


def build_side_wall(name: str, sgn: float, mats: Dict[str, bpy.types.Material], bake_targets: List[bpy.types.Object]) -> bpy.types.Object:
    parent = add_empty(name)
    y_wall = sgn * HALF_W
    outer = HALF_W + WALL_T * 0.5          # outer face of armor plate
    cx = CAR_LEN * 0.5

    def oy(extra: float) -> float:
        return sgn * (outer + extra)

    # --- Thick armored side plates (lower skirt, mid belt, upper belt, top band) ---
    plates = [
        ("skirt", LOWER_Z + 0.62, 1.24),
        ("lower_belt", LOWER_Z + 1.95, 1.42),
        ("mid", UPPER_Z - 0.05, 1.30),
        ("upper_belt", UPPER_Z + 1.70, 1.55),
        ("top", ROOF_Z - 0.62, 1.10),
    ]
    for pname, pz, ph in plates:
        bake_targets.append(add_box(f"{name}_{pname}", (cx, y_wall, pz), (CAR_LEN, WALL_T, ph), mats["hull"], parent, bevel=0.03))

    # Horizontal armor seam straps + rivet rows
    for si, sz in enumerate((LOWER_Z + 1.24, UPPER_Z + 0.62, ROOF_Z - 1.18)):
        bake_targets.append(add_box(f"{name}_seam_{si}", (cx, oy(0.03), sz), (CAR_LEN + 0.02, 0.08, 0.16), mats["trim"], parent))
        for ri in range(19):
            rx = 0.5 + ri * (CAR_LEN - 1.0) / 18.0
            add_sphere(f"{name}_rivet_{si}_{ri}", (rx, oy(0.08), sz), 0.045, mats["rivet"], parent, segments=8)

    # --- Heavy structural steel cage: vertical ribs wrapping the hull + eave haunch ---
    eave_tilt = sgn * math.atan2(0.42, 0.72)
    rib_h = ROOF_Z - LOWER_Z - 0.55
    for i, rx in enumerate(RIB_XS):
        bake_targets.append(add_box(f"{name}_rib_{i}", (rx, oy(0.08), LOWER_Z + rib_h * 0.5), (0.40, 0.30, rib_h), mats["trim"], parent, bevel=0.025))
        bake_targets.append(add_box(f"{name}_ribeave_{i}", (rx, sgn * (HALF_W - 0.20), ROOF_Z - 0.34), (0.40, 0.40, 0.86), mats["trim"], parent, bevel=0.02, rot=(eave_tilt, 0, 0)))
        # Rib gusset plates at deck line
        add_box(f"{name}_gusset_{i}", (rx, oy(0.26), UPPER_Z + 0.05), (0.62, 0.10, 0.40), mats["steel"], parent)

    # Sloped armored eave + roof-edge cage rail
    bake_targets.append(add_box(f"{name}_eave", (cx, sgn * (HALF_W - 0.21), ROOF_Z - 0.36), (CAR_LEN + 0.02, 0.26, 0.84), mats["trim"], parent, bevel=0.02, rot=(eave_tilt, 0, 0)))

    # --- Narrow recessed furnace-amber foundry windows ---
    # Lower deck: three narrow vertical slits between ribs; upper deck: four short slits.
    lower_win_x = (4.5, 9.0, 13.5)
    upper_win_x = (7.2, 9.0, 10.8)  # center bays, clear of the strapped pressure vessels
    for wi, wx in enumerate(lower_win_x):
        wz = LOWER_Z + 2.05
        add_box(f"{name}_winrecess_lo_{wi}", (wx, oy(0.005), wz), (0.78, 0.06, 1.30), mats["trim"], parent)
        add_box(f"{name}_winfurnace_lo_{wi}", (wx, oy(0.04), wz), (0.50, 0.05, 1.06), mats["furnace"], parent)
        for bz in (-0.30, 0.0, 0.30):
            add_box(f"{name}_winbar_lo_{wi}_{bz}", (wx, oy(0.08), wz + bz), (0.56, 0.04, 0.05), mats["steel"], parent)
        add_box(f"{name}_winhood_lo_{wi}", (wx, oy(0.12), wz + 0.72), (0.90, 0.26, 0.08), mats["trim"], parent, rot=(sgn * 0.35, 0, 0))
    for wi, wx in enumerate(upper_win_x):
        wz = UPPER_Z + 1.78
        add_box(f"{name}_winrecess_up_{wi}", (wx, oy(0.005), wz), (1.10, 0.06, 0.92), mats["trim"], parent)
        add_box(f"{name}_winfurnace_up_{wi}", (wx, oy(0.04), wz), (0.84, 0.05, 0.66), mats["furnace"], parent)
        for bx in (-0.21, 0.21):
            add_box(f"{name}_winbar_up_{wi}_{bx}", (wx + bx, oy(0.08), wz), (0.05, 0.04, 0.72), mats["steel"], parent)
        add_box(f"{name}_winhood_up_{wi}", (wx, oy(0.12), wz + 0.54), (1.22, 0.26, 0.08), mats["trim"], parent, rot=(sgn * 0.35, 0, 0))

    # --- External steam manifold (lower-mid belt) with risers and brass valves ---
    man_y = oy(0.36)
    man_z = LOWER_Z + 1.30
    bake_targets.append(add_pipe_x(f"{name}_steam_manifold", 0.6, CAR_LEN - 0.6, man_y, man_z, 0.24, mats["pipe"], parent, verts=18))
    for fi, fx in enumerate((0.6, 4.5, 9.0, 13.5, CAR_LEN - 0.6)):
        add_cyl(f"{name}_manifold_flange_{fi}", (fx, man_y, man_z), 0.32, 0.10, mats["steel"], parent, rot=ROT_X, verts=18)
    for vi, vx in enumerate((2.2, 6.8, 11.2, 15.8)):
        add_pipe_z(f"{name}_steam_riser_{vi}", vx, man_y, man_z, UPPER_Z + 0.55, 0.11, mats["pipe"], parent, verts=12)
        add_sphere(f"{name}_steam_elbow_{vi}", (vx, man_y, UPPER_Z + 0.55), 0.15, mats["pipe"], parent, segments=12)
        add_pipe_y(f"{name}_steam_inlet_{vi}", vx, sgn * outer, man_y, UPPER_Z + 0.55, 0.11, mats["pipe"], parent, verts=12)
        add_valve(f"{name}_brassvalve_{vi}", (vx, man_y + sgn * 0.22, man_z + 0.55), "y", mats["brass"], mats["pipe"], parent, wheel_r=0.17)
    # Manifold saddles back to the armor
    for sx in (3.0, 9.0, 15.0):
        add_box(f"{name}_manifold_saddle_{sx}", (sx, sgn * (outer + 0.18), man_z), (0.22, 0.36, 0.30), mats["trim"], parent)

    # --- Insulated cryo-pipe runs (pale lagged pipes) along the skirt and upper belt ---
    cryo_y = oy(0.30)
    cryo_z = LOWER_Z + 0.42
    bake_targets.append(add_pipe_x(f"{name}_cryo_run_lo", 0.4, CAR_LEN - 0.4, cryo_y, cryo_z, 0.17, mats["cryo"], parent, verts=16))
    for ci, cxx in enumerate((1.5, 5.0, 8.5, 12.0, 16.5)):
        add_cyl(f"{name}_cryo_clamp_lo_{ci}", (cxx, cryo_y, cryo_z), 0.21, 0.12, mats["steel"], parent, rot=ROT_X, verts=16)
    cryo_hi_z = ROOF_Z - 1.55
    bake_targets.append(add_pipe_x(f"{name}_cryo_run_hi", 0.4, CAR_LEN - 0.4, oy(0.26), cryo_hi_z, 0.13, mats["cryo"], parent, verts=16))
    for ci, cxx in enumerate((2.0, 6.0, 12.0, 16.0)):
        add_cyl(f"{name}_cryo_clamp_hi_{ci}", (cxx, oy(0.26), cryo_hi_z), 0.17, 0.10, mats["steel"], parent, rot=ROT_X, verts=14)
    # Cryo drop leg connecting the two runs at the rear quarter
    add_pipe_z(f"{name}_cryo_drop", 16.5, cryo_y, cryo_z, cryo_hi_z, 0.12, mats["cryo"], parent, verts=12)
    add_valve(f"{name}_cryo_valve", (16.5, cryo_y + sgn * 0.16, LOWER_Z + 2.55), "y", mats["brass"], mats["cryo"], parent, wheel_r=0.15)

    # --- Pressure vessels strapped to the outer ribs (upper deck belt) ---
    vessel_r = 0.62
    vessel_y = oy(vessel_r - 0.10)
    vessel_z = UPPER_Z + 1.55
    for vi, (vx0, vx1) in enumerate(((0.9, 5.3), (12.7, 17.1))):
        vcx = (vx0 + vx1) * 0.5
        bake_targets.append(add_pipe_x(f"{name}_pressure_vessel_{vi}", vx0, vx1, vessel_y, vessel_z, vessel_r, mats["vessel"], parent, verts=24))
        # Domed end caps
        for ex, flip in ((vx0, -1.0), (vx1, 1.0)):
            add_sphere(f"{name}_vessel_cap_{vi}_{ex}", (ex, vessel_y, vessel_z), vessel_r * 0.98, mats["vessel"], parent, segments=20)
        # Steel straps tying the vessel to the cage ribs
        for si, sx in enumerate((vx0 + 0.9, vcx, vx1 - 0.9)):
            add_torus(f"{name}_vessel_strap_{vi}_{si}", (sx, vessel_y, vessel_z), vessel_r + 0.05, 0.06, mats["steel"], parent, rot=ROT_Y, major_seg=24)
            add_box(f"{name}_vessel_bracket_{vi}_{si}", (sx, sgn * (outer + 0.10), vessel_z - vessel_r - 0.10), (0.30, 0.40, 0.22), mats["trim"], parent)
        # Brass relief valve + gauge on top of the vessel
        add_valve(f"{name}_vessel_relief_{vi}", (vcx, vessel_y, vessel_z + vessel_r - 0.02), "z", mats["brass"], mats["pipe"], parent, wheel_r=0.16)
        add_cyl(f"{name}_vessel_gauge_{vi}", (vcx + 0.9, vessel_y + sgn * (vessel_r - 0.02), vessel_z + 0.2), 0.13, 0.06, mats["brass"], parent, rot=ROT_Y, verts=14)
        # Feed pipe down into the steam manifold
        add_pipe_z(f"{name}_vessel_feed_{vi}", vcx, vessel_y, man_z, vessel_z - vessel_r + 0.1, 0.10, mats["pipe"], parent, verts=12)

    # --- Lower service catwalk ledge with short guard rail (foundry access) ---
    ledge_z = LOWER_Z + 0.95
    add_box(f"{name}_service_ledge", (cx, oy(0.62), ledge_z), (CAR_LEN - 1.2, 0.80, 0.08), mats["grate"], parent)
    for px in [0.6 + k * 1.4 for k in range(13)]:
        add_pipe_z(f"{name}_ledge_post_{px:.1f}", px, oy(1.00), ledge_z, ledge_z + 0.95, 0.035, mats["steel"], parent, verts=8)
    add_pipe_x(f"{name}_ledge_rail", 0.6, CAR_LEN - 0.6, oy(1.00), ledge_z + 0.95, 0.04, mats["steel"], parent, verts=8)
    add_pipe_x(f"{name}_ledge_midrail", 0.6, CAR_LEN - 0.6, oy(1.00), ledge_z + 0.50, 0.03, mats["steel"], parent, verts=8)
    for bx in (3.0, 9.0, 15.0):
        add_box(f"{name}_ledge_bracket_{bx}", (bx, oy(0.45), ledge_z - 0.22), (0.12, 0.80, 0.40), mats["trim"], parent, rot=(sgn * 0.6, 0, 0))

    return parent


# ---------------------------------------------------------------------------
# Roof: armored crown, catwalk + guardrails, exhaust smokestacks, pipe runs
# ---------------------------------------------------------------------------
def build_roof(mats: Dict[str, bpy.types.Material], bake_targets: List[bpy.types.Object]) -> bpy.types.Object:
    roof = add_empty("Roof_Shell")
    roof_len = CAR_LEN + 0.16
    cx = roof_len * 0.5
    crown_w = (HALF_W - 0.36) * 2.0
    bake_targets.append(add_box("Roof_Slab", (cx, 0.0, ROOF_Z + 0.12), (roof_len, crown_w, 0.28), mats["trim"], roof, bevel=0.04))
    bake_targets.append(add_box("Roof_Spine", (cx, 0.0, ROOF_Z + 0.40), (roof_len + 0.08, 2.10, 0.46), mats["steel"], roof, bevel=0.03))
    for sgn in (-1.0, 1.0):
        bake_targets.append(add_box(f"Roof_Snow_{sgn}", (roof_len * 0.48, sgn * (HALF_W - 1.05), ROOF_Z + 0.29), (roof_len * 0.90, 0.95, 0.08), mats["snow"], roof, bevel=0.02))

    # Upper steel catwalk deck sitting on the spine, with guardrails both sides + ends
    walk_z = ROOF_Z + 0.70
    bake_targets.append(add_box("Roof_Catwalk", (CAR_LEN * 0.5, 0.0, walk_z), (CAR_LEN - 0.6, 2.30, 0.08), mats["grate"], roof))
    rail_h = 1.05
    for sgn in (-1.0, 1.0):
        ry = sgn * 1.15
        posts = [0.4 + k * 1.075 for k in range(17)]
        for pi, px in enumerate(posts):
            add_pipe_z(f"Roof_RailPost_{sgn}_{pi}", px, ry, walk_z, walk_z + rail_h, 0.035, mats["steel"], roof, verts=8)
        add_pipe_x(f"Roof_RailTop_{sgn}", 0.4, CAR_LEN - 0.4, ry, walk_z + rail_h, 0.04, mats["steel"], roof, verts=8)
        add_pipe_x(f"Roof_RailMid_{sgn}", 0.4, CAR_LEN - 0.4, ry, walk_z + rail_h * 0.52, 0.03, mats["steel"], roof, verts=8)
    # (end rails omitted so roof crew can step across the inter-carriage gangway line)

    # Vertical exhaust smokestacks with flared caps and soot collars
    for si, sx in enumerate((4.2, 13.8)):
        base_z = walk_z
        top_z = ROOF_Z + 3.05
        bake_targets.append(add_pipe_z(f"Roof_Smokestack_{si}", sx, 0.0, base_z, top_z, 0.36, mats["stack"], roof, verts=20))
        add_cyl(f"Roof_StackCollar_{si}", (sx, 0.0, base_z + 0.25), 0.46, 0.22, mats["trim"], roof, verts=20)
        add_cyl(f"Roof_StackBand_{si}", (sx, 0.0, (base_z + top_z) * 0.5), 0.40, 0.12, mats["steel"], roof, verts=20)
        add_cyl(f"Roof_StackCap_{si}", (sx, 0.0, top_z + 0.12), 0.36, 0.30, mats["stack"], roof, verts=20, radius2=0.56)
        add_cyl(f"Roof_StackGlow_{si}", (sx, 0.0, top_z + 0.24), 0.40, 0.04, mats["furnace"], roof, verts=20)
        # Guy braces
        for sgn in (-1.0, 1.0):
            add_box(f"Roof_StackBrace_{si}_{sgn}", (sx, sgn * 0.62, base_z + 0.55), (0.08, 0.90, 0.08), mats["steel"], roof, rot=(sgn * 0.8, 0, 0))

    # Roof steam header linking the stacks + brass safety valves
    hdr_z = walk_z + 0.36
    bake_targets.append(add_pipe_x("Roof_SteamHeader", 4.2, 13.8, 0.78, hdr_z, 0.16, mats["pipe"], roof, verts=14))
    for vx in (6.6, 11.4):
        add_valve(f"Roof_HeaderValve_{vx}", (vx, 0.78, hdr_z + 0.14), "z", mats["brass"], mats["pipe"], roof, wheel_r=0.15)
    # Insulated cryo trunk along the opposite side of the catwalk
    bake_targets.append(add_pipe_x("Roof_CryoTrunk", 0.8, CAR_LEN - 0.8, -0.80, walk_z + 0.22, 0.15, mats["cryo"], roof, verts=14))
    for cxx in (2.5, 6.5, 11.5, 15.5):
        add_cyl(f"Roof_CryoClamp_{cxx}", (cxx, -0.80, walk_z + 0.22), 0.19, 0.10, mats["steel"], roof, rot=ROT_X, verts=14)
    return roof


# ---------------------------------------------------------------------------
# Bogies with kinetic heat-actuator dampers
# ---------------------------------------------------------------------------
def build_bogie(name: str, bx: float, mats: Dict[str, bpy.types.Material], bake_targets: List[bpy.types.Object]) -> bpy.types.Object:
    bogie = add_empty(name)
    wheel_r = 0.56
    wheel_z = -0.22
    bake_targets.append(add_box(f"{name}_Bolster", (bx, 0.0, -0.02), (1.10, 4.30, 0.40), mats["steel"], bogie, bevel=0.03))
    bake_targets.append(add_box(f"{name}_Frame", (bx, 0.0, -0.10), (4.50, 3.30, 0.30), mats["trim"], bogie, bevel=0.02))
    for sgn in (-1.0, 1.0):
        fy = sgn * 1.98
        bake_targets.append(add_box(f"{name}_SideFrame_{sgn}", (bx, fy, -0.14), (4.70, 0.26, 0.62), mats["trim"], bogie, bevel=0.03))
        # Articulated equalizer beam linking the outer axles
        add_box(f"{name}_Equalizer_{sgn}", (bx, sgn * 2.10, -0.40), (3.30, 0.12, 0.18), mats["steel"], bogie)
        for hx in (-2.25, 2.25):
            add_box(f"{name}_Horn_{sgn}_{hx}", (bx + hx, fy, -0.30), (0.26, 0.30, 0.70), mats["trim"], bogie)
        # Coil springs (primary suspension) above each axle box
        for si, ax in enumerate((-1.25, 0.0, 1.25)):
            add_spring(f"{name}_Spring_{sgn}_{si}", (bx + ax, sgn * 2.12, -0.02), 0.17, 0.46, mats["spring"], bogie, coils=5)
            add_cyl(f"{name}_AxleBox_{sgn}_{si}", (bx + ax, sgn * 1.86, wheel_z), 0.22, 0.26, mats["steel"], bogie, rot=ROT_Y, verts=14)
        # Kinetic heat-actuator dampers: angled hydraulic rams glowing faint orange
        for di, dx in enumerate((-0.62, 0.62)):
            tilt = 0.42 * (1.0 if dx > 0 else -1.0)
            add_cyl(f"{name}_DamperBody_{sgn}_{di}", (bx + dx, sgn * 2.16, 0.02), 0.11, 0.62, mats["steel"], bogie, rot=(0.0, tilt, 0.0), verts=12)
            add_cyl(f"{name}_HeatActuator_{sgn}_{di}", (bx + dx * 1.25, sgn * 2.17, -0.30), 0.075, 0.50, mats["heat"], bogie, rot=(0.0, tilt, 0.0), verts=12)
        # Heat-actuator glow strip along the side frame (kinetic -> thermal conversion)
        add_box(f"{name}_HeatStrip_{sgn}", (bx, sgn * 2.13, 0.10), (3.60, 0.05, 0.08), mats["heat"], bogie)

    # Triple-axle wheelsets on wide gauge (rails at Y = +/-1.62)
    for ai, ax in enumerate((-1.25, 0.0, 1.25)):
        add_pipe_y(f"{name}_Axle_{ai}", bx + ax, -1.90, 1.90, wheel_z, 0.11, mats["trim"], bogie, verts=10)
        for sgn in (-1.0, 1.0):
            add_cyl(f"{name}_Wheel_{ai}_{sgn}", (bx + ax, sgn * 1.62, wheel_z), wheel_r, 0.20, mats["wheel"], bogie, rot=ROT_Y, verts=24)
            add_cyl(f"{name}_Flange_{ai}_{sgn}", (bx + ax, sgn * 1.50, wheel_z), wheel_r + 0.06, 0.05, mats["wheel"], bogie, rot=ROT_Y, verts=24)
            add_cyl(f"{name}_Hub_{ai}_{sgn}", (bx + ax, sgn * 1.74, wheel_z), 0.20, 0.10, mats["brass"], bogie, rot=ROT_Y, verts=10)
            # Brake shoe
            add_box(f"{name}_Brake_{ai}_{sgn}", (bx + ax + (0.62 if ax >= 0 else -0.62), sgn * 1.62, wheel_z + 0.10), (0.12, 0.18, 0.46), mats["trim"], bogie)
    return bogie


# ---------------------------------------------------------------------------
# Full carriage
# ---------------------------------------------------------------------------
def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = dict(spec or {})
    color = tuple(spec.get("color", DEFAULT_SPEC["color"]))  # type: ignore[arg-type]
    glow = tuple(spec.get("glow", DEFAULT_SPEC["glow"]))  # type: ignore[arg-type]

    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    mats: Dict[str, bpy.types.Material] = {
        "hull": make_pbr_mat(f"{CAR_ID}_hull", color, metallic=0.70, roughness=0.55),
        "inner": make_pbr_mat(f"{CAR_ID}_inner", (0.28, 0.23, 0.19), metallic=0.14, roughness=0.78),
        "trim": make_pbr_mat(f"{CAR_ID}_trim", (0.10, 0.12, 0.14), metallic=0.78, roughness=0.42),
        "steel": make_pbr_mat(f"{CAR_ID}_steel", (0.30, 0.32, 0.35), metallic=0.88, roughness=0.36),
        "rivet": make_pbr_mat(f"{CAR_ID}_rivet", (0.24, 0.25, 0.27), metallic=0.85, roughness=0.40),
        "pipe": make_pbr_mat(f"{CAR_ID}_pipe", (0.22, 0.23, 0.25), metallic=0.82, roughness=0.38),
        "vessel": make_pbr_mat(f"{CAR_ID}_vessel", (0.34, 0.36, 0.38), metallic=0.80, roughness=0.44),
        "cryo": make_pbr_mat(f"{CAR_ID}_cryolag", (0.62, 0.66, 0.68), metallic=0.10, roughness=0.82),
        "stack": make_pbr_mat(f"{CAR_ID}_stack", (0.12, 0.11, 0.10), metallic=0.60, roughness=0.70),
        "grate": make_pbr_mat(f"{CAR_ID}_grate", (0.16, 0.17, 0.18), metallic=0.72, roughness=0.62),
        "wheel": make_pbr_mat(f"{CAR_ID}_wheel", (0.20, 0.20, 0.21), metallic=0.90, roughness=0.30),
        "spring": make_pbr_mat(f"{CAR_ID}_spring", (0.26, 0.24, 0.22), metallic=0.80, roughness=0.45),
        "brass": make_pbr_mat(f"{CAR_ID}_brass", (0.78, 0.60, 0.28), metallic=0.88, roughness=0.30),
        "snow": make_pbr_mat(f"{CAR_ID}_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92),
        "glow": make_pbr_mat(f"{CAR_ID}_glow", glow, emit=glow, emit_strength=3.0),
        # Furnace amber: deliberately not named "*glass*" so the runtime keeps the warm foundry tint.
        "furnace": make_pbr_mat(f"{CAR_ID}_furnace_amber", (0.95, 0.50, 0.14), metallic=0.10, roughness=0.25, emit=(1.00, 0.52, 0.12), emit_strength=3.2),
        "heat": make_pbr_mat(f"{CAR_ID}_heatactuator", (1.00, 0.45, 0.10), metallic=0.30, roughness=0.35, emit=(1.00, 0.42, 0.08), emit_strength=2.4),
    }

    bake_targets: List[bpy.types.Object] = []

    # Armored chassis + ice-deflector skirts + couplers
    chassis = add_box("Chassis", (CAR_LEN * 0.5, 0.0, 0.18), (CAR_LEN - 0.08, HALF_W * 1.98, 0.48), mats["trim"], bevel=0.02)
    bake_targets.append(chassis)
    for sgn in (-1.0, 1.0):
        bake_targets.append(add_box(f"IceSkirt_{sgn}", (CAR_LEN * 0.5, sgn * (HALF_W - 0.04), 0.06), (CAR_LEN - 10.6, 0.24, 0.72), mats["trim"], rot=(sgn * 0.18, 0, 0)))
    for ex, sgn in ((-0.35, -1.0), (CAR_LEN + 0.35, 1.0)):
        add_box(f"Coupler_{sgn}", (ex, 0.0, 0.10), (0.70, 0.46, 0.34), mats["steel"], bevel=0.03)
        add_box(f"CouplerHead_{sgn}", (ex + sgn * 0.42, 0.0, 0.10), (0.18, 0.70, 0.44), mats["trim"], bevel=0.02)

    # Floors (walkable tops at LOWER_Z and UPPER_Z)
    bake_targets.append(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), mats["inner"]))
    bake_targets.append(add_box("Upper_Deck", (CAR_LEN * 0.5, 0.0, UPPER_Z - 0.08), (CAR_LEN, HALF_W * 1.92, 0.16), mats["inner"]))

    # Side walls (cutaway groups)
    build_side_wall("Wall_PosZ", -1.0, mats, bake_targets)
    build_side_wall("Wall_NegZ", 1.0, mats, bake_targets)

    # Roof
    build_roof(mats, bake_targets)

    # Double-deck bulkheads with open 2.30 m gangway portals (Y in [-1.15, +1.15]) at both ends
    for x_end in (0.0, CAR_LEN):
        for fz in (LOWER_Z, UPPER_Z):
            h = DECK_H - 0.05
            side_w = HALF_W - DOOR_HALF_Y
            bake_targets.append(add_box(f"BulkL_{x_end}_{fz}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), mats["inner"]))
            bake_targets.append(add_box(f"BulkR_{x_end}_{fz}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), mats["inner"]))
            header_h = h - 2.75
            bake_targets.append(add_box(f"BulkH_{x_end}_{fz}", (x_end, 0.0, fz + 2.75 + header_h * 0.5), (0.24, DOOR_HALF_Y * 2 + 0.14, header_h), mats["trim"]))
            add_box(f"TrimL_{x_end}_{fz}", (x_end, -DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), mats["brass"])
            add_box(f"TrimR_{x_end}_{fz}", (x_end, DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), mats["brass"])
        # External armored portal surround frame (kept outside the opening)
        for sgn in (-1.0, 1.0):
            add_box(f"PortalFrame_{x_end}_{sgn}", (x_end + (-0.16 if x_end == 0.0 else 0.16), sgn * (DOOR_HALF_Y + 0.10), (LOWER_Z + ROOF_Z) * 0.5), (0.10, 0.20, ROOF_Z - LOWER_Z), mats["steel"])

    # Ceiling lamp strips (runtime hides Lamp_* and uses its own lighting)
    for lx in (3.5, 9.0, 14.2):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.09), mats["glow"])

    # Bogies: rear toward X=0, front toward X=18
    build_bogie("Bogie_Rear", 3.6, mats, bake_targets)
    build_bogie("Bogie_Front", CAR_LEN - 3.6, mats, bake_targets)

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
    print(f"[Carriage v2] 05 Industrial foundry carriage -> {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 05 Industrial carriage GLB on Colab GPU")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    print("[Carriage v2] Building Snowpiercer industrial (05 foundry)...", flush=True)
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
