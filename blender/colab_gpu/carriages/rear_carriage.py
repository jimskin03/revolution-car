"""Headless Blender 4.3 CUDA/OptiX bespoke builder for 02 - Rear Tail ("rear").

The Last Meridian - Snowpiercer-inspired carriage redesign (Colab GPU pipeline).

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/carriages/rear_carriage.py -- --samples 96 --bake-res 1024

Design: grimy, weathered, patched riveted raw-iron industrial freight car turned
into tail-end bunk quarters. Mismatched bolted repair plates, thick exposed rib
frames, rusted dark-iron trim, small recessed warm-amber slit / porthole windows,
exterior heat-scavenging exhaust vents, corrugated roof ribs, ice-crusted side
walkways and heavy snow buildup along the roof spine. Heavy articulated
triple-axle bogies carry faint-orange kinetic heat-actuator dampers underneath.

Spatial & cutaway contract (identical to build_3d_carriages.py, glTF export_yup=True):
  - Length X in [0.0, 18.0] m, hull half-width 3.55 m
  - Lower deck floor top Z=0.45, upper mezzanine top Z=4.05, roof Z=7.65
  - Wall_PosZ (Three.js +Z) at Blender Y=-3.55 ; Wall_NegZ (Three.js -Z) at Blender Y=+3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at BOTH ends
  - Top-level names: Wall_PosZ, Wall_NegZ, Roof_Shell, Chassis, Lower_Floor, Upper_Deck
  - Exports schema v2 ("carriageVersion": 2 in models/3d/manifest.json)

Runtime note: MeridianScene3D recolours imported materials by name regex
(glass / hull / inner / trim / snow / brass) and hides objects named "Lamp_*".
Materials whose bespoke colour must survive (rust, patches, amber slits, actuator
glow) deliberately avoid those keywords, and amber windows avoid "glass" so the
runtime does not swap them for the blue glass material.
"""
from __future__ import annotations

import argparse
import math
import random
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

CAR_ID = "rear"

CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60 m
DOOR_HALF_Y = 1.15  # 2.30 m gangway portal

WALL_T = 0.24
OUTER_Y = HALF_W + WALL_T * 0.5  # 3.67 - outer face of the side plating

DEFAULT_SPEC: Dict[str, object] = {
    "color": (0.17, 0.14, 0.16),
    "glow": (0.79, 0.54, 0.48),
    "index": 1,
}

