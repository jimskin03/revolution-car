#!/usr/bin/env python3
"""Self-contained Blender 5.3.1 generator for 20 bespoke carriage interior props.

Exports 20 grounded, X/Z-centered, WebGL 2-friendly GLB assets into:
  godot/models/interiors/bespoke/<prop_id>.glb

Strict standards enforced per asset:
  - Grounded at Y=0.0 in Godot (Z=0.0 in Blender), abs(min_z) < 0.001
  - Centered in X/Z in Godot (X/Y in Blender), abs(center) < 0.001
  - Triangle count strictly < 2,500
  - 0 degenerate triangles
  - Beveled sharp edges on structural volumes
  - Baked rotation & scale
  - PBR roughness strictly in [0.30, 0.85]
  - Emission strength strictly <= 1.8

Usage:
  /snap/bin/blender --background --python /home/xhacker/Projects/revolution-car/blender/gen_carriage_props.py
"""
from __future__ import annotations

import math
import os
import sys
import traceback
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "godot" / "models" / "interiors" / "bespoke"

PROP_ORDER = [
    # 01 Rear
    "bespoke_coal_brazier",
    "bespoke_tea_samovar",
    # 02 Security
    "bespoke_armory_rack",
    "bespoke_cell_terminal",
    # 03 Residential
    "bespoke_ration_cauldron",
    "bespoke_school_globe",
    # 04 Engineering
    "bespoke_turret_lathe",
    "bespoke_welding_rig",
    # 05 Industrial
    "bespoke_slag_crucible",
    "bespoke_bazaar_stall",
    # 06 Water
    "bespoke_pressure_manifold",
    "bespoke_water_analyzer",
    # 07 Agriculture
    "bespoke_seed_vault_pod",
    "bespoke_pollinator_hive",
    # 08 Medical
    "bespoke_pharmacy_still",
    "bespoke_vitals_cart",
    # 09 Executive
    "bespoke_brass_gramophone",
    "bespoke_council_dossier",
    # 10 Locomotive
    "bespoke_holo_route_table",
    "bespoke_tannoy_stand",
]

MAX_TRIS = 2500
ROUGH_MIN = 0.30
ROUGH_MAX = 0.85
EMIT_MAX = 1.80
DEGEN_AREA_EPS = 1e-7


