# Revolution Car — The Last Meridian

**The Last Meridian** is a browser game about a civilisation on rails. You take command of the Meridian, a ten-carriage train carrying 8,000 survivors through a frozen world at around −41 °C, after the ruling council is found dead. Walk both decks of the train, talk to the people aboard, manage supplies and power, and make the political choices that decide what the train becomes.

**Play it live:** https://jimskin03.github.io/revolution-car/

## Screenshots

| Title screen | On the train |
| --- | --- |
| ![Title screen: "The council is dead. The train is yours."](docs/images/preview-1-title.png) | ![The walkable cutaway of the Meridian with the Carriage panel open](docs/images/preview-2-train.png) |

![Chapter I story decision: "The council is dead"](docs/images/preview-3-decision.png)

*A chapter story event with branching choices.*

## Features

- **Walkable 2.5D cutaway** of the Meridian drawn on an HTML canvas: ten carriages (Locomotive, Executive, Security, Medical, Agriculture, Water Processing, Industrial, Engineering, Residential and the Rear Compartments), each with a lower and an upper deck.
- **Resource management:** food, water, heat, medicine, parts, morale and order, each shown with its rate of change, plus population, pace and distance travelled.
- **Power grid:** the reactor feeds a limited amount of power, which you allocate to each carriage.
- **Carriage actions and upgrades:** each carriage has its own actions (for example *Address the train* or *Repair*), a condition rating, and upgrades bought with parts.
- **Five chapters:** I · Throne, II · Survival, III · Station, IV · Divide and V · Meridian. Each chapter brings story events with branching choices and objectives tracked in the Story tab.
- **Decrees:** train-wide standing laws covering rationing, movement and labour.
- **Factions:** the Directorate, Engineers' Guild, the Commons, the Rearborn and the Independents, each with a standing that reacts to your decisions.
- **Named characters** spread across the train who talk to you when you stand close enough.
- **Weather:** snowfall, cold snaps and clear skies that affect the train.
- **Multiple endings** depending on how you lead the train to the end of the loop.
- **Side panels:** Carriage, Story, Decrees and Factions tabs, plus pause and restart controls.
- **Touch controls** on screen for playing without a keyboard.

## Controls

| Input | Action |
| --- | --- |
| `←` `→` or `A` `D` | Walk (hold `Shift` to run) |
| `W` `S` or `↑` `↓` | Climb ladders between decks |
| `E` or `Space` | Talk or act |
| `1`–`4` | Choose an option in a story decision |
| Click / tap a deck | Send the commander there (the route climbs ladders for you) |

## Run locally

The repository contains a ready-to-run static build. The page loads its files from the `/revolution-car/` path, so serve the folder under that name:

```bash
git clone https://github.com/jimskin03/revolution-car.git
mkdir -p serve && ln -s "$PWD/revolution-car" serve/revolution-car
cd serve && python3 -m http.server 8000
```

Then open http://localhost:8000/revolution-car/ in a browser.

## Tech

- React single-page app (production build)
- HTML canvas for the train cutaway
- Tailwind CSS for styling
- Lucide icons
- Hosted on GitHub Pages
