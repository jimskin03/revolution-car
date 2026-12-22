"""Front-of-train carriages for Blender 5.3.1.

Builds loco, exec, security, medical, agri. Exports GLB and a 640x380
orthographic cutaway PNG (open near wall faces the camera).

Train travels left-to-right: +X is the nose / right of frame, +Z is up.
Self-contained — does not import any other project file.
"""
import math
import os
import random
import sys
import traceback

import bpy
import bmesh
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLB_DIR = os.path.join(ROOT, "public", "models", "carriages")
PNG_DIR = os.path.join(ROOT, "public", "assets", "carriages")

# Body envelope. Side ortho looks along +Y, so both decks read in XZ.
X_REAR = -5.50
X_NOSE = 5.50
Y_NEAR = -1.22
Y_FAR = 1.18
FLOOR_C = 0.10
FLOOR_H = 0.16
DECK_C = 2.30
DECK_H = 0.10
ROOF_C = 4.28
ROOF_H = 0.14
WALL_T = 0.10

UNIT = {}


def log(msg):
    print(msg, flush=True)


def purge():
    global UNIT
    UNIT = {}
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for lt in list(bpy.data.lights):
        bpy.data.lights.remove(lt)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)


def unit_mesh(kind):
    if kind in UNIT:
        return UNIT[kind]
    me = bpy.data.meshes.new("unit_" + kind)
    bm = bmesh.new()
    if kind == "cube":
        bmesh.ops.create_cube(bm, size=1.0)
    elif kind == "cyl":
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=12, radius1=0.5, radius2=0.5, depth=1.0
        )
    elif kind == "sph":
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.5)
    elif kind == "cone":
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=8, radius1=0.5, radius2=0.0, depth=1.0
        )
    else:
        raise RuntimeError("unknown primitive " + kind)
    bm.to_mesh(me)
    bm.free()
    UNIT[kind] = me
    return me


def set_input(sock, key, value):
    if key in sock:
        sock[key].default_value = value
        return True
    return False


class Kit:
    def __init__(self, prefix):
        self.prefix = prefix
        self.n = 0
        self.col = bpy.context.scene.collection

    def mat(self, name, color, metallic=0.0, roughness=0.5, emit=None, emit_str=0.0, alpha=1.0):
        m = bpy.data.materials.new(self.prefix + "_" + name)
        m.use_nodes = True
        bsdf = None
        for node in m.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                bsdf = node
                break
        if bsdf is None:
            return m
        ins = bsdf.inputs
        set_input(ins, "Base Color", (color[0], color[1], color[2], 1.0))
        set_input(ins, "Metallic", metallic)
        set_input(ins, "Roughness", roughness)
        set_input(ins, "Alpha", alpha)
        if emit is not None:
            if not set_input(ins, "Emission Color", (emit[0], emit[1], emit[2], 1.0)):
                set_input(ins, "Emission", (emit[0], emit[1], emit[2], 1.0))
            set_input(ins, "Emission Strength", emit_str)
        if alpha < 1.0:
            if hasattr(m, "surface_render_method"):
                try:
                    m.surface_render_method = "BLENDED"
                except Exception:
                    pass
            if hasattr(m, "blend_method"):
                try:
                    m.blend_method = "BLEND"
                except Exception:
                    pass
        return m

    def _prim(self, kind, loc, scale, mat, rot):
        self.n += 1
        me = unit_mesh(kind).copy()
        me.materials.append(mat)
        ob = bpy.data.objects.new("%s_%s_%d" % (self.prefix, kind, self.n), me)
        ob.location = loc
        ob.scale = scale
        ob.rotation_euler = rot
        self.col.objects.link(ob)
        return ob

    def box(self, loc, size, mat, rot=(0.0, 0.0, 0.0)):
        return self._prim("cube", loc, size, mat, rot)

    def cyl(self, loc, diameter, length, mat, rot=(0.0, 0.0, 0.0)):
        return self._prim("cyl", loc, (diameter, diameter, length), mat, rot)

    def sph(self, loc, diameter, mat):
        return self._prim("sph", loc, (diameter, diameter, diameter), mat, (0.0, 0.0, 0.0))

    def cone(self, loc, diameter, height, mat, rot=(0.0, 0.0, 0.0)):
        return self._prim("cone", loc, (diameter, diameter, height), mat, rot)

    def custom(self, verts, faces, mat):
        self.n += 1
        me = bpy.data.meshes.new(self.prefix + "_custom_%d" % self.n)
        me.from_pydata(verts, [], faces)
        me.update()
        me.materials.append(mat)
        ob = bpy.data.objects.new(self.prefix + "_custom_%d" % self.n, me)
        self.col.objects.link(ob)
        return ob


def wedge(kit, x0, x1, y0, y1, z0_lo, z0_hi, z1_lo, z1_hi, mat):
    verts = [
        (x0, -y0, z0_lo), (x0, y0, z0_lo), (x0, y0, z0_hi), (x0, -y0, z0_hi),
        (x1, -y1, z1_lo), (x1, y1, z1_lo), (x1, y1, z1_hi), (x1, -y1, z1_hi),
    ]
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (3, 2, 6, 7),
        (0, 3, 7, 4),
        (1, 5, 6, 2),
    ]
    return kit.custom(verts, faces, mat)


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


def setup_world():
    scene = bpy.context.scene
    w = scene.world
    if w is None:
        w = bpy.data.worlds.new("World")
        scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.62, 0.74, 0.88, 1.0)
        bg.inputs[1].default_value = 0.22


def bogies(kit, xs, steel, wheel, rim):
    for x in xs:
        kit.box((x, 0.0, -0.20), (1.45, 1.55, 0.16), steel)
        kit.box((x, 0.0, -0.02), (0.46, 0.36, 0.18), steel)
        kit.box((x, 0.0, -0.34), (1.15, 0.16, 0.10), steel)
        for ax in (-0.46, 0.46):
            kit.cyl((x + ax, 0.0, -0.50), 0.09, 2.05, steel, rot=(math.pi / 2, 0.0, 0.0))
            for wy, side in ((-1.02, -1), (1.02, 1)):
                kit.cyl((x + ax, wy, -0.50), 0.72, 0.16, wheel, rot=(math.pi / 2, 0.0, 0.0))
                kit.cyl(
                    (x + ax, wy + side * 0.07, -0.50),
                    0.74,
                    0.045,
                    rim,
                    rot=(math.pi / 2, 0.0, 0.0),
                )
                kit.cyl((x + ax, wy, -0.50), 0.20, 0.18, rim, rot=(math.pi / 2, 0.0, 0.0))


