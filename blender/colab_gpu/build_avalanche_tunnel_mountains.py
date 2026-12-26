#!/usr/bin/env python3
"""Avalanche Tunnel twin-mountain pass — Google Colab GPU (Blender 4.3.0, Cycles OptiX/CUDA).

Builds, for the "Avalanche Tunnel" route sector (track_spline.gd id "trestle_gorge",
world_s 4500..5400 m of the 10800 m loop, shared by all 7 continents):

  1. avalanche-tunnel-far.png            1600x900 RGBA  location backdrop for the far horizon
                                         cylinder (same format as godot/assets/biomes/<cid>-far.png)
  2. avalanche-tunnel-midlayer.png       1600x512  RGBA  transparent mid-distance twin-wall strip
                                         (same format as godot/assets/biomes/apoc-midlayer.png)
  3. avalanche_mtn_left_a/b.glb          tileable 3D mountain-wall segments, Godot -Z side
     avalanche_mtn_right_a/b.glb         tileable 3D mountain-wall segments, Godot +Z side
     (+ *_ao.png Cycles AO bakes, packed into the GLBs)
  4. preview_full_train.png             1280x800  wide FULL TRAIN angle
     preview_tunnel_mouth.png           1280x800  tunnel-mouth view
     preview_backdrop_composited.png    1600x900  backdrop + midlayer as Godot layers them

v3: brightened flanking-wall material (granite/slate #5E6D80..#8999AD, snow from normal.z ~ 0.34,
    crisp snow #EDF3FA), brighter preview lighting, tunnel-mouth camera lifted above the shed crown,
    and --skip-backdrops for a fast pass that only builds the GLBs + the two previews.

Run on Colab only (never on a local CPU):
  blender -b -P build_avalanche_tunnel_mountains.py -- --out /content/avalanche_tunnel_outputs

Coordinate contract (matches blender/colab_gpu/gpu_utils.py, glTF export_yup=True):
  Blender (X, Y, Z) -> Godot (X, Z, -Y)
  Track runs along Blender X (= Godot X). Blender +Z is up (= Godot Y).
  Godot +Z (track right) = Blender -Y.  Godot -Z (track left) = Blender +Y.
  Origin = track centreline at rail-bed height (the arch slots sit at ev_pos - up*0.8).

Clearance contract (Godot metres, measured from the GLB bounds):
  avalanche shed apoc_tunnel_arch.glb scaled (1.0, 1.32, 1.38): outer half-width 13.37*1.38 = 18.45 m,
  crown 13.72*1.32 - 0.8 = 17.3 m above rail. Viaduct buttress outer edge ~12.1 m.
  => right (+Z) wall toe at Z = +26 m (7.55 m gap to the shed); left (-Z) bench inner edge at Z = -27 m.
  Left (-Z) side: low carved glacial bench from Z = -27..-68 m kept below Y = +6 m so the elevated
  FULL TRAIN camera (Godot z ~ -60, y ~ 18..26) is never inside rock; the 190-240 m massif rises beyond Z = -72 m.
  Right (+Z) side: steep jagged 200-260 m massif with avalanche chutes directly behind the snowshed.
  Segment length 96 m along the track; both ends of every segment share one identical
  cross-section profile so segments tile seamlessly (a, b, a, b ...).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import shutil
import sys
from pathlib import Path

import numpy as np

import bmesh
import bpy
from mathutils import Vector, noise

# ----------------------------------------------------------------------------- constants
SEG_LEN = 96.0                 # metres along track per mountain segment
TOE_Z = 27.0                   # inner toe distance from track centreline
OUTER_Z = 520.0                # outer extent (hidden behind the ridge / in fog)
BASE_Z = -112.0                # buried skirt bottom (gorge floor is ~ -98 m)
SHED_OUTER_HALF_W = 18.45      # Godot outer half width of the scaled avalanche shed
MIN_CLEARANCE = 26.0           # required inner-toe distance
PEAK_BASE = 150.0
PEAK_VAR = 70.0

FAR_W, FAR_H = 1600, 900
MID_W, MID_H = 1600, 512
PREV_W, PREV_H = 1280, 800


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Avalanche Tunnel twin mountains (Colab GPU)")
    p.add_argument("--out", default="/content/avalanche_tunnel_outputs")
    p.add_argument("--samples", type=int, default=48, help="Cycles samples for panorama/preview passes")
    p.add_argument("--bake-samples", type=int, default=48)
    p.add_argument("--bake-res", type=int, default=1024)
    p.add_argument("--allow-cpu", action="store_true", help="Debug only. Never use for the real render.")
    p.add_argument("--skip-bake", action="store_true")
    p.add_argument("--skip-backdrops", action="store_true",
                   help="v3 fast pass: skip render_backdrop / render_midlayer / composite_backdrop_preview "
                        "(the approved v2 avalanche-tunnel-far.png is kept) and only build the 4 mountain GLBs + previews.")
    return p.parse_args(argv)


ARGS: argparse.Namespace
OUT: Path
REPORT: dict = {"outputs": {}, "checks": {}, "gpu": {}}


# ----------------------------------------------------------------------------- GPU setup
def configure_cycles_gpu(samples: int) -> dict:
    """OptiX preferred, then CUDA. Same pattern as blender/colab_gpu/gpu_utils.py."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    info = {"device_type": "CPU", "devices": []}
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                devs = [d for d in prefs.devices if d.type == backend]
                if devs:
                    for d in prefs.devices:
                        d.use = d.type == backend
                    scene.cycles.device = "GPU"
                    info = {"device_type": backend, "devices": [d.name for d in devs]}
                    break
            except Exception as exc:  # noqa: BLE001
                print(f"[GPU] {backend} probe failed: {exc}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[GPU] Cycles prefs unavailable: {exc}", flush=True)
    print(f"[GPU] Cycles device: {info}", flush=True)
    if info["device_type"] == "CPU" and not ARGS.allow_cpu:
        raise SystemExit("[GPU] No CUDA/OptiX GPU found. Use a Colab GPU runtime (T4 / L4 / A100).")
    return info


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def pano_pass_settings(samples: int, w: int, h: int, transparent: bool) -> None:
    """Colab T4 fix used by the existing panorama/midlayer passes:
    use_denoising = False and use_persistent_data = False."""
    s = bpy.context.scene
    s.cycles.samples = int(samples)
    s.cycles.use_denoising = False
    s.render.use_persistent_data = False
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.film_transparent = transparent
    try:
        s.view_settings.view_transform = "AgX"
    except Exception:  # noqa: BLE001
        pass


