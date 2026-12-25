"""Shared CUDA/OptiX GPU acceleration, Cycles AO/lightmap baking, Snowpiercer
sub-zero freeze encasement, panorama rendering, and glTF export helpers
for The Last Meridian 3D Colab pipeline.

Coordinate Contract (glTF export_yup=True):
  Blender (X, Y, Z) -> Three.js (X, Z, -Y)
  - Train length runs along Blender +X (0..18.0m per carriage)
  - Height runs along Blender +Z (LOWER=0.45, UPPER=4.05, ROOF=7.65)
  - Three.js +Z side wall (Wall_PosZ) sits at Blender Y = -3.55
  - Three.js -Z side wall (Wall_NegZ) sits at Blender Y = +3.55
"""
from __future__ import annotations

import math
import json
import random
import shutil
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector, noise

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


def _scene_bounds(mesh_objs: Iterable[bpy.types.Object]) -> Tuple[Vector, Vector, Vector, Vector]:
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    found = False
    for obj in mesh_objs:
        if obj.type != "MESH":
            continue
        found = True
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    if not found:
        mins = Vector((-10, -10, 0))
        maxs = Vector((10, 10, 40))
    return mins, maxs, (mins + maxs) * 0.5, maxs - mins


def _bm_to_obj(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material, smooth: bool = False) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if mesh.polygons:
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
        mesh.update()
    return obj


def _bm_box(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)


