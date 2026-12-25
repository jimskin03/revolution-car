"""Headless Blender builder for the 39 bespoke Last Meridian characters (Godot 4.8 NpcManager).

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_3d_characters.py -- --samples 64 --bake-res 512
  blender -b -P blender/colab_gpu/build_3d_characters.py -- --only commander,voss,mara
  blender -b -P blender/colab_gpu/build_3d_characters.py -- --render-sheet

Geometry-only dry run (no Cycles bake, no render):
  blender -b --factory-startup -P blender/colab_gpu/build_3d_characters.py -- --bake-res 0 --samples 1

Every character is a RIGID articulated hierarchy (no skinning) that matches the
existing Godot limb layout exactly, so npc_manager.gd's procedural swing works:

  CharacterRig
    Pelvis            (0, 0.68, 0)   [glTF Y-up]
      Spine           (0, 0.16, 0)
        Head          (0, 0.54, 0)
        ArmL          (0, 0.46, -0.26)
        ArmR          (0, 0.46,  0.26)
      LegL            (0, 0.00, -0.11)
      LegR            (0, 0.00,  0.11)

Each limb is an Empty whose origin sits on its joint; the limb meshes are parented
to it, so rotating ArmL/ArmR/LegL/LegR swings the whole limb around the shoulder/hip.

Exports one .glb per character into models/3d/characters/ for commander + the 38
cast/crowd sprite ids, plus the aliases ilya.glb (= pilot_1) and priya.glb (= stoker_1).

Material names deliberately avoid the substrings npc_manager.gd recolours at runtime
("coat", "scarf", "skin", "head", "boot", "pant", "hair", "hat") so every bespoke
palette survives in Godot.
"""
from __future__ import annotations

import argparse
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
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

OUT_DIR = MODELS_3D_DIR / "characters"
PREVIEW_DIR = OUT_DIR / "previews"

# Godot joint layout (Blender Z-up coordinates; glTF export converts to Y-up).
PELVIS_Z = 0.68
JOINTS_LOCAL: Dict[str, Tuple[str, Tuple[float, float, float]]] = {
    # name: (parent, local offset)
    "Pelvis": ("CharacterRig", (0.0, 0.0, PELVIS_Z)),
    "Spine": ("Pelvis", (0.0, 0.0, 0.16)),
    "Head": ("Spine", (0.0, 0.0, 0.54)),
    "ArmL": ("Spine", (0.0, 0.26, 0.46)),
    "ArmR": ("Spine", (0.0, -0.26, 0.46)),
    "LegL": ("Pelvis", (0.0, 0.11, 0.0)),
    "LegR": ("Pelvis", (0.0, -0.11, 0.0)),
}

# ---------------------------------------------------------------- palettes
SKIN = {
    "fair": (0.91, 0.76, 0.63),
    "light": (0.85, 0.66, 0.50),
    "tan": (0.76, 0.55, 0.38),
    "olive": (0.70, 0.52, 0.36),
    "brown": (0.52, 0.34, 0.23),
    "deep": (0.38, 0.24, 0.17),
    "pale": (0.86, 0.80, 0.74),
}
LOCKS = {
    "black": (0.06, 0.05, 0.05),
    "dark": (0.14, 0.09, 0.06),
    "brown": (0.28, 0.17, 0.10),
    "auburn": (0.45, 0.18, 0.09),
    "ginger": (0.62, 0.30, 0.10),
    "grey": (0.55, 0.55, 0.55),
    "white": (0.84, 0.84, 0.82),
    "blonde": (0.72, 0.58, 0.32),
}

