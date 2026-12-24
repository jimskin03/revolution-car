import * as THREE from "three";
import type { ContinentModule } from "./types";

const config: ContinentModule["config"] = {
  id: "asia",
  name: "Asia",
  region: "Honshu Pass · Mount Fuji Rim",
  icon: "⛩️",
  landmarkName: "Mount Fuji & Torii Pagoda",
  landmarkTagline:
    "The sacred snow cone watches over a frozen vermilion shrine",
  landmarkAssetId: "landmark_asia",
  landmarkScale: 58,
  landmarkZ: -52,
  hasViaductBridge: false,
  auroraBase: 0.08,
  starsVisible: true,
  sky: {
    top: [16, 22, 54],
    mid: [96, 52, 84],
    horizon: [236, 152, 128],
    haze: [178, 166, 192],
    ground: [
      [214, 220, 232],
      [116, 122, 138],
      [46, 52, 64],
    ],
  },
  baseTempC: [-46, -24],
  weatherWeights: {
    snow: 0.32,
    clear: 0.24,
    coldsnap: 0.18,
    icestorm: 0.14,
    whiteout: 0.12,
  },
  eventSeeds: [
    {
      id: "asia_fuji_fumarole",
      kicker: "Subashiri Ridge · Geothermal Vent",
      title: "Sulfur Steam Beneath the Snow Cone",
      body: "As the train skirts Mount Fuji's basalt apron, thermal vents punch through thirty-foot snowdrifts. Guild scouts spot crystalline melt pools humming beneath yellow frost crusts.",
      choices: [
        {
          label: "Syphon the meltwater & vent heat",
          detail: "Run insulated hoses into the cistern cars despite sulfur corrosion.",
          res: { water: 16, heat: 14, parts: -6, medicine: -4 },
          faction: { guild: 6, commons: 4 },
        },
        {
          label: "Harvest volcanic sulfur for repairs",
          detail: "Collect mineral crusts to patch seals and fuel emergency flares.",
          res: { parts: 12, heat: 4, morale: -4 },
          faction: { directorate: 4, guild: 5, rear: -3 },
        },
        {
          label: "Hold course & protect the intakes",
          detail: "Seal the louvers and keep the boiler clean through the ridge.",
          res: { order: 6, heat: -5, morale: 2 },
          faction: { directorate: 5, independents: 2 },
        },
      ],
    },
    {
      id: "asia_torii_offerings",
      kicker: "Frozen Precinct · Vermilion Gate",
      title: "Casks Beneath the Great Torii",
      body: "Half-buried beneath the snow-capped lintels of a cliffside shrine lie lacquered cedar chests lashed with faded shimenawa rope—left behind by pre-freeze caretakers for travelers who pass this way.",
      choices: [
        {
          label: "Distribute the rice & miso stores fairly",
          detail: "Crack the frozen clay jars across every carriage, tail to engine.",
          res: { food: 18, morale: 10, order: 4 },
          faction: { commons: 8, rear: 7, directorate: -2 },
        },
        {
          label: "Preserve the cedar relics & shrine plaques",
          detail: "Take only sealed rations and hang fresh votive slats in tribute.",
          res: { food: 8, morale: 14, order: 6 },
          faction: { independents: 9, commons: 4 },
        },
        {
          label: "Requisition chest timber & lacquerware",
          detail: "Strip the chests for carriage bracing and stove kindling.",
          res: { parts: 10, heat: 10, morale: -8 },
          faction: { guild: 6, directorate: 4, independents: -7 },
        },
      ],
    },
    {
      id: "asia_pagoda_lanterns",
      kicker: "Five-Tier Spire · Amber Beacon",
      title: "The Unextinguished Pagoda",
      body: "High above the cedar ravine, warm amber shoji windows still glow inside a five-tier wooden pagoda. A hand-built micro-hydro dynamo keeps its bronze spire singing through the gale.",
      choices: [
        {
          label: "Invite the caretakers aboard",
          detail: "Offer bunk space in mid-train in exchange for herbal remedies.",
          res: { medicine: 14, morale: 8, food: -8, water: -4 },
          pop: 6,
          faction: { commons: 6, rear: 5, directorate: -4 },
        },
        {
          label: "Trade parts for the dynamo's copper coils",
          detail: "Barters spare iron bolts to bolster the engine's electrical buses.",
          res: { parts: 16, heat: 8, morale: -4 },
          faction: { guild: 9, independents: -3 },
          condAll: 4,
        },
        {
          label: "Leave lantern oil & march under its light",
          detail: "Use the glowing spire as a bearing marker without slowing down.",
          res: { morale: 10, order: 6, heat: -3 },
          faction: { independents: 7, directorate: 4 },
        },
      ],
    },
    {
      id: "asia_honshu_whiteout",
      kicker: "Honshu Pass · Ash Squall",
      title: "Volcanic Tephra on the Icebound Rails",
      body: "Katabatic winds off Fuji scour dark basalt ash into a horizontal blizzard. Fine abrasive grit coats the switches and freezes hard against the undercarriage pistons.",
      choices: [
        {
          label: "Send rear-car crews out with ice picks",
          detail: "Clear the switchblades manually and reward every volunteer.",
          res: { order: 6, food: -6, morale: -4 },
          condAll: 6,
          faction: { rear: -6, directorate: 6, guild: 3 },
        },
        {
          label: "Bleed boiler steam to melt the grit",
          detail: "Burn reserve thermal pressure to scour the rails from the prow.",
          res: { heat: -14, water: -6, parts: 4 },
          condAll: 4,
          faction: { guild: 5, commons: 4, rear: 4 },
        },
        {
          label: "Creep blind behind the snow-plow horn",
          detail: "Conserve steam and wait out the worst of the gust.",
          res: { heat: -6, morale: -5, parts: -6, order: 3 },
          faction: { independents: 4, commons: -2 },
        },
      ],
    },
  ],
};

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function fujiSlopeRadius(t: number, baseR: number, craterR: number): number {
  return craterR + (baseR - craterR) * Math.pow(1 - t, 1.72);
}

/**
 * Concave Mount Fuji volcanic cone + undulating thick snow-cap crown + crater rim.
 */
