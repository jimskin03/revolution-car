"""Rear-half Meridian carriages: water, industrial, engineering, residential, rear.

Self-contained Blender 5.3.1 script. Builds a side cutaway (open -Y wall),
exports a GLB, and renders a 640x380 orthographic PNG for each carriage.

Camera sits on -Y looking toward +Y, so +X is right and +Z is up.
"""
import math
import os

import bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLB_DIR = os.path.join(ROOT, "public", "models", "carriages")
PNG_DIR = os.path.join(ROOT, "public", "assets", "carriages")

# Carriage envelope. Orthographic side view: compose in X (length) and Z (height).
# Smaller Y is closer to the camera.
LEN = 12.0
DEP = 2.30
HT = 4.55
DECK_Z = 2.18


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, metallic=0.0, roughness=0.5, emission=None, em_str=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = None
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            bsdf = node
            break
    if bsdf is None:
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = None
        for node in mat.node_tree.nodes:
            if node.type == "OUTPUT_MATERIAL":
                out = node
                break
        if out:
            mat.node_tree.links.new(bsdf.outputs[0], out.inputs[0])
    spec = {
        "Base Color": (*color, 1.0),
        "Metallic": metallic,
        "Roughness": roughness,
        "Alpha": alpha,
    }
    if emission is not None and em_str > 0.0:
        spec["Emission Color"] = (*emission, 1.0)
        spec["Emission Strength"] = em_str
    for key, val in spec.items():
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = val
    if alpha < 0.999:
        if hasattr(mat, "blend_method"):
            try:
                mat.blend_method = "BLEND"
            except Exception:
                pass
        if hasattr(mat, "surface_render_method"):
            try:
                mat.surface_render_method = "BLENDED"
            except Exception:
                pass
    return mat


def _link_mat(ob, mat):
    if mat is None:
        return ob
    if ob.data.materials:
        ob.data.materials[0] = mat
    else:
        ob.data.materials.append(mat)
    return ob


def add_box(name, loc, size, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (size[0], size[1], size[2])
    return _link_mat(ob, mat)


def add_cyl(name, loc, radius, depth, mat, rot=(0.0, 0.0, 0.0), verts=16):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot
    )
    ob = bpy.context.active_object
    ob.name = name
    return _link_mat(ob, mat)


def add_cone(name, loc, r1, r2, depth, mat, rot=(0.0, 0.0, 0.0), verts=12):
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot
    )
    ob = bpy.context.active_object
    ob.name = name
    return _link_mat(ob, mat)


def add_uv(name, loc, radius, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=10, ring_count=6, radius=radius, location=loc, rotation=rot
    )
    ob = bpy.context.active_object
    ob.name = name
    return _link_mat(ob, mat)


def add_torus(name, loc, major, minor, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=20,
        minor_segments=6,
        major_radius=major,
        minor_radius=minor,
        location=loc,
        rotation=rot,
    )
    ob = bpy.context.active_object
    ob.name = name
    return _link_mat(ob, mat)


def pipe(name, a, b, radius, mat, verts=8):
    a = Vector(a)
    b = Vector(b)
    d = b - a
    length = d.length
    if length < 1e-4:
        return None
    mid = (a + b) / 2.0
    quat = d.to_track_quat("Z", "Y")
    return add_cyl(name, mid, radius, length, mat, rot=quat.to_euler(), verts=verts)


def lamp(name, loc, mat, hanger_mat):
    x, y, z = loc
    add_box(name + "_stem", (x, y, z + 0.10), (0.03, 0.03, 0.16), hanger_mat)
    add_uv(name, (x, y - 0.02, z), 0.07, mat)


# ---------------------------------------------------------------------------
# Shared shell: open -Y wall, far wall, decks, roof, bogies, couplings
# ---------------------------------------------------------------------------

