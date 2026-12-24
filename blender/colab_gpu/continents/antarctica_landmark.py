"""Headless Blender 4.3 Cycles GPU builder for the Antarctica landmark:
Amundsen-Scott South Pole Geodesic Research Dome, Elevated Radome Wing,
Ceremonial South Pole Marker & Flag Ring, and Tabular Blue Icebergs.

Coordinate Contract (glTF export_yup=True):
  Blender (X, Y, Z) -> Three.js (X, Z, -Y)
  - Ground sits at Blender Z = 0, height runs along Blender +Z
  - Front facade facing Three.js +Z runs toward Blender -Y

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/continents/antarctica_landmark.py -- --samples 64 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import List, Optional, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
PARENT_DIR = SCRIPT_DIR.parent
if str(PARENT_DIR) not in sys.path:
    sys.path.insert(0, str(PARENT_DIR))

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

ASSET_ID = "landmark_antarctica"


def _add_obj(
    obj: bpy.types.Object,
    name: str,
    mat: Optional[bpy.types.Material],
    bucket: List[bpy.types.Object],
) -> bpy.types.Object:
    obj.name = name
    if mat is not None:
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
    bucket.append(obj)
    return obj


def _make_box(
    name: str,
    size: Tuple[float, float, float],
    location: Tuple[float, float, float],
    mat: bpy.types.Material,
    bucket: List[bpy.types.Object],
    rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _add_obj(obj, name, mat, bucket)


def _make_cylinder(
    name: str,
    radius: float,
    depth: float,
    location: Tuple[float, float, float],
    mat: bpy.types.Material,
    bucket: List[bpy.types.Object],
    vertices: int = 16,
    rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    return _add_obj(bpy.context.active_object, name, mat, bucket)


def _make_strut(
    name: str,
    p0: Vector,
    p1: Vector,
    radius: float,
    mat: bpy.types.Material,
    bucket: List[bpy.types.Object],
    vertices: int = 8,
) -> bpy.types.Object:
    delta = p1 - p0
    length = delta.length
    mid = (p0 + p1) * 0.5
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(delta.normalized())
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=max(0.01, length),
        location=mid,
    )
    obj = bpy.context.active_object
    obj.rotation_euler = quat.to_euler()
    return _add_obj(obj, name, mat, bucket)


def _build_clipped_geodesic_dome(
    name: str,
    center: Tuple[float, float, float],
    radius: float,
    subdivisions: int,
    shell_mat: bpy.types.Material,
    truss_mat: bpy.types.Material,
    bucket: List[bpy.types.Object],
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Create a clean upper-hemisphere geodesic aluminum dome with a real 3D truss overlay."""
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=subdivisions,
        radius=radius,
        location=center,
    )
    shell = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(shell.data)
    bm.verts.ensure_lookup_table()
    # Keep upper hemisphere and clamp equator band cleanly to local Z = 0
    to_remove = [f for f in bm.faces if f.calc_center_median().z < -radius * 0.04]
    if to_remove:
        bmesh.ops.delete(bm, geom=to_remove, context="FACES")
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
            horiz = math.hypot(v.co.x, v.co.y)
            if horiz > 1e-4:
                v.co.x = (v.co.x / horiz) * radius
                v.co.y = (v.co.y / horiz) * radius
    bm.to_mesh(shell.data)
    bm.free()
    shell.data.update()
    _add_obj(shell, name, shell_mat, bucket)

    # Duplicate as 3D geodesic wireframe truss slightly proud of the aluminum panels
    truss_mesh = shell.data.copy()
    truss = bpy.data.objects.new(f"{name}_Truss", truss_mesh)
    truss.location = shell.location.copy()
    truss.scale = (1.009, 1.009, 1.009)
    bpy.context.collection.objects.link(truss)
    wire = truss.modifiers.new(name="GeodesicWireframe", type="WIREFRAME")
    wire.thickness = radius * 0.022
    wire.use_replace = True
    wire.use_even_offset = True
    bpy.context.view_layer.objects.active = truss
    try:
        bpy.ops.object.modifier_apply(modifier=wire.name)
    except Exception:
        pass
    _add_obj(truss, f"{name}_Truss", truss_mat, bucket)
    return shell, truss


