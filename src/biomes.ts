/* =====================================================================
   The Last Meridian — dynamic procedural biome scenery engine
   ---------------------------------------------------------------------
   Five scrolling biomes, generated on the fly from seeded noise:
     valley   Frozen Pine Valley
     mountain Glacial Mountain Pass
     bridge   Abyssal Steel Bridge
     ruins    Ruined Industrial City
     aurora   Aurora Ice Shelf
   Hybrid parallax: optional pre-rendered far-horizon panoramas
   (./assets/biomes/<id>-far.png) sit behind rich live procedural layers.
   If a panorama is missing, the pure procedural far layer is used.
   ===================================================================== */

export type BiomeId = "valley" | "mountain" | "bridge" | "ruins" | "aurora";
type RGB = [number, number, number];

export const BIOME_INFO: Record<BiomeId, { label: string; icon: string }> = {
  valley:   { label: "Frozen Pine Valley",     icon: "🌲" },
  mountain: { label: "Glacial Mountain Pass",  icon: "⛰️" },
  bridge:   { label: "Abyssal Steel Bridge",   icon: "🌉" },
  ruins:    { label: "Ruined Industrial City", icon: "🏚️" },
  aurora:   { label: "Aurora Ice Shelf",       icon: "🌌" },
};

const FIRST_LOOP: BiomeId[] = ["valley", "mountain", "bridge", "ruins", "aurora"];
/* km per biome. Train pace is ~0.12–0.2 km/s, so ~6 km ≈ 35–45 s of travel. */
const SEG_KM = 6;
const FADE_KM = 0.75;

export interface BiomeEnv {
  W: number; H: number;
  distPx: number;      // world scroll in px (train moves right, scenery slides left)
  distanceKm: number;  // game distance
  t: number;           // seconds
  groundY: number;     // track bed line (H*0.80)
  weather: string;
  running: boolean;    // simulation advancing (started && !paused && !over)
}

/* ------------------------- deterministic noise ------------------------- */
function hashInt(n: number, seed: number): number {
  let h = Math.imul(n | 0, 0x27d4eb2d) ^ Math.imul(seed | 0, 0x165667b1);
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}
function vnoise(x: number, seed: number): number {
  const i = Math.floor(x), f = x - i;
  const u = f * f * (3 - 2 * f);
  return hashInt(i, seed) * (1 - u) + hashInt(i + 1, seed) * u;
}
function fbm(x: number, seed: number, oct = 4): number {
  let a = 0, amp = 0.5, f = 1, norm = 0;
  for (let o = 0; o < oct; o++) { a += amp * vnoise(x * f, seed + o * 101); norm += amp; amp *= 0.5; f *= 2.07; }
  return a / norm;
}
/* ridged noise → sharp alpine peaks, 0..1 */
function ridged(x: number, seed: number, oct = 4): number {
  let a = 0, amp = 0.5, f = 1, norm = 0;
  for (let o = 0; o < oct; o++) {
    const v = 1 - Math.abs(vnoise(x * f, seed + o * 57) * 2 - 1);
    a += amp * v * v; norm += amp; amp *= 0.52; f *= 2.13;
  }
  return a / norm;
}
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
const smooth = (v: number) => { v = clamp(v, 0, 1); return v * v * (3 - 2 * v); };
const rgba = (c: RGB, a: number) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
const mixc = (a: RGB, b: RGB, t: number): RGB => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

/* ------------------------- far-horizon panoramas ------------------------ */
const farImages: Partial<Record<BiomeId, HTMLImageElement>> = {};
let farRequested = false;
function requestFarImages() {
  if (farRequested || typeof Image === "undefined") return;
  farRequested = true;
  (Object.keys(BIOME_INFO) as BiomeId[]).forEach(id => {
    const img = new Image();
    img.decoding = "async";
    img.onerror = () => { /* panorama not shipped yet → procedural fallback */ };
    img.src = `./assets/biomes/${id}-far.png`;
    farImages[id] = img;
  });
}
function farReady(id: BiomeId): HTMLImageElement | null {
  const img = farImages[id];
  return img && img.complete && img.naturalWidth > 0 ? img : null;
}

/* ----------------------------- run state ------------------------------- */
let runSeed = (Math.random() * 1e9) | 0;
let lastKm = 0;
let manualShift = 0;        // km added by the B hotkey / clicking the pill
let locked: BiomeId | null = null;
let lastWall = 0;
let hudLabel = "";

function readLockFromUrl() {
  try {
    const q = new URLSearchParams(location.search).get("biome") as BiomeId | null;
    if (q && q in BIOME_INFO) locked = q;
  } catch { /* ignore */ }
}
let urlChecked = false;

