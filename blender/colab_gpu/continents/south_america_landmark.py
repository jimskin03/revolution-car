"""Blender 4.3 Cycles GPU builder for the South America continent landmark:
Christ the Redeemer atop frosted Corcovado Peak flanked by Machu Picchu Inca terraces.

Coordinate Contract (glTF export_yup=True):
  Blender (X, Y, Z) -> Three.js (X, Z, -Y)
  - Height runs along Blender +Z (base at Z = 0.0, statue crown at Z = 56.0 m)
  - Front face (Three.js +Z) faces Blender -Y
  - Outstretched statue arms span cleanly along Blender X (-X .. +X)

Standalone execution:
  blender -b -P blender/colab_gpu/continents/south_america_landmark.py -- --samples 64 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
from mathutils import Euler, Vector

_SCRIPT_DIR = Path(__file__).resolve().parent
_COLAB_DIR = _SCRIPT_DIR.parent
if str(_COLAB_DIR) not in sys.path:
    sys.path.insert(0, str(_COLAB_DIR))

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
)

ASSET_ID = "landmark_south_america"
OUT_GLB = MODELS_3D_DIR / "biomes" / f"{ASSET_ID}.glb"
PANORAMA_PATHS = [
    REPO_ROOT / "public" / "assets" / "biomes" / "south_america-far.png",
    REPO_ROOT / "assets" / "biomes" / "south_america-far.png",
]


def _seeded(n: int) -> float:
    x = math.sin(n * 127.1 + 311.7) * 43758.5453123
    return x - math.floor(x)


def _link_obj(name: str, mesh: bpy.types.Mesh, mat: bpy.types.Material) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def _set_flat(mesh: bpy.types.Mesh) -> None:
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()


def _set_smooth(mesh: bpy.types.Mesh) -> None:
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def _make_craggy_peak(
    name: str,
    location: Tuple[float, float, float],
    radius_top: float,
    radius_bottom: float,
    height: float,
    segments: int,
    rings: int,
    seed: int,
    roughness: float,
    mat: bpy.types.Material,
    flatten_front: bool = True,
) -> bpy.types.Object:
    """Create a sculpted craggy Corcovado-style granite spire using bmesh."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius_bottom,
        radius2=radius_top,
        depth=height,
    )
    # Subdivide side edges horizontally for crisp stepped crag facets
    if rings > 1:
        bmesh.ops.subdivide_edges(
            bm,
            edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.05],
            cuts=rings - 1,
            use_grid_fill=True,
        )

    for idx, v in enumerate(bm.verts):
        r = math.hypot(v.co.x, v.co.y)
        if r < 1e-4:
            continue
        ny = (v.co.z + height * 0.5) / max(height, 1e-4)
        ang = math.atan2(v.co.y, v.co.x)
        ridge = (
            0.48 * math.sin(ang * 3.0 + seed * 1.7)
            + 0.30 * math.cos(ang * 5.0 - ny * 2.9 + seed * 0.9)
            + 0.22 * (_seeded(idx * 7 + seed * 29) * 2.0 - 1.0)
        )
        scale = max(0.45, 1.0 + ridge * roughness * (0.45 + 0.55 * (1.0 - ny * 0.35)))
        v.co.x *= scale
        v.co.y *= scale
        # Flatten front cliff slightly (-Y in Blender = +Z in Three.js)
        if flatten_front and v.co.y < 0.0 and 0.22 < ny < 0.88:
            v.co.y *= 0.84

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    _set_flat(mesh)

    obj = _link_obj(name, mesh, mat)
    obj.location = Vector(location)
    return obj


