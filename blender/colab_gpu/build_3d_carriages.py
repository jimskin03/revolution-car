"""Headless Blender Cycles GPU driver for the bespoke Snowpiercer carriage redesign.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_3d_carriages.py -- --samples 96 --bake-res 1024
  blender -b -P blender/colab_gpu/build_3d_carriages.py -- --only loco,exec --samples 96
  blender -b -P blender/colab_gpu/build_3d_carriages.py -- --no-preview   # skip preview PNGs

For each car_id in CARRIAGE_SPECS this driver imports the bespoke builder
carriages/<car_id>_carriage.py and calls
  build_carriage(spec, bake_res=..., bake_samples=...)
which builds the redesigned armored exterior, GPU AO-bakes it, and exports
models/3d/carriages/<car_id>.glb.

Right after each export it renders a fast 800x450 3/4 exterior preview PNG to
models/3d/carriages/previews/<car_id>_preview.png (Cycles GPU, 24 samples,
use_denoising=False + use_persistent_data=False so it never renders black on the
Colab T4, with a black-frame check + CPU fallback like gpu_utils.py).

The legacy v3 obsidian builder (build_carriage_scene) is kept below for reference
but is no longer called by main().

Spatial contract shared by every bespoke builder (glTF export_yup=True):
  - Length X in [0.0, 18.0]m (loco armored prow + snow-ram plow reach X ~= 24.5m)
  - Lower deck floor top at Z=0.45m, Upper mezzanine top at Z=4.05m, Roof at Z=7.65m
  - Wall_PosZ (Three.js +Z) placed at Blender Y=-3.55m
  - Wall_NegZ (Three.js -Z) placed at Blender Y=+3.55m
  - Open 2.30m centered inter-carriage gangway portals (Y in [-1.15, +1.15]) on BOTH decks
"""
from __future__ import annotations

import argparse
import importlib
import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from gpu_utils import (  # noqa: E402
    MODELS_3D_DIR,
    REPO_ROOT,
    bake_ao_lightmap_gpu,
    configure_cycles_gpu,
    export_glb,
    make_pbr_mat,
    parse_script_args,
    render_continent_panorama_gpu,
    reset_scene,
    update_manifest,
    _panorama_is_black,
    _scene_bounds,
)

CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60m
DOOR_HALF_Y = 1.15

# Unified matte obsidian gunmetal hull across all carriages; warm amber vs cool ice window contrast
CARRIAGE_SPECS: Dict[str, Dict[str, object]] = {
    "rear": {"glow": (1.00, 0.78, 0.44), "index": 0},
    "security": {"glow": (0.82, 0.92, 1.00), "index": 1},
    "residential": {"glow": (1.00, 0.80, 0.46), "index": 2},
    "engineering": {"glow": (1.00, 0.76, 0.40), "index": 3},
    "industrial": {"glow": (1.00, 0.74, 0.36), "index": 4},
    "water": {"glow": (0.80, 0.94, 1.00), "index": 5},
    "agri": {"glow": (0.98, 0.88, 0.56), "index": 6},
    "medical": {"glow": (0.84, 0.95, 1.00), "index": 7},
    "exec": {"glow": (1.00, 0.84, 0.50), "index": 8},
    "loco": {"glow": (1.00, 0.78, 0.38), "index": 9},
}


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
        ob.parent = parent
    return ob