# Each spec: bespoke outfit. Optional keys documented inline.
CHARACTERS: Dict[str, Dict[str, object]] = {
    # ---- Commander -------------------------------------------------------
    "commander": dict(skin="light", locks="dark", outfit=(0.62, 0.36, 0.12), legs=(0.16, 0.15, 0.14),
                      shoes=(0.10, 0.08, 0.07), style="greatcoat", headwear="cap", cap=(0.30, 0.20, 0.12),
                      neckwrap=(0.60, 0.12, 0.10), trim=(0.80, 0.62, 0.28), bulk=1.06, gear=["satchel"]),
    # ---- Security & Brig -------------------------------------------------
    "dara": dict(skin="deep", locks="black", outfit=(0.16, 0.21, 0.27), legs=(0.12, 0.15, 0.19),
                 shoes=(0.05, 0.05, 0.06), style="uniform", headwear="officer_cap", cap=(0.12, 0.15, 0.19),
                 trim=(0.78, 0.62, 0.28), gear=["shoulder_armor", "belt", "badge"]),
    "guard_1": dict(skin="tan", locks="dark", outfit=(0.17, 0.22, 0.28), legs=(0.13, 0.16, 0.20),
                    shoes=(0.05, 0.05, 0.06), style="armor", headwear="riot_helmet", cap=(0.10, 0.12, 0.15),
                    visor=(0.20, 0.32, 0.42), bulk=1.12, gear=["chest_plate", "baton", "belt"]),
    "guard_2": dict(skin="brown", locks="black", outfit=(0.20, 0.25, 0.31), legs=(0.14, 0.17, 0.21),
                    shoes=(0.05, 0.05, 0.06), style="armor", headwear="riot_helmet", cap=(0.14, 0.15, 0.17),
                    visor=(0.45, 0.30, 0.12), bulk=1.16, gear=["chest_plate", "baton", "belt", "shoulder_armor"]),
    "prisoner_1": dict(skin="light", locks="brown", outfit=(0.42, 0.44, 0.46), legs=(0.40, 0.42, 0.44),
                       shoes=(0.20, 0.18, 0.16), style="jumpsuit", headwear="short", gear=["patch"], stubble=True),
    "prisoner_2": dict(skin="brown", locks="black", scale=1.012, outfit=(0.36, 0.37, 0.38), legs=(0.34, 0.35, 0.36),
                       shoes=(0.18, 0.16, 0.15), style="jumpsuit", headwear="shaved", gear=["patch"], bulk=1.12),
    "prisoner_3": dict(skin="olive", locks="grey", outfit=(0.47, 0.46, 0.44), legs=(0.44, 0.43, 0.41),
                       shoes=(0.20, 0.18, 0.16), style="jumpsuit", headwear="beanie", cap=(0.30, 0.30, 0.30),
                       gear=["patch"], stubble=True, bulk=0.94),
    # ---- Tail & Kids -----------------------------------------------------
    "juno": dict(skin="fair", locks="black", outfit=(0.62, 0.20, 0.14), legs=(0.20, 0.18, 0.17),
                 shoes=(0.12, 0.09, 0.07), style="quilted", headwear="knit_cap", cap=(0.25, 0.22, 0.24),
                 neckwrap=(0.80, 0.62, 0.25), bulk=1.08),
    "sef": dict(skin="tan", locks="white", outfit=(0.40, 0.30, 0.22), legs=(0.22, 0.20, 0.18),
                shoes=(0.12, 0.10, 0.08), style="overcoat", headwear="short", neckwrap=(0.45, 0.40, 0.32),
                beard=True, gear=["cane", "patch"], bulk=0.96, stoop=True),
    "tail_1": dict(skin="brown", locks="dark", outfit=(0.36, 0.30, 0.26), legs=(0.22, 0.20, 0.19),
                   shoes=(0.12, 0.10, 0.09), style="layered", headwear="hood", bulk=1.05, gear=["patch"]),
    "tail_2": dict(skin="light", locks="ginger", outfit=(0.30, 0.33, 0.30), legs=(0.24, 0.22, 0.20),
                   shoes=(0.14, 0.11, 0.09), style="layered", headwear="beanie", cap=(0.50, 0.22, 0.16),
                   neckwrap=(0.55, 0.48, 0.36), gear=["patch"], bulk=1.0),
    "tail_3": dict(skin="deep", locks="black", outfit=(0.28, 0.26, 0.30), legs=(0.20, 0.19, 0.20),
                   shoes=(0.10, 0.09, 0.08), style="layered", headwear="hood", neckwrap=(0.35, 0.30, 0.22),
                   gear=["patch", "satchel"], bulk=1.1),
    "child_1": dict(skin="light", locks="ginger", outfit=(0.80, 0.42, 0.14), legs=(0.22, 0.24, 0.30),
                    shoes=(0.16, 0.10, 0.08), style="puffy", headwear="knit_cap", cap=(0.20, 0.36, 0.50),
                    neckwrap=(0.85, 0.78, 0.55), scale=0.68, bulk=1.12),
    "child_2": dict(skin="brown", locks="black", outfit=(0.36, 0.46, 0.30), legs=(0.26, 0.22, 0.20),
                    shoes=(0.12, 0.09, 0.07), style="puffy", headwear="knit_cap", cap=(0.62, 0.18, 0.18),
                    neckwrap=(0.80, 0.70, 0.30), scale=0.67, bulk=1.10),
    # ---- Residential -----------------------------------------------------
    "nia": dict(skin="deep", locks="black", outfit=(0.24, 0.42, 0.29), legs=(0.20, 0.20, 0.22),
                shoes=(0.12, 0.09, 0.07), style="sweater", headwear="bun", neckwrap=(0.78, 0.55, 0.22)),
    "ana": dict(skin="tan", locks="brown", outfit=(0.42, 0.35, 0.54), legs=(0.24, 0.22, 0.26),
                shoes=(0.14, 0.10, 0.08), style="cardigan", headwear="bun", glasses=True, gear=["satchel"]),
    "worker_1": dict(skin="tan", locks="dark", outfit=(0.31, 0.36, 0.29), legs=(0.22, 0.22, 0.22),
                     shoes=(0.10, 0.09, 0.08), style="jacket", headwear="cap", cap=(0.26, 0.28, 0.24), gear=["belt"]),
    "worker_2": dict(skin="light", locks="brown", outfit=(0.40, 0.32, 0.24), legs=(0.20, 0.20, 0.24),
                     shoes=(0.12, 0.10, 0.08), style="jacket", headwear="hood", gear=["satchel"]),
    "worker_3": dict(skin="brown", locks="black", outfit=(0.28, 0.32, 0.40), legs=(0.18, 0.19, 0.22),
                     shoes=(0.10, 0.09, 0.08), style="jacket", headwear="beanie", cap=(0.55, 0.45, 0.25),
                     neckwrap=(0.60, 0.25, 0.18), bulk=1.04),
    # ---- Guild & Industrial ----------------------------------------------
    "mara": dict(skin="tan", locks="dark", outfit=(0.46, 0.26, 0.12), legs=(0.20, 0.18, 0.16),
                 shoes=(0.10, 0.08, 0.06), style="utility", headwear="short", gear=["goggles_forehead", "wrench", "belt", "harness"],
                 bulk=1.05),
    "roxy": dict(skin="light", locks="auburn", outfit=(0.46, 0.20, 0.26), legs=(0.16, 0.15, 0.16),
                 shoes=(0.08, 0.07, 0.07), style="jacket", headwear="short", neckwrap=(0.20, 0.20, 0.22),
                 gear=["pauldron"], bulk=0.98),
    "boris": dict(skin="fair", locks="grey", outfit=(0.36, 0.30, 0.22), legs=(0.30, 0.27, 0.22),
                  shoes=(0.10, 0.09, 0.08), style="overalls", headwear="hardhat", cap=(0.85, 0.62, 0.12),
                  beard=True, bulk=1.22, gear=["belt"]),
    "engineer_1": dict(skin="olive", locks="dark", outfit=(0.50, 0.30, 0.15), legs=(0.46, 0.28, 0.14),
                       shoes=(0.10, 0.08, 0.06), style="jumpsuit", headwear="cap", cap=(0.30, 0.22, 0.14),
                       gear=["harness", "belt"]),
    "technician_1": dict(skin="light", locks="dark", outfit=(0.34, 0.36, 0.38), legs=(0.32, 0.34, 0.36),
                         shoes=(0.08, 0.08, 0.09), style="insulated", headwear="weld_visor", cap=(0.22, 0.24, 0.26),
                         bulk=1.12, gear=["belt"]),
    # ---- Water & Agri ----------------------------------------------------
    "kenji": dict(skin="fair", locks="black", outfit=(0.30, 0.42, 0.47), legs=(0.20, 0.24, 0.27),
                  shoes=(0.12, 0.16, 0.16), style="slicker", headwear="hood_down", rubber_shoes=True,
                  gear=["gauge_pack", "belt"]),
    "water_tech_1": dict(skin="tan", locks="brown", outfit=(0.22, 0.38, 0.45), legs=(0.22, 0.36, 0.42),
                         shoes=(0.10, 0.12, 0.13), style="overalls", headwear="short", rubber_shoes=True,
                         gear=["respirator"]),
    "lucia": dict(skin="tan", locks="dark", outfit=(0.80, 0.76, 0.64), legs=(0.30, 0.26, 0.20),
                   shoes=(0.16, 0.12, 0.08), style="apron", apron=(0.34, 0.42, 0.22), headwear="wide_brim",
                   cap=(0.62, 0.52, 0.30), sleeves_rolled=True, gear=["pouch"]),
    "grower_1": dict(skin="brown", locks="black", outfit=(0.62, 0.58, 0.46), legs=(0.26, 0.24, 0.20),
                     shoes=(0.14, 0.11, 0.08), style="apron", apron=(0.28, 0.40, 0.24), headwear="short",
                     gear=["gloves", "pouch"]),
    "grower_2": dict(skin="light", locks="blonde", outfit=(0.55, 0.52, 0.42), legs=(0.24, 0.26, 0.22),
                     shoes=(0.14, 0.11, 0.08), style="apron", apron=(0.36, 0.46, 0.28), headwear="bun",
                     gear=["gloves", "pouch", "watering_can"]),
    # ---- Medical ---------------------------------------------------------
    "amara": dict(skin="light", locks="dark", outfit=(0.90, 0.90, 0.87), legs=(0.22, 0.26, 0.28),
                  shoes=(0.10, 0.10, 0.11), style="doctor", headwear="bun", gear=["stethoscope", "cross_badge"]),
    "yusuf": dict(skin="brown", locks="black", outfit=(0.20, 0.50, 0.46), legs=(0.19, 0.47, 0.43),
                  shoes=(0.85, 0.85, 0.84), style="scrubs", headwear="short", gear=["clipboard"]),
    "patient_1": dict(skin="pale", locks="grey", outfit=(0.62, 0.72, 0.70), legs=(0.60, 0.70, 0.68),
                      shoes=(0.40, 0.40, 0.40), style="gown", headwear="short", gear=["blanket"], bulk=0.95),
    "patient_2": dict(skin="pale", locks="brown", outfit=(0.70, 0.76, 0.74), legs=(0.66, 0.72, 0.70),
                      shoes=(0.42, 0.40, 0.40), style="gown", headwear="short", gear=["blanket", "bandage"], bulk=0.92),
    "patient_3": dict(skin="pale", locks="white", outfit=(0.58, 0.68, 0.68), legs=(0.56, 0.66, 0.66),
                      shoes=(0.38, 0.38, 0.38), style="gown", headwear="short", gear=["blanket"], stoop=True, bulk=0.9),
    # ---- Executive, Stewards & Loco ---------------------------------------
    "voss": dict(skin="fair", locks="white", outfit=(0.12, 0.11, 0.14), legs=(0.10, 0.10, 0.12),
                 shoes=(0.05, 0.05, 0.06), style="luxury", headwear="swept", trim=(0.75, 0.76, 0.78), bulk=1.02),
    "tomas": dict(skin="light", locks="grey", outfit=(0.40, 0.20, 0.18), legs=(0.20, 0.18, 0.16),
                  shoes=(0.10, 0.08, 0.06), style="vest", shirt=(0.78, 0.74, 0.66), glasses=True,
                  gear=["book", "satchel"]),
    "steward_1": dict(skin="tan", locks="dark", outfit=(0.42, 0.10, 0.14), legs=(0.08, 0.08, 0.09),
                      shoes=(0.04, 0.04, 0.04), style="waistcoat", shirt=(0.92, 0.90, 0.86), headwear="short",
                      bowtie=(0.08, 0.07, 0.08), gear=["tray"]),
    "pilot_1": dict(skin="light", locks="grey", outfit=(0.16, 0.20, 0.28), legs=(0.12, 0.14, 0.20),
                    shoes=(0.05, 0.05, 0.06), style="uniform", headwear="peaked_cap", cap=(0.12, 0.14, 0.20),
                    trim=(0.80, 0.64, 0.28), gear=["epaulets", "badge"], mustache=True),
    "stoker_1": dict(skin="brown", locks="black", outfit=(0.78, 0.36, 0.08), legs=(0.20, 0.19, 0.18),
                     shoes=(0.08, 0.07, 0.07), style="pressure", headwear="pressure_helmet", cap=(0.24, 0.23, 0.22),
                     visor=(1.0, 0.62, 0.16), bulk=1.25, gear=["tank", "belt"]),
}