def build_shell(prefix, hull, trim, wood_or_deck, roof_mat, snow, rust, window, lamp_mat, hanger, warm=True):
    """Structural carriage. Interior props are added by the caller."""
    y_back = DEP / 2 - 0.06
    # Floor and lower skirt
    add_box(prefix + "_floor", (0, 0.05, 0.07), (LEN, DEP, 0.14), hull)
    add_box(prefix + "_sill", (0, -DEP / 2 + 0.05, 0.20), (LEN - 0.04, 0.10, 0.28), trim)
    # Far wall and end bulkheads
    add_box(prefix + "_back", (0, y_back, HT / 2), (LEN, 0.10, HT), hull)
    add_box(prefix + "_end_l", (-LEN / 2 + 0.06, 0.0, HT / 2), (0.12, DEP, HT), hull)
    add_box(prefix + "_end_r", (LEN / 2 - 0.06, 0.0, HT / 2), (0.12, DEP, HT), hull)
    # Open-face frame (near wall removed so both decks read)
    y_frame = -DEP / 2 + 0.02
    add_box(prefix + "_post_l", (-LEN / 2 + 0.16, y_frame, HT / 2), (0.14, 0.10, HT), trim)
    add_box(prefix + "_post_r", (LEN / 2 - 0.16, y_frame, HT / 2), (0.14, 0.10, HT), trim)
    add_box(prefix + "_header", (0, y_frame, HT - 0.08), (LEN, 0.10, 0.16), trim)
    # Roof shell + frost cap + ridge gear
    add_box(prefix + "_roof", (0, 0.0, HT + 0.07), (LEN + 0.28, DEP + 0.18, 0.14), roof_mat)
    add_box(prefix + "_snow", (-0.4, -0.15, HT + 0.18), (LEN * 0.62, DEP * 0.45, 0.08), snow)
    add_box(prefix + "_vent_a", (-3.6, 0.15, HT + 0.38), (1.3, 0.55, 0.36), trim)
    add_box(prefix + "_vent_b", (3.4, 0.05, HT + 0.34), (1.6, 0.48, 0.28), trim)
    add_cyl(prefix + "_stack", (-5.15, 0.1, HT + 0.46), 0.16, 0.7, trim, rot=(0, 0, 0), verts=10)
    # Panel ribs on the far wall
    for i, x in enumerate((-4.0, -2.0, 0.0, 2.0, 4.0)):
        add_box(prefix + f"_rib_{i}", (x, y_back - 0.06, HT / 2), (0.06, 0.04, HT - 0.3), trim)
    # Frosted clerestory windows along the far wall, above the deck line
    for i, x in enumerate((-4.3, -2.5, -0.7, 1.1, 2.9, 4.6)):
        add_box(prefix + f"_win_{i}", (x, y_back - 0.07, HT - 0.55), (0.85, 0.05, 0.48), window)
        add_box(prefix + f"_winf_{i}", (x, y_back - 0.10, HT - 0.55), (0.96, 0.03, 0.58), trim)
    # Upper deck — sits behind foreground props (larger Y) so it shows in the gaps
    add_box(prefix + "_deck", (0.15, 0.42, DECK_Z), (LEN - 1.15, DEP - 0.7, 0.08), wood_or_deck)
    add_box(prefix + "_deck_lip", (0.15, -0.15, DECK_Z + 0.02), (LEN - 1.3, 0.06, 0.05), trim)
    # Lower floorboards
    add_box(prefix + "_boards", (0, 0.15, 0.18), (LEN - 0.5, DEP - 0.85, 0.05), wood_or_deck)
    # Ceiling pipes (both decks)
    pipe(prefix + "_cpipe", (-5.6, 0.55, HT - 0.28), (5.6, 0.55, HT - 0.28), 0.05, trim)
    pipe(prefix + "_dpipes", (-5.6, 0.5, DECK_Z - 0.22), (5.6, 0.5, DECK_Z - 0.22), 0.04, trim)
    # Ladder between decks, just left of centre, clear of the main prop zone
    lx = -5.55
    add_box(prefix + "_lad_l", (lx - 0.12, -0.35, 1.15), (0.05, 0.05, 2.15), hanger)
    add_box(prefix + "_lad_r", (lx + 0.12, -0.35, 1.15), (0.05, 0.05, 2.15), hanger)
    for i, z in enumerate((0.45, 0.8, 1.15, 1.5, 1.85)):
        add_box(prefix + f"_rung_{i}", (lx, -0.35, z), (0.28, 0.04, 0.035), hanger)
    # Lamps on both decks
    glow = 5.5 if warm else 1.6
    for i, x in enumerate((-3.2, 0.4, 3.6)):
        lamp(prefix + f"_lamp_lo_{i}", (x, -0.55, DECK_Z - 0.28), lamp_mat, hanger)
        lamp(prefix + f"_lamp_hi_{i}", (x, -0.55, HT - 0.32), lamp_mat, hanger)
    # Weathered patches
    add_box(prefix + "_rust_a", (-2.2, y_back - 0.08, 0.7), (0.7, 0.03, 0.45), rust)
    add_box(prefix + "_rust_b", (4.4, y_back - 0.08, 1.35), (0.55, 0.03, 0.7), rust)
    add_box(prefix + "_rust_c", (1.5, -DEP / 2 + 0.08, 0.22), (0.9, 0.04, 0.1), rust)
    # Bogies + wheels (below the hull, side elevation)
    wheel_rot = (math.pi / 2, 0, 0)
    for bi, bx in enumerate((-3.7, 3.7)):
        add_box(prefix + f"_bogie_{bi}", (bx, 0.0, -0.22), (1.55, 0.55, 0.16), trim)
        add_box(prefix + f"_axlebar_{bi}", (bx, 0.0, -0.38), (1.35, 0.1, 0.08), hull)
        for wi, wx in enumerate((-0.48, 0.48)):
            add_cyl(
                prefix + f"_wheel_{bi}_{wi}",
                (bx + wx, 0.0, -0.62),
                0.34,
                0.14,
                hull,
                rot=wheel_rot,
                verts=16,
            )
            add_cyl(
                prefix + f"_hub_{bi}_{wi}",
                (bx + wx, -0.08, -0.62),
                0.12,
                0.16,
                trim,
                rot=wheel_rot,
                verts=10,
            )
    # Couplings at both ends
    for si, sx in enumerate((-1, 1)):
        x0 = sx * (LEN / 2 + 0.02)
        add_box(prefix + f"_buf_{si}", (x0 + sx * 0.18, 0.0, 0.62), (0.36, 0.22, 0.18), trim)
        add_box(prefix + f"_knuckle_{si}", (x0 + sx * 0.42, 0.0, 0.62), (0.22, 0.16, 0.16), hull)
        add_cyl(
            prefix + f"_hose_{si}",
            (x0 + sx * 0.22, 0.15, 0.92),
            0.035,
            0.4,
            rust,
            rot=(0, math.pi / 2, 0),
            verts=8,
        )
    # Rivet row under the roof lip and along the sill (side-readable dots)
    for i, x in enumerate([(-LEN / 2 + 0.4 + k * 0.55) for k in range(21)]):
        add_box(prefix + f"_riv_t_{i}", (x, y_frame - 0.02, HT - 0.22), (0.045, 0.04, 0.045), trim)
        add_box(prefix + f"_riv_b_{i}", (x, y_frame - 0.02, 0.36), (0.04, 0.035, 0.04), trim)


