"""Hero locomotive — The Last Meridian.

Streamlined cockpit / Eternal Engine cutaway for Blender 5.3.1.
Self-contained. Run:
  blender --background --python /home/xhacker/revolution-car/blender/gen_loco.py

Orthographic envelope (train nose is +X, up is +Z, camera on -Y):
  X [-4, +4], Z [0, 4.75], Y [-1.25, +1.25]
Near side (-Y) is an open cutaway. Far wall is solid at Y +1.15..+1.25.
Nothing below Z = 0. Nothing above Z = 4.75.
"""
import math
import os
import sys
import traceback

import bpy
import bmesh
from mathutils import Vector

ROOT = "/home/xhacker/revolution-car"
GLB_PATH = os.path.join(ROOT, "public", "models", "carriages", "loco_cockpit.glb")
PNG_PATH = os.path.join(ROOT, "public", "assets", "carriages", "loco_cockpit.png")

# Exact outer silhouette in XZ, counter-clockwise. Left of travel is inward.
PROF = [
    (-4.00, 0.00),
    (3.98, 0.00),
    (3.68, 0.55),
    (3.95, 1.30),
    (3.82, 2.15),
    (2.35, 4.15),
    (1.55, 4.62),
    (0.90, 4.74),
    (-4.00, 4.74),
]

Y_NEAR = -1.25
Y_FAR_WALL0 = 1.15
Y_FAR_WALL1 = 1.25
Z_FLOOR = 0.22
Z_DECK = 2.28
DECK_BOT = 2.08

COL = None
N = 0


def log(msg):
    print(msg, flush=True)


def purge():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)


def lerp2(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def inward_normal(p, q):
    dx = q[0] - p[0]
    dz = q[1] - p[1]
    length = math.hypot(dx, dz) or 1.0
    return (-dz / length, dx / length), length


def offset_pt(pt, normal, dist):
    x = pt[0] + normal[0] * dist
    z = pt[1] + normal[1] * dist
    if z < 0.0:
        z = 0.0
    if z > 4.74:
        z = 4.74
    return (x, z)


def x_max_at(z):
    """Right-hand hull boundary at height z. Rear wall is x = -4."""
    if z < -1e-4 or z > 4.745:
        return None
    best = None
    count = len(PROF)
    for i in range(count):
        x0, z0 = PROF[i]
        x1, z1 = PROF[(i + 1) % count]
        if abs(z1 - z0) < 1e-8:
            if abs(z - z0) <= 1e-3:
                x = max(x0, x1)
                best = x if best is None else max(best, x)
            continue
        lo, hi = (z0, z1) if z0 <= z1 else (z1, z0)
        if z < lo - 1e-6 or z > hi + 1e-6:
            continue
        t = (z - z0) / (z1 - z0)
        if t < -0.002 or t > 1.002:
            continue
        x = x0 + t * (x1 - x0)
        best = x if best is None else max(best, x)
    return best


def hull_ok(x, y, z, tol=0.012):
    if y < Y_NEAR - tol or y > Y_FAR_WALL1 + tol:
        return False
    if z < -tol or z > 4.75 + tol:
        return False
    if z > 4.745:
        return False
    if x < -4.0 - tol or x > 4.0 + tol:
        return False
    xm = x_max_at(min(max(z, 0.0), 4.74))
    if xm is None:
        return False
    if x > xm + tol:
        return False
    return True


def set_input(sock, key, value):
    if key in sock:
        sock[key].default_value = value
        return True
    return False


def make_pbr(
    name,
    base,
    metallic=0.85,
    rough=(0.28, 0.62),
    bump=0.32,
    noise_scale=9.0,
    emission=None,
    emission_strength=0.0,
    alpha=1.0,
    transmission=0.0,
    anisotropic=0.0,
    sheen=0.0,
    grime=None,
    grime_amt=0.4,
    ior=1.45,
    thin=False,
):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (780, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (420, 0)
    links.new(bsdf.outputs[0], output.inputs[0])

    texco = nodes.new("ShaderNodeNewGeometry")
    texco.location = (-1100, 40)

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-820, 180)
    noise.inputs["Scale"].default_value = float(noise_scale)
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.55
    noise.inputs["Distortion"].default_value = 0.12
    if "Lacunarity" in noise.inputs:
        noise.inputs["Lacunarity"].default_value = 2.0
    links.new(texco.outputs["Position"], noise.inputs["Vector"])

    wave = nodes.new("ShaderNodeTexWave")
    wave.location = (-820, -80)
    wave.wave_type = "BANDS"
    try:
        wave.bands_direction = "X"
    except Exception:
        pass
    wave.inputs["Scale"].default_value = 18.0
    wave.inputs["Distortion"].default_value = 0.4
    wave.inputs["Detail"].default_value = 1.0
    links.new(texco.outputs["Position"], wave.inputs["Vector"])

    wave_gain = nodes.new("ShaderNodeMath")
    wave_gain.operation = "MULTIPLY"
    wave_gain.location = (-560, -80)
    wave_gain.inputs[1].default_value = 0.18
    links.new(wave.outputs["Fac"], wave_gain.inputs[0])

    combined = nodes.new("ShaderNodeMath")
    combined.operation = "ADD"
    combined.location = (-360, 40)
    links.new(noise.outputs["Fac"], combined.inputs[0])
    links.new(wave_gain.outputs[0], combined.inputs[1])

    rough_map = nodes.new("ShaderNodeMapRange")
    rough_map.location = (-260, 40)
    rough_map.inputs["From Min"].default_value = 0.15
    rough_map.inputs["From Max"].default_value = 1.85
    rough_map.inputs["To Min"].default_value = float(rough[0])
    rough_map.inputs["To Max"].default_value = float(rough[1])
    links.new(combined.outputs[0], rough_map.inputs["Value"])
    links.new(rough_map.outputs[0], bsdf.inputs["Roughness"])

    height_map = nodes.new("ShaderNodeMapRange")
    height_map.location = (-260, -180)
    height_map.inputs["From Min"].default_value = 0.2
    height_map.inputs["From Max"].default_value = 1.7
    height_map.inputs["To Min"].default_value = 0.0
    height_map.inputs["To Max"].default_value = 1.0
    links.new(combined.outputs[0], height_map.inputs["Value"])

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.location = (120, -200)
    bump_node.inputs["Strength"].default_value = float(bump)
    bump_node.inputs["Distance"].default_value = 0.02
    links.new(height_map.outputs[0], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], bsdf.inputs["Normal"])

    if grime is None:
        grime = (base[0] * 0.35, base[1] * 0.32, base[2] * 0.28)
    wear = nodes.new("ShaderNodeMapRange")
    wear.location = (-520, 280)
    wear.inputs["From Min"].default_value = 0.34
    wear.inputs["From Max"].default_value = 0.82
    wear.inputs["To Min"].default_value = 0.0
    wear.inputs["To Max"].default_value = float(grime_amt)
    links.new(noise.outputs["Fac"], wear.inputs["Value"])

    mix = nodes.new("ShaderNodeMixRGB")
    mix.location = (-200, 280)
    links.new(wear.outputs[0], mix.inputs["Factor"])
    mix.inputs["Color1"].default_value = (base[0], base[1], base[2], 1.0)
    mix.inputs["Color2"].default_value = (grime[0], grime[1], grime[2], 1.0)
    links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Alpha"].default_value = float(alpha)
    if anisotropic and "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = float(anisotropic)
    if sheen and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = float(sheen)
        if "Sheen Roughness" in bsdf.inputs:
            bsdf.inputs["Sheen Roughness"].default_value = 0.42
    if emission is not None and emission_strength:
        set_input(bsdf.inputs, "Emission Color", (emission[0], emission[1], emission[2], 1.0))
        set_input(bsdf.inputs, "Emission Strength", float(emission_strength))
    if transmission:
        set_input(bsdf.inputs, "Transmission Weight", float(transmission))
        set_input(bsdf.inputs, "IOR", float(ior))
        if thin and "Thin Wall" in bsdf.inputs:
            bsdf.inputs["Thin Wall"].default_value = True
    if alpha < 0.999 or transmission:
        for attr, value in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            if hasattr(mat, attr):
                try:
                    setattr(mat, attr, value)
                except Exception:
                    pass
    return mat