ALIASES = {"ilya": "pilot_1", "priya": "stoker_1"}

EXPORT_ORDER: List[str] = list(CHARACTERS.keys()) + list(ALIASES.keys())


# ---------------------------------------------------------------- helpers
class Builder:
    def __init__(self, cid: str, spec: Dict[str, object]):
        self.cid = cid
        self.spec = spec
        self.s = float(spec.get("scale", 1.0))
        self.bulk = float(spec.get("bulk", 1.0))
        self.nodes: Dict[str, bpy.types.Object] = {}
        self.parts: List[bpy.types.Object] = []
        self.mats: Dict[str, bpy.types.Material] = {}

    # materials -----------------------------------------------------------
    def mat(self, key: str, color, rough: float = 0.75, metal: float = 0.0, emit: float = 0.0):
        name = f"{self.cid}_{key}"
        if name not in self.mats:
            self.mats[name] = make_pbr_mat(
                name, tuple(color), roughness=rough, metallic=metal,
                emit=tuple(color) if emit > 0 else None, emit_strength=emit,
            )
        return self.mats[name]

    # rig -----------------------------------------------------------------
    def rig(self) -> None:
        root = bpy.data.objects.new("CharacterRig", None)
        bpy.context.scene.collection.objects.link(root)
        self.nodes["CharacterRig"] = root
        for name, (parent, off) in JOINTS_LOCAL.items():
            e = bpy.data.objects.new(name, None)
            e.empty_display_size = 0.08
            bpy.context.scene.collection.objects.link(e)
            e.parent = self.nodes[parent]
            # Kids are modelled ~0.68x: scale the joint offsets too so every pivot
            # stays on its shoulder/hip/neck (Pelvis rest height becomes 0.68 * scale).
            e.location = tuple(v * self.s for v in off)
            self.nodes[name] = e
        bpy.context.view_layer.update()

    def joint_world(self, limb: str) -> Vector:
        return self.nodes[limb].matrix_world.translation.copy()

    # primitives ----------------------------------------------------------
    def add(
        self,
        limb: str,
        kind: str,
        loc: Tuple[float, float, float],
        dims: Tuple[float, float, float],
        mat,
        rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        taper: float = 1.0,
        bevel: bool = False,
    ) -> bpy.types.Object:
        """Create a low-poly primitive at world `loc` (adult coords, auto-scaled for kids),
        move its origin onto the limb joint and parent it to that joint empty."""
        s = self.s
        loc_v = Vector(loc) * s
        if kind == "ball":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.5, location=loc_v)
        elif kind == "tube":
            bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.5, radius2=0.5 * taper, depth=1.0, location=loc_v)
        elif kind == "ring":
            bpy.ops.mesh.primitive_torus_add(major_segments=12, minor_segments=5, major_radius=0.5,
                                             minor_radius=0.11, location=loc_v)
        elif kind == "cone":
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.5, radius2=0.0, depth=1.0, location=loc_v)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc_v)
        ob = bpy.context.active_object
        ob.rotation_euler = rot
        ob.scale = (dims[0] * s, dims[1] * s, dims[2] * s)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        if bevel and kind == "box":
            m = ob.modifiers.new("Bevel", "BEVEL")
            m.width = 0.012 * s
            m.segments = 1
            bpy.ops.object.modifier_apply(modifier=m.name)
        if kind in ("ball", "tube", "ring", "cone"):
            for p in ob.data.polygons:
                p.use_smooth = True
        ob.data.materials.append(mat)

        joint = self.joint_world(limb)
        offset = loc_v - joint
        for v in ob.data.vertices:
            v.co += offset
        ob.location = (0.0, 0.0, 0.0)
        ob.parent = self.nodes[limb]
        ob.matrix_parent_inverse = Matrix.Identity(4)
        self.parts.append(ob)
        return ob


