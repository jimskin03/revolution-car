"""Shared CUDA/OptiX GPU acceleration, Cycles AO/lightmap baking, and glTF export helpers
for The Last Meridian 3D Colab pipeline.

Coordinate Contract (glTF export_yup=True):
  Blender (X, Y, Z) -> Three.js (X, Z, -Y)
  - Train length runs along Blender +X (0..18.0m per carriage)
  - Height runs along Blender +Z (LOWER=0.45, UPPER=4.05, ROOF=7.65)
  - Three.js +Z side wall (Wall_PosZ) sits at Blender Y = -3.55
  - Three.js -Z side wall (Wall_NegZ) sits at Blender Y = +3.55
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import bpy

REPO_ROOT = Path(__file__).resolve().parents[2]
MODELS_3D_DIR = REPO_ROOT / "models" / "3d"
MANIFEST_PATH = MODELS_3D_DIR / "manifest.json"


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def configure_cycles_gpu(samples: int = 128, prefer_optix: bool = True) -> Dict[str, object]:
    """Enable NVIDIA OptiX (preferred) or CUDA compute devices for Cycles on Google Colab."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2

    # T4 (15 GB VRAM) friendly persistent cache / tile settings
    scene.render.use_persistent_data = True
    if hasattr(scene.cycles, "use_auto_tile"):
        scene.cycles.use_auto_tile = True
        scene.cycles.tile_size = 1024

    info: Dict[str, object] = {"device_type": "CPU", "devices": [], "denoiser": "OPENIMAGEDENOISE"}
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception as exc:
        print(f"[GPU] Cycles prefs unavailable ({exc}); falling back to CPU.", flush=True)
        scene.cycles.device = "CPU"
        return info

    backends = ("OPTIX", "CUDA") if prefer_optix else ("CUDA", "OPTIX")
    for backend in backends:
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devices = [d for d in prefs.devices if d.type == backend]
            if gpu_devices:
                for d in prefs.devices:
                    d.use = d.type == backend
                scene.cycles.device = "GPU"
                if backend == "OPTIX":
                    try:
                        scene.cycles.denoiser = "OPTIX"
                        info["denoiser"] = "OPTIX"
                    except Exception:
                        scene.cycles.denoiser = "OPENIMAGEDENOISE"
                else:
                    scene.cycles.denoiser = "OPENIMAGEDENOISE"
                info["device_type"] = backend
                info["devices"] = [d.name for d in gpu_devices]
                print(f"[GPU] Enabled Cycles {backend}: {info['devices']} (denoiser={info['denoiser']})", flush=True)
                return info
        except Exception as exc:
            print(f"[GPU] Backend {backend} probe failed: {exc}", flush=True)

    scene.cycles.device = "CPU"
    print("[GPU] No CUDA/OptiX device detected; using CPU.", flush=True)
    return info


def make_pbr_mat(
    name: str,
    color: tuple,
    metallic: float = 0.0,
    roughness: float = 0.55,
    emit: Optional[tuple] = None,
    emit_strength: float = 0.0,
    alpha: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return mat
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Alpha"].default_value = float(alpha)
    if emit is not None and emit_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emit[:3], 1.0)
        elif "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = (*emit[:3], 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = float(emit_strength)
    if alpha < 0.999:
        if hasattr(mat, "blend_method"):
            try:
                mat.blend_method = "BLEND"
            except Exception:
                pass
        if hasattr(mat, "surface_render_method"):
            try:
                mat.surface_render_method = "BLENDED"
            except Exception:
                pass
    return mat


