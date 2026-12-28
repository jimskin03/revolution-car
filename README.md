# Revolution Car — The Last Meridian

**The Last Meridian** is a 3D third-person browser game about a civilisation on rails. You take command of the Meridian, a ten-carriage train carrying thousands of survivors through a frozen world, after the ruling council is found dead. Walk both decks of the train in 3D, talk to the people aboard, manage supplies and power, and make the political choices that decide what the train becomes.

**Play it live:** https://jimskin03.github.io/revolution-car/

## Trailer

[![Watch The Last Meridian trailer (with audio)](docs/images/trailer-preview.gif)](https://jimskin03.github.io/revolution-car/docs/videos/trailer.mp4)

*Click the preview above to watch the full 30-second trailer with audio.*

## Screenshots

| Title screen | Full Train view |
| --- | --- |
| ![Title screen: "The council is dead. The train is yours." with the Sandbox Mode toggle, over the frozen world](docs/images/preview-1-title.png) | ![Full Train view of the ten-carriage train curving through the frozen European landscape, with the HUD and throttle](docs/images/preview-2-train.png) |

| 3D cutaway view | Third-person view with the Chapter I decision |
| --- | --- |
| ![3D cutaway view of a carriage's two decks, with crew members aboard](docs/images/preview-3-decision.png) | ![Third-person view inside a carriage, behind the Commander facing Tomas, with the Chapter I decision panel](docs/images/preview-4-third-person.png) |

*Top right: the whole train from the Full Train camera. Bottom left: the cutaway camera looking into both decks. Bottom right: walking a carriage in third person while a chapter story event offers branching choices.*

## What's new

- **Godot 4.8 engine:** the game now runs as a Godot 4.8 WebAssembly build (WebGL 2), replacing the earlier Three.js version.
- **Redesigned Snowpiercer-style carriages:** all ten carriages have been rebuilt as distinct 3D models, including the armored wedge Locomotive with its snow-ram plow and the emerald greenhouse dome of the Agriculture carriage.
- **Bespoke 3D characters:** 41 character models — the Commander, 38 distinct cast and crowd characters, and two aliases — baked on a Colab GPU and rigged in Godot.
- **Seven frozen continents:** the route now loops through Europe, Asia, Africa, North America, South America, Oceania and Antarctica, with dynamic weather, turbulence and −100 °C engineering logs.
- **Four camera views:** press `V` to cycle **3rd Person**, **Exterior 3D**, **3D Cutaway** and **Full Train**.

## Features

- **Ten 3D carriages**, each with a lower and an upper deck: Rear Compartments, Security (Detention), Residential (The Commons), Engineering, Industrial, Water Processing, Agriculture, Medical, Executive and the Locomotive.
- **People aboard:** named characters spread across the train who talk to you when you stand close enough, plus background passengers and crew whose numbers follow a density gradient — crowded in the Rear and Security cars, medium in Residential, sparse toward the Executive car and Locomotive.
- **Seven continents:** the frozen landscape changes as the train travels through Europe, Asia, Africa, North America, South America, Oceania and Antarctica. Press `B` to skip ahead to the next stretch.
- **Four camera views:** `V` cycles 3rd Person, Exterior 3D, 3D Cutaway and Full Train. Drag to orbit and use the mouse wheel to zoom.
- **Sandbox Mode:** a continuous, stress-free journey with sustained resources and no game over. Toggle it on the title screen or in the top bar.
- **Train speed throttle:** `STOP | SLOW | 1× | FAST` in the top bar. A stopped train resumes on its own after a countdown.
- **Weather and turbulence:** snowfall, cold snaps, clear skies and turbulence events that affect the train.
- **Resource management:** food, water, heat, medicine, parts, morale and order, each shown with its rate of change, plus population, pace, outside temperature and crew health.
- **Power grid:** the reactor feeds a limited amount of power, which you allocate to each carriage.
- **Carriage actions and upgrades:** each carriage has its own actions, a condition rating, and upgrades bought with parts.
- **Five chapters:** I · The Empty Throne, II · The Weight of Survival, III · The Forbidden Station, IV · The Great Divide and V · The Last Meridian. Each chapter brings story events with branching choices and objectives tracked in the Story tab. Story events appear as a compact panel that can be minimised, so the train stays visible.
- **Decrees:** train-wide standing laws covering rationing, movement and labour.
- **Factions:** the Directorate, Engineers' Guild, the Commons, the Rearborn and the Independents, each with a standing that reacts to your decisions.
- **Multiple endings** depending on how you lead the train.
- **Side panels:** Carriage, Story, Decrees and Factions tabs, plus pause, restart and sound controls.
- **Touch controls** on screen for playing without a keyboard.

## Controls

| Input | Action |
| --- | --- |
| `W` `A` `S` `D` or arrow keys | Walk, relative to the camera (hold `Shift` to run) |
| Drag | Orbit the 3D camera |
| Mouse wheel, or `+` / `-` | Zoom the 3D camera in or out |
| `V` | Cycle camera views: 3rd Person → Exterior 3D → 3D Cutaway → Full Train |
| `Space` | Climb ladders between decks |
| `E` | Talk or act |
| `B` | Skip ahead to the next stretch of the route |
| `1`–`4` | Choose an option in a story decision |
| `Tab` | Open or close the command drawer |
| Click / tap a character or spot | Walk there |

## Run locally

The repository contains a ready-to-run static Godot 4.8 web build that uses relative paths, so it can be served from any folder:

```bash
git clone https://github.com/jimskin03/revolution-car.git
cd revolution-car
python3 -m http.server 8000
```

Then open http://localhost:8000/ in a browser.

To rebuild the web export, open the `godot/` project in Godot 4.8 and export it with the **Web** preset (single-threaded).

## Tech

- **Godot 4.8** (GDScript), using the `gl_compatibility` renderer for a WebGL 2, single-threaded WebAssembly web export
- **Blender 4.3** (Cycles) GPU pipeline on Google Colab for the carriage, character and scenery models (`blender/` and `colab/`)
- glTF (`.glb`) models with PBR materials and baked ambient occlusion
- Hosted on GitHub Pages

## Credits

- **Asimov-1** robot model (Security role) by Asimov Inc. / Menlo, from [`Menlo/asimov-1-simready-usd`](https://huggingface.co/datasets/Menlo/asimov-1-simready-usd) (commit `091c4726c8b8bf8899683e31cc241c296754aa26`), licensed under [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Modified: converted from USD to glTF, decimated, and scaled to human height.
- **LLScenes** industrial props by LLLab ([`lllab/LLScenes`](https://huggingface.co/datasets/lllab/LLScenes), [lllab.org](https://lllab.org)), licensed under the [LLLab Research License 1.0](LICENSES/LLLab-Research-License-1.0.txt) (noncommercial; free public services permitted if not monetized directly or indirectly). Cite: Liu et al. (2026), *LLScenes*, arXiv:2612.34577 (`liu2026llscenes`). Modified: the frozen containers + utility shed and frozen silo + conveyor chute were extracted from DL3DV scene `d8c735d9ddd8cc11400578b8fd5796b7353452d4a57efdc27490fa0d314a1f78`, and the frozen storage tanks + stair and frozen pipe gantry from DL3DV scene `4d4d81b7e254e06a45fece4eece233eb1f3d98952b687b9b2199e3509e87e176`; all four were decimated and snow-weathered, and the storage tank's removed logo band was replaced with a frosted slate-steel ring.
