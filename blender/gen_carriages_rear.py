"""Rear-half carriages for The Last Meridian. Blender 5.3.1, self-contained.

Side cutaway, open on -Y. Train travels +X (right of frame). Orthographic
camera is locked so X[-4, +4] and Z[0, 4.75] fill a 960x570 frame with no
margin. Nothing extends below Z = 0 or above Z = 4.75.

    blender --background --python gen_carriages_rear.py
    blender --background --python gen_carriages_rear.py -- water
"""
import math
import os
import random
import struct
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = "/home/xhacker/revolution-car"
GLB_DIR = os.path.join(ROOT, "public", "models", "carriages")
PNG_DIR = os.path.join(ROOT, "public", "assets", "carriages")

X_MIN, X_MAX = -4.0, 4.0
Y_MIN, Y_MAX = -1.25, 1.25
Z_MIN, Z_MAX = 0.0, 4.75
FLOOR_Z = 0.22
DECK_Z = 2.28
DECK_BOT = 2.08
CEIL_Z = 4.52
INNER_L, INNER_R = -3.82, 3.82
BACK_IN, BACK_OUT = 1.15, 1.25

# Game ladderFx: even carriage index -> 0.84, odd -> 0.16 of the hull width.
LADDER_X = {
    "rear": -4.0 + 0.84 * 8.0,
    "residential": -4.0 + 0.16 * 8.0,
    "engineering": -4.0 + 0.84 * 8.0,
    "industrial": -4.0 + 0.16 * 8.0,
    "water": -4.0 + 0.84 * 8.0,
}
LADDER_GAP = 0.38

Y_HERO = -0.42
Y_MID = 0.05
Y_BACK = 0.78
Y_WALL = 1.08

UNIT = {}


def log(msg):
    print(msg, flush=True)


def reset_scene():
    global UNIT
    UNIT = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)


def enabled_input(node, name):
    for sock in node.inputs:
        if sock.name == name and sock.enabled:
            return sock
    raise KeyError("%s input %s" % (node.bl_idname, name))


def enabled_output(node, name):
    for sock in node.outputs:
        if sock.name == name and sock.enabled:
            return sock
    raise KeyError("%s output %s" % (node.bl_idname, name))


def set_sock(node, name, value):
    try:
        enabled_input(node, name).default_value = value
        return True
    except KeyError:
        return False


class Kit:
    def __init__(self, prefix):
        self.prefix = prefix
        self.n = 0
        self.col = bpy.context.scene.collection

    def _mesh(self, kind, segs):
        key = (kind, segs)
        if key in UNIT:
            return UNIT[key]
        me = bpy.data.meshes.new("unit_%s_%s" % (kind, segs))
        bm = bmesh.new()
        if kind == "cube":
            bmesh.ops.create_cube(bm, size=1.0)
        elif kind == "cyl":
            bmesh.ops.create_cone(
                bm, cap_ends=True, segments=segs, radius1=0.5, radius2=0.5, depth=1.0
            )
            for face in bm.faces:
                face.smooth = True
        elif kind == "sph":
            bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(8, segs // 2), radius=0.5)
            for face in bm.faces:
                face.smooth = True
        elif kind == "cone":
            bmesh.ops.create_cone(
                bm, cap_ends=True, segments=segs, radius1=0.5, radius2=0.0, depth=1.0
            )
        else:
            raise RuntimeError(kind)
        bm.to_mesh(me)
        bm.free()
        UNIT[key] = me
        return me

    def _spawn(self, kind, loc, scale, mat, rot, segs):
        self.n += 1
        me = self._mesh(kind, segs).copy()
        if mat is not None:
            me.materials.append(mat)
        ob = bpy.data.objects.new("%s_%d" % (self.prefix, self.n), me)
        ob.location = loc
        ob.scale = scale
        ob.rotation_euler = rot
        self.col.objects.link(ob)
        return ob

    def box(self, loc, size, mat, rot=(0.0, 0.0, 0.0)):
        return self._spawn("cube", loc, size, mat, rot, 0)

    def cyl(self, loc, diameter, length, mat, rot=(0.0, 0.0, 0.0), segs=16):
        return self._spawn("cyl", loc, (diameter, diameter, length), mat, rot, segs)

    def sph(self, loc, diameter, mat, segs=14):
        return self._spawn("sph", loc, (diameter, diameter, diameter), mat, (0.0, 0.0, 0.0), segs)

    def cone(self, loc, diameter, height, mat, rot=(0.0, 0.0, 0.0), segs=12):
        return self._spawn("cone", loc, (diameter, diameter, height), mat, rot, segs)

    def torus(self, loc, major, minor, mat, rot=(0.0, 0.0, 0.0), major_seg=14, minor_seg=6):
        self.n += 1
        me = bpy.data.meshes.new("%s_torus_%d" % (self.prefix, self.n))
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=False, segments=minor_seg, radius=minor)
        for vert in bm.verts:
            vert.co.x += major
        bmesh.ops.spin(
            bm,
            geom=list(bm.verts) + list(bm.edges),
            angle=math.tau,
            steps=major_seg,
            axis=Vector((0.0, 0.0, 1.0)),
            cent=Vector((0.0, 0.0, 0.0)),
        )
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        for face in bm.faces:
            face.smooth = True
        bm.to_mesh(me)
        bm.free()
        if mat is not None:
            me.materials.append(mat)
        ob = bpy.data.objects.new("%s_%d" % (self.prefix, self.n), me)
        ob.location = loc
        ob.rotation_euler = rot
        self.col.objects.link(ob)
        return ob

    def pipe(self, a, b, radius, mat, segs=10):
        a = Vector(a)
        b = Vector(b)
        d = b - a
        length = d.length
        if length < 1e-5:
            return None
        quat = d.to_track_quat("Z", "Y")
        return self.cyl((a + b) * 0.5, radius * 2.0, length, mat, rot=quat.to_euler(), segs=segs)