def bake_ao_lightmap_gpu(
    objects: Iterable[bpy.types.Object],
    image_name: str,
    res: int = 1024,
    samples: int = 64,
) -> Optional[bpy.types.Image]:
    """Smart-UV-unwrap target meshes, bake Cycles GPU Ambient Occlusion into a packed image,
    and multiply it into each material's Base Color channel for crisp PBR interior depth."""
    mesh_objs = [o for o in objects if o.type == "MESH" and o.data and len(o.data.polygons) > 0]
    if not mesh_objs:
        return None

    bpy.ops.object.select_all(action="DESELECT")
    for obj in mesh_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]

    # Ensure UV map exists on each mesh
    for obj in mesh_objs:
        if not obj.data.uv_layers:
            obj.data.uv_layers.new(name="UVMap")

    # Fast combined Smart UV unwrap across selected meshes
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.012, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
    except Exception as exc:
        print(f"[Bake] UV unwrap warning: {exc}", flush=True)
        if bpy.context.object and bpy.context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

    img = bpy.data.images.new(name=image_name, width=res, height=res, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"

    temp_nodes: List[tuple] = []
    seen_mats = set()
    for obj in mesh_objs:
        for slot in obj.material_slots:
            mat = slot.material
            if not mat or mat in seen_mats or not mat.use_nodes:
                continue
            seen_mats.add(mat)
            nt = mat.node_tree
            tex_node = nt.nodes.new("ShaderNodeTexImage")
            tex_node.name = "__meridian_bake_target__"
            tex_node.image = img
            for n in nt.nodes:
                n.select = False
            tex_node.select = True
            nt.nodes.active = tex_node
            temp_nodes.append((mat, tex_node))

    scene = bpy.context.scene
    prev_samples = scene.cycles.samples
    scene.cycles.samples = max(16, int(samples))
    scene.render.bake.margin = 4
    scene.render.bake.use_clear = True

    try:
        bpy.ops.object.bake(type="AO")
        img.pack()
        print(f"[Bake] Completed GPU AO bake '{image_name}' ({res}x{res}, {samples} spp)", flush=True)
    except Exception as exc:
        print(f"[Bake] AO bake skipped ({exc})", flush=True)
        for mat, node in temp_nodes:
            mat.node_tree.nodes.remove(node)
        bpy.data.images.remove(img)
        scene.cycles.samples = prev_samples
        return None
    finally:
        scene.cycles.samples = prev_samples

    # Wire baked AO to glTF Material Output "Occlusion" socket so Principled BSDF Base Color exports intact
    for mat, bake_node in temp_nodes:
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            nt.nodes.remove(bake_node)
            continue
        group_name = "glTF Material Output"
        ng = bpy.data.node_groups.get(group_name)
        if ng is None:
            ng = bpy.data.node_groups.new(group_name, "ShaderNodeTree")
            if hasattr(ng, "interface"):
                ng.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
            else:
                ng.inputs.new("NodeSocketFloat", "Occlusion")
        gltf_node = nt.nodes.new("ShaderNodeGroup")
        gltf_node.node_tree = ng
        nt.links.new(bake_node.outputs["Color"], gltf_node.inputs["Occlusion"])

    return img


def export_glb(filepath: Path, use_selection: bool = False, export_animations: bool = True) -> None:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(filepath),
        export_format="GLB",
        use_selection=use_selection,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_animations=export_animations,
        export_nla_strips=export_animations,
    )
    print(f"[GLB] Exported {filepath} ({filepath.stat().st_size / 1024:.1f} KB)", flush=True)


def update_manifest(
    section: str,
    item_id: str,
    generated_by: str = "colab-gpu-cycles",
    schema_version: Optional[int] = None,
) -> None:
    """Safely register an exported asset ID in models/3d/manifest.json."""
    MODELS_3D_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "version": 1,
        "generatedBy": generated_by,
        "carriages": [],
        "characters": [],
        "biomes": [],
    }
    if MANIFEST_PATH.exists():
        try:
            loaded = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
        except Exception:
            pass
    lst = list(data.get(section, []))
    if item_id not in lst:
        lst.append(item_id)
    data[section] = sorted(lst)
    data["generatedBy"] = generated_by
    if schema_version is not None:
        if section == "carriages":
            data["carriageVersion"] = int(schema_version)
        elif section == "characters":
            data["characterVersion"] = int(schema_version)
    MANIFEST_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def parse_script_args() -> List[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1 :]
    return []
