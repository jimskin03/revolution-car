"""Headless Blender CUDA/OptiX 3D biome landmark builder for The Last Meridian.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_3d_biomes.py -- --samples 64
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import List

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


def build_pine_cluster(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    bark = make_pbr_mat("pine_bark", (0.24, 0.17, 0.12), roughness=0.92)
    needles = make_pbr_mat("pine_needles", (0.12, 0.22, 0.18), roughness=0.88)
    snow = make_pbr_mat("pine_snow", (0.86, 0.91, 0.95), roughness=0.90)
    rng = random.Random(42)
    objs: List[bpy.types.Object] = []
    for i in range(4):
        ox, oy = (rng.uniform(-2.2, 2.2), rng.uniform(-2.2, 2.2))
        h = rng.uniform(5.0, 9.2)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.28, depth=h * 0.3, location=(ox, oy, h * 0.15))
        tr = bpy.context.active_object
        tr.data.materials.append(bark)
        objs.append(tr)
        for tier in range(3):
            z = h * (0.38 + tier * 0.22)
            r = (2.1 - tier * 0.48) * (h / 7.5)
            bpy.ops.mesh.primitive_cone_add(vertices=9, radius1=r, radius2=0.1, depth=h * 0.38, location=(ox, oy, z))
            cn = bpy.context.active_object
            cn.data.materials.append(needles)
            objs.append(cn)
            bpy.ops.mesh.primitive_cone_add(vertices=9, radius1=r * 0.72, radius2=0.05, depth=h * 0.15, location=(ox, oy, z + h * 0.12))
            sc = bpy.context.active_object
            sc.data.materials.append(snow)
            objs.append(sc)
    if bake_res > 0:
        bake_ao_lightmap_gpu(objs, "pine_cluster_ao", res=bake_res, samples=max(24, samples // 2))
    export_glb(MODELS_3D_DIR / "biomes" / "pine_cluster.glb", export_animations=False)
    update_manifest("biomes", "pine_cluster", generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}")


def build_alpine_peak(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    rock = make_pbr_mat("peak_rock", (0.28, 0.35, 0.40), roughness=0.90)
    snow = make_pbr_mat("peak_snow", (0.88, 0.92, 0.96), roughness=0.88)
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=14.0, radius2=0.6, depth=28.0, location=(0, 0, 14.0))
    peak = bpy.context.active_object
    rng = random.Random(7)
    for v in peak.data.vertices:
        if v.co.z < 26.0 and v.co.z > 0.5:
            v.co.x *= rng.uniform(0.76, 1.24)
            v.co.y *= rng.uniform(0.76, 1.24)
    peak.data.materials.append(rock)
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=6.5, radius2=0.3, depth=10.5, location=(0, 0, 23.0))
    cap = bpy.context.active_object
    cap.data.materials.append(snow)
    if bake_res > 0:
        bake_ao_lightmap_gpu([peak, cap], "alpine_peak_ao", res=bake_res, samples=max(24, samples // 2))
    export_glb(MODELS_3D_DIR / "biomes" / "alpine_peak.glb", export_animations=False)
    update_manifest("biomes", "alpine_peak", generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}")


def build_ruined_tower(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    conc = make_pbr_mat("ruin_conc", (0.26, 0.27, 0.28), roughness=0.92)
    rust = make_pbr_mat("ruin_rust", (0.34, 0.22, 0.16), roughness=0.84, metallic=0.35)
    objs: List[bpy.types.Object] = []
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 9.0))
    tower = bpy.context.active_object
    tower.scale = (5.2, 4.4, 18.0)
    bpy.ops.object.transform_apply(scale=True)
    tower.rotation_euler = (0.04, 0.08, 0.12)
    tower.data.materials.append(conc)
    objs.append(tower)
    for sx in (-1.6, 1.6):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.42, depth=5.5, location=(sx, 0, 19.5))
        pipe = bpy.context.active_object
        pipe.data.materials.append(rust)
        objs.append(pipe)
    if bake_res > 0:
        bake_ao_lightmap_gpu(objs, "ruined_tower_ao", res=bake_res, samples=max(24, samples // 2))
    export_glb(MODELS_3D_DIR / "biomes" / "ruined_tower.glb", export_animations=False)
    update_manifest("biomes", "ruined_tower", generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}")


def build_ice_spire(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    ice = make_pbr_mat("spire_ice", (0.55, 0.84, 0.94), roughness=0.18, metallic=0.15, alpha=0.84)
    objs: List[bpy.types.Object] = []
    for ox, oy, h, r, rot in ((0, 0, 12.0, 2.2, 0.12), (2.1, 0.8, 7.2, 1.4, -0.22), (-1.8, -0.6, 6.4, 1.3, 0.25)):
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=r, radius2=0.12, depth=h, location=(ox, oy, h * 0.48))
        sp = bpy.context.active_object
        sp.rotation_euler = (rot * 0.5, rot, 0.0)
        sp.data.materials.append(ice)
        objs.append(sp)
    if bake_res > 0:
        bake_ao_lightmap_gpu(objs, "ice_spire_ao", res=bake_res, samples=max(24, samples // 2))
    export_glb(MODELS_3D_DIR / "biomes" / "ice_spire.glb", export_animations=False)
    update_manifest("biomes", "ice_spire", generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--bake-res", type=int, default=512)
    args = parser.parse_args(parse_script_args())

    build_pine_cluster(args.samples, args.bake_res)
    build_alpine_peak(args.samples, args.bake_res)
    build_ruined_tower(args.samples, args.bake_res)
    build_ice_spire(args.samples, args.bake_res)


if __name__ == "__main__":
    main()