def _make_terrace_arc(
    name: str,
    center: Tuple[float, float, float],
    outer_r: float,
    inner_r: float,
    height: float,
    start_ang: float,
    end_ang: float,
    steps: int,
    scale_x: float,
    scale_y: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a curved battered Machu Picchu ashlar retaining wall arc."""
    bm = bmesh.new()
    batter = 0.88  # Slightly inward-sloped top typical of Inca masonry
    top_outer = outer_r * (1.0 - (1.0 - batter) * 0.25)
    bottom_rings = []
    top_rings = []

    for i in range(steps + 1):
        u = i / steps
        ang = start_ang + (end_ang - start_ang) * u
        ca, sa = math.cos(ang), math.sin(ang)
        v_bo = bm.verts.new((ca * outer_r * scale_x, sa * outer_r * scale_y, -height * 0.5))
        v_bi = bm.verts.new((ca * inner_r * scale_x, sa * inner_r * scale_y, -height * 0.5))
        v_to = bm.verts.new((ca * top_outer * scale_x, sa * top_outer * scale_y, height * 0.5))
        v_ti = bm.verts.new((ca * inner_r * scale_x, sa * inner_r * scale_y, height * 0.5))
        bottom_rings.append((v_bo, v_bi))
        top_rings.append((v_to, v_ti))

    for i in range(steps):
        bo0, bi0 = bottom_rings[i]
        bo1, bi1 = bottom_rings[i + 1]
        to0, ti0 = top_rings[i]
        to1, ti1 = top_rings[i + 1]
        bm.faces.new((bo0, bo1, to1, to0))  # Outer wall face
        bm.faces.new((bi1, bi0, ti0, ti1))  # Inner wall face
        bm.faces.new((to0, to1, ti1, ti0))  # Top shelf
        bm.faces.new((bi0, bi1, bo1, bo0))  # Base cap

    # End caps
    bm.faces.new((bottom_rings[0][1], bottom_rings[0][0], top_rings[0][0], top_rings[0][1]))
    bm.faces.new((bottom_rings[-1][0], bottom_rings[-1][1], top_rings[-1][1], top_rings[-1][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    _set_flat(mesh)
    obj = _link_obj(name, mesh, mat)
    obj.location = Vector(center)
    return obj


def _make_box(
    name: str,
    location: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot_z: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    _set_flat(mesh)
    obj = _link_obj(name, mesh, mat)
    obj.location = Vector(location)
    obj.rotation_euler = Euler((0.0, 0.0, rot_z), "XYZ")
    return obj


def _make_inca_house(
    name: str,
    location: Tuple[float, float, float],
    w: float,
    d: float,
    h: float,
    rot_z: float,
    stone_mat: bpy.types.Material,
    dark_mat: bpy.types.Material,
    snow_mat: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Create a tiny snow-dusted battered Inca gable stone temple house."""
    created: List[bpy.types.Object] = []
    # Battered wall prism
    bm = bmesh.new()
    hw_b, hd_b = w * 0.5, d * 0.5
    hw_t, hd_t = w * 0.45, d * 0.44
    vb = [
        bm.verts.new((-hw_b, -hd_b, 0.0)),
        bm.verts.new((hw_b, -hd_b, 0.0)),
        bm.verts.new((hw_b, hd_b, 0.0)),
        bm.verts.new((-hw_b, hd_b, 0.0)),
    ]
    vt = [
        bm.verts.new((-hw_t, -hd_t, h)),
        bm.verts.new((hw_t, -hd_t, h)),
        bm.verts.new((hw_t, hd_t, h)),
        bm.verts.new((-hw_t, hd_t, h)),
    ]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
    bm.faces.new(vt)
    bm.faces.new(list(reversed(vb)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_walls")
    bm.to_mesh(mesh)
    bm.free()
    _set_flat(mesh)
    walls = _link_obj(f"{name}_walls", mesh, stone_mat)
    walls.location = Vector(location)
    walls.rotation_euler = Euler((0.0, 0.0, rot_z), "XYZ")
    created.append(walls)

    # Pitched triangular gable roof + snow mantle
    for suffix, extra_h, mat_use, scale_eave in [
        ("roof", h * 0.86, dark_mat, 1.08),
        ("snow", h * 0.94, snow_mat, 1.04),
    ]:
        bm_r = bmesh.new()
        rw = w * 0.54 * scale_eave
        rd = d * 0.58 * scale_eave
        z0 = h * (0.94 if suffix == "roof" else 0.99)
        r0 = bm_r.verts.new((-rw, -rd, z0))
        r1 = bm_r.verts.new((rw, -rd, z0))
        r2 = bm_r.verts.new((rw, rd, z0))
        r3 = bm_r.verts.new((-rw, rd, z0))
        ra = bm_r.verts.new((-rw, 0.0, z0 + extra_h))
        rb = bm_r.verts.new((rw, 0.0, z0 + extra_h))
        bm_r.faces.new((r0, r1, rb, ra))
        bm_r.faces.new((r2, r3, ra, rb))
        bm_r.faces.new((r0, ra, r3))
        bm_r.faces.new((r1, r2, rb))
        bm_r.faces.new((r3, r2, r1, r0))
        bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
        rmesh = bpy.data.meshes.new(f"{name}_{suffix}")
        bm_r.to_mesh(rmesh)
        bm_r.free()
        _set_flat(rmesh)
        robj = _link_obj(f"{name}_{suffix}", rmesh, mat_use)
        robj.location = Vector(location)
        robj.rotation_euler = Euler((0.0, 0.0, rot_z), "XYZ")
        created.append(robj)

    return created


def _make_cylinder(
    name: str,
    location: Tuple[float, float, float],
    r1: float,
    r2: float,
    depth: float,
    segments: int,
    mat: bpy.types.Material,
    rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    smooth: bool = False,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r1,
        radius2=r2,
        depth=depth,
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        _set_smooth(mesh)
    else:
        _set_flat(mesh)
    obj = _link_obj(name, mesh, mat)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rot_euler, "XYZ")
    obj.scale = Vector(scale)
    return obj


def _make_sleeve_drape(
    name: str,
    sgn: float,
    arm_len: float,
    origin: Tuple[float, float, float],
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create the iconic Art-Deco triangular hanging sleeve drape under each arm."""
    bm = bmesh.new()
    hy = 0.62
    pts = [
        (sgn * 1.9, -hy, 0.65),
        (sgn * (1.9 + arm_len), -hy, 0.45),
        (sgn * (1.5 + arm_len * 0.94), -hy, -1.45),
        (sgn * 1.9, -hy, -3.75),
    ]
    front = [bm.verts.new(p) for p in pts]
    back = [bm.verts.new((p[0], hy, p[2])) for p in pts]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((front[i], back[i], back[ni], front[ni]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    _set_flat(mesh)
    obj = _link_obj(name, mesh, mat)
    obj.location = Vector(origin)
    return obj


def _make_sphere(
    name: str,
    location: Tuple[float, float, float],
    radius: float,
    scale: Tuple[float, float, float],
    rot_euler: Tuple[float, float, float],
    mat: bpy.types.Material,
    subdivisions: int = 2,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth(mesh)
    obj = _link_obj(name, mesh, mat)
    obj.location = Vector(location)
    obj.scale = Vector(scale)
    obj.rotation_euler = Euler(rot_euler, "XYZ")
    return obj


def build_landmark(
    samples: int = 64,
    bake_res: int = 512,
    render_panorama: bool = True,
) -> None:
    """Build, AO-bake, export GLB, update manifest, and optionally render panorama."""
    random.seed(42)
    reset_scene()
    configure_cycles_gpu(samples=samples)

    # PBR Materials matched to South America / Corcovado / Machu Picchu aesthetic
    mat_granite_dark = make_pbr_mat("sa_granite_dark", (0.14, 0.17, 0.21), roughness=0.90)
    mat_granite_mid = make_pbr_mat("sa_granite_mid", (0.24, 0.28, 0.32), roughness=0.85)
    mat_granite_ledge = make_pbr_mat("sa_granite_ledge", (0.34, 0.38, 0.42), roughness=0.83)
    mat_snow = make_pbr_mat("sa_snow_frost", (0.83, 0.88, 0.92), roughness=0.88)
    mat_moss = make_pbr_mat("sa_moss_slate", (0.16, 0.24, 0.19), roughness=0.95)
    mat_ashlar = make_pbr_mat("sa_inca_ashlar", (0.43, 0.40, 0.35), roughness=0.91)
    mat_ashlar_dark = make_pbr_mat("sa_inca_ashlar_dark", (0.26, 0.24, 0.21), roughness=0.94)
    mat_pedestal = make_pbr_mat(
        "sa_pedestal_granite",
        (0.58, 0.56, 0.53),
        roughness=0.78,
        metallic=0.06,
        emit=(1.0, 0.78, 0.44),
        emit_strength=0.14,
    )
    mat_soapstone = make_pbr_mat(
        "sa_soapstone_redeemer",
        (0.86, 0.83, 0.76),
        roughness=0.60,
        metallic=0.04,
        emit=(1.0, 0.82, 0.49),
        emit_strength=0.35,
    )
    mat_soapstone_fold = make_pbr_mat(
        "sa_soapstone_fold",
        (0.75, 0.70, 0.62),
        roughness=0.66,
        metallic=0.04,
        emit=(0.95, 0.72, 0.38),
        emit_strength=0.22,
    )
    mat_uplight = make_pbr_mat(
        "sa_golden_uplight",
        (1.0, 0.82, 0.49),
        roughness=0.2,
        emit=(1.0, 0.79, 0.41),
        emit_strength=4.5,
    )

    structural_objs: List[bpy.types.Object] = []

    # --- 1. CORCOVADO GRANITE SUMMIT MASSIF (Z: 0 -> ~32.2m) ---
    structural_objs.append(
        _make_craggy_peak(
            "corcovado_main_peak",
            location=(-1.1, 1.1, 15.8),
            radius_top=4.7,
            radius_bottom=24.6,
            height=31.6,
            segments=14,
            rings=5,
            seed=11,
            roughness=0.24,
            mat=mat_granite_dark,
        )
    )
    # Front vertical cliff buttress (-Y faces camera/train)
    structural_objs.append(
        _make_craggy_peak(
            "corcovado_front_buttress",
            location=(-2.2, -5.0, 14.0),
            radius_top=3.8,
            radius_bottom=14.6,
            height=28.0,
            segments=10,
            rings=4,
            seed=23,
            roughness=0.22,
            mat=mat_granite_mid,
        )
    )

    shoulders = [
        ("corcovado_shoulder_w1", (-19.0, 2.2, 10.0), 2.5, 14.5, 20.2, 31, mat_granite_mid, True),
        ("corcovado_shoulder_w2", (-28.0, 5.6, 6.7), 1.6, 10.6, 13.5, 47, mat_granite_dark, True),
        ("corcovado_shoulder_nw", (-10.6, 12.3, 11.7), 3.1, 15.1, 23.5, 53, mat_granite_dark, True),
        ("corcovado_shoulder_ne", (13.4, 8.4, 10.6), 2.9, 15.7, 21.3, 61, mat_granite_mid, True),
        ("corcovado_shoulder_e", (24.6, 4.5, 7.6), 2.2, 14.0, 15.2, 73, mat_granite_dark, True),
        ("corcovado_shoulder_sw", (-14.0, -7.8, 6.2), 2.2, 10.1, 12.4, 89, mat_granite_ledge, False),
    ]
    for s_name, loc, rt, rb, sh, sd, smat, has_snow in shoulders:
        structural_objs.append(
            _make_craggy_peak(s_name, loc, rt, rb, sh, 9, 3, sd, 0.26, smat)
        )
        if has_snow:
            cap_h = sh * 0.34
            structural_objs.append(
                _make_craggy_peak(
                    f"{s_name}_snow",
                    (loc[0], loc[1] - 0.5, loc[2] + sh * 0.32),
                    rt * 0.85,
                    rb * 0.56,
                    cap_h,
                    8,
                    2,
                    sd + 5,
                    0.18,
                    mat_snow,
                )
            )

    # Frost-dusted snow ledges clinging to the Corcovado granite face
    snow_ledges = [
        (-4.5, -4.5, 24.6, 6.2, 4.5, 2.5),
        (3.4, -3.9, 21.8, 6.7, 5.0, 2.2),
        (-7.8, -7.8, 16.8, 7.8, 5.0, 2.7),
        (1.1, -2.2, 29.1, 5.3, 3.9, 1.8),
        (-2.2, 1.1, 31.1, 6.4, 6.4, 1.4),
        (-12.3, -3.4, 12.3, 7.3, 5.6, 2.2),
    ]
    for idx, (lx, ly, lz, sx, sy, sz) in enumerate(snow_ledges):
        structural_objs.append(
            _make_sphere(
                f"corcovado_snow_ledge_{idx}",
                (lx, ly, lz),
                0.5,
                (sx, sy, sz),
                (0.15, 0.1, idx * 0.6),
                mat_snow,
                subdivisions=1,
            )
        )

    # Base moss-slate outcrops around the massif skirt
    for i in range(6):
        ang = (i / 6.0) * math.pi * 1.4 - 0.35
        rad = 16.8 + _seeded(i * 13 + 7) * 11.2
        structural_objs.append(
            _make_sphere(
                f"corcovado_moss_outcrop_{i}",
                (math.cos(ang) * rad, -math.sin(ang) * rad * 0.68, 1.9),
                6.0,
                (1.4, 1.0, 0.45),
                (0.0, 0.0, ang),
                mat_moss,
                subdivisions=1,
            )
        )

    # --- 2. STEPPED MACHU PICCHU INCA STONE TERRACES ---
    # Primary sweeping curved terraces wrapping right-front (+X, -Y) slope
    tier_count = 7
    for i in range(tier_count):
        frac = i / (tier_count - 1)
        tier_z = 1.6 + i * 2.46
        tier_h = 2.46
        outer_r = 25.8 - frac * 10.6
        inner_r = outer_r * 0.72
        ang_start = -math.pi * 0.56 - frac * 0.04
        ang_end = math.pi * (0.16 - frac * 0.18)
        cx = 10.0 - frac * 3.4
        cy = -2.8 + frac * 1.1
        structural_objs.append(
            _make_terrace_arc(
                f"machu_terrace_wall_{i}",
                (cx, cy, tier_z),
                outer_r,
                inner_r,
                tier_h,
                ang_start,
                ang_end,
                steps=14,
                scale_x=1.18,
                scale_y=0.72,
                mat=mat_ashlar if i % 2 == 0 else mat_ashlar_dark,
            )
        )
        structural_objs.append(
            _make_terrace_arc(
                f"machu_terrace_snow_{i}",
                (cx, cy, tier_z + tier_h * 0.53),
                outer_r * 0.99,
                inner_r * 1.01,
                0.56,
                ang_start,
                ang_end,
                steps=14,
                scale_x=1.18,
                scale_y=0.72,
                mat=mat_snow,
            )
        )

    # Secondary left-front stepped terrace flank
    for i in range(4):
        tz = 1.35 + i * 2.13
        tw = 14.6 - i * 1.96
        td = 7.3 - i * 0.67
        tx = -17.4 + i * 1.68
        ty = -9.5 + i * 1.57
        structural_objs.append(
            _make_box(
                f"machu_left_terrace_{i}",
                (tx, ty, tz),
                (tw, td, 2.13),
                -0.26,
                mat_ashlar if i % 2 == 0 else mat_ashlar_dark,
            )
        )
        structural_objs.append(
            _make_box(
                f"machu_left_terrace_snow_{i}",
                (tx, ty, tz + 1.24),
                (tw * 1.02, td * 1.02, 0.48),
                -0.26,
                mat_snow,
            )
        )

    # Inca diagonal stairway climbing the main terraces
    for s in range(12):
        f = s / 11.0
        structural_objs.append(
            _make_box(
                f"machu_stair_{s}",
                (13.4 - f * 9.0, -19.0 + f * 9.5, 1.7 + f * 15.1),
                (1.9, 2.35, 0.9),
                -0.35,
                mat_granite_ledge,
            )
        )

    # Tiny snow-dusted Inca stone gable temple houses
    houses = [
        ("inca_house_0", (20.7, -11.2, 10.1), 3.8, 2.46, 2.13, 0.45),
        ("inca_house_1", (16.2, -8.4, 12.6), 3.25, 2.13, 1.9, 0.25),
        ("inca_house_2", (11.8, -7.3, 15.1), 3.02, 2.02, 1.8, 0.1),
        ("inca_house_3", (24.6, -7.8, 7.7), 2.8, 1.9, 1.68, 0.62),
        ("inca_house_4", (-16.2, -7.3, 6.6), 2.91, 2.02, 1.79, -0.28),
    ]
    for h_name, loc, w, d, h, rz in houses:
        structural_objs.extend(
            _make_inca_house(h_name, loc, w, d, h, rz, mat_ashlar, mat_ashlar_dark, mat_snow)
        )

    # Curved Sun Temple (Torreón) on upper terrace
    structural_objs.append(
        _make_cylinder("machu_torreon", (7.8, -6.2, 18.5), 2.0, 1.79, 2.7, 10, mat_ashlar)
    )
    structural_objs.append(
        _make_cylinder("machu_torreon_snow", (7.8, -6.2, 19.95), 1.9, 1.9, 0.45, 10, mat_snow)
    )

    # --- 3. SUMMIT OBSERVATION DECK & OCTAGONAL ART-DECO PEDESTAL (Z: 31.4 -> 37.5m) ---
    sc_x, sc_y = -1.1, 0.55

    structural_objs.append(
        _make_cylinder(
            "corcovado_summit_deck",
            (sc_x, sc_y, 32.0),
            7.0,
            6.16,
            1.35,
            8,
            mat_granite_ledge,
            rot_euler=(0.0, 0.0, math.pi / 8.0),
        )
    )
    structural_objs.append(
        _make_cylinder(
            "redeemer_pedestal_base",
            (sc_x, sc_y, 33.34),
            4.37,
            3.81,
            1.35,
            8,
            mat_pedestal,
            rot_euler=(0.0, 0.0, math.pi / 8.0),
        )
    )
    structural_objs.append(
        _make_cylinder(
            "redeemer_pedestal_shaft",
            (sc_x, sc_y, 35.50),
            3.47,
            3.02,
            2.91,
            8,
            mat_pedestal,
            rot_euler=(0.0, 0.0, math.pi / 8.0),
        )
    )
    for i in range(8):
        ang = (i / 8.0) * math.pi * 2.0
        structural_objs.append(
            _make_box(
                f"redeemer_pedestal_pilaster_{i}",
                (sc_x + math.cos(ang) * 3.14, sc_y + math.sin(ang) * 3.14, 35.4),
                (0.45, 0.45, 3.02),
                ang,
                mat_granite_ledge,
            )
        )
    structural_objs.append(
        _make_cylinder(
            "redeemer_pedestal_cap",
            (sc_x, sc_y, 37.18),
            3.14,
            3.58,
            0.67,
            8,
            mat_pedestal,
            rot_euler=(0.0, 0.0, math.pi / 8.0),
        )
    )
    # Recessed chapel doorway on the front (-Y) pedestal wall
    structural_objs.append(
        _make_box(
            "redeemer_chapel_portal",
            (sc_x, sc_y - 3.47, 33.94),
            (1.23, 0.67, 1.79),
            0.0,
            mat_ashlar_dark,
        )
    )
    # Warm golden uplight rings on pedestal base and cornice
    for uname, uz, ur in [
        ("redeemer_uplight_collar_low", 33.04, 4.35),
        ("redeemer_uplight_collar_top", 37.56, 3.25),
    ]:
        bm = bmesh.new()
        seg_u = 24
        for i in range(seg_u):
            a0 = (i / seg_u) * math.pi * 2.0
            a1 = ((i + 1) / seg_u) * math.pi * 2.0
            ri = ur - 0.14
            ro = ur + 0.14
            v0 = bm.verts.new((math.cos(a0) * ri, math.sin(a0) * ri, -0.16))
            v1 = bm.verts.new((math.cos(a0) * ro, math.sin(a0) * ro, -0.16))
            v2 = bm.verts.new((math.cos(a1) * ro, math.sin(a1) * ro, -0.16))
            v3 = bm.verts.new((math.cos(a1) * ri, math.sin(a1) * ri, -0.16))
            v4 = bm.verts.new((math.cos(a0) * ri, math.sin(a0) * ri, 0.16))
            v5 = bm.verts.new((math.cos(a0) * ro, math.sin(a0) * ro, 0.16))
            v6 = bm.verts.new((math.cos(a1) * ro, math.sin(a1) * ro, 0.16))
            v7 = bm.verts.new((math.cos(a1) * ri, math.sin(a1) * ri, 0.16))
            bm.faces.new((v4, v5, v6, v7))
            bm.faces.new((v1, v5, v6, v2))
            bm.faces.new((v3, v7, v4, v0))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        umesh = bpy.data.meshes.new(uname)
        bm.to_mesh(umesh)
        bm.free()
        uobj = _link_obj(uname, umesh, mat_uplight)
        uobj.location = Vector((sc_x, sc_y, uz))

    # --- 4. CHRIST THE REDEEMER SOAPSTONE STATUE (Z: 37.52 -> 56.0m) ---
    base_z = 37.52

    # Plinth
    structural_objs.append(
        _make_cylinder(
            "redeemer_plinth",
            (sc_x, sc_y, base_z + 0.5),
            2.46,
            2.02,
            1.01,
            8,
            mat_soapstone,
        )
    )
    # Robed columnar lower & upper torso
    structural_objs.append(
        _make_cylinder(
            "redeemer_robe_lower",
            (sc_x, sc_y, base_z + 4.93),
            1.96,
            1.57,
            8.12,
            12,
            mat_soapstone,
            scale=(1.06, 0.72, 1.0),
            smooth=True,
        )
    )
    structural_objs.append(
        _make_cylinder(
            "redeemer_robe_upper",
            (sc_x, sc_y, base_z + 11.48),
            1.51,
            1.90,
            5.88,
            12,
            mat_soapstone,
            scale=(1.16, 0.74, 1.0),
            smooth=True,
        )
    )
    # Sculpted vertical drapery pleats along front (-Y) and back (+Y)
    for i in range(-3, 4):
        fx = i * 0.48
        pleat_h = 12.6 - abs(i) * 0.45
        p_mat = mat_soapstone if i % 2 == 0 else mat_soapstone_fold
        fy = 1.18 - abs(i) * 0.1
        structural_objs.append(
            _make_cylinder(
                f"redeemer_pleat_front_{i}",
                (sc_x + fx, sc_y - fy, base_z + 1.23 + pleat_h * 0.5),
                0.29,
                0.23,
                pleat_h,
                6,
                p_mat,
            )
        )
        structural_objs.append(
            _make_cylinder(
                f"redeemer_pleat_back_{i}",
                (sc_x + fx, sc_y + fy, base_z + 1.23 + pleat_h * 0.5),
                0.29,
                0.23,
                pleat_h,
                6,
                p_mat,
            )
        )

    # Diagonal Art-Deco mantle sash on front (-Y) chest
    mantle = _make_box(
        "redeemer_mantle_sash",
        (sc_x + 0.11, sc_y - 1.34, base_z + 12.04),
        (3.81, 0.67, 1.12),
        0.0,
        mat_soapstone_fold,
    )
    mantle.rotation_euler = Euler((0.0, 0.44, 0.0), "XYZ")
    structural_objs.append(mantle)

    # Sacred Heart emblem relief
    structural_objs.append(
        _make_sphere(
            "redeemer_heart_relief",
            (sc_x, sc_y - 1.57, base_z + 12.43),
            0.39,
            (0.95, 0.5, 1.15),
            (0.0, 0.0, 0.0),
            mat_uplight,
            subdivisions=2,
        )
    )

    # Broad shoulder yoke
    structural_objs.append(
        _make_box(
            "redeemer_shoulders",
            (sc_x, sc_y, base_z + 14.11),
            (5.15, 2.46, 1.57),
            0.0,
            mat_soapstone,
        )
    )

    # Unmistakable wide horizontal outstretched arms along X
    arm_span_half = 9.41
    arm_len = arm_span_half - 1.79
    for sgn, tag in [(-1.0, "left"), (1.0, "right")]:
        structural_objs.append(
            _make_cylinder(
                f"redeemer_arm_{tag}",
                (sc_x + sgn * (2.24 + arm_len * 0.5), sc_y - 0.06, base_z + 14.22),
                0.92,
                0.64,
                arm_len,
                10,
                mat_soapstone,
                rot_euler=(0.0, sgn * math.pi * 0.5, 0.0),
                scale=(1.0, 0.85, 1.0),
                smooth=True,
            )
        )
        structural_objs.append(
            _make_sleeve_drape(
                f"redeemer_sleeve_{tag}",
                sgn,
                arm_len,
                (sc_x, sc_y - 0.06, base_z + 14.0),
                mat_soapstone_fold,
            )
        )
        structural_objs.append(
            _make_box(
                f"redeemer_hand_{tag}",
                (sc_x + sgn * (arm_span_half + 0.67), sc_y - 0.22, base_z + 14.17),
                (1.57, 0.5, 1.06),
                sgn * 0.14,
                mat_soapstone,
            )
        )

    # Neck & gently bowed head tilted forward (-Y)
    structural_objs.append(
        _make_cylinder(
            "redeemer_neck",
            (sc_x, sc_y - 0.11, base_z + 15.29),
            1.06,
            0.78,
            1.01,
            10,
            mat_soapstone,
            smooth=True,
        )
    )
    structural_objs.append(
        _make_sphere(
            "redeemer_head",
            (sc_x, sc_y - 0.42, base_z + 16.91),
            1.40,
            (0.86, 0.94, 1.15),
            (0.16, 0.0, 0.0),
            mat_soapstone,
            subdivisions=2,
        )
    )
    structural_objs.append(
        _make_sphere(
            "redeemer_hair",
            (sc_x, sc_y - 0.14, base_z + 17.08),
            1.48,
            (0.96, 0.92, 1.06),
            (0.16, 0.0, 0.0),
            mat_soapstone_fold,
            subdivisions=2,
        )
    )

    # --- 5. AO BAKE & GLB EXPORT ---
    bake_ao_lightmap_gpu(
        structural_objs,
        image_name=f"{ASSET_ID}_ao",
        res=int(bake_res),
        samples=min(int(samples), 64),
    )

    export_glb(OUT_GLB, use_selection=False, export_animations=False)
    update_manifest(
        "biomes",
        ASSET_ID,
        generated_by="colab-gpu-cycles",
        schema_version=2,
    )

    # --- 6. OPTIONAL CYCLES GPU PANORAMA RENDER ---
    if render_panorama:
        # Soft golden uplights strictly for panorama beauty render (after GLB export)
        for lx, ly in [(-3.8, -5.5), (3.8, -5.5)]:
            bpy.ops.object.light_add(type="SPOT", location=(sc_x + lx, sc_y + ly, 33.8))
            spot = bpy.context.active_object
            spot.data.energy = 85000.0
            spot.data.color = (1.0, 0.82, 0.49)
            spot.data.spot_size = math.radians(52.0)
            spot.data.spot_blend = 0.55
            direction = Vector((sc_x, sc_y, base_z + 12.5)) - spot.location
            spot.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

        # Deep Andean cobalt-violet top, teal-slate mid, misty pale-gold/emerald horizon (linear RGB)
        render_continent_panorama_gpu(
            out_paths=PANORAMA_PATHS,
            sky_top=(0.005, 0.006, 0.032),
            sky_mid=(0.018, 0.036, 0.072),
            sky_horizon=(0.34, 0.39, 0.27),
            samples=max(24, int(samples) // 2),
            width=1600,
            height=900,
        )


def _main() -> None:
    parser = argparse.ArgumentParser(description="Build South America landmark GLB & panorama.")
    parser.add_argument("--samples", type=int, default=64, help="Cycles render/bake samples")
    parser.add_argument("--bake-res", type=int, default=512, help="AO bake atlas resolution")
    parser.add_argument("--no-panorama", action="store_true", help="Skip panorama PNG render")
    args = parser.parse_args(parse_script_args())
    build_landmark(
        samples=args.samples,
        bake_res=args.bake_res,
        render_panorama=not args.no_panorama,
    )


if __name__ == "__main__":
    _main()