function buildMountFuji(mats: {
  basalt: THREE.Material;
  basaltDark: THREE.Material;
  snow: THREE.Material;
}): THREE.Group {
  const g = new THREE.Group();
  const baseR = 0.62;
  const craterR = 0.088;
  const height = 0.94;
  const radialSegs = 48;
  const heightSegs = 24;

  // Build fluted basalt volcanic cone with recessed summit caldera
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  const profileRings = heightSegs + 3; // outer flank + rim crest + crater dip + crater center
  const getRingSample = (ringIdx: number, theta: number) => {
    if (ringIdx <= heightSegs) {
      const t = ringIdx / heightSegs;
      const base = fujiSlopeRadius(t, baseR, craterR);
      const flute =
        (Math.sin(theta * 11 + 0.4) * 0.012 +
          Math.sin(theta * 19 - 0.7) * 0.006 +
          Math.cos(theta * 6 + 1.2) * 0.014) *
        Math.pow(1 - t * 0.65, 1.2) *
        (0.25 + 0.75 * t);
      const hoeiBump =
        Math.exp(-Math.pow(theta - 0.35, 2) / 0.14) *
        Math.exp(-Math.pow(t - 0.42, 2) / 0.022) *
        0.045;
      const r = base + flute + hoeiBump;
      const rimWave =
        t > 0.85
          ? (t - 0.85) / 0.15 *
            (Math.sin(theta * 5 + 0.9) * 0.011 + Math.cos(theta * 3) * 0.009)
          : 0;
      const y = height * t + rimWave;
      return { r, y, v: t * 0.85 };
    }
    if (ringIdx === heightSegs + 1) {
      // Inner lip just inside crater rim
      const r = craterR * 0.76;
      const y = height - 0.012;
      return { r, y, v: 0.92 };
    }
    // Recessed crater floor
    const r = 0.004;
    const y = height - 0.068;
    return { r, y, v: 1.0 };
  };

  for (let ri = 0; ri < profileRings; ri++) {
    for (let si = 0; si <= radialSegs; si++) {
      const u = si / radialSegs;
      const theta = u * Math.PI * 2;
      const { r, y, v } = getRingSample(ri, theta);
      positions.push(Math.cos(theta) * r, y, Math.sin(theta) * r);
      uvs.push(u, v);
    }
  }

  const stride = radialSegs + 1;
  for (let ri = 0; ri < profileRings - 1; ri++) {
    for (let si = 0; si < radialSegs; si++) {
      const a = ri * stride + si;
      const b = a + 1;
      const c = (ri + 1) * stride + si;
      const d = c + 1;
      // Outward winding around Y-axis for theta increasing (+X -> +Z)
      indices.push(a, c, d, a, d, b);
    }
  }

  const coneGeo = new THREE.BufferGeometry();
  coneGeo.setAttribute(
    "position",
    new THREE.Float32BufferAttribute(positions, 3),
  );
  coneGeo.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  coneGeo.setIndex(indices);
  coneGeo.computeVertexNormals();

  const coneMesh = new THREE.Mesh(coneGeo, mats.basalt);
  coneMesh.castShadow = true;
  coneMesh.receiveShadow = true;
  g.add(coneMesh);

  // Dark inner crater shadow bowl disc
  const calderaGeo = new THREE.CylinderGeometry(
    craterR * 0.78,
    craterR * 0.32,
    0.055,
    24,
  );
  const caldera = new THREE.Mesh(calderaGeo, mats.basaltDark);
  caldera.position.y = height - 0.042;
  g.add(caldera);

  // Thick sculpted snow-cap mantle with classic Fuji radial snow tongues
  const snowPos: number[] = [];
  const snowUvs: number[] = [];
  const snowIdx: number[] = [];
  const snowVRings = 14;

  for (let vi = 0; vi <= snowVRings; vi++) {
    const v = vi / snowVRings; // 0 = lower jagged edge, 1 = summit rim wrap
    for (let si = 0; si <= radialSegs; si++) {
      const u = si / radialSegs;
      const theta = u * Math.PI * 2;
      const edgeT =
        0.44 +
        Math.sin(theta * 9 + 0.5) * 0.068 +
        Math.cos(theta * 14 - 0.9) * 0.036 +
        Math.sin(theta * 5 + 1.7) * 0.042;
      const t = edgeT + (1.0 - edgeT) * Math.min(v / 0.92, 1.0);
      const flute =
        (Math.sin(theta * 11 + 0.4) * 0.012 +
          Math.sin(theta * 19 - 0.7) * 0.006 +
          Math.cos(theta * 6 + 1.2) * 0.014) *
        Math.pow(1 - t * 0.65, 1.2) *
        (0.25 + 0.75 * t);
      const hoeiBump =
        Math.exp(-Math.pow(theta - 0.35, 2) / 0.14) *
        Math.exp(-Math.pow(t - 0.42, 2) / 0.022) *
        0.045;
      const rimWave =
        t > 0.85
          ? ((t - 0.85) / 0.15) *
            (Math.sin(theta * 5 + 0.9) * 0.011 + Math.cos(theta * 3) * 0.009)
          : 0;

      if (v <= 0.92) {
        const thick =
          0.0085 + 0.014 * Math.sin((v / 0.92) * Math.PI * 0.88);
        const r = fujiSlopeRadius(t, baseR, craterR) + flute + hoeiBump + thick;
        const y = height * t + rimWave + (v === 0 ? -0.005 : 0.006);
        snowPos.push(Math.cos(theta) * r, y, Math.sin(theta) * r);
      } else {
        // Tuck over crater lip inside rim
        const innerLerp = (v - 0.92) / 0.08;
        const outerR = craterR + 0.009 + flute * 0.3;
        const r = THREE.MathUtils.lerp(outerR, craterR * 0.72, innerLerp);
        const y = height + rimWave + 0.009 - innerLerp * 0.018;
        snowPos.push(Math.cos(theta) * r, y, Math.sin(theta) * r);
      }
      snowUvs.push(u, v);
    }
  }

  for (let vi = 0; vi < snowVRings; vi++) {
    for (let si = 0; si < radialSegs; si++) {
      const a = vi * stride + si;
      const b = a + 1;
      const c = (vi + 1) * stride + si;
      const d = c + 1;
      snowIdx.push(a, c, d, a, d, b);
    }
  }

  const snowGeo = new THREE.BufferGeometry();
  snowGeo.setAttribute(
    "position",
    new THREE.Float32BufferAttribute(snowPos, 3),
  );
  snowGeo.setAttribute("uv", new THREE.Float32BufferAttribute(snowUvs, 2));
  snowGeo.setIndex(snowIdx);
  snowGeo.computeVertexNormals();

  const snowMesh = new THREE.Mesh(snowGeo, mats.snow);
  snowMesh.castShadow = true;
  snowMesh.receiveShadow = true;
  g.add(snowMesh);

  // Broad lower snowdrift skirts flaring gently around Fuji's foot
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2 + 0.3;
    const ridgeGeo = new THREE.ConeGeometry(0.18 + (i % 2) * 0.06, 0.24, 10);
    const ridge = new THREE.Mesh(ridgeGeo, i % 2 === 0 ? mats.basalt : mats.snow);
    const dist = 0.44 + (i % 2) * 0.05;
    ridge.position.set(Math.cos(a) * dist, 0.07, Math.sin(a) * dist);
    ridge.scale.set(1.5, 0.65, 1.1);
    ridge.rotation.y = a;
    ridge.receiveShadow = true;
    g.add(ridge);
  }

  return g;
}

