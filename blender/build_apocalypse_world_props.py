#!/usr/bin/env python3
"""Headless Blender 5.3.1 builder for post-apocalyptic world scene 3D props.

Generates 10 grounded, WebGL 2-friendly GLB assets into both:
  - godot/models/biomes/
  - models/3d/biomes/

Core 7 assets:
  1. apoc_abandoned_car.glb        - snow-buried sedan, popped hood, canted wheel
  2. apoc_abandoned_suv.glb        - off-road SUV, roof rack, crate, bullbar, spare tire
  3. apoc_abandoned_truck.glb      - jackknifed semi cab + tilted trailer, open rear door
  4. apoc_abandoned_bus.glb        - derelict evacuation bus banked into snow
  5. apoc_ruined_apartment.glb     - 7-story concrete block, blown-out corner, balconies, rebar, icicles
  6. apoc_ruined_factory.glb       - sawtooth-roof industrial hall, caved-in bay, snapped smokestack
  7. apoc_highway_pileup.glb       - collapsed elevated overpass, guardrails, rebar, two stranded sedans

Additional world-scene storytelling bundle (3 assets):
  8. apoc_derailed_tanker.glb      - derailed frozen freight rail tanker half-buried in drift
  9. apoc_evac_checkpoint.glb      - abandoned evacuation roadblock, jersey barriers, guard booth, snapped gate
 10. apoc_frozen_billboard.glb     - tilted wind-shredded highway billboard gantry with torn panels & icicles

Usage:
  blender -b --factory-startup -P blender/build_apocalypse_world_props.py
"""
from __future__ import annotations

import math
import random
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIRS = [
    REPO_ROOT / "godot" / "models" / "biomes",
    REPO_ROOT / "models" / "3d" / "biomes",
]


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(
    name: str,
    color: Tuple[float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.85,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Metallic"].default_value = float(metallic)
        bsdf.inputs["Roughness"].default_value = float(roughness)
    return mat


def make_palette() -> Dict[str, bpy.types.Material]:
    return {
        "concrete": make_mat("apoc_concrete", (0.28, 0.31, 0.35), metallic=0.06, roughness=0.92),
        "brick": make_mat("apoc_brick_concrete", (0.26, 0.23, 0.22), metallic=0.05, roughness=0.94),
        "dark_void": make_mat("apoc_dark_void", (0.04, 0.05, 0.06), metallic=0.12, roughness=0.90),
        "steel": make_mat("apoc_rusted_steel", (0.22, 0.19, 0.18), metallic=0.72, roughness=0.62),
        "snow": make_mat("apoc_snow_drift", (0.74, 0.82, 0.90), metallic=0.02, roughness=0.92),
        "ice": make_mat("apoc_glacier_ice", (0.38, 0.60, 0.78), metallic=0.10, roughness=0.24),
        "paint": make_mat("apoc_vehicle_paint", (0.42, 0.48, 0.54), metallic=0.38, roughness=0.58),
        "rubber": make_mat("apoc_tire_rubber", (0.07, 0.08, 0.09), metallic=0.04, roughness=0.92),
        "asphalt": make_mat("apoc_road_asphalt", (0.11, 0.12, 0.14), metallic=0.05, roughness=0.94),
    }


def _add_box(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    xf_parent: Optional[Matrix] = None,
) -> None:
    sx, sy, sz = (max(0.02, abs(size[0])), max(0.02, abs(size[1])), max(0.02, abs(size[2])))
    xf = (
        Matrix.Translation(Vector(center))
        @ Euler(rot, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )
    if xf_parent is not None:
        xf = xf_parent @ xf
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _add_beam(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    thickness: float,
    depth: Optional[float] = None,
    xf_parent: Optional[Matrix] = None,
) -> None:
    vec = p1 - p0
    length = vec.length
    if length < 0.02:
        return
    z_axis = vec.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_axis.z) < 0.95 else Vector((1.0, 0.0, 0.0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    t = max(0.02, thickness)
    d = max(0.02, depth if depth is not None else thickness)
    xf = Matrix.Translation((p0 + p1) * 0.5) @ rot @ Matrix.Diagonal((t, d, length, 1.0))
    if xf_parent is not None:
        xf = xf_parent @ xf
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _add_cyl(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    radius1: float,
    radius2: float,
    height: float,
    segments: int = 10,
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    xf_parent: Optional[Matrix] = None,
) -> None:
    xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    if xf_parent is not None:
        xf = xf_parent @ xf
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=True,
        segments=max(5, segments),
        radius1=max(0.02, radius1),
        radius2=max(0.02, radius2),
        depth=max(0.02, height),
        matrix=xf,
    )


def _add_wheel(
    bm_rubber: bmesh.types.BMesh,
    bm_steel: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    radius: float,
    width: float,
    rot_extra: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    xf_parent: Optional[Matrix] = None,
) -> None:
    # Wheel axis along Y (rotated 90 deg around X)
    base_rot = (math.pi * 0.5 + rot_extra[0], rot_extra[1], rot_extra[2])
    _add_cyl(bm_rubber, center, radius, radius, width, segments=10, rot=base_rot, xf_parent=xf_parent)
    _add_cyl(bm_steel, center, radius * 0.56, radius * 0.56, width * 1.06, segments=8, rot=base_rot, xf_parent=xf_parent)


def _add_icicle(
    bm: bmesh.types.BMesh,
    x: float,
    y: float,
    z_top: float,
    length: float,
    radius: float,
    xf_parent: Optional[Matrix] = None,
) -> None:
    _add_cyl(bm, (x, y, z_top - length * 0.5), 0.025, radius, length, segments=5, xf_parent=xf_parent)


def _add_snow_mound(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    rx: float,
    ry: float,
    height: float,
    segments: int = 9,
    rot_z: float = 0.0,
    xf_parent: Optional[Matrix] = None,
) -> None:
    xf = (
        Matrix.Translation(Vector(center))
        @ Euler((0.0, 0.0, rot_z), "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((rx, ry, height, 1.0))
    )
    if xf_parent is not None:
        xf = xf_parent @ xf
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=True,
        segments=segments,
        radius1=1.0,
        radius2=0.38,
        depth=1.0,
        matrix=xf,
    )


def _finalize_and_export(
    asset_id: str,
    parts: List[Tuple[str, bmesh.types.BMesh, bpy.types.Material, bool]],
) -> int:
    objs: List[bpy.types.Object] = []
    for name, bm, mat, smooth in parts:
        if len(bm.faces) == 0:
            bm.free()
            continue
        bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        if mesh.polygons:
            mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
            mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat)
        objs.append(obj)

    # Ground entire asset so min Z == 0.0 and X/Y are centered around 0
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objs:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)

    cx = 0.5 * (mins.x + maxs.x)
    cy = 0.5 * (mins.y + maxs.y)
    shift = Vector((-cx, -cy, -mins.z))
    for obj in objs:
        obj.location += shift

    for d in OUT_DIRS:
        d.mkdir(parents=True, exist_ok=True)
    primary = OUT_DIRS[0] / f"{asset_id}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(primary),
        export_format="GLB",
        use_selection=False,
        export_yup=True,
        export_materials="EXPORT",
        export_apply=True,
    )
    for extra_dir in OUT_DIRS[1:]:
        shutil.copy2(primary, extra_dir / f"{asset_id}.glb")
    return primary.stat().st_size