def build_water():
    hull = make_mat("w_hull", (0.11, 0.22, 0.32), metallic=0.72, roughness=0.32)
    trim = make_mat("w_trim", (0.55, 0.62, 0.68), metallic=0.85, roughness=0.28)
    deck = make_mat("w_deck", (0.10, 0.16, 0.20), metallic=0.4, roughness=0.55)
    roof = make_mat("w_roof", (0.08, 0.14, 0.20), metallic=0.6, roughness=0.4)
    snow = make_mat("w_snow", (0.82, 0.90, 0.95), roughness=0.35, emission=(0.65, 0.82, 1.0), em_str=0.25)
    rust = make_mat("w_rust", (0.34, 0.18, 0.10), roughness=0.8)
    window = make_mat("w_win", (0.62, 0.82, 0.90), roughness=0.08, alpha=0.45, emission=(0.5, 0.75, 0.9), em_str=0.15)
    lamp_mat = make_mat("w_lamp", (0.75, 0.95, 1.0), emission=(0.55, 0.9, 1.0), em_str=6.0)
    hanger = make_mat("w_hang", (0.2, 0.24, 0.28), metallic=0.6, roughness=0.4)
    glass = make_mat("w_glass", (0.65, 0.85, 0.92), metallic=0.05, roughness=0.05, alpha=0.28)
    water = make_mat("w_water", (0.15, 0.75, 0.9), roughness=0.15, emission=(0.2, 0.85, 1.0), em_str=3.2)
    pipe_mat = make_mat("w_pipe", (0.45, 0.5, 0.55), metallic=0.9, roughness=0.3)
    band = make_mat("w_band", (0.7, 0.74, 0.78), metallic=0.95, roughness=0.22)
    build_shell("water", hull, trim, deck, roof, snow, rust, window, lamp_mat, hanger, warm=True)
    # Three filtration drums seen end-on (axis along Y → circles in the elevation)
    rot_y = (math.pi / 2, 0, 0)
    xs = (-3.35, 0.15, 3.55)
    for i, x in enumerate(xs):
        add_cyl(f"water_glass_{i}", (x, 0.20, 2.05), 1.18, 0.42, glass, rot=rot_y, verts=24)
        add_cyl(f"water_core_{i}", (x, -0.08, 2.05), 0.92, 0.36, water, rot=rot_y, verts=24)
        add_torus(f"water_band_a_{i}", (x, -0.05, 2.05), 1.2, 0.045, band, rot=rot_y)
        add_torus(f"water_band_b_{i}", (x, -0.05, 2.05), 0.72, 0.03, band, rot=rot_y)
        add_cyl(f"water_hub_{i}", (x, -0.28, 2.05), 0.16, 0.2, trim, rot=rot_y, verts=12)
        # Valve wheel on the near face
        add_torus(f"water_valve_{i}", (x, -0.4, 2.05), 0.28, 0.03, hanger, rot=rot_y)
    # Heavy connecting pipes between drums
    for i in range(2):
        x0, x1 = xs[i], xs[i + 1]
        pipe(f"water_top_{i}", (x0 + 0.7, -0.35, 3.05), (x1 - 0.7, -0.35, 3.05), 0.09, pipe_mat)
        pipe(f"water_bot_{i}", (x0 + 0.7, -0.35, 1.05), (x1 - 0.7, -0.35, 1.05), 0.09, pipe_mat)
        pipe(f"water_riser_a_{i}", (x0, -0.35, 2.9), (x0, -0.35, 3.15), 0.07, pipe_mat)
        pipe(f"water_riser_b_{i}", (x1, -0.35, 0.95), (x1, -0.35, 1.2), 0.07, pipe_mat)
    # Manifold drops at each end
    pipe("water_in", (-5.5, -0.2, 0.7), (-3.35, -0.35, 1.05), 0.08, pipe_mat)
    pipe("water_out", (3.55, -0.35, 3.05), (5.5, -0.15, 3.5), 0.08, pipe_mat)
    # Gauge cluster in the right-hand gap, clear of the drums
    add_box("water_panel", (5.15, -0.2, 1.15), (0.55, 0.12, 0.9), trim)
    add_cyl("water_gauge", (5.15, -0.3, 1.25), 0.16, 0.08, water, rot=rot_y, verts=12)
    # Roof cistern (reads above the shell)
    add_cyl("water_cistern", (1.3, 0.05, HT + 0.48), 0.32, 2.4, trim, rot=(0, math.pi / 2, 0), verts=14)