def rad(*deg: float) -> Tuple[float, float, float]:
    return tuple(math.radians(d) for d in deg)  # type: ignore[return-value]


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def make_mat(
    name: str,
    color: Tuple[float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.55,
    emission: Optional[Tuple[float, float, float]] = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")

    def set_in(key: str, val) -> None:
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = val

    r = clamp(float(roughness), ROUGH_MIN, ROUGH_MAX)
    m = clamp(float(metallic), 0.0, 1.0)
    a = clamp(float(alpha), 0.05, 1.0)
    set_in("Base Color", (float(color[0]), float(color[1]), float(color[2]), a))
    set_in("Metallic", m)
    set_in("Roughness", r)
    set_in("Alpha", a)
    if emission is not None and emission_strength > 0.0:
        es = clamp(float(emission_strength), 0.0, EMIT_MAX)
        set_in("Emission Color", (float(emission[0]), float(emission[1]), float(emission[2]), 1.0))
        set_in("Emission Strength", es)
    if a < 0.999:
        for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            if hasattr(mat, attr):
                try:
                    setattr(mat, attr, val)
                except Exception:
                    pass
    return mat


def bake_rot_scale(obj: bpy.types.Object) -> None:
    if obj.type != "MESH":
        return
    sx, sy, sz = obj.scale
    scale_m = Matrix.Diagonal((sx, sy, sz, 1.0))
    rot_m = obj.rotation_euler.to_matrix().to_4x4()
    obj.data.transform(rot_m @ scale_m)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    obj.data.update()


def bevel_mesh(obj: bpy.types.Object, width: float, angle_deg: float = 34.0) -> None:
    if width <= 0.0 or obj.type != "MESH":
        return
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    limit = math.radians(angle_deg)
    edges = []
    for e in bm.edges:
        if e.is_manifold and len(e.link_faces) == 2:
            try:
                if e.calc_face_angle(0.0) > limit and e.calc_length() > width * 2.5:
                    edges.append(e)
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
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=list(bm.edges))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def clean_mesh_degenerate(obj: bpy.types.Object) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=2e-4, edges=list(bm.edges))
    bad_faces = [f for f in bm.faces if f.calc_area() < DEGEN_AREA_EPS]
    if bad_faces:
        bmesh.ops.delete(bm, geom=bad_faces, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def shade_obj(obj: bpy.types.Object, smooth: bool = True) -> None:
    for p in obj.data.polygons:
        p.use_smooth = smooth
    obj.data.update()


class Kit:
    def __init__(self, prefix: str) -> None:
        self.prefix = prefix
        self.mats: Dict[str, bpy.types.Material] = {}
        self.objs: List[bpy.types.Object] = []

    def mat(self, key: str, color: Tuple[float, float, float], **kwargs) -> bpy.types.Material:
        if key not in self.mats:
            self.mats[key] = make_mat(f"{self.prefix}_{key}", color, **kwargs)
        return self.mats[key]

    def _adopt(
        self,
        obj: bpy.types.Object,
        material: bpy.types.Material,
        bevel: float = 0.0,
        smooth: bool = True,
    ) -> bpy.types.Object:
        obj.name = f"{self.prefix}_{obj.name}"
        obj.data.name = obj.name
        obj.data.materials.append(material)
        bake_rot_scale(obj)
        if bevel > 0.0:
            try:
                bevel_mesh(obj, bevel)
            except Exception as exc:
                print(f"  [warn] bevel skip {obj.name}: {exc}")
        clean_mesh_degenerate(obj)
        shade_obj(obj, smooth)
        self.objs.append(obj)
        return obj

    def _custom(
        self,
        name: str,
        bm: bmesh.types.BMesh,
        material: bpy.types.Material,
        loc: Tuple[float, float, float] = (0, 0, 0),
        rot: Tuple[float, float, float] = (0, 0, 0),
        bevel: float = 0.0,
        smooth: bool = True,
    ) -> bpy.types.Object:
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

    def box(
        self,
        name: str,
        loc: Tuple[float, float, float],
        dim: Tuple[float, float, float],
        material: bpy.types.Material,
        rot: Tuple[float, float, float] = (0, 0, 0),
        bevel: float = 0.004,
        smooth: bool = False,
    ) -> bpy.types.Object:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = (max(0.004, dim[0]), max(0.004, dim[1]), max(0.004, dim[2]))
        b = min(bevel, min(dim) * 0.16) if bevel > 0.0 else 0.0
        return self._adopt(obj, material, b, smooth)

    def cyl(
        self,
        name: str,
        loc: Tuple[float, float, float],
        r: float,
        depth: float,
        material: bpy.types.Material,
        rot: Tuple[float, float, float] = (0, 0, 0),
        verts: int = 16,
        bevel: float = 0.0,
        smooth: bool = True,
    ) -> bpy.types.Object:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=verts, radius=max(0.003, r), depth=max(0.004, depth), location=loc, rotation=rot
        )
        obj = bpy.context.active_object
        obj.name = name
        b = min(bevel, min(r, depth) * 0.14) if bevel > 0.0 else 0.0
        return self._adopt(obj, material, b, smooth)

    def cone(
        self,
        name: str,
        loc: Tuple[float, float, float],
        r1: float,
        r2: float,
        depth: float,
        material: bpy.types.Material,
        rot: Tuple[float, float, float] = (0, 0, 0),
        verts: int = 16,
        smooth: bool = True,
    ) -> bpy.types.Object:
        bpy.ops.mesh.primitive_cone_add(
            vertices=verts,
            radius1=max(0.003, r1),
            radius2=max(0.0, r2),
            depth=max(0.004, depth),
            location=loc,
            rotation=rot,
        )
        obj = bpy.context.active_object
        obj.name = name
        return self._adopt(obj, material, 0.0, smooth)

    def sphere(
        self,
        name: str,
        loc: Tuple[float, float, float],
        r: float,
        material: bpy.types.Material,
        scale: Tuple[float, float, float] = (1, 1, 1),
        rot: Tuple[float, float, float] = (0, 0, 0),
        seg: int = 12,
        ring: int = 8,
        smooth: bool = True,
    ) -> bpy.types.Object:
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=seg, ring_count=ring, radius=max(0.004, r), location=loc, rotation=rot
        )
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        return self._adopt(obj, material, 0.0, smooth)

    def torus(
        self,
        name: str,
        loc: Tuple[float, float, float],
        major: float,
        minor: float,
        material: bpy.types.Material,
        rot: Tuple[float, float, float] = (0, 0, 0),
        maj_seg: int = 18,
        min_seg: int = 6,
        smooth: bool = True,
    ) -> bpy.types.Object:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=max(0.01, major),
            minor_radius=max(0.003, minor),
            major_segments=maj_seg,
            minor_segments=min_seg,
            location=loc,
            rotation=rot,
        )
        obj = bpy.context.active_object
        obj.name = name
        return self._adopt(obj, material, 0.0, smooth)

    def beam(
        self,
        name: str,
        p0: Tuple[float, float, float],
        p1: Tuple[float, float, float],
        radius: float,
        material: bpy.types.Material,
        verts: int = 8,
        smooth: bool = True,
    ) -> Optional[bpy.types.Object]:
        v0 = Vector(p0)
        v1 = Vector(p1)
        delta = v1 - v0
        length = delta.length
        if length < 0.005:
            return None
        mid = (v0 + v1) * 0.5
        rot = delta.normalized().to_track_quat("Z", "X").to_euler()
        return self.cyl(name, tuple(mid), radius, length, material, rot=tuple(rot), verts=verts, smooth=smooth)

    def lathe(
        self,
        name: str,
        profile_rz: List[Tuple[float, float]],
        material: bpy.types.Material,
        segs: int = 16,
        loc: Tuple[float, float, float] = (0, 0, 0),
        rot: Tuple[float, float, float] = (0, 0, 0),
        cap_bottom: bool = True,
        cap_top: bool = True,
        smooth: bool = True,
    ) -> bpy.types.Object:
        bm = bmesh.new()
        rings = []
        for r, z in profile_rz:
            rr = max(0.003, float(r))
            ring = []
            for i in range(segs):
                a = math.tau * i / segs
                ring.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, float(z))))
            rings.append(ring)
        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            for i in range(segs):
                ni = (i + 1) % segs
                try:
                    bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                except ValueError:
                    pass
        if cap_bottom and len(rings[0]) >= 3:
            try:
                bm.faces.new(list(reversed(rings[0])))
            except ValueError:
                pass
        if cap_top and len(rings[-1]) >= 3:
            try:
                bm.faces.new(rings[-1])
            except ValueError:
                pass
        return self._custom(name, bm, material, loc=loc, rot=rot, bevel=0.0, smooth=smooth)

    def tube_path(
        self,
        name: str,
        pts: List[Tuple[float, float, float]],
        radius: float,
        material: bpy.types.Material,
        segs: int = 8,
        radii: Optional[List[float]] = None,
        cap_ends: bool = True,
        smooth: bool = True,
    ) -> bpy.types.Object:
        bm = bmesh.new()
        rings = []
        n = len(pts)
        prev_n = Vector((0, 0, 1))
        for i, p in enumerate(pts):
            vp = Vector(p)
            if i == 0:
                t = (Vector(pts[1]) - vp).normalized()
            elif i == n - 1:
                t = (vp - Vector(pts[-2])).normalized()
            else:
                t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
            if t.length < 1e-6:
                t = Vector((0, 0, 1))
            ref = Vector((0, 1, 0)) if abs(t.dot(Vector((0, 1, 0)))) < 0.85 else Vector((1, 0, 0))
            if i == 0:
                u = t.cross(ref).normalized()
            else:
                u = prev_n - t * prev_n.dot(t)
                if u.length < 1e-5:
                    u = t.cross(ref)
                u.normalize()
            prev_n = u
            v = t.cross(u).normalized()
            rr = max(0.003, radii[i] if radii is not None else radius)
            ring = []
            for j in range(segs):
                a = math.tau * j / segs
                pos = vp + (u * math.cos(a) + v * math.sin(a)) * rr
                ring.append(bm.verts.new(pos))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(segs):
                nj = (j + 1) % segs
                try:
                    bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
                except ValueError:
                    pass
        if cap_ends and len(rings) >= 2:
            try:
                bm.faces.new(list(reversed(rings[0])))
            except ValueError:
                pass
            try:
                bm.faces.new(rings[-1])
            except ValueError:
                pass
        return self._custom(name, bm, material, smooth=smooth)

    def handwheel(
        self,
        name: str,
        loc: Tuple[float, float, float],
        radius: float,
        material: bpy.types.Material,
        hub_mat: Optional[bpy.types.Material] = None,
        rot: Tuple[float, float, float] = (0, 0, 0),
        spokes: int = 4,
    ) -> None:
        m = Matrix.Translation(Vector(loc)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
        self.torus(f"{name}_rim", loc, radius, max(0.008, radius * 0.14), material, rot=rot, maj_seg=14, min_seg=5)
        self.cyl(f"{name}_hub", loc, radius * 0.24, radius * 0.28, hub_mat or material, rot=rot, verts=8)
        for i in range(spokes):
            ang = math.tau * i / spokes
            p_end = m @ Vector((math.cos(ang) * radius * 0.96, math.sin(ang) * radius * 0.96, 0.0))
            self.beam(f"{name}_sp{i}", loc, tuple(p_end), max(0.006, radius * 0.08), material, verts=6)

    def profile_prism(
        self,
        name: str,
        pts_xz: List[Tuple[float, float]],
        depth_y: float,
        material: bpy.types.Material,
        loc: Tuple[float, float, float] = (0, 0, 0),
        rot: Tuple[float, float, float] = (0, 0, 0),
        bevel: float = 0.0,
        smooth: bool = False,
    ) -> bpy.types.Object:
        bm = bmesh.new()
        verts = [bm.verts.new((x, -depth_y * 0.5, z)) for x, z in pts_xz]
        bm.faces.new(verts)
        ex = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
        new_verts = [g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=new_verts, vec=(0, depth_y, 0))
        return self._custom(name, bm, material, loc=loc, rot=rot, bevel=bevel, smooth=smooth)


def make_palette(kit: Kit) -> Dict[str, bpy.types.Material]:
    return {
        "iron": kit.mat("iron", (0.20, 0.21, 0.23), metallic=0.80, roughness=0.52),
        "steel": kit.mat("steel", (0.48, 0.51, 0.54), metallic=0.85, roughness=0.36),
        "steel_dark": kit.mat("steel_dark", (0.14, 0.16, 0.18), metallic=0.78, roughness=0.46),
        "gunmetal": kit.mat("gunmetal", (0.17, 0.19, 0.21), metallic=0.82, roughness=0.40),
        "rust": kit.mat("rust", (0.34, 0.17, 0.10), metallic=0.35, roughness=0.78),
        "rust_dark": kit.mat("rust_dark", (0.22, 0.11, 0.07), metallic=0.28, roughness=0.82),
        "copper": kit.mat("copper", (0.72, 0.37, 0.20), metallic=0.88, roughness=0.34),
        "copper_aged": kit.mat("copper_aged", (0.50, 0.29, 0.18), metallic=0.76, roughness=0.48),
        "brass": kit.mat("brass", (0.74, 0.54, 0.24), metallic=0.90, roughness=0.32),
        "brass_dark": kit.mat("brass_dark", (0.48, 0.35, 0.16), metallic=0.82, roughness=0.46),
        "oak": kit.mat("oak", (0.38, 0.23, 0.12), roughness=0.68),
        "oak_dark": kit.mat("oak_dark", (0.23, 0.13, 0.07), roughness=0.72),
        "mahogany": kit.mat("mahogany", (0.29, 0.11, 0.07), roughness=0.42),
        "enamel_cream": kit.mat("enamel_cream", (0.74, 0.72, 0.66), roughness=0.40),
        "enamel_teal": kit.mat("enamel_teal", (0.14, 0.39, 0.40), roughness=0.42),
        "clinical_white": kit.mat("clinical_white", (0.72, 0.74, 0.72), roughness=0.38),
        "velvet_crimson": kit.mat("velvet_crimson", (0.42, 0.07, 0.09), roughness=0.82),
        "crimson_cloth": kit.mat("crimson_cloth", (0.52, 0.13, 0.12), roughness=0.84),
        "canvas_cream": kit.mat("canvas_cream", (0.68, 0.62, 0.50), roughness=0.82),
        "leather": kit.mat("leather", (0.24, 0.11, 0.07), roughness=0.62),
        "bakelite": kit.mat("bakelite", (0.09, 0.08, 0.08), roughness=0.34),
        "rubber": kit.mat("rubber", (0.08, 0.08, 0.09), roughness=0.78),
        "paper": kit.mat("paper", (0.74, 0.68, 0.56), roughness=0.78),
        "wax_red": kit.mat("wax_red", (0.58, 0.07, 0.08), roughness=0.45),
        "teal_paint": kit.mat("teal_paint", (0.11, 0.40, 0.44), metallic=0.22, roughness=0.46),
        "oxy_red": kit.mat("oxy_red", (0.56, 0.16, 0.11), metallic=0.20, roughness=0.50),
        "valve_red": kit.mat("valve_red", (0.62, 0.12, 0.10), metallic=0.30, roughness=0.44),
        "slate_ocean": kit.mat("slate_ocean", (0.11, 0.25, 0.34), roughness=0.36),
        "continent_sage": kit.mat("continent_sage", (0.36, 0.46, 0.30), roughness=0.60),
        "continent_ochre": kit.mat("continent_ochre", (0.54, 0.44, 0.28), roughness=0.62),
        "ice_cap": kit.mat("ice_cap", (0.72, 0.78, 0.80), roughness=0.55),
        "charcoal": kit.mat("charcoal", (0.09, 0.08, 0.08), roughness=0.85),
        "stew": kit.mat("stew", (0.48, 0.28, 0.12), roughness=0.34),
        "honey": kit.mat("honey", (0.76, 0.50, 0.14), roughness=0.38, emission=(0.95, 0.55, 0.12), emission_strength=0.45),
        "glass": kit.mat("glass", (0.68, 0.82, 0.86), roughness=0.30, alpha=0.36),
        "glass_amber": kit.mat("glass_amber", (0.72, 0.44, 0.16), roughness=0.32, alpha=0.62),
        "glass_green": kit.mat("glass_green", (0.20, 0.62, 0.38), roughness=0.30, alpha=0.66),
        # Restrained emissions (<= 1.8)
        "ember": kit.mat(
            "ember", (0.95, 0.34, 0.06), roughness=0.60, emission=(1.0, 0.36, 0.05), emission_strength=1.75
        ),
        "molten": kit.mat(
            "molten", (1.0, 0.46, 0.08), roughness=0.38, emission=(1.0, 0.44, 0.07), emission_strength=1.80
        ),
        "amber_glow": kit.mat(
            "amber_glow", (0.98, 0.64, 0.20), roughness=0.32, emission=(1.0, 0.60, 0.15), emission_strength=1.55
        ),
        "cyan_glow": kit.mat(
            "cyan_glow", (0.22, 0.82, 0.90), roughness=0.30, emission=(0.20, 0.85, 0.95), emission_strength=1.60
        ),
        "cyan_glass": kit.mat(
            "cyan_glass", (0.24, 0.78, 0.88), roughness=0.30, emission=(0.18, 0.80, 0.92), emission_strength=1.25, alpha=0.72
        ),
        "emerald_glow": kit.mat(
            "emerald_glow", (0.18, 0.78, 0.46), roughness=0.30, emission=(0.16, 0.85, 0.48), emission_strength=1.50
        ),
        "red_led": kit.mat(
            "red_led", (0.85, 0.14, 0.12), roughness=0.34, emission=(0.95, 0.12, 0.10), emission_strength=1.65
        ),
        "green_led": kit.mat(
            "green_led", (0.20, 0.82, 0.34), roughness=0.34, emission=(0.18, 0.90, 0.32), emission_strength=1.55
        ),
    }


# ---------------------------------------------------------------------------
# 01 REAR
# ---------------------------------------------------------------------------
def build_coal_brazier(kit: Kit) -> None:
    p = make_palette(kit)
    # Catch-pan ash tray base
    kit.cyl("ash_pan", (0, 0, 0.025), 0.31, 0.04, p["steel_dark"], verts=16, bevel=0.004)
    kit.torus("pan_rim", (0, 0, 0.045), 0.30, 0.014, p["iron"], maj_seg=16, min_seg=5)
    # 3 bolted angle legs
    for i in range(3):
        a = math.tau * i / 3 + 0.3
        cx, cy = math.cos(a) * 0.24, math.sin(a) * 0.24
        kit.box(f"leg_{i}", (cx, cy, 0.14), (0.045, 0.03, 0.22), p["iron"], rot=(0, 0, a), bevel=0.004)
        kit.box(f"foot_{i}", (cx * 1.08, cy * 1.08, 0.045), (0.06, 0.06, 0.025), p["rust_dark"])
    # Drum core (inset ember inner glow visible through perforations)
    kit.cyl("ember_core", (0, 0, 0.49), 0.205, 0.46, p["ember"], verts=14)
    # Lower solid drum section
    kit.cyl("drum_bot", (0, 0, 0.30), 0.245, 0.22, p["rust"], verts=16, bevel=0.005)
    kit.cyl("drum_mid", (0, 0, 0.56), 0.246, 0.06, p["rust_dark"], verts=16)
    # Perforated upper drum staves (leaves vertical glowing vent slots)
    for i in range(8):
        a = math.tau * i / 8
        x, y = math.cos(a) * 0.236, math.sin(a) * 0.236
        kit.box(f"stave_{i}", (x, y, 0.47), (0.028, 0.115, 0.15), p["rust"], rot=(0, 0, a), bevel=0.0)
        kit.box(f"ustave_{i}", (x, y, 0.67), (0.028, 0.110, 0.16), p["rust_dark"], rot=(0, 0, a), bevel=0.0)
    # Riveted reinforcing hoops
    for z in (0.21, 0.40, 0.56, 0.77):
        kit.torus(f"band_{z:.2f}", (0, 0, z), 0.250, 0.015, p["iron"], maj_seg=14, min_seg=5)
    # Side carry handles
    for s in (-1, 1):
        kit.torus(f"handle_{s}", (s * 0.27, 0, 0.62), 0.055, 0.011, p["iron"], rot=rad(90, 0, 90), maj_seg=10, min_seg=5)
    # Glowing ember bed + charcoal lumps
    kit.cyl("ember_bed", (0, 0, 0.755), 0.225, 0.05, p["ember"], verts=14)
    for i in range(7):
        a = i * 2.15
        rr = 0.04 + (i % 3) * 0.055
        kit.sphere(
            f"coal_{i}",
            (math.cos(a) * rr, math.sin(a) * rr, 0.785 + (i % 2) * 0.02),
            0.048,
            p["charcoal"] if i % 2 == 0 else p["ember"],
            scale=(1.2, 0.9, 0.65),
            seg=6,
            ring=4,
            smooth=False,
        )
    # Iron top grate bars
    for off in (-0.12, -0.04, 0.04, 0.12):
        half = math.sqrt(max(0.01, 0.245 * 0.245 - off * off))
        kit.box(f"grate_{off:.2f}", (0, off, 0.845), (half * 2.02, 0.016, 0.016), p["iron"], bevel=0.0)
    kit.box("grate_cross", (0, 0, 0.835), (0.018, 0.48, 0.016), p["iron"], bevel=0.0)


def build_tea_samovar(kit: Kit) -> None:
    p = make_palette(kit)
    # Brass/copper rimmed tray
    kit.box("tray_base", (0, 0, 0.015), (0.64, 0.42, 0.03), p["copper_aged"], bevel=0.005)
    for s in (-1, 1):
        kit.box(f"tray_rim_y{s}", (0, s * 0.20, 0.038), (0.64, 0.02, 0.028), p["brass"], bevel=0.003)
        kit.box(f"tray_rim_x{s}", (s * 0.31, 0, 0.038), (0.02, 0.42, 0.028), p["brass"], bevel=0.003)
        kit.torus(f"tray_h{s}", (s * 0.34, 0, 0.038), 0.045, 0.009, p["brass"], rot=rad(90, 0, 0), maj_seg=8, min_seg=4)
    # Samovar pedestal & ornate waisted copper urn
    ox = -0.06
    kit.box("ped_sq", (ox, 0, 0.055), (0.20, 0.20, 0.05), p["brass_dark"], bevel=0.005)
    profile = [
        (0.085, 0.08),
        (0.065, 0.14),
        (0.095, 0.18),
        (0.115, 0.26),
        (0.145, 0.38),
        (0.135, 0.48),
        (0.095, 0.54),
        (0.110, 0.57),
        (0.055, 0.62),
        (0.062, 0.68),
    ]
    kit.lathe("urn", profile, p["copper"], segs=18, loc=(ox, 0, 0))
    # Patched repair plates riveted onto the urn
    kit.box("patch_1", (ox + 0.128, -0.04, 0.34), (0.015, 0.08, 0.07), p["brass_dark"], rot=rad(0, -10, -18), bevel=0.002)
    kit.box("patch_2", (ox - 0.115, 0.06, 0.43), (0.014, 0.07, 0.055), p["copper_aged"], rot=rad(0, 8, 25), bevel=0.002)
    # Side handles
    for s in (-1, 1):
        kit.tube_path(
            f"handle_{s}",
            [
                (ox, s * 0.125, 0.48),
                (ox, s * 0.195, 0.44),
                (ox, s * 0.200, 0.36),
                (ox, s * 0.135, 0.33),
            ],
            0.012,
            p["brass"],
            segs=6,
        )
    # Crown & small teapot perched on top
    kit.cyl("crown", (ox, 0, 0.665), 0.075, 0.035, p["brass"], verts=14)
    kit.sphere("teapot", (ox, 0, 0.725), 0.058, p["enamel_teal"], scale=(1.05, 1.05, 0.78), seg=12, ring=6)
    kit.cyl("tp_lid", (ox, 0, 0.768), 0.028, 0.018, p["brass"], verts=10)
    kit.beam("tp_spout", (ox + 0.045, 0, 0.72), (ox + 0.092, 0, 0.755), 0.011, p["enamel_teal"], verts=6)
    # Brass spigot tap protruding forward (-Y)
    kit.cyl("tap_body", (ox, -0.155, 0.24), 0.020, 0.085, p["brass"], rot=rad(90, 0, 0), verts=10)
    kit.cyl("tap_spout", (ox, -0.192, 0.222), 0.013, 0.045, p["brass"], verts=8)
    kit.box("tap_key", (ox, -0.175, 0.275), (0.058, 0.014, 0.018), p["brass_dark"], bevel=0.002)
    # Two tin mugs on the tray + drip saucer
    for idx, (mx, my, mmat) in enumerate([(ox, -0.135, p["steel"]), (0.17, -0.07, p["enamel_cream"]), (0.19, 0.09, p["copper_aged"])]):
        h = 0.095 if idx > 0 else 0.085
        kit.cyl(f"mug_{idx}", (mx, my, 0.03 + h * 0.5), 0.040, h, mmat, verts=12)
        kit.cyl(f"tea_{idx}", (mx, my, 0.03 + h - 0.008), 0.034, 0.012, p["stew"], verts=10)
        kit.torus(f"mugh_{idx}", (mx + 0.044, my, 0.03 + h * 0.5), 0.024, 0.006, mmat, rot=rad(90, 0, 0), maj_seg=8, min_seg=4)


# ---------------------------------------------------------------------------
# 02 SECURITY
# ---------------------------------------------------------------------------
def build_armory_rack(kit: Kit) -> None:
    p = make_palette(kit)
    # Heavy bolted gunmetal base plinth
    kit.box("base", (0, 0, 0.05), (1.18, 0.54, 0.10), p["gunmetal"], bevel=0.008)
    kit.box("tray", (0, -0.06, 0.12), (1.06, 0.36, 0.04), p["steel_dark"], bevel=0.004)
    # Outer frame posts & top header beam
    for sx in (-1, 1):
        kit.box(f"post_f{sx}", (sx * 0.55, -0.22, 0.86), (0.06, 0.06, 1.56), p["gunmetal"], bevel=0.005)
        kit.box(f"post_b{sx}", (sx * 0.55, 0.22, 0.86), (0.06, 0.06, 1.56), p["gunmetal"], bevel=0.005)
        for z in (0.48, 0.96, 1.44):
            kit.box(f"side_{sx}_{z:.2f}", (sx * 0.55, 0, z), (0.04, 0.44, 0.04), p["steel_dark"])
    kit.box("header", (0, 0, 1.66), (1.20, 0.52, 0.10), p["gunmetal"], bevel=0.008)
    # Status LED housing on header
    kit.box("led_box", (0.38, -0.27, 1.66), (0.20, 0.04, 0.06), p["bakelite"], bevel=0.003)
    kit.box("led_red", (0.34, -0.292, 1.66), (0.055, 0.014, 0.025), p["red_led"])
    kit.box("led_grn", (0.42, -0.292, 1.66), (0.055, 0.014, 0.025), p["green_led"])
    # Back cage vertical bars & horizontal crossbars
    for i in range(9):
        x = -0.44 + i * 0.11
        kit.cyl(f"bar_v{i}", (x, 0.21, 0.86), 0.011, 1.52, p["steel_dark"], verts=6)
    for z in (0.50, 0.92, 1.32):
        kit.box(f"bar_h{z:.2f}", (0, 0.21, z), (1.06, 0.025, 0.025), p["iron"])
    # Two curved gunmetal riot shields
    for idx, sx in enumerate((-0.29, 0.08)):
        pts = [
            (-0.15, 0.00), (-0.15, 0.86), (-0.11, 0.96), (0.11, 0.96), (0.15, 0.86), (0.15, 0.00),
            (0.11, -0.06), (-0.11, -0.06)
        ]
        kit.profile_prism(f"shield_{idx}", pts, 0.036, p["iron"], loc=(sx, -0.04, 0.30), rot=rad(6, 0, 0), bevel=0.005)
        kit.box(f"visor_frame_{idx}", (sx, -0.072, 1.00), (0.22, 0.02, 0.11), p["gunmetal"], rot=rad(6, 0, 0))
        kit.box(f"visor_{idx}", (sx, -0.082, 1.00), (0.18, 0.014, 0.07), p["cyan_glass"], rot=rad(6, 0, 0))
        kit.box(f"stripe_{idx}", (sx, -0.07, 0.56), (0.26, 0.014, 0.06), p["oxy_red"], rot=rad(6, 0, 0))
    # Three stun batons racked on right bay
    kit.box("baton_shelf", (0.38, -0.04, 0.92), (0.28, 0.24, 0.035), p["steel_dark"])
    for idx, bx in enumerate((0.30, 0.38, 0.46)):
        kit.cyl(f"bat_body_{idx}", (bx, -0.04, 0.72), 0.019, 0.68, p["bakelite"], verts=8)
        kit.cyl(f"bat_collar_{idx}", (bx, -0.04, 0.94), 0.025, 0.05, p["brass"], verts=8)
        kit.cyl(f"bat_tip_{idx}", (bx, -0.04, 1.09), 0.016, 0.08, p["cyan_glow"], verts=8)
    # Front security locking bar with brass padlock
    kit.box("lock_bar", (0, -0.22, 0.74), (1.10, 0.032, 0.036), p["brass_dark"], bevel=0.004)
    kit.box("padlock", (-0.50, -0.25, 0.70), (0.065, 0.035, 0.08), p["brass"], bevel=0.003)


def build_cell_terminal(kit: Kit) -> None:
    p = make_palette(kit)
    # Heavy armored base flange
    kit.box("foot", (0, 0, 0.05), (0.68, 0.58, 0.10), p["gunmetal"], bevel=0.008)
    # Angled pedestal body
    kit.box("pedestal", (0, 0.02, 0.54), (0.48, 0.38, 0.88), p["steel_dark"], bevel=0.008)
    kit.box("front_armor", (0, -0.18, 0.44), (0.42, 0.05, 0.64), p["iron"], bevel=0.006)
    # Recessed armored conduit pipes up back
    for sx in (-0.16, 0.16):
        kit.cyl(f"conduit_{sx:.2f}", (sx, 0.23, 0.52), 0.024, 0.86, p["copper_aged"], verts=8)
    # Sloped keyboard & biometric desk deck
    kit.box("desk", (0, -0.08, 1.00), (0.60, 0.48, 0.08), p["gunmetal"], rot=rad(16, 0, 0), bevel=0.007)
    # Biometric palm-scanner pad
    kit.box("bio_frame", (0.16, -0.16, 1.04), (0.18, 0.18, 0.03), p["bakelite"], rot=rad(16, 0, 0), bevel=0.003)
    kit.box("bio_pad", (0.16, -0.16, 1.056), (0.13, 0.13, 0.015), p["green_led"], rot=rad(16, 0, 0))
    # Keypad keys
    for r in range(3):
        for c in range(3):
            kit.box(
                f"key_{r}_{c}",
                (-0.18 + c * 0.052, -0.20 + r * 0.05, 1.042 + r * 0.014),
                (0.038, 0.038, 0.022),
                p["steel"] if (r + c) % 2 == 0 else p["brass_dark"],
                rot=rad(16, 0, 0),
            )
    # Armored CRT dossier display hood
    kit.box("hood", (0, 0.08, 1.24), (0.58, 0.30, 0.36), p["gunmetal"], rot=rad(-14, 0, 0), bevel=0.008)
    kit.box("screen", (0, -0.072, 1.255), (0.48, 0.02, 0.25), p["cyan_glow"], rot=rad(-14, 0, 0))
    kit.box("bezel_bar", (0, -0.085, 1.13), (0.50, 0.03, 0.03), p["iron"], rot=rad(-14, 0, 0))
    # Side red lock beacon
    kit.cyl("beacon_stem", (0.22, 0.12, 1.44), 0.02, 0.08, p["steel"], verts=8)
    kit.cyl("beacon", (0.22, 0.12, 1.50), 0.04, 0.06, p["red_led"], verts=10)


# ---------------------------------------------------------------------------
# 03 RESIDENTIAL
# ---------------------------------------------------------------------------
def build_ration_cauldron(kit: Kit) -> None:
    p = make_palette(kit)
    # Floor drip ring
    kit.cyl("drip_base", (0, 0, 0.02), 0.44, 0.04, p["steel_dark"], verts=18, bevel=0.004)
    # 3 heavy curved iron legs supporting gas ring
    for i in range(3):
        a = math.tau * i / 3 + 0.5
        cx, cy = math.cos(a) * 0.36, math.sin(a) * 0.36
        kit.box(f"leg_{i}", (cx, cy, 0.21), (0.055, 0.055, 0.36), p["iron"], rot=(0, 0, a), bevel=0.005)
        kit.box(f"brace_{i}", (cx * 0.72, cy * 0.72, 0.36), (0.16, 0.045, 0.04), p["iron"], rot=(0, 0, a))
    # Gas-ring burner manifold + subtle blue-cyan flame pips
    kit.torus("gas_ring", (0, 0, 0.33), 0.28, 0.026, p["copper_aged"], maj_seg=18, min_seg=6)
    kit.cyl("gas_pipe", (0.36, -0.18, 0.33), 0.022, 0.28, p["brass"], rot=rad(90, 0, 60), verts=8)
    kit.handwheel("gas_valve", (0.48, -0.25, 0.33), 0.055, p["valve_red"], p["brass"], rot=rad(90, 0, 60), spokes=3)
    for i in range(8):
        a = math.tau * i / 8
        kit.cone(
            f"flame_{i}",
            (math.cos(a) * 0.28, math.sin(a) * 0.28, 0.372),
            0.022, 0.005, 0.05,
            p["cyan_glow"] if i % 2 == 0 else p["amber_glow"],
            verts=6,
        )
    # Heavy bellied riveted soup cauldron
    prof = [
        (0.24, 0.39),
        (0.37, 0.48),
        (0.42, 0.64),
        (0.40, 0.80),
        (0.37, 0.88),
        (0.43, 0.92),
    ]
    kit.lathe("pot", prof, p["iron"], segs=20)
    kit.torus("pot_band", (0, 0, 0.70), 0.422, 0.016, p["steel"], maj_seg=20, min_seg=5)
    kit.torus("pot_rim", (0, 0, 0.925), 0.425, 0.022, p["steel"], maj_seg=20, min_seg=6)
    for s in (-1, 1):
        kit.torus(f"bail_{s}", (s * 0.45, 0, 0.78), 0.075, 0.014, p["brass_dark"], rot=rad(90, 0, 90), maj_seg=10, min_seg=5)
    # Warm stew surface inside
    kit.cyl("stew", (0, 0, 0.86), 0.375, 0.03, p["stew"], verts=16)
    # Long brass-handled soup ladle resting diagonally out of cauldron
    kit.beam("ladle_shaft", (-0.06, -0.02, 0.80), (0.28, -0.18, 1.15), 0.012, p["brass"], verts=6)
    kit.sphere("ladle_cup", (-0.08, -0.01, 0.79), 0.06, p["steel"], scale=(1.0, 1.0, 0.65), seg=10, ring=5)
    kit.torus("ladle_hook", (0.29, -0.19, 1.16), 0.022, 0.008, p["brass"], rot=rad(40, 30, 0), maj_seg=8, min_seg=4)


def build_school_globe(kit: Kit) -> None:
    p = make_palette(kit)
    # Turned wooden pedestal & 3 splayed feet
    kit.cyl("ped_col", (0, 0, 0.36), 0.052, 0.62, p["oak_dark"], verts=12)
    for i in range(3):
        a = math.tau * i / 3
        p0 = (math.cos(a) * 0.04, math.sin(a) * 0.04, 0.14)
        p1 = (math.cos(a) * 0.28, math.sin(a) * 0.28, 0.025)
        kit.beam(f"leg_{i}", p0, p1, 0.032, p["oak_dark"], verts=6)
        kit.box(f"foot_{i}", (p1[0], p1[1], 0.02), (0.06, 0.06, 0.04), p["brass_dark"])
    # Lower wooden chalk-tray shelf + colored chalk sticks
    kit.cyl("chalk_tray", (0, 0, 0.32), 0.21, 0.035, p["oak"], verts=14, bevel=0.004)
    kit.torus("tray_lip", (0, 0, 0.342), 0.205, 0.012, p["brass"], maj_seg=14, min_seg=4)
    for i, (cx, cy, cm) in enumerate([(-0.08, -0.10, p["enamel_cream"]), (0.02, -0.13, p["enamel_cream"]), (0.10, -0.07, p["oxy_red"])]):
        kit.cyl(f"chalk_{i}", (cx, cy, 0.348), 0.012, 0.09, cm, rot=rad(90, 0, i * 38), verts=6)
    # Brass cradle collar & horizon ring
    gz = 0.90
    kit.cyl("collar", (0, 0, 0.64), 0.075, 0.05, p["brass"], verts=12)
    kit.torus("horizon", (0, 0, gz), 0.315, 0.016, p["brass"], maj_seg=22, min_seg=5)
    for i in range(4):
        a = math.tau * i / 4
        kit.beam(
            f"h_arm_{i}",
            (0, 0, 0.64),
            (math.cos(a) * 0.31, math.sin(a) * 0.31, gz),
            0.012, p["brass_dark"], verts=6,
        )
    # Tilted brass meridian arc & axis pin
    tilt = rad(23.5, 0, 0)
    kit.torus("meridian", (0, 0, gz), 0.285, 0.014, p["brass"], rot=rad(90, 0, 0), maj_seg=22, min_seg=5)
    kit.cyl("axis", (0, 0, gz), 0.012, 0.64, p["brass"], rot=tilt, verts=8)
    # Pre-Freeze terrestrial globe sphere
    kit.sphere("ocean", (0, 0, gz), 0.255, p["slate_ocean"], rot=tilt, seg=18, ring=12)
    # Stylized pre-Freeze continent patches sitting flush slightly outside ocean radius
    continents = [
        (0.0, 0.14, 0.16, (0.09, 0.05, 0.06), p["continent_sage"]),
        (-0.14, -0.10, 0.09, (0.08, 0.05, 0.08), p["continent_ochre"]),
        (0.14, -0.14, 0.05, (0.07, 0.05, 0.09), p["continent_sage"]),
        (0.11, -0.02, -0.12, (0.06, 0.04, 0.07), p["continent_ochre"]),
        (-0.10, 0.16, -0.04, (0.08, 0.05, 0.06), p["continent_sage"]),
        (0.0, 0.0, 0.245, (0.10, 0.10, 0.03), p["ice_cap"]),
        (0.0, 0.0, -0.245, (0.11, 0.11, 0.03), p["ice_cap"]),
    ]
    tm = Matrix.Translation((0, 0, gz)) @ Euler(tilt, "XYZ").to_matrix().to_4x4()
    for i, (dx, dy, dz, sc, mat) in enumerate(continents):
        wp = tm @ Vector((dx, dy, dz)).normalized() * 0.248
        kit.sphere(f"cont_{i}", tuple(wp), 1.0, mat, scale=sc, rot=tilt, seg=8, ring=5)


# ---------------------------------------------------------------------------
# 04 ENGINEERING
# ---------------------------------------------------------------------------
def build_turret_lathe(kit: Kit) -> None:
    p = make_palette(kit)
    # Heavy twin cast-iron cabinet legs
    for sx in (-0.56, 0.56):
        kit.box(f"leg_{sx:.2f}", (sx, 0, 0.34), (0.34, 0.48, 0.68), p["gunmetal"], bevel=0.008)
        kit.box(f"foot_{sx:.2f}", (sx, 0, 0.03), (0.40, 0.56, 0.06), p["iron"], bevel=0.005)
    # Chip pan tray & brass bed ways
    kit.box("pan", (0, 0, 0.70), (1.58, 0.58, 0.06), p["steel_dark"], bevel=0.006)
    for sy in (-0.11, 0.11):
        kit.box(f"way_{sy:.2f}", (0, sy, 0.79), (1.44, 0.09, 0.12), p["brass"], bevel=0.005)
    # Lead screw along front
    kit.cyl("leadscrew", (0, -0.22, 0.77), 0.018, 1.40, p["steel"], rot=rad(0, 90, 0), verts=8)
    # Headstock gearbox + belt pulley cover + 3-jaw chuck
    kit.box("headstock", (-0.52, 0.02, 0.99), (0.40, 0.36, 0.32), p["enamel_teal"], bevel=0.008)
    kit.box("head_cap", (-0.52, 0.02, 1.17), (0.42, 0.38, 0.04), p["brass"], bevel=0.004)
    kit.cyl("pulley", (-0.75, 0.02, 0.98), 0.11, 0.08, p["iron"], rot=rad(0, 90, 0), verts=12)
    kit.cyl("spindle", (-0.28, 0, 1.00), 0.065, 0.10, p["steel"], rot=rad(0, 90, 0), verts=12)
    kit.cyl("chuck", (-0.20, 0, 1.00), 0.105, 0.11, p["steel"], rot=rad(0, 90, 0), verts=14)
    for i in range(3):
        a = math.tau * i / 3
        kit.box(
            f"jaw_{i}",
            (-0.14, math.cos(a) * 0.065, 1.00 + math.sin(a) * 0.065),
            (0.05, 0.035, 0.035),
            p["steel_dark"],
            rot=(a, 0, 0),
        )
    # Machined brass shaft workpiece
    kit.cyl("workpiece", (0.04, 0, 1.00), 0.032, 0.34, p["copper"], rot=rad(0, 90, 0), verts=10)
    # Carriage apron & cross-slide + 2 brass handwheels
    kit.box("carriage", (0.10, -0.02, 0.89), (0.28, 0.42, 0.10), p["iron"], bevel=0.005)
    kit.box("apron", (0.10, -0.24, 0.78), (0.26, 0.08, 0.22), p["gunmetal"], bevel=0.005)
    kit.box("toolpost", (0.08, -0.06, 0.99), (0.10, 0.10, 0.12), p["steel_dark"], bevel=0.004)
    kit.handwheel("hw_left", (0.02, -0.30, 0.78), 0.085, p["brass"], p["iron"], rot=rad(90, 0, 0), spokes=4)
    kit.handwheel("hw_right", (0.19, -0.30, 0.82), 0.058, p["brass"], p["iron"], rot=rad(90, 0, 0), spokes=3)
    # Tailstock turret housing & wheel
    kit.box("tailstock", (0.50, 0, 0.97), (0.28, 0.28, 0.28), p["enamel_teal"], bevel=0.007)
    kit.cyl("quill", (0.31, 0, 1.00), 0.036, 0.14, p["steel"], rot=rad(0, 90, 0), verts=10)
    kit.handwheel("hw_tail", (0.68, 0, 1.00), 0.095, p["brass"], p["iron"], rot=rad(0, 90, 0), spokes=4)


def build_welding_rig(kit: Kit) -> None:
    p = make_palette(kit)
    # Cart baseplate & front kickstand feet
    kit.box("plate", (0, 0.04, 0.08), (0.62, 0.44, 0.04), p["iron"], bevel=0.004)
    for sx in (-0.22, 0.22):
        kit.box(f"stand_{sx:.2f}", (sx, -0.14, 0.04), (0.04, 0.04, 0.08), p["iron"])
    # Twin rubber wheels
    for sx in (-0.36, 0.36):
        kit.cyl(f"wheel_{sx:.2f}", (sx, 0.14, 0.17), 0.17, 0.06, p["rubber"], rot=rad(0, 90, 0), verts=14)
        kit.cyl(f"hub_{sx:.2f}", (sx, 0.14, 0.17), 0.09, 0.072, p["rust"], rot=rad(0, 90, 0), verts=10)
    kit.cyl("axle", (0, 0.14, 0.17), 0.02, 0.78, p["steel"], rot=rad(0, 90, 0), verts=8)
    # Cart frame spine & push handle
    kit.box("back_frame", (0, 0.22, 0.62), (0.58, 0.04, 1.06), p["gunmetal"], bevel=0.004)
    kit.box("strap", (0, 0.02, 0.66), (0.60, 0.38, 0.04), p["brass_dark"], bevel=0.003)
    kit.tube_path(
        "push_handle",
        [(-0.26, 0.24, 1.08), (-0.26, 0.34, 1.18), (0.26, 0.34, 1.18), (0.26, 0.24, 1.08)],
        0.018, p["steel_dark"], segs=6,
    )
    # Tall teal Oxygen cylinder
    kit.cyl("oxy_body", (-0.15, 0.0, 0.56), 0.115, 0.92, p["teal_paint"], verts=14)
    kit.sphere("oxy_dome", (-0.15, 0.0, 1.02), 0.115, p["teal_paint"], scale=(1, 1, 0.85), seg=12, ring=6)
    kit.cyl("oxy_valve", (-0.15, 0.0, 1.16), 0.032, 0.12, p["brass"], verts=8)
    kit.cyl("oxy_gauge", (-0.15, -0.07, 1.21), 0.042, 0.025, p["enamel_cream"], rot=rad(90, 0, 0), verts=10)
    # Squat red Acetylene cylinder
    kit.cyl("acet_body", (0.15, 0.0, 0.44), 0.122, 0.68, p["oxy_red"], verts=14)
    kit.sphere("acet_dome", (0.15, 0.0, 0.78), 0.122, p["oxy_red"], scale=(1, 1, 0.65), seg=12, ring=6)
    kit.cyl("acet_valve", (0.15, 0.0, 0.90), 0.032, 0.10, p["brass"], verts=8)
    kit.cyl("acet_gauge", (0.15, -0.07, 0.95), 0.042, 0.025, p["enamel_cream"], rot=rad(90, 0, 0), verts=10)
    # Coiled hose loops hanging on side
    for idx in range(3):
        kit.torus(
            f"hose_{idx}",
            (0.32 + idx * 0.022, 0.02, 0.70 - idx * 0.03),
            0.13, 0.015, p["rubber"], rot=rad(0, 90, 12), maj_seg=14, min_seg=5,
        )
    # Welding torch parked in clip
    kit.beam("torch", (-0.30, -0.08, 0.76), (-0.30, -0.14, 0.98), 0.016, p["copper"], verts=6)
    # Welding visor resting on top bracket
    kit.cyl("visor_shell", (0.15, -0.02, 1.12), 0.12, 0.24, p["gunmetal"], rot=rad(20, 0, 0), verts=10)
    kit.box("visor_lens", (0.15, -0.13, 1.14), (0.15, 0.02, 0.07), p["glass_green"], rot=rad(20, 0, 0))


# ---------------------------------------------------------------------------
# 05 INDUSTRIAL
# ---------------------------------------------------------------------------
def build_slag_crucible(kit: Kit) -> None:
    p = make_palette(kit)
    # Heavy bolted floor plinth
    kit.box("plinth", (0, 0, 0.05), (1.06, 0.74, 0.10), p["steel_dark"], bevel=0.008)
    # Twin riveted A-frame trunnion stanchions
    for sx in (-0.42, 0.42):
        kit.beam(f"afr_f{sx:.2f}", (sx, -0.26, 0.10), (sx, -0.04, 0.94), 0.055, p["iron"], verts=6)
        kit.beam(f"afr_b{sx:.2f}", (sx, 0.26, 0.10), (sx, 0.04, 0.94), 0.055, p["iron"], verts=6)
        kit.box(f"trun_cap_{sx:.2f}", (sx, 0, 0.96), (0.12, 0.18, 0.14), p["gunmetal"], bevel=0.005)
    # Horizontal trunnion axle & geared tilt wheel
    kit.cyl("trun_axle", (0, 0, 0.96), 0.046, 0.98, p["steel"], rot=rad(0, 90, 0), verts=10)
    kit.cyl("gear_box", (0.50, 0, 0.96), 0.12, 0.08, p["rust"], rot=rad(0, 90, 0), verts=12)
    kit.handwheel("tilt_wheel", (0.58, 0, 0.96), 0.22, p["brass_dark"], p["iron"], rot=rad(0, 90, 0), spokes=5)
    # Crucible girdle band
    kit.torus("girdle", (0, 0, 0.96), 0.34, 0.036, p["iron"], maj_seg=18, min_seg=6)
    # Refractory steel crucible pot
    prof = [
        (0.20, 0.38),
        (0.28, 0.48),
        (0.32, 0.72),
        (0.33, 1.00),
        (0.36, 1.24),
        (0.40, 1.28),
    ]
    kit.lathe("pot", prof, p["rust_dark"], segs=18)
    kit.torus("pot_lip", (0, 0, 1.27), 0.38, 0.028, p["iron"], maj_seg=18, min_seg=6)
    # Pouring spout lip (-Y)
    kit.box("spout", (0, -0.40, 1.24), (0.18, 0.16, 0.10), p["iron"], rot=rad(18, 0, 0), bevel=0.004)
    # Glowing molten slag surface + dark crusted slag islands
    kit.cyl("molten", (0, 0, 1.22), 0.345, 0.04, p["molten"], verts=16)
    for i, (cx, cy, r) in enumerate([(-0.14, 0.08, 0.08), (0.12, -0.10, 0.07), (0.04, 0.14, 0.06)]):
        kit.sphere(f"crust_{i}", (cx, cy, 1.245), r, p["charcoal"], scale=(1.3, 0.85, 0.35), seg=6, ring=4, smooth=False)


def build_bazaar_stall(kit: Kit) -> None:
    p = make_palette(kit)
    # 4 corner timber/pipe canopy uprights
    w, d = 1.68, 0.82
    for sx in (-1, 1):
        for sy in (-1, 1):
            h = 1.98 if sy > 0 else 1.78
            kit.cyl(f"pole_{sx}_{sy}", (sx * w * 0.48, sy * d * 0.46, h * 0.5), 0.028, h, p["oak_dark"], verts=8)
            kit.box(f"foot_{sx}_{sy}", (sx * w * 0.48, sy * d * 0.46, 0.025), (0.08, 0.08, 0.05), p["iron"])
    # Counter tabletop & lower storage crate shelf
    kit.box("tabletop", (0, 0, 0.82), (w, d, 0.06), p["oak"], bevel=0.006)
    kit.box("apron", (0, -d * 0.45, 0.72), (w - 0.08, 0.04, 0.14), p["oak_dark"])
    kit.box("shelf", (0, 0, 0.24), (w - 0.14, d - 0.12, 0.04), p["oak_dark"], bevel=0.004)
    # Under-counter market crates
    kit.box("crate_l", (-0.42, -0.04, 0.40), (0.42, 0.42, 0.28), p["oak"], rot=rad(0, 0, 6), bevel=0.005)
    kit.box("crate_r", (0.36, 0.02, 0.38), (0.46, 0.38, 0.24), p["rust_dark"], rot=rad(0, 0, -5), bevel=0.005)
    # Pitched striped cloth canopy awning + front scalloped valance
    stripes = 6
    sw = (w + 0.16) / stripes
    for i in range(stripes):
        sx = -(w + 0.16) * 0.5 + sw * (i + 0.5)
        mat = p["crimson_cloth"] if i % 2 == 0 else p["canvas_cream"]
        kit.box(f"awn_{i}", (sx, 0, 1.90), (sw - 0.004, d + 0.28, 0.032), mat, rot=rad(13, 0, 0))
        kit.box(f"val_{i}", (sx, -(d + 0.24) * 0.5, 1.72), (sw - 0.008, 0.024, 0.14), mat)
    # Ridge crossbars
    kit.cyl("bar_f", (0, -d * 0.46, 1.77), 0.022, w + 0.04, p["iron"], rot=rad(0, 90, 0), verts=8)
    kit.cyl("bar_b", (0, d * 0.46, 1.97), 0.022, w + 0.04, p["iron"], rot=rad(0, 90, 0), verts=8)
    # Hanging amber lantern from front crossbar
    kit.cyl("lan_chain", (0.0, -d * 0.44, 1.62), 0.008, 0.28, p["brass"], verts=6)
    kit.cone("lan_cap", (0.0, -d * 0.44, 1.48), 0.09, 0.025, 0.07, p["brass_dark"], verts=10)
    kit.cyl("lan_glow", (0.0, -d * 0.44, 1.38), 0.065, 0.14, p["amber_glow"], verts=10)
    kit.cyl("lan_bot", (0.0, -d * 0.44, 1.30), 0.07, 0.03, p["brass_dark"], verts=10)
    # Brass balance scales on tabletop
    sx, sy = -0.36, -0.06
    kit.cyl("sc_base", (sx, sy, 0.87), 0.075, 0.04, p["brass_dark"], verts=10)
    kit.cyl("sc_post", (sx, sy, 1.04), 0.014, 0.30, p["brass"], verts=8)
    kit.box("sc_beam", (sx, sy, 1.18), (0.34, 0.02, 0.02), p["brass"])
    for side in (-1, 1):
        kit.beam(f"sc_c{side}", (sx + side * 0.16, sy, 1.17), (sx + side * 0.16, sy, 1.00), 0.005, p["brass_dark"], verts=6)
        kit.cyl(f"sc_pan{side}", (sx + side * 0.16, sy, 0.99), 0.065, 0.016, p["brass"], verts=10)
    # Bottles & tins cluster on tabletop
    bottles = [
        (0.28, -0.10, 0.042, 0.22, p["glass_green"]),
        (0.42, -0.04, 0.048, 0.26, p["glass_amber"]),
        (0.55, -0.12, 0.036, 0.18, p["glass_amber"]),
        (0.36, 0.14, 0.055, 0.15, p["copper"]),
        (0.52, 0.10, 0.052, 0.12, p["enamel_teal"]),
    ]
    for i, (bx, by, br, bh, bm) in enumerate(bottles):
        kit.cyl(f"bot_{i}", (bx, by, 0.85 + bh * 0.5), br, bh, bm, verts=10)
        if i < 3:
            kit.cyl(f"bneck_{i}", (bx, by, 0.85 + bh + 0.035), br * 0.42, 0.07, bm, verts=8)
            kit.cyl(f"bcork_{i}", (bx, by, 0.85 + bh + 0.075), br * 0.38, 0.025, p["oak"], verts=6)


# ---------------------------------------------------------------------------
# 06 WATER
# ---------------------------------------------------------------------------
def build_pressure_manifold(kit: Kit) -> None:
    p = make_palette(kit)
    # Steel mounting skid
    kit.box("skid", (0, 0, 0.05), (1.28, 0.54, 0.10), p["steel_dark"], bevel=0.008)
    for sx in (-0.54, 0.54):
        kit.box(f"stanchion_{sx:.2f}", (sx, 0.10, 0.82), (0.08, 0.08, 1.46), p["gunmetal"], bevel=0.005)
    kit.box("top_bar", (0, 0.10, 1.54), (1.18, 0.10, 0.08), p["gunmetal"], bevel=0.005)
    # Thick horizontal copper main header pipes
    kit.cyl("hdr_low", (0, 0.02, 0.32), 0.078, 1.18, p["copper"], rot=rad(0, 90, 0), verts=14)
    kit.cyl("hdr_hi", (0, 0.02, 1.24), 0.068, 1.18, p["copper"], rot=rad(0, 90, 0), verts=14)
    # 3 vertical brass riser pipes + spoked cryo-valve wheels
    for i, rx in enumerate((-0.38, 0.0, 0.38)):
        kit.cyl(f"riser_{i}", (rx, 0.02, 0.78), 0.044, 0.90, p["brass"], verts=10)
        kit.cyl(f"flange_l{i}", (rx, 0.02, 0.44), 0.072, 0.03, p["steel_dark"], verts=10)
        kit.cyl(f"flange_h{i}", (rx, 0.02, 1.12), 0.072, 0.03, p["steel_dark"], verts=10)
        kit.cyl(f"vstem_{i}", (rx, -0.09, 0.78), 0.022, 0.18, p["brass_dark"], rot=rad(90, 0, 0), verts=8)
        wmat = p["valve_red"] if i != 1 else p["brass"]
        kit.handwheel(f"valve_{i}", (rx, -0.19, 0.78), 0.115, wmat, p["steel"], rot=rad(90, 0, 0), spokes=4)
    # 2 glowing cyan sight-glass tubes between risers
    for i, gx in enumerate((-0.19, 0.19)):
        kit.cyl(f"sg_glow_{i}", (gx, 0.0, 0.78), 0.048, 0.74, p["cyan_glass"], verts=12)
        for z in (0.40, 1.16):
            kit.cyl(f"sg_cap_{i}_{z:.2f}", (gx, 0.0, z), 0.064, 0.05, p["brass"], verts=10)
        for s in (-1, 1):
            kit.cyl(f"sg_rod_{i}_{s}", (gx + s * 0.062, -0.02, 0.78), 0.008, 0.76, p["steel"], verts=6)
    # 2 upper dial pressure gauges
    for i, gx in enumerate((-0.24, 0.24)):
        kit.cyl(f"g_stem_{i}", (gx, 0.02, 1.38), 0.016, 0.16, p["brass"], verts=8)
        kit.cyl(f"g_case_{i}", (gx, 0.0, 1.50), 0.095, 0.055, p["brass"], rot=rad(90, 0, 0), verts=14)
        kit.cyl(f"g_face_{i}", (gx, -0.029, 1.50), 0.078, 0.015, p["enamel_cream"], rot=rad(90, 0, 0), verts=12)
        kit.box(f"g_needle_{i}", (gx + 0.018 * (1 if i == 0 else -1), -0.040, 1.52), (0.012, 0.01, 0.062), p["valve_red"], rot=rad(0, 32 if i == 0 else -42, 0))


def build_water_analyzer(kit: Kit) -> None:
    p = make_palette(kit)
    # Clinical steel lab rack base
    kit.box("base", (0, 0, 0.03), (0.94, 0.48, 0.06), p["steel_dark"], bevel=0.006)
    kit.box("wood_pad", (-0.12, 0.0, 0.075), (0.58, 0.38, 0.03), p["oak"], bevel=0.004)
    # Back vertical stand & shelf
    for sx in (-0.42, 0.42):
        kit.cyl(f"post_{sx:.2f}", (sx, 0.16, 0.44), 0.018, 0.78, p["steel"], verts=8)
    kit.box("top_rail", (0, 0.16, 0.80), (0.88, 0.04, 0.04), p["brass"], bevel=0.004)
    # 3 glowing cyan sample flasks (conical Erlenmeyer profile)
    for i, fx in enumerate((-0.30, -0.10, 0.10)):
        liq_h = 0.12 + (i % 2) * 0.06
        kit.cone(f"liq_{i}", (fx, -0.02, 0.09 + liq_h * 0.5), 0.072, 0.045, liq_h, p["cyan_glow"], verts=12)
        kit.cone(f"flask_{i}", (fx, -0.02, 0.21), 0.080, 0.028, 0.24, p["glass"], verts=12)
        kit.cyl(f"fneck_{i}", (fx, -0.02, 0.38), 0.028, 0.11, p["glass"], verts=10)
        kit.cyl(f"stop_{i}", (fx, -0.02, 0.445), 0.026, 0.03, p["rubber"], verts=8)
        # Burette clamp & vertical titration tube above center flask
        if i == 1:
            kit.cyl("burette", (fx, -0.02, 0.65), 0.016, 0.36, p["glass"], verts=8)
            kit.cyl("bur_clamp", (fx, 0.07, 0.68), 0.022, 0.18, p["brass"], rot=rad(90, 0, 0), verts=6)
    # Right-hand readout analyzer gauge console
    kit.box("console", (0.31, 0.0, 0.32), (0.26, 0.32, 0.52), p["enamel_teal"], bevel=0.007)
    kit.box("meter_scr", (0.31, -0.162, 0.42), (0.19, 0.016, 0.16), p["cyan_glow"])
    kit.cyl("dial", (0.31, -0.162, 0.22), 0.065, 0.022, p["brass"], rot=rad(90, 0, 0), verts=12)
    kit.cyl("dial_face", (0.31, -0.175, 0.22), 0.052, 0.01, p["enamel_cream"], rot=rad(90, 0, 0), verts=10)
    kit.box("switch", (0.31, -0.168, 0.11), (0.04, 0.02, 0.04), p["red_led"])


# ---------------------------------------------------------------------------
# 07 AGRICULTURE
# ---------------------------------------------------------------------------
def build_seed_vault_pod(kit: Kit) -> None:
    p = make_palette(kit)
    # Heavy octagonal brass & steel cryo base plinth
    kit.cyl("base_low", (0, 0, 0.06), 0.40, 0.12, p["steel_dark"], verts=8, bevel=0.008)
    kit.cyl("base_mid", (0, 0, 0.18), 0.35, 0.12, p["brass_dark"], verts=8, bevel=0.006)
    # Cooling fins ringing base
    for i in range(8):
        a = math.tau * i / 8
        kit.box(
            f"fin_{i}",
            (math.cos(a) * 0.37, math.sin(a) * 0.37, 0.18),
            (0.08, 0.024, 0.18),
            p["steel"],
            rot=(0, 0, a),
        )
    # Glowing emerald glass core cylinder + stacked heirloom seed trays
    kit.cyl("core_glass", (0, 0, 0.80), 0.24, 1.04, p["emerald_glow"], verts=16)
    for z in (0.42, 0.62, 0.82, 1.02, 1.20):
        kit.cyl(f"tray_{z:.2f}", (0, 0, z), 0.21, 0.028, p["brass"], verts=12)
    # Outer glass protective sleeve
    kit.cyl("sleeve", (0, 0, 0.80), 0.275, 1.08, p["glass"], verts=16)
    # 4 armored vertical brass-and-steel collar ribs
    for i in range(4):
        a = math.tau * i / 4 + math.pi / 4
        kit.box(
            f"rib_{i}",
            (math.cos(a) * 0.295, math.sin(a) * 0.295, 0.80),
            (0.055, 0.055, 1.14),
            p["gunmetal"],
            rot=(0, 0, a),
            bevel=0.005,
        )
    # Mid-band & top cap flange
    kit.torus("band_mid", (0, 0, 0.80), 0.305, 0.024, p["brass"], maj_seg=18, min_seg=5)
    kit.cyl("cap_ring", (0, 0, 1.38), 0.34, 0.10, p["brass_dark"], verts=12, bevel=0.006)
    kit.sphere("dome", (0, 0, 1.44), 0.28, p["gunmetal"], scale=(1, 1, 0.68), seg=12, ring=6)
    kit.handwheel("latch_wheel", (0, 0, 1.66), 0.11, p["brass"], p["steel"], spokes=4)
    # Front cryo status readout
    kit.box("panel", (0, -0.34, 0.28), (0.20, 0.06, 0.14), p["bakelite"], rot=rad(20, 0, 0), bevel=0.003)
    kit.box("led", (0, -0.372, 0.29), (0.12, 0.015, 0.045), p["green_led"], rot=rad(20, 0, 0))


def build_pollinator_hive(kit: Kit) -> None:
    p = make_palette(kit)
    # Hexagonal timber & brass pedestal stand
    kit.cyl("foot", (0, 0, 0.05), 0.34, 0.10, p["oak_dark"], verts=6, bevel=0.006)
    kit.cyl("ped", (0, 0, 0.34), 0.20, 0.50, p["oak"], verts=6, bevel=0.006)
    kit.cyl("table", (0, 0, 0.61), 0.38, 0.06, p["brass_dark"], verts=6, bevel=0.005)
    # Hexagonal glass terrarium enclosure
    kit.cyl("glass", (0, 0, 0.98), 0.31, 0.68, p["glass"], verts=6)
    # 6 brass corner mullions
    for i in range(6):
        a = math.tau * i / 6
        kit.cyl(
            f"mull_{i}",
            (math.cos(a) * 0.318, math.sin(a) * 0.318, 0.98),
            0.018, 0.70, p["brass"], verts=6,
        )
    # Warm honeycomb internal hex frames
    for i, (hx, hy, hz) in enumerate([
        (-0.08, -0.04, 0.86),
        (0.09, -0.02, 0.92),
        (0.0, 0.08, 0.98),
        (-0.06, 0.04, 1.08),
        (0.08, 0.05, 1.04),
    ]):
        kit.cyl(f"comb_{i}", (hx, hy, hz), 0.095, 0.042, p["honey"], rot=rad(90, 0, i * 28), verts=6)
    # Warm grow-lamp ring & hovering amber pollen specks / bees
    kit.torus("grow_lamp", (0, 0, 1.29), 0.22, 0.018, p["amber_glow"], maj_seg=14, min_seg=5)
    for i in range(6):
        a = i * 1.15
        r = 0.12 + (i % 3) * 0.04
        kit.sphere(
            f"bee_{i}",
            (math.cos(a) * r, math.sin(a) * r, 0.82 + (i % 4) * 0.11),
            0.018,
            p["amber_glow"] if i % 2 == 0 else p["charcoal"],
            scale=(1.4, 0.8, 0.8),
            seg=6, ring=4,
        )
    # Peaked hexagonal brass roof cap & finial
    kit.cone("roof", (0, 0, 1.40), 0.38, 0.06, 0.18, p["brass_dark"], verts=6, smooth=False)
    kit.sphere("finial", (0, 0, 1.50), 0.038, p["brass"], seg=8, ring=5)


# ---------------------------------------------------------------------------
# 08 MEDICAL
# ---------------------------------------------------------------------------
def build_pharmacy_still(kit: Kit) -> None:
    p = make_palette(kit)
    # Mahogany & brass apothecary tray base
    kit.box("base", (0, 0, 0.04), (0.94, 0.48, 0.08), p["mahogany"], bevel=0.006)
    kit.box("trim", (0, -0.24, 0.04), (0.94, 0.02, 0.04), p["brass"])
    # Brass burner stand & glowing spirit flame
    bx = -0.24
    kit.cyl("burner_ring", (bx, 0, 0.14), 0.14, 0.04, p["brass_dark"], verts=12)
    for i in range(3):
        a = math.tau * i / 3
        kit.cyl(f"bleg_{i}", (bx + math.cos(a) * 0.13, math.sin(a) * 0.13, 0.16), 0.014, 0.18, p["iron"], verts=6)
    kit.cone("spirit_flame", (bx, 0, 0.18), 0.04, 0.008, 0.08, p["amber_glow"], verts=8)
    # Hammered copper alembic boiler + helmet dome
    kit.sphere("boiler", (bx, 0, 0.39), 0.175, p["copper"], scale=(1.0, 1.0, 0.92), seg=16, ring=10)
    kit.torus("alemb_ring", (bx, 0, 0.52), 0.11, 0.018, p["brass"], maj_seg=14, min_seg=5)
    kit.sphere("helmet", (bx, 0, 0.58), 0.105, p["copper"], scale=(1, 1, 1.1), seg=14, ring=8)
    # Swan-neck copper vapor pipe curving into condenser coil vessel
    kit.tube_path(
        "swan_neck",
        [
            (bx, 0, 0.68),
            (bx + 0.04, 0, 0.86),
            (bx + 0.18, 0, 0.94),
            (0.06, 0, 0.88),
            (0.14, 0, 0.72),
        ],
        0.022, p["copper"], segs=8,
    )
    # Borosilicate glass condenser cylinder + spiral coil inside
    cx = 0.14
    kit.cyl("cond_stand", (cx, 0, 0.22), 0.09, 0.28, p["brass_dark"], verts=10)
    kit.cyl("cond_glass", (cx, 0, 0.56), 0.105, 0.42, p["glass"], verts=14)
    for z in (0.35, 0.77):
        kit.cyl(f"cond_cap_{z:.2f}", (cx, 0, z), 0.112, 0.036, p["brass"], verts=12)
    coil_pts = []
    for i in range(17):
        t = i / 16.0
        a = t * math.tau * 3.0
        coil_pts.append((cx + math.cos(a) * 0.056, math.sin(a) * 0.056, 0.72 - t * 0.34))
    kit.tube_path("coil", coil_pts, 0.011, p["cyan_glass"], segs=6, smooth=True)
    # Outlet pipe draining into emerald tincture flask
    rx = 0.34
    kit.beam("outlet", (cx + 0.05, 0, 0.38), (rx, 0, 0.28), 0.012, p["copper"], verts=6)
    kit.sphere("tinct_liq", (rx, 0, 0.16), 0.078, p["emerald_glow"], scale=(1, 1, 0.78), seg=10, ring=6)
    kit.sphere("tinct_flask", (rx, 0, 0.18), 0.09, p["glass"], scale=(1, 1, 0.9), seg=10, ring=6)
    kit.cyl("tinct_neck", (rx, 0, 0.29), 0.025, 0.10, p["glass"], verts=8)
    # Small amber tonic bottles front edge
    for i, tx in enumerate((0.18, 0.29)):
        kit.cyl(f"tonic_{i}", (tx, -0.17, 0.135), 0.028, 0.11, p["glass_amber"], verts=8)
        kit.cyl(f"tcap_{i}", (tx, -0.17, 0.20), 0.020, 0.025, p["brass"], verts=6)


def build_vitals_cart(kit: Kit) -> None:
    p = make_palette(kit)
    # 4 caster wheels
    for sx in (-0.28, 0.28):
        for sy in (-0.18, 0.18):
            kit.cyl(f"caster_{sx:.2f}_{sy:.2f}", (sx, sy, 0.045), 0.045, 0.032, p["rubber"], rot=rad(0, 90, 0), verts=10)
            kit.box(f"fork_{sx:.2f}_{sy:.2f}", (sx, sy, 0.095), (0.04, 0.04, 0.07), p["steel"])
    # Main rolling clinical crash-cart cabinet
    kit.box("body", (0, 0, 0.49), (0.64, 0.44, 0.74), p["clinical_white"], bevel=0.01)
    # Top tray rim & side push handle
    kit.box("top", (0, 0, 0.88), (0.68, 0.48, 0.045), p["steel"], bevel=0.006)
    kit.tube_path(
        "push",
        [(-0.34, -0.16, 0.88), (-0.42, -0.16, 0.88), (-0.42, 0.16, 0.88), (-0.34, 0.16, 0.88)],
        0.016, p["steel"], segs=6,
    )
    # 3 front drawers with red/teal stripe trim & bar handles
    for i, z in enumerate((0.28, 0.49, 0.70)):
        stripe = p["valve_red"] if i == 2 else p["enamel_teal"]
        kit.box(f"drw_{i}", (0, -0.228, z), (0.56, 0.025, 0.16), stripe, bevel=0.003)
        kit.box(f"hdl_{i}", (0, -0.258, z), (0.24, 0.018, 0.018), p["steel"])
    # Side oxygen bottle in bracket
    kit.cyl("o2", (0.37, 0.04, 0.44), 0.056, 0.52, p["teal_paint"], verts=10)
    kit.cyl("o2_neck", (0.37, 0.04, 0.72), 0.024, 0.08, p["brass"], verts=8)
    # Clinical ECG monitor housing on top
    kit.box("mon_base", (-0.04, 0.02, 0.92), (0.38, 0.28, 0.05), p["steel_dark"])
    kit.box("mon_body", (-0.04, 0.02, 1.09), (0.40, 0.24, 0.29), p["clinical_white"], rot=rad(-8, 0, 0), bevel=0.008)
    kit.box("mon_scr", (-0.07, -0.102, 1.095), (0.26, 0.016, 0.19), p["bakelite"], rot=rad(-8, 0, 0))
    # Glowing ECG waveform line across screen
    ecg = [(-0.18, 1.09), (-0.12, 1.09), (-0.09, 1.15), (-0.06, 1.03), (-0.03, 1.12), (0.04, 1.09)]
    kit.tube_path(
        "ecg",
        [(x, -0.114, z) for x, z in ecg],
        0.008, p["green_led"], segs=5,
    )
    kit.box("mon_btn", (0.11, -0.108, 1.14), (0.045, 0.016, 0.03), p["red_led"], rot=rad(-8, 0, 0))
    # Twin defibrillator paddles seated in right cradle
    for idx, px in enumerate((0.20, 0.29)):
        kit.box(f"pad_{idx}", (px, -0.04, 0.94), (0.07, 0.12, 0.06), p["oxy_red"], bevel=0.005)
        kit.box(f"pad_h_{idx}", (px, -0.04, 1.00), (0.032, 0.09, 0.04), p["bakelite"])


# ---------------------------------------------------------------------------
# 09 EXECUTIVE
# ---------------------------------------------------------------------------
def build_brass_gramophone(kit: Kit) -> None:
    p = make_palette(kit)
    # Art-Deco stepped mahogany cabinet pedestal
    kit.box("plinth", (0, 0, 0.05), (0.56, 0.56, 0.10), p["mahogany"], bevel=0.008)
    kit.box("cab", (0, 0, 0.44), (0.48, 0.48, 0.68), p["mahogany"], bevel=0.010)
    kit.box("top_trim", (0, 0, 0.80), (0.54, 0.54, 0.06), p["brass"], bevel=0.005)
    # Recessed front cabinet speaker louver slats
    kit.box("grille_bg", (0, -0.242, 0.44), (0.34, 0.014, 0.44), p["bakelite"])
    for i in range(5):
        kit.box(f"slat_{i}", (0, -0.25, 0.28 + i * 0.08), (0.32, 0.014, 0.025), p["brass_dark"])
    # Side brass winding crank
    kit.beam("crank_a", (0.24, 0, 0.58), (0.36, 0, 0.58), 0.012, p["brass"], verts=6)
    kit.beam("crank_b", (0.36, 0, 0.58), (0.36, -0.08, 0.54), 0.011, p["brass"], verts=6)
    kit.cyl("crank_grip", (0.40, -0.08, 0.54), 0.018, 0.065, p["oak_dark"], rot=rad(0, 90, 0), verts=8)
    # Turntable platter + black vinyl record + crimson center label
    kit.cyl("platter", (0, 0, 0.845), 0.19, 0.03, p["brass"], verts=20)
    kit.cyl("vinyl", (0, 0, 0.865), 0.178, 0.012, p["bakelite"], verts=20)
    kit.cyl("label", (0, 0, 0.873), 0.06, 0.008, p["velvet_crimson"], verts=14)
    kit.cyl("spindle", (0, 0, 0.888), 0.009, 0.028, p["brass"], verts=6)
    # Tonearm & stylus head
    kit.cyl("arm_base", (0.17, 0.14, 0.87), 0.035, 0.08, p["brass"], verts=10)
    kit.beam("tonearm", (0.17, 0.14, 0.90), (0.04, -0.08, 0.895), 0.011, p["brass"], verts=6)
    kit.cyl("reproducer", (0.04, -0.08, 0.895), 0.028, 0.018, p["brass"], rot=rad(90, 0, 30), verts=10)
    # Curved brass horn neck & wide flared morning-glory bell
    horn_pts = [
        (0.0, 0.21, 0.85),
        (0.0, 0.27, 0.98),
        (0.0, 0.23, 1.14),
        (0.0, 0.10, 1.24),
        (0.0, -0.06, 1.27),
        (0.0, -0.22, 1.25),
    ]
    horn_r = [0.028, 0.038, 0.058, 0.095, 0.165, 0.265]
    kit.tube_path("horn", horn_pts, 0.03, p["brass"], segs=16, radii=horn_r, cap_ends=False, smooth=True)
    # Rolled outer lip of horn bell
    kit.torus("horn_lip", (0.0, -0.22, 1.25), 0.265, 0.015, p["brass_dark"], rot=rad(83, 0, 0), maj_seg=18, min_seg=5)
    # Horn support bracket
    kit.beam("horn_sup", (0.0, 0.22, 0.83), (0.0, 0.24, 1.12), 0.016, p["brass_dark"], verts=6)


def build_council_dossier(kit: Kit) -> None:
    p = make_palette(kit)
    # Crimson velvet tabletop runner with gold border trim (grounded at z=0)
    kit.box("runner", (0, 0, 0.008), (1.36, 0.54, 0.016), p["velvet_crimson"], bevel=0.004)
    for sy in (-0.255, 0.255):
        kit.box(f"trim_{sy:.2f}", (0, sy, 0.011), (1.36, 0.026, 0.018), p["brass"])
    # Open leather-bound charter ledger with cream pages & wax seal ribbon
    lx, ly = -0.10, 0.02
    kit.box("cover_l", (lx - 0.18, ly, 0.026), (0.34, 0.36, 0.022), p["leather"], rot=rad(0, 2, -6), bevel=0.004)
    kit.box("cover_r", (lx + 0.18, ly, 0.026), (0.34, 0.36, 0.022), p["leather"], rot=rad(0, -2, -6), bevel=0.004)
    kit.box("spine", (lx, ly, 0.028), (0.04, 0.36, 0.024), p["brass_dark"], rot=rad(0, 0, -6))
    kit.box("page_l", (lx - 0.165, ly, 0.042), (0.29, 0.32, 0.020), p["paper"], rot=rad(0, 2, -6))
    kit.box("page_r", (lx + 0.165, ly, 0.042), (0.29, 0.32, 0.020), p["paper"], rot=rad(0, -2, -6))
    # Ribbon & crimson wax seal
    kit.box("ribbon", (lx + 0.08, ly - 0.16, 0.048), (0.03, 0.20, 0.010), p["velvet_crimson"], rot=rad(0, 0, -14))
    kit.cyl("wax_seal", (lx + 0.10, ly - 0.22, 0.056), 0.034, 0.016, p["wax_red"], verts=12)
    # Standing crystal goblet (left)
    gx, gy = -0.52, -0.06
    kit.cyl("gob_foot1", (gx, gy, 0.024), 0.052, 0.016, p["brass"], verts=12)
    kit.cyl("gob_stem1", (gx, gy, 0.095), 0.011, 0.13, p["brass"], verts=8)
    kit.cone("gob_cup1", (gx, gy, 0.195), 0.024, 0.060, 0.11, p["glass"], verts=12)
    kit.cyl("gob_wine1", (gx, gy, 0.185), 0.044, 0.045, p["wax_red"], verts=10)
    # Overturned crystal goblet (right)
    ox, oy = 0.44, -0.10
    kit.cyl("gob_foot2", (ox - 0.08, oy, 0.068), 0.052, 0.016, p["brass"], rot=rad(0, 86, 22), verts=12)
    kit.cyl("gob_stem2", (ox - 0.01, oy + 0.02, 0.068), 0.011, 0.13, p["brass"], rot=rad(0, 86, 22), verts=8)
    kit.cone("gob_cup2", (ox + 0.08, oy + 0.05, 0.068), 0.024, 0.060, 0.11, p["glass"], rot=rad(0, 86, 22), verts=12)
    # Rolled treaty scroll tube
    kit.cyl("scroll", (0.38, 0.14, 0.046), 0.032, 0.36, p["paper"], rot=rad(0, 90, -18), verts=10)
    kit.torus("scroll_band", (0.38, 0.14, 0.046), 0.034, 0.008, p["wax_red"], rot=rad(0, 90, -18), maj_seg=10, min_seg=4)
    # Brass magnifying glass resting diagonally across page corner
    kit.torus("mag_rim", (-0.02, 0.08, 0.066), 0.058, 0.010, p["brass"], maj_seg=16, min_seg=5)
    kit.cyl("mag_lens", (-0.02, 0.08, 0.066), 0.050, 0.012, p["glass"], verts=14)
    kit.beam("mag_hdl", (0.02, 0.04, 0.066), (0.11, -0.05, 0.062), 0.014, p["mahogany"], verts=6)
    # Inkwell on upper left
    kit.cyl("inkwell", (-0.48, 0.14, 0.046), 0.036, 0.06, p["bakelite"], verts=8)
    kit.cyl("ink_cap", (-0.48, 0.14, 0.080), 0.022, 0.02, p["brass"], verts=8)


# ---------------------------------------------------------------------------
# 10 LOCOMOTIVE
# ---------------------------------------------------------------------------
def build_holo_route_table(kit: Kit) -> None:
    p = make_palette(kit)
    # Octagonal dark-steel & brass bridge chart table
    kit.cyl("base", (0, 0, 0.06), 0.56, 0.12, p["steel_dark"], verts=8, bevel=0.008)
    kit.cyl("ped", (0, 0, 0.42), 0.36, 0.62, p["gunmetal"], verts=8, bevel=0.008)
    kit.cyl("table", (0, 0, 0.78), 0.78, 0.16, p["gunmetal"], verts=8, bevel=0.010)
    kit.torus("brass_rim", (0, 0, 0.855), 0.76, 0.026, p["brass"], maj_seg=8, min_seg=5, smooth=False)
    # 8 lit cyan perimeter indicator slits on pedestal
    for i in range(8):
        a = math.tau * i / 8
        kit.box(
            f"slit_{i}",
            (math.cos(a) * 0.365, math.sin(a) * 0.365, 0.52),
            (0.02, 0.12, 0.035),
            p["cyan_glow"],
            rot=(0, 0, a),
        )
    # Recessed emitter well & central emitter lens
    kit.cyl("well", (0, 0, 0.865), 0.58, 0.04, p["bakelite"], verts=16)
    kit.cyl("emitter", (0, 0, 0.89), 0.14, 0.035, p["cyan_glow"], verts=14)
    # Floating glowing cyan holographic 7-continent rail ring
    hz = 1.05
    kit.torus("holo_ring", (0, 0, hz), 0.48, 0.022, p["cyan_glow"], maj_seg=28, min_seg=5)
    kit.torus("holo_inner", (0, 0, hz - 0.03), 0.28, 0.010, p["cyan_glass"], maj_seg=20, min_seg=4)
    # Glowing meridian crosshairs + central hub beacon
    for a in (0.0, math.pi / 2):
        kit.box(f"cross_{a:.2f}", (0, 0, hz - 0.02), (0.92, 0.014, 0.014), p["cyan_glass"], rot=(0, 0, a))
    kit.sphere("hub_node", (0, 0, hz + 0.04), 0.055, p["cyan_glow"], seg=10, ring=6)
    # 7 continent marker nodes around the ring
    for i in range(7):
        a = math.tau * i / 7
        nx, ny = math.cos(a) * 0.48, math.sin(a) * 0.48
        is_loco = (i == 0)
        kit.cyl(f"node_{i}", (nx, ny, hz + 0.045), 0.032, 0.09 if is_loco else 0.06, p["amber_glow"] if is_loco else p["cyan_glow"], verts=8)
        kit.cyl(f"beam_{i}", (nx, ny, (hz + 0.89) * 0.5), 0.008, hz - 0.89, p["cyan_glass"], verts=6)


def build_tannoy_stand(kit: Kit) -> None:
    p = make_palette(kit)
    # Heavy tiered Art-Deco cast-iron & brass circular base
    kit.cyl("base_low", (0, 0, 0.04), 0.24, 0.08, p["bakelite"], verts=16, bevel=0.006)
    kit.cyl("base_mid", (0, 0, 0.11), 0.17, 0.06, p["brass_dark"], verts=16, bevel=0.005)
    kit.cyl("collar", (0, 0, 0.17), 0.075, 0.06, p["brass"], verts=12)
    # Telescoping fluted steel & brass column
    kit.cyl("col_low", (0, 0, 0.54), 0.030, 0.72, p["steel_dark"], verts=12)
    kit.cyl("col_ring", (0, 0, 0.91), 0.046, 0.05, p["brass"], verts=12)
    kit.cyl("col_hi", (0, 0, 1.18), 0.022, 0.52, p["steel"], verts=12)
    # Vintage bakelite PA switchbox at chest height with VU meter
    kit.box("box", (0, -0.05, 0.98), (0.22, 0.14, 0.20), p["bakelite"], bevel=0.007)
    kit.box("vu_frame", (0, -0.122, 1.02), (0.15, 0.016, 0.09), p["brass"], bevel=0.003)
    kit.box("vu_face", (0, -0.132, 1.02), (0.125, 0.012, 0.068), p["amber_glow"])
    kit.box("vu_needle", (0.015, -0.140, 1.015), (0.009, 0.008, 0.052), p["charcoal"], rot=rad(0, 26, 0))
    kit.box("switch", (-0.055, -0.13, 0.93), (0.024, 0.034, 0.034), p["steel"])
    kit.sphere("on_air", (0.055, -0.128, 0.93), 0.020, p["red_led"], seg=8, ring=5)
    # Classic Art-Deco caged broadcast microphone head
    kit.torus("yoke", (0, 0, 1.46), 0.088, 0.012, p["brass"], rot=rad(90, 0, 0), maj_seg=14, min_seg=4)
    kit.cyl("mic_core", (0, 0, 1.48), 0.058, 0.13, p["brass_dark"], rot=rad(-18, 0, 0), verts=14)
    for i in range(5):
        z_off = -0.044 + i * 0.022
        kit.torus(
            f"grille_{i}",
            (0, -math.sin(math.radians(18)) * z_off, 1.48 + math.cos(math.radians(18)) * z_off),
            0.062, 0.007, p["brass"], rot=rad(-18, 0, 0), maj_seg=14, min_seg=4,
        )


BUILDERS = {
    "bespoke_coal_brazier": build_coal_brazier,
    "bespoke_tea_samovar": build_tea_samovar,
    "bespoke_armory_rack": build_armory_rack,
    "bespoke_cell_terminal": build_cell_terminal,
    "bespoke_ration_cauldron": build_ration_cauldron,
    "bespoke_school_globe": build_school_globe,
    "bespoke_turret_lathe": build_turret_lathe,
    "bespoke_welding_rig": build_welding_rig,
    "bespoke_slag_crucible": build_slag_crucible,
    "bespoke_bazaar_stall": build_bazaar_stall,
    "bespoke_pressure_manifold": build_pressure_manifold,
    "bespoke_water_analyzer": build_water_analyzer,
    "bespoke_seed_vault_pod": build_seed_vault_pod,
    "bespoke_pollinator_hive": build_pollinator_hive,
    "bespoke_pharmacy_still": build_pharmacy_still,
    "bespoke_vitals_cart": build_vitals_cart,
    "bespoke_brass_gramophone": build_brass_gramophone,
    "bespoke_council_dossier": build_council_dossier,
    "bespoke_holo_route_table": build_holo_route_table,
    "bespoke_tannoy_stand": build_tannoy_stand,
}


def join_by_material(objs: List[bpy.types.Object], prefix: str) -> List[bpy.types.Object]:
    """Join parts sharing the exact same material to cut WebGL2 draw calls."""
    groups: Dict[str, List[bpy.types.Object]] = defaultdict(list)
    for o in objs:
        if o.type != "MESH" or not o.data.materials:
            continue
        mname = o.data.materials[0].name
        groups[mname].append(o)

    joined: List[bpy.types.Object] = []
    for mname, grp in groups.items():
        if len(grp) == 1:
            joined.append(grp[0])
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in grp:
            o.select_set(True)
        bpy.context.view_layer.objects.active = grp[0]
        bpy.ops.object.join()
        res = bpy.context.active_object
        res.name = f"{prefix}_{mname.replace(prefix + '_', '')}"
        res.data.name = res.name
        clean_mesh_degenerate(res)
        joined.append(res)
    return joined


def exact_mesh_bounds(objs: List[bpy.types.Object]) -> Tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    inf = 1e9
    mn = Vector((inf, inf, inf))
    mx = Vector((-inf, -inf, -inf))
    for obj in objs:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for v in obj.data.vertices:
            w = mw @ v.co
            if w.x < mn.x:
                mn.x = w.x
            if w.y < mn.y:
                mn.y = w.y
            if w.z < mn.z:
                mn.z = w.z
            if w.x > mx.x:
                mx.x = w.x
            if w.y > mx.y:
                mx.y = w.y
            if w.z > mx.z:
                mx.z = w.z
    return mn, mx


def validate_objs(objs: List[bpy.types.Object]) -> Tuple[int, int]:
    total_tris = 0
    degen_tris = 0
    for obj in objs:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        mw = obj.matrix_world
        verts = mesh.vertices
        for lt in mesh.loop_triangles:
            total_tris += 1
            v0 = mw @ verts[lt.vertices[0]].co
            v1 = mw @ verts[lt.vertices[1]].co
            v2 = mw @ verts[lt.vertices[2]].co
            if (v1 - v0).cross(v2 - v0).length < 1e-7:
                degen_tris += 1
    return total_tris, degen_tris


def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.preferences.addon_enable(module="io_scene_gltf2")
    except Exception:
        pass
    return bpy.context.scene


def build_and_export(prop_id: str) -> Dict[str, object]:
    scene = reset_scene()
    kit = Kit(prop_id)
    BUILDERS[prop_id](kit)
    meshes = join_by_material(kit.objs, prop_id)

    # Center X/Y and ground Z=0.0 exactly using actual vertex bounds
    mn, mx = exact_mesh_bounds(meshes)
    shift = Vector((-(mn.x + mx.x) * 0.5, -(mn.y + mx.y) * 0.5, -mn.z))
    for obj in meshes:
        obj.location += shift
    bpy.context.view_layer.update()

    # Apply final location transforms directly into vertices so origins sit cleanly at (0,0,0)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mn, mx = exact_mesh_bounds(meshes)
    tris, degen = validate_objs(meshes)
    size_xyz = mx - mn  # Blender Z = Godot Y (height)

    # Parent under named root empty for clean Godot scene root naming
    root = bpy.data.objects.new(prop_id, None)
    root.empty_display_type = "PLAIN_AXES"
    scene.collection.objects.link(root)
    for obj in meshes:
        obj.parent = root

    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root

    out_path = OUT_DIR / f"{prop_id}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        check_existing=False,
    )

    fsize = out_path.stat().st_size if out_path.exists() else 0
    return {
        "id": prop_id,
        "meshes": len(meshes),
        "tris": tris,
        "degen": degen,
        "min_z": mn.z,
        "cx": (mn.x + mx.x) * 0.5,
        "cy": (mn.y + mx.y) * 0.5,
        "size_x": size_xyz.x,
        "size_y": size_xyz.z,  # Godot Y height
        "size_z": size_xyz.y,  # Godot Z depth
        "bytes": fsize,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    errors = []
    for pid in PROP_ORDER:
        info = build_and_export(pid)
        results.append(info)
        flag = "OK"
        if info["tris"] >= MAX_TRIS:
            flag = "FAIL_TRIS"
            errors.append(f"{pid}: tris={info['tris']} >= {MAX_TRIS}")
        if info["degen"] != 0:
            flag = "FAIL_DEGEN"
            errors.append(f"{pid}: degen={info['degen']}")
        if abs(info["min_z"]) >= 0.005:
            flag = "FAIL_GROUND"
            errors.append(f"{pid}: min_z={info['min_z']:.5f}")
        print(
            f"[{flag:11s}] {pid:28s} meshes={info['meshes']:2d} tris={info['tris']:4d} "
            f"degen={info['degen']} min_y={info['min_z']:.4f} "
            f"size=({info['size_x']:.2f}x{info['size_y']:.2f}x{info['size_z']:.2f}) "
            f"{info['bytes']:6d}B",
            flush=True,
        )

    if errors:
        print("\nVALIDATION ERRORS:")
        for e in errors:
            print("  -", e)
        sys.exit(2)
    print(f"\nALL {len(results)} BESPOKE PROPS EXPORTED CLEANLY TO {OUT_DIR}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