def _stamp_sedan(
    bm_paint: bmesh.types.BMesh,
    bm_dark: bmesh.types.BMesh,
    bm_steel: bmesh.types.BMesh,
    bm_rubber: bmesh.types.BMesh,
    bm_snow: bmesh.types.BMesh,
    xf: Optional[Matrix] = None,
    pop_hood: bool = True,
    cant_wheel: bool = True,
    add_drift: bool = True,
) -> None:
    # Main lower chassis
    _add_box(bm_paint, (0.0, 0.0, 0.62), (4.45, 1.80, 0.68), xf_parent=xf)
    # Tapered front nose & rear deck
    _add_box(bm_paint, (1.62, 0.0, 0.58), (1.35, 1.74, 0.58), (0.0, 0.06, 0.0), xf_parent=xf)
    _add_box(bm_paint, (-1.66, 0.0, 0.66), (1.18, 1.74, 0.56), (0.0, -0.04, 0.0), xf_parent=xf)
    # Bumpers & grille
    _add_box(bm_steel, (2.26, 0.0, 0.42), (0.20, 1.84, 0.24), xf_parent=xf)
    _add_box(bm_steel, (-2.26, 0.0, 0.44), (0.20, 1.84, 0.26), xf_parent=xf)
    _add_box(bm_dark, (2.24, 0.0, 0.62), (0.12, 1.18, 0.24), xf_parent=xf)

    # Cabin greenhouse & pillars
    _add_box(bm_dark, (-0.18, 0.0, 1.18), (2.22, 1.56, 0.58), xf_parent=xf)
    _add_box(bm_paint, (-0.22, 0.0, 1.48), (1.74, 1.50, 0.14), xf_parent=xf)
    for px, tilt_y in ((0.82, -0.45), (-0.16, 0.0), (-1.18, 0.42)):
        for sy in (-0.74, 0.74):
            _add_box(bm_paint, (px, sy, 1.18), (0.14, 0.10, 0.62), (0.0, tilt_y, 0.0), xf_parent=xf)

    # Popped hood + exposed rusted engine block
    if pop_hood:
        _add_box(bm_dark, (1.46, 0.0, 0.88), (1.16, 1.46, 0.18), xf_parent=xf)
        _add_box(bm_steel, (1.48, 0.0, 0.96), (0.72, 0.66, 0.42), xf_parent=xf)
        _add_beam(bm_steel, Vector((1.05, -0.48, 0.92)), Vector((1.88, -0.48, 1.24)), 0.05, xf_parent=xf)
        _add_box(bm_paint, (1.42, 0.0, 1.26), (1.28, 1.62, 0.09), (0.04, -0.36, 0.02), xf_parent=xf)
        _add_box(bm_snow, (1.40, 0.0, 1.33), (1.16, 1.48, 0.10), (0.04, -0.36, 0.02), xf_parent=xf)
    else:
        _add_box(bm_snow, (1.48, 0.0, 0.98), (1.24, 1.54, 0.16), (0.0, 0.06, 0.0), xf_parent=xf)

    # Wheels (front-right wheel snapped/canted outward)
    wheel_specs = [
        (1.38, -0.90, (0.0, 0.0, 0.0)),
        (1.38, 0.96, (0.34, 0.18, 0.28) if cant_wheel else (0.0, 0.0, 0.0)),
        (-1.34, -0.90, (0.0, 0.0, 0.0)),
        (-1.34, 0.90, (0.0, 0.0, 0.0)),
    ]
    for wx, wy, wrot in wheel_specs:
        _add_wheel(bm_rubber, bm_steel, (wx, wy, 0.36), 0.36, 0.26, rot_extra=wrot, xf_parent=xf)

    # Roof & trunk snow crust
    _add_box(bm_snow, (-0.22, 0.0, 1.58), (1.66, 1.42, 0.16), xf_parent=xf)
    _add_box(bm_snow, (-1.68, 0.0, 0.98), (1.06, 1.58, 0.18), xf_parent=xf)
    if add_drift:
        _add_snow_mound(bm_snow, (-0.45, -1.05, 0.36), 2.35, 1.05, 0.72, segments=9, rot_z=0.14, xf_parent=xf)
        _add_snow_mound(bm_snow, (1.65, 0.75, 0.28), 1.35, 0.95, 0.56, segments=8, rot_z=-0.22, xf_parent=xf)


# ---------------------------------------------------------------------------
# 1. Abandoned Sedan
# ---------------------------------------------------------------------------
def build_abandoned_car() -> int:
    reset_scene()
    pal = make_palette()
    bm_paint, bm_dark, bm_steel, bm_rubber, bm_snow = (bmesh.new() for _ in range(5))
    tilt = Euler((0.08, -0.05, 0.0), "XYZ").to_matrix().to_4x4()
    _stamp_sedan(bm_paint, bm_dark, bm_steel, bm_rubber, bm_snow, xf=tilt, pop_hood=True, cant_wheel=True, add_drift=True)
    return _finalize_and_export(
        "apoc_abandoned_car",
        [
            ("car_paint", bm_paint, pal["paint"], False),
            ("car_windows", bm_dark, pal["dark_void"], False),
            ("car_steel", bm_steel, pal["steel"], False),
            ("car_tires", bm_rubber, pal["rubber"], False),
            ("car_snow", bm_snow, pal["snow"], True),
        ],
    )


