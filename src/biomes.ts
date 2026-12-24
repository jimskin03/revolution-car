/* =====================================================================
   The Last Meridian — 7-Continent Dynamic Biome & Landmark Engine
   ---------------------------------------------------------------------
   Seven distinct continent locations looping dynamically around the globe:
     europe        Eiffel Tower
     asia          Mount Fuji & Torii Pagoda
     africa        Great Pyramids & Sphinx
     north_america Statue of Liberty
     south_america Christ the Redeemer & Machu Picchu
     oceania       Sydney Opera House & Uluru
     antarctica    South Pole Dome & Ceremonial Pole
   First loop runs in canonical order; subsequent loops reshuffle without
   back-to-back repeats. Pressing B or clicking the HUD continent badge
   jumps directly into the next continent with its landmark in view.
   ===================================================================== */

import {
  CONTINENT_ORDER,
  CONTINENTS,
  type ContinentId,
} from "./game3d/continents";

export type BiomeId = ContinentId;
type RGB = [number, number, number];

export interface BiomeHudInfo {
  id: BiomeId;
  icon: string;
  label: string;
  region: string;
  landmarkName: string;
  landmarkTagline: string;
  localProgress: number;
}

export const BIOME_INFO: Record<
  BiomeId,
  {
    label: string;
    icon: string;
    region: string;
    landmarkName: string;
    landmarkTagline: string;
  }
> = Object.fromEntries(
  CONTINENT_ORDER.map((id) => {
    const c = CONTINENTS[id].config;
    return [
      id,
      {
        label: c.name,
        icon: c.icon,
        region: c.region,
        landmarkName: c.landmarkName,
        landmarkTagline: c.landmarkTagline,
      },
    ];
  })
) as Record<
  BiomeId,
  {
    label: string;
    icon: string;
    region: string;
    landmarkName: string;
    landmarkTagline: string;
  }
>;

const FIRST_LOOP: BiomeId[] = [...CONTINENT_ORDER];
/* km per continent segment. At ~0.12–0.20 km/s, ~7.5 km ≈ 38–60 s of travel. */
const SEG_KM = 7.5;
const FADE_KM = 0.85;