/**
 * Curved Myojin-style beam helper for Torii kasagi/shimaki lintels and snow cap.
 */
function buildCurvedBeam(
  halfSpan: number,
  height: number,
  depth: number,
  archLift: number,
  tipFlare: number,
  segments: number,
  mat: THREE.Material,
): THREE.Mesh {
  const pos: number[] = [];
  const idx: number[] = [];
  const rings: Array<[number, number]> = [];

  for (let i = 0; i <= segments; i++) {
    const s = (i / segments) * 2 - 1; // -1..1
    const absS = Math.abs(s);
    const x = s * halfSpan;
    const extra = absS > 0.72 ? Math.pow((absS - 0.72) / 0.28, 2) * tipFlare : 0;
    const y = archLift * s * s + extra;
    rings.push([x, y]);
  }

  const hh = height * 0.5;
  const hd = depth * 0.5;

  // Cross-section vertices per ring: 0=BL, 1=BR, 2=TR, 3=TL in (Y, Z)
  for (let i = 0; i <= segments; i++) {
    const [x, y] = rings[i];
    const prev = rings[Math.max(0, i - 1)];
    const next = rings[Math.min(segments, i + 1)];
    const tx = next[0] - prev[0];
    const ty = next[1] - prev[1];
    const len = Math.hypot(tx, ty) || 1;
    const nx = -ty / len;
    const ny = tx / len;
    // Slight tapered wing tip
    const s = Math.abs((i / segments) * 2 - 1);
    const taper = 1.0 - 0.14 * s * s;
    const hT = hh * taper;
    const dT = hd * (0.94 + 0.12 * s * s);
    // Corner tilt slightly flares top outward along X
    pos.push(x - nx * hT, y - ny * hT, -dT);
    pos.push(x - nx * hT, y - ny * hT, dT);
    pos.push(x + nx * hT, y + ny * hT, dT);
    pos.push(x + nx * hT, y + ny * hT, -dT);
  }

  for (let i = 0; i < segments; i++) {
    const a = i * 4;
    const b = (i + 1) * 4;
    // bottom face (0,1)
    idx.push(a + 0, a + 1, b + 1, a + 0, b + 1, b + 0);
    // front face +Z (1,2)
    idx.push(a + 1, a + 2, b + 2, a + 1, b + 2, b + 1);
    // top face +Y (2,3)
    idx.push(a + 2, a + 3, b + 3, a + 2, b + 3, b + 2);
    // back face -Z (3,0)
    idx.push(a + 3, a + 0, b + 0, a + 3, b + 0, b + 3);
  }
  // End caps
  idx.push(0, 3, 2, 0, 2, 1);
  const last = segments * 4;
  idx.push(last + 0, last + 1, last + 2, last + 0, last + 2, last + 3);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

/**
 * Great Vermilion Torii Gate with stone bases, curved double lintels, gold tablet, lanterns, and snow cap.
 */
function buildToriiGate(mats: {
  vermilion: THREE.Material;
  lacquer: THREE.Material;
  stone: THREE.Material;
  stoneLight: THREE.Material;
  gold: THREE.Material;
  snow: THREE.Material;
  lanternGlow: THREE.Material;
}): THREE.Group {
  const g = new THREE.Group();

  // Low stepped shrine stone apron
  const pad = new THREE.Mesh(
    new THREE.BoxGeometry(0.42, 0.022, 0.19),
    mats.stone,
  );
  pad.position.y = 0.011;
  pad.receiveShadow = true;
  g.add(pad);

  const padSnow = new THREE.Mesh(
    new THREE.BoxGeometry(0.43, 0.008, 0.2),
    mats.snow,
  );
  padSnow.position.y = 0.023;
  padSnow.receiveShadow = true;
  g.add(padSnow);

  const pillarSpan = 0.118;
  const pillarH = 0.315;
  const batter = 0.052; // inward tilt in radians

  for (const side of [-1, 1] as const) {
    // Stone foundation collar (kamebara)
    const stoneBase = new THREE.Mesh(
      new THREE.CylinderGeometry(0.024, 0.031, 0.068, 12),
      mats.stoneLight,
    );
    stoneBase.position.set(side * pillarSpan, 0.048, 0);
    stoneBase.castShadow = true;
    stoneBase.receiveShadow = true;
    g.add(stoneBase);

    const baseBand = new THREE.Mesh(
      new THREE.CylinderGeometry(0.026, 0.027, 0.014, 12),
      mats.lacquer,
    );
    baseBand.position.set(side * pillarSpan, 0.082, 0);
    g.add(baseBand);

    // Main vermilion pillar (hashira)
    const pillar = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0185, 0.0215, pillarH, 14),
      mats.vermilion,
    );
    pillar.position.set(side * (pillarSpan - 0.008), 0.18 + 0.02, 0);
    pillar.rotation.z = side * batter;
    pillar.castShadow = true;
    pillar.receiveShadow = true;
    g.add(pillar);

    // Black lacquer upper collar (daiwa)
    const daiwa = new THREE.Mesh(
      new THREE.CylinderGeometry(0.022, 0.021, 0.018, 12),
      mats.lacquer,
    );
    daiwa.position.set(side * (pillarSpan - 0.016), 0.34, 0);
    g.add(daiwa);

    // Small snow collar resting on stone base ledge
    const baseSnow = new THREE.Mesh(
      new THREE.TorusGeometry(0.025, 0.0055, 6, 12),
      mats.snow,
    );
    baseSnow.rotation.x = Math.PI * 0.5;
    baseSnow.position.set(side * pillarSpan, 0.088, 0);
    g.add(baseSnow);
  }

  // Lower penetrating beam (nuki)
  const nuki = new THREE.Mesh(
    new THREE.BoxGeometry(0.32, 0.023, 0.024),
    mats.vermilion,
  );
  nuki.position.y = 0.285;
  nuki.castShadow = true;
  g.add(nuki);

  const nukiSnow = new THREE.Mesh(
    new THREE.BoxGeometry(0.315, 0.009, 0.026),
    mats.snow,
  );
  nukiSnow.position.y = 0.299;
  g.add(nukiSnow);

  // Dark locking wedges (kusabi) on outer faces of pillars
  for (const side of [-1, 1] as const) {
    const wedge = new THREE.Mesh(
      new THREE.BoxGeometry(0.018, 0.036, 0.032),
      mats.lacquer,
    );
    wedge.position.set(side * (pillarSpan - 0.013), 0.285, 0);
    g.add(wedge);
  }

  // Upper curved double crossbeam: shimaki (vermilion lower) + kasagi (black-lacquered top)
  const shimaki = buildCurvedBeam(
    0.195,
    0.022,
    0.036,
    0.024,
    0.022,
    14,
    mats.vermilion,
  );
  shimaki.position.y = 0.348;
  g.add(shimaki);

  const kasagi = buildCurvedBeam(
    0.214,
    0.024,
    0.052,
    0.028,
    0.028,
    16,
    mats.lacquer,
  );
  kasagi.position.y = 0.369;
  g.add(kasagi);

  // Thick bright snow cap hugging curved kasagi crest
  const kasagiSnow = buildCurvedBeam(
    0.212,
    0.014,
    0.048,
    0.028,
    0.028,
    16,
    mats.snow,
  );
  kasagiSnow.position.y = 0.386;
  g.add(kasagiSnow);

  // Central golden tablet (gakuzuka) between nuki and shimaki
  const tabletFrame = new THREE.Mesh(
    new THREE.BoxGeometry(0.044, 0.058, 0.024),
    mats.lacquer,
  );
  tabletFrame.position.set(0, 0.319, 0.008);
  tabletFrame.rotation.x = 0.08;
  g.add(tabletFrame);

  const tabletFace = new THREE.Mesh(
    new THREE.BoxGeometry(0.032, 0.046, 0.008),
    mats.gold,
  );
  tabletFace.position.set(0, 0.319, 0.02);
  tabletFace.rotation.x = 0.08;
  g.add(tabletFace);

  // Subtle dark gold-emblem bar on tablet
  const tabletGlyph = new THREE.Mesh(
    new THREE.BoxGeometry(0.012, 0.028, 0.004),
    mats.lacquer,
  );
  tabletGlyph.position.set(0, 0.319, 0.024);
  tabletGlyph.rotation.x = 0.08;
  g.add(tabletGlyph);

  // Twin glowing hanging lanterns (chochin) under nuki flanking passage
  for (const side of [-1, 1] as const) {
    const lx = side * 0.064;
    const cord = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0025, 0.0025, 0.036, 6),
      mats.lacquer,
    );
    cord.position.set(lx, 0.258, 0.004);
    g.add(cord);

    const lantern = new THREE.Mesh(
      new THREE.CylinderGeometry(0.012, 0.012, 0.032, 10),
      mats.lanternGlow,
    );
    lantern.position.set(lx, 0.232, 0.004);
    g.add(lantern);

    for (const cy of [0.248, 0.216]) {
      const cap = new THREE.Mesh(
        new THREE.CylinderGeometry(0.013, 0.013, 0.006, 10),
        mats.lacquer,
      );
      cap.position.set(lx, cy, 0.004);
      g.add(cap);
    }
  }

  // Two small flanking stone toro lanterns framing the shrine approach
  for (const side of [-1, 1] as const) {
    const toro = buildStoneToro(0.36, mats.stoneLight, mats.snow, mats.lanternGlow);
    toro.position.set(side * 0.175, 0.02, 0.065);
    g.add(toro);
  }

  return g;
}