def pbr(
    name,
    color,
    metallic=0.0,
    roughness=0.45,
    bump=0.04,
    noise_scale=5.0,
    rough_jitter=0.12,
    color_jitter=0.55,
    emit=None,
    emit_strength=0.0,
    alpha=1.0,
    transmission=0.0,
    ior=1.5,
    wave_scale=0.0,
    sheen=0.0,
    coat=0.0,
    thin=False,
):
    """Weathered Principled material. Noise (and optional wave) drives roughness, color, and bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = None
    for node in nodes:
        if node.type == "BSDF_PRINCIPLED":
            bsdf = node
            break
    if bsdf is None:
        return mat

    geo = nodes.new("ShaderNodeNewGeometry")
    pos = enabled_output(geo, "Position")

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 2.0
    noise.inputs["Roughness"].default_value = 0.55
    noise.inputs["Distortion"].default_value = 0.18
    links.new(pos, enabled_input(noise, "Vector"))

    rough_map = nodes.new("ShaderNodeMapRange")
    set_sock(rough_map, "From Min", 0.32)
    set_sock(rough_map, "From Max", 0.74)
    set_sock(rough_map, "To Min", max(0.02, roughness - rough_jitter))
    set_sock(rough_map, "To Max", min(0.98, roughness + rough_jitter))
    links.new(enabled_output(noise, "Factor"), enabled_input(rough_map, "Value"))
    links.new(enabled_output(rough_map, "Result"), enabled_input(bsdf, "Roughness"))

    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    dark = tuple(max(0.0, min(1.0, c * color_jitter)) for c in color)
    mix.inputs[6].default_value = (color[0], color[1], color[2], 1.0)
    mix.inputs[7].default_value = (dark[0], dark[1], dark[2], 1.0)
    tint = noise
    if wave_scale > 0.0:
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.inputs["Scale"].default_value = wave_scale
        wave.inputs["Distortion"].default_value = 2.2
        wave.inputs["Detail"].default_value = 2.0
        wave.inputs["Detail Scale"].default_value = 1.1
        links.new(pos, enabled_input(wave, "Vector"))
        tint = wave
    mix_map = nodes.new("ShaderNodeMapRange")
    set_sock(mix_map, "From Min", 0.30)
    set_sock(mix_map, "From Max", 0.72)
    set_sock(mix_map, "To Min", 0.0)
    set_sock(mix_map, "To Max", 1.0)
    links.new(enabled_output(tint, "Factor"), enabled_input(mix_map, "Value"))
    links.new(enabled_output(mix_map, "Result"), mix.inputs[0])
    links.new(mix.outputs[2], enabled_input(bsdf, "Base Color"))

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = 0.55
    bump_node.inputs["Distance"].default_value = bump
    links.new(enabled_output(tint, "Factor"), enabled_input(bump_node, "Height"))
    links.new(enabled_output(bump_node, "Normal"), enabled_input(bsdf, "Normal"))

    set_sock(bsdf, "Metallic", metallic)
    set_sock(bsdf, "Specular IOR Level", 0.45 if metallic > 0.35 else 0.28)
    set_sock(bsdf, "IOR", ior)
    set_sock(bsdf, "Alpha", alpha)
    if coat > 0.0:
        set_sock(bsdf, "Coat Weight", coat)
        set_sock(bsdf, "Coat Roughness", 0.28)
    if sheen > 0.0:
        set_sock(bsdf, "Sheen Weight", sheen)
        set_sock(bsdf, "Sheen Roughness", 0.55)
    if transmission > 0.0:
        set_sock(bsdf, "Transmission Weight", transmission)
        if thin:
            set_sock(bsdf, "Thin Wall", True)
    if emit is not None and emit_strength > 0.0:
        emit_v = (emit[0], emit[1], emit[2], 1.0)
        if not set_sock(bsdf, "Emission Color", emit_v):
            set_sock(bsdf, "Emission", emit_v)
        set_sock(bsdf, "Emission Strength", emit_strength)
    if alpha < 0.999 or transmission > 0.0:
        if hasattr(mat, "surface_render_method"):
            try:
                mat.surface_render_method = "BLENDED"
            except Exception:
                pass
        if hasattr(mat, "blend_method"):
            try:
                mat.blend_method = "BLEND"
            except Exception:
                pass
    return mat


def add_light(name, kind, loc, energy, color, size=1.0, size_y=None, rot=(0.0, 0.0, 0.0)):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    if kind == "AREA":
        data.shape = "RECTANGLE"
        data.size = size
        data.size_y = size if size_y is None else size_y
    elif kind == "POINT":
        data.shadow_soft_size = size
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob)
    return ob


def sit(base, height):
    return base + height * 0.5


def deck_spans(ladder_x):
    g0 = ladder_x - LADDER_GAP
    g1 = ladder_x + LADDER_GAP
    return [(INNER_L, g0), (g1, INNER_R)]


def avoid(x, ladder_x, pad=0.46):
    return abs(x - ladder_x) > pad


# ---------------------------------------------------------------------------
# Shared shell
# ---------------------------------------------------------------------------

def rivet_row(k, x0, x1, y, z, mat, step=0.34, diameter=0.028):
    x = x0
    while x <= x1 + 1e-6:
        k.cyl((x, y, z), diameter, 0.016, mat, rot=(math.pi / 2, 0.0, 0.0), segs=8)
        x += step


def build_shell(k, m, ladder_x, fascia="steel", stripe=False):
    """Hull, decks, bulkheads, ribs, windows, ladder, conduits, strip lights.

    fascia: material key for the mezzanine walking surface.
    stripe: yellow/black hazard fascia and wall bands (industrial).
    """
    # Solid bands that close the ortho frame: floor Z 0..0.22, roof Z 4.52..4.75,
    # end bulkheads X ±3.82..±4.0. Near face is inset so detail plates can sit in front.
    k.box((0.0, 0.05, 0.11), (8.0, 2.30, 0.22), m["floor_body"])
    k.box((0.0, 0.05, 4.635), (8.0, 2.30, 0.23), m["roof"])
    k.box((-3.91, 0.05, sit(FLOOR_Z, CEIL_Z - FLOOR_Z)), (0.18, 2.30, CEIL_Z - FLOOR_Z), m["hull"])
    k.box((3.91, 0.05, sit(FLOOR_Z, CEIL_Z - FLOOR_Z)), (0.18, 2.30, CEIL_Z - FLOOR_Z), m["hull"])

    # Near elevation of the floor: bottom chord, web, top plate, rivets. Stays inside Z 0..0.22.
    k.box((0.0, -1.16, 0.03), (8.0, 0.08, 0.06), m["girder"])
    k.box((0.0, -1.18, 0.105), (8.0, 0.045, 0.09), m["web"])
    k.box((0.0, -1.155, 0.19), (8.0, 0.09, 0.06), m["floor_top"])
    rivet_row(k, -3.85, 3.85, -1.205, 0.185, m["rivet"], step=0.36)
    x = -3.55
    while x <= 3.55:
        k.box((x, -1.195, 0.09), (0.045, 0.05, 0.14), m["girder"])
        x += 0.72

    # Roof fascia, panel seams, rivets. Outer skin tops out at Z = 4.75.
    k.box((0.0, -1.16, 4.70), (8.0, 0.08, 0.10), m["roof_trim"])
    k.box((0.0, -1.175, 4.60), (8.0, 0.04, 0.08), m["web"])
    k.box((0.0, -1.15, 4.545), (8.0, 0.10, 0.05), m["roof"])
    seam = -3.2
    while seam <= 3.2:
        k.box((seam, -1.20, 4.635), (0.03, 0.04, 0.20), m["rivet"])
        seam += 1.05
    rivet_row(k, -3.85, 3.85, -1.205, 4.68, m["rivet"], step=0.40, diameter=0.026)

    # Far wall, interior liner, vertical ribs.
    k.box((0.0, 1.20, sit(FLOOR_Z, CEIL_Z - FLOOR_Z)), (INNER_R - INNER_L + 0.02, 0.10, CEIL_Z - FLOOR_Z), m["wall"])
    k.box((0.0, 1.135, 2.40), (7.45, 0.025, 4.05), m["liner"])
    for sx in (-3.25, -2.15, -1.05, 0.05, 1.15, 2.25, 3.30):
        k.box((sx, Y_WALL, 2.40), (0.055, 0.045, 4.05), m["strut"])
        rivet_row(k, sx, sx, Y_WALL - 0.03, 0.55, m["rivet"], step=10.0)
        for zz in (0.7, 1.5, 2.7, 3.5, 4.2):
            k.cyl((sx, Y_WALL - 0.035, zz), 0.03, 0.012, m["rivet"], rot=(math.pi / 2, 0.0, 0.0), segs=8)

    # End bulkhead inner plates + rivets, proud of the wall so the car reads as a closed steel body.
    for sign in (-1.0, 1.0):
        px = sign * 3.72
        k.box((px, 0.15, 2.40), (0.10, 2.05, 4.15), m["bulk"])
        k.box((px - sign * 0.04, -0.55, 2.40), (0.045, 0.10, 4.20), m["frame"])
        for zz in (0.55, 1.25, 1.95, 2.65, 3.35, 4.05):
            k.cyl((px - sign * 0.02, -0.15, zz), 0.04, 0.016, m["rivet"], rot=(0.0, math.pi / 2, 0.0), segs=8)
            k.cyl((px - sign * 0.02, 0.55, zz), 0.04, 0.016, m["rivet"], rot=(0.0, math.pi / 2, 0.0), segs=8)

    # Cutaway frame on the open side, inside the aperture so it does not hide the roof or floor bands.
    k.box((0.0, -1.16, 4.44), (7.35, 0.05, 0.055), m["frame"])
    k.box((0.0, -1.17, 0.30), (7.35, 0.045, 0.045), m["frame"])
    for px in (-3.58, 3.58):
        k.box((px, -1.175, 2.38), (0.07, 0.05, 4.10), m["frame"])

    # Mezzanine: I-beam sandwich, surface exactly at Z = 2.28, recess for the ladder.
    spans = deck_spans(ladder_x)
    for x0, x1 in spans:
        cx = (x0 + x1) * 0.5
        w = x1 - x0
        k.box((cx, 0.42, 2.18), (w, 1.35, 0.20), m["deck_body"])
        k.box((cx, -0.72, 2.255), (w, 0.85, 0.05), m[fascia])
        k.box((cx, -0.78, 2.11), (w, 0.55, 0.06), m["girder"])
        k.box((cx, -0.95, 2.175), (w, 0.08, 0.09), m["web"])
        rivet_row(k, x0 + 0.12, x1 - 0.12, -1.12, 2.25, m["rivet"], step=0.32, diameter=0.024)
        # Back handrail, kept off the open face so the upper room stays readable.
        posts = int(max(2, w / 0.85))
        for i in range(posts):
            px = x0 + (i + 0.5) * w / posts
            k.box((px, 0.98, sit(DECK_Z, 0.72)), (0.03, 0.03, 0.72), m["rail"])
        k.cyl((cx, 0.98, DECK_Z + 0.70), 0.028, w * 0.96, m["rail"], rot=(0.0, math.pi / 2, 0.0), segs=8)
        k.cyl((cx, 0.98, DECK_Z + 0.38), 0.02, w * 0.96, m["rail"], rot=(0.0, math.pi / 2, 0.0), segs=8)
        # Side stanchions at the span ends.
        for px in (x0 + 0.04, x1 - 0.04):
            k.box((px, 0.15, sit(DECK_Z, 0.62)), (0.03, 0.03, 0.62), m["rail"])
        # Recessed strip under the slab, centered on Z = 2.05.
        k.box((cx, -0.15, 2.05), (max(0.4, w * 0.62), 0.10, 0.025), m["strip"])
        k.box((cx, 0.55, 2.05), (max(0.3, w * 0.40), 0.06, 0.02), m["strip"])

    if stripe:
        for x0, x1 in spans:
            paint_stripes(k, x0, x1, -1.02, 2.175, 0.20, 0.02, m["hazard"], m["hazard_k"])
        paint_stripes(k, INNER_L + 0.05, INNER_R - 0.05, Y_WALL - 0.02, 0.52, 0.16, 0.02, m["hazard"], m["hazard_k"])
        paint_stripes(k, INNER_L + 0.05, INNER_R - 0.05, Y_WALL - 0.02, 2.55, 0.14, 0.02, m["hazard"], m["hazard_k"])

    # Ladder, lower tread at the floor surface, top tread at the mezzanine.
    lx = ladder_x
    ly = 0.02
    k.box((lx - 0.15, ly, sit(FLOOR_Z, DECK_Z - FLOOR_Z)), (0.035, 0.04, DECK_Z - FLOOR_Z), m["rail"])
    k.box((lx + 0.15, ly, sit(FLOOR_Z, DECK_Z - FLOOR_Z)), (0.035, 0.04, DECK_Z - FLOOR_Z), m["rail"])
    z = FLOOR_Z + 0.22
    while z < DECK_Z - 0.06:
        k.box((lx, ly, z), (0.30, 0.03, 0.022), m["rail"])
        z += 0.26
    k.box((lx, ly + 0.15, DECK_Z + 0.01), (0.42, 0.28, 0.02), m["girder"])

    # Overhead conduit, both rooms. Drops stop above head height.
    k.pipe((-3.65, 0.92, 4.34), (3.65, 0.92, 4.34), 0.035, m["copper"])
    k.pipe((-3.65, 0.62, 4.26), (3.55, 0.62, 4.26), 0.022, m["iron"])
    k.pipe((-3.6, 0.35, 1.98), (lx - 0.55, 0.35, 1.98), 0.028, m["iron"])
    k.pipe((lx + 0.55, 0.35, 1.98), (3.6, 0.35, 1.98), 0.028, m["iron"])
    for dx in (-2.4, 0.4, 2.6):
        if not avoid(dx, ladder_x, 0.35):
            continue
        k.pipe((dx, 0.92, 4.34), (dx, 0.92, 3.55), 0.018, m["copper"])
        k.box((dx, 0.55, 4.40), (0.55, 0.08, 0.025), m["strip_cool"])

    windows_for(k, m)

    # Practical strip lights under the mezzanine and a cool wash from the open side.
    for x0, x1 in spans:
        cx = (x0 + x1) * 0.5
        add_light(
            k.prefix + "_strip_%d" % int(cx * 10),
            "AREA",
            (cx, -0.20, 2.02),
            55.0,
            m["strip_color"],
            size=max(0.8, (x1 - x0) * 0.55),
            size_y=0.18,
            rot=(0.0, 0.0, 0.0),
        )
    add_light(
        k.prefix + "_fill",
        "AREA",
        (0.0, -3.6, 2.35),
        28.0,
        (0.55, 0.68, 0.88),
        size=7.5,
        size_y=3.6,
        rot=(math.pi / 2, 0.0, 0.0),
    )
    add_light(
        k.prefix + "_upper",
        "AREA",
        (0.2, -0.15, 4.42),
        22.0,
        (0.85, 0.88, 1.0),
        size=5.5,
        size_y=0.35,
        rot=(0.0, 0.0, 0.0),
    )


def paint_stripes(k, x0, x1, y, z, height, depth, yellow, black, step=0.16):
    x = x0
    i = 0
    while x < x1 - 1e-4:
        w = min(step, x1 - x)
        k.box((x + w * 0.5, y, z), (w, depth, height), yellow if i % 2 == 0 else black)
        x += w
        i += 1


def windows_for(k, m):
    """Frost-rimmed glazing on the far wall. Portholes or panoramic bars."""
    kind = m.get("window_kind", "panorama")
    if kind == "porthole":
        centers = [(-2.4, 3.85), (-0.8, 3.95), (0.85, 3.85), (2.45, 3.70), (-2.4, 1.35), (1.15, 1.25)]
        for x, z in centers:
            porthole(k, x, z, 0.30, m)
    else:
        uppers = [(-2.45, 3.95), (-0.55, 4.00), (1.35, 3.95)]
        lowers = [(-3.05, 1.40), (0.15, 1.30), (2.55, 1.35)]
        for x, z in uppers:
            pane(k, x, z, 1.15, 0.42, m)
        for x, z in lowers:
            pane(k, x, z, 0.85, 0.48, m)


def pane(k, x, z, w, h, m):
    y = 1.125
    k.box((x, y, z), (w + 0.08, 0.03, h + 0.08), m["frost"])
    k.box((x, y - 0.02, z), (w, 0.02, h), m["glass"])
    k.box((x, y - 0.035, z), (w * 0.92, 0.012, h * 0.88), m["twilight"])


def porthole(k, x, z, radius, m):
    y = 1.12
    k.torus((x, y, z), radius + 0.02, 0.028, m["frost"], rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((x, y - 0.02, z), radius * 1.85, 0.025, m["glass"], rot=(math.pi / 2, 0.0, 0.0), segs=20)
    k.cyl((x, y - 0.04, z), radius * 1.55, 0.012, m["twilight"], rot=(math.pi / 2, 0.0, 0.0), segs=20)


def dial(k, x, y, z, radius, m, needle=0.4):
    k.cyl((x, y, z), radius * 2.0, 0.03, m["dial"], rot=(math.pi / 2, 0.0, 0.0), segs=16)
    k.torus((x, y - 0.02, z), radius, 0.012, m["brass"], rot=(math.pi / 2, 0.0, 0.0))
    k.box((x, y - 0.04, z), (radius * 1.3, 0.008, 0.012), m["needle"], rot=(0.0, needle, 0.0))
    k.cyl((x, y - 0.045, z), radius * 0.18, 0.012, m["brass"], rot=(math.pi / 2, 0.0, 0.0), segs=8)


def valve(k, x, y, z, m, wheel=0.10):
    k.box((x, y, z), (0.10, 0.08, 0.10), m["brass"])
    k.torus((x, y - 0.07, z), wheel, 0.012, m["brass"], rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((x, y - 0.04, z), 0.016, 0.06, m["iron"], rot=(math.pi / 2, 0.0, 0.0), segs=8)


def gear(k, x, y, z, radius, thick, m, spokes=6, teeth=14):
    k.cyl((x, y, z), radius * 2.0, thick, m, rot=(math.pi / 2, 0.0, 0.0), segs=24)
    k.cyl((x, y - thick * 0.55, z), radius * 0.28, thick * 0.45, m, rot=(math.pi / 2, 0.0, 0.0), segs=12)
    for i in range(spokes):
        ang = i * math.pi / spokes
        k.box((x, y - 0.004, z), (radius * 1.55, thick * 0.35, radius * 0.10), m, rot=(0.0, ang, 0.0))
    for i in range(teeth):
        a = i * 2.0 * math.pi / teeth
        tx = x + math.cos(a) * radius * 0.96
        tz = z + math.sin(a) * radius * 0.96
        k.box((tx, y, tz), (radius * 0.22, thick * 0.95, radius * 0.18), m, rot=(0.0, -a, 0.0))


def crate(k, x, y, z, w, h, d, m, band=None):
    k.box((x, y, sit(z, h)), (w, d, h), m)
    if band is not None:
        k.box((x, y - d * 0.5 - 0.004, sit(z, h)), (w * 0.92, 0.012, h * 0.12), band)
        k.box((x, y - d * 0.5 - 0.004, z + h * 0.22), (w * 1.02, 0.012, 0.025), band)


def drum(k, x, y, z, radius, height, m, band):
    k.cyl((x, y, sit(z, height)), radius * 2.0, height, m, segs=16)
    k.cyl((x, y - 0.02, sit(z, height)), radius * 2.08, height * 0.12, band, segs=16)
    k.cyl((x, y - 0.02, z + height * 0.78), radius * 2.06, 0.025, band, segs=16)
    k.cyl((x, y - 0.02, z + height * 0.22), radius * 2.06, 0.025, band, segs=16)


def bunk(k, x, y, z, m, mattress, blanket, pillow, width=1.25, depth=0.42):
    """One berth. z is the deck or rail the mattress sits on."""
    k.box((x, y, z + 0.04), (width, depth, 0.045), m["iron"])
    k.box((x - width * 0.48, y, z + 0.16), (0.04, depth, 0.28), m["iron"])
    k.box((x + width * 0.48, y, z + 0.16), (0.04, depth, 0.28), m["iron"])
    k.box((x, y, z + 0.10), (width * 0.94, depth * 0.92, 0.07), mattress)
    k.box((x + width * 0.12, y - 0.02, z + 0.15), (width * 0.55, depth * 0.88, 0.045), blanket)
    k.box((x - width * 0.32, y - 0.03, z + 0.16), (0.28, depth * 0.7, 0.08), pillow)


def lamp_cage(k, x, y, z, m, glow, energy=18.0, color=(1.0, 0.72, 0.42)):
    k.cyl((x, y, z + 0.10), 0.012, 0.16, m["iron"], segs=6)
    k.sph((x, y, z), 0.07, glow, segs=12)
    k.torus((x, y, z), 0.09, 0.008, m["iron"], rot=(math.pi / 2, 0.0, 0.0))
    k.torus((x, y, z), 0.09, 0.008, m["iron"], rot=(0.0, 0.0, 0.0))
    add_light(k.prefix + "_lamp_%d" % k.n, "POINT", (x, y - 0.05, z), energy, color, size=0.12)


def common_materials(prefix, wall, liner, floor_top, fascia_color, strip_color, window_kind):
    def N(suffix):
        return prefix + "_" + suffix

    m = {
        "hull": pbr(N("hull"), (0.09, 0.10, 0.11), metallic=0.82, roughness=0.42, bump=0.03, noise_scale=7.0),
        "wall": pbr(N("wall"), wall, metallic=0.72, roughness=0.48, bump=0.045, noise_scale=8.0, color_jitter=0.62),
        "liner": pbr(N("liner"), liner, metallic=0.25, roughness=0.62, bump=0.05, noise_scale=6.0, color_jitter=0.7),
        "floor_body": pbr(N("floor_body"), (0.07, 0.075, 0.08), metallic=0.8, roughness=0.46, bump=0.035, noise_scale=9.0),
        "floor_top": pbr(N("floor_top"), floor_top, metallic=0.55, roughness=0.5, bump=0.04, noise_scale=11.0, wave_scale=18.0),
        "girder": pbr(N("girder"), (0.05, 0.052, 0.055), metallic=0.88, roughness=0.38, bump=0.025, noise_scale=5.0),
        "web": pbr(N("web"), (0.03, 0.032, 0.034), metallic=0.9, roughness=0.34, bump=0.02, noise_scale=4.0),
        "roof": pbr(N("roof"), (0.08, 0.085, 0.09), metallic=0.78, roughness=0.4, bump=0.03, noise_scale=6.0),
        "roof_trim": pbr(N("roof_trim"), (0.12, 0.125, 0.13), metallic=0.84, roughness=0.32, bump=0.02, noise_scale=4.0),
        "bulk": pbr(N("bulk"), (0.07, 0.068, 0.066), metallic=0.8, roughness=0.44, bump=0.04, noise_scale=10.0),
        "frame": pbr(N("frame"), (0.16, 0.15, 0.13), metallic=0.75, roughness=0.36, bump=0.02, noise_scale=3.0),
        "strut": pbr(N("strut"), (0.06, 0.062, 0.065), metallic=0.86, roughness=0.35, bump=0.02, noise_scale=3.0),
        "rivet": pbr(N("rivet"), (0.22, 0.20, 0.17), metallic=0.92, roughness=0.28, bump=0.01, noise_scale=2.0, coat=0.25),
        "deck_body": pbr(N("deck_body"), (0.08, 0.075, 0.07), metallic=0.7, roughness=0.48, bump=0.035, noise_scale=8.0),
        "fascia": pbr(N("fascia"), fascia_color, metallic=0.35, roughness=0.55, bump=0.045, noise_scale=14.0, wave_scale=22.0),
        "rail": pbr(N("rail"), (0.10, 0.11, 0.12), metallic=0.9, roughness=0.3, bump=0.015, noise_scale=3.0),
        "iron": pbr(N("iron"), (0.06, 0.055, 0.05), metallic=0.88, roughness=0.4, bump=0.03, noise_scale=6.0),
        "copper": pbr(N("copper"), (0.55, 0.28, 0.16), metallic=0.95, roughness=0.32, bump=0.02, noise_scale=8.0, coat=0.35),
        "brass": pbr(N("brass"), (0.62, 0.42, 0.16), metallic=0.96, roughness=0.28, bump=0.018, noise_scale=7.0, coat=0.45),
        "rust": pbr(N("rust"), (0.28, 0.10, 0.04), metallic=0.35, roughness=0.72, bump=0.08, noise_scale=9.0, color_jitter=0.35),
        "glass": pbr(
            N("glass"), (0.62, 0.78, 0.88), metallic=0.0, roughness=0.28, bump=0.015, noise_scale=12.0,
            transmission=0.82, alpha=0.45, ior=1.45, thin=True, coat=0.2,
        ),
        "frost": pbr(
            N("frost"), (0.62, 0.74, 0.84), metallic=0.2, roughness=0.32, bump=0.03, noise_scale=16.0,
            emit=(0.55, 0.72, 0.88), emit_strength=0.12,
        ),
        "twilight": pbr(
            N("twilight"), (0.16, 0.28, 0.42), metallic=0.0, roughness=0.55, bump=0.02, noise_scale=5.0,
            emit=(0.28, 0.45, 0.68), emit_strength=0.65,
        ),
        "strip": pbr(
            N("strip"), strip_color, metallic=0.0, roughness=0.35, bump=0.005, noise_scale=2.0,
            emit=strip_color, emit_strength=7.0, color_jitter=1.0,
        ),
        "strip_cool": pbr(
            N("strip_cool"), (0.65, 0.82, 1.0), metallic=0.0, roughness=0.3, bump=0.004,
            emit=(0.60, 0.78, 1.0), emit_strength=4.5, color_jitter=1.0,
        ),
        "dial": pbr(N("dial"), (0.01, 0.012, 0.014), metallic=0.4, roughness=0.35, bump=0.005, emit=(0.05, 0.08, 0.06), emit_strength=0.4),
        "needle": pbr(N("needle"), (0.8, 0.15, 0.08), metallic=0.3, roughness=0.4, bump=0.0, color_jitter=1.0),
        "wood": pbr(N("wood"), (0.22, 0.11, 0.05), metallic=0.0, roughness=0.62, bump=0.05, noise_scale=4.0, wave_scale=9.0, color_jitter=0.45),
        "wood_dark": pbr(N("wood_dk"), (0.08, 0.045, 0.025), metallic=0.0, roughness=0.55, bump=0.04, noise_scale=5.0, wave_scale=12.0, color_jitter=0.5),
        "fabric": pbr(N("fabric"), (0.35, 0.16, 0.12), metallic=0.0, roughness=0.78, bump=0.03, noise_scale=10.0, sheen=0.35, color_jitter=0.6),
        "hazard": pbr(N("haz"), (0.85, 0.48, 0.04), metallic=0.12, roughness=0.42, bump=0.01, noise_scale=3.0, color_jitter=0.85),
        "hazard_k": pbr(N("hazk"), (0.012, 0.012, 0.013), metallic=0.2, roughness=0.45, bump=0.01, noise_scale=3.0, color_jitter=0.8),
        "strip_color": strip_color,
        "window_kind": window_kind,
    }
    return m


def fabric(name, color):
    return pbr(name, color, metallic=0.0, roughness=0.8, bump=0.035, noise_scale=12.0, sheen=0.4, color_jitter=0.62, wave_scale=6.0)


def stack_pipe(k, x, y, z0, z1, radius, mat):
    """Vertical run that stops at the deck and continues above it."""
    if z0 < DECK_BOT - 0.02:
        k.pipe((x, y, z0), (x, y, min(z1, DECK_BOT - 0.02)), radius, mat)
    if z1 > DECK_Z + 0.02:
        k.pipe((x, y, max(z0, DECK_Z + 0.02)), (x, y, min(z1, CEIL_Z - 0.04)), radius, mat)
    k.torus((x, y, DECK_Z + 0.03), radius + 0.03, 0.012, mat, rot=(0.0, 0.0, 0.0))


# ---------------------------------------------------------------------------
# Carriages
# ---------------------------------------------------------------------------

def build_water(k):
    lx = LADDER_X["water"]
    strip = (0.55, 0.95, 1.0)
    m = common_materials(
        "water",
        wall=(0.07, 0.10, 0.12),
        liner=(0.10, 0.16, 0.18),
        floor_top=(0.12, 0.15, 0.16),
        fascia_color=(0.10, 0.13, 0.14),
        strip_color=strip,
        window_kind="porthole",
    )
    m["fascia"] = pbr("water_grate", (0.14, 0.16, 0.17), metallic=0.75, roughness=0.4, bump=0.06, noise_scale=6.0, wave_scale=28.0)
    build_shell(k, m, lx, fascia="fascia")
    cyan = pbr(
        "water_cyan", (0.05, 0.45, 0.55), metallic=0.15, roughness=0.18, bump=0.02, noise_scale=6.0,
        emit=(0.15, 0.85, 0.95), emit_strength=3.2, transmission=0.35, ior=1.33,
    )
    bubble = pbr(
        "water_bubble", (0.75, 0.95, 1.0), metallic=0.0, roughness=0.15, bump=0.01,
        emit=(0.6, 0.9, 1.0), emit_strength=1.4, alpha=0.55, transmission=0.4, thin=True,
    )
    caustic = pbr(
        "water_caustic", (0.1, 0.55, 0.65), metallic=0.0, roughness=0.3, bump=0.02, noise_scale=14.0,
        emit=(0.2, 0.9, 1.0), emit_strength=2.4, color_jitter=0.25,
    )
    housing = pbr("water_housing", (0.08, 0.11, 0.13), metallic=0.8, roughness=0.38, bump=0.03, noise_scale=5.0)

    # Lower deck: face-on filtration drums, a centrifugal pump, gate valves.
    def tank(x, zc, radius):
        k.cyl((x, Y_HERO, zc), radius * 2.0, 0.34, housing, rot=(math.pi / 2, 0.0, 0.0), segs=28)
        k.cyl((x, Y_HERO - 0.12, zc), radius * 1.72, 0.10, cyan, rot=(math.pi / 2, 0.0, 0.0), segs=28)
        k.cyl((x, Y_HERO - 0.18, zc), radius * 1.78, 0.03, m["glass"], rot=(math.pi / 2, 0.0, 0.0), segs=28)
        k.torus((x, Y_HERO - 0.02, zc), radius, 0.035, m["brass"], rot=(math.pi / 2, 0.0, 0.0))
        k.box((x, Y_MID, FLOOR_Z + 0.08), (radius * 1.6, 0.28, 0.10), m["girder"])
        k.box((x - radius * 0.7, Y_MID, sit(FLOOR_Z, 0.28)), (0.06, 0.2, 0.28), m["iron"])
        k.box((x + radius * 0.7, Y_MID, sit(FLOOR_Z, 0.28)), (0.06, 0.2, 0.28), m["iron"])
        for i in range(7):
            bz = zc - radius * 0.55 + i * radius * 0.16
            k.sph((x + (i - 3) * 0.03, Y_HERO - 0.22, bz), 0.045 + (i % 3) * 0.012, bubble, segs=10)
        k.box((x, Y_WALL - 0.02, zc), (radius * 1.7, 0.02, radius * 1.7), caustic)

    tank(-2.55, 1.05, 0.62)
    tank(-0.55, 0.98, 0.55)
    # Pump volute between and right of the tanks, low enough to keep a walk gap.
    k.torus((-1.55, Y_HERO, 0.62), 0.28, 0.07, housing, rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((-1.55, Y_HERO - 0.08, 0.62), 0.22, 0.08, m["brass"], rot=(math.pi / 2, 0.0, 0.0), segs=12)
    for i in range(5):
        ang = i * math.pi / 5.0
        k.box((-1.55, Y_HERO - 0.1, 0.62), (0.34, 0.03, 0.04), m["iron"], rot=(0.0, ang, 0.0))
    k.pipe((-2.55, Y_MID, 1.55), (-0.55, Y_MID, 1.48), 0.045, m["copper"])
    k.pipe((-1.55, Y_MID, 0.62), (-1.55, Y_MID, 1.50), 0.04, m["brass"])
    for i, x in enumerate((0.85, 1.25, 1.65)):
        valve(k, x, Y_HERO, 0.55 + (i % 2) * 0.18, m, wheel=0.09)
        k.pipe((x, Y_MID, 0.48), (x, Y_MID, 1.15), 0.03, m["copper"])
    k.pipe((0.85, Y_MID, 1.15), (1.85, Y_MID, 1.15), 0.04, m["copper"])
    for i, x in enumerate((0.95, 1.45, 1.90)):
        dial(k, x, Y_BACK, 1.55, 0.09, m, needle=0.3 + i * 0.5)
    # Caustic pool light.
    add_light("water_caust", "POINT", (-1.4, Y_HERO, 1.05), 40.0, (0.35, 0.85, 1.0), size=0.25)
    add_light("water_caust2", "POINT", (1.3, Y_MID, 0.8), 18.0, (0.4, 0.8, 0.95), size=0.2)

    # Upper deck: cistern, dosing board, glowing flow meters, manifold.
    k.cyl((-2.15, Y_MID, 3.25), 0.72, 1.55, housing, rot=(0.0, math.pi / 2, 0.0), segs=20)
    k.cyl((-2.15, Y_HERO, 3.25), 0.48, 1.15, cyan, rot=(0.0, math.pi / 2, 0.0), segs=20)
    k.torus((-2.95, Y_MID, 3.25), 0.36, 0.03, m["brass"], rot=(0.0, math.pi / 2, 0.0))
    k.torus((-1.35, Y_MID, 3.25), 0.36, 0.03, m["brass"], rot=(0.0, math.pi / 2, 0.0))
    k.box((-2.15, Y_BACK, DECK_Z + 0.06), (1.7, 0.4, 0.08), m["girder"])
    for i, x in enumerate((-0.35, 0.05, 0.45)):
        dial(k, x, Y_BACK, 3.15, 0.11, m, needle=-0.4 + i * 0.6)
        k.box((x, Y_BACK + 0.05, 2.85), (0.16, 0.03, 0.28), m["iron"])
    k.box((0.05, Y_WALL - 0.01, 3.35), (1.15, 0.02, 0.7), m["liner"])
    for i, x in enumerate((1.15, 1.45, 1.75)):
        k.cyl((x, Y_HERO, 3.35), 0.08, 0.85, m["glass"], segs=10)
        k.cyl((x, Y_HERO - 0.01, 3.30), 0.045, 0.55, cyan, segs=8)
        k.box((x, Y_HERO, 2.85), (0.12, 0.10, 0.08), m["brass"])
    k.pipe((1.15, Y_MID, 3.85), (2.15, Y_MID, 3.85), 0.04, m["copper"])
    k.pipe((-1.35, Y_MID, 3.55), (-0.2, Y_MID, 3.55), 0.035, m["copper"])
    valve(k, 2.05, Y_HERO, 3.15, m)
    add_light("water_flow", "POINT", (1.45, Y_HERO, 3.3), 22.0, (0.4, 0.9, 1.0), size=0.15)
    # Small end cabinet past the ladder, clear of the rungs.
    k.box((3.40, Y_BACK, sit(DECK_Z, 0.7)), (0.55, 0.32, 0.7), housing)
    dial(k, 3.40, Y_BACK - 0.18, DECK_Z + 0.45, 0.08, m, needle=1.0)


def build_industrial(k):
    lx = LADDER_X["industrial"]
    strip = (1.0, 0.78, 0.45)
    m = common_materials(
        "industrial",
        wall=(0.11, 0.09, 0.07),
        liner=(0.16, 0.12, 0.08),
        floor_top=(0.14, 0.12, 0.09),
        fascia_color=(0.12, 0.11, 0.09),
        strip_color=strip,
        window_kind="panorama",
    )
    build_shell(k, m, lx, fascia="fascia", stripe=True)
    forge_body = pbr("ind_forge", (0.05, 0.045, 0.04), metallic=0.7, roughness=0.55, bump=0.05, noise_scale=6.0)
    ember = pbr(
        "ind_ember", (1.0, 0.35, 0.05), metallic=0.0, roughness=0.4, bump=0.01,
        emit=(1.0, 0.35, 0.05), emit_strength=18.0, color_jitter=0.7,
    )
    hot = pbr(
        "ind_hot", (0.6, 0.15, 0.03), metallic=0.4, roughness=0.45, bump=0.03,
        emit=(1.0, 0.28, 0.04), emit_strength=4.0,
    )
    scrap_m = pbr("ind_scrap", (0.18, 0.16, 0.14), metallic=0.85, roughness=0.42, bump=0.04, noise_scale=8.0)
    oil = pbr("ind_oil", (0.08, 0.07, 0.05), metallic=0.25, roughness=0.55, bump=0.04, noise_scale=5.0, color_jitter=0.5)
    yellow = m["hazard"]
    crate_m = pbr("ind_crate", (0.16, 0.13, 0.09), metallic=0.15, roughness=0.6, bump=0.04, wave_scale=8.0, color_jitter=0.55)

    # Furnace on the right, duct rising through a collar to the ceiling.
    fx = 2.15
    k.box((fx, Y_MID, sit(FLOOR_Z, 1.15)), (1.15, 0.7, 1.15), forge_body)
    k.box((fx, Y_HERO - 0.05, sit(FLOOR_Z, 0.72)), (0.48, 0.06, 0.42), ember)
    k.box((fx, Y_MID, sit(FLOOR_Z, 0.12)), (1.25, 0.8, 0.12), m["girder"])
    k.box((fx - 0.48, Y_MID, sit(FLOOR_Z, 0.9)), (0.08, 0.55, 0.9), m["iron"])
    k.box((fx + 0.48, Y_MID, sit(FLOOR_Z, 0.9)), (0.08, 0.55, 0.9), m["iron"])
    stack_pipe(k, fx + 0.15, Y_BACK, FLOOR_Z + 1.15, 4.48, 0.09, hot)
    k.pipe((fx, Y_MID, FLOOR_Z + 1.05), (fx + 0.15, Y_BACK, FLOOR_Z + 1.2), 0.07, hot)
    add_light("ind_forge", "POINT", (fx, Y_HERO - 0.2, 0.85), 220.0, (1.0, 0.45, 0.12), size=0.28)
    add_light("ind_forge_up", "POINT", (fx + 0.15, Y_BACK, 3.4), 30.0, (1.0, 0.4, 0.1), size=0.15)

    # Conveyor and scrap, center of the lower bay.
    k.box((0.15, Y_MID, 0.62), (2.1, 0.38, 0.08), m["iron"])
    k.box((0.15, Y_MID, 0.52), (2.1, 0.08, 0.06), oil)
    for i, x in enumerate((-0.7, -0.25, 0.2, 0.65, 1.05)):
        k.cyl((x, Y_HERO, 0.56), 0.16, 0.08, m["girder"], rot=(math.pi / 2, 0.0, 0.0), segs=12)
    rng = random.Random(11)
    for i in range(6):
        sx = -0.55 + i * 0.28
        k.box(
            (sx, Y_HERO - 0.02, 0.74),
            (0.16 + rng.random() * 0.08, 0.10, 0.08 + rng.random() * 0.06),
            scrap_m,
            rot=(0.0, rng.uniform(-0.4, 0.4), rng.uniform(-0.2, 0.2)),
        )
    k.box((-0.85, Y_MID, 0.48), (0.08, 0.4, 0.45), m["iron"])
    k.box((1.15, Y_MID, 0.48), (0.08, 0.4, 0.45), m["iron"])

    # Drums and crates clear of the left-hand ladder.
    drum(k, -3.40, Y_MID, FLOOR_Z, 0.22, 0.62, oil, yellow)
    drum(k, 3.25, Y_BACK, FLOOR_Z, 0.24, 0.70, oil, m["rust"])
    drum(k, 3.25, Y_HERO, FLOOR_Z, 0.22, 0.48, oil, yellow)
    crate(k, 3.35, Y_MID, FLOOR_Z + 0.50, 0.48, 0.42, 0.40, crate_m, m["hazard"])
    crate(k, -3.35, Y_BACK, FLOOR_Z, 0.55, 0.40, 0.42, crate_m, m["iron"])

    # Upper: crane rail and hook, shelving, hoist, switchboard, bundled beams.
    k.box((0.35, Y_BACK, 4.32), (6.4, 0.10, 0.08), yellow)
    k.box((0.35, Y_BACK, 4.26), (6.4, 0.05, 0.04), m["hazard_k"])
    k.box((0.6, Y_BACK, 4.18), (0.28, 0.16, 0.10), yellow)
    k.pipe((0.6, Y_BACK, 4.12), (0.6, Y_HERO, 3.25), 0.012, m["iron"])
    k.torus((0.6, Y_HERO, 3.18), 0.07, 0.012, yellow, rot=(math.pi / 2, 0.0, 0.0))
    k.cone((0.6, Y_HERO, 3.08), 0.06, 0.10, m["iron"], rot=(math.pi, 0.0, 0.0))

    # Shelving left of center (ladder is at the far left).
    for sx in (-1.15, -0.55):
        k.box((sx, Y_BACK, sit(DECK_Z, 1.35)), (0.05, 0.36, 1.35), m["iron"])
    for zz in (0.15, 0.55, 0.95):
        k.box((-0.85, Y_BACK, DECK_Z + zz), (0.85, 0.34, 0.04), m["girder"])
        crate(k, -0.85, Y_BACK, DECK_Z + zz + 0.04, 0.36, 0.28, 0.28, crate_m, yellow)
    # Chain hoist.
    k.box((0.85, Y_BACK, 4.15), (0.35, 0.22, 0.16), yellow)
    k.pipe((0.85, Y_BACK, 4.05), (0.85, Y_HERO, 3.15), 0.015, m["iron"])
    k.cyl((0.85, Y_HERO, 3.05), 0.16, 0.08, m["iron"], rot=(math.pi / 2, 0.0, 0.0), segs=12)
    # Switchboard.
    k.box((2.15, Y_BACK, sit(DECK_Z, 1.15)), (0.85, 0.18, 1.15), forge_body)
    lamp_colors = [(0.2, 1.0, 0.35), (1.0, 0.25, 0.15), (1.0, 0.75, 0.2), (0.3, 0.7, 1.0)]
    li = 0
    for row in range(3):
        for col in range(4):
            colr = lamp_colors[li % 4]
            glow = pbr(
                "ind_led_%d" % li, colr, emit=colr, emit_strength=6.0, roughness=0.3, color_jitter=1.0,
            )
            k.sph((1.82 + col * 0.18, Y_BACK - 0.11, DECK_Z + 0.35 + row * 0.28), 0.045, glow, segs=8)
            li += 1
    add_light("ind_board", "POINT", (2.15, Y_HERO, DECK_Z + 0.7), 16.0, (1.0, 0.7, 0.35), size=0.1)
    # Bundled beams at the right end.
    for i, zz in enumerate((0.12, 0.22, 0.32)):
        k.box((3.35, Y_BACK, DECK_Z + zz), (0.7, 0.18, 0.08), yellow if i % 2 == 0 else m["iron"])
    k.box((3.35, Y_MID, DECK_Z + 0.55), (0.55, 0.28, 0.4), crate_m)


def build_engineering(k):
    lx = LADDER_X["engineering"]
    strip = (1.0, 0.78, 0.48)
    m = common_materials(
        "engineering",
        wall=(0.12, 0.11, 0.10),
        liner=(0.20, 0.16, 0.12),
        floor_top=(0.15, 0.13, 0.11),
        fascia_color=(0.18, 0.12, 0.07),
        strip_color=strip,
        window_kind="panorama",
    )
    m["fascia"] = pbr(
        "eng_deckwood", (0.20, 0.11, 0.05), metallic=0.05, roughness=0.58, bump=0.045,
        noise_scale=4.0, wave_scale=16.0, color_jitter=0.5,
    )
    build_shell(k, m, lx, fascia="fascia")
    oilwall = pbr("eng_oil", (0.06, 0.055, 0.045), metallic=0.45, roughness=0.6, bump=0.05, noise_scale=7.0, color_jitter=0.4)
    red = pbr("eng_red", (0.45, 0.06, 0.04), metallic=0.25, roughness=0.45, bump=0.03, noise_scale=4.0, color_jitter=0.7)
    oak = m["wood"]
    weld = pbr(
        "eng_weld", (0.75, 0.9, 1.0), emit=(0.65, 0.85, 1.0), emit_strength=30.0, roughness=0.2, color_jitter=1.0,
    )
    paper = pbr(
        "eng_paper", (0.12, 0.22, 0.45), metallic=0.0, roughness=0.7, bump=0.01, noise_scale=3.0,
        emit=(0.15, 0.28, 0.55), emit_strength=0.45, color_jitter=0.75,
    )
    ink = pbr("eng_ink", (0.85, 0.9, 0.95), metallic=0.0, roughness=0.5, bump=0.0, color_jitter=1.0)

    # Back-wall blueprints.
    for x, z, w, h in ((-1.7, 3.4, 0.7, 0.5), (0.4, 3.55, 0.85, 0.55), (1.7, 1.45, 0.7, 0.48), (-3.1, 1.5, 0.55, 0.4)):
        k.box((x, Y_WALL - 0.01, z), (w, 0.015, h), paper)
        k.box((x, Y_WALL - 0.025, z), (w * 0.7, 0.008, 0.012), ink)
        k.box((x - w * 0.15, Y_WALL - 0.025, z + 0.06), (0.012, 0.008, h * 0.45), ink)
        k.sph((x - w * 0.4, Y_WALL - 0.03, z + h * 0.4), 0.025, m["rivet"], segs=8)
        k.sph((x + w * 0.4, Y_WALL - 0.03, z + h * 0.4), 0.025, m["rivet"], segs=8)

    # Oil-stained plates on the lower far wall.
    k.box((-0.2, Y_WALL - 0.005, 0.9), (1.4, 0.012, 0.7), oilwall)

    # Lathe, left bay.
    k.box((-2.45, Y_MID, sit(FLOOR_Z, 0.55)), (1.5, 0.36, 0.16), m["iron"])
    k.box((-2.45, Y_MID, 0.78), (1.35, 0.22, 0.08), m["girder"])
    k.box((-3.05, Y_MID, sit(FLOOR_Z, 0.85)), (0.28, 0.40, 0.85), m["iron"])
    k.cyl((-2.85, Y_HERO, 0.95), 0.22, 0.18, m["brass"], rot=(0.0, math.pi / 2, 0.0), segs=16)
    k.cyl((-2.05, Y_MID, 0.95), 0.06, 0.7, m["iron"], rot=(0.0, math.pi / 2, 0.0), segs=10)
    k.box((-2.15, Y_HERO, 0.78), (0.16, 0.12, 0.10), m["brass"])

    # Oak bench and vise.
    k.box((-0.35, Y_MID, sit(FLOOR_Z, 0.78)), (1.15, 0.46, 0.08), oak)
    k.box((-0.75, Y_MID, sit(FLOOR_Z, 0.74)), (0.06, 0.36, 0.74), m["wood_dark"])
    k.box((0.05, Y_MID, sit(FLOOR_Z, 0.74)), (0.06, 0.36, 0.74), m["wood_dark"])
    k.box((0.15, Y_HERO, FLOOR_Z + 0.86), (0.16, 0.10, 0.10), m["iron"])
    k.box((0.28, Y_HERO, FLOOR_Z + 0.86), (0.06, 0.10, 0.12), m["iron"])
    k.box((-0.15, Y_HERO - 0.02, FLOOR_Z + 0.88), (0.22, 0.06, 0.04), m["brass"])

    # Interlocking flywheels.
    gear(k, 1.05, Y_HERO, 1.15, 0.48, 0.08, m["brass"], spokes=6, teeth=16)
    gear(k, 1.72, Y_HERO + 0.06, 1.05, 0.32, 0.07, m["brass"], spokes=5, teeth=12)
    k.box((1.35, Y_MID, sit(FLOOR_Z, 0.35)), (1.3, 0.25, 0.12), m["girder"])
    k.cyl((1.05, Y_MID, sit(FLOOR_Z, 0.7)), 0.06, 0.7, m["iron"], segs=8)
    k.cyl((1.72, Y_MID, sit(FLOOR_Z, 0.62)), 0.05, 0.55, m["iron"], segs=8)

    # Welding arc and red chest, split by the right-hand ladder.
    k.cone((2.05, Y_HERO, 1.35), 0.16, 0.18, m["iron"], rot=(math.pi / 2, 0.0, 0.2))
    k.sph((2.05, Y_HERO - 0.08, 1.22), 0.07, weld, segs=10)
    k.pipe((1.85, Y_BACK, 1.7), (2.05, Y_HERO, 1.42), 0.015, m["copper"])
    add_light("eng_weld", "POINT", (2.05, Y_HERO - 0.15, 1.22), 160.0, (0.75, 0.88, 1.0), size=0.08)
    k.box((3.38, Y_MID, sit(FLOOR_Z, 0.72)), (0.58, 0.38, 0.72), red)
    for i in range(4):
        k.box((3.38, Y_HERO - 0.02, FLOOR_Z + 0.12 + i * 0.16), (0.52, 0.02, 0.018), m["rivet"])
    k.box((3.38, Y_HERO - 0.03, FLOOR_Z + 0.40), (0.08, 0.02, 0.04), m["brass"])

    # Upper: pegboard, bins, drafting table, generator.
    k.box((-2.55, Y_WALL - 0.01, sit(DECK_Z, 1.15)), (1.05, 0.03, 1.15), oilwall)
    tools = [(-2.85, 0.55, 0.06, 0.42), (-2.65, 0.35, 0.05, 0.28), (-2.45, 0.7, 0.08, 0.5), (-2.25, 0.4, 0.04, 0.34)]
    for x, h, w, _ in tools:
        k.box((x, Y_BACK, DECK_Z + 0.25 + h * 0.5), (w, 0.025, h), m["iron"])
    k.box((-2.35, Y_BACK, DECK_Z + 0.85), (0.28, 0.03, 0.16), m["brass"])
    k.box((-2.70, Y_BACK, DECK_Z + 0.95), (0.05, 0.03, 0.32), m["iron"])
    # Parts bins.
    k.box((-0.45, Y_BACK, sit(DECK_Z, 0.9)), (0.9, 0.28, 0.9), m["iron"])
    bin_colors = [(0.15, 0.35, 0.55), (0.45, 0.18, 0.1), (0.2, 0.32, 0.16), (0.4, 0.32, 0.1)]
    for i, colr in enumerate(bin_colors):
        mat = pbr("eng_bin_%d" % i, colr, roughness=0.6, bump=0.02, noise_scale=4.0, color_jitter=0.75)
        k.box((-0.75 + i * 0.20, Y_HERO, DECK_Z + 0.18 + (i % 2) * 0.28), (0.16, 0.16, 0.12), mat)
    # Drafting table + architect lamp.
    k.box((1.15, Y_MID, DECK_Z + 0.78), (0.85, 0.40, 0.04), oak, rot=(0.0, -0.35, 0.0))
    k.box((1.15, Y_MID, sit(DECK_Z, 0.7)), (0.08, 0.3, 0.7), m["wood_dark"])
    k.cyl((1.45, Y_HERO, DECK_Z + 0.95), 0.02, 0.35, m["brass"], segs=8)
    k.cone((1.45, Y_HERO - 0.05, DECK_Z + 1.15), 0.16, 0.10, m["brass"], rot=(math.pi, 0.0, 0.0))
    k.sph((1.45, Y_HERO - 0.05, DECK_Z + 1.10), 0.05, m["strip"], segs=8)
    add_light("eng_desk", "POINT", (1.35, Y_HERO, DECK_Z + 1.0), 28.0, (1.0, 0.82, 0.55), size=0.08)
    # Generator cabinet past the ladder.
    k.box((3.38, Y_BACK, sit(DECK_Z, 1.05)), (0.6, 0.32, 1.05), m["iron"])
    k.box((3.38, Y_HERO, DECK_Z + 0.7), (0.4, 0.02, 0.25), m["hazard_k"])
    for i in range(5):
        k.box((3.38, Y_BACK - 0.17, DECK_Z + 0.25 + i * 0.08), (0.42, 0.012, 0.02), m["girder"])
    glow = pbr("eng_gen_lamp", (0.3, 1.0, 0.45), emit=(0.3, 1.0, 0.45), emit_strength=5.0, color_jitter=1.0)
    k.sph((3.38, Y_BACK - 0.18, DECK_Z + 0.95), 0.04, glow, segs=8)
    add_light("eng_warm", "POINT", (-0.4, Y_MID, 1.3), 36.0, (1.0, 0.72, 0.42), size=0.2)
    add_light("eng_warm_hi", "POINT", (-1.5, Y_MID, 3.4), 22.0, (1.0, 0.7, 0.4), size=0.15)


def build_residential(k):
    lx = LADDER_X["residential"]
    strip = (1.0, 0.72, 0.40)
    m = common_materials(
        "residential",
        wall=(0.16, 0.12, 0.09),
        liner=(0.24, 0.16, 0.10),
        floor_top=(0.28, 0.16, 0.08),
        fascia_color=(0.26, 0.15, 0.07),
        strip_color=strip,
        window_kind="panorama",
    )
    m["floor_top"] = pbr(
        "res_floor", (0.30, 0.16, 0.07), metallic=0.0, roughness=0.6, bump=0.05,
        noise_scale=4.0, wave_scale=20.0, color_jitter=0.5,
    )
    m["fascia"] = pbr(
        "res_deck", (0.32, 0.18, 0.08), metallic=0.0, roughness=0.58, bump=0.05,
        noise_scale=4.0, wave_scale=18.0, color_jitter=0.48,
    )
    m["liner"] = pbr(
        "res_panel", (0.28, 0.15, 0.08), metallic=0.0, roughness=0.62, bump=0.04,
        noise_scale=3.0, wave_scale=7.0, color_jitter=0.55,
    )
    build_shell(k, m, lx, fascia="fascia")
    hearth_m = pbr("res_hearth", (0.07, 0.06, 0.055), metallic=0.55, roughness=0.5, bump=0.04, noise_scale=5.0)
    ember = pbr("res_ember", (1.0, 0.45, 0.12), emit=(1.0, 0.4, 0.08), emit_strength=8.0, roughness=0.4, color_jitter=0.8)
    ceramic = pbr("res_ceramic", (0.55, 0.5, 0.42), roughness=0.35, bump=0.01, noise_scale=3.0, color_jitter=0.8)
    mug_m = pbr("res_mug", (0.45, 0.28, 0.16), roughness=0.4, bump=0.01, color_jitter=0.75)
    coat_cols = [(0.18, 0.22, 0.28), (0.28, 0.10, 0.08), (0.15, 0.18, 0.12)]
    blankets = [
        (0.50, 0.14, 0.09),
        (0.62, 0.40, 0.12),
        (0.10, 0.14, 0.30),
        (0.22, 0.28, 0.12),
    ]
    mattress = pbr("res_tick", (0.55, 0.5, 0.42), roughness=0.75, bump=0.03, noise_scale=8.0, color_jitter=0.7)
    pillow = pbr("res_pillow", (0.72, 0.68, 0.58), roughness=0.7, bump=0.02, sheen=0.3, color_jitter=0.85)

    # Wood alcove hard against the left bulkhead, ladder just to its right.
    k.box((-3.42, Y_BACK, sit(FLOOR_Z, 1.45)), (0.62, 0.40, 1.45), m["wood_dark"])
    for i in range(3):
        k.box((-3.42, Y_BACK - 0.18, FLOOR_Z + 0.35 + i * 0.42), (0.52, 0.16, 0.03), m["wood"])
    # Hearth.
    k.box((-1.55, Y_MID, sit(FLOOR_Z, 0.7)), (0.55, 0.40, 0.7), hearth_m)
    k.box((-1.55, Y_HERO - 0.02, FLOOR_Z + 0.32), (0.22, 0.04, 0.18), ember)
    k.pipe((-1.55, Y_BACK, FLOOR_Z + 0.7), (-1.55, Y_BACK, 1.95), 0.04, hearth_m)
    add_light("res_hearth", "POINT", (-1.55, Y_HERO, 0.55), 70.0, (1.0, 0.55, 0.22), size=0.18)

    # Communal table, benches, bowls, mugs.
    k.box((0.55, Y_MID, 0.78), (1.35, 0.5, 0.06), m["wood"])
    k.box((0.05, Y_MID, sit(FLOOR_Z, 0.52)), (0.06, 0.4, 0.52), m["wood_dark"])
    k.box((1.05, Y_MID, sit(FLOOR_Z, 0.52)), (0.06, 0.4, 0.52), m["wood_dark"])
    k.box((0.55, Y_HERO - 0.05, 0.58), (1.2, 0.16, 0.06), m["wood"])
    k.box((0.55, Y_BACK + 0.05, 0.58), (1.2, 0.16, 0.06), m["wood_dark"])
    k.sph((0.25, Y_HERO, 0.86), 0.10, ceramic, segs=12)
    k.sph((0.85, Y_HERO, 0.85), 0.08, ceramic, segs=12)
    k.cyl((0.55, Y_HERO, 0.88), 0.06, 0.08, mug_m, segs=10)
    k.torus((0.59, Y_HERO, 0.90), 0.035, 0.008, mug_m, rot=(0.0, math.pi / 2, 0.0))
    k.cyl((1.15, Y_MID, 0.90), 0.07, 0.09, mug_m, segs=10)

    # Footlockers and coats on the right.
    k.box((2.15, Y_MID, sit(FLOOR_Z, 0.32)), (0.7, 0.36, 0.32), m["wood_dark"])
    k.box((2.15, Y_HERO, FLOOR_Z + 0.34), (0.55, 0.04, 0.03), m["brass"])
    k.box((2.85, Y_MID, sit(FLOOR_Z, 0.28)), (0.48, 0.32, 0.28), m["wood"])
    k.pipe((3.25, Y_BACK, 1.15), (3.25, Y_BACK, 1.7), 0.015, m["iron"])
    for i, colr in enumerate(coat_cols):
        cm = fabric("res_coat_%d" % i, colr)
        x = 2.95 + i * 0.22
        k.box((x, Y_BACK - 0.04, 1.25), (0.16, 0.06, 0.48), cm)
        k.box((x, Y_BACK - 0.04, 1.48), (0.22, 0.05, 0.08), cm)
        k.cyl((x, Y_BACK, 1.55), 0.03, 0.02, m["iron"], rot=(math.pi / 2, 0.0, 0.0), segs=8)

    # Lanterns over the lower room.
    for x in (-0.2, 1.6):
        lamp_cage(k, x, Y_HERO, 1.85, m, m["strip"], energy=36.0, color=(1.0, 0.68, 0.35))

    # Upper berths. Ladder occupies the left third, so the row starts just right of it.
    beds = [-1.15, 0.45, 2.15]
    for i, x in enumerate(beds):
        blanket = fabric("res_blank_%d" % i, blankets[i % 4])
        frame = m["iron"] if i % 2 == 0 else m["wood_dark"]
        bunk(k, x, Y_MID, DECK_Z, {"iron": frame}, mattress, blanket, pillow, width=1.2)
        bunk(k, x, Y_BACK, DECK_Z + 0.95, {"iron": frame}, mattress, fabric("res_blank_u_%d" % i, blankets[(i + 1) % 4]), pillow, width=1.2)
        # Curtain divider.
        if i < len(beds) - 1:
            curtain = fabric("res_cur_%d" % i, blankets[(i + 2) % 4])
            cx = (x + beds[i + 1]) * 0.5
            k.box((cx, Y_HERO, sit(DECK_Z + 0.15, 1.7)), (0.035, 0.5, 1.7), curtain)
        # Personal shelf.
        k.box((x + 0.45, Y_WALL - 0.02, DECK_Z + 0.55), (0.28, 0.12, 0.025), m["wood"])
        k.box((x + 0.45, Y_BACK, DECK_Z + 0.62), (0.10, 0.06, 0.12), mug_m)
    # Fourth blanket color on a folded spare so olive is present even with three berths.
    k.box((3.35, Y_MID, DECK_Z + 0.08), (0.4, 0.28, 0.08), fabric("res_spare", blankets[3]))
    k.box((3.35, Y_BACK, sit(DECK_Z, 0.65)), (0.4, 0.22, 0.65), m["wood_dark"])
    lamp_cage(k, 0.45, Y_HERO, 4.15, m, m["strip"], energy=30.0, color=(1.0, 0.7, 0.38))
    lamp_cage(k, 2.15, Y_HERO, 4.15, m, m["strip"], energy=26.0, color=(1.0, 0.66, 0.32))
    add_light("res_room", "POINT", (0.5, Y_MID, 1.2), 24.0, (1.0, 0.7, 0.4), size=0.25)


def build_rear(k):
    lx = LADDER_X["rear"]
    strip = (1.0, 0.62, 0.32)
    m = common_materials(
        "rear",
        wall=(0.16, 0.09, 0.05),
        liner=(0.14, 0.09, 0.06),
        floor_top=(0.12, 0.08, 0.05),
        fascia_color=(0.18, 0.10, 0.06),
        strip_color=strip,
        window_kind="porthole",
    )
    m["wall"] = pbr(
        "rear_corr", (0.22, 0.12, 0.07), metallic=0.55, roughness=0.62, bump=0.09,
        noise_scale=6.0, wave_scale=26.0, color_jitter=0.4,
    )
    m["fascia"] = pbr(
        "rear_deck", (0.20, 0.10, 0.06), metallic=0.6, roughness=0.58, bump=0.07,
        noise_scale=8.0, wave_scale=24.0, color_jitter=0.45,
    )
    m["liner"] = pbr(
        "rear_liner", (0.18, 0.09, 0.05), metallic=0.4, roughness=0.7, bump=0.08,
        noise_scale=7.0, wave_scale=20.0, color_jitter=0.4,
    )
    build_shell(k, m, lx, fascia="fascia")
    frost = pbr(
        "rear_frost", (0.7, 0.82, 0.9), metallic=0.05, roughness=0.25, bump=0.03, noise_scale=10.0,
        emit=(0.55, 0.7, 0.85), emit_strength=0.5, color_jitter=0.8,
    )
    stove_m = pbr("rear_stove", (0.04, 0.035, 0.032), metallic=0.75, roughness=0.48, bump=0.04, noise_scale=5.0)
    ember = pbr("rear_ember", (1.0, 0.32, 0.05), emit=(1.0, 0.28, 0.04), emit_strength=12.0, roughness=0.45, color_jitter=0.65)
    crate_m = pbr("rear_crate", (0.18, 0.10, 0.05), roughness=0.7, bump=0.05, wave_scale=8.0, color_jitter=0.45)
    rag = pbr("rear_rag", (0.22, 0.16, 0.12), roughness=0.85, bump=0.04, noise_scale=8.0, sheen=0.2, color_jitter=0.5)
    grey = fabric("rear_grey", (0.28, 0.26, 0.24))
    brown = fabric("rear_brown", (0.30, 0.18, 0.10))
    thin_bed = pbr("rear_tick", (0.32, 0.28, 0.24), roughness=0.8, bump=0.03, noise_scale=6.0, color_jitter=0.6)
    bulb = pbr("rear_bulb", (1.0, 0.78, 0.45), emit=(1.0, 0.7, 0.35), emit_strength=10.0, roughness=0.3, color_jitter=1.0)
    dim = pbr("rear_dim", (0.7, 0.4, 0.18), emit=(0.8, 0.4, 0.15), emit_strength=3.5, roughness=0.4, color_jitter=1.0)

    # Corrugated ribs and welded patch plates on the far wall.
    x = -3.55
    i = 0
    while x <= 3.55:
        k.box((x, Y_WALL - 0.01, 2.45), (0.025, 0.03, 3.9), m["rust"] if i % 4 == 0 else m["iron"])
        x += 0.20
        i += 1
    for px, pz, w, h in ((-1.4, 3.2, 0.8, 0.55), (0.8, 1.3, 0.7, 0.45), (2.2, 3.6, 0.6, 0.4), (-2.8, 1.6, 0.55, 0.4)):
        k.box((px, Y_WALL - 0.03, pz), (w, 0.02, h), m["girder"])
        k.box((px, Y_WALL - 0.045, pz), (w * 0.92, 0.008, 0.02), m["rivet"])
        k.box((px, Y_WALL - 0.045, pz), (0.02, 0.008, h * 0.85), m["rivet"])

    # Frost creeping along the tail bulkhead (X = -4) and onto the adjacent wall.
    k.box((-3.78, 0.2, 2.6), (0.02, 1.4, 2.4), frost)
    k.box((-3.55, Y_WALL - 0.04, 3.4), (0.45, 0.02, 1.3), frost)
    k.box((-3.40, Y_WALL - 0.04, 1.2), (0.35, 0.02, 0.8), frost)
    k.box((-3.70, -0.2, 4.1), (0.08, 0.8, 0.55), frost)

    # Lower: crates, barrel stove, stools, blanket piles. Ladder is on the right.
    crate(k, -3.35, Y_MID, FLOOR_Z, 0.55, 0.42, 0.4, crate_m, m["iron"])
    crate(k, -3.30, Y_BACK, FLOOR_Z + 0.42, 0.48, 0.36, 0.36, m["wood_dark"], m["rust"])
    crate(k, -2.15, Y_MID, FLOOR_Z, 0.6, 0.5, 0.42, crate_m, m["rust"])
    crate(k, -2.05, Y_HERO, FLOOR_Z + 0.5, 0.4, 0.32, 0.32, m["wood"], None)

    k.cyl((0.05, Y_MID, sit(FLOOR_Z, 0.7)), 0.55, 0.7, stove_m, segs=16)
    k.cyl((0.05, Y_HERO - 0.02, FLOOR_Z + 0.38), 0.22, 0.04, ember, rot=(math.pi / 2, 0.0, 0.0), segs=12)
    for i in range(4):
        k.box((0.05, Y_HERO - 0.04, FLOOR_Z + 0.30 + i * 0.035), (0.16, 0.012, 0.012), ember)
    k.box((0.05, Y_MID, FLOOR_Z + 0.08), (0.62, 0.4, 0.06), m["iron"])
    k.cyl((0.05, Y_MID, FLOOR_Z + 0.78), 0.12, 0.08, stove_m, segs=12)
    stack_pipe(k, 0.05, Y_BACK, FLOOR_Z + 0.82, 4.46, 0.045, stove_m)
    add_light("rear_stove", "POINT", (0.05, Y_HERO, 0.55), 90.0, (1.0, 0.45, 0.15), size=0.2)

    for x in (1.15, 1.75):
        k.cyl((x, Y_HERO, sit(FLOOR_Z, 0.42)), 0.22, 0.42, m["wood"], segs=8)
        k.cyl((x, Y_HERO, FLOOR_Z + 0.44), 0.26, 0.04, m["wood_dark"], segs=8)
    k.box((3.30, Y_MID, sit(FLOOR_Z, 0.16)), (0.6, 0.45, 0.16), rag)
    k.box((3.15, Y_HERO, FLOOR_Z + 0.18), (0.35, 0.25, 0.08), grey)

    # Dim bare bulbs, deliberately uneven.
    for x, z, mat, energy in ((-1.3, 1.75, bulb, 22.0), (1.4, 1.85, dim, 8.0), (-2.2, 3.9, bulb, 16.0), (0.4, 4.05, dim, 7.0)):
        k.cyl((x, Y_HERO, z + 0.12), 0.008, 0.18, m["iron"], segs=6)
        k.sph((x, Y_HERO, z), 0.055, mat, segs=10)
        add_light(k.prefix + "_bulb_%d" % k.n, "POINT", (x, Y_HERO, z), energy, (1.0, 0.62, 0.32), size=0.06)

    # Upper: cramped bunks, lockers, mugs, caged lamps. Keep the right ladder bay clear.
    for i, x in enumerate((-2.55, -0.85, 0.85)):
        blanket = grey if i % 2 == 0 else brown
        bunk(k, x, Y_MID, DECK_Z, m, thin_bed, blanket, rag, width=1.15, depth=0.36)
        bunk(k, x, Y_BACK, DECK_Z + 0.78, m, thin_bed, brown if i % 2 == 0 else grey, rag, width=1.15, depth=0.32)
    k.box((-3.40, Y_BACK, sit(DECK_Z, 1.15)), (0.48, 0.32, 1.15), m["rust"])
    k.box((-3.40, Y_HERO, DECK_Z + 0.7), (0.30, 0.02, 0.02), m["rivet"])
    k.box((1.85, Y_BACK, sit(DECK_Z, 0.95)), (0.42, 0.28, 0.95), m["iron"])
    k.pipe((1.55, Y_BACK, DECK_Z + 1.15), (2.15, Y_BACK, DECK_Z + 1.15), 0.012, m["iron"])
    for i, x in enumerate((1.65, 1.85, 2.05)):
        k.cyl((x, Y_BACK - 0.08, DECK_Z + 1.05), 0.05, 0.07, m["rivet"], segs=8)
        k.torus((x + 0.03, Y_BACK - 0.08, DECK_Z + 1.02), 0.028, 0.006, m["brass"], rot=(0.0, math.pi / 2, 0.0))
    lamp_cage(k, -1.5, Y_HERO, 4.12, m, bulb, energy=14.0, color=(1.0, 0.6, 0.3))
    lamp_cage(k, 0.7, Y_HERO, 4.05, m, dim, energy=8.0, color=(0.9, 0.5, 0.25))


BUILDERS = {
    "water": build_water,
    "industrial": build_industrial,
    "engineering": build_engineering,
    "residential": build_residential,
    "rear": build_rear,
}


def enforce_bounds():
    bpy.context.view_layer.update()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    worst = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        for corner in ob.bound_box:
            w = ob.matrix_world @ Vector(corner)
            mn.x, mn.y, mn.z = min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)
            mx.x, mx.y, mx.z = max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)
            if w.z < Z_MIN - 0.004 or w.z > Z_MAX + 0.004 or w.x < X_MIN - 0.004 or w.x > X_MAX + 0.004 or w.y < Y_MIN - 0.004 or w.y > Y_MAX + 0.004:
                worst.append((ob.name, tuple(round(c, 3) for c in w)))
    log("bounds x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f" % (mn.x, mx.x, mn.y, mx.y, mn.z, mx.z))
    if worst:
        for item in worst[:12]:
            log("OUT %s %s" % item)
        raise RuntimeError("%d mesh corners outside the hull envelope" % len(worst))
    if mn.z > 0.02 or mx.z < 4.73 or mn.x > -3.98 or mx.x < 3.98:
        raise RuntimeError("hull does not reach the ortho frame")


def setup_world_and_render(png_path):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    try:
        scene.cycles.use_adaptive_sampling = False
    except Exception:
        pass
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    try:
        scene.view_layers[0].cycles.use_denoising = True
    except Exception:
        pass
    try:
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
    except Exception:
        pass
    try:
        scene.cycles.sample_clamp_indirect = 12.0
    except Exception:
        pass

    scene.render.resolution_x = 960
    scene.render.resolution_y = 570
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.filepath = png_path
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_file_extension = True

    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.15

    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is None:
        bg = world.node_tree.nodes.new("ShaderNodeBackground")
        out = world.node_tree.nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[0].default_value = (0.055, 0.085, 0.13, 1.0)
    bg.inputs[1].default_value = 0.25

    cam_data = bpy.data.cameras.new("cutaway_cam")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.ortho_scale = 8.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 50.0
    cam = bpy.data.objects.new("cutaway_cam", cam_data)
    cam.location = (0.0, -12.0, 2.375)
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(cam)
    scene.camera = cam


def png_info(path):
    with open(path, "rb") as handle:
        sig = handle.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError("not a png: " + path)
        handle.read(4)
        chunk = handle.read(4)
        if chunk != b"IHDR":
            raise RuntimeError("missing IHDR")
        width, height = struct.unpack(">II", handle.read(8))
    return width, height


def check_alpha(path):
    img = bpy.data.images.load(path)
    try:
        w, h = img.size
        px = list(img.pixels)
    finally:
        bpy.data.images.remove(img)
    def alpha(x, y):
        # Blender stores images bottom-up.
        return px[((y * w) + x) * 4 + 3]
    samples = [
        alpha(0, 0), alpha(w - 1, 0), alpha(0, h - 1), alpha(w - 1, h - 1),
        alpha(w // 2, 0), alpha(w // 2, h - 1), alpha(0, h // 2), alpha(w - 1, h // 2),
    ]
    return min(samples)


def build_one(cid):
    log("=== %s ===" % cid)
    reset_scene()
    kit = Kit(cid)
    BUILDERS[cid](kit)
    enforce_bounds()
    os.makedirs(GLB_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    glb = os.path.join(GLB_DIR, cid + ".glb")
    png = os.path.join(PNG_DIR, cid + ".png")
    if os.environ.get("MERIDIAN_SKIP_RENDER") == "1":
        log("skip render %s (%d objects)" % (cid, kit.n))
        return
    setup_world_and_render(png)
    log("export %s" % glb)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=False)
    log("render %s" % png)
    bpy.ops.render.render(write_still=True)
    if not os.path.isfile(png) or os.path.getsize(png) < 1000:
        raise RuntimeError("render missing: " + png)
    w, h = png_info(png)
    if (w, h) != (960, 570):
        raise RuntimeError("%s is %dx%d" % (png, w, h))
    corner = check_alpha(png)
    log("wrote %s (%d bytes) %s (%d bytes) alpha-edge %.3f" % (
        glb, os.path.getsize(glb), png, os.path.getsize(png), corner))
    # Edge pixels sit on the ortho boundary, so the filter leaves them partly covered.
    # The game treats alpha > 40/255 as solid. Anything under ~0.5 is a real hole.
    if corner < 0.5:
        raise RuntimeError("%s has transparent frame edges (alpha %.3f)" % (cid, corner))


def main():
    ids = None
    if "--" in sys.argv:
        ids = sys.argv[sys.argv.index("--") + 1:]
    if not ids:
        ids = ["water", "industrial", "engineering", "residential", "rear"]
    try:
        bpy.ops.preferences.addon_enable(module="cycles")
    except Exception:
        pass
    try:
        bpy.ops.preferences.addon_enable(module="io_scene_gltf2")
    except Exception:
        pass
    for cid in ids:
        if cid not in BUILDERS:
            raise SystemExit("unknown carriage " + cid)
        build_one(cid)
    log("ALL CARRIAGES DONE")


if __name__ == "__main__":
    main()
