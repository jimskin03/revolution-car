"""Headless Blender 4.3 Cycles GPU builder & far-view train-vista preview renderer for
7 WIDE, SPARSELY SCATTERED END-OF-WORLD FROZEN CITIES (~1,100-1,220m wide x 420-500m deep)
designed specifically for far-horizon viewing from a moving train in The Last Meridian:

  1. Europe        — apoc_wide_city_europe        (1.15km frozen river valley: scattered mansard blocks, gothic cathedral, 280m snapped viaduct, distant modern towers)
  2. Asia          — apoc_wide_city_asia          (1.20km sparse megalopolis: coastal port cranes, broken expressways, twin 150m supertalls w/ snapped skybridge, broadcast spire)
  3. Africa        — apoc_wide_city_africa        (1.15km desert sand-ice basin: 125m cracked solar spire + sparse heliostats, domed citadel, broken viaduct & buried towers)
  4. North America — apoc_wide_city_north_america (1.20km frozen harbor panorama: 320m snapped suspension bridge, open ice bay, sparse Art-Deco skyline & broken interstate)
  5. South America — apoc_wide_city_south_america (1.16km Andean valley: isolated ruined stadium, 220m breached hydro dam frozen mid-cascade, sparse terraced hillside high-rises)
  6. Oceania       — apoc_wide_city_oceania       (1.18km Pacific ice harbor: sparse port cranes, 2 capsized icebound ships in pressure ice, sail-shell opera pavilion & distant CBD)
  7. Antarctica    — apoc_wide_city_antarctica    (1.15km polar shelf colony: 320m runway + wrecked cargo plane, 5 spaced geodesic bio-domes w/ thermal tubes, split Cryo-Ark & radars)

No artificial tabletop slab — every scattered urban pocket sits grounded at min_z = 0 with
organic snowdrift skirts and wide open negative space (80-180m snowfields) between districts
so the skyline reads naturally across a full kilometer from 400-800m off the tracks.

Draft-safe by default: writes GLBs to docs/drafts/colab_wide_cities/glbs/ and renders
1920x820 cinematic 21:9 far-view train-perspective Cycles previews to
docs/images/colab_wide_cities/ without touching Godot or manifest.json unless --promote.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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

DRAFT_GLB_DIR = REPO_ROOT / "docs" / "drafts" / "colab_wide_cities" / "glbs"
GODOT_BIOMES_DIR = REPO_ROOT / "godot" / "models" / "biomes"
PREVIEW_DIR = REPO_ROOT / "docs" / "images" / "colab_wide_cities"


# ---------------------------------------------------------------------------
# Core BMesh Primitives (Blender Z-up -> glTF Y-up)
# ---------------------------------------------------------------------------

def _finalize_bm(
    name: str,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
    smooth: bool = False,
) -> bpy.types.Object:
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if mesh.polygons:
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
        mesh.update()
    return obj


def _add_box(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    xf = (
        Matrix.Translation(Vector(center))
        @ Euler(rot, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((*size, 1.0))
    )
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _add_cyl(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    r1: float,
    r2: float,
    height: float,
    segs: int = 10,
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r1,
        radius2=r2,
        depth=height,
        matrix=xf,
    )


def _add_beam(
    bm: bmesh.types.BMesh,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    thickness: float,
    depth: Optional[float] = None,
) -> None:
    v0 = Vector(p0)
    v1 = Vector(p1)
    vec = v1 - v0
    length = vec.length
    if length < 1e-3:
        return
    z_axis = vec.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_axis.z) < 0.96 else Vector((1.0, 0.0, 0.0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    scl = Matrix.Diagonal((thickness, depth if depth is not None else thickness, length, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((v0 + v1) * 0.5) @ rot @ scl)


def _add_ice_shard(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    r_base: float,
    height: float,
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    segs: int = 5,
) -> None:
    xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=True,
        segments=segs,
        radius1=r_base,
        radius2=max(0.25, r_base * 0.14),
        depth=height,
        matrix=xf,
    )


def _add_snow_mound(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    height: float,
    seed: int,
    rings: int = 3,
    segs: int = 12,
    base_z: float = 0.0,
) -> None:
    ring_verts: List[List[bmesh.types.BMVert]] = []
    for ri in range(rings):
        t = ri / float(rings - 1)
        row: List[bmesh.types.BMVert] = []
        for si in range(segs):
            ang = (si / float(segs)) * math.tau
            n = noise.noise(Vector((math.cos(ang) * 1.6 + seed * 0.31, math.sin(ang) * 1.6, t * 1.9)))
            r_scale = max(0.14, t * (1.0 + n * 0.18))
            px = cx + math.cos(ang) * rx * r_scale
            py = cy + math.sin(ang) * ry * r_scale
            wind = 0.70 + 0.38 * max(0.0, math.cos(ang + 2.2))
            pz = base_z + max(0.0, height * ((1.0 - t * t) ** 1.25) * wind + n * height * 0.14 * (1.0 - t))
            if ri == rings - 1:
                pz = base_z
            row.append(bm.verts.new((px, py, pz)))
        ring_verts.append(row)
    top_v = bm.verts.new((cx, cy, base_z + height * 1.03))
    for si in range(segs):
        ns = (si + 1) % segs
        bm.faces.new([top_v, ring_verts[0][si], ring_verts[0][ns]])
    for ri in range(rings - 1):
        for si in range(segs):
            ns = (si + 1) % segs
            bm.faces.new([
                ring_verts[ri][si],
                ring_verts[ri + 1][si],
                ring_verts[ri + 1][ns],
                ring_verts[ri][ns],
            ])
    bot_v = bm.verts.new((cx, cy, base_z))
    for si in range(segs):
        ns = (si + 1) % segs
        bm.faces.new([bot_v, ring_verts[-1][ns], ring_verts[-1][si]])


def _ground_scene_objects(objs: List[bpy.types.Object]) -> Tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            wc = o.matrix_world @ Vector(c)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    if abs(mins.z) > 1e-4:
        shift = Vector((0.0, 0.0, -mins.z))
        for o in objs:
            o.location += shift
        bpy.context.view_layer.update()
        maxs.z -= mins.z
        mins.z = 0.0
    return mins, maxs


def _audit_meshes(objs: List[bpy.types.Object]) -> Tuple[int, int]:
    tris = 0
    degen = 0
    for o in objs:
        if o.type != "MESH" or not o.data:
            continue
        me = o.data
        me.calc_loop_triangles()
        verts = me.vertices
        for lt in me.loop_triangles:
            tris += 1
            v0 = verts[lt.vertices[0]].co
            v1 = verts[lt.vertices[1]].co
            v2 = verts[lt.vertices[2]].co
            if (v1 - v0).cross(v2 - v0).length < 1e-8:
                degen += 1
    return tris, degen


# ---------------------------------------------------------------------------
# Material Palette (aligned with world_generator.gd _resolve_mat_kind())
# ---------------------------------------------------------------------------

def _make_city_mats(
    concrete_col=(0.31, 0.35, 0.40),
    stone_col=(0.38, 0.39, 0.43),
    paint_col=(0.58, 0.23, 0.19),
    accent_col=(0.22, 0.46, 0.58),
    rust_col=(0.34, 0.19, 0.14),
    snow_col=(0.82, 0.88, 0.94),
    ice_col=(0.34, 0.66, 0.86),
) -> Dict[str, bpy.types.Material]:
    return {
        "concrete": make_pbr_mat("city_concrete", concrete_col, metallic=0.06, roughness=0.90),
        "stone": make_pbr_mat("city_stone_aged", stone_col, metallic=0.05, roughness=0.92),
        "steel": make_pbr_mat("city_steel_frame", (0.18, 0.22, 0.27), metallic=0.74, roughness=0.52),
        "rust": make_pbr_mat("city_rust_iron", rust_col, metallic=0.58, roughness=0.74),
        "paint": make_pbr_mat("city_paint_facade", paint_col, metallic=0.22, roughness=0.56),
        "accent": make_pbr_mat("city_paint_accent", accent_col, metallic=0.28, roughness=0.46),
        "asphalt": make_pbr_mat("city_asphalt_street", (0.13, 0.14, 0.17), metallic=0.04, roughness=0.92),
        "dark": make_pbr_mat("city_dark_void", (0.04, 0.05, 0.08), metallic=0.18, roughness=0.35),
        "snow": make_pbr_mat("city_snow_drift", snow_col, metallic=0.02, roughness=0.88),
        "ice": make_pbr_mat("city_glacier_ice", ice_col, metallic=0.10, roughness=0.20),
    }


class CityBuffers:
    """Per-material BMesh accumulators — exports a full 1.2 km sparse cityscape in 8-10 draw calls."""

    def __init__(self, prefix: str, mats: Dict[str, bpy.types.Material]):
        self.prefix = prefix
        self.mats = mats
        self.bms: Dict[str, bmesh.types.BMesh] = {k: bmesh.new() for k in mats.keys()}

    def __getitem__(self, key: str) -> bmesh.types.BMesh:
        return self.bms[key]

    def finalize(self) -> List[bpy.types.Object]:
        objs: List[bpy.types.Object] = []
        for key, bm in self.bms.items():
            if len(bm.verts) == 0:
                bm.free()
                continue
            smooth = key == "snow"
            objs.append(_finalize_bm(f"{self.prefix}_{key}", bm, self.mats[key], smooth=smooth))
        return objs


# ---------------------------------------------------------------------------
# Far-View Macro Building & Infrastructure Helpers (Bold Horizon Silhouettes)
# ---------------------------------------------------------------------------

def _add_tower(
    cb: CityBuffers,
    cx: float,
    cy: float,
    w: float,
    d: float,
    h: float,
    rng: random.Random,
    body_mat: str = "concrete",
    style: str = "modern",
    damaged: bool = True,
    leaning: float = 0.0,
    yaw: float = 0.0,
    z_base: float = 0.0,
    with_snow_collar: bool = True,
) -> None:
    """Far-view readable macro building: clean strong silhouette, dark window bands,
    optional sheared top & rebar, organic snowdrift collar at ground (no box slab)."""
    rot = (leaning * rng.uniform(-0.5, 0.5), leaning, yaw)
    mat_rot = Euler(rot, "XYZ").to_matrix()
    origin = Vector((cx, cy, z_base))

    def tw(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        v = origin + mat_rot @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    pod_h = min(9.0, h * 0.20)
    _add_box(cb[body_mat], tw(0.0, 0.0, pod_h * 0.5), (w * 1.08, d * 1.08, pod_h), rot=rot)
    shaft_h = max(8.0, h - pod_h)

    if style == "artdeco" and h >= 55.0:
        t1, t2, t3 = shaft_h * 0.52, shaft_h * 0.30, shaft_h * 0.18
        _add_box(cb[body_mat], tw(0.0, 0.0, pod_h + t1 * 0.5), (w, d, t1), rot=rot)
        _add_box(cb[body_mat], tw(0.0, 0.0, pod_h + t1 + t2 * 0.5), (w * 0.76, d * 0.76, t2), rot=rot)
        _add_box(cb[body_mat], tw(0.0, 0.0, pod_h + t1 + t2 + t3 * 0.5), (w * 0.52, d * 0.52, t3), rot=rot)
        if not damaged:
            _add_cyl(cb["steel"], tw(0.0, 0.0, h + 11.0), 1.4, 0.25, 22.0, segs=6, rot=rot)
    elif style == "mansard":
        _add_box(cb[body_mat], tw(0.0, 0.0, pod_h + shaft_h * 0.42), (w, d, shaft_h * 0.84), rot=rot)
        _add_box(cb["steel"], tw(0.0, 0.0, h - shaft_h * 0.08), (w * 0.88, d * 0.88, shaft_h * 0.20), rot=rot)
    elif style == "cyber":
        _add_box(cb[body_mat], tw(0.0, 0.0, pod_h + shaft_h * 0.5), (w, d, shaft_h), rot=rot)
        _add_box(cb["steel"], tw(w * 0.54, 0.0, pod_h + shaft_h * 0.45), (w * 0.22, d * 0.46, shaft_h * 0.88), rot=rot)
        if h >= 48.0 and rng.random() < 0.72:
            smat = "paint" if rng.random() < 0.55 else "accent"
            _add_box(cb[smat], tw(0.0, -d * 0.56, h * 0.55), (w * 0.40, 0.9, h * 0.40), rot=rot)
    else:
        _add_box(cb[body_mat], tw(0.0, 0.0, pod_h + shaft_h * 0.5), (w, d, shaft_h), rot=rot)

    # Bold horizontal window bands scaled for far-distance readability
    n_bands = max(2, min(9, int(h / 11.5)))
    for bi in range(n_bands):
        bz = pod_h + 4.0 + bi * ((h - pod_h - 6.0) / max(1, n_bands))
        sf = 1.0
        if style == "artdeco" and h >= 55.0:
            frac = (bz - pod_h) / max(1.0, shaft_h)
            sf = 1.0 if frac < 0.52 else (0.76 if frac < 0.82 else 0.52)
        _add_box(cb["dark"], tw(0.0, 0.0, bz), (w * sf + 0.5, d * sf + 0.5, 3.0), rot=rot)

    if damaged:
        _add_box(cb[body_mat], tw(-w * 0.22, d * 0.16, h + 3.2), (w * 0.48, d * 0.50, 6.8), rot=rot)
        _add_box(cb[body_mat], tw(w * 0.24, -d * 0.18, h + 2.0), (w * 0.36, d * 0.40, 4.4), rot=rot)
        for _ in range(3):
            p0 = tw(rng.uniform(-w * 0.35, w * 0.35), rng.uniform(-d * 0.35, d * 0.35), h + 0.5)
            p1 = tw(rng.uniform(-w * 0.48, w * 0.48), rng.uniform(-d * 0.48, d * 0.48), h + rng.uniform(5.5, 13.0))
            _add_beam(cb["rust"], p0, p1, 0.65)
    else:
        _add_box(cb["steel"], tw(0.0, 0.0, h + 2.6), (w * 0.44, d * 0.40, 5.2), rot=rot)
        if h >= 50.0:
            _add_beam(cb["steel"], tw(0.0, 0.0, h + 4.8), tw(0.0, 0.0, h + 19.0), 0.70)

    if with_snow_collar:
        _add_snow_mound(
            cb["snow"],
            cx + rng.uniform(-w * 0.35, w * 0.35),
            cy - d * 0.45,
            w * rng.uniform(0.95, 1.35),
            d * rng.uniform(0.85, 1.25),
            rng.uniform(4.0, 8.5),
            seed=int(abs(cx * 3 + cy * 7)) % 997,
            base_z=z_base,
        )


def _add_fallen_tower(
    cb: CityBuffers,
    cx: float,
    cy: float,
    w: float,
    d: float,
    length: float,
    yaw: float,
    body_mat: str = "concrete",
    pitch: float = 1.24,
) -> None:
    rot = (0.0, pitch, yaw)
    mat_rot = Euler(rot, "XYZ").to_matrix()
    origin = Vector((cx, cy, w * 0.45))

    def tw(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        v = origin + mat_rot @ Vector((lx, ly, lz))
        return (v.x, v.y, v.z)

    _add_box(cb[body_mat], tw(0.0, 0.0, length * 0.45), (w, d, length), rot=rot)
    for k in range(5):
        lz = (k + 0.6) * (length / 5.8)
        _add_box(cb["dark"], tw(0.0, 0.0, lz), (w + 0.5, d + 0.5, 3.2), rot=rot)
    for k in range(3):
        _add_beam(cb["rust"], tw(-w * 0.3 + k * w * 0.3, 0.0, 0.0), tw(-w * 0.32 + k * w * 0.32, 0.5, -8.0), 0.8)
    _add_snow_mound(cb["snow"], cx, cy, length * 0.42, w * 1.6, 5.5, seed=int(abs(cx)) % 500)


def _add_broken_viaduct(
    cb: CityBuffers,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    z_deck: float,
    width: float,
    n_spans: int,
    broken_indices: List[int],
    pier_mat: str = "concrete",
    deck_mat: str = "concrete",
    rng: Optional[random.Random] = None,
) -> None:
    """Long sweeping elevated highway or rail viaduct crossing open snowfields with broken spans."""
    rng = rng or random.Random(42)
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    vec = v1 - v0
    total_len = vec.length
    yaw = math.atan2(vec.y, vec.x)
    span_len = total_len / float(n_spans)

    for i in range(n_spans + 1):
        pt = v0.lerp(v1, i / float(n_spans))
        if i in broken_indices and (i - 1) in broken_indices:
            # Sheared stub pier in collapsed chasm
            _add_box(cb[pier_mat], (pt.x, pt.y, z_deck * 0.25), (4.6, width * 0.62, z_deck * 0.5), rot=(0.0, 0.0, yaw))
            continue
        _add_box(cb[pier_mat], (pt.x, pt.y, z_deck * 0.5), (4.6, width * 0.62, z_deck), rot=(0.0, 0.0, yaw))
        _add_box(cb[pier_mat], (pt.x, pt.y, z_deck - 1.6), (5.6, width * 0.96, 2.6), rot=(0.0, 0.0, yaw))

    for i in range(n_spans):
        mid = v0.lerp(v1, (i + 0.5) / float(n_spans))
        if i in broken_indices:
            # Plunging broken road slab
            tilt = 0.36 if i % 2 == 0 else -0.34
            _add_box(cb[deck_mat], (mid.x, mid.y, z_deck * 0.42), (span_len * 0.82, width, 2.4), rot=(0.0, tilt, yaw))
            _add_box(cb["asphalt"], (mid.x, mid.y, z_deck * 0.42 + 1.2), (span_len * 0.80, width * 0.86, 0.5), rot=(0.0, tilt, yaw))
        else:
            _add_box(cb[deck_mat], (mid.x, mid.y, z_deck), (span_len + 1.2, width, 2.6), rot=(0.0, 0.0, yaw))
            _add_box(cb["asphalt"], (mid.x, mid.y, z_deck + 1.4), (span_len + 1.0, width * 0.86, 0.55), rot=(0.0, 0.0, yaw))


def _add_pylon_line(
    cb: CityBuffers,
    pts: List[Tuple[float, float]],
    height: float = 46.0,
    rng: Optional[random.Random] = None,
) -> None:
    """Sparse high-voltage transmission pylons linking distant urban clusters across open snow."""
    rng = rng or random.Random(99)
    for i, (px, py) in enumerate(pts):
        lean = rng.uniform(-0.18, 0.18) if i % 2 == 0 else rng.uniform(-0.06, 0.06)
        _add_beam(cb["steel"], (px - 4.0, py, 0.0), (px + lean * height, py, height), 1.4)
        _add_beam(cb["steel"], (px + 4.0, py, 0.0), (px + lean * height, py, height), 1.4)
        _add_beam(cb["rust"], (px + lean * height - 11.0, py, height * 0.78), (px + lean * height + 11.0, py, height * 0.78), 1.1)
        _add_beam(cb["rust"], (px + lean * height - 8.5, py, height * 0.94), (px + lean * height + 8.5, py, height * 0.94), 1.0)


def _add_port_crane(cb: CityBuffers, cx: float, cy: float, height: float, boom_len: float, yaw: float) -> None:
    rot = (0.0, 0.0, yaw)
    dx, dy = math.cos(yaw), math.sin(yaw)
    nx, ny = -dy, dx
    _add_box(cb["rust"], (cx + nx * 6.5, cy + ny * 6.5, height * 0.5), (3.4, 3.4, height), rot=rot)
    _add_box(cb["rust"], (cx - nx * 6.5, cy - ny * 6.5, height * 0.5), (3.4, 3.4, height), rot=rot)
    _add_beam(cb["rust"], (cx - dx * boom_len * 0.35, cy - dy * boom_len * 0.35, height), (cx + dx * boom_len, cy + dy * boom_len, height + 3.5), 3.6, 3.2)
    _add_beam(cb["steel"], (cx, cy, height + 14.0), (cx + dx * boom_len * 0.85, cy + dy * boom_len * 0.85, height + 3.5), 0.7)
    _add_box(cb["paint"], (cx, cy, height - 3.5), (6.0, 5.5, 5.0), rot=rot)


def _add_cooling_tower(cb: CityBuffers, cx: float, cy: float, r_base: float, h: float, broken: bool = False) -> None:
    _add_cyl(cb["concrete"], (cx, cy, h * 0.28), r_base, r_base * 0.68, h * 0.56, segs=14)
    if broken:
        _add_cyl(cb["concrete"], (cx + 1.5, cy, h * 0.68), r_base * 0.68, r_base * 0.74, h * 0.34, segs=14, rot=(0.14, 0.12, 0.0))
    else:
        _add_cyl(cb["concrete"], (cx, cy, h * 0.76), r_base * 0.68, r_base * 0.78, h * 0.48, segs=14)
    _add_snow_mound(cb["snow"], cx, cy - r_base * 0.7, r_base * 1.4, r_base * 1.2, 6.5, seed=int(abs(cx)) % 700)


# ---------------------------------------------------------------------------
# 1. EUROPE — 1.15 km Sparse River-Valley Capital
# ---------------------------------------------------------------------------

def build_wide_city_europe() -> List[bpy.types.Object]:
    mats = _make_city_mats(
        concrete_col=(0.36, 0.39, 0.44),
        stone_col=(0.46, 0.45, 0.42),
        paint_col=(0.56, 0.29, 0.23),
        accent_col=(0.28, 0.46, 0.56),
        rust_col=(0.36, 0.20, 0.14),
    )
    cb = CityBuffers("eu_wide", mats)
    rng = random.Random(8101)

    # District A (Far Left, x = -520 .. -380): Isolated ruined brickworks, smokestacks & silos
    _add_tower(cb, -485, 65, 34, 24, 30, rng, body_mat="stone", style="modern", damaged=True)
    _add_tower(cb, -425, 115, 28, 22, 38, rng, body_mat="concrete", style="modern", damaged=True, leaning=-0.08)
    for sx, sy, sh in [(-515, 95, 78), (-460, 128, 64), (-405, 80, 52)]:
        _add_cyl(cb["rust"], (sx, sy, sh * 0.5), 4.2, 2.2, sh, segs=10, rot=(0.0, 0.07 if sh < 70 else 0.0, 0.0))
    _add_cyl(cb["concrete"], (-450, -40, 22), 11.0, 11.0, 44.0, segs=12)
    _add_cyl(cb["concrete"], (-422, -48, 17), 10.5, 10.5, 34.0, segs=12, rot=(0.0, 0.14, 0.0))

    # District B (Mid-Left, x = -280 .. -130): Shattered Twin-Spire Cathedral & sparse Haussmann quarter
    cx, cy = -215.0, 88.0
    _add_box(cb["stone"], (cx, cy, 22.0), (42.0, 62.0, 44.0))
    _add_box(cb["stone"], (cx - 17.0, cy - 22.0, 44.0), (15.0, 15.0, 88.0))
    _add_cyl(cb["steel"], (cx - 17.0, cy - 22.0, 104.0), 7.2, 0.5, 34.0, segs=8)  # 121m gothic spire!
    _add_box(cb["stone"], (cx + 17.0, cy - 22.0, 32.0), (15.0, 15.0, 64.0))       # sheared twin tower
    _add_box(cb["dark"], (cx, cy - 31.2, 14.0), (13.0, 1.0, 20.0))
    _add_snow_mound(cb["snow"], cx, cy - 28.0, 42.0, 34.0, 9.0, seed=101)
    for bx, by, bw, bd, bh in [
        (-285, 25, 30, 22, 34), (-260, 150, 32, 24, 42), (-155, 145, 28, 22, 38),
        (-145, 18, 26, 20, 30), (-295, -75, 28, 22, 28),
    ]:
        _add_tower(cb, bx, by, bw, bd, bh, rng, body_mat="stone", style="mansard", damaged=(rng.random() < 0.7), leaning=(rng.uniform(-0.1, 0.1) if rng.random() < 0.35 else 0.0))

    # District C (Center, x = -100 .. +180): Wide open frozen river plain + 280m snapped stone/iron rail viaduct!
    _add_broken_viaduct(cb, (-110.0, -35.0), (170.0, -15.0), z_deck=36.0, width=16.0, n_spans=7, broken_indices=[3, 4], pier_mat="stone", deck_mat="rust", rng=rng)
    # Jagged river ice ridges meandering across the empty center valley
    for i in range(18):
        _add_ice_shard(cb["ice"], (rng.uniform(-95, 155), rng.uniform(-160, 175), rng.uniform(3.0, 6.0)), rng.uniform(4.5, 9.5), rng.uniform(10.0, 22.0), rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, math.pi)))
    _add_fallen_tower(cb, -35.0, 75.0, 16.0, 16.0, 62.0, yaw=0.52, body_mat="stone")

    # District D (Mid-Right, x = +200 .. +330): Isolated collapsed domed Opera / Parliament rotunda
    ox, oy = 255.0, 62.0
    _add_cyl(cb["stone"], (ox, oy, 20.0), 32.0, 30.0, 40.0, segs=16)
    _add_cyl(cb["accent"], (ox, oy, 48.0), 27.0, 7.0, 19.0, segs=16, rot=(0.15, 0.10, 0.0))
    _add_box(cb["stone"], (ox, oy - 31.0, 14.0), (36.0, 12.0, 28.0))
    _add_box(cb["dark"], (ox, oy - 37.2, 12.0), (24.0, 0.8, 16.0))
    _add_snow_mound(cb["snow"], ox, oy - 24.0, 44.0, 34.0, 8.5, seed=108)
    _add_tower(cb, 215, -85, 28, 22, 32, rng, body_mat="stone", style="mansard", damaged=True)
    _add_tower(cb, 310, 155, 26, 22, 46, rng, body_mat="stone", style="mansard", damaged=True)

    # District E (Far Right, x = +390 .. +560): Sparse modern Euro-financial towers fading out
    for tx, ty, tw, td, th, lean in [
        (415, 35, 26, 24, 86, 0.0), (468, 120, 28, 24, 102, 0.09),
        (515, -25, 26, 22, 74, -0.06), (555, 85, 24, 22, 62, 0.0), (445, -110, 24, 20, 48, 0.12),
    ]:
        _add_tower(cb, tx, ty, tw, td, th, rng, body_mat="concrete", style="modern", damaged=(th < 95), leaning=lean)

    _add_pylon_line(cb, [(-350, -110), (-165, -125), (35, -135), (265, -130), (470, -145)], height=44.0, rng=rng)
    return cb.finalize()


# ---------------------------------------------------------------------------
# 2. ASIA — 1.20 km Sparse Cyber-Brutalist Megalopolis
# ---------------------------------------------------------------------------

def build_wide_city_asia() -> List[bpy.types.Object]:
    mats = _make_city_mats(
        concrete_col=(0.26, 0.30, 0.37),
        stone_col=(0.22, 0.26, 0.32),
        paint_col=(0.76, 0.22, 0.24),
        accent_col=(0.16, 0.58, 0.70),
        rust_col=(0.30, 0.19, 0.15),
    )
    cb = CityBuffers("as_wide", mats)
    rng = random.Random(8202)

    # District A (Far Left, x = -560 .. -370): Sparse coastal container cranes & shattered refinery
    for gx, gy, gh in [(-530, -65, 58), (-460, -85, 62), (-395, -55, 52)]:
        _add_port_crane(cb, gx, gy, gh, 48.0, yaw=0.25)
    _add_cooling_tower(cb, -485, 110, 22.0, 68.0, broken=True)
    _add_cooling_tower(cb, -415, 145, 20.0, 62.0, broken=False)

    # District B (Mid-Left, x = -310 .. -130): Curved broken expressway + sparse brutalist housing slabs
    _add_broken_viaduct(cb, (-330.0, -95.0), (-110.0, -35.0), z_deck=28.0, width=18.0, n_spans=6, broken_indices=[3], rng=rng)
    for tx, ty, tw, td, th, lean in [
        (-280, 65, 28, 22, 92, 0.0), (-215, 140, 30, 24, 108, 0.07),
        (-165, 25, 26, 22, 78, -0.09), (-260, -145, 24, 20, 56, 0.0),
    ]:
        _add_tower(cb, tx, ty, tw, td, th, rng, body_mat="concrete", style="cyber", damaged=True, leaning=lean)

    # District C (Center, x = -40 .. +160): Iconic twin supertalls (152m & 128m) w/ snapped skybridge + toppled skyscraper
    _add_tower(cb, 10, 95, 30, 28, 148, rng, body_mat="concrete", style="cyber", damaged=False)
    _add_tower(cb, 86, 95, 28, 28, 126, rng, body_mat="concrete", style="cyber", damaged=True, leaning=0.06)
    # Snapped skybridge stubs at z = 82m
    _add_box(cb["steel"], (35.0, 95.0, 82.0), (24.0, 10.0, 7.5), rot=(0.0, 0.24, 0.0))
    _add_box(cb["steel"], (64.0, 95.0, 79.0), (18.0, 10.0, 7.5), rot=(0.0, -0.32, 0.0))
    # Giant dead billboard frame perched on front flank
    _add_box(cb["paint"], (10.0, 78.0, 76.0), (20.0, 1.8, 38.0), rot=(0.04, 0.06, 0.0))
    _add_tower(cb, -35, -55, 24, 22, 72, rng, body_mat="stone", style="cyber", damaged=True)
    _add_fallen_tower(cb, 88.0, -68.0, 22.0, 22.0, 96.0, yaw=0.38, body_mat="concrete")

    # District D (Mid-Right, x = +240 .. +410): Lone 146m broadcast needle tower & widely spaced mid-rises
    bx, by = 305.0, 60.0
    _add_cyl(cb["steel"], (bx, by, 54.0), 14.0, 5.2, 108.0, segs=8)
    _add_cyl(cb["accent"], (bx, by, 92.0), 17.0, 15.0, 14.0, segs=12)  # observation pod
    _add_cyl(cb["steel"], (bx, by, 128.0), 3.6, 0.6, 44.0, segs=6, rot=(0.0, 0.14, 0.0))  # bent spire!
    _add_snow_mound(cb["snow"], bx, by, 32.0, 28.0, 8.0, seed=215)
    _add_tower(cb, 255, -80, 26, 22, 68, rng, body_mat="concrete", style="cyber", damaged=True)
    _add_tower(cb, 370, 140, 28, 22, 86, rng, body_mat="stone", style="cyber", damaged=True, leaning=-0.08)

    # District E (Far Right, x = +460 .. +580): Sparse outer housing slabs & broken elevated rail spur
    _add_broken_viaduct(cb, (420.0, -70.0), (585.0, -45.0), z_deck=26.0, width=14.0, n_spans=4, broken_indices=[2], rng=rng)
    _add_tower(cb, 505, 55, 26, 22, 76, rng, body_mat="concrete", style="cyber", damaged=True)
    _add_tower(cb, 565, 130, 24, 20, 58, rng, body_mat="concrete", style="cyber", damaged=True)
    _add_pylon_line(cb, [(-340, 140), (-110, 165), (175, 145), (435, 150)], height=52.0, rng=rng)
    return cb.finalize()


# ---------------------------------------------------------------------------
# 3. AFRICA — 1.15 km Frozen Oasis-Solar Desert Metropolis
# ---------------------------------------------------------------------------

def build_wide_city_africa() -> List[bpy.types.Object]:
    mats = _make_city_mats(
        concrete_col=(0.48, 0.42, 0.35),
        stone_col=(0.58, 0.48, 0.37),
        paint_col=(0.68, 0.74, 0.80),
        accent_col=(0.60, 0.38, 0.24),
        rust_col=(0.40, 0.22, 0.15),
        snow_col=(0.85, 0.81, 0.76),
        ice_col=(0.42, 0.64, 0.78),
    )
    cb = CityBuffers("af_wide", mats)
    rng = random.Random(8303)

    # District A (Far Left, x = -530 .. -260): Colossal 132m cracked solar spire + sparse heliostat plain!
    sx, sy = -405.0, 55.0
    _add_cyl(cb["stone"], (sx, sy, 6.0), 22.0, 18.0, 12.0, segs=8)
    _add_cyl(cb["stone"], (sx, sy, 54.0), 12.5, 7.2, 88.0, segs=12)
    _add_cyl(cb["dark"], (sx, sy, 108.0), 8.6, 8.2, 20.0, segs=14)
    _add_cyl(cb["stone"], (sx + 1.4, sy - 0.8, 120.0), 10.5, 9.6, 4.0, segs=12, rot=(0.12, 0.10, 0.0))
    _add_beam(cb["rust"], (sx + 1.0, sy, 122.0), (sx + 8.0, sy - 4.0, 138.0), 1.0)
    # 18 widely scattered giant heliostat mirrors half-buried in sand-ice dunes across 240m!
    for i in range(18):
        ang = i * math.tau / 18.0
        rad = rng.uniform(46.0, 118.0)
        hx, hy = sx + math.cos(ang) * rad, sy + math.sin(ang) * rad * 0.85
        _add_cyl(cb["steel"], (hx, hy, 4.0), 1.0, 0.8, 8.0, segs=6)
        _add_box(cb["paint"], (hx, hy, 8.5 if i % 3 != 0 else 2.6), (13.0, 8.5, 0.65), rot=(0.58 if i % 3 != 0 else 0.12, 0.0, ang + math.pi * 0.5))

    # District B (Center-Left, x = -170 .. -10): Grand domed desert citadel & 4 tall minarets
    cx, cy = -85.0, 75.0
    _add_box(cb["stone"], (cx, cy, 16.0), (62.0, 52.0, 32.0))
    _add_cyl(cb["accent"], (cx, cy, 40.0), 23.0, 6.0, 20.0, segs=14)
    for mx, my, mh in [(-28, -24, 78), (28, -24, 62), (-28, 24, 72), (28, 24, 48)]:
        _add_cyl(cb["stone"], (cx + mx, cy + my, mh * 0.5), 4.2, 2.5, mh, segs=8)
    _add_tower(cb, -155, -75, 28, 24, 42, rng, body_mat="stone", style="modern", damaged=True)

    # District C (Center-Right, x = +60 .. +330): Broken 260m desert highway viaduct & sparse buried high-rises
    _add_broken_viaduct(cb, (45.0, -70.0), (310.0, -45.0), z_deck=26.0, width=16.0, n_spans=6, broken_indices=[2, 3], pier_mat="stone", deck_mat="concrete", rng=rng)
    for tx, ty, tw, td, th, lean in [
        (115, 65, 28, 24, 96, 0.0), (195, 135, 30, 26, 114, 0.08),
        (255, 20, 28, 24, 82, -0.07), (165, -130, 26, 22, 54, 0.0), (315, 95, 26, 24, 72, 0.0),
    ]:
        _add_tower(cb, tx, ty, tw, td, th, rng, body_mat=("concrete" if th > 80 else "stone"), style="artdeco", damaged=(th < 105), leaning=lean)

    # District D (Far Right, x = +410 .. +560): Sparse abandoned industrial silos, tanks & radio mast
    for ox, oy, r, h in [(440, 25, 14, 42), (485, 55, 14, 36), (535, -35, 18, 24), (470, -85, 16, 22)]:
        _add_cyl(cb["concrete" if h > 30 else "rust"], (ox, oy, h * 0.5), r, r, h, segs=12)
    _add_beam(cb["steel"], (545.0, 95.0, 0.0), (558.0, 90.0, 92.0), 2.2)

    # Sweeping frozen sand-ice dunes rolling sparsely across the 1.15 km basin
    for dx, dy, rx, ry, h, sd in [
        (-500, -110, 95, 65, 22, 301), (-235, -30, 85, 55, 18, 307),
        (15, 115, 95, 60, 24, 311), (365, -95, 90, 58, 20, 317), (530, 140, 80, 55, 19, 323),
    ]:
        _add_snow_mound(cb["snow"], dx, dy, rx, ry, h, seed=sd)
    return cb.finalize()


# ---------------------------------------------------------------------------
# 4. NORTH AMERICA — 1.20 km Shattered Harbor & Art-Deco Skyline
# ---------------------------------------------------------------------------

def build_wide_city_north_america() -> List[bpy.types.Object]:
    mats = _make_city_mats(
        concrete_col=(0.31, 0.35, 0.40),
        stone_col=(0.40, 0.41, 0.44),
        paint_col=(0.62, 0.22, 0.16),
        accent_col=(0.28, 0.42, 0.52),
        rust_col=(0.36, 0.19, 0.14),
    )
    cb = CityBuffers("na_wide", mats)
    rng = random.Random(8404)

    # District A (Far Left, x = -560 .. -220): Colossal 340m Snapped Art-Deco Suspension Bridge!
    # Two towering 122m rust-red pylons spanning a frozen harbor channel (left intact, right sheared)
    for px, intact in [(-475.0, True), (-285.0, False)]:
        lh = 122.0 if intact else 82.0
        _add_box(cb["paint"], (px, -22.0, lh * 0.5), (9.0, 10.0, lh))
        _add_box(cb["paint"], (px, 22.0, (lh if intact else 108.0) * 0.5), (9.0, 10.0, lh if intact else 108.0))
        _add_box(cb["paint"], (px, 0.0, 44.0), (7.5, 42.0, 6.0))
        _add_box(cb["paint"], (px, 0.0, 78.0), (7.0, 42.0, 5.5))
        if intact:
            _add_box(cb["paint"], (px, 0.0, 112.0), (6.5, 42.0, 5.0))
    # Sweeping main cables & snapped deck plunging into frozen bay
    for sy in (-22.0, 22.0):
        _add_beam(cb["steel"], (-580.0, sy, 28.0), (-475.0, sy, 121.0), 1.8)
        _add_beam(cb["steel"], (-475.0, sy, 121.0), (-385.0, sy, 48.0), 1.8)
        _add_beam(cb["steel"], (-385.0, sy, 48.0), (-285.0, sy, 106.0 if sy > 0 else 80.0), 1.8)
        _add_beam(cb["steel"], (-285.0, sy, 106.0 if sy > 0 else 80.0), (-205.0, sy, 22.0), 1.8)
    _add_box(cb["asphalt"], (-520.0, 0.0, 32.0), (115.0, 34.0, 3.0))
    _add_box(cb["rust"], (-520.0, 0.0, 29.5), (118.0, 36.0, 3.8))
    _add_box(cb["asphalt"], (-395.0, 0.0, 16.0), (105.0, 32.0, 3.0), rot=(0.0, 0.28, 0.0))
    _add_box(cb["asphalt"], (-245.0, 0.0, 26.0), (95.0, 34.0, 3.0), rot=(0.0, -0.14, 0.0))

    # Open frozen harbor ice gap (-210 .. -20) with jagged pressure ridges & stranded rusty barge
    for i in range(18):
        _add_ice_shard(cb["ice"], (rng.uniform(-440, -30), rng.uniform(-160, 160), rng.uniform(3.0, 6.5)), rng.uniform(5.0, 10.5), rng.uniform(12.0, 24.0), rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, math.pi)))
    _add_box(cb["rust"], (-125.0, -75.0, 6.5), (56.0, 16.0, 9.0), rot=(0.14, -0.18, 0.42))

    # District B (Center-Right, x = +15 .. +340): Sparse iconic Art-Deco skyline (plenty of breathing space!)
    na_skyline = [
        (35, 85, 32, 30, 146, "artdeco", "stone", False, 0.0),
        (115, 130, 30, 28, 122, "artdeco", "concrete", True, 0.13),
        (145, -20, 28, 26, 94, "artdeco", "stone", True, 0.0),
        (225, 95, 30, 28, 112, "artdeco", "concrete", True, -0.06),
        (285, -55, 28, 24, 78, "modern", "concrete", True, 0.0),
        (325, 145, 26, 24, 88, "artdeco", "stone", True, 0.08),
        (65, -105, 26, 22, 62, "modern", "concrete", True, 0.0),
        (205, -135, 24, 22, 54, "modern", "concrete", True, -0.10),
    ]
    for tx, ty, tw, td, th, st, mat, dmg, lean in na_skyline:
        _add_tower(cb, tx, ty, tw, td, th, rng, body_mat=mat, style=st, damaged=dmg, leaning=lean)
    _add_fallen_tower(cb, 25.0, -25.0, 22.0, 22.0, 92.0, yaw=-0.42, body_mat="concrete")

    # District C (Far Right, x = +400 .. +585): Broken interstate viaduct & sparse industrial warehouses
    _add_broken_viaduct(cb, (350.0, -10.0), (585.0, 35.0), z_deck=26.0, width=18.0, n_spans=6, broken_indices=[2, 4], rng=rng)
    _add_tower(cb, 465, 115, 34, 24, 48, rng, body_mat="concrete", style="modern", damaged=True)
    _add_tower(cb, 545, -95, 30, 24, 42, rng, body_mat="concrete", style="modern", damaged=True)
    _add_pylon_line(cb, [(360, -145), (470, -155), (575, -140)], height=48.0, rng=rng)
    return cb.finalize()


# ---------------------------------------------------------------------------
# 5. SOUTH AMERICA — 1.16 km Andean Valley, Ruined Stadium & Breached Dam
# ---------------------------------------------------------------------------

def build_wide_city_south_america() -> List[bpy.types.Object]:
    mats = _make_city_mats(
        concrete_col=(0.35, 0.39, 0.40),
        stone_col=(0.45, 0.43, 0.39),
        paint_col=(0.66, 0.34, 0.23),
        accent_col=(0.22, 0.52, 0.50),
        rust_col=(0.36, 0.22, 0.16),
        snow_col=(0.82, 0.88, 0.90),
        ice_col=(0.26, 0.72, 0.86),
    )
    cb = CityBuffers("sa_wide", mats)
    rng = random.Random(8505)

    # District A (Far Left, x = -530 .. -330): Isolated Shattered Oval Football Stadium Bowl (115m wide!)
    sx, sy = -435.0, -25.0
    for k in range(18):
        if k in (2, 3, 4):
            continue
        ang = k * math.tau / 18.0
        px, py = sx + math.cos(ang) * 56.0, sy + math.sin(ang) * 42.0
        _add_box(cb["concrete"], (px, py, 14.0), (19.0, 18.0, 28.0), rot=(0.0, 0.0, ang + math.pi * 0.5))
        _add_box(cb["paint"], (px, py, 29.5), (20.0, 22.0, 2.2), rot=(0.24, 0.0, ang + math.pi * 0.5))
    for a in (0.7, 2.4, 3.9, 5.5):
        lx, ly = sx + math.cos(a) * 64.0, sy + math.sin(a) * 48.0
        _add_beam(cb["steel"], (lx, ly, 16.0), (lx + math.cos(a) * 8.0, ly + math.sin(a) * 8.0, 58.0), 1.8)
    _add_snow_mound(cb["snow"], sx, sy, 48.0, 36.0, 6.0, seed=501)
    _add_tower(cb, -525, 115, 26, 22, 58, rng, body_mat="concrete", style="modern", damaged=True)

    # District B (Center-Left, x = -220 .. +40): Colossal 240m Breached Andean Hydro Dam & Glacial Cascade!
    for i in range(10):
        dx = -200.0 + i * 24.0
        breach = i in (4, 5)
        dh = 54.0 if breach else 88.0
        _add_box(cb["concrete"], (dx, 130.0, dh * 0.5), (25.0, 26.0, dh), rot=(0.14, 0.0, 0.0))
        _add_box(cb["concrete"], (dx, 112.0, dh * 0.36), (6.5, 18.0, dh * 0.72), rot=(0.24, 0.0, 0.0))
    # Towering glacial flanks anchoring dam ends
    _add_snow_mound(cb["snow"], -255.0, 135.0, 65.0, 55.0, 74.0, seed=511)
    _add_snow_mound(cb["snow"], 65.0, 135.0, 65.0, 55.0, 78.0, seed=517)
    # Massive frozen turquoise waterfall surging 230m across the empty valley floor!
    for cy, cz, sw, sd, sh, p in [
        (108.0, 52.0, 56.0, 22.0, 16.0, 0.42),
        (82.0, 34.0, 66.0, 32.0, 24.0, 0.52),
        (42.0, 16.0, 82.0, 44.0, 20.0, 0.35),
        (-35.0, 4.5, 96.0, 110.0, 8.0, 0.05),
    ]:
        _add_box(cb["ice"], (-92.0, cy, cz), (sw, sd, sh), rot=(p, 0.0, 0.0))
    for i in range(20):
        _add_ice_shard(cb["ice"], (-92.0 + rng.uniform(-42, 42), rng.uniform(-95, 95), rng.uniform(5, 34)), rng.uniform(4.0, 8.0), rng.uniform(12.0, 28.0), rot=(0.42, rng.uniform(-0.2, 0.2), rng.uniform(0, math.pi)))

    # District C (Mid-Right, x = +155 .. +410): Sparse hillside terraced towers & ochre blocks
    _add_snow_mound(cb["snow"], 285.0, 125.0, 130.0, 68.0, 34.0, seed=523)
    for tx, ty, tw, td, th, zb, mat, lean in [
        (185, -35, 28, 24, 92, 0.0, "concrete", 0.0),
        (255, 115, 30, 24, 108, 22.0, "concrete", 0.08),
        (315, -75, 26, 22, 68, 0.0, "paint", -0.06),
        (365, 95, 28, 24, 84, 18.0, "paint", 0.0),
        (225, -135, 24, 20, 48, 0.0, "stone", 0.0),
    ]:
        _add_tower(cb, tx, ty, tw, td, th, rng, body_mat=mat, style=("artdeco" if th > 95 else "modern"), damaged=True, leaning=lean, z_base=zb)

    # District D (Far Right, x = +450 .. +575): Broken mountain rail viaduct & lone ridge observatory
    _add_broken_viaduct(cb, (415.0, -55.0), (575.0, -15.0), z_deck=34.0, width=15.0, n_spans=4, broken_indices=[2], pier_mat="stone", deck_mat="concrete", rng=rng)
    _add_cyl(cb["paint"], (525.0, 105.0, 26.0), 18.0, 16.0, 24.0, segs=12)
    _add_beam(cb["steel"], (185.0, -35.0, 88.0), (255.0, 115.0, 126.0), 0.75)  # long Andean cable-car line!
    return cb.finalize()


# ---------------------------------------------------------------------------
# 6. OCEANIA — 1.18 km Icebound Pacific Harbor Panorama
# ---------------------------------------------------------------------------

def build_wide_city_oceania() -> List[bpy.types.Object]:
    mats = _make_city_mats(
        concrete_col=(0.34, 0.38, 0.43),
        stone_col=(0.56, 0.42, 0.36),
        paint_col=(0.78, 0.80, 0.82),
        accent_col=(0.50, 0.22, 0.16),
        rust_col=(0.48, 0.18, 0.13),
        snow_col=(0.82, 0.88, 0.94),
        ice_col=(0.30, 0.66, 0.88),
    )
    cb = CityBuffers("oc_wide", mats)
    rng = random.Random(8606)

    # District A (Far Left, x = -575 .. -320): Sparse industrial container port cranes & fuel depots
    for gx, gy, gh in [(-545, 35, 64), (-465, 15, 68), (-385, -10, 60), (-325, 75, 52)]:
        _add_port_crane(cb, gx, gy, gh, 54.0, yaw=-0.18)
    for cx, cy in [(-510, 125), (-450, 130), (-395, 115)]:
        _add_cyl(cb["paint"], (cx, cy, 14.0), 16.0, 16.0, 28.0, segs=12)
    for i in range(10):
        _add_box(cb["accent" if i % 2 == 0 else "paint"], (-520 + i * 22.0, -55.0 + (i % 3) * 14.0, 7.0), (16.0, 6.5, 10.0))

    # District B (Center-Left, x = -240 .. +65): Open frozen sea-ice harbor w/ 2 colossal capsized vessels!
    def add_ship(pos, euler, scale=1.0):
        xf = Matrix.Translation(Vector(pos)) @ Euler(euler, "XYZ").to_matrix().to_4x4()
        def sb(k, p, s, r=(0, 0, 0)):
            m = xf @ Matrix.Translation(Vector(p) * scale) @ Euler(r, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((s[0]*scale, s[1]*scale, s[2]*scale, 1.0))
            bmesh.ops.create_cube(cb[k], size=1.0, matrix=m)
        sb("rust", (0, 0, -4), (110, 24, 12))
        sb("steel", (0, 0, 6), (116, 26, 10))
        sb("steel", (62, 0, 8), (28, 15, 13), (0, -0.18, 0))
        sb("paint", (-36, 0, 19), (22, 22, 16))
        sb("dark", (-24.5, 0, 21), (1.0, 18, 4.5))
        sb("rust", (-44, 0, 31), (8, 8, 13), (0, -0.2, 0))
        sb("accent", (10, -5.5, 14), (20, 7, 7))
        sb("paint", (14, 5.5, 14), (20, 7, 7))

    add_ship((-135.0, -35.0, 16.0), (0.24, -0.44, 0.34), scale=1.05)  # giant raised bow icebreaker
    add_ship((15.0, 95.0, 8.0), (-0.38, 0.22, -0.52), scale=0.82)    # distant listed cargo hull
    for i in range(26):
        _add_ice_shard(cb["ice"], (rng.uniform(-260, 110), rng.uniform(-160, 165), rng.uniform(3.5, 8.0)), rng.uniform(5.0, 11.0), rng.uniform(12.0, 28.0), rot=(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, math.pi)))

    # District C (Mid-Right, x = +160 .. +290): Isolated headland with fractured sail-shell Opera pavilion!
    hx, hy = 220.0, -45.0
    _add_box(cb["stone"], (hx, hy, 5.5), (96.0, 52.0, 11.0))
    for sx_off, sh, tilt in [(-28, 46, -0.32), (-6, 58, -0.26), (18, 50, -0.30), (38, 34, -0.46)]:
        _add_cyl(cb["paint"], (hx + sx_off, hy, 10.0 + sh * 0.45), 18.0, 2.2, sh, segs=8, rot=(0.0, tilt, 0.0))
        _add_box(cb["dark"], (hx + sx_off - 4.0, hy - 10.0, 16.0), (10.0, 2.0, 14.0))
    _add_snow_mound(cb["snow"], hx, hy, 64.0, 44.0, 7.5, seed=611)

    # District D (Far Right, x = +350 .. +585): Sparse coastal CBD skyline rising to 132m
    for tx, ty, tw, td, th, lean in [
        (385, 75, 28, 26, 112, 0.0), (445, 135, 30, 26, 130, 0.07),
        (485, 5, 28, 24, 96, -0.08), (545, 95, 28, 24, 86, 0.0),
        (415, -95, 26, 22, 64, 0.0), (565, -45, 24, 22, 56, 0.10),
    ]:
        _add_tower(cb, tx, ty, tw, td, th, rng, body_mat="concrete", style=("artdeco" if th > 105 else "modern"), damaged=(th < 120), leaning=lean)
    return cb.finalize()


# ---------------------------------------------------------------------------
# 7. ANTARCTICA — 1.15 km Polar Research Colony & Split Cryo-Ark
# ---------------------------------------------------------------------------

def build_wide_city_antarctica() -> List[bpy.types.Object]:
    mats = _make_city_mats(
        concrete_col=(0.36, 0.41, 0.48),
        stone_col=(0.30, 0.36, 0.44),
        paint_col=(0.76, 0.82, 0.88),
        accent_col=(0.78, 0.34, 0.18),  # high-vis polar expedition orange-red!
        rust_col=(0.28, 0.33, 0.40),
        snow_col=(0.86, 0.92, 0.98),
        ice_col=(0.26, 0.68, 0.94),
    )
    cb = CityBuffers("an_wide", mats)
    rng = random.Random(8707)

    # District A (Far Left, x = -565 .. -260): 300m frozen ice runway, snapped heavy cargo plane & hangars
    _add_box(cb["asphalt"], (-415.0, -85.0, 0.4), (290.0, 26.0, 0.8))
    # Snapped polar cargo aircraft on runway
    _add_cyl(cb["paint"], (-445.0, -85.0, 7.5), 6.2, 5.4, 56.0, segs=10, rot=(0.0, 1.52, 0.16))
    _add_box(cb["accent"], (-440.0, -85.0, 11.2), (12.0, 64.0, 2.2), rot=(0.12, 0.0, 0.16))
    _add_box(cb["accent"], (-472.0, -90.0, 16.5), (7.5, 1.6, 16.0), rot=(0.0, 0.2, 0.16))
    _add_cyl(cb["paint"], (-382.0, -92.0, 5.2), 5.4, 2.0, 26.0, segs=10, rot=(0.0, 1.66, -0.38))
    # Distant orange-accented arched aircraft hangars
    _add_cyl(cb["paint"], (-505.0, 55.0, 12.0), 26.0, 26.0, 48.0, segs=10, rot=(1.57, 0.0, 0.2))
    _add_box(cb["accent"], (-385.0, 75.0, 14.0), (44.0, 32.0, 28.0))

    # District B (Center-Left, x = -220 .. +95): 5 widely spaced cracked geodesic bio-domes w/ 120m thermal tubes!
    domes = [
        (-185.0, 45.0, 28.0, True),
        (-95.0, -65.0, 22.0, False),
        (-45.0, 95.0, 32.0, True),
        (55.0, -30.0, 25.0, True),
        (85.0, 110.0, 21.0, False),
    ]
    for dx, dy, dr, cracked in domes:
        _add_cyl(cb["concrete"], (dx, dy, 4.0), dr * 1.05, dr * 1.0, 8.0, segs=16)
        bm_s = bmesh.new()
        bmesh.ops.create_icosphere(bm_s, subdivisions=2, radius=dr)
        for f in bm_s.faces:
            fc = f.calc_center_median()
            if fc.z < -0.5:
                continue
            if cracked and fc.y < -dr * 0.12 and fc.x > -dr * 0.25 and fc.z < dr * 0.72:
                continue
            verts = [cb["paint"].verts.new(Vector((dx, dy, 7.0)) + v.co) for v in f.verts]
            cb["paint"].faces.new(verts)
        bm_s.free()
        _add_box(cb["dark"], (dx, dy, dr * 0.42), (dr * 0.72, dr * 0.72, dr * 0.55))
        _add_box(cb["accent"], (dx, dy, dr * 0.72), (dr * 0.52, dr * 0.52, 3.4))
        _add_snow_mound(cb["snow"], dx, dy - dr * 0.65, dr * 1.35, dr * 1.1, 7.5, seed=int(abs(dx)) % 600)

    # Long spanning thermal-pipe skywalks across wide snowfields
    for i0, i1 in [(0, 1), (0, 2), (2, 3), (2, 4), (1, 3), (3, 4)]:
        p0 = (domes[i0][0], domes[i0][1], 14.0)
        p1 = (domes[i1][0], domes[i1][1], 14.0)
        _add_beam(cb["steel"], p0, p1, 5.2, 5.4)
        _add_beam(cb["accent"], (p0[0], p0[1], 17.5), (p1[0], p1[1], 17.5), 1.6)

    # District C (Mid-Right, x = +185 .. +365): Colossal Split Cantilevered Cryo-Ark Monolith Vault!
    ax, ay = 265.0, 65.0
    _add_snow_mound(cb["snow"], ax, ay + 52.0, 115.0, 68.0, 64.0, seed=711)
    _add_box(cb["concrete"], (ax - 24.0, ay, 34.0), (30.0, 68.0, 64.0), rot=(0.12, -0.08, -0.04))
    _add_box(cb["concrete"], (ax + 26.0, ay, 30.0), (30.0, 64.0, 56.0), rot=(0.14, 0.12, 0.06))
    _add_box(cb["paint"], (ax - 24.0, ay - 22.0, 68.0), (30.0, 48.0, 8.5), rot=(0.20, -0.08, -0.04))
    _add_box(cb["paint"], (ax + 26.0, ay - 20.0, 62.0), (30.0, 44.0, 8.5), rot=(0.22, 0.12, 0.06))
    _add_box(cb["dark"], (ax + 1.0, ay - 4.0, 24.0), (24.0, 54.0, 44.0))
    _add_box(cb["accent"], (ax - 14.0, ay - 34.0, 20.0), (15.0, 4.0, 34.0), rot=(0.0, 0.0, 0.48))
    _add_box(cb["steel"], (ax + 16.0, ay - 32.0, 19.0), (15.0, 4.0, 32.0), rot=(0.10, 0.08, -0.35))
    for i in range(10):
        _add_ice_shard(cb["ice"], (ax + rng.uniform(-6, 8), ay + rng.uniform(-24, 24), rng.uniform(46, 68)), rng.uniform(5.0, 9.5), rng.uniform(22.0, 40.0), rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, math.pi)))

    # District D (Far Right, x = +425 .. +575): Sparse deep-space radar array & wind-bent lattice masts
    for rx, ry, rh in [(445, -35, 92), (510, 55, 84), (565, -75, 72), (485, 135, 68)]:
        _add_beam(cb["steel"], (rx, ry, 0.0), (rx + 9.0, ry - 4.0, rh), 3.4)
        _add_cyl(cb["paint"], (rx + 6.5, ry - 3.0, rh * 0.72), 14.0, 2.0, 5.2, segs=12, rot=(1.1, 0.2, 0.35))
        _add_box(cb["accent"], (rx, ry, 7.0), (16.0, 14.0, 14.0))

    for i in range(18):
        _add_ice_shard(cb["ice"], (rng.uniform(-540, 540), rng.uniform(-170, 170), rng.uniform(4.0, 10.0)), rng.uniform(5.0, 10.0), rng.uniform(14.0, 32.0), rot=(rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0, math.pi)))
    return cb.finalize()


# ---------------------------------------------------------------------------
# Cinematic 21:9 Far-View Train-Perspective Cycles GPU Renderer (1920x820)
# ---------------------------------------------------------------------------

WIDE_LIGHTING = {
    "europe": {
        "sky_lo": (0.30, 0.40, 0.54), "sky_hi": (0.07, 0.12, 0.22),
        "sun": (0.92, 0.95, 1.00), "sun_energy": 5.0,
        "rim": (0.40, 0.68, 1.00), "ground": (0.76, 0.83, 0.90),
    },
    "asia": {
        "sky_lo": (0.24, 0.30, 0.44), "sky_hi": (0.06, 0.09, 0.18),
        "sun": (0.88, 0.92, 1.00), "sun_energy": 4.8,
        "rim": (0.94, 0.36, 0.48), "ground": (0.70, 0.78, 0.88),
    },
    "africa": {
        "sky_lo": (0.46, 0.37, 0.32), "sky_hi": (0.14, 0.13, 0.18),
        "sun": (1.00, 0.86, 0.72), "sun_energy": 5.4,
        "rim": (0.48, 0.74, 0.94), "ground": (0.79, 0.74, 0.67),
    },
    "north_america": {
        "sky_lo": (0.32, 0.38, 0.50), "sky_hi": (0.08, 0.12, 0.22),
        "sun": (0.96, 0.89, 0.84), "sun_energy": 5.1,
        "rim": (0.42, 0.72, 1.00), "ground": (0.75, 0.83, 0.90),
    },
    "south_america": {
        "sky_lo": (0.26, 0.40, 0.48), "sky_hi": (0.07, 0.13, 0.21),
        "sun": (0.88, 0.96, 1.00), "sun_energy": 5.0,
        "rim": (0.34, 0.84, 0.96), "ground": (0.74, 0.83, 0.88),
    },
    "oceania": {
        "sky_lo": (0.36, 0.36, 0.46), "sky_hi": (0.09, 0.12, 0.21),
        "sun": (1.00, 0.88, 0.78), "sun_energy": 5.1,
        "rim": (0.38, 0.74, 1.00), "ground": (0.75, 0.83, 0.91),
    },
    "antarctica": {
        "sky_lo": (0.22, 0.38, 0.56), "sky_hi": (0.05, 0.12, 0.25),
        "sun": (0.82, 0.93, 1.00), "sun_energy": 4.9,
        "rim": (0.28, 0.84, 1.00), "ground": (0.83, 0.90, 0.97),
    },
}


def _render_far_train_preview_png(
    continent_id: str,
    asset_id: str,
    mins: Vector,
    maxs: Vector,
    samples: int,
) -> Path:
    """Renders a 1920x820 cinematic 21:9 FAR-VIEW vista from ~680m off to the side
    at low-mid train-viaduct height, showing the entire 1.15km sparse cityscape
    across an endless frozen plain with distant mountain silhouettes."""
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out_png = PREVIEW_DIR / f"{asset_id}_preview.png"
    scene = bpy.context.scene
    temp_objs: List[bpy.types.Object] = []
    cfg = WIDE_LIGHTING[continent_id]

    center = (mins + maxs) * 0.5
    size = maxs - mins

    # Vast 5 km x 4 km snowfield plain with soft distant mountain range far behind the city (+Y)
    bm_g = bmesh.new()
    gx_n, gy_n = 54, 42
    span_x, span_y = 4800.0, 3800.0
    verts_grid: List[List[bmesh.types.BMVert]] = []
    seed = sum(ord(c) for c in continent_id) * 5
    for iy in range(gy_n):
        row = []
        ty = iy / float(gy_n - 1) - 0.5
        for ix in range(gx_n):
            tx = ix / float(gx_n - 1) - 0.5
            px = center.x + tx * span_x
            py = center.y + ty * span_y
            # Keep city footprint flat at z = -0.05; rise dramatic glacial mountains behind (+Y > 420m)
            n1 = noise.noise(Vector((px * 0.0014 + seed, py * 0.0014, 0.3)))
            n2 = noise.noise(Vector((px * 0.0042 - seed, py * 0.0042, 1.1)))
            back_k = max(0.0, min(1.0, (py - 340.0) / 1100.0))
            side_k = max(0.0, min(1.0, (abs(px) - 720.0) / 1200.0))
            mtn = (back_k ** 1.4) * (160.0 + max(0.0, n1 + 0.45) * 320.0 + abs(n2) * 85.0)
            mtn += (side_k ** 1.6) * (45.0 + max(0.0, n1 + 0.3) * 140.0)
            # Gentle snow undulations outside city center
            undul = max(0.0, min(1.0, (abs(py) - 210.0) / 260.0)) * (n2 * 6.0)
            pz = -0.05 + mtn + undul
            row.append(bm_g.verts.new((px, py, pz)))
        verts_grid.append(row)
    for iy in range(gy_n - 1):
        for ix in range(gx_n - 1):
            bm_g.faces.new([
                verts_grid[iy][ix],
                verts_grid[iy][ix + 1],
                verts_grid[iy + 1][ix + 1],
                verts_grid[iy + 1][ix],
            ])
    g_mat = make_pbr_mat("__prev_snow_ground", cfg["ground"], metallic=0.02, roughness=0.92)
    temp_objs.append(_finalize_bm("__prev_ground", bm_g, g_mat, smooth=True))

    # Foreground rail viaduct hint at Y = -540m so the scale reads instantly from a train perspective!
    bm_rail = bmesh.new()
    _add_box(bm_rail, (0.0, -560.0, 22.0), (1400.0, 7.0, 2.2))
    for rx in range(-600, 640, 80):
        _add_box(bm_rail, (float(rx), -560.0, 11.0), (4.2, 5.2, 22.0))
    rail_mat = make_pbr_mat("__prev_rail", (0.16, 0.19, 0.24), metallic=0.55, roughness=0.65)
    temp_objs.append(_finalize_bm("__prev_rail_hint", bm_rail, rail_mat, smooth=False))

    # Gradient apocalyptic horizon sky
    world = bpy.data.worlds.new("__prev_world")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*cfg["sky_lo"], 1.0)
    ramp.color_ramp.elements[1].position = 0.36
    ramp.color_ramp.elements[1].color = (*cfg["sky_hi"], 1.0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.4
    wout = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    # Low raking polar sun casting dramatic long shadows across the sparse city plain
    sun_d = bpy.data.lights.new("__prev_sun", type="SUN")
    sun_d.energy = cfg["sun_energy"]
    sun_d.color = cfg["sun"]
    sun_d.angle = math.radians(2.2)
    sun_o = bpy.data.objects.new("__prev_sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(72), math.radians(8), math.radians(-48)), "XYZ")
    temp_objs.append(sun_o)

    # Far-view train-perspective camera: ~760m out, ~145m elevation looking slightly down across 1.2km skyline!
    cam_d = bpy.data.cameras.new("__prev_cam")
    cam_d.lens = 24.0
    cam_d.clip_end = 9000.0
    cam_o = bpy.data.objects.new("__prev_cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_pos = Vector((center.x + 120.0, -760.0, 155.0))
    target = Vector((center.x, 45.0, size.z * 0.22))
    cam_o.location = cam_pos
    cam_o.rotation_euler = (target - cam_pos).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_o
    temp_objs.append(cam_o)

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 820
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out_png)
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    prev_samples = scene.cycles.samples
    scene.cycles.samples = max(32, int(samples))
    bpy.ops.render.render(write_still=True)
    scene.cycles.samples = prev_samples

    for o in temp_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    scene.camera = None
    bpy.data.worlds.remove(world, do_unlink=True)
    print(f"[Preview] Rendered {out_png} ({out_png.stat().st_size / 1024:.1f} KB)", flush=True)
    return out_png


WIDE_CITIES = [
    ("europe", "apoc_wide_city_europe", build_wide_city_europe),
    ("asia", "apoc_wide_city_asia", build_wide_city_asia),
    ("africa", "apoc_wide_city_africa", build_wide_city_africa),
    ("north_america", "apoc_wide_city_north_america", build_wide_city_north_america),
    ("south_america", "apoc_wide_city_south_america", build_wide_city_south_america),
    ("oceania", "apoc_wide_city_oceania", build_wide_city_oceania),
    ("antarctica", "apoc_wide_city_antarctica", build_wide_city_antarctica),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & render 7 wide, sparse far-view continent cities")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--bake-res", type=int, default=1024)
    parser.add_argument("--only", type=str, default="")
    parser.add_argument("--render-previews", action="store_true")
    parser.add_argument("--promote", action="store_true")
    args = parser.parse_args(parse_script_args())

    only_set = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else set()
    targets = [(cid, aid, fn) for cid, aid, fn in WIDE_CITIES if not only_set or cid in only_set or aid in only_set]

    DRAFT_GLB_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    if args.promote:
        GODOT_BIOMES_DIR.mkdir(parents=True, exist_ok=True)
        (MODELS_3D_DIR / "biomes").mkdir(parents=True, exist_ok=True)

    summary = []
    for cid, aid, builder in targets:
        print(f"\n=== [{cid.upper()}] Building WIDE SPARSE CITY {aid} ===", flush=True)
        reset_scene()
        gpu_info = configure_cycles_gpu(samples=args.samples)
        bpy.context.scene.cycles.denoiser = "OPENIMAGEDENOISE"
        gpu_tag = str(gpu_info.get("device_type", "CPU")).lower()

        objs = builder()
        mins, maxs = _ground_scene_objects(objs)
        size = maxs - mins
        tris, degen = _audit_meshes(objs)
        print(
            f"  Audit: meshes={len(objs)} tris={tris} degen={degen} "
            f"min_z={mins.z:.4f} size=({size.x:.1f} x {size.y:.1f} x {size.z:.1f})m",
            flush=True,
        )

        if args.bake_res > 0:
            bake_ao_lightmap_gpu(objs, f"{aid}_ao", res=args.bake_res, samples=max(16, min(32, args.samples)))

        preview_path = None
        if args.render_previews:
            preview_path = _render_far_train_preview_png(cid, aid, mins, maxs, samples=args.samples)

        out_draft = DRAFT_GLB_DIR / f"{aid}.glb"
        export_glb(out_draft, use_selection=False, export_animations=False)
        glb_kb = round(out_draft.stat().st_size / 1024.0, 1)

        if args.promote:
            out_three = MODELS_3D_DIR / "biomes" / f"{aid}.glb"
            out_godot = GODOT_BIOMES_DIR / f"{aid}.glb"
            shutil.copy2(out_draft, out_three)
            shutil.copy2(out_draft, out_godot)
            update_manifest("biomes", aid, generated_by=f"colab-cycles-{gpu_tag}", schema_version=3)

        summary.append({
            "continent": cid,
            "asset_id": aid,
            "meshes": len(objs),
            "tris": tris,
            "degen": degen,
            "size_m": [round(size.x, 1), round(size.y, 1), round(size.z, 1)],
            "glb_kb": glb_kb,
            "preview_kb": round(preview_path.stat().st_size / 1024.0, 1) if preview_path else 0.0,
            "gpu": gpu_tag,
        })

    report_path = DRAFT_GLB_DIR.parent / "draft_report.json"
    report_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\n[Wide Cities Draft] Completed {len(summary)} asset(s). Report -> {report_path}", flush=True)


if __name__ == "__main__":
    main()