# ---------------------------------------------------------------------------
# 2. Abandoned Off-Road SUV
# ---------------------------------------------------------------------------
def build_abandoned_suv() -> int:
    reset_scene()
    pal = make_palette()
    bm_paint, bm_dark, bm_steel, bm_rubber, bm_snow = (bmesh.new() for _ in range(5))
    xf = Euler((-0.07, 0.04, 0.0), "XYZ").to_matrix().to_4x4()

    # Rugged boxy body + fender flares
    _add_box(bm_paint, (0.0, 0.0, 0.84), (4.68, 1.98, 0.78), xf_parent=xf)
    _add_box(bm_paint, (-0.32, 0.0, 1.56), (3.12, 1.88, 0.72), xf_parent=xf)
    _add_box(bm_dark, (-0.30, 0.0, 1.54), (2.94, 1.92, 0.54), xf_parent=xf)
    _add_box(bm_paint, (-0.32, 0.0, 1.94), (3.02, 1.84, 0.14), xf_parent=xf)
    # Pillars around cabin
    for px in (1.16, 0.16, -0.84, -1.78):
        for sy in (-0.91, 0.91):
            _add_box(bm_paint, (px, sy, 1.56), (0.16, 0.12, 0.70), xf_parent=xf)
    # Front heavy steel bullbar & winch bumper
    _add_box(bm_steel, (2.42, 0.0, 0.58), (0.28, 2.04, 0.30), xf_parent=xf)
    for sy in (-0.56, 0.56):
        _add_beam(bm_steel, Vector((2.46, sy, 0.64)), Vector((2.58, sy, 1.24)), 0.08, xf_parent=xf)
    _add_beam(bm_steel, Vector((2.58, -0.82, 1.22)), Vector((2.58, 0.82, 1.22)), 0.07, xf_parent=xf)
    _add_beam(bm_steel, Vector((2.54, -0.86, 0.94)), Vector((2.54, 0.86, 0.94)), 0.06, xf_parent=xf)
    _add_box(bm_dark, (2.36, 0.0, 0.92), (0.12, 1.38, 0.36), xf_parent=xf)
    # Rear bumper + rear-mounted spare tire
    _add_box(bm_steel, (-2.40, 0.0, 0.56), (0.24, 2.02, 0.28), xf_parent=xf)
    _add_cyl(bm_rubber, (-2.48, 0.18, 1.18), 0.44, 0.44, 0.28, segments=10, rot=(0.0, math.pi * 0.5, 0.0), xf_parent=xf)
    _add_cyl(bm_steel, (-2.50, 0.18, 1.18), 0.24, 0.24, 0.31, segments=8, rot=(0.0, math.pi * 0.5, 0.0), xf_parent=xf)

    # Roof rack + strapped cargo crate & fuel jerrycans
    for sy in (-0.78, 0.78):
        _add_beam(bm_steel, Vector((-1.65, sy, 2.12)), Vector((0.92, sy, 2.12)), 0.06, xf_parent=xf)
    for px in (-1.55, -0.70, 0.12, 0.85):
        _add_beam(bm_steel, Vector((px, -0.78, 2.08)), Vector((px, 0.78, 2.08)), 0.05, xf_parent=xf)
        for sy in (-0.76, 0.76):
            _add_beam(bm_steel, Vector((px, sy, 1.96)), Vector((px, sy, 2.14)), 0.05, xf_parent=xf)
    _add_box(bm_steel, (-0.82, -0.14, 2.36), (1.28, 0.96, 0.48), (0.04, -0.05, 0.14), xf_parent=xf)
    _add_box(bm_paint, (0.36, 0.24, 2.32), (0.52, 0.34, 0.44), (0.0, 0.0, -0.18), xf_parent=xf)

    # Chunky off-road wheels
    for wx in (1.46, -1.42):
        for sy in (-0.98, 0.98):
            _add_wheel(bm_rubber, bm_steel, (wx, sy, 0.46), 0.46, 0.32, xf_parent=xf)

    # Snow blanket & side drift
    _add_box(bm_snow, (-0.34, 0.0, 2.04), (2.78, 1.66, 0.16), xf_parent=xf)
    _add_box(bm_snow, (1.68, 0.0, 1.26), (1.32, 1.78, 0.18), xf_parent=xf)
    _add_box(bm_snow, (-0.82, -0.14, 2.64), (1.20, 0.88, 0.14), (0.04, -0.05, 0.14), xf_parent=xf)
    _add_snow_mound(bm_snow, (0.65, 1.15, 0.44), 2.35, 1.10, 0.86, segments=9, rot_z=-0.12, xf_parent=xf)

    return _finalize_and_export(
        "apoc_abandoned_suv",
        [
            ("suv_paint", bm_paint, pal["paint"], False),
            ("suv_windows", bm_dark, pal["dark_void"], False),
            ("suv_steel", bm_steel, pal["steel"], False),
            ("suv_tires", bm_rubber, pal["rubber"], False),
            ("suv_snow", bm_snow, pal["snow"], True),
        ],
    )


# ---------------------------------------------------------------------------
# 3. Abandoned Jackknifed Semi Truck & Trailer
# ---------------------------------------------------------------------------
def build_abandoned_truck() -> int:
    reset_scene()
    pal = make_palette()
    bm_paint, bm_dark, bm_steel, bm_rubber, bm_snow = (bmesh.new() for _ in range(5))

    # Trailer tilted & canted on rear side
    tr_xf = Matrix.Translation(Vector((-2.6, 0.0, 0.0))) @ Euler((0.15, -0.03, 0.0), "XYZ").to_matrix().to_4x4()
    _add_box(bm_steel, (0.0, 0.0, 1.12), (10.6, 2.35, 0.38), xf_parent=tr_xf)
    # Hollowed rear shell so open rear door reveals dark cargo interior
    _add_box(bm_dark, (0.0, 0.0, 2.48), (10.1, 2.24, 2.28), xf_parent=tr_xf)
    _add_box(bm_paint, (0.28, -1.24, 2.52), (10.4, 0.18, 2.52), xf_parent=tr_xf)
    _add_box(bm_paint, (0.28, 1.24, 2.52), (10.4, 0.18, 2.52), xf_parent=tr_xf)
    _add_box(bm_paint, (5.38, 0.0, 2.52), (0.20, 2.58, 2.52), xf_parent=tr_xf)
    _add_box(bm_paint, (0.28, 0.0, 3.74), (10.5, 2.62, 0.18), xf_parent=tr_xf)
    # Side corrugation ribs on trailer
    for rx in (-3.8, -2.0, -0.2, 1.6, 3.4, 4.8):
        for sy in (-1.34, 1.34):
            _add_box(bm_steel, (rx, sy, 2.52), (0.14, 0.08, 2.42), xf_parent=tr_xf)
    # Rear doors: left door ajar, right door swung wide open with spilled crate
    _add_box(bm_paint, (-5.12, -0.68, 2.48), (0.12, 1.18, 2.40), (0.0, 0.0, -0.35), xf_parent=tr_xf)
    _add_box(bm_paint, (-5.68, 1.56, 2.44), (0.12, 1.22, 2.40), (0.06, 0.0, 1.18), xf_parent=tr_xf)
    _add_box(bm_steel, (-6.25, -0.22, 0.62), (1.35, 1.15, 0.95), (0.18, -0.24, 0.48))
    # Trailer tandem rear axles + landing gear
    for ax in (-3.6, -2.3):
        for sy in (-1.14, 1.14):
            _add_wheel(bm_rubber, bm_steel, (ax, sy, 0.56), 0.56, 0.42, xf_parent=tr_xf)
    for sy in (-0.82, 0.82):
        _add_beam(bm_steel, Vector((3.2, sy, 1.05)), Vector((3.2, sy, 0.15)), 0.14, xf_parent=tr_xf)

    # Jackknifed tractor cab rotated ~32 deg relative to trailer
    cab_xf = Matrix.Translation(Vector((4.8, 1.15, 0.0))) @ Euler((-0.07, 0.04, 0.56), "XYZ").to_matrix().to_4x4()
    _add_box(bm_steel, (0.0, 0.0, 0.92), (5.4, 2.18, 0.40), xf_parent=cab_xf)
    # Long-nose engine hood + radiator grille
    _add_box(bm_paint, (1.58, 0.0, 1.62), (2.05, 1.92, 1.08), (0.0, 0.05, 0.0), xf_parent=cab_xf)
    _add_box(bm_steel, (2.64, 0.0, 1.56), (0.16, 1.46, 0.96), xf_parent=cab_xf)
    _add_box(bm_steel, (2.74, 0.0, 0.72), (0.28, 2.38, 0.42), xf_parent=cab_xf)
    # Cab & sleeper box + dark windshield
    _add_box(bm_paint, (-0.35, 0.0, 2.18), (2.28, 2.28, 1.98), xf_parent=cab_xf)
    _add_box(bm_dark, (0.76, 0.0, 2.48), (0.18, 1.96, 0.76), xf_parent=cab_xf)
    _add_box(bm_dark, (-0.18, 0.0, 2.48), (1.35, 2.34, 0.68), xf_parent=cab_xf)
    # Twin vertical chrome/rusted exhaust stacks & cylindrical fuel tanks
    for sy in (-1.18, 1.18):
        _add_cyl(bm_steel, (-0.98, sy, 2.52), 0.11, 0.11, 2.85, segments=8, xf_parent=cab_xf)
        _add_cyl(bm_steel, (-0.25, sy * 0.92, 0.88), 0.34, 0.34, 1.65, segments=8, rot=(0.0, math.pi * 0.5, 0.0), xf_parent=cab_xf)
    # Cab wheels (steer + tandem drive)
    for ax in (1.92, -1.15, -2.35):
        for sy in (-1.08, 1.08):
            _add_wheel(bm_rubber, bm_steel, (ax, sy, 0.56), 0.56, 0.38, xf_parent=cab_xf)

    # Heavy snow caps & bank drift
    _add_box(bm_snow, (0.28, 0.0, 3.92), (10.3, 2.48, 0.28), xf_parent=tr_xf)
    _add_box(bm_snow, (-0.35, 0.0, 3.24), (2.18, 2.16, 0.24), xf_parent=cab_xf)
    _add_box(bm_snow, (1.58, 0.0, 2.22), (1.92, 1.78, 0.20), (0.0, 0.05, 0.0), xf_parent=cab_xf)
    _add_snow_mound(bm_snow, (-2.8, -1.85, 0.65), 4.8, 1.65, 1.35, segments=10, rot_z=0.08)
    _add_snow_mound(bm_snow, (5.2, 2.35, 0.52), 2.6, 1.45, 1.05, segments=9, rot_z=0.45)

    return _finalize_and_export(
        "apoc_abandoned_truck",
        [
            ("truck_paint", bm_paint, pal["paint"], False),
            ("truck_windows", bm_dark, pal["dark_void"], False),
            ("truck_steel", bm_steel, pal["steel"], False),
            ("truck_tires", bm_rubber, pal["rubber"], False),
            ("truck_snow", bm_snow, pal["snow"], True),
        ],
    )


