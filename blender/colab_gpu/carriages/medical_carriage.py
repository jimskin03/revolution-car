"""Headless Blender 4.3 Cycles GPU builder for bespoke Snowpiercer carriage 08 · Medical.

Usage on Google Colab GPU (never bake Cycles locally on CPU):
  blender -b -P blender/colab_gpu/carriages/medical_carriage.py -- --samples 96 --bake-res 1024

Spatial contract (glTF export_yup=True, identical to build_3d_carriages.py):
  - Length X in [0.0, 18.0] m, half-width HALF_W = 3.55
  - Lower deck floor top Z = 0.45, upper mezzanine top Z = 4.05, roof Z = 7.65
  - Wall_PosZ (Three.js +Z) at Blender Y = -3.55
  - Wall_NegZ (Three.js -Z) at Blender Y = +3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at X = 0 and X = 18
  - Top-level names: Wall_PosZ, Wall_NegZ, Roof_Shell, Chassis, Lower_Floor, Upper_Deck
  - Bogie_Front (toward +X / locomotive) and Bogie_Rear (toward X = 0)

Exterior: sleek clinical armored hull in cool dark steel-grey, pale-mint/white belt,
recessed crimson medical cross on both flanks, rounded-corner clinical white-lit
observation windows, armored HEPA / oxygen roof pods, frost-dusted roof spine,
and faint orange kinetic heat-actuator dampers on the bogies.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy

SCRIPT_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from gpu_utils import (  # noqa: E402
    MODELS_3D_DIR,
    bake_ao_lightmap_gpu,
    configure_cycles_gpu,
    export_glb,
    make_pbr_mat,
    parse_script_args,
    reset_scene,
    update_manifest,
)

CAR_ID = "medical"

CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = 3.60
DOOR_HALF_Y = 1.15

# Wall slab is 0.24 m thick, centered on the contract plane, so the outer skin is
# 0.12 m outboard of Y = +/-3.55.
WALL_THICK = 0.24
SKIN = WALL_THICK * 0.5

DEFAULT_SPEC = {
    "color": (0.17, 0.20, 0.23),
    "glow": (0.90, 0.96, 0.94),
    "index": 7,
}

Vec3 = Tuple[float, float, float]


def add_box(
    name: str,
    loc: Vec3,
    size: Vec3,
    mat: bpy.types.Material,
    parent=None,
    bevel: float = 0.0,
    rot: Vec3 = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_cylinder(
    name: str,
    loc: Vec3,
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    parent=None,
    rot: Vec3 = (0.0, 0.0, 0.0),
    vertices: int = 16,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=loc,
        rotation=rot,
    )
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_torus(
    name: str,
    loc: Vec3,
    major: float,
    minor: float,
    mat: bpy.types.Material,
    parent=None,
    rot: Vec3 = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major,
        minor_radius=minor,
        major_segments=14,
        minor_segments=6,
        location=loc,
        rotation=rot,
    )
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_empty(name: str, parent=None) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    if parent is not None:
        empty.parent = parent
    return empty


def _rounded_rect_xz(hx: float, hz: float, radius: float, segs: int = 5) -> List[Tuple[float, float]]:
    """Counter-clockwise rounded-rectangle outline in the XZ plane, centered on origin."""
    radius = max(0.02, min(radius, hx - 0.01, hz - 0.01))
    corners = (
        (hx - radius, hz - radius, 0.0),
        (-(hx - radius), hz - radius, math.pi * 0.5),
        (-(hx - radius), -(hz - radius), math.pi),
        (hx - radius, -(hz - radius), math.pi * 1.5),
    )
    pts: List[Tuple[float, float]] = []
    for cx, cz, a0 in corners:
        for i in range(segs + 1):
            a = a0 + (i / segs) * (math.pi * 0.5)
            pts.append((cx + math.cos(a) * radius, cz + math.sin(a) * radius))
    return pts


def add_rounded_slab(
    name: str,
    loc: Vec3,
    width: float,
    height: float,
    depth: float,
    radius: float,
    mat: bpy.types.Material,
    parent=None,
) -> bpy.types.Object:
    """Rounded-corner plate lying in the XZ plane and extruded along Y (side-wall windows)."""
    outline = _rounded_rect_xz(width * 0.5, height * 0.5, radius)
    half_d = depth * 0.5
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    front = [bm.verts.new((x, half_d, z)) for x, z in outline]
    back = [bm.verts.new((x, -half_d, z)) for x, z in outline]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    count = len(outline)
    for i in range(count):
        j = (i + 1) % count
        bm.faces.new((front[i], back[i], back[j], front[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def _as_rgb(value: object, fallback: Tuple[float, float, float]) -> Tuple[float, float, float]:
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return (float(value[0]), float(value[1]), float(value[2]))
    return fallback


def build_side_wall(
    name: str,
    y_pos: float,
    sgn_y: float,
    hull_mat,
    armor_mat,
    mint_mat,
    porcelain_mat,
    glass_mat,
    recess_mat,
    crimson_mat,
    seam_mat,
) -> bpy.types.Object:
    """Clean clinical flank. All exterior detail is parented here so cutaway hides it."""
    parent = add_empty(name)
    cx = CAR_LEN * 0.5
    outer = y_pos + sgn_y * SKIN

    # Lower armored skirt, mid belt backing, and upper clinical band.
    add_box(f"{name}_skirt", (cx, y_pos, LOWER_Z + 0.62), (CAR_LEN, WALL_THICK, 1.24), hull_mat, parent, bevel=0.02)
    add_box(f"{name}_mid", (cx, y_pos, UPPER_Z - 0.02), (CAR_LEN, WALL_THICK + 0.02, 1.18), hull_mat, parent, bevel=0.02)
    add_box(f"{name}_top", (cx, y_pos, ROOF_Z - 0.78), (CAR_LEN, WALL_THICK, 0.92), hull_mat, parent, bevel=0.018)

    # Inward-canted Snowpiercer eave, kept shallow so the hull stays sleek.
    eave_tilt = sgn_y * math.atan2(0.34, 0.70)
    add_box(
        f"{name}_eave",
        (cx, y_pos - sgn_y * 0.16, ROOF_Z - 0.32),
        (CAR_LEN + 0.02, 0.22, 0.72),
        armor_mat,
        parent,
        bevel=0.016,
        rot=(eave_tilt, 0.0, 0.0),
    )

    # Crisp pale-mint / white horizontal trim bands.
    add_box(
        f"{name}_mintbelt",
        (cx, outer + sgn_y * 0.035, UPPER_Z + 0.02),
        (CAR_LEN - 0.08, 0.07, 0.28),
        mint_mat,
        parent,
        bevel=0.012,
    )
    add_box(
        f"{name}_mintlower",
        (cx, outer + sgn_y * 0.028, LOWER_Z + 1.18),
        (CAR_LEN - 0.10, 0.055, 0.07),
        mint_mat,
        parent,
    )
    add_box(
        f"{name}_mintupper",
        (cx, outer + sgn_y * 0.028, ROOF_Z - 1.18),
        (CAR_LEN - 0.10, 0.055, 0.06),
        mint_mat,
        parent,
    )

    # Flush vertical panel seams — clean armor, not heavy residential buttress ribs.
    for i, rx in enumerate((0.18, 3.0, 6.0, 12.0, 15.0, CAR_LEN - 0.18)):
        add_box(
            f"{name}_seam_{i}",
            (rx, outer + sgn_y * 0.012, (LOWER_Z + ROOF_Z) * 0.5 - 0.15),
            (0.045, 0.03, ROOF_Z - LOWER_Z - 0.85),
            seam_mat,
            parent,
        )

    # Rounded-corner clinical observation windows, two decks, four bays, center kept clear for the cross.
    win_xs = (2.35, 5.55, 12.45, 15.65)
    deck_zs = (LOWER_Z + 2.02, UPPER_Z + 1.72)
    win_w = 2.35
    win_h = 1.28
    corner_r = 0.28
    for deck_i, wz in enumerate(deck_zs):
        for bay_i, wx in enumerate(win_xs):
            add_rounded_slab(
                f"{name}_frame_{deck_i}_{bay_i}",
                (wx, outer + sgn_y * 0.018, wz),
                win_w + 0.16,
                win_h + 0.16,
                0.045,
                corner_r + 0.04,
                porcelain_mat,
                parent,
            )
            add_rounded_slab(
                f"{name}_glass_{deck_i}_{bay_i}",
                (wx, outer + sgn_y * 0.042, wz),
                win_w,
                win_h,
                0.035,
                corner_r,
                glass_mat,
                parent,
            )

    # Subtle recessed crimson medical cross, centered on the mint belt of each flank.
    plaque_y = outer - sgn_y * 0.012
    add_rounded_slab(
        f"{name}_crossplaque",
        (cx, plaque_y, UPPER_Z + 0.02),
        1.05,
        0.92,
        0.05,
        0.12,
        recess_mat,
        parent,
    )
    cross_y = outer + sgn_y * 0.012
    add_box(f"{name}_cross_v", (cx, cross_y, UPPER_Z + 0.02), (0.16, 0.035, 0.62), crimson_mat, parent)
    add_box(f"{name}_cross_h", (cx, cross_y, UPPER_Z + 0.02), (0.62, 0.035, 0.16), crimson_mat, parent)
    return parent


def build_bogie(name: str, bx: float, frame_mat, steel_mat, spring_mat, heat_mat) -> bpy.types.Object:
    """Heavy triple-axle articulated bogie with coil springs and orange kinetic heat dampers."""
    bogie = add_empty(name)

    # Pivot bolster — the articulation joint under the chassis.
    add_cylinder(f"{name}_pivot", (bx, 0.0, -0.02), 0.38, 0.22, steel_mat, bogie, vertices=16)
    add_box(f"{name}_bolster", (bx, 0.0, -0.08), (4.35, 3.85, 0.36), frame_mat, bogie, bevel=0.02)

    for sgn_y in (-1.0, 1.0):
        add_box(
            f"{name}_sideframe_{int(sgn_y)}",
            (bx, sgn_y * 2.02, -0.16),
            (4.70, 0.28, 0.58),
            frame_mat,
            bogie,
            bevel=0.02,
        )
        add_box(
            f"{name}_equalizer_{int(sgn_y)}",
            (bx, sgn_y * 2.08, -0.42),
            (3.90, 0.16, 0.16),
            steel_mat,
            bogie,
        )
        # Coil springs between side frame and axle boxes.
        for si, sx in enumerate((-1.15, 1.15)):
            for turn in range(4):
                sz = -0.02 - turn * 0.09
                add_torus(
                    f"{name}_spring_{int(sgn_y)}_{si}_{turn}",
                    (bx + sx, sgn_y * 2.16, sz),
                    0.15,
                    0.032,
                    spring_mat,
                    bogie,
                )
        # Faint orange kinetic heat-actuator dampers, slung under the bogie.
        for di, dx in enumerate((-0.55, 0.55)):
            add_cylinder(
                f"{name}_heatdamper_{int(sgn_y)}_{di}",
                (bx + dx, sgn_y * 1.78, -0.48),
                0.075,
                1.15,
                heat_mat,
                bogie,
                rot=(0.0, math.pi * 0.5, 0.0),
                vertices=10,
            )
            add_cylinder(
                f"{name}_dampercap_{int(sgn_y)}_{di}",
                (bx + dx - 0.62, sgn_y * 1.78, -0.48),
                0.10,
                0.10,
                steel_mat,
                bogie,
                rot=(0.0, math.pi * 0.5, 0.0),
                vertices=10,
            )

    # Three axles, paired wheels on the wide gauge (rails at Y = +/-1.62).
    for ai, ax in enumerate((-1.25, 0.0, 1.25)):
        add_cylinder(
            f"{name}_axle_{ai}",
            (bx + ax, 0.0, -0.22),
            0.11,
            3.55,
            steel_mat,
            bogie,
            rot=(math.pi * 0.5, 0.0, 0.0),
            vertices=10,
        )
        for sgn_y in (-1.0, 1.0):
            add_cylinder(
                f"{name}_wheel_{ai}_{int(sgn_y)}",
                (bx + ax, sgn_y * 1.62, -0.22),
                0.56,
                0.20,
                frame_mat,
                bogie,
                rot=(math.pi * 0.5, 0.0, 0.0),
                vertices=20,
            )
            add_cylinder(
                f"{name}_hub_{ai}_{int(sgn_y)}",
                (bx + ax, sgn_y * 1.74, -0.22),
                0.18,
                0.08,
                steel_mat,
                bogie,
                rot=(math.pi * 0.5, 0.0, 0.0),
                vertices=10,
            )
    return bogie


def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    """Build, GPU AO-bake, and export models/3d/carriages/medical.glb (schema v2)."""
    spec = spec or {}
    hull_color = _as_rgb(spec.get("color"), DEFAULT_SPEC["color"])  # type: ignore[arg-type]
    glow_color = _as_rgb(spec.get("glow"), DEFAULT_SPEC["glow"])  # type: ignore[arg-type]

    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    hull_mat = make_pbr_mat(f"{CAR_ID}_hull", hull_color, metallic=0.72, roughness=0.42)
    inner_mat = make_pbr_mat(f"{CAR_ID}_inner", (0.62, 0.68, 0.66), metallic=0.08, roughness=0.72)
    armor_mat = make_pbr_mat(f"{CAR_ID}_armor", (0.11, 0.13, 0.16), metallic=0.80, roughness=0.38)
    mint_mat = make_pbr_mat(f"{CAR_ID}_mintband", (0.80, 0.91, 0.87), metallic=0.35, roughness=0.32)
    porcelain_mat = make_pbr_mat(f"{CAR_ID}_porcelain", (0.86, 0.91, 0.90), metallic=0.22, roughness=0.28)
    seam_mat = make_pbr_mat(f"{CAR_ID}_seam", (0.10, 0.12, 0.14), metallic=0.70, roughness=0.46)
    recess_mat = make_pbr_mat(f"{CAR_ID}_recess", (0.08, 0.10, 0.12), metallic=0.55, roughness=0.50)
    crimson_mat = make_pbr_mat(
        f"{CAR_ID}_crimson",
        (0.62, 0.08, 0.09),
        metallic=0.18,
        roughness=0.38,
        emit=(0.72, 0.10, 0.10),
        emit_strength=0.55,
    )
    snow_mat = make_pbr_mat(f"{CAR_ID}_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92)
    # "glass" in the material name lets the runtime swap these panes with the carriage window material.
    glass_mat = make_pbr_mat(
        f"{CAR_ID}_glass_clinical",
        (0.90, 0.96, 0.95),
        metallic=0.08,
        roughness=0.12,
        emit=glow_color,
        emit_strength=2.4,
        alpha=0.42,
    )
    glow_mat = make_pbr_mat(
        f"{CAR_ID}_clinicglow",
        glow_color,
        emit=glow_color,
        emit_strength=2.6,
    )
    heat_mat = make_pbr_mat(
        f"{CAR_ID}_kinetic",
        (1.00, 0.46, 0.12),
        metallic=0.35,
        roughness=0.32,
        emit=(1.00, 0.42, 0.08),
        emit_strength=2.2,
    )
    steel_mat = make_pbr_mat(f"{CAR_ID}_wheelsteel", (0.28, 0.31, 0.34), metallic=0.86, roughness=0.34)
    spring_mat = make_pbr_mat(f"{CAR_ID}_spring", (0.42, 0.45, 0.48), metallic=0.82, roughness=0.30)
    hepa_mat = make_pbr_mat(f"{CAR_ID}_hepa", (0.55, 0.62, 0.64), metallic=0.62, roughness=0.36)
    oxygen_mat = make_pbr_mat(f"{CAR_ID}_oxygen", (0.74, 0.80, 0.82), metallic=0.70, roughness=0.28)

    bake_targets: List[bpy.types.Object] = []

    chassis = add_box("Chassis", (CAR_LEN * 0.5, 0.0, 0.18), (CAR_LEN - 0.08, HALF_W * 1.98, 0.48), armor_mat, bevel=0.02)
    bake_targets.append(chassis)
    for sgn_y in (-1.0, 1.0):
        bake_targets.append(
            add_box(
                f"IceSkirt_{int(sgn_y)}",
                (CAR_LEN * 0.5, sgn_y * (HALF_W - 0.04), 0.06),
                (CAR_LEN - 10.6, 0.22, 0.62),
                armor_mat,
                rot=(sgn_y * 0.14, 0.0, 0.0),
            )
        )

    lower_floor = add_box(
        "Lower_Floor",
        (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07),
        (CAR_LEN - 0.12, HALF_W * 1.96, 0.14),
        inner_mat,
    )
    upper_deck = add_box(
        "Upper_Deck",
        (CAR_LEN * 0.5, 0.0, UPPER_Z - 0.08),
        (CAR_LEN, HALF_W * 1.92, 0.16),
        inner_mat,
    )
    bake_targets.extend([lower_floor, upper_deck])

    wall_pos = build_side_wall(
        "Wall_PosZ",
        -HALF_W,
        -1.0,
        hull_mat,
        armor_mat,
        mint_mat,
        porcelain_mat,
        glass_mat,
        recess_mat,
        crimson_mat,
        seam_mat,
    )
    wall_neg = build_side_wall(
        "Wall_NegZ",
        HALF_W,
        1.0,
        hull_mat,
        armor_mat,
        mint_mat,
        porcelain_mat,
        glass_mat,
        recess_mat,
        crimson_mat,
        seam_mat,
    )
    bake_targets.extend([c for c in wall_pos.children if "glass" not in c.name])
    bake_targets.extend([c for c in wall_neg.children if "glass" not in c.name])

    # Roof shell: clean crown, frost-dusted spine, armored HEPA pods and oxygen bottles.
    roof = add_empty("Roof_Shell")
    roof_len = CAR_LEN + 0.16
    crown_w = (HALF_W - 0.36) * 2.0
    add_box("Roof_Slab", (roof_len * 0.5, 0.0, ROOF_Z + 0.12), (roof_len, crown_w, 0.26), armor_mat, roof, bevel=0.03)
    add_box("Roof_Spine", (roof_len * 0.5, 0.0, ROOF_Z + 0.46), (roof_len + 0.06, 2.15, 0.52), hull_mat, roof, bevel=0.03)
    add_box("Roof_SpineCap", (roof_len * 0.5, 0.0, ROOF_Z + 0.76), (roof_len + 0.10, 2.42, 0.12), armor_mat, roof, bevel=0.02)
    add_box(
        "Roof_SpineFrost",
        (roof_len * 0.5, 0.0, ROOF_Z + 0.86),
        (roof_len * 0.92, 1.85, 0.08),
        snow_mat,
        roof,
        bevel=0.02,
    )
    for sgn_y in (-1.0, 1.0):
        add_box(
            f"Roof_Snow_{int(sgn_y)}",
            (roof_len * 0.48, sgn_y * (HALF_W - 1.42), ROOF_Z + 0.28),
            (roof_len * 0.88, 1.35, 0.12),
            snow_mat,
            roof,
            bevel=0.025,
        )

    # Armored HEPA air-filtration pods on the roof shoulders, plus oxygen cylinders.
    for pi, px in enumerate((4.6, 13.2)):
        for sgn_y in (-1.0, 1.0):
            pod_y = sgn_y * 1.72
            add_box(
                f"Roof_HEPA_{pi}_{int(sgn_y)}",
                (px, pod_y, ROOF_Z + 0.62),
                (2.15, 1.15, 0.72),
                hepa_mat,
                roof,
                bevel=0.04,
            )
            add_box(
                f"Roof_HEPACap_{pi}_{int(sgn_y)}",
                (px, pod_y, ROOF_Z + 1.02),
                (2.22, 1.22, 0.10),
                armor_mat,
                roof,
                bevel=0.02,
            )
            for li, lx in enumerate((-0.62, -0.20, 0.22, 0.64)):
                add_box(
                    f"Roof_HEPALouver_{pi}_{int(sgn_y)}_{li}",
                    (px + lx, pod_y + sgn_y * 0.60, ROOF_Z + 0.62),
                    (0.10, 0.05, 0.46),
                    seam_mat,
                    roof,
                )
            add_box(
                f"Roof_HEPAFrost_{pi}_{int(sgn_y)}",
                (px, pod_y, ROOF_Z + 1.10),
                (1.70, 0.85, 0.06),
                snow_mat,
                roof,
                bevel=0.015,
            )
        # Paired oxygen cylinders seated on the spine between the HEPA pods.
        for oi, oy in enumerate((-0.42, 0.42)):
            add_cylinder(
                f"Roof_Oxygen_{pi}_{oi}",
                (px, oy, ROOF_Z + 1.02),
                0.20,
                1.55,
                oxygen_mat,
                roof,
                rot=(0.0, math.pi * 0.5, 0.0),
                vertices=14,
            )
            add_cylinder(
                f"Roof_OxygenBand_{pi}_{oi}",
                (px, oy, ROOF_Z + 1.02),
                0.215,
                0.10,
                mint_mat,
                roof,
                rot=(0.0, math.pi * 0.5, 0.0),
                vertices=14,
            )

    bake_targets.extend([c for c in roof.children if c.type == "MESH"])

    # Double-deck bulkheads with open 2.30 m gangway portals on BOTH ends.
    for x_end in (0.0, CAR_LEN):
        for fz in (LOWER_Z, UPPER_Z):
            h = DECK_H - 0.05
            side_w = HALF_W - DOOR_HALF_Y
            bake_targets.append(
                add_box(
                    f"BulkL_{x_end}_{fz}",
                    (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5),
                    (0.22, side_w, h),
                    inner_mat,
                )
            )
            bake_targets.append(
                add_box(
                    f"BulkR_{x_end}_{fz}",
                    (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5),
                    (0.22, side_w, h),
                    inner_mat,
                )
            )
            header_h = h - 2.75
            bake_targets.append(
                add_box(
                    f"BulkH_{x_end}_{fz}",
                    (x_end, 0.0, fz + 2.75 + header_h * 0.5),
                    (0.24, DOOR_HALF_Y * 2.0 + 0.14, header_h),
                    armor_mat,
                )
            )
            add_box(
                f"PortalL_{x_end}_{fz}",
                (x_end, -DOOR_HALF_Y, fz + 1.375),
                (0.28, 0.12, 2.75),
                porcelain_mat,
            )
            add_box(
                f"PortalR_{x_end}_{fz}",
                (x_end, DOOR_HALF_Y, fz + 1.375),
                (0.28, 0.12, 2.75),
                porcelain_mat,
            )

    # Clinical ceiling strips. Named Lamp_ so the runtime can hide the baked stand-ins.
    for lx in (3.5, 9.0, 14.2):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.08), glow_mat)

    # Front bogie faces the locomotive (+X); rear bogie faces X = 0.
    build_bogie("Bogie_Front", CAR_LEN - 3.6, armor_mat, steel_mat, spring_mat, heat_mat)
    build_bogie("Bogie_Rear", 3.6, armor_mat, steel_mat, spring_mat, heat_mat)

    ld = bpy.data.lights.new("ClinicKey", "AREA")
    ld.energy = 1500.0
    ld.size = 7.0
    lo = bpy.data.objects.new("ClinicKey", ld)
    lo.location = (9.0, 0.0, 3.1)
    bpy.context.scene.collection.objects.link(lo)

    if bake_res > 0:
        bake_ao_lightmap_gpu(bake_targets, f"{CAR_ID}_ao", res=bake_res, samples=bake_samples)

    out_path = MODELS_3D_DIR / "carriages" / f"{CAR_ID}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    gen_tag = f"colab-cycles-{str(gpu_info['device_type']).lower()}"
    update_manifest("carriages", CAR_ID, generated_by=gen_tag, schema_version=2)
    print(f"[Medical] Exported bespoke Snowpiercer medical carriage -> {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the bespoke 08 Medical carriage on Colab GPU.")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
