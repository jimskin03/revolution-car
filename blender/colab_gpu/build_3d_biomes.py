"""Headless Blender CUDA/OptiX 7-Continent Landmark & Panorama Builder for The Last Meridian.

Discovers and runs all 7 continent landmark modules under blender/colab_gpu/continents/,
exporting models/3d/biomes/landmark_<continent>.glb (biomeVersion: 2) and optional
Cycles GPU widescreen horizon panoramas under public/assets/biomes/ and assets/biomes/.

Usage on Google Colab GPU:
  blender -b -P blender/colab_gpu/build_3d_biomes.py -- --samples 64 --bake-res 512
  blender -b -P blender/colab_gpu/build_3d_biomes.py -- --only europe,asia --skip-panoramas
"""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from gpu_utils import parse_script_args  # noqa: E402

CONTINENT_ORDER: List[str] = [
    "europe",
    "asia",
    "africa",
    "north_america",
    "south_america",
    "oceania",
    "antarctica",
]


def discover_continents(only: str | None) -> List[str]:
    if not only or not only.strip():
        return list(CONTINENT_ORDER)
    requested = [s.strip().lower() for s in only.split(",") if s.strip()]
    valid = [c for c in requested if c in CONTINENT_ORDER]
    unknown = [c for c in requested if c not in CONTINENT_ORDER]
    if unknown:
        print(f"[Continents] Ignoring unknown IDs: {', '.join(unknown)}", flush=True)
    return valid


def main() -> None:
    parser = argparse.ArgumentParser(description="Bake 7-continent 3D landmarks & panoramas on GPU")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--bake-res", type=int, default=512)
    parser.add_argument("--only", type=str, default="", help="Comma-separated continent IDs")
    parser.add_argument("--skip-panoramas", action="store_true", help="Skip Cycles panorama PNG renders")
    args = parser.parse_args(parse_script_args())

    targets = discover_continents(args.only)
    if not targets:
        print("[Continents] No matching continents to build.", flush=True)
        return

    render_pano = not args.skip_panoramas
    for cid in targets:
        mod_name = f"continents.{cid}_landmark"
        print(f"\n[Continents] === Building {cid} ({mod_name}) ===", flush=True)
        mod = importlib.import_module(mod_name)
        mod.build_landmark(
            samples=args.samples,
            bake_res=args.bake_res,
            render_panorama=render_pano,
        )

    print(f"\n[Continents] Completed {len(targets)} continent landmark(s): {', '.join(targets)}", flush=True)


if __name__ == "__main__":
    main()
