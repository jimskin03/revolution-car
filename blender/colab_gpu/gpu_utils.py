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
        elif section == "biomes":
            data["biomeVersion"] = int(schema_version)
    MANIFEST_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _panorama_is_black(path: Path, threshold: float = 0.01) -> tuple:
    """Return (is_black, mean_brightness) for a saved panorama PNG."""
    try:
        img = bpy.data.images.load(str(path), check_existing=False)
    except Exception as exc:
        print(f"[Panorama] Could not read {path} ({exc})", flush=True)
        return True, 0.0
    try:
        px = img.pixels[:]
        n = len(px) // 4
        if n == 0:
            return True, 0.0
        step = max(1, n // 40000)
        total = 0.0
        count = 0
        for i in range(0, n, step):
            total += px[i * 4] + px[i * 4 + 1] + px[i * 4 + 2]
            count += 3
        mean = total / max(1, count)
        return mean < threshold, mean
    finally:
        bpy.data.images.remove(img)


def render_continent_panorama_gpu(
    out_paths: List[Path],
    sky_top: tuple = (0.04, 0.08, 0.16),
    sky_mid: tuple = (0.14, 0.22, 0.34),
    sky_horizon: tuple = (0.48, 0.56, 0.66),
    samples: int = 32,
    width: int = 1600,
    height: int = 900,
    cam_dist: Optional[float] = None,
) -> None:
    """Render a widescreen Cycles GPU horizon panorama framing the active continent landmark."""
    import shutil
    from mathutils import Vector

    scene = bpy.context.scene
    mesh_objs = [o for o in scene.objects if o.type == "MESH"]
    if not mesh_objs:
        print("[Panorama] No mesh objects in scene; skipping panorama render.", flush=True)
        return

    # Compute combined world bounding box
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in mesh_objs:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    center = (mins + maxs) * 0.5
    size = maxs - mins
    span = max(size.x, size.y, size.z, 10.0)
    dist = float(cam_dist) if cam_dist is not None else span * 1.95

    # Build vertical sky gradient world shader
    world = bpy.data.worlds.new("ContinentPanoramaWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*sky_horizon[:3], 1.0)
    mid_el = ramp.color_ramp.elements.new(0.28)
    mid_el.color = (*sky_mid[:3], 1.0)
    ramp.color_ramp.elements[-1].position = 0.72
    ramp.color_ramp.elements[-1].color = (*sky_top[:3], 1.0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.35
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Soft frozen snow ground plane for horizon continuity
    bpy.ops.mesh.primitive_plane_add(size=span * 24.0, location=(center.x, center.y, mins.z - 0.05))
    gnd = bpy.context.active_object
    gnd.data.materials.append(make_pbr_mat("panorama_ground", sky_horizon[:3], roughness=0.92))

    # Key sunlight + rim light
    bpy.ops.object.light_add(type="SUN", location=(dist, -dist * 0.8, dist * 0.9))
    sun = bpy.context.active_object
    sun.data.energy = 3.2
    sun.data.color = (1.0, 0.93, 0.84)
    sun.rotation_euler = (1.05, 0.25, 0.65)

    # Frame from front-3/4 (+Y/-Y in Blender maps to +Z/-Z in Three.js)
    cam_pos = Vector((center.x + dist * 0.28, center.y - dist, max(mins.z + span * 0.22, center.z * 0.65)))
    bpy.ops.object.camera_add(location=cam_pos)
    cam = bpy.context.active_object
    cam.data.lens = 26.0
    cam.data.clip_end = max(1000.0, span * 40.0)
    direction = Vector((center.x, center.y, center.z * 0.92)) - cam_pos
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    prev_samples = scene.cycles.samples
    scene.cycles.samples = max(12, int(samples))
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    if not out_paths:
        scene.cycles.samples = prev_samples
        return

    primary = Path(out_paths[0])
    primary.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(primary)

    prev_denoise = scene.cycles.use_denoising
    prev_denoiser = scene.cycles.denoiser
    prev_persistent = scene.render.use_persistent_data
    prev_device = scene.cycles.device

    def _render_checked(label: str) -> bool:
        bpy.ops.render.render(write_still=True)
        black, mean = _panorama_is_black(primary)
        print(
            f"[Panorama] {label}: {primary.name} mean brightness {mean:.4f}"
            + (" -> BLACK frame" if black else " -> ok"),
            flush=True,
        )
        return not black

    try:
        # The Colab T4 (Cycles OptiX) saved fully black panorama frames with the
        # default GPU settings, while the same scene renders correctly on CPU.
        # Render the panorama without denoising / persistent data first, then fall
        # back to CPU if the saved frame is still black.
        scene.cycles.use_denoising = False
        scene.render.use_persistent_data = False
        ok = _render_checked(f"GPU ({scene.cycles.device})")
        if not ok and scene.cycles.device != "CPU":
            scene.cycles.device = "CPU"
            ok = _render_checked("CPU fallback")
        if not ok:
            scene.cycles.use_denoising = prev_denoise
            try:
                scene.cycles.denoiser = "OPENIMAGEDENOISE"
            except Exception:
                pass
            ok = _render_checked("CPU + OIDN fallback")
        if not ok:
            print("[Panorama] WARNING: panorama is still black after fallbacks.", flush=True)
        print(f"[Panorama] Rendered {primary} ({width}x{height}, {samples} spp)", flush=True)
        for extra in out_paths[1:]:
            ep = Path(extra)
            ep.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(primary, ep)
            print(f"[Panorama] Copied -> {ep}", flush=True)
    except Exception as exc:
        print(f"[Panorama] Render skipped ({exc})", flush=True)
    finally:
        scene.cycles.samples = prev_samples
        scene.cycles.use_denoising = prev_denoise
        scene.cycles.denoiser = prev_denoiser
        scene.render.use_persistent_data = prev_persistent
        scene.cycles.device = prev_device


def parse_script_args() -> List[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1 :]
    return []
