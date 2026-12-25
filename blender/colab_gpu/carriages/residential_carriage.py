"""Headless Blender 4.3 Cycles GPU builder for 03 - Residential (residential).

Bespoke Snowpiercer-inspired armored double-deck living-quarters carriage:
weathered slate-gunmetal hull, dull brass belt-line trim, exterior balcony /
maintenance railings, 6 individually framed deeply recessed warm-amber cabin
windows per deck per side (thick steel mullions + storm shutters), exterior
access ladder, roof ventilation stacks, frost-rimmed eaves and a snow-dusted
vaulted roof spine. Heavy articulated triple-axle bogies carry glowing faint
orange kinetic heat-actuator dampers.

Usage on Google Colab GPU (never bake Cycles locally on CPU):
  blender -b -P blender/colab_gpu/carriages/residential_carriage.py -- --samples 96 --bake-res 1024

Spatial contract (glTF export_yup=True, Blender (X, Y, Z) -> Three.js (X, Z, -Y)):
  - Length X in [0.0, 18.0] m, HALF_W = 3.55
  - Lower deck floor top Z=0.45, upper deck top Z=4.05, roof Z=7.65, deck height 3.60
  - Wall_PosZ (Three.js +Z) geometry at Blender Y=-3.55
  - Wall_NegZ (Three.js -Z) geometry at Blender Y=+3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at X=0 and X=18
  - Top-level names: Wall_PosZ, Wall_NegZ, Roof_Shell, Chassis, Lower_Floor, Upper_Deck,
    Bogie_Front (X=18 end), Bogie_Rear (X=0 end)
  - Exports schema v2 ("carriageVersion": 2)
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import bpy

SCRIPT_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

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

CAR_ID = "residential"
CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = 3.60
DOOR_HALF_Y = 1.15

WALL_T = 0.24            # side wall plate thickness
WALL_OUT = HALF_W + WALL_T * 0.5   # 3.67 outer hull face
WALL_IN = HALF_W - WALL_T * 0.5    # 3.43 inner hull face
GLASS_Y = HALF_W - 0.10            # recessed pane plane (~0.22 behind outer face)

BAYS = 6
BAY_X0 = 0.80
BAY_X1 = 17.20
BAY_PITCH = (BAY_X1 - BAY_X0) / BAYS
MULLION_W = 0.30

# (sill_z, head_z) for each deck's window row
WINDOW_ROWS = (
    (LOWER_Z + 0.98, LOWER_Z + 2.36),   # lower deck: 1.43 .. 2.81
    (UPPER_Z + 0.92, UPPER_Z + 2.30),   # upper deck: 4.97 .. 6.35
)

RESIDENTIAL_SPEC: Dict[str, object] = {
    "color": (0.20, 0.17, 0.15),
    "glow": (0.94, 0.79, 0.54),
    "index": 2,
}


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def add_box(
    name: str,
    loc: Sequence[float],
    size: Sequence[float],
    mat: bpy.types.Material,
    parent: Optional[bpy.types.Object] = None,
    bevel: float = 0.0,
    rot: Sequence[float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=tuple(loc), rotation=tuple(rot))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = tuple(size)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_cyl(
    name: str,
    loc: Sequence[float],
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    parent: Optional[bpy.types.Object] = None,
    rot: Sequence[float] = (0.0, 0.0, 0.0),
    verts: int = 16,
    radius2: Optional[float] = None,
) -> bpy.types.Object:
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=tuple(loc), rotation=tuple(rot))
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth, location=tuple(loc), rotation=tuple(rot))
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_torus(
    name: str,
    loc: Sequence[float],
    major: float,
    minor: float,
    mat: bpy.types.Material,
    parent: Optional[bpy.types.Object] = None,
    rot: Sequence[float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major,
        minor_radius=minor,
        major_segments=14,
        minor_segments=6,
        location=tuple(loc),
        rotation=tuple(rot),
    )
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_empty(name: str) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    return empty


def bay_centers() -> List[float]:
    return [BAY_X0 + (i + 0.5) * BAY_PITCH for i in range(BAYS)]


def mullion_centers() -> List[float]:
    return [BAY_X0 + i * BAY_PITCH for i in range(BAYS + 1)]


# ---------------------------------------------------------------------------
# Side walls: armored double-deck living quarters with recessed amber windows
# ---------------------------------------------------------------------------

def build_side_wall(name: str, sgn_y: float, mats: Dict[str, bpy.types.Material], with_ladder: bool) -> bpy.types.Object:
    parent = add_empty(name)
    yc = sgn_y * HALF_W
    yo = sgn_y * WALL_OUT
    cx = CAR_LEN * 0.5
    hull = mats["hull"]
    hull_dark = mats["hull_dark"]
    trim = mats["trim"]
    brass = mats["brass"]
    steel = mats["steel"]
    amber = mats["amber"]
    frost = mats["frost"]
    snow = mats["snow"]

    def oy(depth: float) -> float:
        """Y of a point 'depth' metres proud of the outer hull face."""
        return yo + sgn_y * depth

    # --- Horizontal hull bands (window rows stay open between them) ---
    skirt_top = WINDOW_ROWS[0][0] - 0.10
    add_box(f"{name}_skirt", (cx, yc, (0.30 + skirt_top) * 0.5), (CAR_LEN, WALL_T + 0.04, skirt_top - 0.30), hull_dark, parent, bevel=0.02)
    add_box(f"{name}_sill_lo", (cx, yc, WINDOW_ROWS[0][0] - 0.05), (CAR_LEN, WALL_T, 0.10), hull, parent)
    span_lo = WINDOW_ROWS[0][1]
    span_hi = WINDOW_ROWS[1][0]
    add_box(f"{name}_spandrel", (cx, yc, (span_lo + span_hi) * 0.5), (CAR_LEN, WALL_T, span_hi - span_lo), hull, parent, bevel=0.015)
    top_lo = WINDOW_ROWS[1][1]
    top_hi = ROOF_Z - 0.62
    add_box(f"{name}_head_up", (cx, yc, (top_lo + top_hi) * 0.5), (CAR_LEN, WALL_T, top_hi - top_lo), hull, parent, bevel=0.015)

    # End piers flanking the window rows (corner armor)
    for ex0, ex1, tag in ((0.0, BAY_X0 - MULLION_W * 0.5, "a"), (BAY_X1 + MULLION_W * 0.5, CAR_LEN, "b")):
        for ridx, (zs, zh) in enumerate(WINDOW_ROWS):
            add_box(f"{name}_pier_{tag}_{ridx}", ((ex0 + ex1) * 0.5, yc, (zs + zh) * 0.5), (ex1 - ex0, WALL_T, zh - zs), hull, parent)

    # --- Thick steel mullions between the 6 bays, with full-height armor ribs ---
    rib_h = (ROOF_Z - 0.62) - 0.30
    for i, mx in enumerate(mullion_centers()):
        add_box(
            f"{name}_mullion_{i}",
            (mx, yc, (WINDOW_ROWS[0][0] + WINDOW_ROWS[1][1]) * 0.5),
            (MULLION_W, WALL_T + 0.02, WINDOW_ROWS[1][1] - WINDOW_ROWS[0][0]),
            trim,
            parent,
            bevel=0.012,
        )
        add_box(f"{name}_rib_{i}", (mx, oy(0.05), 0.30 + rib_h * 0.5), (0.22, 0.12, rib_h), trim, parent, bevel=0.012)
        for rz in (0.62, 3.25, 4.55, 6.75):
            add_cyl(f"{name}_rivet_{i}_{rz}", (mx, oy(0.12), rz), 0.035, 0.03, steel, parent, rot=(math.pi / 2, 0, 0), verts=8)

    # --- Dull brass belt-line trim at the deck split + lower skirt rail ---
    add_box(f"{name}_belt_brass", (cx, oy(0.035), UPPER_Z + 0.10), (CAR_LEN + 0.04, 0.07, 0.16), brass, parent, bevel=0.01)
    add_box(f"{name}_belt_shadow", (cx, oy(0.02), UPPER_Z - 0.12), (CAR_LEN + 0.04, 0.05, 0.08), trim, parent)
    add_box(f"{name}_skirt_rail", (cx, oy(0.03), LOWER_Z + 0.02), (CAR_LEN - 0.1, 0.06, 0.09), steel, parent)

    # Armor plate seams on the spandrel (panel lines)
    for i, bx in enumerate(bay_centers()):
        add_box(f"{name}_seam_{i}", (bx, oy(0.006), (span_lo + span_hi) * 0.5), (0.025, 0.012, span_hi - span_lo - 0.1), hull_dark, parent)

    # --- Individually framed, deeply recessed warm-amber cabin windows ---
    win_w = BAY_PITCH - MULLION_W
    yg = sgn_y * GLASS_Y
    frame_depth = (WALL_OUT - GLASS_Y) + 0.02
    frame_yc = sgn_y * ((GLASS_Y + WALL_OUT) * 0.5 + 0.01)
    for ridx, (zs, zh) in enumerate(WINDOW_ROWS):
        wz = (zs + zh) * 0.5
        wh = zh - zs
        for b, bx in enumerate(bay_centers()):
            tag = f"{name}_w{ridx}_{b}"
            # warm amber pane, set back inside the reveal
            add_box(f"{tag}_amberpane", (bx, yg, wz), (win_w - 0.10, 0.04, wh - 0.10), amber, parent)
            # dark interior reveal backing so the recess reads deep
            add_box(f"{tag}_reveal", (bx, yg - sgn_y * 0.05, wz), (win_w, 0.03, wh), mats["inner"], parent)
            # individual steel frame: sill, head, two jambs (the recess walls)
            add_box(f"{tag}_frame_sill", (bx, frame_yc, zs + 0.05), (win_w + 0.10, frame_depth, 0.12), steel, parent, bevel=0.008)
            add_box(f"{tag}_frame_head", (bx, frame_yc, zh - 0.05), (win_w + 0.10, frame_depth, 0.12), steel, parent, bevel=0.008)
            for js in (-1.0, 1.0):
                jx = bx + js * (win_w * 0.5 - 0.05)
                add_box(f"{tag}_frame_jamb_{int(js)}", (jx, frame_yc, wz), (0.12, frame_depth, wh), steel, parent, bevel=0.008)
            # glazing bars for a domestic cabin look
            add_box(f"{tag}_bar_v", (bx, yg + sgn_y * 0.03, wz), (0.05, 0.03, wh - 0.12), trim, parent)
            add_box(f"{tag}_bar_h", (bx, yg + sgn_y * 0.03, wz + wh * 0.12), (win_w - 0.12, 0.03, 0.05), trim, parent)
            # proud outer surround lips
            add_box(f"{tag}_lip_top", (bx, oy(0.035), zh + 0.07), (win_w + 0.26, 0.07, 0.08), trim, parent)
            add_box(f"{tag}_lip_bot", (bx, oy(0.05), zs - 0.07), (win_w + 0.26, 0.10, 0.07), trim, parent)
            # frost on the outer sill lip
            add_box(f"{tag}_frost", (bx, oy(0.06), zs - 0.025), (win_w + 0.18, 0.08, 0.025), frost, parent)
            # storm shutter: slatted armored panel parked on the mullion beside the frame
            sh_x = bx - win_w * 0.5 - MULLION_W * 0.5
            add_box(f"{tag}_shutter", (sh_x, oy(0.07), wz), (MULLION_W - 0.06, 0.05, wh - 0.04), hull_dark, parent, bevel=0.006)
            for s in range(4):
                sz = zs + 0.16 + s * (wh - 0.30) / 3.0
                add_box(f"{tag}_slat_{s}", (sh_x, oy(0.10), sz), (MULLION_W - 0.10, 0.02, 0.05), trim, parent)
            # shutter hood above the head
            add_box(f"{tag}_shutter_hood", (bx, oy(0.09), zh + 0.17), (win_w + 0.30, 0.18, 0.10), trim, parent, bevel=0.008)

    # --- Exterior balcony / maintenance railings (lower walkway + upper deck balcony) ---
    rail_y = oy(0.34)
    for lvl, rz in (("lo", LOWER_Z + 0.02), ("up", UPPER_Z + 0.02)):
        add_box(f"{name}_balcony_{lvl}", (cx, oy(0.19), rz - 0.04), (CAR_LEN - 0.3, 0.40, 0.06), trim, parent, bevel=0.006)
        add_box(f"{name}_rail_top_{lvl}", (cx, rail_y, rz + 0.92), (CAR_LEN - 0.3, 0.05, 0.05), steel, parent)
        add_box(f"{name}_rail_mid_{lvl}", (cx, rail_y, rz + 0.50), (CAR_LEN - 0.3, 0.035, 0.035), steel, parent)
        posts = 13
        for p in range(posts):
            px = 0.25 + p * (CAR_LEN - 0.5) / (posts - 1)
            add_box(f"{name}_rail_post_{lvl}_{p}", (px, rail_y, rz + 0.46), (0.045, 0.045, 0.92), steel, parent)
        add_box(f"{name}_balcony_snow_{lvl}", (cx, oy(0.20), rz + 0.005), (CAR_LEN - 0.6, 0.30, 0.025), snow, parent)

    # --- Frost-rimmed eaves ---
    eave_tilt = sgn_y * math.atan2(0.42, 0.72)
    add_box(f"{name}_eave", (cx, yc - sgn_y * 0.21, ROOF_Z - 0.36), (CAR_LEN + 0.02, 0.26, 0.84), trim, parent, bevel=0.02, rot=(eave_tilt, 0, 0))
    add_box(f"{name}_eave_frost", (cx, oy(0.20), ROOF_Z - 0.70), (CAR_LEN + 0.02, 0.10, 0.07), frost, parent)
    add_box(f"{name}_eave_snow", (cx, yc - sgn_y * 0.30, ROOF_Z - 0.02), (CAR_LEN + 0.02, 0.30, 0.08), snow, parent, rot=(eave_tilt, 0, 0))

    # --- Exterior access ladder (one side), chassis up to the roof eave ---
    if with_ladder:
        lx = CAR_LEN - 0.40
        ly = oy(0.42)
        lad_z0, lad_z1 = 0.10, ROOF_Z - 0.05
        for s, dx in ((-1.0, -0.22), (1.0, 0.22)):
            add_box(f"{name}_ladder_rail_{int(s)}", (lx + dx, ly, (lad_z0 + lad_z1) * 0.5), (0.05, 0.05, lad_z1 - lad_z0), steel, parent)
        rung = lad_z0 + 0.30
        r = 0
        while rung < lad_z1 - 0.1:
            add_cyl(f"{name}_ladder_rung_{r}", (lx, ly, rung), 0.022, 0.44, steel, parent, rot=(0, math.pi / 2, 0), verts=8)
            rung += 0.32
            r += 1
        for bz in (1.2, 3.9, 6.6):
            add_box(f"{name}_ladder_bracket_{bz}", (lx, oy(0.21), bz), (0.50, 0.42, 0.04), trim, parent)
        for hz in (5.2, 6.1, 6.9):
            add_torus(f"{name}_ladder_hoop_{hz}", (lx, oy(0.62), hz), 0.40, 0.02, steel, parent)
    return parent


# ---------------------------------------------------------------------------
# Bogies with kinetic heat-actuator dampers
# ---------------------------------------------------------------------------

def build_bogie(name: str, bx: float, mats: Dict[str, bpy.types.Material]) -> List[bpy.types.Object]:
    parent = add_empty(name)
    parts: List[bpy.types.Object] = []
    trim = mats["trim"]
    steel = mats["steel"]
    hull_dark = mats["hull_dark"]
    brass = mats["brass"]
    heat = mats["heat"]

    parts.append(add_box(f"{name}_bolster", (bx, 0.0, -0.04), (4.4, 4.1, 0.40), steel, parent, bevel=0.02))
    parts.append(add_cyl(f"{name}_pivot", (bx, 0.0, 0.20), 0.42, 0.16, trim, parent, verts=16))
    for sgn_y in (-1.0, 1.0):
        side = int(sgn_y)
        parts.append(add_box(f"{name}_sideframe_{side}", (bx, sgn_y * 1.98, -0.16), (4.65, 0.26, 0.56), hull_dark, parent, bevel=0.02))
        parts.append(add_box(f"{name}_equalizer_{side}", (bx, sgn_y * 2.02, -0.40), (3.9, 0.18, 0.16), steel, parent))
        for ai, ax in enumerate((-1.25, 0.0, 1.25)):
            parts.append(add_box(f"{name}_axlebox_{side}_{ai}", (bx + ax, sgn_y * 2.08, -0.22), (0.46, 0.22, 0.40), trim, parent, bevel=0.015))
            # primary coil springs above each axle box
            for k in range(3):
                parts.append(add_torus(f"{name}_spring_{side}_{ai}_{k}", (bx + ax, sgn_y * 2.08, 0.02 + k * 0.07), 0.13, 0.035, steel, parent))
        # secondary suspension springs beside the bolster
        for sx in (-0.55, 0.55):
            for k in range(4):
                parts.append(add_torus(f"{name}_secspring_{side}_{sx}_{k}", (bx + sx, sgn_y * 1.62, -0.02 + k * 0.07), 0.17, 0.04, steel, parent))
        # kinetic heat-actuator dampers: inclined cylinders glowing faint orange
        for di, dx in enumerate((-1.85, 1.85)):
            tilt = 0.42 * (1.0 if dx > 0 else -1.0)
            parts.append(add_cyl(f"{name}_damper_body_{side}_{di}", (bx + dx, sgn_y * 2.16, -0.02), 0.11, 0.62, trim, parent, rot=(0, tilt, 0), verts=12))
            parts.append(add_cyl(f"{name}_HeatActuator_{side}_{di}", (bx + dx * 0.93, sgn_y * 2.17, -0.04), 0.075, 0.40, heat, parent, rot=(0, tilt, 0), verts=12))
        # heat manifold pipe linking the dampers along the side frame
        parts.append(add_cyl(f"{name}_HeatManifold_{side}", (bx, sgn_y * 2.14, 0.16), 0.045, 3.6, heat, parent, rot=(0, math.pi / 2, 0), verts=10))

    # triple axles + wheels (gauge +/-1.62)
    for ai, ax in enumerate((-1.25, 0.0, 1.25)):
        parts.append(add_cyl(f"{name}_axle_{ai}", (bx + ax, 0.0, -0.22), 0.11, 3.55, hull_dark, parent, rot=(math.pi / 2, 0, 0), verts=10))
        for sgn_y in (-1.0, 1.0):
            side = int(sgn_y)
            parts.append(add_cyl(f"{name}_wheel_{ai}_{side}", (bx + ax, sgn_y * 1.62, -0.22), 0.56, 0.20, steel, parent, rot=(math.pi / 2, 0, 0), verts=20))
            parts.append(add_cyl(f"{name}_hub_{ai}_{side}", (bx + ax, sgn_y * 1.62, -0.22), 0.20, 0.28, brass, parent, rot=(math.pi / 2, 0, 0), verts=10))
            parts.append(add_torus(f"{name}_HeatTread_{ai}_{side}", (bx + ax, sgn_y * 1.62, -0.22), 0.50, 0.025, heat, parent, rot=(math.pi / 2, 0, 0)))
    return parts


# ---------------------------------------------------------------------------
# Full carriage
# ---------------------------------------------------------------------------

def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = dict(spec or RESIDENTIAL_SPEC)
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    glow = tuple(spec.get("glow", RESIDENTIAL_SPEC["glow"]))  # type: ignore[arg-type]
    mats: Dict[str, bpy.types.Material] = {
        # weathered slate-gunmetal
        "hull": make_pbr_mat(f"{CAR_ID}_hull", (0.27, 0.30, 0.33), metallic=0.66, roughness=0.56),
        "hull_dark": make_pbr_mat(f"{CAR_ID}_hull_dark", (0.17, 0.19, 0.22), metallic=0.62, roughness=0.64),
        "inner": make_pbr_mat(f"{CAR_ID}_inner", (0.28, 0.23, 0.19), metallic=0.14, roughness=0.78),
        "trim": make_pbr_mat(f"{CAR_ID}_trim", (0.10, 0.12, 0.15), metallic=0.78, roughness=0.42),
        "steel": make_pbr_mat(f"{CAR_ID}_steel", (0.40, 0.43, 0.46), metallic=0.88, roughness=0.36),
        # dull brass belt-line
        "brass": make_pbr_mat(f"{CAR_ID}_brass", (0.62, 0.48, 0.24), metallic=0.86, roughness=0.42),
        "snow": make_pbr_mat(f"{CAR_ID}_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92),
        "frost": make_pbr_mat(f"{CAR_ID}_frost", (0.74, 0.82, 0.88), metallic=0.04, roughness=0.80),
        # warm amber cabin light (name avoids "glass" so the runtime keeps the amber tint)
        "amber": make_pbr_mat(
            f"{CAR_ID}_amber_pane",
            (1.00, 0.66, 0.28),
            metallic=0.0,
            roughness=0.22,
            emit=(1.00, 0.62, 0.24),
            emit_strength=3.2,
        ),
        "glow": make_pbr_mat(f"{CAR_ID}_glow", glow, emit=glow, emit_strength=3.0),
        # faint orange kinetic heat-actuator glow
        "heat": make_pbr_mat(
            f"{CAR_ID}_heat_actuator",
            (1.00, 0.42, 0.10),
            metallic=0.2,
            roughness=0.35,
            emit=(1.00, 0.40, 0.08),
            emit_strength=2.2,
        ),
    }

    bake_targets: List[bpy.types.Object] = []
    cx = CAR_LEN * 0.5

    # Armored chassis + ice-deflector skirts
    bake_targets.append(add_box("Chassis", (cx, 0.0, 0.18), (CAR_LEN - 0.08, HALF_W * 1.98, 0.48), mats["trim"], bevel=0.02))
    for sgn_y in (-1.0, 1.0):
        bake_targets.append(add_box(f"IceSkirt_{int(sgn_y)}", (cx, sgn_y * (HALF_W - 0.04), 0.06), (CAR_LEN - 10.6, 0.24, 0.72), mats["trim"], rot=(sgn_y * 0.18, 0, 0)))
        for ex in (0.85, CAR_LEN - 0.85):
            bake_targets.append(add_box(f"SkirtApron_{int(sgn_y)}_{ex}", (ex, sgn_y * (HALF_W - 0.06), 0.10), (1.65, 0.22, 0.64), mats["hull_dark"], rot=(sgn_y * 0.16, 0, 0)))
    # underframe heat / water manifolds between the bogies
    bake_targets.append(add_box("Underframe_HeatTank", (cx, -0.9, -0.10), (3.2, 1.3, 0.62), mats["hull_dark"], bevel=0.03))
    bake_targets.append(add_box("Underframe_Battery", (cx, 1.0, -0.08), (2.4, 1.2, 0.56), mats["trim"], bevel=0.03))

    # Floors (top surfaces at LOWER_Z and UPPER_Z)
    bake_targets.append(add_box("Lower_Floor", (cx, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), mats["inner"]))
    bake_targets.append(add_box("Upper_Deck", (cx, 0.0, UPPER_Z - 0.08), (CAR_LEN, HALF_W * 1.92, 0.16), mats["inner"]))

    # Side walls (separable for the smart cutaway)
    wall_pos = build_side_wall("Wall_PosZ", -1.0, mats, with_ladder=False)
    wall_neg = build_side_wall("Wall_NegZ", 1.0, mats, with_ladder=True)
    for wall in (wall_pos, wall_neg):
        bake_targets.extend([c for c in wall.children if "amberpane" not in c.name])

    # Roof: vaulted crown, snow-dusted spine, ventilation stacks
    roof = add_empty("Roof_Shell")
    roof_len = CAR_LEN + 0.16
    crown_w = (HALF_W - 0.36) * 2.0
    add_box("Roof_Slab", (roof_len * 0.5, 0.0, ROOF_Z + 0.12), (roof_len, crown_w, 0.28), mats["trim"], roof, bevel=0.04)
    for sgn_y in (-1.0, 1.0):
        slope = -sgn_y * math.atan2(0.34, 1.55)
        add_box(f"Roof_Vault_{int(sgn_y)}", (roof_len * 0.5, sgn_y * 1.95, ROOF_Z + 0.36), (roof_len, 1.62, 0.12), mats["hull"], roof, bevel=0.02, rot=(slope, 0, 0))
        add_box(f"Roof_Snow_{int(sgn_y)}", (roof_len * 0.48, sgn_y * (HALF_W - 1.38), ROOF_Z + 0.31), (roof_len * 0.90, 1.30, 0.12), mats["snow"], roof, bevel=0.03)
    add_box("Roof_Spine", (roof_len * 0.5, 0.0, ROOF_Z + 0.52), (roof_len + 0.08, 2.20, 0.56), mats["hull"], roof, bevel=0.06)
    add_box("Roof_SpineCap", (roof_len * 0.5, 0.0, ROOF_Z + 0.82), (roof_len + 0.12, 2.40, 0.12), mats["trim"], roof, bevel=0.03)
    add_box("Roof_SpineSnow", (roof_len * 0.5, 0.0, ROOF_Z + 0.91), (roof_len * 0.96, 2.10, 0.07), mats["snow"], roof, bevel=0.02)
    for i, rx in enumerate(mullion_centers()):
        add_box(f"Roof_Rib_{i}", (rx, 0.0, ROOF_Z + 0.30), (0.18, crown_w + 0.1, 0.10), mats["trim"], roof)
    for vi, vx in enumerate((3.2, 7.6, 12.0, 15.4)):
        vy = 0.0 if vi % 2 == 0 else (0.55 if vi == 1 else -0.55)
        add_cyl(f"Roof_Vent_{vi}", (vx, vy, ROOF_Z + 1.12), 0.26, 0.50, mats["hull_dark"], roof, verts=14)
        add_cyl(f"Roof_VentCap_{vi}", (vx, vy, ROOF_Z + 1.42), 0.36, 0.10, mats["trim"], roof, verts=14, radius2=0.22)
        add_cyl(f"Roof_VentSnow_{vi}", (vx, vy, ROOF_Z + 1.49), 0.24, 0.04, mats["snow"], roof, verts=14)
    add_box("Roof_Hatch", (CAR_LEN - 0.9, HALF_W - 1.25, ROOF_Z + 0.34), (0.9, 0.9, 0.12), mats["trim"], roof, bevel=0.015)
    add_box("Roof_HatchTrim", (CAR_LEN - 0.9, HALF_W - 1.25, ROOF_Z + 0.41), (0.98, 0.98, 0.03), mats["brass"], roof)
    bake_targets.extend([c for c in roof.children if "Snow" not in c.name])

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
        for sgn_y in (-1.0, 1.0):
            bake_targets.append(
                add_box(
                    f"CornerPost_{x_end}_{int(sgn_y)}",
                    (x_end, sgn_y * (HALF_W - 0.02), (LOWER_Z + ROOF_Z) * 0.5 - 0.1),
                    (0.30, 0.30, ROOF_Z - LOWER_Z - 0.2),
                    mats["trim"],
                    bevel=0.015,
                )
            )

    # Warm ceiling strips (runtime hides Lamp_* and drives its own lights)
    for lx in (3.5, 9.0, 14.2):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.09), mats["glow"])

    # Heavy articulated bogies: front toward the locomotive (X=18), rear toward the tail (X=0)
    bake_targets.extend(c for c in build_bogie("Bogie_Front", CAR_LEN - 3.6, mats) if "Heat" not in c.name)
    bake_targets.extend(c for c in build_bogie("Bogie_Rear", 3.6, mats) if "Heat" not in c.name)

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
    print(f"[Residential] Exported {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the 03 Residential Snowpiercer carriage on Colab GPU")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    print("[Carriage v2] Building Snowpiercer residential...", flush=True)
    build_carriage(RESIDENTIAL_SPEC, bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
