"""Headless Blender Cycles GPU builder for the Asia continent landmark:
Mount Fuji & Great Vermilion Torii Gate & 5-Tier Snow Pagoda.

Coordinate Contract (glTF export_yup=True):
  Blender (X, Y, Z) -> Three.js (X, Z, -Y)
  - Height runs along Blender +Z (base at Z = 0, Mount Fuji summit ~ Z = 56.0 m)
  - Front facing Three.js +Z maps to Blender -Y

Usage:
  blender -b -P blender/colab_gpu/continents/asia_landmark.py -- --samples 64 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
COLAB_GPU_DIR = SCRIPT_DIR.parent
if str(COLAB_GPU_DIR) not in sys.path:
    sys.path.insert(0, str(COLAB_GPU_DIR))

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


def _link_mesh(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, location: Tuple[float, float, float] = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _fuji_radius(t: float, base_r: float, crater_r: float) -> float:
    return crater_r + (base_r - crater_r) * math.pow(max(0.0, 1.0 - t), 1.72)


def _build_mount_fuji(
    center: Tuple[float, float, float],
    mats: dict,
    objs: List[bpy.types.Object],
) -> None:
    cx, cy, cz = center
    base_r = 35.8
    crater_r = 5.1
    height = 54.5
    rad_segs = 56
    h_segs = 26

    # Volcanic basalt concave cone with fluted gullies and caldera depression
    bm = bmesh.new()
    rings: List[List[bmesh.types.BMVert]] = []

    for ri in range(h_segs + 3):
        ring: List[bmesh.types.BMVert] = []
        for si in range(rad_segs):
            theta = (si / rad_segs) * math.tau
            if ri <= h_segs:
                t = ri / h_segs
                flute = (
                    math.sin(theta * 11.0 + 0.4) * 0.72
                    + math.sin(theta * 19.0 - 0.7) * 0.36
                    + math.cos(theta * 6.0 + 1.2) * 0.85
                ) * math.pow(1.0 - t * 0.65, 1.2) * (0.25 + 0.75 * t)
                hoei = (
                    math.exp(-((theta - 0.35) ** 2) / 0.14)
                    * math.exp(-((t - 0.42) ** 2) / 0.022)
                    * 2.6
                )
                r = _fuji_radius(t, base_r, crater_r) + flute + hoei
                rim_wave = (
                    ((t - 0.85) / 0.15) * (math.sin(theta * 5.0 + 0.9) * 0.64 + math.cos(theta * 3.0) * 0.5)
                    if t > 0.85
                    else 0.0
                )
                z = height * t + rim_wave
            elif ri == h_segs + 1:
                r = crater_r * 0.76
                z = height - 0.7
            else:
                r = 0.25
                z = height - 3.9
            ring.append(bm.verts.new((math.cos(theta) * r, math.sin(theta) * r, z)))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        for si in range(rad_segs):
            sn = (si + 1) % rad_segs
            bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]))

    objs.append(_link_mesh("Fuji_Basalt_Cone", bm, mats["basalt"], (cx, cy, cz)))

    # Dark inner crater bowl
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=28,
        radius=crater_r * 0.78,
        depth=3.2,
        location=(cx, cy, cz + height - 2.4),
    )
    bowl = bpy.context.active_object
    bowl.name = "Fuji_Crater_Bowl"
    bowl.scale = (1.0, 1.0, 1.0)
    bowl.data.materials.append(mats["basalt_dark"])
    objs.append(bowl)

    # Thick sculpted snow-cap mantle with classic radial tongues
    bm_snow = bmesh.new()
    s_rings: List[List[bmesh.types.BMVert]] = []
    v_steps = 16
    for vi in range(v_steps + 1):
        v = vi / v_steps
        ring = []
        for si in range(rad_segs):
            theta = (si / rad_segs) * math.tau
            edge_t = (
                0.44
                + math.sin(theta * 9.0 + 0.5) * 0.068
                + math.cos(theta * 14.0 - 0.9) * 0.036
                + math.sin(theta * 5.0 + 1.7) * 0.042
            )
            t = edge_t + (1.0 - edge_t) * min(v / 0.92, 1.0)
            flute = (
                math.sin(theta * 11.0 + 0.4) * 0.72
                + math.sin(theta * 19.0 - 0.7) * 0.36
                + math.cos(theta * 6.0 + 1.2) * 0.85
            ) * math.pow(1.0 - t * 0.65, 1.2) * (0.25 + 0.75 * t)
            hoei = (
                math.exp(-((theta - 0.35) ** 2) / 0.14)
                * math.exp(-((t - 0.42) ** 2) / 0.022)
                * 2.6
            )
            rim_wave = (
                ((t - 0.85) / 0.15) * (math.sin(theta * 5.0 + 0.9) * 0.64 + math.cos(theta * 3.0) * 0.5)
                if t > 0.85
                else 0.0
            )
            if v <= 0.92:
                thick = 0.48 + 0.82 * math.sin((v / 0.92) * math.pi * 0.88)
                r = _fuji_radius(t, base_r, crater_r) + flute + hoei + thick
                z = height * t + rim_wave + (-0.3 if vi == 0 else 0.35)
            else:
                inner_lerp = (v - 0.92) / 0.08
                outer_r = crater_r + 0.52 + flute * 0.3
                r = outer_r * (1.0 - inner_lerp) + (crater_r * 0.72) * inner_lerp
                z = height + rim_wave + 0.52 - inner_lerp * 1.05
            ring.append(bm_snow.verts.new((math.cos(theta) * r, math.sin(theta) * r, z)))
        s_rings.append(ring)

    for vi in range(len(s_rings) - 1):
        for si in range(rad_segs):
            sn = (si + 1) % rad_segs
            bm_snow.faces.new((s_rings[vi][si], s_rings[vi][sn], s_rings[vi + 1][sn], s_rings[vi + 1][si]))

    objs.append(_link_mesh("Fuji_Snow_Cap", bm_snow, mats["snow"], (cx, cy, cz)))

    # Surrounding lower volcanic snow ridges
    for i in range(6):
        ang = (i / 6.0) * math.tau + 0.3
        dist = 25.5 + (i % 2) * 2.8
        bpy.ops.mesh.primitive_cone_add(
            vertices=10,
            radius1=10.5 + (i % 2) * 3.4,
            radius2=1.2,
            depth=9.0,
            location=(cx + math.cos(ang) * dist, cy + math.sin(ang) * dist, cz + 4.0),
        )
        ridge = bpy.context.active_object
        ridge.name = f"Fuji_Flank_Ridge_{i}"
        ridge.scale = (1.45, 1.1, 0.85)
        ridge.rotation_euler = (0.0, 0.0, ang)
        ridge.data.materials.append(mats["basalt"] if i % 2 == 0 else mats["snow"])
        objs.append(ridge)


def _add_curved_beam(
    name: str,
    half_span: float,
    height: float,
    depth: float,
    arch_lift: float,
    tip_flare: float,
    segments: int,
    mat: bpy.types.Material,
    location: Tuple[float, float, float],
    rot_z: float,
) -> bpy.types.Object:
    bm = bmesh.new()
    rings_meta: List[Tuple[float, float]] = []
    for i in range(segments + 1):
        s = (i / segments) * 2.0 - 1.0
        abs_s = abs(s)
        x = s * half_span
        extra = math.pow((abs_s - 0.72) / 0.28, 2.0) * tip_flare if abs_s > 0.72 else 0.0
        z = arch_lift * s * s + extra
        rings_meta.append((x, z))

    hh = height * 0.5
    hd = depth * 0.5
    vert_rings: List[List[bmesh.types.BMVert]] = []
    for i, (x, z) in enumerate(rings_meta):
        prev_pt = rings_meta[max(0, i - 1)]
        next_pt = rings_meta[min(segments, i + 1)]
        tx = next_pt[0] - prev_pt[0]
        tz = next_pt[1] - prev_pt[1]
        length = math.hypot(tx, tz) or 1.0
        nx = -tz / length
        nz = tx / length
        s = abs((i / segments) * 2.0 - 1.0)
        ht = hh * (1.0 - 0.14 * s * s)
        dt = hd * (0.94 + 0.12 * s * s)
        v0 = bm.verts.new((x - nx * ht, -dt, z - nz * ht))
        v1 = bm.verts.new((x - nx * ht, dt, z - nz * ht))
        v2 = bm.verts.new((x + nx * ht, dt, z + nz * ht))
        v3 = bm.verts.new((x + nx * ht, -dt, z + nz * ht))
        vert_rings.append([v0, v1, v2, v3])

    for i in range(segments):
        a = vert_rings[i]
        b = vert_rings[i + 1]
        bm.faces.new((a[0], a[1], b[1], b[0]))
        bm.faces.new((a[1], a[2], b[2], b[1]))
        bm.faces.new((a[2], a[3], b[3], b[2]))
        bm.faces.new((a[3], a[0], b[0], b[3]))
    bm.faces.new(tuple(reversed(vert_rings[0])))
    bm.faces.new(tuple(vert_rings[-1]))

    obj = _link_mesh(name, bm, mat, location)
    obj.rotation_euler = (0.0, 0.0, rot_z)
    return obj


def _build_stone_toro(
    prefix: str,
    loc: Tuple[float, float, float],
    scale: float,
    mats: dict,
    objs: List[bpy.types.Object],
) -> None:
    ox, oy, oz = loc
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.55 * scale, depth=0.35 * scale, location=(ox, oy, oz + 0.18 * scale))
    plinth = bpy.context.active_object
    plinth.name = f"{prefix}_Plinth"
    plinth.data.materials.append(mats["stone_light"])
    objs.append(plinth)

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22 * scale, depth=1.35 * scale, location=(ox, oy, oz + 0.98 * scale))
    post = bpy.context.active_object
    post.name = f"{prefix}_Post"
    post.data.materials.append(mats["stone_light"])
    objs.append(post)

    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.48 * scale, depth=0.26 * scale, location=(ox, oy, oz + 1.72 * scale))
    plat = bpy.context.active_object
    plat.name = f"{prefix}_Platform"
    plat.data.materials.append(mats["stone_light"])
    objs.append(plat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.28 * scale, depth=0.46 * scale, location=(ox, oy, oz + 2.08 * scale))
    glow = bpy.context.active_object
    glow.name = f"{prefix}_Firebox"
    glow.data.materials.append(mats["lantern_glow"])
    objs.append(glow)

    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.82 * scale, radius2=0.14 * scale, depth=0.52 * scale, location=(ox, oy, oz + 2.52 * scale))
    roof = bpy.context.active_object
    roof.name = f"{prefix}_Roof"
    roof.data.materials.append(mats["stone_light"])
    objs.append(roof)

    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.76 * scale, radius2=0.08 * scale, depth=0.3 * scale, location=(ox, oy, oz + 2.66 * scale))
    rsnow = bpy.context.active_object
    rsnow.name = f"{prefix}_Snow"
    rsnow.data.materials.append(mats["snow"])
    objs.append(rsnow)


def _build_torii_gate(
    center: Tuple[float, float, float],
    rot_z: float,
    mats: dict,
    objs: List[bpy.types.Object],
) -> None:
    cx, cy, cz = center
    rot_m = Matrix.Rotation(rot_z, 4, "Z")

    def place_local(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        v = rot_m @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

    # Stepped base apron
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, 0.65))
    pad = bpy.context.active_object
    pad.name = "Torii_Pad"
    pad.scale = (24.0, 11.0, 1.3)
    pad.rotation_euler = (0.0, 0.0, rot_z)
    bpy.ops.object.transform_apply(scale=True)
    pad.data.materials.append(mats["stone"])
    objs.append(pad)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, 1.35))
    psnow = bpy.context.active_object
    psnow.name = "Torii_Pad_Snow"
    psnow.scale = (24.4, 11.4, 0.45)
    psnow.rotation_euler = (0.0, 0.0, rot_z)
    bpy.ops.object.transform_apply(scale=True)
    psnow.data.materials.append(mats["snow"])
    objs.append(psnow)

    pillar_span = 6.85
    pillar_h = 18.2
    batter = 0.052

    for side in (-1, 1):
        label = "L" if side < 0 else "R"
        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=1.58, depth=4.0, location=place_local(side * pillar_span, 0.0, 2.8))
        sbase = bpy.context.active_object
        sbase.name = f"Torii_Base_{label}"
        sbase.data.materials.append(mats["stone_light"])
        objs.append(sbase)

        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=1.48, depth=0.82, location=place_local(side * pillar_span, 0.0, 4.8))
        band = bpy.context.active_object
        band.name = f"Torii_BaseBand_{label}"
        band.data.materials.append(mats["lacquer"])
        objs.append(band)

        bpy.ops.mesh.primitive_cone_add(
            vertices=16,
            radius1=1.24,
            radius2=1.06,
            depth=pillar_h,
            location=place_local(side * (pillar_span - 0.46), 0.0, 11.6),
        )
        pillar = bpy.context.active_object
        pillar.name = f"Torii_Pillar_{label}"
        pillar.rotation_euler = (0.0, -side * batter, rot_z)
        pillar.data.materials.append(mats["vermilion"])
        objs.append(pillar)

        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=1.28, depth=1.05, location=place_local(side * (pillar_span - 0.92), 0.0, 19.7))
        daiwa = bpy.context.active_object
        daiwa.name = f"Torii_Daiwa_{label}"
        daiwa.data.materials.append(mats["lacquer"])
        objs.append(daiwa)

        # Locking wedge (kusabi)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(side * (pillar_span - 0.74), 0.0, 16.5))
        wedge = bpy.context.active_object
        wedge.name = f"Torii_Kusabi_{label}"
        wedge.scale = (1.05, 1.85, 2.05)
        wedge.rotation_euler = (0.0, 0.0, rot_z)
        bpy.ops.object.transform_apply(scale=True)
        wedge.data.materials.append(mats["lacquer"])
        objs.append(wedge)

        # Hanging amber chochin lantern
        lx = side * 3.7
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.14, depth=2.1, location=place_local(lx, -0.25, 14.9))
        cord = bpy.context.active_object
        cord.name = f"Torii_LanternCord_{label}"
        cord.data.materials.append(mats["lacquer"])
        objs.append(cord)

        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.72, depth=1.85, location=place_local(lx, -0.25, 13.45))
        lantern = bpy.context.active_object
        lantern.name = f"Torii_Lantern_{label}"
        lantern.data.materials.append(mats["lantern_glow"])
        objs.append(lantern)

        # Flanking stone toro
        _build_stone_toro(f"Torii_Toro_{label}", place_local(side * 10.1, -3.7, 1.2), 2.1, mats, objs)

    # Lower tie beam (nuki) + snow
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, 16.5))
    nuki = bpy.context.active_object
    nuki.name = "Torii_Nuki"
    nuki.scale = (18.6, 1.4, 1.32)
    nuki.rotation_euler = (0.0, 0.0, rot_z)
    bpy.ops.object.transform_apply(scale=True)
    nuki.data.materials.append(mats["vermilion"])
    objs.append(nuki)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, 17.34))
    nuki_snow = bpy.context.active_object
    nuki_snow.name = "Torii_Nuki_Snow"
    nuki_snow.scale = (18.3, 1.5, 0.52)
    nuki_snow.rotation_euler = (0.0, 0.0, rot_z)
    bpy.ops.object.transform_apply(scale=True)
    nuki_snow.data.materials.append(mats["snow"])
    objs.append(nuki_snow)

    # Curved double upper lintels: shimaki + kasagi + snow cap
    objs.append(_add_curved_beam("Torii_Shimaki", 11.3, 1.28, 2.08, 1.4, 1.28, 16, mats["vermilion"], (cx, cy, cz + 20.2), rot_z))
    objs.append(_add_curved_beam("Torii_Kasagi", 12.4, 1.38, 3.02, 1.62, 1.62, 18, mats["lacquer"], (cx, cy, cz + 21.4), rot_z))
    objs.append(_add_curved_beam("Torii_Kasagi_Snow", 12.3, 0.82, 2.78, 1.62, 1.62, 18, mats["snow"], (cx, cy, cz + 22.38), rot_z))

    # Central golden tablet (gakuzuka)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, -0.45, 18.5))
    tframe = bpy.context.active_object
    tframe.name = "Torii_Tablet_Frame"
    tframe.scale = (2.55, 1.35, 3.36)
    tframe.rotation_euler = (0.08, 0.0, rot_z)
    bpy.ops.object.transform_apply(scale=True)
    tframe.data.materials.append(mats["lacquer"])
    objs.append(tframe)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, -1.16, 18.5))
    tface = bpy.context.active_object
    tface.name = "Torii_Tablet_Gold"
    tface.scale = (1.85, 0.45, 2.66)
    tface.rotation_euler = (0.08, 0.0, rot_z)
    bpy.ops.object.transform_apply(scale=True)
    tface.data.materials.append(mats["gold"])
    objs.append(tface)


def _add_pagoda_roof(
    name: str,
    outer_half: float,
    inner_half: float,
    roof_h: float,
    corner_flare: float,
    corner_lift: float,
    mat: bpy.types.Material,
    location: Tuple[float, float, float],
    rot_z: float,
) -> bpy.types.Object:
    bm = bmesh.new()
    segs_side = 6
    ring_pts = segs_side * 4
    rings = 6

    def perim(k: int, half: float) -> Tuple[float, float]:
        side = k // segs_side
        t = ((k % segs_side) / segs_side) * 2.0 - 1.0
        if side == 0:
            return (half, t * half)
        if side == 1:
            return (-t * half, half)
        if side == 2:
            return (-half, -t * half)
        return (t * half, -half)

    vrings: List[List[bmesh.types.BMVert]] = []
    for ri in range(rings + 1):
        v = ri / rings
        half = outer_half * (1.0 - v) + inner_half * v
        z_base = roof_h * math.pow(v, 0.72)
        ew = math.pow(1.0 - v, 2.2)
        ring = []
        for k in range(ring_pts):
            px, py = perim(k, half)
            cf = math.pow((abs(px) / max(half, 1e-4)) * (abs(py) / max(half, 1e-4)), 1.5)
            push = 1.0 + corner_flare * cf * ew
            lift = corner_lift * cf * ew
            ring.append(bm.verts.new((px * push, py * push, z_base + lift)))
        vrings.append(ring)

    for ri in range(rings):
        for k in range(ring_pts):
            kn = (k + 1) % ring_pts
            bm.faces.new((vrings[ri][k], vrings[ri][kn], vrings[ri + 1][kn], vrings[ri + 1][k]))

    c_vert = bm.verts.new((0.0, 0.0, 0.0))
    for k in range(ring_pts):
        kn = (k + 1) % ring_pts
        bm.faces.new((c_vert, vrings[0][kn], vrings[0][k]))

    obj = _link_mesh(name, bm, mat, location)
    obj.rotation_euler = (0.0, 0.0, rot_z)
    return obj


def _build_pagoda(
    center: Tuple[float, float, float],
    rot_z: float,
    mats: dict,
    objs: List[bpy.types.Object],
) -> None:
    cx, cy, cz = center
    rot_m = Matrix.Rotation(rot_z, 4, "Z")

    def place_local(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        v = rot_m @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

    # Stepped granite foundation (kidan)
    for idx, (w, h, zc, mat_key) in enumerate((
        (13.9, 2.08, 1.04, "stone"),
        (14.25, 0.46, 2.2, "snow"),
        (11.9, 1.5, 2.84, "stone"),
    )):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, zc))
        b = bpy.context.active_object
        b.name = f"Pagoda_Kidan_{idx}"
        b.scale = (w, w, h)
        b.rotation_euler = (0.0, 0.0, rot_z)
        bpy.ops.object.transform_apply(scale=True)
        b.data.materials.append(mats[mat_key])
        objs.append(b)

    cur_z = 3.6
    tiers = 5
    for i in range(tiers):
        scale = 1.0 - i * 0.105
        core_w = 8.2 * scale
        story_h = 3.25 * (1.0 - i * 0.04)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, cur_z + story_h * 0.5))
        core = bpy.context.active_object
        core.name = f"Pagoda_Tier{i}_Core"
        core.scale = (core_w, core_w, story_h)
        core.rotation_euler = (0.0, 0.0, rot_z)
        bpy.ops.object.transform_apply(scale=True)
        core.data.materials.append(mats["plaster"])
        objs.append(core)

        # Glowing warm amber shoji windows on all 4 facades
        win_w = core_w * 0.56
        win_h = story_h * 0.56
        win_off = core_w * 0.5 + 0.14
        for fi, (lx, ly, extra_rot) in enumerate((
            (0.0, -win_off, 0.0),
            (0.0, win_off, math.pi),
            (win_off, 0.0, math.pi * 0.5),
            (-win_off, 0.0, -math.pi * 0.5),
        )):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(lx, ly, cur_z + story_h * 0.5))
            pane = bpy.context.active_object
            pane.name = f"Pagoda_Tier{i}_Shoji_{fi}"
            pane.scale = (win_w, 0.36, win_h)
            pane.rotation_euler = (0.0, 0.0, rot_z + extra_rot)
            bpy.ops.object.transform_apply(scale=True)
            pane.data.materials.append(mats["shoji_glow"])
            objs.append(pane)

        # Bracket frieze
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, cur_z + story_h + 0.28))
        frieze = bpy.context.active_object
        frieze.name = f"Pagoda_Tier{i}_Frieze"
        frieze.scale = (core_w + 1.25, core_w + 1.25, 0.82)
        frieze.rotation_euler = (0.0, 0.0, rot_z)
        bpy.ops.object.transform_apply(scale=True)
        frieze.data.materials.append(mats["timber"])
        objs.append(frieze)

        # Swept curved slate roof + bright snow blanket
        outer_half = (8.55 - i * 0.9) * 0.98
        inner_half = core_w * 0.44
        roof_h = 3.95 if i == tiers - 1 else 2.66
        objs.append(_add_pagoda_roof(
            f"Pagoda_Tier{i}_Roof",
            outer_half,
            inner_half,
            roof_h,
            0.24,
            0.94,
            mats["slate"],
            (cx, cy, cur_z + story_h + 0.22),
            rot_z,
        ))
        objs.append(_add_pagoda_roof(
            f"Pagoda_Tier{i}_Snow",
            outer_half * 0.97,
            inner_half * 0.98,
            roof_h * 0.98,
            0.24,
            0.94,
            mats["snow"],
            (cx, cy, cur_z + story_h + 0.64),
            rot_z,
        ))

        cur_z += story_h + (roof_h + 0.22 if i == tiers - 1 else 2.08)

    # Tall bronze sorin finial spire with 9 kurin rings + sacred jewel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=place_local(0.0, 0.0, cur_z + 0.48))
    roban = bpy.context.active_object
    roban.name = "Pagoda_Sorin_Roban"
    roban.scale = (2.42, 2.42, 1.38)
    roban.rotation_euler = (0.0, 0.0, rot_z)
    bpy.ops.object.transform_apply(scale=True)
    roban.data.materials.append(mats["bronze"])
    objs.append(roban)

    spire_h = 9.6
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.44, radius2=0.22, depth=spire_h, location=place_local(0.0, 0.0, cur_z + 1.05 + spire_h * 0.5))
    shaft = bpy.context.active_object
    shaft.name = "Pagoda_Sorin_Shaft"
    shaft.data.materials.append(mats["bronze"])
    objs.append(shaft)

    for r in range(9):
        rz = cur_z + 2.8 + r * 0.61
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.84 - r * 0.028,
            minor_radius=0.14,
            major_segments=14,
            minor_segments=6,
            location=place_local(0.0, 0.0, rz),
        )
        ring = bpy.context.active_object
        ring.name = f"Pagoda_Sorin_Ring_{r}"
        ring.data.materials.append(mats["bronze"])
        objs.append(ring)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.62, location=place_local(0.0, 0.0, cur_z + 1.05 + spire_h))
    jewel = bpy.context.active_object
    jewel.name = "Pagoda_Sorin_Jewel"
    jewel.data.materials.append(mats["bronze"])
    objs.append(jewel)


def build_landmark(
    samples: int = 64,
    bake_res: int = 512,
    render_panorama: bool = True,
) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    mats = {
        "basalt": make_pbr_mat("asia_basalt", (0.18, 0.20, 0.25), roughness=0.92, metallic=0.05),
        "basalt_dark": make_pbr_mat("asia_basalt_dark", (0.12, 0.14, 0.18), roughness=0.95, metallic=0.04),
        "snow": make_pbr_mat("asia_snow", (0.93, 0.96, 0.98), roughness=0.82, metallic=0.02),
        "vermilion": make_pbr_mat("asia_vermilion", (0.79, 0.18, 0.13), roughness=0.48, metallic=0.08),
        "lacquer": make_pbr_mat("asia_lacquer", (0.11, 0.11, 0.13), roughness=0.34, metallic=0.16),
        "stone": make_pbr_mat("asia_stone", (0.21, 0.23, 0.27), roughness=0.90, metallic=0.06),
        "stone_light": make_pbr_mat("asia_stone_light", (0.38, 0.41, 0.46), roughness=0.88, metallic=0.04),
        "plaster": make_pbr_mat("asia_plaster", (0.86, 0.84, 0.80), roughness=0.86, metallic=0.02),
        "timber": make_pbr_mat("asia_timber", (0.17, 0.13, 0.11), roughness=0.82, metallic=0.04),
        "slate": make_pbr_mat("asia_slate", (0.16, 0.19, 0.23), roughness=0.62, metallic=0.22),
        "gold": make_pbr_mat("asia_gold", (0.85, 0.66, 0.30), roughness=0.32, metallic=0.82),
        "bronze": make_pbr_mat("asia_bronze", (0.51, 0.39, 0.22), roughness=0.36, metallic=0.78),
        "shoji_glow": make_pbr_mat(
            "asia_shoji_glow",
            (1.0, 0.82, 0.54),
            roughness=0.4,
            emit=(1.0, 0.62, 0.20),
            emit_strength=2.6,
        ),
        "lantern_glow": make_pbr_mat(
            "asia_lantern_glow",
            (1.0, 0.81, 0.51),
            roughness=0.35,
            emit=(1.0, 0.55, 0.14),
            emit_strength=3.2,
        ),
    }

    objs: List[bpy.types.Object] = []

    # Ground apron linking Fuji, Torii gate, and Pagoda (base at Blender Z = 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=41.5, depth=3.0, location=(0.0, -2.3, 1.5))
    apron = bpy.context.active_object
    apron.name = "Asia_Ground_Apron"
    apron.scale = (1.16, 0.96, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    apron.data.materials.append(mats["basalt"])
    objs.append(apron)

    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=39.8, depth=0.8, location=(0.0, -2.3, 3.2))
    apron_snow = bpy.context.active_object
    apron_snow.name = "Asia_Ground_Snow"
    apron_snow.scale = (1.15, 0.95, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    apron_snow.data.materials.append(mats["snow"])
    objs.append(apron_snow)

    # Coordinate Contract: Three.js -Z is Blender +Y, Three.js +Z is Blender -Y
    _build_mount_fuji((0.0, 14.5, 2.6), mats, objs)
    _build_torii_gate((-17.4, -16.2, 3.35), 0.09, mats, objs)
    _build_pagoda((19.7, -12.8, 3.35), -0.14, mats, objs)

    if bake_res > 0:
        bake_ao_lightmap_gpu(objs, "landmark_asia_ao", res=bake_res, samples=max(24, samples // 2))

    glb_path = MODELS_3D_DIR / "biomes" / "landmark_asia.glb"
    export_glb(glb_path, export_animations=False)
    update_manifest(
        "biomes",
        "landmark_asia",
        generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}",
        schema_version=2,
    )

    if render_panorama:
        render_continent_panorama_gpu(
            out_paths=[
                REPO_ROOT / "public" / "assets" / "biomes" / "asia-far.png",
                REPO_ROOT / "assets" / "biomes" / "asia-far.png",
            ],
            sky_top=(16 / 255.0, 22 / 255.0, 54 / 255.0),
            sky_mid=(96 / 255.0, 52 / 255.0, 84 / 255.0),
            sky_horizon=(236 / 255.0, 152 / 255.0, 128 / 255.0),
            samples=max(16, samples // 2),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Asia Mount Fuji & Torii Pagoda landmark GLB")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--no-panorama", action="store_true")
    args = parser.parse_args(parse_script_args())
    build_landmark(samples=args.samples, bake_res=args.bake_res, render_panorama=not args.no_panorama)


if __name__ == "__main__":
    main()