def build_industrial():
    hull = make_mat("i_hull", (0.16, 0.12, 0.10), metallic=0.78, roughness=0.42)
    trim = make_mat("i_trim", (0.28, 0.24, 0.20), metallic=0.7, roughness=0.38)
    deck = make_mat("i_deck", (0.14, 0.11, 0.09), metallic=0.35, roughness=0.7)
    roof = make_mat("i_roof", (0.10, 0.09, 0.08), metallic=0.55, roughness=0.5)
    snow = make_mat("i_snow", (0.75, 0.8, 0.82), roughness=0.4, emission=(0.6, 0.75, 0.9), em_str=0.18)
    rust = make_mat("i_rust", (0.42, 0.18, 0.08), roughness=0.85)
    window = make_mat("i_win", (0.85, 0.55, 0.25), roughness=0.2, alpha=0.55, emission=(1.0, 0.55, 0.15), em_str=0.35)
    lamp_mat = make_mat("i_lamp", (1.0, 0.7, 0.35), emission=(1.0, 0.62, 0.22), em_str=5.5)
    hanger = make_mat("i_hang", (0.22, 0.18, 0.14), metallic=0.65, roughness=0.4)
    crate_a = make_mat("i_crate_a", (0.32, 0.22, 0.12), roughness=0.75)
    crate_b = make_mat("i_crate_b", (0.22, 0.24, 0.22), roughness=0.8)
    crate_c = make_mat("i_crate_c", (0.28, 0.16, 0.12), roughness=0.7)
    scrap = make_mat("i_scrap", (0.35, 0.36, 0.34), metallic=0.85, roughness=0.45)
    furnace = make_mat("i_furnace", (0.12, 0.10, 0.09), metallic=0.6, roughness=0.5)
    glow = make_mat("i_glow", (1.0, 0.45, 0.08), emission=(1.0, 0.42, 0.05), em_str=9.0)
    hopper_mat = make_mat("i_hop", (0.2, 0.18, 0.16), metallic=0.55, roughness=0.45)
    build_shell("ind", hull, trim, deck, roof, snow, rust, window, lamp_mat, hanger, warm=True)
    # Extra rivets so the iron hull reads as heavy plate
    y_back = DEP / 2 - 0.12
    for i, x in enumerate([(-5.2 + k * 0.48) for k in range(22)]):
        add_box(f"ind_riv_m_{i}", (x, y_back, 2.6), (0.05, 0.03, 0.05), trim)
    # Stacked scrap / cargo crates, lower left and upper left
    crates = [
        ((-4.3, -0.15, 0.55), (1.15, 0.8, 0.7), crate_a),
        ((-3.05, -0.2, 0.48), (0.95, 0.7, 0.55), crate_b),
        ((-4.15, -0.35, 1.2), (0.85, 0.65, 0.55), crate_c),
        ((-3.15, -0.3, 1.1), (0.7, 0.6, 0.5), crate_a),
        ((-4.4, -0.15, DECK_Z + 0.45), (1.0, 0.7, 0.6), crate_b),
        ((-3.2, -0.25, DECK_Z + 0.4), (0.9, 0.65, 0.5), crate_c),
        ((-3.9, -0.4, DECK_Z + 1.0), (0.7, 0.55, 0.45), scrap),
        ((-2.15, -0.2, 0.42), (0.6, 0.5, 0.42), scrap),
    ]
    for i, (loc, size, mat) in enumerate(crates):
        add_box(f"ind_crate_{i}", loc, size, mat)
        # strap
        add_box(f"ind_strap_{i}", (loc[0], loc[1] - size[1] / 2 - 0.01, loc[2]), (size[0] * 0.9, 0.03, 0.05), hanger)
    # Loose scrap billets
    for i, (x, z, w) in enumerate(((-1.55, 0.4, 0.55), (-1.7, 0.7, 0.35), (-1.35, 0.95, 0.4))):
        add_box(f"ind_billet_{i}", (x, -0.3, z), (w, 0.22, 0.14), scrap, rot=(0, 0, 0.3 * (i - 1)))
    # Foundry furnace, lower right-of-centre
    add_box("ind_furnace", (1.55, -0.05, 0.85), (1.7, 1.05, 1.35), furnace)
    add_box("ind_mouth", (1.55, -0.6, 0.7), (0.85, 0.08, 0.5), glow)
    add_box("ind_coal", (1.55, -0.25, 0.28), (1.3, 0.7, 0.12), rust)
    add_cyl("ind_flue", (1.55, 0.05, 1.85), 0.18, 0.8, trim, verts=10)
    add_cyl("ind_stack", (1.55, 0.05, HT + 0.55), 0.22, 1.15, furnace, verts=10)
    # Chimney glow cap
    add_cyl("ind_capglow", (1.55, 0.05, HT + 1.15), 0.18, 0.12, glow, verts=10)
    # Recycling hoppers above the furnace and on the upper deck
    add_cone("ind_hop_1", (3.55, -0.1, 1.15), 0.7, 0.22, 1.15, hopper_mat)
    add_box("ind_hop_rim", (3.55, -0.1, 1.75), (1.45, 0.9, 0.1), trim)
    add_cone("ind_hop_2", (3.7, -0.15, DECK_Z + 1.05), 0.62, 0.18, 1.0, hopper_mat)
    add_box("ind_hop_rim2", (3.7, -0.15, DECK_Z + 1.58), (1.3, 0.8, 0.08), trim)
    # Infeed conveyor between crates and furnace
    add_box("ind_belt", (-0.15, -0.15, 0.85), (1.5, 0.45, 0.1), hanger)
    add_cyl("ind_roll_a", (-0.8, -0.15, 0.85), 0.12, 0.5, trim, rot=(math.pi / 2, 0, 0), verts=10)
    add_cyl("ind_roll_b", (0.5, -0.15, 0.85), 0.12, 0.5, trim, rot=(math.pi / 2, 0, 0), verts=10)
    # Amber melt in a crucible
    add_cyl("ind_crucible", (2.7, -0.45, 0.55), 0.28, 0.35, furnace, verts=12)
    add_cyl("ind_melt", (2.7, -0.45, 0.7), 0.22, 0.12, glow, verts=12)


