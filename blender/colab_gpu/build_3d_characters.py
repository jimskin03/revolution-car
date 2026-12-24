"""Headless Blender CUDA/OptiX skeletal character & NLA animation builder for The Last Meridian.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_3d_characters.py -- --samples 64
  blender -b -P blender/colab_gpu/build_3d_characters.py -- --only commander,voss,mara

Authors an Armature with Pelvis, Spine, Chest, Head, ArmL/ArmR, LegL/LegR bones and
exports 4 looping NLA animation tracks ("Idle", "Walk", "Run", "Climb") into
models/3d/characters/<id>.glb, updating models/3d/manifest.json.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List

import bpy
from mathutils import Euler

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

CHARACTERS: Dict[str, Dict[str, object]] = {
    "commander": {"coat": (0.79, 0.48, 0.15), "skin": (0.85, 0.66, 0.47), "hair": (0.17, 0.11, 0.07), "hero": True},
    "voss": {"coat": (0.36, 0.29, 0.42), "skin": (0.91, 0.78, 0.66), "hair": (0.78, 0.78, 0.78)},
    "mara": {"coat": (0.54, 0.29, 0.13), "skin": (0.78, 0.54, 0.37), "hair": (0.24, 0.14, 0.09)},
    "nia": {"coat": (0.25, 0.42, 0.29), "skin": (0.36, 0.23, 0.16), "hair": (0.07, 0.05, 0.04)},
    "juno": {"coat": (0.66, 0.23, 0.16), "skin": (0.91, 0.78, 0.63), "hair": (0.09, 0.09, 0.09)},
    "roxy": {"coat": (0.48, 0.23, 0.29), "skin": (0.85, 0.66, 0.53), "hair": (0.66, 0.23, 0.16)},
    "dara": {"coat": (0.18, 0.23, 0.27), "skin": (0.42, 0.27, 0.19), "hair": (0.08, 0.06, 0.05)},
    "amara": {"coat": (0.85, 0.85, 0.82), "skin": (0.88, 0.72, 0.60), "hair": (0.14, 0.10, 0.08)},
    "ilya": {"coat": (0.29, 0.35, 0.42), "skin": (0.85, 0.71, 0.59), "hair": (0.23, 0.23, 0.23)},
    "priya": {"coat": (0.54, 0.35, 0.16), "skin": (0.63, 0.41, 0.27), "hair": (0.11, 0.08, 0.06)},
    "tomas": {"coat": (0.29, 0.26, 0.22), "skin": (0.78, 0.60, 0.47), "hair": (0.42, 0.35, 0.29)},
    "yusuf": {"coat": (0.48, 0.60, 0.54), "skin": (0.54, 0.36, 0.24), "hair": (0.11, 0.08, 0.06)},
    "lucia": {"coat": (0.29, 0.42, 0.23), "skin": (0.72, 0.49, 0.32), "hair": (0.17, 0.11, 0.07)},
    "kenji": {"coat": (0.23, 0.35, 0.42), "skin": (0.91, 0.76, 0.60), "hair": (0.12, 0.12, 0.12)},
    "boris": {"coat": (0.36, 0.29, 0.22), "skin": (0.88, 0.75, 0.63), "hair": (0.54, 0.54, 0.54)},
    "ana": {"coat": (0.42, 0.35, 0.54), "skin": (0.78, 0.56, 0.41), "hair": (0.29, 0.17, 0.11)},
    "sef": {"coat": (0.42, 0.29, 0.23), "skin": (0.72, 0.52, 0.36), "hair": (0.85, 0.85, 0.85)},
}


def build_armature() -> bpy.types.Object:
    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    arm = bpy.context.active_object
    arm.name = "CharacterRig"
    eb = arm.data.edit_bones
    for b in list(eb):
        eb.remove(b)

    def bone(name: str, head: tuple, tail: tuple, parent=None):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = parent
        return b

    pelvis = bone("Pelvis", (0, 0, 0.68), (0, 0, 0.84))
    spine = bone("Spine", (0, 0, 0.84), (0, 0, 1.32), pelvis)
    bone("Head", (0, 0, 1.38), (0, 0, 1.66), spine)
    bone("LegL", (0, 0.11, 0.68), (0, 0.11, 0.08), pelvis)
    bone("LegR", (0, -0.11, 0.68), (0, -0.11, 0.08), pelvis)
    bone("ArmL", (0, 0.26, 1.30), (0, 0.26, 0.78), spine)
    bone("ArmR", (0, -0.26, 1.30), (0, -0.26, 0.78), spine)

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def attach_part(arm, bone_name: str, kind: str, loc: tuple, scale: tuple, mat) -> bpy.types.Object:
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.5, location=loc)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    # Weight 100% to target bone via vertex group + Armature modifier
    vg = ob.vertex_groups.new(name=bone_name)
    vg.add([v.index for v in ob.data.vertices], 1.0, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    ob.parent = arm
    return ob


def author_action(arm: bpy.types.Object, name: str, frames: int, swing_leg: float, swing_arm: float, bob: float, climb: bool = False):
    action = bpy.data.actions.new(name=name)
    action.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = action
    pb = arm.pose.bones

    for bone_name in ("Pelvis", "Spine", "Head", "LegL", "LegR", "ArmL", "ArmR"):
        pb[bone_name].rotation_mode = "XYZ"

    key_frames = [1, frames // 4 + 1, frames // 2 + 1, (3 * frames) // 4 + 1, frames + 1]
    for f in key_frames:
        phase = ((f - 1) / frames) * math.pi * 2.0
        s = math.sin(phase)
        c = math.cos(phase)

        pb["Pelvis"].location = (0, 0, abs(s) * bob)
        pb["Pelvis"].keyframe_insert("location", frame=f)

        pb["LegL"].rotation_euler = Euler((0, s * swing_leg, 0), "XYZ")
        pb["LegR"].rotation_euler = Euler((0, -s * swing_leg, 0), "XYZ")
        if climb:
            pb["ArmL"].rotation_euler = Euler((0, 1.1 - s * swing_arm, 0), "XYZ")
            pb["ArmR"].rotation_euler = Euler((0, 1.1 + s * swing_arm, 0), "XYZ")
        else:
            pb["ArmL"].rotation_euler = Euler((0, -s * swing_arm, 0), "XYZ")
            pb["ArmR"].rotation_euler = Euler((0, s * swing_arm, 0), "XYZ")
        pb["Spine"].rotation_euler = Euler((0, 0.04 * abs(c), 0), "XYZ")

        for bn in ("LegL", "LegR", "ArmL", "ArmR", "Spine"):
            pb[bn].keyframe_insert("rotation_euler", frame=f)

    track = arm.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, start=1, action=action)
    arm.animation_data.action = None


def build_character(char_id: str, spec: dict, samples: int, bake_res: int) -> Path:
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=samples, prefer_optix=True)

    coat_mat = make_pbr_mat(f"{char_id}_coat", spec["coat"], roughness=0.80)
    skin_mat = make_pbr_mat(f"{char_id}_skin", spec["skin"], roughness=0.62)
    hair_mat = make_pbr_mat(f"{char_id}_hair", spec["hair"], roughness=0.78)
    boot_mat = make_pbr_mat(f"{char_id}_boot", (0.08, 0.09, 0.11), roughness=0.68, metallic=0.14)
    scarf_mat = make_pbr_mat(f"{char_id}_scarf", (0.54, 0.18, 0.13), roughness=0.85)

    arm = build_armature()
    parts: List[bpy.types.Object] = [
        attach_part(arm, "Spine", "cube", (0, 0, 1.06), (0.30, 0.42, 0.56), coat_mat),
        attach_part(arm, "Pelvis", "cube", (0, 0, 0.72), (0.31, 0.44, 0.24), coat_mat),
        attach_part(arm, "Head", "sphere", (0, 0, 1.52), (0.29, 0.29, 0.30), skin_mat),
        attach_part(arm, "Head", "sphere", (-0.01, 0, 1.60), (0.31, 0.31, 0.18), hair_mat),
        attach_part(arm, "LegL", "cube", (0, 0.11, 0.38), (0.14, 0.15, 0.58), boot_mat),
        attach_part(arm, "LegR", "cube", (0, -0.11, 0.38), (0.14, 0.15, 0.58), boot_mat),
        attach_part(arm, "ArmL", "cube", (0, 0.27, 1.05), (0.11, 0.12, 0.50), coat_mat),
        attach_part(arm, "ArmR", "cube", (0, -0.27, 1.05), (0.11, 0.12, 0.50), coat_mat),
    ]
    if spec.get("hero"):
        parts.append(attach_part(arm, "Spine", "cube", (0, 0, 1.38), (0.32, 0.36, 0.12), scarf_mat))

    if bake_res > 0:
        bake_ao_lightmap_gpu(parts, f"{char_id}_ao", res=bake_res, samples=max(24, samples // 2))

    author_action(arm, "Idle", frames=32, swing_leg=0.0, swing_arm=0.04, bob=0.012)
    author_action(arm, "Walk", frames=24, swing_leg=0.48, swing_arm=0.38, bob=0.038)
    author_action(arm, "Run", frames=16, swing_leg=0.78, swing_arm=0.66, bob=0.065)
    author_action(arm, "Climb", frames=24, swing_leg=0.45, swing_arm=0.62, bob=0.025, climb=True)

    out_path = MODELS_3D_DIR / "characters" / f"{char_id}.glb"
    export_glb(out_path, use_selection=False, export_animations=True)
    update_manifest("characters", char_id, generated_by=f"colab-cycles-{str(gpu_info['device_type']).lower()}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--only", type=str, default="")
    args = parser.parse_args(parse_script_args())

    selected = [s.strip() for s in args.only.split(",") if s.strip()]
    for char_id, spec in CHARACTERS.items():
        if selected and char_id not in selected:
            continue
        print(f"[Character] Rigging & baking {char_id}...", flush=True)
        build_character(char_id, spec, samples=args.samples, bake_res=args.bake_res)


if __name__ == "__main__":
    main()
