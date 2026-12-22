"""Front Meridian carriages for Blender 5.3.1.

Side-cutaway loco, exec, security, medical, agri.
Hull is locked to X [-4, 4], Y [-1.25, 1.25], Z [0, 4.75].
Lower floor surface Z = 0.22. Upper deck surface Z = 2.28.
Ceiling Z = 4.52. Roof shell Z = 4.52..4.75.
No wheels, bogies, or anything below Z = 0.
No antenna, dish, or stack above Z = 4.75.

Self-contained. Does not import any other project file.
"""
import math
import os
import random
import sys
import traceback

import bpy
import bmesh
from mathutils import Vector

ROOT = "/home/xhacker/revolution-car"
GLB_DIR = os.path.join(ROOT, "public", "models", "carriages")
PNG_DIR = os.path.join(ROOT, "public", "assets", "carriages")

# Locked envelope. Ortho camera maps this rectangle onto 960x570.
X0, X1 = -4.0, 4.0
Y0, Y1 = -1.25, 1.25
Z0, Z1 = 0.0, 4.75
FLOOR = 0.22
DECK_BOT, DECK = 2.08, 2.28
CEIL, ROOF = 4.52, 4.75
Y_FAR0, Y_FAR1 = 1.15, 1.25


def log(msg):
    print(msg, flush=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def darken(c, f=0.62):
    return tuple(max(0.0, v * f) for v in c)


def lighten(c, f=1.28):
    return tuple(min(1.0, v * f) for v in c)


def create_pbr(
    name,
    color,
    metallic=0.0,
    roughness=0.45,
    rough_span=0.16,
    bump=0.10,
    scale=6.5,
    alt=None,
    alt_mix=0.28,
    wave=None,
    wave_scale=11.0,
    emit=None,
    emit_str=0.0,
    emit_var=0.0,
    transmission=0.0,
    aniso=0.0,
    sheen=0.0,
    specular=0.5,
    coat=0.0,
    ior=1.5,
    thin=False,
):
    """Weathered PBR: noise -> MapRange -> Roughness, noise -> Bump -> Normal.
    Wave texture supplies wood grain or corrugated streaking.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        out = nodes.get("Material Output")
        if out:
            links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Specular IOR Level"].default_value = specular
    bsdf.inputs["IOR"].default_value = ior
    if aniso:
        bsdf.inputs["Anisotropic"].default_value = aniso
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if thin:
        bsdf.inputs["Thin Wall"].default_value = True
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.16
    if sheen:
        bsdf.inputs["Sheen Weight"].default_value = sheen
        try:
            bsdf.inputs["Sheen Tint"].default_value = (color[0], color[1], color[2], 1.0)
        except Exception:
            pass
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = (emit[0], emit[1], emit[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_str

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.0
    noise.inputs["Roughness"].default_value = 0.52
    noise.inputs["Distortion"].default_value = 0.15

    rmap = nodes.new("ShaderNodeMapRange")
    rmap.inputs["From Min"].default_value = 0.18
    rmap.inputs["From Max"].default_value = 0.82
    rmap.inputs["To Min"].default_value = max(0.02, roughness - rough_span)
    rmap.inputs["To Max"].default_value = min(0.98, roughness + rough_span)
    links.new(noise.outputs["Factor"], rmap.inputs["Value"])
    links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    height = noise.outputs["Factor"]
    if wave:
        wv = nodes.new("ShaderNodeTexWave")
        wv.wave_type = "BANDS"
        wv.bands_direction = "Z" if wave == "grain" else "X"
        wv.inputs["Scale"].default_value = wave_scale
        wv.inputs["Distortion"].default_value = 2.4 if wave == "grain" else 0.35
        wv.inputs["Detail"].default_value = 1.0
        wv.inputs["Detail Scale"].default_value = 1.2
        add = nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        links.new(noise.outputs["Factor"], add.inputs[0])
        links.new(wv.outputs["Factor"], add.inputs[1])
        mul = nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 0.5
        links.new(add.outputs["Value"], mul.inputs[0])
        height = mul.outputs["Value"]
        grain = nodes.new("ShaderNodeMixRGB")
        links.new(wv.outputs["Factor"], grain.inputs["Factor"])
        c1 = color
        c2 = alt if alt is not None else (lighten(color) if wave == "grain" else darken(color, 0.55))
        grain.inputs["Color1"].default_value = (c1[0], c1[1], c1[2], 1.0)
        grain.inputs["Color2"].default_value = (c2[0], c2[1], c2[2], 1.0)
        links.new(grain.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        mix = nodes.new("ShaderNodeMixRGB")
        cmap = nodes.new("ShaderNodeMapRange")
        cmap.inputs["From Min"].default_value = 0.32
        cmap.inputs["From Max"].default_value = 0.78
        cmap.inputs["To Min"].default_value = 0.0
        cmap.inputs["To Max"].default_value = alt_mix
        links.new(noise.outputs["Factor"], cmap.inputs["Value"])
        links.new(cmap.outputs["Result"], mix.inputs["Factor"])
        alt_c = alt if alt is not None else darken(color, 0.58)
        mix.inputs["Color1"].default_value = (color[0], color[1], color[2], 1.0)
        mix.inputs["Color2"].default_value = (alt_c[0], alt_c[1], alt_c[2], 1.0)
        links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])

    bump_n = nodes.new("ShaderNodeBump")
    bump_n.inputs["Strength"].default_value = bump
    bump_n.inputs["Distance"].default_value = 0.06
    links.new(height, bump_n.inputs["Height"])
    links.new(bump_n.outputs["Normal"], bsdf.inputs["Normal"])

    if emit is not None and emit_var > 0.0:
        emap = nodes.new("ShaderNodeMapRange")
        emap.inputs["From Min"].default_value = 0.2
        emap.inputs["From Max"].default_value = 0.85
        emap.inputs["To Min"].default_value = emit_str * (1.0 - emit_var)
        emap.inputs["To Max"].default_value = emit_str * (1.0 + emit_var)
        links.new(noise.outputs["Factor"], emap.inputs["Value"])
        links.new(emap.outputs["Result"], bsdf.inputs["Emission Strength"])
    return mat


class Kit:
    def __init__(self, prefix):
        self.prefix = prefix
        self.n = 0
        self.col = bpy.context.scene.collection
        self._units = {}
        self._mats = {}

    def mat(self, key, **kwargs):
        if key not in self._mats:
            self._mats[key] = create_pbr("%s_%s" % (self.prefix, key), **kwargs)
        return self._mats[key]

    def _unit(self, kind):
        if kind in self._units:
            return self._units[kind]
        me = bpy.data.meshes.new(self.prefix + "_u_" + kind)
        bm = bmesh.new()
        if kind == "cube":
            bmesh.ops.create_cube(bm, size=1.0)
        elif kind == "cyl":
            bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=16,
                radius1=0.5, radius2=0.5, depth=1.0,
            )
        elif kind == "sph":
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.5)
        elif kind == "cone":
            bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=10,
                radius1=0.5, radius2=0.0, depth=1.0,
            )
        else:
            raise RuntimeError(kind)
        if kind != "cube":
            for f in bm.faces:
                f.smooth = True
        bm.to_mesh(me)
        bm.free()
        self._units[kind] = me
        return me

    def _prim(self, kind, loc, scale, mat, rot):
        self.n += 1
        me = self._unit(kind).copy()
        ob = bpy.data.objects.new("%s_%d" % (self.prefix, self.n), me)
        ob.location = loc
        ob.rotation_euler = rot
        ob.scale = scale
        if mat is not None:
            me.materials.append(mat)
        self.col.objects.link(ob)
        return ob

    def box(self, loc, size, mat, rot=(0.0, 0.0, 0.0)):
        return self._prim("cube", loc, size, mat, rot)

    def cyl(self, loc, diameter, length, mat, rot=(0.0, 0.0, 0.0)):
        return self._prim("cyl", loc, (diameter, diameter, length), mat, rot)

    def sph(self, loc, diameter, mat, scale=None):
        sc = scale if scale is not None else (diameter, diameter, diameter)
        return self._prim("sph", loc, sc, mat, (0.0, 0.0, 0.0))

    def cone(self, loc, diameter, height, mat, rot=(0.0, 0.0, 0.0)):
        return self._prim("cone", loc, (diameter, diameter, height), mat, rot)

    def custom(self, verts, faces, mat):
        self.n += 1
        me = bpy.data.meshes.new("%s_c_%d" % (self.prefix, self.n))
        me.from_pydata(verts, [], faces)
        me.update(calc_edges=True)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        if mat is not None:
            me.materials.append(mat)
        ob = bpy.data.objects.new("%s_c_%d" % (self.prefix, self.n), me)
        self.col.objects.link(ob)
        return ob

    def torus(self, loc, major, minor, mat, rot=(0.0, 0.0, 0.0), seg=14, minor_seg=6):
        bpy.ops.mesh.primitive_torus_add(
            location=loc,
            rotation=rot,
            major_radius=major,
            minor_radius=minor,
            major_segments=seg,
            minor_segments=minor_seg,
        )
        ob = bpy.context.active_object
        self.n += 1
        ob.name = "%s_tor_%d" % (self.prefix, self.n)
        if ob.data.materials:
            ob.data.materials[0] = mat
        else:
            ob.data.materials.append(mat)
        return ob

    def pipe(self, a, b, radius, mat):
        a = Vector(a)
        b = Vector(b)
        d = b - a
        length = d.length
        if length < 1e-5:
            return None
        mid = (a + b) * 0.5
        quat = d.to_track_quat("Z", "Y")
        return self.cyl(tuple(mid), radius * 2.0, length, mat, rot=tuple(quat.to_euler()))

    def spans(self, z, depth, y, ys, mat, x_spans):
        for a, b in x_spans:
            if b - a < 0.02:
                continue
            self.box(((a + b) * 0.5, y, z), (b - a, ys, depth), mat)


def x_spans(x0, x1, gap):
    if not gap:
        return [(x0, x1)]
    g0, g1 = gap
    out = []
    if g0 - x0 > 0.04:
        out.append((x0, g0))
    if x1 - g1 > 0.04:
        out.append((g1, x1))
    return out


def prism(k, y0, y1, profile, mat):
    n = len(profile)
    verts = [(p[0], y0, p[1]) for p in profile] + [(p[0], y1, p[1]) for p in profile]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return k.custom(verts, faces, mat)


def add_light(name, kind, loc, energy, color, size=1.0, rot=(0.0, 0.0, 0.0)):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if kind == "AREA":
        ld.size = size
        try:
            ld.size_y = size
        except Exception:
            pass
    elif kind == "POINT":
        try:
            ld.shadow_soft_size = size
        except Exception:
            pass
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob)
    return ob


def rivet_row(k, x0, x1, y, z, mat, step=0.46, diameter=0.03):
    x = x0
    while x <= x1 + 1e-6:
        k.sph((x, y, z), diameter, mat)
        x += step


# ---------------------------------------------------------------------------
# Shared carriage shell
# ---------------------------------------------------------------------------

def build_shell(k, m, ladder_x=-3.55, roof_x1=4.0, nose=False, ridges=True,
                roof_holes=None, deck_grate=False, light_rgb=(1.0, 0.74, 0.48),
                ceil_rgb=(0.78, 0.86, 1.0)):
    """Open -Y cutaway. Far wall, bulkheads, floor, deck, roof, ladder, lights."""
    gap = (ladder_x - 0.30, ladder_x + 0.30)
    hull = m["hull"]
    trim = m["trim"]
    steel = m["steel"]
    rib = m["rib"]
    deck_m = m["deck"]
    liner = m["liner"]

    # Lower floor: surface exactly FLOOR, girders inside 0..FLOOR, band stays opaque.
    k.spans(0.19, 0.06, 0.0, 2.50, steel, [(-4.0, 4.0)])          # 0.16..0.22
    k.spans(0.025, 0.05, 0.0, 2.50, steel, [(-4.0, 4.0)])         # 0.00..0.05
    k.spans(0.105, 0.11, 0.08, 2.15, rib, [(-4.0, 4.0)])          # backer
    x = -3.72
    while x <= 3.72:
        k.box((x, -1.175, 0.105), (0.05, 0.13, 0.10), trim)
        x += 0.46
    rivet_row(k, -3.55, 3.55, -1.232, 0.185, trim, step=0.50, diameter=0.026)

    # Upper deck slab 2.08..2.28 with a ladder opening. Surface exactly DECK.
    dsp = x_spans(-3.78, 3.78, gap)
    k.spans(2.24, 0.08, -0.02, 2.42, deck_m, dsp)                 # 2.20..2.28
    k.spans(2.105, 0.05, -0.02, 2.42, steel, dsp)                 # 2.08..2.13
    k.spans(2.165, 0.07, 0.10, 2.05, steel, dsp)
    x = -3.5
    while x <= 3.5:
        if gap[0] < x < gap[1]:
            x += 0.48
            continue
        k.box((x, -1.175, 2.165), (0.055, 0.12, 0.07), trim)
        x += 0.48
    rivet_row(k, -3.4, 3.4, -1.230, 2.235, trim, step=0.42, diameter=0.024)
    if deck_grate:
        x = -3.4
        while x <= 3.4:
            if not (gap[0] < x < gap[1]):
                k.box((x, -1.215, 2.18), (0.022, 0.05, 0.14), rib)
            x += 0.16

    # Roof body (any Y fills the ortho silhouette) plus a near cap with holes
    # so flush vents can read inside the roof band without rising past Z1.
    rx0 = -4.0
    body_x1 = roof_x1
    rcx = (rx0 + body_x1) * 0.5
    k.box((rcx, 0.15, 4.635), (body_x1 - rx0, 2.20, 0.23), hull)
    holes = list(roof_holes or [])
    cap_spans = [(rx0, body_x1)]
    for h0, h1 in holes:
        nxt = []
        for a, b in cap_spans:
            if h1 <= a or h0 >= b:
                nxt.append((a, b))
                continue
            if h0 - a > 0.04:
                nxt.append((a, h0))
            if b - h1 > 0.04:
                nxt.append((h1, b))
        cap_spans = nxt
    k.spans(4.655, 0.19, -1.125, 0.25, hull, cap_spans)          # 4.56..4.75
    k.spans(4.55, 0.06, -1.10, 0.22, trim, cap_spans)            # ceiling edge
    x = rx0 + 0.35
    while x < body_x1 - 0.2:
        blocked = False
        for h0, h1 in holes:
            if h0 - 0.05 < x < h1 + 0.05:
                blocked = True
                break
        if not blocked:
            k.sph((x, -1.232, 4.66), 0.028, trim)
        x += 0.62

    # Far wall. Loco replaces the nose portion with a profile plate.
    if nose:
        k.box(((-4.0 + 3.08) * 0.5, 1.20, 2.375), (7.08, 0.10, 4.75), hull)
        prism(k, 1.15, 1.25, [(3.08, 0.0), (4.0, 0.0), (4.0, 2.60), (3.08, 4.75)], hull)
    else:
        k.box((0.0, 1.20, 2.375), (8.0, 0.10, 4.75), hull)
        k.box((3.91, 0.0, 2.375), (0.18, 2.50, 4.75), hull)
    k.box((-3.91, 0.0, 2.375), (0.18, 2.50, 4.75), hull)

    # Interior finish panel on the far wall, in front of the hull plate.
    liner_x1 = 2.95 if nose else 3.72
    k.box(((-3.72 + liner_x1) * 0.5, 1.135, 2.40), (liner_x1 + 3.72, 0.035, 4.05), liner)

    if ridges:
        x = -3.15
        while x <= liner_x1 - 0.3:
            k.box((x, 1.105, 2.42), (0.055, 0.03, 3.95), trim)
            x += 0.78

    # Cutaway frame on the open side, kept on the end posts and header.
    k.box((-3.86, -1.22, 2.40), (0.07, 0.045, 4.15), trim)
    if not nose:
        k.box((3.86, -1.22, 2.40), (0.07, 0.045, 4.15), trim)
    k.box((0.0, -1.22, 4.475), (7.55, 0.04, 0.045), trim)
    k.box((0.0, -1.22, 0.255), (7.55, 0.035, 0.04), trim)

    # Bulkhead rivets and seam plates.
    for z in (0.55, 1.15, 1.75, 2.55, 3.15, 3.75, 4.25):
        k.sph((-3.78, -0.15, z), 0.034, trim)
        k.sph((-3.78, 0.55, z), 0.034, trim)
        if not nose:
            k.sph((3.78, -0.15, z), 0.034, trim)
            k.sph((3.78, 0.55, z), 0.034, trim)
    k.box((-3.79, 0.05, 2.40), (0.025, 1.7, 3.9), trim)
    if not nose:
        k.box((3.79, 0.05, 2.40), (0.025, 1.7, 3.9), trim)

    # Conduits under the ceiling and under the mezzanine.
    k.pipe((-3.55, 0.72, 4.30), (3.45 if not nose else 2.7, 0.72, 4.30), 0.035, m["copper"])
    k.pipe((-3.55, 0.95, 4.16), (3.35 if not nose else 2.55, 0.95, 4.16), 0.028, m["iron"])
    k.pipe((-3.4, 0.35, 1.90), (3.3 if not nose else 2.6, 0.35, 1.90), 0.03, m["iron"])
    x = -3.0
    while x <= (2.4 if nose else 3.0):
        k.box((x, 0.72, 4.38), (0.02, 0.02, 0.12), m["iron"])
        x += 1.35

    # Ladder, lower deck to upper deck, plus a short grab rail above the opening.
    y = -0.22
    k.box((ladder_x - 0.15, y, 1.25), (0.032, 0.032, 2.06), trim)
    k.box((ladder_x + 0.15, y, 1.25), (0.032, 0.032, 2.06), trim)
    z = 0.46
    while z < 2.12:
        k.box((ladder_x, y, z), (0.34, 0.026, 0.024), trim)
        z += 0.28
    k.box((ladder_x - 0.15, y, 2.70), (0.03, 0.03, 0.84), trim)
    k.box((ladder_x + 0.15, y, 2.70), (0.03, 0.03, 0.84), trim)
    k.box((ladder_x, y, 3.10), (0.34, 0.028, 0.028), trim)

    # Subtle back-side railing so the mezzanine reads without blocking the room.
    x = -3.35
    while x <= 3.35:
        if gap[0] - 0.05 < x < gap[1] + 0.05:
            x += 0.85
            continue
        if nose and x > 3.05:
            break
        k.box((x, 0.98, 2.50), (0.028, 0.028, 0.44), trim)
        x += 0.85
    rail_x1 = 2.7 if nose else 3.35
    k.pipe((-3.35, 0.98, 2.70), (rail_x1, 0.98, 2.70), 0.014, m["brass"])
    k.pipe((-3.35, 0.98, 2.48), (rail_x1, 0.98, 2.48), 0.01, trim)

    # Recessed strips under the mezzanine (Z = 2.05) and under the ceiling.
    strip = m["strip"]
    cool = m["strip_cool"]
    xs = (-2.35, 0.15, 2.15) if not nose else (-2.35, -0.15, 1.7)
    for x in xs:
        k.box((x, -0.05, 2.05), (1.05, 0.09, 0.028), strip)
        add_light("lo_%s_%d" % (k.prefix, int((x + 4) * 10)), "AREA",
                  (x, -0.05, 1.82), 70, light_rgb, size=1.15, rot=(0.0, 0.0, 0.0))
        add_light("lop_%s_%d" % (k.prefix, int((x + 4) * 10)), "POINT",
                  (x, 0.15, 1.55), 22, light_rgb, size=0.25)
    cxs = (-2.1, 0.5, 2.4) if not nose else (-2.2, 0.2, 1.85)
    for x in cxs:
        k.box((x, 0.15, 4.40), (0.95, 0.07, 0.025), cool)
        add_light("hi_%s_%d" % (k.prefix, int((x + 4) * 10)), "AREA",
                  (x, 0.1, 4.22), 55, ceil_rgb, size=1.05, rot=(0.0, 0.0, 0.0))

    # Twilight through the open cutaway, plus a softer top-front fill.
    add_light("fill_" + k.prefix, "AREA", (0.0, -6.2, 2.45), 240,
              (0.55, 0.66, 0.82), size=9.0, rot=(math.pi / 2, 0.0, 0.0))
    add_light("bounced_" + k.prefix, "AREA", (0.2, -2.4, 3.6), 55,
              (0.70, 0.78, 0.90), size=4.5, rot=(math.pi / 2, 0.0, 0.0))
    return gap


def porthole(k, x, z, r, frame, glass, sky, y=1.045):
    k.cyl((x, y, z), r * 2.0, 0.03, glass, rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((x, y + 0.035, z), r * 2.0 - 0.02, 0.02, sky, rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((x, y + 0.02, z), r * 2.0 + 0.09, 0.022, frame, rot=(math.pi / 2, 0.0, 0.0))


def rect_window(k, x, z, w, h, frame, glass, sky, y=1.05, frame_t=0.045):
    k.box((x, y, z), (w, 0.025, h), glass)
    k.box((x, y + 0.03, z), (w - 0.04, 0.018, h - 0.04), sky)
    k.box((x, y + 0.012, z), (w + frame_t * 2, 0.02, frame_t), frame)
    k.box((x, y + 0.012, z + h * 0.5), (w + frame_t * 2, 0.02, frame_t), frame)
    k.box((x, y + 0.012, z - h * 0.5), (w + frame_t * 2, 0.02, frame_t), frame)
    k.box((x - w * 0.5, y + 0.012, z), (frame_t, 0.02, h + frame_t), frame)
    k.box((x + w * 0.5, y + 0.012, z), (frame_t, 0.02, h + frame_t), frame)


def arch_profile(cx, z_bot, w, body, inset=0.0):
    """Arch outline in XZ: sill, jambs, and a semicircular crown. One pane, no overlap."""
    r = max(0.08, w * 0.5 - inset)
    z0 = z_bot + inset * 0.6
    crown = z0 + max(0.12, body - inset * 0.4)
    steps = 8
    pts = [(cx - r, z0), (cx - r, crown)]
    for i in range(1, steps):
        ang = math.pi * i / steps
        pts.append((cx - r * math.cos(ang), crown + r * math.sin(ang)))
    pts.append((cx + r, crown))
    pts.append((cx + r, z0))
    return pts


def arch_window(k, x, z_bot, w, body, frame, glass, sky, y=1.05, drapes=None):
    """Single arch pane. Glass, twilight card, and a slightly larger metal frame."""
    r = w * 0.5
    zc = z_bot + body * 0.5
    crown = z_bot + body
    prism(k, y - 0.012, y + 0.012, arch_profile(x, z_bot, w, body, 0.02), glass)
    prism(k, y + 0.02, y + 0.038, arch_profile(x, z_bot, w, body, 0.06), sky)
    prism(k, y + 0.042, y + 0.058, arch_profile(x, z_bot, w, body, -0.04), frame)
    if drapes:
        cloth, brass = drapes
        k.box((x - w * 0.42, y - 0.03, zc + 0.05), (0.12, 0.03, body * 0.92), cloth)
        k.box((x + w * 0.42, y - 0.03, zc + 0.02), (0.10, 0.03, body * 0.78), cloth)
        k.box((x, y - 0.02, crown + r * 0.45), (w + 0.16, 0.025, 0.08), cloth)
        k.box((x, y - 0.035, crown + r * 0.45), (w + 0.22, 0.02, 0.035), brass)


def arch_pipe(k, x, z, r, y, mat, n=5):
    pts = []
    for i in range(n + 1):
        t = math.pi * (1.0 - i / n)
        pts.append((x + r * math.cos(t), y, z + r * math.sin(t)))
    for a, b in zip(pts, pts[1:]):
        k.pipe(a, b, 0.018, mat)


def gauge(k, x, y, z, r, metal, face, needle):
    k.cyl((x, y + 0.012, z), r * 2.0 + 0.03, 0.018, metal, rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((x, y, z), r * 2.0, 0.016, face, rot=(math.pi / 2, 0.0, 0.0))
    k.box((x + r * 0.15, y - 0.012, z + r * 0.05), (0.008, 0.01, r * 0.85), needle)


def bookshelf(k, x0, x1, z0, z1, y, wood, book_mats, rng, shelf_h=0.34):
    k.box(((x0 + x1) * 0.5, y, (z0 + z1) * 0.5), (x1 - x0, 0.10, z1 - z0), wood)
    k.box((x0, y - 0.02, (z0 + z1) * 0.5), (0.04, 0.14, z1 - z0), wood)
    k.box((x1, y - 0.02, (z0 + z1) * 0.5), (0.04, 0.14, z1 - z0), wood)
    z = z0 + 0.04
    while z < z1 - 0.28:
        k.box(((x0 + x1) * 0.5, y - 0.04, z), (x1 - x0 - 0.06, 0.12, 0.03), wood)
        x = x0 + 0.06
        while x < x1 - 0.08:
            bw = 0.045 + rng.random() * 0.035
            bh = 0.22 + rng.random() * 0.08
            if z + bh > z1 - 0.04:
                bh = max(0.16, z1 - z - 0.06)
            mat = book_mats[int(rng.random() * len(book_mats))]
            k.box((x + bw * 0.5, y - 0.07, z + 0.02 + bh * 0.5), (bw, 0.09, bh), mat)
            x += bw + 0.008
        z += shelf_h


def highback(k, x, y, z0, wood, leather):
    for dx, dy in ((-0.16, -0.14), (0.16, -0.14), (-0.16, 0.14), (0.16, 0.14)):
        k.box((x + dx, y + dy, z0 + 0.24), (0.035, 0.035, 0.48), wood)
    k.box((x, y, z0 + 0.50), (0.40, 0.40, 0.06), leather)
    k.box((x, y + 0.17, z0 + 0.92), (0.40, 0.045, 0.78), leather)
    k.box((x, y + 0.19, z0 + 0.92), (0.44, 0.03, 0.82), wood)


def cage_lamp(k, x, y, z, metal, glow):
    k.sph((x, y, z), 0.09, glow)
    k.cyl((x, y, z + 0.12), 0.012, 0.18, metal)
    for dx in (-0.06, 0.06):
        k.box((x + dx, y, z), (0.008, 0.008, 0.16), metal)
    k.cyl((x, y, z), 0.13, 0.012, metal, rot=(math.pi / 2, 0.0, 0.0))
    add_light("cage_%d" % int((x + 5) * 20 + z * 3), "POINT", (x, y - 0.1, z), 28, (1.0, 0.93, 0.8), size=0.12)


def monitor(k, x, y, z, w, h, bezel, screen, rng, tilt=0.0):
    k.box((x, y, z), (w, 0.035, h), bezel, rot=(0.0, tilt, 0.0))
    k.box((x, y - 0.02, z), (w * 0.86, 0.02, h * 0.78), screen, rot=(0.0, tilt, 0.0))
    for i in range(4):
        bh = h * (0.15 + rng.random() * 0.4)
        k.box((x - w * 0.28 + i * w * 0.16, y - 0.034, z - h * 0.18 + bh * 0.5),
              (w * 0.07, 0.012, bh), screen)


def hospital_bed(k, x, y, mats, fold=0):
    z0 = FLOOR
    for dx, dy in ((-0.55, -0.22), (0.55, -0.22), (-0.55, 0.22), (0.55, 0.22)):
        k.box((x + dx, y + dy, z0 + 0.16), (0.035, 0.035, 0.32), mats["steel"])
        k.sph((x + dx, y + dy, z0 + 0.05), 0.06, mats["trim"])
    k.box((x, y, z0 + 0.38), (1.35, 0.55, 0.06), mats["steel"])
    k.box((x, y - 0.02, z0 + 0.48), (1.22, 0.46, 0.10), mats["sheet"])
    k.box((x - 0.42, y - 0.16, z0 + 0.62), (0.34, 0.28, 0.10), mats["pillow"])
    k.sph((x - 0.42, y - 0.18, z0 + 0.70), 0.22, mats["pillow"], scale=(0.32, 0.18, 0.14))
    fx = -0.02 + fold * 0.08
    k.box((x + fx, y - 0.12, z0 + 0.60), (0.78, 0.40, 0.12), mats["blanket"])
    k.box((x + fx + 0.12, y - 0.18, z0 + 0.70), (0.36, 0.28, 0.08), mats["blanket"])
    k.box((x - 0.64, y - 0.02, z0 + 0.78), (0.07, 0.52, 0.82), mats["trim"])
    k.box((x + 0.64, y - 0.02, z0 + 0.52), (0.06, 0.50, 0.36), mats["steel"])
    # IV stand and bag, pulled toward the camera so the side elevation reads.
    k.cyl((x + 0.82, y - 0.28, z0 + 0.90), 0.03, 1.55, mats["steel"])
    k.box((x + 0.82, y - 0.28, z0 + 1.70), (0.22, 0.025, 0.025), mats["steel"])
    k.sph((x + 0.92, y - 0.30, z0 + 1.50), 0.12, mats["iv"], scale=(0.10, 0.07, 0.18))
    k.cyl((x + 0.92, y - 0.30, z0 + 1.20), 0.01, 0.42, mats["iv"])
    # Vitals monitor in the foreground.
    k.box((x - 0.82, y - 0.36, z0 + 0.70), (0.07, 0.16, 0.85), mats["steel"])
    k.box((x - 0.82, y - 0.48, z0 + 1.20), (0.34, 0.04, 0.26), mats["trim"])
    k.box((x - 0.82, y - 0.51, z0 + 1.20), (0.26, 0.018, 0.18), mats["ecg"])
    k.box((x - 0.86, y - 0.525, z0 + 1.22), (0.12, 0.01, 0.016), mats["ecghot"])


def plant(k, x, y, z, kind, mats, rng):
    h = 0.32 + rng.random() * 0.10
    if kind == "leaf":
        k.cyl((x, y, z + h * 0.35), 0.016, h * 0.75, mats["stem"])
        for i in range(4):
            ang = -0.9 + i * 0.5
            k.cone((x, y - 0.02, z + h * 0.62), 0.16, 0.24, mats["leaf"], rot=(0.7, 0.0, ang))
        k.sph((x, y - 0.03, z + h * 0.78), 0.12, mats["leaf"], scale=(0.16, 0.08, 0.10))
    elif kind == "tomato":
        k.cyl((x, y, z + 0.22), 0.014, 0.40, mats["stem"])
        k.sph((x - 0.05, y - 0.02, z + 0.14), 0.08, mats["tomato"])
        k.sph((x + 0.05, y - 0.03, z + 0.22), 0.07, mats["tomato"])
        k.cone((x, y - 0.02, z + 0.38), 0.14, 0.18, mats["leaf"], rot=(0.5, 0.2, 0.4))
    else:
        for i in range(4):
            k.cone((x + (i - 1.5) * 0.035, y - 0.02, z + 0.16), 0.07, 0.32, mats["herb"],
                   rot=(0.2, 0.0, (i - 1.5) * 0.35))


def hydro_level(k, x, y, z, w, mats, rng, hanging=False):
    k.box((x, y, z), (w, 0.42, 0.05), mats["tray"])
    k.box((x, y, z + 0.045), (w - 0.06, 0.34, 0.035), mats["soil"])
    n = 4
    for i in range(n):
        px = x - w * 0.36 + i * (w * 0.72 / max(1, n - 1))
        kind = ("tomato", "leaf", "herb")[i % 3]
        plant(k, px, y, z + 0.06, kind, mats, rng)
    lamp_z = z + 0.48
    k.box((x, y, lamp_z), (w * 0.85, 0.10, 0.035), mats["lamp"])
    add_light("grow_%d_%d" % (int((x + 4) * 8), int(z * 10)), "POINT",
              (x, y - 0.05, lamp_z - 0.08), 18, (1.0, 0.45, 0.62), size=0.15)
    if hanging:
        for i in range(3):
            hx = x - 0.25 + i * 0.25
            k.cyl((hx, y - 0.12, z - 0.16), 0.008, 0.28, mats["stem"])
            k.sph((hx, y - 0.12, z - 0.28), 0.05, mats["tomato"])


# ---------------------------------------------------------------------------
# Carriages
# ---------------------------------------------------------------------------

def palette_common(k, hull_c, liner_c, deck_c, deck_wave="grain"):
    m = {}
    m["hull"] = k.mat("hull", color=hull_c, metallic=0.92, roughness=0.42, rough_span=0.2,
                      bump=0.18, scale=9.0, aniso=0.35, wave="corrug", wave_scale=18.0, alt=darken(hull_c, 0.45))
    m["trim"] = k.mat("trim", color=lighten(hull_c, 1.15), metallic=0.95, roughness=0.34,
                      bump=0.12, scale=14.0, aniso=0.45, alt=(0.25, 0.16, 0.10), alt_mix=0.35)
    m["steel"] = k.mat("steel", color=(0.30, 0.32, 0.34), metallic=0.95, roughness=0.38,
                       bump=0.14, scale=11.0, aniso=0.4, alt=(0.12, 0.10, 0.09))
    m["rib"] = k.mat("rib", color=(0.18, 0.19, 0.20), metallic=0.9, roughness=0.5,
                     bump=0.16, scale=8.0, alt=(0.08, 0.07, 0.06))
    m["deck"] = k.mat("deck", color=deck_c, metallic=0.15 if deck_wave == "grain" else 0.8,
                      roughness=0.55, bump=0.22, scale=8.0, wave=deck_wave, wave_scale=16.0,
                      alt=darken(deck_c, 0.5), coat=0.15 if deck_wave == "grain" else 0.0)
    m["liner"] = k.mat("liner", color=liner_c, metallic=0.25, roughness=0.5, bump=0.12,
                       scale=5.5, wave="grain" if deck_wave == "grain" else "corrug",
                       wave_scale=9.0, alt=darken(liner_c, 0.6))
    m["copper"] = k.mat("copper", color=(0.62, 0.30, 0.16), metallic=1.0, roughness=0.32,
                        bump=0.08, scale=12.0, alt=(0.25, 0.42, 0.28), alt_mix=0.4)
    m["iron"] = k.mat("iron", color=(0.16, 0.15, 0.14), metallic=0.85, roughness=0.48,
                      bump=0.1, scale=7.0, alt=(0.32, 0.18, 0.10))
    m["brass"] = k.mat("brass", color=(0.68, 0.46, 0.18), metallic=1.0, roughness=0.30,
                       bump=0.08, scale=10.0, alt=(0.32, 0.24, 0.10), aniso=0.25)
    m["glass"] = k.mat("glass", color=(0.72, 0.84, 0.92), metallic=0.0, roughness=0.22,
                       rough_span=0.18, bump=0.04, scale=6.0, transmission=0.82, thin=True,
                       ior=1.45, specular=0.6, alt=(0.9, 0.95, 1.0), alt_mix=0.45)
    m["sky"] = k.mat("sky", color=(0.25, 0.40, 0.58), metallic=0.0, roughness=0.35,
                     emit=(0.45, 0.62, 0.85), emit_str=2.4, emit_var=0.2, bump=0.03, scale=3.0)
    m["strip"] = k.mat("strip", color=(1.0, 0.82, 0.55), metallic=0.0, roughness=0.3,
                       emit=(1.0, 0.78, 0.45), emit_str=8.0, bump=0.02, scale=4.0)
    m["strip_cool"] = k.mat("strip_cool", color=(0.75, 0.86, 1.0), metallic=0.0, roughness=0.25,
                            emit=(0.7, 0.84, 1.0), emit_str=6.0, bump=0.02, scale=4.0)
    return m


def build_loco():
    reset_scene()
    k = Kit("loco")
    m = palette_common(k, (0.28, 0.26, 0.23), (0.22, 0.20, 0.18), (0.16, 0.16, 0.17), deck_wave="corrug")
    m["brass_b"] = k.mat("brass_b", color=(0.72, 0.50, 0.20), metallic=1.0, roughness=0.28,
                         bump=0.06, scale=8.0, aniso=0.3)
    m["core"] = k.mat("core", color=(0.25, 0.85, 0.95), metallic=0.1, roughness=0.15,
                      emit=(0.35, 0.95, 1.0), emit_str=28.0, emit_var=0.35, bump=0.05, scale=4.0)
    m["amber"] = k.mat("amber", color=(1.0, 0.55, 0.12), metallic=0.2, roughness=0.25,
                       emit=(1.0, 0.55, 0.1), emit_str=10.0, emit_var=0.3, bump=0.04, scale=3.0)
    m["insul"] = k.mat("insul", color=(0.72, 0.66, 0.52), metallic=0.05, roughness=0.72,
                       bump=0.18, scale=7.0, alt=(0.4, 0.32, 0.22))
    m["face"] = k.mat("face", color=(0.85, 0.78, 0.55), metallic=0.0, roughness=0.35,
                      emit=(1.0, 0.85, 0.5), emit_str=2.2, bump=0.02, scale=6.0)
    m["head"] = k.mat("head", color=(1.0, 0.95, 0.85), metallic=0.0, roughness=0.08,
                      emit=(1.0, 0.95, 0.8), emit_str=18.0, transmission=0.3, bump=0.01, scale=2.0)
    m["screen"] = k.mat("screen", color=(0.15, 0.55, 0.45), metallic=0.0, roughness=0.2,
                        emit=(0.2, 0.9, 0.6), emit_str=7.0, emit_var=0.4, bump=0.02, scale=8.0)
    build_shell(
        k, m, ladder_x=-3.58, roof_x1=3.08, nose=True, ridges=True,
        roof_holes=[(-0.15, 0.55), (1.15, 1.85)], deck_grate=True,
        light_rgb=(1.0, 0.62, 0.28), ceil_rgb=(0.85, 0.88, 1.0),
    )
    # Sloped armor nose, prow, snowplow, flush vents, headlight.
    prism(k, -1.12, 1.18, [(3.08, 4.75), (4.0, 2.60), (3.94, 2.46), (3.08, 4.58)], m["trim"])
    prism(k, -0.85, 1.15, [(3.08, 4.58), (3.94, 2.46), (3.20, 2.46), (3.08, 4.20)], m["hull"])
    k.box((3.965, 0.15, 1.30), (0.07, 1.55, 2.60), m["hull"])
    prism(k, -1.20, 0.95, [(3.42, 0.0), (4.0, 0.0), (4.0, 0.58), (3.48, 0.95)], m["steel"])
    prism(k, -1.22, 0.55, [(3.50, 0.72), (4.0, 0.48), (4.0, 0.62), (3.46, 0.95)], m["trim"])
    for i, x in enumerate((3.55, 3.75, 3.95)):
        k.sph((x, -1.12, 0.32), 0.03, m["brass"])
    k.box((0.20, -1.16, 4.655), (0.62, 0.16, 0.19), m["trim"])
    k.box((1.50, -1.16, 4.655), (0.62, 0.16, 0.19), m["trim"])
    for x in (0.20, 1.50):
        for dz in (-0.045, 0.0, 0.045):
            k.box((x, -1.235, 4.66 + dz), (0.46, 0.028, 0.016), m["rib"])
    k.sph((3.88, -1.02, 2.35), 0.20, m["head"])
    k.cyl((3.86, -0.85, 2.35), 0.30, 0.06, m["brass"], rot=(0.0, math.pi / 2, 0.0))
    add_light("headlamp", "POINT", (3.7, -0.8, 2.35), 60, (1.0, 0.94, 0.8), size=0.2)
    for x, z in ((-2.7, 1.20), (0.3, 1.25), (2.35, 1.15), (-2.2, 3.35), (0.4, 3.40)):
        porthole(k, x, z, 0.26, m["trim"], m["glass"], m["sky"])

    # Perpetual reactor: open cage so the plasma core reads in the side elevation.
    cx, cy, cz = -0.35, 0.02, 1.18
    k.sph((cx, cy, cz), 0.58, m["core"])
    k.sph((cx, cy, cz), 0.30, m["amber"])
    k.cyl((cx, cy, cz), 0.22, 1.7, m["amber"], rot=(0.0, math.pi / 2, 0.0))
    for oy, oz in ((-0.46, -0.40), (-0.46, 0.40), (0.50, -0.36), (0.50, 0.36)):
        k.cyl((cx, cy + oy, cz + oz), 0.07, 2.15, m["steel"], rot=(0.0, math.pi / 2, 0.0))
    k.cyl((cx - 1.05, cy, cz), 1.15, 0.12, m["brass_b"], rot=(0.0, math.pi / 2, 0.0))
    k.cyl((cx + 1.05, cy, cz), 1.15, 0.12, m["brass_b"], rot=(0.0, math.pi / 2, 0.0))
    for ox in (-0.55, 0.15, 0.7):
        k.torus((cx + ox, cy, cz), 0.62, 0.045, m["copper"], rot=(0.0, math.pi / 2, 0.0))
    k.torus((cx + 0.35, cy, cz), 0.50, 0.03, m["amber"], rot=(0.0, math.pi / 2, 0.0), seg=12, minor_seg=5)
    add_light("plasma", "POINT", (cx, cy - 0.1, cz), 180, (0.45, 0.9, 1.0), size=0.35)
    add_light("plasma_w", "POINT", (cx + 0.4, cy, cz + 0.2), 70, (1.0, 0.6, 0.2), size=0.25)
    # Insulated steam mains and valve wheels.
    k.pipe((cx + 0.9, cy, cz + 0.35), (2.4, 0.15, 1.7), 0.07, m["insul"])
    k.pipe((2.4, 0.15, 1.7), (3.15, 0.1, 2.15), 0.055, m["insul"])
    k.pipe((cx - 0.9, cy + 0.2, cz + 0.4), (-2.55, 0.2, 1.85), 0.06, m["insul"])
    k.pipe((-2.55, 0.2, 1.85), (-2.55, 0.35, 3.4), 0.05, m["copper"])
    k.pipe((0.4, 0.55, 1.85), (0.4, 0.7, 3.55), 0.045, m["iron"])
    for px, pz in ((2.15, 1.55), (-2.2, 1.7), (1.2, 1.45)):
        k.torus((px, -0.35, pz), 0.09, 0.014, m["brass"], rot=(math.pi / 2, 0.0, 0.0), seg=12, minor_seg=5)
        k.cyl((px, -0.28, pz), 0.03, 0.08, m["brass"], rot=(0.0, math.pi / 2, 0.0))
    # Analog bay, left of the turbine.
    k.box((-2.75, -0.15, 1.25), (0.7, 0.12, 1.15), m["rib"])
    k.box((-2.75, -0.22, 1.25), (0.62, 0.04, 1.02), m["trim"])
    for i, (dx, dz) in enumerate(((-0.18, 0.28), (0.12, 0.28), (-0.18, -0.05), (0.12, -0.05))):
        gauge(k, -2.75 + dx, -0.28, 1.25 + dz, 0.09, m["brass"], m["face"], m["rib"])
    k.torus((-2.75, -0.42, 0.72), 0.11, 0.016, m["brass"], rot=(math.pi / 2, 0.0, 0.0))
    k.box((-3.15, 0.35, 0.70), (0.35, 0.28, 0.28), m["steel"])
    # Upper-deck armored console, instrument bank, throttles.
    k.box((1.85, -0.05, 2.62), (1.45, 0.55, 0.08), m["steel"])
    for dx in (-0.55, 0.55):
        k.box((1.85 + dx, -0.05, 2.46), (0.08, 0.4, 0.28), m["rib"])
    k.box((1.85, -0.28, 2.95), (1.25, 0.06, 0.48), m["trim"])
    for i in range(5):
        k.box((1.40 + i * 0.22, -0.33, 2.98), (0.14, 0.02, 0.22), m["screen"] if i % 2 == 0 else m["amber"])
    for i, ang in enumerate((-0.5, -0.2, 0.15)):
        k.box((2.35, -0.15 + i * 0.08, 2.85), (0.03, 0.05, 0.22), m["brass"], rot=(0.0, ang, 0.0))
        k.sph((2.35, -0.15 + i * 0.08, 2.98), 0.035, m["amber"])
    k.torus((1.15, -0.45, 3.15), 0.16, 0.018, m["brass"], rot=(math.pi / 2, 0.0, 0.2))
    k.box((1.15, -0.45, 3.15), (0.02, 0.02, 0.22), m["rib"])
    k.box((-1.6, 0.15, 2.55), (0.7, 0.4, 0.08), m["steel"])
    gauge(k, -1.6, -0.05, 2.85, 0.10, m["brass"], m["core"], m["rib"])
    add_light("console", "POINT", (1.85, -0.4, 3.05), 40, (0.4, 1.0, 0.7), size=0.2)
    finish("loco")


def build_exec():
    reset_scene()
    k = Kit("exec")
    rng = random.Random(11)
    m = palette_common(k, (0.16, 0.11, 0.09), (0.24, 0.11, 0.06), (0.28, 0.14, 0.07), deck_wave="grain")
    m["mahog"] = k.mat("mahog", color=(0.32, 0.10, 0.05), metallic=0.05, roughness=0.4,
                       bump=0.16, scale=6.0, wave="grain", wave_scale=14.0, coat=0.4,
                       alt=(0.12, 0.04, 0.02))
    m["leather"] = k.mat("leather", color=(0.18, 0.07, 0.05), metallic=0.0, roughness=0.55,
                         bump=0.12, scale=8.0, sheen=0.35, alt=(0.05, 0.02, 0.02))
    m["cloth"] = k.mat("cloth", color=(0.32, 0.04, 0.06), metallic=0.0, roughness=0.7,
                       bump=0.1, scale=6.0, sheen=0.45, wave="grain", wave_scale=8.0,
                       alt=(0.12, 0.02, 0.03))
    m["rug"] = k.mat("rug", color=(0.38, 0.05, 0.07), metallic=0.0, roughness=0.8,
                     bump=0.2, scale=5.0, sheen=0.3, alt=(0.55, 0.4, 0.2), alt_mix=0.35)
    m["flame"] = k.mat("flame", color=(1.0, 0.72, 0.3), metallic=0.0, roughness=0.3,
                       emit=(1.0, 0.65, 0.25), emit_str=12.0, emit_var=0.4, bump=0.01, scale=2.0)
    m["gilt"] = k.mat("gilt", color=(0.75, 0.55, 0.18), metallic=1.0, roughness=0.25,
                      bump=0.05, scale=8.0, coat=0.2)
    m["page"] = k.mat("page", color=(0.55, 0.42, 0.28), metallic=0.0, roughness=0.6, bump=0.05, scale=10.0)
    m["crystal"] = k.mat("crystal", color=(0.75, 0.88, 0.9), metallic=0.0, roughness=0.05,
                         transmission=0.9, thin=False, ior=1.5, bump=0.01, scale=3.0)
    books = []
    for col in (
        (0.45, 0.08, 0.08), (0.10, 0.18, 0.32), (0.08, 0.28, 0.16), (0.55, 0.38, 0.12),
        (0.28, 0.10, 0.22), (0.15, 0.12, 0.10), (0.40, 0.22, 0.10), (0.12, 0.22, 0.28),
    ):
        books.append(k.mat("bk%d" % len(books), color=col, metallic=0.0, roughness=0.55,
                           bump=0.08, scale=12.0, alt=darken(col, 0.5)))
    build_shell(k, m, ladder_x=-3.58, ridges=False, light_rgb=(1.0, 0.72, 0.42), ceil_rgb=(1.0, 0.82, 0.58))
    # Brass ridge in the roof band, walnut pilasters, arched windows, drapes.
    k.box((0.2, -1.12, 4.64), (2.4, 0.08, 0.12), m["gilt"])
    for x in (-3.2, -1.6, 0.0, 1.6, 3.2):
        k.box((x, 1.10, 2.45), (0.06, 0.025, 3.9), m["brass"])
    for x in (-2.35, 0.15, 2.25):
        arch_window(k, x, 0.40, 1.05, 1.05, m["gilt"], m["glass"], m["sky"], drapes=(m["cloth"], m["brass"]))
        arch_window(k, x, 2.48, 1.05, 0.95, m["gilt"], m["glass"], m["sky"], drapes=(m["cloth"], m["brass"]))
    # Lower council table, chairs, runner, candles.
    k.box((0.35, 0.12, 0.78), (3.3, 0.72, 0.07), m["mahog"])
    for dx, dy in ((-1.45, -0.28), (1.45, -0.28), (-1.45, 0.38), (1.45, 0.38)):
        k.box((0.35 + dx, 0.12 + dy, 0.50), (0.06, 0.06, 0.52), m["mahog"])
    k.box((0.35, 0.12, 0.255), (2.6, 0.55, 0.025), m["rug"])
    for cx in (-0.85, 0.35, 1.55):
        highback(k, cx, -0.42, FLOOR, m["mahog"], m["leather"])
    highback(k, 0.35, 0.55, FLOOR, m["mahog"], m["leather"])
    for cx in (-0.4, 1.15):
        k.cyl((cx, 0.05, 0.95), 0.05, 0.22, m["brass"])
        k.cyl((cx, 0.05, 1.10), 0.025, 0.08, m["page"])
        k.sph((cx, 0.05, 1.16), 0.045, m["flame"])
    add_light("candles", "POINT", (0.4, -0.1, 1.3), 30, (1.0, 0.7, 0.4), size=0.15)
    # Chandelier and sconces.
    k.cyl((0.1, -0.15, 4.15), 0.018, 0.7, m["brass"])
    k.sph((0.1, -0.15, 3.78), 0.08, m["gilt"])
    for dx in (-0.32, 0.32):
        k.pipe((0.1, -0.15, 3.78), (0.1 + dx, -0.15, 3.55), 0.014, m["brass"])
        k.cyl((0.1 + dx, -0.15, 3.42), 0.035, 0.16, m["page"])
        k.sph((0.1 + dx, -0.15, 3.52), 0.04, m["flame"])
    k.cyl((0.1, -0.15, 3.55), 0.04, 0.18, m["page"])
    k.sph((0.1, -0.15, 3.68), 0.045, m["flame"])
    add_light("chandelier", "POINT", (0.1, -0.2, 3.6), 55, (1.0, 0.74, 0.42), size=0.25)
    for x, z in ((-3.15, 1.35), (3.15, 1.35), (-3.15, 3.25), (3.15, 3.25)):
        k.box((x, 1.02, z), (0.08, 0.05, 0.16), m["brass"])
        k.sph((x, 0.96, z), 0.07, m["flame"])
    # Upper library.
    bookshelf(k, -3.15, -0.75, 2.36, 4.35, 0.92, m["mahog"], books, rng)
    bookshelf(k, 0.95, 3.45, 2.36, 4.35, 0.92, m["mahog"], books, rng)
    k.cyl((0.15, 1.02, 3.35), 0.62, 0.03, m["page"], rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((0.15, 0.99, 3.35), 0.74, 0.025, m["gilt"], rot=(math.pi / 2, 0.0, 0.0))
    k.sph((0.15, 0.97, 3.35), 0.16, m["gilt"], scale=(0.10, 0.03, 0.22))
    k.sph((-2.15, 0.15, 2.78), 0.26, m["brass"])
    k.cyl((-2.15, 0.15, 2.52), 0.03, 0.28, m["brass"])
    k.box((-2.15, 0.15, 2.40), (0.28, 0.22, 0.04), m["mahog"])
    k.torus((-2.15, 0.15, 2.78), 0.15, 0.012, m["gilt"], rot=(math.pi / 2, 0.0, 0.4), seg=12, minor_seg=4)
    highback(k, 1.7, -0.25, DECK, m["mahog"], m["leather"])
    highback(k, 2.55, -0.15, DECK, m["mahog"], m["leather"])
    k.box((-2.7, -0.2, 2.62), (0.7, 0.32, 0.08), m["mahog"])
    for dx in (-0.28, 0.28):
        k.box((-2.7 + dx, -0.2, 2.46), (0.04, 0.28, 0.28), m["mahog"])
    k.cyl((-2.55, -0.32, 2.78), 0.07, 0.16, m["crystal"])
    k.sph((-2.55, -0.32, 2.90), 0.09, m["crystal"])
    k.sph((-2.42, -0.30, 2.74), 0.045, m["amber"] if False else m["gilt"])
    k.cyl((-2.85, -0.28, 2.74), 0.05, 0.10, m["crystal"])
    finish("exec")


def build_security():
    reset_scene()
    k = Kit("security")
    rng = random.Random(19)
    m = palette_common(k, (0.13, 0.14, 0.15), (0.16, 0.17, 0.18), (0.20, 0.21, 0.22), deck_wave="corrug")
    m["glow"] = k.mat("glow", color=(1.0, 0.92, 0.75), metallic=0.0, roughness=0.2,
                      emit=(1.0, 0.9, 0.7), emit_str=9.0, bump=0.01, scale=2.0)
    m["red"] = k.mat("red", color=(0.7, 0.02, 0.02), metallic=0.1, roughness=0.25,
                     emit=(1.0, 0.05, 0.02), emit_str=14.0, emit_var=0.45, transmission=0.25, bump=0.02, scale=3.0)
    m["screen"] = k.mat("screen", color=(0.05, 0.35, 0.4), metallic=0.0, roughness=0.2,
                        emit=(0.15, 0.95, 1.0), emit_str=18.0, emit_var=0.35, bump=0.02, scale=7.0)
    m["screen2"] = k.mat("screen2", color=(0.05, 0.25, 0.1), metallic=0.0, roughness=0.2,
                         emit=(0.25, 1.0, 0.4), emit_str=16.0, emit_var=0.35, bump=0.02, scale=6.0)
    m["amber"] = k.mat("amber", color=(0.6, 0.35, 0.05), metallic=0.0, roughness=0.3,
                       emit=(1.0, 0.65, 0.12), emit_str=12.0, bump=0.02, scale=4.0)
    m["gun"] = k.mat("gun", color=(0.08, 0.08, 0.09), metallic=0.7, roughness=0.35, bump=0.08, scale=12.0)
    m["shield"] = k.mat("shield", color=(0.12, 0.16, 0.20), metallic=0.5, roughness=0.35,
                        bump=0.06, scale=6.0, alt=(0.02, 0.08, 0.18))
    m["pad"] = k.mat("pad", color=(0.22, 0.24, 0.26), metallic=0.1, roughness=0.7, bump=0.15, scale=5.0)
    build_shell(
        k, m, ladder_x=3.52, ridges=True, roof_holes=[(-0.15, 0.55)],
        light_rgb=(0.85, 0.9, 1.0), ceil_rgb=(0.75, 0.82, 1.0),
    )
    # Flush ceiling strobe inside the roof hole, plus an interior lens under the ceiling.
    k.cyl((0.2, -1.08, 4.655), 0.18, 0.09, m["trim"])
    k.sph((0.2, -1.16, 4.655), 0.12, m["red"])
    k.cyl((0.35, 0.15, 4.40), 0.20, 0.06, m["red"], rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((0.35, 0.15, 4.46), 0.14, 0.08, m["trim"])
    add_light("strobe", "POINT", (0.35, 0.0, 4.25), 25, (1.0, 0.15, 0.1), size=0.15)
    for x, z in ((-2.6, 1.2), (2.4, 1.15), (-1.5, 3.4), (1.6, 3.35)):
        porthole(k, x, z, 0.22, m["trim"], m["glass"], m["sky"])
        k.box((x, 1.02, z), (0.012, 0.02, 0.40), m["trim"])
        k.box((x, 1.02, z), (0.40, 0.02, 0.012), m["trim"])
    # Cage lights.
    for x, z in ((-1.2, 1.65), (1.4, 1.60), (-2.4, 3.7), (1.1, 3.65)):
        cage_lamp(k, x, -0.15, z, m["trim"], m["glow"])
    # Jail, left half.
    x = -3.45
    while x <= -0.35:
        k.cyl((x, -0.62, 1.12), 0.028, 1.80, m["trim"])
        x += 0.13
    for z in (0.40, 1.15, 1.90):
        k.box((-1.9, -0.62, z), (3.15, 0.02, 0.03), m["steel"])
    k.box((-0.32, -0.55, 1.15), (0.08, 0.08, 1.85), m["steel"])
    k.box((-0.32, -0.70, 1.20), (0.05, 0.06, 0.12), m["brass"])
    # Double bunk and a second rack, toilet, bench.
    for bx, bz in ((-2.55, 0.48), (-2.55, 1.22)):
        k.box((bx, 0.35, bz), (1.05, 0.46, 0.045), m["steel"])
        k.box((bx, 0.35, bz + 0.06), (0.98, 0.40, 0.05), m["pad"])
        k.box((bx - 0.35, 0.35, bz + 0.12), (0.22, 0.22, 0.05), m["pad"])
    for dx in (-3.05, -2.05):
        k.box((dx, 0.35, 0.95), (0.04, 0.04, 1.45), m["trim"])
    k.box((-3.35, 0.55, 0.48), (0.28, 0.26, 0.18), m["steel"])
    k.sph((-3.42, 0.45, 0.58), 0.20, m["steel"])
    k.box((-3.22, 0.55, 0.78), (0.14, 0.20, 0.28), m["trim"])
    k.box((-1.15, 0.45, 0.42), (0.7, 0.28, 0.10), m["steel"])
    # Armory, right half (clear of the ladder at x=3.52).
    k.box((1.7, 0.55, 1.15), (1.6, 0.08, 1.5), m["rib"])
    for i, x in enumerate((1.05, 1.28, 1.52, 1.78, 2.05)):
        k.box((x, 0.40, 1.05), (0.045, 0.04, 1.05), m["gun"])
        k.box((x, 0.40, 0.62), (0.07, 0.045, 0.16), m["mahog"] if False else m["pad"])
        k.box((x, 0.38, 1.35), (0.06, 0.03, 0.08), m["trim"])
    k.box((2.55, 0.25, 1.05), (0.5, 0.05, 0.95), m["shield"])
    k.box((2.55, 0.21, 1.15), (0.28, 0.02, 0.16), m["screen"])
    k.box((3.05, 0.40, 0.85), (0.28, 0.22, 0.7), m["steel"])
    # Upper surveillance wall, desk, cabinets.
    screens = [m["screen"], m["screen2"], m["amber"], m["screen"]]
    idx = 0
    for row, z in enumerate((3.15, 3.85)):
        for col, x in enumerate((-2.7, -1.9, -1.1, -0.3)):
            monitor(k, x, 0.95, z, 0.62, 0.42, m["trim"], screens[idx % 4], rng, tilt=0.08 * (col - 1.5))
            idx += 1
    add_light("mon_l", "POINT", (-1.6, 0.4, 3.5), 50, (0.35, 0.85, 1.0), size=0.3)
    k.box((1.55, 0.05, 2.70), (1.35, 0.5, 0.07), m["steel"])
    for dx in (-0.5, 0.5):
        k.box((1.55 + dx, 0.05, 2.48), (0.06, 0.4, 0.32), m["rib"])
    k.box((1.35, -0.15, 2.95), (0.55, 0.16, 0.28), m["trim"])
    k.box((1.35, -0.24, 2.98), (0.38, 0.02, 0.16), m["screen"])
    k.cyl((1.7, -0.2, 2.82), 0.04, 0.08, m["trim"])
    k.sph((1.7, -0.28, 2.82), 0.045, m["rib"])
    for i in range(4):
        k.cyl((1.85, -0.22, 2.78 + i * 0.06), 0.03, 0.02, m["brass"])
    k.box((2.55, 0.35, 3.15), (0.48, 0.32, 1.15), m["steel"])
    for i in range(4):
        k.box((2.55, 0.18, 2.70 + i * 0.26), (0.44, 0.02, 0.018), m["trim"])
    k.box((1.0, -0.35, 2.52), (0.32, 0.28, 0.06), m["pad"])
    k.box((1.0, -0.35, 2.78), (0.30, 0.05, 0.42), m["pad"])
    finish("security")


def build_medical():
    reset_scene()
    k = Kit("medical")
    m = palette_common(k, (0.62, 0.66, 0.68), (0.78, 0.82, 0.80), (0.70, 0.73, 0.74), deck_wave="corrug")
    m["liner"] = k.mat("enamel", color=(0.82, 0.86, 0.84), metallic=0.15, roughness=0.28,
                       bump=0.05, scale=8.0, coat=0.35, alt=(0.65, 0.72, 0.70))
    m["sheet"] = k.mat("sheet", color=(0.88, 0.90, 0.90), metallic=0.0, roughness=0.65,
                       bump=0.06, scale=7.0, sheen=0.2)
    m["pillow"] = k.mat("pillow", color=(0.92, 0.93, 0.92), metallic=0.0, roughness=0.7, bump=0.05, scale=5.0)
    m["blanket"] = k.mat("blanket", color=(0.20, 0.48, 0.52), metallic=0.0, roughness=0.65,
                         bump=0.1, scale=4.0, sheen=0.25, wave="grain", wave_scale=7.0,
                         alt=(0.55, 0.75, 0.78))
    m["iv"] = k.mat("iv", color=(0.65, 0.9, 0.85), metallic=0.0, roughness=0.08,
                    transmission=0.75, thin=True, ior=1.4, bump=0.01, scale=3.0,
                    emit=(0.4, 0.8, 0.7), emit_str=0.4)
    m["ecg"] = k.mat("ecg", color=(0.02, 0.12, 0.06), metallic=0.0, roughness=0.2,
                     emit=(0.15, 0.9, 0.35), emit_str=6.0, emit_var=0.35, bump=0.01, scale=5.0)
    m["ecghot"] = k.mat("ecghot", color=(0.6, 1.0, 0.7), metallic=0.0, roughness=0.2,
                        emit=(0.7, 1.0, 0.8), emit_str=12.0, bump=0.0, scale=2.0)
    m["cross"] = k.mat("cross", color=(0.85, 0.1, 0.1), metallic=0.0, roughness=0.3,
                       emit=(1.0, 0.12, 0.1), emit_str=8.0, bump=0.02, scale=2.0)
    m["lightbox"] = k.mat("lightbox", color=(0.9, 0.92, 0.9), metallic=0.0, roughness=0.2,
                          emit=(0.95, 0.97, 0.95), emit_str=5.0, bump=0.01, scale=2.0)
    m["vial_r"] = k.mat("vial_r", color=(0.6, 0.08, 0.1), metallic=0.0, roughness=0.1,
                        transmission=0.55, emit=(0.6, 0.05, 0.05), emit_str=0.6, bump=0.01, scale=3.0)
    m["vial_b"] = k.mat("vial_b", color=(0.1, 0.25, 0.6), metallic=0.0, roughness=0.1,
                        transmission=0.55, emit=(0.1, 0.3, 0.8), emit_str=0.5, bump=0.01, scale=3.0)
    m["vial_g"] = k.mat("vial_g", color=(0.1, 0.45, 0.25), metallic=0.0, roughness=0.1,
                        transmission=0.55, emit=(0.1, 0.5, 0.25), emit_str=0.4, bump=0.01, scale=3.0)
    m["vial_a"] = k.mat("vial_a", color=(0.75, 0.5, 0.1), metallic=0.0, roughness=0.1,
                        transmission=0.5, emit=(0.8, 0.5, 0.1), emit_str=0.5, bump=0.01, scale=3.0)
    m["crate"] = k.mat("crate", color=(0.45, 0.48, 0.46), metallic=0.3, roughness=0.5, bump=0.1, scale=6.0)
    build_shell(k, m, ladder_x=-3.58, ridges=False, light_rgb=(0.85, 0.93, 1.0), ceil_rgb=(0.9, 0.95, 1.0))
    # Repaint liner as pale enamel (the cached hull liner was gunmetal-ish; overlay a slab).
    k.box((0.0, 1.11, 2.45), (7.3, 0.02, 3.9), m["liner"])
    for x in (-2.4, 0.2, 2.5):
        rect_window(k, x, 1.25, 1.25, 0.62, m["trim"], m["glass"], m["sky"])
        rect_window(k, x, 3.45, 1.35, 0.78, m["trim"], m["glass"], m["sky"])
    # Red-cross lightbox on the upper back wall.
    k.box((-3.15, 1.07, 3.40), (0.55, 0.03, 0.55), m["lightbox"])
    k.box((-3.15, 1.05, 3.40), (0.12, 0.02, 0.38), m["cross"])
    k.box((-3.15, 1.05, 3.40), (0.38, 0.02, 0.12), m["cross"])
    add_light("cross_l", "POINT", (-3.15, 0.7, 3.4), 18, (1.0, 0.85, 0.85), size=0.2)
    # Cool surgical strips (mesh + lights already cool from shell; add a brighter pair).
    for x in (-1.5, 1.6):
        k.box((x, -0.1, 1.95), (1.3, 0.08, 0.03), m["strip_cool"])
        add_light("surg_%d" % int(x * 10), "AREA", (x, -0.1, 1.75), 160, (0.9, 0.96, 1.0), size=1.3)
    for i, x in enumerate((-2.15, 0.15, 2.35)):
        hospital_bed(k, x, 0.05, m, fold=i)
    # Upper clinic: cabinets, prep table, lamp, autoclave, crates.
    k.box((-1.6, 0.85, 3.35), (2.3, 0.16, 1.5), m["steel"])
    k.box((-1.6, 0.74, 3.35), (2.15, 0.02, 1.35), m["glass"])
    k.box((-1.6, 0.78, 3.35), (2.1, 0.012, 1.28), m["sky"])
    vials = [m["vial_r"], m["vial_b"], m["vial_g"], m["vial_a"]]
    for row, z in enumerate((2.85, 3.25, 3.65)):
        for i in range(8):
            k.cyl((-2.55 + i * 0.26, 0.58, z), 0.055, 0.18, vials[(i + row) % 4])
            k.cyl((-2.55 + i * 0.26, 0.58, z + 0.10), 0.06, 0.035, m["trim"])
    k.box((1.55, 0.05, 2.78), (1.15, 0.5, 0.07), m["steel"])
    for dx in (-0.45, 0.45):
        k.box((1.55 + dx, 0.05, 2.55), (0.05, 0.42, 0.48), m["trim"])
    k.box((1.55, 0.05, 2.84), (1.05, 0.42, 0.02), m["liner"])
    # Articulated exam lamp.
    k.cyl((2.15, -0.15, 3.15), 0.03, 0.7, m["trim"])
    k.pipe((2.15, -0.15, 3.45), (1.55, -0.25, 3.7), 0.02, m["trim"])
    k.pipe((1.55, -0.25, 3.7), (1.35, -0.35, 3.45), 0.02, m["steel"])
    k.cyl((1.35, -0.38, 3.32), 0.16, 0.08, m["trim"], rot=(0.4, 0.0, 0.0))
    k.cyl((1.35, -0.42, 3.28), 0.10, 0.03, m["strip_cool"], rot=(0.4, 0.0, 0.0))
    add_light("exam", "POINT", (1.4, -0.3, 3.15), 40, (0.95, 0.97, 1.0), size=0.12)
    k.box((3.15, 0.45, 3.15), (0.5, 0.4, 0.85), m["steel"])
    k.cyl((3.15, 0.22, 3.20), 0.28, 0.04, m["trim"], rot=(math.pi / 2, 0.0, 0.0))
    k.cyl((3.15, 0.20, 3.20), 0.16, 0.02, m["glass"], rot=(math.pi / 2, 0.0, 0.0))
    k.box((3.15, 0.20, 3.55), (0.06, 0.02, 0.06), m["ecg"])
    k.box((-3.2, 0.15, 2.55), (0.4, 0.32, 0.32), m["crate"])
    k.box((2.7, -0.35, 2.48), (0.38, 0.28, 0.22), m["crate"])
    k.box((2.7, -0.35, 2.60), (0.40, 0.30, 0.03), m["trim"])
    finish("medical")


def build_agri():
    reset_scene()
    k = Kit("agri")
    rng = random.Random(23)
    m = palette_common(k, (0.22, 0.28, 0.24), (0.18, 0.24, 0.20), (0.30, 0.22, 0.12), deck_wave="grain")
    m["tray"] = k.mat("tray", color=(0.15, 0.17, 0.16), metallic=0.6, roughness=0.4, bump=0.08, scale=8.0)
    m["soil"] = k.mat("soil", color=(0.10, 0.06, 0.04), metallic=0.0, roughness=0.9, bump=0.25, scale=5.0,
                      alt=(0.18, 0.12, 0.06))
    m["stem"] = k.mat("stem", color=(0.16, 0.32, 0.12), metallic=0.0, roughness=0.6, bump=0.1, scale=4.0)
    m["leaf"] = k.mat("leaf", color=(0.12, 0.38, 0.10), metallic=0.0, roughness=0.45, bump=0.15, scale=3.5,
                      sheen=0.25, alt=(0.25, 0.5, 0.12), alt_mix=0.5)
    m["herb"] = k.mat("herb", color=(0.22, 0.45, 0.16), metallic=0.0, roughness=0.5, bump=0.12, scale=4.0,
                      alt=(0.45, 0.55, 0.18))
    m["tomato"] = k.mat("tomato", color=(0.55, 0.06, 0.04), metallic=0.0, roughness=0.35, bump=0.08,
                        scale=4.0, sheen=0.3, coat=0.2, alt=(0.35, 0.08, 0.05))
    m["lamp"] = k.mat("lamp", color=(1.0, 0.45, 0.65), metallic=0.0, roughness=0.25,
                      emit=(1.0, 0.4, 0.6), emit_str=10.0, emit_var=0.25, bump=0.02, scale=3.0)
    m["water"] = k.mat("water", color=(0.15, 0.45, 0.55), metallic=0.0, roughness=0.06,
                       transmission=0.85, ior=1.33, bump=0.02, scale=3.0,
                       emit=(0.1, 0.35, 0.45), emit_str=0.3)
    m["tank"] = k.mat("tank", color=(0.7, 0.82, 0.84), metallic=0.05, roughness=0.08,
                      transmission=0.7, thin=True, ior=1.45, bump=0.02, scale=3.0)
    m["basket"] = k.mat("basket", color=(0.42, 0.26, 0.12), metallic=0.0, roughness=0.65,
                        bump=0.2, scale=6.0, wave="grain", wave_scale=12.0, alt=(0.22, 0.12, 0.05))
    m["produce"] = k.mat("produce", color=(0.55, 0.42, 0.12), metallic=0.0, roughness=0.5, bump=0.1, scale=4.0)
    build_shell(k, m, ladder_x=-3.58, ridges=False, light_rgb=(1.0, 0.62, 0.55), ceil_rgb=(0.85, 1.0, 0.8))
    # Glass atrium arches and misting copper, both decks.
    for x in (-2.55, -0.85, 0.85, 2.55):
        arch_window(k, x, 0.38, 1.15, 1.05, m["copper"], m["glass"], m["sky"])
        arch_window(k, x, 2.50, 1.15, 1.00, m["copper"], m["glass"], m["sky"])
        arch_pipe(k, x, 1.43, 0.58, 1.0, m["copper"])
        arch_pipe(k, x, 3.50, 0.58, 1.0, m["copper"])
        k.cyl((x - 0.5, 1.0, 1.43), 0.03, 0.05, m["brass"])
        k.sph((x - 0.5, 0.98, 1.38), 0.03, m["water"])
    k.pipe((-3.3, 0.85, 4.05), (3.3, 0.85, 4.05), 0.03, m["copper"])
    k.pipe((-3.3, 0.8, 1.95), (3.3, 0.8, 1.95), 0.025, m["copper"])
    # Racks. Uprights shared per bay.
    bays = ((-2.15, 0.15, FLOOR, False), (0.85, 0.2, FLOOR, False),
            (-1.9, 0.1, DECK, True), (1.15, 0.15, DECK, True))
    for x, y, z0, hang in bays:
        top = 1.95 if z0 < 1.0 else 4.25
        k.box((x - 0.7, y, (z0 + top) * 0.5), (0.04, 0.04, top - z0), m["trim"])
        k.box((x + 0.7, y, (z0 + top) * 0.5), (0.04, 0.04, top - z0), m["trim"])
        levels = (0.12, 0.72, 1.32) if z0 < 1.0 else (0.12, 0.75, 1.38)
        for i, dz in enumerate(levels):
            hydro_level(k, x, y, z0 + dz, 1.45, m, rng, hanging=hang and i == 0)
    # Tanks and harvest baskets.
    k.cyl((3.25, 0.35, 0.85), 0.42, 1.15, m["tank"])
    k.cyl((3.25, 0.35, 0.78), 0.32, 0.85, m["water"])
    k.cyl((3.25, 0.35, 1.45), 0.46, 0.06, m["brass"])
    k.cyl((3.15, 0.4, 3.15), 0.36, 0.85, m["tank"])
    k.cyl((3.15, 0.4, 3.05), 0.26, 0.55, m["water"])
    k.cyl((3.15, 0.4, 3.60), 0.40, 0.05, m["copper"])
    k.pipe((3.25, 0.35, 1.4), (2.3, 0.3, 1.7), 0.02, m["copper"])
    for x, z, y in ((2.15, 0.36, -0.45), (-3.15, 2.48, -0.2), (2.4, 2.50, -0.35)):
        k.box((x, y, z), (0.42, 0.32, 0.10), m["basket"])
        k.box((x, y, z + 0.08), (0.40, 0.02, 0.10), m["basket"])
        k.box((x, y, z + 0.08), (0.02, 0.30, 0.10), m["basket"])
        k.sph((x - 0.08, y, z + 0.16), 0.08, m["tomato"])
        k.sph((x + 0.08, y, z + 0.15), 0.07, m["produce"])
        k.sph((x, y + 0.02, z + 0.20), 0.06, m["leaf"])
    add_light("grow_fill", "AREA", (0.0, -1.0, 3.2), 80, (1.0, 0.55, 0.6), size=3.5,
              rot=(math.pi / 2, 0.0, 0.0))
    finish("agri")


# ---------------------------------------------------------------------------
# Camera, render, export
# ---------------------------------------------------------------------------

def setup_world():
    scene = bpy.context.scene
    w = bpy.data.worlds.new("MeridianWorld")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.20, 0.28, 0.40, 1.0)
        bg.inputs[1].default_value = 0.25


def setup_camera():
    scene = bpy.context.scene
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.sensor_fit = "HORIZONTAL"
    cam_d.ortho_scale = 8.0
    cam_d.clip_start = 0.1
    cam_d.clip_end = 50.0
    cam = bpy.data.objects.new("Cam", cam_d)
    cam.location = (0.0, -12.0, 2.375)
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(cam)
    scene.camera = cam


def setup_render(png_path, samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    try:
        scene.cycles.use_adaptive_sampling = False
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.15
    scene.render.resolution_x = 960
    scene.render.resolution_y = 570
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.filepath = png_path
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_file_extension = True
    try:
        scene.render.use_compositing = False
        scene.render.use_sequencer = False
    except Exception:
        pass
    try:
        scene.view_layers[0].cycles.use_denoising = True
    except Exception:
        pass


def audit(car_id):
    bpy.context.view_layer.update()
    minx = miny = minz = 1e9
    maxx = maxy = maxz = -1e9
    bad = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        for corner in ob.bound_box:
            w = ob.matrix_world @ Vector(corner)
            minx, maxx = min(minx, w.x), max(maxx, w.x)
            miny, maxy = min(miny, w.y), max(maxy, w.y)
            minz, maxz = min(minz, w.z), max(maxz, w.z)
            if (w.x < -4.012 or w.x > 4.012 or w.y < -1.255 or w.y > 1.255
                    or w.z < -0.012 or w.z > 4.762):
                bad.append((ob.name, round(w.x, 3), round(w.y, 3), round(w.z, 3)))
    log("%s bounds x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f  meshes %d" % (
        car_id, minx, maxx, miny, maxy, minz, maxz,
        sum(1 for o in bpy.context.scene.objects if o.type == "MESH")))
    if bad:
        for row in bad[:12]:
            log("  OOB %s %s" % (row[0], row[1:]))
        raise SystemExit("%s: %d objects outside hull" % (car_id, len(bad)))
    if minx > -3.97 or maxx < 3.97 or minz > 0.04 or maxz < 4.72:
        raise SystemExit("%s does not fill the frame bounds" % car_id)


def finish(car_id):
    samples = int(os.environ.get("MERIDIAN_SAMPLES", "32"))
    do_render = os.environ.get("MERIDIAN_NORENDER", "") != "1"
    audit(car_id)
    setup_world()
    setup_camera()
    os.makedirs(GLB_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    glb = os.path.join(GLB_DIR, car_id + ".glb")
    png = os.path.join(PNG_DIR, car_id + ".png")
    log("export %s" % glb)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=False)
    if do_render:
        setup_render(png, samples)
        log("render %s samples %d" % (png, samples))
        bpy.ops.render.render(write_still=True)
        if not os.path.isfile(png):
            for fn in os.listdir(PNG_DIR):
                if fn.startswith(car_id) and fn.lower().endswith(".png") and fn != car_id + ".png":
                    os.replace(os.path.join(PNG_DIR, fn), png)
                    break
        if not os.path.isfile(png):
            raise SystemExit("missing render %s" % png)
        img = bpy.data.images.load(png)
        w, h = int(img.size[0]), int(img.size[1])
        channels = int(img.channels)
        log("VERIFY %s png %dx%d ch %d bytes %d  glb %d" % (
            car_id, w, h, channels, os.path.getsize(png), os.path.getsize(glb)))
        if (w, h) != (960, 570):
            raise SystemExit("%s png is %dx%d" % (car_id, w, h))
        if channels < 4:
            raise SystemExit("%s png is not RGBA" % car_id)
    else:
        log("VERIFY %s glb %d (render skipped)" % (car_id, os.path.getsize(glb)))
    if os.path.getsize(glb) < 1000:
        raise SystemExit("%s glb too small" % car_id)


BUILDERS = (
    ("loco", build_loco),
    ("exec", build_exec),
    ("security", build_security),
    ("medical", build_medical),
    ("agri", build_agri),
)


def main():
    only = os.environ.get("MERIDIAN_ONLY", "").strip()
    wanted = set(only.split(",")) if only else None
    log("Blender %s  cars %s" % (bpy.app.version_string, only or "all"))
    for cid, fn in BUILDERS:
        if wanted and cid not in wanted:
            continue
        log("--- " + cid)
        fn()
    log("done")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        sys.exit(1)
