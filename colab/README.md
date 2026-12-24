# Google Colab CUDA/OptiX GPU Pipeline — The Last Meridian 3D

Offload heavy headless **Blender 4.3 LTS Cycles GPU (OptiX / CUDA)** modeling, skeletal rigging, and PBR Ambient Occlusion / lightmap baking to a Google Colab GPU (`T4`, `L4`, or `A100`).

The live Three.js game reads `./models/3d/manifest.json` on boot via [`colabRegistry.ts`](../src/game3d/colabRegistry.ts). Any `.glb` registered under `carriages`, `characters`, or `biomes` automatically hot-swaps over the built-in procedural 3D meshes and binds to the same smart cutaway, door/wheel animation, and `THREE.AnimationMixer` loops (`Idle`, `Walk`, `Run`, `Climb`).

## Quick Start

1. Open `colab/meridian_3d_gpu_pipeline.ipynb` in Google Colab and choose a **GPU runtime** (`T4`, `L4`, or `A100`).
2. Run Cells **1–5** to install Blender 4.3 LTS, verify OptiX/CUDA detection, and bake:
   - `models/3d/carriages/*.glb` (all 10 walkable double-deck carriages with separable `Wall_PosZ`, `Wall_NegZ`, `Roof_Shell` nodes)
   - `models/3d/characters/*.glb` (skeletal-rigged Commander + 16 named NPCs with `Idle`, `Walk`, `Run`, `Climb` NLA tracks)
   - `models/3d/biomes/*.glb` (`pine_cluster`, `alpine_peak`, `ruined_tower`, `ice_spire`)
   - `models/3d/manifest.json`
3. Pull the outputs back into this repository using either:
   - **Option A (Offline Download):** Run Cell **6A** to download `meridian-models-3d.zip` and extract into `models/3d/`, or commit and push directly from Colab.
   - **Option B (Live Tunnel):** Run Cell **6B** to launch [`colab_worker_server.py`](../blender/colab_gpu/colab_worker_server.py) behind a Cloudflare Quick Tunnel, then run:
     ```bash
     bash scripts/pull_colab_assets.sh https://<tunnel>.trycloudflare.com <WORKER_TOKEN>
     ```

## Coordinate Contract (`glTF export_yup=True`)

- Blender `(X, Y, Z)` exports to Three.js `(X, Z, -Y)`
- Carriage length: Blender `X ∈ [0.0, 18.0]` m
- Floor heights: Lower deck `Z = 0.22` m, Upper mezzanine `Z = 3.02` m, Roof `Z = 5.76` m
- Cutaway hull walls: `Wall_PosZ` at Blender `Y = -2.60` m, `Wall_NegZ` at Blender `Y = +2.60` m
- Open gangway portals on both decks: Blender `Y ∈ [-0.90, +0.90]` m
