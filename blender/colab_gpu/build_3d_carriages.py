"""Headless Blender CUDA/OptiX v2 builder for wider & taller Snowpiercer 3D carriages.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_3d_carriages.py -- --samples 128 --bake-res 1024
  blender -b -P blender/colab_gpu/build_3d_carriages.py -- --only loco,exec --samples 96

Matches Three.js v2 Snowpiercer spatial contract (glTF export_yup=True):
  - Length X in [0.0, 18.0]m
  - Lower deck floor top at Z=0.45m, Upper mezzanine top at Z=4.05m, Roof at Z=7.65m
  - Wall_PosZ (Three.js +Z) placed at Blender Y=-3.55m
  - Wall_NegZ (Three.js -Z) placed at Blender Y=+3.55m
  - Open 2.30m centered inter-carriage gangway portals (Y in [-1.15, +1.15]) on BOTH decks
  - Exports schema v2 ("carriageVersion": 2 in models/3d/manifest.json)
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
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

CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60m
DOOR_HALF_Y = 1.15

CARRIAGE_SPECS: Dict[str, Dict[str, object]] = {
    "security": {"color": (0.14, 0.16, 0.19), "glow": (0.72, 0.77, 0.80), "index": 0},
    "rear": {"color": (0.17, 0.14, 0.16), "glow": (0.79, 0.54, 0.48), "index": 1},
    "residential": {"color": (0.20, 0.17, 0.15), "glow": (0.94, 0.79, 0.54), "index": 2},
    "engineering": {"color": (0.17, 0.18, 0.20), "glow": (1.00, 0.82, 0.54), "index": 3},
    "industrial": {"color": (0.19, 0.16, 0.14), "glow": (0.91, 0.69, 0.48), "index": 4},
    "water": {"color": (0.13, 0.18, 0.21), "glow": (0.62, 0.83, 0.91), "index": 5},
    "agri": {"color": (0.14, 0.20, 0.14), "glow": (0.66, 0.85, 0.54), "index": 6},
    "medical": {"color": (0.15, 0.20, 0.18), "glow": (0.75, 0.89, 0.81), "index": 7},
    "exec": {"color": (0.17, 0.16, 0.14), "glow": (0.91, 0.85, 0.66), "index": 8},
    "loco": {"color": (0.19, 0.17, 0.14), "glow": (1.00, 0.72, 0.30), "index": 9},
}


def add_box(name: str, loc: tuple, size: tuple, mat: bpy.types.Material, parent=None, bevel: float = 0.0, rot: tuple = (0.0, 0.0, 0.0)):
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


def add_empty(name: str) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    return empty


def build_side_wall(name: str, y_pos: float, sgn_y: float, wall_len: float, hull_mat, trim_mat, stripe_mat, brass_mat, glass_mat) -> bpy.types.Object:
    parent = add_empty(name)
    cx = wall_len * 0.5
    add_box(f"{name}_skirt", (cx, y_pos, LOWER_Z + 0.625), (wall_len, 0.24, 1.25), hull_mat, parent, bevel=0.025)
    add_box(f"{name}_mid", (cx, y_pos, UPPER_Z - 0.16), (wall_len, 0.26, 1.38), hull_mat, parent, bevel=0.025)
    add_box(f"{name}_stripe", (cx, y_pos + sgn_y * 0.14, UPPER_Z + 0.12), (wall_len + 0.04, 0.10, 0.34), stripe_mat, parent)
    add_box(f"{name}_pin", (cx, y_pos + sgn_y * 0.15, UPPER_Z - 0.10), (wall_len + 0.04, 0.12, 0.06), brass_mat, parent)
    add_box(f"{name}_top", (cx, y_pos, ROOF_Z - 0.90), (wall_len, 0.24, 0.64), hull_mat, parent, bevel=0.02)
    eave_tilt = sgn_y * math.atan2(0.42, 0.72)
    add_box(f"{name}_eave", (cx, y_pos - sgn_y * 0.21, ROOF_Z - 0.36), (wall_len + 0.02, 0.26, 0.84), trim_mat, parent, bevel=0.02, rot=(eave_tilt, 0, 0))

    rib_count = 5 if wall_len < CAR_LEN else 6
    for i in range(rib_count + 1):
        rx = (i / rib_count) * wall_len
        rib_h = ROOF_Z - LOWER_Z - 0.68
        add_box(
            f"{name}_rib_{i}",
            (rx, y_pos + sgn_y * 0.04, LOWER_Z + rib_h * 0.5),
            (0.34, 0.36, rib_h),
            trim_mat,
            parent,
            bevel=0.02,
        )
        add_box(
            f"{name}_ribeave_{i}",
            (rx, y_pos - sgn_y * 0.18, ROOF_Z - 0.36),
            (0.34, 0.38, 0.88),
            trim_mat,
            parent,
            bevel=0.02,
            rot=(eave_tilt, 0, 0),
        )
    for idx, wz in enumerate((LOWER_Z + 1.98, UPPER_Z + 1.68)):
        add_box(f"{name}_win_{idx}", (cx, y_pos, wz), (wall_len - 0.36, 0.08, 1.42), glass_mat, parent)
    return parent


def build_carriage_scene(car_id: str, spec: dict, bake_res: int, bake_samples: int) -> Path:
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)
    is_loco = car_id == "loco"
    is_rear = car_id == "security"
    wall_len = CAR_LEN - 2.4 if is_loco else CAR_LEN

    hull_mat = make_pbr_mat(f"{car_id}_hull", spec["color"], metallic=0.68, roughness=0.52)
    inner_mat = make_pbr_mat(f"{car_id}_inner", (0.28, 0.23, 0.19), metallic=0.14, roughness=0.78)
    trim_mat = make_pbr_mat(f"{car_id}_trim", (0.10, 0.13, 0.16), metallic=0.78, roughness=0.40)
    stripe_mat = make_pbr_mat(f"{car_id}_stripe", (0.36, 0.41, 0.46), metallic=0.86, roughness=0.34)
    brass_mat = make_pbr_mat(f"{car_id}_brass", (0.78, 0.60, 0.28), metallic=0.88, roughness=0.30)
    snow_mat = make_pbr_mat(f"{car_id}_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92)
    glass_mat = make_pbr_mat(f"{car_id}_glass", (0.68, 0.84, 0.94), metallic=0.28, roughness=0.14, alpha=0.26)
    glow_mat = make_pbr_mat(f"{car_id}_glow", spec["glow"], emit=spec["glow"], emit_strength=3.0)

    bake_targets: List[bpy.types.Object] = []

    # Armored chassis + lower ice-deflector skirts
    chassis_len = CAR_LEN + 2.2 if is_loco else CAR_LEN - 0.08
    bake_targets.append(add_box("Chassis", (chassis_len * 0.5, 0.0, 0.18), (chassis_len, HALF_W * 1.98, 0.48), trim_mat, bevel=0.02))
    for sgn_y in (-1.0, 1.0):
        bake_targets.append(add_box(f"IceSkirt_{sgn_y}", (CAR_LEN * 0.5, sgn_y * (HALF_W - 0.04), 0.06), (CAR_LEN - 10.6, 0.24, 0.72), trim_mat, rot=(sgn_y * 0.18, 0, 0)))

    # Floors
    bake_targets.append(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), inner_mat))
    up_len = CAR_LEN - 0.8 if is_loco else CAR_LEN
    bake_targets.append(add_box("Upper_Deck", (up_len * 0.5, 0.0, UPPER_Z - 0.08), (up_len, HALF_W * 1.92, 0.16), inner_mat))

    # Separable walls matching MeridianScene3D smart cutaway hierarchy
    wall_pos = build_side_wall("Wall_PosZ", -HALF_W, -1.0, wall_len, hull_mat, trim_mat, stripe_mat, brass_mat, glass_mat)
    wall_neg = build_side_wall("Wall_NegZ", HALF_W, 1.0, wall_len, hull_mat, trim_mat, stripe_mat, brass_mat, glass_mat)
    bake_targets.extend([c for c in wall_pos.children if "win" not in c.name])
    bake_targets.extend([c for c in wall_neg.children if "win" not in c.name])

    # Vaulted roof crown + continuous dorsal armored mechanical spine
    roof = add_empty("Roof_Shell")
    roof_len = wall_len if is_loco else CAR_LEN + 0.16
    crown_w = (HALF_W - 0.36) * 2.0
    add_box("Roof_Slab", (roof_len * 0.5, 0.0, ROOF_Z + 0.12), (roof_len, crown_w, 0.28), trim_mat, roof, bevel=0.04)
    add_box("Roof_Spine", (roof_len * 0.5, 0.0, ROOF_Z + 0.48), (roof_len + 0.08, 2.35, 0.62), stripe_mat, roof, bevel=0.03)
    add_box("Roof_SpineCap", (roof_len * 0.5, 0.0, ROOF_Z + 0.80), (roof_len + 0.12, 2.71, 0.16), trim_mat, roof, bevel=0.02)
    for sgn_y in (-1.0, 1.0):
        add_box(f"Roof_Snow_{sgn_y}", (roof_len * 0.48, sgn_y * (HALF_W - 1.38), ROOF_Z + 0.30), (roof_len * 0.90, 1.45, 0.14), snow_mat, roof, bevel=0.03)
    bake_targets.extend(list(roof.children))

    # Double-deck bulkheads with open 2.30m doorways (Y in [-1.15, +1.15])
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
            else:
                bake_targets.append(add_box(f"Tail_{fz}", (0.0, 0.0, fz + h * 0.5), (0.24, HALF_W * 2.0, h), hull_mat))

    # Ceiling lamp strips
    for lx in (3.5, 9.0, 14.2):
        if is_loco and lx > 13.5:
            continue
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.09), glow_mat)

    # Iconic chiseled Snowpiercer wedge prow & serrated V-plow for locomotive
    if is_loco:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(CAR_LEN + 1.2, 0.0, 3.6))
        nose = bpy.context.active_object
        nose.name = "Loco_SnowpiercerProw"
        nose.scale = (7.2, HALF_W * 1.98, 7.6)
        bpy.ops.object.transform_apply(scale=True)
        for v in nose.data.vertices:
            if v.co.x > CAR_LEN + 1.2 and v.co.z > 2.2:
                v.co.x -= (v.co.z - 2.2) * 0.82
        nose.data.materials.append(hull_mat)
        bake_targets.append(nose)

        # V-plow ramming blades
        for sgn_y in (-1.0, 1.0):
            bake_targets.append(
                add_box(
                    f"Loco_Plow_{sgn_y}",
                    (CAR_LEN + 4.35, sgn_y * 1.72, 0.38),
                    (4.8, 0.32, 2.25),
                    trim_mat,
                    rot=(0.0, -0.28, sgn_y * 0.78),
                    bevel=0.04,
                )
            )
        bake_targets.append(add_box("Loco_PlowKeel", (CAR_LEN + 5.2, 0.0, 0.58), (3.4, 0.46, 2.6), stripe_mat, rot=(0, -0.32, 0)))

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
    update_manifest("carriages", car_id, generated_by=gen_tag, schema_version=2)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    parser.add_argument("--only", type=str, default="")
    args = parser.parse_args(parse_script_args())

    selected = [s.strip() for s in args.only.split(",") if s.strip()]
    for car_id, spec in CARRIAGE_SPECS.items():
        if selected and car_id not in selected:
            continue
        print(f"[Carriage v2] Building Snowpiercer {car_id}...", flush=True)
        build_carriage_scene(car_id, spec, bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