def _gear(name, loc, radius, thickness, teeth, mat, zrot=0.0):
    """Disk in the XZ plane (axis along Y) with block teeth."""
    rot_y = (math.pi / 2, 0, zrot)
    add_cyl(name + "_disk", (loc[0], loc[1], loc[2]), radius, thickness, mat, rot=rot_y, verts=20)
    add_cyl(name + "_hub", (loc[0], loc[1] - 0.04, loc[2]), radius * 0.22, thickness + 0.06, mat, rot=rot_y, verts=12)
    for i in range(teeth):
        ang = zrot + i * (2 * math.pi / teeth)
        tx = loc[0] + math.cos(ang) * (radius + 0.07)
        tz = loc[2] + math.sin(ang) * (radius + 0.07)
        add_box(
            f"{name}_t_{i}",
            (tx, loc[1] - 0.02, tz),
            (0.12, thickness * 0.85, 0.14),
            mat,
            rot=(0, 0, ang),
        )


def build_engineering():
    hull = make_mat("e_hull", (0.18, 0.20, 0.22), metallic=0.7, roughness=0.36)
    trim = make_mat("e_trim", (0.4, 0.42, 0.44), metallic=0.75, roughness=0.32)
    deck = make_mat("e_deck", (0.22, 0.16, 0.10), roughness=0.72)
    roof = make_mat("e_roof", (0.12, 0.13, 0.14), metallic=0.6, roughness=0.4)
    snow = make_mat("e_snow", (0.8, 0.88, 0.92), roughness=0.35, emission=(0.6, 0.78, 0.95), em_str=0.2)
    rust = make_mat("e_rust", (0.4, 0.2, 0.1), roughness=0.8)
    window = make_mat("e_win", (0.95, 0.8, 0.5), roughness=0.15, alpha=0.5, emission=(1.0, 0.75, 0.4), em_str=0.4)
    lamp_mat = make_mat("e_lamp", (1.0, 0.78, 0.45), emission=(1.0, 0.7, 0.35), em_str=6.5)
    hanger = make_mat("e_hang", (0.25, 0.2, 0.14), metallic=0.5, roughness=0.45)
    brass = make_mat("e_brass", (0.78, 0.55, 0.22), metallic=1.0, roughness=0.28)
    steel = make_mat("e_steel", (0.55, 0.56, 0.58), metallic=0.95, roughness=0.25)
    wood = make_mat("e_wood", (0.34, 0.2, 0.1), roughness=0.7)
    forge = make_mat("e_forge", (1.0, 0.5, 0.12), emission=(1.0, 0.45, 0.08), em_str=8.0)
    dark = make_mat("e_dark", (0.08, 0.07, 0.06), roughness=0.6)
    build_shell("eng", hull, trim, deck, roof, snow, rust, window, lamp_mat, hanger, warm=True)
    # Giant brass flywheel — circular in the side elevation
    add_torus("eng_fly", (-2.55, -0.05, 1.15), 1.05, 0.11, brass, rot=(math.pi / 2, 0, 0))
    for i in range(4):
        ang = i * math.pi / 4
        add_box(
            f"eng_spoke_{i}",
            (-2.55, -0.16, 1.15),
            (1.85, 0.06, 0.1),
            brass,
            rot=(0, 0, ang),
        )
    add_cyl("eng_fly_hub", (-2.55, -0.2, 1.15), 0.22, 0.2, steel, rot=(math.pi / 2, 0, 0), verts=14)
    # Meshing gears to the right of the flywheel, still on the lower deck
    _gear("eng_g1", (-0.55, -0.1, 1.25), 0.48, 0.16, 10, brass, zrot=0.15)
    _gear("eng_g2", (0.45, -0.12, 0.72), 0.32, 0.14, 8, steel, zrot=0.0)
    # Upper-deck gear train (smaller)
    _gear("eng_g3", (-2.4, -0.12, DECK_Z + 0.85), 0.4, 0.12, 8, brass, zrot=0.4)
    _gear("eng_g4", (-1.45, -0.14, DECK_Z + 0.7), 0.26, 0.1, 8, steel, zrot=0.1)
    # Heavy workbench under the upper deck, right of the gears
    add_box("eng_bench", (2.15, -0.1, 0.78), (2.0, 0.75, 0.1), wood)
    add_box("eng_bench_leg_l", (1.3, -0.1, 0.42), (0.1, 0.55, 0.6), wood)
    add_box("eng_bench_leg_r", (3.0, -0.1, 0.42), (0.1, 0.55, 0.6), wood)
    # Tools on the bench (sit just above the top, toward camera)
    add_box("eng_vise", (1.45, -0.42, 0.95), (0.28, 0.22, 0.22), steel)
    add_cyl("eng_hammer", (1.95, -0.45, 0.92), 0.035, 0.55, hanger, rot=(0, math.pi / 2, 0.4), verts=8)
    add_box("eng_hammer_head", (2.18, -0.48, 0.98), (0.16, 0.08, 0.08), steel)
    add_box("eng_wrench", (2.45, -0.48, 0.9), (0.42, 0.06, 0.08), steel, rot=(0, 0, 0.5))
    add_cyl("eng_can", (2.85, -0.4, 0.95), 0.09, 0.22, rust, verts=10)
    # Warm forge at the right end
    add_box("eng_forge", (4.55, -0.05, 0.7), (1.05, 0.85, 1.05), dark)
    add_box("eng_forge_mouth", (4.55, -0.5, 0.62), (0.55, 0.08, 0.38), forge)
    add_box("eng_anvil", (3.7, -0.35, 0.48), (0.55, 0.28, 0.28), steel)
    # Upper shelf of parts
    add_box("eng_shelf", (2.6, 0.15, DECK_Z + 1.15), (2.3, 0.4, 0.06), wood)
    for i, x in enumerate((1.7, 2.15, 2.6, 3.15)):
        add_box(f"eng_bin_{i}", (x, -0.05, DECK_Z + 1.38), (0.32, 0.28, 0.32), hanger if i % 2 == 0 else rust)
    add_box("eng_draw", (4.5, -0.1, DECK_Z + 0.7), (0.9, 0.55, 0.7), wood)