def _build_tabular_iceberg(
    name: str,
    location: Tuple[float, float, float],
    width: float,
    depth: float,
    height: float,
    seed: int,
    ice_mat: bpy.types.Material,
    deep_ice_mat: bpy.types.Material,
    snow_mat: bpy.types.Material,
    bucket: List[bpy.types.Object],
) -> None:
    rng = random.Random(seed)
    sides = 8
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=sides,
        radius=1.0,
        depth=height,
        location=(location[0], location[1], location[2] + height * 0.5),
    )
    berg = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(berg.data)
    for v in bm.verts:
        ang = math.atan2(v.co.y, v.co.x)
        ny = (v.co.z + height * 0.5) / height
        facet = 0.86 + 0.22 * math.sin(ang * 3.0 + seed) + 0.12 * math.cos(ang * 5.0 - seed * 0.7)
        taper = 0.91 if ny > 0.7 else 1.08
        v.co.x *= width * 0.5 * facet * taper
        v.co.y *= depth * 0.5 * facet * taper
        if ny > 0.95:
            v.co.z = height * 0.5 + rng.uniform(-0.03, 0.035) * height
    bm.to_mesh(berg.data)
    bm.free()
    berg.data.update()
    berg.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.pi * 0.5))
    _add_obj(berg, name, ice_mat, bucket)

    # Flat snow plateau cap
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=sides,
        radius=1.0,
        depth=max(0.28, height * 0.09),
        location=(location[0], location[1], location[2] + height * 0.99),
        rotation=berg.rotation_euler,
    )
    cap = bpy.context.active_object
    cap.scale = (width * 0.44, depth * 0.44, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _add_obj(cap, f"{name}_SnowCap", snow_mat, bucket)

    # Flanking calved glacial spire buttress
    side_sign = 1.0 if rng.random() > 0.5 else -1.0
    bh = height * rng.uniform(0.45, 0.65)
    bpy.ops.mesh.primitive_cone_add(
        vertices=6,
        radius1=min(width, depth) * 0.34,
        radius2=0.25,
        depth=bh,
        location=(
            location[0] + side_sign * width * 0.34,
            location[1] - depth * 0.18,
            location[2] + bh * 0.46,
        ),
        rotation=(0.12, side_sign * 0.18, rng.uniform(0.0, 1.5)),
    )
    _add_obj(bpy.context.active_object, f"{name}_Buttress", deep_ice_mat, bucket)


def _build_helical_stripe(
    name: str,
    center: Tuple[float, float, float],
    radius: float,
    height: float,
    turns: float,
    tube_radius: float,
    mat: bpy.types.Material,
    bucket: List[bpy.types.Object],
) -> None:
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = tube_radius
    curve_data.bevel_resolution = 3
    spline = curve_data.splines.new(type="POLY")
    steps = 64
    spline.points.add(steps)
    cx, cy, cz = center
    for i in range(steps + 1):
        t = i / steps
        ang = t * math.pi * 2.0 * turns
        x = cx + math.cos(ang) * radius
        y = cy + math.sin(ang) * radius
        z = cz + t * height
        spline.points[i].co = (x, y, z, 1.0)
    curve_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(curve_obj)
    bpy.ops.object.select_all(action="DESELECT")
    curve_obj.select_set(True)
    bpy.context.view_layer.objects.active = curve_obj
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.active_object
    _add_obj(mesh_obj, name, mat, bucket)


def build_landmark(
    samples: int = 64,
    bake_res: int = 512,
    render_panorama: bool = True,
) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    # PBR materials tuned for Antarctic night aurora contrast
    snow_mat = make_pbr_mat("ant_snow", (0.86, 0.93, 0.98), roughness=0.92)
    aluminum_mat = make_pbr_mat("ant_aluminum", (0.80, 0.86, 0.91), metallic=0.78, roughness=0.28)
    steel_mat = make_pbr_mat("ant_steel", (0.20, 0.27, 0.35), metallic=0.80, roughness=0.44)
    wing_hull_mat = make_pbr_mat("ant_wing_hull", (0.88, 0.93, 0.97), metallic=0.32, roughness=0.36)
    wing_trim_mat = make_pbr_mat("ant_wing_trim", (0.14, 0.26, 0.36), metallic=0.62, roughness=0.46)
    radome_mat = make_pbr_mat("ant_radome", (0.95, 0.97, 0.99), metallic=0.10, roughness=0.28)
    chrome_mat = make_pbr_mat("ant_chrome", (0.94, 0.97, 1.00), metallic=0.98, roughness=0.06)
    brass_mat = make_pbr_mat("ant_brass", (0.80, 0.62, 0.28), metallic=0.86, roughness=0.28)
    pole_white_mat = make_pbr_mat("ant_pole_white", (0.96, 0.97, 0.99), metallic=0.08, roughness=0.34)
    pole_red_mat = make_pbr_mat("ant_pole_red", (0.85, 0.14, 0.14), metallic=0.12, roughness=0.32)

    amber_glow_mat = make_pbr_mat(
        "ant_amber_glow",
        (1.0, 0.72, 0.32),
        roughness=0.20,
        emit=(1.0, 0.56, 0.14),
        emit_strength=4.2,
    )
    red_strobe_mat = make_pbr_mat(
        "ant_red_strobe",
        (1.0, 0.16, 0.16),
        roughness=0.20,
        emit=(1.0, 0.12, 0.10),
        emit_strength=6.0,
    )
    cyan_beacon_mat = make_pbr_mat(
        "ant_cyan_beacon",
        (0.22, 0.95, 1.0),
        roughness=0.18,
        emit=(0.18, 0.92, 1.0),
        emit_strength=5.5,
    )
    ice_mat = make_pbr_mat(
        "ant_tabular_ice",
        (0.49, 0.80, 0.90),
        metallic=0.08,
        roughness=0.18,
        emit=(0.10, 0.42, 0.56),
        emit_strength=0.45,
        alpha=0.89,
    )
    deep_ice_mat = make_pbr_mat(
        "ant_deep_ice",
        (0.30, 0.66, 0.80),
        metallic=0.10,
        roughness=0.22,
        emit=(0.08, 0.34, 0.48),
        emit_strength=0.38,
        alpha=0.92,
    )

    objs: List[bpy.types.Object] = []

    # 1. Compacted polar snow plateau apron (base at Blender Z = 0)
    apron = _make_cylinder("SnowApron", 18.0, 0.9, (0.0, -0.5, 0.45), snow_mat, objs, vertices=24)
    apron.scale = (1.06, 0.82, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # 2. Towering Tabular Blue Icebergs framing the rear flanks (+Y is rear in Blender)
    _build_tabular_iceberg("Iceberg_Left", (-12.8, 5.6, 0.0), 9.4, 7.2, 14.2, 17, ice_mat, deep_ice_mat, snow_mat, objs)
    _build_tabular_iceberg("Iceberg_Right", (13.0, 7.0, 0.0), 10.2, 7.8, 15.6, 73, ice_mat, deep_ice_mat, snow_mat, objs)
    _build_tabular_iceberg("Iceberg_Rear", (0.6, 10.2, 0.0), 8.2, 5.2, 10.0, 97, deep_ice_mat, ice_mat, snow_mat, objs)

    # Crystalline ice spire flanks
    for side_idx, (sx, sy, sh) in enumerate(((-11.6, -0.8, 8.6), (14.2, 0.6, 7.2))):
        bpy.ops.mesh.primitive_cone_add(
            vertices=6,
            radius1=1.45,
            radius2=0.14,
            depth=sh,
            location=(sx, sy, sh * 0.46),
            rotation=(0.14, -0.18 if side_idx == 0 else 0.2, side_idx * 0.9),
        )
        _add_obj(bpy.context.active_object, f"IceSpire_{side_idx}", ice_mat, objs)

    # 3. Geodesic Aluminum Research Dome (center-left, front facing -Y)
    dome_x, dome_y = -3.6, -1.0
    dome_r = 7.0
    deck_z = 1.45

    # Elevated snow-bridge collar legs
    for i in range(10):
        ang = (i / 10.0) * math.pi * 2.0
        lx = dome_x + math.cos(ang) * dome_r * 0.93
        ly = dome_y + math.sin(ang) * dome_r * 0.93
        if ly < dome_y - dome_r * 0.70 and abs(lx - dome_x) < 2.2:
            continue  # leave clearance for arched entrance tunnel
        _make_cylinder(f"DomeLeg_{i}", 0.30, deck_z, (lx, ly, deck_z * 0.5), steel_mat, objs, vertices=8)
        _make_box(f"DomeFoot_{i}", (0.95, 0.95, 0.34), (lx, ly, 0.17), steel_mat, objs)

    # Circular deck collar
    _make_cylinder("DomeCollar", dome_r * 1.04, 0.68, (dome_x, dome_y, deck_z), steel_mat, objs, vertices=24)

    # Main geodesic dome shell + real wireframe truss ribs
    _build_clipped_geodesic_dome(
        "SouthPoleDome",
        (dome_x, dome_y, deck_z + 0.18),
        dome_r,
        subdivisions=2,
        shell_mat=aluminum_mat,
        truss_mat=steel_mat,
        bucket=objs,
    )

    # Illuminated ring of warm amber interior skylight windows
    win_lat = 0.56
    win_ring_r = math.cos(win_lat) * dome_r * 1.01
    win_z = deck_z + 0.18 + math.sin(win_lat) * dome_r * 1.01
    for i in range(12):
        ang = (i / 12.0) * math.pi * 2.0
        wx = dome_x + math.cos(ang) * win_ring_r
        wy = dome_y + math.sin(ang) * win_ring_r
        outward = Vector((math.cos(ang) * math.cos(win_lat), math.sin(ang) * math.cos(win_lat), math.sin(win_lat)))
        rot = outward.to_track_quat("Y", "Z").to_euler()
        _make_box(f"DomeSkylight_{i}", (1.42, 0.22, 0.88), (wx, wy, win_z), amber_glow_mat, objs, rotation=rot)

    # Apex cupola lantern & red aviation strobe
    cupola_z = deck_z + dome_r
    _make_cylinder("DomeCupola", 1.95, 0.85, (dome_x, dome_y, cupola_z + 0.1), steel_mat, objs, vertices=12)
    _make_cylinder("DomeCupolaGlow", 1.62, 0.42, (dome_x, dome_y, cupola_z + 0.48), amber_glow_mat, objs, vertices=12)
    _make_cylinder("DomeCupolaCap", 1.50, 0.46, (dome_x, dome_y, cupola_z + 0.86), aluminum_mat, objs, vertices=12)
    _make_cylinder("DomeApexMast", 0.12, 2.25, (dome_x, dome_y, cupola_z + 2.08), steel_mat, objs, vertices=8)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.28, location=(dome_x, dome_y, cupola_z + 3.25))
    _add_obj(bpy.context.active_object, "DomeApexStrobe", red_strobe_mat, objs)

    for i in range(4):
        ang = (i / 4.0) * math.pi * 2.0 + math.pi * 0.25
        sr = dome_r * 0.62
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=10,
            ring_count=8,
            radius=0.19,
            location=(dome_x + math.cos(ang) * sr, dome_y + math.sin(ang) * sr, deck_z + dome_r * 0.78 + 0.35),
        )
        _add_obj(bpy.context.active_object, f"DomeStrobe_{i}", red_strobe_mat, objs)

    # Glowing warm amber arched entry tunnel facing -Y (front toward train / Three.js +Z)
    tunnel_len = 5.4
    tunnel_r = 1.75
    tunnel_y = dome_y - dome_r * 0.76 - tunnel_len * 0.38
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=18,
        radius=tunnel_r,
        depth=tunnel_len,
        location=(dome_x, tunnel_y, 1.05),
        rotation=(math.pi * 0.5, 0.0, 0.0),
    )
    t_shell = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(t_shell.data)
    # Keep only upper arch half (post-rotation local Y >= 0 maps to world +Z)
    to_del = [f for f in bm.faces if f.calc_center_median().y < -0.15]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.to_mesh(t_shell.data)
    bm.free()
    _add_obj(t_shell, "EntryTunnelArch", aluminum_mat, objs)

    for sx in (-1.0, 1.0):
        _make_box(f"TunnelWall_{int(sx)}", (0.32, tunnel_len, 1.15), (dome_x + sx * (tunnel_r - 0.12), tunnel_y, 0.58), steel_mat, objs)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=10,
            ring_count=8,
            radius=0.22,
            location=(dome_x + sx * (tunnel_r + 0.38), tunnel_y - tunnel_len * 0.5, 1.65),
        )
        _add_obj(bpy.context.active_object, f"TunnelLamp_{int(sx)}", amber_glow_mat, objs)

    # Warm amber entry portal face
    _make_cylinder(
        "EntryPortalGlow",
        tunnel_r * 0.80,
        0.24,
        (dome_x, tunnel_y - tunnel_len * 0.5 + 0.05, 1.02),
        amber_glow_mat,
        objs,
        vertices=18,
        rotation=(math.pi * 0.5, 0.0, 0.0),
    )
    _make_box("EntryPortalBase", (tunnel_r * 1.56, 0.24, 1.05), (dome_x, tunnel_y - tunnel_len * 0.5 + 0.05, 0.52), amber_glow_mat, objs)

    # 4. Elevated Science & Radome Wing (right-rear)
    wing_x, wing_y = 7.2, 1.3
    wing_w, wing_d, wing_h = 8.6, 4.2, 3.2
    stilt_h = 2.65
    roof_z = stilt_h + wing_h

    # Skybridge connecting dome collar to science wing
    _make_box("Skybridge", (5.5, 1.85, 1.72), (wing_x - 5.5, wing_y - 0.75, stilt_h + 0.65), wing_hull_mat, objs)
    _make_box("SkybridgeWindow", (3.5, 0.14, 0.52), (wing_x - 5.5, wing_y - 1.68, stilt_h + 0.72), amber_glow_mat, objs)

    # Stilts & pads grounded at Z = 0
    for sx in (-3.55, -1.15, 1.15, 3.55):
        for sy in (-1.55, 1.55):
            _make_box(f"WingStilt_{sx}_{sy}", (0.45, 0.45, stilt_h), (wing_x + sx, wing_y + sy, stilt_h * 0.5), steel_mat, objs)
            _make_box(f"WingPad_{sx}_{sy}", (0.86, 0.86, 0.30), (wing_x + sx, wing_y + sy, 0.15), steel_mat, objs)

    # Raised station modular hull + trim fascia
    _make_box("ScienceWingHull", (wing_w, wing_d, wing_h), (wing_x, wing_y, stilt_h + wing_h * 0.5), wing_hull_mat, objs)
    _make_box("ScienceWingSkirt", (wing_w + 0.35, wing_d + 0.35, 0.44), (wing_x, wing_y, stilt_h + 0.16), wing_trim_mat, objs)
    _make_box("ScienceWingFascia", (wing_w + 0.40, wing_d + 0.40, 0.40), (wing_x, wing_y, roof_z - 0.10), wing_trim_mat, objs)

    # Glowing amber lab windows across front (-Y) facade
    for i in range(6):
        wx = wing_x - 3.15 + i * 1.26
        _make_box(f"WingWindow_{i}", (0.82, 0.18, 0.68), (wx, wing_y - wing_d * 0.5 - 0.04, stilt_h + wing_h * 0.54), amber_glow_mat, objs)

    # Access stair ramp descending toward -Y
    _make_box(
        "WingStair",
        (0.95, 4.2, 0.25),
        (wing_x + 2.8, wing_y - wing_d * 0.5 - 1.55, stilt_h * 0.48),
        steel_mat,
        objs,
        rotation=(0.62, 0.0, 0.0),
    )

    # Twin white spherical satellite radomes atop roof collars
    for idx, (rx, ry, rr) in enumerate(((-1.35, 0.25, 1.72), (2.25, 0.30, 1.44))):
        _make_cylinder(f"RadomePed_{idx}", rr * 0.72, 0.85, (wing_x + rx, wing_y + ry, roof_z + 0.42), steel_mat, objs, vertices=12)
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=2,
            radius=rr,
            location=(wing_x + rx, wing_y + ry, roof_z + 0.72 + rr * 0.88),
        )
        _add_obj(bpy.context.active_object, f"RadomeSphere_{idx}", radome_mat, objs)

    # Tall 4-leg lattice meteorological mast reaching ~21.7m height
    mast_x = wing_x - 3.5
    mast_y = wing_y + 1.0
    mast_h = 15.8
    span_bot, span_top = 0.82, 0.22
    for cx in (-1.0, 1.0):
        for cy in (-1.0, 1.0):
            p0 = Vector((mast_x + cx * span_bot, mast_y + cy * span_bot, roof_z))
            p1 = Vector((mast_x + cx * span_top, mast_y + cy * span_top, roof_z + mast_h))
            _make_strut(f"MastLeg_{int(cx)}_{int(cy)}", p0, p1, 0.09, steel_mat, objs, vertices=6)

    for tier in range(1, 7):
        f = tier / 6.5
        sp = span_bot + (span_top - span_bot) * f
        tz = roof_z + f * mast_h
        _make_box(f"MastRing_{tier}", (sp * 2.1, sp * 2.1, 0.14), (mast_x, mast_y, tz), steel_mat, objs)

    # Cross-arm cyan lidar beacons & red aviation strobe tips
    _make_box("MastCrossArm", (2.5, 0.16, 0.16), (mast_x, mast_y, roof_z + mast_h * 0.72), steel_mat, objs)
    for sx in (-1.22, 1.22):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=10,
            ring_count=8,
            radius=0.21,
            location=(mast_x + sx, mast_y, roof_z + mast_h * 0.72 + 0.10),
        )
        _add_obj(bpy.context.active_object, f"MastCyanTip_{int(sx)}", cyan_beacon_mat, objs)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.22, location=(mast_x, mast_y, roof_z + mast_h * 0.45))
    _add_obj(bpy.context.active_object, "MastMidRed", red_strobe_mat, objs)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.32, location=(mast_x, mast_y, roof_z + mast_h + 0.28))
    _add_obj(bpy.context.active_object, "MastTopRed", red_strobe_mat, objs)

    # Tilted parabolic satellite dish on east roof edge
    dish_x, dish_y = wing_x + 3.6, wing_y - 1.3
    _make_cylinder("DishPedestal", 0.24, 1.4, (dish_x, dish_y, roof_z + 0.7), steel_mat, objs, vertices=10)
    bpy.ops.mesh.primitive_cone_add(
        vertices=18,
        radius1=1.45,
        radius2=0.18,
        depth=0.65,
        location=(dish_x, dish_y, roof_z + 1.68),
        rotation=(0.68, 0.35, -0.45),
    )
    _add_obj(bpy.context.active_object, "ParabolicDish", radome_mat, objs)

    # 5. Ceremonial South Pole Marker (foreground center-right, Blender -Y)
    cp_x, cp_y = 4.9, -11.0
    _make_cylinder("CeremonialSnowPad", 4.6, 0.56, (cp_x, cp_y, 0.28), snow_mat, objs, vertices=20)
    _make_cylinder("CeremonialPlinth", 1.05, 0.46, (cp_x, cp_y, 0.74), brass_mat, objs, vertices=14)

    shaft_r = 0.42
    shaft_h = 4.2
    _make_cylinder("CeremonialPoleShaft", shaft_r, shaft_h, (cp_x, cp_y, 0.96 + shaft_h * 0.5), pole_white_mat, objs, vertices=18)
    _build_helical_stripe(
        "CeremonialBarberStripe",
        (cp_x, cp_y, 1.05),
        radius=shaft_r + 0.04,
        height=shaft_h - 0.2,
        turns=3.2,
        tube_radius=0.12,
        mat=pole_red_mat,
        bucket=objs,
    )
    _make_cylinder("CeremonialTopCollar", 0.62, 0.44, (cp_x, cp_y, 0.96 + shaft_h + 0.14), brass_mat, objs, vertices=16)
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24,
        ring_count=16,
        radius=0.88,
        location=(cp_x, cp_y, 0.96 + shaft_h + 1.15),
    )
    _add_obj(bpy.context.active_object, "CeremonialChromeGlobe", chrome_mat, objs)

    # Semicircular ring of 12 colorful expedition flags on tilted snowdrifts
    flag_palette = [
        (0.12, 0.40, 0.72),
        (0.85, 0.22, 0.22),
        (0.15, 0.64, 0.41),
        (0.95, 0.76, 0.18),
        (0.91, 0.45, 0.16),
        (0.14, 0.66, 0.72),
        (0.94, 0.96, 0.98),
        (0.56, 0.24, 0.77),
        (0.20, 0.28, 0.71),
        (0.77, 0.18, 0.44),
        (0.29, 0.75, 0.35),
        (0.92, 0.33, 0.22),
    ]
    ring_r = 3.65
    for i in range(12):
        t = i / 11.0
        ang = 0.06 * math.pi + t * 0.88 * math.pi  # wraps behind pole in Blender +Y so -Y view is open
        fx = cp_x + math.cos(ang) * ring_r
        fy = cp_y + math.sin(ang) * ring_r
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.56, radius2=0.08, depth=0.65, location=(fx, fy, 0.34))
        _add_obj(bpy.context.active_object, f"FlagDrift_{i}", snow_mat, objs)

        mast_h_flag = 3.45 + ((i * 7) % 5 - 2) * 0.11
        tilt = Euler((0.04 * math.sin(i), 0.10, 0.0), "XYZ")
        _make_cylinder(f"FlagPole_{i}", 0.075, mast_h_flag, (fx, fy, 0.45 + mast_h_flag * 0.5), steel_mat, objs, vertices=8, rotation=tilt)
        flag_mat = make_pbr_mat(f"ant_flag_{i}", flag_palette[i % len(flag_palette)], roughness=0.72)
        _make_box(
            f"ExpeditionFlag_{i}",
            (1.25, 0.07, 0.76),
            (fx + 0.68, fy, 0.45 + mast_h_flag - 0.45),
            flag_mat,
            objs,
            rotation=tilt,
        )

    # Bake Cycles GPU Ambient Occlusion onto opaque structural meshes before export
    if bake_res > 0:
        opaque_objs = [o for o in objs if not o.name.startswith(("Iceberg_", "IceSpire_"))]
        bake_ao_lightmap_gpu(
            opaque_objs,
            f"{ASSET_ID}_ao",
            res=bake_res,
            samples=max(24, samples // 2),
        )

    # Export glTF GLB (no animations) and update manifest
    glb_path = MODELS_3D_DIR / "biomes" / f"{ASSET_ID}.glb"
    export_glb(glb_path, use_selection=False, export_animations=False)
    update_manifest(
        "biomes",
        ASSET_ID,
        generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}",
        schema_version=2,
    )

    if render_panorama:
        render_continent_panorama_gpu(
            out_paths=[
                REPO_ROOT / "public" / "assets" / "biomes" / "antarctica-far.png",
                REPO_ROOT / "assets" / "biomes" / "antarctica-far.png",
            ],
            sky_top=(0.005, 0.012, 0.035),
            sky_mid=(0.015, 0.085, 0.115),
            sky_horizon=(0.14, 0.30, 0.44),
            samples=max(16, samples // 2),
            width=1600,
            height=900,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Antarctica South Pole landmark GLB and panorama.")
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
