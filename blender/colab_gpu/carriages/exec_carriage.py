"""Bespoke Snowpiercer-inspired Blender 4.3 Colab GPU builder for 09 · Executive (exec).

Luxury Art-Deco meets brutalist armor: tapered dark gunmetal-and-burnished-brass hull,
sculpted bronze lower valance trim, refined curved eaves, and six tall arched warm-gold
observation windows per flank framed in ornate brass mullions, with sleek low-profile
roof ribs and frosted snow trim. Heavy articulated triple-axle bogies carry glowing
faint-orange kinetic heat-actuator dampers.

Run on Google Colab GPU only (never bake Cycles locally on CPU):
  blender -b -P blender/colab_gpu/carriages/exec_carriage.py -- --bake-res 1024 --samples 96

Spatial & cutaway contract (glTF export_yup=True):
  - Length X in [0.0, 18.0] m, HALF_W = 3.55
  - LOWER_Z = 0.45, UPPER_Z = 4.05, ROOF_Z = 7.65, DECK_H = 3.60
  - Wall_PosZ (Three.js +Z) at Blender Y = -3.55; Wall_NegZ (Three.js -Z) at Blender Y = +3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at X = 0 and X = 18
  - Top-level cutaway nodes: Wall_PosZ, Wall_NegZ, Roof_Shell, Chassis, Lower_Floor, Upper_Deck
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
COLAB_DIR = SCRIPT_DIR.parent
for _p in (str(COLAB_DIR), str(SCRIPT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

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

CAR_ID = "exec"
CAR_INDEX = 8  # 09 · Executive (0-based index 8, even -> ladder hatch near the front)

CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = 3.60
DOOR_HALF_Y = 1.15
DOOR_H = 2.75

# Ladder hatch cutout (matches train3d.ts upper mezzanine hatch)
LADDER_X = (0.84 if CAR_INDEX % 2 == 0 else 0.16) * CAR_LEN
LADDER_Y = 1.92  # Three.js LADDER_Z = -1.92 -> Blender Y = +1.92
HATCH_HALF_X = 0.72

WALL_T = 0.24
WALL_OUTER = HALF_W + WALL_T * 0.5  # 3.67

ARCH_COUNT = 6
ARCH_W = 1.70
ARCH_BASE_Z = 1.72
ARCH_TOP_Z = 6.62

DEFAULT_SPEC = {"color": (0.17, 0.16, 0.14), "glow": (0.91, 0.85, 0.66), "index": CAR_INDEX}

Vec3 = Tuple[float, float, float]


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------
def add_empty(name: str, parent=None) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    if parent is not None:
        empty.parent = parent
    return empty


def add_box(name: str, loc: Vec3, size: Vec3, mat, parent=None, bevel: float = 0.0, rot: Vec3 = (0.0, 0.0, 0.0)):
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


def add_cylinder(name: str, loc: Vec3, radius: float, depth: float, mat, parent=None,
                 rot: Vec3 = (0.0, 0.0, 0.0), verts: int = 20, radius2: Optional[float] = None):
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth,
                                        location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_torus(name: str, loc: Vec3, major: float, minor: float, mat, parent=None, rot: Vec3 = (0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot,
                                     major_segments=16, minor_segments=6)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def add_mesh(name: str, verts: Sequence[Vec3], faces: Sequence[Sequence[int]], mat, parent=None,
             smooth: bool = False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.validate(verbose=False)
    mesh.update()
    # Recalculate outward normals
    import bmesh  # Blender bundled
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    mesh.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def arch_outline(cx: float, z_base: float, width: float, top_z: float, segs: int = 16) -> List[Tuple[float, float]]:
    """Closed (x, z) outline of a round-topped arch, counter-clockwise."""
    r = width * 0.5
    spring = top_z - r
    pts: List[Tuple[float, float]] = [(cx - r, z_base), (cx + r, z_base), (cx + r, spring)]
    for i in range(1, segs):
        a = math.pi * i / segs
        pts.append((cx + r * math.cos(a), spring + r * math.sin(a)))
    pts.append((cx - r, spring))
    return pts


def add_arch_prism(name: str, cx: float, y0: float, y1: float, z_base: float, width: float, top_z: float,
                   mat, parent=None, segs: int = 16):
    """Solid arched slab extruded between y0 and y1."""
    out = arch_outline(cx, z_base, width, top_z, segs)
    n = len(out)
    verts: List[Vec3] = [(x, y0, z) for x, z in out] + [(x, y1, z) for x, z in out]
    faces: List[Tuple[int, ...]] = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return add_mesh(name, verts, faces, mat, parent)


def add_arch_ring(name: str, cx: float, y0: float, y1: float, z_base: float, width: float, top_z: float,
                  border: float, mat, parent=None, segs: int = 16):
    """Arched frame band (outer arch minus inner arch), open at the bottom sill line."""
    r = width * 0.5
    spring = top_z - r
    outer: List[Tuple[float, float]] = [(cx - r - border, z_base - border), (cx - r - border, spring)]
    inner: List[Tuple[float, float]] = [(cx - r, z_base), (cx - r, spring)]
    for i in range(1, segs):
        a = math.pi - math.pi * i / segs  # from left (pi) to right (0)
        outer.append((cx + (r + border) * math.cos(a), spring + (r + border) * math.sin(a)))
        inner.append((cx + r * math.cos(a), spring + r * math.sin(a)))
    outer += [(cx + r + border, spring), (cx + r + border, z_base - border)]
    inner += [(cx + r, spring), (cx + r, z_base)]
    m = len(outer)
    verts: List[Vec3] = []
    for y in (y0, y1):
        verts += [(x, y, z) for x, z in outer]
        verts += [(x, y, z) for x, z in inner]
    # index layout per side: outer [0..m), inner [m..2m); side offset 0 or 2m
    faces: List[Tuple[int, ...]] = []
    for i in range(m - 1):
        o0, o1 = i, i + 1
        i0, i1 = m + i, m + i + 1
        # front (y0)
        faces.append((o0, o1, i1, i0))
        # back (y1)
        b = 2 * m
        faces.append((b + o0, b + i0, b + i1, b + o1))
        # outer rim
        faces.append((o0, b + o0, b + o1, o1))
        # inner rim
        faces.append((i0, i1, b + i1, b + i0))
    # end caps at the two sill feet
    b = 2 * m
    faces.append((0, m, b + m, b + 0))
    e = m - 1
    faces.append((e, b + e, b + m + e, m + e))
    return add_mesh(name, verts, faces, mat, parent)


def add_profile_extrusion(name: str, profile: Sequence[Tuple[float, float]], x0: float, x1: float,
                          mat, parent=None, smooth: bool = False, cap: bool = True):
    """Extrude a closed (y, z) profile along X from x0 to x1."""
    n = len(profile)
    verts: List[Vec3] = [(x0, y, z) for y, z in profile] + [(x1, y, z) for y, z in profile]
    faces: List[Tuple[int, ...]] = []
    if cap:
        faces.append(tuple(range(n)))
        faces.append(tuple(range(2 * n - 1, n - 1, -1)))
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, n + i, n + j, j))
    return add_mesh(name, verts, faces, mat, parent, smooth=smooth)


# ---------------------------------------------------------------------------
# Side walls: Art-Deco gunmetal + brass, tall arched observation windows
# ---------------------------------------------------------------------------
def build_side_wall(name: str, sgn: float, mats: dict) -> bpy.types.Object:
    """sgn = -1 -> Wall_PosZ (Blender Y = -3.55); sgn = +1 -> Wall_NegZ (Blender Y = +3.55)."""
    parent = add_empty(name)
    hull, trim, brass, bronze, snow, glass = (
        mats["hull"], mats["trim"], mats["brass"], mats["bronze"], mats["snow"], mats["glass"])
    yc = sgn * HALF_W
    outer = sgn * WALL_OUTER
    cx = CAR_LEN * 0.5

    def yo(d: float) -> float:
        """Y coordinate d metres outward from the outer wall skin."""
        return outer + sgn * d

    # Main armored hull skin
    add_box(f"{name}_skin", (cx, yc, (LOWER_Z - 0.10 + ROOF_Z - 0.30) * 0.5),
            (CAR_LEN, WALL_T, (ROOF_Z - 0.30) - (LOWER_Z - 0.10)), hull, parent, bevel=0.02)

    # Sculpted bronze lower valance: stepped Art-Deco band with brass pinstripes
    add_box(f"{name}_valance", (cx, yo(0.05), 1.02), (CAR_LEN, 0.12, 1.30), bronze, parent, bevel=0.03)
    add_box(f"{name}_valance_step", (cx, yo(0.09), 0.62), (CAR_LEN, 0.10, 0.30), bronze, parent, bevel=0.02)
    add_box(f"{name}_valance_pin_top", (cx, yo(0.125), 1.62), (CAR_LEN, 0.05, 0.07), brass, parent)
    add_box(f"{name}_valance_pin_bot", (cx, yo(0.125), 0.44), (CAR_LEN, 0.05, 0.05), brass, parent)
    # Valance fluting (vertical bronze ribs under each pier)
    for i in range(ARCH_COUNT * 4 + 1):
        fx = 0.25 + i * (CAR_LEN - 0.5) / (ARCH_COUNT * 4)
        add_box(f"{name}_flute_{i}", (fx, yo(0.125), 1.08), (0.05, 0.04, 0.92), brass, parent)

    # Recessed dark panel band above the valance (brutalist armor plating)
    add_box(f"{name}_armorband", (cx, yo(0.015), 1.70), (CAR_LEN, 0.03, 0.10), trim, parent)

    # Mid-deck brass belt line with deco diamond studs
    add_box(f"{name}_belt", (cx, yo(0.035), UPPER_Z - 0.10), (CAR_LEN, 0.07, 0.16), brass, parent, bevel=0.015)

    # Upper frieze: brass cornice lines beneath the curved eave
    add_box(f"{name}_frieze", (cx, yo(0.03), ROOF_Z - 0.62), (CAR_LEN, 0.06, 0.10), brass, parent)
    add_box(f"{name}_frieze2", (cx, yo(0.03), ROOF_Z - 0.84), (CAR_LEN, 0.06, 0.04), bronze, parent)

    # Refined curved eave: quarter-round shoulder rolling from wall into roof
    eave_prof: List[Tuple[float, float]] = []
    steps = 8
    r_e = 0.62
    for k in range(steps + 1):
        a = (math.pi * 0.5) * k / steps
        eave_prof.append((sgn * (HALF_W + 0.10 - r_e * (1 - math.cos(a)) * 0.55), ROOF_Z - 0.62 + r_e * math.sin(a) * 0.80))
    for k in range(steps, -1, -1):
        a = (math.pi * 0.5) * k / steps
        eave_prof.append((sgn * (HALF_W - 0.16 - r_e * (1 - math.cos(a)) * 0.55), ROOF_Z - 0.62 + r_e * math.sin(a) * 0.80))
    add_profile_extrusion(f"{name}_eave", eave_prof, 0.0, CAR_LEN, trim, parent, smooth=True)
    # Brass eave lip
    add_box(f"{name}_eave_lip", (cx, yo(0.11), ROOF_Z - 0.60), (CAR_LEN + 0.02, 0.06, 0.06), brass, parent)
    # Frosted snow trim resting on the eave shoulder
    snow_prof = [
        (sgn * (HALF_W + 0.08), ROOF_Z - 0.50),
        (sgn * (HALF_W - 0.30), ROOF_Z - 0.16),
        (sgn * (HALF_W - 0.34), ROOF_Z - 0.24),
        (sgn * (HALF_W + 0.02), ROOF_Z - 0.56),
    ]
    add_profile_extrusion(f"{name}_snowtrim", snow_prof, 0.10, CAR_LEN - 0.10, snow, parent)

    # End pilasters (tapered corner armor posts) in gunmetal with brass caps
    for ex in (0.22, CAR_LEN - 0.22):
        add_box(f"{name}_corner_{ex:.1f}", (ex, yo(0.06), (LOWER_Z + ROOF_Z) * 0.5 - 0.2),
                (0.44, 0.14, ROOF_Z - LOWER_Z - 0.30), trim, parent, bevel=0.03)
        add_box(f"{name}_cornercap_{ex:.1f}", (ex, yo(0.08), ROOF_Z - 0.95), (0.50, 0.16, 0.12), brass, parent)

    # Six grand arched observation windows
    pitch = (CAR_LEN - 1.30) / ARCH_COUNT
    for i in range(ARCH_COUNT):
        wx = 0.65 + pitch * (i + 0.5)
        tag = f"{name}_arch{i}"
        # Dark recessed reveal behind the pane
        add_arch_prism(f"{tag}_reveal", wx, yc - sgn * 0.02, yo(0.005), ARCH_BASE_Z - 0.10, ARCH_W + 0.30,
                       ARCH_TOP_Z + 0.15, trim, parent)
        # Warm-gold glowing pane (material name contains 'glass' so runtime lit-window swap applies)
        add_arch_prism(f"{tag}_glass", wx, yo(0.0), yo(0.05), ARCH_BASE_Z, ARCH_W, ARCH_TOP_Z, glass, parent)
        # Ornate brass arch frame
        add_arch_ring(f"{tag}_frame", wx, yo(0.04), yo(0.13), ARCH_BASE_Z, ARCH_W, ARCH_TOP_Z, 0.13, brass, parent)
        # Outer bronze archivolt line
        add_arch_ring(f"{tag}_archivolt", wx, yo(0.01), yo(0.06), ARCH_BASE_Z - 0.02, ARCH_W + 0.30,
                      ARCH_TOP_Z + 0.17, 0.05, bronze, parent)
        # Sill: projecting brass ledge with bronze corbels and snow lip
        add_box(f"{tag}_sill", (wx, yo(0.10), ARCH_BASE_Z - 0.08), (ARCH_W + 0.50, 0.22, 0.12), brass, parent, bevel=0.015)
        add_box(f"{tag}_sillsnow", (wx, yo(0.12), ARCH_BASE_Z - 0.005), (ARCH_W + 0.40, 0.16, 0.035), snow, parent)
        for cxs in (-1.0, 1.0):
            add_box(f"{tag}_corbel_{int(cxs)}", (wx + cxs * (ARCH_W * 0.5 + 0.10), yo(0.07), ARCH_BASE_Z - 0.28),
                    (0.14, 0.14, 0.30), bronze, parent, bevel=0.02)
        # Mullions: central vertical + two side verticals, transom at spring line, mid rail
        r = ARCH_W * 0.5
        spring = ARCH_TOP_Z - r
        pane_h = spring - ARCH_BASE_Z
        for mx, mw in ((0.0, 0.07), (-r * 0.5, 0.045), (r * 0.5, 0.045)):
            add_box(f"{tag}_mull_{mx:+.2f}", (wx + mx, yo(0.075), ARCH_BASE_Z + pane_h * 0.5),
                    (mw, 0.05, pane_h), brass, parent)
        add_box(f"{tag}_transom", (wx, yo(0.075), spring), (ARCH_W, 0.05, 0.07), brass, parent)
        add_box(f"{tag}_midrail", (wx, yo(0.07), UPPER_Z + 0.05), (ARCH_W, 0.045, 0.05), brass, parent)
        # Fanlight spokes in the arch head (Art-Deco sunburst)
        fan_r = r - 0.02
        for k, ang in enumerate((math.pi * 0.25, math.pi * 0.5, math.pi * 0.75)):
            ln = fan_r
            mxp = wx + math.cos(ang) * ln * 0.5
            mzp = spring + math.sin(ang) * ln * 0.5
            add_box(f"{tag}_spoke_{k}", (mxp, yo(0.072), mzp), (ln, 0.04, 0.04), brass, parent,
                    rot=(0.0, -ang, 0.0))
        # Keystone at the crown
        add_box(f"{tag}_keystone", (wx, yo(0.15), ARCH_TOP_Z + 0.08), (0.20, 0.08, 0.30), brass, parent, bevel=0.02)
        # Deco crest above keystone
        add_box(f"{tag}_crest", (wx, yo(0.06), ARCH_TOP_Z + 0.30), (0.46, 0.05, 0.06), bronze, parent)

        # Pier between windows: fluted brass pilaster with deco capital
        if i < ARCH_COUNT - 1:
            px = wx + pitch * 0.5
            add_box(f"{name}_pier_{i}", (px, yo(0.035), (ARCH_BASE_Z + ARCH_TOP_Z) * 0.5),
                    (0.30, 0.07, ARCH_TOP_Z - ARCH_BASE_Z + 0.30), hull, parent, bevel=0.015)
            add_box(f"{name}_pilaster_{i}", (px, yo(0.08), (ARCH_BASE_Z + spring) * 0.5),
                    (0.10, 0.05, spring - ARCH_BASE_Z), brass, parent)
            add_box(f"{name}_capital_{i}", (px, yo(0.09), spring + 0.05), (0.26, 0.07, 0.12), brass, parent, bevel=0.015)
            add_box(f"{name}_pierbase_{i}", (px, yo(0.09), ARCH_BASE_Z - 0.02), (0.26, 0.07, 0.10), bronze, parent)
    return parent


# ---------------------------------------------------------------------------
# Roof
# ---------------------------------------------------------------------------
def build_roof(mats: dict) -> bpy.types.Object:
    roof = add_empty("Roof_Shell")
    trim, brass, bronze, snow, hull = mats["trim"], mats["brass"], mats["bronze"], mats["snow"], mats["hull"]
    hw = HALF_W - 0.30
    # Gently crowned roof: low barrel profile
    prof: List[Tuple[float, float]] = []
    steps = 14
    crown = 0.34
    for k in range(steps + 1):
        y = -hw + 2 * hw * k / steps
        prof.append((y, ROOF_Z + crown * math.cos(y / hw * math.pi * 0.5) ** 0.8))
    prof += [(hw, ROOF_Z - 0.30), (-hw, ROOF_Z - 0.30)]
    add_profile_extrusion("Roof_Crown", prof, -0.06, CAR_LEN + 0.06, trim, roof, smooth=True)

    # Sleek low-profile transverse roof ribs
    rib_n = 9
    for i in range(rib_n):
        rx = 0.6 + i * (CAR_LEN - 1.2) / (rib_n - 1)
        rib_prof: List[Tuple[float, float]] = []
        for k in range(steps + 1):
            y = -hw + 2 * hw * k / steps
            rib_prof.append((y, ROOF_Z + 0.07 + crown * math.cos(y / hw * math.pi * 0.5) ** 0.8))
        for k in range(steps, -1, -1):
            y = -hw + 2 * hw * k / steps
            rib_prof.append((y, ROOF_Z - 0.02 + crown * math.cos(y / hw * math.pi * 0.5) ** 0.8))
        add_profile_extrusion(f"Roof_Rib_{i}", rib_prof, rx - 0.07, rx + 0.07, brass if i % 2 == 0 else bronze,
                              roof, smooth=True)

    # Low central spine with brass inlay
    add_box("Roof_Spine", (CAR_LEN * 0.5, 0.0, ROOF_Z + crown + 0.05), (CAR_LEN + 0.10, 1.30, 0.12), hull, roof, bevel=0.03)
    add_box("Roof_SpineInlay", (CAR_LEN * 0.5, 0.0, ROOF_Z + crown + 0.12), (CAR_LEN + 0.12, 0.18, 0.03), brass, roof)

    # Frosted snow trim: wind-packed snow strips flanking the spine
    for sgn in (-1.0, 1.0):
        add_box(f"Roof_Snow_{int(sgn)}", (CAR_LEN * 0.5, sgn * 1.55, ROOF_Z + crown * 0.86 + 0.03),
                (CAR_LEN - 0.6, 1.10, 0.07), snow, roof, bevel=0.03)
    # Roof-end brass fascia caps
    for ex in (0.02, CAR_LEN - 0.02):
        add_box(f"Roof_EndCap_{ex:.0f}", (ex, 0.0, ROOF_Z + 0.10), (0.16, hw * 2 + 0.1, 0.36), brass, roof, bevel=0.02)
    return roof


# ---------------------------------------------------------------------------
# Bulkheads with open gangway portals
# ---------------------------------------------------------------------------
def build_bulkheads(mats: dict, bake: List) -> None:
    inner, trim, brass = mats["inner"], mats["trim"], mats["brass"]
    for x_end in (0.0, CAR_LEN):
        for fz in (LOWER_Z, UPPER_Z):
            h = DECK_H - 0.05
            side_w = HALF_W - DOOR_HALF_Y
            bake.append(add_box(f"BulkL_{x_end:.0f}_{fz:.2f}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5),
                                (0.22, side_w, h), inner))
            bake.append(add_box(f"BulkR_{x_end:.0f}_{fz:.2f}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5),
                                (0.22, side_w, h), inner))
            header_h = h - DOOR_H
            bake.append(add_box(f"BulkH_{x_end:.0f}_{fz:.2f}", (x_end, 0.0, fz + DOOR_H + header_h * 0.5),
                                (0.24, DOOR_HALF_Y * 2 + 0.14, header_h), trim))
            # Ornate brass portal surround
            add_box(f"TrimL_{x_end:.0f}_{fz:.2f}", (x_end, -DOOR_HALF_Y, fz + DOOR_H * 0.5), (0.28, 0.12, DOOR_H), brass)
            add_box(f"TrimR_{x_end:.0f}_{fz:.2f}", (x_end, DOOR_HALF_Y, fz + DOOR_H * 0.5), (0.28, 0.12, DOOR_H), brass)
            add_box(f"TrimT_{x_end:.0f}_{fz:.2f}", (x_end, 0.0, fz + DOOR_H + 0.06), (0.28, DOOR_HALF_Y * 2 + 0.24, 0.12), brass)
            # Deco fan above the portal header
            add_box(f"TrimFan_{x_end:.0f}_{fz:.2f}", (x_end, 0.0, fz + DOOR_H + 0.36), (0.26, 0.90, 0.10), brass)


# ---------------------------------------------------------------------------
# Upper deck with ladder hatch cutout
# ---------------------------------------------------------------------------
def build_upper_deck(mats: dict, bake: List) -> bpy.types.Object:
    deck = add_empty("Upper_Deck")
    inner = mats["inner"]
    z = UPPER_Z - 0.08
    slab_half = HALF_W * 0.96
    lx = LADDER_X
    x0, x1 = lx - HATCH_HALF_X, lx + HATCH_HALF_X
    # Three.js z in [-2.30, -1.30] -> Blender Y in [1.30, 2.30]
    hy0, hy1 = LADDER_Y - 0.62, LADDER_Y + 0.38

    def slab(nm, xa, xb, ya, yb):
        if xb - xa < 0.01 or yb - ya < 0.01:
            return
        bake.append(add_box(nm, ((xa + xb) * 0.5, (ya + yb) * 0.5, z), (xb - xa, yb - ya, 0.16), inner, deck))

    slab("Upper_Deck_Aft", 0.0, x0, -slab_half, slab_half)
    slab("Upper_Deck_Fwd", x1, CAR_LEN, -slab_half, slab_half)
    slab("Upper_Deck_HatchPort", x0, x1, -slab_half, hy0)
    slab("Upper_Deck_HatchStarboard", x0, x1, hy1, slab_half)
    return deck


# ---------------------------------------------------------------------------
# Bogies with kinetic heat-actuator dampers
# ---------------------------------------------------------------------------
def build_bogie(name: str, bx: float, mats: dict) -> bpy.types.Object:
    bogie = add_empty(name)
    trim, brass, steel, heat = mats["trim"], mats["brass"], mats["steel"], mats["heat"]
    # Articulated bolster + central pivot
    add_box(f"{name}_Bolster", (bx, 0.0, -0.02), (1.10, 4.30, 0.36), steel, bogie, bevel=0.03)
    add_cylinder(f"{name}_Pivot", (bx, 0.0, 0.16), 0.46, 0.22, brass, bogie, verts=24)
    add_box(f"{name}_Frame", (bx, 0.0, -0.10), (4.30, 3.30, 0.22), trim, bogie, bevel=0.02)

    for side in (-1.0, 1.0):
        s = int(side)
        # Massive armored side frames with arched axle cut-outs suggested by layered plates
        add_box(f"{name}_SideFrame_{s}", (bx, side * 1.98, -0.14), (4.70, 0.26, 0.62), trim, bogie, bevel=0.03)
        add_box(f"{name}_SideFrameLower_{s}", (bx, side * 1.98, -0.50), (3.40, 0.22, 0.18), steel, bogie)
        add_box(f"{name}_DamperBar_{s}", (bx, side * 2.04, -0.02), (3.80, 0.30, 0.16), brass, bogie)
        # Primary coil springs over each axle box
        for ai, ax in enumerate((-1.25, 0.0, 1.25)):
            for k in range(4):
                add_torus(f"{name}_Spring_{s}_{ai}_{k}", (bx + ax, side * 2.12, -0.02 + k * 0.07), 0.15, 0.035,
                          steel, bogie)
            add_cylinder(f"{name}_AxleBox_{s}_{ai}", (bx + ax, side * 2.02, -0.24), 0.20, 0.30, trim, bogie,
                         rot=(math.pi / 2, 0, 0), verts=14)
        # Secondary suspension: glowing faint-orange kinetic heat-actuator dampers (angled)
        for di, dx in enumerate((-0.66, 0.66)):
            tilt = 0.42 * (1 if dx > 0 else -1)
            add_cylinder(f"{name}_HeatActuator_{s}_{di}", (bx + dx, side * 2.16, 0.02), 0.085, 0.62, heat, bogie,
                         rot=(0.0, tilt, 0.0), verts=12)
            add_cylinder(f"{name}_ActuatorSleeve_{s}_{di}", (bx + dx * 1.25, side * 2.16, -0.16), 0.12, 0.30, trim,
                         bogie, rot=(0.0, tilt, 0.0), verts=12)
        # Heat glow strip along the side-frame underside (eddy-current warmer housing)
        add_box(f"{name}_HeatStrip_{s}", (bx, side * 2.13, -0.44), (2.60, 0.05, 0.06), heat, bogie)

    # Triple axles with wide-gauge wheels (rails at |Y| = 1.62)
    for ai, ax in enumerate((-1.25, 0.0, 1.25)):
        axle = add_empty(f"{name}_Axle_{ai}", bogie)
        add_cylinder(f"{name}_AxleRod_{ai}", (bx + ax, 0.0, -0.22), 0.11, 3.55, trim, axle,
                     rot=(math.pi / 2, 0, 0), verts=10)
        for wz in (-1.62, 1.62):
            add_cylinder(f"{name}_Wheel_{ai}_{wz:+.2f}", (bx + ax, wz, -0.22), 0.56, 0.20, steel, axle,
                         rot=(math.pi / 2, 0, 0), verts=24)
            add_cylinder(f"{name}_Flange_{ai}_{wz:+.2f}", (bx + ax, wz - math.copysign(0.11, wz), -0.22), 0.62, 0.04,
                         trim, axle, rot=(math.pi / 2, 0, 0), verts=24)
            add_cylinder(f"{name}_Hub_{ai}_{wz:+.2f}", (bx + ax, wz, -0.22), 0.20, 0.28, brass, axle,
                         rot=(math.pi / 2, 0, 0), verts=10)
    # Brake rigging
    for dx in (-1.85, 1.85):
        add_box(f"{name}_BrakeBeam_{dx:+.2f}", (bx + dx, 0.0, -0.20), (0.12, 3.40, 0.14), trim, bogie)
    return bogie


# ---------------------------------------------------------------------------
# Build entry point
# ---------------------------------------------------------------------------
def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = {**DEFAULT_SPEC, **(spec or {})}
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    base = tuple(spec.get("color", DEFAULT_SPEC["color"]))
    glow = tuple(spec.get("glow", DEFAULT_SPEC["glow"]))
    gunmetal = (base[0] * 0.55 + 0.07, base[1] * 0.55 + 0.085, base[2] * 0.55 + 0.10)

    mats = {
        "hull": make_pbr_mat("exec_hull", gunmetal, metallic=0.82, roughness=0.38),
        "inner": make_pbr_mat("exec_inner", (0.39, 0.26, 0.18), metallic=0.14, roughness=0.72),
        "trim": make_pbr_mat("exec_trim", (0.09, 0.11, 0.13), metallic=0.80, roughness=0.42),
        "steel": make_pbr_mat("exec_steel", (0.30, 0.32, 0.35), metallic=0.88, roughness=0.36),
        "brass": make_pbr_mat("exec_brass", (0.80, 0.62, 0.30), metallic=0.92, roughness=0.26),
        "bronze": make_pbr_mat("exec_bronze", (0.48, 0.32, 0.17), metallic=0.86, roughness=0.38),
        "snow": make_pbr_mat("exec_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92),
        "glass": make_pbr_mat("exec_glass_amber", glow, metallic=0.10, roughness=0.12,
                              emit=glow, emit_strength=2.4, alpha=0.55),
        "heat": make_pbr_mat("exec_heat_actuator", (1.00, 0.46, 0.14), metallic=0.20, roughness=0.40,
                             emit=(1.00, 0.48, 0.16), emit_strength=2.2),
        "lamp": make_pbr_mat("exec_chandelier", glow, emit=glow, emit_strength=3.0),
    }

    bake: List[bpy.types.Object] = []

    # Armored chassis + bronze-edged ice-deflector skirts
    chassis = add_box("Chassis", (CAR_LEN * 0.5, 0.0, 0.18), (CAR_LEN - 0.08, HALF_W * 1.98, 0.48), mats["trim"], bevel=0.02)
    bake.append(chassis)
    for sgn in (-1.0, 1.0):
        bake.append(add_box(f"IceSkirt_{int(sgn)}", (CAR_LEN * 0.5, sgn * (HALF_W - 0.04), 0.06),
                            (CAR_LEN - 10.6, 0.24, 0.72), mats["trim"], rot=(sgn * 0.18, 0, 0)))
        add_box(f"Chassis_BronzeRail_{int(sgn)}", (CAR_LEN * 0.5, sgn * (HALF_W + 0.08), LOWER_Z + 0.02),
                (CAR_LEN - 0.2, 0.10, 0.10), mats["bronze"])
    # Coupler heads at both ends
    for ex in (-0.30, CAR_LEN + 0.30):
        add_box(f"Coupler_{ex:.1f}", (ex, 0.0, 0.10), (0.60, 0.50, 0.34), mats["steel"], bevel=0.03)

    # Floors
    bake.append(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07),
                        (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), mats["inner"]))
    build_upper_deck(mats, bake)

    # Side walls (cutaway parents)
    wall_pos = build_side_wall("Wall_PosZ", -1.0, mats)
    wall_neg = build_side_wall("Wall_NegZ", 1.0, mats)
    for w in (wall_pos, wall_neg):
        bake.extend([c for c in w.children if c.type == "MESH" and "glass" not in c.name])

    # Roof
    roof = build_roof(mats)
    bake.extend([c for c in roof.children if c.type == "MESH"])

    # Bulkheads with open 2.30 m gangways on both decks at both ends
    build_bulkheads(mats, bake)

    # Chandelier-style ceiling lamps (runtime hides Lamp_* and drives its own lamp mats)
    for lx in (3.5, 9.0, 14.2):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.30):
            add_cylinder(f"Lamp_{lx}_{lz:.2f}", (lx, 0.0, lz), 0.34, 0.08, mats["lamp"], verts=16)
            add_torus(f"Lamp_{lx}_{lz:.2f}_ring", (lx, 0.0, lz - 0.02), 0.40, 0.035, mats["brass"])

    # Heavy articulated bogies
    bf = build_bogie("Bogie_Front", CAR_LEN - 3.6, mats)
    br = build_bogie("Bogie_Rear", 3.6, mats)
    for b in (bf, br):
        for ob in bpy.data.objects:
            p = ob.parent
            while p is not None and p is not b:
                p = p.parent
            if p is b and ob.type == "MESH" and "Heat" not in ob.name:
                bake.append(ob)

    # Warm interior key light for AO bake depth
    ld = bpy.data.lights.new("WarmKey", "AREA")
    ld.energy = 1600.0
    ld.size = 7.0
    ld.color = (1.0, 0.86, 0.64)
    lo = bpy.data.objects.new("WarmKey", ld)
    lo.location = (9.0, 0.0, 3.1)
    bpy.context.scene.collection.objects.link(lo)

    if bake_res > 0:
        bake_ao_lightmap_gpu(bake, f"{CAR_ID}_ao", res=bake_res, samples=bake_samples)

    out_path = MODELS_3D_DIR / "carriages" / f"{CAR_ID}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    gen_tag = f"colab-cycles-{str(gpu_info['device_type']).lower()}"
    update_manifest("carriages", CAR_ID, generated_by=gen_tag, schema_version=2)
    print(f"[Carriage v2] 09 Executive bespoke GLB -> {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 09 Executive carriage (Colab GPU)")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