def _bunk(name, x, z, frame, bed, blanket, width=1.45):
    y = -0.15
    add_box(name + "_slat", (x, y, z), (width, 0.62, 0.06), frame)
    add_box(name + "_pl", (x - width / 2 + 0.04, y, z + 0.28), (0.05, 0.05, 0.56), frame)
    add_box(name + "_pr", (x + width / 2 - 0.04, y, z + 0.28), (0.05, 0.05, 0.56), frame)
    add_box(name + "_matt", (x, y - 0.02, z + 0.1), (width - 0.1, 0.5, 0.08), bed)
    add_box(name + "_blank", (x + 0.08, y - 0.08, z + 0.16), (width * 0.62, 0.48, 0.045), blanket)
    add_box(name + "_pill", (x - width * 0.30, y - 0.08, z + 0.17), (0.26, 0.22, 0.07), bed)


def build_residential():
    hull = make_mat("r_hull", (0.26, 0.22, 0.18), metallic=0.35, roughness=0.5)
    trim = make_mat("r_trim", (0.45, 0.38, 0.26), metallic=0.25, roughness=0.48)
    deck = make_mat("r_deck", (0.4, 0.26, 0.14), roughness=0.68)
    roof = make_mat("r_roof", (0.16, 0.14, 0.12), metallic=0.4, roughness=0.5)
    snow = make_mat("r_snow", (0.86, 0.9, 0.92), roughness=0.3, emission=(0.65, 0.8, 0.95), em_str=0.2)
    rust = make_mat("r_rust", (0.38, 0.2, 0.12), roughness=0.75)
    window = make_mat("r_win", (1.0, 0.86, 0.6), roughness=0.12, alpha=0.4, emission=(1.0, 0.8, 0.5), em_str=0.55)
    lamp_mat = make_mat("r_lamp", (1.0, 0.8, 0.5), emission=(1.0, 0.72, 0.4), em_str=6.0)
    hanger = make_mat("r_hang", (0.3, 0.2, 0.1), roughness=0.6)
    timber = make_mat("r_timber", (0.45, 0.28, 0.14), roughness=0.65)
    bed = make_mat("r_bed", (0.75, 0.72, 0.64), roughness=0.8)
    blankets = [
        make_mat("r_bl_0", (0.55, 0.16, 0.14), roughness=0.75),
        make_mat("r_bl_1", (0.18, 0.28, 0.42), roughness=0.75),
        make_mat("r_bl_2", (0.62, 0.48, 0.2), roughness=0.7),
        make_mat("r_bl_3", (0.22, 0.38, 0.26), roughness=0.75),
        make_mat("r_bl_4", (0.4, 0.18, 0.28), roughness=0.75),
        make_mat("r_bl_5", (0.2, 0.22, 0.38), roughness=0.75),
    ]
    board = make_mat("r_board", (0.1, 0.32, 0.16), roughness=0.55)
    chalk = make_mat("r_chalk", (0.9, 0.92, 0.84), roughness=0.4, emission=(0.9, 0.95, 0.8), em_str=0.4)
    cloth = make_mat("r_cloth", (0.55, 0.2, 0.16), roughness=0.7)
    ceramic = make_mat("r_cer", (0.85, 0.82, 0.74), roughness=0.35)
    build_shell("res", hull, trim, deck, roof, snow, rust, window, lamp_mat, hanger, warm=True)
    # Timber lining strips on the far wall so the carriage feels lived-in
    y_back = DEP / 2 - 0.16
    for i, z in enumerate((0.6, 1.3, 2.7, 3.4)):
        add_box(f"res_plank_{i}", (0.2, y_back, z), (LEN - 1.6, 0.04, 0.18), timber)
    # Lower deck: two double-decker bunks on the left
    frame = timber
    bunks_lo = [(-3.7, 0.32), (-2.05, 0.32), (-3.7, 1.15), (-2.05, 1.15)]
    for i, (x, z) in enumerate(bunks_lo):
        _bunk(f"res_lo_{i}", x, z, frame, bed, blankets[i % 6], width=1.4)
    # Upper deck bunks
    bunks_hi = [(-3.7, DECK_Z + 0.28), (-2.05, DECK_Z + 0.28), (-3.7, DECK_Z + 1.05), (-2.05, DECK_Z + 1.05)]
    for i, (x, z) in enumerate(bunks_hi):
        _bunk(f"res_hi_{i}", x, z, frame, bed, blankets[(i + 2) % 6], width=1.4)
    # Communal dining table, lower deck centre-right
    add_box("res_table", (1.15, -0.12, 0.72), (2.15, 0.7, 0.08), timber)
    add_box("res_tleg_l", (0.25, -0.12, 0.4), (0.08, 0.55, 0.55), timber)
    add_box("res_tleg_r", (2.05, -0.12, 0.4), (0.08, 0.55, 0.55), timber)
    # Benches
    add_box("res_bench_a", (1.15, -0.55, 0.42), (1.9, 0.22, 0.08), timber)
    add_box("res_bench_b", (1.15, 0.28, 0.42), (1.9, 0.22, 0.08), timber)
    # Settings
    for i, x in enumerate((0.45, 1.05, 1.65)):
        add_cyl(f"res_bowl_{i}", (x, -0.15, 0.82), 0.1, 0.06, ceramic, verts=10)
        add_cyl(f"res_cup_{i}", (x + 0.28, -0.28, 0.84), 0.045, 0.08, ceramic, verts=8)
    add_box("res_cloth", (1.7, -0.2, 0.78), (0.35, 0.25, 0.02), cloth)
    # Green classroom chalkboard on the upper deck, right side
    add_box("res_board", (3.15, 0.55, DECK_Z + 1.05), (1.9, 0.05, 1.05), board)
    add_box("res_bframe", (3.15, 0.5, DECK_Z + 1.05), (2.05, 0.04, 1.18), timber)
    # Chalk marks
    add_box("res_ch1", (2.6, 0.46, DECK_Z + 1.25), (0.55, 0.02, 0.04), chalk)
    add_box("res_ch2", (2.85, 0.46, DECK_Z + 1.05), (0.35, 0.02, 0.035), chalk)
    add_box("res_ch3", (3.45, 0.46, DECK_Z + 0.85), (0.7, 0.02, 0.03), chalk)
    add_box("res_ch4", (3.2, 0.46, DECK_Z + 1.4), (0.25, 0.02, 0.2), chalk)
    # School bench in front of the board, still on the upper deck
    add_box("res_school", (3.2, -0.35, DECK_Z + 0.38), (1.7, 0.35, 0.08), timber)
    add_box("res_school_leg", (2.5, -0.35, DECK_Z + 0.2), (0.08, 0.28, 0.28), timber)
    add_box("res_school_leg2", (3.9, -0.35, DECK_Z + 0.2), (0.08, 0.28, 0.28), timber)
    # Pot-belly stove at the far right of the lower deck, clear of the table
    add_cyl("res_stove", (4.7, -0.15, 0.55), 0.28, 0.7, hanger, verts=12)
    add_cyl("res_stovepipe", (4.7, -0.15, 1.25), 0.07, 0.7, trim, verts=8)
    add_box("res_stove_glow", (4.7, -0.42, 0.45), (0.22, 0.06, 0.16), lamp_mat)


