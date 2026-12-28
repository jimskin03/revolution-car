#!/usr/bin/env python3
"""Generate the approved v2 Spiral Descent alpine massif GLB for Godot 4.8.

Matches the v2 Colab preview heightfield (jagged western alpine ridge, carved upper
cliff shoulder, 360-degree R=115 m spiral dropping +60 m -> 0 m, deep eastern chasm,
and solid vertical skirts + closed bottom cap at y = -260 m so nothing floats).

Coordinate mapping from preview Blender Z-up (bx, by, bz) to Godot Y-up (gx, gy, gz):
  gx = by  (forward along entry/exit track)
  gy = bz  (vertical height; exit rail = 0 m, entry rail = +60 m)
  gz = bx  (lateral right = +Z = chasm; left = -Z = mountain ridge)
Determinant = +1 (right-handed, preserves winding).
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

R = 115.0
Z_TOP = 60.0
Z_BOT = 0.0
C_LEN = 2.0 * math.pi * R
DROP = Z_TOP - Z_BOT
APPROACH_LEN = 560.0
EXIT_LEN = 560.0
S_ENTRY = APPROACH_LEN
S_EXIT = APPROACH_LEN + C_LEN
S_END = S_EXIT + EXIT_LEN
SKIRT_Y = -260.0
CORR = 10.5


def smoothstep(a: float, b: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _hash01(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
    ix = ix.astype(np.int64)
    iy = iy.astype(np.int64)
    with np.errstate(over="ignore"):
        h = ix * np.int64(374761393) + iy * np.int64(668265263) + np.int64(int(seed) * 982451653 + 1442695041)
        h = (h ^ (h >> np.int64(13))) * np.int64(1274126177)
        h = h ^ (h >> np.int64(16))
        h = h ^ (h >> np.int64(7))
    return ((h & np.int64(0xFFFFFF)).astype(np.float64)) / float(0xFFFFFF)


def gnoise(x: np.ndarray, y: np.ndarray, seed: int = 0) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ix = np.floor(x)
    iy = np.floor(y)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    ix = ix.astype(np.int64)
    iy = iy.astype(np.int64)
    a = _hash01(ix, iy, seed)
    b = _hash01(ix + 1, iy, seed)
    c = _hash01(ix, iy + 1, seed)
    d = _hash01(ix + 1, iy + 1, seed)
    ab = a + (b - a) * ux
    cd = c + (d - c) * ux
    return (ab + (cd - ab) * uy) * 2.0 - 1.0


def _rot(x: np.ndarray, y: np.ndarray, ang: float) -> tuple[np.ndarray, np.ndarray]:
    c, s = math.cos(ang), math.sin(ang)
    return x * c - y * s, x * s + y * c


def fbm(x: np.ndarray, y: np.ndarray, seed: int, octaves: int = 5, freq: float = 0.01, gain: float = 0.5, lac: float = 2.03) -> np.ndarray:
    v = np.zeros(np.broadcast(x, y).shape)
    amp = 1.0
    norm = 0.0
    f = freq
    for o in range(octaves):
        xr, yr = _rot(x, y, 0.7 * o + 0.3)
        v = v + amp * gnoise(xr * f, yr * f, seed + 17 * o)
        norm += amp
        amp *= gain
        f *= lac
    return v / norm


def ridged_mf(x: np.ndarray, y: np.ndarray, seed: int, octaves: int = 7, freq: float = 0.003, lac: float = 2.1, gain: float = 0.5, sharp: float = 1.0) -> np.ndarray:
    v = np.zeros(np.broadcast(x, y).shape)
    amp = 1.0
    norm = 0.0
    f = freq
    weight = np.ones_like(v)
    for o in range(octaves):
        xr, yr = _rot(x, y, 0.55 * o + 0.2)
        n = 1.0 - np.abs(gnoise(xr * f, yr * f * 1.08, seed + 31 * o))
        n = n ** (1.0 + sharp)
        n = n * weight
        weight = np.clip(n * 1.6, 0.0, 1.0)
        v = v + amp * n
        norm += amp
        amp *= gain
        f *= lac
    return v / norm


_SS = np.arange(0.0, S_END + 0.01, 2.0)


def _route_np(s: np.ndarray):
    """Exact centerline matching TrackSpline across Eastbound Sweep approach -> 360 helix -> Avalanche exit.

    Blender coords: x = Godot +Z (lateral), y = Godot +X (forward), z = Godot +Y (elevation).
    Spiral helix starts at s = S_ENTRY (world_s ~ 3671.5) at (R, 0, Z_TOP) heading +Y.
    Going backward (s < S_ENTRY), Eastbound Sweep curves left (curv = -0.0013) with grade -0.035,
    so moving backward bends toward -X (Godot -Z) and rises gently above Z_TOP.
    Going forward past S_EXIT (world_s ~ 4428.5), Avalanche Tunnel continues straight (+Y) at -0.025 grade.
    """
    s = np.asarray(s, float)
    x = np.empty_like(s)
    y = np.empty_like(s)
    z = np.empty_like(s)
    pc = np.empty_like(s)

    a = s <= S_ENTRY
    if np.any(a):
        # Integrate backward from (R, 0, Z_TOP) matching TrackSpline Eastbound Sweep blend
        # Straight entry ~70 m before helix, then curv = -0.0013 (yaw_back = +0.0013 * d_curv)
        ds = S_ENTRY - s[a]  # distance backward from helix entry (>= 0)
        # Integrate in small steps via dense lookup table for exact curve matching
        ds_grid = np.linspace(0.0, max(APPROACH_LEN + 20.0, float(ds.max()) + 1.0), 1200)
        step = ds_grid[1] - ds_grid[0]
        # TrackSpline blends w_swp off over world_s 3550..3655 -> ds 16..121
        w_curv = smoothstep(16.0, 121.0, ds_grid)
        kappa = 0.0013 * w_curv  # bending toward -X when going backward (-Y)
        grade_back = 0.035 * w_curv
        ang = np.cumsum(kappa) * step
        ang = np.concatenate(([0.0], ang[:-1]))
        gx_arr = R - np.cumsum(np.sin(ang)) * step
        gy_arr = -np.cumsum(np.cos(ang)) * step
        gz_arr = Z_TOP + np.cumsum(grade_back) * step
        gx_arr = np.concatenate(([R], gx_arr[:-1]))
        gy_arr = np.concatenate(([0.0], gy_arr[:-1]))
        gz_arr = np.concatenate(([Z_TOP], gz_arr[:-1]))
        x[a] = np.interp(ds, ds_grid, gx_arr)
        y[a] = np.interp(ds, ds_grid, gy_arr)
        z[a] = np.interp(ds, ds_grid, gz_arr)
        pc[a] = 0

    b = (s > S_ENTRY) & (s <= S_EXIT)
    if np.any(b):
        th = (s[b] - S_ENTRY) / R
        x[b] = R * np.cos(th)
        y[b] = R * np.sin(th)
        z[b] = Z_TOP - DROP * th / (2.0 * math.pi)
        pc[b] = 1

    c = s > S_EXIT
    if np.any(c):
        d_out = s[c] - S_EXIT
        w_out = smoothstep(40.0, 140.0, d_out)
        x[c] = R
        y[c] = d_out
        z[c] = Z_BOT - 0.025 * np.maximum(0.0, d_out - 60.0) * w_out
        pc[c] = 2

    return x, y, z, pc


_RX, _RY, _RZ, _RP = _route_np(_SS)


def route_query(x: np.ndarray, y: np.ndarray, chunk: int = 20000):
    xf = x.ravel()
    yf = y.ravel()
    n = xf.size
    D = np.empty(n)
    Z = np.empty(n)
    P = np.empty(n)
    S = np.empty(n)
    for i in range(0, n, chunk):
        dx = xf[i:i + chunk, None] - _RX[None, :]
        dy = yf[i:i + chunk, None] - _RY[None, :]
        d2 = dx * dx + dy * dy
        j = np.argmin(d2, axis=1)
        D[i:i + chunk] = np.sqrt(d2[np.arange(len(j)), j])
        Z[i:i + chunk] = _RZ[j]
        P[i:i + chunk] = _RP[j]
        S[i:i + chunk] = _SS[j]
    sh = x.shape
    return D.reshape(sh), Z.reshape(sh), P.reshape(sh), S.reshape(sh)


def _spine_dist(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    spine = [(-330.0, -2400.0), (-300.0, -1400.0), (-270.0, -700.0), (-290.0, -200.0),
             (-260.0, 200.0), (-240.0, 600.0), (-280.0, 1100.0), (-300.0, 2400.0)]
    d = np.full(np.broadcast(x, y).shape, 1e9)
    for (ax, ay), (bx, by) in zip(spine[:-1], spine[1:]):
        vx, vy = bx - ax, by - ay
        t = np.clip(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy), 0.0, 1.0)
        d = np.minimum(d, np.hypot(x - (ax + t * vx), y - (ay + t * vy)))
    return d


def _stretch(v: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return np.clip((v - lo) / (hi - lo), 0.0, 1.0)


def natural_massif(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    wx = x + 220.0 * fbm(x, y, 41, 4, 0.0011)
    wy = y + 220.0 * fbm(x, y, 43, 4, 0.0011)
    rg_big = _stretch(ridged_mf(wx, wy, 11, octaves=8, freq=0.0013, sharp=1.6), 0.05, 0.62) ** 1.3
    rg_mid = _stretch(ridged_mf(wx, wy, 23, octaves=6, freq=0.0045, sharp=1.3), 0.05, 0.80)
    rg_fine = ridged_mf(wx, wy, 37, octaves=5, freq=0.016, sharp=1.0)
    sd = _spine_dist(0.45 * x + 0.55 * wx, 0.45 * y + 0.55 * wy)
    env = np.exp(-(sd / 400.0) ** 1.15)

    xe = x + 110.0 * fbm(x, y, 47, 4, 0.0015) + 45.0 * fbm(y, x, 48, 3, 0.004)
    flank = smoothstep(-560.0, 40.0, xe)
    ridge_h = 460.0 + 420.0 * rg_big
    h = ridge_h * (1.0 - flank) + (120.0 + 110.0 * rg_big) * flank
    relief = 0.35 + 0.65 * env
    h += relief * 170.0 * (rg_mid - 0.5)
    h += relief * 36.0 * (rg_fine - 0.5)
    spur = ridged_mf(x * 0.25, y, 61, octaves=4, freq=0.0045, sharp=1.5)
    h += 60.0 * (spur - 0.5) * smoothstep(-650.0, -250.0, x)
    strat = np.abs(np.mod((0.25 * x + y * 0.15 + 0.35 * h + 40.0 * fbm(x, y, 51, 3, 0.004)) / 34.0, 1.0) - 0.5) * 2.0
    h += 7.0 * (strat ** 0.6 - 0.5)
    return h


def terrain_height(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    N = natural_massif(x, y)
    d, zr, pc, sr = route_query(x, y)
    r = np.hypot(x, y)
    butt = ridged_mf(x, y, 97, octaves=5, freq=0.012, sharp=1.2)
    rib = ridged_mf(x, y, 95, octaves=4, freq=0.009, sharp=1.4)

    edge = 128.0 + 26.0 * fbm(y, x, 71, 4, 0.0022) + 12.0 * fbm(y, x, 72, 3, 0.008)
    chn = ridged_mf(x, y, 81, octaves=6, freq=0.004, sharp=1.1)
    gorge_floor = -175.0 - 45.0 * smoothstep(200.0, 900.0, x) + 60.0 * (chn - 0.45) + 22.0 * (rib - 0.5)
    de = x - edge
    t_g = smoothstep(0.0, 95.0 + 40.0 * fbm(x, y, 73, 3, 0.003), de) ** 0.85
    inside = smoothstep(R - 4.0, R - 30.0, r)
    t_in = inside * smoothstep(-150.0, -40.0, x + 60.0 * fbm(x, y, 74, 3, 0.004))
    tg = np.maximum(t_g, t_in)
    G = N * (1.0 - tg) + np.minimum(N, gorge_floor) * tg
    wall = 4.0 * tg * (1.0 - tg)
    G = G + wall * 26.0 * (butt - 0.5)

    bed = zr - 2.6
    d_under = np.hypot((x - 112.0) * 0.9, (y + 25.0) * 0.7)
    under = smoothstep(75.0, 42.0, d_under)
    bed = bed * (1.0 - under) + np.minimum(bed, -3.2) * under
    viaduct = 1.0 - np.maximum(
        (pc == 0) * (1.0 - smoothstep(S_ENTRY - 175.0, S_ENTRY - 120.0, sr)),
        (pc == 2) * smoothstep(S_EXIT + 25.0, S_EXIT + 120.0, sr),
    )
    ledge = np.minimum(bed, zr - 34.0 + 16.0 * (rib - 0.5))
    ledge = np.where(under > 0.5, np.minimum(ledge, -3.2), ledge)
    bed_v = bed * (1.0 - viaduct) + ledge * viaduct

    warp = 1.0 + 0.30 * fbm(x, y, 101, 3, 0.012)
    dw = d * warp
    blend_w = 10.0 + 18.0 * ridged_mf(x, y, 103, octaves=3, freq=0.007, sharp=1.0)
    w = smoothstep(CORR, CORR + blend_w, dw)
    res = np.minimum(G, bed_v) * (1.0 - w) + G * w

    shelf = 1.0 - viaduct
    shelf_w = 1.0 - smoothstep(CORR + 1.0, CORR + 10.0 + 8.0 * butt, dw)
    res = res * (1.0 - shelf * shelf_w) + np.maximum(res, bed) * (shelf * shelf_w)

    face = 4.0 * w * (1.0 - w)
    face_noise = ridged_mf(x, y, 111, octaves=4, freq=0.02, sharp=1.2)
    res = res + face * 10.0 * (face_noise - 0.5) * (res > bed_v + 5.0)

    corr = 1.0 - smoothstep(CORR, CORR + 3.5, d)
    res_corr = np.minimum(res, bed_v - 1.2)
    res_corr = np.where((shelf > 0.5) & (G < bed), bed - 0.4, res_corr)
    res = res * (1.0 - corr) + res_corr * corr

    # Smooth longitudinal envelope along y (Godot +X) so the Spiral Descent massif rises cleanly
    # for the spiral basin (y in [-160, +240]) and sinks below PolarAbyss / regular terrain
    # behind Eastbound Sweep (y < -280) and past the Avalanche Tunnel portal (y > +400).
    # Keep western peaks slightly narrower longitudinally so they never overhang Eastbound Sweep.
    y_back_start = -270.0 + 45.0 * smoothstep(50.0, -350.0, x)
    y_back_end = -135.0
    env_back = smoothstep(y_back_start, y_back_end, y)
    env_fwd = 1.0 - smoothstep(230.0, 410.0, y)
    long_env = env_back * env_fwd
    sink_floor = -215.0
    res = sink_floor + (res - sink_floor) * long_env

    # Extra safety guard: never allow any vertex near the curved approach/exit corridor
    # to rise above bed_v - 1.5 m even during longitudinal fade.
    guard = 1.0 - smoothstep(CORR + 2.0, CORR + 12.0, d)
    res = np.minimum(res, bed_v - 1.5) * guard + res * (1.0 - guard)
    return res


def non_uniform_axis(ext: float, n: int) -> np.ndarray:
    """Dense spacing (~6 m) near [-220, +220] around the spiral, coarser toward +/-ext."""
    t = np.linspace(-1.0, 1.0, n)
    s = 0.42 * t + 0.58 * (t * np.abs(t))
    return s * ext


def write_glb(path: Path, positions: np.ndarray, normals: np.ndarray, uvs: np.ndarray, indices: np.ndarray) -> None:
    pos_b = positions.astype(np.float32).tobytes()
    nrm_b = normals.astype(np.float32).tobytes()
    uv_b = uvs.astype(np.float32).tobytes()
    idx_b = indices.astype(np.uint32).tobytes()

    def pad4(b: bytes) -> bytes:
        rem = len(b) % 4
        return b + (b"\x00" * (4 - rem) if rem else b"")

    pos_b = pad4(pos_b)
    nrm_b = pad4(nrm_b)
    uv_b = pad4(uv_b)
    idx_b = pad4(idx_b)

    off_pos = 0
    off_nrm = off_pos + len(pos_b)
    off_uv = off_nrm + len(nrm_b)
    off_idx = off_uv + len(uv_b)
    bin_blob = pos_b + nrm_b + uv_b + idx_b

    pmin = positions.min(axis=0).astype(float).tolist()
    pmax = positions.max(axis=0).astype(float).tolist()

    gltf = {
        "asset": {"version": "2.0", "generator": "build_spiral_descent_massif.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "SpiralDescentMassif", "mesh": 0}],
        "meshes": [{
            "name": "SpiralDescentMassifMesh",
            "primitives": [{
                "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                "indices": 3,
                "mode": 4,
            }],
        }],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_pos, "byteLength": len(pos_b), "target": 34962},
            {"buffer": 0, "byteOffset": off_nrm, "byteLength": len(nrm_b), "target": 34962},
            {"buffer": 0, "byteOffset": off_uv, "byteLength": len(uv_b), "target": 34962},
            {"buffer": 0, "byteOffset": off_idx, "byteLength": len(idx_b), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3", "min": pmin, "max": pmax},
            {"bufferView": 1, "componentType": 5126, "count": len(normals), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": len(uvs), "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
        ],
    }

    json_b = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    rem = len(json_b) % 4
    if rem:
        json_b += b" " * (4 - rem)

    total_len = 12 + 8 + len(json_b) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    chunk0 = struct.pack("<II", len(json_b), 0x4E4F534A) + json_b
    chunk1 = struct.pack("<II", len(bin_blob), 0x004E4942) + bin_blob

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + chunk0 + chunk1)


def main() -> None:
    n = 148
    ext = 960.0
    xs = non_uniform_axis(ext, n)  # Blender X -> Godot Z (lateral: -Z west ridge, +Z east chasm)
    ys = non_uniform_axis(ext, n)  # Blender Y -> Godot X (forward along approach/exit)
    bx, by = np.meshgrid(xs, ys)
    bz = terrain_height(bx, by)

    # Godot coordinates: (gx, gy, gz) = (by, bz, bx)
    gx = by.ravel()
    gy = bz.ravel()
    gz = bx.ravel()
    top_pos = np.stack([gx, gy, gz], axis=1)
    top_uv = np.stack([(gx + ext) / (2.0 * ext), (gz + ext) / (2.0 * ext)], axis=1)

    # Top surface triangles (outward normal = +Y)
    tris = []
    for j in range(n - 1):
        row0 = j * n
        row1 = (j + 1) * n
        for i in range(n - 1):
            a = row0 + i
            b = row0 + i + 1
            c = row1 + i + 1
            d = row1 + i
            tris.append((a, b, c))
            tris.append((a, c, d))

    # Border loop in CCW order when viewed from +Y so skirt faces point OUTWARD
    # Wait: (i: 0->n-1 at j=0) moves +Z at X=-ext -> outward is -X
    # Check (border[k], border[k2], base[k2]) -> (b2-b1) x (base2-b1)
    # At j=0, b2-b1 = (0,0,+1), base-b1 = (0,-1,0) -> (0,0,1)x(0,-1,0) = (+1,0,0) (INWARD!).
    # So to point OUTWARD (-X), skirt triangles need (border[k2], border[k], base[k]) and (border[k2], base[k], base[k2]).
    border = []
    border += [i for i in range(n)]                              # j=0, i=0..n-1 (+Z)
    border += [j * n + (n - 1) for j in range(1, n)]             # i=n-1, j=1..n-1 (+X)
    border += [(n - 1) * n + i for i in range(n - 2, -1, -1)]    # j=n-1, i=n-2..0 (-Z)
    border += [j * n for j in range(n - 2, 0, -1)]               # i=0, j=n-2..1 (-X)

    nb = len(border)
    skirt_top_start = len(top_pos)
    skirt_top_pos = top_pos[border].copy()
    skirt_bot_start = skirt_top_start + nb
    skirt_bot_pos = skirt_top_pos.copy()
    skirt_bot_pos[:, 1] = SKIRT_Y
    center_idx = skirt_bot_start + nb
    center_pos = np.array([[0.0, SKIRT_Y, 0.0]], dtype=np.float64)

    all_pos = np.vstack([top_pos, skirt_top_pos, skirt_bot_pos, center_pos])
    all_uv = np.vstack([
        top_uv,
        top_uv[border],
        top_uv[border],
        np.array([[0.5, 0.5]], dtype=np.float64),
    ])

    for k in range(nb):
        k2 = (k + 1) % nb
        t0 = skirt_top_start + k
        t1 = skirt_top_start + k2
        b0 = skirt_bot_start + k
        b1 = skirt_bot_start + k2
        # Outward-facing vertical skirt
        tris.append((t1, t0, b0))
        tris.append((t1, b0, b1))
        # Closed bottom cap facing -Y
        tris.append((b1, b0, center_idx))

    idx_arr = np.array(tris, dtype=np.uint32)

    # Compute area-weighted smooth normals
    v0 = all_pos[idx_arr[:, 0]]
    v1 = all_pos[idx_arr[:, 1]]
    v2 = all_pos[idx_arr[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    norms = np.zeros_like(all_pos)
    np.add.at(norms, idx_arr[:, 0], fn)
    np.add.at(norms, idx_arr[:, 1], fn)
    np.add.at(norms, idx_arr[:, 2], fn)
    nlen = np.linalg.norm(norms, axis=1, keepdims=True)
    norms = np.divide(norms, np.maximum(nlen, 1e-8))

    out_path = Path(__file__).resolve().parent.parent / "godot" / "models" / "biomes" / "spiral_descent_massif.glb"
    write_glb(out_path, all_pos, norms, all_uv, idx_arr.ravel())

    # Sanity checks
    top_ny = norms[:len(top_pos), 1].mean()
    bot_ny = norms[center_idx, 1]
    # Check clearance along the entire route (including +/-2m lateral)
    cl_min = 1e9
    for s in np.arange(0.0, S_END, 4.0):
        rx, ry, rz, _ = _route_np(np.array([s]))
        th = terrain_height(rx, ry)[0]
        cl_min = min(cl_min, float(rz[0] - th))
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")
    print(f"Verts: {len(all_pos)}, Tris: {len(idx_arr)}")
    print(f"Y range: [{all_pos[:,1].min():.1f}, {all_pos[:,1].max():.1f}] m")
    print(f"Mean top normal.y: {top_ny:.3f}, bottom cap normal.y: {bot_ny:.3f}")
    print(f"Min rail-to-terrain clearance along route: {cl_min:.2f} m")


if __name__ == "__main__":
    main()