function loopOrder(loop: number): BiomeId[] {
  if (loop <= 0) return FIRST_LOOP;
  const arr = FIRST_LOOP.slice();
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(hashInt(i * 31 + loop * 7, runSeed + loop) * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  const prevLast = loopOrder(loop - 1)[4];
  if (arr[0] === prevLast) { [arr[0], arr[1]] = [arr[1], arr[0]]; }
  return arr;
}

interface Blend { from: BiomeId; to: BiomeId; k: number; weights: Record<BiomeId, number>; loop: number; seg: number; }

function computeBlend(km: number): Blend {
  const weights = { valley: 0, mountain: 0, bridge: 0, ruins: 0, aurora: 0 } as Record<BiomeId, number>;
  if (locked) { weights[locked] = 1; return { from: locked, to: locked, k: 0, weights, loop: 0, seg: 0 }; }
  const d = Math.max(0, km) + manualShift;
  const loopLen = SEG_KM * 5;
  const loop = Math.floor(d / loopLen);
  const within = d - loop * loopLen;
  const seg = Math.min(4, Math.floor(within / SEG_KM));
  const local = within - seg * SEG_KM;
  const order = loopOrder(loop);
  const from = order[seg];
  let to = from, k = 0;
  if (local > SEG_KM - FADE_KM) {
    k = smooth((local - (SEG_KM - FADE_KM)) / FADE_KM);
    to = seg < 4 ? order[seg + 1] : loopOrder(loop + 1)[0];
  }
  weights[from] += 1 - k;
  weights[to] += k;
  return { from, to, k, weights, loop, seg };
}

function tickState(env: BiomeEnv) {
  if (!urlChecked) { urlChecked = true; readLockFromUrl(); }
  if (env.distanceKm + 0.25 < lastKm) { // restart → new run, fresh seeds
    runSeed = (Math.random() * 1e9) | 0;
    manualShift = 0;
  }
  lastKm = env.distanceKm;
  const now = performance.now() / 1000;
  const dt = lastWall ? Math.min(0.1, now - lastWall) : 0;
  lastWall = now;
  /* title screen: slowly drift through the biomes so the menu shows variety */
  if (!locked && env.distanceKm === 0 && !env.running) manualShift += dt * 0.16;
}

/** Skip ahead to the next biome (debug / click on the HUD pill). */
export function cycleBiome(): void {
  if (locked) {
    const order = FIRST_LOOP; const i = order.indexOf(locked);
    locked = order[(i + 1) % order.length];
    return;
  }
  const d = Math.max(0, lastKm) + manualShift;
  const next = (Math.floor(d / SEG_KM) + 1) * SEG_KM + 0.01; // land just inside the next biome
  manualShift += Math.max(0.05, next - d);
}

export function getBiomeHud(): { icon: string; label: string; id: BiomeId } {
  const b = computeBlend(lastKm);
  const id = b.k > 0.5 ? b.to : b.from;
  hudLabel = BIOME_INFO[id].label;
  return { icon: BIOME_INFO[id].icon, label: hudLabel, id };
}

function biomeSeed(b: Blend, id: BiomeId): number {
  return (runSeed + b.loop * 7919 + FIRST_LOOP.indexOf(id) * 131) | 0;
}

/* ----------------------------- sky palettes ----------------------------- */
interface Sky { top: RGB; mid: RGB; horizon: RGB; haze: RGB; ground: [RGB, RGB, RGB]; }
const SKY: Record<BiomeId, Sky> = {
  valley:   { top: [22, 26, 52],  mid: [86, 62, 92],   horizon: [236, 142, 92],  haze: [214, 150, 130], ground: [[168, 160, 170], [120, 112, 126], [70, 66, 80]] },
  mountain: { top: [10, 20, 36],  mid: [38, 62, 86],   horizon: [122, 150, 170], haze: [150, 176, 194], ground: [[176, 192, 202], [128, 146, 158], [74, 88, 100]] },
  bridge:   { top: [14, 20, 30],  mid: [40, 54, 68],   horizon: [96, 112, 124],  haze: [120, 136, 148], ground: [[60, 68, 76], [36, 42, 50], [16, 20, 26]] },
  ruins:    { top: [34, 34, 38],  mid: [78, 74, 72],   horizon: [138, 126, 112], haze: [140, 130, 120], ground: [[120, 118, 116], [90, 88, 86], [52, 50, 50]] },
  aurora:   { top: [2, 4, 14],    mid: [6, 12, 30],    horizon: [18, 36, 58],    haze: [40, 70, 96],    ground: [[150, 176, 196], [96, 124, 150], [44, 64, 88]] },
};

function drawSky(ctx: CanvasRenderingContext2D, id: BiomeId, e: BiomeEnv) {
  const s = SKY[id];
  const g = ctx.createLinearGradient(0, 0, 0, e.H);
  g.addColorStop(0, rgba(s.top, 1));
  g.addColorStop(0.42, rgba(s.mid, 1));
  g.addColorStop(0.74, rgba(s.horizon, 1));
  g.addColorStop(1, rgba(mixc(s.horizon, s.ground[1], 0.5), 1));
  ctx.fillStyle = g; ctx.fillRect(0, 0, e.W, e.H);
}

function drawStars(ctx: CanvasRenderingContext2D, e: BiomeEnv, n: number, alpha: number, seed: number) {
  for (let i = 0; i < n; i++) {
    const x = hashInt(i, seed) * e.W;
    const y = hashInt(i, seed + 9) * e.H * 0.55;
    const tw = 0.35 + 0.65 * Math.abs(Math.sin(e.t * (0.4 + hashInt(i, seed + 3)) + i));
    ctx.fillStyle = `rgba(232,240,250,${alpha * tw})`;
    const sz = hashInt(i, seed + 5) > 0.9 ? 2 : 1.2;
    ctx.fillRect(x, y, sz, sz);
  }
}

function drawMoon(ctx: CanvasRenderingContext2D, e: BiomeEnv, alpha: number, tint: RGB) {
  const mx = e.W * 0.84, my = e.H * 0.15;
  ctx.fillStyle = rgba(tint, 0.1 * alpha); ctx.beginPath(); ctx.arc(mx, my, 52, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = rgba(tint, 0.92 * alpha); ctx.beginPath(); ctx.arc(mx, my, 22, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = rgba(SKY.mountain.top, 0.5 * alpha); ctx.beginPath(); ctx.arc(mx + 11, my - 5, 18, 0, Math.PI * 2); ctx.fill();
}

/* Draw a pre-rendered far panorama tiled seamlessly, slow parallax. */
function drawFarPanorama(ctx: CanvasRenderingContext2D, id: BiomeId, e: BiomeEnv, par: number): boolean {
  const img = farReady(id);
  if (!img) return false;
  const horizon = e.groundY;
  /* panoramas are full scenes (sky + horizon + foreground); fit them so their own
     horizon sits near the track line and the painted sky fills the band above the roofs */
  const h = horizon * 1.02;
  const w = h * (img.naturalWidth / img.naturalHeight);
  if (!(w > 1)) return false;
  /* start at the very top of the canvas so the painted sky has no hard cutoff line */
  const y = 0;
  const drawH = Math.max(h, horizon * 1.02);
  const off = ((e.distPx * par) % w + w) % w;
  ctx.save();
  ctx.globalAlpha *= 0.72;
  for (let x = -off; x < e.W; x += w) ctx.drawImage(img, x, y, w + 0.5, drawH);
  ctx.restore();
  /* atmospheric haze so the train and foreground silhouettes stay crisp */
  const hz = ctx.createLinearGradient(0, y + h * 0.45, 0, horizon + e.H * 0.04);
  const c = SKY[id].haze;
  hz.addColorStop(0, rgba(c, 0));
  hz.addColorStop(1, rgba(c, 0.55));
  ctx.fillStyle = hz; ctx.fillRect(0, y + h * 0.45, e.W, horizon + e.H * 0.04 - (y + h * 0.45));
  return true;
}

/* Fill a silhouette from a height function. */
function silhouette(ctx: CanvasRenderingContext2D, e: BiomeEnv, step: number, fn: (x: number) => number,
  fill: string | CanvasGradient, bottom = e.H) {
  ctx.fillStyle = fill;
  ctx.beginPath(); ctx.moveTo(0, bottom);
  for (let x = 0; x <= e.W + step; x += step) ctx.lineTo(x, fn(Math.min(x, e.W)));
  ctx.lineTo(e.W, bottom); ctx.closePath(); ctx.fill();
}

/* ------------------------------- MOUNTAIN ------------------------------- */
function paintMountain(ctx: CanvasRenderingContext2D, e: BiomeEnv, seed: number) {
  drawSky(ctx, "mountain", e);
  const gy = e.groundY;
  const pano = drawFarPanorama(ctx, "mountain", e, 0.06);
  drawStars(ctx, e, 50, 0.35, seed);
  drawMoon(ctx, e, 0.8, [226, 236, 244]);

  const peaks = (par: number, base: number, amp: number, freq: number, col: RGB, snowCol: RGB, sd: number, alpha: number) => {
    const ys: number[] = [];
    const step = 6;
    for (let x = 0; x <= e.W + step; x += step) {
      const wx = (x + e.distPx * par) * freq;
      const r = ridged(wx, sd, 4);
      const big = 0.55 + 0.45 * fbm(wx * 0.23, sd + 400, 2); // massif grouping
      ys.push(base - amp * (0.12 + 0.88 * r) * big);
    }
    ctx.globalAlpha *= 1;
    ctx.fillStyle = rgba(col, alpha);
    ctx.beginPath(); ctx.moveTo(0, e.H);
    for (let i = 0; i < ys.length; i++) ctx.lineTo(i * step, ys[i]);
    ctx.lineTo(e.W, e.H); ctx.closePath(); ctx.fill();
    /* snow caps on the upper slopes */
    ctx.fillStyle = rgba(snowCol, alpha * 0.85);
    ctx.beginPath();
    for (let i = 0; i < ys.length; i++) {
      const snowLine = base - amp * 0.52 - fbm((i * step + e.distPx * par) * 0.01, sd + 77, 2) * amp * 0.12;
      const y = Math.min(ys[i] + amp * 0.30 * (0.6 + 0.4 * hashInt(i, sd)), snowLine);
      i === 0 ? ctx.moveTo(0, ys[i]) : ctx.lineTo(i * step, ys[i]);
      void y;
    }
    for (let i = ys.length - 1; i >= 0; i--) {
      const x = i * step;
      const jag = (hashInt(i + Math.floor(e.distPx * par / step), sd + 5) - 0.5) * amp * 0.08;
      const snowLine = base - amp * 0.42 + jag;
      ctx.lineTo(x, Math.max(ys[i], Math.min(snowLine, ys[i] + amp * 0.34)));
    }
    ctx.closePath(); ctx.fill();
  };

  if (!pano) peaks(0.05, gy - e.H * 0.10, e.H * 0.50, 0.0016, [96, 120, 142], [214, 228, 238], seed + 1, 0.75);
  peaks(0.11, gy - e.H * 0.05, e.H * 0.42, 0.0024, [62, 84, 106], [196, 214, 228], seed + 2, 1);
  /* avalanche mist: occasional drifting cloud at the foot of the mid peaks */
  const avPeriod = 26;
  const avPhase = ((e.t + seed % 13) % avPeriod) / avPeriod;
  if (avPhase < 0.35) {
    const a = Math.sin((avPhase / 0.35) * Math.PI);
    const ax = ((seed * 37) % Math.max(1, e.W)) * 0.8 + e.W * 0.1 - e.distPx * 0.11 % e.W;
    const ay = gy - e.H * 0.12;
    const g = ctx.createRadialGradient(ax, ay, 4, ax, ay, e.W * 0.12);
    g.addColorStop(0, `rgba(226,236,244,${0.42 * a})`); g.addColorStop(1, "rgba(226,236,244,0)");
    ctx.fillStyle = g; ctx.fillRect(ax - e.W * 0.13, ay - e.H * 0.1, e.W * 0.26, e.H * 0.2);
  }
  peaks(0.22, gy + e.H * 0.01, e.H * 0.28, 0.0036, [34, 48, 64], [170, 192, 208], seed + 3, 1);

  /* glaciers: pale blue tongues sliding down between near ridges */
  const gSpacing = 520;
  const gTotal = gSpacing * 6;
  for (let i = 0; i < 6; i++) {
    const x = (((i * gSpacing - e.distPx * 0.22 + hashInt(i, seed + 8) * 200) % gTotal) + gTotal) % gTotal - 160;
    const gw = 90 + hashInt(i, seed + 9) * 90;
    const top = gy - e.H * (0.12 + hashInt(i, seed + 10) * 0.08);
    const g = ctx.createLinearGradient(0, top, 0, gy + 4);
    g.addColorStop(0, "rgba(176,214,232,0.75)"); g.addColorStop(1, "rgba(120,168,196,0.55)");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.moveTo(x + gw * 0.35, top); ctx.lineTo(x + gw * 0.62, top);
    ctx.lineTo(x + gw, gy + 4); ctx.lineTo(x, gy + 4); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "rgba(70,110,140,0.35)"; ctx.lineWidth = 1;
    for (let k = 1; k < 4; k++) { const yy = top + (gy - top) * k / 4; ctx.beginPath(); ctx.moveTo(x + gw * 0.2, yy); ctx.quadraticCurveTo(x + gw * 0.5, yy + 5, x + gw * 0.8, yy); ctx.stroke(); }
  }

  /* wind-carved snow ridges just behind the track */
  silhouette(ctx, e, 8, x => gy - 6 - fbm((x + e.distPx * 0.5) * 0.004, seed + 21, 3) * e.H * 0.06
    - Math.abs(Math.sin((x + e.distPx * 0.5) * 0.02)) * 4, "rgba(150,172,188,0.9)");

  /* heavy drifting snow squalls */
  ctx.strokeStyle = "rgba(232,240,246,0.28)"; ctx.lineWidth = 1.2;
  for (let i = 0; i < 40; i++) {
    const sp = 260 + (i % 5) * 60;
    const sx = (((i * 211 - e.distPx * 0.7 - e.t * sp) % (e.W + 120)) + e.W + 120) % (e.W + 120) - 60;
    const sy = (i * 97 + e.t * 60) % (gy + 20);
    const band = 0.5 + 0.5 * Math.sin(e.t * 0.3 + i);
    ctx.globalAlpha = 0.4 + 0.6 * band;
    ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(sx - 26, sy + 7); ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

/* -------------------------------- VALLEY -------------------------------- */
function drawPine(ctx: CanvasRenderingContext2D, x: number, base: number, h: number, w: number, col: string, snow: string) {
  ctx.fillStyle = col;
  ctx.fillRect(x - w * 0.06, base - h * 0.12, w * 0.12, h * 0.12);
  ctx.beginPath();
  const tiers = 4;
  for (let k = 0; k < tiers; k++) {
    const ty = base - h * 0.1 - (h * 0.9) * (k / tiers);
    const tw = w * (1 - k / (tiers + 0.6));
    const tip = ty - (h * 0.9) / tiers - h * 0.08;
    ctx.moveTo(x - tw / 2, ty); ctx.lineTo(x, tip); ctx.lineTo(x + tw / 2, ty);
    ctx.lineTo(x + tw * 0.3, ty - h * 0.02); ctx.lineTo(x, tip); ctx.lineTo(x - tw * 0.3, ty - h * 0.02);
  }
  ctx.fill();
  ctx.fillStyle = snow;
  ctx.beginPath(); ctx.moveTo(x - w * 0.16, base - h * 0.78); ctx.lineTo(x, base - h * 1.0); ctx.lineTo(x + w * 0.16, base - h * 0.78);
  ctx.lineTo(x + w * 0.08, base - h * 0.80); ctx.lineTo(x, base - h * 0.9); ctx.lineTo(x - w * 0.08, base - h * 0.80);
  ctx.closePath(); ctx.fill();
}

function paintValley(ctx: CanvasRenderingContext2D, e: BiomeEnv, seed: number) {
  drawSky(ctx, "valley", e);
  const pano = drawFarPanorama(ctx, "valley", e, 0.06);
  drawStars(ctx, e, 40, 0.3, seed);
  /* alpenglow sun low on the horizon */
  const sx = e.W * 0.3, sy = e.groundY - e.H * 0.08;
  const sg = ctx.createRadialGradient(sx, sy, 4, sx, sy, e.H * 0.32);
  sg.addColorStop(0, "rgba(255,206,140,0.55)"); sg.addColorStop(1, "rgba(255,170,110,0)");
  ctx.fillStyle = sg; ctx.fillRect(0, 0, e.W, e.groundY + 10);
  const gy = e.groundY;

  /* sweeping valley walls framing the horizon */
  if (!pano) {
    silhouette(ctx, e, 10, x => {
      const wx = x + e.distPx * 0.05;
      return gy - e.H * 0.16 - ridged(wx * 0.0012, seed + 1, 3) * e.H * 0.34;
    }, "rgba(92,74,104,0.85)");
  }
  const wallCol: RGB = [70, 54, 84];
  silhouette(ctx, e, 10, x => {
    const wx = x + e.distPx * 0.10;
    const dip = 0.5 + 0.5 * Math.sin(wx * 0.0009 + seed); // valley opens and closes
    return gy - e.H * (0.10 + 0.05 * dip) - ridged(wx * 0.0018, seed + 2, 4) * e.H * (0.20 + 0.14 * dip);
  }, rgba(wallCol, 1));
  /* snow dusting on the wall tops */
  ctx.fillStyle = "rgba(236,214,210,0.28)";
  for (let x = 0; x <= e.W; x += 14) {
    const wx = x + e.distPx * 0.10;
    const dip = 0.5 + 0.5 * Math.sin(wx * 0.0009 + seed);
    const y = gy - e.H * (0.10 + 0.05 * dip) - ridged(wx * 0.0018, seed + 2, 4) * e.H * (0.20 + 0.14 * dip);
    if (ridged(wx * 0.0018, seed + 2, 4) > 0.55) ctx.fillRect(x - 4, y, 9, 3);
  }

  const forest = (par: number, base: number, scale: number, col: string, snow: string, spacing: number, sd: number) => {
    const slope = (x: number) => base - fbm((x + e.distPx * par) * 0.0022, sd, 3) * e.H * 0.10 * scale;
    silhouette(ctx, e, 10, x => slope(x), col);
    const total = spacing;
    const first = Math.floor((e.distPx * par - spacing) / total);
    for (let i = first; ; i++) {
      const wxw = i * total + hashInt(i, sd + 3) * spacing * 0.8;
      const x = wxw - e.distPx * par;
      if (x > e.W + spacing) break;
      if (x < -spacing) continue;
      if (hashInt(i, sd + 4) < 0.18) continue; // clearings
      const h = (34 + hashInt(i, sd + 5) * 40) * scale;
      const cluster = 1 + Math.floor(hashInt(i, sd + 6) * 3);
      for (let c = 0; c < cluster; c++) {
        const cx = x + c * h * 0.32;
        const ch = h * (0.75 + hashInt(i * 7 + c, sd + 7) * 0.4);
        drawPine(ctx, cx, slope(cx) + 3, ch, ch * 0.42, col, snow);
      }
    }
  };
  forest(0.18, gy - e.H * 0.07, 0.55, "#3a2e4a", "rgba(230,210,214,0.45)", 46, seed + 11);
  /* low valley fog ribbon */
  const fog = ctx.createLinearGradient(0, gy - e.H * 0.12, 0, gy + 2);
  fog.addColorStop(0, "rgba(236,206,196,0)"); fog.addColorStop(0.6, "rgba(232,200,190,0.42)"); fog.addColorStop(1, "rgba(220,190,186,0.12)");
  ctx.fillStyle = fog; ctx.fillRect(0, gy - e.H * 0.12, e.W, e.H * 0.12 + 2);
  forest(0.34, gy - e.H * 0.01, 0.95, "#221c30", "rgba(226,214,220,0.55)", 70, seed + 12);
  forest(0.55, gy + e.H * 0.015, 1.25, "#14101e", "rgba(220,214,222,0.5)", 120, seed + 13);
}

/* -------------------------------- BRIDGE -------------------------------- */
function paintBridge(ctx: CanvasRenderingContext2D, e: BiomeEnv, seed: number) {
  drawSky(ctx, "bridge", e);
  const gy = e.groundY;
  const pano = drawFarPanorama(ctx, "bridge", e, 0.07);
  drawStars(ctx, e, 30, 0.25, seed);
  if (!pano) {
    silhouette(ctx, e, 10, x => gy - e.H * 0.12 - ridged((x + e.distPx * 0.05) * 0.0015, seed + 1, 4) * e.H * 0.36,
      "rgba(58,72,86,0.9)");
  }
  /* far chasm wall on the other side of the gorge */
  silhouette(ctx, e, 10, x => gy - e.H * 0.04 - ridged((x + e.distPx * 0.12) * 0.0026, seed + 2, 3) * e.H * 0.18,
    "rgba(34,44,56,0.95)");
  /* gorge depth below the deck */
  const gorge = ctx.createLinearGradient(0, gy, 0, e.H);
  gorge.addColorStop(0, "#2a3542"); gorge.addColorStop(0.35, "#161e28"); gorge.addColorStop(1, "#05070b");
  ctx.fillStyle = gorge; ctx.fillRect(0, gy, e.W, e.H - gy);
  /* distant frozen river / mist layers in the abyss */
  for (let k = 0; k < 3; k++) {
    const y = gy + (e.H - gy) * (0.25 + k * 0.25);
    ctx.fillStyle = `rgba(150,170,186,${0.10 - k * 0.025})`;
    ctx.beginPath();
    for (let x = 0; x <= e.W; x += 16) {
      const yy = y + Math.sin((x + e.distPx * (0.08 + k * 0.05)) * 0.006 + e.t * 0.2 + k) * 6;
      x === 0 ? ctx.moveTo(x, yy) : ctx.lineTo(x, yy);
    }
    ctx.lineTo(e.W, e.H); ctx.lineTo(0, e.H); ctx.closePath(); ctx.fill();
  }

  /* suspension towers + main cables + hangers (behind the train) */
  const towerSpan = 760;
  const cableTop = e.H * 0.06;
  const cableSag = gy - e.H * 0.10;
  const offT = ((e.distPx * 0.85) % towerSpan + towerSpan) % towerSpan;
  ctx.strokeStyle = "#1a222b"; ctx.lineWidth = 3;
  ctx.beginPath();
  for (let x = 0; x <= e.W; x += 10) {
    const u = (((x + offT) % towerSpan) + towerSpan) % towerSpan / towerSpan; // 0 at tower
    const y = cableTop + (cableSag - cableTop) * (4 * (u - 0.5) * (u - 0.5));
    x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    if (Math.round(x / 10) % 3 === 0 && y < gy - 30) { ctx.moveTo(x, y); ctx.lineTo(x, gy - 24); ctx.moveTo(x + 10, y); }
  }
  ctx.stroke();
  /* second, parallel cable slightly offset for depth */
  ctx.strokeStyle = "rgba(26,34,43,0.55)"; ctx.lineWidth = 2;
  ctx.beginPath();
  for (let x = 0; x <= e.W; x += 10) {
    const u = (((x + offT) % towerSpan) + towerSpan) % towerSpan / towerSpan;
    const y = cableTop + 10 + (cableSag - cableTop) * (4 * (u - 0.5) * (u - 0.5));
    x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  }
  ctx.stroke();
  for (let tx = -offT - towerSpan; tx < e.W + towerSpan; tx += towerSpan) {
    const tw = 34;
    const g = ctx.createLinearGradient(tx - tw, 0, tx + tw, 0);
    g.addColorStop(0, "#1c242d"); g.addColorStop(0.5, "#3a4652"); g.addColorStop(1, "#161d25");
    ctx.fillStyle = g;
    ctx.fillRect(tx - tw, cableTop - 14, 14, gy - cableTop + 14);
    ctx.fillRect(tx + tw - 14, cableTop - 14, 14, gy - cableTop + 14);
    ctx.fillRect(tx - tw - 6, cableTop - 22, tw * 2 + 12, 10);
    /* X cross bracing */
    ctx.strokeStyle = "#2a343f"; ctx.lineWidth = 4;
    const top = cableTop - 8, bot = gy - e.H * 0.12;
    const segs = 4;
    for (let s = 0; s < segs; s++) {
      const y0 = top + (bot - top) * s / segs, y1 = top + (bot - top) * (s + 1) / segs;
      ctx.beginPath(); ctx.moveTo(tx - tw + 14, y0); ctx.lineTo(tx + tw - 14, y1); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(tx + tw - 14, y0); ctx.lineTo(tx - tw + 14, y1); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(tx - tw, y1); ctx.lineTo(tx + tw, y1); ctx.stroke();
    }
    ctx.fillStyle = "rgba(255,80,60,0.85)";
    if (Math.sin(e.t * 2.2 + tx) > -0.2) { ctx.beginPath(); ctx.arc(tx, cableTop - 26, 3, 0, Math.PI * 2); ctx.fill(); }
  }
}

/* Bridge deck, truss girders and piers under the tracks (drawn over the ground). */
function drawBridgeDeck(ctx: CanvasRenderingContext2D, e: BiomeEnv, seed: number, alpha: number) {
  if (alpha <= 0.01) return;
  const gy = e.groundY;
  ctx.save();
  ctx.globalAlpha *= alpha;
  /* abyss replaces the snow embankment */
  const gorge = ctx.createLinearGradient(0, gy + 10, 0, e.H);
  gorge.addColorStop(0, "#1d2731"); gorge.addColorStop(0.4, "#10161e"); gorge.addColorStop(1, "#04060a");
  ctx.fillStyle = gorge; ctx.fillRect(0, gy + 8, e.W, e.H - gy);

  /* massive piers plunging into the fog */
  const pierSpan = 380;
  const offP = ((e.distPx) % pierSpan + pierSpan) % pierSpan;
  for (let px = -offP - pierSpan; px < e.W + pierSpan; px += pierSpan) {
    const idx = Math.round((px + e.distPx) / pierSpan);
    const pw = 54 + hashInt(idx, seed) * 14;
    const g = ctx.createLinearGradient(px - pw / 2, 0, px + pw / 2, 0);
    g.addColorStop(0, "#2b3138"); g.addColorStop(0.45, "#5a6068"); g.addColorStop(1, "#23282e");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.moveTo(px - pw * 0.42, gy + 50); ctx.lineTo(px + pw * 0.42, gy + 50);
    ctx.lineTo(px + pw * 0.62, e.H + 10); ctx.lineTo(px - pw * 0.62, e.H + 10);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#3a4149"; ctx.fillRect(px - pw * 0.55, gy + 44, pw * 1.1, 10);
    ctx.strokeStyle = "rgba(10,12,16,0.45)"; ctx.lineWidth = 1.2;
    for (let y = gy + 66; y < e.H; y += 22) { ctx.beginPath(); ctx.moveTo(px - pw * 0.6, y); ctx.lineTo(px + pw * 0.6, y); ctx.stroke(); }
    /* ice crust on the pier shoulders */
    ctx.fillStyle = "rgba(210,226,236,0.35)"; ctx.fillRect(px - pw * 0.55, gy + 44, pw * 1.1, 2.5);
  }
  /* mist swallowing the pier bases */
  const mist = ctx.createLinearGradient(0, gy + (e.H - gy) * 0.35, 0, e.H);
  mist.addColorStop(0, "rgba(150,168,182,0)"); mist.addColorStop(1, "rgba(150,168,182,0.38)");
  ctx.fillStyle = mist; ctx.fillRect(0, gy + (e.H - gy) * 0.35, e.W, e.H);

  /* steel deck plate under the rails */
  ctx.fillStyle = "#2a3138"; ctx.fillRect(0, gy + 8, e.W, 10);
  ctx.fillStyle = "#4a545e"; ctx.fillRect(0, gy + 8, e.W, 2);
  /* truss girder band */
  const top = gy + 18, bot = gy + 52;
  ctx.fillStyle = "#1b222a"; ctx.fillRect(0, top, e.W, bot - top);
  ctx.strokeStyle = "#59656f"; ctx.lineWidth = 2.2;
  ctx.beginPath(); ctx.moveTo(0, top + 1); ctx.lineTo(e.W, top + 1); ctx.moveTo(0, bot - 1); ctx.lineTo(e.W, bot - 1); ctx.stroke();
  const bay = 46;
  const offB = ((e.distPx) % (bay * 2) + bay * 2) % (bay * 2);
  ctx.strokeStyle = "#46515b"; ctx.lineWidth = 2.4;
  ctx.beginPath();
  for (let x = -offB - bay * 2; x < e.W + bay * 2; x += bay) {
    ctx.moveTo(x, bot); ctx.lineTo(x + bay, top);
    ctx.moveTo(x + bay, top); ctx.lineTo(x + bay * 2, bot);
    ctx.moveTo(x + bay, top); ctx.lineTo(x + bay, bot);
  }
  ctx.stroke();
  /* rivets */
  ctx.fillStyle = "rgba(150,164,176,0.5)";
  for (let x = -offB - bay * 2; x < e.W + bay; x += bay) { ctx.fillRect(x - 1, top + 3, 2, 2); ctx.fillRect(x - 1, bot - 5, 2, 2); }
  ctx.restore();
}

function drawBridgeForeground(ctx: CanvasRenderingContext2D, e: BiomeEnv, alpha: number) {
  if (alpha <= 0.01) return;
  const gy = e.groundY;
  const span = 520;
  const off = ((e.distPx * 1.18) % span + span) % span;
  const skyBand = e.H * 0.20; // overhead bracing stays in the sky above the carriage roofs
  ctx.save();
  ctx.globalAlpha *= alpha * 0.6;
  /* overhead gantry posts + top lateral bracing, clipped to the sky band */
  ctx.save();
  ctx.beginPath(); ctx.rect(0, 0, e.W, skyBand); ctx.clip();
  for (let x = -off - span; x < e.W + span; x += span) {
    const w = 22;
    const g = ctx.createLinearGradient(x, 0, x + w, 0);
    g.addColorStop(0, "#0c1116"); g.addColorStop(0.5, "#2b343d"); g.addColorStop(1, "#0a0e12");
    ctx.fillStyle = g;
    ctx.fillRect(x, 0, w, skyBand);
    ctx.strokeStyle = "rgba(90,104,116,0.7)"; ctx.lineWidth = 1.5;
    ctx.beginPath();
    for (let y = 0; y < skyBand; y += 34) { ctx.moveTo(x + 2, y); ctx.lineTo(x + w - 2, y + 34); ctx.moveTo(x + w - 2, y); ctx.lineTo(x + 2, y + 34); }
    ctx.stroke();
  }
  ctx.fillStyle = "#0b1015"; ctx.fillRect(0, 0, e.W, 9);
  ctx.strokeStyle = "rgba(80,92,102,0.85)"; ctx.lineWidth = 2;
  const tb = 120, offT = ((e.distPx * 1.18) % (tb * 2) + tb * 2) % (tb * 2);
  ctx.beginPath();
  for (let x = -offT - tb * 2; x < e.W + tb * 2; x += tb) { ctx.moveTo(x, 9); ctx.lineTo(x + tb, 32); ctx.lineTo(x + tb * 2, 9); }
  ctx.stroke();
  ctx.restore();

  /* lower chord glimpsed beneath the deck, under the wheels */
  ctx.save();
  ctx.beginPath(); ctx.rect(0, gy + 54, e.W, e.H - gy); ctx.clip();
  ctx.globalAlpha *= 0.7;
  ctx.strokeStyle = "#0c1116"; ctx.lineWidth = 5;
  const lb = 90, offL = ((e.distPx * 1.1) % (lb * 2) + lb * 2) % (lb * 2);
  ctx.beginPath();
  for (let x = -offL - lb * 2; x < e.W + lb * 2; x += lb) { ctx.moveTo(x, gy + 58); ctx.lineTo(x + lb, e.H * 0.97); ctx.lineTo(x + lb * 2, gy + 58); }
  ctx.stroke();
  ctx.restore();
  ctx.restore();

  /* swirling canyon wind particles */
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.strokeStyle = "rgba(214,228,238,0.35)"; ctx.lineWidth = 1.2;
  for (let i = 0; i < 26; i++) {
    const sp = 200 + (i % 6) * 50;
    const sx = (((i * 173 - e.distPx * 0.9 - e.t * sp) % (e.W + 100)) + e.W + 100) % (e.W + 100) - 50;
    const sy = gy - e.H * 0.3 + ((i * 61) % Math.max(20, e.H * 0.3 + (e.H - gy))) + Math.sin(e.t * 1.3 + i) * 14;
    ctx.beginPath(); ctx.moveTo(sx, sy); ctx.quadraticCurveTo(sx - 14, sy - 6 + Math.sin(e.t + i) * 6, sx - 30, sy + 2); ctx.stroke();
  }
  ctx.restore();
}

/* -------------------------------- RUINS --------------------------------- */
function paintRuins(ctx: CanvasRenderingContext2D, e: BiomeEnv, seed: number) {
  drawSky(ctx, "ruins", e);
  const gy = e.groundY;
  /* pale ash sun */
  ctx.fillStyle = "rgba(214,196,170,0.22)"; ctx.beginPath(); ctx.arc(e.W * 0.7, e.H * 0.24, 34, 0, Math.PI * 2); ctx.fill();
  const pano = drawFarPanorama(ctx, "ruins", e, 0.06);

  const skyline = (par: number, base: number, scale: number, col: string, spacing: number, sd: number, detail: boolean) => {
    const total = spacing;
    const first = Math.floor((e.distPx * par - spacing * 2) / total);
    for (let i = first; ; i++) {
      const x = i * total + hashInt(i, sd) * spacing * 0.5 - e.distPx * par;
      if (x > e.W + spacing) break;
      const kind = hashInt(i, sd + 1);
      const w = (34 + hashInt(i, sd + 2) * 46) * scale;
      const h = (60 + hashInt(i, sd + 3) * 190) * scale;
      if (x + w < -spacing) continue;
      ctx.fillStyle = col;
      if (kind < 0.62) {
        /* shattered brutalist tower with a broken stepped top */
        const lean = (hashInt(i, sd + 4) - 0.5) * 0.06;
        ctx.save(); ctx.translate(x, base); ctx.transform(1, 0, lean, 1, 0, 0);
        ctx.beginPath();
        ctx.moveTo(0, 0); ctx.lineTo(0, -h);
        const steps = 3 + Math.floor(hashInt(i, sd + 5) * 3);
        for (let s = 0; s < steps; s++) {
          const sx0 = (w * s) / steps, sx1 = (w * (s + 1)) / steps;
          const drop = hashInt(i * 13 + s, sd + 6) * h * 0.28;
          ctx.lineTo(sx0, -h + drop); ctx.lineTo(sx1, -h + drop);
        }
        ctx.lineTo(w, 0); ctx.closePath(); ctx.fill();
        if (detail) {
          const cols = Math.max(2, Math.floor(w / 12)), rows = Math.floor(h / 18);
          for (let r = 1; r < rows; r++) for (let c = 0; c < cols; c++) {
            const lit = hashInt(i * 101 + r * 17 + c, sd + 7);
            if (lit > 0.86) { ctx.fillStyle = `rgba(255,176,84,${0.35 + 0.3 * lit})`; }
            else ctx.fillStyle = "rgba(0,0,0,0.28)";
            ctx.fillRect(5 + c * 12, -h * 0.7 + r * 16 - h * 0.2, 5 * scale + 1, 8 * scale + 1);
          }
          /* exposed rebar */
          ctx.strokeStyle = col; ctx.lineWidth = 1.4;
          ctx.beginPath(); ctx.moveTo(w * 0.3, -h); ctx.lineTo(w * 0.32, -h - 12 * scale); ctx.moveTo(w * 0.7, -h * 0.95); ctx.lineTo(w * 0.72, -h * 0.95 - 9 * scale); ctx.stroke();
        }
        ctx.restore();
        if (detail && hashInt(i, sd + 8) > 0.6) {
          /* flickering warning beacon */
          const on = Math.sin(e.t * 3.1 + i * 1.7) > 0.55;
          if (on) {
            const bx = x + w * 0.5, by = base - h - 4;
            const bg = ctx.createRadialGradient(bx, by, 1, bx, by, 16);
            bg.addColorStop(0, "rgba(255,70,50,0.9)"); bg.addColorStop(1, "rgba(255,70,50,0)");
            ctx.fillStyle = bg; ctx.fillRect(bx - 16, by - 16, 32, 32);
          }
        }
      } else if (kind < 0.78) {
        /* frozen smokestack, slightly tapered */
        ctx.beginPath();
        ctx.moveTo(x + w * 0.3, 0); ctx.lineTo(x + w * 0.38, -h * 0.95); ctx.lineTo(x + w * 0.56, -h * 0.95);
        ctx.lineTo(x + w * 0.64, 0); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "rgba(220,226,230,0.35)"; ctx.fillRect(x + w * 0.37, -h * 0.95, w * 0.2, 3 * scale);
        if (detail) { ctx.fillStyle = "rgba(150,40,34,0.55)"; ctx.fillRect(x + w * 0.36, -h * 0.82, w * 0.24, 6 * scale); }
      } else if (kind < 0.9) {
        /* tilted radio mast with guy lines */
        const tilt = (hashInt(i, sd + 9) - 0.5) * 0.35;
        ctx.save(); ctx.translate(x + w * 0.5, base); ctx.rotate(tilt);
        ctx.strokeStyle = col; ctx.lineWidth = 3 * scale;
        ctx.beginPath(); ctx.moveTo(-5 * scale, 0); ctx.lineTo(0, -h * 1.15); ctx.lineTo(5 * scale, 0); ctx.stroke();
        ctx.lineWidth = 1.2 * scale;
        for (let k = 1; k < 6; k++) { const yy = -h * 1.15 * k / 6; const ww = 6 * scale * (1 - k / 7); ctx.beginPath(); ctx.moveTo(-ww, yy); ctx.lineTo(ww, yy - 6); ctx.stroke(); }
        ctx.restore();
        if (detail && Math.sin(e.t * 2.4 + i) > 0.6) { ctx.fillStyle = "rgba(255,70,50,0.9)"; ctx.beginPath(); ctx.arc(x + w * 0.5 - Math.sin(tilt) * h * 1.15, base - Math.cos(tilt) * h * 1.15, 2.5, 0, Math.PI * 2); ctx.fill(); }
      } else {
        /* collapsed highway viaduct */
        const vw = w * 2.4, vh = h * 0.42;
        ctx.fillRect(x, base - vh, vw, 8 * scale);
        for (let p = 0; p < 3; p++) {
          if (p === 1 && hashInt(i, sd + 10) > 0.5) continue; // collapsed span support
          ctx.fillRect(x + vw * (0.12 + p * 0.36), base - vh, 9 * scale, vh);
        }
        ctx.beginPath(); ctx.moveTo(x + vw, base - vh); ctx.lineTo(x + vw + 40 * scale, base - vh * 0.35); ctx.lineTo(x + vw + 40 * scale, base - vh * 0.35 + 8 * scale); ctx.lineTo(x + vw, base - vh + 8 * scale); ctx.closePath(); ctx.fill();
        /* rubble pile */
        ctx.beginPath(); ctx.moveTo(x + vw * 0.35, base); ctx.lineTo(x + vw * 0.5, base - vh * 0.3); ctx.lineTo(x + vw * 0.7, base); ctx.closePath(); ctx.fill();
      }
    }
  };
  if (!pano) skyline(0.08, gy - e.H * 0.08, 0.55, "rgba(86,84,86,0.8)", 120, seed + 1, false);
  skyline(0.16, gy - e.H * 0.04, 0.8, "#4a484a", 150, seed + 2, false);
  /* ash haze between layers */
  const hz = ctx.createLinearGradient(0, gy - e.H * 0.22, 0, gy);
  hz.addColorStop(0, "rgba(150,138,124,0)"); hz.addColorStop(1, "rgba(150,138,124,0.35)");
  ctx.fillStyle = hz; ctx.fillRect(0, gy - e.H * 0.22, e.W, e.H * 0.22);
  skyline(0.32, gy + e.H * 0.01, 1.1, "#26262a", 210, seed + 3, true);
}

/* -------------------------------- AURORA -------------------------------- */
function drawAurora(ctx: CanvasRenderingContext2D, e: BiomeEnv, seed: number) {
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  const curtains: { col: RGB; col2: RGB; y: number; amp: number; ph: number }[] = [
    { col: [40, 230, 150], col2: [30, 120, 200], y: 0.16, amp: 26, ph: 0 },
    { col: [60, 220, 200], col2: [120, 80, 220], y: 0.24, amp: 34, ph: 2.1 },
    { col: [150, 90, 230], col2: [40, 200, 170], y: 0.11, amp: 20, ph: 4.2 },
  ];
  const strip = 7;
  for (let c = 0; c < curtains.length; c++) {
    const cu = curtains[c];
    for (let x = 0; x < e.W; x += strip) {
      const wx = x + e.distPx * 0.03;
      const wob = Math.sin(wx * 0.004 + e.t * 0.35 + cu.ph) * cu.amp
        + Math.sin(wx * 0.011 - e.t * 0.22 + cu.ph * 2) * cu.amp * 0.4
        + (fbm(wx * 0.003 + e.t * 0.03, seed + c * 17, 3) - 0.5) * cu.amp * 1.6;
      const top = e.H * cu.y + wob;
      const len = e.H * (0.16 + 0.12 * fbm(wx * 0.006 - e.t * 0.05, seed + 50 + c, 2));
      const rays = 0.45 + 0.55 * vnoise(wx * 0.035 + e.t * 0.15, seed + 90 + c);
      const a = 0.34 * rays;
      const g = ctx.createLinearGradient(0, top, 0, top + len);
      g.addColorStop(0, rgba(cu.col2, 0));
      g.addColorStop(0.18, rgba(cu.col, a));
      g.addColorStop(0.55, rgba(mixc(cu.col, cu.col2, 0.5), a * 0.45));
      g.addColorStop(1, rgba(cu.col2, 0));
      ctx.fillStyle = g;
      ctx.fillRect(x, top, strip + 0.6, len);
    }
  }
  ctx.restore();
}

function paintAurora(ctx: CanvasRenderingContext2D, e: BiomeEnv, seed: number) {
  drawSky(ctx, "aurora", e);
  const gy = e.groundY;
  const pano = drawFarPanorama(ctx, "aurora", e, 0.06);
  if (pano) { /* dim the painted sky so stars + live aurora curtains read on top */ ctx.fillStyle = "rgba(3,6,18,0.38)"; ctx.fillRect(0, 0, e.W, gy); }
  drawStars(ctx, e, 150, 0.9, seed);
  drawAurora(ctx, e, seed);
  drawMoon(ctx, e, 0.9, [236, 240, 230]);
  if (!pano) {
    silhouette(ctx, e, 10, x => gy - e.H * 0.08 - ridged((x + e.distPx * 0.06) * 0.0014, seed + 1, 3) * e.H * 0.22,
      "rgba(40,62,92,0.9)");
  }
  /* frozen polar sea */
  const sea = ctx.createLinearGradient(0, gy - e.H * 0.10, 0, gy + 4);
  sea.addColorStop(0, "#2a4464"); sea.addColorStop(1, "#6f90aa");
  ctx.fillStyle = sea; ctx.fillRect(0, gy - e.H * 0.10, e.W, e.H * 0.10 + 4);

  /* floating icebergs */
  const bergs = (par: number, base: number, scale: number, col: string, top: string, spacing: number, sd: number) => {
    const first = Math.floor((e.distPx * par - spacing * 2) / spacing);
    for (let i = first; ; i++) {
      const x = i * spacing + hashInt(i, sd) * spacing * 0.7 - e.distPx * par;
      if (x > e.W + spacing) break;
      if (hashInt(i, sd + 1) < 0.3) continue;
      const w = (60 + hashInt(i, sd + 2) * 120) * scale;
      const h = (22 + hashInt(i, sd + 3) * 50) * scale;
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.moveTo(x, base);
      ctx.lineTo(x + w * 0.12, base - h * 0.55);
      ctx.lineTo(x + w * 0.30, base - h * (0.7 + hashInt(i, sd + 4) * 0.3));
      ctx.lineTo(x + w * 0.46, base - h * 0.6);
      ctx.lineTo(x + w * 0.62, base - h);
      ctx.lineTo(x + w * 0.84, base - h * 0.5);
      ctx.lineTo(x + w, base);
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = top;
      ctx.beginPath(); ctx.moveTo(x + w * 0.30, base - h * (0.7 + hashInt(i, sd + 4) * 0.3)); ctx.lineTo(x + w * 0.46, base - h * 0.6);
      ctx.lineTo(x + w * 0.62, base - h); ctx.lineTo(x + w * 0.66, base - h * 0.86); ctx.lineTo(x + w * 0.44, base - h * 0.52); ctx.closePath(); ctx.fill();
    }
  };
  bergs(0.12, gy - e.H * 0.07, 0.7, "#4a6a8c", "rgba(190,230,220,0.45)", 260, seed + 5);
  bergs(0.25, gy - e.H * 0.02, 1.1, "#2c4666", "rgba(170,224,214,0.5)", 420, seed + 6);

  /* jagged glacial seracs near the track */
  const serac = (par: number, base: number, col: string, sd: number) => {
    silhouette(ctx, e, 6, x => {
      const wx = (x + e.distPx * par) * 0.012;
      const blk = hashInt(Math.floor(wx), sd); // blocky serac tops
      return base - 8 - blk * e.H * 0.05 - ridged(wx * 0.3, sd + 1, 2) * e.H * 0.03;
    }, col);
  };
  serac(0.45, gy + 2, "#7fa4be", seed + 7);
  serac(0.7, gy + 8, "#5c829e", seed + 8);

  /* ice-crystal shimmer */
  for (let i = 0; i < 36; i++) {
    const sx = (((i * 149 - e.distPx * 0.5 - e.t * 12) % (e.W + 40)) + e.W + 40) % (e.W + 40) - 20;
    const sy = gy - e.H * 0.25 + ((i * 53) % Math.max(10, e.H * 0.25 + (e.H - gy))) + Math.sin(e.t * 0.8 + i) * 6;
    const tw = Math.max(0, Math.sin(e.t * 2.5 + i * 1.3));
    ctx.fillStyle = `rgba(200,255,240,${0.75 * tw * tw})`;
    const s = 1 + tw * 1.6;
    ctx.fillRect(sx - s, sy, s * 2, 0.9); ctx.fillRect(sx, sy - s, 0.9, s * 2);
  }
}

/* -------------------------------- ground -------------------------------- */
function drawGround(ctx: CanvasRenderingContext2D, id: BiomeId, e: BiomeEnv) {
  const gy = e.groundY;
  const gcol = SKY[id].ground;
  const gg = ctx.createLinearGradient(0, gy, 0, e.H);
  gg.addColorStop(0, rgba(gcol[0], 1)); gg.addColorStop(0.25, rgba(gcol[1], 1)); gg.addColorStop(1, rgba(gcol[2], 1));
  ctx.fillStyle = gg; ctx.fillRect(0, gy, e.W, e.H - gy);
  for (let i = 0; i < 40; i++) {
    const x = (((i * 173 - e.distPx * 0.95) % 4600) + 4600) % 4600 - 120;
    ctx.fillStyle = i % 3 ? "rgba(255,255,255,0.16)" : "rgba(30,36,40,0.25)";
    ctx.fillRect(x, gy + 6 + (i * 31) % Math.max(10, e.H - gy - 14), 26 + (i * 41) % 80, 2);
  }
  if (id === "valley") { /* dusk tint on the snow */
    ctx.fillStyle = "rgba(150,90,110,0.12)"; ctx.fillRect(0, gy, e.W, e.H - gy);
  }
  if (id === "aurora") { /* blue ice sheen */
    ctx.fillStyle = "rgba(90,170,200,0.10)"; ctx.fillRect(0, gy, e.W, e.H - gy);
  }
}

function paintBiome(ctx: CanvasRenderingContext2D, id: BiomeId, e: BiomeEnv, seed: number) {
  switch (id) {
    case "mountain": paintMountain(ctx, e, seed); break;
    case "valley": paintValley(ctx, e, seed); break;
    case "bridge": paintBridge(ctx, e, seed); break;
    case "ruins": paintRuins(ctx, e, seed); break;
    case "aurora": paintAurora(ctx, e, seed); break;
  }
  drawGround(ctx, id, e);
  if (id === "bridge") drawBridgeDeck(ctx, e, seed, 1);
}

/* crossfade scratch buffers */
let bufA: HTMLCanvasElement | null = null;
let bufB: HTMLCanvasElement | null = null;
function scratch(which: 0 | 1, w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] | null {
  let c = which === 0 ? bufA : bufB;
  if (!c) { c = document.createElement("canvas"); if (which === 0) bufA = c; else bufB = c; }
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  const cx = c.getContext("2d");
  return cx ? [c, cx] : null;
}

let lastBlend: Blend | null = null;

/**
 * Draw sky, far panorama, procedural parallax layers and ground/bridge deck.
 * Call where the old static background + ground were drawn (before the tracks).
 */
export function drawBiomeBackground(ctx: CanvasRenderingContext2D, env: BiomeEnv): void {
  requestFarImages();
  tickState(env);
  const b = computeBlend(env.distanceKm);
  lastBlend = b;
  const cv = ctx.canvas;
  if (b.k <= 0.001 || b.from === b.to) {
    ctx.save();
    paintBiome(ctx, b.from, env, biomeSeed(b, b.from));
    ctx.restore();
    return;
  }
  const A = scratch(0, cv.width, cv.height), B = scratch(1, cv.width, cv.height);
  if (!A || !B) { paintBiome(ctx, b.k > 0.5 ? b.to : b.from, env, biomeSeed(b, b.from)); return; }
  const m = ctx.getTransform();
  for (const [pair, id] of [[A, b.from], [B, b.to]] as const) {
    const cx = pair[1];
    cx.setTransform(1, 0, 0, 1, 0, 0);
    cx.clearRect(0, 0, cv.width, cv.height);
    cx.setTransform(m.a, m.b, m.c, m.d, m.e, m.f);
    cx.globalAlpha = 1;
    paintBiome(cx, id, env, biomeSeed(b, id));
  }
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(A[0], 0, 0);
  ctx.globalAlpha = b.k;
  ctx.drawImage(B[0], 0, 0);
  ctx.restore();
}

/** Foreground pass: bridge gantries/overhead bracing + canyon wind. Call after the train. */
export function drawBiomeForeground(ctx: CanvasRenderingContext2D, env: BiomeEnv): void {
  const b = lastBlend ?? computeBlend(env.distanceKm);
  const w = b.weights.bridge;
  if (w > 0.01) drawBridgeForeground(ctx, env, w);
}

/** Current bridge presence 0..1 (for optional callers). */
export function bridgeWeight(): number {
  return (lastBlend ?? computeBlend(lastKm)).weights.bridge;
}

export interface Biome3DState {
  id: BiomeId;
  from: BiomeId;
  to: BiomeId;
  k: number;
  weights: Record<BiomeId, number>;
  top: [number, number, number];
  mid: [number, number, number];
  horizon: [number, number, number];
  haze: [number, number, number];
  ground: [[number, number, number], [number, number, number], [number, number, number]];
  seed: number;
}

/** Synchronize biome state for the Three.js 3D renderer and return blended sky/ground palettes. */
export function syncBiome3D(distanceKm: number, running: boolean): Biome3DState {
  tickState({
    W: 1280,
    H: 800,
    distPx: distanceKm * 900,
    distanceKm,
    t: performance.now() / 1000,
    groundY: 640,
    weather: "snow",
    running,
  });
  const b = computeBlend(distanceKm);
  lastBlend = b;
  const id = b.k > 0.5 ? b.to : b.from;
  const sf = SKY[b.from];
  const st = SKY[b.to];
  const t = b.k;
  return {
    id,
    from: b.from,
    to: b.to,
    k: t,
    weights: { ...b.weights },
    top: mixc(sf.top, st.top, t),
    mid: mixc(sf.mid, st.mid, t),
    horizon: mixc(sf.horizon, st.horizon, t),
    haze: mixc(sf.haze, st.haze, t),
    ground: [
      mixc(sf.ground[0], st.ground[0], t),
      mixc(sf.ground[1], st.ground[1], t),
      mixc(sf.ground[2], st.ground[2], t),
    ],
    seed: biomeSeed(b, id),
  };
}

