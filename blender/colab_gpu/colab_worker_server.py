"""Optional FastAPI GPU worker server for Google Colab live tunnel offloading.

Exposes:
  GET  /health         -> NVIDIA GPU status, VRAM, Blender binary detection
  POST /bake           -> Run build_3d_carriages / build_3d_characters / build_3d_biomes on Colab GPU
  GET  /bundle.tar.gz  -> Stream models/3d/ tarball back to local repo

Start inside a Colab GPU cell:
  pip install fastapi uvicorn
  export MERIDIAN_WORKER_TOKEN="change-me"
  python3 blender/colab_gpu/colab_worker_server.py
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import tarfile
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[2]
MODELS_3D_DIR = REPO_ROOT / "models" / "3d"
SCRIPTS_DIR = Path(__file__).resolve().parent
TOKEN = os.environ.get("MERIDIAN_WORKER_TOKEN", "")

app = FastAPI(title="The Last Meridian — Colab GPU Worker")


class BakeRequest(BaseModel):
    job: str  # "carriages" | "characters" | "continents" | "biomes" | "all"
    samples: int = 96
    bake_res: int = 1024
    only: Optional[str] = None
    skip_panoramas: bool = False
    render_preview: bool = False


def verify_token(authorization: Optional[str] = Header(default=None)) -> None:
    if not TOKEN:
        return
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(status_code=401, detail="Invalid worker token")


def gpu_summary() -> dict:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader"],
            text=True,
            timeout=5,
        ).strip()
    except Exception:
        out = "unavailable"
    return {
        "ok": True,
        "gpu": out,
        "blender": shutil.which("blender") or "not found",
        "manifest_exists": (MODELS_3D_DIR / "manifest.json").exists(),
    }


def run_blender(script: str, args: list[str]) -> str:
    blender_bin = shutil.which("blender")
    if not blender_bin:
        raise HTTPException(status_code=500, detail="blender binary not found in PATH")
    cmd = [blender_bin, "-b", "-P", str(SCRIPTS_DIR / script), "--", *args]
    res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    if res.returncode != 0:
        raise HTTPException(status_code=500, detail=f"{script} failed:\n{res.stderr[-2000:]}")
    return res.stdout[-1500:]


@app.get("/health")
def health() -> dict:
    return gpu_summary()


@app.post("/bake", dependencies=[Depends(verify_token)])
def bake(req: BakeRequest) -> dict:
    logs = {}
    base = ["--samples", str(req.samples), "--bake-res", str(req.bake_res)]
    only_args = ["--only", req.only] if req.only else []
    if req.job in ("carriages", "all"):
        car_args = base + only_args
        if req.render_preview:
            car_args.append("--render-preview")
        logs["carriages"] = run_blender("build_3d_carriages.py", car_args)
    if req.job in ("characters", "all"):
        logs["characters"] = run_blender("build_3d_characters.py", base + only_args)
    if req.job in ("continents", "biomes", "all"):
        biome_args = ["--samples", str(req.samples), "--bake-res", str(min(req.bake_res, 512))] + only_args
        if req.skip_panoramas:
            biome_args.append("--skip-panoramas")
        logs["continents"] = run_blender("build_3d_biomes.py", biome_args)
        apoc_args = ["--samples", str(min(req.samples, 32)), "--bake-res", str(min(req.bake_res, 512)), "--skip-panoramas"]
        logs["snowpiercer_assets"] = run_blender("build_apocalypse_assets.py", apoc_args)
        if not req.skip_panoramas:
            logs["snowpiercer_midlayer"] = run_blender(
                "build_apocalypse_assets.py",
                ["--samples", str(min(req.samples, 32)), "--only-midlayer"],
            )
    if not logs:
        raise HTTPException(status_code=400, detail=f"Unknown job: {req.job}")
    return {"ok": True, "job": req.job, "logs": logs}


@app.get("/bundle.tar.gz", dependencies=[Depends(verify_token)])
def bundle() -> StreamingResponse:
    if not MODELS_3D_DIR.exists():
        raise HTTPException(status_code=404, detail="models/3d does not exist yet")
    buf = io.BytesIO()
    biomes_png_dir = REPO_ROOT / "public" / "assets" / "biomes"
    if not biomes_png_dir.exists():
        biomes_png_dir = REPO_ROOT / "assets" / "biomes"
    preview_png = REPO_ROOT / "docs" / "images" / "colab-loco-v3-preview.png"
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(MODELS_3D_DIR, arcname="3d")
        if biomes_png_dir.exists():
            for png in sorted(biomes_png_dir.glob("*.png")):
                tar.add(png, arcname=f"biomes_png/{png.name}")
        if preview_png.exists():
            tar.add(preview_png, arcname="preview/colab-loco-v3-preview.png")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/gzip",
        headers={"Content-Disposition": "attachment; filename=models-3d.tar.gz"},
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8088"))
    uvicorn.run(app, host="0.0.0.0", port=port)
