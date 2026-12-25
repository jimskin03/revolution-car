# Google Colab CUDA/OptiX GPU Pipeline — The Last Meridian 3D

Offload heavy headless **Blender 4.3 LTS Cycles GPU (OptiX / CUDA)** modeling, skeletal rigging, and PBR Ambient Occlusion / lightmap baking to a Google Colab GPU (`T4`, `L4`, or `A100`).

The live Three.js game reads `./models/3d/manifest.json` on boot via [`colabRegistry.ts`](../src/game3d/colabRegistry.ts). Any `.glb` registered under `carriages`, `characters`, or `biomes` automatically hot-swaps over the built-in procedural 3D meshes and binds to the same smart cutaway, door/wheel animation, and `THREE.AnimationMixer` loops (`Idle`, `Walk`, `Run`, `Climb`).

## Quick Start

1. Open `colab/meridian_3d_gpu_pipeline.ipynb` in Google Colab and choose a **GPU runtime** (`T4`, `L4`, or `A100`).
2. Run Cells **1–5** to install Blender 4.3 LTS, verify OptiX/CUDA detection, and bake:
   - `models/3d/carriages/*.glb` (all 10 super-gauge v3 obsidian matte-gunmetal Snowpiercer carriages with separable `Wall_PosZ`, `Wall_NegZ`, `Roof_Shell` nodes, 9 framed rectangular window bays per deck, solid louver-vented locomotive flank, low-profile aerodynamic roof fairing, circular gold Meridian crest emblem, roof-crown cyclops searchlight pod, swept V-slash headlights, 14-bar vertical-slat grille, 16-strake vertical-ribbed snow-caked V-plow, sloped rear tail fairing, and indirect ceiling cove lighting; registers `"carriageVersion": 3`, optional `--render-preview` exports `docs/images/colab-loco-v3-preview.png`)
   - `models/3d/characters/*.glb` (v2 realistic 19-bone humanoid rigs for Commander + 16 named NPCs with sculpted anatomy, facial details, layered greatcoats, role gear, and `Idle`, `Walk`, `Run`, `Climb` NLA tracks; registers `"characterVersion": 2`)
   - `models/3d/biomes/landmark_*.glb` (all 7 continent landmarks: `europe`, `asia`, `africa`, `north_america`, `south_america`, `oceania`, `antarctica`, plus optional Cycles GPU widescreen horizon panoramas in `public/assets/biomes/<continent>-far.png`; registers `"biomeVersion": 2`)
   - `models/3d/biomes/apoc_*.glb` + multi-layered apocalyptic panoramas & `apoc-midlayer.png` via `blender/colab_gpu/build_apocalypse_assets.py` (registers `"biomeVersion": 3`)
   - `models/3d/manifest.json`
3. Pull the outputs back into this repository using either:
   - **Option A (Offline Download):** Run Cell **6A** to download `meridian-models-3d.zip` and extract into `models/3d/`, or commit and push directly from Colab.
   - **Option B (Live Tunnel):** Run Cell **6B** to launch [`colab_worker_server.py`](../blender/colab_gpu/colab_worker_server.py) behind a Cloudflare Quick Tunnel, then run:
     ```bash
     bash scripts/pull_colab_assets.sh https://<tunnel>.trycloudflare.com <WORKER_TOKEN>
     ```

## Coordinate Contract v2 (`glTF export_yup=True`)

- Blender `(X, Y, Z)` exports to Three.js `(X, Z, -Y)`
- Carriage length: Blender `X ∈ [0.0, 18.0]` m
- Floor heights: Lower deck `Z = 0.45` m, Upper mezzanine `Z = 4.05` m, Roof `Z = 7.65` m (spine rises to `~8.55` m)
- Cutaway hull walls: `Wall_PosZ` at Blender `Y = -3.55` m, `Wall_NegZ` at Blender `Y = +3.55` m
- Open gangway portals on both decks: Blender `Y ∈ [-1.15, +1.15]` m