class Kit:
    def __init__(self):
        self.col = bpy.context.scene.collection
        self.units = {}

    def _unit(self, kind, segments=12):
        key = (kind, segments)
        if key in self.units:
            return self.units[key]
        mesh = bpy.data.meshes.new("unit_%s_%d" % (kind, segments))
        bm = bmesh.new()
        if kind == "cube":
            bmesh.ops.create_cube(bm, size=1.0)
        elif kind == "cyl":
            bmesh.ops.create_cone(
                bm, cap_ends=True, segments=segments, radius1=0.5, radius2=0.5, depth=1.0
            )
        elif kind == "sph":
            bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=max(6, segments // 2), radius=0.5)
        elif kind == "cone":
            bmesh.ops.create_cone(
                bm, cap_ends=True, segments=segments, radius1=0.5, radius2=0.0, depth=1.0
            )
        else:
            raise RuntimeError(kind)
        for face in bm.faces:
            face.smooth = kind != "cube"
        bm.to_mesh(mesh)
        bm.free()
        self.units[key] = mesh
        return mesh

    def _spawn(self, kind, loc, scale, rot, mat, segments=12):
        global N
        N += 1
        mesh = self._unit(kind, segments).copy()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new("loco_%s_%d" % (kind, N), mesh)
        obj.location = loc
        obj.scale = scale
        obj.rotation_euler = rot
        self.col.objects.link(obj)
        return obj

    def box(self, loc, size, mat, rot=(0.0, 0.0, 0.0)):
        return self._spawn("cube", loc, size, rot, mat)

    def cyl(self, loc, diameter, length, mat, rot=(0.0, 0.0, 0.0), segments=12):
        return self._spawn("cyl", loc, (diameter, diameter, length), rot, mat, segments)

    def sph(self, loc, diameter, mat, segments=12):
        return self._spawn("sph", loc, (diameter, diameter, diameter), (0.0, 0.0, 0.0), mat, segments)

    def cone(self, loc, diameter, height, mat, rot=(0.0, 0.0, 0.0)):
        return self._spawn("cone", loc, (diameter, diameter, height), rot, mat, 10)

    def custom(self, verts, faces, mat, smooth=False):
        global N
        N += 1
        mesh = bpy.data.meshes.new("loco_custom_%d" % N)
        mesh.from_pydata(verts, [], faces)
        mesh.validate(verbose=False)
        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        for face in bm.faces:
            face.smooth = smooth
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new("loco_custom_%d" % N, mesh)
        self.col.objects.link(obj)
        return obj

    def torus(self, loc, major, minor, mat, rot=(0.0, 0.0, 0.0), maj=16, minor_seg=8):
        verts = []
        for i in range(maj):
            a = 2.0 * math.pi * i / maj
            ca, sa = math.cos(a), math.sin(a)
            for j in range(minor_seg):
                b = 2.0 * math.pi * j / minor_seg
                cb, sb = math.cos(b), math.sin(b)
                radius = major + minor * cb
                verts.append((radius * ca, radius * sa, minor * sb))
        faces = []
        for i in range(maj):
            ni = (i + 1) % maj
            for j in range(minor_seg):
                nj = (j + 1) % minor_seg
                a = i * minor_seg + j
                b = ni * minor_seg + j
                c = ni * minor_seg + nj
                d = i * minor_seg + nj
                faces.append((a, b, c, d))
        obj = self.custom(verts, faces, mat, smooth=True)
        obj.location = loc
        obj.rotation_euler = rot
        return obj

    def plate(self, p, q, dist0, dist1, y0, y1, mat):
        """Armor plate whose outer face is the XZ segment inset by dist0 (0 = silhouette)."""
        normal, _ = inward_normal(p, q)
        o0 = offset_pt(p, normal, dist0)
        o1 = offset_pt(q, normal, dist0)
        i0 = offset_pt(p, normal, dist1)
        i1 = offset_pt(q, normal, dist1)
        verts = [
            (o0[0], y0, o0[1]),
            (o1[0], y0, o1[1]),
            (o1[0], y1, o1[1]),
            (o0[0], y1, o0[1]),
            (i0[0], y0, i0[1]),
            (i1[0], y0, i1[1]),
            (i1[0], y1, i1[1]),
            (i0[0], y1, i0[1]),
        ]
        faces = [
            (0, 1, 2, 3),
            (4, 7, 6, 5),
            (0, 4, 5, 1),
            (3, 2, 6, 7),
            (0, 3, 7, 4),
            (1, 5, 6, 2),
        ]
        return self.custom(verts, faces, mat, smooth=False)


def add_light(name, kind, loc, energy, color, size=1.0, rot=(0.0, 0.0, 0.0)):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    if kind == "AREA":
        data.size = size
        try:
            data.size_y = size
        except Exception:
            pass
    elif kind == "POINT":
        try:
            data.shadow_soft_size = size
        except Exception:
            pass
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    obj.rotation_euler = rot
    bpy.context.scene.collection.objects.link(obj)
    return obj


def aim_light(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def build_materials():
    M = {}
    M["armor"] = make_pbr(
        "armor", (0.055, 0.058, 0.062), metallic=0.94, rough=(0.24, 0.5),
        bump=0.18, noise_scale=3.2, grime=(0.02, 0.018, 0.016), grime_amt=0.4,
        anisotropic=0.35,
    )
    M["armor_edge"] = make_pbr(
        "armor_edge", (0.20, 0.21, 0.22), metallic=0.96, rough=(0.16, 0.36),
        bump=0.12, noise_scale=6.0, grime=(0.08, 0.07, 0.06), grime_amt=0.25,
        anisotropic=0.55,
    )
    M["panel"] = make_pbr(
        "panel", (0.09, 0.095, 0.105), metallic=0.88, rough=(0.28, 0.5),
        bump=0.14, noise_scale=4.5, grime=(0.03, 0.028, 0.025), grime_amt=0.35,
    )
    M["steel"] = make_pbr(
        "steel", (0.42, 0.44, 0.46), metallic=0.98, rough=(0.16, 0.38),
        bump=0.18, noise_scale=18.0, anisotropic=0.65, grime=(0.18, 0.16, 0.14), grime_amt=0.3,
    )
    M["steel_dark"] = make_pbr(
        "steel_dark", (0.10, 0.105, 0.11), metallic=0.92, rough=(0.3, 0.6),
        bump=0.3, noise_scale=10.0, grime=(0.03, 0.028, 0.025), grime_amt=0.4,
    )
    M["brass"] = make_pbr(
        "brass", (0.62, 0.44, 0.16), metallic=1.0, rough=(0.22, 0.55),
        bump=0.34, noise_scale=16.0, grime=(0.28, 0.18, 0.07), grime_amt=0.5,
        anisotropic=0.25,
    )
    M["copper"] = make_pbr(
        "copper", (0.62, 0.28, 0.12), metallic=1.0, rough=(0.2, 0.48),
        bump=0.3, noise_scale=13.0, grime=(0.22, 0.09, 0.04), grime_amt=0.45,
    )
    M["leather"] = make_pbr(
        "leather", (0.07, 0.032, 0.02), metallic=0.0, rough=(0.42, 0.78),
        bump=0.45, noise_scale=8.0, sheen=0.4, grime=(0.02, 0.01, 0.008), grime_amt=0.35,
    )
    M["rubber"] = make_pbr(
        "rubber", (0.015, 0.015, 0.016), metallic=0.0, rough=(0.55, 0.85),
        bump=0.2, noise_scale=6.0, grime_amt=0.2,
    )
    M["glass"] = make_pbr(
        "glass", (0.35, 0.58, 0.82), metallic=0.0, rough=(0.06, 0.18),
        bump=0.04, noise_scale=2.0, alpha=0.62, transmission=0.72, ior=1.48, thin=True,
        emission=(0.45, 0.7, 1.0), emission_strength=1.6, grime_amt=0.08,
    )
    M["sky"] = make_pbr(
        "sky", (0.65, 0.82, 1.0), metallic=0.0, rough=(0.2, 0.4), bump=0.0,
        emission=(0.55, 0.75, 1.0), emission_strength=6.0, grime_amt=0.0, noise_scale=1.0,
    )
    M["frost"] = make_pbr(
        "frost", (0.7, 0.82, 0.9), metallic=0.05, rough=(0.12, 0.35),
        bump=0.15, alpha=0.55, transmission=0.55, thin=True,
        emission=(0.65, 0.8, 0.95), emission_strength=0.6, grime_amt=0.1,
    )
    M["hazard"] = make_pbr(
        "hazard", (0.85, 0.32, 0.02), metallic=0.4, rough=(0.35, 0.6),
        bump=0.25, noise_scale=20.0, grime=(0.25, 0.08, 0.02), grime_amt=0.35,
    )
    M["hazard_dark"] = make_pbr(
        "hazard_dark", (0.03, 0.025, 0.02), metallic=0.5, rough=(0.4, 0.7),
        bump=0.3, noise_scale=12.0, grime_amt=0.2,
    )
    M["amber"] = make_pbr(
        "amber", (1.0, 0.55, 0.12), metallic=0.0, rough=(0.2, 0.35), bump=0.05,
        emission=(1.0, 0.5, 0.08), emission_strength=14.0, grime_amt=0.05,
    )
    M["cyan"] = make_pbr(
        "cyan", (0.15, 0.75, 1.0), metallic=0.0, rough=(0.15, 0.3), bump=0.04,
        emission=(0.1, 0.75, 1.0), emission_strength=16.0, grime_amt=0.05,
    )
    M["green"] = make_pbr(
        "green", (0.25, 1.0, 0.4), metallic=0.0, rough=(0.2, 0.35), bump=0.04,
        emission=(0.2, 0.9, 0.3), emission_strength=8.0, grime_amt=0.05,
    )
    M["white"] = make_pbr(
        "white", (1.0, 0.92, 0.78), metallic=0.0, rough=(0.1, 0.25), bump=0.02,
        emission=(1.0, 0.9, 0.7), emission_strength=28.0, grime_amt=0.0,
    )
    M["red"] = make_pbr(
        "red", (0.7, 0.02, 0.015), metallic=0.15, rough=(0.3, 0.5), bump=0.15,
        emission=(0.8, 0.02, 0.0), emission_strength=3.5, grime_amt=0.15,
    )
    M["plasma"] = make_pbr(
        "plasma", (0.45, 0.85, 1.0), metallic=0.0, rough=(0.05, 0.2), bump=0.02,
        emission=(0.35, 0.85, 1.0), emission_strength=22.0, grime_amt=0.0,
    )
    M["plasma_hot"] = make_pbr(
        "plasma_hot", (1.0, 0.62, 0.18), metallic=0.0, rough=(0.05, 0.2), bump=0.02,
        emission=(1.0, 0.5, 0.08), emission_strength=18.0, grime_amt=0.0,
    )
    M["map"] = make_pbr(
        "map", (0.02, 0.08, 0.05), metallic=0.0, rough=(0.25, 0.4), bump=0.08,
        emission=(0.15, 0.7, 0.35), emission_strength=4.5, grime_amt=0.1,
    )
    return M


def build_far_wall(kit, mat):
    pts = PROF
    n = len(pts)
    verts = [(x, Y_FAR_WALL0, z) for x, z in pts] + [(x, Y_FAR_WALL1, z) for x, z in pts]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    kit.custom(verts, faces, mat, smooth=False)


def build_shell(kit, M):
    """Outer skin follows PROF. Windshield segment is glass + mullions, not a box."""
    segments = list(zip(PROF, PROF[1:] + PROF[:1]))
    # Indices: 0 bottom, 1 plow low, 2 plow high, 3 prow, 4 windshield, 5-6 brow, 7 roof, 8 rear.
    for index, (p, q) in enumerate(segments):
        # 0 bottom (floor slab), 1-2 cowcatcher, 4 windshield are built below.
        if index in (0, 1, 2, 4):
            continue
        kit.plate(p, q, 0.0, 0.018, Y_NEAR, -1.18, M["armor_edge"])
        kit.plate(p, q, 0.012, 0.07, -1.16, Y_FAR_WALL0, M["armor"])

    # Flush roof louvers under the flat armored roof, tops below Z = 4.74.
    roof_p, roof_q = (-3.55, 4.74), (0.55, 4.74)
    for i, t in enumerate([k / 14.0 for k in range(14)]):
        a = lerp2(roof_p, roof_q, t)
        b = lerp2(roof_p, roof_q, t + 0.028)
        mat = M["steel_dark"] if i % 2 == 0 else M["armor"]
        kit.plate(a, b, 0.045, 0.14, -1.05, 0.85, mat)
    # Angled louver fins (side elevation reads them as a louver row).
    for i, x in enumerate([-3.35 + i * 0.26 for i in range(14)]):
        kit.box((x, -0.15, 4.575), (0.05, 1.35, 0.13), M["armor_edge"], rot=(0.0, math.radians(-32), 0.0))
        kit.box((x + 0.10, -0.15, 4.55), (0.03, 1.20, 0.09), M["steel_dark"], rot=(0.0, math.radians(-32), 0.0))

    # Windshield: frosted glass band + heavy transverse mullions.
    wp, wq = PROF[4], PROF[5]
    kit.plate(wp, wq, 0.0, 0.022, Y_NEAR, -1.18, M["armor_edge"])
    # Wide frosted band so the panoramic windshield reads in side elevation.
    kit.plate(wp, wq, 0.02, 0.13, -0.55, 1.05, M["glass"])
    # Cold light behind the glass — the view down the tracks.
    kit.plate(wp, wq, 0.135, 0.17, 0.15, 1.02, M["sky"])
    for t0, t1 in ((0.00, 0.045), (0.16, 0.22), (0.37, 0.43), (0.58, 0.64), (0.79, 0.85), (0.955, 1.0)):
        a = lerp2(wp, wq, t0)
        b = lerp2(wp, wq, t1)
        kit.plate(a, b, 0.0, 0.20, -1.14, 1.02, M["steel_dark"])
    # Recessed warm-white headlight behind the prow skin, plus amber markers.
    # Prow armor itself is the index-3 plate from the loop above.
    pp, pq = PROF[3], PROF[4]
    normal, _ = inward_normal(pp, pq)
    center = offset_pt(lerp2(pp, pq, 0.50), normal, 0.30)
    kit.cyl((center[0], -0.78, center[1]), 0.26, 0.03, M["white"], rot=(math.pi / 2, 0.0, 0.0), segments=20)
    kit.torus((center[0], -0.76, center[1]), 0.145, 0.02, M["brass"], rot=(math.pi / 2, 0.0, 0.0))
    housing = offset_pt(lerp2(pp, pq, 0.50), normal, 0.42)
    kit.cyl((housing[0], -0.40, housing[1]), 0.20, 0.16, M["steel_dark"], rot=(0.0, math.pi / 2, 0.0), segments=16)
    for t, diam in ((0.16, 0.055), (0.84, 0.05)):
        mark = offset_pt(lerp2(pp, pq, t), normal, 0.22)
        kit.sph((mark[0], -0.90, mark[1]), diam, M["amber"], segments=10)
        kit.torus((mark[0], -0.88, mark[1]), diam * 0.62, diam * 0.18, M["brass"], rot=(math.pi / 2, 0.0, 0.0), maj=10, minor_seg=6)

    # Cowcatcher: exact outer lip, recessed hazard stripes in front of a backing plate.
    for index in (1, 2):
        p, q = segments[index]
        kit.plate(p, q, 0.0, 0.016, Y_NEAR, -1.18, M["armor_edge"])
        kit.plate(p, q, 0.02, 0.08, -0.20, Y_FAR_WALL0, M["armor"])
        steps = 8
        for s in range(steps):
            t0 = s / steps
            t1 = min((s + 0.82) / steps, 1.0)
            a = lerp2(p, q, t0)
            b = lerp2(p, q, t1)
            stripe = M["hazard"] if s % 2 == 0 else M["hazard_dark"]
            kit.plate(a, b, 0.018, 0.07, -1.16, -0.28, stripe)
    # Vertical plow ribs (spaced in X so the side elevation actually shows them).
    for x in (3.22, 3.40, 3.56):
        kit.box((x, -0.05, 0.72), (0.045, 1.55, 0.95), M["armor_edge"])
        kit.box((x, -0.05, 0.72), (0.02, 1.58, 0.72), M["hazard"])


def build_floors(kit, M):
    # Lower deck slab. Top face is exactly Z = 0.22. Bottom sits on Z = 0.
    kit.box(((-4.0 + 3.35) * 0.5, 0.0, Z_FLOOR * 0.5), (3.35 - (-4.0), 2.36, Z_FLOOR), M["steel_dark"])
    # Near cut edge / skirt so the chassis reads at the open side.
    kit.box(((-4.0 + 3.35) * 0.5, -1.215, Z_FLOOR * 0.5), (7.35, 0.07, Z_FLOOR), M["armor_edge"])
    # Rivet heads sitting on the floor surface.
    for i, x in enumerate([-3.7 + i * 0.34 for i in range(20)]):
        kit.cyl((x, -1.18, Z_FLOOR), 0.028, 0.012, M["steel"], segments=8)
    # Amber reflector stripe on the skirt.
    kit.box(((-4.0 + 3.2) * 0.5, -1.245, 0.10), (7.1, 0.012, 0.025), M["hazard"])

    # Nose belly stays under the cowcatcher line (rectangle must not cross it).
    kit.box(((3.35 + 3.78) * 0.5, -0.05, 0.08), (0.43, 2.15, 0.16), M["armor"])
    belly = [
        (3.78, -1.20, 0.0), (3.98, -1.20, 0.0), (3.78, -1.20, 0.12),
        (3.78, 1.12, 0.0), (3.98, 1.12, 0.0), (3.78, 1.12, 0.12),
    ]
    # Two wedges sharing the bottom edge out to the plow tip.
    kit.custom(
        [
            (3.78, -1.22, 0.0), (3.98, -1.22, 0.0), (3.78, -1.22, 0.14),
            (3.78, 1.12, 0.0), (3.98, 1.12, 0.0), (3.78, 1.12, 0.14),
        ],
        [(0, 1, 4, 3), (0, 3, 5, 2), (1, 0, 2), (4, 1, 2, 5), (3, 4, 5)],
        M["armor"],
    )

    # Upper deck: I-beam (bottom flange + set-back web) and grated slab.
    # Top of slab is exactly Z = 2.28. Front ends at X = 3.65 inside the nose.
    x0, x1 = -4.0, 3.65
    cx = (x0 + x1) * 0.5
    length = x1 - x0
    kit.box((cx, -0.02, 2.24), (length, 2.30, 0.08), M["steel"])  # slab 2.20..2.28
    kit.box((cx, 0.15, 2.16), (length - 0.15, 1.15, 0.08), M["steel_dark"])  # web
    kit.box((cx, -0.05, 2.11), (length - 0.08, 2.05, 0.06), M["armor"])  # bottom flange 2.08..2.14
    # Grate grooves scored into the slab by proud narrow bars (tops flush at 2.28, gaps show web).
    # Replace a visual grate: thin bars whose tops are exactly 2.28, spaced in X.
    for i, x in enumerate([-3.85 + i * 0.18 for i in range(40)]):
        if x > 3.50:
            break
        # Sunk into the slab so the walk surface stays exactly Z = 2.28.
        kit.box((x, -0.55, 2.245), (0.05, 1.15, 0.03), M["steel_dark"])
    for i, x in enumerate([-3.6 + i * 0.42 for i in range(16)]):
        kit.cyl((x, -1.12, Z_DECK), 0.026, 0.012, M["brass"], segments=8)
    # Front bulkhead lip of the mezzanine, tucked inside the slope.
    kit.box((3.58, -0.05, 2.18), (0.08, 1.9, 0.18), M["armor_edge"])

    # Ladder near X = -3.3, lower deck to the underside of the mezzanine, plus a deck shoe.
    for y in (-0.98, -0.72):
        kit.box((-3.30, y, (0.24 + 2.26) * 0.5), (0.045, 0.04, 2.02), M["steel"])
    for i, z in enumerate([0.40 + i * 0.24 for i in range(8)]):
        kit.box((-3.30, -0.85, z), (0.035, 0.30, 0.025), M["brass"] if i % 2 == 0 else M["steel"])
    kit.box((-3.30, -0.85, 2.275), (0.12, 0.36, 0.02), M["steel"])
    # Safety rail along the rear mezzanine only, clear of the command chair.
    kit.cyl((-1.7, -0.62, 2.55), 0.035, 3.3, M["brass"], rot=(0.0, math.pi / 2, 0.0), segments=8)
    for x in (-3.55, -2.6, -1.5, -0.4):
        kit.cyl((x, -0.62, 2.42), 0.03, 0.26, M["steel"], segments=8)


def build_coupling(kit, M):
    """Flush rear bulkhead hardware, all inboard of X = -4."""
    kit.box((-3.55, 0.05, 0.62), (0.55, 0.42, 0.36), M["armor"])
    kit.box((-3.28, 0.05, 0.66), (0.16, 0.22, 0.22), M["steel"])
    kit.box((-3.18, 0.05, 0.78), (0.08, 0.10, 0.16), M["brass"])
    kit.cyl((-3.45, 0.28, 0.42), 0.045, 0.55, M["rubber"], rot=(0.0, math.pi / 2, 0.35), segments=8)
    kit.cyl((-3.45, -0.22, 0.40), 0.045, 0.55, M["rubber"], rot=(0.0, math.pi / 2, -0.35), segments=8)
    kit.torus((-3.22, 0.05, 0.95), 0.10, 0.018, M["brass"], rot=(0.0, math.pi / 2, 0.0), maj=12, minor_seg=6)
    for z in (1.15, 2.55, 3.55, 4.35):
        kit.cyl((-3.90, -0.85, z), 0.04, 0.025, M["steel"], rot=(0.0, math.pi / 2, 0.0), segments=8)
        kit.cyl((-3.90, 0.55, z), 0.04, 0.025, M["steel"], rot=(0.0, math.pi / 2, 0.0), segments=8)


def build_back_panels(kit, M):
    porthole = (-1.35, 3.40, 0.24)
    rects = []
    for x in [-3.55 + i * 0.70 for i in range(9)]:
        for z0, z1 in ((0.38, 0.92), (1.05, 1.55), (1.62, 1.98), (2.48, 3.05), (3.20, 3.85), (3.98, 4.42)):
            rects.append((x, x + 0.58, z0, z1))
    for x0, x1, z0, z1 in rects:
        if x1 > 3.45 or x0 < -3.9:
            continue
        if not hull_ok(x1, 1.0, z0, tol=0.0) or not hull_ok(x1, 1.0, z1, tol=0.0):
            continue
        if abs((x0 + x1) * 0.5 - porthole[0]) < 0.38 and abs((z0 + z1) * 0.5 - porthole[1]) < 0.38:
            continue
        # Skip the deck slab band.
        if z0 < Z_DECK < z1:
            continue
        kit.box((((x0 + x1) * 0.5), 1.055, (z0 + z1) * 0.5), (x1 - x0 - 0.06, 0.025, z1 - z0 - 0.05), M["panel"])
    # Horizontal conduit on the back wall.
    for z, mat in ((1.15, M["copper"]), (1.85, M["brass"]), (3.05, M["steel"]), (4.20, M["steel_dark"])):
        if hull_ok(1.5, 1.0, z, tol=0.0):
            x1 = min(2.4, (x_max_at(z) or 2.4) - 0.25)
            kit.cyl((((-3.6 + x1) * 0.5), 1.02, z), 0.045, x1 + 3.6, mat, rot=(0.0, math.pi / 2, 0.0), segments=8)

    # Frost-rimmed side porthole on the back wall, upper rear cab.
    px, pz, rad = porthole
    kit.cyl((px, 1.04, pz), rad * 2.15, 0.03, M["brass"], rot=(math.pi / 2, 0.0, 0.0), segments=20)
    kit.cyl((px, 1.025, pz), rad * 1.7, 0.025, M["frost"], rot=(math.pi / 2, 0.0, 0.0), segments=20)
    kit.cyl((px, 1.01, pz), rad * 1.35, 0.02, M["steel_dark"], rot=(math.pi / 2, 0.0, 0.0), segments=16)
    for k in range(8):
        a = k / 8.0 * math.pi * 2.0
        kit.sph((px + math.cos(a) * rad * 0.95, 1.03, pz + math.sin(a) * rad * 0.95), 0.028, M["steel"], segments=6)


def build_chair(kit, M):
    """Raised pilot chair, facing +X (backrest toward the rear). Bounds X 0.82..1.50."""
    # Pedestal and turntable.
    kit.cyl((1.16, -0.02, 2.46), 0.16, 0.34, M["steel_dark"], segments=12)
    kit.cyl((1.16, -0.02, 2.305), 0.42, 0.05, M["armor"], segments=14)
    kit.box((1.16, -0.02, 2.34), (0.50, 0.36, 0.035), M["steel"])
    for a in (0.4, 1.6, 2.8, 4.0):
        kit.cyl((1.16 + math.cos(a) * 0.16, -0.02 + math.sin(a) * 0.12, 2.30), 0.028, 0.02, M["brass"], segments=6)
    # Seat pan and bolsters.
    kit.box((1.18, -0.02, 2.72), (0.50, 0.40, 0.09), M["leather"])
    kit.box((1.16, -0.26, 2.80), (0.46, 0.09, 0.14), M["leather"])
    kit.box((1.16, 0.22, 2.80), (0.46, 0.09, 0.14), M["leather"])
    # Reclined backrest (top toward -X) and headrest.
    kit.custom(
        [
            (1.08, -0.20, 2.78), (0.90, -0.20, 3.42), (0.90, 0.16, 3.42), (1.08, 0.16, 2.78),
            (0.98, -0.20, 2.78), (0.80, -0.20, 3.42), (0.80, 0.16, 3.42), (0.98, 0.16, 2.78),
        ],
        [
            (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2),
        ],
        M["leather"],
    )
    kit.box((0.84, -0.02, 3.52), (0.12, 0.24, 0.14), M["leather"])
    kit.box((0.86, -0.02, 3.62), (0.10, 0.18, 0.08), M["leather"])
    # Armrests.
    for y in (-0.32, 0.28):
        kit.box((1.20, y, 2.98), (0.34, 0.055, 0.04), M["steel"])
        kit.box((1.20, y, 3.015), (0.28, 0.07, 0.03), M["leather"])
    # Harness straps.
    kit.box((0.98, -0.08, 3.05), (0.025, 0.05, 0.55), M["rubber"])
    kit.box((0.98, 0.06, 3.05), (0.025, 0.05, 0.55), M["rubber"])
    kit.box((1.15, -0.02, 2.78), (0.22, 0.12, 0.02), M["hazard"])
    # Footrest.
    kit.box((1.40, -0.02, 2.40), (0.16, 0.28, 0.03), M["steel_dark"])


def build_console(kit, M):
    """Wrap-around console on the mezzanine, under the windshield, X 1.72..3.06."""
    # Sloped housing: tall at the pilot (x small), low toward the nose.
    verts = [
        (1.72, -0.70, 2.275), (3.06, -0.70, 2.275), (3.06, 0.58, 2.275), (1.72, 0.58, 2.275),
        (1.72, -0.70, 3.02), (3.06, -0.70, 2.58), (3.06, 0.58, 2.58), (1.72, 0.58, 3.02),
    ]
    faces = [
        (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2),
    ]
    kit.custom(verts, faces, M["armor"])
    # Cheek caps so the wrap reads in the side elevation.
    kit.box((2.35, -0.66, 2.70), (1.15, 0.06, 0.42), M["steel_dark"])

    def slope_z(x):
        t = (x - 1.72) / (3.06 - 1.72)
        return 3.02 + t * (2.58 - 3.02)

    # Glowing screens on the near face, amber and cyan.
    screens = (
        (1.95, 0.34, 0.16, M["amber"]),
        (2.55, 0.30, 0.14, M["cyan"]),
        (2.90, 0.22, 0.12, M["amber"]),
    )
    for x, w, h, mat in screens:
        z = slope_z(x) + 0.02
        kit.box((x, -0.745, z), (w + 0.04, 0.025, h + 0.035), M["steel_dark"])
        kit.box((x, -0.762, z), (w, 0.018, h), mat)

    # Circular radar scope.
    rz = slope_z(2.22) + 0.02
    kit.cyl((2.22, -0.74, rz), 0.30, 0.03, M["brass"], rot=(math.pi / 2, 0.0, 0.0), segments=18)
    kit.cyl((2.22, -0.758, rz), 0.24, 0.02, M["cyan"], rot=(math.pi / 2, 0.0, 0.0), segments=18)
    kit.box((2.28, -0.772, rz + 0.02), (0.10, 0.012, 0.018), M["green"])

    # Analog dials.
    for i, x in enumerate((2.72, 2.86, 3.00)):
        z = slope_z(x) - 0.06
        bezel = M["brass"]
        face = M["amber"] if i != 1 else M["cyan"]
        kit.cyl((x, -0.745, z), 0.11, 0.025, bezel, rot=(math.pi / 2, 0.0, 0.0), segments=12)
        kit.cyl((x, -0.76, z), 0.08, 0.016, face, rot=(math.pi / 2, 0.0, 0.0), segments=12)
        kit.box((x + 0.01, -0.772, z + 0.015), (0.008, 0.01, 0.03), M["steel"])

    # Throttle levers with red and black knobs.
    for x, knob, tilt in ((2.42, M["red"], 18.0), (2.58, M["rubber"], -12.0)):
        base_z = slope_z(x)
        kit.box((x, -0.48, base_z + 0.02), (0.06, 0.08, 0.04), M["steel"])
        kit.cyl((x, -0.50, base_z + 0.14), 0.022, 0.22, M["brass"], rot=(0.0, math.radians(tilt), 0.0), segments=8)
        kit.sph((x + math.sin(math.radians(tilt)) * 0.10, -0.50, base_z + 0.14 + 0.11), 0.055, knob, segments=8)

    # Illuminated button matrix.
    colors = (M["amber"], M["green"], M["cyan"], M["red"])
    idx = 0
    for x in [1.88 + c * 0.16 for c in range(8)]:
        for row, zoff in enumerate((-0.16, -0.24)):
            z = slope_z(x) + zoff
            if z < 2.40:
                continue
            kit.box((x, -0.755, z), (0.045, 0.016, 0.03), colors[idx % 4])
            idx += 1

    # Overhead switchboard under the sloped brow. Tops stay below the ceiling.
    kit.custom(
        [
            (0.48, -0.55, 4.36), (2.12, -0.55, 4.10), (2.12, 0.42, 4.10), (0.48, 0.42, 4.36),
            (0.48, -0.55, 4.52), (2.12, -0.55, 4.22), (2.12, 0.42, 4.22), (0.48, 0.42, 4.52),
        ],
        [
            (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2),
        ],
        M["steel_dark"],
    )
    for i, x in enumerate([0.62 + k * 0.18 for k in range(8)]):
        t = (x - 0.48) / (2.12 - 0.48)
        z = 4.36 + t * (4.10 - 4.36) - 0.045
        mat = M["green"] if i % 2 == 0 else M["amber"]
        kit.cyl((x, -0.40, z), 0.04, 0.045, mat, segments=8)
        kit.box((x, -0.15, z + 0.01), (0.055, 0.04, 0.025), M["brass"])
    # Warning lamp cluster at the forward end of the board.
    kit.sph((2.00, -0.48, 4.12), 0.05, M["red"], segments=8)
    kit.sph((1.82, -0.48, 4.18), 0.04, M["amber"], segments=8)


def build_rear_cab(kit, M):
    """Tactical map, comms, speaking tube, riveted cabinets. X roughly -3.7..0.2."""
    # Cabinets against the rear bulkhead.
    kit.box((-3.35, 0.45, 3.15), (0.85, 0.55, 1.70), M["armor"])
    for i, z in enumerate((2.55, 2.95, 3.40, 3.80)):
        kit.box((-3.35, 0.18, z), (0.78, 0.04, 0.035), M["steel_dark"])
        kit.cyl((-3.05, 0.16, z - 0.12), 0.035, 0.02, M["brass"], rot=(math.pi / 2, 0.0, 0.0), segments=8)
    for i, z in enumerate([2.45 + k * 0.22 for k in range(7)]):
        kit.cyl((-3.72, 0.22, z), 0.022, 0.015, M["steel"], rot=(0.0, math.pi / 2, 0.0), segments=6)
    # Map / comms desk.
    kit.box((-1.45, -0.05, 2.50), (1.55, 0.70, 0.06), M["steel_dark"])
    kit.box((-1.55, -0.05, 2.38), (1.35, 0.55, 0.04), M["armor"])
    # Tactical map tilted toward the cutaway.
    kit.box((-1.70, -0.42, 2.78), (0.70, 0.03, 0.42), M["map"])
    kit.box((-1.70, -0.40, 2.78), (0.76, 0.02, 0.48), M["brass"])
    for i, dz in enumerate((-0.12, -0.02, 0.08)):
        kit.box((-1.70, -0.445, 2.78 + dz), (0.55, 0.012, 0.012), M["green"])
    kit.box((-1.55, -0.445, 2.70), (0.012, 0.012, 0.28), M["amber"])
    # Comms screen and horn.
    kit.box((-0.55, -0.42, 2.85), (0.36, 0.025, 0.22), M["cyan"])
    kit.box((-0.55, -0.40, 2.85), (0.42, 0.02, 0.28), M["steel_dark"])
    kit.cone((-0.85, -0.35, 2.62), 0.10, 0.16, M["brass"], rot=(math.radians(70), 0.0, 0.0))
    # Brass speaking tube from the desk up toward the overhead.
    kit.cyl((-2.15, -0.15, 3.15), 0.055, 1.15, M["brass"], segments=10)
    kit.cyl((-1.35, -0.15, 3.85), 0.05, 1.55, M["brass"], rot=(0.0, math.pi / 2, 0.0), segments=10)
    kit.torus((-2.15, -0.15, 3.72), 0.09, 0.028, M["brass"], maj=12, minor_seg=6)
    kit.cone((-0.55, -0.15, 3.95), 0.09, 0.14, M["brass"], rot=(0.0, math.radians(80), 0.0))
    # Small shelf of manuals / instrument books as slim blocks.
    for i, x in enumerate((-2.55, -2.40, -2.25)):
        kit.box((x, 0.15, 3.55), (0.08, 0.22, 0.28), M["leather"] if i != 1 else M["hazard_dark"])


def build_reactor(kit, M):
    """Eternal Engine bay on the lower deck, X -1.6..1.4."""
    # Plinth.
    kit.box((0.0, -0.05, 0.34), (1.35, 0.85, 0.22), M["armor"])
    kit.box((0.0, -0.05, 0.46), (1.05, 0.65, 0.06), M["steel"])
    for x in (-0.55, 0.55):
        for y in (-0.32, 0.28):
            kit.cyl((x, y, 0.26), 0.05, 0.03, M["brass"], segments=8)

    # Containment glass and plasma core.
    kit.cyl((0.0, -0.05, 1.15), 0.62, 1.25, M["glass"], segments=24)
    kit.cyl((0.0, -0.05, 1.15), 0.28, 1.05, M["plasma"], segments=16)
    kit.sph((0.0, -0.05, 1.15), 0.34, M["plasma_hot"], segments=16)
    kit.cyl((0.0, -0.05, 1.15), 0.18, 0.85, M["amber"], segments=12)

    # Copper coils.
    for z in (0.78, 1.00, 1.30, 1.52):
        kit.torus((0.0, -0.05, z), 0.40, 0.045, M["copper"], maj=18, minor_seg=8)
    # Turbine rings, brass and dark steel.
    for i, z in enumerate((0.62, 0.92, 1.22, 1.48, 1.72)):
        mat = M["brass"] if i % 2 == 0 else M["steel"]
        kit.cyl((0.0, -0.05, z), 0.78, 0.045, mat, segments=20)
        kit.cyl((0.0, -0.05, z), 0.86, 0.018, M["armor_edge"], segments=20)

    # Coolant manifolds up to the deck underside.
    for x, y in ((-0.55, 0.15), (0.50, -0.20), (0.15, 0.32)):
        kit.cyl((x, y, 1.55), 0.09, 0.95, M["copper"] if x < 0 else M["steel"], segments=10)
        kit.torus((x, y, 1.98), 0.07, 0.03, M["brass"], maj=10, minor_seg=6)
    kit.cyl((-0.15, 0.15, 1.98), 0.08, 2.3, M["steel"], rot=(0.0, math.pi / 2, 0.0), segments=10)
    kit.cyl((-1.15, 0.22, 1.35), 0.07, 1.3, M["copper"], segments=10)
    kit.cyl((1.05, -0.1, 1.20), 0.07, 1.15, M["copper"], segments=10)

    # Gauge board and handwheels, pulled toward the camera so the faces read.
    kit.box((1.15, -0.72, 1.05), (0.08, 0.35, 0.55), M["armor"])
    for i, z in enumerate((0.90, 1.05, 1.20)):
        face = M["amber"] if i != 2 else M["cyan"]
        kit.cyl((1.05, -0.90, z), 0.12, 0.025, M["brass"], rot=(math.pi / 2, 0.0, 0.0), segments=12)
        kit.cyl((1.05, -0.915, z), 0.085, 0.016, face, rot=(math.pi / 2, 0.0, 0.0), segments=12)
    kit.torus((0.85, -0.95, 0.62), 0.11, 0.018, M["brass"], rot=(math.pi / 2, 0.0, 0.0), maj=14, minor_seg=6)
    kit.box((0.85, -0.95, 0.62), (0.16, 0.012, 0.018), M["steel"])
    kit.box((0.85, -0.95, 0.62), (0.018, 0.012, 0.16), M["steel"])
    kit.torus((-0.95, -0.85, 0.70), 0.09, 0.016, M["brass"], rot=(math.pi / 2, 0.0, 0.0), maj=12, minor_seg=6)
    kit.cyl((-0.95, -0.85, 0.70), 0.03, 0.08, M["steel"], rot=(math.pi / 2, 0.0, 0.0), segments=8)

    # Valve cluster on the manifold.
    for i, x in enumerate((-0.7, -0.45, -0.2)):
        kit.cyl((x, -0.55, 1.70), 0.06, 0.10, M["brass"], segments=8)
        kit.box((x, -0.55, 1.78), (0.10, 0.025, 0.025), M["steel"])

    # Grated walkway behind the snowplow bulkhead (cabin side of the plow wall).
    kit.box((2.35, -0.15, 0.32), (1.35, 1.55, 0.05), M["steel_dark"])
    for i, x in enumerate([1.75 + k * 0.12 for k in range(12)]):
        kit.box((x, -0.15, 0.36), (0.035, 1.45, 0.025), M["steel"] if i % 2 == 0 else M["armor_edge"])
    # Armored snowplow bulkhead, with a crawl opening so the bay stays readable.
    kit.box((3.18, -0.55, 0.85), (0.08, 0.55, 1.15), M["armor"])
    kit.box((3.18, 0.55, 0.85), (0.08, 0.70, 1.15), M["armor"])
    kit.box((3.18, 0.0, 1.38), (0.08, 1.7, 0.12), M["armor_edge"])
    kit.box((3.18, 0.0, 0.40), (0.10, 1.8, 0.12), M["armor"])


def build_practicals(kit, M):
    # Sources you can see, not just invisible lamps.
    for x in (-2.4, -0.6, 1.0):
        kit.box((x, -0.2, 4.48), (0.55, 0.14, 0.03), M["amber"])
        kit.box((x, -0.2, 4.50), (0.62, 0.18, 0.02), M["steel_dark"])
    for x in (-2.2, -0.4, 0.8, 1.8):
        kit.box((x, -0.25, 2.045), (0.4, 0.1, 0.025), M["cyan"])
    # Headlight practical is the mesh itself. A small bay lamp over the walkway.
    kit.box((2.5, -0.3, 1.85), (0.35, 0.1, 0.03), M["amber"])


def validate():
    bpy.context.view_layer.update()
    bad = []
    worst = 0
    count = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        count += 1
        for vert in obj.data.vertices:
            world = obj.matrix_world @ vert.co
            if not hull_ok(world.x, world.y, world.z, tol=0.018):
                xm = x_max_at(min(max(world.z, 0.0), 4.74))
                over = 0.0 if xm is None else world.x - xm
                if len(bad) < 12:
                    bad.append((obj.name, round(world.x, 3), round(world.y, 3), round(world.z, 3), None if xm is None else round(xm, 3)))
                worst += 1
    log("mesh objects %d  hull violations %d" % (count, worst))
    for item in bad:
        log("  outside %s" % (item,))
    if worst:
        raise RuntimeError("geometry left the locomotive hull (%d corners)" % worst)


def setup_scene():
    scene = bpy.context.scene
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.16, 0.22, 0.34, 1.0)
        bg.inputs[1].default_value = 0.22

    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.15

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.max_bounces = 6
    try:
        scene.cycles.use_adaptive_sampling = False
    except Exception:
        pass
    try:
        scene.cycles.use_denoising = True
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
        scene.cycles.sample_clamp_indirect = 8.0
    except Exception:
        pass

    scene.render.resolution_x = 960
    scene.render.resolution_y = 570
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.filepath = PNG_PATH
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_file_extension = True

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.ortho_scale = 8.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 50.0
    cam = bpy.data.objects.new("Cam", cam_data)
    cam.location = (0.0, -12.0, 2.375)
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(cam)
    scene.camera = cam


def add_lights():
    # Cool cutaway fill from the open side.
    fill = add_light("fill", "AREA", (0.0, -7.5, 2.35), 420.0, (0.62, 0.74, 0.92), size=8.0, rot=(math.pi / 2, 0.0, 0.0))
    # Cold twilight rim through the windshield, aimed back at the nose.
    rim = add_light("rim", "AREA", (6.4, -3.2, 3.15), 900.0, (0.50, 0.66, 1.0), size=3.6)
    aim_light(rim, (2.6, 0.0, 2.6))
    # Warm bridge practical.
    bridge = add_light("bridge", "AREA", (0.3, -0.35, 4.35), 220.0, (1.0, 0.74, 0.42), size=2.4)
    aim_light(bridge, (0.4, -0.2, 2.8))
    # Reactor bay.
    add_light("reactor_cyan", "POINT", (-0.15, -0.9, 1.15), 160.0, (0.25, 0.8, 1.0), size=0.45)
    add_light("reactor_amber", "POINT", (0.45, -0.7, 0.95), 70.0, (1.0, 0.55, 0.18), size=0.3)
    # Instrument bounce.
    add_light("panel_amber", "POINT", (2.35, -1.05, 2.85), 45.0, (1.0, 0.58, 0.2), size=0.2)
    add_light("panel_cyan", "POINT", (2.15, -1.0, 3.05), 35.0, (0.3, 0.75, 1.0), size=0.18)
    add_light("headlamp", "POINT", (3.55, -1.1, 1.72), 50.0, (1.0, 0.9, 0.7), size=0.15)
    # Overhead cab.
    add_light("overhead", "POINT", (1.2, -0.4, 4.05), 30.0, (1.0, 0.78, 0.45), size=0.2)
    return fill


def verify_png(path):
    image = bpy.data.images.load(path)
    width, height = image.size[0], image.size[1]
    if width != 960 or height != 570:
        raise RuntimeError("png size %sx%s" % (width, height))
    pixels = list(image.pixels)

    def alpha(x, z):
        px = int(round((x + 4.0) / 8.0 * (width - 1)))
        py = int(round(z / 4.75 * (height - 1)))
        px = max(0, min(width - 1, px))
        py = max(0, min(height - 1, py))
        return pixels[(py * width + px) * 4 + 3], px, py

    sky, *_ = alpha(3.45, 4.55)
    notch, *_ = alpha(3.94, 0.30)
    roof, *_ = alpha(0.0, 4.60)
    floor, *_ = alpha(-1.0, 0.10)
    log("alpha sky=%.3f notch=%.3f roof=%.3f floor=%.3f" % (sky, notch, roof, floor))
    if sky > 0.08 or notch > 0.08:
        raise RuntimeError("silhouette is filled outside the streamlined nose (sky %.3f notch %.3f)" % (sky, notch))
    if roof < 0.85 or floor < 0.85:
        raise RuntimeError("hull failed to cover roof/floor (roof %.3f floor %.3f)" % (roof, floor))
    log("png %dx%d RGBA OK" % (width, height))


def main():
    global COL
    log("gen_loco start")
    purge()
    COL = bpy.context.scene.collection
    kit = Kit()
    mats = build_materials()
    build_far_wall(kit, mats["armor"])
    build_shell(kit, mats)
    build_floors(kit, mats)
    build_coupling(kit, mats)
    build_back_panels(kit, mats)
    build_chair(kit, mats)
    build_console(kit, mats)
    build_rear_cab(kit, mats)
    build_reactor(kit, mats)
    build_practicals(kit, mats)
    add_lights()
    setup_scene()
    validate()

    os.makedirs(os.path.dirname(GLB_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(PNG_PATH), exist_ok=True)
    log("export %s" % GLB_PATH)
    bpy.ops.export_scene.gltf(filepath=GLB_PATH, export_format="GLB")
    log("glb bytes %d" % os.path.getsize(GLB_PATH))

    if os.environ.get("LOCO_BUILD_ONLY") == "1":
        log("LOCO_BUILD_ONLY set, skip render")
        return

    log("render %s" % PNG_PATH)
    bpy.ops.render.render(write_still=True)
    if not os.path.isfile(PNG_PATH):
        raise RuntimeError("png missing after render")
    log("png bytes %d" % os.path.getsize(PNG_PATH))
    verify_png(PNG_PATH)
    log("LOCO OK")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