def couplings(kit, x_back, x_front, metal, brass):
    for x, direction in ((x_back, -1), (x_front, 1)):
        shank = x + direction * 0.28
        kit.cyl((shank, 0.0, 0.50), 0.14, 0.62, metal, rot=(0.0, math.pi / 2, 0.0))
        head = x + direction * 0.62
        kit.box((head, 0.0, 0.50), (0.22, 0.32, 0.30), metal)
        kit.box((head + direction * 0.08, 0.0, 0.62), (0.10, 0.10, 0.16), brass)
        kit.cyl((shank, 0.22, 0.30), 0.05, 0.55, brass, rot=(0.0, math.pi / 2, 0.3 * direction))
        kit.cyl((shank, -0.22, 0.30), 0.05, 0.55, brass, rot=(0.0, math.pi / 2, -0.3 * direction))


def shell(kit, mats, x0, x1, deck_gap=None, roof_gap=None, close_front=True):
    """Open near wall (-Y) so the camera sees both decks."""
    ext, inn, trim, floor_m, frost, warm = mats
    length = x1 - x0
    cx = (x0 + x1) * 0.5
    z_top = ROOF_C + ROOF_H * 0.5
    z_bot = 0.0

    def slab_x(z, h, mat, gap, y_size=None, y=0.0):
        ys = (Y_FAR - Y_NEAR + WALL_T) if y_size is None else y_size
        if not gap:
            kit.box((cx, y, z), (length, ys, h), mat)
            return
        g0, g1 = gap
        if g0 > x0 + 0.2:
            kit.box(((x0 + g0) * 0.5, y, z), (g0 - x0, ys, h), mat)
        if g1 < x1 - 0.2:
            kit.box(((g1 + x1) * 0.5, y, z), (x1 - g1, ys, h), mat)
        # side strips so a gap still has a walkway edge
        kit.box((cx, Y_FAR - 0.18, z), (length, 0.28, h), mat)
        kit.box((cx, Y_NEAR + 0.16, z), (length, 0.22, h), mat)

    slab_x(FLOOR_C, FLOOR_H, floor_m, None)
    slab_x(DECK_C, DECK_H, floor_m, deck_gap)
    slab_x(ROOF_C, ROOF_H, ext, roof_gap)

    # Far wall and end walls. Near side stays open (cutaway).
    wall_h = z_top - z_bot
    wall_zc = (z_top + z_bot) * 0.5
    kit.box((cx, Y_FAR, wall_zc), (length, WALL_T, wall_h), ext)
    kit.box((x0, 0.0, wall_zc), (WALL_T, (Y_FAR - Y_NEAR) + WALL_T, wall_h), ext)
    if close_front:
        kit.box((x1, 0.0, wall_zc), (WALL_T, (Y_FAR - Y_NEAR) + WALL_T, wall_h), ext)

    # Interior liner on the far wall so the room reads warmer than the shell.
    kit.box((cx, Y_FAR - 0.07, 2.15), (length - 0.4, 0.04, 3.6), inn)

    # Near-side posts keep the cutaway from looking like a missing mesh.
    for px in (x0 + 0.15, cx, x1 - 0.15):
        kit.box((px, Y_NEAR, wall_zc), (0.08, 0.08, wall_h), trim)

    # Roof eave + sill, cool frost rim that shows in the side elevation.
    kit.box((cx, Y_NEAR, z_top - 0.02), (length, 0.06, 0.16), frost)
    kit.box((cx, 0.0, z_top + 0.015), (length + 0.05, (Y_FAR - Y_NEAR) + 0.2, 0.025), frost)
    kit.box((x0 - 0.02, 0.0, wall_zc), (0.035, (Y_FAR - Y_NEAR) + 0.05, wall_h + 0.05), frost)
    if close_front:
        kit.box((x1 + 0.02, 0.0, wall_zc), (0.035, (Y_FAR - Y_NEAR) + 0.05, wall_h + 0.05), frost)

    # Warm ceiling strips, both decks.
    for z in (DECK_C - 0.10, ROOF_C - 0.12):
        for lx in (x0 + length * 0.22, cx, x1 - length * 0.22):
            kit.box((lx, 0.05, z), (0.85, 0.16, 0.035), mats[5])


def warm_strips(kit, mat, x0, x1, skip=None):
    cx = (x0 + x1) * 0.5
    spots = (x0 + (x1 - x0) * 0.22, cx, x1 - (x1 - x0) * 0.22)
    for z in (DECK_C - 0.12, ROOF_C - 0.14):
        for lx in spots:
            if skip and skip[0] < lx < skip[1]:
                continue
            kit.box((lx, -0.05, z), (0.95, 0.14, 0.04), mat)
            kit.box((lx, 0.55, z), (0.55, 0.08, 0.03), mat)


def windows(kit, mat, x0, x1, xs):
    for x in xs:
        kit.box((x, Y_FAR - 0.09, 1.15), (0.72, 0.03, 0.62), mat)
        kit.box((x, Y_FAR - 0.09, 3.25), (0.72, 0.03, 0.55), mat)