def build_rear():
    hull = make_mat("z_hull", (0.12, 0.11, 0.12), metallic=0.55, roughness=0.62)
    trim = make_mat("z_trim", (0.2, 0.18, 0.18), metallic=0.45, roughness=0.6)
    deck = make_mat("z_deck", (0.16, 0.13, 0.12), roughness=0.8)
    roof = make_mat("z_roof", (0.08, 0.08, 0.09), metallic=0.4, roughness=0.7)
    snow = make_mat("z_snow", (0.7, 0.76, 0.8), roughness=0.45, emission=(0.55, 0.7, 0.85), em_str=0.15)
    rust = make_mat("z_rust", (0.38, 0.16, 0.1), roughness=0.9)
    window = make_mat("z_win", (0.35, 0.22, 0.18), roughness=0.35, alpha=0.65, emission=(0.6, 0.25, 0.15), em_str=0.2)
    # Dim warm emergency lamps — weaker and redder than the other cars
    lamp_mat = make_mat("z_lamp", (1.0, 0.45, 0.25), emission=(1.0, 0.35, 0.18), em_str=2.4)
    hanger = make_mat("z_hang", (0.18, 0.14, 0.12), metallic=0.4, roughness=0.65)
    frame = make_mat("z_frame", (0.22, 0.16, 0.12), roughness=0.7)
    bed = make_mat("z_bed", (0.4, 0.36, 0.3), roughness=0.85)
    patches = [
        make_mat("z_p0", (0.35, 0.14, 0.12), roughness=0.8),
        make_mat("z_p1", (0.18, 0.2, 0.28), roughness=0.85),
        make_mat("z_p2", (0.42, 0.32, 0.16), roughness=0.8),
        make_mat("z_p3", (0.16, 0.22, 0.16), roughness=0.85),
        make_mat("z_p4", (0.28, 0.14, 0.2), roughness=0.8),
        make_mat("z_p5", (0.3, 0.28, 0.24), roughness=0.9),
    ]
    plate = make_mat("z_plate", (0.25, 0.14, 0.1), metallic=0.3, roughness=0.75)
    build_shell("rear", hull, trim, deck, roof, snow, rust, window, lamp_mat, hanger, warm=False)
    # Extra weary patches on hull and roof so the car reads weathered and cramped
    y_back = DEP / 2 - 0.14
    for i, (x, z, w, h) in enumerate(
        ((-4.6, 3.3, 0.8, 0.4), (-1.2, 0.85, 0.6, 0.35), (2.4, 3.6, 0.7, 0.3), (4.8, 1.1, 0.5, 0.55))
    ):
        add_box(f"rear_patch_{i}", (x, y_back, z), (w, 0.03, h), plate)
    add_box("rear_roof_patch", (2.2, -0.2, HT + 0.16), (1.4, 0.7, 0.05), rust)
    # Three tight columns of patched bunks. Four berths each, crossing both decks.
    # The shared deck sits farther back, so it shows between the columns.
    columns = (-2.6, 0.15, 2.9)
    levels = (0.30, 1.12, DECK_Z + 0.22, DECK_Z + 1.02)
    n = 0
    for cx in columns:
        for z in levels:
            _bunk(f"rear_bunk_{n}", cx, z, frame, bed, patches[n % 6], width=1.55)
            # Mismatched patch sewn onto the blanket
            add_box(
                f"rear_sew_{n}",
                (cx + 0.25, -0.42, z + 0.2),
                (0.28, 0.08, 0.06),
                patches[(n + 3) % 6],
            )
            n += 1
    # Cramped kit lockers squeezed at both ends
    add_box("rear_lock_l", (-5.15, -0.1, 0.7), (0.55, 0.4, 1.1), trim)
    add_box("rear_lock_r", (5.15, -0.1, 0.7), (0.55, 0.4, 1.1), trim)
    add_box("rear_lock_lu", (-5.15, -0.1, DECK_Z + 0.65), (0.55, 0.4, 0.9), rust)
    add_box("rear_lock_ru", (5.15, -0.1, DECK_Z + 0.65), (0.55, 0.4, 0.9), trim)
    # A few dim emergency lamps closer to camera so they read against the dark hull
    for i, (x, z) in enumerate(((-1.2, 1.7), (1.5, 1.7), (-1.2, 3.5), (1.5, 3.5), (4.3, 3.3))):
        add_uv(f"rear_em_{i}", (x, -0.7, z), 0.06, lamp_mat)
        add_box(f"rear_emstem_{i}", (x, -0.65, z + 0.1), (0.025, 0.025, 0.16), hanger)