# ---------------------------------------------------------------------------
# 4. Abandoned Evacuation Bus
# ---------------------------------------------------------------------------
def build_abandoned_bus() -> int:
    reset_scene()
    pal = make_palette()
    bm_paint, bm_dark, bm_steel, bm_rubber, bm_snow, bm_ice = (bmesh.new() for _ in range(6))

    xf = Euler((0.16, -0.04, 0.0), "XYZ").to_matrix().to_4x4()
    # Main bus body shell
    _add_box(bm_paint, (0.0, 0.0, 1.18), (11.4, 2.54, 1.16), xf_parent=xf)
    _add_box(bm_dark, (0.0, 0.0, 2.18), (11.15, 2.48, 0.94), xf_parent=xf)
    _add_box(bm_paint, (0.0, 0.0, 2.86), (11.35, 2.52, 0.44), xf_parent=xf)
    # Front & rear caps + bumpers
    _add_box(bm_paint, (5.58, 0.0, 1.90), (0.34, 2.52, 2.36), (0.0, -0.06, 0.0), xf_parent=xf)
    _add_box(bm_dark, (5.68, 0.0, 2.14), (0.18, 2.22, 0.96), (0.0, -0.06, 0.0), xf_parent=xf)
    _add_box(bm_paint, (-5.58, 0.0, 1.90), (0.34, 2.52, 2.36), xf_parent=xf)
    _add_box(bm_steel, (5.78, 0.0, 0.68), (0.28, 2.58, 0.34), xf_parent=xf)
    _add_box(bm_steel, (-5.78, 0.0, 0.68), (0.28, 2.58, 0.34), xf_parent=xf)
    # Window mullions along both flanks
    for wx in (-4.4, -2.9, -1.4, 0.1, 1.6, 3.1, 4.4):
        for sy in (-1.25, 1.25):
            _add_box(bm_paint, (wx, sy, 2.18), (0.18, 0.10, 0.98), xf_parent=xf)
    # Open front passenger door folded out
    _add_box(bm_steel, (4.35, -1.48, 1.56), (0.14, 0.72, 1.96), (0.0, 0.0, -0.55), xf_parent=xf)
    # Roof HVAC pods & tilted emergency escape hatch
    _add_box(bm_steel, (-1.8, 0.0, 3.22), (2.4, 1.56, 0.32), xf_parent=xf)
    _add_box(bm_steel, (2.1, 0.0, 3.20), (1.7, 1.44, 0.28), xf_parent=xf)
    _add_box(bm_steel, (0.25, 0.0, 3.22), (0.88, 0.84, 0.10), (0.22, 0.0, 0.0), xf_parent=xf)

    # Wheels
    for wx in (3.65, -3.25, -4.45):
        for sy in (-1.18, 1.18):
            _add_wheel(bm_rubber, bm_steel, (wx, sy, 0.54), 0.54, 0.36, xf_parent=xf)

    # Heavy drifted snow cap + hanging icicles on low edge
    _add_box(bm_snow, (0.0, 0.0, 3.16), (11.1, 2.38, 0.24), xf_parent=xf)
    _add_snow_mound(bm_snow, (0.4, -1.65, 0.72), 5.6, 1.65, 1.48, segments=10, rot_z=0.04)
    _add_snow_mound(bm_snow, (4.8, 1.15, 0.46), 2.2, 1.25, 0.95, segments=8, rot_z=-0.20)
    for ix in (-4.0, -2.2, -0.4, 1.4, 3.2):
        _add_icicle(bm_ice, ix, -1.32, 2.75, 0.65 + (abs(ix) % 0.5), 0.09, xf_parent=xf)

    return _finalize_and_export(
        "apoc_abandoned_bus",
        [
            ("bus_paint", bm_paint, pal["paint"], False),
            ("bus_windows", bm_dark, pal["dark_void"], False),
            ("bus_steel", bm_steel, pal["steel"], False),
            ("bus_tires", bm_rubber, pal["rubber"], False),
            ("bus_snow", bm_snow, pal["snow"], True),
            ("bus_icicles", bm_ice, pal["ice"], False),
        ],
    )


