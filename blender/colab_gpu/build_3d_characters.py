"""Headless Blender CUDA/OptiX v2 realistic humanoid character builder & 19-bone NLA animator.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_3d_characters.py -- --samples 64 --bake-res 512
  blender -b -P blender/colab_gpu/build_3d_characters.py -- --only commander,voss,mara

Builds a 19-bone humanoid Armature:
  Pelvis, Spine, Chest, Neck, Head,
  ShoulderL/R, UpperArmL/R, ForearmL/R, HandL/R,
  ThighL/R, ShinL/R, FootL/R

Uses Subdivision-Surface anatomical meshes with layered greatcoats, lapels, collars,
belts, facial features (nose, brow, chin, ears, sclera/iris eyes), hair/hats, and
role gear (goggles, stethoscope, scarf, epaulettes), then bakes Cycles GPU AO and
exports schema v2 GLBs ("characterVersion": 2 in models/3d/manifest.json).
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
    "commander": {"coat": (0.79, 0.48, 0.15), "skin": (0.85, 0.66, 0.47), "hair": (0.17, 0.11, 0.07), "hero": True, "gear": "officer"},
    "voss": {"coat": (0.36, 0.29, 0.42), "skin": (0.91, 0.78, 0.66), "hair": (0.78, 0.78, 0.78), "gear": "epaulettes", "bun": True},
    "mara": {"coat": (0.54, 0.29, 0.13), "skin": (0.78, 0.54, 0.37), "hair": (0.24, 0.14, 0.09), "gear": "goggles", "hood": True},
    "nia": {"coat": (0.25, 0.42, 0.29), "skin": (0.36, 0.23, 0.16), "hair": (0.07, 0.05, 0.04), "bun": True},
    "juno": {"coat": (0.66, 0.23, 0.16), "skin": (0.91, 0.78, 0.63), "hair": (0.09, 0.09, 0.09), "hood": True},
    "roxy": {"coat": (0.48, 0.23, 0.29), "skin": (0.85, 0.66, 0.53), "hair": (0.66, 0.23, 0.16), "hood": True},
    "dara": {"coat": (0.18, 0.23, 0.27), "skin": (0.42, 0.27, 0.19), "hair": (0.08, 0.06, 0.05), "gear": "officer"},
    "amara": {"coat": (0.85, 0.85, 0.82), "skin": (0.88, 0.72, 0.60), "hair": (0.14, 0.10, 0.08), "gear": "steth", "bun": True},
    "ilya": {"coat": (0.29, 0.35, 0.42), "skin": (0.85, 0.71, 0.59), "hair": (0.23, 0.23, 0.23), "mustache": True},
    "priya": {"coat": (0.54, 0.35, 0.16), "skin": (0.63, 0.41, 0.27), "hair": (0.11, 0.08, 0.06), "bun": True},
    "tomas": {"coat": (0.29, 0.26, 0.22), "skin": (0.78, 0.60, 0.47), "hair": (0.42, 0.35, 0.29), "glasses": True},
    "yusuf": {"coat": (0.48, 0.60, 0.54), "skin": (0.54, 0.36, 0.24), "hair": (0.11, 0.08, 0.06), "gear": "steth"},
    "lucia": {"coat": (0.29, 0.42, 0.23), "skin": (0.72, 0.49, 0.32), "hair": (0.17, 0.11, 0.07), "bun": True},
    "kenji": {"coat": (0.23, 0.35, 0.42), "skin": (0.91, 0.76, 0.60), "hair": (0.12, 0.12, 0.12), "gear": "goggles"},
    "boris": {"coat": (0.36, 0.29, 0.22), "skin": (0.88, 0.75, 0.63), "hair": (0.54, 0.54, 0.54), "gear": "goggles", "beard": True},
    "ana": {"coat": (0.42, 0.35, 0.54), "skin": (0.78, 0.56, 0.41), "hair": (0.29, 0.17, 0.11), "bun": True, "glasses": True},
    "sef": {"coat": (0.42, 0.29, 0.23), "skin": (0.72, 0.52, 0.36), "hair": (0.85, 0.85, 0.85), "beard": True},
}


def build_armature() -> bpy.types.Object:
    """Create 19-bone humanoid rig matching ~1.76m anatomical proportions."""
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

    pelvis = bone("Pelvis", (0, 0, 0.88), (0, 0, 0.99))
    spine = bone("Spine", (0, 0, 0.99), (0, 0, 1.18), pelvis)
    chest = bone("Chest", (0, 0, 1.18), (0, 0, 1.42), spine)
    neck = bone("Neck", (0, 0, 1.42), (0, 0, 1.52), chest)
    bone("Head", (0, 0, 1.52), (0, 0, 1.76), neck)

    # Left (+Y) and Right (-Y) arms
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh = bone(f"Shoulder{side}", (0, sgn * 0.08, 1.38), (0, sgn * 0.22, 1.38), chest)
        ua = bone(f"UpperArm{side}", (0, sgn * 0.22, 1.38), (0, sgn * 0.23, 1.10), sh)
        fa = bone(f"Forearm{side}", (0, sgn * 0.23, 1.10), (0, sgn * 0.23, 0.85), ua)
        bone(f"Hand{side}", (0, sgn * 0.23, 0.85), (0.02, sgn * 0.23, 0.74), fa)

    # Left (+Y) and Right (-Y) legs
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        th = bone(f"Thigh{side}", (0, sgn * 0.105, 0.88), (0, sgn * 0.105, 0.48), pelvis)
        sn = bone(f"Shin{side}", (0, sgn * 0.105, 0.48), (0, sgn * 0.105, 0.11), th)
        bone(f"Foot{side}", (0, sgn * 0.105, 0.11), (0.14, sgn * 0.105, 0.02), sn)

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def attach_sculpted(
    arm: bpy.types.Object,
    bone_name: str,
    kind: str,
    loc: tuple,
    scale: tuple,
    mat: bpy.types.Material,
    subsurf: int = 1,
    rot: tuple = (0.0, 0.0, 0.0),
    taper_z: float = 1.0,
) -> bpy.types.Object:
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.5, location=loc, rotation=rot)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cone_add(
            vertices=16, radius1=0.5, radius2=0.5 * taper_z, depth=1.0, location=loc, rotation=rot
        )
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=0.5, minor_radius=0.14, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)

    ob = bpy.context.active_object
    ob.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if subsurf > 0:
        mod_s = ob.modifiers.new("Subsurf", "SUBSURF")
        mod_s.levels = subsurf
        mod_s.render_levels = subsurf
        bpy.ops.object.modifier_apply(modifier=mod_s.name)
    for poly in ob.data.polygons:
        poly.use_smooth = True

    ob.data.materials.append(mat)
    vg = ob.vertex_groups.new(name=bone_name)
    vg.add([v.index for v in ob.data.vertices], 1.0, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    ob.parent = arm
    return ob


def author_action(
    arm: bpy.types.Object,
    name: str,
    frames: int,
    hip_amp: float,
    knee_amp: float,
    arm_amp: float,
    elbow_amp: float,
    bob: float,
    climb: bool = False,
) -> None:
    action = bpy.data.actions.new(name=name)
    action.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = action
    pb = arm.pose.bones

    joint_names = (
        "Pelvis",
        "Spine",
        "Chest",
        "Neck",
        "Head",
        "UpperArmL",
        "UpperArmR",
        "ForearmL",
        "ForearmR",
        "ThighL",
        "ThighR",
        "ShinL",
        "ShinR",
        "FootL",
        "FootR",
    )
    for bn in joint_names:
        pb[bn].rotation_mode = "XYZ"

    key_frames = [1, frames // 4 + 1, frames // 2 + 1, (3 * frames) // 4 + 1, frames + 1]
    for f in key_frames:
        phase = ((f - 1) / frames) * math.pi * 2.0
        s = math.sin(phase)
        c = math.cos(phase)

        pb["Pelvis"].location = (0, 0, abs(s) * bob)
        pb["Pelvis"].keyframe_insert("location", frame=f)

        if climb:
            pb["ThighL"].rotation_euler = Euler((0, 0.52 + s * hip_amp, 0), "XYZ")
            pb["ThighR"].rotation_euler = Euler((0, 0.52 - s * hip_amp, 0), "XYZ")
            pb["ShinL"].rotation_euler = Euler((0, -max(0.2, 0.72 + s * knee_amp), 0), "XYZ")
            pb["ShinR"].rotation_euler = Euler((0, -max(0.2, 0.72 - s * knee_amp), 0), "XYZ")
            pb["UpperArmL"].rotation_euler = Euler((0, 1.0 - s * arm_amp, 0), "XYZ")
            pb["UpperArmR"].rotation_euler = Euler((0, 1.0 + s * arm_amp, 0), "XYZ")
            pb["ForearmL"].rotation_euler = Euler((0, 0.65 + s * elbow_amp, 0), "XYZ")
            pb["ForearmR"].rotation_euler = Euler((0, 0.65 - s * elbow_amp, 0), "XYZ")
            pb["Chest"].rotation_euler = Euler((0, -0.08, s * 0.08), "XYZ")
            pb["Head"].rotation_euler = Euler((0, 0.22, 0), "XYZ")
        else:
            pb["ThighL"].rotation_euler = Euler((0, s * hip_amp, 0), "XYZ")
            pb["ThighR"].rotation_euler = Euler((0, -s * hip_amp, 0), "XYZ")
            pb["ShinL"].rotation_euler = Euler((0, -max(0.02, -c * knee_amp + 0.08), 0), "XYZ")
            pb["ShinR"].rotation_euler = Euler((0, -max(0.02, c * knee_amp + 0.08), 0), "XYZ")
            pb["FootL"].rotation_euler = Euler((0, -s * hip_amp * 0.35, 0), "XYZ")
            pb["FootR"].rotation_euler = Euler((0, s * hip_amp * 0.35, 0), "XYZ")
            pb["UpperArmL"].rotation_euler = Euler((0, -s * arm_amp, 0), "XYZ")
            pb["UpperArmR"].rotation_euler = Euler((0, s * arm_amp, 0), "XYZ")
            pb["ForearmL"].rotation_euler = Euler((0, 0.16 + max(0.0, -s) * elbow_amp, 0), "XYZ")
            pb["ForearmR"].rotation_euler = Euler((0, 0.16 + max(0.0, s) * elbow_amp, 0), "XYZ")
            pb["Spine"].rotation_euler = Euler((0, 0.03 * abs(c), -s * 0.04), "XYZ")
            pb["Chest"].rotation_euler = Euler((0, 0.02 * abs(s), -s * 0.06), "XYZ")
            pb["Neck"].rotation_euler = Euler((0, 0.0, s * 0.03), "XYZ")
            pb["Head"].rotation_euler = Euler((0, 0.0, s * 0.04), "XYZ")

        for bn in joint_names:
            pb[bn].keyframe_insert("rotation_euler", frame=f)

    track = arm.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, start=1, action=action)
    arm.animation_data.action = None


def build_character(char_id: str, spec: dict, samples: int, bake_res: int) -> Path:
    reset_scene()
    gpu_info = configure_cycles_gpu(samples=samples, prefer_optix=True)

    coat = spec["coat"]
    dark_coat = (coat[0] * 0.72, coat[1] * 0.72, coat[2] * 0.72)
    coat_mat = make_pbr_mat(f"{char_id}_coat", coat, roughness=0.80)
    lapel_mat = make_pbr_mat(f"{char_id}_lapel", dark_coat, roughness=0.84)
    trouser_mat = make_pbr_mat(f"{char_id}_trouser", (0.11, 0.13, 0.16), roughness=0.86)
    skin_mat = make_pbr_mat(f"{char_id}_skin", spec["skin"], roughness=0.58)
    hair_mat = make_pbr_mat(f"{char_id}_hair", spec["hair"], roughness=0.74)
    boot_mat = make_pbr_mat(f"{char_id}_boot", (0.07, 0.08, 0.10), roughness=0.62, metallic=0.18)
    brass_mat = make_pbr_mat(f"{char_id}_brass", (0.82, 0.64, 0.30), roughness=0.30, metallic=0.88)
    scarf_mat = make_pbr_mat(f"{char_id}_scarf", (0.54, 0.18, 0.13), roughness=0.86)
    eye_mat = make_pbr_mat(f"{char_id}_eye", (0.08, 0.10, 0.12), roughness=0.15)
    fur_mat = make_pbr_mat(f"{char_id}_fur", (0.54, 0.49, 0.42), roughness=0.95)

    arm = build_armature()
    parts: List[bpy.types.Object] = [
        # Torso & tailored flared greatcoat
        attach_sculpted(arm, "Pelvis", "sphere", (0, 0, 0.89), (0.24, 0.34, 0.22), trouser_mat, subsurf=1),
        attach_sculpted(arm, "Pelvis", "cyl", (0, 0, 0.77), (0.29, 0.40, 0.42), coat_mat, subsurf=1, taper_z=0.68),
        attach_sculpted(arm, "Spine", "cyl", (0, 0, 1.07), (0.26, 0.36, 0.24), coat_mat, subsurf=1, taper_z=1.10),
        attach_sculpted(arm, "Chest", "cyl", (0, 0, 1.29), (0.28, 0.40, 0.28), coat_mat, subsurf=1, taper_z=0.86),
        attach_sculpted(arm, "Spine", "cyl", (0, 0, 0.99), (0.27, 0.38, 0.06), boot_mat, subsurf=0),
        attach_sculpted(arm, "Spine", "cube", (0.135, 0, 0.99), (0.03, 0.07, 0.065), brass_mat, subsurf=0),
        attach_sculpted(arm, "Chest", "cyl", (0, 0, 1.41), (0.20, 0.26, 0.095), scarf_mat if spec.get("hero") else lapel_mat, subsurf=1, taper_z=0.80),
        # Neck & anatomical head
        attach_sculpted(arm, "Neck", "cyl", (0, 0, 1.47), (0.095, 0.095, 0.12), skin_mat, subsurf=1, taper_z=0.88),
        attach_sculpted(arm, "Head", "sphere", (0.008, 0, 1.635), (0.21, 0.185, 0.255), skin_mat, subsurf=2),
        attach_sculpted(arm, "Head", "cyl", (0.105, 0, 1.628), (0.032, 0.028, 0.056), skin_mat, subsurf=1, rot=(0, -1.75, 0), taper_z=0.45),
        attach_sculpted(arm, "Head", "sphere", (-0.01, 0.092, 1.635), (0.028, 0.022, 0.055), skin_mat, subsurf=1),
        attach_sculpted(arm, "Head", "sphere", (-0.01, -0.092, 1.635), (0.028, 0.022, 0.055), skin_mat, subsurf=1),
        attach_sculpted(arm, "Head", "sphere", (0.096, 0.036, 1.648), (0.020, 0.022, 0.020), eye_mat, subsurf=0),
        attach_sculpted(arm, "Head", "sphere", (0.096, -0.036, 1.648), (0.020, 0.022, 0.020), eye_mat, subsurf=0),
    ]

    # Coat lapels
    for sgn in (1.0, -1.0):
        parts.append(
            attach_sculpted(arm, "Chest", "cube", (0.125, sgn * 0.056, 1.28), (0.025, 0.06, 0.24), lapel_mat, subsurf=0, rot=(sgn * 0.25, -0.1, 0))
        )

    # Articulated arms & hands
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        parts.append(attach_sculpted(arm, f"Shoulder{side}", "sphere", (0, sgn * 0.22, 1.37), (0.125, 0.125, 0.125), coat_mat, subsurf=1))
        parts.append(attach_sculpted(arm, f"UpperArm{side}", "cyl", (0, sgn * 0.225, 1.24), (0.102, 0.102, 0.29), coat_mat, subsurf=1, taper_z=1.18))
        parts.append(attach_sculpted(arm, f"Forearm{side}", "cyl", (0, sgn * 0.228, 0.975), (0.088, 0.088, 0.25), coat_mat, subsurf=1, taper_z=1.22))
        parts.append(attach_sculpted(arm, f"Hand{side}", "sphere", (0.01, sgn * 0.228, 0.805), (0.072, 0.054, 0.095), boot_mat if spec.get("hero") else skin_mat, subsurf=1))

    # Articulated legs & heavy winter boots
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        parts.append(attach_sculpted(arm, f"Thigh{side}", "cyl", (0, sgn * 0.105, 0.68), (0.155, 0.155, 0.41), trouser_mat, subsurf=1, taper_z=1.28))
        parts.append(attach_sculpted(arm, f"Shin{side}", "cyl", (0, sgn * 0.105, 0.295), (0.118, 0.118, 0.37), trouser_mat, subsurf=1, taper_z=1.25))
        parts.append(attach_sculpted(arm, f"Foot{side}", "cyl", (0, sgn * 0.105, 0.12), (0.112, 0.112, 0.14), boot_mat, subsurf=1))
        parts.append(attach_sculpted(arm, f"Foot{side}", "cube", (0.055, sgn * 0.105, 0.048), (0.22, 0.112, 0.092), boot_mat, subsurf=1))

    # Hair / headgear / role accessories
    if spec.get("gear") == "officer":
        parts.append(attach_sculpted(arm, "Head", "cyl", (-0.008, 0, 1.725), (0.23, 0.22, 0.088), boot_mat, subsurf=1, taper_z=0.9))
        parts.append(attach_sculpted(arm, "Head", "cube", (0.092, 0, 1.682), (0.11, 0.18, 0.018), boot_mat, subsurf=0, rot=(0, 0.14, 0)))
        parts.append(attach_sculpted(arm, "Head", "cube", (0.112, 0, 1.72), (0.02, 0.032, 0.028), brass_mat, subsurf=0))
        for sgn in (1.0, -1.0):
            parts.append(attach_sculpted(arm, "Chest", "cube", (0, sgn * 0.185, 1.41), (0.08, 0.095, 0.022), brass_mat, subsurf=0))
    elif spec.get("gear") == "goggles":
        parts.append(attach_sculpted(arm, "Head", "sphere", (-0.008, 0, 1.675), (0.22, 0.21, 0.16), lapel_mat, subsurf=1))
        for sgn in (1.0, -1.0):
            parts.append(attach_sculpted(arm, "Head", "torus", (0.102, sgn * 0.034, 1.702), (0.058, 0.058, 0.058), brass_mat, subsurf=0, rot=(0, math.pi / 2, 0)))
    elif spec.get("hood"):
        parts.append(attach_sculpted(arm, "Head", "sphere", (-0.032, 0, 1.65), (0.25, 0.25, 0.265), coat_mat, subsurf=1))
        parts.append(attach_sculpted(arm, "Head", "torus", (0.056, 0, 1.645), (0.22, 0.22, 0.14), fur_mat, subsurf=1, rot=(0, math.pi / 2, 0)))
    else:
        parts.append(attach_sculpted(arm, "Head", "sphere", (-0.012, 0, 1.675), (0.215, 0.205, 0.165), hair_mat, subsurf=1))
        if spec.get("bun"):
            parts.append(attach_sculpted(arm, "Head", "sphere", (-0.12, 0, 1.65), (0.105, 0.105, 0.105), hair_mat, subsurf=1))

    if spec.get("hero"):
        parts.append(attach_sculpted(arm, "Chest", "cube", (-0.155, -0.055, 1.24), (0.042, 0.11, 0.44), scarf_mat, subsurf=1, rot=(0, -0.22, 0)))
    if spec.get("gear") == "steth":
        parts.append(attach_sculpted(arm, "Chest", "torus", (0.06, 0, 1.38), (0.18, 0.18, 0.08), boot_mat, subsurf=0, rot=(math.pi * 0.42, 0, math.pi / 2)))
    if spec.get("gear") == "epaulettes":
        for sgn in (1.0, -1.0):
            parts.append(attach_sculpted(arm, "Chest", "cube", (0, sgn * 0.185, 1.41), (0.08, 0.095, 0.022), brass_mat, subsurf=0))
    if spec.get("beard"):
        parts.append(attach_sculpted(arm, "Head", "sphere", (0.058, 0, 1.56), (0.12, 0.14, 0.11), hair_mat, subsurf=1))
    elif spec.get("mustache"):
        parts.append(attach_sculpted(arm, "Head", "cube", (0.095, 0, 1.592), (0.028, 0.072, 0.018), hair_mat, subsurf=0))
    if spec.get("glasses"):
        for sgn in (1.0, -1.0):
            parts.append(attach_sculpted(arm, "Head", "torus", (0.112, sgn * 0.036, 1.648), (0.044, 0.044, 0.025), brass_mat, subsurf=0, rot=(0, math.pi / 2, 0)))

    if bake_res > 0:
        bake_ao_lightmap_gpu(parts, f"{char_id}_ao", res=bake_res, samples=max(24, samples // 2))

    author_action(arm, "Idle", frames=32, hip_amp=0.0, knee_amp=0.0, arm_amp=0.03, elbow_amp=0.02, bob=0.008)
    author_action(arm, "Walk", frames=24, hip_amp=0.45, knee_amp=0.52, arm_amp=0.36, elbow_amp=0.32, bob=0.034)
    author_action(arm, "Run", frames=16, hip_amp=0.76, knee_amp=0.82, arm_amp=0.66, elbow_amp=0.58, bob=0.062)
    author_action(arm, "Climb", frames=24, hip_amp=0.45, knee_amp=0.35, arm_amp=0.52, elbow_amp=0.25, bob=0.025, climb=True)

    out_path = MODELS_3D_DIR / "characters" / f"{char_id}.glb"
    export_glb(out_path, use_selection=False, export_animations=True)
    update_manifest(
        "characters",
        char_id,
        generated_by=f"colab-cycles-{str(gpu_info['device_type']).lower()}",
        schema_version=2,
    )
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
        print(f"[Character v2] Rigging & baking {char_id}...", flush=True)
        build_character(char_id, spec, samples=args.samples, bake_res=args.bake_res)


if __name__ == "__main__":
    main()
