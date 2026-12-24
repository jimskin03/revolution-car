"""Headless Blender 4.3 Cycles GPU builder for the Oceania continent landmark:
Sydney Opera House (Bennelong Ice Harbor) & Uluru (Red Centre) monolith.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/continents/oceania_landmark.py -- --samples 64 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import List, Tuple

import bpy
import bmesh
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

# Metric authoring scale (maps cleanly to Cycles AO baking and panorama framing).
# Three.js loader normalizes via Box3 height while preserving proportions.
# Coordinate contract (glTF export_yup=True):
#   Blender (X, Y, Z) -> Three.js (X, Z, -Y)
#   Three.js +Z (front/train-facing) == Blender -Y
#   Three.js +Y (up)                 == Blender +Z
SCALE = 36.0


def _eval_shell_point(
    v: float,
    t: float,
    width: float,
    height: float,
    depth: float,
    overhang: float,
) -> Vector:
    """Evaluate a point on a Sydney Opera House spherical vaulted sail opening toward Blender -Y."""
    a = abs(t)
    sin_v = math.sin(v * math.pi * 0.5)
    hw = width * 0.5 * (sin_v ** 0.72)
    h_ridge = height * (sin_v ** 0.78)
    arch_x = (1.0 if t >= 0.0 else -1.0) * hw * math.sin(a * math.pi * 0.5)
    arch_cos = max(0.0, math.cos(a * math.pi * 0.5))
    arch_z = h_ridge * (arch_cos ** 0.8) + h_ridge * 0.045 * (1.0 - a)
    # In Blender coords, front mouth faces -Y (corresponding to Three.js +Z)
    y_back = depth * 0.44
    y_cheek = -depth * 0.16
    y_base = y_back + (y_cheek - y_back) * (v ** 0.9)
    y_forward = -overhang * (v ** 1.25) * (arch_cos ** 0.72)
    return Vector((arch_x, y_base + y_forward, max(0.0, arch_z)))


def _create_vault_shell(
    name: str,
    width: float,
    height: float,
    depth: float,
    overhang: float,
    thickness: float,
    mat: bpy.types.Material,
    v_segs: int = 14,
    t_segs: int = 18,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    rows = v_segs + 1
    cols = t_segs + 1
    outer_pts: List[Vector] = []
    for i in range(rows):
        v = i / v_segs
        for j in range(cols):
            t = (j / t_segs) * 2.0 - 1.0
            outer_pts.append(_eval_shell_point(v, t, width, height, depth, overhang))

    outer_verts = [bm.verts.new(p) for p in outer_pts]
    inner_verts: List[bmesh.types.BMVert] = []
    for i in range(rows):
        i0 = max(0, i - 1)
        i1 = min(rows - 1, i + 1)
        for j in range(cols):
            j0 = max(0, j - 1)
            j1 = min(cols - 1, j + 1)
            dv = outer_pts[i1 * cols + j] - outer_pts[i0 * cols + j]
            dt = outer_pts[i * cols + j1] - outer_pts[i * cols + j0]
            n = dv.cross(dt)
            if n.length_squared < 1e-10:
                n = Vector((0.0, 0.25, 1.0)).normalized()
            else:
                n.normalize()
            p_in = outer_pts[i * cols + j] - n * thickness
            p_in.z = max(0.0, p_in.z)
            inner_verts.append(bm.verts.new(p_in))

    for i in range(v_segs):
        for j in range(t_segs):
            a = i * cols + j
            b = (i + 1) * cols + j
            c = (i + 1) * cols + (j + 1)
            d = i * cols + (j + 1)
            bm.faces.new((outer_verts[a], outer_verts[b], outer_verts[c], outer_verts[d]))
            bm.faces.new((inner_verts[a], inner_verts[d], inner_verts[c], inner_verts[b]))

    # Close front mouth rim lip
    front_row = v_segs * cols
    for j in range(t_segs):
        o0 = outer_verts[front_row + j]
        o1 = outer_verts[front_row + j + 1]
        in0 = inner_verts[front_row + j]
        in1 = inner_verts[front_row + j + 1]
        bm.faces.new((o0, in0, in1, o1))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def _create_rib_tube(
    name: str,
    points: List[Vector],
    radius: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    curve_data = bpy.data.curves.new(name=f"{name}_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 2
    spline = curve_data.splines.new(type="POLY")
    spline.points.add(len(points) - 1)
    for idx, p in enumerate(points):
        spline.points[idx].co = (p.x, p.y, p.z, 1.0)
    curve_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(curve_obj)
    bpy.ops.object.select_all(action="DESELECT")
    curve_obj.select_set(True)
    bpy.context.view_layer.objects.active = curve_obj
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.active_object
    mesh_obj.data.materials.append(mat)
    return mesh_obj


def _create_curtain_glass(
    name: str,
    width: float,
    height: float,
    depth: float,
    overhang: float,
    inset: float,
    glass_mat: bpy.types.Material,
    bronze_mat: bpy.types.Material,
    parent_mat: Matrix,
    t_segs: int = 14,
) -> List[bpy.types.Object]:
    created: List[bpy.types.Object] = []
    v_glass = 0.87
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    bot_verts: List[bmesh.types.BMVert] = []
    top_verts: List[bmesh.types.BMVert] = []
    mullion_pairs: List[Tuple[Vector, Vector]] = []
    for j in range(t_segs + 1):
        t = (j / t_segs) * 2.0 - 1.0
        rim = _eval_shell_point(v_glass, t, width * inset, height * inset, depth, overhang * inset)
        bot = Vector((rim.x * 0.9, rim.y * 0.86 - depth * 0.05, 0.02 * SCALE / 36.0))
        bot_verts.append(bm.verts.new(bot))
        top_verts.append(bm.verts.new(Vector((rim.x, rim.y, max(0.05 * SCALE / 36.0, rim.z)))))
        if j in (2, 4, 7, 10, 12):
            mullion_pairs.append((bot, rim))

    for j in range(t_segs):
        bm.faces.new((bot_verts[j], bot_verts[j + 1], top_verts[j + 1], top_verts[j]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    glass_obj = bpy.data.objects.new(name, mesh)
    glass_obj.matrix_world = parent_mat
    bpy.context.collection.objects.link(glass_obj)
    glass_obj.data.materials.append(glass_mat)
    created.append(glass_obj)

    for idx, (bot, top) in enumerate(mullion_pairs):
        mul = _create_rib_tube(f"{name}_mullion_{idx}", [bot, top], 0.0034 * SCALE, bronze_mat)
        mul.matrix_world = parent_mat
        created.append(mul)

    return created


def _add_shell_assembly(
    name: str,
    width: float,
    height: float,
    depth: float,
    overhang: float,
    thickness: float,
    pos_bl: Tuple[float, float, float],
    rot_z: float,
    has_glass: bool,
    glass_inset: float,
    shell_mat: bpy.types.Material,
    rib_mat: bpy.types.Material,
    glass_mat: bpy.types.Material,
    bronze_mat: bpy.types.Material,
    parent_xform: Matrix,
) -> List[bpy.types.Object]:
    created: List[bpy.types.Object] = []
    local_xform = Matrix.Translation(Vector(pos_bl)) @ Matrix.Rotation(rot_z, 4, "Z")
    world_xform = parent_xform @ local_xform

    shell = _create_vault_shell(name, width, height, depth, overhang, thickness, shell_mat)
    shell.matrix_world = world_xform
    created.append(shell)

    # Raised ceramic tile rib ridges along outer curved face
    for idx, rt in enumerate((-0.68, -0.34, 0.0, 0.34, 0.68)):
        pts: List[Vector] = []
        for s in range(11):
            v = 0.06 + (s / 10.0) * 0.94
            p = _eval_shell_point(v, rt, width, height, depth, overhang)
            lift = (0.0038 if rt == 0.0 else 0.0022) * SCALE
            p.x *= 1.012
            p.y -= lift * 0.55
            p.z += lift
            pts.append(p)
        radius = (0.0046 if rt == 0.0 else 0.0024) * SCALE
        rib = _create_rib_tube(f"{name}_rib_{idx}", pts, radius, rib_mat)
        rib.matrix_world = world_xform
        created.append(rib)

    # Front rim arch trim
    rim_pts = [
        _eval_shell_point(1.0, (j / 12.0) * 2.0 - 1.0, width, height, depth, overhang)
        for j in range(13)
    ]
    rim = _create_rib_tube(f"{name}_rim", rim_pts, 0.004 * SCALE, rib_mat)
    rim.matrix_world = world_xform
    created.append(rim)

    if has_glass:
        created.extend(
            _create_curtain_glass(
                f"{name}_glass",
                width,
                height,
                depth,
                overhang,
                glass_inset,
                glass_mat,
                bronze_mat,
                world_xform,
            )
        )
    return created


def _create_box(
    name: str,
    size: Tuple[float, float, float],
    loc: Tuple[float, float, float],
    mat: bpy.types.Material,
    parent_xform: Matrix,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    obj.matrix_world = parent_xform @ Matrix.Translation(Vector(loc))
    obj.data.materials.append(mat)
    return obj


def _create_uluru_mesh(
    name: str,
    uluru_mat: bpy.types.Material,
    frost_mat: bpy.types.Material,
    scree_mat: bpy.types.Material,
    world_xform: Matrix,
) -> List[bpy.types.Object]:
    created: List[bpy.types.Object] = []
    rad_segs = 64
    h_segs = 18
    rx = 0.45 * SCALE
    ry = 0.195 * SCALE
    height = 0.43 * SCALE

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    rings: List[List[bmesh.types.BMVert]] = []
    for i in range(h_segs + 1):
        v = i / h_segs
        taper = (
            1.0 - 0.14 * ((v / 0.72) ** 1.45)
            if v < 0.72
            else 0.86 - 0.24 * (((v - 0.72) / 0.28) ** 1.75)
        )
        z_base = height * (v ** 0.84)
        ring: List[bmesh.types.BMVert] = []
        for j in range(rad_segs):
            theta = (j / rad_segs) * math.pi * 2.0
            plan_warp = 1.0 + 0.065 * math.sin(theta * 2.0 + 0.55) + 0.04 * math.cos(theta * 3.0 - 0.8)
            gully_wave = (
                math.sin(theta * 13.0 + 0.4) * 0.032
                + math.sin(theta * 23.0 - 1.1) * 0.017
                + math.sin(theta * 37.0 + 0.9) * 0.009
            )
            gully_mask = math.sin(min(1.0, v / 0.95) * math.pi) * 0.9 + 0.1
            r_factor = taper * plan_warp + gully_wave * gully_mask
            x = math.cos(theta) * rx * r_factor
            y = math.sin(theta) * ry * r_factor
            crown_ripple = (
                math.sin(theta * 5.0 + 0.3) * 0.011 + math.cos(theta * 9.0 - 0.6) * 0.006
            ) * SCALE * (v ** 1.8)
            z = 0.0 if i == 0 else max(0.004 * SCALE, z_base + crown_ripple)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for i in range(h_segs):
        for j in range(rad_segs):
            jn = (j + 1) % rad_segs
            bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))

    # Broad flat undulating plateau cap
    center_top = bm.verts.new((0.0, 0.0, height * 1.025))
    for j in range(rad_segs):
        jn = (j + 1) % rad_segs
        bm.faces.new((rings[h_segs][j], rings[h_segs][jn], center_top))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    uluru_obj = bpy.data.objects.new(name, mesh)
    uluru_obj.matrix_world = world_xform
    bpy.context.collection.objects.link(uluru_obj)
    uluru_obj.data.materials.append(uluru_mat)
    created.append(uluru_obj)

    # Frost/snow drift ribbons along Uluru's flat crest shoulder
    for idx, (dx, dy, dz, dw, dd) in enumerate(
        (
            (-0.14, -0.02, 0.422, 0.21, 0.075),
            (0.12, 0.015, 0.424, 0.24, 0.08),
            (0.01, -0.045, 0.426, 0.15, 0.06),
        )
    ):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12,
            radius=dw * 0.5 * SCALE,
            depth=0.015 * SCALE,
            location=(0.0, 0.0, 0.0),
        )
        drift = bpy.context.active_object
        drift.name = f"uluru_frost_{idx}"
        drift.scale = (1.0, dd / dw, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        drift.matrix_world = world_xform @ Matrix.Translation(Vector((dx * SCALE, dy * SCALE, dz * SCALE)))
        drift.data.materials.append(frost_mat)
        created.append(drift)

    # Basal talus scree boulders
    rng = random.Random(409)
    for b in range(10):
        ang = (b / 10.0) * math.pi * 2.0 + rng.uniform(0.0, 0.4)
        bx = math.cos(ang) * (0.43 + rng.uniform(0.0, 0.06)) * SCALE
        by = math.sin(ang) * (0.185 + rng.uniform(0.0, 0.035)) * SCALE
        br = (0.022 + rng.uniform(0.0, 0.024)) * SCALE
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=br, location=(0.0, 0.0, 0.0))
        boulder = bpy.context.active_object
        boulder.name = f"uluru_scree_{b}"
        boulder.scale = (1.35, 1.0, 0.58)
        bpy.ops.object.transform_apply(scale=True)
        boulder.matrix_world = world_xform @ Matrix.Translation(Vector((bx, by, br * 0.28)))
        boulder.data.materials.append(scree_mat)
        created.append(boulder)

    return created


def build_landmark(
    samples: int = 64,
    bake_res: int = 512,
    render_panorama: bool = True,
) -> None:
    """Build the Oceania Sydney Opera House + Uluru landmark, bake AO, export GLB, and render panorama."""
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    # PBR materials tuned to the Oceania Pacific twilight palette
    shell_mat = make_pbr_mat("opera_shell_cream", (0.85, 0.82, 0.77), metallic=0.06, roughness=0.32)
    rib_mat = make_pbr_mat("opera_shell_rib", (0.72, 0.69, 0.64), metallic=0.14, roughness=0.28)
    glass_mat = make_pbr_mat(
        "opera_amber_glass",
        (0.18, 0.11, 0.05),
        metallic=0.35,
        roughness=0.16,
        emit=(1.0, 0.74, 0.35),
        emit_strength=4.2,
    )
    bronze_mat = make_pbr_mat("opera_bronze_mullion", (0.16, 0.11, 0.07), metallic=0.78, roughness=0.42)
    granite_mat = make_pbr_mat("opera_granite_dark", (0.15, 0.17, 0.20), metallic=0.06, roughness=0.84)
    granite_light_mat = make_pbr_mat("opera_granite_terrace", (0.24, 0.26, 0.30), metallic=0.04, roughness=0.82)
    frost_mat = make_pbr_mat("oceania_frost_snow", (0.78, 0.85, 0.90), metallic=0.02, roughness=0.88)
    sea_ice_mat = make_pbr_mat("oceania_sea_ice", (0.34, 0.48, 0.60), metallic=0.12, roughness=0.26)
    uluru_mat = make_pbr_mat("uluru_sandstone", (0.58, 0.20, 0.12), metallic=0.03, roughness=0.92)
    scree_mat = make_pbr_mat("uluru_scree", (0.42, 0.14, 0.08), metallic=0.02, roughness=0.94)
    lamp_mat = make_pbr_mat(
        "opera_harbor_lamp",
        (1.0, 0.82, 0.46),
        roughness=0.2,
        emit=(1.0, 0.78, 0.42),
        emit_strength=6.0,
    )

    all_objs: List[bpy.types.Object] = []

    # --- Sydney Opera House (foreground center-left: Three.js x=-0.24, z=+0.18 -> Blender y=-0.18) ---
    opera_xform = Matrix.Translation(Vector((-0.24 * SCALE, -0.18 * SCALE, 0.0))) @ Matrix.Rotation(0.46, 4, "Z")

    # Frozen harbor sea-ice shelf beneath Bennelong Point
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.5 * SCALE, depth=0.016 * SCALE, location=(0.0, 0.0, 0.0))
    ice_apron = bpy.context.active_object
    ice_apron.name = "harbor_sea_ice"
    ice_apron.scale = (1.06, 0.92, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    ice_apron.matrix_world = opera_xform @ Matrix.Translation(Vector((0.0, -0.04 * SCALE, 0.008 * SCALE)))
    ice_apron.data.materials.append(sea_ice_mat)
    all_objs.append(ice_apron)

    # Lower harbor granite podium apron
    all_objs.append(
        _create_box("opera_podium_lower", (0.66 * SCALE, 0.64 * SCALE, 0.056 * SCALE), (0.0, -0.02 * SCALE, 0.028 * SCALE), granite_mat, opera_xform)
    )
    # Upper podium terrace
    all_objs.append(
        _create_box("opera_podium_upper", (0.56 * SCALE, 0.52 * SCALE, 0.052 * SCALE), (0.01 * SCALE, 0.02 * SCALE, 0.08 * SCALE), granite_light_mat, opera_xform)
    )
    # Frost rim cap along terrace front
    all_objs.append(
        _create_box("opera_podium_frost", (0.58 * SCALE, 0.045 * SCALE, 0.008 * SCALE), (0.01 * SCALE, -0.22 * SCALE, 0.109 * SCALE), frost_mat, opera_xform)
    )

    # Monumental ceremonial steps facing front (-Y in Blender == +Z in Three.js)
    step_count = 7
    for s in range(step_count):
        frac = s / (step_count - 1)
        sh = (0.016 + frac * 0.084) * SCALE
        sw = (0.44 - frac * 0.03) * SCALE
        sy = -(0.38 - frac * 0.135) * SCALE
        mat = granite_mat if s % 2 == 0 else granite_light_mat
        all_objs.append(_create_box(f"opera_step_{s}", (sw, 0.034 * SCALE, sh), (0.0, sy, sh * 0.5), mat, opera_xform))

    # Flanking cheek walls and amber harbor bollard lights
    for idx, sx in enumerate((-0.22, 0.22)):
        all_objs.append(
            _create_box(f"opera_cheek_{idx}", (0.024 * SCALE, 0.21 * SCALE, 0.082 * SCALE), (sx * SCALE, -0.30 * SCALE, 0.041 * SCALE), granite_mat, opera_xform)
        )
        all_objs.append(
            _create_box(f"opera_lamp_{idx}", (0.018 * SCALE, 0.018 * SCALE, 0.012 * SCALE), (sx * SCALE, -0.39 * SCALE, 0.09 * SCALE), lamp_mat, opera_xform)
        )

    deck_z = 0.105 * SCALE

    # Cluster 1 — Concert Hall (tallest interlocking soaring sails)
    concert_specs = (
        ("concert_s0", 0.19, 0.27, 0.16, 0.055, 0.012, -0.11, -0.11, 0.0, False, 0.90),
        ("concert_s1", 0.25, 0.42, 0.21, 0.078, 0.014, -0.11, -0.03, 0.0, False, 0.90),
        ("concert_s2", 0.30, 0.575, 0.26, 0.110, 0.016, -0.11, 0.06, 0.0, True, 0.90),
        ("concert_s3", 0.255, 0.435, 0.22, 0.082, 0.014, -0.11, 0.155, 0.0, True, 0.91),
        ("concert_rear", 0.23, 0.34, 0.19, 0.072, 0.013, -0.11, -0.10, math.pi, True, 0.91),
    )
    for name, w, h, d, ov, th, px, py, rz, has_g, gi in concert_specs:
        all_objs.extend(
            _add_shell_assembly(
                name,
                w * SCALE,
                h * SCALE,
                d * SCALE,
                ov * SCALE,
                th * SCALE,
                (px * SCALE, py * SCALE, deck_z),
                rz,
                has_g,
                gi,
                shell_mat,
                rib_mat,
                glass_mat,
                bronze_mat,
                opera_xform,
            )
        )

    # Cluster 2 — Joan Sutherland Theatre (medium parallel sails)
    theatre_specs = (
        ("theatre_s0", 0.15, 0.21, 0.13, 0.044, 0.010, 0.14, -0.13, 0.05, False, 0.90),
        ("theatre_s1", 0.20, 0.325, 0.17, 0.065, 0.012, 0.14, -0.05, 0.05, False, 0.90),
        ("theatre_s2", 0.24, 0.445, 0.21, 0.088, 0.014, 0.14, 0.04, 0.05, True, 0.90),
        ("theatre_s3", 0.20, 0.33, 0.17, 0.068, 0.012, 0.14, 0.12, 0.05, True, 0.91),
        ("theatre_rear", 0.18, 0.26, 0.15, 0.055, 0.011, 0.14, -0.12, math.pi + 0.05, True, 0.91),
    )
    for name, w, h, d, ov, th, px, py, rz, has_g, gi in theatre_specs:
        all_objs.extend(
            _add_shell_assembly(
                name,
                w * SCALE,
                h * SCALE,
                d * SCALE,
                ov * SCALE,
                th * SCALE,
                (px * SCALE, py * SCALE, deck_z),
                rz,
                has_g,
                gi,
                shell_mat,
                rib_mat,
                glass_mat,
                bronze_mat,
                opera_xform,
            )
        )

    # Cluster 3 — Bennelong Restaurant (small forward twin sails)
    bennelong_specs = (
        ("bennelong_s0", 0.145, 0.215, 0.13, 0.052, 0.010, -0.25, -0.24, -0.35, True, 0.90),
        ("bennelong_s1", 0.115, 0.16, 0.105, 0.038, 0.009, -0.23, -0.27, math.pi - 0.35, True, 0.91),
    )
    for name, w, h, d, ov, th, px, py, rz, has_g, gi in bennelong_specs:
        all_objs.extend(
            _add_shell_assembly(
                name,
                w * SCALE,
                h * SCALE,
                d * SCALE,
                ov * SCALE,
                th * SCALE,
                (px * SCALE, py * SCALE, 0.056 * SCALE),
                rz,
                has_g,
                gi,
                shell_mat,
                rib_mat,
                glass_mat,
                bronze_mat,
                opera_xform,
            )
        )

    # --- Uluru (Ayers Rock) Monolith (backdrop center-right: Three.js z=-0.45 -> Blender y=+0.45) ---
    uluru_xform = Matrix.Translation(Vector((0.32 * SCALE, 0.45 * SCALE, 0.0))) @ Matrix.Rotation(-0.18, 4, "Z")
    all_objs.extend(_create_uluru_mesh("uluru_monolith", uluru_mat, frost_mat, scree_mat, uluru_xform))

    if bake_res > 0:
        bake_ao_lightmap_gpu(all_objs, "landmark_oceania_ao", res=bake_res, samples=max(24, samples // 2))

    glb_path = MODELS_3D_DIR / "biomes" / "landmark_oceania.glb"
    export_glb(glb_path, export_animations=False)
    update_manifest(
        "biomes",
        "landmark_oceania",
        generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}",
        schema_version=2,
    )

    if render_panorama:
        render_continent_panorama_gpu(
            out_paths=[
                REPO_ROOT / "public" / "assets" / "biomes" / "oceania-far.png",
                REPO_ROOT / "assets" / "biomes" / "oceania-far.png",
            ],
            sky_top=(0.015, 0.048, 0.095),
            sky_mid=(0.24, 0.14, 0.19),
            sky_horizon=(0.76, 0.34, 0.22),
            samples=max(24, samples // 2),
            width=1600,
            height=900,
            cam_dist=SCALE * 2.1,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Oceania landmark (Sydney Opera House & Uluru).")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--no-panorama", action="store_true")
    args = parser.parse_args(parse_script_args())
    build_landmark(samples=args.samples, bake_res=args.bake_res, render_panorama=not args.no_panorama)


if __name__ == "__main__":
    main()
