"""Headless Blender 4.3 Cycles GPU builder for the Europe landmark (Eiffel Tower).

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/continents/europe_landmark.py -- --samples 64 --bake-res 512
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Optional, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parents[1]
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
    render_continent_panorama_gpu,
    reset_scene,
    update_manifest,
)

# Real Eiffel Tower proportions scaled to ~56.0 m in Blender Z-up
TOWER_HEIGHT = 56.0
DECK1_Z = 0.175 * TOWER_HEIGHT   # ~9.80 m (real 57m / 330m)
DECK2_Z = 0.350 * TOWER_HEIGHT   # ~19.60 m (real 115m / 330m)
DECK3_Z = 0.836 * TOWER_HEIGHT   # ~46.82 m (real 276m / 330m)
CUPOLA_TOP_Z = 0.906 * TOWER_HEIGHT
SPIRE_TOP_Z = 0.990 * TOWER_HEIGHT


def outer_half_at(t: float) -> float:
    """Normalized half-width along Eiffel Tower hyperbolic profile (t in 0..1)."""
    u = max(0.0, 1.0 - t / 0.92)
    return (0.0185 + 0.1715 * (u ** 2.85)) * TOWER_HEIGHT


def leg_width_at(t: float) -> float:
    """Radial corner pillar thickness below Deck 2 (t in 0..0.35)."""
    u = max(0.0, 1.0 - t / 0.72)
    return max(0.022, 0.074 * (u ** 1.4)) * TOWER_HEIGHT


def leg_corners(sx: int, sy: int, t: float) -> List[Vector]:
    out_r = outer_half_at(t)
    w = leg_width_at(t)
    in_r = out_r - w
    z = t * TOWER_HEIGHT
    return [
        Vector((sx * out_r, sy * out_r, z)),
        Vector((sx * out_r, sy * in_r, z)),
        Vector((sx * in_r, sy * in_r, z)),
        Vector((sx * in_r, sy * out_r, z)),
    ]


def shaft_corners(t: float) -> List[Vector]:
    h = outer_half_at(t)
    z = t * TOWER_HEIGHT
    return [
        Vector((h, h, z)),
        Vector((h, -h, z)),
        Vector((-h, -h, z)),
        Vector((-h, h, z)),
    ]


def _add_beam(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    thickness: float,
    depth: Optional[float] = None,
) -> None:
    vec = p1 - p0
    length = vec.length
    if length < 1e-5:
        return
    z_axis = vec.normalized()
    ref = Vector((0.0, 0.0, 1.0))
    if abs(z_axis.dot(ref)) > 0.98:
        ref = Vector((1.0, 0.0, 0.0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    scl = Matrix.Diagonal((thickness, depth if depth is not None else thickness, length, 1.0))
    mid = (p0 + p1) * 0.5
    xf = Matrix.Translation(mid) @ rot @ scl
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _add_box(bm: bmesh.types.BMesh, center: Vector, size: Tuple[float, float, float]) -> None:
    scl = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    xf = Matrix.Translation(center) @ scl
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _finalize_bm(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def _add_observation_deck(
    bm_iron: bmesh.types.BMesh,
    bm_dark: bmesh.types.BMesh,
    bm_trim: bmesh.types.BMesh,
    bm_snow: bmesh.types.BMesh,
    bm_amber: bmesh.types.BMesh,
    z_base: float,
    half_w: float,
    height: float,
    with_gallery: bool,
    panels_per_side: int,
) -> None:
    w = half_w * 2.0
    _add_box(bm_dark, Vector((0.0, 0.0, z_base - height * 0.16)), (w * 0.94, w * 0.94, height * 0.32))
    _add_box(bm_iron, Vector((0.0, 0.0, z_base + height * 0.19)), (w, w, height * 0.38))
    _add_box(bm_trim, Vector((0.0, 0.0, z_base + height * 0.50)), (w * 1.07, w * 1.07, height * 0.24))
    _add_box(bm_snow, Vector((0.0, 0.0, z_base + height * 0.63)), (w * 1.09, w * 1.09, 0.21))

    if with_gallery:
        pav_w = w * 0.84
        pav_h = height * 0.92
        _add_box(bm_dark, Vector((0.0, 0.0, z_base + height * 0.96)), (pav_w, pav_w, pav_h))
        _add_box(bm_trim, Vector((0.0, 0.0, z_base + height * 1.46)), (pav_w * 1.06, pav_w * 1.06, height * 0.18))
        _add_box(bm_snow, Vector((0.0, 0.0, z_base + height * 1.56)), (pav_w * 1.07, pav_w * 1.07, 0.18))

        win_h = pav_h * 0.54
        win_w = (pav_w * 0.82) / panels_per_side
        win_z = z_base + height * 0.98
        for side in range(4):
            ang = side * (math.pi * 0.5)
            ca, sa = math.cos(ang), math.sin(ang)
            for k in range(panels_per_side):
                offset = (k - (panels_per_side - 1) * 0.5) * (pav_w * 0.90 / panels_per_side)
                local = Vector((offset, pav_w * 0.5 + 0.03, win_z))
                pos = Vector((local.x * ca - local.y * sa, local.x * sa + local.y * ca, local.z))
                if side % 2 == 0:
                    _add_box(bm_amber, pos, (win_w * 0.72, 0.14, win_h))
                else:
                    _add_box(bm_amber, pos, (0.14, win_w * 0.72, win_h))

    # Perimeter balustrade railings and posts
    rail_h = height * 0.42
    rail_r = half_w * 1.03
    rail_z = z_base + height * 0.63 + rail_h
    post_count = max(4, int(round(half_w * 1.7)))
    for side in range(4):
        ang = side * (math.pi * 0.5)
        rot = Matrix.Rotation(ang, 4, "Z")
        a = rot @ Vector((-rail_r, rail_r, rail_z))
        b = rot @ Vector((rail_r, rail_r, rail_z))
        _add_beam(bm_trim, a, b, 0.12)
        for p in range(post_count + 1):
            u = p / post_count
            px = -rail_r + (2.0 * rail_r) * u
            pb = rot @ Vector((px, rail_r, z_base + height * 0.62))
            pt = rot @ Vector((px, rail_r, rail_z))
            _add_beam(bm_trim, pb, pt, 0.10)

    # Under-deck amber gallery uplight strips
    for side in range(4):
        ang = side * (math.pi * 0.5)
        rot = Matrix.Rotation(ang, 4, "Z")
        pos = rot @ Vector((0.0, half_w * 0.99, z_base + height * 0.16))
        if side % 2 == 0:
            _add_box(bm_amber, pos, (w * 0.76, 0.16, height * 0.14))
        else:
            _add_box(bm_amber, pos, (0.16, w * 0.76, height * 0.14))


def build_landmark(
    samples: int = 64,
    bake_res: int = 512,
    render_panorama: bool = True,
) -> None:
    reset_scene()
    gpu = configure_cycles_gpu(samples=samples)

    # PBR materials matching Three.js Europe Eiffel Tower palette
    iron_main = make_pbr_mat("eiffel_iron_main", (0.188, 0.208, 0.231), metallic=0.68, roughness=0.48)
    iron_dark = make_pbr_mat("eiffel_iron_dark", (0.133, 0.149, 0.169), metallic=0.62, roughness=0.56)
    iron_trim = make_pbr_mat("eiffel_iron_trim", (0.239, 0.263, 0.290), metallic=0.72, roughness=0.42)
    plinth_stone = make_pbr_mat("eiffel_plinth_granite", (0.294, 0.318, 0.349), metallic=0.06, roughness=0.88)
    snow_mat = make_pbr_mat("eiffel_snow_frost", (0.863, 0.902, 0.933), metallic=0.02, roughness=0.90)
    amber_mat = make_pbr_mat(
        "eiffel_amber_lights",
        (1.0, 0.78, 0.42),
        metallic=0.0,
        roughness=0.25,
        emit=(1.0, 0.65, 0.20),
        emit_strength=4.5,
    )
    beacon_mat = make_pbr_mat(
        "eiffel_beacon",
        (1.0, 0.84, 0.48),
        metallic=0.0,
        roughness=0.15,
        emit=(1.0, 0.72, 0.26),
        emit_strength=9.0,
    )

    bm_iron = bmesh.new()
    bm_dark = bmesh.new()
    bm_trim = bmesh.new()
    bm_plinth = bmesh.new()
    bm_snow = bmesh.new()
    bm_amber = bmesh.new()

    # 1. Four stepped masonry plinth pedestals resting cleanly on Z = 0.0
    plinth_h = 0.032 * TOWER_HEIGHT
    base_outer = outer_half_at(0.0)
    base_leg_w = leg_width_at(0.0)
    plinth_center = base_outer - base_leg_w * 0.5
    plinth_foot = base_leg_w * 1.18

    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * plinth_center, sy * plinth_center
            _add_box(bm_plinth, Vector((px, py, plinth_h * 0.25)), (plinth_foot, plinth_foot, plinth_h * 0.5))
            _add_box(
                bm_plinth,
                Vector((px, py, plinth_h * 0.75)),
                (plinth_foot * 0.88, plinth_foot * 0.88, plinth_h * 0.5),
            )
            _add_box(bm_snow, Vector((px, py, plinth_h * 0.54)), (plinth_foot * 1.01, plinth_foot * 1.01, 0.20))
            _add_box(bm_snow, Vector((px, py, plinth_h + 0.06)), (plinth_foot * 0.90, plinth_foot * 0.90, 0.22))

    # 2. Four hyperbolic box-truss corner legs with diagonal X-lattice bracing
    lower_levels = [0.024, 0.056, 0.088, 0.120, 0.150, 0.175]
    mid_levels = [0.193, 0.228, 0.268, 0.308, 0.350]

    def add_leg_bays(levels: List[float], chord_w: float, brace_w: float) -> None:
        for sx in (-1, 1):
            for sy in (-1, 1):
                for i in range(len(levels) - 1):
                    t0, t1 = levels[i], levels[i + 1]
                    c0 = leg_corners(sx, sy, t0)
                    c1 = leg_corners(sx, sy, t1)
                    for f in range(4):
                        nf = (f + 1) % 4
                        _add_beam(bm_iron, c0[f], c1[f], chord_w * (1.0 - t0 * 0.55))
                        _add_beam(bm_trim, c1[f], c1[nf], brace_w * 1.15)
                        _add_beam(bm_dark, c0[f], c1[nf], brace_w)
                        _add_beam(bm_dark, c0[nf], c1[f], brace_w)
                    if t1 <= 0.177:
                        for f in range(4):
                            nf = (f + 1) % 4
                            m0 = (c0[f] + c1[f]) * 0.5
                            m1 = (c0[nf] + c1[nf]) * 0.5
                            _add_beam(bm_dark, m0, m1, brace_w * 0.72)

    add_leg_bays(lower_levels, 0.52, 0.19)
    add_leg_bays(mid_levels, 0.38, 0.15)

    # Inclined elevator guide rails within the four lower legs
    for sx in (-1, 1):
        for sy in (-1, 1):
            p_bot = Vector((
                sx * (outer_half_at(0.03) - leg_width_at(0.03) * 0.5),
                sy * (outer_half_at(0.03) - leg_width_at(0.03) * 0.5),
                0.03 * TOWER_HEIGHT,
            ))
            p_top = Vector((
                sx * (outer_half_at(0.35) - leg_width_at(0.35) * 0.5),
                sy * (outer_half_at(0.35) - leg_width_at(0.35) * 0.5),
                DECK2_Z,
            ))
            _add_beam(bm_dark, p_bot, p_top, 0.22)

    # 3. Four iconic semicircular decorative base arches
    arch_segs = 18
    arch_base_z = plinth_h + 0.34
    arch_span_half = outer_half_at(arch_base_z / TOWER_HEIGHT) - leg_width_at(arch_base_z / TOWER_HEIGHT) * 0.88
    arch_crown_z = 0.146 * TOWER_HEIGHT
    y_pos = outer_half_at(0.085) - 0.68
    rz_outer = arch_crown_z - arch_base_z
    rz_inner = rz_outer - 0.78
    rx_outer = arch_span_half
    rx_inner = arch_span_half - 0.72

    for side in range(4):
        rot = Matrix.Rotation(side * (math.pi * 0.5), 4, "Z")
        outer_pts = []
        inner_pts = []
        for s in range(arch_segs + 1):
            th = (s / arch_segs) * math.pi
            outer_pts.append(rot @ Vector((math.cos(th) * rx_outer, y_pos, arch_base_z + math.sin(th) * rz_outer)))
            inner_pts.append(rot @ Vector((math.cos(th) * rx_inner, y_pos, arch_base_z + math.sin(th) * rz_inner)))
        for s in range(arch_segs):
            _add_beam(bm_iron, outer_pts[s], outer_pts[s + 1], 0.30, 0.42)
            _add_beam(bm_iron, inner_pts[s], inner_pts[s + 1], 0.25, 0.38)
            _add_beam(bm_dark, inner_pts[s], outer_pts[s], 0.14)
            _add_beam(bm_dark, inner_pts[s], outer_pts[s + 1], 0.12)
            if 4 <= s < arch_segs - 4:
                _add_beam(
                    bm_snow,
                    outer_pts[s] + Vector((0.0, 0.0, 0.22)),
                    outer_pts[s + 1] + Vector((0.0, 0.0, 0.22)),
                    0.44,
                    0.16,
                )
        for s in range(3, arch_segs - 2, 3):
            p_top = outer_pts[s]
            deck_bot = Vector((p_top.x, p_top.y, DECK1_Z - 0.45))
            _add_beam(bm_dark, p_top, deck_bot, 0.13)

    # 4. Observation Decks 1 & 2
    _add_observation_deck(bm_iron, bm_dark, bm_trim, bm_snow, bm_amber, DECK1_Z, 0.118 * TOWER_HEIGHT, 1.12, True, 7)
    _add_observation_deck(bm_iron, bm_dark, bm_trim, bm_snow, bm_amber, DECK2_Z, 0.068 * TOWER_HEIGHT, 0.90, True, 5)

    # 5. Upper unified tapering lattice shaft (Deck 2 -> Deck 3)
    upper_levels = [0.374, 0.435, 0.500, 0.562, 0.622, 0.678, 0.732, 0.785, 0.836]
    for i in range(len(upper_levels) - 1):
        t0, t1 = upper_levels[i], upper_levels[i + 1]
        c0 = shaft_corners(t0)
        c1 = shaft_corners(t1)
        u = i / max(1, len(upper_levels) - 2)
        chord_w = 0.40 + (0.20 - 0.40) * u
        brace_w = 0.16 + (0.10 - 0.16) * u
        for f in range(4):
            nf = (f + 1) % 4
            _add_beam(bm_iron, c0[f], c1[f], chord_w)
            _add_beam(bm_trim, c1[f], c1[nf], brace_w * 1.15)
            _add_beam(bm_dark, c0[f], c1[nf], brace_w)
            _add_beam(bm_dark, c0[nf], c1[f], brace_w)

    # Central elevator core & maintenance frost rings
    core_h = DECK3_Z - DECK2_Z
    _add_box(bm_dark, Vector((0.0, 0.0, DECK2_Z + core_h * 0.5)), (0.90, 0.90, core_h))
    for ring_t in (0.500, 0.678):
        rw = outer_half_at(ring_t) * 2.08
        rz = ring_t * TOWER_HEIGHT
        _add_box(bm_trim, Vector((0.0, 0.0, rz)), (rw, rw, 0.25))
        _add_box(bm_snow, Vector((0.0, 0.0, rz + 0.18)), (rw * 1.03, rw * 1.03, 0.13))

    # 6. Deck 3 flare, platform, summit lantern room & cupola
    _add_observation_deck(bm_iron, bm_dark, bm_trim, bm_snow, bm_amber, DECK3_Z + 0.56, 0.029 * TOWER_HEIGHT, 0.62, False, 4)

    objs: List[bpy.types.Object] = []
    objs.append(_finalize_bm("eiffel_main_chords", bm_iron, iron_main))
    objs.append(_finalize_bm("eiffel_lattice_bracing", bm_dark, iron_dark))
    objs.append(_finalize_bm("eiffel_horizontal_rings", bm_trim, iron_trim))
    objs.append(_finalize_bm("eiffel_plinths", bm_plinth, plinth_stone))
    objs.append(_finalize_bm("eiffel_snow_caps", bm_snow, snow_mat))
    objs.append(_finalize_bm("eiffel_amber_galleries", bm_amber, amber_mat))

    # Cantilever flare beneath Deck 3
    bpy.ops.mesh.primitive_cone_add(
        vertices=4,
        radius1=1.55,
        radius2=2.50,
        depth=0.90,
        location=(0.0, 0.0, DECK3_Z + 0.22),
        rotation=(0.0, 0.0, math.pi * 0.25),
    )
    flare = bpy.context.active_object
    flare.name = "eiffel_summit_flare"
    flare.data.materials.append(iron_dark)
    objs.append(flare)

    # Lantern room body + warm emissive band (seated flush onto Deck 3)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=1.32, depth=1.50, location=(0.0, 0.0, DECK3_Z + 1.65))
    lantern = bpy.context.active_object
    lantern.name = "eiffel_lantern_room"
    lantern.data.materials.append(iron_main)
    objs.append(lantern)

    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=1.36, depth=0.62, location=(0.0, 0.0, DECK3_Z + 1.72))
    lantern_glow = bpy.context.active_object
    lantern_glow.name = "eiffel_lantern_glow"
    lantern_glow.data.materials.append(amber_mat)
    objs.append(lantern_glow)

    # Observation cupola dome + snow crown
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1.26, location=(0.0, 0.0, DECK3_Z + 2.38))
    cupola = bpy.context.active_object
    cupola.name = "eiffel_cupola"
    cupola.scale = (1.0, 1.0, 0.85)
    bpy.ops.object.transform_apply(scale=True)
    cupola.data.materials.append(iron_trim)
    objs.append(cupola)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=1.29, location=(0.0, 0.0, DECK3_Z + 2.62))
    cup_snow = bpy.context.active_object
    cup_snow.name = "eiffel_cupola_snow"
    cup_snow.scale = (0.94, 0.94, 0.56)
    bpy.ops.object.transform_apply(scale=True)
    cup_snow.data.materials.append(snow_mat)
    objs.append(cup_snow)

    # 7. Antenna mast / spire + collars
    spire_base_z = CUPOLA_TOP_Z - 0.56
    spire_h = SPIRE_TOP_Z - spire_base_z
    bpy.ops.mesh.primitive_cone_add(
        vertices=10,
        radius1=0.54,
        radius2=0.26,
        depth=spire_h * 0.50,
        location=(0.0, 0.0, spire_base_z + spire_h * 0.25),
    )
    mast_lo = bpy.context.active_object
    mast_lo.name = "eiffel_spire_lower"
    mast_lo.data.materials.append(iron_main)
    objs.append(mast_lo)

    bpy.ops.mesh.primitive_cone_add(
        vertices=8,
        radius1=0.25,
        radius2=0.08,
        depth=spire_h * 0.52,
        location=(0.0, 0.0, spire_base_z + spire_h * 0.74),
    )
    mast_hi = bpy.context.active_object
    mast_hi.name = "eiffel_spire_upper"
    mast_hi.data.materials.append(iron_trim)
    objs.append(mast_hi)

    for frac in (0.22, 0.44, 0.66, 0.82):
        cz = spire_base_z + spire_h * frac
        rad = 0.68 + (0.25 - 0.68) * frac
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=rad, depth=0.18, location=(0.0, 0.0, cz))
        collar = bpy.context.active_object
        collar.name = f"eiffel_collar_{int(frac * 100)}"
        collar.data.materials.append(iron_dark)
        objs.append(collar)

    # 8. Glowing amber aviation beacon sphere at summit (~55.9 m)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=10, radius=0.52, location=(0.0, 0.0, SPIRE_TOP_Z + 0.32))
    beacon = bpy.context.active_object
    beacon.name = "eiffel_aviation_beacon"
    beacon.data.materials.append(beacon_mat)
    objs.append(beacon)

    if bake_res > 0:
        ao_targets = [o for o in objs if o.name not in ("eiffel_amber_galleries", "eiffel_lantern_glow", "eiffel_aviation_beacon")]
        bake_ao_lightmap_gpu(ao_targets, "landmark_europe_ao", res=bake_res, samples=max(24, samples // 2))

    out_glb = MODELS_3D_DIR / "biomes" / "landmark_europe.glb"
    export_glb(out_glb, export_animations=False)
    update_manifest(
        "biomes",
        "landmark_europe",
        generated_by=f"colab-cycles-{str(gpu['device_type']).lower()}",
        schema_version=2,
    )

    if render_panorama:
        render_continent_panorama_gpu(
            out_paths=[
                REPO_ROOT / "public" / "assets" / "biomes" / "europe-far.png",
                REPO_ROOT / "assets" / "biomes" / "europe-far.png",
            ],
            sky_top=(0.01, 0.018, 0.055),
            sky_mid=(0.075, 0.072, 0.14),
            sky_horizon=(0.56, 0.30, 0.24),
            samples=max(24, samples // 2),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Europe Eiffel Tower landmark GLB & panorama")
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
