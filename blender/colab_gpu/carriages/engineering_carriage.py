"""Headless Blender 4.3 Cycles GPU builder for the bespoke Snowpiercer carriage
04 · Engineering (engineering) of The Last Meridian.

Heavy riveted workshop / power-distribution hull: exposed brass-and-steel power
conduits, transformer ribs with cooling fins, louvered cooling vents, armored
recessed amber workshop portholes on both decks, external maintenance catwalks,
roof exhaust manifolds and glowing amber power-bus indicators. Visually bridges
the residential/rear cars and the heavy industrial/tanker cars ahead.

Usage on Google Colab GPU (never bake Cycles locally on CPU):
  blender -b -P blender/colab_gpu/carriages/engineering_carriage.py -- --samples 96 --bake-res 1024

Spatial & cutaway contract (glTF export_yup=True, matches build_3d_carriages.py v2):
  - Length X in [0.0, 18.0] m, walls at |Y| = 3.55 m
  - Lower deck floor top Z=0.45, upper mezzanine top Z=4.05, roof Z=7.65
  - Wall_PosZ (Three.js +Z) at Blender Y=-3.55, Wall_NegZ (Three.js -Z) at Blender Y=+3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at BOTH ends
  - Top-level nodes: Chassis, Lower_Floor, Upper_Deck, Wall_PosZ, Wall_NegZ, Roof_Shell,
    Bogie_Front, Bogie_Rear
  - Material names carry the runtime tint keys: hull / inner / trim / snow / brass / glass
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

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

CAR_ID = "engineering"
CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60 m
DOOR_HALF_Y = 1.15
DOOR_H = 2.75
WALL_T = 0.24

DEFAULT_SPEC: Dict[str, object] = {
    "color": (0.17, 0.18, 0.20),
    "glow": (1.00, 0.82, 0.54),
    "index": 3,
}

# Vertical bands of the side hull (z0, z1)
SKIRT_Z = (LOWER_Z, 1.55)
LOWER_WIN_Z = (1.55, 3.15)
BELT_Z = (3.15, UPPER_Z + 0.95)  # 3.15 .. 5.00
UPPER_WIN_Z = (UPPER_Z + 0.95, UPPER_Z + 2.55)  # 5.00 .. 6.60
TOP_Z = (UPPER_Z + 2.55, ROOF_Z - 0.55)  # 6.60 .. 7.10

LOWER_PORT_Z = 0.5 * (LOWER_WIN_Z[0] + LOWER_WIN_Z[1])  # 2.35
UPPER_PORT_Z = 0.5 * (UPPER_WIN_Z[0] + UPPER_WIN_Z[1])  # 5.80
PORT_R = 0.52

# Transformer rib centers and porthole centers along X
RIB_XS = (0.45, 3.45, 6.45, 9.45, 12.45, 15.45, 17.55)
PORT_XS = (1.95, 4.95, 7.95, 10.95, 13.95, 16.50)
VENT_XS = (4.95, 10.95)


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def _finish(ob: bpy.types.Object, name: str, mat: Optional[bpy.types.Material], parent) -> bpy.types.Object:
    ob.name = name
    if mat is not None:
        ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
        # Keep world placement when the parent empty is offset (bogie roots sit at bx)
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def add_box(name: str, loc: tuple, size: tuple, mat, parent=None, bevel: float = 0.0, rot: tuple = (0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(ob, name, mat, parent)


def add_cyl(name: str, loc: tuple, radius: float, depth: float, mat, parent=None,
            rot: tuple = (0.0, 0.0, 0.0), verts: int = 16, radius2: Optional[float] = None):
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth,
                                        location=loc, rotation=rot)
    return _finish(bpy.context.active_object, name, mat, parent)


def add_torus(name: str, loc: tuple, major: float, minor: float, mat, parent=None,
              rot: tuple = (0.0, 0.0, 0.0), major_seg: int = 20, minor_seg: int = 8):
    bpy.ops.mesh.primitive_torus_add(location=loc, rotation=rot, major_radius=major, minor_radius=minor,
                                     major_segments=major_seg, minor_segments=minor_seg)
    return _finish(bpy.context.active_object, name, mat, parent)


def add_empty(name: str, loc: tuple = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.location = loc
    bpy.context.scene.collection.objects.link(empty)
    return empty


def add_mesh(name: str, verts: Sequence[tuple], faces: Sequence[Sequence[int]], mat, parent=None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return _finish(ob, name, mat, parent)


def add_y_prism(name: str, profile_xz: Sequence[tuple], y0: float, y1: float, mat, parent=None) -> bpy.types.Object:
    """Extrude a convex polygon in the XZ plane along Y (used for chamfered armor)."""
    n = len(profile_xz)
    verts = [(x, y0, z) for x, z in profile_xz] + [(x, y1, z) for x, z in profile_xz]
    faces: List[Sequence[int]] = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    ob = add_mesh(name, verts, faces, mat, parent)
    # Make normals consistent/outward
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


# ---------------------------------------------------------------------------
# Side wall (one separable cutaway node per side)
# ---------------------------------------------------------------------------

def build_side_wall(name: str, sgn: float, mats: Dict[str, bpy.types.Material], bake_targets: List[bpy.types.Object]) -> bpy.types.Object:
    """Build one flank. sgn=-1 -> Wall_PosZ at Y=-HALF_W, sgn=+1 -> Wall_NegZ at Y=+HALF_W."""
    parent = add_empty(name)
    y_wall = sgn * HALF_W
    hull, trim, brass, steel = mats["hull"], mats["trim"], mats["brass"], mats["steel"]
    plate, glass, glow, heat = mats["plate"], mats["glass"], mats["glow"], mats["heat"]
    cx = CAR_LEN * 0.5

    def yo(d: float) -> float:
        """Y coordinate d metres outward from the wall centre plane."""
        return y_wall + sgn * d

    def solid(nm: str, x: float, d: float, z: float, size: tuple, mat, bevel: float = 0.0, rot=(0.0, 0.0, 0.0)):
        ob = add_box(f"{name}_{nm}", (x, yo(d), z), size, mat, parent, bevel=bevel, rot=rot)
        bake_targets.append(ob)
        return ob

    # --- Hull plating bands -------------------------------------------------
    solid("skirt", cx, 0.0, 0.5 * (SKIRT_Z[0] + SKIRT_Z[1]), (CAR_LEN, WALL_T, SKIRT_Z[1] - SKIRT_Z[0]), hull, 0.02)
    solid("lower_winband", cx, 0.0, LOWER_PORT_Z, (CAR_LEN, WALL_T, LOWER_WIN_Z[1] - LOWER_WIN_Z[0]), plate)
    solid("belt", cx, 0.0, 0.5 * (BELT_Z[0] + BELT_Z[1]), (CAR_LEN, WALL_T + 0.02, BELT_Z[1] - BELT_Z[0]), hull, 0.02)
    solid("upper_winband", cx, 0.0, UPPER_PORT_Z, (CAR_LEN, WALL_T, UPPER_WIN_Z[1] - UPPER_WIN_Z[0]), plate)
    solid("top", cx, 0.0, 0.5 * (TOP_Z[0] + TOP_Z[1]), (CAR_LEN, WALL_T, TOP_Z[1] - TOP_Z[0]), hull, 0.02)

    # Chamfered armored eave (tumblehome) rising to the roof edge
    eave_tilt = -sgn * math.atan2(0.40, 0.62)
    solid("eave", cx, -0.20, ROOF_Z - 0.28, (CAR_LEN + 0.02, 0.24, 0.74), trim, 0.02, (eave_tilt, 0.0, 0.0))

    # Horizontal seam strips + brass pinstripe along the belt
    for i, z in enumerate((SKIRT_Z[1], LOWER_WIN_Z[1], BELT_Z[1], UPPER_WIN_Z[1])):
        solid(f"seam_{i}", cx, 0.13, z, (CAR_LEN + 0.02, 0.05, 0.07), trim)
    solid("pinstripe", cx, 0.15, UPPER_Z + 0.10, (CAR_LEN + 0.04, 0.05, 0.10), brass)

    # --- Transformer ribs with cooling fins ---------------------------------
    rib_h = TOP_Z[1] - LOWER_Z
    for i, rx in enumerate(RIB_XS):
        solid(f"rib_{i}", rx, 0.10, LOWER_Z + rib_h * 0.5, (0.46, 0.34, rib_h), trim, 0.02)
        solid(f"ribeave_{i}", rx, -0.18, ROOF_Z - 0.28, (0.46, 0.34, 0.80), trim, 0.02, (eave_tilt, 0.0, 0.0))
        # Cooling fins across the belt section of each transformer rib
        for k in range(5):
            fz = BELT_Z[0] + 0.22 + k * 0.34
            solid(f"ribfin_{i}_{k}", rx, 0.30, fz, (0.62, 0.10, 0.06), steel)
        # Rib cap bolts
        for bz in (LOWER_Z + 0.25, TOP_Z[1] - 0.25):
            ob = add_cyl(f"{name}_ribbolt_{i}_{bz:.1f}", (rx, yo(0.29), bz), 0.06, 0.05, brass, parent,
                         rot=(math.pi / 2, 0.0, 0.0), verts=8)
            bake_targets.append(ob)

    # --- Rivet rows -----------------------------------------------------------
    rivet_xs = [0.25 + 0.5 * k for k in range(36)]
    for r_i, rz in enumerate((0.62, 1.40, 3.30, 4.86, 6.98)):
        for k, rx in enumerate(rivet_xs):
            if any(abs(rx - bx) < 0.30 for bx in RIB_XS):
                continue
            add_cyl(f"{name}_rivet_{r_i}_{k}", (rx, yo(0.135), rz), 0.045, 0.05, steel, parent,
                    rot=(math.pi / 2, 0.0, 0.0), verts=6)

    # --- Armored recessed amber workshop portholes on both decks -------------
    for deck, pz in (("lo", LOWER_PORT_Z), ("up", UPPER_PORT_Z)):
        for i, px in enumerate(PORT_XS):
            tag = f"{deck}_{i}"
            # Armored backing plate bolted to the hull
            solid(f"portplate_{tag}", px, 0.14, pz, (1.46, 0.05, 1.46), trim, 0.015)
            # Deep collar: glass sits back inside it -> recessed look
            add_torus(f"{name}_portring_{tag}", (px, yo(0.25), pz), PORT_R + 0.09, 0.10, trim, parent,
                      rot=(math.pi / 2, 0.0, 0.0), major_seg=24, minor_seg=8)
            add_torus(f"{name}_portcollar_{tag}", (px, yo(0.19), pz), PORT_R + 0.17, 0.07, steel, parent,
                      rot=(math.pi / 2, 0.0, 0.0), major_seg=24, minor_seg=6)
            # Amber workshop glow behind the glass, then the glass pane
            add_cyl(f"{name}_portglow_{tag}", (px, yo(0.125), pz), PORT_R - 0.02, 0.02, glow, parent,
                    rot=(math.pi / 2, 0.0, 0.0), verts=24)
            add_cyl(f"{name}_portglass_{tag}", (px, yo(0.17), pz), PORT_R, 0.03, glass, parent,
                    rot=(math.pi / 2, 0.0, 0.0), verts=24)
            # Cross armor bars over the porthole
            solid(f"portbar_v_{tag}", px, 0.30, pz, (0.06, 0.05, PORT_R * 2 + 0.1), trim)
            solid(f"portbar_h_{tag}", px, 0.30, pz, (PORT_R * 2 + 0.1, 0.05, 0.06), trim)
            # Collar bolts
            for b in range(6):
                a = b * math.pi / 3 + math.pi / 6
                add_cyl(f"{name}_portbolt_{tag}_{b}",
                        (px + math.cos(a) * (PORT_R + 0.26), yo(0.17), pz + math.sin(a) * (PORT_R + 0.26)),
                        0.035, 0.04, brass, parent, rot=(math.pi / 2, 0.0, 0.0), verts=6)

    # --- Louvered cooling vents along the belt -------------------------------
    belt_mid = 0.5 * (BELT_Z[0] + BELT_Z[1])
    for i, vx in enumerate(VENT_XS):
        solid(f"ventframe_{i}", vx, 0.15, belt_mid, (1.70, 0.08, 1.30), trim, 0.015)
        solid(f"ventback_{i}", vx, 0.13, belt_mid, (1.52, 0.04, 1.14), mats["dark"])
        for k in range(6):
            lz = belt_mid - 0.48 + k * 0.19
            solid(f"louver_{i}_{k}", vx, 0.20, lz, (1.50, 0.12, 0.05), steel, rot=(sgn * 0.55, 0.0, 0.0))

    # --- Exposed brass-and-steel power conduits ------------------------------
    conduit_runs = (
        ("steel_lo", 1.66, 0.30, 0.11, steel),
        ("brass_belt", 3.36, 0.34, 0.09, brass),
        ("steel_belt", 4.80, 0.34, 0.12, steel),
        ("brass_top", 6.80, 0.28, 0.08, brass),
    )
    for cname, cz, cd, cr, cmat in conduit_runs:
        ob = add_cyl(f"{name}_conduit_{cname}", (cx, yo(cd), cz), cr, CAR_LEN - 0.1, cmat, parent,
                     rot=(0.0, math.pi / 2, 0.0), verts=12)
        bake_targets.append(ob)
        # Clamps / saddles
        for k, sx in enumerate((1.2, 5.0, 8.0, 11.0, 14.0, 16.9)):
            add_torus(f"{name}_clamp_{cname}_{k}", (sx, yo(cd), cz), cr + 0.025, 0.03, trim, parent,
                      rot=(0.0, math.pi / 2, 0.0), major_seg=12, minor_seg=6)
        # Junction boxes where conduits meet transformer ribs
        for k, jx in enumerate((3.45, 9.45, 15.45)):
            solid(f"junction_{cname}_{k}", jx, cd + 0.02, cz, (0.42, 0.30, cr * 2 + 0.22), trim, 0.015)

    # Vertical conduit risers linking the runs at two transformer ribs
    for k, rx in enumerate((6.45, 12.45)):
        ob = add_cyl(f"{name}_riser_{k}", (rx + 0.42, yo(0.32), 0.5 * (1.66 + 6.80)), 0.07, 6.80 - 1.66, brass,
                     parent, verts=10)
        bake_targets.append(ob)
        for cz in (1.66, 3.36, 4.80, 6.80):
            add_cyl(f"{name}_elbow_{k}_{cz:.1f}", (rx + 0.42, yo(0.32), cz), 0.11, 0.16, trim, parent, verts=10)

    # --- Glowing amber power-bus indicators ----------------------------------
    for i, ix in enumerate((2.0, 5.0, 8.0, 11.0, 14.0, 17.0)):
        add_box(f"{name}_busindicator_{i}", (ix, yo(0.47), 4.80), (0.26, 0.06, 0.10), mats["bus"], parent)
    add_box(f"{name}_busbar", (cx, yo(0.44), 4.62), (CAR_LEN - 0.6, 0.03, 0.04), heat, parent)

    # --- External maintenance catwalk + railings (lower flank) ---------------
    walk_z = 0.78  # low enough that the top rail (walk_z + 0.80) stays below the lower portholes
    solid("catwalk", cx, 0.52, walk_z, (CAR_LEN - 0.3, 0.62, 0.07), mats["grate"], 0.01)
    for k in range(9):
        bx = 0.6 + k * 2.1
        solid(f"catwalk_bracket_{k}", bx, 0.40, walk_z - 0.26, (0.08, 0.56, 0.46), trim,
              rot=(sgn * 0.0, 0.0, 0.0))
    rail_d = 0.80
    for rz in (walk_z + 0.42, walk_z + 0.80):
        ob = add_cyl(f"{name}_catrail_{rz:.2f}", (cx, yo(rail_d), rz), 0.035, CAR_LEN - 0.3, steel, parent,
                     rot=(0.0, math.pi / 2, 0.0), verts=8)
        bake_targets.append(ob)
    for k in range(13):
        px = 0.3 + k * 1.45
        add_cyl(f"{name}_catpost_{k}", (px, yo(rail_d), walk_z + 0.42), 0.035, 0.84, trim, parent, verts=8)
    # Short upper maintenance ledge under the top conduit (inspection step)
    solid("upper_ledge", cx, 0.30, 6.62, (CAR_LEN - 0.4, 0.30, 0.05), mats["grate"])

    return parent


# ---------------------------------------------------------------------------
# Bogies
# ---------------------------------------------------------------------------

def build_bogie(name: str, bx: float, mats: Dict[str, bpy.types.Material], bake_targets: List[bpy.types.Object]) -> bpy.types.Object:
    # Root stays at the origin so children keep their world placement; parts are built around bx.
    parent = add_empty(name)
    trim, steel, brass, heat = mats["trim"], mats["steel"], mats["brass"], mats["heat"]

    def part(ob):
        bake_targets.append(ob)
        return ob

    # Bolster + pivot
    part(add_box(f"{name}_bolster", (bx, 0.0, -0.02), (1.10, 4.30, 0.36), trim, parent, bevel=0.02))
    part(add_cyl(f"{name}_pivot", (bx, 0.0, 0.20), 0.42, 0.16, steel, parent, verts=16))

    for s_i, sgn in enumerate((-1.0, 1.0)):
        fy = sgn * 2.02
        # Articulated side frame with dropped axle pedestals
        part(add_box(f"{name}_sideframe_{s_i}", (bx, fy, -0.10), (4.70, 0.26, 0.50), trim, parent, bevel=0.02))
        part(add_box(f"{name}_equalizer_{s_i}", (bx, sgn * 2.10, -0.46), (3.60, 0.14, 0.16), steel, parent))
        for k, ax in enumerate((-1.30, 0.0, 1.30)):
            part(add_box(f"{name}_pedestal_{s_i}_{k}", (bx + ax, fy, -0.42), (0.46, 0.28, 0.50), trim, parent))
        # Primary coil springs over each axle box
        for k, ax in enumerate((-1.30, 0.0, 1.30)):
            for c in range(4):
                add_torus(f"{name}_spring_{s_i}_{k}_{c}", (bx + ax, sgn * 2.16, -0.02 + c * 0.075),
                          0.15, 0.035, steel, parent, major_seg=12, minor_seg=6)
        # Secondary suspension springs beside the bolster
        for k, ax in enumerate((-0.42, 0.42)):
            for c in range(4):
                add_torus(f"{name}_secspring_{s_i}_{k}_{c}", (bx + ax, sgn * 1.70, 0.02 + c * 0.07),
                          0.19, 0.04, steel, parent, major_seg=12, minor_seg=6)
        # Kinetic heat-actuator dampers: inclined hydraulic rams glowing faint orange
        for k, ax in enumerate((-0.70, 0.70)):
            tilt = 0.42 if ax > 0 else -0.42
            ob = add_cyl(f"{name}_heatactuator_{s_i}_{k}", (bx + ax, sgn * 2.24, -0.02), 0.10, 0.78, heat, parent,
                         rot=(0.0, tilt, 0.0), verts=12)
            add_cyl(f"{name}_actuatorrod_{s_i}_{k}", (bx + ax * 1.55, sgn * 2.24, -0.40), 0.05, 0.36, brass, parent,
                    rot=(0.0, tilt, 0.0), verts=8)
            # Heat fins around the actuator body
            for f in range(3):
                add_torus(f"{name}_actuatorfin_{s_i}_{k}_{f}",
                          (bx + ax - math.sin(tilt) * (-0.2 + f * 0.2), sgn * 2.24, -0.02 + math.cos(tilt) * (-0.2 + f * 0.2)),
                          0.125, 0.022, heat, parent, rot=(0.0, tilt, 0.0), major_seg=12, minor_seg=6)
        # Heat collector shoe / bus bar under the side frame, tying actuators to the axle boxes
        add_box(f"{name}_heatbus_{s_i}", (bx, sgn * 2.22, -0.62), (3.20, 0.08, 0.06), heat, parent)

    # Three axles with wide-gauge wheels (rail gauge half-width 1.62 m)
    for k, ax in enumerate((-1.30, 0.0, 1.30)):
        axle_z = -0.22
        part(add_cyl(f"{name}_axle_{k}", (bx + ax, 0.0, axle_z), 0.11, 3.70, steel, parent,
                     rot=(math.pi / 2, 0.0, 0.0), verts=10))
        for w_i, wy in enumerate((-1.62, 1.62)):
            part(add_cyl(f"{name}_wheel_{k}_{w_i}", (bx + ax, wy, axle_z), 0.56, 0.20, mats["wheel"], parent,
                         rot=(math.pi / 2, 0.0, 0.0), verts=24))
            add_cyl(f"{name}_flange_{k}_{w_i}", (bx + ax, wy - math.copysign(0.11, wy), axle_z), 0.62, 0.04,
                    steel, parent, rot=(math.pi / 2, 0.0, 0.0), verts=24)
            add_cyl(f"{name}_hub_{k}_{w_i}", (bx + ax, wy + math.copysign(0.12, wy), axle_z), 0.20, 0.10,
                    brass, parent, rot=(math.pi / 2, 0.0, 0.0), verts=10)
        # Axle-mounted generator housing (kinetic -> heat/electric conversion)
        part(add_cyl(f"{name}_axlegen_{k}", (bx + ax, 0.95, axle_z), 0.26, 0.50, trim, parent,
                     rot=(math.pi / 2, 0.0, 0.0), verts=14))

    # Sand boxes / brake cylinders on the bogie ends
    for k, ex in enumerate((-2.15, 2.15)):
        part(add_box(f"{name}_brake_{k}", (bx + ex, 0.0, -0.05), (0.36, 1.20, 0.40), trim, parent, bevel=0.02))
    return parent


# ---------------------------------------------------------------------------
# Carriage assembly
# ---------------------------------------------------------------------------

def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = dict(spec or {})
    color = tuple(spec.get("color", DEFAULT_SPEC["color"]))
    glow_col = tuple(spec.get("glow", DEFAULT_SPEC["glow"]))

    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    mats: Dict[str, bpy.types.Material] = {
        "hull": make_pbr_mat(f"{CAR_ID}_hull", color, metallic=0.70, roughness=0.50),
        "plate": make_pbr_mat(f"{CAR_ID}_hull_plate", tuple(min(1.0, c * 1.18 + 0.02) for c in color[:3]),
                              metallic=0.66, roughness=0.56),
        "inner": make_pbr_mat(f"{CAR_ID}_inner", (0.28, 0.23, 0.19), metallic=0.14, roughness=0.78),
        "trim": make_pbr_mat(f"{CAR_ID}_trim", (0.10, 0.13, 0.16), metallic=0.78, roughness=0.40),
        "dark": make_pbr_mat(f"{CAR_ID}_vent_dark", (0.03, 0.035, 0.04), metallic=0.40, roughness=0.80),
        "steel": make_pbr_mat(f"{CAR_ID}_steel", (0.42, 0.45, 0.48), metallic=0.88, roughness=0.32),
        "brass": make_pbr_mat(f"{CAR_ID}_brass", (0.78, 0.60, 0.28), metallic=0.88, roughness=0.30),
        "snow": make_pbr_mat(f"{CAR_ID}_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92),
        "grate": make_pbr_mat(f"{CAR_ID}_catwalk_grate", (0.16, 0.17, 0.18), metallic=0.70, roughness=0.62),
        "wheel": make_pbr_mat(f"{CAR_ID}_wheel_steel", (0.22, 0.23, 0.25), metallic=0.85, roughness=0.38),
        "glass": make_pbr_mat(f"{CAR_ID}_amber_porthole_glass", (0.95, 0.72, 0.40), metallic=0.10, roughness=0.12, alpha=0.55),
        "glow": make_pbr_mat(f"{CAR_ID}_glow", glow_col, emit=glow_col, emit_strength=3.0),
        "bus": make_pbr_mat(f"{CAR_ID}_bus_glow", (1.00, 0.70, 0.28), emit=(1.00, 0.66, 0.22), emit_strength=4.0),
        "heat": make_pbr_mat(f"{CAR_ID}_heat_actuator", (0.95, 0.45, 0.16), emit=(1.00, 0.42, 0.12), emit_strength=2.5),
    }
    hull, inner, trim, brass = mats["hull"], mats["inner"], mats["trim"], mats["brass"]
    steel, snow, glow = mats["steel"], mats["snow"], mats["glow"]

    bake_targets: List[bpy.types.Object] = []
    cx = CAR_LEN * 0.5

    # Armored chassis + ice-deflector skirts
    bake_targets.append(add_box("Chassis", (cx, 0.0, 0.18), (CAR_LEN - 0.08, HALF_W * 1.98, 0.48), trim, bevel=0.02))
    for sgn in (-1.0, 1.0):
        bake_targets.append(add_box(f"IceSkirt_{'N' if sgn > 0 else 'P'}", (cx, sgn * (HALF_W - 0.04), 0.06),
                                    (CAR_LEN - 10.6, 0.24, 0.72), trim, rot=(sgn * 0.18, 0.0, 0.0)))
        for ex in (0.85, CAR_LEN - 0.85):
            bake_targets.append(add_box(f"SkirtApron_{'N' if sgn > 0 else 'P'}_{ex:.1f}", (ex, sgn * (HALF_W - 0.06), 0.10),
                                        (1.65, 0.22, 0.64), trim, rot=(sgn * 0.16, 0.0, 0.0)))
    # Underframe equipment: battery / capacitor banks feeding the power-distribution workshop
    for k, ux in enumerate((7.4, 9.0, 10.6)):
        bake_targets.append(add_box(f"Underframe_PowerBank_{k}", (ux, 0.0, -0.30), (1.30, 2.40, 0.62), trim, bevel=0.02))
        add_box(f"Underframe_PowerBankGlow_{k}", (ux, -1.22, -0.30), (0.60, 0.03, 0.08), mats["bus"])
        add_box(f"Underframe_PowerBankGlowN_{k}", (ux, 1.22, -0.30), (0.60, 0.03, 0.08), mats["bus"])

    # Floors (top surfaces at LOWER_Z and UPPER_Z)
    bake_targets.append(add_box("Lower_Floor", (cx, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), inner))
    bake_targets.append(add_box("Upper_Deck", (cx, 0.0, UPPER_Z - 0.08), (CAR_LEN, HALF_W * 1.92, 0.16), inner))

    # Separable side walls
    build_side_wall("Wall_PosZ", -1.0, mats, bake_targets)
    build_side_wall("Wall_NegZ", 1.0, mats, bake_targets)

    # Roof shell: armored slab, dorsal spine, snow, exhaust manifolds
    roof = add_empty("Roof_Shell")
    roof_len = CAR_LEN + 0.16
    crown_w = (HALF_W - 0.36) * 2.0
    add_box("Roof_Slab", (cx, 0.0, ROOF_Z + 0.12), (roof_len, crown_w, 0.28), trim, roof, bevel=0.04)
    add_box("Roof_Spine", (cx, 0.0, ROOF_Z + 0.46), (roof_len + 0.08, 1.70, 0.50), mats["plate"], roof, bevel=0.03)
    for sgn in (-1.0, 1.0):
        add_box(f"Roof_Snow_{'N' if sgn > 0 else 'P'}", (cx, sgn * (HALF_W - 1.30), ROOF_Z + 0.30),
                (roof_len * 0.92, 1.30, 0.12), snow, roof, bevel=0.03)
        # Longitudinal exhaust manifold header pipes along the roof shoulders
        add_cyl(f"Roof_ExhaustManifold_{'N' if sgn > 0 else 'P'}", (cx, sgn * 1.55, ROOF_Z + 0.62), 0.22,
                roof_len - 0.6, steel, roof, rot=(0.0, math.pi / 2, 0.0), verts=14)
        for k, sx in enumerate((1.6, 5.2, 9.0, 12.8, 16.4)):
            add_torus(f"Roof_ManifoldClamp_{'N' if sgn > 0 else 'P'}_{k}", (sx, sgn * 1.55, ROOF_Z + 0.62), 0.25, 0.04,
                      trim, roof, rot=(0.0, math.pi / 2, 0.0), major_seg=14, minor_seg=6)
        # Transverse branch pipes from spine to manifold
        for k, sx in enumerate((3.4, 9.0, 14.6)):
            add_cyl(f"Roof_ExhaustBranch_{'N' if sgn > 0 else 'P'}_{k}", (sx, sgn * 0.78, ROOF_Z + 0.66), 0.12,
                    1.55, brass, roof, rot=(math.pi / 2, 0.0, 0.0), verts=10)
    # Vertical exhaust stacks with rain caps, rising from the dorsal spine
    for k, sx in enumerate((3.4, 9.0, 14.6)):
        add_cyl(f"Roof_ExhaustStack_{k}", (sx, 0.0, ROOF_Z + 1.05), 0.30, 0.80, trim, roof, verts=16)
        add_cyl(f"Roof_ExhaustStackRim_{k}", (sx, 0.0, ROOF_Z + 1.46), 0.36, 0.08, steel, roof, verts=16)
        add_cyl(f"Roof_ExhaustCap_{k}", (sx, 0.0, ROOF_Z + 1.66), 0.46, 0.16, trim, roof, verts=16, radius2=0.10)
        add_cyl(f"Roof_ExhaustGlow_{k}", (sx, 0.0, ROOF_Z + 1.50), 0.24, 0.03, mats["heat"], roof, verts=16)
    # Roof transformer radiator banks with fins
    for k, sx in enumerate((6.2, 11.8)):
        add_box(f"Roof_Radiator_{k}", (sx, 0.0, ROOF_Z + 0.92), (1.60, 1.30, 0.44), trim, roof, bevel=0.02)
        for f in range(7):
            add_box(f"Roof_RadiatorFin_{k}_{f}", (sx - 0.66 + f * 0.22, 0.0, ROOF_Z + 1.17), (0.05, 1.36, 0.10), steel, roof)
    # Roof power-bus indicators
    for k, sx in enumerate((2.0, 5.0, 8.0, 11.0, 14.0, 17.0)):
        for sgn in (-1.0, 1.0):
            add_box(f"Roof_BusIndicator_{k}_{'N' if sgn > 0 else 'P'}", (sx, sgn * 0.92, ROOF_Z + 0.72),
                    (0.30, 0.08, 0.08), mats["bus"], roof)
    bake_targets.extend([c for c in roof.children if c.type == "MESH"])

    # Double-deck end bulkheads with open 2.30 m gangway portals (Y in [-1.15, +1.15])
    for x_end in (0.0, CAR_LEN):
        inward = 1.0 if x_end == 0.0 else -1.0
        for fz in (LOWER_Z, UPPER_Z):
            h = DECK_H - 0.05
            side_w = HALF_W - DOOR_HALF_Y
            bake_targets.append(add_box(f"BulkL_{x_end}_{fz}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5),
                                        (0.22, side_w, h), inner))
            bake_targets.append(add_box(f"BulkR_{x_end}_{fz}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5),
                                        (0.22, side_w, h), inner))
            header_h = h - DOOR_H
            bake_targets.append(add_box(f"BulkH_{x_end}_{fz}", (x_end, 0.0, fz + DOOR_H + header_h * 0.5),
                                        (0.24, DOOR_HALF_Y * 2 + 0.14, header_h), trim))
            add_box(f"TrimL_{x_end}_{fz}", (x_end, -DOOR_HALF_Y, fz + DOOR_H * 0.5), (0.28, 0.12, DOOR_H), brass)
            add_box(f"TrimR_{x_end}_{fz}", (x_end, DOOR_HALF_Y, fz + DOOR_H * 0.5), (0.28, 0.12, DOOR_H), brass)
            # Armored portal surround on the outer face
            xo = x_end - inward * 0.14
            add_box(f"PortalHead_{x_end}_{fz}", (xo, 0.0, fz + DOOR_H + 0.10), (0.08, DOOR_HALF_Y * 2 + 0.50, 0.20), trim)
        # Coupler gear below the floor line (clear of the gangway opening)
        add_box(f"Coupler_{x_end}", (x_end - inward * 0.10, 0.0, 0.05), (0.70, 0.46, 0.34), steel, bevel=0.02)
        # Cable jumper sockets flanking the portals (power distribution between cars)
        for sgn in (-1.0, 1.0):
            for jz in (2.20, 5.60):
                add_cyl(f"JumperSocket_{x_end}_{'N' if sgn > 0 else 'P'}_{jz:.1f}",
                        (x_end - inward * 0.16, sgn * 2.35, jz), 0.16, 0.12, brass, None,
                        rot=(0.0, math.pi / 2, 0.0), verts=12)

    # Ceiling lamp strips (hidden at runtime by the Lamp_ name prefix)
    for lx in (3.5, 9.0, 14.2):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.09), glow)

    # Interior workshop dressing kept against the side walls / ceiling, clear of the central aisle
    # and of the gangway portals: overhead cable trays and a power-bus duct.
    for sgn in (-1.0, 1.0):
        for z_tray in (UPPER_Z - 0.30, ROOF_Z - 0.30):
            add_box(f"CableTray_{'N' if sgn > 0 else 'P'}_{z_tray:.2f}", (cx, sgn * (HALF_W - 0.55), z_tray),
                    (CAR_LEN - 1.2, 0.36, 0.06), trim)
            add_cyl(f"CableTrayConduit_{'N' if sgn > 0 else 'P'}_{z_tray:.2f}", (cx, sgn * (HALF_W - 0.55), z_tray + 0.08),
                    0.05, CAR_LEN - 1.4, brass, None, rot=(0.0, math.pi / 2, 0.0), verts=8)
    # Inter-deck ladder against the Wall_NegZ side, mid-car
    lad_y = HALF_W - 0.42
    for sgn_r in (-1.0, 1.0):
        add_cyl(f"Ladder_Rail_{'N' if sgn_r > 0 else 'P'}", (9.0 + sgn_r * 0.28, lad_y, 0.5 * (LOWER_Z + UPPER_Z)),
                0.035, UPPER_Z - LOWER_Z + 0.9, steel, None, verts=8)
    for k in range(10):
        add_cyl(f"Ladder_Rung_{k}", (9.0, lad_y, LOWER_Z + 0.25 + k * 0.36), 0.025, 0.56, steel, None,
                rot=(0.0, math.pi / 2, 0.0), verts=6)
    # Ladder well opening is not cut (deck stays solid for collision parity); ladder reads as a wall fixture.

    # Heavy articulated triple-axle bogies with kinetic heat actuators
    build_bogie("Bogie_Front", 3.6, mats, bake_targets)
    build_bogie("Bogie_Rear", CAR_LEN - 3.6, mats, bake_targets)

    ld = bpy.data.lights.new("WarmKey", "AREA")
    ld.energy = 1600.0
    ld.size = 7.0
    lo = bpy.data.objects.new("WarmKey", ld)
    lo.location = (9.0, 0.0, 3.1)
    bpy.context.scene.collection.objects.link(lo)

    if bake_res > 0:
        bake_ao_lightmap_gpu(bake_targets, f"{CAR_ID}_ao", res=bake_res, samples=bake_samples)

    out_path = MODELS_3D_DIR / "carriages" / f"{CAR_ID}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    gen_tag = f"colab-cycles-{str(gpu_info['device_type']).lower()}"
    update_manifest("carriages", CAR_ID, generated_by=gen_tag, schema_version=2)
    print(f"[Carriage v2] Bespoke Snowpiercer {CAR_ID} -> {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the bespoke 04 Engineering carriage on Colab GPU")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    print(f"[Carriage v2] Building bespoke Snowpiercer {CAR_ID}...", flush=True)
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