# ---------------------------------------------------------------------------
# 5. Ruined 7-Story Concrete Apartment Block
# ---------------------------------------------------------------------------
def build_ruined_apartment() -> int:
    reset_scene()
    pal = make_palette()
    rng = random.Random(501)
    bm_conc, bm_dark, bm_steel, bm_snow, bm_ice = (bmesh.new() for _ in range(5))

    w, d = 15.6, 11.4
    floors = 7
    fh = 3.35

    # Buried rubble plinth + recessed dark hollow interior core
    _add_box(bm_conc, (0.0, 0.0, 0.8), (w * 1.10, d * 1.10, 1.6))
    _add_box(bm_dark, (-0.5, 0.2, floors * fh * 0.44), (w * 0.74, d * 0.70, floors * fh * 0.84))

    for fl in range(floors):
        z = 1.4 + fl * fh
        blown_corner = fl >= 4  # Blown-out +X / -Y upper corner on floors 5-7
        slab_w = w * (0.76 if fl >= 6 else (0.86 if blown_corner else 1.0))
        slab_x = -0.5 * (w - slab_w)
        tilt_x = rng.uniform(-0.04, 0.04) * (1.0 if blown_corner else 0.2)
        tilt_y = -0.05 if blown_corner else 0.0
        _add_box(bm_conc, (slab_x, 0.0, z), (slab_w, d, 0.44), (tilt_x, tilt_y, 0.0))
        if fl >= 2:
            _add_box(bm_snow, (slab_x - 0.2, 0.0, z + 0.30), (slab_w * 0.92, d * 0.90, 0.22), (tilt_x, tilt_y, 0.0))

        # Structural piers around perimeter (skip blown-out corner)
        pier_xs = [-w * 0.46, -w * 0.16, w * 0.16, w * 0.46]
        for px in pier_xs:
            for sy in (-1.0, 1.0):
                if blown_corner and px > 0.0 and sy < 0.0:
                    continue
                if fl >= 6 and px > w * 0.20:
                    continue
                _add_box(bm_conc, (px, sy * d * 0.46, z + fh * 0.5), (1.35, 1.15, fh))
        # Spandrel wall bands under windows
        for sy in (-1.0, 1.0):
            bw = slab_w * 0.94 if sy < 0.0 else w * 0.94
            bx = slab_x if sy < 0.0 else 0.0
            if fl < 6 or sy > 0.0:
                _add_box(bm_conc, (bx, sy * d * 0.46, z + 0.72), (bw, 0.46, 0.96))

        # Sagging concrete balconies with rusted railings along front (-Y) and back (+Y)
        if 1 <= fl <= 5:
            for bx in (-4.4, 0.0, 4.4):
                if blown_corner and bx > 1.0:
                    continue
                sag = rng.uniform(0.06, 0.22)
                bal_y = -d * 0.5 - 0.95
                _add_box(bm_conc, (bx, bal_y, z - sag * 0.5), (3.4, 1.75, 0.26), (sag, rng.uniform(-0.04, 0.04), 0.0))
                _add_box(bm_snow, (bx, bal_y, z + 0.18 - sag * 0.5), (3.1, 1.55, 0.16), (sag, 0.0, 0.0))
                # Balcony front rail & vertical balusters
                _add_beam(bm_steel, Vector((bx - 1.6, bal_y - 0.80, z + 0.95 - sag)), Vector((bx + 1.6, bal_y - 0.80, z + 0.95 - sag)), 0.08)
                for post_x in (-1.55, -0.5, 0.5, 1.55):
                    _add_beam(bm_steel, Vector((bx + post_x, bal_y - 0.80, z - sag * 0.5)), Vector((bx + post_x, bal_y - 0.80, z + 0.95 - sag)), 0.06)
                if rng.random() < 0.75:
                    _add_icicle(bm_ice, bx + rng.uniform(-1.2, 1.2), bal_y - 0.82, z - 0.15 - sag, rng.uniform(1.0, 2.4), rng.uniform(0.14, 0.26))

    # Rooftop elevator penthouse & snapped water tank frame
    roof_z = 1.4 + floors * fh
    _add_box(bm_conc, (-3.6, 1.2, roof_z + 1.4), (4.6, 4.2, 3.2))
    _add_box(bm_snow, (-3.6, 1.2, roof_z + 3.15), (4.5, 4.1, 0.36))
    # Jagged exposed steel rebar jutting out of the blown-out corner & roof edge
    for _ in range(18):
        rx = rng.uniform(0.6, w * 0.46)
        ry = rng.uniform(-d * 0.44, 0.8)
        rz = rng.uniform(14.0, roof_z - 1.0)
        _add_beam(
            bm_steel,
            Vector((rx, ry, rz)),
            Vector((rx + rng.uniform(0.8, 2.8), ry - rng.uniform(0.6, 2.2), rz + rng.uniform(-1.2, 2.6))),
            rng.uniform(0.09, 0.16),
        )
    # Collapsed rubble chunks + base snowdrift
    _add_snow_mound(bm_snow, (5.2, -5.6, 1.4), 7.4, 5.2, 2.9, segments=9, rot_z=0.32)
    _add_snow_mound(bm_snow, (-5.8, 4.8, 1.1), 6.2, 4.6, 2.2, segments=8, rot_z=-0.25)
    for _ in range(7):
        _add_box(
            bm_conc,
            (rng.uniform(1.5, 8.8), rng.uniform(-7.8, -3.5), rng.uniform(0.5, 1.8)),
            (rng.uniform(1.6, 3.2), rng.uniform(1.2, 2.4), rng.uniform(0.7, 1.5)),
            (rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0.0, 3.14)),
        )

    return _finalize_and_export(
        "apoc_ruined_apartment",
        [
            ("apt_concrete", bm_conc, pal["concrete"], False),
            ("apt_dark_void", bm_dark, pal["dark_void"], False),
            ("apt_rebar_steel", bm_steel, pal["steel"], False),
            ("apt_snow", bm_snow, pal["snow"], True),
            ("apt_icicles", bm_ice, pal["ice"], False),
        ],
    )