def _bm_beam(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, thickness: float, depth: Optional[float] = None) -> None:
    vec = p1 - p0
    length = vec.length
    if length < 1e-4:
        return
    z_axis = vec.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_axis.z) < 0.96 else Vector((1.0, 0.0, 0.0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    scl = Matrix.Diagonal((thickness, depth if depth is not None else thickness, length, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((p0 + p1) * 0.5) @ rot @ scl)


def encase_landmark_in_snowpiercer_freeze(
    mesh_objs: List[bpy.types.Object],
    continent_id: str,
) -> List[bpy.types.Object]:
    """Wrap a continent landmark in Snowpiercer windward snowdrifts, glacial icicles,
    frost rime crusts, and half-buried perimeter rubble so no landmark ever stands clean or bare.
    """
    if any(o.name.startswith("snowpiercer_freeze_") for o in bpy.context.scene.objects):
        return []

    mins, maxs, center, size = _scene_bounds(mesh_objs)
    base_r = max(4.5, max(size.x, size.y) * 0.48)
    height = max(12.0, size.z)
    seed = sum(ord(ch) * (i + 1) for i, ch in enumerate(continent_id or "freeze"))
    rng = random.Random(seed + 404)

    snow_mat = make_pbr_mat("freeze_snowdrift", (0.58, 0.68, 0.78), metallic=0.02, roughness=0.92)
    ice_mat = make_pbr_mat("freeze_glacier_ice", (0.34, 0.52, 0.68), metallic=0.08, roughness=0.28)
    rubble_mat = make_pbr_mat("freeze_buried_concrete", (0.14, 0.17, 0.21), metallic=0.08, roughness=0.92)

    bm_snow = bmesh.new()
    bm_ice = bmesh.new()
    bm_rubble = bmesh.new()

    # 1. Sculpted windward snowdrift collar piled deeply against the base
    rings = 5
    segs = 28
    ring_verts: List[List[bmesh.types.BMVert]] = []
    for ri in range(rings):
        t = ri / (rings - 1)  # 0 = inner high collar hugging landmark, 1 = outer skirt
        rad = base_r * (0.56 + t * 0.92)
        z_base = mins.z + (1.0 - t) ** 1.35 * min(height * 0.16, 8.2) - t * 0.35
        row = []
        for si in range(segs):
            ang = (si / segs) * math.pi * 2.0
            # Windward drift builds higher on the -X/-Y flank
            wind_bias = 0.62 + 0.55 * max(0.0, math.cos(ang + 2.3))
            n = noise.noise(Vector((math.cos(ang) * 1.8 + seed * 0.1, math.sin(ang) * 1.8, t * 2.4)))
            r_j = rad * (1.0 + n * 0.22)
            z_j = z_base * wind_bias + n * (1.0 - t * 0.7) * 1.85
            if ri == rings - 1:
                z_j = mins.z - 0.15
            row.append(bm_snow.verts.new((center.x + math.cos(ang) * r_j, center.y + math.sin(ang) * r_j, z_j)))
        ring_verts.append(row)
    for ri in range(rings - 1):
        for si in range(segs):
            ns = (si + 1) % segs
            bm_snow.faces.new([
                ring_verts[ri][si],
                ring_verts[ri + 1][si],
                ring_verts[ri + 1][ns],
                ring_verts[ri][ns],
            ])

    # 2. Extra sculpted blue-white glacier pressure slabs thrusting around base
    for i in range(9):
        ang = (i / 9.0) * math.pi * 2.0 + rng.uniform(-0.22, 0.22)
        dist = base_r * rng.uniform(0.68, 1.18)
        cx = center.x + math.cos(ang) * dist
        cy = center.y + math.sin(ang) * dist
        h = rng.uniform(2.6, min(9.5, height * 0.20))
        w = rng.uniform(2.2, 5.2)
        bmesh.ops.create_cone(
            bm_ice,
            cap_ends=True,
            cap_tris=True,
            segments=6,
            radius1=w,
            radius2=w * 0.18,
            depth=h,
            matrix=Matrix.Translation((cx, cy, mins.z + h * 0.36))
            @ Euler((rng.uniform(-0.28, 0.28), rng.uniform(-0.28, 0.28), ang), "XYZ").to_matrix().to_4x4(),
        )

    # 3. Windward hanging glacial icicle clusters & frost ledges along mid/upper silhouette
    icicle_count = 16
    for i in range(icicle_count):
        ang = rng.uniform(0.0, math.pi * 2.0)
        frac_z = rng.uniform(0.18, 0.72)
        # Taper radial offset inward roughly with height
        r_at_h = base_r * (0.48 * (1.0 - frac_z * 0.62))
        ix = center.x + math.cos(ang) * r_at_h
        iy = center.y + math.sin(ang) * r_at_h
        iz = mins.z + height * frac_z
        ilen = rng.uniform(1.6, min(5.4, height * 0.10))
        irad = rng.uniform(0.22, 0.52)
        bmesh.ops.create_cone(
            bm_ice,
            cap_ends=True,
            cap_tris=True,
            segments=5,
            radius1=0.04,
            radius2=irad,
            depth=ilen,
            matrix=Matrix.Translation((ix, iy, iz - ilen * 0.5)),
        )

    # 4. Half-buried perimeter concrete rubble slabs hugging the drifts
    for i in range(7):
        ang = (i / 7.0) * math.pi * 2.0 + rng.uniform(-0.3, 0.3)
        dist = base_r * rng.uniform(0.85, 1.32)
        _bm_box(
            bm_rubble,
            (center.x + math.cos(ang) * dist, center.y + math.sin(ang) * dist, mins.z + rng.uniform(0.4, 2.0)),
            (rng.uniform(2.8, 5.8), rng.uniform(2.2, 4.4), rng.uniform(1.4, 3.2)),
            (rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0.0, math.pi)),
        )

    created = [
        _bm_to_obj("snowpiercer_freeze_drifts", bm_snow, snow_mat, smooth=True),
        _bm_to_obj("snowpiercer_freeze_icicles", bm_ice, ice_mat, smooth=False),
        _bm_to_obj("snowpiercer_freeze_rubble", bm_rubble, rubble_mat, smooth=False),
    ]
    print(f"[Freeze] Encased '{continent_id}' landmark with drifts, icicles & buried rubble.", flush=True)
    return created


def bake_ao_lightmap_gpu(
    objects: Iterable[bpy.types.Object],
    image_name: str,
    res: int = 1024,
    samples: int = 64,
) -> Optional[bpy.types.Image]:
    """Smart-UV-unwrap target meshes, optionally encase landmarks in Snowpiercer freeze,
    bake Cycles GPU Ambient Occlusion into a packed image, and wire it to glTF Occlusion.
    """
    mesh_objs = [o for o in objects if o.type == "MESH" and o.data and len(o.data.polygons) > 0]
    if not mesh_objs:
        return None

    if "landmark_" in image_name:
        continent_id = image_name.replace("ao_landmark_", "").replace("landmark_", "").replace("_ao", "")
        freeze_objs = encase_landmark_in_snowpiercer_freeze(mesh_objs, continent_id)
        mesh_objs.extend(freeze_objs)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in mesh_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]

    for obj in mesh_objs:
        if not obj.data.uv_layers:
            obj.data.uv_layers.new(name="UVMap")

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
    """Safely register an exported asset ID in models/3d/manifest.json without downgrading versions."""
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
            data["carriageVersion"] = max(int(data.get("carriageVersion", 1)), int(schema_version))
        elif section == "characters":
            data["characterVersion"] = max(int(data.get("characterVersion", 1)), int(schema_version))
        elif section == "biomes":
            data["biomeVersion"] = max(int(data.get("biomeVersion", 1)), int(schema_version))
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


def _make_mist_veil_mat(name: str, color: Tuple[float, float, float], max_alpha: float = 0.55) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    noise_n = nt.nodes.new("ShaderNodeTexNoise")
    noise_n.inputs["Scale"].default_value = 3.8
    noise_n.inputs["Detail"].default_value = 6.0
    noise_n.inputs["Roughness"].default_value = 0.65

    ramp_z = nt.nodes.new("ShaderNodeValToRGB")
    ramp_z.color_ramp.elements[0].position = 0.0
    ramp_z.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    ramp_z.color_ramp.elements[1].position = 0.90
    ramp_z.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)

    ramp_n = nt.nodes.new("ShaderNodeValToRGB")
    ramp_n.color_ramp.elements[0].position = 0.30
    ramp_n.color_ramp.elements[0].color = (0.15, 0.15, 0.15, 1.0)
    ramp_n.color_ramp.elements[1].position = 0.78
    ramp_n.color_ramp.elements[1].color = (max_alpha, max_alpha, max_alpha, 1.0)

    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.98
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.45
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp_z.inputs["Fac"])
    nt.links.new(tex.outputs["Generated"], noise_n.inputs["Vector"])
    nt.links.new(noise_n.outputs["Fac"], ramp_n.inputs["Fac"])
    nt.links.new(ramp_z.outputs["Color"], mult.inputs[0])
    nt.links.new(ramp_n.outputs["Color"], mult.inputs[1])
    nt.links.new(mult.outputs["Value"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _build_snowpiercer_panorama_world(
    continent_id: str,
    center: Vector,
    mins: Vector,
    span: float,
    dist: float,
) -> None:
    """Surround the active continent landmark with a buried, frozen Snowpiercer world:
    sculpted snowdrifts, jagged glacier ridges, half-submerged ruined city skylines,
    collapsed overpasses, tilted cargo cranes, snowed-in transmission towers, and whiteout mist.
    """
    seed = sum(ord(c) * (i + 1) for i, c in enumerate(continent_id))
    rng = random.Random(seed + 909)
    is_polar = continent_id == "antarctica"

    snow_mat = make_pbr_mat("pano_snow", (0.56, 0.66, 0.76), roughness=0.94)
    ice_mat = make_pbr_mat("pano_glacier_ice", (0.28, 0.44, 0.58), metallic=0.06, roughness=0.30)
    rock_mat = make_pbr_mat("pano_frozen_rock", (0.09, 0.12, 0.16), metallic=0.10, roughness=0.92)
    steel_mat = make_pbr_mat("pano_rusted_steel", (0.14, 0.15, 0.18), metallic=0.68, roughness=0.66)
    ruin_mat = make_pbr_mat("pano_ruin_concrete", (0.13, 0.16, 0.21), metallic=0.08, roughness=0.90)
    far_peak_mat = make_pbr_mat(
        "pano_far_peaks",
        (0.16, 0.24, 0.32),
        roughness=0.95,
        emit=(0.08, 0.13, 0.18),
        emit_strength=0.45,
    )
    mist_mat = _make_mist_veil_mat(
        "pano_whiteout_mist",
        (0.28, 0.46, 0.44) if is_polar else (0.38, 0.48, 0.58),
        max_alpha=0.58,
    )
    spindrift_mat = _make_mist_veil_mat("pano_spindrift", (0.55, 0.65, 0.75), max_alpha=0.46)

    # 1. Sculpted wind-carved snowdrift & glacier terrain (never a flat plane)
    terrain_span = max(320.0, span * 9.5)
    grid_n = 58
    bm_g = bmesh.new()
    verts: List[List[bmesh.types.BMVert]] = []
    for i in range(grid_n):
        row = []
        tx = (i / (grid_n - 1)) - 0.5
        wx = center.x + tx * terrain_span
        for j in range(grid_n):
            ty = (j / (grid_n - 1)) - 0.5
            wy = center.y + ty * terrain_span
            d = math.hypot(wx - center.x, wy - center.y)
            n1 = noise.noise(Vector((wx * 0.018 + seed * 0.1, wy * 0.018, 0.4)))
            n2 = noise.noise(Vector((wx * 0.052, wy * 0.052 + seed * 0.07, 1.3)))
            # Keep landmark core slightly lower than sweeping flanks so drifts hug base
            bowl = min(1.0, max(0.0, (d - span * 0.32) / (span * 1.4)))
            ridge = abs(n1) * 16.0 + n2 * 5.2
            # Lift dramatic horizon hills behind the landmark (+Y side)
            back_lift = max(0.0, (wy - center.y) / (terrain_span * 0.48)) ** 1.35 * 22.0
            wz = mins.z - 0.6 + bowl * ridge + back_lift
            # Carve slight frozen river/harbor trough in front of landmark
            if abs(wy - (center.y - span * 0.68)) < span * 0.24 and d > span * 0.35:
                wz -= 3.5 * (1.0 - abs(wy - (center.y - span * 0.68)) / (span * 0.24))
            row.append(bm_g.verts.new((wx, wy, wz)))
        verts.append(row)
    for i in range(grid_n - 1):
        for j in range(grid_n - 1):
            bm_g.faces.new([verts[i][j], verts[i + 1][j], verts[i + 1][j + 1], verts[i][j + 1]])
    _bm_to_obj("pano_sculpted_terrain", bm_g, snow_mat, smooth=True)

    # Blue-white frozen harbor / glacier ice slabs breaking through the trough
    bm_ice = bmesh.new()
    for k in range(18):
        ang = rng.uniform(-math.pi, math.pi)
        r = span * rng.uniform(0.55, 2.6)
        ix = center.x + math.cos(ang) * r
        iy = center.y + math.sin(ang) * r
        if iy < center.y - span * 0.25 and abs(ix - center.x) < span * 0.32:
            continue
        bmesh.ops.create_cone(
            bm_ice,
            cap_ends=True,
            cap_tris=True,
            segments=6,
            radius1=rng.uniform(span * 0.08, span * 0.20),
            radius2=rng.uniform(span * 0.015, span * 0.05),
            depth=rng.uniform(span * 0.14, span * 0.44),
            matrix=Matrix.Translation((ix, iy, mins.z + span * 0.06))
            @ Euler((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), rng.uniform(0, 6.28)), "XYZ").to_matrix().to_4x4(),
        )
    _bm_to_obj("pano_glacier_ridges", bm_ice, ice_mat, smooth=False)

    # 2. Buried post-apocalyptic civilisation surrounding every landmark
    bm_ruin = bmesh.new()
    bm_cap = bmesh.new()
    bm_steel = bmesh.new()

    # Keep central sightline corridor in front of the -Y camera clear so landmark dominates frame
    skyline_count = 36 if not is_polar else 16
    for i in range(skyline_count):
        if i < skyline_count * 0.65:
            # Framing arc behind and flanking the landmark (+Y, ±X)
            ang = rng.uniform(-0.18, math.pi + 0.18)
            r = span * rng.uniform(0.95, 2.75)
        else:
            # Flanking side ruins further out (±X, slightly forward)
            side = -1.0 if i % 2 == 0 else 1.0
            ang = math.pi * 0.5 - side * rng.uniform(1.05, 1.48)
            r = span * rng.uniform(1.15, 2.15)
        bx = center.x + math.cos(ang) * r
        by = center.y + math.sin(ang) * r
        if by < center.y and abs(bx - center.x) < span * 0.62:
            continue
        bw = span * rng.uniform(0.11, 0.24)
        bd = span * rng.uniform(0.10, 0.22)
        bh = span * rng.uniform(0.28, 0.92 if not is_polar else 0.42)
        tilt_x = rng.uniform(-0.07, 0.07)
        tilt_y = rng.uniform(-0.09, 0.09)
        _bm_box(bm_ruin, (bx, by, mins.z + bh * 0.42), (bw, bd, bh), (tilt_x, tilt_y, rng.uniform(-0.3, 0.3)))
        # Snow-caked torn upper tier / cap
        _bm_box(bm_cap, (bx, by, mins.z + bh * 0.85), (bw * 1.04, bd * 1.04, span * 0.03), (tilt_x, tilt_y, rng.uniform(-0.3, 0.3)))
        if rng.random() > 0.48:
            sh = bh * rng.uniform(0.18, 0.34)
            _bm_box(bm_ruin, (bx + rng.uniform(-bw * 0.2, bw * 0.2), by, mins.z + bh * 0.88 + sh * 0.35), (bw * 0.48, bd * 0.52, sh), (tilt_x, tilt_y, 0.0))

    # Collapsed highway overpass spanning left or right flank
    for side in (-1.0, 1.0):
        ox = center.x + side * span * 0.92
        oy = center.y + span * (0.28 if side < 0 else -0.18)
        for px in (-span * 0.22, span * 0.14):
            _bm_box(bm_ruin, (ox + px, oy, mins.z + span * 0.09), (span * 0.05, span * 0.11, span * 0.22))
        _bm_box(bm_ruin, (ox - span * 0.12, oy, mins.z + span * 0.19), (span * 0.46, span * 0.14, span * 0.025), (0.0, 0.06 * side, 0.18 * side))
        _bm_box(bm_cap, (ox - span * 0.12, oy, mins.z + span * 0.205), (span * 0.46, span * 0.145, span * 0.012), (0.0, 0.06 * side, 0.18 * side))
        _bm_box(bm_ruin, (ox + span * 0.24, oy, mins.z + span * 0.08), (span * 0.34, span * 0.13, span * 0.024), (0.06, -0.45 * side, 0.18 * side))

    # Tilted harbor cargo cranes & snowed-in steel transmission towers
    for i in range(6):
        side = -1.0 if i % 2 == 0 else 1.0
        tx = center.x + side * span * rng.uniform(0.75, 1.85)
        ty = center.y + span * rng.uniform(0.15, 1.55)
        th = span * rng.uniform(0.32, 0.56)
        # Lattice tower / crane mast
        _bm_box(bm_steel, (tx, ty, mins.z + th * 0.46), (span * 0.032, span * 0.032, th), (rng.uniform(-0.14, 0.14), rng.uniform(-0.16, 0.16), 0.0))
        if i % 2 == 0:
            # Tilted cargo crane boom
            _bm_beam(
                bm_steel,
                Vector((tx, ty, mins.z + th * 0.85)),
                Vector((tx - side * span * 0.34, ty, mins.z + th * rng.uniform(0.95, 1.24))),
                span * 0.022,
            )
        else:
            # High-voltage transmission cross-arms
            for fz in (0.68, 0.86):
                _bm_box(bm_steel, (tx, ty, mins.z + th * fz), (span * 0.24, span * 0.018, span * 0.018), (0.0, rng.uniform(-0.18, 0.18), 0.0))

    # Ice-locked freighter hulk silhouette on polar/coastal continents
    if continent_id in ("north_america", "oceania", "antarctica", "europe"):
        sx = center.x - span * 1.15
        sy = center.y + span * 0.35
        _bm_box(bm_steel, (sx, sy, mins.z + span * 0.06), (span * 0.52, span * 0.16, span * 0.14), (0.24, -0.06, 0.42))
        _bm_box(bm_ruin, (sx - span * 0.16, sy - span * 0.06, mins.z + span * 0.16), (span * 0.14, span * 0.13, span * 0.14), (0.24, -0.06, 0.42))

    _bm_to_obj("pano_buried_ruins", bm_ruin, ruin_mat, smooth=False)
    _bm_to_obj("pano_ruin_snowcaps", bm_cap, snow_mat, smooth=False)
    _bm_to_obj("pano_cranes_towers", bm_steel, steel_mat, smooth=False)

    # 3. Receding jagged glacier mountain range wall wrapping the back horizon
    bm_mtn = bmesh.new()
    segs = 72
    bot_v = []
    top_v = []
    r_mtn = terrain_span * 0.48
    for i in range(segs + 1):
        u = i / segs
        ang = -0.35 + u * (math.pi + 0.70)
        mx = center.x + math.cos(ang) * r_mtn
        my = center.y + math.sin(ang) * r_mtn
        n1 = noise.noise(Vector((math.cos(ang) * 3.2 + seed * 0.2, math.sin(ang) * 3.2, 0.7)))
        n2 = noise.noise(Vector((math.cos(ang) * 8.5, math.sin(ang) * 8.5 + seed * 0.1, 2.2)))
        mh = span * (0.65 + max(0.0, 0.65 + n1 * 0.78 + abs(n2) * 0.42))
        bot_v.append(bm_mtn.verts.new((mx, my, mins.z - 8.0)))
        top_v.append(bm_mtn.verts.new((mx, my, mins.z + mh)))
    for i in range(segs):
        bm_mtn.faces.new([bot_v[i], bot_v[i + 1], top_v[i + 1], top_v[i]])
    _bm_to_obj("pano_far_glacier_range", bm_mtn, far_peak_mat, smooth=False)

    # 4. Translucent whiteout mist wall behind landmark & blowing spindrift across its base
    for name, wy, wh, mat in (
        ("pano_mist_far", center.y + span * 1.65, span * 1.35, mist_mat),
        ("pano_mist_mid", center.y + span * 0.68, span * 0.62, mist_mat),
        ("pano_spindrift_base", center.y - span * 0.28, span * 0.28, spindrift_mat),
    ):
        bm_m = bmesh.new()
        _bm_box(bm_m, (center.x, wy, mins.z + wh * 0.40), (terrain_span * 0.92, 0.8, wh))
        _bm_to_obj(name, bm_m, mat, smooth=False)

    # Dark rocky foreground flank ridges framing bottom corners (keeps camera path open)
    bm_rk = bmesh.new()
    for side in (-1.0, 1.0):
        bmesh.ops.create_cone(
            bm_rk,
            cap_ends=True,
            cap_tris=True,
            segments=7,
            radius1=span * 0.55,
            radius2=span * 0.14,
            depth=span * 0.52,
            matrix=Matrix.Translation((center.x + side * span * 1.35, center.y - dist * 0.34, mins.z + span * 0.08)),
        )
    _bm_to_obj("pano_canyon_shoulders", bm_rk, rock_mat, smooth=False)


def render_continent_panorama_gpu(
    out_paths: List[Path],
    sky_top: tuple = (0.0040, 0.0086, 0.0160),
    sky_mid: tuple = (0.0252, 0.0482, 0.0802),
    sky_horizon: tuple = (0.1499, 0.2159, 0.2961),
    samples: int = 32,
    width: int = 1600,
    height: int = 900,
    cam_dist: Optional[float] = None,
) -> None:
    """Render a widescreen 1600x900 Snowpiercer Cycles GPU horizon panorama embedding
    the active continent landmark inside a buried, frozen post-apocalyptic world.
    Strictly preserves the Colab T4 GPU fix (no denoising / no persistent data + black check).
    """
    scene = bpy.context.scene
    mesh_objs = [o for o in scene.objects if o.type == "MESH"]
    if not mesh_objs:
        print("[Panorama] No mesh objects in scene; skipping panorama render.", flush=True)
        return

    mins, maxs, center, size = _scene_bounds(mesh_objs)
    span = max(size.x, size.y, size.z, 18.0)
    dist = float(cam_dist) if cam_dist is not None else span * 1.90

    continent_id = "europe"
    if out_paths:
        continent_id = Path(out_paths[0]).stem.replace("-far", "").lower()

    # Override sky with oppressive Snowpiercer overcast polar storm palette (#0d1722 -> #2c3e50 -> #6c8094)
    is_polar = continent_id == "antarctica"
    s_top = (0.0040, 0.0086, 0.0160)      # #0d1722 linear
    s_mid = (0.018, 0.056, 0.072) if is_polar else (0.0252, 0.0482, 0.0802)  # #2c3e50 linear (polar teal tint)
    s_hor = (0.095, 0.245, 0.220) if is_polar else (0.1499, 0.2159, 0.2961)  # #6c8094 linear (aurora teal tint)
    cloud_col = (0.04, 0.14, 0.13) if is_polar else (0.075, 0.105, 0.140)
    sun_shaft_col = (0.18, 0.56, 0.44) if is_polar else (0.48, 0.58, 0.68)

    world = bpy.data.worlds.new("SnowpiercerPanoramaWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*s_hor, 1.0)
    mid_el = ramp.color_ramp.elements.new(0.24)
    mid_el.color = (*s_mid, 1.0)
    ramp.color_ramp.elements[-1].position = 0.64
    ramp.color_ramp.elements[-1].color = (*s_top, 1.0)

    # Low-hanging stretched overcast storm clouds
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (3.4, 3.4, 12.5)
    cloud_noise = nt.nodes.new("ShaderNodeTexNoise")
    cloud_noise.inputs["Scale"].default_value = 3.2
    cloud_noise.inputs["Detail"].default_value = 7.0
    cloud_noise.inputs["Roughness"].default_value = 0.68
    cloud_ramp = nt.nodes.new("ShaderNodeValToRGB")
    cloud_ramp.color_ramp.elements[0].position = 0.36
    cloud_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cloud_ramp.color_ramp.elements[1].position = 0.74
    cloud_ramp.color_ramp.elements[1].color = (*cloud_col, 1.0)

    # Thin pale shaft of frozen sunlight / eerie polar aurora break
    shaft_ramp = nt.nodes.new("ShaderNodeValToRGB")
    shaft_ramp.color_ramp.elements[0].position = 0.64
    shaft_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    shaft_ramp.color_ramp.elements[1].position = 0.88
    shaft_ramp.color_ramp.elements[1].color = (*sun_shaft_col, 1.0)

    mix1 = nt.nodes.new("ShaderNodeMix")
    mix1.data_type = "RGBA"
    mix1.blend_type = "ADD"
    mix1.inputs["Factor"].default_value = 0.75

    mix2 = nt.nodes.new("ShaderNodeMix")
    mix2.data_type = "RGBA"
    mix2.blend_type = "ADD"
    mix2.inputs["Factor"].default_value = 0.42 if is_polar else 0.28

    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.60
    out = nt.nodes.new("ShaderNodeOutputWorld")

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], cloud_noise.inputs["Vector"])
    nt.links.new(cloud_noise.outputs["Fac"], cloud_ramp.inputs["Fac"])
    nt.links.new(cloud_noise.outputs["Fac"], shaft_ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix1.inputs["A"])
    nt.links.new(cloud_ramp.outputs["Color"], mix1.inputs["B"])
    nt.links.new(mix1.outputs["Result"], mix2.inputs["A"])
    nt.links.new(shaft_ramp.outputs["Color"], mix2.inputs["B"])
    nt.links.new(mix2.outputs["Result"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Build buried frozen Snowpiercer world surrounding the landmark
    _build_snowpiercer_panorama_world(continent_id, center, mins, span, dist)

    # Cold pale-ice key sunlight slicing across the storm
    bpy.ops.object.light_add(type="SUN", location=(dist, -dist * 0.7, dist * 0.85))
    sun = bpy.context.active_object
    sun.data.energy = 2.85
    sun.data.color = (0.76, 0.96, 0.94) if is_polar else (0.82, 0.90, 1.0)
    sun.rotation_euler = (1.16, 0.22, 0.58)

    cam_pos = Vector((center.x + dist * 0.18, center.y - dist * 0.96, max(mins.z + span * 0.20, center.z * 0.52)))
    bpy.ops.object.camera_add(location=cam_pos)
    cam = bpy.context.active_object
    cam.data.lens = 24.0
    cam.data.clip_end = max(1200.0, span * 42.0)
    direction = Vector((center.x, center.y, center.z * 0.88)) - cam_pos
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
        # Preserve Colab T4 Cycles OptiX fix: disable denoising & persistent data first, then fallback to CPU if black.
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