function hashInt(n: number, seed: number): number {
  let h = Math.imul(n | 0, 0x27d4eb2d) ^ Math.imul(seed | 0, 0x165667b1);
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
const smooth = (v: number) => {
  const t = clamp(v, 0, 1);
  return t * t * (3 - 2 * t);
};
const mixc = (a: RGB, b: RGB, t: number): RGB => [
  a[0] + (b[0] - a[0]) * t,
  a[1] + (b[1] - a[1]) * t,
  a[2] + (b[2] - a[2]) * t,
];

/* ----------------------------- run state ------------------------------- */
let runSeed = (Math.random() * 1e9) | 0;
let lastKm = 0;
let manualShift = 0; // km offset added by B hotkey / HUD click
let locked: BiomeId | null = null;
let lastWall = 0;
let urlChecked = false;

function readLockFromUrl() {
  try {
    const q = new URLSearchParams(location.search).get("biome") as BiomeId | null;
    if (q && q in CONTINENTS) locked = q;
  } catch {
    /* ignore */
  }
}

function loopOrder(loop: number): BiomeId[] {
  if (loop <= 0) return FIRST_LOOP;
  const arr = FIRST_LOOP.slice();
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(hashInt(i * 31 + loop * 7, runSeed + loop) * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  const prevLast = loopOrder(loop - 1)[arr.length - 1];
  if (arr[0] === prevLast) {
    [arr[0], arr[1]] = [arr[1], arr[0]];
  }
  return arr;
}

interface Blend {
  from: BiomeId;
  to: BiomeId;
  k: number;
  weights: Record<BiomeId, number>;
  loop: number;
  seg: number;
  localProgress: number;
}

function makeEmptyWeights(): Record<BiomeId, number> {
  return {
    europe: 0,
    asia: 0,
    africa: 0,
    north_america: 0,
    south_america: 0,
    oceania: 0,
    antarctica: 0,
  };
}

function computeBlend(km: number): Blend {
  const weights = makeEmptyWeights();
  if (locked) {
    weights[locked] = 1;
    const progress = ((performance.now() / 1000) * 0.04) % 1;
    return {
      from: locked,
      to: locked,
      k: 0,
      weights,
      loop: 0,
      seg: FIRST_LOOP.indexOf(locked),
      localProgress: 0.36 + (progress - 0.5) * 0.28,
    };
  }
  const d = Math.max(0, km) + manualShift;
  const count = FIRST_LOOP.length;
  const loopLen = SEG_KM * count;
  const loop = Math.floor(d / loopLen);
  const within = d - loop * loopLen;
  const seg = Math.min(count - 1, Math.floor(within / SEG_KM));
  const local = within - seg * SEG_KM;
  const order = loopOrder(loop);
  const from = order[seg];
  let to = from;
  let k = 0;
  if (local > SEG_KM - FADE_KM) {
    k = smooth((local - (SEG_KM - FADE_KM)) / FADE_KM);
    to = seg < count - 1 ? order[seg + 1] : loopOrder(loop + 1)[0];
  }
  weights[from] += 1 - k;
  weights[to] += k;
  return {
    from,
    to,
    k,
    weights,
    loop,
    seg,
    localProgress: clamp(local / SEG_KM, 0, 1),
  };
}

function tickState(distanceKm: number, running: boolean) {
  if (!urlChecked) {
    urlChecked = true;
    readLockFromUrl();
  }
  if (distanceKm + 0.25 < lastKm) {
    runSeed = (Math.random() * 1e9) | 0;
    manualShift = 0;
  }
  lastKm = distanceKm;
  const now = performance.now() / 1000;
  const dt = lastWall ? Math.min(0.1, now - lastWall) : 0;
  lastWall = now;
  /* title screen: gently drift through all 7 continents */
  if (!locked && distanceKm === 0 && !running) {
    manualShift += dt * 0.22;
  }
}

let lastBlend: Blend | null = null;

/** Skip ahead to the next continent, placing its monumental 3D landmark in clear view. */
export function cycleBiome(): void {
  if (locked) {
    const i = FIRST_LOOP.indexOf(locked);
    locked = FIRST_LOOP[(i + 1) % FIRST_LOOP.length];
    return;
  }
  const d = Math.max(0, lastKm) + manualShift;
  const next = (Math.floor(d / SEG_KM) + 1) * SEG_KM + SEG_KM * 0.36;
  manualShift += Math.max(0.05, next - d);
}

export function getBiomeHud(): BiomeHudInfo {
  const b = computeBlend(lastKm);
  const id = b.k > 0.5 ? b.to : b.from;
  const info = BIOME_INFO[id];
  return {
    id,
    icon: info.icon,
    label: info.label,
    region: info.region,
    landmarkName: info.landmarkName,
    landmarkTagline: info.landmarkTagline,
    localProgress: b.localProgress,
  };
}

function biomeSeed(b: Blend, id: BiomeId): number {
  return (runSeed + b.loop * 7919 + FIRST_LOOP.indexOf(id) * 131) | 0;
}

/** Combined viaduct-bridge weight across continents with bridges (e.g. North America). */
export function bridgeWeight(): number {
  const b = lastBlend ?? computeBlend(lastKm);
  let total = 0;
  for (const id of FIRST_LOOP) {
    if (CONTINENTS[id].config.hasViaductBridge) total += b.weights[id];
  }
  return clamp(total, 0, 1);
}

export interface Biome3DState {
  id: BiomeId;
  from: BiomeId;
  to: BiomeId;
  k: number;
  localProgress: number;
  landmarkName: string;
  hasViaductBridge: boolean;
  auroraBase: number;
  starsVisible: boolean;
  weights: Record<BiomeId, number>;
  top: RGB;
  mid: RGB;
  horizon: RGB;
  haze: RGB;
  ground: [RGB, RGB, RGB];
  seed: number;
}

/** Synchronize continent state for Three.js World3D and return blended atmosphere palettes. */
export function syncBiome3D(distanceKm: number, running: boolean): Biome3DState {
  tickState(distanceKm, running);
  const b = computeBlend(distanceKm);
  lastBlend = b;
  const id = b.k > 0.5 ? b.to : b.from;
  const cf = CONTINENTS[b.from].config;
  const ct = CONTINENTS[b.to].config;
  const active = CONTINENTS[id].config;
  const t = b.k;

  let viaduct = 0;
  let auroraBase = 0;
  for (const cid of FIRST_LOOP) {
    const cfg = CONTINENTS[cid].config;
    if (cfg.hasViaductBridge) viaduct += b.weights[cid];
    auroraBase += cfg.auroraBase * b.weights[cid];
  }

  return {
    id,
    from: b.from,
    to: b.to,
    k: t,
    localProgress: b.localProgress,
    landmarkName: active.landmarkName,
    hasViaductBridge: viaduct > 0.45,
    auroraBase,
    starsVisible: active.starsVisible,
    weights: { ...b.weights },
    top: mixc(cf.sky.top, ct.sky.top, t),
    mid: mixc(cf.sky.mid, ct.sky.mid, t),
    horizon: mixc(cf.sky.horizon, ct.sky.horizon, t),
    haze: mixc(cf.sky.haze, ct.sky.haze, t),
    ground: [
      mixc(cf.sky.ground[0], ct.sky.ground[0], t),
      mixc(cf.sky.ground[1], ct.sky.ground[1], t),
      mixc(cf.sky.ground[2], ct.sky.ground[2], t),
    ],
    seed: biomeSeed(b, id),
  };
}
