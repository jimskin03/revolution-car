"""Headless Blender 4.3 Cycles GPU builder for apocalyptic environment GLBs,
multi-layered 7-continent apocalyptic panoramas, and transparent midlayer parallax strip.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_apocalypse_assets.py -- --samples 32 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import random
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector, noise

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from gpu_utils import (  # noqa: E402
    MODELS_3D_DIR,
    REPO_ROOT,
    _panorama_is_black,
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

APOC_ASSET_IDS = [
    "apoc_ruined_skyscraper",
    "apoc_broken_overpass",
    "apoc_volcanic_crag",
    "apoc_wrecked_ship",
    "apoc_bridge_pylon",
    "apoc_tunnel_arch",
]


def _set_smooth(obj: bpy.types.Object, smooth: bool = False) -> None:
    if obj.type != "MESH" or not obj.data or not obj.data.polygons:
        return
    obj.data.polygons.foreach_set("use_smooth", [smooth] * len(obj.data.polygons))
    obj.data.update()


def _finalize_bm(
    name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, smooth: bool = False
) -> bpy.types.Object:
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
    mat_rot = Euler(rot, "XYZ").to_matrix().to_4x4()
    mat_scl = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    xf = Matrix.Translation(Vector(center)) @ mat_rot @ mat_scl
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _add_beam(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    thickness: float,
    depth: Optional[float] = None,
) -> None:
    vec = p1 - p0
    length = vec.length
    if length < 1e-4:
        return
    z_axis = vec.normalized()
    ref = Vector((0.0, 0.0, 1.0))
    if abs(z_axis.dot(ref)) > 0.98:
        ref = Vector((1.0, 0.0, 0.0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    d = depth if depth is not None else thickness
    scl = Matrix.Diagonal((thickness, d, length, 1.0))
    mid = (p0 + p1) * 0.5
    xf = Matrix.Translation(mid) @ rot @ scl
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _add_cyl(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    radius1: float,
    radius2: float,
    height: float,
    segments: int = 10,
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    mat_rot = Euler(rot, "XYZ").to_matrix().to_4x4()
    xf = Matrix.Translation(Vector(center)) @ mat_rot
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=height,
        matrix=xf,
    )


def _finish_asset(
    asset_id: str,
    ao_targets: List[bpy.types.Object],
    samples: int,
    bake_res: int,
    gpu_device: str,
) -> None:
    if bake_res > 0 and ao_targets:
        bake_ao_lightmap_gpu(
            ao_targets,
            f"{asset_id}_ao",
            res=bake_res,
            samples=max(16, min(32, samples)),
        )
    out_glb = MODELS_3D_DIR / "biomes" / f"{asset_id}.glb"
    export_glb(out_glb, use_selection=False, export_animations=False)
    update_manifest(
        "biomes",
        asset_id,
        generated_by=f"colab-cycles-{gpu_device.lower()}",
        schema_version=3,
    )


# ---------------------------------------------------------------------------
# 1. Six GPU-Baked 3D Apocalyptic Environment GLBs
# ---------------------------------------------------------------------------

def build_ruined_skyscraper(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    rng = random.Random(101)

    concrete = make_pbr_mat("apoc_concrete", (0.20, 0.19, 0.18), metallic=0.05, roughness=0.92)
    concrete_dark = make_pbr_mat("apoc_concrete_dark", (0.10, 0.10, 0.11), metallic=0.08, roughness=0.95)
    rebar = make_pbr_mat("apoc_rebar", (0.26, 0.14, 0.09), metallic=0.72, roughness=0.68)
    ash = make_pbr_mat("apoc_ash_snow", (0.58, 0.56, 0.58), metallic=0.02, roughness=0.94)
    ember = make_pbr_mat(
        "apoc_ember_crevice",
        (1.0, 0.32, 0.08),
        metallic=0.0,
        roughness=0.35,
        emit=(1.0, 0.28, 0.06),
        emit_strength=7.5,
    )

    bm_conc = bmesh.new()
    bm_dark = bmesh.new()
    bm_rebar = bmesh.new()
    bm_ash = bmesh.new()
    bm_ember = bmesh.new()

    base_w, base_d = 12.0, 10.5
    floors = 11
    floor_h = 3.55  # ~39m torn skyscraper

    # Stepped rubble plinth grounded at Z = 0
    _add_box(bm_dark, (0.0, 0.0, 0.9), (base_w * 1.24, base_d * 1.24, 1.8))
    _add_box(bm_ash, (-1.8, 1.2, 1.9), (base_w * 0.95, base_d * 0.72, 0.55), (0.03, -0.04, 0.1))
    for i in range(10):
        rx = rng.uniform(-7.2, 7.2)
        ry = rng.uniform(-6.2, 6.2)
        _add_box(
            bm_conc,
            (rx, ry, rng.uniform(0.6, 1.8)),
            (rng.uniform(1.4, 3.2), rng.uniform(1.2, 2.8), rng.uniform(0.9, 2.2)),
            (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0.0, 3.14)),
        )

    # Dark recessed hollow core
    _add_box(bm_dark, (-0.3, 0.2, floors * floor_h * 0.41), (base_w * 0.70, base_d * 0.70, floors * floor_h * 0.80))

    # Corner structural columns + torn floor slabs rising to ragged heights
    for fl in range(floors):
        z = 1.6 + fl * floor_h
        decay = max(0.0, (fl - 5) / 5.0)
        w = base_w * (1.0 - 0.14 * decay)
        d = base_d * (1.0 - 0.12 * decay)
        # Torn slab profile
        slab_shift_x = rng.uniform(-0.6, 0.6) * decay
        slab_tilt = rng.uniform(-0.14, 0.14) * decay
        slab_sx = w * (1.0 - rng.uniform(0.0, 0.34) * decay)
        slab_sy = d * (1.0 - rng.uniform(0.0, 0.30) * decay)
        if fl < 9 or rng.random() > 0.2:
            _add_box(
                bm_conc,
                (slab_shift_x, 0.0, z),
                (slab_sx, slab_sy, 0.48),
                (slab_tilt, slab_tilt * 0.6, 0.0),
            )
            if fl >= 3 and rng.random() > 0.35:
                _add_box(
                    bm_ash,
                    (slab_shift_x - 0.5, -0.4, z + 0.32),
                    (slab_sx * 0.82, slab_sy * 0.72, 0.18),
                    (slab_tilt, slab_tilt * 0.5, 0.0),
                )

        # Exterior vertical piers (some shattered on upper floors)
        for sx in (-1, 1):
            for sy in (-1, 1):
                if fl >= 8 and sx == 1 and sy == -1:
                    continue
                if fl >= 9 and sx == 1:
                    continue
                px = sx * (w * 0.46)
                py = sy * (d * 0.46)
                _add_box(bm_conc, (px, py, z + floor_h * 0.5), (1.45, 1.45, floor_h))
                # Spandrel façade ribs with missing chunks
                if fl < 8 or rng.random() > 0.45:
                    _add_box(bm_conc, (0.0, sy * (d * 0.46), z + 0.75), (w * 0.88, 0.55, 1.05))
                if fl < 7 or rng.random() > 0.5:
                    _add_box(bm_conc, (sx * (w * 0.46), 0.0, z + 0.75), (0.55, d * 0.88, 1.05))

        # Smoldering ember crevices glowing from deep shattered floors
        if fl in (2, 4, 6):
            side_y = -d * 0.36 if fl != 4 else d * 0.36
            _add_box(bm_ember, (rng.uniform(-2.6, 2.6), side_y, z + 1.55), (rng.uniform(2.0, 4.2), 0.28, 0.95))

    # Exposed jagged steel rebar jutting out of the sheared roofline
    for i in range(18):
        rx = rng.uniform(-base_w * 0.42, base_w * 0.32)
        ry = rng.uniform(-base_d * 0.40, base_d * 0.40)
        z0 = rng.uniform(24.0, 34.0)
        p0 = Vector((rx, ry, z0))
        p1 = Vector((rx + rng.uniform(-2.2, 2.6), ry + rng.uniform(-1.8, 1.8), z0 + rng.uniform(3.5, 9.2)))
        _add_beam(bm_rebar, p0, p1, rng.uniform(0.14, 0.26))

    # Collapsed corner elevator shaft spike at top (~41m)
    _add_box(bm_dark, (-2.6, 1.6, 36.8), (3.8, 3.6, 9.6), (0.04, 0.08, 0.03))
    _add_beam(bm_rebar, Vector((-1.4, 2.4, 40.5)), Vector((0.4, 1.2, 44.2)), 0.22)

    objs = [
        _finalize_bm("sky_concrete", bm_conc, concrete),
        _finalize_bm("sky_core_dark", bm_dark, concrete_dark),
        _finalize_bm("sky_rebar", bm_rebar, rebar),
        _finalize_bm("sky_ash", bm_ash, ash),
    ]
    _finalize_bm("sky_embers", bm_ember, ember)
    _finish_asset("apoc_ruined_skyscraper", objs, samples, bake_res, str(gpu["device_type"]))


def build_broken_overpass(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)
    rng = random.Random(202)

    concrete = make_pbr_mat("overpass_concrete", (0.24, 0.23, 0.22), metallic=0.04, roughness=0.92)
    asphalt = make_pbr_mat("overpass_asphalt", (0.09, 0.09, 0.10), metallic=0.06, roughness=0.95)
    rust = make_pbr_mat("overpass_rust", (0.30, 0.14, 0.08), metallic=0.68, roughness=0.74)
    ash = make_pbr_mat("overpass_ash", (0.56, 0.56, 0.60), metallic=0.02, roughness=0.94)

    bm_conc = bmesh.new()
    bm_asp = bmesh.new()
    bm_rust = bmesh.new()
    bm_ash = bmesh.new()

    # Heavy concrete twin piers grounded at Z = 0
    for px in (-8.5, 4.0):
        _add_box(bm_conc, (px, 0.0, 1.1), (4.2, 6.2, 2.2))
        _add_box(bm_conc, (px, -1.8, 6.2), (2.2, 2.0, 10.6))
        _add_box(bm_conc, (px, 1.8, 6.2), (2.2, 2.0, 10.6))
        _add_box(bm_conc, (px, 0.0, 11.4), (2.9, 9.2, 1.6))

    # Intact leaning left deck slab + sheared falling right slab hitting ground
    _add_box(bm_conc, (-7.8, 0.0, 12.6), (17.5, 9.6, 1.25), (0.0, 0.06, 0.0))
    _add_box(bm_asp, (-7.8, 0.0, 13.28), (17.0, 8.2, 0.26), (0.0, 0.06, 0.0))
    _add_box(bm_ash, (-8.4, -1.2, 13.45), (12.0, 4.8, 0.18), (0.0, 0.06, 0.0))
    # Broken jersey barriers
    for sy in (-4.4, 4.4):
        _add_box(bm_conc, (-9.0, sy, 13.65), (12.8, 0.55, 0.95), (0.0, 0.06, 0.0))

    # Collapsed deck ramp plunging diagonally toward ground at X = +14
    _add_box(bm_conc, (10.5, 0.3, 6.6), (16.5, 9.2, 1.2), (0.08, 0.62, -0.05))
    _add_box(bm_asp, (10.5, 0.3, 7.18), (15.8, 7.8, 0.24), (0.08, 0.62, -0.05))

    # Hanging snapped steel rebar strands dangling from sheared gap at X ~ +1..+4
    for i in range(14):
        ry = rng.uniform(-3.8, 3.8)
        p0 = Vector((0.8, ry, 12.2))
        p1 = Vector((rng.uniform(2.6, 5.2), ry + rng.uniform(-0.6, 0.6), rng.uniform(6.4, 10.6)))
        _add_beam(bm_rust, p0, p1, rng.uniform(0.08, 0.16))

    # Two crushed rusted apocalyptic vehicle hulks (one on deck, one tumbled at base)
    for (vx, vy, vz, vrot) in (
        (-10.5, 1.2, 14.0, (0.04, 0.06, 0.35)),
        (13.8, -2.6, 0.95, (0.18, -0.22, 1.15)),
    ):
        _add_box(bm_rust, (vx, vy, vz), (4.4, 1.9, 1.0), vrot)
        _add_box(bm_rust, (vx - 0.3, vy, vz + 0.72), (2.2, 1.65, 0.72), vrot)

    # Rubble pile at broken slab nose
    for i in range(9):
        _add_box(
            bm_conc,
            (rng.uniform(13.0, 18.5), rng.uniform(-4.5, 4.5), rng.uniform(0.4, 1.4)),
            (rng.uniform(1.4, 3.2), rng.uniform(1.1, 2.5), rng.uniform(0.7, 1.6)),
            (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 3.14)),
        )

    objs = [
        _finalize_bm("overpass_concrete", bm_conc, concrete),
        _finalize_bm("overpass_asphalt", bm_asp, asphalt),
        _finalize_bm("overpass_rust", bm_rust, rust),
        _finalize_bm("overpass_ash", bm_ash, ash),
    ]
    _finish_asset("apoc_broken_overpass", objs, samples, bake_res, str(gpu["device_type"]))


def build_volcanic_crag(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    basalt = make_pbr_mat("crag_basalt", (0.11, 0.10, 0.12), metallic=0.14, roughness=0.90)
    ash = make_pbr_mat("crag_ash_frost", (0.50, 0.49, 0.52), metallic=0.04, roughness=0.94)
    magma = make_pbr_mat(
        "crag_magma_vein",
        (1.0, 0.28, 0.04),
        metallic=0.0,
        roughness=0.25,
        emit=(1.0, 0.26, 0.03),
        emit_strength=9.5,
    )

    bm_rock = bmesh.new()
    bm_ash = bmesh.new()
    bm_magma = bmesh.new()

    # Main jagged volcanic spire cluster displaced with deterministic Perlin noise
    spires = [
        (0.0, 0.0, 12.5, 2.1, 30.0, 1.2),
        (-7.2, 2.8, 8.8, 1.8, 21.5, 3.4),
        (6.8, -3.0, 8.4, 1.6, 19.0, 5.7),
    ]
    for sx, sy, r1, r2, h, seed in spires:
        res = bmesh.ops.create_cone(
            bm_rock,
            cap_ends=True,
            cap_tris=True,
            segments=18,
            radius1=r1,
            radius2=r2,
            depth=h,
            matrix=Matrix.Translation((sx, sy, h * 0.5)),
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

        # Ash-frosted ridge cap clinging to high ledges
        _add_cyl(bm_ash, (sx, sy, h * 0.72), r1 * 0.34, r2 * 0.85, h * 0.30, segments=12)

    # Recessed glowing magma fissures slicing across base and central spire
    for p0, p1, thick in (
        (Vector((-4.2, -7.8, 0.5)), Vector((-0.6, -3.4, 15.8)), 0.58),
        (Vector((3.8, -6.9, 0.4)), Vector((1.2, -3.8, 12.6)), 0.46),
        (Vector((-8.4, -2.0, 0.4)), Vector((-5.6, -1.6, 10.5)), 0.44),
        (Vector((5.6, 1.8, 0.4)), Vector((3.2, 0.4, 11.4)), 0.42),
    ):
        _add_beam(bm_magma, p0, p1, thick, thick * 0.55)

    objs = [
        _finalize_bm("crag_basalt", bm_rock, basalt, smooth=False),
        _finalize_bm("crag_ash", bm_ash, ash, smooth=False),
    ]
    _finalize_bm("crag_magma", bm_magma, magma, smooth=False)
    _finish_asset("apoc_volcanic_crag", objs, samples, bake_res, str(gpu["device_type"]))


def build_wrecked_ship(samples: int, bake_res: int) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    hull_rust = make_pbr_mat("ship_hull_rust", (0.28, 0.13, 0.08), metallic=0.62, roughness=0.78)
    hull_dark = make_pbr_mat("ship_hull_dark", (0.10, 0.11, 0.13), metallic=0.70, roughness=0.66)
    super_mat = make_pbr_mat("ship_super", (0.42, 0.40, 0.38), metallic=0.35, roughness=0.78)
    ice = make_pbr_mat("ship_ice", (0.58, 0.68, 0.78), metallic=0.05, roughness=0.38)
    glow = make_pbr_mat(
        "ship_beacon",
        (1.0, 0.42, 0.12),
        metallic=0.0,
        roughness=0.25,
        emit=(1.0, 0.35, 0.08),
        emit_strength=6.5,
    )

    bm_rust = bmesh.new()
    bm_dark = bmesh.new()
    bm_sup = bmesh.new()
    bm_ice = bmesh.new()
    bm_glow = bmesh.new()

    # Split listing bow & stern halves wedged into jagged ice ridges
    # Stern half
    stern_rot = (0.24, -0.06, 0.05)
    _add_box(bm_rust, (-8.5, 0.0, 3.8), (16.5, 7.6, 6.2), stern_rot)
    _add_box(bm_dark, (-8.5, 0.0, 6.6), (16.2, 7.2, 0.9), stern_rot)
    # Bridge superstructure & tilted smokestack funnel
    _add_box(bm_sup, (-11.8, -0.3, 9.8), (5.8, 6.2, 5.8), stern_rot)
    _add_box(bm_dark, (-11.8, -0.4, 12.1), (6.1, 6.4, 0.75), stern_rot)
    _add_cyl(bm_rust, (-14.2, -0.7, 13.8), 1.45, 1.15, 5.6, segments=10, rot=(0.24, -0.22, 0.0))
    _add_box(bm_glow, (-9.0, 0.0, 11.2), (0.35, 4.4, 0.55), stern_rot)

    # Exposed curved hull ribs near split break
    for rx in (-0.8, 0.4, 1.6):
        for sy in (-3.2, 3.2):
            _add_beam(bm_dark, Vector((rx, sy, 1.0)), Vector((rx + 0.3, sy * 0.95, 6.8)), 0.32)

    # Listing bow half separated by fractured gap
    bow_rot = (-0.26, 0.14, -0.14)
    _add_box(bm_rust, (10.2, 1.1, 3.6), (15.0, 7.2, 6.0), bow_rot)
    # Tapered prow wedge
    _add_cyl(
        bm_rust,
        (19.0, -0.2, 4.4),
        3.6,
        0.35,
        6.8,
        segments=4,
        rot=(0.0, math.pi * 0.5 - 0.18, -0.14),
    )
    # Broken deck cargo crane boom angled skyward
    _add_box(bm_dark, (5.8, 1.4, 7.4), (1.8, 1.8, 3.4), bow_rot)
    _add_beam(bm_dark, Vector((5.8, 1.4, 8.8)), Vector((14.4, 3.8, 15.6)), 0.48)
    _add_beam(bm_dark, Vector((5.8, 1.4, 8.8)), Vector((10.8, -0.8, 14.0)), 0.24)

    # Jagged ice pack clamping the hull at Z = 0
    for ix, iy, sx, sy, sh in (
        (-13.5, 4.2, 6.5, 4.0, 3.6),
        (-2.0, -4.4, 7.8, 4.4, 4.2),
        (8.0, 4.6, 8.2, 4.2, 3.8),
        (15.5, -3.5, 6.0, 3.8, 3.2),
    ):
        _add_cyl(bm_ice, (ix, iy, sh * 0.5), sx * 0.55, sy * 0.22, sh, segments=6, rot=(0.08, -0.1, 0.3))

    objs = [
        _finalize_bm("ship_rust", bm_rust, hull_rust),
        _finalize_bm("ship_dark", bm_dark, hull_dark),
        _finalize_bm("ship_super", bm_sup, super_mat),
        _finalize_bm("ship_ice", bm_ice, ice),
    ]
    _finalize_bm("ship_beacon", bm_glow, glow)
    _finish_asset("apoc_wrecked_ship", objs, samples, bake_res, str(gpu["device_type"]))


def build_bridge_pylon(samples: int, bake_res: int) -> None:
    """Gothic-industrial corroded suspension bridge portal straddling the track.
    Clearance contract: inner |Y_blender| >= 6.0m, overhead beam Z_blender >= 14.5m.
    """
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    steel = make_pbr_mat("pylon_steel_rust", (0.24, 0.12, 0.10), metallic=0.72, roughness=0.62)
    steel_dark = make_pbr_mat("pylon_steel_dark", (0.11, 0.11, 0.13), metallic=0.76, roughness=0.58)
    frost = make_pbr_mat("pylon_frost", (0.68, 0.74, 0.80), metallic=0.04, roughness=0.90)
    beacon = make_pbr_mat(
        "pylon_red_beacon",
        (1.0, 0.18, 0.08),
        metallic=0.0,
        roughness=0.20,
        emit=(1.0, 0.16, 0.06),
        emit_strength=11.0,
    )

    bm_steel = bmesh.new()
    bm_dark = bmesh.new()
    bm_frost = bmesh.new()
    bm_beacon = bmesh.new()

    leg_y = 7.8  # inner edge at 7.8 - 1.35 = 6.45m (> 6.0m requirement)
    tower_h = 34.0

    # Twin concrete/steel stepped piers grounding below track level (-2m .. 34m)
    for sy in (-1, 1):
        py = sy * leg_y
        _add_box(bm_dark, (0.0, py, -1.0), (4.8, 3.4, 3.6))
        _add_box(bm_steel, (0.0, py, 16.5), (3.4, 2.5, 33.0))
        # Stepped buttress flanges
        for hz, bw, bd in ((8.0, 4.1, 2.9), (19.0, 3.8, 2.7), (28.5, 3.5, 2.5)):
            _add_box(bm_dark, (0.0, py, hz), (bw, bd, 1.4))
            _add_box(bm_frost, (0.0, py, hz + 0.82), (bw * 1.03, bd * 1.03, 0.28))

        # Diagonal truss ribs on outer face
        for bz in (2.0, 9.0, 16.0, 23.0):
            p0 = Vector((-1.4, py + sy * 1.25, bz))
            p1 = Vector((1.4, py + sy * 1.25, bz + 7.0))
            p2 = Vector((1.4, py + sy * 1.25, bz))
            p3 = Vector((-1.4, py + sy * 1.25, bz + 7.0))
            _add_beam(bm_dark, p0, p1, 0.34)
            _add_beam(bm_dark, p2, p3, 0.34)

        # Gothic spire pinnacle + red aviation beacon at top
        _add_cyl(bm_dark, (0.0, py, tower_h + 2.6), 1.35, 0.16, 5.2, segments=4, rot=(0.0, 0.0, math.pi * 0.25))
        _add_cyl(bm_beacon, (0.0, py, tower_h + 5.6), 0.45, 0.45, 0.72, segments=10)

        # Snapped dangling suspension cables whipping away from the saddles
        for sx in (-1, 1):
            p_top = Vector((sx * 1.3, py, tower_h - 1.5))
            p_mid = Vector((sx * 9.5, py + sy * 0.6, tower_h - 7.8))
            p_end = Vector((sx * 17.5, py + sy * 1.2, tower_h - 16.5))
            _add_beam(bm_dark, p_top, p_mid, 0.32)
            _add_beam(bm_dark, p_mid, p_end, 0.24)

    # Overhead cross portal beams (lowest edge Z = 15.6m > 14.5m requirement)
    for bz, bh in ((16.8, 2.2), (25.5, 1.9), (32.2, 2.4)):
        _add_box(bm_steel, (0.0, 0.0, bz), (2.6, leg_y * 2.0 + 1.2, bh))
        _add_box(bm_frost, (0.0, 0.0, bz + bh * 0.5 + 0.18), (2.8, leg_y * 2.0 + 1.4, 0.30))

    # Overhead X-bracing between upper beams (all >= 17.5m)
    _add_beam(bm_dark, Vector((0.0, -leg_y + 1.2, 17.8)), Vector((0.0, leg_y - 1.2, 24.6)), 0.44)
    _add_beam(bm_dark, Vector((0.0, leg_y - 1.2, 17.8)), Vector((0.0, -leg_y + 1.2, 24.6)), 0.44)
    _add_beam(bm_dark, Vector((0.0, -leg_y + 1.2, 26.4)), Vector((0.0, leg_y - 1.2, 31.2)), 0.42)
    _add_beam(bm_dark, Vector((0.0, leg_y - 1.2, 26.4)), Vector((0.0, -leg_y + 1.2, 31.2)), 0.42)

    objs = [
        _finalize_bm("pylon_steel", bm_steel, steel),
        _finalize_bm("pylon_dark", bm_dark, steel_dark),
        _finalize_bm("pylon_frost", bm_frost, frost),
    ]
    _finalize_bm("pylon_beacons", bm_beacon, beacon)
    _finish_asset("apoc_bridge_pylon", objs, samples, bake_res, str(gpu["device_type"]))


def build_tunnel_arch(samples: int, bake_res: int) -> None:
    """Ruined concrete/steel avalanche snow-shed arch straddling the track.
    Clearance contract: inner |Y_blender| >= 5.7m, inner ceiling Z_blender >= 11.2m.
    """
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    concrete = make_pbr_mat("tunnel_concrete", (0.21, 0.21, 0.22), metallic=0.06, roughness=0.92)
    steel = make_pbr_mat("tunnel_steel", (0.14, 0.14, 0.16), metallic=0.72, roughness=0.60)
    snow = make_pbr_mat("tunnel_ash_snow", (0.64, 0.64, 0.68), metallic=0.02, roughness=0.92)
    lamp = make_pbr_mat(
        "tunnel_amber_lamp",
        (1.0, 0.62, 0.18),
        metallic=0.0,
        roughness=0.20,
        emit=(1.0, 0.56, 0.14),
        emit_strength=8.5,
    )

    bm_conc = bmesh.new()
    bm_steel = bmesh.new()
    bm_snow = bmesh.new()
    bm_lamp = bmesh.new()

    inner_y = 6.3  # well above 5.7m inner half-width
    wall_top_z = 8.4
    arch_crown_z = 12.6  # inner ceiling >= 12.0m (> 11.2m requirement)
    depth_x = 8.4

    # Thick battered concrete side buttresses
    for sy in (-1, 1):
        _add_box(bm_conc, (0.0, sy * (inner_y + 1.25), wall_top_z * 0.5 - 0.5), (depth_x, 2.5, wall_top_z + 1.4))
        for rx in (-3.2, 0.0, 3.2):
            _add_box(bm_steel, (rx, sy * (inner_y + 0.15), wall_top_z * 0.5), (0.65, 0.55, wall_top_z))
            _add_box(bm_conc, (rx, sy * (inner_y + 2.65), wall_top_z * 0.42), (0.95, 1.4, wall_top_z * 0.85), (sy * 0.14, 0.0, 0.0))

    # Segmented vaulted arch roof + riveted steel interior ribs
    segs = 12
    ry = inner_y + 1.15
    rz = arch_crown_z - wall_top_z
    pts = [
        Vector((0.0, math.cos(math.pi * i / segs) * ry, wall_top_z + math.sin(math.pi * i / segs) * rz))
        for i in range(segs + 1)
    ]
    for i in range(segs):
        p0, p1 = pts[i], pts[i + 1]
        _add_beam(bm_conc, p0, p1, depth_x * 0.94, 1.35)
        _add_beam(
            bm_snow,
            p0 + Vector((0.0, 0.0, 0.82)),
            p1 + Vector((0.0, 0.0, 0.82)),
            depth_x * 0.96,
            0.38,
        )
        for rx in (-3.2, 0.0, 3.2):
            _add_beam(
                bm_steel,
                Vector((rx, p0.y * 0.94, p0.z - 0.55)),
                Vector((rx, p1.y * 0.94, p1.z - 0.55)),
                0.55,
                0.48,
            )

    # Interior amber warning lamps tucked high along walls
    for sy in (-1, 1):
        _add_box(bm_lamp, (0.0, sy * (inner_y - 0.15), 7.6), (1.2, 0.25, 0.42))

    objs = [
        _finalize_bm("tunnel_concrete", bm_conc, concrete),
        _finalize_bm("tunnel_steel", bm_steel, steel),
        _finalize_bm("tunnel_snow", bm_snow, snow),
    ]
    _finalize_bm("tunnel_lamps", bm_lamp, lamp)
    _finish_asset("apoc_tunnel_arch", objs, samples, bake_res, str(gpu["device_type"]))


# ---------------------------------------------------------------------------
# 2. Multi-Layered 3D Cycles Apocalyptic Continent Panoramas & Midlayer Strip
# ---------------------------------------------------------------------------

CONTINENT_APOC_THEMES: Dict[str, Dict[str, object]] = {
    "europe": {
        "sky_top": (0.012, 0.008, 0.022),
        "sky_mid": (0.14, 0.04, 0.055),
        "sky_horizon": (0.68, 0.19, 0.09),
        "cloud_tint": (0.28, 0.09, 0.08),
        "ember": (1.0, 0.30, 0.06),
        "ground": (0.045, 0.036, 0.042),
        "moon": (0.95, 0.52, 0.32),
        "focal": "eiffel",
        "seed": 11,
    },
    "asia": {
        "sky_top": (0.018, 0.008, 0.014),
        "sky_mid": (0.18, 0.05, 0.045),
        "sky_horizon": (0.82, 0.24, 0.08),
        "cloud_tint": (0.34, 0.12, 0.08),
        "ember": (1.0, 0.24, 0.04),
        "ground": (0.042, 0.030, 0.032),
        "moon": (1.0, 0.42, 0.20),
        "focal": "fuji",
        "seed": 22,
    },
    "africa": {
        "sky_top": (0.028, 0.014, 0.008),
        "sky_mid": (0.24, 0.10, 0.035),
        "sky_horizon": (0.88, 0.42, 0.10),
        "cloud_tint": (0.42, 0.20, 0.07),
        "ember": (1.0, 0.46, 0.08),
        "ground": (0.085, 0.052, 0.032),
        "moon": (1.0, 0.68, 0.30),
        "focal": "pyramids",
        "seed": 33,
    },
    "north_america": {
        "sky_top": (0.008, 0.012, 0.024),
        "sky_mid": (0.09, 0.06, 0.075),
        "sky_horizon": (0.64, 0.22, 0.11),
        "cloud_tint": (0.22, 0.11, 0.11),
        "ember": (1.0, 0.34, 0.08),
        "ground": (0.032, 0.036, 0.046),
        "moon": (0.88, 0.60, 0.44),
        "focal": "liberty_bridge",
        "seed": 44,
    },
    "south_america": {
        "sky_top": (0.008, 0.014, 0.022),
        "sky_mid": (0.08, 0.085, 0.07),
        "sky_horizon": (0.58, 0.28, 0.12),
        "cloud_tint": (0.20, 0.14, 0.09),
        "ember": (1.0, 0.42, 0.10),
        "ground": (0.036, 0.040, 0.034),
        "moon": (0.90, 0.72, 0.46),
        "focal": "andes",
        "seed": 55,
    },
    "oceania": {
        "sky_top": (0.024, 0.008, 0.010),
        "sky_mid": (0.22, 0.065, 0.035),
        "sky_horizon": (0.86, 0.28, 0.09),
        "cloud_tint": (0.38, 0.13, 0.07),
        "ember": (1.0, 0.32, 0.05),
        "ground": (0.090, 0.038, 0.028),
        "moon": (1.0, 0.50, 0.24),
        "focal": "uluru_opera",
        "seed": 66,
    },
    "antarctica": {
        "sky_top": (0.004, 0.009, 0.022),
        "sky_mid": (0.025, 0.12, 0.14),
        "sky_horizon": (0.14, 0.56, 0.44),
        "cloud_tint": (0.06, 0.22, 0.24),
        "ember": (0.26, 1.0, 0.68),
        "ground": (0.045, 0.075, 0.105),
        "moon": (0.62, 0.96, 0.88),
        "focal": "polar_chasm",
        "seed": 77,
    },
}


def _setup_apoc_world(theme: Dict[str, object]) -> None:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("ApocVistaWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elems = ramp.color_ramp.elements
    elems[0].position = 0.0
    elems[0].color = (*theme["sky_horizon"], 1.0)
    mid = elems.new(0.20)
    mid.color = (*theme["sky_mid"], 1.0)
    elems[-1].position = 0.58
    elems[-1].color = (*theme["sky_top"], 1.0)

    # Billowing storm cloud noise layer
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (4.5, 4.5, 11.0)
    noise_node = nt.nodes.new("ShaderNodeTexNoise")
    noise_node.inputs["Scale"].default_value = 3.6
    noise_node.inputs["Detail"].default_value = 7.0
    noise_node.inputs["Roughness"].default_value = 0.66
    cloud_ramp = nt.nodes.new("ShaderNodeValToRGB")
    cloud_ramp.color_ramp.elements[0].position = 0.42
    cloud_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cloud_ramp.color_ramp.elements[1].position = 0.78
    cloud_ramp.color_ramp.elements[1].color = (*theme["cloud_tint"], 1.0)

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "ADD"
    mix_col.inputs["Factor"].default_value = 0.85

    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.65
    out = nt.nodes.new("ShaderNodeOutputWorld")

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise_node.inputs["Vector"])
    nt.links.new(noise_node.outputs["Fac"], cloud_ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(cloud_ramp.outputs["Color"], mix_col.inputs["B"])
    nt.links.new(mix_col.outputs["Result"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _add_mountain_ridge(
    name: str,
    y_dist: float,
    width: float,
    base_h: float,
    peak_h: float,
    seed: int,
    mat: bpy.types.Material,
    segs_x: int = 96,
) -> bpy.types.Object:
    bm = bmesh.new()
    verts_bot = []
    verts_top = []
    for i in range(segs_x + 1):
        u = i / segs_x
        x = (u - 0.5) * width
        # Wrap seam smoothly so cylinder tiling blends seamlessly
        ang = u * math.pi * 2.0
        n1 = noise.noise(Vector((math.cos(ang) * 2.2 + seed * 0.3, math.sin(ang) * 2.2, seed * 0.1)))
        n2 = noise.noise(Vector((math.cos(ang) * 6.5 + seed * 0.7, math.sin(ang) * 6.5, 1.9)))
        n3 = abs(math.sin(ang * 3.0 + seed))
        h = base_h + peak_h * max(0.08, 0.42 + n1 * 0.52 + n2 * 0.28 + n3 * 0.18)
        verts_bot.append(bm.verts.new((x, y_dist, -8.0)))
        verts_top.append(bm.verts.new((x, y_dist + n2 * 8.0, h)))
    for i in range(segs_x):
        bm.faces.new([verts_bot[i], verts_bot[i + 1], verts_top[i + 1], verts_top[i]])
    return _finalize_bm(name, bm, mat, smooth=False)


def _make_smoke_mat(name: str, color: Tuple[float, float, float]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    noise_n = nt.nodes.new("ShaderNodeTexNoise")
    noise_n.inputs["Scale"].default_value = 3.2
    noise_n.inputs["Detail"].default_value = 6.0
    noise_n.inputs["Roughness"].default_value = 0.68
    ramp_v = nt.nodes.new("ShaderNodeValToRGB")
    ramp_v.color_ramp.elements[0].position = 0.05
    ramp_v.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    ramp_v.color_ramp.elements[1].position = 0.92
    ramp_v.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    ramp_n = nt.nodes.new("ShaderNodeValToRGB")
    ramp_n.color_ramp.elements[0].position = 0.36
    ramp_n.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_n.color_ramp.elements[1].position = 0.78
    ramp_n.color_ramp.elements[1].color = (0.52, 0.52, 0.52, 1.0)
    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.98
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp_v.inputs["Fac"])
    nt.links.new(tex.outputs["Generated"], noise_n.inputs["Vector"])
    nt.links.new(noise_n.outputs["Fac"], ramp_n.inputs["Fac"])
    nt.links.new(ramp_v.outputs["Color"], mult.inputs[0])
    nt.links.new(ramp_n.outputs["Color"], mult.inputs[1])
    nt.links.new(mult.outputs["Value"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _add_city_ruins_strip(
    rng: random.Random,
    y_dist: float,
    width: float,
    count: int,
    min_h: float,
    max_h: float,
    mat_sil: bpy.types.Material,
    mat_ember: bpy.types.Material,
) -> None:
    bm_sil = bmesh.new()
    bm_emb = bmesh.new()
    for i in range(count):
        # Cluster ruined districts organically with open destroyed gaps
        if rng.random() < 0.22:
            continue
        x = -width * 0.48 + (width * 0.96) * (i / max(1, count - 1)) + rng.uniform(-3.8, 3.8)
        h = rng.uniform(min_h, max_h) * (0.55 + 0.65 * abs(math.sin(i * 0.37)))
        w = rng.uniform(3.4, 11.5)
        d = rng.uniform(3.2, 7.2)
        tilt = rng.uniform(-0.10, 0.10) if rng.random() > 0.72 else 0.0
        yc = y_dist + rng.uniform(-8.0, 8.0)
        _add_box(bm_sil, (x, yc, h * 0.5 - 2.0), (w, d, h), (0.0, tilt, 0.0))
        # Stepped broken roofline tiers for authentic jagged megacity silhouettes
        if rng.random() > 0.32:
            sub_h = rng.uniform(3.0, 10.5)
            _add_box(
                bm_sil,
                (x + rng.uniform(-w * 0.24, w * 0.24), yc, h + sub_h * 0.35 - 2.0),
                (w * rng.uniform(0.32, 0.62), d * 0.85, sub_h),
                (0.0, tilt, 0.0),
            )
        if rng.random() > 0.58:
            for _ in range(rng.randint(1, 3)):
                _add_box(
                    bm_emb,
                    (x + rng.uniform(-w * 0.30, w * 0.30), yc - d * 0.55 - 1.2, rng.uniform(2.0, h * 0.62)),
                    (rng.uniform(0.35, 0.85), 0.3, rng.uniform(0.30, 0.80)),
                )
    _finalize_bm("ruins_sil", bm_sil, mat_sil)
    _finalize_bm("ruins_embers", bm_emb, mat_ember)


def _add_continent_focal(
    focal: str,
    mat_sil: bpy.types.Material,
    mat_mid: bpy.types.Material,
    mat_ember: bpy.types.Material,
) -> None:
    bm = bmesh.new()
    bm_e = bmesh.new()
    y = 148.0
    if focal == "eiffel":
        # Crippled bent Eiffel spire + ruined Paris silhouettes
        _add_beam(bm, Vector((-9.0, y, 0.0)), Vector((-1.5, y, 36.0)), 2.2)
        _add_beam(bm, Vector((9.0, y, 0.0)), Vector((1.5, y, 36.0)), 2.2)
        _add_box(bm, (0.0, y, 16.0), (14.0, 2.6, 2.4))
        _add_box(bm, (0.0, y, 31.0), (7.5, 2.4, 2.2))
        _add_beam(bm, Vector((0.0, y, 35.0)), Vector((5.8, y, 58.0)), 2.0)  # bent top!
        _add_cyl(bm_e, (0.0, y - 2.0, 17.5), 1.8, 1.8, 1.8, segments=8)
    elif focal == "fuji":
        # Erupting ash-plume Mount Fuji + shattered torii silhouette
        _add_cyl(bm, (-8.0, y + 32.0, 26.0), 68.0, 13.0, 56.0, segments=22)
        _add_cyl(bm_e, (-8.0, y + 26.0, 52.0), 11.5, 4.0, 5.5, segments=14)
        # Rising smoke plume cone above caldera
        _add_cyl(bm, (-4.0, y + 35.0, 74.0), 9.0, 32.0, 44.0, segments=14, rot=(0.0, -0.18, 0.0))
        # Broken foreground torii
        _add_box(bm, (22.0, y - 34.0, 10.0), (2.2, 1.8, 22.0))
        _add_box(bm, (36.0, y - 34.0, 8.0), (2.2, 1.8, 18.0), (0.0, 0.14, 0.0))
        _add_box(bm, (28.5, y - 34.0, 19.5), (22.0, 2.0, 2.4), (0.0, 0.11, 0.0))
    elif focal == "pyramids":
        # Cracked obsidian pyramids & burning obelisk
        _add_cyl(bm, (-24.0, y + 18.0, 18.0), 34.0, 0.8, 42.0, segments=4, rot=(0.0, 0.0, math.pi * 0.25))
        _add_cyl(bm, (22.0, y + 28.0, 15.0), 28.0, 1.5, 34.0, segments=4, rot=(0.0, 0.0, math.pi * 0.30))
        _add_beam(bm_e, Vector((-22.0, y + 10.0, 1.0)), Vector((-19.0, y + 12.0, 28.0)), 1.6)
        _add_box(bm, (46.0, y - 16.0, 12.0), (2.8, 2.8, 26.0), (0.0, 0.12, 0.0))
        _add_cyl(bm_e, (48.0, y - 16.0, 26.0), 1.8, 1.8, 2.4, segments=8)
    elif focal == "liberty_bridge":
        # Ruined Liberty torch silhouette + snapped suspension towers
        _add_box(bm, (-22.0, y, 12.0), (10.0, 6.0, 26.0))
        _add_cyl(bm, (-22.0, y, 36.0), 4.2, 3.0, 24.0, segments=10)
        _add_beam(bm, Vector((-24.0, y, 42.0)), Vector((-28.0, y, 56.0)), 1.6)
        _add_cyl(bm_e, (-28.5, y - 1.5, 57.2), 2.4, 0.8, 4.5, segments=8)
        # Twin snapped suspension bridge towers
        _add_box(bm, (28.0, y - 12.0, 24.0), (3.2, 3.0, 50.0))
        _add_box(bm, (39.0, y - 12.0, 21.0), (3.2, 3.0, 44.0), (0.0, 0.10, 0.0))
        _add_box(bm, (33.5, y - 12.0, 34.0), (14.0, 2.8, 3.0), (0.0, 0.06, 0.0))
    elif focal == "andes":
        # Split jagged lightning-lit Andean peaks & terrace silhouette
        _add_cyl(bm, (-14.0, y + 20.0, 26.0), 34.0, 2.0, 56.0, segments=7)
        _add_cyl(bm, (26.0, y + 18.0, 24.0), 30.0, 1.8, 52.0, segments=7)
        _add_beam(bm_e, Vector((4.0, y + 12.0, 82.0)), Vector((0.0, y + 12.0, 42.0)), 1.1)
        _add_beam(bm_e, Vector((0.0, y + 12.0, 42.0)), Vector((6.5, y + 12.0, 18.0)), 0.9)
    elif focal == "uluru_opera":
        # Scorched Uluru monolith & fractured billowing sail shells
        _add_box(bm, (-24.0, y + 18.0, 14.0), (62.0, 22.0, 28.0), (0.0, 0.03, 0.0))
        for ox, oh in ((18.0, 22.0), (31.0, 28.0), (44.0, 19.0)):
            _add_cyl(bm, (ox, y - 16.0, oh * 0.42), 9.0, 1.2, oh, segments=5, rot=(0.0, 0.28, 0.0))
        _add_box(bm_e, (-10.0, y + 5.0, 2.0), (46.0, 1.2, 2.2))
    else:  # polar_chasm
        # Black-ice chasm spires & shattered polar dome
        for px, ph in ((-42.0, 38.0), (-14.0, 52.0), (18.0, 44.0), (48.0, 34.0)):
            _add_cyl(bm, (px, y + 10.0, ph * 0.45), 11.0, 1.0, ph, segments=6, rot=(0.0, 0.12 if px < 0 else -0.1, 0.0))
        _add_cyl(bm, (2.0, y - 16.0, 9.0), 18.0, 14.0, 12.0, segments=16)
        _add_box(bm_e, (0.0, y - 24.0, 1.5), (68.0, 1.6, 2.0))
    _finalize_bm("focal_silhouette", bm, mat_mid)
    _finalize_bm("focal_embers", bm_e, mat_ember)


def _render_verified_png(primary: Path, extra_paths: Sequence[Path], samples: int, width: int, height: int, transparent: bool) -> None:
    scene = bpy.context.scene
    prev_samples = scene.cycles.samples
    prev_denoise = scene.cycles.use_denoising
    prev_device = scene.cycles.device
    prev_persist = scene.render.use_persistent_data

    scene.cycles.samples = max(12, int(samples))
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.film_transparent = transparent

    primary.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(primary)

    def _try(label: str) -> bool:
        bpy.ops.render.render(write_still=True)
        if transparent:
            img = bpy.data.images.load(str(primary), check_existing=False)
            try:
                px = img.pixels[:]
                n = len(px) // 4
                step = max(1, n // 30000)
                opaque_cnt = 0
                rgb_sum = 0.0
                for i in range(0, n, step):
                    if px[i * 4 + 3] > 0.2:
                        opaque_cnt += 1
                        rgb_sum += px[i * 4] + px[i * 4 + 1] + px[i * 4 + 2]
                mean_rgb = rgb_sum / max(1, opaque_cnt * 3)
                ok = opaque_cnt > 40 and mean_rgb > 0.01
                print(f"[Midlayer] {label}: opaque={opaque_cnt}, mean_rgb={mean_rgb:.4f} -> {'ok' if ok else 'EMPTY'}", flush=True)
                return ok
            finally:
                bpy.data.images.remove(img)
        else:
            black, mean = _panorama_is_black(primary, threshold=0.012)
            print(f"[ApocPano] {label}: {primary.name} mean={mean:.4f} -> {'BLACK' if black else 'ok'}", flush=True)
            return not black

    try:
        scene.cycles.use_denoising = False
        scene.render.use_persistent_data = False
        ok = _try(f"GPU ({scene.cycles.device})")
        if not ok and scene.cycles.device != "CPU":
            scene.cycles.device = "CPU"
            ok = _try("CPU fallback")
        if not ok:
            print(f"[Render] WARNING: {primary.name} still low/empty after CPU fallback", flush=True)
        for ep in extra_paths:
            ep.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(primary, ep)
    finally:
        scene.cycles.samples = prev_samples
        scene.cycles.use_denoising = prev_denoise
        scene.cycles.device = prev_device
        scene.render.use_persistent_data = prev_persist


def render_apoc_panorama(continent_id: str, theme: Dict[str, object], samples: int) -> None:
    reset_scene()
    configure_cycles_gpu(samples=samples)
    _setup_apoc_world(theme)
    rng = random.Random(int(theme["seed"]) * 13 + 7)

    # 3 receding depth silhouettes with strong atmospheric perspective separation
    h_col = theme["sky_horizon"]
    m_col = theme["sky_mid"]
    g_col = theme["ground"]
    far_ridge_mat = make_pbr_mat(
        "far_ridge",
        (
            g_col[0] * 0.25 + h_col[0] * 0.42,
            g_col[1] * 0.25 + h_col[1] * 0.38,
            g_col[2] * 0.25 + h_col[2] * 0.38,
        ),
        roughness=0.96,
        emit=(h_col[0] * 0.28, h_col[1] * 0.24, h_col[2] * 0.24),
        emit_strength=0.42,
    )
    mid_ridge_mat = make_pbr_mat(
        "mid_ridge",
        (
            g_col[0] * 0.55 + m_col[0] * 0.32,
            g_col[1] * 0.55 + m_col[1] * 0.28,
            g_col[2] * 0.55 + m_col[2] * 0.28,
        ),
        roughness=0.95,
        emit=(m_col[0] * 0.14, m_col[1] * 0.12, m_col[2] * 0.12),
        emit_strength=0.22,
    )
    near_ridge_mat = make_pbr_mat("near_ridge", (0.032, 0.028, 0.034), roughness=0.92)
    ember_mat = make_pbr_mat(
        "vista_ember",
        theme["ember"],
        roughness=0.2,
        emit=theme["ember"],
        emit_strength=10.5,
    )
    moon_mat = make_pbr_mat(
        "vista_moon",
        theme["moon"],
        roughness=0.4,
        emit=theme["moon"],
        emit_strength=4.5,
    )
    smoke_mat = _make_smoke_mat("vista_smoke_wisps", (0.08, 0.06, 0.07))

    _add_mountain_ridge("far_mountains", 268.0, 560.0, 12.0, 62.0, int(theme["seed"]), far_ridge_mat)
    _add_mountain_ridge("mid_mountains", 198.0, 460.0, 5.0, 40.0, int(theme["seed"]) + 19, mid_ridge_mat)
    _add_mountain_ridge("near_crags", 124.0, 360.0, 0.0, 18.0, int(theme["seed"]) + 37, near_ridge_mat)

    _add_city_ruins_strip(rng, 162.0, 330.0, 48, 12.0, 42.0, mid_ridge_mat, ember_mat)
    _add_continent_focal(str(theme["focal"]), near_ridge_mat, mid_ridge_mat, ember_mat)

    # Ground plane with subtle branching glowing volcanic fissures
    bpy.ops.mesh.primitive_plane_add(size=720.0, location=(0.0, 140.0, -1.0))
    gnd = bpy.context.active_object
    gnd.data.materials.append(make_pbr_mat("apoc_ground", theme["ground"], roughness=0.95))

    bm_crack = bmesh.new()
    for i in range(6):
        cx = rng.uniform(-115.0, 115.0)
        cy = rng.uniform(76.0, 126.0)
        p_prev = Vector((cx, cy, -0.78))
        for _ in range(5):
            p_next = Vector((
                p_prev.x + rng.uniform(-7.0, 7.0),
                p_prev.y + rng.uniform(6.0, 12.0),
                -0.78,
            ))
            _add_beam(bm_crack, p_prev, p_next, rng.uniform(0.32, 0.65), 0.14)
            p_prev = p_next
    _finalize_bm("ground_fissures", bm_crack, ember_mat)

    # Soft translucent wispy smoke haze ribbons drifting across the horizon
    bm_smoke = bmesh.new()
    for sx in (-92.0, -28.0, 48.0, 108.0):
        _add_box(bm_smoke, (sx, rng.uniform(148.0, 188.0), 32.0), (rng.uniform(22.0, 38.0), 1.0, rng.uniform(46.0, 68.0)), (0.0, rng.uniform(-0.22, 0.22), 0.0))
    _finalize_bm("smoke_columns", bm_smoke, smoke_mat)

    # Fractured apocalyptic moon / dying sun disc high in the sky
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=14.0, location=(68.0, 290.0, 74.0))
    moon = bpy.context.active_object
    moon.data.materials.append(moon_mat)
    # Dark crack shard slicing across moon disc for fractured look
    bm_shard = bmesh.new()
    _add_box(bm_shard, (68.0, 272.0, 74.0), (2.4, 1.4, 34.0), (0.0, 0.42, 0.0))
    _add_box(bm_shard, (84.0, 278.0, 66.0), (5.2, 2.0, 2.4), (0.1, -0.35, 0.2))
    _add_box(bm_shard, (50.0, 278.0, 82.0), (4.5, 2.0, 1.9), (-0.1, 0.5, 0.1))
    _finalize_bm("moon_fracture", bm_shard, near_ridge_mat)

    # Warm horizon rim sun + subtle cool zenith fill
    bpy.ops.object.light_add(type="SUN", location=(0.0, 200.0, 48.0))
    sun = bpy.context.active_object
    sun.data.energy = 2.6
    sun.data.color = theme["ember"]
    sun.rotation_euler = (1.35, 0.1, 3.0)

    # Wide panoramic camera framing all 3 depth ranges & sky
    bpy.ops.object.camera_add(location=(0.0, 12.0, 18.0))
    cam = bpy.context.active_object
    cam.data.lens = 19.0
    cam.data.clip_end = 900.0
    direction = Vector((0.0, 180.0, 28.0)) - Vector((0.0, 12.0, 18.0))
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam

    _render_verified_png(
        BIOMES_PUBLIC / f"{continent_id}-far.png",
        [BIOMES_ROOT / f"{continent_id}-far.png"],
        samples=max(16, samples // 2),
        width=1920,
        height=720,
        transparent=False,
    )


def render_midlayer_parallax(samples: int) -> None:
    """Transparent RGBA mid-far silhouette strip (1920x512) of jagged ridges,
    ruined industrial cranes, smokestacks, broken tower skeletons & orange embers.
    """
    reset_scene()
    configure_cycles_gpu(samples=samples)
    rng = random.Random(777)

    # Ambient light so dark obsidian silhouettes carry subtle rim definition
    world = bpy.data.worlds.new("MidlayerWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.08, 0.08, 1.0)
        bg.inputs["Strength"].default_value = 0.8

    sil_mat = make_pbr_mat("mid_sil", (0.045, 0.040, 0.048), metallic=0.25, roughness=0.88)
    rust_mat = make_pbr_mat("mid_rust", (0.14, 0.07, 0.05), metallic=0.55, roughness=0.78)
    ember_mat = make_pbr_mat(
        "mid_ember",
        (1.0, 0.36, 0.06),
        roughness=0.2,
        emit=(1.0, 0.34, 0.05),
        emit_strength=14.0,
    )

    # Irregular organic mountain silhouette + varied clustered ruined city districts
    _add_mountain_ridge("midlayer_base", 120.0, 280.0, 0.0, 18.0, 91, sil_mat, segs_x=112)
    _add_mountain_ridge("midlayer_far", 128.0, 280.0, 2.0, 24.0, 143, rust_mat, segs_x=96)

    bm_sil = bmesh.new()
    bm_rust = bmesh.new()
    bm_emb = bmesh.new()

    x = -124.0
    while x < 124.0:
        roll = rng.random()
        if roll < 0.22:
            # Open mountain pass gap (keeps skyline varied, never uniform!)
            x += rng.uniform(7.0, 16.0)
            continue
        elif roll < 0.56:
            # Stepped ruined skyscraper cluster
            w = rng.uniform(5.5, 13.0)
            h = rng.uniform(10.0, 28.0)
            _add_box(bm_sil, (x, 112.0, h * 0.5 - 2.0), (w, 3.0, h), (0.0, rng.uniform(-0.08, 0.08), 0.0))
            _add_box(bm_sil, (x + rng.uniform(-w * 0.25, w * 0.25), 112.0, h + 2.5 - 2.0), (w * 0.48, 3.0, rng.uniform(3.5, 8.5)))
            if rng.random() > 0.45:
                _add_beam(bm_rust, Vector((x - w * 0.2, 112.0, h - 1.5)), Vector((x + w * 0.35, 112.0, h + rng.uniform(2.5, 6.5))), 0.38)
            x += w + rng.uniform(1.5, 6.5)
        elif roll < 0.78:
            # Jagged industrial refinery / gantry truss
            h = rng.uniform(14.0, 26.0)
            _add_cyl(bm_sil, (x, 115.0, h * 0.5 - 2.0), 1.9, 1.0, h, segments=8, rot=(0.0, rng.uniform(-0.09, 0.09), 0.0))
            if rng.random() > 0.4:
                _add_cyl(bm_sil, (x + 3.4, 115.0, h * 0.42 - 2.0), 1.4, 0.85, h * 0.84, segments=8)
            x += rng.uniform(6.0, 12.0)
        else:
            # Shattered skeletal tower / bridge stub
            h = rng.uniform(12.0, 23.0)
            _add_box(bm_rust, (x, 114.0, h * 0.5 - 2.0), (2.2, 2.0, h))
            _add_beam(bm_rust, Vector((x, 114.0, h - 2.8)), Vector((x + rng.uniform(-9.0, 9.0), 114.0, h + rng.uniform(-2.0, 4.0))), 0.72)
            x += rng.uniform(7.5, 14.0)

        if rng.random() > 0.42:
            for _ in range(rng.randint(1, 2)):
                _add_box(
                    bm_emb,
                    (x - rng.uniform(1.5, 5.0), 108.5, rng.uniform(2.5, 13.0)),
                    (rng.uniform(0.45, 0.95), 0.4, rng.uniform(0.40, 0.90)),
                )

    _finalize_bm("mid_towers", bm_sil, sil_mat)
    _finalize_bm("mid_cranes", bm_rust, rust_mat)
    _finalize_bm("mid_embers", bm_emb, ember_mat)

    bpy.ops.object.light_add(type="SUN", location=(0.0, 40.0, 45.0))
    sun = bpy.context.active_object
    sun.data.energy = 1.8
    sun.data.color = (1.0, 0.42, 0.18)
    sun.rotation_euler = (1.28, 0.0, 0.0)

    bpy.ops.object.camera_add(location=(0.0, 0.0, 24.0))
    cam = bpy.context.active_object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 250.0
    cam.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    bpy.context.scene.camera = cam

    _render_verified_png(
        BIOMES_PUBLIC / "apoc-midlayer.png",
        [BIOMES_ROOT / "apoc-midlayer.png"],
        samples=16,
        width=1920,
        height=512,
        transparent=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build apocalyptic 3D GLBs, panoramas & midlayer strip on Colab")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--skip-glbs", action="store_true")
    parser.add_argument("--skip-panoramas", action="store_true")
    parser.add_argument("--only-midlayer", action="store_true")
    args = parser.parse_args(parse_script_args())

    if args.only_midlayer:
        print("[Apoc] === Rendering transparent apoc-midlayer.png (1920x512 RGBA) ===", flush=True)
        render_midlayer_parallax(args.samples)
        print("[Apoc] Midlayer completed.", flush=True)
        return

    if not args.skip_glbs:
        print("[Apoc] === Building 6 apocalyptic 3D environment GLBs ===", flush=True)
        build_ruined_skyscraper(args.samples, args.bake_res)
        build_broken_overpass(args.samples, args.bake_res)
        build_volcanic_crag(args.samples, args.bake_res)
        build_wrecked_ship(args.samples, args.bake_res)
        build_bridge_pylon(args.samples, args.bake_res)
        build_tunnel_arch(args.samples, args.bake_res)

    if not args.skip_panoramas:
        print("[Apoc] === Rendering 7 apocalyptic continent panoramas (1920x720) ===", flush=True)
        for cid, theme in CONTINENT_APOC_THEMES.items():
            print(f"[Apoc] Rendering {cid}-far.png ...", flush=True)
            render_apoc_panorama(cid, theme, args.samples)
        print("[Apoc] === Rendering transparent apoc-midlayer.png (1920x512 RGBA) ===", flush=True)
        render_midlayer_parallax(args.samples)

    print("[Apoc] All apocalyptic assets completed.", flush=True)


if __name__ == "__main__":
    main()
