"""Headless Blender 4.3 Cycles GPU builder for 06 - Water Treatment (water).

Bespoke Snowpiercer-inspired exterior: a cylindrical melt-water pressure tank
crowns the upper hull, flanked by saddle tanks, wrapped in thick insulated
cryo-pipes, clamped steel bands and brass pressure-relief valves, with a top
steel catwalk. Cool cyan-white backlit sight gauges and recessed portholes run
along the lower deck, and frost-crusted steam vent stacks rise from the roof.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/carriages/water_carriage.py -- --samples 96 --bake-res 1024

Spatial contract (glTF export_yup=True), identical to build_3d_carriages.py:
  - Length X in [0.0, 18.0] m
  - Lower deck floor top Z=0.45, upper mezzanine top Z=4.05, roof Z=7.65
  - Wall_PosZ (Three.js +Z) geometry at Blender Y=-3.55
  - Wall_NegZ (Three.js -Z) geometry at Blender Y=+3.55
  - Open 2.30 m centered gangway portals (Y in [-1.15, +1.15]) on BOTH decks at BOTH ends
  - Top-level nodes: Chassis, Lower_Floor, Upper_Deck, Wall_PosZ, Wall_NegZ, Roof_Shell,
    Bogie_Front, Bogie_Rear
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import List, Optional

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

CAR_ID = "water"
CAR_LEN = 18.0
HALF_W = 3.55
LOWER_Z = 0.45
UPPER_Z = 4.05
ROOF_Z = 7.65
DECK_H = UPPER_Z - LOWER_Z  # 3.60 m
DOOR_HALF_Y = 1.15

DEFAULT_SPEC = {"color": (0.13, 0.18, 0.21), "glow": (0.62, 0.83, 0.91), "index": 5}

# Main crown tank: sits on the roof so the upper-deck interior keeps full headroom.
TANK_R = 2.45
TANK_CZ = ROOF_Z + 2.55          # bottom 7.75, top 12.65
TANK_X0 = 1.20
TANK_X1 = 16.80

# Flank saddle tanks on the upper hull sides (outside the side walls).
SADDLE_R = 0.92
SADDLE_Y = HALF_W + 0.62         # 4.17
SADDLE_Z = UPPER_Z + 2.30        # 6.35
SADDLE_X0 = 1.40
SADDLE_X1 = 16.60


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def add_empty(name: str) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    return empty


def _finish(ob, name: str, mat, parent) -> bpy.types.Object:
    ob.name = name
    if mat is not None:
        ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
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
            rot: tuple = (0.0, 0.0, 0.0), verts: int = 28, radius2: Optional[float] = None):
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius, radius2=radius2, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.active_object
    for poly in ob.data.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    return _finish(ob, name, mat, parent)


def add_cyl_x(name: str, x0: float, x1: float, y: float, z: float, radius: float, mat, parent=None, verts: int = 28):
    """Cylinder running along X from x0 to x1."""
    return add_cyl(name, ((x0 + x1) * 0.5, y, z), radius, abs(x1 - x0), mat, parent, rot=(0.0, math.pi * 0.5, 0.0), verts=verts)


def add_cyl_y(name: str, y0: float, y1: float, x: float, z: float, radius: float, mat, parent=None, verts: int = 20):
    """Cylinder running along Y from y0 to y1."""
    return add_cyl(name, (x, (y0 + y1) * 0.5, z), radius, abs(y1 - y0), mat, parent, rot=(math.pi * 0.5, 0.0, 0.0), verts=verts)


def add_cyl_z(name: str, z0: float, z1: float, x: float, y: float, radius: float, mat, parent=None, verts: int = 20,
              radius2: Optional[float] = None):
    """Cylinder (or cone if radius2 given) running along Z from z0 to z1."""
    return add_cyl(name, (x, y, (z0 + z1) * 0.5), radius, abs(z1 - z0), mat, parent, verts=verts, radius2=radius2)


def add_torus_x(name: str, loc: tuple, major: float, minor: float, mat, parent=None):
    """Ring whose axis is X (a clamp band around an X-aligned tank)."""
    bpy.ops.mesh.primitive_torus_add(location=loc, rotation=(0.0, math.pi * 0.5, 0.0),
                                     major_radius=major, minor_radius=minor,
                                     major_segments=36, minor_segments=10)
    ob = bpy.context.active_object
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return _finish(ob, name, mat, parent)


def add_torus_z(name: str, loc: tuple, major: float, minor: float, mat, parent=None):
    bpy.ops.mesh.primitive_torus_add(location=loc, major_radius=major, minor_radius=minor,
                                     major_segments=20, minor_segments=8)
    ob = bpy.context.active_object
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return _finish(ob, name, mat, parent)


def add_sphere(name: str, loc: tuple, radius: float, mat, parent=None, scale: tuple = (1.0, 1.0, 1.0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=radius, location=loc)
    ob = bpy.context.active_object
    ob.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return _finish(ob, name, mat, parent)


# ---------------------------------------------------------------------------
# Side walls (separable cutaway nodes)
# ---------------------------------------------------------------------------

def build_side_wall(name: str, sgn_y: float, mats: dict) -> bpy.types.Object:
    """Armored double-deck side wall at Y = sgn_y * HALF_W with lower-deck recessed
    cyan portholes + backlit sight gauges, and upper-deck flank saddle tank."""
    parent = add_empty(name)
    y_pos = sgn_y * HALF_W
    out = sgn_y  # outward direction along Y
    cx = CAR_LEN * 0.5
    hull, trim, stripe, brass = mats["hull"], mats["trim"], mats["stripe"], mats["brass"]
    glass, gauge, insul, frost = mats["glass"], mats["gauge"], mats["insul"], mats["frost"]

    # Plating bands (lower skirt, deck-split belt, upper band, sloped eave)
    add_box(f"{name}_skirt", (cx, y_pos, LOWER_Z + 0.62), (CAR_LEN, 0.24, 1.24), hull, parent, bevel=0.025)
    add_box(f"{name}_mid", (cx, y_pos, UPPER_Z - 0.16), (CAR_LEN, 0.26, 1.38), hull, parent, bevel=0.025)
    add_box(f"{name}_stripe", (cx, y_pos + out * 0.14, UPPER_Z + 0.12), (CAR_LEN + 0.04, 0.10, 0.34), stripe, parent)
    add_box(f"{name}_pin", (cx, y_pos + out * 0.15, UPPER_Z - 0.10), (CAR_LEN + 0.04, 0.12, 0.06), brass, parent)
    add_box(f"{name}_top", (cx, y_pos, ROOF_Z - 0.55), (CAR_LEN, 0.24, 1.30), hull, parent, bevel=0.02)
    eave_tilt = out * math.atan2(0.42, 0.72)
    add_box(f"{name}_eave", (cx, y_pos - out * 0.21, ROOF_Z - 0.36), (CAR_LEN + 0.02, 0.26, 0.84), trim, parent,
            bevel=0.02, rot=(eave_tilt, 0, 0))

    # Vertical armor ribs
    rib_count = 6
    for i in range(rib_count + 1):
        rx = (i / rib_count) * CAR_LEN
        rib_h = ROOF_Z - LOWER_Z - 0.30
        add_box(f"{name}_rib_{i}", (rx, y_pos + out * 0.05, LOWER_Z + rib_h * 0.5), (0.30, 0.36, rib_h), trim, parent, bevel=0.02)

    # Bolted plate seams
    for bz in (LOWER_Z + 1.30, UPPER_Z + 0.62):
        add_box(f"{name}_seam_{bz:.2f}", (cx, y_pos + out * 0.125, bz), (CAR_LEN - 0.2, 0.03, 0.05), trim, parent)

    # Lower deck: recessed portholes with cool cyan-white backlight
    port_z = LOWER_Z + 2.05
    for i, px in enumerate((2.0, 4.4, 6.8, 11.2, 13.6, 16.0)):
        add_cyl_y(f"{name}_portrecess_{i}", y_pos + out * 0.02, y_pos + out * 0.16, px, port_z, 0.50, trim, parent, verts=24)
        add_cyl_y(f"{name}_portring_{i}", y_pos + out * 0.14, y_pos + out * 0.22, px, port_z, 0.56, stripe, parent, verts=24)
        add_cyl_y(f"{name}_portglass_{i}", y_pos + out * 0.10, y_pos + out * 0.17, px, port_z, 0.42, glass, parent, verts=24)
        add_cyl_y(f"{name}_portglow_{i}", y_pos + out * 0.04, y_pos + out * 0.09, px, port_z, 0.40, gauge, parent, verts=24)

    # Lower deck: vertical water-level sight gauges between portholes
    for i, gx in enumerate((9.0, 0.9, 17.1)):
        gz0, gz1 = LOWER_Z + 1.45, LOWER_Z + 2.75
        add_box(f"{name}_gaugeback_{i}", (gx, y_pos + out * 0.14, (gz0 + gz1) * 0.5), (0.34, 0.06, gz1 - gz0 + 0.30), trim, parent)
        add_cyl_z(f"{name}_gaugeglow_{i}", gz0, gz1, gx, y_pos + out * 0.19, 0.07, gauge, parent, verts=12)
        add_cyl_z(f"{name}_gaugeglass_{i}", gz0 - 0.02, gz1 + 0.02, gx, y_pos + out * 0.21, 0.10, glass, parent, verts=12)
        for zz in (gz0 - 0.08, gz1 + 0.08):
            add_box(f"{name}_gaugefit_{i}_{zz:.2f}", (gx, y_pos + out * 0.20, zz), (0.26, 0.16, 0.12), brass, parent)
        # tick marks
        for t in range(4):
            tz = gz0 + 0.15 + t * (gz1 - gz0 - 0.3) / 3.0
            add_box(f"{name}_gaugetick_{i}_{t}", (gx + 0.17, y_pos + out * 0.18, tz), (0.08, 0.04, 0.025), stripe, parent)

    # Upper deck: flank saddle tank with clamp bands, frost crust and brackets
    sy = out * SADDLE_Y
    add_cyl_x(f"{name}_saddletank", SADDLE_X0, SADDLE_X1, sy, SADDLE_Z, SADDLE_R, hull, parent, verts=28)
    for ex in (SADDLE_X0, SADDLE_X1):
        add_sphere(f"{name}_saddlecap_{ex:.1f}", (ex, sy, SADDLE_Z), SADDLE_R, hull, parent, scale=(0.45, 1.0, 1.0))
    for i, bx in enumerate((2.6, 5.4, 9.0, 12.6, 15.4)):
        bpy.ops.mesh.primitive_torus_add(location=(bx, sy, SADDLE_Z), rotation=(0.0, math.pi * 0.5, 0.0),
                                         major_radius=SADDLE_R + 0.05, minor_radius=0.07,
                                         major_segments=28, minor_segments=8)
        _finish(bpy.context.active_object, f"{name}_saddleband_{i}", stripe, parent)
    add_cyl_x(f"{name}_saddlefrost", SADDLE_X0 + 0.4, SADDLE_X1 - 0.4, sy + out * 0.10, SADDLE_Z + SADDLE_R - 0.10,
              0.34, frost, parent, verts=16)
    # saddle cradles tying the tank to the hull
    for bx in (3.8, 9.0, 14.2):
        add_box(f"{name}_saddlecradle_{bx:.1f}", (bx, out * (HALF_W + 0.40), SADDLE_Z - SADDLE_R - 0.10),
                (0.50, 1.10, 0.36), trim, parent, bevel=0.02)
    # small inspection porthole on the saddle tank end
    add_cyl_y(f"{name}_saddleport", sy + out * (SADDLE_R - 0.05), sy + out * (SADDLE_R + 0.06), 9.0, SADDLE_Z, 0.30, gauge, parent, verts=20)

    # Thick insulated cryo-pipe running the length below the saddle tank, with clamps
    pipe_y = out * (HALF_W + 0.50)
    pipe_z = UPPER_Z - 0.05
    add_cyl_x(f"{name}_cryopipe", 0.55, 17.45, pipe_y, pipe_z, 0.30, insul, parent, verts=20)
    for i, bx in enumerate((1.2, 4.0, 6.6, 9.0, 11.4, 14.0, 16.8)):
        add_cyl_x(f"{name}_cryoclamp_{i}", bx - 0.09, bx + 0.09, pipe_y, pipe_z, 0.36, stripe, parent, verts=20)
    # risers from the cryo-pipe up into the saddle tank and crown tank
    for rx in (3.0, 15.0):
        add_cyl_z(f"{name}_cryoriser_{rx:.0f}", pipe_z, SADDLE_Z - SADDLE_R + 0.2, rx, pipe_y + out * 0.05, 0.20, insul, parent, verts=16)
        add_cyl_z(f"{name}_cryoriservalve_{rx:.0f}", SADDLE_Z - SADDLE_R - 0.55, SADDLE_Z - SADDLE_R - 0.30, rx,
                  pipe_y + out * 0.05, 0.27, brass, parent, verts=16)

    # Lower insulated feed pipe along the skirt with frost
    low_y = out * (HALF_W + 0.30)
    add_cyl_x(f"{name}_lowpipe", 0.8, 17.2, low_y, LOWER_Z + 0.55, 0.20, insul, parent, verts=16)
    for bx in (2.5, 9.0, 15.5):
        add_cyl_x(f"{name}_lowclamp_{bx:.1f}", bx - 0.07, bx + 0.07, low_y, LOWER_Z + 0.55, 0.25, stripe, parent, verts=16)
    return parent


# ---------------------------------------------------------------------------
# Roof shell: crown tank, bands, valves, catwalk, steam stacks
# ---------------------------------------------------------------------------

def build_roof(mats: dict) -> bpy.types.Object:
    roof = add_empty("Roof_Shell")
    hull, trim, stripe, brass = mats["hull"], mats["trim"], mats["stripe"], mats["brass"]
    insul, frost, snow, gauge = mats["insul"], mats["frost"], mats["snow"], mats["gauge"]
    cx = CAR_LEN * 0.5

    # Roof deck plate the crown tank sits on, plus snow on the shoulders
    add_box("Roof_Slab", (cx, 0.0, ROOF_Z + 0.06), (CAR_LEN + 0.16, (HALF_W - 0.10) * 2.0, 0.22), trim, roof, bevel=0.03)
    for sgn in (-1.0, 1.0):
        add_box(f"Roof_Snow_{sgn}", (cx, sgn * (HALF_W - 0.55), ROOF_Z + 0.22), (CAR_LEN - 1.2, 0.80, 0.10), snow, roof, bevel=0.02)

    # Crown tank: horizontal cylinder with domed ends
    add_cyl_x("Tank_Crown", TANK_X0, TANK_X1, 0.0, TANK_CZ, TANK_R, hull, roof, verts=40)
    for ex, sgn in ((TANK_X0, -1.0), (TANK_X1, 1.0)):
        add_sphere(f"Tank_Dome_{ex:.1f}", (ex, 0.0, TANK_CZ), TANK_R, hull, roof, scale=(0.42, 1.0, 1.0))
        add_torus_x(f"Tank_EndRing_{ex:.1f}", (ex, 0.0, TANK_CZ), TANK_R + 0.02, 0.10, stripe, roof)
        # central manway boss on each dome
        add_cyl_x(f"Tank_Manway_{ex:.1f}", ex + sgn * 0.85, ex + sgn * 1.05, 0.0, TANK_CZ, 0.55, trim, roof, verts=20)
        add_cyl_x(f"Tank_ManwayHub_{ex:.1f}", ex + sgn * 1.05, ex + sgn * 1.12, 0.0, TANK_CZ, 0.18, brass, roof, verts=12)

    # Saddles supporting the crown tank on the roof
    for sx in (2.4, 6.6, 11.4, 15.6):
        add_box(f"Tank_Saddle_{sx:.1f}", (sx, 0.0, ROOF_Z + 0.55), (0.70, 4.40, 0.80), trim, roof, bevel=0.03)
        add_box(f"Tank_SaddleFoot_{sx:.1f}", (sx, 0.0, ROOF_Z + 0.20), (0.95, 4.90, 0.12), stripe, roof)

    # Clamped steel bands around the crown tank
    for i, bx in enumerate((1.8, 4.2, 6.6, 9.0, 11.4, 13.8, 16.2)):
        add_torus_x(f"Tank_Band_{i}", (bx, 0.0, TANK_CZ), TANK_R + 0.06, 0.09, stripe, roof)
        # band tensioning lugs on the flanks
        for sgn in (-1.0, 1.0):
            add_box(f"Tank_BandLug_{i}_{sgn}", (bx, sgn * (TANK_R + 0.12), TANK_CZ - 0.9), (0.22, 0.16, 0.26), brass, roof)

    # Longitudinal riveted seam plates
    for sgn in (-1.0, 1.0):
        add_box(f"Tank_Seam_{sgn}", (cx, sgn * (TANK_R - 0.02), TANK_CZ + 0.55), (TANK_X1 - TANK_X0 - 0.4, 0.10, 0.16), trim, roof)

    # Insulated cryo-pipes hugging the crown tank flanks, clamped at intervals
    for sgn in (-1.0, 1.0):
        py = sgn * (TANK_R + 0.30)
        pz = TANK_CZ - 1.25
        add_cyl_x(f"Tank_CryoPipe_{sgn}", 0.9, 17.1, py, pz, 0.26, insul, roof, verts=18)
        for bx in (2.0, 5.0, 9.0, 13.0, 16.0):
            add_cyl_x(f"Tank_CryoClamp_{sgn}_{bx:.0f}", bx - 0.08, bx + 0.08, py, pz, 0.32, stripe, roof, verts=18)
        # elbow down toward the flank saddle tank
        for rx in (4.5, 13.5):
            add_cyl_z(f"Tank_CryoDrop_{sgn}_{rx:.1f}", SADDLE_Z + 0.4, pz, rx, sgn * (HALF_W + 0.55), 0.20, insul, roof, verts=14)
            add_cyl_y(f"Tank_CryoCross_{sgn}_{rx:.1f}", sgn * (HALF_W + 0.55), py, rx, pz, 0.20, insul, roof, verts=14)

    # Brass pressure-relief valves on the crown
    top = TANK_CZ + TANK_R
    valve_y = 1.15
    valve_top = TANK_CZ + math.sqrt(TANK_R * TANK_R - valve_y * valve_y)
    for i, (vx, sgn) in enumerate(((3.6, 1.0), (14.4, -1.0), (9.0, 1.0), (9.0, -1.0))):
        vy = sgn * valve_y
        add_cyl_z(f"Valve_Base_{i}", valve_top - 0.30, valve_top + 0.22, vx, vy, 0.30, trim, roof, verts=18)
        add_cyl_z(f"Valve_Body_{i}", valve_top + 0.22, valve_top + 0.72, vx, vy, 0.19, brass, roof, verts=18)
        add_cyl_z(f"Valve_Cap_{i}", valve_top + 0.72, valve_top + 0.88, vx, vy, 0.26, brass, roof, verts=18, radius2=0.10)
        add_torus_z(f"Valve_Wheel_{i}", (vx, vy, valve_top + 0.52), 0.26, 0.04, brass, roof)
        for k in range(3):
            a = k * math.tau / 3.0
            add_box(f"Valve_Spoke_{i}_{k}", (vx + math.cos(a) * 0.13, vy + math.sin(a) * 0.13, valve_top + 0.52),
                    (0.26, 0.035, 0.035), brass, roof, rot=(0.0, 0.0, a))
        # discharge elbow pointing outboard
        add_cyl_y(f"Valve_Outlet_{i}", vy + sgn * 0.15, vy + sgn * 0.62, vx, valve_top + 0.40, 0.09, brass, roof, verts=12)

    # Top steel catwalk: deck, railings, posts, ladder
    cw_z = top + 0.10
    cw_x0, cw_x1 = 1.6, 16.4
    add_box("Catwalk_Deck", ((cw_x0 + cw_x1) * 0.5, 0.0, cw_z), (cw_x1 - cw_x0, 1.30, 0.08), trim, roof)
    for i in range(int((cw_x1 - cw_x0) / 0.5) + 1):
        gx = cw_x0 + i * 0.5
        add_box(f"Catwalk_Grate_{i}", (gx, 0.0, cw_z + 0.05), (0.04, 1.26, 0.02), stripe, roof)
    for sgn in (-1.0, 1.0):
        ry = sgn * 0.62
        add_box(f"Catwalk_RailTop_{sgn}", ((cw_x0 + cw_x1) * 0.5, ry, cw_z + 1.05), (cw_x1 - cw_x0, 0.06, 0.06), stripe, roof)
        add_box(f"Catwalk_RailMid_{sgn}", ((cw_x0 + cw_x1) * 0.5, ry, cw_z + 0.55), (cw_x1 - cw_x0, 0.04, 0.04), stripe, roof)
        n_posts = 9
        for i in range(n_posts):
            px = cw_x0 + (cw_x1 - cw_x0) * i / (n_posts - 1)
            add_box(f"Catwalk_Post_{sgn}_{i}", (px, ry, cw_z + 0.55), (0.06, 0.06, 1.05), stripe, roof)
    for ex in (cw_x0, cw_x1):
        add_box(f"Catwalk_EndRail_{ex:.1f}", (ex, 0.0, cw_z + 1.05), (0.06, 1.24, 0.06), stripe, roof)
    # ladder from roof shoulder up to the catwalk on the -Y side
    lad_z0, lad_z1 = ROOF_Z + 0.20, cw_z
    lad_y0, lad_y1 = -(TANK_R + 0.42), -0.70
    lad_len = math.hypot(lad_y1 - lad_y0, lad_z1 - lad_z0)
    lad_tilt = -math.atan2(lad_y1 - lad_y0, lad_z1 - lad_z0)
    for sgn in (-1.0, 1.0):
        add_box(f"Ladder_Rail_{sgn}", (9.0 + sgn * 0.28, (lad_y0 + lad_y1) * 0.5, (lad_z0 + lad_z1) * 0.5),
                (0.06, 0.06, lad_len), stripe, roof, rot=(lad_tilt, 0.0, 0.0))
    for r in range(10):
        t = r / 9.0
        add_cyl_x(f"Ladder_Rung_{r}", 8.72, 9.28, lad_y0 + (lad_y1 - lad_y0) * t, lad_z0 + (lad_z1 - lad_z0) * t,
                  0.025, stripe, roof, verts=8)

    # Frost-crusted steam vent stacks on the roof shoulders
    for i, (vx, sgn) in enumerate(((2.2, 1.0), (15.8, 1.0), (2.2, -1.0), (15.8, -1.0))):
        vy = sgn * (HALF_W - 0.62)
        add_cyl_z(f"Vent_Base_{i}", ROOF_Z + 0.15, ROOF_Z + 0.55, vx, vy, 0.40, trim, roof, verts=18)
        add_cyl_z(f"Vent_Stack_{i}", ROOF_Z + 0.55, ROOF_Z + 2.30, vx, vy, 0.26, insul, roof, verts=18)
        add_cyl_z(f"Vent_Collar_{i}", ROOF_Z + 1.35, ROOF_Z + 1.50, vx, vy, 0.31, stripe, roof, verts=18)
        add_cyl_z(f"Vent_Cap_{i}", ROOF_Z + 2.30, ROOF_Z + 2.48, vx, vy, 0.42, trim, roof, verts=18, radius2=0.30)
        add_cyl_z(f"Vent_Frost_{i}", ROOF_Z + 2.46, ROOF_Z + 2.62, vx, vy, 0.40, frost, roof, verts=18)
        add_cyl_z(f"Vent_SteamGlow_{i}", ROOF_Z + 2.20, ROOF_Z + 2.30, vx, vy, 0.20, gauge, roof, verts=14)
    return roof


# ---------------------------------------------------------------------------
# Bogies with kinetic heat-actuator dampers
# ---------------------------------------------------------------------------

def build_bogie(name: str, bx: float, mats: dict) -> bpy.types.Object:
    bogie = add_empty(name)
    trim, stripe, steel = mats["trim"], mats["stripe"], mats["steel"]
    heat, brass = mats["heat"], mats["brass"]
    wheel_r = 0.52
    axle_z = -0.50
    axles = (bx - 1.35, bx, bx + 1.35)

    # Side frames
    for sgn in (-1.0, 1.0):
        fy = sgn * 2.05
        add_box(f"{name}_Frame_{sgn}", (bx, fy, -0.12), (4.30, 0.22, 0.62), trim, bogie, bevel=0.03)
        add_box(f"{name}_FrameLow_{sgn}", (bx, fy, -0.62), (3.60, 0.18, 0.26), trim, bogie, bevel=0.02)
        for ax in axles:
            add_box(f"{name}_Horn_{sgn}_{ax:.2f}", (ax, fy, -0.48), (0.46, 0.26, 0.70), stripe, bogie, bevel=0.02)
            # axle box
            add_box(f"{name}_AxleBox_{sgn}_{ax:.2f}", (ax, sgn * 2.22, axle_z), (0.40, 0.22, 0.40), steel, bogie, bevel=0.03)
            # coil spring: stacked rings above each axle box
            for k in range(4):
                add_torus_z(f"{name}_Spring_{sgn}_{ax:.2f}_{k}", (ax, fy, -0.30 + k * 0.10), 0.17, 0.045, steel, bogie)
        # bolster ends
        add_box(f"{name}_BolsterEnd_{sgn}", (bx, fy, 0.22), (1.20, 0.30, 0.22), stripe, bogie, bevel=0.02)

        # Kinetic heat-actuator dampers: inclined orange-glowing cylinders
        for d, dx in enumerate((-0.68, 0.68)):
            add_cyl(f"{name}_Damper_{sgn}_{d}", (bx + dx, sgn * 2.30, -0.10), 0.11, 0.95, heat, bogie,
                    rot=(0.0, sgn * 0.0 + (0.55 if dx > 0 else -0.55), 0.0), verts=14)
            add_cyl(f"{name}_DamperSleeve_{sgn}_{d}", (bx + dx * 1.25, sgn * 2.30, -0.36), 0.14, 0.40, trim, bogie,
                    rot=(0.0, (0.55 if dx > 0 else -0.55), 0.0), verts=14)
        # heat glow strip along the side frame underside
        add_box(f"{name}_HeatStrip_{sgn}", (bx, sgn * 2.18, -0.40), (2.40, 0.04, 0.08), heat, bogie)

    # Bolster across the bogie + pivot
    add_box(f"{name}_Bolster", (bx, 0.0, 0.20), (1.00, 4.30, 0.26), trim, bogie, bevel=0.02)
    add_cyl_z(f"{name}_Pivot", 0.30, 0.46, bx, 0.0, 0.45, steel, bogie, verts=20)

    # Axles and wheels
    for a, ax in enumerate(axles):
        add_cyl_y(f"{name}_Axle_{a}", -2.10, 2.10, ax, axle_z, 0.12, steel, bogie, verts=14)
        for sgn in (-1.0, 1.0):
            wy = sgn * 1.62
            add_cyl_y(f"{name}_Wheel_{a}_{sgn}", wy - 0.11, wy + 0.11, ax, axle_z, wheel_r, steel, bogie, verts=32)
            add_cyl_y(f"{name}_Flange_{a}_{sgn}", wy - sgn * 0.11 - 0.03, wy - sgn * 0.11 + 0.03, ax, axle_z, wheel_r + 0.07, trim, bogie, verts=32)
            add_cyl_y(f"{name}_Hub_{a}_{sgn}", wy + sgn * 0.11, wy + sgn * 0.17, ax, axle_z, 0.18, brass, bogie, verts=16)
    # brake rigging
    for sgn in (-1.0, 1.0):
        add_box(f"{name}_BrakeBeam_{sgn}", (bx, sgn * 1.62, -0.05), (3.10, 0.10, 0.12), trim, bogie)
    return bogie


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build_carriage(spec: dict, bake_res: int = 1024, bake_samples: int = 96) -> Path:
    spec = dict(spec or {})
    color = tuple(spec.get("color", DEFAULT_SPEC["color"]))
    glow = tuple(spec.get("glow", DEFAULT_SPEC["glow"]))

    reset_scene()
    gpu_info = configure_cycles_gpu(samples=bake_samples, prefer_optix=True)

    mats = {
        "hull": make_pbr_mat(f"{CAR_ID}_hull", color, metallic=0.68, roughness=0.52),
        "inner": make_pbr_mat(f"{CAR_ID}_inner", (0.28, 0.23, 0.19), metallic=0.14, roughness=0.78),
        "trim": make_pbr_mat(f"{CAR_ID}_trim", (0.10, 0.13, 0.16), metallic=0.78, roughness=0.40),
        "stripe": make_pbr_mat(f"{CAR_ID}_stripe", (0.36, 0.41, 0.46), metallic=0.86, roughness=0.34),
        "steel": make_pbr_mat(f"{CAR_ID}_steel", (0.30, 0.31, 0.33), metallic=0.90, roughness=0.32),
        "brass": make_pbr_mat(f"{CAR_ID}_brass", (0.78, 0.60, 0.28), metallic=0.88, roughness=0.30),
        "snow": make_pbr_mat(f"{CAR_ID}_snow", (0.86, 0.90, 0.94), metallic=0.02, roughness=0.92),
        "frost": make_pbr_mat(f"{CAR_ID}_frost", (0.80, 0.88, 0.93), metallic=0.04, roughness=0.80),
        "insul": make_pbr_mat(f"{CAR_ID}_insul", (0.55, 0.58, 0.60), metallic=0.35, roughness=0.62),
        "glass": make_pbr_mat(f"{CAR_ID}_glass", (0.68, 0.84, 0.94), metallic=0.28, roughness=0.14, alpha=0.26),
        "glow": make_pbr_mat(f"{CAR_ID}_glow", glow, emit=glow, emit_strength=3.0),
        "gauge": make_pbr_mat(f"{CAR_ID}_sightgauge", (0.80, 0.95, 1.00), emit=(0.72, 0.93, 1.00), emit_strength=2.6),
        "heat": make_pbr_mat(f"{CAR_ID}_heatactuator", (1.00, 0.45, 0.12), emit=(1.00, 0.42, 0.10), emit_strength=2.2),
    }
    hull, inner, trim, brass, glow_mat = mats["hull"], mats["inner"], mats["trim"], mats["brass"], mats["glow"]

    bake_targets: List[bpy.types.Object] = []

    def opaque_meshes(root) -> List[bpy.types.Object]:
        out = []
        for c in root.children:
            if c.type != "MESH":
                continue
            if any(k in c.name for k in ("glass", "glow", "Glow")):
                continue
            out.append(c)
        return out

    # Armored chassis + lower ice-deflector skirts
    chassis = add_box("Chassis", (CAR_LEN * 0.5, 0.0, 0.18), (CAR_LEN - 0.08, HALF_W * 1.98, 0.48), trim, bevel=0.02)
    bake_targets.append(chassis)
    for sgn_y in (-1.0, 1.0):
        bake_targets.append(add_box(f"IceSkirt_{sgn_y}", (CAR_LEN * 0.5, sgn_y * (HALF_W - 0.04), 0.06),
                                    (CAR_LEN - 10.6, 0.24, 0.72), trim, rot=(sgn_y * 0.18, 0, 0)))
    # Underframe melt-tank sump slung between the bogies
    bake_targets.append(add_cyl_x("Chassis_Sump", 6.2, 11.8, 0.0, -0.42, 0.55, hull, verts=24))
    for sx in (7.0, 11.0):
        bake_targets.append(add_cyl_x(f"Chassis_SumpBand_{sx:.0f}", sx - 0.08, sx + 0.08, 0.0, -0.42, 0.60, mats["stripe"], verts=24))

    # Floors (top faces at LOWER_Z and UPPER_Z)
    bake_targets.append(add_box("Lower_Floor", (CAR_LEN * 0.5, 0.0, LOWER_Z - 0.07), (CAR_LEN - 0.12, HALF_W * 1.96, 0.14), inner))
    bake_targets.append(add_box("Upper_Deck", (CAR_LEN * 0.5, 0.0, UPPER_Z - 0.08), (CAR_LEN, HALF_W * 1.92, 0.16), inner))

    # Separable side walls
    wall_pos = build_side_wall("Wall_PosZ", -1.0, mats)
    wall_neg = build_side_wall("Wall_NegZ", 1.0, mats)
    bake_targets.extend(opaque_meshes(wall_pos))
    bake_targets.extend(opaque_meshes(wall_neg))

    # Roof shell with crown tank
    roof = build_roof(mats)
    bake_targets.extend(opaque_meshes(roof))

    # Double-deck bulkheads with open 2.30 m gangway portals (Y in [-1.15, +1.15]) at both ends
    for x_end in (0.0, CAR_LEN):
        for fz in (LOWER_Z, UPPER_Z):
            h = DECK_H - 0.05
            side_w = HALF_W - DOOR_HALF_Y
            bake_targets.append(add_box(f"BulkL_{x_end}_{fz}", (x_end, -(DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner))
            bake_targets.append(add_box(f"BulkR_{x_end}_{fz}", (x_end, (DOOR_HALF_Y + side_w * 0.5), fz + h * 0.5), (0.22, side_w, h), inner))
            header_h = h - 2.75
            bake_targets.append(add_box(f"BulkH_{x_end}_{fz}", (x_end, 0.0, fz + 2.75 + header_h * 0.5), (0.24, DOOR_HALF_Y * 2 + 0.14, header_h), trim))
            add_box(f"TrimL_{x_end}_{fz}", (x_end, -DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)
            add_box(f"TrimR_{x_end}_{fz}", (x_end, DOOR_HALF_Y, fz + 1.375), (0.28, 0.12, 2.75), brass)

    # Interior water-treatment fittings kept against the walls (center aisle stays clear)
    for i, tx in enumerate((4.5, 13.5)):
        for sgn in (-1.0, 1.0):
            add_cyl_z(f"Interior_Filter_{i}_{sgn}", LOWER_Z, LOWER_Z + 2.40, tx, sgn * (HALF_W - 0.75), 0.42, mats["insul"], verts=20)
            add_cyl_z(f"Interior_FilterBand_{i}_{sgn}", LOWER_Z + 1.15, LOWER_Z + 1.30, tx, sgn * (HALF_W - 0.75), 0.46, brass, verts=20)
            add_cyl_z(f"Interior_FilterSight_{i}_{sgn}", LOWER_Z + 0.60, LOWER_Z + 1.00, tx, sgn * (HALF_W - 0.75 - 0.40), 0.06, mats["gauge"], verts=10)
    for i, tx in enumerate((6.0, 12.0)):
        for sgn in (-1.0, 1.0):
            add_box(f"Interior_Pump_{i}_{sgn}", (tx, sgn * (HALF_W - 0.70), UPPER_Z + 0.55), (1.40, 0.90, 1.10), trim, bevel=0.03)
            add_cyl_x(f"Interior_PumpMotor_{i}_{sgn}", tx - 0.45, tx + 0.45, sgn * (HALF_W - 0.70), UPPER_Z + 1.35, 0.28, mats["stripe"], verts=16)

    # Ceiling lamp strips (hidden by the runtime, which supplies its own lighting)
    for lx in (3.5, 9.0, 14.2):
        for lz in (UPPER_Z - 0.18, ROOF_Z - 0.16):
            add_box(f"Lamp_{lx}_{lz}", (lx, 0.0, lz), (2.0, 0.38, 0.09), glow_mat)

    # Heavy articulated triple-axle bogies with kinetic heat-actuator dampers
    front = build_bogie("Bogie_Front", 3.6, mats)
    rear = build_bogie("Bogie_Rear", 14.4, mats)
    bake_targets.extend(opaque_meshes(front))
    bake_targets.extend(opaque_meshes(rear))

    # Couplers at both ends, below the gangway floor line
    for ex, sgn in ((0.0, -1.0), (CAR_LEN, 1.0)):
        add_box(f"Coupler_{ex:.0f}", (ex + sgn * 0.35, 0.0, 0.05), (0.70, 0.40, 0.30), trim)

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
    print(f"[Carriage v2] Water Treatment exported -> {out_path}", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the 06 Water Treatment carriage on Colab GPU")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--bake-res", type=int, default=1024)
    args = parser.parse_args(parse_script_args())
    print("[Carriage v2] Building Snowpiercer water...", flush=True)
    build_carriage(dict(DEFAULT_SPEC), bake_res=args.bake_res, bake_samples=args.samples)


if __name__ == "__main__":
    main()