def scene_lights(cool_extra=None):
    # Cool frost rim from above and slightly behind the far roof edge.
    add_light(
        "frost_rim",
        "AREA",
        (0.4, 2.6, 8.2),
        900,
        (0.62, 0.78, 1.0),
        size=9.0,
        rot=(math.radians(-58), 0.0, 0.0),
    )
    # Soft cool fill from the open side so the cutaway interior is readable.
    add_light(
        "frost_fill",
        "AREA",
        (0.2, -6.5, 3.1),
        280,
        (0.72, 0.84, 1.0),
        size=10.0,
        rot=(math.radians(90), 0.0, 0.0),
    )
    add_light("warm_lo", "POINT", (0.0, 0.1, 1.35), 40, (1.0, 0.74, 0.42), size=0.4)
    add_light("warm_hi", "POINT", (-0.4, 0.1, 3.35), 32, (1.0, 0.70, 0.40), size=0.35)
    add_light("warm_nose", "POINT", (3.2, 0.0, 1.5), 18, (1.0, 0.78, 0.5), size=0.3)
    if cool_extra:
        add_light("cool_extra", "POINT", cool_extra, 25, (0.65, 0.82, 1.0), size=0.3)


def frame_camera():
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    xs, zs = [], []
    for ob in scene.objects:
        if ob.type != "MESH":
            continue
        for corner in ob.bound_box:
            w = ob.matrix_world @ Vector(corner)
            xs.append(w.x)
            zs.append(w.z)
    minx, maxx = min(xs), max(xs)
    minz, maxz = min(zs), max(zs)
    pad_x, pad_z = 0.55, 0.4
    span_x = (maxx - minx) + pad_x * 2
    span_z = (maxz - minz) + pad_z * 2
    aspect = 640.0 / 380.0
    ortho = max(span_z, span_x / aspect) * 1.03
    cx = (minx + maxx) * 0.5
    cz = (minz + maxz) * 0.5
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    # Landscape AUTO fit treats ortho_scale as width. Pin vertical so scale is height.
    cam_d.sensor_fit = "VERTICAL"
    cam_d.ortho_scale = ortho
    cam_d.clip_start = 0.01
    cam_d.clip_end = 80.0
    cam = bpy.data.objects.new("Cam", cam_d)
    # On -Y, looking toward +Y. Local -Z maps to world +Y at Rx +90.
    cam.location = (cx, -16.0, cz)
    cam.rotation_euler = (math.radians(90), 0.0, 0.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    log("camera ortho %.2f center (%.2f, %.2f) bounds x %.2f..%.2f z %.2f..%.2f" % (
        ortho, cx, cz, minx, maxx, minz, maxz))


def setup_render(png_path):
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
    try:
        scene.view_layers[0].cycles.use_denoising = True
    except Exception:
        pass
    try:
        scene.cycles.use_adaptive_sampling = False
    except Exception:
        pass
    try:
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
    except Exception:
        pass
    scene.render.resolution_x = 640
    scene.render.resolution_y = 380
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.filepath = png_path
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_file_extension = True
    try:
        scene.view_settings.exposure = 0.15
    except Exception:
        pass


def export_and_render(car_id):
    os.makedirs(GLB_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    glb = os.path.join(GLB_DIR, car_id + ".glb")
    png = os.path.join(PNG_DIR, car_id + ".png")
    frame_camera()
    setup_render(png)
    setup_world()
    log("export %s" % glb)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB")
    log("render %s" % png)
    bpy.ops.render.render(write_still=True)
    if not os.path.isfile(png):
        stem = car_id
        for fn in os.listdir(PNG_DIR):
            if fn.startswith(stem) and fn.lower().endswith(".png") and fn != car_id + ".png":
                os.replace(os.path.join(PNG_DIR, fn), png)
                break
    return glb, png


def base_mats(kit, ext, inn, trim, floor_c, frost_c=None, metal=0.65, rough=0.38):
    frost = frost_c or (0.62, 0.78, 0.95)
    m_ext = kit.mat("ext", ext, metallic=metal, roughness=rough)
    m_inn = kit.mat("inn", inn, metallic=0.05, roughness=0.62)
    m_trim = kit.mat("trim", trim, metallic=0.85, roughness=0.28)
    m_floor = kit.mat("floor", floor_c, metallic=0.15, roughness=0.7)
    m_frost = kit.mat("frost", frost, metallic=0.4, roughness=0.25, emit=frost, emit_str=0.55)
    m_warm = kit.mat("warm", (1.0, 0.78, 0.42), metallic=0.0, roughness=0.4,
                     emit=(1.0, 0.72, 0.35), emit_str=6.0)
    m_glass = kit.mat("win", (0.55, 0.72, 0.82), metallic=0.15, roughness=0.08,
                      emit=(0.55, 0.75, 0.9), emit_str=0.35)
    m_steel = kit.mat("steel", (0.12, 0.13, 0.14), metallic=0.9, roughness=0.32)
    m_wheel = kit.mat("wheel", (0.05, 0.05, 0.055), metallic=0.7, roughness=0.45)
    m_rim = kit.mat("rim", (0.55, 0.5, 0.42), metallic=0.85, roughness=0.3)
    m_brass = kit.mat("brass", (0.72, 0.55, 0.28), metallic=0.9, roughness=0.28)
    return {
        "ext": m_ext, "inn": m_inn, "trim": m_trim, "floor": m_floor, "frost": m_frost,
        "warm": m_warm, "glass": m_glass, "steel": m_steel, "wheel": m_wheel,
        "rim": m_rim, "brass": m_brass,
    }


def finish_common(kit, M, x0, x1, bogie_xs, couple_back, couple_front, win_xs, skip_lights=None):
    bogies(kit, bogie_xs, M["steel"], M["wheel"], M["rim"])
    couplings(kit, couple_back, couple_front, M["steel"], M["brass"])
    warm_strips(kit, M["warm"], x0, x1, skip=skip_lights)
    windows(kit, M["glass"], x0, x1, win_xs)
    scene_lights()


# ---------------------------------------------------------------------------
# Cars
# ---------------------------------------------------------------------------

def build_loco():
    kit = Kit("loco")
    M = base_mats(kit, (0.16, 0.14, 0.11), (0.22, 0.16, 0.11), (0.62, 0.48, 0.26), (0.10, 0.09, 0.08))
    armor = kit.mat("armor", (0.20, 0.18, 0.15), metallic=0.75, roughness=0.34)
    core = kit.mat("core", (1.0, 0.62, 0.12), roughness=0.25, emit=(1.0, 0.55, 0.08), emit_str=8.0)
    hot = kit.mat("hot", (1.0, 0.85, 0.45), roughness=0.2, emit=(1.0, 0.78, 0.3), emit_str=18.0)
    lamp = kit.mat("lamp", (1.0, 0.95, 0.75), roughness=0.15, emit=(1.0, 0.95, 0.8), emit_str=25.0)
    gauge = kit.mat("gauge", (0.95, 0.82, 0.45), roughness=0.2, emit=(1.0, 0.75, 0.3), emit_str=3.5)
    screen = kit.mat("screen", (0.95, 0.55, 0.18), roughness=0.2, emit=(1.0, 0.5, 0.12), emit_str=4.0)
    soot = kit.mat("soot", (0.07, 0.06, 0.05), metallic=0.3, roughness=0.6)
    pipe = kit.mat("pipe", (0.45, 0.32, 0.16), metallic=0.8, roughness=0.3,
                   emit=(0.8, 0.4, 0.1), emit_str=0.4)

    x0, x1 = X_REAR, 3.55
    shell(
        kit,
        (M["ext"], M["inn"], M["trim"], M["floor"], M["frost"], M["warm"]),
        x0, x1,
        deck_gap=(-0.85, 1.15),
        close_front=False,
    )
    # Armored wedge nose on +X (right). Camera-facing cutaway still open on -Y of the body;
    # the wedge closes the nose.
    wedge(kit, 3.55, 5.72, 1.22, 0.20, 0.02, 4.20, 1.05, 2.70, armor)
    wedge(kit, 3.62, 5.45, 1.05, 0.12, 0.20, 3.95, 1.25, 2.50, M["trim"])
    # Armor belts
    for z in (0.55, 1.7, 3.15):
        kit.box(((x0 + x1) * 0.5, Y_FAR + 0.02, z), (x1 - x0, 0.06, 0.10), M["trim"])
    for x in (-4.2, -2.2, -0.2, 1.8, 3.3):
        kit.box((x, Y_FAR + 0.03, 2.15), (0.08, 0.05, 4.05), armor)

    # Snowplow / cowcatcher under the nose, on the right.
    kit.box((5.15, -0.38, 0.38), (1.45, 0.07, 0.62), armor, rot=(0.0, 0.0, math.radians(16)))
    kit.box((5.15, 0.38, 0.38), (1.45, 0.07, 0.62), armor, rot=(0.0, 0.0, math.radians(-16)))
    kit.box((5.62, 0.0, 0.10), (0.55, 1.15, 0.08), M["trim"])
    for i, yy in enumerate((-0.42, -0.2, 0.0, 0.2, 0.42)):
        kit.box((5.25, yy, 0.28), (0.7, 0.04, 0.08), M["steel"], rot=(0.0, math.radians(-18), 0.0))

    # Headlight at the wedge tip.
    kit.cyl((5.35, 0.0, 1.88), 0.50, 0.28, soot, rot=(0.0, math.pi / 2, 0.0))
    kit.cyl((5.48, 0.0, 1.88), 0.36, 0.08, M["brass"], rot=(0.0, math.pi / 2, 0.0))
    kit.sph((5.62, 0.0, 1.88), 0.30, lamp)
    add_light("headlamp", "POINT", (5.7, -0.3, 1.88), 50, (1.0, 0.94, 0.8), size=0.15)

    # Smokestack on the roof, toward the right / nose.
    kit.cyl((3.55, 0.05, 5.55), 0.46, 2.55, soot)
    kit.cyl((3.55, 0.05, 6.78), 0.64, 0.14, M["trim"])
    kit.cyl((3.55, 0.05, 6.62), 0.30, 0.22, core)
    kit.box((3.55, 0.05, 4.42), (0.7, 0.7, 0.12), armor)

    # Reactor core with spokes, center of the car, open through both decks.
    cxr, czr = 0.15, 1.85
    kit.sph((cxr, 0.0, czr), 0.85, core)
    kit.sph((cxr, -0.05, czr), 0.42, hot)
    for i in range(8):
        ang = i * (math.pi / 4.0)
        kit.box((cxr, 0.0, czr), (1.55, 0.055, 0.07), M["brass"], rot=(0.0, ang, 0.0))
    kit.cyl((cxr, 0.0, 3.15), 0.18, 2.3, pipe)
    kit.cyl((2.0, 0.35, 1.15), 0.10, 3.2, pipe, rot=(0.0, math.pi / 2, 0.0))
    kit.cyl((-1.6, -0.2, 0.85), 0.08, 2.6, M["brass"], rot=(0.0, math.pi / 2, 0.0))

    def console(x, z, y=-0.15):
        kit.box((x, y + 0.15, z), (1.15, 0.42, 0.10), M["steel"])
        kit.box((x + 0.05, y + 0.05, z + 0.38), (1.0, 0.12, 0.48), M["ext"], rot=(math.radians(-18), 0, 0))
        for i, gx in enumerate((-0.32, -0.1, 0.12, 0.34)):
            matg = gauge if i % 2 == 0 else hot
            kit.cyl((x + gx, y - 0.08, z + 0.40), 0.11, 0.035, matg, rot=(math.pi / 2, 0, 0))
        kit.box((x + 0.05, y - 0.02, z + 0.62), (0.55, 0.03, 0.16), screen)
        kit.box((x - 0.4, y - 0.02, z + 0.18), (0.06, 0.06, 0.22), M["brass"])

    console(-2.55, 0.72)
    console(2.15, 0.72)
    console(-2.7, 2.85, y=-0.05)
    # Upper deck gauge bank beside the reactor well.
    for i, gx in enumerate((-0.3, 0.0, 0.3)):
        kit.cyl((1.55 + gx * 0.15, -0.2, 3.15), 0.16, 0.04, gauge if i != 1 else hot,
                rot=(math.pi / 2, 0, 0))
    kit.box((1.55, 0.15, 2.95), (0.7, 0.35, 0.08), M["steel"])

    finish_common(
        kit, M, x0, x1,
        bogie_xs=(-3.35, 2.15),
        couple_back=-5.55,
        couple_front=5.85,
        win_xs=(-4.3, -2.6, 1.9),
        skip_lights=(-0.9, 1.2),
    )
    # Nose coupling sits under the plow; head stays clear of the lamp.
    return kit


def build_exec():
    kit = Kit("exec")
    M = base_mats(
        kit,
        (0.14, 0.11, 0.09),
        (0.28, 0.16, 0.09),
        (0.74, 0.58, 0.30),
        (0.23, 0.13, 0.07),
    )
    oak = kit.mat("oak", (0.35, 0.18, 0.08), metallic=0.0, roughness=0.55)
    walnut = kit.mat("walnut", (0.22, 0.11, 0.06), metallic=0.02, roughness=0.48)
    wax = kit.mat("wax", (0.92, 0.86, 0.72), roughness=0.4)
    flame = kit.mat("flame", (1.0, 0.72, 0.25), roughness=0.3, emit=(1.0, 0.62, 0.18), emit_str=14.0)
    gold = kit.mat("gold", (0.85, 0.68, 0.28), metallic=1.0, roughness=0.22)
    jewel = kit.mat("jewel", (0.55, 0.08, 0.1), roughness=0.2, emit=(0.7, 0.12, 0.12), emit_str=1.2)
    dark = kit.mat("crest_dark", (0.08, 0.05, 0.04), roughness=0.4)
    cloth = kit.mat("cloth", (0.25, 0.08, 0.1), roughness=0.7)
    panel = kit.mat("solar", (0.05, 0.08, 0.16), metallic=0.6, roughness=0.2)
    line = kit.mat("solar_line", (0.45, 0.62, 0.82), metallic=0.4, roughness=0.3, emit=(0.4, 0.6, 0.85), emit_str=0.6)
    book_cols = [
        kit.mat("b%d" % i, c, roughness=0.65)
        for i, c in enumerate([
            (0.35, 0.1, 0.1), (0.1, 0.18, 0.28), (0.15, 0.22, 0.12),
            (0.32, 0.24, 0.1), (0.2, 0.12, 0.22), (0.45, 0.4, 0.3),
        ])
    ]
    x0, x1 = X_REAR, X_NOSE
    shell(kit, (M["ext"], walnut, M["brass"], oak, M["frost"], M["warm"]), x0, x1)

    # Brass picture rail and walnut wainscot.
    kit.box((0.0, Y_FAR - 0.1, 2.15), (10.4, 0.05, 0.08), M["brass"])
    kit.box((0.0, Y_FAR - 0.1, 0.7), (10.4, 0.06, 0.9), walnut)

    # Long oak council table.
    kit.box((0.05, 0.15, 0.78), (4.6, 0.78, 0.09), oak)
    kit.box((0.05, 0.15, 0.835), (4.3, 0.045, 0.015), M["brass"])
    kit.box((0.05, -0.22, 0.78), (4.6, 0.035, 0.1), M["brass"])
    for lx in (-2.05, -0.7, 0.7, 2.05):
        kit.box((lx, -0.1, 0.42), (0.08, 0.08, 0.58), walnut)
        kit.box((lx, 0.4, 0.42), (0.08, 0.08, 0.58), walnut)
    for cx in (-1.6, -0.8, 0.05, 0.9, 1.7):
        kit.cyl((cx, 0.15, 0.98), 0.05, 0.18, wax)
        kit.sph((cx, 0.15, 1.12), 0.055, flame)
    # Papers and an inkwell.
    kit.box((-0.2, 0.28, 0.86), (0.36, 0.24, 0.015), wax)
    kit.cyl((0.55, -0.05, 0.90), 0.07, 0.08, dark)

    def chair(x, y):
        kit.box((x, y, 0.48), (0.40, 0.40, 0.06), walnut)
        kit.box((x, y, 0.52), (0.36, 0.36, 0.04), cloth)
        back_y = y + (0.18 if y > 0 else -0.18)
        kit.box((x, back_y, 0.78), (0.40, 0.06, 0.42), walnut)
        kit.box((x, y, 0.28), (0.06, 0.06, 0.28), M["brass"])

    for x in (-1.7, -0.6, 0.5, 1.6):
        chair(x, -0.55)
    chair(-1.2, 0.72)
    chair(1.2, 0.72)

    def bookshelf(x, z, w, h, seed):
        kit.box((x, 0.92, z), (w, 0.28, h), walnut)
        kit.box((x, 0.78, z), (w + 0.04, 0.04, h + 0.04), M["brass"])
        rng = random.Random(seed)
        shelves = 3
        for s in range(shelves):
            sz = z - h * 0.5 + 0.16 + s * ((h - 0.2) / max(1, shelves - 1))
            kit.box((x, 0.92, sz), (w - 0.08, 0.26, 0.035), oak)
            bx = x - w * 0.5 + 0.08
            limit = x + w * 0.5 - 0.08
            while bx < limit:
                bw = 0.065
                bh = 0.16 + (rng.random() * 0.12)
                col = book_cols[int(rng.random() * len(book_cols))]
                kit.box((bx, 0.90, sz + 0.03 + bh * 0.5), (bw, 0.16, bh), col)
                bx += bw + 0.012

    bookshelf(-3.7, 1.15, 1.8, 1.7, 2)
    bookshelf(3.7, 1.15, 1.8, 1.7, 7)
    bookshelf(-3.9, 3.25, 1.6, 1.45, 11)
    bookshelf(3.85, 3.25, 1.5, 1.45, 13)

    # Gilded council crest, upper deck center, facing the camera.
    cz, cy = 3.25, 0.78
    kit.cyl((0.05, cy, cz), 1.05, 0.05, gold, rot=(math.pi / 2, 0, 0))
    kit.cyl((0.05, cy - 0.03, cz), 0.78, 0.04, dark, rot=(math.pi / 2, 0, 0))
    kit.box((0.05, cy - 0.06, cz), (0.46, 0.03, 0.46), gold, rot=(0, 0, math.pi / 4))
    kit.box((0.05, cy - 0.07, cz), (0.08, 0.03, 0.55), gold)
    kit.box((0.05, cy - 0.07, cz + 0.06), (0.40, 0.03, 0.08), gold)
    kit.sph((0.05, cy - 0.1, cz), 0.12, jewel)

    # Upper deck rail and a short runners' bench.
    kit.box((0.0, Y_NEAR + 0.2, 2.55), (8.5, 0.04, 0.06), M["brass"])
    kit.box((-1.5, 0.15, 2.72), (2.2, 0.55, 0.08), oak)

    # Roof solar panels (tilted so the side elevation shows the glass) + dish.
    for i, x in enumerate((-3.6, -2.2, -0.8)):
        kit.box((x, 0.15, 4.72), (1.25, 0.7, 0.05), panel, rot=(0.0, math.radians(-26), 0.0))
        kit.box((x, 0.15, 4.78), (1.05, 0.03, 0.012), line, rot=(0.0, math.radians(-26), 0.0))
    kit.cyl((2.4, 0.0, 4.65), 0.08, 0.55, M["brass"])
    kit.cone((2.85, 0.0, 5.05), 0.85, 0.28, M["trim"], rot=(math.radians(-40), math.radians(70), 0.2))
    kit.cyl((3.15, 0.0, 5.28), 0.03, 0.45, M["brass"], rot=(0.2, 0.4, 0.0))
    kit.sph((3.25, 0.0, 5.48), 0.08, M["warm"])

    finish_common(
        kit, M, x0, x1,
        bogie_xs=(-3.3, 3.3),
        couple_back=-5.55, couple_front=5.55,
        win_xs=(-4.4, -1.5, 1.6, 4.3),
    )
    return kit


def build_security():
    kit = Kit("sec")
    M = base_mats(kit, (0.07, 0.08, 0.10), (0.12, 0.13, 0.15), (0.35, 0.38, 0.42), (0.08, 0.085, 0.09))
    bar = kit.mat("bar", (0.55, 0.58, 0.6), metallic=0.92, roughness=0.22)
    beacon = kit.mat("beacon", (1.0, 0.12, 0.08), roughness=0.3, emit=(1.0, 0.05, 0.02), emit_str=16.0)
    screen = kit.mat("screen", (0.25, 0.9, 1.0), roughness=0.15, emit=(0.2, 0.85, 1.0), emit_str=7.0)
    pad = kit.mat("pad", (0.18, 0.2, 0.22), roughness=0.8)
    sheet = kit.mat("sheet", (0.25, 0.28, 0.32), roughness=0.7)
    warn = kit.mat("warn", (0.75, 0.55, 0.08), roughness=0.45, emit=(0.6, 0.35, 0.05), emit_str=0.4)
    x0, x1 = X_REAR, X_NOSE
    shell(kit, (M["ext"], M["inn"], M["trim"], M["floor"], M["frost"], M["warm"]), x0, x1)

    # Reinforced ribs on the outer shell.
    for x in (-4.6, -3.2, -1.8, -0.4, 1.0, 2.4, 3.8, 5.0):
        kit.box((x, Y_FAR + 0.04, 2.2), (0.09, 0.07, 4.3), M["steel"])
    for z in (0.45, 2.2, 4.05):
        kit.box((0.0, Y_FAR + 0.05, z), (10.9, 0.05, 0.1), M["trim"])

    # Prison side (-X): bars in front of bunks.
    def cell_bars(xa, xb, z0, z1):
        x = xa
        while x <= xb:
            kit.box((x, -0.15, (z0 + z1) * 0.5), (0.035, 0.035, z1 - z0), bar)
            x += 0.15
        kit.box(((xa + xb) * 0.5, -0.15, z1), (xb - xa, 0.04, 0.04), bar)
        kit.box(((xa + xb) * 0.5, -0.15, z0), (xb - xa, 0.04, 0.04), bar)

    cell_bars(-5.05, -2.85, 0.35, 2.05)
    cell_bars(-2.45, -0.35, 0.35, 2.05)
    # Door gaps already between the two cells; a sliding gate post.
    kit.box((-2.65, -0.15, 1.2), (0.08, 0.08, 1.8), M["trim"])
    for x in (-4.3, -3.5, -1.7, -0.9):
        # bunks against the far wall, two levels
        for z, matt in ((0.45, pad), (1.15, sheet)):
            kit.box((x, 0.72, z), (0.85, 0.48, 0.06), M["steel"])
            kit.box((x, 0.72, z + 0.08), (0.78, 0.42, 0.07), matt)
        kit.box((x - 0.4, 0.72, 0.85), (0.05, 0.05, 0.9), bar)
        kit.box((x + 0.4, 0.72, 0.85), (0.05, 0.05, 0.9), bar)
    # Warning stripe along the cell bay
    kit.box((-2.7, -0.35, 0.28), (4.6, 0.5, 0.04), warn)

    # Surveillance side (+X): cyan monitors, both decks.
    def monitor(x, y, z, w, h):
        kit.box((x, y, z), (w, 0.07, h), M["steel"])
        kit.box((x, y - 0.045, z), (w * 0.84, 0.025, h * 0.74), screen)

    for x in (1.3, 2.5, 3.7, 4.7):
        monitor(x, 0.95, 1.35, 0.7, 0.48)
        monitor(x, 0.95, 3.35, 0.62, 0.42)
    # Desk of glowing feeds on the near side of the security half.
    kit.box((3.0, -0.25, 0.7), (2.4, 0.5, 0.1), M["steel"])
    for i, x in enumerate((2.15, 2.85, 3.55)):
        monitor(x, -0.05, 1.15, 0.55, 0.36)
    kit.box((3.0, -0.15, 2.75), (2.2, 0.45, 0.08), M["steel"])
    for x in (2.3, 3.1, 3.8):
        monitor(x, 0.0, 3.15, 0.5, 0.32)
    # Camera domes
    for x, z in ((0.8, 4.0), (4.5, 4.0), (-4.0, 4.0)):
        kit.sph((x, 0.3, z), 0.14, screen)
        kit.cyl((x, 0.3, z + 0.08), 0.06, 0.1, M["steel"])

    # Red warning beacon on the roof.
    kit.cyl((2.2, 0.0, 4.62), 0.16, 0.5, M["steel"])
    kit.sph((2.2, 0.0, 5.02), 0.42, beacon)
    for ang in (0, 1.2, 2.4, 3.6):
        kit.box((2.2, 0.0, 5.02), (0.5, 0.03, 0.03), M["trim"], rot=(ang, math.pi / 2, 0))
    add_light("beacon_l", "POINT", (2.2, -0.4, 5.1), 30, (1.0, 0.15, 0.08), size=0.2)

    finish_common(
        kit, M, x0, x1,
        bogie_xs=(-3.3, 3.3),
        couple_back=-5.55, couple_front=5.55,
        win_xs=(-4.6, -3.4, 1.5, 3.2, 4.6),
    )
    return kit


def build_medical():
    kit = Kit("med")
    M = base_mats(
        kit,
        (0.78, 0.9, 0.88),
        (0.92, 0.95, 0.94),
        (0.85, 0.9, 0.9),
        (0.82, 0.88, 0.86),
        metal=0.08,
        rough=0.42,
    )
    # Shell reads clinical; knock metal down a bit by overriding roughness via new trim use.
    cross = kit.mat("cross", (0.82, 0.08, 0.1), roughness=0.35, emit=(0.7, 0.05, 0.06), emit_str=0.8)
    cross_back = kit.mat("cross_w", (0.95, 0.96, 0.95), roughness=0.4)
    mattress = kit.mat("matt", (0.9, 0.92, 0.9), roughness=0.55)
    pillow = kit.mat("pillow", (0.95, 0.95, 0.93), roughness=0.6)
    blanket = kit.mat("blanket", (0.45, 0.7, 0.72), roughness=0.65)
    blanket2 = kit.mat("blanket2", (0.75, 0.82, 0.78), roughness=0.65)
    frame = kit.mat("frame", (0.75, 0.8, 0.8), metallic=0.6, roughness=0.3)
    bag = kit.mat("iv", (0.75, 0.95, 0.9), roughness=0.2, emit=(0.6, 0.9, 0.85), emit_str=1.4)
    curtain = kit.mat("curtain", (0.55, 0.78, 0.74), roughness=0.6, alpha=0.85)
    x0, x1 = X_REAR, X_NOSE
    shell(kit, (M["ext"], M["inn"], M["trim"], M["floor"], M["frost"], M["warm"]), x0, x1)

    def red_cross(x, y, z, s=1.0):
        kit.cyl((x, y + 0.02, z), 0.95 * s, 0.04, cross_back, rot=(math.pi / 2, 0, 0))
        kit.box((x, y, z), (0.28 * s, 0.04, 1.15 * s), cross)
        kit.box((x, y - 0.01, z), (0.95 * s, 0.04, 0.28 * s), cross)

    # Bold emblem on the far wall and a vertical sign rising off the roof.
    red_cross(2.6, Y_FAR - 0.12, 2.4, 1.35)
    red_cross(-3.4, 0.0, 5.15, 0.7)

    def cot(x, y, z, blank):
        kit.box((x, y, z), (1.7, 0.52, 0.07), frame)
        for lx, ly in ((-0.75, -0.2), (-0.75, 0.2), (0.75, -0.2), (0.75, 0.2)):
            kit.cyl((x + lx, y + ly, z - 0.18), 0.035, 0.32, frame)
        kit.box((x, y, z + 0.1), (1.58, 0.48, 0.09), mattress)
        kit.box((x + 0.58, y, z + 0.2), (0.34, 0.28, 0.09), pillow)
        kit.box((x - 0.22, y, z + 0.18), (0.85, 0.46, 0.05), blank)

    def iv(x, y, z):
        kit.cyl((x, y, z + 0.75), 0.028, 1.5, frame)
        kit.box((x - 0.14, y, z + 1.48), (0.32, 0.025, 0.025), frame)
        kit.box((x - 0.26, y, z + 1.28), (0.1, 0.035, 0.2), bag)
        kit.cyl((x - 0.12, y, z + 0.75), 0.012, 0.85, bag)

    lower = [(-3.6, -0.25), (-1.5, -0.25), (0.5, -0.15)]
    upper = [(-3.5, -0.2), (-1.2, -0.15), (0.7, 0.05)]
    for i, (x, y) in enumerate(lower):
        cot(x, y, 0.48, blanket if i % 2 == 0 else blanket2)
        iv(x + 0.95, y - 0.15, 0.5)
    for i, (x, y) in enumerate(upper):
        cot(x, y, 2.62, blanket2 if i % 2 == 0 else blanket)
        iv(x + 0.95, y + 0.25, 2.62)

    # Supply cabinet and a small sink counter on the right, clear of the cross.
    kit.box((4.5, 0.7, 1.15), (0.7, 0.4, 1.8), M["inn"])
    kit.box((4.5, 0.48, 1.3), (0.5, 0.04, 1.2), cross)
    kit.box((4.3, 0.55, 3.2), (0.85, 0.4, 0.7), frame)
    for i, z in enumerate((3.05, 3.25, 3.45)):
        kit.cyl((4.55, 0.35, z), 0.07, 0.16, bag if i != 1 else cross)
    # Privacy curtain near the middle.
    kit.cyl((-0.4, -0.7, 3.3), 0.04, 1.5, frame)
    kit.box((-0.4, -0.55, 2.7), (0.06, 0.7, 1.0), curtain)

    finish_common(
        kit, M, x0, x1,
        bogie_xs=(-3.3, 3.3),
        couple_back=-5.55, couple_front=5.55,
        win_xs=(-4.5, -2.4, 0.2, 4.2),
    )
    return kit


def build_agri():
    kit = Kit("agri")
    M = base_mats(kit, (0.16, 0.22, 0.14), (0.2, 0.16, 0.1), (0.4, 0.48, 0.32), (0.18, 0.14, 0.09))
    leaf = kit.mat("leaf", (0.12, 0.42, 0.16), roughness=0.55)
    leaf2 = kit.mat("leaf2", (0.2, 0.5, 0.14), roughness=0.5)
    leaf3 = kit.mat("leaf3", (0.08, 0.32, 0.12), roughness=0.6)
    tomato = kit.mat("tom", (0.75, 0.1, 0.08), roughness=0.35, emit=(0.45, 0.05, 0.03), emit_str=0.25)
    soil = kit.mat("soil", (0.16, 0.09, 0.05), roughness=0.9)
    trough = kit.mat("trough", (0.25, 0.28, 0.22), metallic=0.4, roughness=0.45)
    grow = kit.mat("grow", (1.0, 0.72, 0.38), roughness=0.3, emit=(1.0, 0.65, 0.28), emit_str=8.0)
    glass = kit.mat("sky", (0.7, 0.9, 0.78), metallic=0.05, roughness=0.05,
                    emit=(0.6, 0.85, 0.65), emit_str=0.45, alpha=0.35)
    panel = kit.mat("solar", (0.04, 0.07, 0.14), metallic=0.65, roughness=0.18)
    line = kit.mat("sline", (0.55, 0.75, 0.55), metallic=0.3, roughness=0.3, emit=(0.4, 0.7, 0.4), emit_str=0.5)
    x0, x1 = X_REAR, X_NOSE
    shell(
        kit,
        (M["ext"], M["inn"], M["trim"], M["floor"], M["frost"], M["warm"]),
        x0, x1,
        roof_gap=(-2.6, 2.6),
    )
    # Glass clerestory / skylight sitting in the roof opening. Side panes read in elevation.
    kit.box((0.0, -0.38, 4.95), (5.0, 0.045, 0.85), glass)
    kit.box((0.0, 0.38, 4.95), (5.0, 0.045, 0.85), glass)
    kit.box((0.0, 0.0, 5.38), (5.0, 0.8, 0.045), glass)
    kit.box((-2.55, 0.0, 4.95), (0.06, 0.85, 0.9), M["trim"])
    kit.box((2.55, 0.0, 4.95), (0.06, 0.85, 0.9), M["trim"])
    kit.box((0.0, 0.0, 5.4), (5.15, 0.06, 0.06), M["trim"])
    for x in (-1.6, 0.0, 1.6):
        kit.box((x, 0.0, 4.95), (0.045, 0.8, 0.9), M["trim"])

    # Flanking solar panels, tilted.
    for x in (-4.15, -3.15, 3.2, 4.2):
        kit.box((x, 0.1, 4.7), (0.95, 0.85, 0.05), panel, rot=(0.0, math.radians(-24 if x < 0 else 24), 0.0))
        kit.box((x, 0.1, 4.76), (0.8, 0.03, 0.012), line, rot=(0.0, math.radians(-24 if x < 0 else 24), 0.0))

    leaves = (leaf, leaf2, leaf3)

    def planter(x, y, z, length, seed):
        kit.box((x, y, z), (length, 0.46, 0.28), trough)
        kit.box((x, y, z + 0.12), (length - 0.08, 0.36, 0.08), soil)
        rng = random.Random(seed)
        n = int(length / 0.48)
        for i in range(n):
            px = x - length * 0.5 + 0.3 + i * (length - 0.4) / max(1, n - 1)
            jitter = (rng.random() - 0.5) * 0.06
            h = 0.38 + rng.random() * 0.22
            col = leaves[i % 3]
            kit.cone((px, y + jitter, z + 0.2 + h * 0.45), 0.28 + rng.random() * 0.08, h, col)
            kit.sph((px + 0.06, y - 0.06, z + 0.22 + h * 0.7), 0.16, leaves[(i + 1) % 3])
            kit.sph((px - 0.05, y + 0.05, z + 0.2 + h * 0.85), 0.12, col)
            if i % 3 == 0:
                kit.sph((px + 0.08, y - 0.08, z + 0.28 + h * 0.35), 0.075, tomato)
            if i % 4 == 1:
                kit.sph((px - 0.07, y + 0.02, z + 0.25 + h * 0.4), 0.06, tomato)

    # Two decks, two troughs each.
    planter(-0.3, 0.15, 0.40, 8.6, 3)
    planter(0.2, 0.78, 0.40, 8.2, 9)
    planter(0.25, 0.12, 2.58, 8.4, 5)
    planter(-0.15, 0.75, 2.58, 7.8, 12)

    # Warm grow-light bars over each trough.
    for z in (1.95, 4.02):
        for y in (0.15, 0.72):
            for x in (-2.6, 0.2, 2.8):
                kit.box((x, y, z), (1.5, 0.12, 0.045), grow)
                kit.box((x, y, z + 0.04), (1.55, 0.16, 0.02), M["trim"])

    # Header tank and feed pipes at the rear of the car.
    kit.cyl((-4.7, 0.5, 1.15), 0.45, 1.3, M["steel"])
    kit.cyl((-4.7, 0.5, 3.2), 0.38, 0.9, M["trim"])
    kit.cyl((-3.6, 0.5, 1.7), 0.06, 1.8, M["brass"], rot=(0.0, math.pi / 2, 0.0))

    finish_common(
        kit, M, x0, x1,
        bogie_xs=(-3.3, 3.3),
        couple_back=-5.55, couple_front=5.55,
        win_xs=(-4.4, -1.0, 1.2, 4.3),
    )
    return kit


BUILDERS = [
    ("loco", build_loco),
    ("exec", build_exec),
    ("security", build_security),
    ("medical", build_medical),
    ("agri", build_agri),
]


def enable_gltf():
    try:
        import addon_utils
        addon_utils.enable("io_scene_gltf2", default_set=True)
    except Exception as exc:
        log("gltf addon note: %s" % exc)


def main():
    enable_gltf()
    os.makedirs(GLB_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    for car_id, builder in BUILDERS:
        log("CAR_START %s" % car_id)
        purge()
        setup_world()
        builder()
        export_and_render(car_id)
        glb = os.path.join(GLB_DIR, car_id + ".glb")
        png = os.path.join(PNG_DIR, car_id + ".png")
        log("CAR_DONE %s glb=%s png=%s" % (car_id, os.path.getsize(glb), os.path.getsize(png)))
    log("ALL_DONE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