def image_stats(path: Path) -> dict:
    img = bpy.data.images.load(str(path), check_existing=False)
    try:
        px = list(img.pixels[:])
        w, h = img.size
        n = w * h
        step = max(1, n // 40000)
        lum = 0.0
        opaque = 0
        cnt = 0
        for i in range(0, n, step):
            r, g, b, a = px[i * 4:i * 4 + 4]
            cnt += 1
            if a > 0.2:
                opaque += 1
                lum += 0.299 * r + 0.587 * g + 0.114 * b
        # horizontal seam check (left vs right column) for tileable strips
        seam = 0.0
        for y in range(0, h, max(1, h // 200)):
            l = (y * w) * 4
            r_ = (y * w + w - 1) * 4
            seam += sum(abs(px[l + k] - px[r_ + k]) for k in range(3)) / 3.0
        seam /= max(1, len(range(0, h, max(1, h // 200))))
        return {"size": [w, h], "mean_lum_opaque": lum / max(1, opaque),
                "opaque_frac": opaque / max(1, cnt), "lr_edge_diff": seam}
    finally:
        bpy.data.images.remove(img)


def render_checked(path: Path, label: str) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    st = image_stats(path)
    if st["mean_lum_opaque"] < 0.01:
        print(f"[{label}] black frame -> re-rendering once on GPU", flush=True)
        bpy.ops.render.render(write_still=True)
        st = image_stats(path)
    print(f"[{label}] {path.name}: {st}", flush=True)
    REPORT["outputs"][path.name] = {"bytes": path.stat().st_size, **st}
    return st



# ----------------------------------------------------------------------------- colour helpers
def srgb(hex_str: str) -> tuple:
    """'#RRGGBB' -> linear RGB tuple (Blender shader sockets are scene-linear)."""
    h = hex_str.lstrip("#")
    out = []
    for k in (0, 2, 4):
        c = int(h[k:k + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def _math(nt, op, a=None, b=None, c=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for idx, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[idx].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[idx])
    return n.outputs["Value"]


def _map(nt, v, fmin, fmax, tmin=0.0, tmax=1.0, smooth=True):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
    n.clamp = True
    nt.links.new(v, n.inputs["Value"])
    n.inputs["From Min"].default_value = fmin
    n.inputs["From Max"].default_value = fmax
    n.inputs["To Min"].default_value = tmin
    n.inputs["To Max"].default_value = tmax
    return n.outputs["Result"]


def _noise(nt, vec, scale, detail=8.0, rough=0.55, distortion=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = "3D"
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    try:
        n.inputs["Distortion"].default_value = distortion
    except Exception:  # noqa: BLE001
        pass
    nt.links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def _mix_rgb(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    if isinstance(fac, (int, float)):
        n.inputs[0].default_value = fac
    else:
        nt.links.new(fac, n.inputs[0])
    for idx, v in ((6, a), (7, b)):
        if isinstance(v, tuple):
            n.inputs[idx].default_value = (*v, 1.0)
        else:
            nt.links.new(v, n.inputs[idx])
    return n.outputs[2]


def _output_node(nt):
    return next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")


def add_distance_haze(m, near: float, far: float, strength: float = 0.85, color_hex: str = "#A9B9CB") -> None:
    """Soft atmospheric depth fade: mix the surface toward a cool fog emission by camera distance."""
    nt = m.node_tree
    out = _output_node(nt)
    surf = out.inputs["Surface"].links[0].from_socket
    cam = nt.nodes.new("ShaderNodeCameraData")
    fac = _map(nt, cam.outputs["View Distance"], near, far, 0.0, strength)
    fog = nt.nodes.new("ShaderNodeEmission")
    fog.inputs["Color"].default_value = (*srgb(color_hex), 1.0)
    fog.inputs["Strength"].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fac, mix.inputs[0])
    nt.links.new(surf, mix.inputs[1])
    nt.links.new(fog.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])


# ----------------------------------------------------------------------------- materials
def principled(name: str, color, rough=0.9, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if alpha < 0.999:
        try:
            m.blend_method = "BLEND"
        except Exception:  # noqa: BLE001
            pass
    return m


def mountain_material(name: str, snow_line: float = 0.0, snow_bias: float = 0.0, far: bool = False):
    """Realistic alpine rock-and-snow shading (no wave/strata banding).

    Snow mask = upward-facing normal (Geometry Normal -> Separate XYZ -> Z) broken up by subtle
    3D multi-octave noise, plus altitude.
    v3 flanking walls (far=False): bright weathered alpine granite/slate #5E6D80..#8999AD with subtle
    frosty blue-grey crags (never black in shadow); snow threshold lowered to normal.z ~ 0.34 so snow
    streaks, ledges and avalanche chutes run down both cliff faces; crisp snow #EDF3FA rough 0.58.
    far=True (backdrop / midlayer / distant preview ranges) keeps the v2 look, so the approved
    avalanche-tunnel-far.png look is unchanged.
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    nsep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], nsep.inputs["Vector"])
    psep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(pos, psep.inputs["Vector"])
    nz = nsep.outputs["Z"]

    # --- rock: two-tone weathered granite/basalt driven by multi-octave 3D noise
    rock_big = _noise(nt, pos, 0.018 if not far else 0.004, detail=9.0, rough=0.6)
    rock_mid = _noise(nt, pos, 0.09 if not far else 0.02, detail=10.0, rough=0.62)
    rock_f = _math(nt, "MULTIPLY_ADD", rock_mid, 0.45, _math(nt, "MULTIPLY", rock_big, 0.55))
    if far:
        rock_col = _mix_rgb(nt, _map(nt, rock_f, 0.30, 0.72), srgb("#2A323D"), srgb("#485361"))
        # faint mineral variation, still non-directional
        tint = _noise(nt, pos, 0.006 if not far else 0.0015, detail=4.0)
        rock_col = _mix_rgb(nt, _math(nt, "MULTIPLY", _map(nt, tint, 0.55, 0.8), 0.25), rock_col, srgb("#3B3A3C"))
    else:
        # v3: bright weathered alpine granite / slate so shadowed cliffs never read as black
        rock_col = _mix_rgb(nt, _map(nt, rock_f, 0.28, 0.74), srgb("#5E6D80"), srgb("#8999AD"))
        # subtle frosty blue-grey crags (fine ridged-ish patches), non-directional
        tint = _noise(nt, pos, 0.006, detail=4.0)
        rock_col = _mix_rgb(nt, _math(nt, "MULTIPLY", _map(nt, tint, 0.55, 0.8), 0.30), rock_col, srgb("#6F8198"))
        crag = _noise(nt, pos, 0.16, detail=9.0, rough=0.68, distortion=0.4)
        rock_col = _mix_rgb(nt, _math(nt, "MULTIPLY", _map(nt, crag, 0.58, 0.80), 0.35), rock_col, srgb("#9FB0C4"))

    # --- snow mask from slope
    slope_noise = _noise(nt, pos, 0.05 if not far else 0.012, detail=8.0, rough=0.6)
    nz_jit = _math(nt, "ADD", nz, _math(nt, "MULTIPLY_ADD", slope_noise, 0.16, -0.08))
    if far:
        snow_slope = _map(nt, nz_jit, 0.46, 0.60 + 0.0)      # crisp transition centred near normal.z ~ 0.52
    else:
        snow_slope = _map(nt, nz_jit, 0.27, 0.41 + 0.0)      # v3: crisp transition centred near normal.z ~ 0.34
    # gullies / hollows collect snow: use ambient-occlusion-free proxy -> slightly lower threshold on gentle slopes
    if far:
        alt = _map(nt, psep.outputs["Z"], 25.0 + snow_line, 150.0 + snow_line, 0.55, 1.0)
    else:
        # v3: ledges / avalanche chutes keep snow all the way down toward the snowshed
        alt = _map(nt, psep.outputs["Z"], 0.0 + snow_line, 120.0 + snow_line, 0.78, 1.0)
    snow = _math(nt, "MULTIPLY", snow_slope, alt)
    # high summits hold snow even on steeper faces
    summit = _map(nt, psep.outputs["Z"], 120.0 + snow_line, 230.0 + snow_line)
    steep_snow = _math(nt, "MULTIPLY", summit, _map(nt, nz_jit, 0.22, 0.48))
    snow = _math(nt, "MAXIMUM", snow, _math(nt, "MULTIPLY", steep_snow, 0.85))
    if not far:
        # v3: vertical snow streaks / avalanche-chute ribbons running down the cliff faces
        sp = nt.nodes.new("ShaderNodeVectorMath")
        sp.operation = "MULTIPLY"
        sp.inputs[1].default_value = (1.0, 1.0, 0.16)       # stretch noise vertically -> streaks
        nt.links.new(pos, sp.inputs[0])
        streak_n = _noise(nt, sp.outputs["Vector"], 0.075, detail=6.0, rough=0.6, distortion=0.5)
        streak = _map(nt, streak_n, 0.56, 0.70)
        face = _map(nt, nz_jit, 0.02, 0.20)                  # only on cliff faces, not vertical skirts
        streak = _math(nt, "MULTIPLY", streak, face)
        streak = _math(nt, "MULTIPLY", streak, _map(nt, psep.outputs["Z"], -4.0, 14.0))
        snow = _math(nt, "MAXIMUM", snow, _math(nt, "MULTIPLY", streak, 0.80))
    if snow_bias:
        snow = _math(nt, "ADD", snow, snow_bias, clamp=True)
    patch = _noise(nt, pos, 0.03 if not far else 0.008, detail=6.0)
    snow = _math(nt, "MULTIPLY", snow, _math(nt, "MULTIPLY_ADD", _map(nt, patch, 0.25, 0.6), 0.35, 0.65), clamp=True)

    snow_var = _noise(nt, pos, 0.12 if not far else 0.03, detail=5.0)
    if far:
        snow_col = _mix_rgb(nt, _math(nt, "MULTIPLY", snow_var, 0.35), srgb("#DCE6F2"), srgb("#C9D7E8"))
    else:
        snow_col = _mix_rgb(nt, _math(nt, "MULTIPLY", snow_var, 0.30), srgb("#EDF3FA"), srgb("#DCE7F3"))
    base = _mix_rgb(nt, snow, rock_col, snow_col)
    nt.links.new(base, b.inputs["Base Color"])

    rough = _map(nt, snow, 0.0, 1.0, 0.85, 0.65 if far else 0.58, smooth=False)
    nt.links.new(rough, b.inputs["Roughness"])
    try:
        b.inputs["Specular IOR Level"].default_value = 0.35
    except Exception:  # noqa: BLE001
        pass

    # --- micro-detail bump: rock grain + fine snow crust (3D noise only)
    grain = _noise(nt, pos, 0.9 if not far else 0.2, detail=12.0, rough=0.7)
    cracks = _noise(nt, pos, 0.22 if not far else 0.05, detail=10.0, rough=0.65, distortion=0.6)
    hgt = _math(nt, "MULTIPLY_ADD", cracks, 0.6, _math(nt, "MULTIPLY", grain, 0.4))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55 if not far else 0.35
    bump.inputs["Distance"].default_value = 0.6 if not far else 2.0
    nt.links.new(hgt, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def snowfield_material(name: str):
    m = principled(name, srgb("#D3DEEB"), 0.8)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    n1 = _noise(nt, geo.outputs["Position"], 0.01, detail=8.0)
    col = _mix_rgb(nt, _map(nt, n1, 0.3, 0.7), srgb("#C4D1E0"), srgb("#DCE6F2"))
    nt.links.new(col, b.inputs["Base Color"])
    drift = _noise(nt, geo.outputs["Position"], 0.05, detail=6.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nt.links.new(drift, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def setup_polar_world(strength: float = 1.0, clouds: float = 1.0) -> None:
    """Moody overcast arctic storm sky: cool blue-grey gradient + layered 3D noise cloud cover."""
    world = bpy.data.worlds.new("ArcticStorm")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    d = tc.outputs["Generated"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(d, sep.inputs["Vector"])
    up = _map(nt, sep.outputs["Z"], -0.05, 0.75, 0.0, 1.0, smooth=False)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*srgb("#9FB1C4"), 1.0)      # pale hazy horizon
    e = cr.elements.new(0.18)
    e.color = (*srgb("#6E8298"), 1.0)
    e = cr.elements.new(0.55)
    e.color = (*srgb("#46596F"), 1.0)
    cr.elements[-1].position = 1.0
    cr.elements[-1].color = (*srgb("#2E3D50"), 1.0)     # dark storm zenith
    nt.links.new(up, ramp.inputs["Fac"])

    # stretch direction vertically so cloud decks read as horizontal storm layers
    stretch = nt.nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (1.0, 1.0, 2.6)
    nt.links.new(d, stretch.inputs[0])
    c1 = _noise(nt, stretch.outputs["Vector"], 2.2, detail=12.0, rough=0.62)
    c2 = _noise(nt, stretch.outputs["Vector"], 6.5, detail=8.0, rough=0.55)
    cl = _math(nt, "MULTIPLY_ADD", c2, 0.35, _math(nt, "MULTIPLY", c1, 0.65))
    dark = _map(nt, cl, 0.36, 0.62)
    cloud_col = _mix_rgb(nt, dark, ramp.outputs["Color"], srgb("#232F3E"))
    lit = _map(nt, cl, 0.62, 0.78)
    cloud_col = _mix_rgb(nt, _math(nt, "MULTIPLY", lit, 0.5), cloud_col, srgb("#B7C4D3"))
    sky = _mix_rgb(nt, 0.85 * clouds, ramp.outputs["Color"], cloud_col)

    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky, bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_polar_sun(energy: float = 4.0, elevation_deg: float = 16.0, azimuth_deg: float = 35.0,
                  softness_deg: float = 3.0, color=(1.0, 0.95, 0.88)) -> None:
    """Low arctic sun: crisp directional light that rakes across ridges and casts long shadows."""
    bpy.ops.object.light_add(type="SUN", location=(60.0, -80.0, 120.0))
    sun = bpy.context.active_object
    sun.data.energy = energy
    sun.data.color = color
    sun.data.angle = math.radians(softness_deg)
    # sun lamp emits along local -Z; tilt so the light travels downward at 'elevation'
    sun.rotation_euler = (math.radians(90.0 - elevation_deg), 0.0, math.radians(azimuth_deg))



# ----------------------------------------------------------------------------- noise helpers (numpy-vectorised, periodic)
def _noise_vec(coords):
    """Vectorised Perlin noise with a safe fallback if noise_vectorized is unavailable."""
    fn = getattr(noise, "noise_vectorized", None)
    if fn is not None:
        try:
            return np.asarray(fn(coords), dtype=np.float64)
        except Exception as exc:  # noqa: BLE001
            print(f"[noise] noise_vectorized failed ({exc}); using scalar fallback", flush=True)
    flat = coords.reshape(-1, 3)
    return np.array([noise.noise(Vector(c)) for c in flat], dtype=np.float64).reshape(coords.shape[:-1])


def _pn(x, y, z, seed: float, period: float, freq: float):
    """Perlin noise sampled on a circle in X so it is periodic along X with the given period."""
    a = 2.0 * math.pi * np.asarray(x, dtype=np.float64) / period
    r = period / (2.0 * math.pi)
    return _noise_vec(np.stack([
        np.cos(a) * r * freq + seed,
        np.sin(a) * r * freq + seed * 0.37,
        np.asarray(y, dtype=np.float64) * freq + np.asarray(z, dtype=np.float64) * freq * 0.7,
    ], axis=-1))


def _periodic_fbm(x, y, z, seed, period, freq, octaves=5, gain=0.5, lac=2.03, ridged=False):
    total = np.zeros(np.broadcast(np.asarray(x), np.asarray(y)).shape, dtype=np.float64)
    amp, norm, f = 1.0, 0.0, freq
    for o in range(octaves):
        v = _pn(x, y, z, seed + o * 17.3, period, f)
        if ridged:
            v = (1.0 - np.abs(v)) ** 2 * 1.6 - 0.6
        total = total + amp * v
        norm += amp
        amp *= gain
        f *= lac
    return total / norm


def _smoothstep_np(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ----------------------------------------------------------------------------- flanking mountain geometry
RIGHT_TOE = 26.0      # Godot +Z wall toe (shed outer half width 18.45 -> 7.55 m gap)
LEFT_TOE = 27.0       # Godot -Z bench inner edge
BENCH_END = 68.0      # left bench stays low until here
BENCH_MAX_Y = 5.0     # hard cap for the bench (contract: below +6 m)
LEFT_RISE_START = 72.0


def _base_profile(d, side: float):
    """Shared cross-section height vs lateral distance d (depends only on d -> tileable ends)."""
    d = np.asarray(d, dtype=np.float64)
    if side > 0:  # right / far wall: toe at +26, steep jagged massif 200-260 m right behind the shed
        toe = RIGHT_TOE
        crest_d = 118.0
        t = np.clip((d - toe) / (crest_d - toe), 0.0, 1.0)
        rise = -3.0 + (228.0 + 3.0) * t ** 0.70
        tb = np.clip((d - crest_d) / (OUTER_Z - crest_d), 0.0, 1.0)
        back = 222.0 - tb * 45.0 + 20.0 * np.sin(tb * 8.0 + 1.1) + 12.0 * np.sin(tb * 17.0 + 0.3)
        h = np.where(d < crest_d, rise, back)
        return np.where(d <= toe, -6.0, h)
    # left / near wall: low glacial bench 27..68, then steep rise beyond ~72 into 190-240 m massif
    toe = LEFT_TOE
    tb_ = np.clip((d - toe) / (BENCH_END - toe), 0.0, 1.0)
    bench = -2.0 + 3.5 * tb_ + 0.8 * np.sin(tb_ * 5.0)
    tr = np.clip((d - BENCH_END) / (LEFT_RISE_START - BENCH_END), 0.0, 1.0)
    ramp = bench + (6.0 - bench) * tr
    crest_d = 185.0
    t = np.clip((d - LEFT_RISE_START) / (crest_d - LEFT_RISE_START), 0.0, 1.0)
    rise = 6.0 + (212.0 - 6.0) * t ** 0.85
    tb = np.clip((d - crest_d) / (OUTER_Z - crest_d), 0.0, 1.0)
    back = 206.0 - tb * 40.0 + 18.0 * np.sin(tb * 7.0 + 0.4) + 10.0 * np.sin(tb * 15.0 + 1.7)
    h = np.where(d < LEFT_RISE_START, ramp, np.where(d < crest_d, rise, back))
    return np.where(d <= toe, -6.0, h)


def build_mountain_segment(side: float, variant: int, mat) -> bpy.types.Object:
    """side = -1 -> Godot -Z (Blender +Y); side = +1 -> Godot +Z (Blender -Y)."""
    seed = (11.0 if side < 0 else 23.0) + variant * 7.0
    nx = 192
    toe = RIGHT_TOE if side > 0 else LEFT_TOE
    ds = [toe]                                   # bottom of the vertical buried skirt
    d = toe
    while d < 110.0:
        ds.append(d); d += 1.25
    while d < 260.0:
        ds.append(d); d += 2.5
    while d <= OUTER_Z + 0.01:
        ds.append(d); d += 8.0
    ds = np.array(sorted(set(np.round(ds + [BENCH_END, LEFT_RISE_START, OUTER_Z], 4))))
    ds = np.concatenate([[toe], ds])          # column 0 = buried skirt bottom, column 1 = toe surface
    xs = np.linspace(-SEG_LEN * 0.5, SEG_LEN * 0.5, nx + 1)
    X, D = np.meshgrid(xs, ds, indexing="ij")
    H = _base_profile(D, side)

    end = np.zeros_like(X, dtype=bool)
    end[0, :] = True
    end[-1, :] = True
    surf = np.zeros_like(X, dtype=bool)
    surf[:, 1:] = True
    active = surf & ~end

    if side > 0:
        wall = _smoothstep_np(toe, toe + 22.0, D)
        ridged = _periodic_fbm(X, D, 0.0, seed, SEG_LEN, 0.020, octaves=6, ridged=True)
        detail = _periodic_fbm(X * 1.0, D, 3.0, seed + 5.0, SEG_LEN, 0.055, octaves=4)
        H = H + (ridged * 34.0 + detail * 9.0) * (0.25 + 0.75 * wall) * active
        # avalanche chutes: gullies running down the face from the crest toward the toe
        a = 2.0 * math.pi * X / SEG_LEN
        warp = _periodic_fbm(X, D * 0.3, 9.0, seed + 2.0, SEG_LEN, 0.02, octaves=3)
        chute = np.sin(a * (4 + variant) + warp * 2.2 + D * 0.004)
        gully = np.clip((chute - 0.70) / 0.30, 0.0, 1.0) ** 1.5
        H = H - gully * 26.0 * wall * _smoothstep_np(toe + 4.0, toe + 30.0, D) * active
        # jagged crest notches
        H = H - np.clip(-ridged - 0.2, 0.0, 1.0) * 18.0 * _smoothstep_np(80.0, 120.0, D) * active
        H = np.where(active, np.minimum(H, 262.0), H)
    else:
        bench_zone = (D <= BENCH_END)
        rise_zone = _smoothstep_np(BENCH_END, LEFT_RISE_START + 30.0, D)
        ridged = _periodic_fbm(X, D, 0.0, seed, SEG_LEN, 0.018, octaves=6, ridged=True)
        detail = _periodic_fbm(X, D, 3.0, seed + 5.0, SEG_LEN, 0.05, octaves=4)
        # bench: carved glacial rocky shelf, gentle relief only
        bench_n = _periodic_fbm(X, D, 1.0, seed + 9.0, SEG_LEN, 0.035, octaves=4)
        bench_r = _periodic_fbm(X, D, 4.0, seed + 4.0, SEG_LEN, 0.09, octaves=3, ridged=True)
        Hb = H + (bench_n * 1.6 + bench_r * 1.2) * _smoothstep_np(toe, toe + 4.0, D)
        # massif beyond the bench
        Hm = H + (ridged * 32.0 + detail * 9.0) * rise_zone
        a = 2.0 * math.pi * X / SEG_LEN
        chute = np.sin(a * (3 + variant) + D * 0.006 + seed)
        gully = np.clip((chute - 0.72) / 0.28, 0.0, 1.0) ** 1.5
        Hm = Hm - gully * 22.0 * _smoothstep_np(LEFT_RISE_START + 10.0, LEFT_RISE_START + 50.0, D)
        Hm = np.minimum(Hm, 242.0)
        Hn = np.where(bench_zone, Hb, Hm)
        # smooth blend across 68..72 so the bench edge is a natural shelf lip
        blend = _smoothstep_np(BENCH_END, LEFT_RISE_START, D)
        Hn = Hb * (1.0 - blend) + Hm * blend
        Hn = np.where(D <= BENCH_END, np.minimum(Hn, BENCH_MAX_Y), Hn)
        H = np.where(active, Hn, H)
        H = np.where(active & (D <= BENCH_END + 0.01), np.minimum(H, BENCH_MAX_Y), H)

    H[:, 0] = BASE_Z
    sgn_b = -side
    Y = sgn_b * D

    bm = bmesh.new()
    grid = []
    for i in range(nx + 1):
        col = [bm.verts.new((float(X[i, j]), float(Y[i, j]), float(H[i, j]))) for j in range(len(ds))]
        grid.append(col)
    for i in range(nx):
        for j in range(len(ds) - 1):
            try:
                bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    name = f"avalanche_mtn_{'left' if side < 0 else 'right'}_{'ab'[variant]}"
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def bench_check(ob) -> dict:
    """Left side: max height of vertices with lateral distance in [27, 68] must stay below +6 m."""
    mx = -1e9
    for v in ob.data.vertices:
        d = abs(-v.co.y)
        if LEFT_TOE - 0.01 <= d <= BENCH_END + 0.01 and v.co.z > mx and v.co.z > BASE_Z + 1.0:
            mx = v.co.z
    return {"bench_max_y": mx, "bench_ok": mx < 6.0}



# ----------------------------------------------------------------------------- displaced terrain ranges (backdrops)
def _grid_noise(x, y, seed, freq, octaves=6, ridged=False, gain=0.5, lac=2.05):
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    total = np.zeros(np.broadcast(x, y).shape)
    amp, norm, f = 1.0, 0.0, freq
    for o in range(octaves):
        ang = o * 0.7
        xr = x * math.cos(ang) - y * math.sin(ang)
        yr = x * math.sin(ang) + y * math.cos(ang)
        v = _noise_vec(np.stack([xr * f + seed + o * 13.1, yr * f - seed * 0.5, np.full(xr.shape, seed * 0.21 + o)], axis=-1))
        if ridged:
            v = (1.0 - np.abs(v)) ** 2 * 1.7 - 0.7
        total = total + amp * v
        norm += amp
        amp *= gain
        f *= lac
    return total / norm


def terrain_height(x, y, seed: float, scale: float = 1.0):
    """Multi-octave ridged-multifractal alpine relief with broad glacial valleys."""
    x = np.asarray(x, dtype=np.float64) / scale
    y = np.asarray(y, dtype=np.float64) / scale
    # domain warp for natural, non-repetitive ridges
    wx = _grid_noise(x, y, seed + 3.0, 0.0012, octaves=3) * 260.0
    wy = _grid_noise(x, y, seed + 8.0, 0.0012, octaves=3) * 260.0
    xw, yw = x + wx, y + wy
    ranges = _grid_noise(xw, yw, seed, 0.00075, octaves=3)            # where massifs sit
    ridges = _grid_noise(xw, yw, seed + 1.0, 0.0019, octaves=7, ridged=True)
    fine = _grid_noise(xw, yw, seed + 2.0, 0.009, octaves=5, ridged=True)
    mass = _smoothstep_np(-0.25, 0.45, ranges)
    h = mass * (ridges * 0.5 + 0.5) * 520.0 + (fine * 0.5 + 0.5) * 45.0 * (0.3 + 0.7 * mass)
    # broad glacial valleys: carve where a low-frequency field is low
    valley = _grid_noise(xw * 0.8, yw * 0.8, seed + 6.0, 0.0006, octaves=2)
    h = h - _smoothstep_np(0.05, -0.35, valley) * 160.0 * mass
    return h * scale


def build_ring_terrain(name: str, mat, r_in: float, r_out: float, n_ang: int, n_rad: int, seed: float,
                       foot_r: float, peak_scale: float, base_z: float, period_sectors: int = 3,
                       flatten_inner: float = 0.0):
    """Closed polar heightfield ring. Heights repeat every 360/period_sectors degrees so a
    perspective view whose horizontal FOV equals that sector tiles left-right on the cylinder."""
    sector = 2.0 * math.pi / period_sectors
    bm = bmesh.new()
    angs = np.linspace(0.0, 2.0 * math.pi, n_ang, endpoint=False)
    # radial samples denser near the inner foot
    tt = np.linspace(0.0, 1.0, n_rad) ** 1.3
    radii = r_in + (r_out - r_in) * tt
    A, R = np.meshgrid(angs, radii, indexing="ij")
    # periodic coordinates: map angle to a circle per sector
    px = np.cos(A * period_sectors) * (R / period_sectors)
    py = np.sin(A * period_sectors) * (R / period_sectors)
    H = terrain_height(px, py, seed)
    H = H / max(1e-6, float(np.percentile(H, 99.5))) * peak_scale
    rise = _smoothstep_np(foot_r, foot_r + (r_out - foot_r) * 0.35, R)
    H = base_z + (H + 40.0) * rise - 30.0 * (1.0 - rise)
    if flatten_inner > 0.0:
        H = np.where(R < flatten_inner, base_z - 30.0, H)
    grid = []
    for i in range(n_ang):
        col = []
        for j in range(n_rad):
            col.append(bm.verts.new((float(math.cos(angs[i]) * radii[j]), float(math.sin(angs[i]) * radii[j]), float(H[i, j]))))
        grid.append(col)
    for i in range(n_ang):
        i2 = (i + 1) % n_ang
        for j in range(n_rad - 1):
            bm.faces.new((grid[i][j], grid[i2][j], grid[i2][j + 1], grid[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def build_strip_terrain(name: str, mat, width: float, y0: float, y1: float, nx: int, ny: int, seed: float,
                        peak: float, base_z: float):
    """Rectangular heightfield strip, periodic along X with period 'width' (tileable midlayer)."""
    xs = np.linspace(-width / 2.0, width / 2.0, nx, endpoint=False)
    ys = np.linspace(y0, y1, ny)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    a = 2.0 * math.pi * X / width
    r = width / (2.0 * math.pi)
    px = np.cos(a) * r * 3.0
    py = np.sin(a) * r * 3.0
    H = terrain_height(px + Y * 0.55, py + Y * 0.8, seed)
    H = H / max(1e-6, float(np.percentile(H, 99.0))) * peak
    # ridge line profile across depth: foothills at the front, crest in the middle, falling behind
    t = (Y - y0) / (y1 - y0)
    prof = np.sin(np.clip(t, 0.0, 1.0) * math.pi) ** 0.8
    H = base_z + (H + peak * 0.35) * prof - peak * 0.25 * (1.0 - prof)
    bm = bmesh.new()
    grid = []
    for i in range(nx):
        grid.append([bm.verts.new((float(X[i, j]), float(Y[i, j]), float(H[i, j]))) for j in range(ny)])
    for i in range(nx - 1):
        for j in range(ny - 1):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    # periodic seam: connect last column to first
    for j in range(ny - 1):
        bm.faces.new((grid[nx - 1][j], grid[0][j], grid[0][j + 1], grid[nx - 1][j + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def godot_bounds(ob) -> dict:
    """Bounds in Godot axes: (X, Z_up -> Y, -Y -> Z)."""
    xs, ys, zs = [], [], []
    for v in ob.data.vertices:
        xs.append(v.co.x); ys.append(v.co.z); zs.append(-v.co.y)
    return {"x": [min(xs), max(xs)], "y": [min(ys), max(ys)], "z": [min(zs), max(zs)]}


def bake_ao(ob, png: Path, samples: int, res: int) -> bool:
    try:
        img = bpy.data.images.new(png.stem, res, res, alpha=False)
        mat = ob.data.materials[0]
        nt = mat.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.nodes.active = tex
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.01)
        bpy.ops.object.mode_set(mode="OBJECT")
        sc = bpy.context.scene
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.render.use_persistent_data = True
        sc.render.bake.margin = 6
        bpy.ops.object.bake(type="AO")
        img.filepath_raw = str(png)
        img.file_format = "PNG"
        img.save()
        # wire AO as glTF occlusion via the exporter's "glTF Material Output" group
        grp = bpy.data.node_groups.get("glTF Material Output")
        if grp is None:
            grp = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            grp.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        g = nt.nodes.new("ShaderNodeGroup")
        g.node_tree = grp
        nt.links.new(tex.outputs["Color"], g.inputs["Occlusion"])
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[AO] bake failed for {ob.name}: {exc}", flush=True)
        return False


def export_glb(path: Path) -> None:
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
        export_apply=True, export_texcoords=True, export_normals=True, export_materials="EXPORT",
        export_animations=False,
    )


def build_and_export_mountains() -> dict:
    models = OUT / "models"
    models.mkdir(parents=True, exist_ok=True)
    result = {}
    for side in (-1.0, 1.0):
        for variant in (0, 1):
            reset_scene()
            configure_cycles_gpu(ARGS.bake_samples)
            mat = mountain_material(f"avalanche_mountain_{'L' if side < 0 else 'R'}{'ab'[variant]}")
            ob = build_mountain_segment(side, variant, mat)
            bnd = godot_bounds(ob)
            inner = min(abs(bnd["z"][0]), abs(bnd["z"][1]))
            assert inner >= MIN_CLEARANCE - 0.01, f"{ob.name} inner edge too close: {inner}"
            # toe (where the wall rises above rail level) must be >= MIN_CLEARANCE
            toe = min(abs(-v.co.y) for v in ob.data.vertices)
            name = ob.name
            ao_png = models / f"{name}_ao.png"
            baked = False if ARGS.skip_bake else bake_ao(ob, ao_png, ARGS.bake_samples, ARGS.bake_res)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            glb = models / f"{name}.glb"
            export_glb(glb)
            info = {"glb": str(glb.relative_to(OUT)), "bytes": glb.stat().st_size,
                    "godot_bounds": bnd, "inner_toe_abs_z": toe,
                    "shed_gap_m": toe - SHED_OUTER_HALF_W, "ao_baked": baked,
                    "verts": len(ob.data.vertices)}
            if baked:
                info["ao_bytes"] = ao_png.stat().st_size
            if side < 0:
                bc = bench_check(ob)
                info.update(bc)
                assert bc["bench_ok"], f"{name}: left bench rises to {bc['bench_max_y']} >= 6 m"
            info["peak_y"] = max(v.co.z for v in ob.data.vertices)
            assert toe >= MIN_CLEARANCE - 0.01, f"{name}: toe {toe} < {MIN_CLEARANCE}"
            result[name] = info
            REPORT["outputs"][glb.name] = {"bytes": glb.stat().st_size}
            print(f"[Mountain] {name}: {info}", flush=True)
    REPORT["mountains"] = result
    return result


# ----------------------------------------------------------------------------- proxy scene for renders
def _box(name, loc, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    ob.data.materials.append(mat)
    return ob


def build_proxy_pass(mats: dict, length: float = 1400.0) -> None:
    """Proxy of the Godot Avalanche Tunnel: viaduct deck + piers, shed ribs every 24 m,
    10-car train. Blender axes; track along X."""
    conc = mats["concrete"]; steel = mats["steel"]; snow = mats["snow"]; hull = mats["hull"]; win = mats["window"]
    _box("deck", (0, 0, -1.2), (length, 9.6, 1.6), conc)
    x = -length / 2
    while x < length / 2:
        _box("pier", (x, 0, -55.0), (9.6, 13.2, 108.0), conc)
        x += 32.0
    # shed ribs every 24 m: side walls + arched crown (outer half width 18.45, crown 17.3)
    x = -length / 2
    while x < length / 2:
        for sy in (-1, 1):
            _box("shed_wall", (x, sy * 16.6, 5.0), (12.4, 3.6, 12.0), conc)
        segs = 10
        for k in range(segs):
            a0 = math.pi * k / segs; a1 = math.pi * (k + 1) / segs
            p0 = Vector((x, math.cos(a0) * 16.6, 11.0 + math.sin(a0) * 6.3))
            p1 = Vector((x, math.cos(a1) * 16.6, 11.0 + math.sin(a1) * 6.3))
            mid = (p0 + p1) * 0.5
            d = p1 - p0
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=mid)
            ob = bpy.context.active_object
            ob.scale = (12.0, d.length * 1.05, 1.6)
            ob.rotation_euler = (math.atan2(d.z, d.y), 0.0, 0.0)
            ob.data.materials.append(conc)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=mid + Vector((0, 0, 0.9)))
            sn = bpy.context.active_object
            sn.scale = (12.2, d.length * 1.05, 0.5)
            sn.rotation_euler = ob.rotation_euler
            sn.data.materials.append(snow)
        x += 24.0
    # train: 10 cars x 18 m, half width 3.55, roof 7.65
    for c in range(10):
        cx = -90.0 + 9.0 + c * 18.0
        _box("car", (cx, 0, 4.0), (17.4, 7.1, 7.0), hull)
        for sy in (-1, 1):
            for w in range(6):
                _box("win", (cx - 7.0 + w * 2.8, sy * 3.58, 5.4), (1.4, 0.08, 1.0), win)


def place_mountain_tiles(_mats_cache: dict, tiles_each_side: int = 14) -> None:
    """Lay tileable segments a, b, a, b ... along both sides, centred on the origin."""
    half = tiles_each_side // 2
    for side in (-1.0, 1.0):
        mat = mountain_material("mtn_%s_preview" % ("L" if side < 0 else "R"))
        base = {v: build_mountain_segment(side, v, mat) for v in (0, 1)}
        used = {0: False, 1: False}
        for k in range(-half, half):
            v = k % 2
            if not used[v]:
                ob = base[v]
                used[v] = True
            else:
                ob = base[v].copy()
                bpy.context.scene.collection.objects.link(ob)
            ob.location.x = (k + 0.5) * SEG_LEN


def build_gorge_floor(mat) -> None:
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -98.0))
    ob = bpy.context.active_object
    ob.scale = (4000.0, 4000.0, 1.0)
    ob.data.materials.append(mat)


def look_at(cam, target) -> None:
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()



# ----------------------------------------------------------------------------- renders
FAR_FOV_DEG = 120.0        # far cylinder repeats the texture 3x -> one tile = 120 degrees
FAR_CAM_Z = 60.0


def render_backdrop() -> None:
    """1600x900 RGBA horizon ring: displaced alpine ranges under an arctic storm sky, tileable L-R."""
    reset_scene()
    configure_cycles_gpu(ARGS.samples)
    setup_polar_world(1.0)
    add_polar_sun(3.6, elevation_deg=12.0, azimuth_deg=140.0, softness_deg=2.5)
    mtn = mountain_material("backdrop_mtn", snow_line=-40.0, far=True)
    add_distance_haze(mtn, 1300.0, 4200.0, 0.80, "#9DAFC2")
    near = mountain_material("backdrop_near", snow_line=-20.0, far=True)
    add_distance_haze(near, 900.0, 3200.0, 0.62, "#A6B6C8")
    snow = snowfield_material("backdrop_snowfield")
    add_distance_haze(snow, 500.0, 2600.0, 0.75, "#AEBDCD")

    # foreground / valley snow plain
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=300, y_subdivisions=300, size=9000.0, location=(0, 0, 0))
    fl = bpy.context.active_object
    me = fl.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    rr = np.hypot(co[:, 0], co[:, 1])
    drift = _grid_noise(co[:, 0], co[:, 1], 5.0, 0.0015, octaves=5) * 14.0 + _grid_noise(co[:, 0], co[:, 1], 9.0, 0.008, octaves=4) * 3.0
    co[:, 2] = -34.0 + drift * _smoothstep_np(150.0, 900.0, rr)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    fl.data.materials.append(snow)

    # nearer foothill range and far high ranges: dense displaced heightfields, no cone primitives
    build_ring_terrain("near_range", near, 700.0, 1900.0, 1080, 220, 31.0, 820.0, 330.0, -30.0)
    build_ring_terrain("far_range", mtn, 1700.0, 4600.0, 1440, 300, 77.0, 1900.0, 760.0, -20.0)

    bpy.ops.object.camera_add(location=(0.0, 0.0, FAR_CAM_Z))
    cam = bpy.context.active_object
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.angle = math.radians(FAR_FOV_DEG)
    cam.data.clip_end = 12000.0
    # slight downward tilt so the snow plain fills the lower part like europe-far
    cam.rotation_euler = (math.radians(86.0), 0.0, 0.0)
    bpy.context.scene.camera = cam
    pano_pass_settings(max(ARGS.samples, 64), FAR_W, FAR_H, transparent=False)
    render_checked(OUT / "godot" / "assets" / "biomes" / "avalanche-tunnel-far.png", "Backdrop")


def render_midlayer() -> None:
    """1600x512 RGBA transparent strip: displaced snow-clad mid-distance range, tileable."""
    reset_scene()
    configure_cycles_gpu(ARGS.samples)
    setup_polar_world(1.0)
    add_polar_sun(3.4, elevation_deg=14.0, azimuth_deg=150.0, softness_deg=2.5)
    mat = mountain_material("mid_mtn", snow_line=-30.0, far=True)
    add_distance_haze(mat, 120.0, 420.0, 0.45, "#A6B6C8")
    width = 300.0
    build_strip_terrain("mid_range", mat, width, 110.0, 330.0, 900, 260, 55.0, 62.0, -30.0)
    # second, lower ridge in front for depth
    build_strip_terrain("mid_front", mat, width, 70.0, 150.0, 900, 120, 91.0, 34.0, -34.0)
    bpy.ops.object.camera_add(location=(0.0, 0.0, 34.0))
    cam = bpy.context.active_object
    cam.data.type = "ORTHO"
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.ortho_scale = width
    cam.data.clip_end = 2000.0
    cam.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.scene.camera = cam
    pano_pass_settings(max(32, ARGS.samples), MID_W, MID_H, transparent=True)
    render_checked(OUT / "godot" / "assets" / "biomes" / "avalanche-tunnel-midlayer.png", "Midlayer")


def _ray_blocked(origin, target) -> list:
    """Cast a ray in the preview scene; return names of mountain objects hit before the target."""
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector(origin)
    t = Vector(target)
    dvec = t - o
    dist = dvec.length
    dvec.normalize()
    hits = []
    for _ in range(12):
        hit, loc, _n, _i, obj, _m = bpy.context.scene.ray_cast(dg, o, dvec, distance=dist)
        if not hit:
            break
        hits.append(obj.name)
        step = (loc - o).length + 0.05
        dist -= step
        o = loc + dvec * 0.05
        if dist <= 0:
            break
    return hits


def _camera_inside(origin) -> bool:
    """Heuristic: a camera inside a closed mesh sees back faces first in most directions."""
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector(origin)
    back = 0
    dirs = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    for d in dirs:
        hit, _loc, n, _i, _obj, _m = bpy.context.scene.ray_cast(dg, o, d, distance=5000.0)
        if hit and n.dot(d) > 0.0:
            back += 1
    return back >= 3


def render_previews() -> None:
    reset_scene()
    configure_cycles_gpu(ARGS.samples)
    # v3: brighter cool arctic ambient (frost bounce) so shadowed rock never goes black
    setup_polar_world(1.8)
    # v3: sun azimuth ~100 deg -> light travels mostly ALONG the gorge (Blender -X) with a slight
    # diagonal, elevation 24 deg, so BOTH the left (+Y) and right (-Y) inward faces catch direct
    # grazing arctic sunlight instead of one wall sitting in pure shadow.
    add_polar_sun(4.6, elevation_deg=24.0, azimuth_deg=100.0, softness_deg=3.0)
    # subtle cool sky fill from high above, straight down the gorge, lifting both cliff faces
    add_polar_sun(1.1, elevation_deg=62.0, azimuth_deg=80.0, softness_deg=25.0, color=(0.80, 0.88, 1.0))
    mats = {
        "concrete": principled("p_concrete", srgb("#6B7480"), 0.9),
        "steel": principled("p_steel", (0.11, 0.13, 0.16), 0.6, 0.7),
        "snow": principled("p_snow", srgb("#D6E0EC"), 0.8),
        "hull": principled("p_hull", (0.07, 0.085, 0.10), 0.45, 0.5),
        "window": principled("p_window", (1.0, 0.62, 0.25), 0.3),
        "floor": snowfield_material("p_floor"),
    }
    wb = next(n for n in mats["window"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    wb.inputs["Emission Color"].default_value = (1.0, 0.58, 0.20, 1.0)
    wb.inputs["Emission Strength"].default_value = 14.0
    build_proxy_pass(mats)
    # warm glow spilling from the train windows inside the snowshed
    for c in range(10):
        cx = -90.0 + 9.0 + c * 18.0
        for sy in (-1, 1):
            bpy.ops.object.light_add(type="POINT", location=(cx, sy * 4.6, 5.4))
            lp = bpy.context.active_object
            lp.data.energy = 900.0
            lp.data.color = (1.0, 0.62, 0.28)
            lp.data.shadow_soft_size = 1.2
    place_mountain_tiles({}, 14)
    build_gorge_floor(mats["floor"])
    # distant displaced ranges for depth (no cones)
    dm = mountain_material("preview_far", snow_line=-40.0, far=True)
    add_distance_haze(dm, 900.0, 3800.0, 0.8, "#A3B3C5")
    build_ring_terrain("preview_far_range", dm, 1300.0, 4200.0, 1080, 240, 77.0, 1450.0, 720.0, -110.0)

    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    pano_pass_settings(max(ARGS.samples, 64), PREV_W, PREV_H, transparent=False)
    bpy.context.scene.view_settings.exposure = 0.65
    prev = OUT / "previews"
    prev.mkdir(parents=True, exist_ok=True)
    REPORT["preview_checks"] = {}

    # FULL TRAIN: unobstructed elevated 3/4 view on the near (-Z / Blender +Y) side, above the low bench.
    # Godot (x, y, z) = Blender (x, z, -y): camera at Godot z ~ -60, y ~ 26.
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle = math.radians(58.0)
    ft_loc = (-118.0, 60.0, 26.0)
    ft_tgt = (25.0, -4.0, 7.0)
    cam.location = ft_loc
    look_at(cam, ft_tgt)
    hits = _ray_blocked(ft_loc, (0.0, 0.0, 6.0)) + _ray_blocked(ft_loc, (40.0, 0.0, 8.0))
    REPORT["preview_checks"]["full_train_camera"] = {"blender_loc": ft_loc, "godot_loc": [ft_loc[0], ft_loc[2], -ft_loc[1]],
                                                     "blockers": hits, "unobstructed": not any("mtn" in h for h in hits)}
    print("[Preview FULL TRAIN] blockers:", hits, flush=True)
    st = render_checked(prev / "preview_full_train.png", "Preview FULL TRAIN")
    REPORT["preview_checks"]["full_train_lum_ok"] = 0.30 <= st["mean_lum_opaque"] <= 0.45

    # Tunnel mouth: ahead of the train, looking back into the shed mouth between the two walls.
    # v2 bug: (215, 14, 15) sat INSIDE a snowshed arch rib (ribs every 24 m, x=212 spans 206..218;
    # the arch passes ~(212, 14, 14.4) with 1.6 m thickness) -> black frame.
    # v3: on the centreline ABOVE the shed crown (17.3 m), looking back along the track.
    tm_loc = (215.0, 0.0, 23.0)
    tm_tgt = (30.0, 0.0, 6.0)
    cam.location = tm_loc
    look_at(cam, tm_tgt)
    tm_hits = (_ray_blocked(tm_loc, (60.0, 0.0, 6.0)) + _ray_blocked(tm_loc, (0.0, 0.0, 7.0))
               + _ray_blocked(tm_loc, (90.0, -12.0, 8.0)) + _ray_blocked(tm_loc, (90.0, 12.0, 8.0)))
    # camera must not be inside any mesh: cast short rays in 6 directions and require a first hit facing away
    inside = _camera_inside(tm_loc)
    REPORT["preview_checks"]["tunnel_mouth_camera"] = {
        "blender_loc": tm_loc, "godot_loc": [tm_loc[0], tm_loc[2], -tm_loc[1]],
        "blockers": tm_hits, "camera_inside_mesh": inside,
        "unobstructed": (not inside) and not any(("mtn" in h) or ("shed" in h) for h in tm_hits)}
    print("[Preview tunnel mouth] blockers:", tm_hits, "inside:", inside, flush=True)
    st = render_checked(prev / "preview_tunnel_mouth.png", "Preview tunnel mouth")
    REPORT["preview_checks"]["tunnel_mouth_lum_ok"] = 0.30 <= st["mean_lum_opaque"] <= 0.45


def composite_backdrop_preview() -> None:
    """Layer far backdrop + midlayer the way Godot's cylinders stack them (rough approximation)."""
    try:
        import numpy as np
    except Exception:  # noqa: BLE001
        return
    far_p = OUT / "godot" / "assets" / "biomes" / "avalanche-tunnel-far.png"
    mid_p = OUT / "godot" / "assets" / "biomes" / "avalanche-tunnel-midlayer.png"
    far = bpy.data.images.load(str(far_p), check_existing=False)
    mid = bpy.data.images.load(str(mid_p), check_existing=False)
    f = np.array(far.pixels[:], dtype=np.float32).reshape(FAR_H, FAR_W, 4)
    m = np.array(mid.pixels[:], dtype=np.float32).reshape(MID_H, MID_W, 4)
    # place midlayer band in the lower-middle of the far image, repeated ~1.33x horizontally
    out = f.copy()
    y0 = 150
    for y in range(MID_H):
        ty = y0 + y
        if ty >= FAR_H:
            break
        for x in range(FAR_W):
            sx = int((x * 4 / 3) % MID_W)
            a = m[y, sx, 3] * 0.8
            out[ty, x, :3] = out[ty, x, :3] * (1 - a) + m[y, sx, :3] * a
    img = bpy.data.images.new("comp", FAR_W, FAR_H, alpha=True)
    img.pixels = out.ravel().tolist()
    p = OUT / "previews" / "preview_backdrop_composited.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(p)
    img.file_format = "PNG"
    img.save()
    REPORT["outputs"][p.name] = {"bytes": p.stat().st_size}
    bpy.data.images.remove(far); bpy.data.images.remove(mid); bpy.data.images.remove(img)


def main() -> None:
    global ARGS, OUT
    ARGS = parse_args()
    OUT = Path(ARGS.out)
    OUT.mkdir(parents=True, exist_ok=True)
    reset_scene()
    REPORT["gpu"] = configure_cycles_gpu(ARGS.samples)
    REPORT["blender"] = bpy.app.version_string
    build_and_export_mountains()
    if ARGS.skip_backdrops:
        print("[v3] --skip-backdrops: keeping the approved v2 far backdrop; rendering previews only", flush=True)
        REPORT["backdrops"] = "skipped (--skip-backdrops); use approved v2 avalanche-tunnel-far.png"
    else:
        render_backdrop()
        render_midlayer()
    render_previews()
    if not ARGS.skip_backdrops:
        composite_backdrop_preview()
    REPORT["contract"] = {
        "segment_len_m": SEG_LEN, "toe_abs_z_m": TOE_Z, "shed_outer_half_w_m": SHED_OUTER_HALF_W,
        "left": "Godot -Z", "right": "Godot +Z", "origin": "track centreline, rail-bed height",
        "sector": "trestle_gorge / Avalanche Tunnel, world_s 4500..5400 (loop 10800)",
    }
    (OUT / "render_report.json").write_text(json.dumps(REPORT, indent=2))
    print("[Done]", json.dumps(REPORT, indent=2), flush=True)


if __name__ == "__main__":
    main()