def darken(c, f=0.75):
    return (c[0] * f, c[1] * f, c[2] * f)


def build_body(b: Builder) -> None:
    sp = b.spec
    bulk = b.bulk
    style = str(sp.get("style", "jacket"))
    outfit = tuple(sp["outfit"])
    legs = tuple(sp.get("legs", (0.18, 0.18, 0.2)))
    shoes = tuple(sp.get("shoes", (0.1, 0.09, 0.08)))
    flesh = SKIN[str(sp.get("skin", "light"))]
    locks = LOCKS[str(sp.get("locks", "dark"))]
    trim = tuple(sp.get("trim", darken(outfit, 0.6)))

    m_outfit = b.mat("outfit", outfit, 0.80)
    m_outfit_d = b.mat("outfitdark", darken(outfit, 0.78), 0.82)
    m_legs = b.mat("trousers", legs, 0.86)
    m_shoe = b.mat("shoe", shoes, 0.45 if sp.get("rubber_shoes") else 0.62, 0.05)
    m_flesh = b.mat("flesh", flesh, 0.58)
    m_locks = b.mat("locks", locks, 0.74)
    m_eye = b.mat("eye", (0.05, 0.05, 0.06), 0.2)
    m_trim = b.mat("trim", trim, 0.35, 0.8)
    m_belt = b.mat("belt", (0.12, 0.09, 0.07), 0.6)

    bw = bulk  # width multiplier
    long_hem = style in ("greatcoat", "overcoat", "luxury", "slicker", "doctor", "quilted")
    skirt = style in ("gown",)

    # ---- pelvis / hips
    b.add("Pelvis", "ball", (0, 0, 0.86), (0.24 * bw, 0.34 * bw, 0.22), m_legs if style not in ("jumpsuit", "scrubs", "overalls", "pressure") else m_outfit)
    if long_hem:
        b.add("Pelvis", "tube", (0, 0, 0.66), (0.36 * bw, 0.44 * bw, 0.62), m_outfit, taper=0.72)
    elif skirt:
        b.add("Pelvis", "tube", (0, 0, 0.62), (0.38 * bw, 0.46 * bw, 0.66), m_outfit, taper=0.66)
    elif style in ("apron",):
        b.add("Pelvis", "tube", (0, 0, 0.74), (0.30 * bw, 0.38 * bw, 0.44), m_legs, taper=0.8)
    else:
        b.add("Pelvis", "tube", (0, 0, 0.80), (0.28 * bw, 0.36 * bw, 0.30), m_outfit, taper=0.85)

    # ---- torso
    b.add("Spine", "tube", (0, 0, 1.06), (0.27 * bw, 0.36 * bw, 0.26), m_outfit, taper=1.08)
    b.add("Spine", "tube", (0, 0, 1.28), (0.29 * bw, 0.40 * bw, 0.26), m_outfit, taper=0.88)
    if style in ("vest", "waistcoat"):
        shirt = tuple(sp.get("shirt", (0.8, 0.76, 0.68)))
        m_shirt = b.mat("shirt", shirt, 0.8)
        b.add("Spine", "box", (0.135 * bw, 0, 1.20), (0.02, 0.13, 0.36), m_shirt)
    if style == "apron":
        m_apron = b.mat("apron", tuple(sp.get("apron", (0.34, 0.42, 0.22))), 0.85)
        b.add("Spine", "box", (0.14 * bw, 0, 1.10), (0.025, 0.30, 0.44), m_apron)
        b.add("Pelvis", "box", (0.14 * bw, 0, 0.72), (0.025, 0.34, 0.36), m_apron)
    if style == "cardigan":
        b.add("Spine", "box", (0.14 * bw, 0, 1.16), (0.02, 0.05, 0.40), m_outfit_d)
    if style in ("uniform", "greatcoat", "luxury"):
        for sgn in (1.0, -1.0):
            b.add("Spine", "box", (0.135 * bw, sgn * 0.06, 1.27), (0.022, 0.06, 0.22), m_outfit_d, rot=(sgn * 0.25, -0.1, 0))
        # buttons
        for z in (1.18, 1.08, 0.98):
            if z < 1.0 and not long_hem:
                continue
            b.add("Spine", "ball", (0.15 * bw, 0.035, z), (0.018, 0.018, 0.018), m_trim)
    if style == "quilted":
        for z in (1.22, 1.10, 0.98):
            b.add("Spine", "tube", (0, 0, z), (0.30 * bw, 0.41 * bw, 0.025), m_outfit_d)
    if style == "puffy":
        b.add("Spine", "ball", (0, 0, 1.16), (0.34 * bw, 0.44 * bw, 0.40), m_outfit)
    if style == "pressure":
        b.add("Spine", "tube", (0, 0, 1.17), (0.33 * bw, 0.44 * bw, 0.46), m_outfit, taper=0.95)
        b.add("Spine", "box", (0.17 * bw, 0, 1.20), (0.03, 0.20, 0.26), b.mat("panel", (0.18, 0.18, 0.19), 0.6))

    # belt
    if "belt" in sp.get("gear", []) or style in ("uniform", "greatcoat", "utility"):
        b.add("Spine", "tube", (0, 0, 0.985), (0.285 * bw, 0.38 * bw, 0.055), m_belt)
        b.add("Spine", "box", (0.15 * bw, 0, 0.985), (0.02, 0.06, 0.05), m_trim)

    # collar / neck
    b.add("Spine", "tube", (0, 0, 1.43), (0.17, 0.21, 0.07), m_outfit_d, taper=0.85)
    b.add("Head", "tube", (0, 0, 1.47), (0.09, 0.09, 0.10), m_flesh, taper=0.9)

    # neck wrap / scarf
    if sp.get("neckwrap"):
        m_wrap = b.mat("neckwrap", tuple(sp["neckwrap"]), 0.88)
        b.add("Spine", "ring", (0, 0, 1.43), (0.24, 0.28, 0.16), m_wrap)
        b.add("Spine", "box", (0.14 * bw, -0.05, 1.26), (0.035, 0.09, 0.30), m_wrap, rot=(0, -0.1, 0))
    if sp.get("bowtie"):
        b.add("Spine", "box", (0.12, 0, 1.41), (0.03, 0.11, 0.045), b.mat("bowtie", tuple(sp["bowtie"]), 0.6))

    # ---- head
    b.add("Head", "ball", (0.005, 0, 1.625), (0.20, 0.18, 0.245), m_flesh)
    b.add("Head", "cone", (0.105, 0, 1.62), (0.035, 0.03, 0.05), m_flesh, rot=(0, 1.45, 0))
    b.add("Head", "ball", (0.095, 0.036, 1.65), (0.02, 0.022, 0.022), m_eye)
    b.add("Head", "ball", (0.095, -0.036, 1.65), (0.02, 0.022, 0.022), m_eye)
    b.add("Head", "ball", (-0.005, 0.092, 1.625), (0.025, 0.02, 0.05), m_flesh)
    b.add("Head", "ball", (-0.005, -0.092, 1.625), (0.025, 0.02, 0.05), m_flesh)

    hw = str(sp.get("headwear", "short"))
    cap_col = tuple(sp.get("cap", darken(outfit, 0.7)))
    m_cap = b.mat("cap", cap_col, 0.7)
    if hw == "short":
        b.add("Head", "ball", (-0.012, 0, 1.675), (0.21, 0.195, 0.15), m_locks)
    elif hw == "shaved":
        b.add("Head", "ball", (-0.008, 0, 1.69), (0.205, 0.19, 0.10), b.mat("locks", darken(flesh, 0.55), 0.7))
    elif hw == "bun":
        b.add("Head", "ball", (-0.012, 0, 1.675), (0.212, 0.198, 0.155), m_locks)
        b.add("Head", "ball", (-0.12, 0, 1.64), (0.10, 0.10, 0.10), m_locks)
    elif hw == "swept":
        b.add("Head", "ball", (-0.02, 0, 1.685), (0.215, 0.20, 0.14), m_locks)
        b.add("Head", "ball", (-0.07, 0, 1.72), (0.16, 0.19, 0.09), m_locks, rot=(0, -0.3, 0))
    elif hw in ("cap", "officer_cap", "peaked_cap"):
        tall = 0.10 if hw == "officer_cap" else 0.075
        b.add("Head", "tube", (-0.008, 0, 1.735), (0.225, 0.215, tall), m_cap, taper=0.92)
        b.add("Head", "box", (0.10, 0, 1.695), (0.12, 0.19, 0.016), b.mat("capbrim", darken(cap_col, 0.6), 0.4), rot=(0, 0.14, 0))
        b.add("Head", "box", (0.112, 0, 1.725), (0.018, 0.034, 0.026), m_trim)
        if hw == "officer_cap":
            b.add("Head", "tube", (-0.008, 0, 1.705), (0.23, 0.22, 0.025), m_trim)
    elif hw in ("knit_cap", "beanie"):
        b.add("Head", "ball", (-0.01, 0, 1.69), (0.225, 0.215, 0.19), m_cap)
        b.add("Head", "ring", (-0.005, 0, 1.665), (0.225, 0.215, 0.10), b.mat("capbrim", darken(cap_col, 0.8), 0.9))
        if hw == "knit_cap":
            b.add("Head", "ball", (-0.01, 0, 1.80), (0.06, 0.06, 0.06), m_cap)
    elif hw == "hood":
        b.add("Head", "ball", (-0.035, 0, 1.64), (0.26, 0.26, 0.28), m_outfit)
        b.add("Head", "ring", (0.06, 0, 1.635), (0.21, 0.21, 0.16), b.mat("lining", darken(outfit, 0.6), 0.9), rot=(0, math.pi / 2, 0))
    elif hw == "hood_down":
        b.add("Head", "ball", (-0.012, 0, 1.675), (0.21, 0.195, 0.15), m_locks)
        b.add("Spine", "ball", (-0.12, 0, 1.38), (0.16, 0.26, 0.16), m_outfit)
    elif hw == "hardhat":
        b.add("Head", "ball", (-0.005, 0, 1.70), (0.25, 0.24, 0.17), m_cap)
        b.add("Head", "tube", (-0.005, 0, 1.665), (0.30, 0.29, 0.018), m_cap)
        b.add("Head", "box", (-0.005, 0, 1.77), (0.20, 0.035, 0.03), b.mat("capbrim", darken(cap_col, 0.85), 0.6))
    elif hw == "wide_brim":
        b.add("Head", "ball", (-0.08, 0, 1.66), (0.11, 0.11, 0.11), m_locks)  # bun
        b.add("Head", "tube", (-0.005, 0, 1.70), (0.40, 0.40, 0.016), m_cap)
        b.add("Head", "tube", (-0.005, 0, 1.745), (0.22, 0.21, 0.09), m_cap, taper=0.9)
    elif hw == "riot_helmet":
        b.add("Head", "ball", (-0.01, 0, 1.665), (0.25, 0.245, 0.25), m_cap)
        vis = tuple(sp.get("visor", (0.2, 0.3, 0.4)))
        b.add("Head", "box", (0.105, 0, 1.645), (0.03, 0.19, 0.09), b.mat("visor", vis, 0.12, 0.4))
        b.add("Head", "box", (-0.01, 0, 1.79), (0.20, 0.04, 0.025), b.mat("capbrim", darken(cap_col, 0.8), 0.5))
    elif hw == "weld_visor":
        b.add("Head", "ball", (-0.012, 0, 1.675), (0.21, 0.195, 0.15), m_locks)
        b.add("Head", "box", (0.03, 0, 1.80), (0.20, 0.21, 0.03), m_cap, rot=(0, -0.35, 0))
        b.add("Head", "box", (0.10, 0, 1.815), (0.02, 0.12, 0.06), b.mat("visor", (0.08, 0.12, 0.10), 0.15, 0.3), rot=(0, -0.35, 0))
    elif hw == "pressure_helmet":
        b.add("Head", "ball", (-0.005, 0, 1.64), (0.27, 0.26, 0.30), m_cap)
        b.add("Head", "ball", (0.075, 0, 1.64), (0.17, 0.20, 0.17), b.mat("visor", tuple(sp.get("visor", (1.0, 0.62, 0.16))), 0.1, 0.2, emit=2.2))
        b.add("Head", "ring", (0, 0, 1.47), (0.27, 0.27, 0.12), m_trim)

    if sp.get("glasses"):
        m_glass = b.mat("spectacles", (0.75, 0.62, 0.30), 0.3, 0.85)
        for sgn in (1.0, -1.0):
            b.add("Head", "ring", (0.108, sgn * 0.037, 1.65), (0.046, 0.046, 0.024), m_glass, rot=(0, math.pi / 2, 0))
    if sp.get("beard"):
        b.add("Head", "ball", (0.055, 0, 1.555), (0.12, 0.14, 0.12), m_locks)
    if sp.get("mustache"):
        b.add("Head", "box", (0.098, 0, 1.592), (0.025, 0.07, 0.016), m_locks)
    if sp.get("stubble"):
        b.add("Head", "ball", (0.05, 0, 1.565), (0.13, 0.15, 0.10), b.mat("stubble", darken(flesh, 0.7), 0.8))

    # ---- arms
    sleeve = m_flesh if sp.get("sleeves_rolled") else m_outfit
    hands = m_flesh
    if "gloves" in sp.get("gear", []):
        hands = b.mat("glove", (0.55, 0.45, 0.25), 0.8)
    if style == "pressure":
        hands = b.mat("glove", (0.16, 0.15, 0.15), 0.7)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        y = sgn * 0.26
        aw = 1.0 + (bulk - 1.0) * 0.8
        b.add(f"Arm{side}", "ball", (0, y, 1.30), (0.12 * aw, 0.12 * aw, 0.12 * aw), sleeve)
        b.add(f"Arm{side}", "tube", (0, y, 1.17), (0.10 * aw, 0.10 * aw, 0.28), sleeve, taper=1.15)
        if sp.get("sleeves_rolled"):
            b.add(f"Arm{side}", "tube", (0, y, 1.25), (0.105, 0.105, 0.12), m_outfit)
        b.add(f"Arm{side}", "tube", (0, y, 0.93), (0.086 * aw, 0.086 * aw, 0.24), sleeve if not sp.get("sleeves_rolled") else m_flesh, taper=1.2)
        b.add(f"Arm{side}", "ball", (0.01, y, 0.77), (0.07, 0.055, 0.095), hands)
        if style == "puffy":
            b.add(f"Arm{side}", "ball", (0.01, y, 0.77), (0.085, 0.075, 0.09), b.mat("mitten", tuple(sp.get("neckwrap", (0.6, 0.6, 0.6))), 0.9))

    # ---- legs
    leg_mat = m_outfit if style in ("jumpsuit", "scrubs", "pressure") else m_legs
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        y = sgn * 0.11
        lw = 1.0 + (bulk - 1.0) * 0.6
        b.add(f"Leg{side}", "tube", (0, y, 0.50), (0.15 * lw, 0.15 * lw, 0.38), leg_mat, taper=1.25)
        b.add(f"Leg{side}", "tube", (0, y, 0.22), (0.115 * lw, 0.115 * lw, 0.24), leg_mat, taper=1.2)
        boot_h = 0.26 if sp.get("rubber_shoes") else 0.13
        b.add(f"Leg{side}", "tube", (0, y, 0.02 + boot_h / 2), (0.12 * lw, 0.12 * lw, boot_h), m_shoe)
        b.add(f"Leg{side}", "box", (0.05, y, 0.042), (0.23, 0.115 * lw, 0.084), m_shoe, bevel=True)