def setup_lights(warm=True):
    # Key: warm practicals washing the open side
    bpy.ops.object.light_add(type="AREA", location=(0.0, -3.4, 2.3), rotation=(math.pi / 2, 0.0, 0.0))
    key = bpy.context.active_object
    key.name = "key_warm"
    key.data.shape = "RECTANGLE"
    key.data.size = 10.0
    key.data.size_y = 3.2
    key.data.color = (1.0, 0.72, 0.45) if warm else (0.85, 0.45, 0.32)
    key.data.energy = 420.0 if warm else 160.0
    # Cool frost rim from above the roof
    bpy.ops.object.light_add(
        type="AREA",
        location=(0.2, -2.2, 8.2),
        rotation=(math.radians(58), 0.0, 0.0),
    )
    rim = bpy.context.active_object
    rim.name = "frost_rim"
    rim.data.shape = "RECTANGLE"
    rim.data.size = 14.0
    rim.data.size_y = 2.4
    rim.data.color = (0.62, 0.8, 1.0)
    rim.data.energy = 700.0
    # Soft fill so the far wall is not black
    bpy.ops.object.light_add(type="AREA", location=(0.0, 3.5, 2.4), rotation=(-math.pi / 2, 0.0, 0.0))
    fill = bpy.context.active_object
    fill.name = "fill_back"
    fill.data.shape = "RECTANGLE"
    fill.data.size = 8.0
    fill.data.size_y = 3.0
    fill.data.color = (0.75, 0.85, 1.0)
    fill.data.energy = 80.0


def setup_world_and_render(png_path):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 4
    scene.render.film_transparent = True
    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass
    scene.render.resolution_x = 640
    scene.render.resolution_y = 380
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = png_path
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        if "Color" in bg.inputs:
            bg.inputs["Color"].default_value = (0.03, 0.045, 0.06, 1.0)
        if "Strength" in bg.inputs:
            bg.inputs["Strength"].default_value = 0.18


def setup_camera():
    xs, zs = [], []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        for corner in ob.bound_box:
            w = ob.matrix_world @ Vector(corner)
            xs.append(w.x)
            zs.append(w.z)
    minx, maxx = min(xs), max(xs)
    minz, maxz = min(zs), max(zs)
    cx = (minx + maxx) / 2.0
    cz = (minz + maxz) / 2.0
    width = (maxx - minx) * 1.06
    height = (maxz - minz) * 1.10
    aspect = 640.0 / 380.0
    # sensor_fit HORIZONTAL: ortho_scale is the view width.
    # View height is ortho_scale * (res_y / res_x).
    ortho = max(width, height * aspect)
    bpy.ops.object.camera_add(location=(cx, -16.0, cz), rotation=(math.pi / 2, 0.0, 0.0))
    cam = bpy.context.active_object
    cam.name = "cutaway_cam"
    cam.data.type = "ORTHO"
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.ortho_scale = ortho
    cam.data.clip_start = 0.01
    cam.data.clip_end = 80.0
    bpy.context.scene.camera = cam


def export_glb(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")


def render_png(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def build_one(cid, builder, warm=True):
    print(f"=== building {cid} ===", flush=True)
    reset_scene()
    builder()
    setup_lights(warm=warm)
    glb = os.path.join(GLB_DIR, f"{cid}.glb")
    png = os.path.join(PNG_DIR, f"{cid}.png")
    setup_world_and_render(png)
    setup_camera()
    export_glb(glb)
    print(f"exported {glb}", flush=True)
    render_png(png)
    print(f"rendered {png}", flush=True)


def main():
    os.makedirs(GLB_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    build_one("water", build_water, warm=True)
    build_one("industrial", build_industrial, warm=True)
    build_one("engineering", build_engineering, warm=True)
    build_one("residential", build_residential, warm=True)
    build_one("rear", build_rear, warm=False)
    print("ALL CARRIAGES DONE", flush=True)


if __name__ == "__main__":
    main()
