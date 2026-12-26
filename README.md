# Revolution Car — The Last Meridian

**The Last Meridian** is a 3D third-person browser game about a civilisation on rails. You take command of the Meridian, a ten-carriage train carrying 8,000 survivors through a frozen world at around −41 °C, after the ruling council is found dead. Walk both decks of the train in 3D, talk to the people aboard, manage supplies and power, and make the political choices that decide what the train becomes.

**Play it live:** https://jimskin03.github.io/revolution-car/

## Trailer

<video src="https://jimskin03.github.io/revolution-car/docs/videos/trailer.mp4" controls playsinline width="100%"></video>

[Watch the trailer directly (MP4)](https://jimskin03.github.io/revolution-car/docs/videos/trailer.mp4)

## Screenshots

| Title screen | 3D cutaway view |
| --- | --- |
| ![Title screen: "The council is dead. The train is yours." with the Sandbox Mode toggle](docs/images/preview-1-title.png) | ![3D cutaway view of the Medical and Executive carriages, with the Frozen Pine Valley biome scrolling past](docs/images/preview-2-train.png) |

| Third-person view | Chapter I story decision |
| --- | --- |
| ![Third-person view inside the Executive carriage, with the council table and the Chapter I decision panel](docs/images/preview-4-third-person.png) | ![Chapter I story decision: "The council is dead", with three branching choices](docs/images/preview-3-decision.png) |

*Left: walking the Executive carriage in third person. Right: a chapter story event with branching choices, shown as a floating panel.*

## What's new

- **3D third-person game:** the train is now a fully 3D scene built with Three.js. You follow the commander from behind, orbit and zoom the camera, and switch between three camera views.
- **3D models:** the carriages, characters and biome scenery use 3D models (glTF) rendered in Blender with Cycles, with PBR materials and baked ambient occlusion.
- **Three camera views:** press `V` to cycle **3rd Person**, **Exterior 3D** and **3D Cutaway**. Drag to orbit and use the mouse wheel to zoom.
- **Floating story events:** chapter decisions now appear as a compact panel that can be minimised, so the train stays visible.

## Features

- **Ten 3D carriages**, each with a lower and an upper deck: Rear Compartments, Security (Detention), Residential (The Commons), Engineering, Industrial, Water Processing, Agriculture, Medical, Executive and the Locomotive.
- **People aboard:** sixteen named characters spread across the train who talk to you when you stand close enough, plus background passengers and crew whose numbers follow a density gradient — crowded in the Rear and Security cars, medium in Residential, sparse toward the Executive car and Locomotive.
- **Five dynamic scrolling biomes** that change as the train travels: Frozen Pine Valley, Glacial Mountain Pass, Abyssal Steel Bridge, Ruined Industrial City and Aurora Ice Shelf. Press `B` or click the biome label to skip ahead.
- **Sandbox Mode:** a continuous, stress-free journey with sustained resources and no game over. Toggle it on the title screen or in the top bar.
- **Train speed throttle:** `STOP | SLOW | 1× | FAST` in the top bar. A stopped train resumes on its own after a countdown.
- **Resource management:** food, water, heat, medicine, parts, morale and order, each shown with its rate of change, plus population, pace, outside temperature and crew health.
- **Power grid:** the reactor feeds a limited amount of power, which you allocate to each carriage.
- **Carriage actions and upgrades:** each carriage has its own actions, a condition rating, and upgrades bought with parts.
- **Five chapters:** I · The Empty Throne, II · The Weight of Survival, III · The Forbidden Station, IV · The Great Divide and V · The Last Meridian. Each chapter brings story events with branching choices and objectives tracked in the Story tab.
- **Decrees:** train-wide standing laws covering rationing, movement and labour.
- **Factions:** the Directorate, Engineers' Guild, the Commons, the Rearborn and the Independents, each with a standing that reacts to your decisions.
- **Weather:** snowfall, cold snaps and clear skies that affect the train.
- **Multiple endings** depending on how you lead the train.
- **Side panels:** Carriage, Story, Decrees and Factions tabs, plus pause, restart and sound controls.
- **Touch controls** on screen for playing without a keyboard.

## Controls

| Input | Action |
| --- | --- |
| `W` `A` `S` `D` or arrow keys | Walk, relative to the camera (hold `Shift` to run) |
| Drag | Orbit the 3D camera |
| Mouse wheel | Zoom the 3D camera in or out |
| `V` | Cycle camera views: 3rd Person → Exterior 3D → 3D Cutaway |
| `Space` | Climb ladders between decks |
| `E` | Talk or act |
| `B` | Skip to the next biome |
| `1`–`4` | Choose an option in a story decision |
| `Tab` | Open or close the command drawer |
| Click / tap a character or spot | Walk there |

## Run locally

The repository contains a ready-to-run static build that uses relative paths, so it can be served from any folder:

```bash
git clone https://github.com/jimskin03/revolution-car.git
cd revolution-car
python3 -m http.server 8000
```

Then open http://localhost:8000/ in a browser.

To rebuild from source:

```bash
npm install
npm run build
```

## Tech

- Three.js for the 3D scene, carriages, characters and camera
- React single-page app (production build)
- Blender (Cycles) for the 3D models, including a Colab GPU render pipeline in `blender/colab_gpu/` and `colab/`
- Tailwind CSS for styling
- Lucide icons
- Hosted on GitHub Pages
