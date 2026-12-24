"""Headless Blender 4.3 Cycles GPU builder for the Africa continent landmark:
The Great Pyramids of Giza (Khufu, Khafre, Menkaure + Queen Pyramids) & The Great Sphinx.

Coordinate Contract (glTF export_yup=True):
  Blender (X, Y, Z) -> Three.js (X, Z, -Y)
  - Height runs along Blender +Z (base at Z = 0, summit ~ 52m)
  - Front (Three.js +Z, toward train/camera) faces Blender -Y

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/continents/africa_landmark.py -- --samples 64 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bpy
from mathutils import Vector

COLAB_GPU_DIR = Path(__file__).resolve().parents[1]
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

# Real-world monumental scale matching Three.js landmarkScale = 52
SCALE = 52.0


def _add_box(
    name: str,
    size: Tuple[float, float, float],
    location: Tuple[float, float, float],
    mat: bpy.types.Material,
    rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: Optional[bpy.types.Object] = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def _add_frustum_4(
    name: str,
    r_bot: float,
    r_top: float,
    height: float,
    location: Tuple[float, float, float],
    mat: bpy.types.Material,
    parent: Optional[bpy.types.Object] = None,
) -> bpy.types.Object:
    """Create a square-aligned 4-sided pyramid or stepped masonry tier."""
    bpy.ops.mesh.primitive_cone_add(
        vertices=4,
        radius1=r_bot,
        radius2=r_top,
        depth=height,
        location=location,
        rotation=(0.0, 0.0, math.pi / 4.0),
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def _add_cylinder(
    name: str,
    radius1: float,
    radius2: float,
    depth: float,
    vertices: int,
    location: Tuple[float, float, float],
    mat: bpy.types.Material,
    rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: Optional[bpy.types.Object] = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def _add_sphere(
    name: str,
    scale: Tuple[float, float, float],
    location: Tuple[float, float, float],
    mat: bpy.types.Material,
    segments: int = 12,
    rings: int = 8,
    parent: Optional[bpy.types.Object] = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments,
        ring_count=rings,
        radius=1.0,
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def _build_pyramid(
    prefix: str,
    cx: float,
    cy: float,
    base_z: float,
    radius: float,
    height: float,
    tiers: int,
    cap_ratio: float,
    mats: Dict[str, bpy.types.Material],
    intact_overhang: bool = False,
    granite_band: bool = False,
    edge_beacons: bool = False,
    base_beacons: bool = False,
) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    core_h = height * (1.0 - cap_ratio * 0.4)
    core = _add_frustum_4(
        f"{prefix}_Core",
        radius,
        max(0.01 * radius, radius * (1.0 - core_h / height)),
        core_h,
        (cx, cy, base_z + core_h * 0.5),
        mats["core"],
    )
    objs.append(core)

    max_tier_z = height * (1.0 - cap_ratio)
    for i in range(tiers):
        f0 = i / tiers
        f1 = (i + 0.78) / tiers
        z0 = f0 * max_tier_z
        z1 = f1 * max_tier_z
        tier_h = z1 - z0
        r0 = radius * (1.0 - z0 / height) * 1.018
        r1 = radius * (1.0 - z1 / height) * 1.006
        if granite_band and f0 < 0.22:
            tmat = mats["granite"]
        else:
            tmat = mats["tier"] if i % 2 == 0 else mats["core"]
        tier = _add_frustum_4(
            f"{prefix}_Tier_{i}",
            r0,
            r1,
            tier_h,
            (cx, cy, base_z + z0 + tier_h * 0.5),
            tmat,
        )
        objs.append(tier)

        if i % 2 == 1 and i > 0:
            frost = _add_frustum_4(
                f"{prefix}_Frost_{i}",
                r1 * 1.012,
                r1 * 0.992,
                tier_h * 0.16,
                (cx, cy, base_z + z1 + tier_h * 0.05),
                mats["frost"],
            )
            objs.append(frost)

    # Smooth frosted limestone casing cap / pyramidion
    cap_h = height * cap_ratio
    cap_z = base_z + height - cap_h
    cap_r = radius * (cap_h / height) * (1.09 if intact_overhang else 1.025)
    cap = _add_frustum_4(
        f"{prefix}_Cap",
        cap_r,
        0.002 * radius,
        cap_h,
        (cx, cy, cap_z + cap_h * 0.5),
        mats["cap"],
    )
    objs.append(cap)

    if intact_overhang:
        collar = _add_frustum_4(
            f"{prefix}_CapFrost",
            cap_r * 1.03,
            cap_r * 0.98,
            cap_h * 0.08,
            (cx, cy, cap_z + cap_h * 0.02),
            mats["frost"],
        )
        objs.append(collar)

    side_len = radius * math.sqrt(2.0)
    half_side = side_len * 0.5
    if base_beacons:
        thick = max(0.008 * SCALE, radius * 0.028)
        strip_len = side_len * 0.72
        for idx, (ox, oy, rz) in enumerate(
            (
                (0.0, -half_side - thick * 0.7, 0.0),
                (0.0, half_side + thick * 0.7, 0.0),
                (half_side + thick * 0.7, 0.0, math.pi / 2.0),
                (-half_side - thick * 0.7, 0.0, math.pi / 2.0),
            )
        ):
            objs.append(
                _add_box(
                    f"{prefix}_BaseBeacon_{idx}",
                    (strip_len, thick, thick * 0.65),
                    (cx + ox, cy + oy, base_z + thick * 0.35),
                    mats["beacon"],
                    rotation=(0.0, 0.0, rz),
                )
            )

    if edge_beacons:
        start_f = 0.04
        end_f = 0.84
        for idx, (sx, sy) in enumerate(((1, -1), (-1, -1), (-1, 1), (1, 1))):
            p0 = Vector(
                (
                    cx + sx * half_side * (1.0 - start_f) * 1.015,
                    cy + sy * half_side * (1.0 - start_f) * 1.015,
                    base_z + height * start_f,
                )
            )
            p1 = Vector(
                (
                    cx + sx * half_side * (1.0 - end_f) * 1.015,
                    cy + sy * half_side * (1.0 - end_f) * 1.015,
                    base_z + height * end_f,
                )
            )
            vec = p1 - p0
            length = vec.length
            mid = (p0 + p1) * 0.5
            rot = vec.normalized().to_track_quat("Z", "Y").to_euler()
            rail_w = 0.008 * SCALE
            objs.append(
                _add_box(
                    f"{prefix}_EdgeBeacon_{idx}",
                    (rail_w, rail_w, length),
                    (mid.x, mid.y, mid.z),
                    mats["beacon"],
                    rotation=(rot.x, rot.y, rot.z),
                )
            )

    return objs


def _build_sphinx(
    origin: Tuple[float, float, float],
    yaw_rad: float,
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build the crouched Great Sphinx facing local -Y (maps to Three.js +Z)."""
    s = SCALE
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=origin)
    root = bpy.context.active_object
    root.name = "GreatSphinx_Root"
    root.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    objs: List[bpy.types.Object] = []

    def bx(
        name: str,
        size: Tuple[float, float, float],
        loc: Tuple[float, float, float],
        mat: bpy.types.Material,
        rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> None:
        objs.append(
            _add_box(
                name,
                (size[0] * s, size[1] * s, size[2] * s),
                (origin[0] + loc[0] * s, origin[1] + loc[1] * s, origin[2] + loc[2] * s),
                mat,
                rotation=rot,
                parent=root,
            )
        )

    # Note: local -Y is front (matching Three.js +Z)
    # Solar uplight plinth
    bx("Sphinx_PlinthBase", (0.24, 0.44, 0.014), (0.0, -0.01, 0.007), mats["basalt"])
    bx("Sphinx_PlinthTop", (0.21, 0.40, 0.012), (0.0, -0.01, 0.020), mats["dark_stone"])
    bx("Sphinx_FrontLight", (0.185, 0.009, 0.006), (0.0, -0.215, 0.016), mats["beacon"])
    for side in (-1, 1):
        side_lbl = "L" if side < 0 else "R"
        bx(f"Sphinx_SideLight_{side_lbl}", (0.009, 0.34, 0.006), (side * 0.109, -0.02, 0.016), mats["beacon"])
        bx(f"Sphinx_Sconce_{side_lbl}", (0.016, 0.016, 0.014), (side * 0.095, -0.18, 0.029), mats["beacon"])

    pz = 0.026

    # Outstretched lion paws
    for side in (-1, 1):
        side_lbl = "L" if side < 0 else "R"
        px = side * 0.056
        bx(f"Sphinx_Foreleg_{side_lbl}", (0.044, 0.155, 0.036), (px, -0.105, pz + 0.018), mats["sandstone"])
        bx(f"Sphinx_Forearm_{side_lbl}", (0.040, 0.105, 0.016), (px, -0.075, pz + 0.038), mats["dark_stone"])
        bx(f"Sphinx_Paw_{side_lbl}", (0.052, 0.046, 0.028), (px, -0.175, pz + 0.014), mats["sandstone"])
        for t_idx, toe in enumerate((-0.015, 0.0, 0.015)):
            bx(
                f"Sphinx_Toe_{side_lbl}_{t_idx}",
                (0.011, 0.022, 0.020),
                (px + toe, -0.194, pz + 0.010),
                mats["dark_stone"],
            )
        bx(f"Sphinx_PawFrost_{side_lbl}", (0.042, 0.034, 0.005), (px, -0.170, pz + 0.030), mats["frost"])

    # Dream Stele between paws
    bx("Sphinx_DreamStele", (0.032, 0.009, 0.062), (0.0, -0.118, pz + 0.031), mats["granite"])
    stele_cap = _add_cylinder(
        "Sphinx_DreamSteleCap",
        0.016 * s,
        0.016 * s,
        0.009 * s,
        12,
        (origin[0], origin[1] - 0.118 * s, origin[2] + (pz + 0.062) * s),
        mats["granite"],
        rotation=(math.pi / 2.0, 0.0, 0.0),
        parent=root,
    )
    objs.append(stele_cap)

    # Torso, stratified ribcage, spine, frost mantle, haunches & curled tail
    bx("Sphinx_Shoulder", (0.142, 0.105, 0.098), (0.0, -0.025, pz + 0.052), mats["sandstone"])
    bx("Sphinx_MidRib", (0.128, 0.115, 0.088), (0.0, 0.068, pz + 0.044), mats["dark_stone"])
    bx("Sphinx_Strata", (0.132, 0.220, 0.014), (0.0, 0.035, pz + 0.056), mats["sandstone"])
    bx("Sphinx_Spine", (0.110, 0.195, 0.028), (0.0, 0.042, pz + 0.094), mats["sandstone"])
    bx("Sphinx_BackFrost", (0.096, 0.178, 0.008), (0.0, 0.044, pz + 0.110), mats["frost"])
    bx("Sphinx_Rump", (0.136, 0.088, 0.082), (0.0, 0.142, pz + 0.041), mats["sandstone"])
    for side in (-1, 1):
        side_lbl = "L" if side < 0 else "R"
        haunch = _add_sphere(
            f"Sphinx_Haunch_{side_lbl}",
            (0.033 * s, 0.066 * s, 0.044 * s),
            (origin[0] + side * 0.060 * s, origin[1] + 0.118 * s, origin[2] + (pz + 0.042) * s),
            mats["dark_stone"],
            parent=root,
        )
        objs.append(haunch)
    bx("Sphinx_Tail", (0.020, 0.105, 0.018), (0.080, 0.125, pz + 0.016), mats["sandstone"], rot=(0.0, 0.0, 0.18))

    # Proud upright chest
    bx("Sphinx_Chest", (0.118, 0.048, 0.092), (0.0, -0.072, pz + 0.072), mats["sandstone"], rot=(-0.16, 0.0, 0.0))
    bx("Sphinx_ChestFrost", (0.100, 0.036, 0.008), (0.0, -0.064, pz + 0.116), mats["frost"])

    # Neck
    neck = _add_cylinder(
        "Sphinx_Neck",
        0.042 * s,
        0.030 * s,
        0.036 * s,
        10,
        (origin[0], origin[1] - 0.042 * s, origin[2] + (pz + 0.124) * s),
        mats["dark_stone"],
        parent=root,
    )
    objs.append(neck)

    # Head, face features, ceremonial beard, flared Nemes headdress & lapis stripes
    hz = pz + 0.168
    hy = -0.046
    bx("Sphinx_Face", (0.056, 0.054, 0.062), (0.0, hy, hz), mats["sandstone"])
    bx("Sphinx_Brow", (0.052, 0.012, 0.010), (0.0, hy - 0.026, hz + 0.015), mats["dark_stone"])
    bx("Sphinx_Nose", (0.013, 0.010, 0.018), (0.0, hy - 0.026, hz + 0.001), mats["dark_stone"])
    bx("Sphinx_Beard", (0.016, 0.016, 0.034), (0.0, hy - 0.024, hz - 0.034), mats["dark_stone"])

    # Nemes crown & forehead uraeus crest
    bx("Sphinx_NemesCrown", (0.078, 0.078, 0.024), (0.0, hy + 0.006, hz + 0.032), mats["sandstone"])
    bx("Sphinx_CrownFrost", (0.070, 0.070, 0.007), (0.0, hy + 0.006, hz + 0.047), mats["frost"])
    bx("Sphinx_BrowBand", (0.068, 0.010, 0.010), (0.0, hy - 0.028, hz + 0.028), mats["lapis"])
    bx("Sphinx_Uraeus", (0.011, 0.012, 0.022), (0.0, hy - 0.032, hz + 0.038), mats["gold"])

    # Flared Nemes wings & front lappets with lapis/gold bands
    for side in (-1, 1):
        side_lbl = "L" if side < 0 else "R"
        bx(
            f"Sphinx_NemesWing_{side_lbl}",
            (0.028, 0.050, 0.092),
            (side * 0.044, hy - 0.002, hz - 0.008),
            mats["sandstone"],
            rot=(0.0, -side * 0.28, 0.0),
        )
        bx(
            f"Sphinx_NemesLappet_{side_lbl}",
            (0.024, 0.016, 0.056),
            (side * 0.046, hy - 0.020, hz - 0.046),
            mats["sandstone"],
            rot=(0.0, -side * 0.06, 0.0),
        )
        for bi in range(4):
            bx(
                f"Sphinx_NemesStripe_{side_lbl}_{bi}",
                (0.026, 0.019, 0.006),
                (side * (0.042 + bi * 0.003), hy - 0.022, hz + 0.012 - bi * 0.018),
                mats["lapis"] if bi % 2 == 0 else mats["gold"],
                rot=(0.0, -side * 0.14, 0.0),
            )

    bx(
        "Sphinx_NemesTail",
        (0.032, 0.026, 0.068),
        (0.0, hy + 0.042, hz - 0.024),
        mats["dark_stone"],
        rot=(0.24, 0.0, 0.0),
    )

    # Rotate root cleanly after parenting with inverse matrices so world positions stay exact
    root.rotation_euler = (0.0, 0.0, yaw_rad)
    bpy.context.view_layer.update()
    return objs


def build_landmark(
    samples: int = 64,
    bake_res: int = 512,
    render_panorama: bool = True,
) -> None:
    """Build, AO-bake, export GLB, update manifest, and optionally render panorama."""
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    mats: Dict[str, bpy.types.Material] = {
        "core": make_pbr_mat("giza_limestone_core", (0.76, 0.56, 0.30), roughness=0.90),
        "tier": make_pbr_mat("giza_limestone_tier", (0.58, 0.41, 0.21), roughness=0.93),
        "cap": make_pbr_mat("giza_alabaster_cap", (0.93, 0.87, 0.74), roughness=0.36, metallic=0.14),
        "frost": make_pbr_mat("giza_desert_frost", (0.85, 0.89, 0.92), roughness=0.88),
        "granite": make_pbr_mat("giza_red_granite", (0.48, 0.26, 0.21), roughness=0.84, metallic=0.06),
        "sandstone": make_pbr_mat("giza_sphinx_sandstone", (0.74, 0.52, 0.27), roughness=0.91),
        "dark_stone": make_pbr_mat("giza_dark_stone", (0.48, 0.33, 0.17), roughness=0.94),
        "basalt": make_pbr_mat("giza_basalt_plinth", (0.18, 0.16, 0.14), roughness=0.86, metallic=0.12),
        "lapis": make_pbr_mat("giza_nemes_lapis", (0.14, 0.28, 0.45), roughness=0.60, metallic=0.15),
        "gold": make_pbr_mat("giza_uraeus_gold", (0.86, 0.65, 0.24), roughness=0.30, metallic=0.78),
        "beacon": make_pbr_mat(
            "giza_solar_beacon",
            (1.0, 0.76, 0.40),
            roughness=0.25,
            emit=(1.0, 0.58, 0.14),
            emit_strength=4.5,
        ),
        "plateau": make_pbr_mat("giza_plateau_apron", (0.68, 0.50, 0.28), roughness=0.95),
    }

    s = SCALE
    objs: List[bpy.types.Object] = []

    # Frosted Giza limestone plateau base apron (bottom at Z = 0)
    objs.append(_add_box("Giza_Apron_Lower", (1.74 * s, 1.38 * s, 0.018 * s), (0.0, -0.04 * s, 0.009 * s), mats["dark_stone"]))
    objs.append(_add_box("Giza_Apron_Upper", (1.56 * s, 1.20 * s, 0.014 * s), (0.0, -0.03 * s, 0.025 * s), mats["plateau"]))

    plateau_z = 0.032 * s

    # Sweeping edge frost crust & low dune drifts
    for idx, (px, py, sx, sy) in enumerate(
        (
            (-0.64, 0.34, 0.34, 0.22),
            (0.58, -0.42, 0.32, 0.20),
            (-0.08, -0.48, 0.42, 0.16),
            (0.12, 0.46, 0.40, 0.18),
        )
    ):
        objs.append(
            _add_cylinder(
                f"Giza_FrostPatch_{idx}",
                0.5 * sx * s,
                0.45 * sx * s,
                0.006 * s,
                10,
                (px * s, py * s, plateau_z + 0.001 * s),
                mats["frost"],
            )
        )

    for idx, (dx, dy, rx, rz, ry) in enumerate(
        (
            (-0.78, -0.44, 0.28, 0.042, 0.22),
            (0.74, 0.38, 0.32, 0.046, 0.24),
            (0.72, -0.34, 0.24, 0.034, 0.22),
            (-0.74, 0.40, 0.26, 0.038, 0.18),
        )
    ):
        objs.append(
            _add_sphere(
                f"Giza_Drift_{idx}",
                (rx * s, ry * s, rz * s),
                (dx * s, dy * s, plateau_z * 0.45),
                mats["sandstone"],
            )
        )

    # Khufu (Great Pyramid) — massive left-back focal silhouette
    objs.extend(
        _build_pyramid(
            "Khufu",
            cx=-0.24 * s,
            cy=0.04 * s,
            base_z=plateau_z,
            radius=0.43 * s,
            height=0.88 * s,
            tiers=10,
            cap_ratio=0.13,
            mats=mats,
            edge_beacons=True,
            base_beacons=True,
        )
    )

    # Khafre — raised escarpment plinth + intact smooth summit casing cap
    khafre_plinth_h = 0.055 * s
    objs.append(
        _add_box(
            "Khafre_Plinth",
            (0.64 * s, 0.64 * s, khafre_plinth_h),
            (0.29 * s, 0.20 * s, plateau_z + khafre_plinth_h * 0.5),
            mats["dark_stone"],
        )
    )
    objs.extend(
        _build_pyramid(
            "Khafre",
            cx=0.29 * s,
            cy=0.20 * s,
            base_z=plateau_z + khafre_plinth_h,
            radius=0.385 * s,
            height=0.895 * s,
            tiers=8,
            cap_ratio=0.27,
            mats=mats,
            intact_overhang=True,
            base_beacons=True,
        )
    )

    # Menkaure — smaller third pyramid with red-granite lower casing band
    objs.extend(
        _build_pyramid(
            "Menkaure",
            cx=-0.56 * s,
            cy=-0.22 * s,
            base_z=plateau_z,
            radius=0.20 * s,
            height=0.42 * s,
            tiers=6,
            cap_ratio=0.16,
            mats=mats,
            granite_band=True,
        )
    )

    # Three Queen Pyramids
    for idx, (qx, qy, qr, qh) in enumerate(
        (
            (-0.33, -0.345, 0.070, 0.145),
            (-0.19, -0.345, 0.066, 0.134),
            (-0.055, -0.345, 0.062, 0.125),
        )
    ):
        objs.extend(
            _build_pyramid(
                f"Queen_{idx + 1}",
                cx=qx * s,
                cy=qy * s,
                base_z=plateau_z,
                radius=qr * s,
                height=qh * s,
                tiers=4,
                cap_ratio=0.20,
                mats=mats,
            )
        )

    # Processional causeway linking Khafre toward the Sphinx court
    causeway_yaw = 0.22
    objs.append(
        _add_box(
            "Giza_Causeway",
            (0.11 * s, 0.22 * s, 0.014 * s),
            (0.32 * s, -0.17 * s, plateau_z + 0.007 * s),
            mats["plateau"],
            rotation=(0.0, 0.0, causeway_yaw),
        )
    )
    for side in (-1, 1):
        side_lbl = "L" if side < 0 else "R"
        px = 0.32 + math.cos(causeway_yaw) * side * 0.05
        py = -0.17 + math.sin(causeway_yaw) * side * 0.05
        objs.append(
            _add_box(
                f"Giza_CausewayParapet_{side_lbl}",
                (0.014 * s, 0.22 * s, 0.022 * s),
                (px * s, py * s, plateau_z + 0.011 * s),
                mats["dark_stone"],
                rotation=(0.0, 0.0, causeway_yaw),
            )
        )
        objs.append(
            _add_box(
                f"Giza_CausewayBollard_{side_lbl}",
                (0.012 * s, 0.012 * s, 0.016 * s),
                (
                    (px + math.sin(causeway_yaw) * 0.07) * s,
                    (py - math.cos(causeway_yaw) * 0.07) * s,
                    plateau_z + 0.026 * s,
                ),
                mats["beacon"],
            )
        )

    # The Great Sphinx crouched forward-right facing -Y/+X (Three.js +Z/+X)
    objs.extend(_build_sphinx((0.36 * s, -0.40 * s, plateau_z), 0.28, mats))

    if bake_res > 0:
        bake_ao_lightmap_gpu(objs, "landmark_africa_ao", res=bake_res, samples=max(24, samples // 2))

    glb_path = MODELS_3D_DIR / "biomes" / "landmark_africa.glb"
    export_glb(glb_path, export_animations=False)
    update_manifest(
        "biomes",
        "landmark_africa",
        generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}",
        schema_version=2,
    )

    if render_panorama:
        render_continent_panorama_gpu(
            [
                REPO_ROOT / "public" / "assets" / "biomes" / "africa-far.png",
                REPO_ROOT / "assets" / "biomes" / "africa-far.png",
            ],
            sky_top=(0.08, 0.13, 0.24),
            sky_mid=(0.53, 0.38, 0.26),
            sky_horizon=(0.95, 0.74, 0.48),
            samples=max(24, samples // 2),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Africa Giza Pyramids & Sphinx landmark GLB.")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--no-panorama", action="store_true")
    args = parser.parse_args(parse_script_args())
    build_landmark(
        samples=args.samples,
        bake_res=args.bake_res,
        render_panorama=not args.no_panorama,
    )


if __name__ == "__main__":
    main()