/**
 * Custom swept curved Japanese pagoda hip roof (concave slope + upturned corners).
 */
function buildPagodaRoof(
  outerHalf: number,
  innerHalf: number,
  roofH: number,
  cornerFlare: number,
  cornerLift: number,
  mat: THREE.Material,
  yOffset = 0,
): THREE.Mesh {
  const segsPerSide = 6;
  const ringPts = segsPerSide * 4;
  const rings = 6;
  const pos: number[] = [];
  const idx: number[] = [];

  const perimeterPoint = (k: number, half: number): [number, number] => {
    const side = Math.floor(k / segsPerSide);
    const local = (k % segsPerSide) / segsPerSide;
    const t = local * 2 - 1; // -1..1
    // Side 0..3 traversed clockwise viewed from +Y (+X -> +Z -> -X -> -Z)
    if (side === 0) return [half, t * half];
    if (side === 1) return [-t * half, half];
    if (side === 2) return [-half, -t * half];
    return [t * half, -half];
  };

  for (let ri = 0; ri <= rings; ri++) {
    const v = ri / rings; // 0 = outer eave, 1 = upper collar
    const baseHalf = THREE.MathUtils.lerp(outerHalf, innerHalf, v);
    const concaveY = roofH * Math.pow(v, 0.72) + yOffset;
    const eaveWeight = Math.pow(1 - v, 2.2);

    for (let k = 0; k < ringPts; k++) {
      const [px, pz] = perimeterPoint(k, baseHalf);
      const ax = Math.abs(px) / (baseHalf || 1);
      const az = Math.abs(pz) / (baseHalf || 1);
      const cornerFactor = Math.pow(ax * az, 1.5); // 1 at 45° corners, 0 at face midpoints
      const push = 1 + cornerFlare * cornerFactor * eaveWeight;
      const lift = cornerLift * cornerFactor * eaveWeight;
      pos.push(px * push, concaveY + lift, pz * push);
    }
  }

  for (let ri = 0; ri < rings; ri++) {
    for (let k = 0; k < ringPts; k++) {
      const kn = (k + 1) % ringPts;
      const a = ri * ringPts + k;
      const b = ri * ringPts + kn;
      const c = (ri + 1) * ringPts + k;
      const d = (ri + 1) * ringPts + kn;
      // Matches outward winding (+Y up, clockwise perimeter from above)
      idx.push(a, c, d, a, d, b);
    }
  }

  // Flat dark underside soffit so upward camera angles remain solid
  const centerIdx = pos.length / 3;
  pos.push(0, yOffset, 0);
  for (let k = 0; k < ringPts; k++) {
    const kn = (k + 1) % ringPts;
    idx.push(centerIdx, k, kn);
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

/**
 * Five-tier Japanese Pagoda with white plaster stories, vermilion trim, glowing shoji windows,
 * swept snow-trimmed slate roofs, and bronze sorin finial spire.
 */
function buildPagoda(mats: {
  plaster: THREE.Material;
  timber: THREE.Material;
  vermilion: THREE.Material;
  slate: THREE.Material;
  snow: THREE.Material;
  shojiGlow: THREE.Material;
  bronze: THREE.Material;
  stone: THREE.Material;
}): THREE.Group {
  const g = new THREE.Group();

  // Stepped dark granite foundation (kidan)
  const base1 = new THREE.Mesh(
    new THREE.BoxGeometry(0.24, 0.036, 0.24),
    mats.stone,
  );
  base1.position.y = 0.018;
  base1.castShadow = true;
  base1.receiveShadow = true;
  g.add(base1);

  const base2 = new THREE.Mesh(
    new THREE.BoxGeometry(0.205, 0.026, 0.205),
    mats.stone,
  );
  base2.position.y = 0.049;
  base2.castShadow = true;
  base2.receiveShadow = true;
  g.add(base2);

  const baseSnow = new THREE.Mesh(
    new THREE.BoxGeometry(0.246, 0.008, 0.246),
    mats.snow,
  );
  baseSnow.position.y = 0.038;
  g.add(baseSnow);

  // Front stone entry steps facing +Z
  for (let s = 0; s < 3; s++) {
    const step = new THREE.Mesh(
      new THREE.BoxGeometry(0.068, 0.016, 0.026),
      mats.stone,
    );
    step.position.set(0, 0.008 + s * 0.016, 0.145 - s * 0.018);
    g.add(step);
  }

  let curY = 0.062;
  const tiers = 5;

  for (let i = 0; i < tiers; i++) {
    const scale = 1 - i * 0.105;
    const coreW = 0.142 * scale;
    const storyH = 0.056 * (1 - i * 0.04);

    // Core story plaster walls
    const core = new THREE.Mesh(
      new THREE.BoxGeometry(coreW, storyH, coreW),
      mats.plaster,
    );
    core.position.y = curY + storyH * 0.5;
    core.castShadow = true;
    core.receiveShadow = true;
    g.add(core);

    // Vermilion corner pillars
    const pOff = coreW * 0.5 + 0.001;
    for (const sx of [-1, 1]) {
      for (const sz of [-1, 1]) {
        const post = new THREE.Mesh(
          new THREE.BoxGeometry(0.011, storyH + 0.006, 0.011),
          mats.vermilion,
        );
        post.position.set(sx * pOff, curY + storyH * 0.5, sz * pOff);
        g.add(post);
      }
    }

    // Wrap-around dark timber balcony rail on lower 4 tiers
    if (i < 4) {
      const balW = coreW + 0.034;
      const rail = new THREE.Mesh(
        new THREE.BoxGeometry(balW, 0.008, balW),
        mats.timber,
      );
      rail.position.y = curY + 0.008;
      g.add(rail);
      for (const sx of [-1, 1]) {
        const barX = new THREE.Mesh(
          new THREE.BoxGeometry(0.005, 0.016, balW),
          mats.vermilion,
        );
        barX.position.set(sx * (balW * 0.5 - 0.002), curY + 0.02, 0);
        g.add(barX);
        const barZ = new THREE.Mesh(
          new THREE.BoxGeometry(balW, 0.016, 0.005),
          mats.vermilion,
        );
        barZ.position.set(0, curY + 0.02, sx * (balW * 0.5 - 0.002));
        g.add(barZ);
      }
    }

    // Glowing warm amber shoji windows on all four faces
    const winW = coreW * 0.56;
    const winH = storyH * 0.56;
    const winPos = coreW * 0.5 + 0.002;
    for (const [rx, ry, rz, rotY] of [
      [0, curY + storyH * 0.5, winPos, 0],
      [0, curY + storyH * 0.5, -winPos, Math.PI],
      [winPos, curY + storyH * 0.5, 0, Math.PI * 0.5],
      [-winPos, curY + storyH * 0.5, 0, -Math.PI * 0.5],
    ]) {
      const frame = new THREE.Mesh(
        new THREE.BoxGeometry(winW + 0.01, winH + 0.008, 0.005),
        mats.timber,
      );
      frame.position.set(rx, ry, rz);
      frame.rotation.y = rotY;
      g.add(frame);

      const pane = new THREE.Mesh(
        new THREE.BoxGeometry(winW, winH, 0.007),
        mats.shojiGlow,
      );
      pane.position.set(rx, ry, rz);
      pane.rotation.y = rotY;
      g.add(pane);

      // Vertical center muntin lattice bar
      const muntin = new THREE.Mesh(
        new THREE.BoxGeometry(0.004, winH + 0.002, 0.009),
        mats.timber,
      );
      muntin.position.set(rx, ry, rz);
      muntin.rotation.y = rotY;
      g.add(muntin);
    }

    // Bracket frieze (tokyo / masugumi) supporting eaves
    const frieze = new THREE.Mesh(
      new THREE.BoxGeometry(coreW + 0.022, 0.014, coreW + 0.022),
      mats.timber,
    );
    frieze.position.y = curY + storyH + 0.005;
    g.add(frieze);

    // Swept curved dark slate roof
    const outerHalf = (0.148 - i * 0.0155) * 0.98;
    const innerHalf = coreW * 0.44;
    const roofH = i === tiers - 1 ? 0.068 : 0.046;
    const roof = buildPagodaRoof(
      outerHalf,
      innerHalf,
      roofH,
      0.24,
      0.016,
      mats.slate,
      curY + storyH + 0.004,
    );
    g.add(roof);

    // Crisp thick snow-trimmed blanket layered slightly above slate roof
    const snowRoof = buildPagodaRoof(
      outerHalf * 0.97,
      innerHalf * 0.98,
      roofH * 0.98,
      0.24,
      0.016,
      mats.snow,
      curY + storyH + 0.011,
    );
    g.add(snowRoof);

    curY += storyH + (i === tiers - 1 ? roofH + 0.004 : 0.036);
  }

  // Tall ornate bronze sorin finial spire
  const roban = new THREE.Mesh(
    new THREE.BoxGeometry(0.042, 0.024, 0.042),
    mats.bronze,
  );
  roban.position.y = curY + 0.008;
  g.add(roban);

  const bowl = new THREE.Mesh(
    new THREE.SphereGeometry(0.019, 10, 8, 0, Math.PI * 2, 0, Math.PI * 0.55),
    mats.bronze,
  );
  bowl.position.y = curY + 0.019;
  g.add(bowl);

  const spireH = 0.165;
  const shaft = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0038, 0.0075, spireH, 10),
    mats.bronze,
  );
  shaft.position.y = curY + 0.018 + spireH * 0.5;
  shaft.castShadow = true;
  g.add(shaft);

  // 9 concentric kurin rings climbing the bronze spire
  for (let r = 0; r < 9; r++) {
    const ry = curY + 0.048 + r * 0.0105;
    const rad = 0.0145 - r * 0.0005;
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(rad, 0.0024, 6, 12),
      mats.bronze,
    );
    ring.rotation.x = Math.PI * 0.5;
    ring.position.y = ry;
    g.add(ring);
  }

  // Sacred jewel (hoju) finial tip
  const jewel = new THREE.Mesh(
    new THREE.SphereGeometry(0.0105, 10, 8),
    mats.bronze,
  );
  jewel.position.y = curY + 0.018 + spireH;
  g.add(jewel);

  return g;
}