# ---------------------------------------------------------------------------
# 6. Ruined Sawtooth-Roof Industrial Factory
# ---------------------------------------------------------------------------
def build_ruined_factory() -> int:
    reset_scene()
    pal = make_palette()
    rng = random.Random(601)
    bm_conc, bm_dark, bm_steel, bm_snow, bm_ice = (bmesh.new() for _ in range(5))

    hall_w, hall_d, wall_h = 22.0, 14.0, 7.6
    # Perimeter walls & dark hollow interior
    _add_box(bm_dark, (0.0, 0.0, wall_h * 0.45), (hall_w - 1.2, hall_d - 1.2, wall_h * 0.88))
    _add_box(bm_conc, (0.0, -hall_d * 0.5, wall_h * 0.5), (hall_w, 0.85, wall_h))
    _add_box(bm_conc, (0.0, hall_d * 0.5, wall_h * 0.5), (hall_w, 0.85, wall_h))
    _add_box(bm_conc, (-hall_w * 0.5, 0.0, wall_h * 0.5), (0.85, hall_d, wall_h))
    _add_box(bm_conc, (hall_w * 0.5, 0.0, wall_h * 0.42), (0.85, hall_d, wall_h * 0.84))
    # Exterior vertical pilaster buttresses
    for px in (-10.5, -5.25, 0.0, 5.25, 10.5):
        for sy in (-1.0, 1.0):
            _add_box(bm_conc, (px, sy * (hall_d * 0.5 + 0.35), wall_h * 0.5), (0.95, 0.80, wall_h + 0.3))

    # 4 sawtooth roof bays along X (bay #2 caved-in exposing steel trusses)
    bay_w = hall_w / 4.0
    for bi in range(4):
        bx = -hall_w * 0.5 + (bi + 0.5) * bay_w
        if bi == 2:
            # Caved-in bay: bent steel trusses plunging inward + jagged roof stub
            for ty in (-5.0, -1.6, 1.8, 5.0):
                _add_beam(bm_steel, Vector((bx - bay_w * 0.48, ty, wall_h + 2.4)), Vector((bx + 0.3, ty, wall_h - 1.4)), 0.24)
                _add_beam(bm_steel, Vector((bx + 0.3, ty, wall_h - 1.4)), Vector((bx + bay_w * 0.48, ty, wall_h + 0.2)), 0.22)
            _add_box(bm_conc, (bx - 1.4, 2.4, wall_h + 0.6), (2.4, 5.6, 0.36), (0.18, 0.48, -0.06))
            _add_box(bm_snow, (bx - 1.4, 2.4, wall_h + 0.92), (2.2, 5.2, 0.24), (0.18, 0.48, -0.06))
        else:
            # Classic angled sawtooth slope + dark north-light glazing face
            _add_box(bm_conc, (bx + 0.4, 0.0, wall_h + 1.55), (bay_w * 1.06, hall_d + 0.4, 0.40), (0.0, 0.46, 0.0))
            _add_box(bm_snow, (bx + 0.4, 0.0, wall_h + 1.88), (bay_w * 1.00, hall_d + 0.1, 0.30), (0.0, 0.46, 0.0))
            _add_box(bm_dark, (bx - bay_w * 0.44, 0.0, wall_h + 1.45), (0.36, hall_d - 0.6, 2.75))
            for my in (-4.8, -1.6, 1.6, 4.8):
                _add_box(bm_steel, (bx - bay_w * 0.46, my, wall_h + 1.45), (0.44, 0.24, 2.85))
            _add_icicle(bm_ice, bx + bay_w * 0.42, -hall_d * 0.52, wall_h + 0.2, rng.uniform(1.4, 2.6), 0.20)

    # Loading dock canopy on front wall
    _add_box(bm_steel, (-6.2, -hall_d * 0.5 - 1.6, 4.4), (5.8, 3.0, 0.30), (0.16, 0.0, 0.0))
    _add_box(bm_snow, (-6.2, -hall_d * 0.5 - 1.6, 4.68), (5.5, 2.7, 0.22), (0.16, 0.0, 0.0))

    # Snapped industrial smokestack + fallen top half resting on the snow
    st_x, st_y = 8.4, 8.8
    _add_box(bm_conc, (st_x, st_y, 1.2), (3.8, 3.8, 2.4))
    _add_cyl(bm_conc, (st_x, st_y, 7.6), 1.65, 1.28, 10.8, segments=12)
    _add_cyl(bm_dark, (st_x, st_y, 12.6), 1.02, 1.02, 1.0, segments=10)
    # Jagged top rim & iron ladder/rebar
    for k in range(5):
        a = k * (math.tau / 5.0)
        _add_beam(bm_steel, Vector((st_x + math.cos(a) * 1.15, st_y + math.sin(a) * 1.15, 12.4)), Vector((st_x + math.cos(a) * 1.35, st_y + math.sin(a) * 1.35, 14.0 + (k % 3) * 0.6)), 0.12)
    # Fallen upper smokestack barrel broken off onto ground
    _add_cyl(bm_conc, (14.2, 5.4, 1.45), 1.26, 0.96, 7.6, segments=12, rot=(0.14, 1.46, -0.58))
    _add_snow_mound(bm_snow, (14.0, 5.2, 0.95), 4.6, 2.6, 1.85, segments=9, rot_z=-0.55)
    _add_snow_mound(bm_snow, (-8.5, -8.2, 1.1), 5.8, 3.4, 2.2, segments=9, rot_z=0.18)

    return _finalize_and_export(
        "apoc_ruined_factory",
        [
            ("factory_concrete", bm_conc, pal["brick"], False),
            ("factory_dark_void", bm_dark, pal["dark_void"], False),
            ("factory_steel", bm_steel, pal["steel"], False),
            ("factory_snow", bm_snow, pal["snow"], True),
            ("factory_icicles", bm_ice, pal["ice"], False),
        ],
    )


# ---------------------------------------------------------------------------
# 7. Collapsed Elevated Highway Pileup (with two stranded sedans)
# ---------------------------------------------------------------------------
def build_highway_pileup() -> int:
    reset_scene()
    pal = make_palette()
    rng = random.Random(701)
    bm_conc, bm_asp, bm_steel, bm_snow, bm_ice, bm_paint, bm_dark, bm_rubber = (bmesh.new() for _ in range(8))

    # Concrete hammerhead bridge piers
    for px in (-9.6, 2.6):
        _add_box(bm_conc, (px, 0.0, 1.1), (4.0, 7.2, 2.2))
        _add_box(bm_conc, (px, -2.3, 5.8), (2.0, 1.9, 9.6))
        _add_box(bm_conc, (px, 2.3, 5.8), (2.0, 1.9, 9.6))
        _add_box(bm_conc, (px, 0.0, 10.6), (2.8, 10.8, 1.6))

    # Elevated intact-ish deck span (tilted slightly)
    deck1_xf = Matrix.Translation(Vector((-6.4, 0.0, 11.9))) @ Euler((0.04, 0.07, 0.0), "XYZ").to_matrix().to_4x4()
    _add_box(bm_conc, (0.0, 0.0, 0.0), (19.6, 10.6, 1.15), xf_parent=deck1_xf)
    _add_box(bm_asp, (0.0, 0.0, 0.64), (19.2, 9.2, 0.20), xf_parent=deck1_xf)
    _add_box(bm_snow, (-0.4, -0.4, 0.84), (18.4, 8.6, 0.24), xf_parent=deck1_xf)
    for sy in (-4.9, 4.9):
        _add_box(bm_conc, (0.0, sy, 1.02), (19.2, 0.56, 1.02), xf_parent=deck1_xf)
        _add_beam(bm_steel, Vector((-9.4, sy * 0.94, 1.62)), Vector((9.4, sy * 0.94, 1.62)), 0.14, xf_parent=deck1_xf)
        for ix in (-8.2, -4.4, -0.6, 3.2, 7.0):
            _add_icicle(bm_ice, ix, sy * 1.04, -0.58, rng.uniform(1.3, 3.0), rng.uniform(0.18, 0.30), xf_parent=deck1_xf)

    # Collapsed ramp deck plunging down into snowbank
    deck2_xf = Matrix.Translation(Vector((11.2, 0.35, 6.2))) @ Euler((0.08, 0.58, -0.05), "XYZ").to_matrix().to_4x4()
    _add_box(bm_conc, (0.0, 0.0, 0.0), (17.8, 10.4, 1.12), xf_parent=deck2_xf)
    _add_box(bm_asp, (0.0, 0.0, 0.62), (17.2, 9.0, 0.20), xf_parent=deck2_xf)
    _add_box(bm_snow, (0.0, 0.0, 0.82), (16.4, 8.4, 0.24), xf_parent=deck2_xf)
    for sy in (-4.8, 4.8):
        _add_box(bm_conc, (-1.0, sy, 1.00), (14.4, 0.54, 0.96), xf_parent=deck2_xf)
        _add_beam(bm_steel, Vector((-8.2, sy * 0.94, 1.56)), Vector((6.2, sy * 0.94, 1.56)), 0.14, xf_parent=deck2_xf)

    # Exposed jagged steel rebar bridging the fractured deck seam
    for _ in range(16):
        ry = rng.uniform(-4.2, 4.2)
        _add_beam(bm_steel, Vector((3.0, ry, 11.1)), Vector((rng.uniform(4.4, 6.6), ry + rng.uniform(-0.5, 0.5), rng.uniform(8.2, 11.5))), rng.uniform(0.08, 0.15))

    # Two stranded sedans perched on the overpass decks
    car1_xf = deck1_xf @ Matrix.Translation(Vector((-3.4, 1.55, 0.78))) @ Euler((0.0, 0.0, 0.24), "XYZ").to_matrix().to_4x4()
    _stamp_sedan(bm_paint, bm_dark, bm_steel, bm_rubber, bm_snow, xf=car1_xf, pop_hood=True, cant_wheel=False, add_drift=False)
    car2_xf = deck2_xf @ Matrix.Translation(Vector((-1.2, -1.65, 0.76))) @ Euler((0.0, 0.0, -0.32), "XYZ").to_matrix().to_4x4()
    _stamp_sedan(bm_paint, bm_dark, bm_steel, bm_rubber, bm_snow, xf=car2_xf, pop_hood=False, cant_wheel=True, add_drift=False)

    # Impact snowdrift collar & sheared concrete chunks
    _add_snow_mound(bm_snow, (17.2, 0.2, 1.4), 7.6, 5.8, 3.0, segments=10, rot_z=0.12)
    for _ in range(6):
        _add_box(
            bm_conc,
            (rng.uniform(12.5, 20.0), rng.uniform(-5.5, 5.5), rng.uniform(0.5, 1.6)),
            (rng.uniform(1.8, 3.4), rng.uniform(1.4, 2.5), rng.uniform(0.6, 1.3)),
            (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0.0, 3.14)),
        )

    return _finalize_and_export(
        "apoc_highway_pileup",
        [
            ("pileup_concrete", bm_conc, pal["concrete"], False),
            ("pileup_asphalt", bm_asp, pal["asphalt"], False),
            ("pileup_steel", bm_steel, pal["steel"], False),
            ("pileup_snow", bm_snow, pal["snow"], True),
            ("pileup_icicles", bm_ice, pal["ice"], False),
            ("pileup_vehicle_paint", bm_paint, pal["paint"], False),
            ("pileup_dark_void", bm_dark, pal["dark_void"], False),
            ("pileup_rubber", bm_rubber, pal["rubber"], False),
        ],
    )