RIB_XS = [0.25 + i * (CAR_LEN - 0.5) / 6.0 for i in range(7)]  # 7 exposed rib frames
BAY_CENTERS = [(RIB_XS[i] + RIB_XS[i + 1]) * 0.5 for i in range(6)]


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------
def _finish(ob: bpy.types.Object, name: str, mat: Optional[bpy.types.Material], parent, bevel: float) -> bpy.types.Object:
    ob.name = name
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass
    if mat is not None:
        ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_box(name: str, loc: tuple, size: tuple, mat, parent=None, bevel: float = 0.0, rot: tuple = (0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _finish(ob, name, mat, parent, bevel)


def add_cyl(name: str, loc: tuple, radius: float, depth: float, mat, parent=None, rot: tuple = (0.0, 0.0, 0.0),
            verts: int = 16, radius2: Optional[float] = None, bevel: float = 0.0):
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth, location=loc, rotation=rot)
    return _finish(bpy.context.active_object, name, mat, parent, bevel)


def add_torus(name: str, loc: tuple, major: float, minor: float, mat, parent=None, rot: tuple = (0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor, major_segments=18, minor_segments=6, location=loc, rotation=rot
    )
    return _finish(bpy.context.active_object, name, mat, parent, 0.0)


def add_sphere(name: str, loc: tuple, scale: tuple, mat, parent=None, subdiv: int = 2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=1.0, location=loc)
    ob = bpy.context.active_object
    ob.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return _finish(ob, name, mat, parent, 0.0)


def add_empty(name: str, loc: tuple = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.location = loc
    bpy.context.scene.collection.objects.link(empty)
    return empty


def add_coil_spring(name: str, loc: tuple, radius: float, height: float, mat, parent=None, turns: int = 5) -> List[bpy.types.Object]:
    """Vertical coil spring approximated by stacked toroidal turns (robust, low-poly, web friendly)."""
    out: List[bpy.types.Object] = []
    for k in range(turns):
        z = loc[2] - height * 0.5 + (k + 0.5) * height / float(turns)
        out.append(add_torus(f"{name}_{k}", (loc[0], loc[1], z), radius, 0.04, mat, parent))
    return out


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def build_materials(spec: dict) -> Dict[str, bpy.types.Material]:
    base = tuple(spec.get("color", DEFAULT_SPEC["color"]))  # type: ignore[arg-type]
    glow = tuple(spec.get("glow", DEFAULT_SPEC["glow"]))  # type: ignore[arg-type]
    m: Dict[str, bpy.types.Material] = {}
    # Names containing hull/inner/trim/snow/brass/glass are recoloured by the runtime.
    m["hull"] = make_pbr_mat(f"{CAR_ID}_hull", base, metallic=0.62, roughness=0.62)
    m["inner"] = make_pbr_mat(f"{CAR_ID}_inner", (0.26, 0.21, 0.17), metallic=0.12, roughness=0.82)
    m["trim"] = make_pbr_mat(f"{CAR_ID}_trim", (0.10, 0.11, 0.13), metallic=0.76, roughness=0.46)
    m["snow"] = make_pbr_mat(f"{CAR_ID}_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92)
    # Bespoke palette (kept as authored)
    m["iron"] = make_pbr_mat(f"{CAR_ID}_rawiron", (0.20, 0.19, 0.18), metallic=0.70, roughness=0.66)
    m["darkiron"] = make_pbr_mat(f"{CAR_ID}_darkiron", (0.09, 0.085, 0.08), metallic=0.74, roughness=0.55)
    m["rust"] = make_pbr_mat(f"{CAR_ID}_rust", (0.36, 0.17, 0.08), metallic=0.35, roughness=0.88)
    m["rust_dark"] = make_pbr_mat(f"{CAR_ID}_rustdark", (0.24, 0.11, 0.06), metallic=0.40, roughness=0.90)
    m["grime"] = make_pbr_mat(f"{CAR_ID}_grime", (0.07, 0.06, 0.05), metallic=0.20, roughness=0.95)
    m["patch_a"] = make_pbr_mat(f"{CAR_ID}_patchplate_a", (0.27, 0.26, 0.24), metallic=0.66, roughness=0.58)
    m["patch_b"] = make_pbr_mat(f"{CAR_ID}_patchplate_b", (0.15, 0.17, 0.18), metallic=0.60, roughness=0.70)
    m["patch_c"] = make_pbr_mat(f"{CAR_ID}_patchplate_c", (0.30, 0.22, 0.15), metallic=0.50, roughness=0.80)
    m["patch_d"] = make_pbr_mat(f"{CAR_ID}_patchplate_d", (0.22, 0.25, 0.21), metallic=0.55, roughness=0.72)
    m["bolt"] = make_pbr_mat(f"{CAR_ID}_bolt", (0.30, 0.28, 0.25), metallic=0.85, roughness=0.42)
    m["wheel"] = make_pbr_mat(f"{CAR_ID}_wheelsteel", (0.24, 0.24, 0.25), metallic=0.90, roughness=0.32)
    m["ice"] = make_pbr_mat(f"{CAR_ID}_icecrust", (0.70, 0.80, 0.88), metallic=0.05, roughness=0.35)
    m["soot"] = make_pbr_mat(f"{CAR_ID}_soot", (0.035, 0.032, 0.03), metallic=0.10, roughness=0.98)
    # Warm amber recessed windows: steady + two "flicker" variants (dim / bright)
    amber = (1.00, 0.62, 0.26)
    m["amber"] = make_pbr_mat(f"{CAR_ID}_amber_slit", (0.95, 0.60, 0.25), roughness=0.25, emit=amber, emit_strength=2.6)
    m["amber_dim"] = make_pbr_mat(f"{CAR_ID}_amber_flicker_dim", (0.80, 0.48, 0.20), roughness=0.28, emit=amber, emit_strength=1.3)
    m["amber_hot"] = make_pbr_mat(f"{CAR_ID}_amber_flicker_hot", (1.00, 0.70, 0.32), roughness=0.22, emit=(1.0, 0.70, 0.34), emit_strength=3.6)
    m["ventglow"] = make_pbr_mat(f"{CAR_ID}_ventglow", (0.55, 0.26, 0.10), roughness=0.5, emit=(1.0, 0.45, 0.16), emit_strength=1.1)
    m["actuator"] = make_pbr_mat(f"{CAR_ID}_actuator_kinetic", (1.00, 0.46, 0.14), roughness=0.35, emit=(1.0, 0.45, 0.12), emit_strength=2.2)
    m["lamp"] = make_pbr_mat(f"{CAR_ID}_glow", glow, emit=glow, emit_strength=3.0)
    return m


# ---------------------------------------------------------------------------
# Side walls (cutaway-separable)
# ---------------------------------------------------------------------------
def _rivet_row(prefix: str, xs: Sequence[float], y: float, z: float, mat, parent, r: float = 0.045) -> None:
    for i, x in enumerate(xs):
        add_cyl(f"{prefix}_{i}", (x, y, z), r, 0.05, mat, parent, rot=(math.pi / 2, 0, 0), verts=8)


def _patch_plate(name: str, x: float, y_face: float, sgn: float, z: float, w: float, h: float, mat, bolt_mat, parent,
                 tilt: float = 0.0) -> None:
    thick = 0.05
    y = y_face + sgn * thick * 0.5
    add_box(name, (x, y, z), (w, thick, h), mat, parent, bevel=0.008, rot=(0.0, tilt, 0.0))
    # Corner bolts
    by = y + sgn * (thick * 0.5 + 0.02)
    k = 0
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_cyl(
                f"{name}_bolt_{k}",
                (x + sx * (w * 0.5 - 0.09), by, z + sz * (h * 0.5 - 0.09)),
                0.035, 0.04, bolt_mat, parent, rot=(math.pi / 2, 0, 0), verts=6,
            )
            k += 1


def _slit_window(name: str, x: float, sgn: float, z: float, w: float, h: float, glow_mat, frame_mat, parent) -> None:
    """Small recessed warm-amber horizontal slit with a heavy bolted frame."""
    y_face = sgn * OUTER_Y
    # Recess pocket (dark) sunk into the plating
    add_box(f"{name}_recess", (x, y_face - sgn * 0.05, z), (w + 0.22, 0.14, h + 0.20), frame_mat, parent)
    # Amber pane set back inside the recess
    add_box(f"{name}_pane", (x, y_face - sgn * 0.07, z), (w, 0.04, h), glow_mat, parent)
    # Frame bars proud of the hull
    fy = y_face + sgn * 0.035
    add_box(f"{name}_ftop", (x, fy, z + h * 0.5 + 0.11), (w + 0.30, 0.07, 0.09), frame_mat, parent, bevel=0.01)
    add_box(f"{name}_fbot", (x, fy, z - h * 0.5 - 0.11), (w + 0.30, 0.07, 0.09), frame_mat, parent, bevel=0.01)
    for s in (-1.0, 1.0):
        add_box(f"{name}_fside_{int(s)}", (x + s * (w * 0.5 + 0.11), fy, z), (0.09, 0.07, h + 0.30), frame_mat, parent, bevel=0.01)
    # Optional protective bar across the slit (fortified look)
    add_box(f"{name}_bar", (x, y_face - sgn * 0.035, z), (0.035, 0.03, h + 0.02), frame_mat, parent)


def _porthole(name: str, x: float, sgn: float, z: float, radius: float, glow_mat, frame_mat, bolt_mat, parent) -> None:
    y_face = sgn * OUTER_Y
    add_cyl(f"{name}_recess", (x, y_face - sgn * 0.05, z), radius + 0.09, 0.14, frame_mat, parent, rot=(math.pi / 2, 0, 0), verts=18)
    add_cyl(f"{name}_pane", (x, y_face - sgn * 0.07, z), radius, 0.04, glow_mat, parent, rot=(math.pi / 2, 0, 0), verts=18)
    add_torus(f"{name}_ring", (x, y_face + sgn * 0.03, z), radius + 0.07, 0.045, frame_mat, parent, rot=(math.pi / 2, 0, 0))
    for k in range(6):
        a = k * math.tau / 6.0 + 0.3
        add_cyl(
            f"{name}_bolt_{k}",
            (x + math.cos(a) * (radius + 0.15), y_face + sgn * 0.035, z + math.sin(a) * (radius + 0.15)),
            0.028, 0.04, bolt_mat, parent, rot=(math.pi / 2, 0, 0), verts=6,
        )


def _exhaust_vent(name: str, x: float, sgn: float, z: float, mats: Dict[str, bpy.types.Material], parent) -> None:
    """Exterior heat-scavenging exhaust vent: boxed louver housing with warm glow behind slats."""
    y_face = sgn * OUTER_Y
    w, h, d = 1.25, 0.78, 0.26
    yc = y_face + sgn * d * 0.5
    add_box(f"{name}_glow", (x, y_face + sgn * 0.02, z), (w - 0.12, 0.04, h - 0.12), mats["ventglow"], parent)
    # Housing frame
    add_box(f"{name}_top", (x, yc, z + h * 0.5), (w + 0.10, d, 0.09), mats["darkiron"], parent, bevel=0.012)
    add_box(f"{name}_bot", (x, yc, z - h * 0.5), (w + 0.10, d, 0.09), mats["darkiron"], parent, bevel=0.012)
    for s in (-1.0, 1.0):
        add_box(f"{name}_side_{int(s)}", (x + s * w * 0.5, yc, z), (0.09, d, h), mats["darkiron"], parent, bevel=0.012)
    # Down-angled louvre slats
    for i in range(4):
        sz = z - h * 0.5 + 0.14 + i * (h - 0.24) / 3.0
        add_box(f"{name}_slat_{i}", (x, yc + sgn * 0.02, sz), (w - 0.10, d * 0.9, 0.045), mats["rust_dark"], parent,
                rot=(sgn * 0.55, 0.0, 0.0))
    # Soot staining above the vent
    add_box(f"{name}_soot", (x, y_face + sgn * 0.006, z + h * 0.5 + 0.42), (w * 0.8, 0.012, 0.75), mats["soot"], parent)


def build_side_wall(name: str, sgn: float, mats: Dict[str, bpy.types.Material], rng: random.Random) -> bpy.types.Object:
    parent = add_empty(name)
    y_pos = -sgn * HALF_W  # Wall_PosZ (sgn=-1) -> Y=-3.55 ; Wall_NegZ (sgn=+1) -> Y=+3.55
    cx = CAR_LEN * 0.5
    y_face = sgn * OUTER_Y
    tag = "P" if sgn < 0 else "N"

    # --- Main plating bands (raw iron, slightly mismatched tones) ---
    add_box(f"{name}_skirt", (cx, y_pos, LOWER_Z + 0.62), (CAR_LEN, WALL_T, 1.24), mats["iron"], parent, bevel=0.02)
    add_box(f"{name}_lowerband", (cx, y_pos, LOWER_Z + 1.95), (CAR_LEN, WALL_T, 1.42), mats["hull"], parent, bevel=0.015)
    add_box(f"{name}_mid", (cx, y_pos, UPPER_Z - 0.16), (CAR_LEN, WALL_T + 0.02, 1.38), mats["iron"], parent, bevel=0.02)
    add_box(f"{name}_upperband", (cx, y_pos, UPPER_Z + 1.72), (CAR_LEN, WALL_T, 1.62), mats["hull"], parent, bevel=0.015)
    add_box(f"{name}_top", (cx, y_pos, ROOF_Z - 0.62), (CAR_LEN, WALL_T, 1.20), mats["iron"], parent, bevel=0.02)

    # Belt rails (rusted dark-iron) at deck lines and under the eaves
    for i, bz in enumerate((LOWER_Z + 1.26, UPPER_Z - 0.86, UPPER_Z + 0.56, ROOF_Z - 1.22)):
        add_box(f"{name}_belt_{i}", (cx, y_face + sgn * 0.035, bz), (CAR_LEN + 0.02, 0.07, 0.13), mats["rust_dark"], parent, bevel=0.01)
    # Canted eave plate
    eave_tilt = sgn * math.atan2(0.42, 0.72)
    add_box(f"{name}_eave", (cx, y_pos - sgn * 0.21, ROOF_Z - 0.36), (CAR_LEN + 0.02, 0.26, 0.84), mats["darkiron"], parent,
            bevel=0.02, rot=(eave_tilt, 0, 0))

    # --- Thick exposed rib frames with rivet columns ---
    rib_h = ROOF_Z - LOWER_Z - 0.30
    for i, rx in enumerate(RIB_XS):
        add_box(f"{name}_rib_{i}", (rx, y_face + sgn * 0.09, LOWER_Z + 0.10 + rib_h * 0.5), (0.40, 0.20, rib_h),
                mats["darkiron"], parent, bevel=0.025)
        # Flange strips on each rib edge
        for s in (-1.0, 1.0):
            add_box(f"{name}_ribflange_{i}_{int(s)}", (rx + s * 0.24, y_face + sgn * 0.03, LOWER_Z + 0.10 + rib_h * 0.5),
                    (0.08, 0.06, rib_h), mats["rust_dark"], parent)
        riv_z = [LOWER_Z + 0.35 + k * (rib_h - 0.5) / 9.0 for k in range(10)]
        for k, rz in enumerate(riv_z):
            add_cyl(f"{name}_ribrivet_{i}_{k}", (rx, y_face + sgn * 0.205, rz), 0.042, 0.04, mats["bolt"], parent,
                    rot=(math.pi / 2, 0, 0), verts=8)
        # Rib continues over the eave
        add_box(f"{name}_ribeave_{i}", (rx, y_pos - sgn * 0.18, ROOF_Z - 0.36), (0.40, 0.40, 0.88), mats["darkiron"], parent,
                bevel=0.02, rot=(eave_tilt, 0, 0))
        # Rust streaks bleeding down from rib feet
        if i % 2 == (0 if sgn < 0 else 1):
            add_box(f"{name}_ruststreak_{i}", (rx + 0.05, y_face + sgn * 0.005, LOWER_Z + 0.55), (0.16, 0.012, 0.95),
                    mats["rust"], parent)

    # Rivet lines along belt rails
    riv_xs = [0.6 + k * 0.55 for k in range(int((CAR_LEN - 1.2) / 0.55) + 1)]
    _rivet_row(f"{name}_beltrivet_lo", riv_xs, y_face + sgn * 0.075, LOWER_Z + 1.26, mats["bolt"], parent, r=0.032)
    _rivet_row(f"{name}_beltrivet_up", riv_xs, y_face + sgn * 0.075, UPPER_Z + 0.56, mats["bolt"], parent, r=0.032)

    # --- Mismatched bolted repair plates ---
    patch_mats = [mats["patch_a"], mats["patch_b"], mats["patch_c"], mats["patch_d"], mats["rust_dark"]]
    patch_spots = [
        (BAY_CENTERS[0], LOWER_Z + 0.62, 1.35, 0.80),
        (BAY_CENTERS[2] + 0.35, LOWER_Z + 0.55, 1.05, 0.70),
        (BAY_CENTERS[4] - 0.20, UPPER_Z - 0.18, 1.50, 0.85),
        (BAY_CENTERS[1] + 0.10, ROOF_Z - 0.66, 1.20, 0.62),
        (BAY_CENTERS[5] + 0.25, LOWER_Z + 0.70, 0.95, 0.85),
        (BAY_CENTERS[3] - 0.30, ROOF_Z - 0.60, 1.40, 0.70),
    ]
    if sgn > 0:  # mirror the patch layout so the two sides are not identical
        patch_spots = [(CAR_LEN - x, z, w * 0.9, h) for (x, z, w, h) in patch_spots]
    for i, (px, pz, pw, ph) in enumerate(patch_spots):
        _patch_plate(f"{name}_patch_{i}", px, y_face, sgn, pz, pw, ph, patch_mats[(i + (0 if sgn < 0 else 2)) % len(patch_mats)],
                     mats["bolt"], parent, tilt=rng.uniform(-0.05, 0.05))

    # --- Small recessed warm-amber slit / porthole windows ---
    amber_cycle = [mats["amber"], mats["amber_dim"], mats["amber"], mats["amber_hot"], mats["amber_dim"], mats["amber"]]
    for b, bx in enumerate(BAY_CENTERS):
        gm_lo = amber_cycle[(b + (0 if sgn < 0 else 3)) % len(amber_cycle)]
        gm_up = amber_cycle[(b + 2 + (0 if sgn < 0 else 1)) % len(amber_cycle)]
        # Lower deck: narrow horizontal slits, alternating with a porthole in two bays
        if b in (1, 4):
            _porthole(f"{name}_port_lo_{b}", bx, sgn, LOWER_Z + 2.02, 0.24, gm_lo, mats["darkiron"], mats["bolt"], parent)
        else:
            _slit_window(f"{name}_slit_lo_{b}", bx, sgn, LOWER_Z + 2.02, 1.05, 0.30, gm_lo, mats["darkiron"], parent)
        # Upper deck: even smaller slits (cramped bunk quarters)
        if b in (2,):
            _porthole(f"{name}_port_up_{b}", bx, sgn, UPPER_Z + 1.78, 0.22, gm_up, mats["darkiron"], mats["bolt"], parent)
        else:
            _slit_window(f"{name}_slit_up_{b}", bx, sgn, UPPER_Z + 1.78, 0.90, 0.26, gm_up, mats["darkiron"], parent)
        # Grime streaks under some windows
        if b % 2 == 0:
            add_box(f"{name}_grime_{b}", (bx, y_face + sgn * 0.004, LOWER_Z + 1.62), (0.70, 0.01, 0.42), mats["grime"], parent)

    # --- Heat-scavenging exhaust vents (upper band, near both ends) ---
    for i, vx in enumerate((BAY_CENTERS[0], BAY_CENTERS[5])):
        _exhaust_vent(f"{name}_vent_{i}", vx, sgn, ROOF_Z - 0.66, mats, parent)
    # Lower heat-scavenger louvre boxes on the skirt
    for i, vx in enumerate((BAY_CENTERS[2], BAY_CENTERS[3])):
        add_box(f"{name}_skirtvent_{i}", (vx, y_face + sgn * 0.08, LOWER_Z + 0.62), (1.10, 0.16, 0.62), mats["darkiron"], parent, bevel=0.015)
        for k in range(3):
            add_box(f"{name}_skirtvent_{i}_slat_{k}", (vx, y_face + sgn * 0.17, LOWER_Z + 0.44 + k * 0.18), (0.96, 0.04, 0.05),
                    mats["rust_dark"], parent, rot=(sgn * 0.5, 0, 0))

    # --- Ice-crusted exterior side walkway (running board) ---
    walk_y = y_face + sgn * 0.30
    add_box(f"{name}_walkway", (cx, walk_y, LOWER_Z - 0.02), (CAR_LEN - 0.3, 0.58, 0.07), mats["darkiron"], parent, bevel=0.01)
    add_box(f"{name}_walkway_ice", (cx, walk_y + sgn * 0.02, LOWER_Z + 0.035), (CAR_LEN - 0.6, 0.50, 0.035), mats["ice"], parent)
    add_box(f"{name}_walkway_edge", (cx, walk_y + sgn * 0.29, LOWER_Z - 0.05), (CAR_LEN - 0.3, 0.05, 0.12), mats["rust_dark"], parent)
    for i, rx in enumerate(RIB_XS):
        add_box(f"{name}_walkbracket_{i}", (rx, y_face + sgn * 0.28, LOWER_Z - 0.22), (0.10, 0.52, 0.34), mats["rust_dark"], parent,
                rot=(sgn * 0.6, 0, 0))
    # Patchy snow drifts on the walkway
    for i, sx in enumerate((2.2, 6.4, 11.3, 15.6)):
        add_sphere(f"{name}_walksnow_{i}", (sx + (0.4 if sgn > 0 else 0.0), walk_y, LOWER_Z + 0.06), (0.95, 0.26, 0.07), mats["snow"], parent, subdiv=1)
    # Grab rail above the walkway with stanchions
    add_cyl(f"{name}_grabrail", (cx, y_face + sgn * 0.16, LOWER_Z + 1.02), 0.035, CAR_LEN - 0.8, mats["rust"], parent,
            rot=(0, math.pi / 2, 0), verts=8)
    for i, rx in enumerate(RIB_XS):
        add_cyl(f"{name}_grabpost_{i}", (rx, y_face + sgn * 0.09, LOWER_Z + 1.02), 0.028, 0.16, mats["darkiron"], parent,
                rot=(math.pi / 2, 0, 0), verts=6)

    # Tail-end marker: small caged amber lamp near X=0 end on the upper band
    add_box(f"{name}_marker_{tag}", (0.75, y_face + sgn * 0.08, UPPER_Z + 0.95), (0.22, 0.16, 0.30), mats["amber_dim"], parent, bevel=0.02)
    add_box(f"{name}_markercage_{tag}", (0.75, y_face + sgn * 0.17, UPPER_Z + 0.95), (0.30, 0.03, 0.38), mats["darkiron"], parent)
    return parent


# ---------------------------------------------------------------------------
# Bogies with kinetic heat-actuator dampers
# ---------------------------------------------------------------------------
def build_bogie(name: str, bx: float, mats: Dict[str, bpy.types.Material]) -> bpy.types.Object:
    bogie = add_empty(name)
    # Bolster + pivot (articulation point)
    add_box(f"{name}_bolster", (bx, 0.0, -0.04), (4.4, 4.1, 0.40), mats["darkiron"], bogie, bevel=0.03)
    add_cyl(f"{name}_pivot", (bx, 0.0, 0.20), 0.55, 0.16, mats["wheel"], bogie, verts=20)
    add_box(f"{name}_frame_spine", (bx, 0.0, -0.20), (4.2, 0.5, 0.30), mats["iron"], bogie)

    for s, sy in ((-1.0, -1.0), (1.0, 1.0)):
        side_y = sy * 2.02
        # Massive armoured side frame with lightening recesses
        add_box(f"{name}_sideframe_{int(s)}", (bx, side_y, -0.16), (4.70, 0.26, 0.62), mats["iron"], bogie, bevel=0.03)
        add_box(f"{name}_sideframe_top_{int(s)}", (bx, side_y, 0.17), (4.20, 0.30, 0.10), mats["darkiron"], bogie, bevel=0.015)
        for k, hx in enumerate((-1.25, 0.0, 1.25)):
            add_box(f"{name}_axlebox_{int(s)}_{k}", (bx + hx, side_y + sy * 0.15, -0.24), (0.52, 0.10, 0.46), mats["darkiron"], bogie, bevel=0.02)
            # Primary coil springs above each axle box
            add_coil_spring(f"{name}_spring_{int(s)}_{k}", (bx + hx, side_y, 0.02), 0.15, 0.40, mats["rust_dark"], bogie, turns=5)
        # Rivets along side frame
        for k in range(9):
            add_cyl(f"{name}_framerivet_{int(s)}_{k}", (bx - 2.0 + k * 0.5, side_y + sy * 0.14, -0.02), 0.035, 0.03,
                    mats["bolt"], bogie, rot=(math.pi / 2, 0, 0), verts=6)
        # Kinetic heat-actuator dampers: inclined hydraulic cylinders glowing faint orange
        for k, (dx, lean) in enumerate(((-0.62, 0.42), (0.62, -0.42))):
            add_cyl(f"{name}_actuator_{int(s)}_{k}", (bx + dx, side_y + sy * 0.20, -0.02), 0.11, 0.78, mats["actuator"], bogie,
                    rot=(0.0, lean, 0.0), verts=12)
            add_cyl(f"{name}_actuatorrod_{int(s)}_{k}", (bx + dx + math.sin(lean) * 0.42, side_y + sy * 0.20, -0.02 + math.cos(lean) * 0.42),
                    0.055, 0.30, mats["wheel"], bogie, rot=(0.0, lean, 0.0), verts=10)
        # Horizontal secondary damper
        add_cyl(f"{name}_yawdamper_{int(s)}", (bx, side_y + sy * 0.19, 0.10), 0.07, 1.6, mats["actuator"], bogie,
                rot=(0.0, math.pi / 2, 0.0), verts=10)
        # Sand / ice guard in front of outer wheels
        for k, gx in enumerate((-2.05, 2.05)):
            add_box(f"{name}_iceguard_{int(s)}_{k}", (bx + gx, sy * 1.62, -0.50), (0.10, 0.30, 0.55), mats["darkiron"], bogie,
                    rot=(0.0, math.copysign(0.35, gx), 0.0))

    # Triple axles with wheels
    for k, ax in enumerate((-1.25, 0.0, 1.25)):
        add_cyl(f"{name}_axle_{k}", (bx + ax, 0.0, -0.24), 0.11, 3.60, mats["darkiron"], bogie, rot=(math.pi / 2, 0, 0), verts=10)
        for sy in (-1.62, 1.62):
            wtag = f"{name}_wheel_{k}_{'N' if sy > 0 else 'P'}"
            add_cyl(wtag, (bx + ax, sy, -0.24), 0.56, 0.20, mats["wheel"], bogie, rot=(math.pi / 2, 0, 0), verts=24)
            add_cyl(f"{wtag}_flange", (bx + ax, sy - math.copysign(0.10, sy), -0.24), 0.62, 0.04, mats["wheel"], bogie,
                    rot=(math.pi / 2, 0, 0), verts=24)
            add_cyl(f"{wtag}_hub", (bx + ax, sy + math.copysign(0.11, sy), -0.24), 0.19, 0.06, mats["rust_dark"], bogie,
                    rot=(math.pi / 2, 0, 0), verts=10)
    # Underslung kinetic heat collector plate between axles (faint orange)
    add_box(f"{name}_heatcollector", (bx, 0.0, -0.62), (2.0, 2.4, 0.06), mats["actuator"], bogie)
    # Brake rigging
    for sy in (-1.62, 1.62):
        add_box(f"{name}_brakerig_{'N' if sy > 0 else 'P'}", (bx, sy + math.copysign(0.16, sy), -0.05), (3.2, 0.06, 0.08), mats["rust_dark"], bogie)
    return bogie


# ---------------------------------------------------------------------------
# Full carriage
# ---------------------------------------------------------------------------
def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = dict(spec or {})
    rng = random.Random(int(spec.get("index", 1)) * 7919 + 17)

    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)
    mats = build_materials(spec)
    bake_targets: List[bpy.types.Object] = []

    def track(ob):
        bake_targets.append(ob)
        return ob

    # --- Armoured chassis + ice-deflector skirts ---
    chassis_len = CAR_LEN - 0.08
    track(add_box("Chassis", (chassis_len * 0.5, 0.0, 0.18), (chassis_len, HALF_W * 1.98, 0.48), mats["trim"], bevel=0.02))
    for sgn in (-1.0, 1.0):
        track(add_box(f"IceSkirt_{'N' if sgn > 0 else 'P'}", (CAR_LEN * 0.5, sgn * (HALF_W - 0.04), 0.06),
                      (CAR_LEN - 10.6, 0.24, 0.72), mats["darkiron"], rot=(sgn * 0.18, 0, 0)))
        for ex in (0.85, CAR_LEN - 0.85):
            track(add_box(f"SkirtApron_{'N' if sgn > 0 else 'P'}_{ex}", (ex, sgn * (HALF_W - 0.06), 0.10),
                          (1.65, 0.22, 0.64), mats["darkiron"], rot=(sgn * 0.16, 0, 0)))
    # Underframe longitudinal girders + cross members (raw freight underframe)
    for sgn in (-1.0, 1.0):
        track(add_box(f"UnderGirder_{'N' if sgn > 0 else 'P'}", (CAR_LEN * 0.5, sgn * 2.35, -0.02), (CAR_LEN - 0.4, 0.18, 0.36), mats["rust_dark"]))
    for i, gx in enumerate((1.6, 6.2, 9.0, 11.8, 16.4)):
        track(add_box(f"CrossMember_{i}", (gx, 0.0, -0.02), (0.22, HALF_W * 1.8, 0.30), mats["darkiron"]))
    # Coupler heads at both ends (below the gangway floor line)
    for ex, s in ((-0.35, -1.0), (CAR_LEN + 0.35, 1.0)):
        track(add_box(f"Coupler_{'F' if s > 0 else 'R'}", (ex, 0.0, 0.05), (0.70, 0.62, 0.42), mats["darkiron"], bevel=0.03))
        add_box(f"CouplerKnuckle_{'F' if s > 0 else 'R'}", (ex + s * 0.42, 0.12, 0.05), (0.22, 0.40, 0.36), mats["rust_dark"], bevel=0.02)
    # Heat conduit pipes running the length of the underframe (feed from bogie actuators)
    for sgn in (-1.0, 1.0):
        add_cyl(f"HeatConduit_{'N' if sgn > 0 else 'P'}", (CAR_LEN * 0.5, sgn * 2.75, 0.02), 0.09, CAR_LEN - 1.0, mats["rust"],
                rot=(0, math.pi / 2, 0), verts=10)

    # --- Floors ---
    track(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), mats["inner"]))
    track(add_box("Upper_Deck", (CAR_LEN * 0.5, 0.0, UPPER_Z - 0.08), (CAR_LEN, HALF_W * 1.92, 0.16), mats["inner"]))
    # Worn central runner plates (freight floor tread)
    for fz, nm in ((LOWER_Z, "Lower"), (UPPER_Z, "Upper")):
        add_box(f"{nm}_Runner", (CAR_LEN * 0.5, 0.0, fz + 0.012), (CAR_LEN - 0.3, 2.75, 0.024), mats["grime"])

    # --- Side walls ---
    wall_pos = build_side_wall("Wall_PosZ", -1.0, mats, rng)
    wall_neg = build_side_wall("Wall_NegZ", 1.0, mats, rng)
    for wall in (wall_pos, wall_neg):
        for c in wall.children:
            if any(k in c.name for k in ("pane", "_glow", "marker_")):
                continue
            bake_targets.append(c)

    # --- Roof shell: corrugated ribs, spine, exhaust stacks, heavy snow ---
    roof = add_empty("Roof_Shell")
    roof_len = CAR_LEN + 0.16
    crown_w = (HALF_W - 0.36) * 2.0
    add_box("Roof_Slab", (roof_len * 0.5, 0.0, ROOF_Z + 0.12), (roof_len, crown_w, 0.28), mats["iron"], roof, bevel=0.04)
    # Corrugated transverse roof ribs
    n_corr = 24
    for i in range(n_corr):
        rx = 0.45 + i * (CAR_LEN - 0.9) / (n_corr - 1)
        add_box(f"Roof_Corrugation_{i}", (rx, 0.0, ROOF_Z + 0.29), (0.16, crown_w - 0.10, 0.08), mats["darkiron"], roof, bevel=0.015)
    # Longitudinal seams + mismatched roof repair sheets
    for sgn in (-1.0, 1.0):
        add_box(f"Roof_Seam_{'N' if sgn > 0 else 'P'}", (roof_len * 0.5, sgn * 1.55, ROOF_Z + 0.275), (roof_len - 0.2, 0.08, 0.05), mats["rust_dark"], roof)
    add_box("Roof_Patch_0", (4.3, -1.9, ROOF_Z + 0.30), (2.2, 1.3, 0.05), mats["patch_b"], roof, rot=(0, 0, 0.03))
    add_box("Roof_Patch_1", (13.1, 2.0, ROOF_Z + 0.30), (1.8, 1.1, 0.05), mats["patch_c"], roof, rot=(0, 0, -0.04))
    # Dorsal spine (raised, patched) - snow piles on top
    add_box("Roof_Spine", (roof_len * 0.5, 0.0, ROOF_Z + 0.48), (roof_len + 0.08, 2.35, 0.62), mats["darkiron"], roof, bevel=0.03)
    add_box("Roof_SpineCap", (roof_len * 0.5, 0.0, ROOF_Z + 0.80), (roof_len + 0.12, 2.71, 0.16), mats["iron"], roof, bevel=0.02)
    for i, px in enumerate((2.6, 7.9, 12.2, 16.0)):
        add_box(f"Roof_SpinePatch_{i}", (px, (1.19 if i % 2 == 0 else -1.19), ROOF_Z + 0.48), (1.6, 0.05, 0.46),
                mats[["patch_a", "patch_c", "rust_dark", "patch_d"][i]], roof, bevel=0.008)
    # Heat-scavenging exhaust stacks on the spine with soot caps
    for i, sx in enumerate((3.4, 9.0, 14.6)):
        add_cyl(f"Roof_Stack_{i}", (sx, 0.0, ROOF_Z + 1.10), 0.30, 0.50, mats["rust_dark"], roof, verts=16)
        add_cyl(f"Roof_StackCap_{i}", (sx, 0.0, ROOF_Z + 1.38), 0.40, 0.08, mats["darkiron"], roof, verts=16)
        add_cyl(f"Roof_StackMouth_{i}", (sx, 0.0, ROOF_Z + 1.41), 0.24, 0.04, mats["ventglow"], roof, verts=16)
        for k in range(3):
            add_box(f"Roof_StackBrace_{i}_{k}", (sx, 0.0, ROOF_Z + 0.98 + k * 0.14), (0.66, 0.66, 0.04), mats["darkiron"], roof)
    # Roof-top conduit pipes feeding the stacks
    for sgn in (-1.0, 1.0):
        add_cyl(f"Roof_Conduit_{'N' if sgn > 0 else 'P'}", (roof_len * 0.5, sgn * 0.72, ROOF_Z + 0.92), 0.07, roof_len - 0.6,
                mats["rust"], roof, rot=(0, math.pi / 2, 0), verts=8)
    # Heavy snow buildup along the roof spine + shoulders
    snow_lumps = [
        (1.6, 0.10, 2.2, 1.25, 0.26), (4.6, -0.15, 2.6, 1.30, 0.32), (6.9, 0.05, 2.0, 1.20, 0.24),
        (11.2, 0.20, 2.8, 1.35, 0.34), (13.0, -0.10, 1.8, 1.15, 0.22), (16.6, 0.00, 2.3, 1.28, 0.30),
    ]
    for i, (sx, sy, lx, ly, lz) in enumerate(snow_lumps):
        add_sphere(f"Roof_SpineSnow_{i}", (sx, sy, ROOF_Z + 0.86), (lx, ly, lz), mats["snow"], roof)
    for sgn in (-1.0, 1.0):
        add_box(f"Roof_Snow_{'N' if sgn > 0 else 'P'}", (roof_len * 0.48, sgn * (HALF_W - 1.38), ROOF_Z + 0.33),
                (roof_len * 0.90, 1.45, 0.12), mats["snow"], roof, bevel=0.03)
        for i, sx in enumerate((2.8, 8.1, 14.9)):
            add_sphere(f"Roof_ShoulderSnow_{'N' if sgn > 0 else 'P'}_{i}", (sx + sgn * 0.6, sgn * (HALF_W - 1.30), ROOF_Z + 0.36),
                       (1.5, 0.62, 0.13), mats["snow"], roof, subdiv=1)
        # Icicles hanging from the eaves
        for i in range(9):
            ix = 1.0 + i * 2.0 + (0.3 if sgn > 0 else 0.0)
            ilen = 0.25 + 0.18 * ((i * 7) % 3)
            add_cyl(f"Roof_Icicle_{'N' if sgn > 0 else 'P'}_{i}", (ix, sgn * (HALF_W + 0.30), ROOF_Z - 0.02 - ilen * 0.5),
                    0.06, ilen, mats["ice"], roof, verts=7)
    for c in roof.children:
        if "StackMouth" in c.name:
            continue
        bake_targets.append(c)

    # --- Double-deck bulkheads with open 2.30 m gangway portals at BOTH ends ---
    for x_end in (0.0, CAR_LEN):
        for fz in (LOWER_Z, UPPER_Z):
            h = DECK_H - 0.05
            side_w = HALF_W - DOOR_HALF_Y
            track(add_box(f"BulkL_{x_end}_{fz}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), mats["inner"]))
            track(add_box(f"BulkR_{x_end}_{fz}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), mats["inner"]))
            header_h = h - 2.75
            track(add_box(f"BulkH_{x_end}_{fz}", (x_end, 0.0, fz + 2.75 + header_h * 0.5), (0.24, DOOR_HALF_Y * 2 + 0.14, header_h), mats["darkiron"]))
            # Riveted portal frames (rusted iron instead of brass - tail-end poverty)
            for s in (-1.0, 1.0):
                add_box(f"Trim{'L' if s < 0 else 'R'}_{x_end}_{fz}", (x_end, s * DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), mats["rust_dark"])
            # Exposed interior rib frames on the bulkhead cheeks
            for s in (-1.0, 1.0):
                add_box(f"BulkRib_{x_end}_{fz}_{int(s)}", (x_end + (0.14 if x_end == 0.0 else -0.14), s * (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5),
                        (0.06, 0.16, h - 0.1), mats["darkiron"])

    # --- Interior ceiling lamp strips (runtime hides "Lamp_*" and drives its own lighting) ---
    for lx in (3.5, 9.0, 14.2):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.09), mats["lamp"])
    # Interior exposed ceiling ribs (kept, part of the cramped freight look)
    for i, rx in enumerate(RIB_XS[1:-1]):
        add_box(f"CeilingRib_Lo_{i}", (rx, 0.0, UPPER_Z - 0.24), (0.18, HALF_W * 1.9, 0.14), mats["darkiron"])
        add_box(f"CeilingRib_Up_{i}", (rx, 0.0, ROOF_Z - 0.24), (0.18, HALF_W * 1.9, 0.14), mats["darkiron"])

    # --- Bogies ---
    bogie_front = build_bogie("Bogie_Front", CAR_LEN - 3.6, mats)
    bogie_rear = build_bogie("Bogie_Rear", 3.6, mats)
    for bg in (bogie_front, bogie_rear):
        for c in bg.children:
            if "actuator" in c.name or "heatcollector" in c.name or "wheel" in c.name:
                continue
            bake_targets.append(c)

    # --- Lighting for the bake ---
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
    print(f"[Carriage v2] Bespoke Snowpiercer {CAR_ID} (02 Rear Tail) -> {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the bespoke 02 Rear Tail carriage on Colab GPU")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