/**
 * Carved stone toro lantern with faint warm amber firebox glow and snow-dusted roof.
 */
function buildStoneToro(
  scale: number,
  stoneMat: THREE.Material,
  snowMat: THREE.Material,
  glowMat: THREE.Material,
): THREE.Group {
  const g = new THREE.Group();

  const plinth = new THREE.Mesh(
    new THREE.CylinderGeometry(0.042, 0.056, 0.028, 6),
    stoneMat,
  );
  plinth.position.y = 0.014;
  g.add(plinth);

  const post = new THREE.Mesh(
    new THREE.CylinderGeometry(0.017, 0.022, 0.115, 8),
    stoneMat,
  );
  post.position.y = 0.084;
  g.add(post);

  const platform = new THREE.Mesh(
    new THREE.CylinderGeometry(0.045, 0.026, 0.024, 6),
    stoneMat,
  );
  platform.position.y = 0.148;
  g.add(platform);

  const glowCore = new THREE.Mesh(
    new THREE.CylinderGeometry(0.024, 0.024, 0.042, 6),
    glowMat,
  );
  glowCore.position.y = 0.18;
  g.add(glowCore);

  // Corner mullions around firebox
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2 + Math.PI * 0.25;
    const bar = new THREE.Mesh(
      new THREE.BoxGeometry(0.008, 0.046, 0.008),
      stoneMat,
    );
    bar.position.set(Math.cos(a) * 0.027, 0.18, Math.sin(a) * 0.027);
    g.add(bar);
  }

  const roof = new THREE.Mesh(
    new THREE.ConeGeometry(0.072, 0.044, 6),
    stoneMat,
  );
  roof.position.y = 0.22;
  g.add(roof);

  const roofSnow = new THREE.Mesh(
    new THREE.ConeGeometry(0.068, 0.026, 6),
    snowMat,
  );
  roofSnow.position.y = 0.233;
  g.add(roofSnow);

  const knob = new THREE.Mesh(
    new THREE.SphereGeometry(0.012, 8, 6),
    stoneMat,
  );
  knob.position.y = 0.252;
  g.add(knob);

  g.scale.setScalar(scale);
  return g;
}