# ---------------------------------------------------------------------------
# 8. [Bonus Bundle] Derailed Frozen Freight Tanker Car
# ---------------------------------------------------------------------------
def build_derailed_tanker() -> int:
    reset_scene()
    pal = make_palette()
    bm_steel, bm_paint, bm_dark, bm_snow, bm_ice = (bmesh.new() for _ in range(5))

    xf = Euler((0.36, -0.06, 0.0), "XYZ").to_matrix().to_4x4()
    # Heavy underframe sill + end platforms
    _add_box(bm_steel, (0.0, 0.0, 0.96), (12.6, 2.15, 0.34), xf_parent=xf)
    for sx in (-6.2, 6.2):
        _add_box(bm_steel, (sx, 0.0, 1.15), (0.65, 2.45, 0.16), xf_parent=xf)
        _add_beam(bm_steel, Vector((sx, -1.15, 1.15)), Vector((sx, -1.15, 2.15)), 0.07, xf_parent=xf)
        _add_beam(bm_steel, Vector((sx, 1.15, 1.15)), Vector((sx, 1.15, 2.15)), 0.07, xf_parent=xf)
        _add_beam(bm_steel, Vector((sx, -1.15, 2.15)), Vector((sx, 1.15, 2.15)), 0.07, xf_parent=xf)

    # Main cylindrical pressure tank + domed ends + stiffening bands
    _add_cyl(bm_paint, (0.0, 0.0, 2.38), 1.38, 1.38, 10.4, segments=14, rot=(0.0, math.pi * 0.5, 0.0), xf_parent=xf)
    for sx in (-5.35, 5.35):
        _add_cyl(bm_paint, (sx, 0.0, 2.38), 1.38 if sx < 0 else 0.92, 0.92 if sx < 0 else 1.38, 0.72, segments=14, rot=(0.0, math.pi * 0.5, 0.0), xf_parent=xf)
    for rx in (-3.6, -1.2, 1.2, 3.6):
        _add_cyl(bm_steel, (rx, 0.0, 2.38), 1.44, 1.44, 0.18, segments=14, rot=(0.0, math.pi * 0.5, 0.0), xf_parent=xf)

    # Top manway dome, valve cage & catwalk grating
    _add_cyl(bm_steel, (0.0, 0.0, 3.84), 0.58, 0.54, 0.52, segments=10, xf_parent=xf)
    _add_box(bm_steel, (0.0, 0.0, 3.82), (8.8, 0.72, 0.10), xf_parent=xf)
    # Two rail bogies (front bogie detached/twisted beneath)
    for bx, brot in ((-4.2, 0.0), (4.4, 0.42)):
        bxf = xf @ Matrix.Translation(Vector((bx, 0.0, 0.48))) @ Euler((0.0, 0.0, brot), "XYZ").to_matrix().to_4x4()
        _add_box(bm_steel, (0.0, 0.0, 0.12), (2.2, 1.92, 0.28), xf_parent=bxf)
        for ax in (-0.75, 0.75):
            for sy in (-0.86, 0.86):
                _add_cyl(bm_steel, (ax, sy, -0.05), 0.44, 0.44, 0.16, segments=10, rot=(math.pi * 0.5, 0.0, 0.0), xf_parent=bxf)

    # Ruptured frozen spill icicles & banked snowdrift
    for ix in (-3.2, -1.8, -0.4, 1.0, 2.6):
        _add_icicle(bm_ice, ix, -1.28, 2.15, 0.95 + (abs(ix) % 0.6), 0.13, xf_parent=xf)
    _add_box(bm_snow, (0.0, 0.25, 3.74), (9.6, 1.55, 0.28), (0.14, 0.0, 0.0), xf_parent=xf)
    _add_snow_mound(bm_snow, (0.0, -1.65, 0.85), 6.2, 2.15, 1.75, segments=10, rot_z=0.05)

    return _finalize_and_export(
        "apoc_derailed_tanker",
        [
            ("tanker_paint", bm_paint, pal["paint"], True),
            ("tanker_steel", bm_steel, pal["steel"], False),
            ("tanker_dark", bm_dark, pal["dark_void"], False),
            ("tanker_snow", bm_snow, pal["snow"], True),
            ("tanker_ice", bm_ice, pal["ice"], False),
        ],
    )


