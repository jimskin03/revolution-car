"""Self-contained Blender 5.3.1 generator for The Last Meridian item props.

Builds 16 items, exports public/models/items/<id>.glb, and renders
public/assets/items/<id>.png at 320x320 RGBA (transparent film, 3/4 studio).

Run:
  blender --background --python /home/xhacker/revolution-car/blender/gen_items.py
"""
import math
import os
import struct
import sys
import traceback

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GLB_DIR = os.path.join(ROOT, "public", "models", "items")
PNG_DIR = os.path.join(ROOT, "public", "assets", "items")

ITEMS = [
    "food",
    "water",
    "heat",
    "medicine",
    "parts",
    "morale",
    "order",
    "reactor-core",
    "council-table",
    "security-console",
    "med-bed",
    "hydro-rack",
    "water-tank",
    "cargo-crate",
    "workshop-gear",
    "bunk-bed",
]

# Bounding box of each prop fills this fraction of the square frame.
FILL = 0.81
AZIMUTH = math.radians(42.0)
ELEVATION = math.radians(28.0)


def log(msg):
    print(msg, flush=True)


def rad(*deg):
    return tuple(math.radians(d) for d in deg)


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def track_z(direction):
    return Vector(direction).to_track_quat("Z", "Y").to_euler()


def png_ihdr(path):
    with open(path, "rb") as handle:
        header = handle.read(26)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise RuntimeError("not a png: " + path)
    width, height = struct.unpack(">II", header[16:24])
    bit_depth = header[24]
    color_type = header[25]
    return width, height, bit_depth, color_type