/**
 * Snow-draped Japanese cedar (sugi) tree built at local y = 0.
 */
function buildJapaneseCedar(
  height: number,
  radius: number,
  barkMat: THREE.Material,
  needleMat: THREE.Material,
  snowMat: THREE.Material,
  tiers = 5,
): THREE.Group {
  const g = new THREE.Group();

  const trunkH = height * 0.44;
  const trunk = new THREE.Mesh(
    new THREE.CylinderGeometry(radius * 0.09, radius * 0.16, trunkH, 7),
    barkMat,
  );
  trunk.position.y = trunkH * 0.5;
  trunk.castShadow = true;
  trunk.receiveShadow = true;
  g.add(trunk);

  for (let t = 0; t < tiers; t++) {
    const frac = t / tiers;
    const coneH = height * (0.28 - frac * 0.032);
    const r = radius * (1.0 - frac * 0.68);
    const cy = height * (0.26 + frac * 0.62);

    const needles = new THREE.Mesh(
      new THREE.ConeGeometry(r, coneH, 8),
      needleMat,
    );
    needles.position.y = cy;
    needles.rotation.y = t * 0.7;
    needles.castShadow = true;
    needles.receiveShadow = true;
    g.add(needles);

    const snowCap = new THREE.Mesh(
      new THREE.ConeGeometry(r * 0.84, coneH * 0.52, 8),
      snowMat,
    );
    snowCap.position.y = cy + coneH * 0.25;
    snowCap.rotation.y = t * 0.7 + 0.2;
    snowCap.castShadow = true;
    snowCap.receiveShadow = true;
    g.add(snowCap);
  }

  return g;
}

