"""Headless Blender 4.3 Cycles GPU builder for Snowpiercer sub-zero frozen environment GLBs
and transparent mid-far skyline silhouette parallax strip.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_apocalypse_assets.py -- --samples 32 --bake-res 512 --skip-panoramas
  blender -b -P blender/colab_gpu/build_apocalypse_assets.py -- --samples 32 --only-midlayer
"""
from __future__ import annotations

import argparse
import math
import random
import shutil
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector, noise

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
    reset_scene,
    update_manifest,
)

BIOMES_PUBLIC = REPO_ROOT / "public" / "assets" / "biomes"
BIOMES_ROOT = REPO_ROOT / "assets" / "biomes"


def _set_smooth(obj: bpy.types.Object, smooth: bool = False) -> None:
    if obj.type != "MESH" or not obj.data or not obj.data.polygons:
        return
    obj.data.polygons.foreach_set("use_smooth", [smooth] * len(obj.data.polygons))
    obj.data.update()


def _finalize_bm(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, smooth: bool = False) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    _set_smooth(obj, smooth)
    return obj


def _add_box(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _add_beam(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, thickness: float, depth: Optional[float] = None) -> None:
    vec = p1 - p0
    length = vec.length
    if length < 1e-4:
        return
    z_axis = vec.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_axis.z) < 0.96 else Vector((1.0, 0.0, 0.0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    scl = Matrix.Diagonal((thickness, depth if depth is not None else thickness, length, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((p0 + p1) * 0.5) @ rot @ scl)


def _add_cyl(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    radius1: float,
    radius2: float,
    height: float,
    segments: int = 10,
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius1, radius2=radius2, depth=height, matrix=xf)


def _add_icicle(bm: bmesh.types.BMesh, x: float, y: float, z_top: float, length: float, radius: float) -> None:
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=True,
        segments=5,
        radius1=0.04,
        radius2=radius,
        depth=length,
        matrix=Matrix.Translation((x, y, z_top - length * 0.5)),
    )


def _finish_asset(asset_id: str, ao_targets: List[bpy.types.Object], samples: int, bake_res: int, gpu_device: str) -> None:
    if bake_res > 0 and ao_targets:
        bake_ao_lightmap_gpu(ao_targets, f"{asset_id}_ao", res=bake_res, samples=max(16, min(32, samples)))
    export_glb(MODELS_3D_DIR / "biomes" / f"{asset_id}.glb", use_selection=False, export_animations=False)
    update_manifest("biomes", asset_id, generated_by=f"colab-cycles-{gpu_device.lower()}", schema_version=3)


# ---------------------------------------------------------------------------
# 1. Six Sub-Zero Frozen Snowpiercer Environment GLBs (zero red/orange magma)
# ---------------------------------------------------------------------------

def build_ruined_skyscraper(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    rng = random.Random(101)

    concrete = make_pbr_mat("snow_concrete", (0.20, 0.24, 0.29), metallic=0.06, roughness=0.92)
    concrete_dark = make_pbr_mat("snow_concrete_dark", (0.09, 0.11, 0.14), metallic=0.10, roughness=0.94)
    steel = make_pbr_mat("snow_rusted_steel", (0.18, 0.19, 0.22), metallic=0.72, roughness=0.64)
    snow = make_pbr_mat("snow_drift", (0.62, 0.72, 0.82), metallic=0.02, roughness=0.92)
    ice = make_pbr_mat("snow_glacier_ice", (0.34, 0.52, 0.68), metallic=0.08, roughness=0.28)

    bm_conc, bm_dark, bm_steel, bm_snow, bm_ice = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()

    base_w, base_d = 12.0, 10.5
    floors = 11
    floor_h = 3.55

    # Buried snowdrift rubble plinth at Z = 0
    _add_box(bm_dark, (0.0, 0.0, 1.0), (base_w * 1.24, base_d * 1.24, 2.0))
    _add_cyl(bm_snow, (-2.8, -1.6, 1.8), 8.2, 3.2, 3.6, segments=9)
    _add_cyl(bm_snow, (3.2, 2.0, 1.6), 7.6, 2.8, 3.2, segments=9)
    for _ in range(8):
        _add_box(
            bm_conc,
            (rng.uniform(-7.0, 7.0), rng.uniform(-6.0, 6.0), rng.uniform(0.6, 2.1)),
            (rng.uniform(1.6, 3.4), rng.uniform(1.2, 2.8), rng.uniform(0.9, 2.2)),
            (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0.0, 3.14)),
        )

    _add_box(bm_dark, (-0.3, 0.2, floors * floor_h * 0.41), (base_w * 0.70, base_d * 0.70, floors * floor_h * 0.80))

    for fl in range(floors):
        z = 1.6 + fl * floor_h
        decay = max(0.0, (fl - 5) / 5.0)
        w = base_w * (1.0 - 0.14 * decay)
        d = base_d * (1.0 - 0.12 * decay)
        shift_x = rng.uniform(-0.6, 0.6) * decay
        tilt = rng.uniform(-0.12, 0.12) * decay
        sx_w = w * (1.0 - rng.uniform(0.0, 0.34) * decay)
        sy_d = d * (1.0 - rng.uniform(0.0, 0.30) * decay)
        if fl < 9 or rng.random() > 0.2:
            _add_box(bm_conc, (shift_x, 0.0, z), (sx_w, sy_d, 0.48), (tilt, tilt * 0.6, 0.0))
            if fl >= 2:
                _add_box(bm_snow, (shift_x - 0.3, -0.3, z + 0.34), (sx_w * 0.90, sy_d * 0.86, 0.24), (tilt, tilt * 0.5, 0.0))
        for sx in (-1, 1):
            for sy in (-1, 1):
                if fl >= 8 and sx == 1 and sy == -1:
                    continue
                if fl >= 9 and sx == 1:
                    continue
                _add_box(bm_conc, (sx * w * 0.46, sy * d * 0.46, z + floor_h * 0.5), (1.45, 1.45, floor_h))
                if fl < 8 or rng.random() > 0.45:
                    _add_box(bm_conc, (0.0, sy * d * 0.46, z + 0.75), (w * 0.88, 0.55, 1.05))
                if fl < 7 or rng.random() > 0.5:
                    _add_box(bm_conc, (sx * w * 0.46, 0.0, z + 0.75), (0.55, d * 0.88, 1.05))
        # Hanging icicle curtains along shattered upper slabs
        if fl in (3, 5, 7, 8):
            for _ in range(4):
                _add_icicle(bm_ice, rng.uniform(-w * 0.42, w * 0.42), -d * 0.48, z - 0.15, rng.uniform(1.1, 2.8), rng.uniform(0.18, 0.36))

    # Frosted steel rebar & broken rooftop antenna spire
    for _ in range(18):
        rx = rng.uniform(-base_w * 0.42, base_w * 0.32)
        ry = rng.uniform(-base_d * 0.40, base_d * 0.40)
        z0 = rng.uniform(24.0, 34.0)
        _add_beam(bm_steel, Vector((rx, ry, z0)), Vector((rx + rng.uniform(-2.0, 2.4), ry + rng.uniform(-1.6, 1.6), z0 + rng.uniform(3.2, 8.8))), rng.uniform(0.14, 0.25))
    _add_box(bm_dark, (-2.6, 1.6, 36.8), (3.8, 3.6, 9.6), (0.04, 0.08, 0.03))
    _add_box(bm_snow, (-2.6, 1.6, 41.7), (4.0, 3.8, 0.55), (0.04, 0.08, 0.03))

    objs = [
        _finalize_bm("sky_concrete", bm_conc, concrete),
        _finalize_bm("sky_core_dark", bm_dark, concrete_dark),
        _finalize_bm("sky_rebar", bm_steel, steel),
        _finalize_bm("sky_snow", bm_snow, snow, smooth=True),
        _finalize_bm("sky_icicles", bm_ice, ice),
    ]
    _finish_asset("apoc_ruined_skyscraper", objs, samples, bake_res, str(gpu["device_type"]))


def build_broken_overpass(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    rng = random.Random(202)

    concrete = make_pbr_mat("overpass_concrete", (0.22, 0.26, 0.30), metallic=0.05, roughness=0.92)
    asphalt = make_pbr_mat("overpass_asphalt", (0.09, 0.11, 0.14), metallic=0.08, roughness=0.94)
    steel = make_pbr_mat("overpass_steel", (0.20, 0.21, 0.24), metallic=0.68, roughness=0.72)
    snow = make_pbr_mat("overpass_snow", (0.62, 0.72, 0.82), metallic=0.02, roughness=0.92)
    ice = make_pbr_mat("overpass_ice", (0.34, 0.52, 0.68), metallic=0.08, roughness=0.28)

    bm_conc, bm_asp, bm_steel, bm_snow, bm_ice = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()

    for px in (-8.5, 4.0):
        _add_box(bm_conc, (px, 0.0, 1.1), (4.2, 6.2, 2.2))
        _add_box(bm_conc, (px, -1.8, 6.2), (2.2, 2.0, 10.6))
        _add_box(bm_conc, (px, 1.8, 6.2), (2.2, 2.0, 10.6))
        _add_box(bm_conc, (px, 0.0, 11.4), (2.9, 9.2, 1.6))
    _add_box(bm_conc, (-7.8, 0.0, 12.6), (17.5, 9.6, 1.25), (0.0, 0.06, 0.0))
    _add_box(bm_asp, (-7.8, 0.0, 13.28), (17.0, 8.2, 0.26), (0.0, 0.06, 0.0))
    _add_box(bm_snow, (-7.8, 0.0, 13.52), (16.8, 8.0, 0.42), (0.0, 0.06, 0.0))
    for sy in (-4.4, 4.4):
        _add_box(bm_conc, (-9.0, sy, 13.65), (12.8, 0.55, 0.95), (0.0, 0.06, 0.0))
        for ix in (-14.0, -9.5, -5.0, -1.0):
            _add_icicle(bm_ice, ix, sy * 1.06, 12.1, rng.uniform(1.4, 3.2), rng.uniform(0.20, 0.36))

    _add_box(bm_conc, (10.5, 0.3, 6.6), (16.5, 9.2, 1.2), (0.08, 0.62, -0.05))
    _add_box(bm_snow, (10.5, 0.3, 7.32), (15.6, 8.0, 0.36), (0.08, 0.62, -0.05))
    _add_cyl(bm_snow, (15.2, 0.0, 1.4), 7.2, 2.2, 3.0, segments=8)

    for _ in range(14):
        ry = rng.uniform(-3.8, 3.8)
        _add_beam(bm_steel, Vector((0.8, ry, 12.2)), Vector((rng.uniform(2.6, 5.2), ry + rng.uniform(-0.6, 0.6), rng.uniform(6.4, 10.6))), rng.uniform(0.08, 0.16))

    for (vx, vy, vz, vrot) in ((-10.5, 1.2, 14.1, (0.04, 0.06, 0.35)), (13.8, -2.6, 0.95, (0.18, -0.22, 1.15))):
        _add_box(bm_steel, (vx, vy, vz), (4.4, 1.9, 1.0), vrot)
        _add_box(bm_snow, (vx, vy, vz + 0.56), (4.0, 1.8, 0.25), vrot)
        _add_box(bm_steel, (vx - 0.3, vy, vz + 0.72), (2.2, 1.65, 0.72), vrot)

    objs = [
        _finalize_bm("overpass_concrete", bm_conc, concrete),
        _finalize_bm("overpass_asphalt", bm_asp, asphalt),
        _finalize_bm("overpass_steel", bm_steel, steel),
        _finalize_bm("overpass_snow", bm_snow, snow, smooth=True),
        _finalize_bm("overpass_ice", bm_ice, ice),
    ]
    _finish_asset("apoc_broken_overpass", objs, samples, bake_res, str(gpu["device_type"]))


def build_volcanic_crag(samples: int, bake_res: int) -> None:
    """Jagged dark rock-and-glacier ice crag (retaining asset ID apoc_volcanic_crag for manifest compatibility)."""
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    rock = make_pbr_mat("crag_frozen_rock", (0.11, 0.14, 0.19), metallic=0.14, roughness=0.92)
    snow = make_pbr_mat("crag_snow_cap", (0.62, 0.72, 0.82), metallic=0.02, roughness=0.92)
    ice = make_pbr_mat("crag_glacier_vein", (0.32, 0.54, 0.72), metallic=0.10, roughness=0.24)

    bm_rock, bm_snow, bm_ice = bmesh.new(), bmesh.new(), bmesh.new()

    for sx, sy, r1, r2, h, seed in (
        (0.0, 0.0, 12.5, 2.1, 30.0, 1.2),
        (-7.2, 2.8, 8.8, 1.8, 21.5, 3.4),
        (6.8, -3.0, 8.4, 1.6, 19.0, 5.7),
    ):
        res = bmesh.ops.create_cone(
            bm_rock, cap_ends=True, cap_tris=True, segments=18, radius1=r1, radius2=r2, depth=h, matrix=Matrix.Translation((sx, sy, h * 0.5))
        )
        for v in res["verts"]:
            p = Vector((v.co.x * 0.11 + seed, v.co.y * 0.11, v.co.z * 0.09))
            n = noise.noise(p)
            n2 = noise.noise(p * 2.3 + Vector((4.1, 2.3, 1.7)))
            if v.co.z > 0.6:
                radial = Vector((v.co.x - sx, v.co.y - sy, 0.0))
                if radial.length > 0.01:
                    radial.normalize()
                    v.co.x += radial.x * (n * 2.8 + n2 * 1.1)
                    v.co.y += radial.y * (n * 2.8 + n2 * 1.1)
                v.co.z += n2 * 1.8
            else:
                v.co.z = 0.0
        _add_cyl(bm_snow, (sx, sy, h * 0.72), r1 * 0.36, r2 * 0.88, h * 0.32, segments=12)

    for p0, p1, thick in (
        (Vector((-4.2, -7.8, 0.5)), Vector((-0.6, -3.4, 15.8)), 0.75),
        (Vector((3.8, -6.9, 0.4)), Vector((1.2, -3.8, 12.6)), 0.65),
        (Vector((-8.4, -2.0, 0.4)), Vector((-5.6, -1.6, 10.5)), 0.62),
    ):
        _add_beam(bm_ice, p0, p1, thick, thick * 0.72)

    objs = [
        _finalize_bm("crag_rock", bm_rock, rock),
        _finalize_bm("crag_snow", bm_snow, snow),
        _finalize_bm("crag_ice", bm_ice, ice),
    ]
    _finish_asset("apoc_volcanic_crag", objs, samples, bake_res, str(gpu["device_type"]))


def build_wrecked_ship(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    hull_rust = make_pbr_mat("ship_iced_rust", (0.20, 0.17, 0.16), metallic=0.62, roughness=0.76)
    hull_dark = make_pbr_mat("ship_hull_dark", (0.09, 0.12, 0.15), metallic=0.72, roughness=0.64)
    super_mat = make_pbr_mat("ship_super", (0.36, 0.42, 0.48), metallic=0.32, roughness=0.80)
    snow = make_pbr_mat("ship_snow", (0.64, 0.74, 0.84), metallic=0.02, roughness=0.92)
    ice = make_pbr_mat("ship_ice", (0.36, 0.54, 0.70), metallic=0.08, roughness=0.28)

    bm_rust, bm_dark, bm_sup, bm_snow, bm_ice = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()

    stern_rot = (0.24, -0.06, 0.05)
    _add_box(bm_rust, (-8.5, 0.0, 3.8), (16.5, 7.6, 6.2), stern_rot)
    _add_box(bm_dark, (-8.5, 0.0, 6.6), (16.2, 7.2, 0.9), stern_rot)
    _add_box(bm_snow, (-8.5, -0.2, 7.15), (15.8, 6.8, 0.45), stern_rot)
    _add_box(bm_sup, (-11.8, -0.3, 9.8), (5.8, 6.2, 5.8), stern_rot)
    _add_box(bm_dark, (-11.8, -0.4, 12.1), (6.1, 6.4, 0.75), stern_rot)
    _add_box(bm_snow, (-11.8, -0.5, 12.55), (6.0, 6.2, 0.40), stern_rot)
    _add_cyl(bm_rust, (-14.2, -0.7, 13.8), 1.45, 1.15, 5.6, segments=10, rot=(0.24, -0.22, 0.0))

    for rx in (-0.8, 0.4, 1.6):
        for sy in (-3.2, 3.2):
            _add_beam(bm_dark, Vector((rx, sy, 1.0)), Vector((rx + 0.3, sy * 0.95, 6.8)), 0.32)

    bow_rot = (-0.26, 0.14, -0.14)
    _add_box(bm_rust, (10.2, 1.1, 3.6), (15.0, 7.2, 6.0), bow_rot)
    _add_box(bm_snow, (10.2, 1.2, 6.7), (14.4, 6.8, 0.42), bow_rot)
    _add_cyl(bm_rust, (19.0, -0.2, 4.4), 3.6, 0.35, 6.8, segments=4, rot=(0.0, math.pi * 0.5 - 0.18, -0.14))
    _add_box(bm_dark, (5.8, 1.4, 7.4), (1.8, 1.8, 3.4), bow_rot)
    _add_beam(bm_dark, Vector((5.8, 1.4, 8.8)), Vector((14.4, 3.8, 15.6)), 0.48)
    _add_beam(bm_dark, Vector((5.8, 1.4, 8.8)), Vector((10.8, -0.8, 14.0)), 0.24)

    for ix, iy, sx, sy, sh in ((-13.5, 4.2, 7.0, 4.2, 4.2), (-2.0, -4.4, 8.4, 4.6, 4.8), (8.0, 4.6, 8.8, 4.6, 4.2), (15.5, -3.5, 6.6, 4.0, 3.6)):
        _add_cyl(bm_ice, (ix, iy, sh * 0.5), sx * 0.55, sy * 0.22, sh, segments=6, rot=(0.08, -0.1, 0.3))

    objs = [
        _finalize_bm("ship_rust", bm_rust, hull_rust),
        _finalize_bm("ship_dark", bm_dark, hull_dark),
        _finalize_bm("ship_super", bm_sup, super_mat),
        _finalize_bm("ship_snow", bm_snow, snow, smooth=True),
        _finalize_bm("ship_ice", bm_ice, ice),
    ]
    _finish_asset("apoc_wrecked_ship", objs, samples, bake_res, str(gpu["device_type"]))


def build_bridge_pylon(samples: int, bake_res: int) -> None:
    """Monumental frosted concrete-and-steel suspension bridge portal tower.
    Clearance contract: inner |Y_blender| >= 6.0m, overhead beam Z_blender >= 14.5m.
    """
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    steel = make_pbr_mat("pylon_frosted_steel", (0.20, 0.24, 0.28), metallic=0.72, roughness=0.60)
    steel_dark = make_pbr_mat("pylon_steel_dark", (0.10, 0.12, 0.15), metallic=0.76, roughness=0.58)
    frost = make_pbr_mat("pylon_frost", (0.64, 0.74, 0.84), metallic=0.04, roughness=0.90)
    ice = make_pbr_mat("pylon_icicles", (0.34, 0.54, 0.70), metallic=0.08, roughness=0.26)
    beacon = make_pbr_mat("pylon_ice_beacon", (0.95, 0.78, 0.42), metallic=0.0, roughness=0.2, emit=(1.0, 0.74, 0.30), emit_strength=9.5)

    bm_steel, bm_dark, bm_frost, bm_ice, bm_beacon = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()

    leg_y = 7.8
    tower_h = 34.0

    for sy in (-1, 1):
        py = sy * leg_y
        _add_box(bm_dark, (0.0, py, -1.0), (4.8, 3.4, 3.6))
        _add_box(bm_steel, (0.0, py, 16.5), (3.4, 2.5, 33.0))
        for hz, bw, bd in ((8.0, 4.1, 2.9), (19.0, 3.8, 2.7), (28.5, 3.5, 2.5)):
            _add_box(bm_dark, (0.0, py, hz), (bw, bd, 1.4))
            _add_box(bm_frost, (0.0, py, hz + 0.84), (bw * 1.04, bd * 1.04, 0.32))
        for bz in (2.0, 9.0, 16.0, 23.0):
            _add_beam(bm_dark, Vector((-1.4, py + sy * 1.25, bz)), Vector((1.4, py + sy * 1.25, bz + 7.0)), 0.34)
            _add_beam(bm_dark, Vector((1.4, py + sy * 1.25, bz)), Vector((-1.4, py + sy * 1.25, bz + 7.0)), 0.34)
        _add_cyl(bm_dark, (0.0, py, tower_h + 2.6), 1.35, 0.16, 5.2, segments=4, rot=(0.0, 0.0, math.pi * 0.25))
        _add_cyl(bm_beacon, (0.0, py, tower_h + 5.6), 0.45, 0.45, 0.72, segments=10)
        for sx in (-1, 1):
            p_top = Vector((sx * 1.3, py, tower_h - 1.5))
            p_mid = Vector((sx * 9.5, py + sy * 0.6, tower_h - 7.8))
            p_end = Vector((sx * 17.5, py + sy * 1.2, tower_h - 16.5))
            _add_beam(bm_dark, p_top, p_mid, 0.32)
            _add_beam(bm_dark, p_mid, p_end, 0.24)

    for bz, bh in ((16.8, 2.2), (25.5, 1.9), (32.2, 2.4)):
        _add_box(bm_steel, (0.0, 0.0, bz), (2.6, leg_y * 2.0 + 1.2, bh))
        _add_box(bm_frost, (0.0, 0.0, bz + bh * 0.5 + 0.20), (2.8, leg_y * 2.0 + 1.4, 0.34))
        for iy in (-5.2, -2.0, 2.0, 5.2):
            _add_icicle(bm_ice, 0.0, iy, bz - bh * 0.5, 2.2, 0.26)

    _add_beam(bm_dark, Vector((0.0, -leg_y + 1.2, 17.8)), Vector((0.0, leg_y - 1.2, 24.6)), 0.44)
    _add_beam(bm_dark, Vector((0.0, leg_y - 1.2, 17.8)), Vector((0.0, -leg_y + 1.2, 24.6)), 0.44)
    _add_beam(bm_dark, Vector((0.0, -leg_y + 1.2, 26.4)), Vector((0.0, leg_y - 1.2, 31.2)), 0.42)
    _add_beam(bm_dark, Vector((0.0, leg_y - 1.2, 26.4)), Vector((0.0, -leg_y + 1.2, 31.2)), 0.42)

    objs = [
        _finalize_bm("pylon_steel", bm_steel, steel),
        _finalize_bm("pylon_dark", bm_dark, steel_dark),
        _finalize_bm("pylon_frost", bm_frost, frost),
        _finalize_bm("pylon_icicles", bm_ice, ice),
    ]
    _finalize_bm("pylon_beacons", bm_beacon, beacon)
    _finish_asset("apoc_bridge_pylon", objs, samples, bake_res, str(gpu["device_type"]))


def build_tunnel_arch(samples: int, bake_res: int) -> None:
    """Snow-crusted concrete & riveted-steel avalanche shed / rock tunnel rib arch.
    Clearance contract: inner |Y_blender| >= 5.7m, inner ceiling Z_blender >= 11.2m.
    """
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    concrete = make_pbr_mat("tunnel_concrete", (0.18, 0.21, 0.25), metallic=0.06, roughness=0.92)
    steel = make_pbr_mat("tunnel_steel", (0.11, 0.13, 0.16), metallic=0.72, roughness=0.60)
    snow = make_pbr_mat("tunnel_snow_crust", (0.62, 0.72, 0.82), metallic=0.02, roughness=0.92)
    ice = make_pbr_mat("tunnel_icicles", (0.34, 0.54, 0.70), metallic=0.08, roughness=0.25)
    lamp = make_pbr_mat("tunnel_amber_lamp", (1.0, 0.68, 0.22), metallic=0.0, roughness=0.2, emit=(1.0, 0.62, 0.16), emit_strength=9.5)

    bm_conc, bm_steel, bm_snow, bm_ice, bm_lamp = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()

    inner_y = 6.3
    wall_top_z = 8.4
    arch_crown_z = 12.6
    depth_x = 12.4

    for sy in (-1, 1):
        _add_box(bm_conc, (0.0, sy * (inner_y + 1.25), wall_top_z * 0.5 - 0.5), (depth_x, 2.5, wall_top_z + 1.4))
        for rx in (-4.4, 0.0, 4.4):
            _add_box(bm_steel, (rx, sy * (inner_y + 0.15), wall_top_z * 0.5), (0.65, 0.55, wall_top_z))
            _add_box(bm_conc, (rx, sy * (inner_y + 2.65), wall_top_z * 0.42), (1.0, 1.5, wall_top_z * 0.85), (sy * 0.14, 0.0, 0.0))

    segs = 12
    ry = inner_y + 1.15
    rz = arch_crown_z - wall_top_z
    pts = [Vector((0.0, math.cos(math.pi * i / segs) * ry, wall_top_z + math.sin(math.pi * i / segs) * rz)) for i in range(segs + 1)]
    for i in range(segs):
        p0, p1 = pts[i], pts[i + 1]
        _add_beam(bm_conc, p0, p1, depth_x * 0.96, 1.42)
        _add_beam(bm_snow, p0 + Vector((0.0, 0.0, 0.86)), p1 + Vector((0.0, 0.0, 0.86)), depth_x * 0.98, 0.52)
        for rx in (-4.4, 0.0, 4.4):
            _add_beam(bm_steel, Vector((rx, p0.y * 0.94, p0.z - 0.55)), Vector((rx, p1.y * 0.94, p1.z - 0.55)), 0.55, 0.48)
        if 3 <= i <= 8:
            _add_icicle(bm_ice, depth_x * 0.46, p0.y * 0.96, p0.z - 0.25, 1.35, 0.22)
            _add_icicle(bm_ice, -depth_x * 0.46, p0.y * 0.96, p0.z - 0.25, 1.25, 0.20)

    for sy in (-1, 1):
        _add_box(bm_lamp, (0.0, sy * (inner_y - 0.15), 7.6), (1.3, 0.26, 0.44))

    objs = [
        _finalize_bm("tunnel_concrete", bm_conc, concrete),
        _finalize_bm("tunnel_steel", bm_steel, steel),
        _finalize_bm("tunnel_snow", bm_snow, snow, smooth=True),
        _finalize_bm("tunnel_icicles", bm_ice, ice),
    ]
    _finalize_bm("tunnel_lamps", bm_lamp, lamp)
    _finish_asset("apoc_tunnel_arch", objs, samples, bake_res, str(gpu["device_type"]))


# ---------------------------------------------------------------------------
# 2. Cold Steel-Slate Transparent Mid-Far Parallax Silhouette Strip
# ---------------------------------------------------------------------------

def _add_mountain_ridge(name: str, y_dist: float, width: float, base_h: float, peak_h: float, seed: int, mat: bpy.types.Material, segs_x: int = 112) -> bpy.types.Object:
    bm = bmesh.new()
    vb, vt = [], []
    for i in range(segs_x + 1):
        u = i / segs_x
        x = (u - 0.5) * width
        ang = u * math.pi * 2.0
        n1 = noise.noise(Vector((math.cos(ang) * 2.2 + seed * 0.3, math.sin(ang) * 2.2, seed * 0.1)))
        n2 = noise.noise(Vector((math.cos(ang) * 6.5 + seed * 0.7, math.sin(ang) * 6.5, 1.9)))
        h = base_h + peak_h * max(0.08, 0.42 + n1 * 0.52 + n2 * 0.28)
        vb.append(bm.verts.new((x, y_dist, -8.0)))
        vt.append(bm.verts.new((x, y_dist + n2 * 8.0, h)))
    for i in range(segs_x):
        bm.faces.new([vb[i], vb[i + 1], vt[i + 1], vt[i]])
    return _finalize_bm(name, bm, mat, smooth=False)


def render_midlayer_parallax(samples: int) -> None:
    """Transparent RGBA mid-far Snowpiercer silhouette strip (1600x512) of jagged glacier ridges,
    frozen skyscrapers, tilted harbor cranes, and snowed-in transmission towers (zero orange glow).
    """
    reset_scene()
    configure_cycles_gpu(samples=samples)
    rng = random.Random(777)

    world = bpy.data.worlds.new("SnowMidlayerWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.20, 0.26, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    sil_mat = make_pbr_mat("mid_slate", (0.06, 0.09, 0.13), metallic=0.28, roughness=0.88)
    steel_mat = make_pbr_mat("mid_steel", (0.11, 0.15, 0.20), metallic=0.62, roughness=0.72)
    snow_mat = make_pbr_mat("mid_snow_rim", (0.48, 0.58, 0.68), metallic=0.04, roughness=0.92)

    _add_mountain_ridge("midlayer_base", 120.0, 280.0, 0.0, 18.0, 91, sil_mat, segs_x=112)
    _add_mountain_ridge("midlayer_far", 128.0, 280.0, 2.5, 25.0, 143, steel_mat, segs_x=96)

    bm_sil, bm_steel, bm_snow = bmesh.new(), bmesh.new(), bmesh.new()
    x = -124.0
    while x < 124.0:
        roll = rng.random()
        if roll < 0.24:
            x += rng.uniform(7.0, 15.0)
            continue
        elif roll < 0.58:
            w = rng.uniform(5.8, 13.0)
            h = rng.uniform(10.0, 28.0)
            tilt = rng.uniform(-0.07, 0.07)
            _add_box(bm_sil, (x, 112.0, h * 0.5 - 2.0), (w, 3.0, h), (0.0, tilt, 0.0))
            _add_box(bm_snow, (x, 112.0, h - 1.7), (w * 1.03, 3.1, 0.85), (0.0, tilt, 0.0))
            if rng.random() > 0.42:
                sh = rng.uniform(3.5, 8.5)
                _add_box(bm_sil, (x + rng.uniform(-w * 0.22, w * 0.22), 112.0, h + sh * 0.35 - 2.0), (w * 0.48, 3.0, sh))
            x += w + rng.uniform(1.8, 6.5)
        elif roll < 0.78:
            h = rng.uniform(15.0, 26.0)
            _add_box(bm_steel, (x, 114.0, h * 0.5 - 2.0), (1.8, 1.8, h))
            for fz in (0.70, 0.88):
                _add_box(bm_steel, (x, 114.0, h * fz - 2.0), (9.5, 1.0, 0.85))
            x += rng.uniform(7.0, 13.0)
        else:
            h = rng.uniform(13.0, 23.0)
            _add_box(bm_steel, (x, 114.0, h * 0.5 - 2.0), (2.2, 2.0, h))
            _add_beam(bm_steel, Vector((x, 114.0, h - 2.8)), Vector((x + rng.uniform(-9.0, 9.0), 114.0, h + rng.uniform(-2.0, 4.0))), 0.78)
            x += rng.uniform(7.5, 14.0)

    _finalize_bm("mid_towers", bm_sil, sil_mat)
    _finalize_bm("mid_cranes", bm_steel, steel_mat)
    _finalize_bm("mid_snow_rims", bm_snow, snow_mat)

    bpy.ops.object.light_add(type="SUN", location=(0.0, 40.0, 48.0))
    sun = bpy.context.active_object
    sun.data.energy = 2.0
    sun.data.color = (0.80, 0.90, 1.0)
    sun.rotation_euler = (1.26, 0.0, 0.0)

    bpy.ops.object.camera_add(location=(0.0, 0.0, 24.0))
    cam = bpy.context.active_object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 250.0
    cam.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.use_persistent_data = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    primary = BIOMES_PUBLIC / "apoc-midlayer.png"
    primary.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(primary)
    bpy.ops.render.render(write_still=True)

    img = bpy.data.images.load(str(primary), check_existing=False)
    try:
        px = img.pixels[:]
        n = len(px) // 4
        step = max(1, n // 30000)
        opaque = sum(1 for i in range(0, n, step) if px[i * 4 + 3] > 0.2)
        mean_rgb = sum(px[i * 4] + px[i * 4 + 1] + px[i * 4 + 2] for i in range(0, n, step) if px[i * 4 + 3] > 0.2) / max(1, opaque * 3)
        print(f"[Midlayer] opaque={opaque}, mean_rgb={mean_rgb:.4f}", flush=True)
    finally:
        bpy.data.images.remove(img)

    BIOMES_ROOT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(primary, BIOMES_ROOT / "apoc-midlayer.png")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Snowpiercer sub-zero environment GLBs & midlayer strip on Colab")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--skip-glbs", action="store_true")
    parser.add_argument("--skip-panoramas", action="store_true")
    parser.add_argument("--only-midlayer", action="store_true")
    args = parser.parse_args(parse_script_args())

    if args.only_midlayer:
        print("[Snowpiercer] === Rendering cold steel-slate apoc-midlayer.png (1600x512 RGBA) ===", flush=True)
        render_midlayer_parallax(args.samples)
        return

    if not args.skip_glbs:
        print("[Snowpiercer] === Building 6 frozen sub-zero environment GLBs ===", flush=True)
        build_ruined_skyscraper(args.samples, args.bake_res)
        build_broken_overpass(args.samples, args.bake_res)
        build_volcanic_crag(args.samples, args.bake_res)
        build_wrecked_ship(args.samples, args.bake_res)
        build_bridge_pylon(args.samples, args.bake_res)
        build_tunnel_arch(args.samples, args.bake_res)

    if not args.skip_panoramas:
        render_midlayer_parallax(args.samples)

    print("[Snowpiercer] All frozen environment assets completed.", flush=True)


if __name__ == "__main__":
    main()