def make_mat(
    name,
    base,
    metallic=0.0,
    rough=(0.35, 0.65),
    bump=0.25,
    noise_scale=12.0,
    wave_scale=30.0,
    wave="BANDS",
    grime=None,
    grime_amt=0.45,
    emission=None,
    emission_strength=0.0,
    transmission=0.0,
    anisotropic=0.0,
    sheen=0.0,
    alpha=1.0,
    ior=1.45,
):
    """Principled BSDF with noise + wave weathering into roughness and bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (720, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (380, 0)
    links.new(bsdf.outputs[0], output.inputs[0])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-760, 200)
    noise.inputs["Scale"].default_value = float(noise_scale)
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.55
    noise.inputs["Distortion"].default_value = 0.2
    noise.inputs["Lacunarity"].default_value = 2.1

    wave_node = nodes.new("ShaderNodeTexWave")
    wave_node.location = (-760, -80)
    wave_node.wave_type = wave
    try:
        wave_node.bands_direction = "DIAGONAL" if wave == "BANDS" else "X"
    except Exception:
        pass
    wave_node.inputs["Scale"].default_value = float(wave_scale)
    wave_node.inputs["Distortion"].default_value = 2.2
    wave_node.inputs["Detail"].default_value = 3.0
    wave_node.inputs["Detail Scale"].default_value = 1.4

    combined = nodes.new("ShaderNodeMath")
    combined.operation = "ADD"
    combined.location = (-480, 40)
    links.new(noise.outputs["Fac"], combined.inputs[0])
    links.new(wave_node.outputs["Fac"], combined.inputs[1])

    rough_map = nodes.new("ShaderNodeMapRange")
    rough_map.location = (-240, 40)
    rough_map.inputs[1].default_value = 0.15
    rough_map.inputs[2].default_value = 1.85
    rough_map.inputs[3].default_value = float(rough[0])
    rough_map.inputs[4].default_value = float(rough[1])
    links.new(combined.outputs[0], rough_map.inputs[0])
    links.new(rough_map.outputs[0], bsdf.inputs["Roughness"])

    height_map = nodes.new("ShaderNodeMapRange")
    height_map.location = (-240, -180)
    height_map.inputs[1].default_value = 0.2
    height_map.inputs[2].default_value = 1.7
    height_map.inputs[3].default_value = 0.0
    height_map.inputs[4].default_value = 1.0
    links.new(combined.outputs[0], height_map.inputs[0])

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.location = (80, -200)
    bump_node.inputs["Strength"].default_value = float(bump)
    bump_node.inputs["Distance"].default_value = 0.0045
    links.new(height_map.outputs[0], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], bsdf.inputs["Normal"])

    if grime is None:
        grime = (base[0] * 0.28, base[1] * 0.26, base[2] * 0.22)
    wear = nodes.new("ShaderNodeMapRange")
    wear.location = (-480, 280)
    wear.inputs[1].default_value = 0.32
    wear.inputs[2].default_value = 0.82
    wear.inputs[3].default_value = 0.0
    wear.inputs[4].default_value = float(grime_amt)
    links.new(noise.outputs["Fac"], wear.inputs[0])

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
            bsdf.inputs["Sheen Roughness"].default_value = 0.45
    if emission is not None and emission_strength:
        bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = float(transmission)
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = float(ior)
    if alpha < 0.999:
        for attr, value in (
            ("blend_method", "BLEND"),
            ("surface_render_method", "BLENDED"),
        ):
            if hasattr(mat, attr):
                try:
                    setattr(mat, attr, value)
                except Exception:
                    pass
    return mat


def bake_rot_scale(obj):
    if obj.type != "MESH":
        return
    scale_m = Matrix.Identity(4)
    scale_m[0][0], scale_m[1][1], scale_m[2][2] = obj.scale
    rot_m = obj.rotation_euler.to_matrix().to_4x4()
    obj.data.transform(rot_m @ scale_m)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    obj.data.update()


def bevel_mesh(obj, width):
    mesh = obj.data
    if not mesh.polygons:
        return
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    edges = []
    limit = math.radians(28)
    for edge in bm.edges:
        if not edge.is_manifold or len(edge.link_faces) != 2:
            continue
        try:
            if edge.calc_face_angle(0.0) > limit:
                edges.append(edge)
        except Exception:
            continue
    if edges:
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=width,
            segments=1,
            profile=0.55,
            affect="EDGES",
            clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def shade(obj, smooth=True):
    mesh = obj.data
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    try:
        if smooth and hasattr(mesh, "shade_smooth"):
            mesh.shade_smooth()
        elif (not smooth) and hasattr(mesh, "shade_flat"):
            mesh.shade_flat()
    except Exception:
        pass
    mesh.update()


class Kit:
    def __init__(self, prefix):
        self.prefix = prefix
        self.mats = {}
        self.objs = []

    def mat(self, key, **spec):
        if key not in self.mats:
            self.mats[key] = make_mat("%s_%s" % (self.prefix, key), **spec)
        return self.mats[key]

    def _adopt(self, obj, material, bevel=0.0, smooth=True):
        obj.name = "%s_%s" % (self.prefix, obj.name)
        obj.data.name = obj.name
        if material is not None and obj.type == "MESH":
            if len(obj.data.materials) == 0:
                obj.data.materials.append(material)
            else:
                obj.data.materials[0] = material
        bake_rot_scale(obj)
        if bevel > 0 and obj.type == "MESH":
            dims = obj.dimensions
            tiny = min(dims.x, dims.y, dims.z) if dims.length else 0.0
            width = min(bevel, tiny * 0.2) if tiny > 1e-5 else 0.0
            if width > 1e-5:
                try:
                    bevel_mesh(obj, width)
                except Exception as exc:
                    log("bevel skip %s: %s" % (obj.name, exc))
        if obj.type == "MESH":
            shade(obj, smooth)
        self.objs.append(obj)
        return obj

    def cube(self, name, loc, dim, material, rot=(0, 0, 0), bevel=0.0, smooth=False):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = dim
        return self._adopt(obj, material, bevel, smooth)

    def cyl(self, name, loc, radius, depth, material, rot=(0, 0, 0), verts=16, bevel=0.0, smooth=True):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot
        )
        obj = bpy.context.active_object
        obj.name = name
        return self._adopt(obj, material, bevel, smooth)

    def uv(self, name, loc, radius, material, scale=(1, 1, 1), rot=(0, 0, 0), seg=12, ring=8, smooth=True):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=seg, ring_count=ring, radius=radius, location=loc, rotation=rot
        )
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        return self._adopt(obj, material, 0.0, smooth)

    def cone(self, name, loc, r1, r2, depth, material, rot=(0, 0, 0), verts=12, smooth=True):
        bpy.ops.mesh.primitive_cone_add(
            vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot
        )
        obj = bpy.context.active_object
        obj.name = name
        return self._adopt(obj, material, 0.0, smooth)

    def torus(self, name, loc, major, minor, material, rot=(0, 0, 0), maj_seg=24, min_seg=8):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=major,
            minor_radius=minor,
            major_segments=maj_seg,
            minor_segments=min_seg,
            location=loc,
            rotation=rot,
        )
        obj = bpy.context.active_object
        obj.name = name
        return self._adopt(obj, material, 0.0, True)

    def _custom(self, name, bm, material, loc, rot, bevel=0.0, smooth=True):
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.validate()
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = rot
        return self._adopt(obj, material, bevel, smooth)

    def gear(self, name, loc, radius, thick, teeth, tooth, material, rot=(0, 0, 0), bevel=0.0):
        bm = bmesh.new()
        span = math.tau / teeth
        verts = []
        for i in range(teeth):
            a0 = i * span
            for frac, rad_v in (
                (0.05, radius),
                (0.20, radius + tooth),
                (0.46, radius + tooth),
                (0.64, radius),
            ):
                ang = a0 + frac * span
                verts.append(bm.verts.new((math.cos(ang) * rad_v, math.sin(ang) * rad_v, -thick / 2)))
        bm.verts.ensure_lookup_table()
        bm.faces.new(verts)
        extruded = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
        new_verts = [g for g in extruded["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=new_verts, vec=(0, 0, thick))
        return self._custom(name, bm, material, loc, rot, bevel, True)

    def profile_xz(self, name, pts, depth, material, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0):
        bm = bmesh.new()
        verts = [bm.verts.new((x, -depth / 2, z)) for x, z in pts]
        bm.faces.new(verts)
        extruded = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
        new_verts = [g for g in extruded["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=new_verts, vec=(0, depth, 0))
        return self._custom(name, bm, material, loc, rot, bevel, False)

    def star(self, name, loc, r_out, r_in, points, depth, material, rot=(0, 0, 0)):
        pts = []
        for i in range(points * 2):
            ang = -math.pi / 2 + i * math.tau / (points * 2)
            radius = r_out if i % 2 == 0 else r_in
            pts.append((math.cos(ang) * radius, math.sin(ang) * radius))
        return self.profile_xz(name, pts, depth, material, loc, rot, 0.0)

    def leaf(self, name, loc, size, material, rot=(0, 0, 0)):
        width, length, thick = size
        shape = (
            (0.00, -0.50, 0.00),
            (0.28, -0.18, 0.04),
            (0.46, 0.12, 0.00),
            (0.16, 0.40, -0.03),
            (0.00, 0.52, 0.00),
            (-0.16, 0.40, -0.03),
            (-0.46, 0.12, 0.00),
            (-0.28, -0.18, 0.04),
        )
        bm = bmesh.new()
        verts = [bm.verts.new((x * width, y * length, z * thick)) for x, y, z in shape]
        bm.faces.new(verts)
        extruded = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
        new_verts = [g for g in extruded["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=new_verts, vec=(0.0, 0.0, thick))
        return self._custom(name, bm, material, loc, rot, 0.0, True)


def palette(kit):
    def M(key, **spec):
        return kit.mat(key, **spec)

    return {
        "oak": M(
            "oak",
            base=(0.34, 0.18, 0.07),
            rough=(0.46, 0.84),
            bump=0.55,
            noise_scale=6.5,
            wave_scale=16.0,
            grime=(0.16, 0.08, 0.03),
            grime_amt=0.55,
        ),
        "oak_dark": M(
            "oak_dark",
            base=(0.22, 0.11, 0.045),
            rough=(0.5, 0.88),
            bump=0.5,
            noise_scale=8.0,
            wave_scale=14.0,
            grime=(0.08, 0.04, 0.02),
        ),
        "walnut": M(
            "walnut",
            base=(0.18, 0.09, 0.045),
            rough=(0.42, 0.78),
            bump=0.48,
            noise_scale=5.5,
            wave_scale=11.0,
            grime=(0.05, 0.025, 0.015),
            grime_amt=0.5,
        ),
        "steel": M(
            "steel",
            base=(0.58, 0.60, 0.62),
            metallic=1.0,
            rough=(0.18, 0.52),
            bump=0.28,
            noise_scale=28.0,
            wave_scale=70.0,
            grime=(0.22, 0.18, 0.14),
            anisotropic=0.65,
        ),
        "steel_dark": M(
            "steel_dark",
            base=(0.20, 0.21, 0.23),
            metallic=1.0,
            rough=(0.22, 0.58),
            bump=0.32,
            noise_scale=22.0,
            wave_scale=55.0,
            grime=(0.05, 0.045, 0.04),
            anisotropic=0.45,
        ),
        "gun": M(
            "gun",
            base=(0.16, 0.17, 0.19),
            metallic=1.0,
            rough=(0.16, 0.42),
            bump=0.22,
            noise_scale=24.0,
            wave_scale=48.0,
            grime=(0.04, 0.04, 0.045),
            anisotropic=0.35,
        ),
        "iron": M(
            "iron",
            base=(0.11, 0.11, 0.12),
            metallic=1.0,
            rough=(0.35, 0.72),
            bump=0.45,
            noise_scale=14.0,
            wave_scale=26.0,
            grime=(0.03, 0.025, 0.02),
            grime_amt=0.6,
        ),
        "brass": M(
            "brass",
            base=(0.66, 0.42, 0.14),
            metallic=1.0,
            rough=(0.2, 0.55),
            bump=0.32,
            noise_scale=18.0,
            wave_scale=42.0,
            grime=(0.28, 0.16, 0.05),
            anisotropic=0.4,
        ),
        "brass_b": M(
            "brass_b",
            base=(0.86, 0.64, 0.26),
            metallic=1.0,
            rough=(0.12, 0.38),
            bump=0.18,
            noise_scale=26.0,
            wave_scale=60.0,
            grime=(0.4, 0.26, 0.08),
            grime_amt=0.3,
            anisotropic=0.55,
        ),
        "copper": M(
            "copper",
            base=(0.72, 0.36, 0.18),
            metallic=1.0,
            rough=(0.18, 0.5),
            bump=0.3,
            noise_scale=20.0,
            wave_scale=36.0,
            wave="RINGS",
            grime=(0.25, 0.1, 0.05),
            anisotropic=0.35,
        ),
        "chrome": M(
            "chrome",
            base=(0.82, 0.84, 0.86),
            metallic=1.0,
            rough=(0.05, 0.22),
            bump=0.12,
            noise_scale=40.0,
            wave_scale=90.0,
            grime=(0.35, 0.36, 0.38),
            grime_amt=0.25,
            anisotropic=0.15,
        ),
        "enamel": M(
            "enamel",
            base=(0.78, 0.80, 0.78),
            metallic=0.08,
            rough=(0.12, 0.34),
            bump=0.16,
            noise_scale=30.0,
            wave_scale=18.0,
            grime=(0.45, 0.46, 0.42),
            grime_amt=0.28,
        ),
        "bread": M(
            "bread",
            base=(0.72, 0.42, 0.12),
            rough=(0.55, 0.9),
            bump=0.42,
            noise_scale=9.0,
            wave_scale=22.0,
            grime=(0.4, 0.2, 0.06),
        ),
        "crust": M(
            "crust",
            base=(0.45, 0.22, 0.07),
            rough=(0.6, 0.92),
            bump=0.35,
            noise_scale=14.0,
            wave_scale=8.0,
            grime=(0.18, 0.08, 0.03),
        ),
        "leaf": M(
            "leaf",
            base=(0.14, 0.42, 0.10),
            rough=(0.35, 0.62),
            bump=0.4,
            noise_scale=10.0,
            wave_scale=24.0,
            grime=(0.04, 0.16, 0.03),
            sheen=0.25,
        ),
        "leaf_d": M(
            "leaf_d",
            base=(0.06, 0.24, 0.07),
            rough=(0.4, 0.7),
            bump=0.38,
            noise_scale=12.0,
            wave_scale=20.0,
            grime=(0.02, 0.08, 0.02),
            sheen=0.2,
        ),
        "tin_a": M(
            "tin_a",
            base=(0.12, 0.38, 0.42),
            metallic=0.35,
            rough=(0.25, 0.5),
            bump=0.2,
            noise_scale=16.0,
            wave_scale=8.0,
            grime=(0.04, 0.12, 0.12),
        ),
        "tin_b": M(
            "tin_b",
            base=(0.62, 0.10, 0.08),
            metallic=0.25,
            rough=(0.28, 0.55),
            bump=0.2,
            noise_scale=16.0,
            wave_scale=9.0,
            grime=(0.2, 0.04, 0.03),
        ),
        "wool": M(
            "wool",
            base=(0.52, 0.16, 0.10),
            rough=(0.72, 0.95),
            bump=0.55,
            noise_scale=18.0,
            wave_scale=7.0,
            grime=(0.2, 0.06, 0.04),
            sheen=0.45,
        ),
        "wool_b": M(
            "wool_b",
            base=(0.62, 0.38, 0.16),
            rough=(0.7, 0.95),
            bump=0.5,
            noise_scale=16.0,
            wave_scale=6.5,
            grime=(0.28, 0.14, 0.05),
            sheen=0.4,
        ),
        "scarf": M(
            "scarf",
            base=(0.48, 0.14, 0.16),
            rough=(0.68, 0.94),
            bump=0.48,
            noise_scale=14.0,
            wave_scale=5.0,
            grime=(0.16, 0.04, 0.05),
            sheen=0.5,
        ),
        "teal": M(
            "teal",
            base=(0.06, 0.34, 0.38),
            rough=(0.55, 0.86),
            bump=0.4,
            noise_scale=12.0,
            wave_scale=8.0,
            grime=(0.02, 0.1, 0.12),
            sheen=0.35,
        ),
        "cloth": M(
            "cloth",
            base=(0.82, 0.78, 0.68),
            rough=(0.62, 0.9),
            bump=0.35,
            noise_scale=15.0,
            wave_scale=9.0,
            grime=(0.45, 0.4, 0.32),
            sheen=0.35,
        ),
        "leather": M(
            "leather",
            base=(0.16, 0.07, 0.04),
            rough=(0.4, 0.72),
            bump=0.42,
            noise_scale=11.0,
            wave_scale=6.0,
            grime=(0.04, 0.02, 0.015),
            sheen=0.3,
        ),
        "paper": M(
            "paper",
            base=(0.74, 0.68, 0.52),
            rough=(0.55, 0.85),
            bump=0.22,
            noise_scale=20.0,
            wave_scale=40.0,
            grime=(0.4, 0.34, 0.22),
        ),
        "glass": M(
            "glass",
            base=(0.72, 0.86, 0.90),
            metallic=0.0,
            rough=(0.04, 0.22),
            bump=0.1,
            noise_scale=36.0,
            wave_scale=18.0,
            grime=(0.45, 0.55, 0.58),
            grime_amt=0.22,
            transmission=0.86,
            emission=(0.55, 0.75, 0.82),
            emission_strength=0.08,
            ior=1.45,
        ),
        "cyan": M(
            "cyan",
            base=(0.25, 0.85, 0.95),
            metallic=0.0,
            rough=(0.08, 0.28),
            bump=0.12,
            noise_scale=8.0,
            wave_scale=5.0,
            wave="RINGS",
            grime=(0.05, 0.35, 0.45),
            grime_amt=0.18,
            emission=(0.25, 0.9, 1.0),
            emission_strength=4.2,
            transmission=0.35,
        ),
        "amber": M(
            "amber",
            base=(1.0, 0.48, 0.08),
            rough=(0.12, 0.35),
            bump=0.14,
            noise_scale=7.0,
            wave_scale=4.0,
            wave="RINGS",
            grime=(0.45, 0.12, 0.02),
            grime_amt=0.2,
            emission=(1.0, 0.42, 0.05),
            emission_strength=7.5,
            transmission=0.25,
        ),
        "magma": M(
            "magma",
            base=(1.0, 0.32, 0.04),
            rough=(0.2, 0.5),
            bump=0.3,
            noise_scale=6.0,
            wave_scale=3.5,
            grime=(0.25, 0.05, 0.01),
            grime_amt=0.35,
            emission=(1.0, 0.28, 0.02),
            emission_strength=9.0,
        ),
        "red": M(
            "red",
            base=(0.75, 0.02, 0.03),
            metallic=0.15,
            rough=(0.18, 0.4),
            bump=0.16,
            noise_scale=18.0,
            wave_scale=12.0,
            grime=(0.2, 0.0, 0.0),
            grime_amt=0.2,
            emission=(0.9, 0.02, 0.03),
            emission_strength=3.2,
        ),
        "magenta": M(
            "magenta",
            base=(0.85, 0.12, 0.55),
            rough=(0.15, 0.4),
            bump=0.1,
            noise_scale=10.0,
            wave_scale=22.0,
            grime=(0.3, 0.02, 0.12),
            grime_amt=0.15,
            emission=(0.95, 0.1, 0.55),
            emission_strength=6.5,
        ),
        "warm": M(
            "warm",
            base=(1.0, 0.55, 0.18),
            rough=(0.15, 0.4),
            bump=0.1,
            noise_scale=10.0,
            wave_scale=20.0,
            grime=(0.4, 0.16, 0.04),
            grime_amt=0.15,
            emission=(1.0, 0.48, 0.12),
            emission_strength=5.5,
        ),
        "hazard": M(
            "hazard",
            base=(0.9, 0.68, 0.05),
            rough=(0.3, 0.55),
            bump=0.22,
            noise_scale=20.0,
            wave_scale=6.0,
            grime=(0.35, 0.22, 0.02),
        ),
        "black": M(
            "black",
            base=(0.015, 0.015, 0.016),
            rough=(0.4, 0.7),
            bump=0.2,
            noise_scale=18.0,
            wave_scale=10.0,
            grime=(0.0, 0.0, 0.0),
            grime_amt=0.2,
        ),
        "screen": M(
            "screen",
            base=(0.15, 0.75, 0.85),
            rough=(0.08, 0.25),
            bump=0.06,
            noise_scale=30.0,
            wave_scale=48.0,
            grime=(0.02, 0.2, 0.28),
            grime_amt=0.15,
            emission=(0.25, 0.85, 1.0),
            emission_strength=4.2,
        ),
        "trace": M(
            "trace",
            base=(0.4, 1.0, 0.7),
            rough=(0.1, 0.3),
            bump=0.05,
            noise_scale=12.0,
            wave_scale=8.0,
            grime=(0.1, 0.4, 0.2),
            grime_amt=0.1,
            emission=(0.35, 1.0, 0.65),
            emission_strength=5.0,
        ),
        "white": M(
            "white",
            base=(0.84, 0.84, 0.80),
            rough=(0.4, 0.7),
            bump=0.18,
            noise_scale=14.0,
            wave_scale=10.0,
            grime=(0.5, 0.48, 0.42),
            grime_amt=0.25,
        ),
    }


def plants(kit, p, origin, count, spread, seed):
    for i in range(count):
        ang = i * 2.399 + seed
        rad_v = spread * (0.25 + (i % 5) * 0.14)
        ox = math.cos(ang) * rad_v
        oy = math.sin(ang) * rad_v * 0.75
        tilt = 0.55 + (i % 4) * 0.12
        yaw = ang
        length = 0.11 + (i % 3) * 0.025
        mat = p["leaf"] if i % 2 == 0 else p["leaf_d"]
        kit.leaf(
            "leaf_%d_%d" % (seed, i),
            (origin[0] + ox, origin[1] + oy, origin[2] + (i % 3) * 0.012),
            (length * 0.42, length, length * 0.08),
            mat,
            (tilt, (i % 3) * 0.08, yaw),
        )


def coil(kit, name, origin, radius, z0, z1, turns, segments, tube, material):
    total = turns * segments
    pts = []
    for i in range(total + 1):
        t = i / float(total)
        ang = t * turns * math.tau
        z = z0 + (z1 - z0) * t
        rad_v = radius * (1.0 - 0.22 * t)
        pts.append(
            Vector(
                (
                    origin[0] + math.cos(ang) * rad_v,
                    origin[1] + math.sin(ang) * rad_v,
                    origin[2] + z,
                )
            )
        )
    for i in range(total):
        start = pts[i]
        end = pts[i + 1]
        mid = (start + end) * 0.5
        delta = end - start
        kit.cyl(
            "%s_%d" % (name, i),
            mid,
            tube,
            max(delta.length * 1.15, tube * 2),
            material,
            rot=track_z(delta),
            verts=7,
        )


def rivet_ring(kit, name, z, radius, count, material, head=0.018):
    for i in range(count):
        ang = i * math.tau / count
        direction = Vector((math.cos(ang), math.sin(ang), 0.0))
        loc = direction * radius + Vector((0.0, 0.0, z))
        kit.cyl(
            "%s_%d" % (name, i),
            loc,
            head,
            head * 0.55,
            material,
            rot=track_z(direction),
            verts=6,
            smooth=True,
        )


def gauge(kit, p, name, loc, rot, radius):
    kit.cyl(name + "_bezel", loc, radius, radius * 0.28, p["brass"], rot=rot, verts=16, bevel=0.002)
    normal = Euler(rot).to_quaternion() @ Vector((0.0, 0.0, 1.0))
    face = Vector(loc) + normal * (radius * 0.16)
    kit.cyl(name + "_face", face, radius * 0.78, radius * 0.08, p["white"], rot=rot, verts=16)
    needle = face + normal * (radius * 0.07)
    kit.cube(
        name + "_needle",
        needle,
        (radius * 1.05, radius * 0.08, radius * 0.06),
        p["red"],
        rot=rot,
    )


def turned_leg(kit, name, xy, z0, z1, wood, brass):
    height = z1 - z0
    x, y = xy
    kit.cyl(name + "_foot", (x, y, z0 + 0.035), 0.055, 0.07, brass, verts=12, bevel=0.003)
    kit.cyl(name + "_neck", (x, y, z0 + 0.10), 0.026, 0.08, wood, verts=12)
    kit.cyl(name + "_bulb", (x, y, z0 + 0.18), 0.048, 0.09, wood, verts=14)
    kit.cyl(name + "_shaft", (x, y, z0 + height * 0.52), 0.03, height * 0.42, wood, verts=12)
    kit.cyl(name + "_collar", (x, y, z1 - 0.07), 0.046, 0.08, wood, verts=12)
    kit.torus(name + "_ring", (x, y, z0 + 0.18), 0.05, 0.008, brass, maj_seg=14, min_seg=6)


def build_food(kit):
    p = palette(kit)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cube(
                "post_%d_%d" % (ix, iy),
                (ix * 0.40, iy * 0.26, 0.24),
                (0.055, 0.055, 0.48),
                p["oak_dark"],
                bevel=0.006,
            )
            kit.cube(
                "shoe_%d_%d" % (ix, iy),
                (ix * 0.40, iy * 0.26, 0.03),
                (0.09, 0.09, 0.055),
                p["brass"],
                bevel=0.004,
            )
    kit.cube("floor", (0, 0, 0.045), (0.80, 0.50, 0.05), p["oak"], bevel=0.004)
    for side, y in (("f", -0.28), ("b", 0.28)):
        for i, z in enumerate((0.14, 0.26, 0.38)):
            kit.cube("slx_%s_%d" % (side, i), (0, y, z), (0.74, 0.03, 0.065), p["oak"], bevel=0.003)
    for side, x in (("l", -0.42), ("r", 0.42)):
        for i, z in enumerate((0.14, 0.26, 0.38)):
            kit.cube("sly_%s_%d" % (side, i), (x, 0, z), (0.03, 0.48, 0.065), p["oak"], bevel=0.003)
    kit.cube("strap", (0, 0, 0.20), (0.86, 0.025, 0.035), p["brass"], bevel=0.002)
    kit.cube("strap2", (0, 0, 0.20), (0.025, 0.58, 0.035), p["brass"], bevel=0.002)
    loaves = (
        ((-0.12, 0.02, 0.50), (1.55, 0.95, 0.78), (0.15, 0.2, 0.4)),
        ((0.16, -0.04, 0.52), (1.35, 0.85, 0.72), (-0.2, 0.35, 1.1)),
        ((0.02, 0.08, 0.60), (1.2, 0.8, 0.7), (0.4, -0.15, 0.6)),
    )
    for i, (loc, scale, rot) in enumerate(loaves):
        kit.uv("loaf_%d" % i, loc, 0.11, p["bread"], scale=scale, rot=rot, seg=12, ring=8)
        kit.cube(
            "score_%d" % i,
            (loc[0], loc[1], loc[2] + 0.07),
            (0.14, 0.012, 0.012),
            p["crust"],
            rot=(rot[0], rot[1], rot[2]),
        )
    tins = (
        ((-0.22, -0.08, 0.50), p["tin_a"], (0.4, 0.1, 0.2)),
        ((0.26, 0.10, 0.48), p["tin_b"], (1.2, 0.3, -0.4)),
        ((-0.02, -0.14, 0.46), p["steel"], (0.9, -0.4, 0.5)),
        ((0.08, 0.16, 0.56), p["brass"], (0.2, 0.8, 1.4)),
    )
    for i, (loc, label, rot) in enumerate(tins):
        kit.cyl("tin_%d" % i, loc, 0.055, 0.11, p["steel"], rot=rot, verts=14, bevel=0.003)
        kit.cyl("lab_%d" % i, (loc[0], loc[1], loc[2]), 0.057, 0.045, label, rot=rot, verts=14)
    plants(kit, p, (0.0, -0.02, 0.58), 9, 0.16, 1.0)
    plants(kit, p, (0.05, -0.30, 0.36), 4, 0.08, 2.4)


def build_water(kit):
    p = palette(kit)
    kit.uv("body", (0, 0, 0.42), 0.32, p["glass"], scale=(1.0, 0.92, 1.05), seg=24, ring=16)
    kit.uv("water", (0, 0, 0.38), 0.26, p["cyan"], scale=(1.0, 0.9, 0.85), seg=20, ring=12)
    kit.cyl("boot", (0, 0, 0.08), 0.24, 0.14, p["brass"], verts=24, bevel=0.006)
    kit.cyl("collar", (0, 0, 0.74), 0.16, 0.08, p["brass"], verts=20, bevel=0.004)
    kit.cyl("neck", (0, 0, 0.88), 0.07, 0.22, p["brass_b"], verts=16)
    kit.cyl("cap", (0, 0, 1.02), 0.09, 0.08, p["brass"], verts=16, bevel=0.003)
    kit.torus("wheel", (0, 0, 1.10), 0.09, 0.016, p["brass_b"], maj_seg=18, min_seg=6)
    kit.torus("band", (0, 0, 0.40), 0.33, 0.018, p["brass"], maj_seg=28, min_seg=6)
    rivet_ring(kit, "riv", 0.40, 0.345, 10, p["brass_b"], 0.016)
    for i in range(4):
        ang = i * math.tau / 4 + 0.4
        kit.cube(
            "rib_%d" % i,
            (math.cos(ang) * 0.30, math.sin(ang) * 0.28, 0.42),
            (0.025, 0.025, 0.52),
            p["brass"],
            rot=(0, 0, ang),
            bevel=0.002,
        )
    kit.torus("handle", (0.0, -0.30, 0.62), 0.11, 0.014, p["brass_b"], rot=rad(0, 80, 0), maj_seg=18, min_seg=6)
    gauge(kit, p, "g", (0.30, -0.12, 0.48), rad(0, 78, 12), 0.07)
    kit.cyl("valve", (0.18, -0.22, 0.22), 0.03, 0.12, p["brass"], rot=rad(80, 0, 30), verts=10)


def build_heat(kit):
    p = palette(kit)
    kit.cyl("bowl", (0, 0, 0.22), 0.36, 0.28, p["iron"], verts=28, bevel=0.01)
    kit.cyl("belly", (0, 0, 0.30), 0.30, 0.16, p["iron"], verts=24, bevel=0.006)
    kit.torus("rim", (0, 0, 0.36), 0.34, 0.028, p["iron"], maj_seg=28, min_seg=8)
    kit.cyl("coal", (0, 0, 0.30), 0.24, 0.08, p["magma"], verts=20)
    kit.uv("ember", (0.06, -0.04, 0.36), 0.07, p["amber"], seg=10, ring=6)
    kit.uv("ember2", (-0.08, 0.05, 0.35), 0.05, p["magma"], seg=8, ring=6)
    coil(kit, "coil", (0, 0, 0), 0.15, 0.40, 0.82, 4, 8, 0.016, p["amber"])
    kit.cyl("core", (0, 0, 0.58), 0.04, 0.36, p["brass"], verts=10)
    for i in range(10):
        ang = i * math.tau / 10
        mat = p["brass"] if i % 2 == 0 else p["amber"]
        depth = 0.045 if i % 2 == 0 else 0.03
        kit.cube(
            "vent_%d" % i,
            (math.cos(ang) * 0.345, math.sin(ang) * 0.345, 0.24),
            (0.055, depth, 0.10),
            mat,
            rot=(0, 0, ang),
            bevel=0.002,
        )
    for i in range(3):
        ang = i * math.tau / 3 + 0.4
        kit.cube(
            "leg_%d" % i,
            (math.cos(ang) * 0.24, math.sin(ang) * 0.24, 0.045),
            (0.06, 0.08, 0.09),
            p["iron"],
            rot=(0.15, 0, ang),
            bevel=0.004,
        )
    kit.cyl("foot", (0, 0, 0.02), 0.16, 0.03, p["steel_dark"], verts=16)


def build_medicine(kit):
    p = palette(kit)
    kit.cube("case", (0, 0, 0.16), (0.78, 0.34, 0.30), p["enamel"], bevel=0.012)
    kit.cube("lid", (0, 0, 0.34), (0.80, 0.36, 0.08), p["steel"], bevel=0.008)
    kit.cube("cross_a", (0, -0.185, 0.36), (0.28, 0.02, 0.07), p["red"])
    kit.cube("cross_b", (0, -0.185, 0.36), (0.08, 0.02, 0.22), p["red"])
    kit.cube("cross_top_a", (0, 0, 0.395), (0.26, 0.10, 0.025), p["red"])
    kit.cube("cross_top_b", (0, 0, 0.395), (0.08, 0.26, 0.025), p["red"])
    kit.cube("handle_l", (-0.12, 0, 0.45), (0.03, 0.03, 0.08), p["chrome"])
    kit.cube("handle_r", (0.12, 0, 0.45), (0.03, 0.03, 0.08), p["chrome"])
    kit.cube("handle", (0, 0, 0.49), (0.28, 0.028, 0.028), p["chrome"], bevel=0.003)
    for i, x in enumerate((-0.22, 0.22)):
        kit.cube("latch_%d" % i, (x, -0.185, 0.22), (0.10, 0.03, 0.055), p["chrome"], bevel=0.003)
        kit.cube("hinge_%d" % i, (x, 0.185, 0.32), (0.08, 0.025, 0.04), p["chrome"], bevel=0.002)
    kit.cube("stripe", (0, -0.175, 0.10), (0.70, 0.012, 0.025), p["red"])
    kit.cube("tray", (0.58, 0.0, 0.025), (0.22, 0.36, 0.04), p["steel_dark"], bevel=0.003)
    liquids = (p["cyan"], p["amber"], p["red"])
    for i, mat in enumerate(liquids):
        y = -0.10 + i * 0.10
        kit.cyl("amp_%d" % i, (0.58, y, 0.16), 0.028, 0.22, p["glass"], verts=12)
        kit.cyl("liq_%d" % i, (0.58, y, 0.13), 0.02, 0.14, mat, verts=12)
        kit.cyl("cork_%d" % i, (0.58, y, 0.28), 0.032, 0.035, p["brass"], verts=12)


def build_parts(kit):
    p = palette(kit)
    gear = kit.gear("cog", (-0.02, 0.02, 0.42), 0.34, 0.07, 12, 0.075, p["brass"], rot=rad(78, 8, 12), bevel=0.003)
    kit.cyl("hub", gear.location, 0.08, 0.09, p["brass_b"], rot=rad(78, 8, 12), verts=14)
    kit.cyl("bore", gear.location, 0.035, 0.11, p["steel_dark"], rot=rad(78, 8, 12), verts=12)
    small = kit.gear(
        "pinion",
        (0.40, -0.02, 0.24),
        0.16,
        0.05,
        10,
        0.04,
        p["steel"],
        rot=rad(74, -6, 28),
        bevel=0.002,
    )
    kit.cyl("phub", small.location, 0.04, 0.07, p["steel_dark"], rot=rad(74, -6, 28), verts=10)
    kit.cube("handle", (0.05, -0.34, 0.035), (0.62, 0.055, 0.035), p["steel"], bevel=0.004)
    kit.cube("head", (-0.32, -0.34, 0.045), (0.16, 0.16, 0.04), p["chrome"], bevel=0.003)
    kit.cube("jaw_a", (-0.46, -0.29, 0.045), (0.16, 0.035, 0.032), p["steel"])
    kit.cube("jaw_b", (-0.46, -0.39, 0.045), (0.16, 0.035, 0.032), p["steel"])
    kit.cube("plate", (0.22, 0.30, 0.025), (0.36, 0.24, 0.04), p["steel_dark"], bevel=0.004)
    for i in range(4):
        x = 0.12 + (i % 2) * 0.18
        y = 0.24 + (i // 2) * 0.12
        kit.cyl("bolt_%d" % i, (x, y, 0.09), 0.028, 0.12, p["steel"], verts=10)
        kit.cyl("hex_%d" % i, (x, y, 0.15), 0.045, 0.035, p["brass"], verts=6, bevel=0.002)
    for i, xy in enumerate(((-0.16, 0.22), (0.36, 0.40), (0.36, 0.20))):
        kit.uv("riv_%d" % i, (xy[0], xy[1], 0.05), 0.018, p["brass_b"], seg=8, ring=5)


def build_morale(kit):
    p = palette(kit)
    kit.cyl("base", (0, 0, 0.035), 0.16, 0.07, p["brass"], verts=20, bevel=0.004)
    kit.cyl("font", (0, 0, 0.12), 0.07, 0.10, p["brass_b"], verts=14)
    kit.cyl("glass", (0, 0, 0.40), 0.11, 0.40, p["glass"], verts=20)
    kit.uv("flame", (0, 0, 0.40), 0.045, p["amber"], scale=(1, 1, 1.6), seg=10, ring=8)
    kit.uv("core", (0, 0, 0.43), 0.02, p["warm"], scale=(1, 1, 1.8), seg=8, ring=6)
    kit.cyl("chimney", (0, 0, 0.66), 0.055, 0.14, p["brass"], verts=14)
    kit.cone("cap", (0, 0, 0.80), 0.13, 0.02, 0.12, p["brass"], verts=16)
    kit.uv("finial", (0, 0, 0.88), 0.025, p["brass_b"], seg=8, ring=6)
    for i in range(6):
        ang = i * math.tau / 6
        kit.cube(
            "bar_%d" % i,
            (math.cos(ang) * 0.125, math.sin(ang) * 0.125, 0.40),
            (0.016, 0.016, 0.46),
            p["brass_b"],
        )
    kit.torus("ring_b", (0, 0, 0.18), 0.13, 0.012, p["brass"], maj_seg=20, min_seg=6)
    kit.torus("ring_t", (0, 0, 0.60), 0.13, 0.012, p["brass"], maj_seg=20, min_seg=6)
    kit.torus("ornament", (0, 0, 0.18), 0.055, 0.01, p["brass_b"], maj_seg=14, min_seg=6)
    kit.cube("bail_l", (-0.07, 0, 0.90), (0.014, 0.014, 0.10), p["brass"])
    kit.cube("bail_r", (0.07, 0, 0.90), (0.014, 0.014, 0.10), p["brass"])
    kit.cube("bail", (0, 0, 0.95), (0.16, 0.014, 0.014), p["brass_b"])
    for i, z in enumerate((0.02, 0.045, 0.068)):
        kit.cube(
            "scarf_%d" % i,
            (0.40, 0.02 + i * 0.01, z),
            (0.32, 0.16, 0.022),
            p["scarf"],
            rot=(0.0, 0.0, 0.12 * (i - 1)),
            bevel=0.002,
        )
    kit.cube("cover", (-0.38, -0.02, 0.025), (0.26, 0.18, 0.04), p["leather"], bevel=0.003)
    kit.cube("pages", (-0.38, -0.02, 0.055), (0.23, 0.155, 0.022), p["paper"], bevel=0.001)
    kit.cube("mark", (-0.28, -0.02, 0.04), (0.012, 0.12, 0.05), p["wool"])


def build_order(kit):
    p = palette(kit)
    shield = [
        (0.00, 0.00),
        (0.38, 0.08),
        (0.58, 0.40),
        (0.54, 0.92),
        (0.20, 1.16),
        (0.00, 1.26),
        (-0.20, 1.16),
        (-0.54, 0.92),
        (-0.58, 0.40),
        (-0.38, 0.08),
    ]
    kit.profile_xz("rim", [(x * 0.70, z * 0.78) for x, z in shield], 0.055, p["brass"], bevel=0.004)
    kit.profile_xz(
        "face",
        [(x * 0.60, z * 0.68 + 0.04) for x, z in shield],
        0.04,
        p["gun"],
        loc=(0, -0.02, 0),
        bevel=0.003,
    )
    kit.star("star", (0, -0.055, 0.58), 0.16, 0.07, 6, 0.02, p["brass_b"])
    kit.uv("gem", (0, -0.075, 0.58), 0.045, p["amber"], seg=12, ring=8)
    kit.cube("pillar", (0, -0.06, 0.52), (0.03, 0.012, 0.28), p["brass"])
    kit.cube("bar", (0, -0.06, 0.66), (0.20, 0.012, 0.028), p["brass"])
    shaft_rot = rad(12, 62, 0)
    shaft_center = Vector((0.0, -0.09, 0.46))
    shaft_len = 0.92
    shaft_axis = Euler(shaft_rot).to_quaternion() @ Vector((0.0, 0.0, 1.0))
    kit.cyl("baton", shaft_center, 0.03, shaft_len, p["gun"], rot=shaft_rot, verts=14, bevel=0.002)
    kit.uv("pommel", shaft_center - shaft_axis * (shaft_len * 0.5), 0.048, p["brass"], seg=10, ring=6)
    kit.uv("tip", shaft_center + shaft_axis * (shaft_len * 0.5), 0.04, p["brass_b"], seg=10, ring=6)
    kit.torus(
        "collar",
        shaft_center + shaft_axis * 0.18,
        0.042,
        0.009,
        p["brass"],
        rot=shaft_rot,
        maj_seg=14,
        min_seg=6,
    )
    kit.cube("ribbon", (0, 0.01, 0.06), (0.28, 0.03, 0.07), p["wool"], bevel=0.002)


def build_reactor(kit):
    p = palette(kit)
    kit.cyl("plinth", (0, 0, 0.04), 0.34, 0.08, p["steel_dark"], verts=24, bevel=0.006)
    kit.cyl("pedestal", (0, 0, 0.12), 0.18, 0.10, p["iron"], verts=18, bevel=0.004)
    kit.cyl("glass", (0, 0, 0.58), 0.16, 0.78, p["glass"], verts=24)
    kit.cyl("plasma_a", (0, 0, 0.44), 0.105, 0.34, p["amber"], verts=18)
    kit.cyl("plasma_c", (0, 0, 0.74), 0.105, 0.30, p["cyan"], verts=18)
    for i, z in enumerate((0.32, 0.46, 0.60, 0.74)):
        kit.torus("cu_%d" % i, (0, 0, z), 0.20, 0.016, p["copper"], maj_seg=22, min_seg=6)
    for i, z in enumerate((0.24, 0.90)):
        kit.torus("ring_%d" % i, (0, 0, z), 0.26, 0.028, p["steel"], maj_seg=24, min_seg=8)
        rivet_ring(kit, "rr_%d" % i, z, 0.29, 8, p["brass"], 0.014)
    for i in range(4):
        ang = i * math.tau / 4 + math.pi / 4
        kit.cyl(
            "rod_%d" % i,
            (math.cos(ang) * 0.26, math.sin(ang) * 0.26, 0.56),
            0.018,
            0.78,
            p["steel"],
            verts=8,
        )
    kit.cyl("cap", (0, 0, 1.02), 0.20, 0.08, p["brass"], verts=20, bevel=0.004)
    kit.uv("electrode", (0, 0, 1.10), 0.045, p["amber"], seg=10, ring=6)
    kit.cyl("bus", (0.32, 0, 0.16), 0.03, 0.22, p["copper"], rot=rad(0, 90, 0), verts=10)
    kit.cube("lug", (0.42, 0, 0.16), (0.08, 0.08, 0.08), p["brass"], bevel=0.003)


def build_council(kit):
    p = palette(kit)
    kit.cube("top", (0, 0, 0.76), (1.35, 0.70, 0.07), p["walnut"], bevel=0.008)
    kit.cube("inlay", (0, 0, 0.80), (1.15, 0.50, 0.008), p["leather"])
    kit.cube("edge", (0, -0.34, 0.76), (1.35, 0.025, 0.045), p["brass"])
    kit.cube("apron_f", (0, -0.30, 0.66), (1.22, 0.045, 0.10), p["oak_dark"], bevel=0.003)
    kit.cube("apron_b", (0, 0.30, 0.66), (1.22, 0.045, 0.10), p["oak_dark"], bevel=0.003)
    kit.cube("apron_l", (-0.64, 0, 0.66), (0.045, 0.58, 0.10), p["oak_dark"])
    kit.cube("apron_r", (0.64, 0, 0.66), (0.045, 0.58, 0.10), p["oak_dark"])
    for ix in (-1, 1):
        for iy in (-1, 1):
            turned_leg(kit, "leg_%d_%d" % (ix, iy), (ix * 0.55, iy * 0.26), 0.0, 0.72, p["walnut"], p["brass"])
    kit.cube("stretcher", (0, 0, 0.16), (1.05, 0.04, 0.04), p["walnut"], bevel=0.002)
    for i, x in enumerate((-0.28, 0.36)):
        kit.cyl("cs_base_%d" % i, (x, -0.08, 0.82), 0.055, 0.025, p["brass"], verts=12)
        kit.cyl("cs_stem_%d" % i, (x, -0.08, 0.96), 0.016, 0.24, p["brass_b"], verts=10)
        kit.cyl("cs_cup_%d" % i, (x, -0.08, 1.09), 0.03, 0.04, p["brass"], verts=12)
        kit.cone("cs_flame_%d" % i, (x, -0.08, 1.16), 0.02, 0.003, 0.08, p["amber"], verts=8)
    kit.cube("blotter", (0.05, 0.06, 0.805), (0.42, 0.28, 0.008), p["paper"])
    for side, x, facing in (("L", -0.92, 1), ("R", 0.92, -1)):
        kit.cube("seat_%s" % side, (x, 0.0, 0.46), (0.40, 0.40, 0.06), p["leather"], bevel=0.006)
        kit.cube(
            "back_%s" % side,
            (x + facing * 0.16, 0.0, 0.74),
            (0.055, 0.38, 0.42),
            p["leather"],
            bevel=0.005,
        )
        kit.cube("tack_%s" % side, (x + facing * 0.16, 0.0, 0.92), (0.02, 0.28, 0.018), p["brass"])
        for dx in (-0.14, 0.14):
            for dy in (-0.14, 0.14):
                kit.cyl(
                    "ch_%s_%d_%d" % (side, dx > 0, dy > 0),
                    (x + dx, dy, 0.22),
                    0.022,
                    0.42,
                    p["walnut"],
                    verts=8,
                )


def build_security(kit):
    p = palette(kit)
    kit.cube("desk", (0, 0, 0.36), (1.30, 0.62, 0.70), p["gun"], bevel=0.012)
    kit.cube("fascia", (0, -0.32, 0.40), (1.22, 0.04, 0.52), p["steel_dark"], bevel=0.005)
    kit.cube("vent", (0, -0.345, 0.22), (0.7, 0.012, 0.08), p["iron"])
    for i in range(7):
        kit.cube("slot_%d" % i, (-0.28 + i * 0.09, -0.352, 0.22), (0.035, 0.008, 0.055), p["cyan"])
    kit.cube("slope", (0, -0.02, 0.78), (1.20, 0.50, 0.045), p["steel_dark"], rot=rad(-18, 0, 0), bevel=0.004)
    heights = (0.30, 0.38, 0.30)
    for i, x in enumerate((-0.38, 0.0, 0.38)):
        h = heights[i]
        z = 0.98
        rot = rad(-16, 0, 0)
        kit.cube("bezel_%d" % i, (x, -0.10, z), (0.32, 0.06, h), p["iron"], rot=rot, bevel=0.004)
        kit.cube("crt_%d" % i, (x, -0.145, z + 0.01), (0.24, 0.02, h * 0.72), p["screen"], rot=rot)
        kit.cube("scan_%d" % i, (x, -0.158, z + 0.01), (0.20, 0.008, 0.012), p["trace"], rot=rot)
        kit.cyl("neck_%d" % i, (x, 0.02, 0.80), 0.03, 0.08, p["steel"], verts=8)
    for i in range(6):
        x = -0.34 + i * 0.08
        tilt = 28 if i % 2 == 0 else -32
        kit.cyl("sw_%d" % i, (x, -0.30, 0.74), 0.016, 0.02, p["steel"], verts=8)
        kit.cube("lever_%d" % i, (x, -0.30, 0.78), (0.012, 0.012, 0.05), p["brass"], rot=rad(tilt, 0, 0))
    kit.cyl("beacon_pole", (0.52, 0.12, 0.92), 0.02, 0.22, p["steel"], verts=8)
    kit.uv("beacon", (0.52, 0.12, 1.08), 0.055, p["red"], seg=12, ring=8)
    kit.cyl("beacon_cap", (0.52, 0.12, 1.15), 0.03, 0.025, p["chrome"], verts=10)
    kit.cube("lamp", (-0.55, 0.16, 0.78), (0.08, 0.05, 0.04), p["amber"])


def build_medbed(kit):
    p = palette(kit)
    kit.cube("deck", (0, 0, 0.42), (0.70, 1.70, 0.05), p["steel"], bevel=0.005)
    kit.cube("mattress", (0, 0, 0.50), (0.64, 1.60, 0.10), p["white"], bevel=0.008)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cyl(
                "leg_%d_%d" % (ix, iy),
                (ix * 0.28, iy * 0.74, 0.18),
                0.028,
                0.36,
                p["steel_dark"],
                verts=10,
            )
            kit.uv("caster_%d_%d" % (ix, iy), (ix * 0.28, iy * 0.74, 0.03), 0.03, p["iron"], seg=8, ring=5)
    kit.cube("rail_l", (-0.34, 0.05, 0.60), (0.025, 1.35, 0.08), p["chrome"], bevel=0.002)
    kit.cube("rail_r", (0.34, 0.05, 0.60), (0.025, 1.35, 0.08), p["chrome"], bevel=0.002)
    kit.cube("head", (0, -0.84, 0.78), (0.68, 0.04, 0.55), p["steel"], bevel=0.004)
    kit.cube("foot", (0, 0.84, 0.62), (0.68, 0.04, 0.28), p["steel_dark"], bevel=0.003)
    kit.uv("pillow", (0, -0.58, 0.60), 0.13, p["cloth"], scale=(1.8, 1.05, 0.5), rot=rad(0, 0, 8), seg=12, ring=8)
    kit.cube("blanket", (0, 0.28, 0.58), (0.60, 0.78, 0.055), p["teal"], bevel=0.005)
    kit.cube("fold", (0, -0.08, 0.62), (0.60, 0.14, 0.04), p["teal"], bevel=0.003)
    kit.cube("drape", (0.30, 0.45, 0.50), (0.06, 0.36, 0.16), p["teal"])
    kit.cyl("iv", (0.48, -0.62, 0.85), 0.018, 1.35, p["chrome"], verts=8)
    kit.cube("iv_arm", (0.32, -0.62, 1.50), (0.32, 0.02, 0.02), p["chrome"])
    kit.uv("bag", (0.20, -0.62, 1.28), 0.055, p["cyan"], scale=(0.7, 0.45, 1.25), seg=10, ring=8)
    kit.cyl("tube", (0.20, -0.62, 0.95), 0.008, 0.55, p["glass"], verts=6)
    kit.cube("mon_arm", (0.42, -0.35, 0.85), (0.04, 0.28, 0.03), p["steel"])
    kit.cube("mon", (0.42, -0.18, 0.98), (0.06, 0.28, 0.22), p["iron"], bevel=0.003)
    kit.cube("mon_scr", (0.39, -0.18, 0.98), (0.015, 0.22, 0.15), p["screen"])
    kit.cube("mon_tr", (0.385, -0.18, 1.00), (0.012, 0.16, 0.012), p["trace"])


def build_hydro(kit):
    p = palette(kit)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cube(
                "post_%d_%d" % (ix, iy),
                (ix * 0.46, iy * 0.18, 0.70),
                (0.04, 0.04, 1.40),
                p["steel_dark"],
            )
    kit.cube("foot", (0, 0, 0.025), (1.02, 0.46, 0.04), p["steel"], bevel=0.003)
    for i, z in enumerate((0.32, 0.72, 1.12)):
        kit.cube("shelf_%d" % i, (0, 0, z), (1.00, 0.42, 0.03), p["steel"], bevel=0.003)
        kit.cube("tray_%d" % i, (0, 0, z + 0.06), (0.88, 0.30, 0.08), p["iron"], bevel=0.004)
        kit.cube("media_%d" % i, (0, 0, z + 0.10), (0.80, 0.24, 0.025), p["oak_dark"])
        kit.cyl(
            "mag_%d" % i,
            (0, 0.10, z - 0.045),
            0.016,
            0.86,
            p["magenta"],
            rot=rad(0, 90, 0),
            verts=8,
        )
        kit.cyl(
            "warm_%d" % i,
            (0, -0.10, z - 0.045),
            0.016,
            0.86,
            p["warm"],
            rot=rad(0, 90, 0),
            verts=8,
        )
        plants(kit, p, (0.0, 0.0, z + 0.16), 7, 0.18, i + 3)
        for t in range(2):
            kit.uv(
                "fruit_%d_%d" % (i, t),
                (-0.12 + t * 0.24, -0.04, z + 0.15),
                0.035,
                p["leaf"] if t == 0 else p["tin_b"],
                seg=8,
                ring=6,
            )


def build_watertank(kit):
    p = palette(kit)
    kit.cyl("glass", (0, 0, 0.72), 0.34, 1.15, p["glass"], verts=28)
    kit.cyl("water", (0, 0, 0.62), 0.30, 0.88, p["cyan"], verts=24)
    kit.cyl("cap_b", (0, 0, 0.08), 0.40, 0.14, p["steel_dark"], verts=24, bevel=0.006)
    kit.cyl("cap_t", (0, 0, 1.34), 0.38, 0.10, p["steel"], verts=24, bevel=0.005)
    for i, z in enumerate((0.28, 0.72, 1.12)):
        kit.torus("band_%d" % i, (0, 0, z), 0.345, 0.02, p["steel"], maj_seg=28, min_seg=6)
        rivet_ring(kit, "riv_%d" % i, z, 0.37, 8, p["brass"], 0.015)
    kit.cyl("outlet", (0.40, 0, 0.36), 0.05, 0.16, p["brass"], rot=rad(0, 90, 0), verts=12)
    kit.cyl("riser", (0.50, 0, 0.62), 0.035, 0.48, p["brass"], verts=12)
    kit.torus("valve", (0.50, -0.02, 0.92), 0.07, 0.014, p["brass_b"], rot=rad(90, 0, 0), maj_seg=16, min_seg=6)
    kit.cube("lever", (0.50, -0.10, 0.92), (0.02, 0.12, 0.02), p["steel"])
    gauge(kit, p, "pg", (0.36, -0.14, 0.95), rad(0, 80, 8), 0.07)
    kit.cyl("hatch", (0, 0, 1.44), 0.10, 0.06, p["brass"], verts=14, bevel=0.003)
    kit.uv("knob", (0, 0, 1.49), 0.035, p["brass_b"], seg=8, ring=6)


def build_cargo(kit):
    p = palette(kit)
    kit.cube("timber", (0, 0, 0.32), (0.95, 0.62, 0.58), p["oak"], bevel=0.006)
    kit.cube("lid", (0, 0, 0.64), (1.02, 0.70, 0.06), p["oak_dark"], bevel=0.005)
    for ix in (-1, 1):
        for iy in (-1, 1):
            for iz, z in ((-1, 0.08), (1, 0.58)):
                kit.cube(
                    "cap_%d_%d_%d" % (ix, iy, iz),
                    (ix * 0.48, iy * 0.32, z),
                    (0.12, 0.12, 0.08),
                    p["steel_dark"],
                    bevel=0.004,
                )
            kit.cube(
                "up_%d_%d" % (ix, iy),
                (ix * 0.48, iy * 0.32, 0.32),
                (0.045, 0.045, 0.58),
                p["steel"],
                bevel=0.003,
            )
    for i, z in enumerate((0.16, 0.32, 0.48)):
        kit.cube("bandx_%d" % i, (0, 0, z), (1.02, 0.025, 0.035), p["iron"])
    n = 8
    span = 0.90
    width = span / n
    for i in range(n):
        mat = p["hazard"] if i % 2 == 0 else p["black"]
        x = -span / 2 + width / 2 + i * width
        kit.cube("hzf_%d" % i, (x, -0.325, 0.32), (width * 0.96, 0.02, 0.10), mat)
        kit.cube("hzb_%d" % i, (x, 0.325, 0.32), (width * 0.96, 0.02, 0.10), mat)
    for i in range(5):
        mat = p["hazard"] if i % 2 == 0 else p["black"]
        y = -0.24 + i * 0.12
        kit.cube("hzs_%d" % i, (0.50, y, 0.32), (0.02, 0.10, 0.10), mat)
    kit.cube("latch", (0, -0.35, 0.62), (0.16, 0.05, 0.06), p["brass"], bevel=0.003)
    kit.cube("hasp", (0, -0.35, 0.52), (0.06, 0.04, 0.12), p["brass"])
    for i, x in enumerate((-0.30, 0.30)):
        kit.uv("rivlid_%d" % i, (x, -0.35, 0.66), 0.02, p["brass_b"], seg=8, ring=5)


def build_workshop(kit):
    p = palette(kit)
    kit.cube("base", (0, 0, 0.04), (0.95, 0.58, 0.07), p["steel_dark"], bevel=0.006)
    kit.cube("up_a", (-0.08, -0.20, 0.40), (0.07, 0.07, 0.70), p["steel"], bevel=0.004)
    kit.cube("up_b", (-0.08, 0.20, 0.40), (0.07, 0.07, 0.70), p["steel"], bevel=0.004)
    kit.cube("cap_a", (-0.08, -0.20, 0.78), (0.14, 0.12, 0.06), p["brass"], bevel=0.003)
    kit.cube("cap_b", (-0.08, 0.20, 0.78), (0.14, 0.12, 0.06), p["brass"], bevel=0.003)
    kit.cube("brace", (-0.08, 0, 0.22), (0.04, 0.40, 0.04), p["iron"])
    axle_rot = rad(90, 0, 0)
    kit.cyl("axle", (-0.08, 0, 0.70), 0.04, 0.52, p["steel"], rot=axle_rot, verts=14)
    kit.gear(
        "fly",
        (-0.08, 0.0, 0.70),
        0.40,
        0.07,
        14,
        0.08,
        p["brass"],
        rot=rad(90, 0, 6),
        bevel=0.003,
    )
    kit.cyl("boss", (-0.08, 0, 0.70), 0.09, 0.10, p["brass_b"], rot=axle_rot, verts=14)
    kit.gear("pinion", (0.28, -0.16, 0.28), 0.14, 0.045, 9, 0.035, p["steel"], rot=rad(80, 10, 15))
    kit.cube("wrench_h", (0.32, 0.16, 0.08), (0.36, 0.04, 0.028), p["steel"], bevel=0.002)
    kit.cube("wrench_hd", (0.52, 0.16, 0.085), (0.08, 0.09, 0.03), p["chrome"], bevel=0.002)
    kit.cyl("can", (0.34, -0.22, 0.14), 0.06, 0.16, p["iron"], verts=14, bevel=0.004)
    kit.cyl("can_cap", (0.34, -0.22, 0.23), 0.035, 0.03, p["brass"], verts=12)
    kit.cone("spout", (0.34, -0.33, 0.26), 0.028, 0.008, 0.12, p["brass_b"], rot=rad(68, 0, 0), verts=10)
    kit.torus("can_h", (0.34, -0.12, 0.16), 0.045, 0.008, p["steel"], rot=rad(0, 90, 0), maj_seg=14, min_seg=6)


def build_bunk(kit):
    p = palette(kit)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cube(
                "post_%d_%d" % (ix, iy),
                (ix * 0.38, iy * 0.78, 0.85),
                (0.055, 0.055, 1.70),
                p["oak_dark"],
                bevel=0.004,
            )
    for i, y in enumerate((-0.78, 0.78)):
        for k, z in enumerate((0.45, 1.15, 1.55)):
            kit.cube(
                "plank_%d_%d" % (i, k),
                (0, y, z),
                (0.70, 0.035, 0.08),
                p["oak"] if k != 1 else p["walnut"],
                bevel=0.003,
            )
    blankets = (p["wool"], p["wool_b"])
    for i, z in enumerate((0.42, 1.18)):
        kit.cube("rail_%d" % i, (0, 0, z), (0.78, 1.55, 0.035), p["steel"], bevel=0.003)
        kit.cube("matt_%d" % i, (0, 0, z + 0.07), (0.70, 1.42, 0.07), p["cloth"], bevel=0.004)
        kit.uv(
            "pill_%d" % i,
            (0.02 * i, -0.48, z + 0.15),
            0.10,
            p["white"],
            scale=(1.7, 0.85, 0.48),
            rot=rad(8 * i, 0, 12 if i else -8),
            seg=10,
            ring=6,
        )
        kit.cube(
            "blank_%d" % i,
            (0.02, 0.18, z + 0.13),
            (0.68, 0.78, 0.04),
            blankets[i],
            rot=(0, 0, 0.04 if i else -0.03),
            bevel=0.003,
        )
        kit.cube("hang_%d" % i, (0.34, 0.30, z + 0.02), (0.07, 0.42, 0.16), blankets[i])
    kit.cube("side_l", (-0.38, 0, 0.85), (0.03, 1.50, 0.03), p["steel_dark"])
    kit.cube("side_r", (0.38, 0, 0.85), (0.03, 1.50, 0.03), p["steel_dark"])
    kit.cube("lad_a", (0.50, -0.20, 0.82), (0.03, 0.03, 1.55), p["brass"])
    kit.cube("lad_b", (0.50, 0.18, 0.82), (0.03, 0.03, 1.55), p["brass"])
    for i, z in enumerate((0.28, 0.55, 0.82, 1.10, 1.38)):
        kit.cube("rung_%d" % i, (0.50, -0.01, z), (0.025, 0.36, 0.022), p["brass_b"])
    kit.cube("book", (0.12, 0.35, 0.55), (0.14, 0.10, 0.025), p["leather"], rot=(0, 0, 0.4))


BUILDERS = {
    "food": build_food,
    "water": build_water,
    "heat": build_heat,
    "medicine": build_medicine,
    "parts": build_parts,
    "morale": build_morale,
    "order": build_order,
    "reactor-core": build_reactor,
    "council-table": build_council,
    "security-console": build_security,
    "med-bed": build_medbed,
    "hydro-rack": build_hydro,
    "water-tank": build_watertank,
    "cargo-crate": build_cargo,
    "workshop-gear": build_workshop,
    "bunk-bed": build_bunk,
}


def world_bounds(objs):
    bpy.context.view_layer.update()
    inf = 1e9
    mn = Vector((inf, inf, inf))
    mx = Vector((-inf, -inf, -inf))
    for obj in objs:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            mn.x = min(mn.x, world.x)
            mn.y = min(mn.y, world.y)
            mn.z = min(mn.z, world.z)
            mx.x = max(mx.x, world.x)
            mx.y = max(mx.y, world.y)
            mx.z = max(mx.z, world.z)
    return mn, mx


def set_view_transform(scene):
    current = scene.view_settings.view_transform
    for choice in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = choice
        except (TypeError, ValueError):
            continue
        log("color management %s exposure 0.2" % scene.view_settings.view_transform)
        return
    log("color management left at %s" % current)


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for module in ("cycles", "io_scene_gltf2"):
        try:
            bpy.ops.preferences.addon_enable(module=module)
        except Exception:
            pass
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    try:
        scene.view_layers[0].cycles.use_denoising = True
    except Exception:
        pass
    scene.render.film_transparent = True
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    set_view_transform(scene)
    scene.view_settings.exposure = 0.2

    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs[0].default_value = (0.012, 0.014, 0.02, 1.0)
        background.inputs[1].default_value = 0.35

    cam_data = bpy.data.cameras.new("HeroCam")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.01
    cam_data.clip_end = 200.0
    cam = bpy.data.objects.new("HeroCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    lights = {}
    for name in ("key", "fill", "rim"):
        light = bpy.data.lights.new(name, "AREA")
        try:
            light.shape = "SQUARE"
        except Exception:
            pass
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        lights[name] = obj
    return scene, cam, lights


def place_studio(cam, lights, mn, mx, objs):
    center = (mn + mx) * 0.5
    extent = mx - mn
    span = max(extent.x, extent.y, extent.z, 0.2)
    cam_dir = Vector(
        (
            math.sin(AZIMUTH) * math.cos(ELEVATION),
            -math.cos(AZIMUTH) * math.cos(ELEVATION),
            math.sin(ELEVATION),
        )
    ).normalized()
    dist = span * 4.2
    cam.location = center + cam_dir * dist
    look_at(cam, center)
    bpy.context.view_layer.update()

    def projected_bounds():
        inv = cam.matrix_world.inverted()
        min_x = min_y = 1e9
        max_x = max_y = -1e9
        for obj in objs:
            if obj.type != "MESH":
                continue
            xform = inv @ obj.matrix_world
            for vert in obj.data.vertices:
                local = xform @ vert.co
                min_x = min(min_x, local.x)
                max_x = max(max_x, local.x)
                min_y = min(min_y, local.y)
                max_y = max(max_y, local.y)
        return min_x, max_x, min_y, max_y

    min_x, max_x, min_y, max_y = projected_bounds()
    mid_x = (min_x + max_x) * 0.5
    mid_y = (min_y + max_y) * 0.5
    cam.location += cam.matrix_world.to_quaternion() @ Vector((mid_x, mid_y, 0.0))
    bpy.context.view_layer.update()
    min_x, max_x, min_y, max_y = projected_bounds()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.0
    bpy.context.view_layer.update()
    frame = list(cam.data.view_frame(scene=bpy.context.scene))
    half_x = max(abs(corner.x) for corner in frame) or 0.5
    half_y = max(abs(corner.y) for corner in frame) or 0.5
    span_x = max(max_x - min_x, 1e-4)
    span_y = max(max_y - min_y, 1e-4)
    cam.data.ortho_scale = max(span_x / (2.0 * half_x), span_y / (2.0 * half_y)) / FILL
    cam.data.clip_start = 0.01
    cam.data.clip_end = dist * 8.0 + 50.0

    specs = (
        ("key", Vector((-0.85, -0.45, 1.05)), 26.0, (1.0, 0.72, 0.42), 1.35),
        ("fill", Vector((0.95, -0.70, 0.32)), 9.0, (0.38, 0.58, 1.0), 1.85),
        ("rim", Vector((-0.25, 0.95, 1.05)), 42.0, (0.90, 0.95, 1.0), 0.38),
    )
    for name, direc, power, color, size_mul in specs:
        obj = lights[name]
        obj.location = center + direc.normalized() * dist
        look_at(obj, center)
        obj.data.energy = power * dist * dist
        obj.data.color = color
        obj.data.size = span * size_mul


def export_glb(item_id, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(GLB_DIR, "%s.glb" % item_id)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        check_existing=False,
    )
    return path


def render_png(scene, item_id):
    path = os.path.join(PNG_DIR, "%s.png" % item_id)
    scene.render.filepath = path
    scene.render.film_transparent = True
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 32
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.view_settings.exposure = 0.2
    bpy.ops.render.render(write_still=True)
    return path


def purge(objs):
    meshes = []
    for obj in objs:
        if obj.type == "MESH":
            meshes.append(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in meshes:
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def build_one(scene, cam, lights, item_id):
    log("=== %s ===" % item_id)
    kit = Kit(item_id)
    BUILDERS[item_id](kit)
    if not kit.objs:
        raise RuntimeError("no geometry for " + item_id)
    root = bpy.data.objects.new(item_id, None)
    root.empty_display_type = "PLAIN_AXES"
    scene.collection.objects.link(root)
    for obj in kit.objs:
        obj.parent = root
    bpy.context.view_layer.update()
    mn, mx = world_bounds(kit.objs)
    if mn.z < -1e-4:
        lift = -mn.z
        for obj in kit.objs:
            obj.location.z += lift
        bpy.context.view_layer.update()
        mn, mx = world_bounds(kit.objs)
    place_studio(cam, lights, mn, mx, kit.objs)
    export_objs = [root] + list(kit.objs)
    glb = export_glb(item_id, export_objs)
    png = render_png(scene, item_id)
    log("    %s (%d B)" % (glb, os.path.getsize(glb)))
    log("    %s (%d B)" % (png, os.path.getsize(png)))
    purge(export_objs)


def main():
    os.makedirs(GLB_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    scene, cam, lights = setup_scene()
    chosen = list(ITEMS)
    only = os.environ.get("MERIDIAN_ONLY", "").strip()
    if only:
        chosen = [item for item in only.split(",") if item in BUILDERS]
        log("subset %s" % ",".join(chosen))
    errors = []
    for item_id in chosen:
        try:
            build_one(scene, cam, lights, item_id)
        except Exception:
            traceback.print_exc()
            errors.append(item_id)
            purge(
                [
                    obj
                    for obj in list(bpy.data.objects)
                    if obj.type in {"MESH", "EMPTY"}
                ]
            )
    log("--- summary ---")
    missing = []
    for item_id in chosen:
        for folder, ext in ((GLB_DIR, ".glb"), (PNG_DIR, ".png")):
            path = os.path.join(folder, item_id + ext)
            if not os.path.isfile(path) or os.path.getsize(path) < 1024:
                missing.append(path)
                log("MISSING %s" % path)
                continue
            size = os.path.getsize(path)
            if ext == ".png":
                width, height, _depth, color_type = png_ihdr(path)
                ok = width == 320 and height == 320 and color_type == 6
                log(
                    "%s  %6d B  %dx%d  color_type=%d  %s"
                    % (os.path.basename(path), size, width, height, color_type, "OK" if ok else "BAD")
                )
                if not ok:
                    missing.append(path)
            else:
                log("%s  %6d B" % (os.path.basename(path), size))
    if errors or missing:
        log("FAILED errors=%s missing=%d" % (errors, len(missing)))
        sys.exit(2)
    log("OK %d glb + %d png at 320x320 RGBA" % (len(chosen), len(chosen)))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