def build_gear(b: Builder) -> None:
    sp = b.spec
    gear = list(sp.get("gear", []))
    bulk = b.bulk
    m_trim = b.mat("trim", tuple(sp.get("trim", (0.8, 0.64, 0.3))), 0.35, 0.8)
    m_leather = b.mat("leather", (0.25, 0.16, 0.09), 0.65)
    m_steel = b.mat("steel", (0.55, 0.57, 0.60), 0.35, 0.85)
    outfit = tuple(sp["outfit"])

    if "shoulder_armor" in gear:
        for sgn in (1.0, -1.0):
            b.add(f"Arm{'L' if sgn > 0 else 'R'}", "ball", (0, sgn * 0.27, 1.33), (0.15, 0.14, 0.08), b.mat("pauldron", darken(outfit, 0.6), 0.45, 0.4))
    if "pauldron" in gear:
        b.add("ArmL", "ball", (0, 0.27, 1.33), (0.16, 0.15, 0.09), m_leather)
    if "chest_plate" in gear:
        b.add("Spine", "box", (0.15 * bulk, 0, 1.20), (0.035, 0.30, 0.30), b.mat("plate", (0.12, 0.14, 0.17), 0.4, 0.5), bevel=True)
    if "baton" in gear:
        b.add("ArmR", "tube", (0.02, -0.30, 0.62), (0.035, 0.035, 0.42), b.mat("baton", (0.06, 0.06, 0.07), 0.4))
    if "badge" in gear:
        b.add("Spine", "box", (0.15 * bulk, 0.08, 1.30), (0.012, 0.04, 0.05), m_trim)
    if "epaulets" in gear:
        for sgn in (1.0, -1.0):
            b.add("Spine", "box", (0, sgn * 0.19 * bulk, 1.40), (0.08, 0.10, 0.02), m_trim)
    if "patch" in gear:
        b.add("Spine", "box", (0.145 * bulk, -0.09, 1.12), (0.012, 0.08, 0.08), b.mat("patch", (0.55, 0.50, 0.40), 0.9), rot=(0.3, 0, 0))
    if "satchel" in gear:
        b.add("Spine", "box", (0.10, 0, 1.22), (0.03, 0.035, 0.50), m_leather, rot=(0.55, 0, 0))
        b.add("Pelvis", "box", (-0.02, -0.21 * bulk, 0.80), (0.10, 0.07, 0.16), m_leather, bevel=True)
    if "cane" in gear:
        b.add("ArmR", "tube", (0.06, -0.30, 0.45), (0.025, 0.025, 0.90), b.mat("cane", (0.30, 0.20, 0.10), 0.5))
        b.add("ArmR", "ball", (0.08, -0.30, 0.90), (0.05, 0.035, 0.035), m_trim)
    if "goggles_forehead" in gear:
        for sgn in (1.0, -1.0):
            b.add("Head", "ring", (0.085, sgn * 0.04, 1.735), (0.06, 0.06, 0.05), m_trim, rot=(0, math.pi / 2, 0))
        b.add("Head", "ring", (-0.01, 0, 1.72), (0.215, 0.205, 0.05), m_leather)
    if "wrench" in gear:
        b.add("ArmR", "box", (0.02, -0.30, 0.62), (0.025, 0.03, 0.30), m_steel)
        b.add("ArmR", "box", (0.02, -0.30, 0.78), (0.03, 0.07, 0.05), m_steel)
    if "harness" in gear:
        for sgn in (1.0, -1.0):
            b.add("Spine", "box", (0.145 * bulk, sgn * 0.09, 1.18), (0.02, 0.045, 0.42), m_leather)
    if "gauge_pack" in gear:
        b.add("Spine", "box", (-0.19, 0, 1.18), (0.12, 0.24, 0.30), b.mat("pack", (0.35, 0.36, 0.34), 0.5, 0.5), bevel=True)
        b.add("Spine", "tube", (-0.255, 0.05, 1.24), (0.06, 0.06, 0.02), b.mat("dial", (0.9, 0.88, 0.8), 0.3), rot=(0, math.pi / 2, 0))
    if "respirator" in gear:
        b.add("Head", "ball", (0.10, 0, 1.585), (0.08, 0.11, 0.08), b.mat("mask", (0.25, 0.27, 0.28), 0.6))
        for sgn in (1.0, -1.0):
            b.add("Head", "tube", (0.10, sgn * 0.065, 1.57), (0.045, 0.045, 0.05), b.mat("filter", (0.55, 0.50, 0.35), 0.7), rot=(math.pi / 2, 0, 0))
    if "pouch" in gear:
        b.add("Pelvis", "box", (0.12, 0.15 * bulk, 0.80), (0.06, 0.10, 0.10), m_leather)
    if "watering_can" in gear:
        b.add("ArmL", "tube", (0.03, 0.33, 0.66), (0.12, 0.12, 0.16), m_steel)
        b.add("ArmL", "tube", (0.13, 0.33, 0.70), (0.025, 0.025, 0.16), m_steel, rot=(0, 1.0, 0))
    if "stethoscope" in gear:
        b.add("Spine", "ring", (0.03, 0, 1.38), (0.20, 0.22, 0.08), b.mat("stethoscope", (0.08, 0.08, 0.09), 0.4), rot=(math.pi * 0.42, 0, math.pi / 2))
        b.add("Spine", "tube", (0.15, -0.05, 1.20), (0.012, 0.012, 0.22), b.mat("stethoscope", (0.08, 0.08, 0.09), 0.4))
    if "cross_badge" in gear:
        m_red = b.mat("cross", (0.75, 0.08, 0.08), 0.6)
        b.add("Spine", "box", (0.15, -0.09, 1.28), (0.012, 0.06, 0.018), m_red)
        b.add("Spine", "box", (0.15, -0.09, 1.28), (0.012, 0.018, 0.06), m_red)
        b.add("ArmL", "box", (0, 0.315, 1.18), (0.05, 0.012, 0.016), m_red)
        b.add("ArmL", "box", (0, 0.315, 1.18), (0.016, 0.012, 0.05), m_red)
    if "clipboard" in gear:
        b.add("ArmL", "box", (0.08, 0.30, 0.86), (0.02, 0.20, 0.28), b.mat("clipboard", (0.45, 0.32, 0.18), 0.6), rot=(0, -0.3, 0))
        b.add("ArmL", "box", (0.095, 0.30, 0.86), (0.005, 0.17, 0.24), b.mat("paper", (0.92, 0.92, 0.88), 0.9), rot=(0, -0.3, 0))
    if "blanket" in gear:
        b.add("Spine", "ball", (-0.02, 0, 1.33), (0.34 * bulk, 0.46 * bulk, 0.20), b.mat("blanket", (0.55, 0.42, 0.36), 0.95))
    if "bandage" in gear:
        b.add("Head", "tube", (0.0, 0, 1.70), (0.215, 0.20, 0.06), b.mat("bandage", (0.92, 0.91, 0.86), 0.9))
        b.add("ArmR", "tube", (0, -0.26, 0.95), (0.10, 0.10, 0.12), b.mat("bandage", (0.92, 0.91, 0.86), 0.9))
    if "book" in gear:
        b.add("ArmR", "box", (0.06, -0.30, 0.80), (0.05, 0.16, 0.22), m_leather)
    if "tray" in gear:
        b.add("ArmL", "tube", (0.10, 0.30, 0.86), (0.26, 0.26, 0.012), m_trim)
        b.add("ArmL", "tube", (0.10, 0.30, 0.90), (0.06, 0.06, 0.07), b.mat("cup", (0.92, 0.92, 0.9), 0.3))
    if "tank" in gear:
        for sgn in (1.0, -1.0):
            b.add("Spine", "tube", (-0.20, sgn * 0.07, 1.18), (0.11, 0.11, 0.40), b.mat("tank", (0.45, 0.46, 0.45), 0.4, 0.7))