function buildLandmark(): THREE.Group {
  const root = new THREE.Group();
  const content = new THREE.Group();

  const mats = {
    basalt: new THREE.MeshStandardMaterial({
      color: 0x2e3440,
      roughness: 0.92,
      metalness: 0.05,
    }),
    basaltDark: new THREE.MeshStandardMaterial({
      color: 0x20252f,
      roughness: 0.95,
      metalness: 0.04,
    }),
    snow: new THREE.MeshStandardMaterial({
      color: 0xeef4f8,
      roughness: 0.82,
      metalness: 0.02,
    }),
    vermilion: new THREE.MeshStandardMaterial({
      color: 0xc92d22,
      roughness: 0.48,
      metalness: 0.08,
    }),
    lacquer: new THREE.MeshStandardMaterial({
      color: 0x1b1c22,
      roughness: 0.34,
      metalness: 0.16,
    }),
    stone: new THREE.MeshStandardMaterial({
      color: 0x353b46,
      roughness: 0.9,
      metalness: 0.06,
    }),
    stoneLight: new THREE.MeshStandardMaterial({
      color: 0x626975,
      roughness: 0.88,
      metalness: 0.04,
    }),
    plaster: new THREE.MeshStandardMaterial({
      color: 0xdbd7cd,
      roughness: 0.86,
      metalness: 0.02,
    }),
    timber: new THREE.MeshStandardMaterial({
      color: 0x2b201b,
      roughness: 0.82,
      metalness: 0.04,
    }),
    slate: new THREE.MeshStandardMaterial({
      color: 0x29303b,
      roughness: 0.62,
      metalness: 0.22,
    }),
    gold: new THREE.MeshStandardMaterial({
      color: 0xd9a84c,
      roughness: 0.32,
      metalness: 0.82,
    }),
    bronze: new THREE.MeshStandardMaterial({
      color: 0x826337,
      roughness: 0.36,
      metalness: 0.78,
    }),
    shojiGlow: new THREE.MeshStandardMaterial({
      color: 0xffd28a,
      emissive: 0xff9d33,
      emissiveIntensity: 1.45,
      roughness: 0.4,
    }),
    lanternGlow: new THREE.MeshStandardMaterial({
      color: 0xffcf82,
      emissive: 0xff8c22,
      emissiveIntensity: 1.65,
      roughness: 0.35,
    }),
    bark: new THREE.MeshStandardMaterial({
      color: 0x31231b,
      roughness: 0.94,
    }),
    needles: new THREE.MeshStandardMaterial({
      color: 0x1c312b,
      roughness: 0.88,
    }),
  };

  // Shared snowy volcanic apron connecting Mount Fuji, Torii Gate, and Pagoda
  const apron = new THREE.Mesh(
    new THREE.CylinderGeometry(0.68, 0.76, 0.052, 24),
    mats.basalt,
  );
  apron.position.set(0.0, 0.026, 0.04);
  apron.scale.set(1.16, 1, 0.96);
  apron.receiveShadow = true;
  content.add(apron);

  const apronSnow = new THREE.Mesh(
    new THREE.CylinderGeometry(0.67, 0.7, 0.014, 24),
    mats.snow,
  );
  apronSnow.position.set(0.0, 0.055, 0.04);
  apronSnow.scale.set(1.15, 1, 0.95);
  apronSnow.receiveShadow = true;
  content.add(apronSnow);

  // Behind: sweeping symmetrical volcanic cone of Mount Fuji
  const fuji = buildMountFuji({
    basalt: mats.basalt,
    basaltDark: mats.basaltDark,
    snow: mats.snow,
  });
  fuji.position.set(0.0, 0.045, -0.25);
  content.add(fuji);

  // Front-left: Great Vermilion Torii Gate facing +Z
  const torii = buildToriiGate({
    vermilion: mats.vermilion,
    lacquer: mats.lacquer,
    stone: mats.stone,
    stoneLight: mats.stoneLight,
    gold: mats.gold,
    snow: mats.snow,
    lanternGlow: mats.lanternGlow,
  });
  torii.position.set(-0.3, 0.058, 0.28);
  torii.rotation.y = 0.09;
  content.add(torii);

  // Front-right: 5-Tier Japanese Pagoda facing +Z
  const pagoda = buildPagoda({
    plaster: mats.plaster,
    timber: mats.timber,
    vermilion: mats.vermilion,
    slate: mats.slate,
    snow: mats.snow,
    shojiGlow: mats.shojiGlow,
    bronze: mats.bronze,
    stone: mats.stone,
  });
  pagoda.position.set(0.34, 0.058, 0.22);
  pagoda.rotation.y = -0.14;
  content.add(pagoda);

  // Stepping stone path approaching Torii gate
  for (let s = 0; s < 4; s++) {
    const stone = new THREE.Mesh(
      new THREE.BoxGeometry(0.068 - s * 0.004, 0.012, 0.036),
      mats.stoneLight,
    );
    stone.position.set(-0.295 + s * 0.008, 0.064, 0.4 + s * 0.044);
    stone.rotation.y = 0.08 + (s % 2) * 0.06;
    content.add(stone);
  }

  // Accent snow-laden Japanese cedars tucked around the outer flanks
  const cedarPlacements: Array<[number, number, number, number]> = [
    [-0.56, 0.14, 0.24, 0.058],
    [-0.49, 0.34, 0.18, 0.046],
    [0.57, 0.12, 0.26, 0.06],
    [0.54, 0.34, 0.19, 0.048],
    [0.14, 0.36, 0.15, 0.042],
  ];
  for (const [cx, cz, ch, cr] of cedarPlacements) {
    const cedar = buildJapaneseCedar(ch, cr, mats.bark, mats.needles, mats.snow, 4);
    cedar.position.set(cx, 0.056, cz);
    content.add(cedar);
  }

  // Normalize so base sits cleanly at y = 0, centered on X/Z, height = 1.0 unit
  content.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(content);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  box.getCenter(center);

  const scale = 1.0 / Math.max(size.y, 0.001);
  content.scale.setScalar(scale);
  content.position.set(
    -center.x * scale,
    -box.min.y * scale,
    -center.z * scale,
  );

  root.add(content);
  return root;
}