# ---------------------------------------------------------------------------
# 9. [Bonus Bundle] Abandoned Evacuation Checkpoint & Roadblock
# ---------------------------------------------------------------------------
def build_evac_checkpoint() -> int:
    reset_scene()
    pal = make_palette()
    bm_conc, bm_steel, bm_dark, bm_snow, bm_ice = (bmesh.new() for _ in range(5))

    # Chicane of frosted concrete Jersey barriers
    barriers = [
        (-4.2, -1.2, 0.22),
        (-1.4, -0.8, 0.10),
        (2.8, 1.2, -0.28),
        (5.4, 0.6, -0.15),
    ]
    for bx, by, bzrot in barriers:
        bxf = Matrix.Translation(Vector((bx, by, 0.0))) @ Euler((0.0, 0.0, bzrot), "XYZ").to_matrix().to_4x4()
        _add_box(bm_conc, (0.0, 0.0, 0.34), (2.6, 0.72, 0.68), xf_parent=bxf)
        _add_box(bm_conc, (0.0, 0.0, 0.86), (2.55, 0.34, 0.48), xf_parent=bxf)
        _add_box(bm_snow, (0.0, 0.0, 1.15), (2.4, 0.40, 0.16), xf_parent=bxf)

    # Guard booth tilted slightly with broken dark window & snow-laden overhang roof
    gb_xf = Matrix.Translation(Vector((-3.8, 2.6, 0.0))) @ Euler((0.06, -0.05, 0.16), "XYZ").to_matrix().to_4x4()
    _add_box(bm_conc, (0.0, 0.0, 1.25), (2.45, 2.25, 2.50), xf_parent=gb_xf)
    _add_box(bm_dark, (0.0, -1.10, 1.62), (1.85, 0.14, 0.92), xf_parent=gb_xf)
    _add_box(bm_dark, (1.20, 0.0, 1.62), (0.14, 1.55, 0.92), xf_parent=gb_xf)
    _add_box(bm_steel, (0.0, 0.0, 2.68), (3.15, 2.95, 0.22), (0.08, 0.0, 0.0), xf_parent=gb_xf)
    _add_box(bm_snow, (0.0, 0.0, 2.90), (3.05, 2.85, 0.24), (0.08, 0.0, 0.0), xf_parent=gb_xf)
    for ix in (-1.1, 0.0, 1.1):
        _add_icicle(bm_ice, ix, -1.42, 2.52, 0.62, 0.08, xf_parent=gb_xf)

    # Snapped checkpoint boom gate & leaning floodlight pole
    _add_box(bm_steel, (-1.6, 2.1, 0.65), (0.58, 0.58, 1.30))
    _add_beam(bm_steel, Vector((-1.4, 2.1, 1.12)), Vector((1.6, 1.4, 2.45)), 0.12)
    _add_beam(bm_steel, Vector((1.6, 1.4, 2.45)), Vector((3.6, 0.9, 1.35)), 0.11)
    _add_beam(bm_steel, Vector((4.8, 2.8, 0.0)), Vector((5.3, 2.4, 5.2)), 0.18)
    _add_box(bm_steel, (5.2, 2.35, 5.15), (1.15, 0.36, 0.32), (0.28, 0.0, -0.35))

    _add_snow_mound(bm_snow, (-2.6, 2.0, 0.42), 3.4, 2.4, 0.85, segments=9, rot_z=0.20)
    _add_snow_mound(bm_snow, (4.2, 1.2, 0.35), 2.8, 1.8, 0.70, segments=8, rot_z=-0.25)

    return _finalize_and_export(
        "apoc_evac_checkpoint",
        [
            ("chk_concrete", bm_conc, pal["concrete"], False),
            ("chk_steel", bm_steel, pal["steel"], False),
            ("chk_dark_void", bm_dark, pal["dark_void"], False),
            ("chk_snow", bm_snow, pal["snow"], True),
            ("chk_icicles", bm_ice, pal["ice"], False),
        ],
    )


# ---------------------------------------------------------------------------
# 10. [Bonus Bundle] Tilted Wind-Shredded Frozen Billboard Gantry
# ---------------------------------------------------------------------------
def build_frozen_billboard() -> int:
    reset_scene()
    pal = make_palette()
    bm_conc, bm_steel, bm_paint, bm_snow, bm_ice = (bmesh.new() for _ in range(5))

    xf = Euler((0.12, 0.08, 0.0), "XYZ").to_matrix().to_4x4()
    # Concrete footings
    for sx in (-3.2, 3.2):
        _add_box(bm_conc, (sx, 0.0, 0.55), (1.65, 1.65, 1.10))
    # Twin vertical steel I-beam support legs + X-bracing
    for sx in (-3.2, 3.2):
        _add_beam(bm_steel, Vector((sx, 0.0, 0.6)), Vector((sx, 0.0, 10.6)), 0.42, xf_parent=xf)
    _add_beam(bm_steel, Vector((-3.2, 0.0, 2.2)), Vector((3.2, 0.0, 5.6)), 0.16, xf_parent=xf)
    _add_beam(bm_steel, Vector((3.2, 0.0, 2.2)), Vector((-3.2, 0.0, 5.6)), 0.16, xf_parent=xf)
    # Maintenance catwalk & upper truss frame
    _add_box(bm_steel, (0.0, -0.78, 6.2), (10.4, 0.92, 0.16), xf_parent=xf)
    for hz in (6.6, 8.6, 10.6):
        _add_beam(bm_steel, Vector((-5.2, 0.25, hz)), Vector((5.2, 0.25, hz)), 0.18, xf_parent=xf)
    for vx in (-5.0, -2.5, 0.0, 2.5, 5.0):
        _add_beam(bm_steel, Vector((vx, 0.25, 6.4)), Vector((vx, 0.25, 10.8)), 0.16, xf_parent=xf)

    # Partially torn / hanging billboard sign panels (center-right panel missing!)
    _add_box(bm_paint, (-3.4, -0.08, 8.6), (3.4, 0.16, 4.1), xf_parent=xf)
    _add_box(bm_paint, (0.1, -0.08, 9.1), (3.1, 0.16, 2.9), (0.05, 0.0, 0.0), xf_parent=xf)
    _add_box(bm_paint, (3.6, -0.25, 7.6), (2.9, 0.16, 3.4), (0.26, -0.18, 0.14), xf_parent=xf)

    # Dangling floodlight arms, snow cap & icicles
    for lx in (-3.6, 0.0, 3.6):
        _add_beam(bm_steel, Vector((lx, -0.2, 6.25)), Vector((lx, -1.45, 6.15)), 0.10, xf_parent=xf)
        _add_box(bm_steel, (lx, -1.52, 6.22), (0.55, 0.34, 0.24), (0.35, 0.0, 0.0), xf_parent=xf)
    _add_box(bm_snow, (-1.4, 0.0, 10.78), (7.4, 0.56, 0.28), xf_parent=xf)
    for ix in (-4.4, -2.2, -0.2, 2.6, 4.2):
        _add_icicle(bm_ice, ix, -0.18, 6.15, 0.85 + (abs(ix) % 0.55), 0.10, xf_parent=xf)
    _add_snow_mound(bm_snow, (0.0, 0.35, 0.48), 4.6, 2.2, 0.96, segments=9, rot_z=0.08)

    return _finalize_and_export(
        "apoc_frozen_billboard",
        [
            ("bill_concrete", bm_conc, pal["concrete"], False),
            ("bill_steel", bm_steel, pal["steel"], False),
            ("bill_paint", bm_paint, pal["paint"], False),
            ("bill_snow", bm_snow, pal["snow"], True),
            ("bill_icicles", bm_ice, pal["ice"], False),
        ],
    )


def main() -> None:
    builders = [
        ("apoc_abandoned_car", build_abandoned_car),
        ("apoc_abandoned_suv", build_abandoned_suv),
        ("apoc_abandoned_truck", build_abandoned_truck),
        ("apoc_abandoned_bus", build_abandoned_bus),
        ("apoc_ruined_apartment", build_ruined_apartment),
        ("apoc_ruined_factory", build_ruined_factory),
        ("apoc_highway_pileup", build_highway_pileup),
        ("apoc_derailed_tanker", build_derailed_tanker),
        ("apoc_evac_checkpoint", build_evac_checkpoint),
        ("apoc_frozen_billboard", build_frozen_billboard),
    ]
    total_bytes = 0
    for name, fn in builders:
        sz = fn()
        total_bytes += sz
        print(f"[OK] {name}.glb -> {sz / 1024.0:.1f} KB", flush=True)
    print(f"[DONE] Built {len(builders)} GLBs ({total_bytes / 1024.0:.1f} KB total)", flush=True)


if __name__ == "__main__":
    main()
