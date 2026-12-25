"""Bespoke Snowpiercer-style Blender 4.3 Colab GPU builder for 01 · Security Brig.

Google Colab GPU only — do not run Cycles locally on CPU.

  blender -b -P blender/colab_gpu/carriages/security_carriage.py -- --bake-res 1024 --samples 96

Spatial & cutaway contract (glTF export_yup=True, Blender (X, Y, Z) -> Three.js (X, Z, -Y)):
  - CAR_LEN = 18.0, X in [0.0, 18.0]
  - HALF_W = 3.55
  - LOWER_Z = 0.45, UPPER_Z = 4.05, ROOF_Z = 7.65, DECK_H = 3.60
  - DOOR_HALF_Y = 1.15
  - Wall_PosZ (Three.js +Z) at Blender Y = -3.55
  - Wall_NegZ (Three.js -Z) at Blender Y = +3.55
  - X = 0.0 is the armored tail: SOLID rear wall, no doorway
  - X = 18.0 has open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks

Exterior: heavy bolted dark-gunmetal armor, beveled weld seams, vertical buttress ribs,
angled roof armor, narrow vertical barred brig slits with cold steel-blue glow,
cold blue security beacons on the tail bulkhead and roof corners, rear impact bumper,
armored ladder at X = 0.0, subtle roof snow and frosted bevels, and triple-axle bogies
with faint orange kinetic heat-actuator dampers.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
COLAB_DIR = SCRIPT_DIR.parent
if str(COLAB_DIR) not in sys.path:
    sys.path.insert(0, str(COLAB_DIR))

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

CAR_ID = "security"
CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = 3.60  # UPPER_Z - LOWER_Z
DOOR_HALF_Y = 1.15
DOOR_H = 2.75

DEFAULT_SPEC: Dict[str, object] = {
    "color": (0.13, 0.15, 0.18),
    "glow": (0.42, 0.68, 0.95),
    "index": 0,
}

SLIT_XS = (2.35, 5.55, 8.75, 11.95, 15.15)
RIB_XS = (0.38, 3.95, 7.15, 10.35, 13.55, 16.75, 17.68)


def _as_rgb(value: object, fallback: tuple) -> tuple:
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return (float(value[0]), float(value[1]), float(value[2]))
    return fallback


def add_box(
    name: str,
    loc: tuple,
    size: tuple,
    mat: bpy.types.Material,
    parent=None,
    bevel: float = 0.0,
    rot: tuple = (0.0, 0.0, 0.0),
):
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


def add_cyl(
    name: str,
    loc: tuple,
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    parent=None,
    rot: tuple = (0.0, 0.0, 0.0),
    verts: int = 12,
):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts,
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
    loc: tuple,
    major: float,
    minor: float,
    mat: bpy.types.Material,
    parent=None,
    rot: tuple = (0.0, 0.0, 0.0),
):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major,
        minor_radius=minor,
        major_segments=10,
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


def add_empty(name: str) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    return empty


def add_bolt_row_y(
    prefix: str,
    xs: Sequence[float],
    y: float,
    z: float,
    mat: bpy.types.Material,
    parent,
    radius: float = 0.045,
) -> List[bpy.types.Object]:
    """Rivet heads whose axis points outward along Y."""
    made = []
    for i, x in enumerate(xs):
        made.append(
            add_cyl(
                f"{prefix}_{i}",
                (x, y, z),
                radius,
                0.055,
                mat,
                parent,
                rot=(math.pi / 2.0, 0.0, 0.0),
                verts=8,
            )
        )
    return made


def build_brig_slit(
    prefix: str,
    x: float,
    y_pos: float,
    sgn_y: float,
    z_center: float,
    height: float,
    frame_mat,
    iron_mat,
    glow_mat,
    parent,
) -> None:
    """Narrow vertical barred brig slit, recessed behind the armor face."""
    slit_w = 0.30
    frame_t = 0.07
    outer_y = y_pos + sgn_y * 0.12
    recess_y = y_pos + sgn_y * 0.01
    bar_y = y_pos + sgn_y * 0.06

    # Cold steel-blue interior glow, set back into the recess.
    add_box(
        f"{prefix}_glow",
        (x, recess_y, z_center),
        (slit_w, 0.04, height),
        glow_mat,
        parent,
    )
    # Recess cheeks so the slit reads as cut into the plate.
    for side, dx in (("L", -(slit_w * 0.5 + 0.03)), ("R", slit_w * 0.5 + 0.03)):
        add_box(
            f"{prefix}_cheek_{side}",
            (x + dx, y_pos + sgn_y * 0.02, z_center),
            (0.06, 0.16, height + 0.10),
            frame_mat,
            parent,
        )
    add_box(
        f"{prefix}_sill",
        (x, outer_y, z_center - height * 0.5 - frame_t * 0.5),
        (slit_w + 0.22, 0.10, frame_t),
        frame_mat,
        parent,
        bevel=0.008,
    )
    add_box(
        f"{prefix}_lintel",
        (x, outer_y, z_center + height * 0.5 + frame_t * 0.5),
        (slit_w + 0.22, 0.10, frame_t),
        frame_mat,
        parent,
        bevel=0.008,
    )
    add_box(
        f"{prefix}_jambL",
        (x - slit_w * 0.5 - frame_t * 0.5, outer_y, z_center),
        (frame_t, 0.10, height + frame_t * 2.0),
        frame_mat,
        parent,
    )
    add_box(
        f"{prefix}_jambR",
        (x + slit_w * 0.5 + frame_t * 0.5, outer_y, z_center),
        (frame_t, 0.10, height + frame_t * 2.0),
        frame_mat,
        parent,
    )
    # Three vertical iron prison bars.
    for bi, bx in enumerate((-0.09, 0.0, 0.09)):
        add_cyl(
            f"{prefix}_bar_{bi}",
            (x + bx, bar_y, z_center),
            0.018,
            height - 0.04,
            iron_mat,
            parent,
            verts=8,
        )
    # Horizontal keeper straps across the bars.
    for si, sz in enumerate((z_center - height * 0.28, z_center + height * 0.28)):
        add_box(
            f"{prefix}_strap_{si}",
            (x, bar_y + sgn_y * 0.012, sz),
            (slit_w - 0.02, 0.025, 0.035),
            iron_mat,
            parent,
        )


def build_side_wall(
    name: str,
    y_pos: float,
    sgn_y: float,
    hull_mat,
    plate_mat,
    trim_mat,
    seam_mat,
    bolt_mat,
    iron_mat,
    glow_mat,
    frost_mat,
) -> bpy.types.Object:
    parent = add_empty(name)
    cx = CAR_LEN * 0.5
    outward = y_pos + sgn_y * 0.08

    # Inner liner keeps the brig opaque behind the armor and the slit recesses.
    add_box(
        f"{name}_liner",
        (cx, y_pos - sgn_y * 0.10, (LOWER_Z + ROOF_Z) * 0.5),
        (CAR_LEN - 0.06, 0.08, ROOF_Z - LOWER_Z - 0.04),
        trim_mat,
        parent,
    )

    # Heavy bolted armor courses. Gaps between courses are the slit bands,
    # which are filled by plates between the narrow openings.
    # Solid courses stop short of the slit openings so the barred recesses stay visible.
    # Lower slits span Z 1.86..3.14; upper slits span Z 5.19..6.47.
    courses = (
        ("skirt", LOWER_Z + 0.66, 1.32),       # 0.45 .. 1.77
        ("mid", UPPER_Z - 0.18, 1.28),          # 3.23 .. 4.51
        ("upperbelt", UPPER_Z + 0.78, 0.56),    # 4.55 .. 5.11
        ("top", ROOF_Z - 0.52, 0.96),           # 6.65 .. 7.61
    )
    for cname, cz, ch in courses:
        add_box(
            f"{name}_{cname}",
            (cx, y_pos, cz),
            (CAR_LEN, 0.22, ch),
            hull_mat if cname != "mid" else plate_mat,
            parent,
            bevel=0.02,
        )

    # Armor plates between slit openings on both decks, slightly proud of the hull.
    slit_bands = (
        ("lo", LOWER_Z + 2.05, 1.55),
        ("up", UPPER_Z + 1.78, 1.55),
    )
    for band, zc, zh in slit_bands:
        # Backing plate across the band, inset, so openings read as recesses.
        add_box(
            f"{name}_{band}_backing",
            (cx, y_pos - sgn_y * 0.09, zc),
            (CAR_LEN - 0.04, 0.04, zh),
            trim_mat,
            parent,
        )
        spans = []
        cursor = 0.08
        for sx in SLIT_XS:
            left = sx - 0.28
            if left - cursor > 0.18:
                spans.append((cursor, left))
            cursor = sx + 0.28
        if (CAR_LEN - 0.08) - cursor > 0.18:
            spans.append((cursor, CAR_LEN - 0.08))
        for pi, (a, b) in enumerate(spans):
            pw = b - a
            add_box(
                f"{name}_{band}_plate_{pi}",
                ((a + b) * 0.5, y_pos + sgn_y * 0.03, zc),
                (pw, 0.16, zh - 0.06),
                plate_mat,
                parent,
                bevel=0.016,
            )
            # Beveled weld seam along the plate's vertical edges.
            for edge_i, ex in enumerate((a + 0.03, b - 0.03)):
                add_box(
                    f"{name}_{band}_weld_{pi}_{edge_i}",
                    (ex, outward, zc),
                    (0.035, 0.04, zh - 0.12),
                    seam_mat,
                    parent,
                )
            bolt_xs = [a + 0.12, (a + b) * 0.5, b - 0.12] if pw > 1.1 else [a + 0.10, b - 0.10]
            add_bolt_row_y(
                f"{name}_{band}_boltTop_{pi}",
                bolt_xs,
                outward + sgn_y * 0.03,
                zc + zh * 0.5 - 0.12,
                bolt_mat,
                parent,
            )
            add_bolt_row_y(
                f"{name}_{band}_boltBot_{pi}",
                bolt_xs,
                outward + sgn_y * 0.03,
                zc - zh * 0.5 + 0.12,
                bolt_mat,
                parent,
            )

        for si, sx in enumerate(SLIT_XS):
            build_brig_slit(
                f"{name}_{band}_slit_{si}",
                sx,
                y_pos,
                sgn_y,
                zc,
                1.28,
                trim_mat,
                iron_mat,
                glow_mat,
                parent,
            )

    # Reinforced vertical buttress ribs.
    rib_h = ROOF_Z - LOWER_Z - 0.35
    eave_tilt = sgn_y * math.atan2(0.55, 0.85)
    for i, rx in enumerate(RIB_XS):
        add_box(
            f"{name}_rib_{i}",
            (rx, y_pos + sgn_y * 0.12, LOWER_Z + rib_h * 0.5 + 0.05),
            (0.28, 0.28, rib_h),
            trim_mat,
            parent,
            bevel=0.018,
        )
        add_box(
            f"{name}_ribcollar_{i}",
            (rx, y_pos + sgn_y * 0.16, UPPER_Z - 0.18),
            (0.40, 0.16, 0.22),
            seam_mat,
            parent,
            bevel=0.01,
        )
        for bi, bz in enumerate((LOWER_Z + 0.35, UPPER_Z + 0.15, ROOF_Z - 0.85)):
            add_cyl(
                f"{name}_ribbolt_{i}_{bi}",
                (rx, y_pos + sgn_y * 0.28, bz),
                0.04,
                0.05,
                bolt_mat,
                parent,
                rot=(math.pi / 2.0, 0.0, 0.0),
                verts=8,
            )

    # Angled side armor under the roof edge, frosted along the bevel.
    add_box(
        f"{name}_eave",
        (cx, y_pos - sgn_y * 0.18, ROOF_Z - 0.28),
        (CAR_LEN + 0.04, 0.28, 0.92),
        trim_mat,
        parent,
        bevel=0.02,
        rot=(eave_tilt, 0.0, 0.0),
    )
    add_box(
        f"{name}_eavefrost",
        (cx, y_pos - sgn_y * 0.30, ROOF_Z - 0.02),
        (CAR_LEN * 0.96, 0.08, 0.07),
        frost_mat,
        parent,
        rot=(eave_tilt, 0.0, 0.0),
    )
    for i, rx in enumerate(RIB_XS):
        add_box(
            f"{name}_ribeave_{i}",
            (rx, y_pos - sgn_y * 0.16, ROOF_Z - 0.28),
            (0.30, 0.32, 0.96),
            trim_mat,
            parent,
            bevel=0.015,
            rot=(eave_tilt, 0.0, 0.0),
        )

    # Horizontal weld seams and bolt lines along the armor courses.
    for si, sz in enumerate((LOWER_Z + 1.18, UPPER_Z - 0.72, UPPER_Z + 0.42, ROOF_Z - 1.22)):
        add_box(
            f"{name}_seam_{si}",
            (cx, outward, sz),
            (CAR_LEN - 0.2, 0.035, 0.045),
            seam_mat,
            parent,
        )
        bolt_xs = [0.7 + k * 1.15 for k in range(15)]
        add_bolt_row_y(
            f"{name}_seambolt_{si}",
            bolt_xs,
            outward + sgn_y * 0.03,
            sz,
            bolt_mat,
            parent,
            radius=0.038,
        )
    return parent


def build_bogie(
    name: str,
    bx: float,
    frame_mat,
    steel_mat,
    iron_mat,
    actuator_mat,
    bolt_mat,
) -> bpy.types.Object:
    """Heavy articulated triple-axle bogie with springs and orange heat-actuator dampers."""
    parent = add_empty(name)
    add_box(f"{name}_bolster", (bx, 0.0, 0.02), (4.35, 4.05, 0.36), frame_mat, parent, bevel=0.02)
    add_cyl(
        f"{name}_pivot",
        (bx, 0.0, 0.22),
        0.42,
        0.18,
        steel_mat,
        parent,
        verts=16,
    )
    for sgn_y in (-1.0, 1.0):
        add_box(
            f"{name}_sideframe_{sgn_y}",
            (bx, sgn_y * 2.05, -0.18),
            (4.70, 0.22, 0.62),
            frame_mat,
            parent,
            bevel=0.015,
        )
        add_box(
            f"{name}_equalizer_{sgn_y}",
            (bx, sgn_y * 2.16, -0.02),
            (3.85, 0.12, 0.16),
            steel_mat,
            parent,
        )
        # Coil springs over the outer axles.
        for si, sx in enumerate((-1.25, 1.25)):
            for ring in range(4):
                add_torus(
                    f"{name}_spring_{sgn_y}_{si}_{ring}",
                    (bx + sx, sgn_y * 2.18, -0.28 + ring * 0.09),
                    0.13,
                    0.028,
                    steel_mat,
                    parent,
                )
            add_cyl(
                f"{name}_springpin_{sgn_y}_{si}",
                (bx + sx, sgn_y * 2.18, -0.12),
                0.035,
                0.46,
                iron_mat,
                parent,
                verts=8,
            )
        # Faint orange kinetic heat-actuator dampers, angled between frame and chassis.
        for di, dx in enumerate((-0.55, 0.55)):
            add_cyl(
                f"{name}_actuator_{sgn_y}_{di}",
                (bx + dx, sgn_y * 2.22, -0.16),
                0.075,
                0.72,
                actuator_mat,
                parent,
                rot=(sgn_y * 0.35, 0.55, 0.0),
                verts=10,
            )
            add_cyl(
                f"{name}_actuatorcap_{sgn_y}_{di}",
                (bx + dx, sgn_y * 2.22, 0.12),
                0.095,
                0.08,
                iron_mat,
                parent,
                verts=10,
            )

    wheel_r = 0.46
    wheel_z = -0.48
    for ai, ax in enumerate((-1.25, 0.0, 1.25)):
        add_cyl(
            f"{name}_axle_{ai}",
            (bx + ax, 0.0, wheel_z),
            0.10,
            3.55,
            iron_mat,
            parent,
            rot=(math.pi / 2.0, 0.0, 0.0),
            verts=10,
        )
        for wi, wy in enumerate((-1.62, 1.62)):
            add_cyl(
                f"{name}_wheel_{ai}_{wi}",
                (bx + ax, wy, wheel_z),
                wheel_r,
                0.16,
                steel_mat,
                parent,
                rot=(math.pi / 2.0, 0.0, 0.0),
                verts=18,
            )
            add_cyl(
                f"{name}_flange_{ai}_{wi}",
                (bx + ax, wy + (0.10 if wy > 0 else -0.10), wheel_z),
                wheel_r + 0.06,
                0.045,
                iron_mat,
                parent,
                rot=(math.pi / 2.0, 0.0, 0.0),
                verts=18,
            )
            add_cyl(
                f"{name}_hub_{ai}_{wi}",
                (bx + ax, wy + (0.11 if wy > 0 else -0.11), wheel_z),
                0.13,
                0.08,
                bolt_mat,
                parent,
                rot=(math.pi / 2.0, 0.0, 0.0),
                verts=10,
            )
    return parent


def build_tail(
    hull_mat,
    trim_mat,
    plate_mat,
    seam_mat,
    bolt_mat,
    iron_mat,
    beacon_mat,
    frost_mat,
    bake_targets: List[bpy.types.Object],
) -> None:
    """Solid armored tail at X = 0.0: bumper wall, impact bumper, ladder, blue beacons."""
    for fz, tag in ((LOWER_Z, "lo"), (UPPER_Z, "up")):
        h = DECK_H - 0.05
        bake_targets.append(
            add_box(
                f"Tail_{tag}",
                (0.0, 0.0, fz + h * 0.5),
                (0.28, HALF_W * 2.0, h),
                hull_mat,
                bevel=0.02,
            )
        )

    # Bolted armor plates on the tail face.
    for pi, (py, pz, pw, ph) in enumerate(
        (
            (-1.75, 2.15, 2.9, 2.6),
            (1.75, 2.15, 2.9, 2.6),
            (-1.75, 5.55, 2.9, 2.5),
            (1.75, 5.55, 2.9, 2.5),
            (0.0, 3.85, 1.5, 0.7),
        )
    ):
        bake_targets.append(
            add_box(
                f"TailPlate_{pi}",
                (-0.18, py, pz),
                (0.08, pw, ph),
                plate_mat,
                bevel=0.012,
            )
        )
        for bi, (by, bz) in enumerate(
            (
                (py - pw * 0.38, pz - ph * 0.38),
                (py + pw * 0.38, pz - ph * 0.38),
                (py - pw * 0.38, pz + ph * 0.38),
                (py + pw * 0.38, pz + ph * 0.38),
            )
        ):
            bake_targets.append(
                add_cyl(
                    f"TailBolt_{pi}_{bi}",
                    (-0.24, by, bz),
                    0.045,
                    0.05,
                    bolt_mat,
                    rot=(0.0, math.pi / 2.0, 0.0),
                    verts=8,
                )
            )

    # Vertical weld seams on the tail.
    for si, sy in enumerate((-0.85, 0.85)):
        bake_targets.append(
            add_box(f"TailSeam_{si}", (-0.20, sy, 4.05), (0.04, 0.05, 6.6), seam_mat)
        )

    # Heavy rear impact bumper and side buffers.
    bake_targets.append(
        add_box("Tail_ImpactBumper", (-0.42, 0.0, 0.42), (0.55, HALF_W * 2.05, 0.62), trim_mat, bevel=0.03)
    )
    bake_targets.append(
        add_box("Tail_BumperLip", (-0.68, 0.0, 0.28), (0.22, HALF_W * 1.85, 0.28), plate_mat, bevel=0.02)
    )
    for bi, by in enumerate((-2.35, 2.35)):
        bake_targets.append(
            add_cyl(
                f"Tail_Buffer_{bi}",
                (-0.78, by, 0.55),
                0.28,
                0.42,
                iron_mat,
                rot=(0.0, math.pi / 2.0, 0.0),
                verts=14,
            )
        )
        bake_targets.append(
            add_cyl(
                f"Tail_BufferFace_{bi}",
                (-1.02, by, 0.55),
                0.34,
                0.10,
                trim_mat,
                rot=(0.0, math.pi / 2.0, 0.0),
                verts=14,
            )
        )

    # Armored ladder on the tail, offset so the center beacon stays readable.
    ladder_y = -2.15
    for ri, ry in enumerate((ladder_y - 0.28, ladder_y + 0.28)):
        bake_targets.append(
            add_box(f"Tail_LadderRail_{ri}", (-0.38, ry, 3.85), (0.08, 0.07, 6.5), iron_mat, bevel=0.008)
        )
    rung_z = 0.85
    ri = 0
    while rung_z < 6.9:
        bake_targets.append(
            add_cyl(
                f"Tail_LadderRung_{ri}",
                (-0.42, ladder_y, rung_z),
                0.028,
                0.56,
                iron_mat,
                rot=(math.pi / 2.0, 0.0, 0.0),
                verts=8,
            )
        )
        rung_z += 0.38
        ri += 1
    # Ladder cage hoops on the upper half.
    for hi, hz in enumerate((4.3, 5.3, 6.3)):
        bake_targets.append(
            add_box(f"Tail_LadderCage_{hi}", (-0.62, ladder_y, hz), (0.05, 0.78, 0.05), iron_mat)
        )

    # Cold blue security beacons on the rear armored tail bulkhead.
    for bi, by in enumerate((-1.15, 1.15)):
        bake_targets.append(
            add_cyl(
                f"Beacon_TailHousing_{bi}",
                (-0.28, by, 6.85),
                0.16,
                0.16,
                trim_mat,
                rot=(0.0, math.pi / 2.0, 0.0),
                verts=12,
            )
        )
        bake_targets.append(
            add_cyl(
                f"Beacon_Tail_{bi}",
                (-0.40, by, 6.85),
                0.12,
                0.12,
                beacon_mat,
                rot=(0.0, math.pi / 2.0, 0.0),
                verts=12,
            )
        )
    bake_targets.append(
        add_box("Beacon_TailBar", (-0.26, 0.0, 7.15), (0.10, 2.7, 0.10), trim_mat)
    )
    _ = frost_mat


def build_front_gangway(
    inner_mat,
    trim_mat,
    iron_mat,
    bake_targets: List[bpy.types.Object],
) -> None:
    """Open 2.30 m centered gangway portals at X = 18.0 on both decks."""
    x_end = CAR_LEN
    side_w = HALF_W - DOOR_HALF_Y
    for fz in (LOWER_Z, UPPER_Z):
        h = DECK_H - 0.05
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
        header_h = h - DOOR_H
        bake_targets.append(
            add_box(
                f"BulkH_{x_end}_{fz}",
                (x_end, 0.0, fz + DOOR_H + header_h * 0.5),
                (0.24, DOOR_HALF_Y * 2.0 + 0.14, header_h),
                trim_mat,
            )
        )
        add_box(
            f"PortalL_{x_end}_{fz}",
            (x_end + 0.02, -DOOR_HALF_Y, fz + DOOR_H * 0.5),
            (0.16, 0.10, DOOR_H),
            iron_mat,
        )
        add_box(
            f"PortalR_{x_end}_{fz}",
            (x_end + 0.02, DOOR_HALF_Y, fz + DOOR_H * 0.5),
            (0.16, 0.10, DOOR_H),
            iron_mat,
        )
        add_box(
            f"PortalHead_{x_end}_{fz}",
            (x_end + 0.02, 0.0, fz + DOOR_H),
            (0.16, DOOR_HALF_Y * 2.0 + 0.10, 0.10),
            iron_mat,
        )


def build_roof(
    trim_mat,
    plate_mat,
    seam_mat,
    bolt_mat,
    snow_mat,
    frost_mat,
    beacon_mat,
) -> bpy.types.Object:
    roof = add_empty("Roof_Shell")
    roof_len = CAR_LEN + 0.12
    cx = CAR_LEN * 0.5

    add_box("Roof_Slab", (cx, 0.0, ROOF_Z + 0.10), (roof_len, (HALF_W - 0.42) * 2.0, 0.26), trim_mat, roof, bevel=0.03)
    # Low armored crown, flatter and heavier than a passenger spine.
    add_box("Roof_Crown", (cx, 0.0, ROOF_Z + 0.36), (roof_len - 0.3, 2.55, 0.28), plate_mat, roof, bevel=0.025)
    add_box("Roof_CrownCap", (cx, 0.0, ROOF_Z + 0.54), (roof_len - 0.5, 2.15, 0.10), trim_mat, roof, bevel=0.015)

    # Angled roof armor plates sloping down toward each side.
    for sgn_y in (-1.0, 1.0):
        tilt = sgn_y * math.atan2(0.48, 1.15)
        add_box(
            f"Roof_AngleArmor_{sgn_y}",
            (cx, sgn_y * (HALF_W - 1.15), ROOF_Z + 0.22),
            (roof_len - 0.15, 1.55, 0.16),
            plate_mat,
            roof,
            bevel=0.018,
            rot=(tilt, 0.0, 0.0),
        )
        add_box(
            f"Roof_FrostBevel_{sgn_y}",
            (cx, sgn_y * (HALF_W - 0.48), ROOF_Z + 0.02),
            (roof_len * 0.94, 0.10, 0.06),
            frost_mat,
            roof,
            rot=(tilt, 0.0, 0.0),
        )
        # Subtle snowdrift along the angled roof shoulder.
        add_box(
            f"Roof_Snow_{sgn_y}",
            (cx - 0.15, sgn_y * (HALF_W - 1.55), ROOF_Z + 0.40),
            (roof_len * 0.78, 1.05, 0.10),
            snow_mat,
            roof,
            bevel=0.03,
        )

    # Transverse roof armor ribs and weld seams.
    for i, rx in enumerate((1.2, 4.2, 7.2, 10.2, 13.2, 16.2)):
        add_box(
            f"Roof_Rib_{i}",
            (rx, 0.0, ROOF_Z + 0.48),
            (0.16, 2.7, 0.10),
            seam_mat,
            roof,
            bevel=0.008,
        )
        for sgn_y in (-1.0, 1.0):
            add_cyl(
                f"Roof_Bolt_{i}_{sgn_y}",
                (rx, sgn_y * 1.15, ROOF_Z + 0.56),
                0.04,
                0.045,
                bolt_mat,
                roof,
                verts=8,
            )

    add_box(
        "Roof_SnowCrown",
        (cx + 0.2, 0.0, ROOF_Z + 0.64),
        (roof_len * 0.62, 1.35, 0.08),
        snow_mat,
        roof,
        bevel=0.025,
    )

    # Cold blue security beacons at the roof corners. Rear corners (X near 0) are larger.
    corners = (
        ("RL", 0.55, -HALF_W + 0.42, 0.16),
        ("RR", 0.55, HALF_W - 0.42, 0.16),
        ("FL", CAR_LEN - 0.55, -HALF_W + 0.42, 0.12),
        ("FR", CAR_LEN - 0.55, HALF_W - 0.42, 0.12),
    )
    for tag, bx, by, rad in corners:
        add_cyl(f"Beacon_RoofBase_{tag}", (bx, by, ROOF_Z + 0.62), rad + 0.05, 0.10, trim_mat, roof, verts=12)
        add_cyl(f"Beacon_Roof_{tag}", (bx, by, ROOF_Z + 0.78), rad, 0.22, beacon_mat, roof, verts=12)
        add_cyl(f"Beacon_RoofCap_{tag}", (bx, by, ROOF_Z + 0.92), rad + 0.02, 0.05, trim_mat, roof, verts=12)
    return roof


def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    """Build, GPU AO-bake, and export the Security Brig carriage GLB."""
    spec = dict(spec or {})
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    hull_color = _as_rgb(spec.get("color"), (0.13, 0.15, 0.18))
    hull_mat = make_pbr_mat("security_hull", hull_color, metallic=0.74, roughness=0.46)
    plate_mat = make_pbr_mat(
        "security_plate",
        (hull_color[0] * 0.82, hull_color[1] * 0.84, hull_color[2] * 0.88),
        metallic=0.78,
        roughness=0.42,
    )
    inner_mat = make_pbr_mat("security_inner", (0.22, 0.24, 0.27), metallic=0.18, roughness=0.76)
    trim_mat = make_pbr_mat("security_trim", (0.07, 0.09, 0.11), metallic=0.82, roughness=0.38)
    seam_mat = make_pbr_mat("security_seam", (0.20, 0.23, 0.26), metallic=0.70, roughness=0.48)
    bolt_mat = make_pbr_mat("security_bolt", (0.32, 0.35, 0.38), metallic=0.88, roughness=0.32)
    iron_mat = make_pbr_mat("security_iron", (0.16, 0.18, 0.20), metallic=0.86, roughness=0.36)
    steel_mat = make_pbr_mat("security_steel", (0.24, 0.26, 0.28), metallic=0.80, roughness=0.40)
    snow_mat = make_pbr_mat("security_snow", (0.84, 0.89, 0.93), metallic=0.02, roughness=0.92)
    frost_mat = make_pbr_mat("security_frost", (0.72, 0.80, 0.86), metallic=0.08, roughness=0.78)
    slit_glow = make_pbr_mat(
        "security_slitglow",
        (0.28, 0.46, 0.68),
        metallic=0.15,
        roughness=0.28,
        emit=(0.38, 0.64, 0.98),
        emit_strength=2.6,
    )
    beacon_mat = make_pbr_mat(
        "security_beacon",
        (0.20, 0.42, 0.85),
        metallic=0.10,
        roughness=0.22,
        emit=(0.28, 0.55, 1.0),
        emit_strength=4.5,
    )
    actuator_mat = make_pbr_mat(
        "security_actuator",
        (0.55, 0.24, 0.06),
        metallic=0.35,
        roughness=0.40,
        emit=(1.0, 0.42, 0.08),
        emit_strength=2.2,
    )

    bake_targets: List[bpy.types.Object] = []

    chassis = add_box(
        "Chassis",
        (CAR_LEN * 0.5, 0.0, 0.18),
        (CAR_LEN - 0.08, HALF_W * 1.98, 0.48),
        trim_mat,
        bevel=0.02,
    )
    bake_targets.append(chassis)
    for sgn_y in (-1.0, 1.0):
        bake_targets.append(
            add_box(
                f"IceSkirt_{sgn_y}",
                (CAR_LEN * 0.5, sgn_y * (HALF_W - 0.02), 0.02),
                (CAR_LEN - 8.4, 0.22, 0.70),
                trim_mat,
                rot=(sgn_y * 0.16, 0.0, 0.0),
                bevel=0.012,
            )
        )
        # Armored underframe sill with bolts.
        bake_targets.append(
            add_box(
                f"ChassisSill_{sgn_y}",
                (CAR_LEN * 0.5, sgn_y * (HALF_W + 0.02), LOWER_Z - 0.02),
                (CAR_LEN - 0.3, 0.12, 0.16),
                plate_mat,
                bevel=0.01,
            )
        )

    bake_targets.append(
        add_box(
            "Lower_Floor",
            (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07),
            (CAR_LEN - 0.12, HALF_W * 1.96, 0.14),
            inner_mat,
        )
    )
    bake_targets.append(
        add_box(
            "Upper_Deck",
            (CAR_LEN * 0.5, 0.0, UPPER_Z - 0.08),
            (CAR_LEN, HALF_W * 1.92, 0.16),
            inner_mat,
        )
    )

    wall_pos = build_side_wall(
        "Wall_PosZ",
        -HALF_W,
        -1.0,
        hull_mat,
        plate_mat,
        trim_mat,
        seam_mat,
        bolt_mat,
        iron_mat,
        slit_glow,
        frost_mat,
    )
    wall_neg = build_side_wall(
        "Wall_NegZ",
        HALF_W,
        1.0,
        hull_mat,
        plate_mat,
        trim_mat,
        seam_mat,
        bolt_mat,
        iron_mat,
        slit_glow,
        frost_mat,
    )
    for wall in (wall_pos, wall_neg):
        bake_targets.extend(
            [c for c in wall.children if c.type == "MESH" and "glow" not in c.name and "frost" not in c.name]
        )

    roof = build_roof(trim_mat, plate_mat, seam_mat, bolt_mat, snow_mat, frost_mat, beacon_mat)
    bake_targets.extend(
        [c for c in roof.children if c.type == "MESH" and "Beacon_Roof_" not in c.name and "Snow" not in c.name]
    )

    build_tail(hull_mat, trim_mat, plate_mat, seam_mat, bolt_mat, iron_mat, beacon_mat, frost_mat, bake_targets)
    build_front_gangway(inner_mat, trim_mat, iron_mat, bake_targets)

    # Rear bogie sits toward the armored tail (X = 0); front bogie toward the gangway (X = 18).
    bogie_rear = build_bogie("Bogie_Rear", 3.6, trim_mat, steel_mat, iron_mat, actuator_mat, bolt_mat)
    bogie_front = build_bogie("Bogie_Front", CAR_LEN - 3.6, trim_mat, steel_mat, iron_mat, actuator_mat, bolt_mat)
    for bogie in (bogie_rear, bogie_front):
        bake_targets.extend([c for c in bogie.children if c.type == "MESH" and "actuator_" not in c.name])

    # Cold interior ceiling strips. Not named Lamp_ so the runtime does not hide the brig glow,
    # and kept dim steel-blue rather than warm passenger light.
    interior_glow = make_pbr_mat(
        "security_interiorglow",
        (0.30, 0.46, 0.62),
        metallic=0.05,
        roughness=0.35,
        emit=(0.40, 0.66, 0.95),
        emit_strength=1.6,
    )
    for lx in (4.0, 9.0, 14.0):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"BrigStrip_{lx}_{lz}", (lx, 0.0, lz), (1.6, 0.22, 0.06), interior_glow)

    key = bpy.data.lights.new("ColdKey", "AREA")
    key.energy = 1400.0
    key.size = 7.0
    key_ob = bpy.data.objects.new("ColdKey", key)
    key_ob.location = (9.0, 0.0, 3.4)
    bpy.context.scene.collection.objects.link(key_ob)

    if bake_res > 0:
        bake_ao_lightmap_gpu(bake_targets, f"{CAR_ID}_ao", res=bake_res, samples=bake_samples)

    out_path = MODELS_3D_DIR / "carriages" / f"{CAR_ID}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    gen_tag = f"colab-cycles-{str(gpu_info['device_type']).lower()}"
    update_manifest("carriages", CAR_ID, generated_by=gen_tag, schema_version=2)
    print(f"[Security Brig] Exported {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 01 Security Brig carriage on Colab GPU")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