def add_cyl(
    name: str,
    loc: tuple,
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    parent=None,
    rot: tuple = (0.0, 0.0, 0.0),
    vertices: int = 16,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rot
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


def build_extruded_profile(
    name: str,
    profile_xz: List[Tuple[float, float]],
    y_min: float,
    y_max: float,
    mat: bpy.types.Material,
    parent=None,
    bevel: float = 0.06,
) -> bpy.types.Object:
    """Create a solid prism extruded along Blender Y from a 2D (X, Z) polygon."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    v_front = [bm.verts.new((x, y_min, z)) for (x, z) in profile_xz]
    v_back = [bm.verts.new((x, y_max, z)) for (x, z) in profile_xz]
    bm.faces.new(v_front)
    bm.faces.new(list(reversed(v_back)))
    n = len(profile_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_front[i], v_back[i], v_back[j], v_front[j]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        ob.select_set(False)
    if parent is not None:
        ob.parent = parent
    return ob


def build_meridian_emblem(
    prefix: str,
    loc: tuple,
    rot: tuple,
    radius: float,
    brass_mat: bpy.types.Material,
    emblem_mat: bpy.types.Material,
    backing_mat: bpy.types.Material,
    parent=None,
) -> bpy.types.Object:
    """3D circular Art-Deco Meridian monogram crest matching the nose & bulkhead photo emblem."""
    root = add_empty(f"{prefix}_Root")
    root.location = loc
    root.rotation_euler = rot
    if parent is not None:
        root.parent = parent

    # Dark medallion backing plate
    add_cyl(
        f"{prefix}_Back",
        (0.0, 0.0, -radius * 0.04),
        radius * 0.96,
        radius * 0.08,
        backing_mat,
        root,
        vertices=28,
    )
    # Outer burnished gold torus ring
    bpy.ops.mesh.primitive_torus_add(
        major_radius=radius * 0.90,
        minor_radius=radius * 0.075,
        major_segments=32,
        minor_segments=10,
        location=(0.0, 0.0, radius * 0.04),
    )
    ring = bpy.context.active_object
    ring.name = f"{prefix}_Ring"
    ring.data.materials.append(emblem_mat)
    ring.parent = root

    # Geometric twin-chevron / W-M monogram bars (inspired by circular Art-Deco crest in photo)
    bar_t = radius * 0.078
    bar_d = radius * 0.08
    bars = [
        ((-radius * 0.42, 0.0, radius * 0.05), (bar_t, radius * 1.15, bar_d), (0.0, 0.0, -0.22)),
        ((-radius * 0.14, 0.0, radius * 0.05), (bar_t, radius * 1.25, bar_d), (0.0, 0.0, 0.18)),
        ((radius * 0.14, 0.0, radius * 0.05), (bar_t, radius * 1.25, bar_d), (0.0, 0.0, -0.18)),
        ((radius * 0.42, 0.0, radius * 0.05), (bar_t, radius * 1.15, bar_d), (0.0, 0.0, 0.22)),
        ((0.0, radius * 0.34, radius * 0.055), (radius * 0.11, radius * 0.42, bar_d), (0.0, 0.0, 0.0)),
    ]
    for idx, (bl, bs, br) in enumerate(bars):
        add_box(f"{prefix}_Bar_{idx}", bl, bs, brass_mat if idx == 4 else emblem_mat, root, rot=br)
    return root


def build_passenger_side_wall(
    name: str,
    y_pos: float,
    sgn_y: float,
    hull_mat,
    trim_mat,
    stripe_mat,
    brass_mat,
    glass_mat,
) -> bpy.types.Object:
    """Photo-accurate double-deck obsidian passenger flank with 9 framed bays per deck."""
    parent = add_empty(name)
    cx = CAR_LEN * 0.5
    bay_count = 9

    # Horizontal armor bands
    add_box(f"{name}_skirt", (cx, y_pos, LOWER_Z + 0.60), (CAR_LEN, 0.26, 1.20), hull_mat, parent, bevel=0.025)
    add_box(f"{name}_mid", (cx, y_pos, UPPER_Z - 0.18), (CAR_LEN, 0.28, 1.24), hull_mat, parent, bevel=0.025)
    # Brushed steel beltline molding + subtle brass pin highlight
    add_box(f"{name}_belt", (cx, y_pos + sgn_y * 0.15, UPPER_Z - 0.04), (CAR_LEN + 0.04, 0.08, 0.14), stripe_mat, parent)
    add_box(f"{name}_pin_mid", (cx, y_pos + sgn_y * 0.16, UPPER_Z - 0.16), (CAR_LEN + 0.04, 0.06, 0.04), brass_mat, parent)
    add_box(f"{name}_top", (cx, y_pos, ROOF_Z - 0.88), (CAR_LEN, 0.26, 0.58), hull_mat, parent, bevel=0.02)
    # Thin Art-Deco gold upper brow pinstripe (matches photo roofline glint)
    add_box(f"{name}_pin_brow", (cx, y_pos + sgn_y * 0.12, ROOF_Z - 0.62), (CAR_LEN + 0.04, 0.07, 0.05), brass_mat, parent)

    # Rounded/beveled tumblehome shoulder fairing sloping into low-profile roof
    eave_tilt = sgn_y * math.atan2(0.46, 0.72)
    add_box(
        f"{name}_eave",
        (cx, y_pos - sgn_y * 0.23, ROOF_Z - 0.34),
        (CAR_LEN + 0.02, 0.28, 0.86),
        trim_mat,
        parent,
        bevel=0.03,
        rot=(eave_tilt, 0.0, 0.0),
    )

    # Heavy end pilasters + 9 crisp bay mullions per deck
    for end_x in (0.14, CAR_LEN - 0.14):
        rib_h = ROOF_Z - LOWER_Z - 0.62
        add_box(f"{name}_endrib_{end_x}", (end_x, y_pos + sgn_y * 0.05, LOWER_Z + rib_h * 0.5), (0.30, 0.36, rib_h), trim_mat, parent, bevel=0.02)

    for i in range(1, bay_count):
        mx = (i / bay_count) * CAR_LEN
        is_major = i % 3 == 0
        m_w = 0.26 if is_major else 0.14
        m_d = 0.34 if is_major else 0.24
        rib_h = ROOF_Z - LOWER_Z - 0.66
        add_box(
            f"{name}_mull_{i}",
            (mx, y_pos + sgn_y * (0.04 if is_major else 0.01), LOWER_Z + rib_h * 0.5),
            (m_w, m_d, rib_h),
            trim_mat,
            parent,
            bevel=0.015,
        )
        if is_major:
            add_box(
                f"{name}_mull_eave_{i}",
                (mx, y_pos - sgn_y * 0.21, ROOF_Z - 0.34),
                (m_w + 0.02, 0.36, 0.86),
                trim_mat,
                parent,
                bevel=0.015,
                rot=(eave_tilt, 0.0, 0.0),
            )

    # Continuous recessed window ribbons + dark steel sills/headers
    for idx, wz in enumerate((LOWER_Z + 2.02, UPPER_Z + 1.66)):
        add_box(f"{name}_win_{idx}", (cx, y_pos, wz), (CAR_LEN - 0.32, 0.07, 1.54), glass_mat, parent)
        add_box(f"{name}_sill_{idx}", (cx, y_pos + sgn_y * 0.03, wz - 0.79), (CAR_LEN - 0.10, 0.32, 0.08), stripe_mat, parent)
        add_box(f"{name}_hdr_{idx}", (cx, y_pos + sgn_y * 0.02, wz + 0.79), (CAR_LEN - 0.10, 0.30, 0.08), trim_mat, parent)
    return parent


def build_loco_side_wall(
    name: str,
    y_pos: float,
    sgn_y: float,
    hull_mat,
    trim_mat,
    stripe_mat,
    brass_mat,
    glass_mat,
) -> bpy.types.Object:
    """Solid armored obsidian locomotive flank with louver vents and 2 aft side windows (matches Panel 1)."""
    parent = add_empty(name)
    wall_len = CAR_LEN - 0.8  # 17.2m (leaves front prow clear)
    cx = wall_len * 0.5
    eave_tilt = sgn_y * math.atan2(0.46, 0.72)

    # Lower solid armor flank + upper solid forward flank
    add_box(f"{name}_lower", (cx, y_pos, LOWER_Z + 1.80), (wall_len, 0.30, 3.60), hull_mat, parent, bevel=0.03)
    add_box(f"{name}_aft_top", (1.05, y_pos, UPPER_Z + 1.50), (2.10, 0.30, 3.00), hull_mat, parent, bevel=0.02)
    add_box(f"{name}_aft_sill", (3.65, y_pos, UPPER_Z + 0.50), (3.10, 0.30, 1.00), hull_mat, parent, bevel=0.02)
    add_box(f"{name}_aft_hdr", (3.65, y_pos, ROOF_Z - 0.80), (3.10, 0.30, 0.90), hull_mat, parent, bevel=0.02)
    add_box(f"{name}_fwd_armor", (11.20, y_pos, UPPER_Z + 1.50), (12.00, 0.32, 3.00), hull_mat, parent, bevel=0.03)

    # 2 compact warm engineering windows near aft coupling (x = 2.1..5.2)
    add_box(f"{name}_win_0", (3.65, y_pos, UPPER_Z + 1.72), (3.08, 0.08, 1.44), glass_mat, parent)
    add_box(f"{name}_win_mull", (3.65, y_pos + sgn_y * 0.03, UPPER_Z + 1.72), (0.18, 0.30, 1.48), trim_mat, parent)

    # Recessed industrial cooling louvers & vertical armor panel ribs
    for lx in (6.8, 9.6, 12.6, 15.2):
        add_box(f"{name}_louver_frame_{lx}", (lx, y_pos + sgn_y * 0.14, UPPER_Z + 0.65), (1.95, 0.10, 2.55), trim_mat, parent, bevel=0.02)
        for slat in range(7):
            sz = UPPER_Z - 0.35 + slat * 0.32
            add_box(f"{name}_louver_{lx}_{slat}", (lx, y_pos + sgn_y * 0.17, sz), (1.76, 0.08, 0.11), stripe_mat, parent)

    for rx in (0.18, 5.3, 8.2, 11.1, 14.0, 17.0):
        rib_h = ROOF_Z - LOWER_Z - 0.62
        add_box(f"{name}_rib_{rx}", (rx, y_pos + sgn_y * 0.08, LOWER_Z + rib_h * 0.5), (0.34, 0.38, rib_h), trim_mat, parent, bevel=0.02)

    # Brushed steel beltline + signature thin Art-Deco gold brow pinstripe
    add_box(f"{name}_belt", (cx, y_pos + sgn_y * 0.17, UPPER_Z - 0.04), (wall_len + 0.04, 0.09, 0.16), stripe_mat, parent)
    add_box(f"{name}_pin_brow", (cx, y_pos + sgn_y * 0.14, ROOF_Z - 0.62), (wall_len + 0.06, 0.08, 0.06), brass_mat, parent)
    add_box(
        f"{name}_eave",
        (cx, y_pos - sgn_y * 0.23, ROOF_Z - 0.34),
        (wall_len + 0.02, 0.28, 0.86),
        trim_mat,
        parent,
        bevel=0.03,
        rot=(eave_tilt, 0.0, 0.0),
    )
    return parent


def build_loco_prow(
    hull_mat,
    trim_mat,
    stripe_mat,
    brass_mat,
    snow_mat,
    headlight_mat,
    emblem_mat,
) -> Tuple[List[bpy.types.Object], List[bpy.types.Object]]:
    """Sculpt the photo-accurate Snowpiercer sloped obsidian prow, gold crest, V-slash LEDs, grille & ribbed V-plow."""
    bake_parts: List[bpy.types.Object] = []
    emissive_parts: List[bpy.types.Object] = []

    # 1. Stepped aerodynamic sloped obsidian hood shield (x = 17.2..22.9m, z = 0.05..7.55m)
    hood_profile = [
        (17.2, 0.05),
        (22.9, 0.05),
        (22.75, 1.85),
        (22.0, 2.85),
        (20.6, 4.95),
        (19.15, 6.75),
        (17.2, 7.62),
    ]
    hood = build_extruded_profile("Loco_SlopedHood", hood_profile, -HALF_W * 0.99, HALF_W * 0.99, hull_mat, bevel=0.10)
    bake_parts.append(hood)

    # Raised central chamfered armor shield face (gives crisp faceted Panel 2 planes)
    slope_angle = math.atan2(22.0 - 19.15, 6.75 - 2.85)  # tilt from vertical (~36 deg)
    center_shield = add_box(
        "Loco_CenterShield",
        (20.62, 0.0, 4.82),
        (0.46, 3.65, 4.65),
        trim_mat,
        bevel=0.06,
        rot=(0.0, -slope_angle, 0.0),
    )
    bake_parts.append(center_shield)

    # Raised brushed-steel crease ribs flanking the center shield & angled side cheeks
    for sgn_y in (-1.0, 1.0):
        rib = add_box(
            f"Loco_HoodRib_{sgn_y}",
            (20.52, sgn_y * 1.92, 4.85),
            (0.32, 0.24, 4.85),
            stripe_mat,
            bevel=0.03,
            rot=(0.0, -slope_angle, 0.0),
        )
        cheek = add_box(
            f"Loco_Cheek_{sgn_y}",
            (20.15, sgn_y * 2.82, 4.10),
            (3.4, 1.55, 4.4),
            hull_mat,
            bevel=0.05,
            rot=(sgn_y * 0.08, -slope_angle * 0.88, sgn_y * 0.24),
        )
        pin = add_box(
            f"Loco_ProwPin_{sgn_y}",
            (19.05, sgn_y * (HALF_W - 0.14), 6.90),
            (3.2, 0.08, 0.06),
            brass_mat,
            rot=(0.0, 0.34, 0.0),
        )
        bake_parts.extend([rib, cheek, pin])

    # 2. 3D Circular Gold Meridian Monogram Emblem mounted flush on the sloped upper shield
    emblem = build_meridian_emblem(
        "Loco_Emblem",
        loc=(20.18, 0.0, 5.88),
        rot=(math.pi * 0.5 - slope_angle, 0.0, math.pi * 0.5),
        radius=0.72,
        brass_mat=brass_mat,
        emblem_mat=emblem_mat,
        backing_mat=trim_mat,
    )
    emissive_parts.extend(list(emblem.children))

    # 3. Roof-crown Cyclops Searchlight Pod (x ≈ 18.0, z ≈ 7.90)
    pod = add_box("Loco_CyclopsPod", (17.95, 0.0, ROOF_Z + 0.32), (2.45, 2.25, 0.92), trim_mat, bevel=0.08)
    pod_brow = add_box("Loco_CyclopsBrow", (19.05, 0.0, ROOF_Z + 0.56), (0.68, 1.95, 0.22), stripe_mat, rot=(0.0, 0.26, 0.0))
    cyc_lens = add_cyl(
        "Loco_CyclopsLens",
        (19.16, 0.0, ROOF_Z + 0.28),
        0.34,
        0.18,
        headlight_mat,
        rot=(0.0, math.pi * 0.5, 0.0),
        vertices=20,
    )
    bake_parts.extend([pod, pod_brow])
    emissive_parts.append(cyc_lens)

    # 4. Signature Swept V-Slash Diagonal Headlight Bars + Twin Inner Lower Projector Bulbs
    for sgn_y in (-1.0, 1.0):
        p_outer = Vector((21.22, sgn_y * 3.05, 3.66))
        p_inner = Vector((22.38, sgn_y * 1.48, 2.48))
        v_dir = p_inner - p_outer
        slash_len = v_dir.length
        mid = tuple((p_outer + p_inner) * 0.5)
        slash_rot = tuple(v_dir.normalized().to_track_quat("Y", "Z").to_euler())
        slash_bezel = add_box(
            f"Loco_VSlashBezel_{sgn_y}",
            mid,
            (0.28, slash_len + 0.08, 0.22),
            trim_mat,
            rot=slash_rot,
        )
        slash_led = add_box(
            f"Loco_VSlashLED_{sgn_y}",
            mid,
            (0.34, slash_len * 0.96, 0.10),
            headlight_mat,
            rot=slash_rot,
        )
        bulb = add_cyl(
            f"Loco_LowerLamp_{sgn_y}",
            (22.28, sgn_y * 1.48, 2.48),
            0.22,
            0.20,
            headlight_mat,
            rot=(0.0, math.pi * 0.5 - 0.30, 0.0),
            vertices=16,
        )
        bake_parts.append(slash_bezel)
        emissive_parts.extend([slash_led, bulb])

    # 5. Recessed 14-Bar Vertical-Slat Air Intake Grille (x ≈ 22.35, z ≈ 1.80)
    grille_frame = add_box("Loco_GrilleFrame", (22.32, 0.0, 1.78), (0.58, 3.62, 1.04), trim_mat, bevel=0.04)
    grille_recess = add_box("Loco_GrilleRecess", (22.42, 0.0, 1.78), (0.34, 3.30, 0.84), trim_mat)
    bake_parts.extend([grille_frame, grille_recess])
    for i in range(14):
        gy = -1.50 + (i / 13.0) * 3.00
        slat = add_box(f"Loco_GrilleSlat_{i}", (22.58, gy, 1.78), (0.14, 0.08, 0.78), stripe_mat)
        bake_parts.append(slat)

    # 6. Colossal Vertical-Ribbed Snow-Encrusted V-Plow Cowcatcher (x = 22.2..24.8, z = -0.58..1.55)
    for sgn_y in (-1.0, 1.0):
        wing_root = add_empty(f"Loco_PlowWingRoot_{sgn_y}")
        wing_root.location = (23.48, sgn_y * 1.66, 0.40)
        wing_root.rotation_euler = (0.0, -0.44, sgn_y * math.atan2(2.35, 3.25))

        wing = add_box(
            f"Loco_PlowWing_{sgn_y}",
            (0.0, 0.0, 0.0),
            (0.28, 4.00, 2.20),
            trim_mat,
            parent=wing_root,
            bevel=0.04,
        )
        bake_parts.append(wing)
        # 8 vertical steel rib strakes per side = 16 bold cowcatcher ribs!
        for k in range(8):
            ry = -1.72 + (k / 7.0) * 3.44
            strake = add_box(
                f"Loco_PlowRib_{sgn_y}_{k}",
                (0.16, ry, 0.02),
                (0.28, 0.14, 2.26),
                stripe_mat,
                parent=wing_root,
            )
            bake_parts.append(strake)
        # Packed snowdrift crust clinging to bottom plow edge & outer cheek wedge
        crust = add_box(
            f"Loco_PlowSnow_{sgn_y}",
            (0.20, 0.0, -0.78),
            (0.46, 3.92, 0.56),
            snow_mat,
            parent=wing_root,
            bevel=0.06,
        )
        flank_snow = add_box(
            f"Loco_PlowFlankSnow_{sgn_y}",
            (0.24, sgn_y * 1.28, -0.35),
            (0.52, 1.35, 1.10),
            snow_mat,
            parent=wing_root,
            bevel=0.06,
        )
        bake_parts.extend([crust, flank_snow])

    keel = add_box("Loco_PlowKeel", (24.58, 0.0, 0.46), (0.56, 0.36, 2.36), stripe_mat, bevel=0.04, rot=(0.0, -0.46, 0.0))
    nose_snow = add_box("Loco_KeelSnow", (24.82, 0.0, -0.32), (0.95, 0.90, 0.50), snow_mat, bevel=0.10)
    bake_parts.extend([keel, nose_snow])

    return bake_parts, emissive_parts


def build_carriage_scene(
    car_id: str,
    spec: dict,
    bake_res: int,
    bake_samples: int,
    render_preview: bool = False,
) -> Path:
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)
    is_loco = car_id == "loco"
    is_rear = car_id == "rear"
    wall_len = CAR_LEN - 0.8 if is_loco else CAR_LEN

    # Photo-accurate Obsidian Matte Gunmetal & Art-Deco Gold material suite
    hull_mat = make_pbr_mat(f"{car_id}_hull", (0.055, 0.068, 0.085), metallic=0.76, roughness=0.42)
    trim_mat = make_pbr_mat(f"{car_id}_trim", (0.035, 0.042, 0.052), metallic=0.82, roughness=0.38)
    stripe_mat = make_pbr_mat(f"{car_id}_stripe", (0.34, 0.39, 0.45), metallic=0.88, roughness=0.30)
    brass_mat = make_pbr_mat(f"{car_id}_brass", (0.84, 0.64, 0.28), metallic=0.90, roughness=0.26)
    inner_mat = make_pbr_mat(f"{car_id}_inner", (0.11, 0.10, 0.095), metallic=0.18, roughness=0.62)
    floor_mat = make_pbr_mat(f"{car_id}_floor", (0.09, 0.085, 0.08), metallic=0.36, roughness=0.26)
    snow_mat = make_pbr_mat(f"{car_id}_snow", (0.88, 0.92, 0.96), metallic=0.02, roughness=0.92)
    glass_mat = make_pbr_mat(f"{car_id}_glass", (0.65, 0.80, 0.90), metallic=0.28, roughness=0.14, alpha=0.24)
    glow_mat = make_pbr_mat(f"{car_id}_glow", spec["glow"], emit=spec["glow"], emit_strength=3.0)
    headlight_mat = make_pbr_mat(f"{car_id}_headlight", (1.0, 0.92, 0.74), emit=(1.0, 0.88, 0.62), emit_strength=8.5)
    emblem_mat = make_pbr_mat(
        f"{car_id}_emblem",
        (0.95, 0.76, 0.36),
        metallic=0.85,
        roughness=0.22,
        emit=(0.95, 0.72, 0.28),
        emit_strength=1.8,
    )

    bake_targets: List[bpy.types.Object] = []

    # 1. Armored chassis + lower ice-deflector skirts
    chassis_len = CAR_LEN + 4.4 if is_loco else CAR_LEN - 0.08
    bake_targets.append(add_box("Chassis", (chassis_len * 0.5, 0.0, 0.18), (chassis_len, HALF_W * 1.98, 0.48), trim_mat, bevel=0.02))
    for sgn_y in (-1.0, 1.0):
        bake_targets.append(
            add_box(
                f"IceSkirt_{sgn_y}",
                (CAR_LEN * 0.5, sgn_y * (HALF_W - 0.04), 0.06),
                (CAR_LEN - 10.6, 0.24, 0.72),
                trim_mat,
                rot=(sgn_y * 0.18, 0.0, 0.0),
            )
        )

    # 2. Polished Art-Deco floors
    bake_targets.append(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), floor_mat))
    up_len = CAR_LEN - 0.8 if is_loco else CAR_LEN
    bake_targets.append(add_box("Upper_Deck", (up_len * 0.5, 0.0, UPPER_Z - 0.08), (up_len, HALF_W * 1.92, 0.16), floor_mat))

    # 3. Separable walls matching MeridianScene3D smart cutaway hierarchy
    if is_loco:
        wall_pos = build_loco_side_wall("Wall_PosZ", -HALF_W, -1.0, hull_mat, trim_mat, stripe_mat, brass_mat, glass_mat)
        wall_neg = build_loco_side_wall("Wall_NegZ", HALF_W, 1.0, hull_mat, trim_mat, stripe_mat, brass_mat, glass_mat)
    else:
        wall_pos = build_passenger_side_wall("Wall_PosZ", -HALF_W, -1.0, hull_mat, trim_mat, stripe_mat, brass_mat, glass_mat)
        wall_neg = build_passenger_side_wall("Wall_NegZ", HALF_W, 1.0, hull_mat, trim_mat, stripe_mat, brass_mat, glass_mat)
    bake_targets.extend([c for c in wall_pos.children if "win" not in c.name])
    bake_targets.extend([c for c in wall_neg.children if "win" not in c.name])

    # 4. Sleek low-profile aerodynamic curved-bevel Roof_Shell (matching Panel 1)
    roof = add_empty("Roof_Shell")
    roof_len = wall_len if is_loco else CAR_LEN + 0.16
    crown_w = (HALF_W - 0.36) * 2.0
    add_box("Roof_Slab", (roof_len * 0.5, 0.0, ROOF_Z + 0.10), (roof_len, crown_w, 0.24), trim_mat, roof, bevel=0.06)
    add_box("Roof_Fairing", (roof_len * 0.5, 0.0, ROOF_Z + 0.30), (roof_len + 0.04, crown_w - 1.35, 0.26), hull_mat, roof, bevel=0.08)
    # Low flush HVAC cowlings
    for vx in (4.5, 13.0):
        if is_loco and vx > 11.5:
            continue
        add_box(f"Roof_HVAC_{vx}", (vx, 0.0, ROOF_Z + 0.48), (2.4, 1.8, 0.20), stripe_mat, roof, bevel=0.03)
    for sgn_y in (-1.0, 1.0):
        add_box(
            f"Roof_Snow_{sgn_y}",
            (roof_len * 0.48, sgn_y * (HALF_W - 1.32), ROOF_Z + 0.25),
            (roof_len * 0.90, 1.25, 0.10),
            snow_mat,
            roof,
            bevel=0.03,
        )
    bake_targets.extend(list(roof.children))

    # 5. Double-deck Art-Deco bulkheads with open 2.30m portals & circular Meridian crests
    for x_end in (0.0, CAR_LEN):
        if x_end == CAR_LEN and is_loco:
            continue
        has_door = not (is_rear and x_end == 0.0)
        for fz in (LOWER_Z, UPPER_Z):
            h = DECK_H - 0.05
            if has_door:
                side_w = HALF_W - DOOR_HALF_Y
                bake_targets.append(add_box(f"BulkL_{x_end}_{fz}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner_mat))
                bake_targets.append(add_box(f"BulkR_{x_end}_{fz}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner_mat))
                header_h = h - 2.75
                bake_targets.append(add_box(f"BulkH_{x_end}_{fz}", (x_end, 0.0, fz + 2.75 + header_h * 0.5), (0.24, DOOR_HALF_Y * 2 + 0.14, header_h), trim_mat))
                add_box(f"TrimL_{x_end}_{fz}", (x_end, -DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass_mat)
                add_box(f"TrimR_{x_end}_{fz}", (x_end, DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass_mat)
                # Circular gold crest on inward-facing bulkhead bay
                inward_dx = 0.14 if x_end == 0.0 else -0.14
                build_meridian_emblem(
                    f"BulkCrest_{x_end}_{fz}",
                    loc=(x_end + inward_dx, -2.25, fz + 1.85),
                    rot=(math.pi * 0.5, 0.0, math.pi * 0.5 if x_end == 0.0 else -math.pi * 0.5),
                    radius=0.38,
                    brass_mat=brass_mat,
                    emblem_mat=emblem_mat,
                    backing_mat=trim_mat,
                )
            else:
                bake_targets.append(add_box(f"Tail_{fz}", (0.0, 0.0, fz + h * 0.5), (0.24, HALF_W * 2.0, h), hull_mat))

    # 6. Indirect warm amber ceiling cove lighting strips (Panels 3 & 4)
    for lx in (3.5, 9.0, 14.2):
        if is_loco and lx > 13.5:
            continue
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.2, 0.30, 0.08), glow_mat)
            for sgn_y in (-1.0, 1.0):
                add_box(f"LampCove_{lx}_{lz}_{sgn_y}", (lx, sgn_y * (HALF_W - 0.45), lz - 0.04), (3.8, 0.10, 0.06), glow_mat)

    # 7. Tail car sloped rear fairing & recessed red tail bars
    if is_rear:
        tail_profile = [
            (-1.65, 0.25),
            (0.05, 0.25),
            (0.05, ROOF_Z + 0.18),
            (-0.65, ROOF_Z - 0.18),
            (-1.45, UPPER_Z + 0.40),
        ]
        tail_shell = build_extruded_profile("Rear_TailFairing", tail_profile, -HALF_W * 0.96, HALF_W * 0.96, hull_mat, bevel=0.08)
        bake_parts_tail = [tail_shell]
        tail_red = make_pbr_mat("tail_red", (1.0, 0.22, 0.14), emit=(1.0, 0.18, 0.10), emit_strength=6.0)
        for sgn_y in (-1.0, 1.0):
            add_box(f"Rear_TailBar_{sgn_y}", (-1.52, sgn_y * 2.05, 2.95), (0.16, 0.72, 0.22), tail_red)
        bake_targets.extend(bake_parts_tail)

    # 8. Photo-accurate Locomotive Prow
    if is_loco:
        prow_bake, _ = build_loco_prow(
            hull_mat, trim_mat, stripe_mat, brass_mat, snow_mat, headlight_mat, emblem_mat
        )
        bake_targets.extend(prow_bake)

    ld = bpy.data.lights.new("WarmKey", "AREA")
    ld.energy = 1600.0
    ld.size = 7.0
    lo = bpy.data.objects.new("WarmKey", ld)
    lo.location = (9.0, 0.0, 3.1)
    bpy.context.scene.collection.objects.link(lo)

    if bake_res > 0:
        bake_ao_lightmap_gpu(bake_targets, f"{car_id}_ao", res=bake_res, samples=bake_samples)

    out_path = MODELS_3D_DIR / "carriages" / f"{car_id}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    gen_tag = f"colab-cycles-{str(gpu_info['device_type']).lower()}"
    update_manifest("carriages", car_id, generated_by=gen_tag, schema_version=3)

    if is_loco and render_preview:
        preview_out = REPO_ROOT / "docs" / "images" / "colab-loco-v3-preview.png"
        render_continent_panorama_gpu(
            [preview_out],
            sky_top=(0.06, 0.10, 0.18),
            sky_mid=(0.24, 0.34, 0.48),
            sky_horizon=(0.68, 0.76, 0.84),
            samples=max(24, bake_samples // 2),
            width=1600,
            height=900,
            cam_dist=32.0,
        )

    return out_path


PREVIEW_DIR = MODELS_3D_DIR / "carriages" / "previews"
PREVIEW_WIDTH = 800
PREVIEW_HEIGHT = 450
PREVIEW_SAMPLES = 24

# 3/4 exterior camera direction (front-right, slightly elevated), derived from the
# suggested standard framing: camera (24.5, -18.5, 9.5) looking at (9.0, 0.0, 3.6).
PREVIEW_CAM_DIR = Vector((24.5 - 9.0, -18.5 - 0.0, 9.5 - 3.6)).normalized()
PREVIEW_LENS_MM = 50.0
PREVIEW_SENSOR_MM = 36.0


def _preview_mesh_objects() -> List[bpy.types.Object]:
    objs = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH" or ob.hide_render:
            continue
        if ob.name.startswith("Preview_"):
            continue
        objs.append(ob)
    return objs


def _setup_preview_world_and_lights(center: Vector) -> None:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Preview_SlateSky")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        # Cold slate-blue sky so dark gunmetal armor separates from the background.
        bg.inputs["Color"].default_value = (0.20, 0.28, 0.38, 1.0)
        bg.inputs["Strength"].default_value = 1.0
    scene.world = world

    def add_sun(name: str, from_dir: Vector, energy: float, color: tuple, angle_deg: float) -> None:
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = energy
        ld.color = color
        ld.angle = math.radians(angle_deg)  # soft shadows
        ob = bpy.data.objects.new(name, ld)
        # Sun rays travel along local -Z, so point +Z back toward the light source.
        ob.rotation_euler = from_dir.normalized().to_track_quat("Z", "Y").to_euler()
        scene.collection.objects.link(ob)

    # Soft cool key from the camera side (front-right, high).
    add_sun("Preview_KeySun", Vector((0.55, -0.75, 0.85)), 3.2, (0.86, 0.91, 1.00), 14.0)
    # Cool rim from behind-left to outline the roof, spine and prow edges.
    add_sun("Preview_RimSun", Vector((-0.70, 0.80, 0.55)), 2.6, (0.70, 0.82, 1.00), 8.0)
    # Low warm fill from the front-left so the bogies and lower armor stay readable.
    add_sun("Preview_FillSun", Vector((0.80, -0.30, 0.18)), 1.1, (1.00, 0.86, 0.70), 20.0)
    # Soft underside bounce so the glowing kinetic bogie actuators read against the chassis.
    add_sun("Preview_UnderFill", Vector((0.20, -0.60, -0.35)), 0.35, (0.80, 0.86, 1.00), 30.0)


def _frame_preview_camera(car_id: str, mins: Vector, maxs: Vector, center: Vector) -> bpy.types.Object:
    scene = bpy.context.scene
    if car_id == "loco":
        # Aim slightly forward so the wedge prow + snow-ram plow (tip X ~= 24.5) are framed heroically.
        target = Vector((11.5, center.y, max(3.6, center.z * 0.9)))
    else:
        target = Vector((9.0, 0.0, 3.6))
        # Tall roof hardware (e.g. the water car's crown melt-tank, top Z ~= 12.65) shifts the aim up.
        if maxs.z > 9.5:
            target.z = center.z

    cam_data = bpy.data.cameras.new("Preview_Camera")
    cam_data.lens = PREVIEW_LENS_MM
    cam_data.sensor_width = PREVIEW_SENSOR_MM
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.clip_start = 0.1
    cam_data.clip_end = 500.0
    cam = bpy.data.objects.new("Preview_Camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    aspect = PREVIEW_WIDTH / float(PREVIEW_HEIGHT)
    half_h = math.atan(PREVIEW_SENSOR_MM * 0.5 / PREVIEW_LENS_MM)
    half_v = math.atan(math.tan(half_h) / aspect)

    forward = -PREVIEW_CAM_DIR  # camera looks toward the target
    rot = forward.to_track_quat("-Z", "Y")
    right = rot @ Vector((1.0, 0.0, 0.0))
    up = rot @ Vector((0.0, 1.0, 0.0))

    corners = [
        Vector((x, y, z))
        for x in (mins.x, maxs.x)
        for y in (mins.y, maxs.y)
        for z in (mins.z, maxs.z)
    ]
    margin = 1.10
    dist = 1.0
    for c in corners:
        rel = c - target
        need_h = abs(rel.dot(right)) * margin / math.tan(half_h)
        need_v = abs(rel.dot(up)) * margin / math.tan(half_v)
        # Distance is measured from the target along -forward; a corner closer to the camera
        # (positive projection onto PREVIEW_CAM_DIR) needs extra distance.
        toward_cam = rel.dot(PREVIEW_CAM_DIR)
        dist = max(dist, need_h + toward_cam, need_v + toward_cam, toward_cam + 2.0)

    cam.location = target + PREVIEW_CAM_DIR * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    print(
        f"[Preview] {car_id}: camera at ({cam.location.x:.2f}, {cam.location.y:.2f}, {cam.location.z:.2f}) "
        f"-> target ({target.x:.2f}, {target.y:.2f}, {target.z:.2f}), "
        f"bounds X[{mins.x:.2f},{maxs.x:.2f}] Y[{mins.y:.2f},{maxs.y:.2f}] Z[{mins.z:.2f},{maxs.z:.2f}]",
        flush=True,
    )
    return cam


def render_carriage_preview_gpu(car_id: str) -> Path:
    """Render an 800x450 3/4 exterior preview PNG of the carriage currently in the scene."""
    scene = bpy.context.scene
    out_path = PREVIEW_DIR / f"{car_id}_preview.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    meshes = _preview_mesh_objects()
    mins, maxs, center, _size = _scene_bounds(meshes)
    _setup_preview_world_and_lights(center)
    _frame_preview_camera(car_id, mins, maxs, center)

    prev_engine = scene.render.engine
    prev_samples = scene.cycles.samples
    prev_denoise = scene.cycles.use_denoising
    prev_persistent = scene.render.use_persistent_data
    prev_device = scene.cycles.device
    prev_x, prev_y = scene.render.resolution_x, scene.render.resolution_y
    prev_pct = scene.render.resolution_percentage
    prev_path = scene.render.filepath
    prev_transparent = scene.render.film_transparent

    def _render_checked(label: str) -> bool:
        bpy.ops.render.render(write_still=True)
        black, mean = _panorama_is_black(out_path)
        print(
            f"[Preview] {car_id} {label}: {out_path.name} mean brightness {mean:.4f}"
            + (" -> BLACK frame" if black else " -> ok"),
            flush=True,
        )
        return not black

    try:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = PREVIEW_SAMPLES
        scene.render.resolution_x = PREVIEW_WIDTH
        scene.render.resolution_y = PREVIEW_HEIGHT
        scene.render.resolution_percentage = 100
        scene.render.film_transparent = False
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.filepath = str(out_path)

        # Colab T4 Cycles OptiX fix: disable denoising & persistent data (never render black).
        scene.cycles.use_denoising = False
        scene.render.use_persistent_data = False
        ok = _render_checked(f"GPU ({scene.cycles.device})")
        if not ok and scene.cycles.device != "CPU":
            scene.cycles.device = "CPU"
            ok = _render_checked("CPU fallback")
        if not ok:
            print(f"[Preview] WARNING: {car_id} preview is still black after fallback.", flush=True)
        print(f"[Preview] Wrote {out_path} ({PREVIEW_WIDTH}x{PREVIEW_HEIGHT}, {PREVIEW_SAMPLES} spp)", flush=True)
    except Exception as exc:  # never fail the GLB bake because of a preview
        print(f"[Preview] {car_id} preview skipped ({exc})", flush=True)
    finally:
        scene.render.engine = prev_engine
        scene.cycles.samples = prev_samples
        scene.cycles.use_denoising = prev_denoise
        scene.render.use_persistent_data = prev_persistent
        scene.cycles.device = prev_device
        scene.render.resolution_x, scene.render.resolution_y = prev_x, prev_y
        scene.render.resolution_percentage = prev_pct
        scene.render.filepath = prev_path
        scene.render.film_transparent = prev_transparent
    return out_path


def build_bespoke_carriage(car_id: str, spec: dict, bake_res: int, bake_samples: int) -> Path:
    """Import carriages.<car_id>_carriage and build + export models/3d/carriages/<car_id>.glb."""
    module = importlib.import_module(f"carriages.{car_id}_carriage")
    return module.build_carriage(dict(spec), bake_res=bake_res, bake_samples=bake_samples)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    parser.add_argument("--only", type=str, default="")
    parser.add_argument(
        "--render-preview",
        action="store_true",
        help="Kept for compatibility with the Colab notebook; 3/4 previews render by default.",
    )
    parser.add_argument(
        "--no-preview",
        action="store_true",
        help="Skip the 3/4 exterior preview PNG pass.",
    )
    args = parser.parse_args(parse_script_args())

    selected = [s.strip() for s in args.only.split(",") if s.strip()]
    unknown = [s for s in selected if s not in CARRIAGE_SPECS]
    if unknown:
        raise SystemExit(f"Unknown carriage id(s): {', '.join(unknown)}")

    previews: List[Path] = []
    for car_id, spec in CARRIAGE_SPECS.items():
        if selected and car_id not in selected:
            continue
        print(f"[Carriage redesign] Building bespoke Snowpiercer {car_id}...", flush=True)
        out_path = build_bespoke_carriage(
            car_id,
            spec,
            bake_res=args.bake_res,
            bake_samples=args.samples,
        )
        print(f"[Carriage redesign] Exported {out_path}", flush=True)
        if not args.no_preview:
            previews.append(render_carriage_preview_gpu(car_id))

    if previews:
        print("[Preview] 3/4 exterior previews:", flush=True)
        for p in previews:
            print(f"  - {p}", flush=True)


if __name__ == "__main__":
    main()