function buildSceneryChunk(chunkIndex: number, side: -1 | 1): THREE.Group {
  const group = new THREE.Group();
  const seed = (chunkIndex * 73856093) ^ (side === -1 ? 19349663 : 83492791);
  const rng = mulberry32(seed);
  const groundY = -1.0;

  const barkMat = new THREE.MeshStandardMaterial({
    color: 0x2f2119,
    roughness: 0.94,
  });
  const needleMat = new THREE.MeshStandardMaterial({
    color: 0x1b3029,
    roughness: 0.88,
  });
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xe6edf4,
    roughness: 0.85,
  });
  const basaltMat = new THREE.MeshStandardMaterial({
    color: 0x2b313c,
    roughness: 0.93,
    metalness: 0.06,
  });
  const stoneMat = new THREE.MeshStandardMaterial({
    color: 0x5f6672,
    roughness: 0.89,
  });
  const plasterMat = new THREE.MeshStandardMaterial({
    color: 0xcfc9be,
    roughness: 0.88,
  });
  const vermilionMat = new THREE.MeshStandardMaterial({
    color: 0xa62920,
    roughness: 0.54,
  });
  const roofSlateMat = new THREE.MeshStandardMaterial({
    color: 0x262c36,
    roughness: 0.72,
    metalness: 0.16,
  });
  const lanternGlowMat = new THREE.MeshStandardMaterial({
    color: 0xffc97a,
    emissive: 0xff8c22,
    emissiveIntensity: 1.25,
    roughness: 0.4,
  });

  // 1. Snow-draped Japanese cedar / pine grove (kept safely at |z| >= 11 + radius, |x| <= 9 even when rotated)
  const treeCount = 4 + Math.floor(rng() * 3);
  for (let i = 0; i < treeCount; i++) {
    const h = 4.6 + rng() * 5.2;
    const rad = 1.25 + rng() * 0.9;
    const tree = buildJapaneseCedar(h, rad, barkMat, needleMat, snowMat, 4 + Math.floor(rng() * 2));
    const padX = rad * 1.45 + h * 0.04;
    const tx = -8.4 + rng() * 16.8;
    const tz = side * (12.2 + rad * 1.45 + rng() * 15.5);
    const safeX = THREE.MathUtils.clamp(tx, -9 + padX, 9 - padX);
    const leanZ = (rng() - 0.5) * 0.05;
    tree.position.set(safeX, groundY + Math.abs(Math.sin(leanZ)) * rad * 0.25, tz);
    tree.rotation.z = leanZ;
    tree.rotation.y = rng() * Math.PI * 2;
    group.add(tree);
  }

  // 2. Volcanic terraced ridge rocks with snow caps further back
  const rockCount = 2 + Math.floor(rng() * 2);
  for (let i = 0; i < rockCount; i++) {
    const rx = 1.4 + rng() * 1.9;
    const ry = 0.8 + rng() * 1.5;
    const rz = 1.1 + rng() * 1.4;
    const maxR = Math.max(rx, rz) * 1.45;
    const rock = new THREE.Mesh(
      new THREE.CylinderGeometry(rx * 0.72, rx, ry, 7),
      basaltMat,
    );
    const px = THREE.MathUtils.clamp(-7.5 + rng() * 15, -9 + maxR, 9 - maxR);
    const pz = side * (14.5 + maxR + rng() * 13.0);
    rock.position.set(px, groundY + ry * 0.5, pz);
    rock.rotation.y = rng() * Math.PI;
    rock.scale.set(1, 1, rz / rx);
    rock.castShadow = true;
    rock.receiveShadow = true;
    group.add(rock);

    const cap = new THREE.Mesh(
      new THREE.CylinderGeometry(rx * 0.68, rx * 0.75, 0.24, 7),
      snowMat,
    );
    cap.position.set(px, groundY + ry + 0.05, pz);
    cap.rotation.y = rock.rotation.y;
    cap.scale.set(1, 1, rz / rx);
    cap.receiveShadow = true;
    group.add(cap);
  }

  // 3. Carved stone toro shrine lantern(s) with faint warm amber glow
  const toroCount = rng() > 0.35 ? 2 : 1;
  for (let i = 0; i < toroCount; i++) {
    const toro = buildStoneToro(4.8 + rng() * 1.4, stoneMat, snowMat, lanternGlowMat);
    const lx = THREE.MathUtils.clamp(-6.5 + i * 7.2 + (rng() - 0.5) * 3.0, -7.8, 7.8);
    const lz = side * (12.2 + rng() * 2.8);
    toro.position.set(lx, groundY, lz);
    toro.rotation.y = rng() * Math.PI * 0.5;
    group.add(toro);
  }

  // 4. Low curved shrine wall segment (tamagaki / plaster enclosure) on alternating chunks
  if (chunkIndex % 2 === 0 || rng() > 0.45) {
    const segCount = 3;
    const segLen = 2.6;
    const baseZ = side * (13.6 + rng() * 4.5);
    const startX = -((segCount * segLen) * 0.5) + (rng() - 0.5) * 2.0;

    for (let s = 0; s < segCount; s++) {
      const arcOffset = Math.sin((s / (segCount - 1)) * Math.PI) * 0.85 * side;
      const yaw = (s - 1) * -0.18 * side;
      const wx = THREE.MathUtils.clamp(startX + (s + 0.5) * segLen, -7.1, 7.1);
      const wz = side * Math.max(12.8, Math.abs(baseZ + arcOffset));

      const wallSeg = new THREE.Group();
      const footing = new THREE.Mesh(
        new THREE.BoxGeometry(segLen + 0.08, 0.52, 0.56),
        basaltMat,
      );
      footing.position.y = 0.26;
      wallSeg.add(footing);

      const plaster = new THREE.Mesh(
        new THREE.BoxGeometry(segLen, 1.05, 0.42),
        plasterMat,
      );
      plaster.position.y = 1.0;
      plaster.castShadow = true;
      plaster.receiveShadow = true;
      wallSeg.add(plaster);

      const rail = new THREE.Mesh(
        new THREE.BoxGeometry(segLen + 0.05, 0.14, 0.48),
        vermilionMat,
      );
      rail.position.y = 1.44;
      wallSeg.add(rail);

      const coping = new THREE.Mesh(
        new THREE.BoxGeometry(segLen + 0.16, 0.18, 0.72),
        roofSlateMat,
      );
      coping.position.y = 1.6;
      wallSeg.add(coping);

      const snowTop = new THREE.Mesh(
        new THREE.BoxGeometry(segLen + 0.14, 0.1, 0.66),
        snowMat,
      );
      snowTop.position.y = 1.73;
      wallSeg.add(snowTop);

      wallSeg.position.set(wx, groundY, wz);
      wallSeg.rotation.y = yaw;
      group.add(wallSeg);
    }
  }

  return group;
}

export const asiaContinent: ContinentModule = {
  config,
  buildLandmark,
  buildSceneryChunk,
};
