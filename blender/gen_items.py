"""Self-contained Blender 5.3.1 generator for revolution-car item models.

Builds 16 game items, exports public/models/items/<id>.glb, and renders
public/assets/items/<id>.png (256x256, transparent, 3/4 isometric).
Does not import any other project module.
"""
import math
import os
import sys
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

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


def rad(*deg):
    return tuple(math.radians(d) for d in deg)


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def make_mat(name, color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0, alpha=1.0, transmission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")

    def set_input(key, value):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = value

    base = tuple(color[:3]) + ((color[3] if len(color) > 3 else 1.0),)
    set_input("Base Color", base)
    set_input("Metallic", float(metallic))
    set_input("Roughness", float(roughness))
    set_input("Alpha", float(alpha))
    if emission is not None and emission_strength:
        emit = tuple(emission[:3]) + (1.0,)
        set_input("Emission Color", emit)
        set_input("Emission Strength", float(emission_strength))
    if transmission:
        if "Transmission Weight" in bsdf.inputs:
            set_input("Transmission Weight", float(transmission))
        else:
            set_input("Transmission", float(transmission))
    if alpha < 0.999 or transmission:
        for attr, value in (
            ("blend_method", "BLEND"),
            ("shadow_method", "HASHED"),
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
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    edges = []
    limit = math.radians(32)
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
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def shade(obj, smooth=True):
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    obj.data.update()


class Kit:
    def __init__(self, prefix):
        self.prefix = prefix
        self.mats = {}
        self.objs = []

    def mat(self, key, color, **kwargs):
        if key not in self.mats:
            self.mats[key] = make_mat(f"{self.prefix}_{key}", color, **kwargs)
        return self.mats[key]

    def _adopt(self, obj, material, bevel=0.0, smooth=True):
        obj.name = f"{self.prefix}_{obj.name}"
        obj.data.name = obj.name
        if material is not None:
            obj.data.materials.append(material)
        bake_rot_scale(obj)
        if bevel > 0:
            try:
                bevel_mesh(obj, bevel)
            except Exception as exc:
                print(f"bevel skip {obj.name}: {exc}")
        shade(obj, smooth)
        self.objs.append(obj)
        return obj

    def cube(self, name, loc, dim, material, rot=(0, 0, 0), bevel=0.0, smooth=True):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = dim
        return self._adopt(obj, material, bevel, smooth)

    def cyl(self, name, loc, radius, depth, material, rot=(0, 0, 0), verts=24, bevel=0.0, smooth=True):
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

    def ico(self, name, loc, radius, material, scale=(1, 1, 1), rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=radius, location=loc, rotation=rot)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        return self._adopt(obj, material, 0.0, True)

    def cone(self, name, loc, r1, r2, depth, material, rot=(0, 0, 0), verts=12):
        bpy.ops.mesh.primitive_cone_add(
            vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot
        )
        obj = bpy.context.active_object
        obj.name = name
        return self._adopt(obj, material, 0.0, True)

    def torus(self, name, loc, major, minor, material, rot=(0, 0, 0), maj_seg=28, min_seg=8):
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
            for frac, rad_v in ((0.04, radius), (0.18, radius + tooth), (0.46, radius + tooth), (0.62, radius)):
                ang = a0 + frac * span
                verts.append(bm.verts.new((math.cos(ang) * rad_v, math.sin(ang) * rad_v, -thick / 2)))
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
        return self._custom(name, bm, material, loc, rot, bevel, True)

    def star(self, name, loc, r_out, r_in, points, depth, material, rot=(0, 0, 0)):
        pts = []
        for i in range(points * 2):
            ang = -math.pi / 2 + i * math.tau / (points * 2)
            radius = r_out if i % 2 == 0 else r_in
            pts.append((math.cos(ang) * radius, math.sin(ang) * radius))
        return self.profile_xz(name, pts, depth, material, loc, rot, 0.0)

    def ground(self, obj, clearance=0.0):
        bpy.context.view_layer.update()
        min_z = min((obj.matrix_world @ Vector(corner)).z for corner in obj.bound_box)
        obj.location.z += -min_z + clearance
        return obj


def palette(kit):
    return {
        "oak": kit.mat("oak", (0.45, 0.26, 0.11), roughness=0.62),
        "oak_dark": kit.mat("oak_dark", (0.28, 0.15, 0.07), roughness=0.7),
        "steel": kit.mat("steel", (0.62, 0.66, 0.70), metallic=1.0, roughness=0.28),
        "steel_dark": kit.mat("steel_dark", (0.16, 0.17, 0.19), metallic=1.0, roughness=0.38),
        "iron": kit.mat("iron", (0.28, 0.30, 0.33), metallic=1.0, roughness=0.42),
        "brass": kit.mat("brass", (0.74, 0.52, 0.22), metallic=1.0, roughness=0.30),
        "brass_bright": kit.mat("brass_bright", (0.90, 0.72, 0.34), metallic=1.0, roughness=0.22),
        "white": kit.mat("white", (0.86, 0.87, 0.84), roughness=0.42),
        "teal": kit.mat("teal", (0.10, 0.42, 0.46), roughness=0.4),
        "teal_dark": kit.mat("teal_dark", (0.05, 0.24, 0.28), roughness=0.45),
        "red": kit.mat("red", (0.72, 0.05, 0.06), roughness=0.32, emission=(0.85, 0.02, 0.03), emission_strength=0.35),
        "leaf": kit.mat("leaf", (0.13, 0.42, 0.12), roughness=0.55),
        "leaf_dark": kit.mat("leaf_dark", (0.07, 0.26, 0.08), roughness=0.6),
        "tomato": kit.mat("tomato", (0.72, 0.07, 0.05), roughness=0.38),
        "wool": kit.mat("wool", (0.35, 0.16, 0.14), roughness=0.85),
        "wool_b": kit.mat("wool_b", (0.16, 0.28, 0.32), roughness=0.85),
        "cloth": kit.mat("cloth", (0.82, 0.80, 0.72), roughness=0.8),
        "paper": kit.mat("paper", (0.78, 0.74, 0.64), roughness=0.75),
        "cyan_glow": kit.mat(
            "cyan_glow",
            (0.25, 0.85, 0.95),
            roughness=0.12,
            emission=(0.35, 0.95, 1.0),
            emission_strength=4.5,
            alpha=0.62,
            transmission=0.35,
        ),
        "amber_glow": kit.mat(
            "amber_glow",
            (1.0, 0.55, 0.12),
            roughness=0.18,
            emission=(1.0, 0.48, 0.08),
            emission_strength=6.0,
            alpha=0.78,
            transmission=0.25,
        ),
        "glass": kit.mat(
            "glass",
            (0.75, 0.88, 0.90),
            roughness=0.06,
            alpha=0.22,
            transmission=0.75,
        ),
        "rubber": kit.mat("rubber", (0.08, 0.08, 0.09), roughness=0.7),
    }


def leaf_cluster(kit, p, origin, n, spread, height):
    for i in range(n):
        ox = ((i * 37) % 11 - 5) * spread / 5
        oy = ((i * 19) % 9 - 4) * spread / 4
        oz = (i % 3) * height * 0.25
        rot = rad((i * 47) % 50 - 25, (i * 29) % 70 - 20, (i * 23) % 180)
        scale = (1.0, 0.55 + (i % 3) * 0.08, 0.22)
        mat = p["leaf"] if i % 2 == 0 else p["leaf_dark"]
        kit.uv(f"leaf_{origin[0]:.2f}_{i}", (origin[0] + ox, origin[1] + oy, origin[2] + oz), 0.11, mat, scale=scale, rot=rot, seg=8, ring=5)


def build_food(kit):
    p = palette(kit)
    kit.cube("crate", (0, 0, 0.24), (0.92, 0.66, 0.48), p["oak"], bevel=0.012)
    kit.cube("lid", (0, -0.02, 0.50), (0.90, 0.62, 0.06), p["oak_dark"], bevel=0.006)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cube(
                f"band_{ix}_{iy}",
                (ix * 0.40, iy * 0.27, 0.24),
                (0.08, 0.08, 0.50),
                p["brass"],
                bevel=0.004,
            )
    kit.cube("strap", (0, 0, 0.30), (0.94, 0.05, 0.06), p["brass"], bevel=0.003)
    leaf_cluster(kit, p, ( -0.08, 0.02, 0.58), 7, 0.16, 0.12)
    kit.uv("leaf_front", (0.05, -0.30, 0.42), 0.13, p["leaf"], scale=(1.3, 0.45, 0.25), rot=rad(70, 10, 20), seg=8, ring=5)
    colors = [p["teal"], p["tomato"], p["brass"]]
    for i, mat in enumerate(colors):
        x = -0.22 + i * 0.20
        kit.cyl(f"tin_{i}", (x, -0.12, 0.60), 0.07, 0.10, p["steel"], verts=16)
        kit.cyl(f"tin_top_{i}", (x, -0.12, 0.655), 0.062, 0.02, mat, verts=16)


def build_water(kit):
    p = palette(kit)
    kit.cyl("body", (0, 0, 0.62), 0.22, 1.05, p["steel"], bevel=0.006)
    kit.cyl("glass", (0, 0, 0.64), 0.232, 0.46, p["cyan_glow"], verts=28)
    kit.cyl("cap_top", (0, 0, 1.20), 0.26, 0.12, p["brass"], bevel=0.004)
    kit.cyl("cap_bot", (0, 0, 0.06), 0.27, 0.12, p["steel_dark"], bevel=0.004)
    kit.cyl("neck", (0, 0, 1.30), 0.09, 0.12, p["brass"])
    kit.torus("wheel", (0, 0, 1.40), 0.10, 0.016, p["brass_bright"], maj_seg=20, min_seg=6)
    kit.cyl("valve", (0, -0.30, 0.78), 0.045, 0.16, p["brass"], rot=rad(90, 0, 0), verts=12)
    kit.cyl("gauge", (0.24, -0.08, 0.95), 0.07, 0.04, p["white"], rot=rad(0, 90, 0), verts=16)
    kit.cube("needle", (0.265, -0.08, 0.97), (0.012, 0.012, 0.06), p["red"])
    kit.torus("ring", (0, 0, 0.40), 0.23, 0.018, p["steel_dark"], maj_seg=24, min_seg=6)


def build_heat(kit):
    p = palette(kit)
    kit.cyl("body", (0, 0, 0.52), 0.28, 0.92, p["brass"], bevel=0.008)
    for i, z in enumerate((0.28, 0.42, 0.56, 0.70)):
        kit.cyl(f"slit_{i}", (0, 0, z), 0.292, 0.045, p["amber_glow"], verts=28)
    for i, z in enumerate((0.86, 0.93, 1.00)):
        kit.cyl(f"fin_{i}", (0, 0, z), 0.40 - i * 0.03, 0.028, p["iron"], verts=24)
    kit.cyl("electrode", (0, 0, 1.12), 0.08, 0.16, p["steel"])
    kit.uv("tip", (0, 0, 1.22), 0.055, p["amber_glow"], seg=10, ring=6)
    kit.cyl("base", (0, 0, 0.05), 0.34, 0.10, p["steel_dark"], bevel=0.004)
    kit.cube("lug", (0.30, -0.08, 0.30), (0.10, 0.08, 0.16), p["brass"], bevel=0.004)


def build_medicine(kit):
    p = palette(kit)
    kit.cube("case", (0, 0, 0.16), (0.78, 0.30, 0.32), p["white"], bevel=0.01)
    kit.cube("lid", (0, 0, 0.36), (0.80, 0.32, 0.14), p["teal"], bevel=0.008)
    kit.cube("cross_a", (0, 0, 0.445), (0.34, 0.10, 0.028), p["red"])
    kit.cube("cross_b", (0, 0, 0.445), (0.10, 0.28, 0.028), p["red"])
    kit.cube("cross_f", (0, -0.168, 0.36), (0.22, 0.02, 0.07), p["red"])
    kit.cube("cross_g", (0, -0.168, 0.36), (0.07, 0.02, 0.20), p["red"])
    kit.cube("handle_l", (-0.16, 0, 0.46), (0.04, 0.04, 0.08), p["steel"])
    kit.cube("handle_r", (0.16, 0, 0.46), (0.04, 0.04, 0.08), p["steel"])
    kit.cube("handle", (0, 0, 0.50), (0.36, 0.035, 0.035), p["steel"], bevel=0.003)
    liquids = [p["teal"], p["amber_glow"], p["red"]]
    for i, mat in enumerate(liquids):
        x = 0.50 + (i % 2) * 0.0
        y = -0.08 + i * 0.08
        kit.cyl(f"vial_{i}", (0.52, y, 0.16), 0.035, 0.22, p["glass"], verts=12)
        kit.cyl(f"liquid_{i}", (0.52, y, 0.13), 0.028, 0.14, mat, verts=12)
        kit.cyl(f"capv_{i}", (0.52, y, 0.28), 0.038, 0.04, p["brass"], verts=12)
    kit.cube("tray", (0.52, 0.0, 0.035), (0.16, 0.32, 0.07), p["teal_dark"], bevel=0.004)


def build_parts(kit):
    p = palette(kit)
    gear = kit.gear("gear", (-0.05, 0.12, 0.55), 0.40, 0.12, 12, 0.09, p["brass"], rot=rad(78, 0, 16), bevel=0.004)
    kit.ground(gear)
    hub_at = (gear.location.x, gear.location.y, gear.location.z)
    kit.cyl("hub", hub_at, 0.10, 0.16, p["brass_bright"], rot=rad(78, 0, 16), verts=16)
    kit.cube("handle", (0.05, -0.32, 0.04), (0.62, 0.07, 0.045), p["steel"], bevel=0.004)
    kit.cube("head", (-0.32, -0.32, 0.05), (0.20, 0.18, 0.05), p["steel"], bevel=0.004)
    kit.cube("jaw_a", (-0.48, -0.26, 0.05), (0.16, 0.045, 0.045), p["iron"])
    kit.cube("jaw_b", (-0.48, -0.38, 0.05), (0.16, 0.045, 0.045), p["iron"])
    for i in range(4):
        x = 0.28 + (i % 2) * 0.12
        y = -0.08 + (i // 2) * 0.14
        kit.cyl(f"bolt_{i}", (x, y, 0.07), 0.035, 0.14, p["steel"], verts=12)
        kit.cyl(f"hex_{i}", (x, y, 0.15), 0.055, 0.045, p["brass"], verts=6)
    kit.cube("strap", (0.34, 0.0, 0.02), (0.28, 0.22, 0.03), p["oak_dark"], bevel=0.003)


def build_morale(kit):
    p = palette(kit)
    kit.cyl("base", (0, 0, 0.04), 0.20, 0.08, p["brass"], bevel=0.004)
    kit.cyl("glass", (0, 0, 0.38), 0.145, 0.42, p["amber_glow"], verts=24)
    kit.cyl("chimney", (0, 0, 0.66), 0.07, 0.16, p["brass"])
    kit.cone("cap", (0, 0, 0.82), 0.16, 0.03, 0.16, p["brass"], verts=16)
    kit.uv("flame", (0, 0, 0.40), 0.07, p["amber_glow"], scale=(1, 1, 1.4), seg=10, ring=6)
    for i in range(4):
        ang = i * math.tau / 4 + math.pi / 4
        kit.cube(
            f"bar_{i}",
            (math.cos(ang) * 0.175, math.sin(ang) * 0.175, 0.40),
            (0.025, 0.025, 0.62),
            p["brass_bright"],
        )
    kit.torus("ring_b", (0, 0, 0.16), 0.175, 0.016, p["brass"], maj_seg=24, min_seg=6)
    kit.torus("ring_t", (0, 0, 0.62), 0.175, 0.016, p["brass"], maj_seg=24, min_seg=6)
    kit.cube("bail_l", (-0.10, 0, 0.90), (0.02, 0.02, 0.16), p["brass"])
    kit.cube("bail_r", (0.10, 0, 0.90), (0.02, 0.02, 0.16), p["brass"])
    kit.cube("bail", (0, 0, 0.98), (0.22, 0.02, 0.02), p["brass_bright"])


def build_order(kit):
    p = palette(kit)
    shield = [
        (0.00, 0.00),
        (0.42, 0.10),
        (0.62, 0.42),
        (0.58, 0.92),
        (0.22, 1.18),
        (0.00, 1.28),
        (-0.22, 1.18),
        (-0.58, 0.92),
        (-0.62, 0.42),
        (-0.42, 0.10),
    ]
    # Scale profile up to a readable badge and sit the point on z=0.
    pts = [(x * 0.62, z * 0.78) for x, z in shield]
    kit.profile_xz("shield", pts, 0.08, p["brass_bright"], bevel=0.006)
    small = [(x * 0.40, 0.16 + z * 0.50) for x, z in shield]
    kit.profile_xz("inner", small, 0.025, p["brass"], loc=(0, -0.045, 0))
    kit.star("star", (0, -0.065, 0.62), 0.20, 0.08, 6, 0.02, p["brass_bright"])
    kit.cube("pillar", (0, -0.066, 0.58), (0.045, 0.018, 0.46), p["steel_dark"])
    kit.cube("bar", (0, -0.066, 0.78), (0.28, 0.016, 0.04), p["steel_dark"])
    kit.uv("gem", (0, -0.09, 0.62), 0.045, p["amber_glow"], seg=10, ring=6)
    kit.cube("ribbon", (0, -0.02, 0.08), (0.36, 0.05, 0.08), p["teal_dark"], bevel=0.003)


def build_reactor(kit):
    p = palette(kit)
    z = 0.62
    kit.torus("ring", (0, 0, z), 0.58, 0.07, p["steel_dark"], rot=rad(90, 0, 0), maj_seg=36, min_seg=10)
    kit.torus("trim", (0, 0, z), 0.46, 0.028, p["brass"], rot=rad(90, 0, 0), maj_seg=32, min_seg=8)
    kit.torus("core_ring", (0, 0, z), 0.22, 0.045, p["amber_glow"], rot=rad(90, 0, 0), maj_seg=28, min_seg=8)
    kit.uv("core", (0, 0, z), 0.12, p["amber_glow"], seg=12, ring=8)
    for i in range(6):
        ang = i * math.tau / 6
        inner_r, outer_r = 0.16, 0.44
        mid = (inner_r + outer_r) * 0.5
        length = outer_r - inner_r
        # Y-rotation maps local +Z onto (sin ang, 0, cos ang), in the ring plane.
        kit.cube(
            f"spoke_{i}",
            (math.sin(ang) * mid, 0.0, z + math.cos(ang) * mid),
            (0.055, 0.04, length),
            p["brass"],
            rot=(0.0, ang, 0.0),
            bevel=0.002,
        )
    kit.cyl("hub", (0, 0, z), 0.08, 0.18, p["brass_bright"], rot=rad(90, 0, 0), verts=16)
    kit.cube("cradle_a", (-0.34, 0, 0.08), (0.16, 0.28, 0.16), p["iron"], bevel=0.004)
    kit.cube("cradle_b", (0.34, 0, 0.08), (0.16, 0.28, 0.16), p["iron"], bevel=0.004)
    kit.cube("plinth", (0, 0, 0.03), (0.90, 0.36, 0.06), p["steel_dark"], bevel=0.004)


def build_council(kit):
    p = palette(kit)
    kit.cube("top", (0, 0, 0.74), (1.50, 0.78, 0.08), p["oak"], bevel=0.008)
    kit.cube("inlay", (0, 0, 0.785), (1.28, 0.56, 0.012), p["oak_dark"])
    kit.cube("edge", (0, -0.37, 0.74), (1.50, 0.035, 0.05), p["brass"])
    kit.cube("apron_f", (0, -0.36, 0.64), (1.40, 0.06, 0.12), p["oak_dark"], bevel=0.004)
    kit.cube("apron_b", (0, 0.36, 0.64), (1.40, 0.06, 0.12), p["oak_dark"])
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cube(
                f"leg_{ix}_{iy}",
                (ix * 0.62, iy * 0.28, 0.32),
                (0.09, 0.09, 0.64),
                p["oak_dark"],
                bevel=0.004,
            )
            kit.cube(f"foot_{ix}_{iy}", (ix * 0.62, iy * 0.28, 0.03), (0.16, 0.16, 0.06), p["brass"])
    for i, x in enumerate((-0.42, 0.46)):
        kit.cyl(f"stick_base_{i}", (x, -0.16, 0.80), 0.06, 0.03, p["brass"])
        kit.cyl(f"stick_{i}", (x, -0.16, 0.92), 0.018, 0.22, p["brass_bright"])
        kit.cone(f"flame_{i}", (x, -0.16, 1.08), 0.028, 0.004, 0.09, p["amber_glow"], verts=10)
    kit.cube("map", (0.05, 0.02, 0.80), (0.42, 0.30, 0.012), p["paper"])
    kit.uv("ink", (-0.28, 0.08, 0.82), 0.045, p["steel_dark"], scale=(1, 1, 0.7), seg=10, ring=6)


def build_security(kit):
    p = palette(kit)
    kit.cube("desk", (0, 0, 0.36), (1.25, 0.58, 0.72), p["steel_dark"], bevel=0.01)
    kit.cube("armor", (0, -0.30, 0.40), (1.18, 0.06, 0.52), p["iron"], bevel=0.006)
    kit.cube("strip", (0, -0.336, 0.22), (0.84, 0.02, 0.035), p["cyan_glow"])
    kit.cube("top", (0, 0.02, 0.74), (1.28, 0.62, 0.05), p["iron"], bevel=0.004)
    for i, x in enumerate((-0.38, 0.02, 0.40)):
        h = 0.34 if i != 1 else 0.40
        kit.cube(f"mon_{i}", (x, -0.08, 0.92), (0.32, 0.05, h), p["steel_dark"], rot=rad(-16, 0, 0), bevel=0.004)
        kit.cube(f"screen_{i}", (x, -0.12, 0.93), (0.26, 0.02, h * 0.78), p["cyan_glow"], rot=rad(-16, 0, 0))
    kit.cyl("beacon_pole", (0.52, 0.16, 0.86), 0.03, 0.18, p["steel"])
    kit.uv("beacon", (0.52, 0.16, 1.00), 0.07, p["red"], seg=12, ring=8)
    kit.cyl("beacon_cap", (0.52, 0.16, 1.08), 0.045, 0.03, p["steel"])
    for i in range(5):
        kit.cyl(f"key_{i}", (-0.42 + i * 0.08, -0.20, 0.78), 0.022, 0.03, p["teal"], verts=8)


def build_medbed(kit):
    p = palette(kit)
    kit.cube("mattress", (0, 0, 0.48), (0.68, 1.70, 0.12), p["white"], bevel=0.008)
    kit.cube("frame", (0, 0, 0.40), (0.74, 1.78, 0.06), p["steel"], bevel=0.004)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cyl(f"leg_{ix}_{iy}", (ix * 0.30, iy * 0.78, 0.18), 0.035, 0.36, p["steel_dark"], verts=10)
    kit.cube("rail_l", (-0.36, 0.05, 0.58), (0.03, 1.40, 0.08), p["teal"])
    kit.cube("rail_r", (0.36, 0.05, 0.58), (0.03, 1.40, 0.08), p["teal"])
    kit.uv("pillow", (0, -0.62, 0.60), 0.16, p["cloth"], scale=(1.7, 1.05, 0.55), seg=12, ring=8)
    kit.cube("blanket", (0, 0.28, 0.57), (0.64, 0.78, 0.06), p["wool"], bevel=0.006)
    kit.cube("fold", (0, -0.08, 0.61), (0.64, 0.16, 0.05), p["wool"])
    kit.cyl("iv_pole", (0.48, -0.55, 0.85), 0.025, 1.30, p["steel"], verts=10)
    kit.cube("iv_arm", (0.36, -0.55, 1.48), (0.28, 0.03, 0.03), p["steel"])
    kit.uv("bag", (0.24, -0.55, 1.28), 0.07, p["teal"], scale=(0.7, 0.45, 1.3), seg=10, ring=8)
    kit.cyl("tube", (0.24, -0.55, 0.95), 0.012, 0.50, p["glass"], verts=8)
    kit.cube("head", (0, -0.86, 0.70), (0.70, 0.05, 0.42), p["steel_dark"], bevel=0.004)


def build_hydro(kit):
    p = palette(kit)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cube(f"post_{ix}_{iy}", (ix * 0.48, iy * 0.18, 0.68), (0.045, 0.045, 1.36), p["steel_dark"])
    for i, z in enumerate((0.28, 0.68, 1.08)):
        kit.cube(f"shelf_{i}", (0, 0, z), (1.05, 0.42, 0.04), p["iron"], bevel=0.003)
        kit.cube(f"planter_{i}", (0, 0, z + 0.07), (0.92, 0.30, 0.10), p["teal_dark"], bevel=0.004)
        kit.cube(f"soil_{i}", (0, 0, z + 0.12), (0.84, 0.24, 0.03), p["oak_dark"])
        leaf_cluster(kit, p, (0, 0, z + 0.22), 6, 0.20, 0.10)
        for t in range(3):
            kit.uv(
                f"tom_{i}_{t}",
                (-0.24 + t * 0.24, -0.06 + (t % 2) * 0.08, z + 0.20),
                0.045,
                p["tomato"],
                seg=10,
                ring=6,
            )
    kit.cube("foot", (0, 0, 0.02), (1.08, 0.46, 0.04), p["steel"], bevel=0.003)


def build_watertank(kit):
    p = palette(kit)
    kit.cyl("glass", (0, 0, 0.70), 0.40, 1.15, p["glass"], verts=32)
    kit.cyl("water", (0, 0, 0.58), 0.36, 0.82, p["cyan_glow"], verts=32)
    kit.cyl("cap_top", (0, 0, 1.30), 0.44, 0.10, p["steel"], bevel=0.004)
    kit.cyl("cap_bot", (0, 0, 0.08), 0.46, 0.16, p["steel_dark"], bevel=0.004)
    for i, z in enumerate((0.36, 0.70, 1.02)):
        kit.torus(f"band_{i}", (0, 0, z), 0.40, 0.022, p["steel"], maj_seg=28, min_seg=6)
    kit.cyl("pipe", (0.48, 0, 0.40), 0.06, 0.28, p["brass"], rot=rad(0, 90, 0), verts=12)
    kit.cyl("riser", (0.58, 0, 0.62), 0.045, 0.40, p["brass"], verts=12)
    kit.torus("valve", (0.58, -0.02, 0.88), 0.07, 0.014, p["brass_bright"], rot=rad(90, 0, 0), maj_seg=16, min_seg=6)
    kit.cyl("hatch", (0, 0, 1.40), 0.12, 0.08, p["brass"])


def build_cargo(kit):
    p = palette(kit)
    kit.cube("core", (0, 0, 0.30), (1.05, 0.70, 0.60), p["oak"], bevel=0.008)
    kit.cube("frame_f", (0, -0.36, 0.30), (1.08, 0.05, 0.64), p["steel_dark"], bevel=0.004)
    kit.cube("frame_s", (0.54, 0, 0.30), (0.05, 0.74, 0.64), p["iron"], bevel=0.004)
    for i, z in enumerate((0.12, 0.30, 0.48)):
        kit.cube(f"slat_{i}", (0, -0.385, z), (0.96, 0.02, 0.10), p["oak_dark"])
    kit.cube("lid", (0, 0, 0.62), (1.08, 0.74, 0.06), p["steel"], bevel=0.004)
    kit.cube("latch", (0, -0.40, 0.34), (0.16, 0.04, 0.10), p["brass"], bevel=0.003)
    for ix in (-1, 1):
        for iz in (-1, 1):
            kit.uv(f"rivet_f_{ix}_{iz}", (ix * 0.42, -0.40, 0.30 + iz * 0.22), 0.028, p["brass_bright"], seg=8, ring=5)
            kit.uv(f"rivet_s_{ix}_{iz}", (0.575, ix * 0.26, 0.30 + iz * 0.22), 0.028, p["brass"], seg=8, ring=5)
    kit.cube("stencil", (0.56, 0.05, 0.34), (0.012, 0.28, 0.16), p["teal"])


def build_workshop(kit):
    p = palette(kit)
    gear = kit.gear("flywheel", (-0.15, 0.05, 0.7), 0.52, 0.14, 14, 0.11, p["brass"], rot=rad(90, 0, 8), bevel=0.003)
    kit.ground(gear, 0.02)
    cx, cy, cz = (gear.location.x, gear.location.y, gear.location.z)
    kit.cyl("axle", (cx, cy, cz), 0.07, 0.22, p["steel"], rot=rad(90, 0, 8), verts=16)
    kit.cube("stand_a", (cx, cy - 0.20, cz * 0.5), (0.10, 0.10, max(cz, 0.2)), p["iron"], bevel=0.004)
    kit.cube("stand_b", (cx, cy + 0.20, cz * 0.5), (0.10, 0.10, max(cz, 0.2)), p["iron"], bevel=0.004)
    kit.cube("base", (-0.15, 0.04, 0.04), (0.70, 0.55, 0.08), p["steel_dark"], bevel=0.004)
    kit.cube("rack", (0.58, 0.02, 0.55), (0.08, 0.46, 1.05), p["oak_dark"], bevel=0.006)
    kit.cube("rack_top", (0.58, 0.02, 1.10), (0.16, 0.50, 0.05), p["oak"])
    kit.cube("hammer_h", (0.50, -0.08, 0.78), (0.16, 0.04, 0.04), p["oak"])
    kit.cube("hammer_head", (0.40, -0.08, 0.78), (0.10, 0.08, 0.08), p["steel"], bevel=0.003)
    kit.cube("wrench", (0.50, 0.10, 0.55), (0.18, 0.045, 0.035), p["steel"])
    kit.cyl("driver", (0.52, 0.0, 0.36), 0.018, 0.28, p["brass"], rot=rad(0, 20, 90), verts=8)
    kit.gear("pinion", (0.25, -0.28, 0.16), 0.16, 0.06, 10, 0.045, p["brass_bright"], rot=rad(0, 0, 15))


def build_bunk(kit):
    p = palette(kit)
    for ix in (-1, 1):
        for iy in (-1, 1):
            kit.cube(f"post_{ix}_{iy}", (ix * 0.38, iy * 0.78, 0.82), (0.05, 0.05, 1.64), p["steel_dark"])
    for i, z in enumerate((0.42, 1.12)):
        wool = p["wool"] if i == 0 else p["wool_b"]
        kit.cube(f"deck_{i}", (0, 0, z), (0.78, 1.62, 0.05), p["iron"], bevel=0.003)
        kit.cube(f"mattress_{i}", (0, 0, z + 0.08), (0.72, 1.52, 0.08), p["white"], bevel=0.005)
        kit.uv(f"pillow_{i}", (0, -0.52, z + 0.16), 0.12, p["cloth"], scale=(1.8, 0.9, 0.5), seg=10, ring=6)
        kit.cube(f"blanket_{i}", (0, 0.22, z + 0.15), (0.70, 0.85, 0.045), wool, bevel=0.004)
        kit.cube(f"drape_{i}", (0.34, 0.35, z + 0.02), (0.08, 0.40, 0.16), wool)
    kit.cube("head", (0, -0.82, 0.95), (0.78, 0.04, 1.30), p["steel"], bevel=0.004)
    kit.cube("foot", (0, 0.82, 0.70), (0.78, 0.04, 0.70), p["iron"])
    kit.cube("ladder_a", (0.46, -0.15, 0.78), (0.035, 0.035, 1.50), p["brass"])
    kit.cube("ladder_b", (0.46, 0.22, 0.78), (0.035, 0.035, 1.50), p["brass"])
    for i, z in enumerate((0.28, 0.58, 0.88, 1.18)):
        kit.cube(f"rung_{i}", (0.46, 0.035, z), (0.03, 0.34, 0.025), p["brass_bright"])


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
            mn.x, mn.y, mn.z = min(mn.x, world.x), min(mn.y, world.y), min(mn.z, world.z)
            mx.x, mx.y, mx.z = max(mx.x, world.x), max(mx.y, world.y), max(mx.z, world.z)
    return mn, mx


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
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 4
    scene.render.film_transparent = True
    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.render.resolution_x = 256
    scene.render.resolution_y = 256
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass

    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.015, 0.016, 0.02, 1.0)
        bg.inputs[1].default_value = 0.25

    cam_data = bpy.data.cameras.new("IsoCam")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.01
    cam_data.clip_end = 200
    cam = bpy.data.objects.new("IsoCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    lights = {}
    for name in ("key", "fill", "rim_w", "rim_c", "top"):
        light = bpy.data.lights.new(name, "AREA")
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        lights[name] = obj

    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, -0.02))
    catcher = bpy.context.active_object
    catcher.name = "ShadowCatcher"
    catcher.is_shadow_catcher = True
    catch_mat = make_mat("catcher", (0.15, 0.15, 0.16), roughness=0.9)
    catcher.data.materials.append(catch_mat)
    return scene, cam, lights, catcher


def place_studio(cam, lights, catcher, mn, mx):
    center = (mn + mx) * 0.5
    ext = mx - mn
    span = max(ext.x, ext.y, ext.z, 0.25)
    dist = span * 3.1
    direction = Vector((1.05, -1.0, 0.78)).normalized()
    cam.location = center + direction * (dist + span)
    look_at(cam, center)
    rot = cam.matrix_world.to_quaternion()
    right = rot @ Vector((1, 0, 0))
    up = rot @ Vector((0, 1, 0))
    corners = []
    for x in (mn.x, mx.x):
        for y in (mn.y, mx.y):
            for z in (mn.z, mx.z):
                corners.append(Vector((x, y, z)) - center)
    max_r = max(abs(v.dot(right)) for v in corners)
    max_u = max(abs(v.dot(up)) for v in corners)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(max_r, max_u) * 2.0 * 1.28
    cam.data.clip_end = dist * 8 + 50

    specs = [
        ("key", Vector((0.9, -1.0, 1.15)), 150, (1.0, 0.92, 0.80), 1.25),
        ("fill", Vector((-1.15, -0.45, 0.65)), 60, (0.60, 0.76, 1.0), 1.55),
        ("rim_w", Vector((-0.65, 1.2, 0.9)), 120, (1.0, 0.66, 0.35), 0.85),
        ("rim_c", Vector((1.15, 0.9, 0.4)), 75, (0.42, 0.75, 1.0), 0.7),
        ("top", Vector((0.05, -0.1, 1.7)), 40, (0.98, 0.96, 0.94), 1.4),
    ]
    for name, direc, power, color, size_mul in specs:
        obj = lights[name]
        obj.location = center + direc.normalized() * dist
        look_at(obj, center)
        obj.data.energy = power * dist * dist
        obj.data.color = color
        obj.data.size = span * size_mul
    catcher.location = ((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z - 0.01)
    catcher.scale = (span * 3.0, span * 3.0, 1.0)


def export_glb(item_id, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(GLB_DIR, f"{item_id}.glb")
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
    path = os.path.join(PNG_DIR, f"{item_id}.png")
    scene.render.filepath = path
    try:
        bpy.ops.render.render(write_still=True)
    except Exception as exc:
        print(f"render retry without denoise: {exc}")
        try:
            scene.cycles.use_denoising = False
        except Exception:
            pass
        bpy.ops.render.render(write_still=True)
    return path


def purge(objs):
    materials = set()
    meshes = []
    for obj in objs:
        if obj.type == "MESH":
            meshes.append(obj.data)
            for mat in obj.data.materials:
                if mat:
                    materials.add(mat)
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in meshes:
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in materials:
        if mat.users == 0:
            bpy.data.materials.remove(mat)


def build_one(scene, cam, lights, catcher, item_id):
    print(f"=== {item_id} ===", flush=True)
    kit = Kit(item_id)
    BUILDERS[item_id](kit)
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
    place_studio(cam, lights, catcher, mn, mx)
    export_objs = [root] + kit.objs
    glb = export_glb(item_id, export_objs)
    png = render_png(scene, item_id)
    print(f"    {glb} ({os.path.getsize(glb)} B)")
    print(f"    {png} ({os.path.getsize(png)} B)", flush=True)
    purge(export_objs)


def main():
    os.makedirs(GLB_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    scene, cam, lights, catcher = setup_scene()
    for item_id in ITEMS:
        build_one(scene, cam, lights, catcher, item_id)
    missing = []
    for item_id in ITEMS:
        for folder, ext in ((GLB_DIR, ".glb"), (PNG_DIR, ".png")):
            path = os.path.join(folder, item_id + ext)
            if not os.path.isfile(path) or os.path.getsize(path) < 1024:
                missing.append(path)
    if missing:
        print("FAILED, missing or tiny files:")
        for path in missing:
            print(" ", path)
        sys.exit(2)
    print(f"OK {len(ITEMS)} glb + {len(ITEMS)} png", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