def build_character(cid: str, samples: int, bake_res: int) -> Path:
    src = ALIASES.get(cid, cid)
    spec = CHARACTERS[src]
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=samples, prefer_optix=True)

    b = Builder(cid, spec)
    b.rig()
    build_body(b)
    build_gear(b)

    if bake_res > 0:
        bake_ao_lightmap_gpu(b.parts, f"{cid}_{cid}_ao", res=bake_res, samples=max(16, samples // 2))

    out_path = OUT_DIR / f"{cid}.glb"
    export_glb(out_path, use_selection=False, export_animations=False)
    update_manifest(
        "characters",
        cid,
        generated_by=f"colab-cycles-{str(gpu_info['device_type']).lower()}",
        schema_version=3,
    )
    print(f"[Character] {cid}: {len(b.parts)} meshes -> {out_path.name}", flush=True)
    return out_path


def render_sheet(ids: List[str], samples: int) -> Optional[Path]:
    """Render a lineup of exported characters with Cycles (denoising + persistent data off)."""
    reset_scene()
    configure_cycles_gpu(samples=max(16, samples), prefer_optix=True)
    scene = bpy.context.scene
    scene.cycles.use_denoising = False
    scene.render.use_persistent_data = False

    x = 0.0
    placed = 0
    for cid in ids:
        p = OUT_DIR / f"{cid}.glb"
        if not p.exists():
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(p))
        new = [o for o in bpy.data.objects if o not in before]
        roots = [o for o in new if o.parent is None]
        for r in roots:
            r.location.x += x
            r.rotation_euler.z = -math.pi / 2 + 0.35  # face camera (+X -> -Y)
        x += 0.85
        placed += 1
    if not placed:
        return None
    width = x

    cam_data = bpy.data.cameras.new("LineupCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max(width + 0.4, 3.0)
    cam = bpy.data.objects.new("LineupCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = ((width - 0.85) / 2, -8.0, 1.0)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    scene.camera = cam

    sun_data = bpy.data.lights.new("Key", "SUN")
    sun_data.energy = 3.5
    sun = bpy.data.objects.new("Key", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(55), 0, math.radians(-30))
    fill_data = bpy.data.lights.new("Fill", "SUN")
    fill_data.energy = 1.2
    fill = bpy.data.objects.new("Fill", fill_data)
    scene.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(70), 0, math.radians(150))

    world = bpy.data.worlds.new("LineupWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.16, 0.17, 0.20, 1.0)
        bg.inputs[1].default_value = 1.0
    scene.world = world

    aspect = 2.2 / max(width + 0.4, 3.0)
    scene.render.resolution_x = 2048
    scene.render.resolution_y = max(256, int(2048 * min(aspect, 0.6)))
    scene.render.film_transparent = False
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out = PREVIEW_DIR / "lineup_preview.png"
    scene.render.filepath = str(out)
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print(f"[Preview] Wrote {out}", flush=True)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--only", type=str, default="")
    parser.add_argument("--render-sheet", action="store_true", help="Render lineup preview PNG after export")
    args = parser.parse_args(parse_script_args())

    selected = [s.strip() for s in args.only.split(",") if s.strip()]
    unknown = [s for s in selected if s not in EXPORT_ORDER]
    if unknown:
        raise SystemExit(f"Unknown character ids: {unknown}")
    todo = [c for c in EXPORT_ORDER if not selected or c in selected]
    print(f"[Character] Building {len(todo)} character GLBs: {', '.join(todo)}", flush=True)
    for cid in todo:
        build_character(cid, samples=args.samples, bake_res=args.bake_res)

    if args.render_sheet:
        lineup = [c for c in EXPORT_ORDER if c not in ALIASES]
        if selected:
            lineup = [c for c in lineup if c in selected] or selected
        render_sheet(lineup, samples=args.samples)


if __name__ == "__main__":
    main()
