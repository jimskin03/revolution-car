"""North America Landmark — Statue of Liberty (Blender 4.3 Cycles GPU Pipeline).

Exports:
  - models/3d/biomes/landmark_north_america.glb (registered in manifest.json)
  - public/assets/biomes/north_america-far.png
  - assets/biomes/north_america-far.png

Coordinate Contract (glTF export_yup=True):
  Blender (X, Y, Z) -> Three.js (X, Z, -Y)
  - Height runs along Blender +Z (base at z = 0, torch tip at z = 54.0 m)
  - Three.js +Z front corresponds to Blender -Y (so the statue faces -Y here
    and aligns cleanly with gpu_utils.render_continent_panorama_gpu's -Y camera).
  - Statue's own right arm (raised golden torch) sits at -X.
  - Statue's own left arm (tabula ansata tablet) sits at +X.

Usage:
  blender -b -P blender/colab_gpu/continents/north_america_landmark.py -- --samples 64 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List

import bmesh
import bpy
from mathutils import Matrix, Vector

_COLAB_GPU_DIR = Path(__file__).resolve().parents[1]
if str(_COLAB_GPU_DIR) not in sys.path:
    sys.path.insert(0, str(_COLAB_GPU_DIR))

from gpu_utils import (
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

SCALE = 54.0  # Matches northAmerica.ts landmarkScale = 54 m


def _set_smooth(obj: bpy.types.Object, smooth: bool = True) -> None:
    if obj.type != "MESH" or not obj.data or not obj.data.polygons:
        return
    obj.data.polygons.foreach_set("use_smooth", [smooth] * len(obj.data.polygons))
    obj.data.update()


def _assign_mat(obj: bpy.types.Object, mat: bpy.types.Material) -> bpy.types.Object:
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return obj


def _add_box(
    name: str,
    size: tuple,
    loc: tuple,
    mat: bpy.types.Material,
    rot: tuple = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (size[0], size[1], size[2])
    bpy.ops.object.transform_apply(scale=True)
    return _assign_mat(obj, mat)


def _add_star_bastion(
    name: str,
    points: int,
    outer_r: float,
    inner_r: float,
    z_bottom: float,
    height: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    total = points * 2
    bottom_verts = []
    top_verts = []
    for i in range(total):
        angle = (i / total) * math.pi * 2.0 - math.pi * 0.5
        r = outer_r if i % 2 == 0 else inner_r
        x = math.cos(angle) * r
        y = math.sin(angle) * r
        bottom_verts.append(bm.verts.new((x, y, z_bottom)))
        top_verts.append(bm.verts.new((x * 0.985, y * 0.985, z_bottom + height)))

    bm.faces.new(list(reversed(bottom_verts)))
    bm.faces.new(top_verts)
    for i in range(total):
        ni = (i + 1) % total
        bm.faces.new([bottom_verts[i], bottom_verts[ni], top_verts[ni], top_verts[i]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _set_smooth(obj, False)
    return obj


def _add_lathe_robe(
    name: str,
    profile_rz: List[tuple],
    z_base: float,
    segments: int,
    sx: float,
    sy: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segments):
            ang = (i / segments) * math.pi * 2.0
            # Subtle organic drapery ripple around skirt lower section
            ripple = 1.0 + (0.045 * math.sin(ang * 7.0) if z < 0.22 * SCALE else 0.015 * math.cos(ang * 5.0))
            ring.append(
                bm.verts.new((math.cos(ang) * r * sx * ripple, math.sin(ang) * r * sy * ripple, z_base + z))
            )
        rings.append(ring)

    for ri in range(len(rings) - 1):
        r0 = rings[ri]
        r1 = rings[ri + 1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new([r0[i], r0[ni], r1[ni], r1[i]])

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    _assign_mat(obj, mat)
    _set_smooth(obj, True)
    return obj


def _add_limb(
    name: str,
    a: Vector,
    b: Vector,
    r_bottom: float,
    r_top: float,
    mat: bpy.types.Material,
    vertices: int = 12,
) -> bpy.types.Object:
    diff = b - a
    length = max(diff.length, 1e-4)
    mid = (a + b) * 0.5
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices,
        radius1=r_bottom,
        radius2=r_top,
        depth=length,
        location=mid,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_euler = diff.normalized().to_track_quat("Z", "Y").to_euler()
    bpy.ops.object.transform_apply(rotation=True)
    _assign_mat(obj, mat)
    _set_smooth(obj, True)
    return obj


def _add_sash_tube(
    name: str,
    points: List[tuple],
    radius: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    curve_data = bpy.data.curves.new(name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 12
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 4
    spline = curve_data.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    for idx, pt in enumerate(points):
        spline.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
    spline.use_endpoint_u = True
    curve_obj = bpy.data.objects.new(name + "_crv", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    bpy.ops.object.select_all(action="DESELECT")
    curve_obj.select_set(True)
    bpy.context.view_layer.objects.active = curve_obj
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name
    _assign_mat(mesh_obj, mat)
    _set_smooth(mesh_obj, True)
    return mesh_obj


def _assemble_statue_of_liberty() -> List[bpy.types.Object]:
    s = SCALE

    # PBR Materials (matching northAmerica.ts verdigris-copper & frozen harbor palette)
    mat_granite = make_pbr_mat("liberty_granite", (0.28, 0.31, 0.34), roughness=0.88, metallic=0.05)
    mat_granite_dark = make_pbr_mat("liberty_granite_dark", (0.16, 0.18, 0.21), roughness=0.92, metallic=0.08)
    mat_limestone = make_pbr_mat("liberty_limestone", (0.48, 0.47, 0.43), roughness=0.82, metallic=0.04)
    mat_recess = make_pbr_mat("liberty_recess", (0.04, 0.06, 0.08), roughness=0.95, metallic=0.1)
    mat_bronze = make_pbr_mat("liberty_bronze", (0.28, 0.20, 0.12), roughness=0.48, metallic=0.72)
    mat_copper = make_pbr_mat("liberty_verdigris", (0.20, 0.52, 0.44), roughness=0.46, metallic=0.38)
    mat_copper_dark = make_pbr_mat("liberty_verdigris_dark", (0.13, 0.36, 0.30), roughness=0.52, metallic=0.40)
    mat_snow = make_pbr_mat("liberty_snow", (0.80, 0.88, 0.94), roughness=0.90, metallic=0.02)
    mat_uplight = make_pbr_mat(
        "liberty_uplight",
        (1.0, 0.78, 0.40),
        roughness=0.25,
        emit=(1.0, 0.65, 0.18),
        emit_strength=4.5,
    )
    mat_torch_gold = make_pbr_mat(
        "liberty_torch_gold",
        (1.0, 0.78, 0.28),
        metallic=0.85,
        roughness=0.26,
        emit=(1.0, 0.62, 0.14),
        emit_strength=3.2,
    )
    mat_flame = make_pbr_mat(
        "liberty_flame",
        (1.0, 0.80, 0.24),
        roughness=0.18,
        emit=(1.0, 0.68, 0.18),
        emit_strength=14.0,
    )

    objs: List[bpy.types.Object] = []

    # 1. Fort Wood 11-point star bastion (z: 0.0 -> 0.146*s)
    objs.append(_add_star_bastion("FortWood_Lower", 11, 0.215 * s, 0.155 * s, 0.0, 0.062 * s, mat_granite_dark))
    objs.append(_add_star_bastion("FortWood_Upper", 11, 0.185 * s, 0.132 * s, 0.062 * s, 0.076 * s, mat_granite))
    objs.append(_add_star_bastion("FortWood_SnowRim", 11, 0.186 * s, 0.133 * s, 0.138 * s, 0.008 * s, mat_snow))

    # Recessed front entrance on -Y (Three.js +Z)
    objs.append(_add_box("FortWood_DoorFrame", (0.044 * s, 0.016 * s, 0.046 * s), (0.0, -0.156 * s, 0.088 * s), mat_granite_dark))
    objs.append(_add_box("FortWood_DoorRecess", (0.024 * s, 0.018 * s, 0.034 * s), (0.0, -0.160 * s, 0.084 * s), mat_recess))

    # Perimeter bastion uplights
    for i in range(4):
        ang = (i / 4.0) * math.pi * 2.0 + math.pi * 0.25
        objs.append(
            _add_box(
                f"Bastion_Uplight_{i}",
                (0.032 * s, 0.009 * s, 0.006 * s),
                (math.cos(ang) * 0.118 * s, math.sin(ang) * 0.118 * s, 0.149 * s),
                mat_uplight,
                rot=(0.0, 0.0, ang + math.pi * 0.5),
            )
        )

    # 2. Stepped classical limestone pedestal (z: 0.146*s -> 0.465*s)
    objs.append(_add_box("Pedestal_Base1", (0.196 * s, 0.196 * s, 0.036 * s), (0.0, 0.0, 0.164 * s), mat_granite))
    objs.append(_add_box("Pedestal_Base2", (0.172 * s, 0.172 * s, 0.034 * s), (0.0, 0.0, 0.199 * s), mat_limestone))
    objs.append(_add_box("Pedestal_BaseSnow", (0.180 * s, 0.180 * s, 0.008 * s), (0.0, 0.0, 0.218 * s), mat_snow))

    # Tapered pedestal shaft
    bpy.ops.mesh.primitive_cone_add(
        vertices=4,
        radius1=0.112 * s,
        radius2=0.098 * s,
        depth=0.118 * s,
        location=(0.0, 0.0, 0.280 * s),
        rotation=(0.0, 0.0, math.pi * 0.25),
    )
    shaft = bpy.context.active_object
    shaft.name = "Pedestal_Shaft"
    bpy.ops.object.transform_apply(rotation=True)
    objs.append(_assign_mat(shaft, mat_limestone))

    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(
                _add_box(
                    f"Pedestal_Pilaster_{sx}_{sy}",
                    (0.028 * s, 0.028 * s, 0.122 * s),
                    (sx * 0.068 * s, sy * 0.068 * s, 0.282 * s),
                    mat_granite,
                )
            )

    # Front bronze plaque (-Y in Blender)
    objs.append(_add_box("Pedestal_PlaqueFrame", (0.056 * s, 0.008 * s, 0.052 * s), (0.0, -0.075 * s, 0.284 * s), mat_bronze))
    objs.append(_add_box("Pedestal_PlaqueCore", (0.044 * s, 0.009 * s, 0.040 * s), (0.0, -0.077 * s, 0.284 * s), mat_recess))

    objs.append(_add_box("Pedestal_LoggiaFloor", (0.162 * s, 0.162 * s, 0.014 * s), (0.0, 0.0, 0.342 * s), mat_granite))
    objs.append(_add_box("Pedestal_LoggiaCore", (0.118 * s, 0.118 * s, 0.049 * s), (0.0, 0.0, 0.373 * s), mat_recess))

    for idx, off in enumerate((-0.042, -0.014, 0.014, 0.042)):
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=10, radius=0.008 * s, depth=0.049 * s, location=(off * s, side * 0.066 * s, 0.373 * s)
            )
            c1 = _assign_mat(bpy.context.active_object, mat_limestone)
            c1.name = f"Loggia_ColFB_{idx}_{side}"
            _set_smooth(c1, True)
            objs.append(c1)

            bpy.ops.mesh.primitive_cylinder_add(
                vertices=10, radius=0.008 * s, depth=0.049 * s, location=(side * 0.066 * s, off * s, 0.373 * s)
            )
            c2 = _assign_mat(bpy.context.active_object, mat_limestone)
            c2.name = f"Loggia_ColLR_{idx}_{side}"
            _set_smooth(c2, True)
            objs.append(c2)

    # Loggia warm uplights
    for i in range(4):
        ang = i * math.pi * 0.5
        objs.append(
            _add_box(
                f"Loggia_Glow_{i}",
                (0.088 * s, 0.006 * s, 0.006 * s),
                (math.sin(ang) * 0.061 * s, -math.cos(ang) * 0.061 * s, 0.354 * s),
                mat_uplight,
                rot=(0.0, 0.0, ang),
            )
        )

    # Cornice, balcony parapet & bronze statue plinth
    objs.append(_add_box("Pedestal_Cornice", (0.172 * s, 0.172 * s, 0.016 * s), (0.0, 0.0, 0.405 * s), mat_limestone))
    objs.append(_add_box("Pedestal_CorniceCap", (0.182 * s, 0.182 * s, 0.012 * s), (0.0, 0.0, 0.419 * s), mat_granite_dark))
    objs.append(_add_box("Pedestal_CorniceSnow", (0.184 * s, 0.184 * s, 0.006 * s), (0.0, 0.0, 0.427 * s), mat_snow))

    for nm, sz, lc in (
        ("Rail_Front", (0.160 * s, 0.010 * s, 0.018 * s), (0.0, -0.075 * s, 0.436 * s)),
        ("Rail_Back", (0.160 * s, 0.010 * s, 0.018 * s), (0.0, 0.075 * s, 0.436 * s)),
        ("Rail_Left", (0.010 * s, 0.160 * s, 0.018 * s), (0.075 * s, 0.0, 0.436 * s)),
        ("Rail_Right", (0.010 * s, 0.160 * s, 0.018 * s), (-0.075 * s, 0.0, 0.436 * s)),
    ):
        objs.append(_add_box(nm, sz, lc, mat_limestone))

    objs.append(_add_box("Statue_PlinthStone", (0.128 * s, 0.128 * s, 0.022 * s), (0.0, 0.0, 0.440 * s), mat_granite))
    objs.append(_add_box("Statue_PlinthBronze", (0.106 * s, 0.106 * s, 0.016 * s), (0.0, 0.0, 0.457 * s), mat_bronze))

    for i in range(4):
        ang = i * math.pi * 0.5
        objs.append(
            _add_box(
                f"Cornice_Uplight_{i}",
                (0.056 * s, 0.008 * s, 0.005 * s),
                (math.sin(ang) * 0.068 * s, -math.cos(ang) * 0.068 * s, 0.432 * s),
                mat_uplight,
                rot=(0.0, 0.0, ang),
            )
        )

    # 3. Verdigris-copper draped figure (z_base = 0.465 * s)
    z0 = 0.465 * s
    robe_profile = [
        (0.066 * s, 0.000 * s),
        (0.063 * s, 0.030 * s),
        (0.057 * s, 0.085 * s),
        (0.052 * s, 0.145 * s),
        (0.047 * s, 0.190 * s),
        (0.042 * s, 0.220 * s),
        (0.047 * s, 0.250 * s),
        (0.050 * s, 0.278 * s),
        (0.041 * s, 0.296 * s),
        (0.020 * s, 0.308 * s),
    ]
    objs.append(_add_lathe_robe("Liberty_Robe", robe_profile, z0, 24, 1.04, 0.86, mat_copper))

    # Diagonal draped shoulder sash (stola)
    objs.append(
        _add_sash_tube(
            "Liberty_SashFront",
            [
                (0.042 * s, -0.002 * s, z0 + 0.285 * s),
                (0.024 * s, -0.042 * s, z0 + 0.240 * s),
                (-0.008 * s, -0.046 * s, z0 + 0.195 * s),
                (-0.042 * s, -0.032 * s, z0 + 0.155 * s),
                (-0.056 * s, -0.010 * s, z0 + 0.090 * s),
            ],
            0.014 * s,
            mat_copper_dark,
        )
    )
    objs.append(
        _add_sash_tube(
            "Liberty_MantleBack",
            [
                (0.042 * s, 0.008 * s, z0 + 0.284 * s),
                (0.016 * s, 0.042 * s, z0 + 0.230 * s),
                (-0.024 * s, 0.044 * s, z0 + 0.160 * s),
                (-0.048 * s, 0.032 * s, z0 + 0.080 * s),
            ],
            0.015 * s,
            mat_copper,
        )
    )

    # Frosted snow shoulders
    for nm, px in (("Snow_ShoulderL", 0.042 * s), ("Snow_ShoulderR", -0.042 * s)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.019 * s, location=(px, -0.003 * s, z0 + 0.287 * s))
        fs = bpy.context.active_object
        fs.name = nm
        fs.scale = (1.2, 0.84, 0.34)
        bpy.ops.object.transform_apply(scale=True)
        _set_smooth(fs, True)
        objs.append(_assign_mat(fs, mat_snow))

    # Sculpted head facing -Y (Three.js +Z)
    head_c = Vector((0.0, -0.004 * s, z0 + 0.332 * s))
    objs.append(_add_limb("Liberty_Neck", head_c - Vector((0, 0, 0.034 * s)), head_c - Vector((0, 0, 0.004 * s)), 0.019 * s, 0.014 * s, mat_copper))

    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=14, radius=0.026 * s, location=head_c)
    head = bpy.context.active_object
    head.name = "Liberty_Head"
    head.scale = (0.86, 0.96, 1.12)
    bpy.ops.object.transform_apply(scale=True)
    _set_smooth(head, True)
    objs.append(_assign_mat(head, mat_copper))

    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=10, radius=0.016 * s, location=head_c + Vector((0, 0.022 * s, -0.002 * s)))
    bun = bpy.context.active_object
    bun.name = "Liberty_HairBun"
    _set_smooth(bun, True)
    objs.append(_assign_mat(bun, mat_copper_dark))

    # Crown band & glowing observation slits
    bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.0245 * s, depth=0.011 * s, location=head_c + Vector((0, -0.001 * s, 0.018 * s)), rotation=(0.14, 0.0, 0.0))
    crown_band = bpy.context.active_object
    crown_band.name = "Liberty_CrownBand"
    _set_smooth(crown_band, True)
    objs.append(_assign_mat(crown_band, mat_copper_dark))

    bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.0252 * s, depth=0.0045 * s, location=head_c + Vector((0, -0.002 * s, 0.018 * s)), rotation=(0.14, 0.0, 0.0))
    crown_win = bpy.context.active_object
    crown_win.name = "Liberty_CrownWindows"
    objs.append(_assign_mat(crown_win, mat_uplight))

    # 7-spike ray crown fanning across the front (-Y) forehead
    spike_count = 7
    for i in range(spike_count):
        t = i / (spike_count - 1)
        fan = (t - 0.5) * math.pi * 1.16
        spike_len = (0.045 if i == 3 else 0.039 - abs(i - 3) * 0.002) * s
        dir_v = Vector(
            (
                math.sin(fan) * 0.94,
                -(math.cos(fan) * 0.28 + 0.14),
                0.56 + (1.0 - abs(t - 0.5) * 1.4) * 0.25,
            )
        ).normalized()
        base = head_c + Vector((math.sin(fan) * 0.023 * s, -(math.cos(fan) * 0.0165 * s + 0.004 * s), 0.021 * s))
        tip = base + dir_v * spike_len
        objs.append(_add_limb(f"Crown_Spike_{i}", base, tip, 0.0048 * s, 0.0005 * s, mat_copper, vertices=6))

    # Left arm (+X) cradling Tabula Ansata tablet
    l_shoulder = Vector((0.046 * s, -0.004 * s, z0 + 0.276 * s))
    l_elbow = Vector((0.068 * s, -0.014 * s, z0 + 0.214 * s))
    l_wrist = Vector((0.046 * s, -0.044 * s, z0 + 0.198 * s))
    objs.append(_add_limb("Liberty_LeftUpperArm", l_shoulder, l_elbow, 0.021 * s, 0.015 * s, mat_copper_dark))
    objs.append(_add_limb("Liberty_LeftForearm", l_elbow, l_wrist, 0.015 * s, 0.012 * s, mat_copper))

    objs.append(
        _add_box(
            "Liberty_Tablet",
            (0.048 * s, 0.013 * s, 0.072 * s),
            (0.056 * s, -0.036 * s, z0 + 0.218 * s),
            mat_copper,
            rot=(0.24, -0.22, -0.52),
        )
    )
    objs.append(
        _add_box(
            "Liberty_TabletInset",
            (0.038 * s, 0.015 * s, 0.060 * s),
            (0.056 * s, -0.036 * s, z0 + 0.218 * s),
            mat_copper_dark,
            rot=(0.24, -0.22, -0.52),
        )
    )

    # Right arm (-X) soaring upward holding blazing golden torch
    r_shoulder = Vector((-0.046 * s, -0.006 * s, z0 + 0.279 * s))
    r_elbow = Vector((-0.068 * s, -0.018 * s, z0 + 0.352 * s))
    r_wrist = Vector((-0.071 * s, -0.032 * s, z0 + 0.436 * s))
    objs.append(_add_limb("Liberty_RightUpperArm", r_shoulder, r_elbow, 0.022 * s, 0.016 * s, mat_copper_dark))
    objs.append(_add_limb("Liberty_RightForearm", r_elbow, r_wrist, 0.0155 * s, 0.0115 * s, mat_copper))

    # Torch shaft, flared balcony cuff, golden rim & blazing flame
    objs.append(_add_limb("Torch_Handle", r_wrist, r_wrist + Vector((0, 0, 0.030 * s)), 0.006 * s, 0.0085 * s, mat_copper_dark))
    objs.append(_add_limb("Torch_Cup", r_wrist + Vector((0, 0, 0.026 * s)), r_wrist + Vector((0, 0, 0.043 * s)), 0.0095 * s, 0.0225 * s, mat_copper))

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.0225 * s,
        minor_radius=0.0032 * s,
        location=r_wrist + Vector((0, 0, 0.043 * s)),
    )
    rim = bpy.context.active_object
    rim.name = "Torch_GoldRim"
    _set_smooth(rim, True)
    objs.append(_assign_mat(rim, mat_torch_gold))

    flame_base = r_wrist + Vector((0, 0, 0.043 * s))
    flame_tip = flame_base + Vector((0.005 * s, -0.002 * s, 0.056 * s))
    objs.append(_add_limb("Torch_Flame", flame_base, flame_tip, 0.016 * s, 0.0015 * s, mat_flame, vertices=14))

    return objs


def build_landmark(
    samples: int = 64,
    bake_res: int = 512,
    render_panorama: bool = True,
) -> None:
    reset_scene()
    configure_cycles_gpu(samples=samples)

    objs = _assemble_statue_of_liberty()

    # Bake AO across structural copper & masonry meshes (keep glowing flame pure)
    ao_targets = [
        o for o in objs if o.type == "MESH" and not any(k in o.name for k in ("Flame", "Uplight", "Glow", "CrownWindows"))
    ]
    bake_ao_lightmap_gpu(ao_targets, "ao_landmark_north_america", res=bake_res, samples=max(16, samples // 2))

    # Add warm local torch point light so the Cycles panorama captures golden torch glow
    torch_light_pos = (-0.071 * SCALE, -0.032 * SCALE, (0.465 + 0.436 + 0.075) * SCALE)
    bpy.ops.object.light_add(type="POINT", location=torch_light_pos)
    tl = bpy.context.active_object
    tl.name = "TorchBeaconLight"
    tl.data.energy = 12000.0
    tl.data.color = (1.0, 0.68, 0.24)
    tl.data.shadow_soft_size = 1.6

    # Export only mesh objects to GLB
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    glb_path = MODELS_3D_DIR / "biomes" / "landmark_north_america.glb"
    export_glb(glb_path, use_selection=True, export_animations=False)
    update_manifest(
        "biomes",
        "landmark_north_america",
        generated_by="colab-gpu-cycles-north-america",
        schema_version=2,
    )

    if render_panorama:
        render_continent_panorama_gpu(
            out_paths=[
                REPO_ROOT / "public" / "assets" / "biomes" / "north_america-far.png",
                REPO_ROOT / "assets" / "biomes" / "north_america-far.png",
            ],
            sky_top=(0.015, 0.035, 0.085),
            sky_mid=(0.06, 0.12, 0.22),
            sky_horizon=(0.36, 0.48, 0.56),
            samples=max(24, samples // 2),
        )


def _main() -> None:
    parser = argparse.ArgumentParser(description="Build North America Statue of Liberty landmark GLB")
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
    _main()
