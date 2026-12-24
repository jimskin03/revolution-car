import * as THREE from "three";
import type { ContinentConfig, ContinentModule } from "./types";

const config: ContinentConfig = {
  id: "europe",
  name: "Europe",
  region: "Paris Basin · Alpine Corridor",
  icon: "🗼",
  landmarkName: "Eiffel Tower",
  landmarkTagline: "The frosted iron lattice rises above the frozen Seine",
  landmarkAssetId: "landmark_europe",
  landmarkScale: 56,
  landmarkZ: -46,
  hasViaductBridge: false,
  auroraBase: 0.12,
  starsVisible: true,
  sky: {
    top: [14, 21, 52],
    mid: [62, 61, 96],
    horizon: [198, 138, 126],
    haze: [158, 136, 148],
    ground: [
      [212, 222, 232],
      [176, 189, 204],
      [116, 128, 146],
    ],
  },
  baseTempC: [-44, -26],
  weatherWeights: {
    snow: 0.34,
    coldsnap: 0.24,
    clear: 0.18,
    whiteout: 0.14,
    icestorm: 0.1,
  },
  eventSeeds: [
    {
      id: "eu_eiffel_beacon",
      kicker: "PARIS BASIN · CHAMP DE MARS",
      title: "The Iron Spire Beacon",
      body: "An amber aviation lamp still pulses atop the frost-locked Eiffel Tower, driven by a wind-turned dynamo humming in the upper lattice. Its rhythm is not random—it repeats an old maintenance salvage code.",
      choices: [
        {
          label: "Send a Guild climb team to the cupola",
          detail: "Strip copper coils and brass relay gear from the summit lantern room.",
          res: { parts: 14, heat: -6, morale: 4 },
          faction: { guild: 8, directorate: -2 },
        },
        {
          label: "Answer the signal with deck lamps",
          detail: "Sound the horn beneath the arches and let the whole train witness the tower alive.",
          res: { morale: 12, order: 4, heat: -4 },
          faction: { commons: 7, independents: 5 },
        },
        {
          label: "Clear the ice-shedding corridor at speed",
          detail: "Refuse to linger under sixty-ton sheets of hanging frost.",
          res: { order: 7, parts: -3, morale: -4 },
          faction: { directorate: 7, guild: -4 },
        },
      ],
    },
    {
      id: "eu_seine_cisterns",
      kicker: "FROZEN SEINE · SUB-LEVELS",
      title: "The Limestone Cisterns",
      body: "Below the cracked arches of the Seine embankment, steam vents curl up from flooded nineteenth-century stone vaults. Thermometers show liquid water—and sealed apothecary crates stacked on raised masonry.",
      choices: [
        {
          label: "Pump the cisterns and salvage crates",
          detail: "Top up boiler feedwater and recover intact glass ampoules.",
          res: { water: 16, medicine: 10, parts: -5 },
          faction: { guild: 4, commons: 5 },
        },
        {
          label: "Issue clean meltwater to the Rear",
          detail: "Quiet simmering unrest with unrationed hot broth cups.",
          res: { water: 8, morale: 10, order: 3 },
          faction: { rear: 10, directorate: -5 },
        },
        {
          label: "Seal and inventory for the Directorate",
          detail: "Guard the haul under lock and key for the crossing ahead.",
          res: { medicine: 12, water: 6, morale: -6, order: 6 },
          faction: { directorate: 9, rear: -6 },
        },
      ],
    },
    {
      id: "eu_alpine_viaduct",
      kicker: "ALPINE CORRIDOR · LYON APPROACH",
      title: "Rime on the Viaduct",
      body: "Freezing katabatic winds spill off the Alps, glazing the stone viaduct parapets and coating our outer brake shoes in blue-white rime. Every gust sings across the wrought-iron catwalks.",
      choices: [
        {
          label: "Divert furnace steam to de-ice the bogies",
          detail: "Spare the steelwork at a heavy cost to cabin warmth.",
          res: { heat: -10, parts: 8, order: 4 },
          faction: { guild: 6, commons: -4 },
        },
        {
          label: "Chip the rime by hand with volunteer crews",
          detail: "Hold cabin heat steady while passengers rotate out on tethered shifts.",
          res: { heat: 4, medicine: -6, morale: -5, parts: 4 },
          faction: { independents: 6, rear: 4 },
        },
        {
          label: "Crawl across on sand and grit",
          detail: "Keep margins razor tight until the gorge widens.",
          res: { parts: -6, order: 5, morale: -3 },
          faction: { directorate: 5, guild: -3 },
        },
      ],
    },
    {
      id: "eu_haussmann_conservatory",
      kicker: "LEFT BANK · RUINED QUARTER",
      title: "The Mansard Conservatory",
      body: "Wedged between collapsed Haussmann facades, a bowed iron-and-glass wintergarden still shields dry cedar beams, dormant heirloom seed tins, and bundled letters left by the city's last caretakers.",
      choices: [
        {
          label: "Harvest seed tins and dry timber",
          detail: "Feed the ag-cars and stock the firebox with seasoned wood.",
          res: { food: 14, heat: 8, parts: -4 },
          faction: { commons: 8, guild: 3 },
        },
        {
          label: "Recover apothecary roots and tinctures",
          detail: "Preserve fragile remedies from the frost-shattered planter beds.",
          res: { medicine: 13, food: 4, heat: -4 },
          faction: { independents: 7, rear: 3 },
        },
        {
          label: "Gather the caretakers' letters",
          detail: "Read old Parisian dispatches aloud in the lounge cars tonight.",
          res: { morale: 14, food: -2, order: 2 },
          faction: { rear: 7, commons: 5, directorate: -3 },
        },
      ],
    },
  ],
};

// Deterministic PRNG for scenery chunks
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

// Eiffel Tower architectural profile normalized so total height ≈ 1.0 (base y = 0)
const DECK1_Y = 0.175; // Real 57m / 330m
const DECK2_Y = 0.35; // Real 115m / 330m
const DECK3_Y = 0.836; // Real 276m / 330m
const CUPOLA_TOP_Y = 0.906;
const SPIRE_TOP_Y = 0.99;

// Real Eiffel proportions: base width 125m/330m ≈ 0.38 -> half = 0.19
function outerHalfAt(t: number): number {
  const u = Math.max(0, 1 - t / 0.92);
  return 0.0185 + 0.1715 * Math.pow(u, 2.85);
}

// Pillar radial thickness along the lower curved legs (up to Deck 2)
function legWidthAt(t: number): number {
  const u = Math.max(0, 1 - t / 0.72);
  return Math.max(0.022, 0.074 * Math.pow(u, 1.4));
}

// Reusable beam transform builder for InstancedMesh batching
const _up = new THREE.Vector3(0, 1, 0);
const _dir = new THREE.Vector3();
const _mid = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _mat4 = new THREE.Matrix4();

interface BeamTransform {
  a: THREE.Vector3;
  b: THREE.Vector3;
  thickness: number;
  depth?: number;
}

function createBatchedBeams(
  beams: BeamTransform[],
  material: THREE.Material,
  name: string,
): THREE.InstancedMesh {
  const geo = new THREE.BoxGeometry(1, 1, 1);
  const mesh = new THREE.InstancedMesh(geo, material, beams.length);
  mesh.name = name;
  for (let i = 0; i < beams.length; i++) {
    const beam = beams[i];
    _dir.subVectors(beam.b, beam.a);
    const len = _dir.length();
    if (len < 1e-6) {
      _mat4.makeScale(0, 0, 0);
      mesh.setMatrixAt(i, _mat4);
      continue;
    }
    _dir.divideScalar(len);
    _mid.addVectors(beam.a, beam.b).multiplyScalar(0.5);
    _quat.setFromUnitVectors(_up, _dir);
    _scale.set(beam.thickness, len, beam.depth ?? beam.thickness);
    _mat4.compose(_mid, _quat, _scale);
    mesh.setMatrixAt(i, _mat4);
  }
  mesh.instanceMatrix.needsUpdate = true;
  mesh.computeBoundingBox();
  mesh.computeBoundingSphere();
  return mesh;
}

// Compute the 4 corners of one Eiffel corner leg at normalized height t
function getLegCorners(
  sx: -1 | 1,
  sz: -1 | 1,
  t: number,
): [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3] {
  const out = outerHalfAt(t);
  const w = legWidthAt(t);
  const inn = out - w;
  const y = t;
  // Ordered CCW looking down: outer-outer, outer-inner(z), inner-inner, inner-outer(x)
  return [
    new THREE.Vector3(sx * out, y, sz * out),
    new THREE.Vector3(sx * out, y, sz * inn),
    new THREE.Vector3(sx * inn, y, sz * inn),
    new THREE.Vector3(sx * inn, y, sz * out),
  ];
}

// Compute the 4 corners of the unified upper tower shaft at normalized height t
function getShaftCorners(
  t: number,
): [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3] {
  const h = outerHalfAt(t);
  return [
    new THREE.Vector3(h, t, h),
    new THREE.Vector3(h, t, -h),
    new THREE.Vector3(-h, t, -h),
    new THREE.Vector3(-h, t, h),
  ];
}

// Build a soft vertical radial glow texture for the summit beacon & searchlight beams
function makeSoftGlowTexture(hex: string): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const grad = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  const c = new THREE.Color(hex);
  const r = Math.round(c.r * 255);
  const g = Math.round(c.g * 255);
  const b = Math.round(c.b * 255);
  grad.addColorStop(0.0, `rgba(255, 244, 214, 0.95)`);
  grad.addColorStop(0.22, `rgba(${r}, ${g}, ${b}, 0.65)`);
  grad.addColorStop(0.55, `rgba(${r}, ${g}, ${b}, 0.18)`);
  grad.addColorStop(1.0, `rgba(${r}, ${g}, ${b}, 0.0)`);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function buildLandmark(): THREE.Group {
  const root = new THREE.Group();
  root.name = "landmark_europe_eiffel_tower";

  // Palette: frost/snow-dusted gunmetal wrought iron, granite plinths, amber lamps
  const ironMainMat = new THREE.MeshStandardMaterial({
    color: 0x30353b,
    metalness: 0.68,
    roughness: 0.48,
  });
  const ironDarkMat = new THREE.MeshStandardMaterial({
    color: 0x22262b,
    metalness: 0.62,
    roughness: 0.56,
  });
  const ironTrimMat = new THREE.MeshStandardMaterial({
    color: 0x3d434a,
    metalness: 0.72,
    roughness: 0.42,
  });
  const plinthMat = new THREE.MeshStandardMaterial({
    color: 0x4b5159,
    metalness: 0.08,
    roughness: 0.88,
  });
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xdce6ee,
    metalness: 0.04,
    roughness: 0.9,
  });
  const amberGlowMat = new THREE.MeshStandardMaterial({
    color: 0xffc76b,
    emissive: 0xffa634,
    emissiveIntensity: 2.1,
    roughness: 0.28,
    metalness: 0.0,
  });
  const beaconMat = new THREE.MeshBasicMaterial({
    color: 0xffd27a,
  });

  const mainBeams: BeamTransform[] = [];
  const latticeBeams: BeamTransform[] = [];
  const trimBeams: BeamTransform[] = [];

  // ── 1. Four masonry plinth pedestals grounded flush at y = 0 ──
  const plinthH = 0.032;
  const plinthTopY = plinthH;
  const baseOuter = outerHalfAt(0.0);
  const baseLegW = legWidthAt(0.0);
  const plinthCenter = baseOuter - baseLegW * 0.5;
  const plinthFoot = baseLegW * 1.18;

  for (const sx of [-1, 1] as const) {
    for (const sz of [-1, 1] as const) {
      const px = sx * plinthCenter;
      const pz = sz * plinthCenter;

      // Stepped lower stone base (y = 0 .. 0.016)
      const baseBlock = new THREE.Mesh(
        new THREE.BoxGeometry(plinthFoot, 0.016, plinthFoot),
        plinthMat,
      );
      baseBlock.position.set(px, 0.008, pz);
      root.add(baseBlock);

      // Upper chamfered stone pedestal (y = 0.016 .. 0.032)
      const upperBlock = new THREE.Mesh(
        new THREE.BoxGeometry(plinthFoot * 0.88, 0.016, plinthFoot * 0.88),
        plinthMat,
      );
      upperBlock.position.set(px, 0.024, pz);
      root.add(upperBlock);

      // Thin snow cap clinging to the stepped ledge
      const stepSnow = new THREE.Mesh(
        new THREE.BoxGeometry(plinthFoot * 1.01, 0.0035, plinthFoot * 1.01),
        snowMat,
      );
      stepSnow.position.set(px, 0.0175, pz);
      root.add(stepSnow);

      const topSnow = new THREE.Mesh(
        new THREE.BoxGeometry(plinthFoot * 0.9, 0.004, plinthFoot * 0.9),
        snowMat,
      );
      topSnow.position.set(px, plinthTopY + 0.001, pz);
      root.add(topSnow);
    }
  }

  // ── 2. Four hyperbolic curved box-truss corner legs (base -> Deck 1 -> Deck 2) ──
  const lowerTLevels = [0.024, 0.056, 0.088, 0.12, 0.15, DECK1_Y];
  const midTLevels = [DECK1_Y + 0.018, 0.228, 0.268, 0.308, DECK2_Y];

  const addTrussLevels = (
    levels: number[],
    chordThickness: number,
    braceThickness: number,
    includeGirders: boolean,
  ) => {
    for (const sx of [-1, 1] as const) {
      for (const sz of [-1, 1] as const) {
        for (let i = 0; i < levels.length - 1; i++) {
          const t0 = levels[i];
          const t1 = levels[i + 1];
          const c0 = getLegCorners(sx, sz, t0);
          const c1 = getLegCorners(sx, sz, t1);

          for (let f = 0; f < 4; f++) {
            const nf = (f + 1) % 4;
            // Corner main iron chords
            mainBeams.push({
              a: c0[f],
              b: c1[f],
              thickness: chordThickness * (1 - t0 * 0.55),
            });
            // Horizontal ring tie
            if (includeGirders) {
              trimBeams.push({
                a: c1[f],
                b: c1[nf],
                thickness: braceThickness * 1.15,
              });
            }
            // Diagonal X-lattice bracing on every face of each leg
            latticeBeams.push({
              a: c0[f],
              b: c1[nf],
              thickness: braceThickness,
            });
            latticeBeams.push({
              a: c0[nf],
              b: c1[f],
              thickness: braceThickness,
            });
          }

          // Extra mid-bay horizontal diamond strut on the lower massive piers
          if (t1 <= DECK1_Y + 0.002) {
            for (let f = 0; f < 4; f++) {
              const nf = (f + 1) % 4;
              const m0 = c0[f].clone().lerp(c1[f], 0.5);
              const m1 = c0[nf].clone().lerp(c1[nf], 0.5);
              latticeBeams.push({
                a: m0,
                b: m1,
                thickness: braceThickness * 0.72,
              });
            }
          }
        }
      }
    }
  };

  addTrussLevels(lowerTLevels, 0.0092, 0.0034, true);
  addTrussLevels(midTLevels, 0.0068, 0.0026, true);

  // Subtle internal elevator spine & inclined lift guide tracks between legs
  for (const sx of [-1, 1] as const) {
    for (const sz of [-1, 1] as const) {
      const a = new THREE.Vector3(
        sx * (outerHalfAt(0.03) - legWidthAt(0.03) * 0.5),
        0.03,
        sz * (outerHalfAt(0.03) - legWidthAt(0.03) * 0.5),
      );
      const b = new THREE.Vector3(
        sx * (outerHalfAt(DECK2_Y) - legWidthAt(DECK2_Y) * 0.5),
        DECK2_Y,
        sz * (outerHalfAt(DECK2_Y) - legWidthAt(DECK2_Y) * 0.5),
      );
      latticeBeams.push({ a, b, thickness: 0.0038 });
    }
  }

  // ── 3. Four iconic semicircular decorative base arches ──
  const archSegments = 18;
  const archBaseY = plinthTopY + 0.006;
  const archSpanHalf = outerHalfAt(archBaseY) - legWidthAt(archBaseY) * 0.88;
  const archCrownY = 0.146; // Springs gracefully just beneath Deck 1 underside

  for (let sideIdx = 0; sideIdx < 4; sideIdx++) {
    const rotateY = sideIdx * (Math.PI * 0.5);
    const zPos = outerHalfAt(0.085) - 0.012;

    const outerPts: THREE.Vector3[] = [];
    const innerPts: THREE.Vector3[] = [];
    const ryOuter = archCrownY - archBaseY;
    const ryInner = ryOuter - 0.014;
    const rxOuter = archSpanHalf;
    const rxInner = archSpanHalf - 0.013;

    for (let s = 0; s <= archSegments; s++) {
      const theta = (s / archSegments) * Math.PI;
      const cosT = Math.cos(theta);
      const sinT = Math.sin(theta);
      outerPts.push(
        new THREE.Vector3(cosT * rxOuter, archBaseY + sinT * ryOuter, zPos),
      );
      innerPts.push(
        new THREE.Vector3(cosT * rxInner, archBaseY + sinT * ryInner, zPos),
      );
    }

    const rot = new THREE.Euler(0, rotateY, 0);
    for (let s = 0; s < archSegments; s++) {
      const o0 = outerPts[s].clone().applyEuler(rot);
      const o1 = outerPts[s + 1].clone().applyEuler(rot);
      const i0 = innerPts[s].clone().applyEuler(rot);
      const i1 = innerPts[s + 1].clone().applyEuler(rot);

      mainBeams.push({ a: o0, b: o1, thickness: 0.0052, depth: 0.0075 });
      mainBeams.push({ a: i0, b: i1, thickness: 0.0044, depth: 0.0068 });
      // Radial web spandrel strut
      latticeBeams.push({ a: i0, b: o0, thickness: 0.0024 });
      latticeBeams.push({ a: i0, b: o1, thickness: 0.002 });
      // Snow frost rim along outer upper arch curve
      if (s >= 4 && s < archSegments - 4) {
        const snA = o0.clone().add(new THREE.Vector3(0, 0.0038, 0));
        const snB = o1.clone().add(new THREE.Vector3(0, 0.0038, 0));
        const segLen = snA.distanceTo(snB);
        const cap = new THREE.Mesh(
          new THREE.BoxGeometry(segLen * 1.08, 0.0026, 0.0078),
          snowMat,
        );
        cap.position.copy(snA).add(snB).multiplyScalar(0.5);
        cap.lookAt(snB);
        cap.rotateY(Math.PI * 0.5);
        root.add(cap);
      }
    }

    // Subtle secondary spandrel tie rising into Deck 1 skirt
    for (let s = 3; s <= archSegments - 3; s += 3) {
      const pTop = outerPts[s].clone();
      const deckBot = new THREE.Vector3(pTop.x, DECK1_Y - 0.008, pTop.z);
      latticeBeams.push({
        a: pTop.applyEuler(rot),
        b: deckBot.applyEuler(rot),
        thickness: 0.0022,
      });
    }
  }

  // ── 4. First Observation Deck (wide platform, perimeter railing, amber galleries) ──
  const buildObservationDeck = (
    yBase: number,
    halfW: number,
    height: number,
    withGalleryWindows: boolean,
    windowPanelsPerSide: number,
  ) => {
    const deckG = new THREE.Group();
    const w = halfW * 2;

    // Lower corbelled iron truss skirt
    const skirt = new THREE.Mesh(
      new THREE.BoxGeometry(w * 0.94, height * 0.32, w * 0.94),
      ironDarkMat,
    );
    skirt.position.set(0, yBase - height * 0.16, 0);
    deckG.add(skirt);

    // Main riveted structural slab
    const slab = new THREE.Mesh(
      new THREE.BoxGeometry(w, height * 0.38, w),
      ironMainMat,
    );
    slab.position.set(0, yBase + height * 0.19, 0);
    deckG.add(slab);

    // Upper promenade cornice flange
    const cornice = new THREE.Mesh(
      new THREE.BoxGeometry(w * 1.07, height * 0.24, w * 1.07),
      ironTrimMat,
    );
    cornice.position.set(0, yBase + height * 0.5, 0);
    deckG.add(cornice);

    // Snow drift blanket along overhanging ledge
    const snowRim = new THREE.Mesh(
      new THREE.BoxGeometry(w * 1.09, 0.0038, w * 1.09),
      snowMat,
    );
    snowRim.position.set(0, yBase + height * 0.63, 0);
    deckG.add(snowRim);

    // Recessed glass pavilion with warm amber illuminated gallery windows
    if (withGalleryWindows) {
      const pavW = w * 0.84;
      const pavH = height * 0.92;
      const pav = new THREE.Mesh(
        new THREE.BoxGeometry(pavW, pavH, pavW),
        ironDarkMat,
      );
      pav.position.set(0, yBase + height * 0.96, 0);
      deckG.add(pav);

      // Pavilion upper snow-capped roof rim
      const pavRoof = new THREE.Mesh(
        new THREE.BoxGeometry(pavW * 1.06, height * 0.18, pavW * 1.06),
        ironTrimMat,
      );
      pavRoof.position.set(0, yBase + height * 1.46, 0);
      deckG.add(pavRoof);
      const pavSnow = new THREE.Mesh(
        new THREE.BoxGeometry(pavW * 1.07, 0.0032, pavW * 1.07),
        snowMat,
      );
      pavSnow.position.set(0, yBase + height * 1.56, 0);
      deckG.add(pavSnow);

      // Warm glowing amber window panels on all four facades
      const winH = pavH * 0.54;
      const winW = (pavW * 0.82) / windowPanelsPerSide;
      for (let side = 0; side < 4; side++) {
        const winStrip = new THREE.Group();
        winStrip.rotation.y = side * Math.PI * 0.5;
        for (let k = 0; k < windowPanelsPerSide; k++) {
          const offset = (k - (windowPanelsPerSide - 1) * 0.5) * (pavW * 0.9 / windowPanelsPerSide);
          const pane = new THREE.Mesh(
            new THREE.BoxGeometry(winW * 0.72, winH, 0.0025),
            amberGlowMat,
          );
          pane.position.set(offset, yBase + height * 0.98, pavW * 0.5 + 0.0005);
          winStrip.add(pane);
        }
        deckG.add(winStrip);
      }
    }

    // Perimeter iron balustrade railing + posts
    const railH = height * 0.42;
    const railR = halfW * 1.03;
    const railY = yBase + height * 0.63 + railH;
    const postCount = Math.max(4, Math.round(halfW * 95));
    for (let s = 0; s < 4; s++) {
      const a0 = new THREE.Vector3(-railR, railY, railR);
      const b0 = new THREE.Vector3(railR, railY, railR);
      const rot = new THREE.Euler(0, s * Math.PI * 0.5, 0);
      trimBeams.push({
        a: a0.clone().applyEuler(rot),
        b: b0.clone().applyEuler(rot),
        thickness: 0.0022,
      });
      for (let p = 0; p <= postCount; p++) {
        const u = p / postCount;
        const px = THREE.MathUtils.lerp(-railR, railR, u);
        const pb = new THREE.Vector3(px, yBase + height * 0.62, railR).applyEuler(rot);
        const pt = new THREE.Vector3(px, railY, railR).applyEuler(rot);
        trimBeams.push({ a: pb, b: pt, thickness: 0.0018 });
      }
    }

    // Delicate amber under-deck uplight strips
    for (let s = 0; s < 4; s++) {
      const strip = new THREE.Mesh(
        new THREE.BoxGeometry(w * 0.76, height * 0.14, 0.003),
        amberGlowMat,
      );
      const rot = s * Math.PI * 0.5;
      strip.rotation.y = rot;
      strip.position.set(
        Math.sin(rot) * (halfW * 0.99),
        yBase + height * 0.16,
        Math.cos(rot) * (halfW * 0.99),
      );
      deckG.add(strip);
    }

    return deckG;
  };

  root.add(buildObservationDeck(DECK1_Y, 0.118, 0.02, true, 7));
  root.add(buildObservationDeck(DECK2_Y, 0.068, 0.016, true, 5));

  // ── 5. Upper unified tapering lattice shaft (Deck 2 -> Deck 3) ──
  const upperLevels = [
    DECK2_Y + 0.024,
    0.435,
    0.5,
    0.562,
    0.622,
    0.678,
    0.732,
    0.785,
    DECK3_Y,
  ];
  for (let i = 0; i < upperLevels.length - 1; i++) {
    const t0 = upperLevels[i];
    const t1 = upperLevels[i + 1];
    const c0 = getShaftCorners(t0);
    const c1 = getShaftCorners(t1);
    const chordW = THREE.MathUtils.lerp(0.0072, 0.0036, i / (upperLevels.length - 1));
    const braceW = THREE.MathUtils.lerp(0.0028, 0.0017, i / (upperLevels.length - 1));

    for (let f = 0; f < 4; f++) {
      const nf = (f + 1) % 4;
      // Outer corner girder chord
      mainBeams.push({ a: c0[f], b: c1[f], thickness: chordW });
      // Horizontal floor framing ring
      trimBeams.push({ a: c1[f], b: c1[nf], thickness: braceW * 1.15 });
      // Crisp X-bracing diagonals on all four faces
      latticeBeams.push({ a: c0[f], b: c1[nf], thickness: braceW });
      latticeBeams.push({ a: c0[nf], b: c1[f], thickness: braceW });
    }
  }

  // Central dark elevator core column running up through Deck 2..Deck 3
  const coreH = DECK3_Y - DECK2_Y;
  const coreShaft = new THREE.Mesh(
    new THREE.BoxGeometry(0.016, coreH, 0.016),
    ironDarkMat,
  );
  coreShaft.position.set(0, DECK2_Y + coreH * 0.5, 0);
  root.add(coreShaft);

  // Mid-shaft horizontal maintenance rings catching frost & snow
  for (const ringT of [0.5, 0.678]) {
    const rh = outerHalfAt(ringT) * 2.08;
    const ring = new THREE.Mesh(
      new THREE.BoxGeometry(rh, 0.0045, rh),
      ironTrimMat,
    );
    ring.position.set(0, ringT, 0);
    root.add(ring);
    const rSnow = new THREE.Mesh(
      new THREE.BoxGeometry(rh * 1.03, 0.0022, rh * 1.03),
      snowMat,
    );
    rSnow.position.set(0, ringT + 0.0032, 0);
    root.add(rSnow);
  }

  // ── 6. Third Observation Deck, Summit Lantern Gallery & Cupola ──
  const d3Flare = new THREE.Mesh(
    new THREE.CylinderGeometry(0.032, 0.02, 0.016, 4),
    ironDarkMat,
  );
  d3Flare.rotation.y = Math.PI * 0.25;
  d3Flare.position.set(0, DECK3_Y + 0.004, 0);
  root.add(d3Flare);

  root.add(buildObservationDeck(DECK3_Y + 0.01, 0.029, 0.011, false, 4));

  // Warm illuminated summit lantern room (seated flush onto Deck 3)
  const lanternBody = new THREE.Mesh(
    new THREE.CylinderGeometry(0.022, 0.024, 0.028, 8),
    ironMainMat,
  );
  lanternBody.position.set(0, DECK3_Y + 0.03, 0);
  root.add(lanternBody);

  const lanternGlow = new THREE.Mesh(
    new THREE.CylinderGeometry(0.023, 0.0235, 0.011, 8),
    amberGlowMat,
  );
  lanternGlow.position.set(0, DECK3_Y + 0.031, 0);
  root.add(lanternGlow);

  // Upper domed observation cupola + frost cap
  const cupola = new THREE.Mesh(
    new THREE.SphereGeometry(0.0225, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.55),
    ironTrimMat,
  );
  cupola.position.set(0, DECK3_Y + 0.043, 0);
  root.add(cupola);

  const cupolaSnow = new THREE.Mesh(
    new THREE.SphereGeometry(0.023, 14, 8, 0, Math.PI * 2, 0, Math.PI * 0.36),
    snowMat,
  );
  cupolaSnow.position.set(0, DECK3_Y + 0.0445, 0);
  root.add(cupolaSnow);

  // ── 7. Antenna Mast / Spire & Collar Rings ──
  const spireBaseY = CUPOLA_TOP_Y - 0.01;
  const spireH = SPIRE_TOP_Y - spireBaseY;
  const lowerMast = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0046, 0.0095, spireH * 0.5, 10),
    ironMainMat,
  );
  lowerMast.position.set(0, spireBaseY + spireH * 0.25, 0);
  root.add(lowerMast);

  const upperMast = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0014, 0.0044, spireH * 0.52, 8),
    ironTrimMat,
  );
  upperMast.position.set(0, spireBaseY + spireH * 0.74, 0);
  root.add(upperMast);

  // Tiny radio dish collars along the spire
  for (const frac of [0.22, 0.44, 0.66, 0.82]) {
    const cy = spireBaseY + spireH * frac;
    const rad = THREE.MathUtils.lerp(0.012, 0.0045, frac);
    const collar = new THREE.Mesh(
      new THREE.CylinderGeometry(rad, rad * 1.05, 0.0032, 10),
      ironDarkMat,
    );
    collar.position.set(0, cy, 0);
    root.add(collar);
  }

  // ── 8. Glowing Amber Aviation Beacon + Subtle Spotlight Glow Planes ──
  const beacon = new THREE.Mesh(
    new THREE.SphereGeometry(0.0095, 12, 10),
    beaconMat,
  );
  beacon.position.set(0, SPIRE_TOP_Y + 0.006, 0);
  root.add(beacon);

  const glowTex = makeSoftGlowTexture("#ffb84d");
  if (glowTex) {
    const haloMat = new THREE.MeshBasicMaterial({
      map: glowTex,
      transparent: true,
      opacity: 0.78,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const haloFront = new THREE.Mesh(new THREE.PlaneGeometry(0.11, 0.11), haloMat);
    haloFront.position.set(0, SPIRE_TOP_Y + 0.006, 0);
    root.add(haloFront);

    const haloSide = haloFront.clone();
    haloSide.rotation.y = Math.PI * 0.5;
    root.add(haloSide);

    // Subtle warm gallery glow sheets around Deck 1 and Deck 3
    const deckHaloMat = new THREE.MeshBasicMaterial({
      map: glowTex,
      transparent: true,
      opacity: 0.24,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const d1Glow = new THREE.Mesh(new THREE.PlaneGeometry(0.29, 0.12), deckHaloMat);
    d1Glow.position.set(0, DECK1_Y + 0.016, 0);
    root.add(d1Glow);

    const d3Glow = new THREE.Mesh(new THREE.PlaneGeometry(0.12, 0.09), deckHaloMat);
    d3Glow.position.set(0, DECK3_Y + 0.036, 0);
    root.add(d3Glow);
  }

  // Twin faint warm searchlight beams sweeping gently outward from the summit lantern
  const beamGeo = new THREE.PlaneGeometry(0.022, 0.42);
  beamGeo.translate(0, 0.21, 0);
  const beamMat = new THREE.MeshBasicMaterial({
    color: 0xffc66e,
    transparent: true,
    opacity: 0.11,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  for (const ang of [-1.22, 1.18]) {
    const beam = new THREE.Mesh(beamGeo, beamMat);
    beam.position.set(0, DECK3_Y + 0.036, 0);
    beam.rotation.z = ang;
    beam.rotation.y = ang > 0 ? 0.18 : -0.14;
    root.add(beam);
  }

  // Attach instanced wrought-iron latticework (only 3 draw calls for hundreds of struts!)
  root.add(createBatchedBeams(mainBeams, ironMainMat, "eiffel_main_chords"));
  root.add(createBatchedBeams(latticeBeams, ironDarkMat, "eiffel_lattice_bracing"));
  root.add(createBatchedBeams(trimBeams, ironTrimMat, "eiffel_horizontal_rings"));

  return root;
}

// ── Procedural Scenery Chunks: Alpine Viaducts, Haussmann Ruins, Pines & Cypresses ──
function addPineOrCypress(
  group: THREE.Group,
  rng: () => number,
  x: number,
  z: number,
  isCypress: boolean,
  barkMat: THREE.Material,
  needleMat: THREE.Material,
  snowMat: THREE.Material,
) {
  const h = isCypress ? 4.4 + rng() * 3.8 : 4.2 + rng() * 4.5;
  const trunkH = h * (isCypress ? 0.2 : 0.28);
  const trunk = new THREE.Mesh(
    new THREE.CylinderGeometry(0.16, 0.28, trunkH + 1.0, 6),
    barkMat,
  );
  trunk.position.set(x, trunkH * 0.5 - 0.5, z);
  group.add(trunk);

  if (isCypress) {
    const foliage = new THREE.Mesh(
      new THREE.ConeGeometry(0.68 + rng() * 0.24, h * 0.85, 7),
      needleMat,
    );
    foliage.position.set(x, trunkH + h * 0.36, z);
    group.add(foliage);

    const snowCap = new THREE.Mesh(
      new THREE.ConeGeometry(0.45, h * 0.32, 7),
      snowMat,
    );
    snowCap.position.set(x, trunkH + h * 0.65, z);
    group.add(snowCap);
  } else {
    const tiers = 3;
    for (let t = 0; t < tiers; t++) {
      const ty = trunkH + h * (0.16 + t * 0.22);
      const rad = Math.min(2.15, (1.85 - t * 0.44) * (h / 6.5));
      const cone = new THREE.Mesh(
        new THREE.ConeGeometry(rad, h * 0.38, 7),
        needleMat,
      );
      cone.position.set(x, ty, z);
      group.add(cone);

      const cap = new THREE.Mesh(
        new THREE.ConeGeometry(rad * 0.72, h * 0.14, 7),
        snowMat,
      );
      cap.position.set(x, ty + h * 0.13, z);
      group.add(cap);
    }
  }
}

function addHaussmannRuin(
  group: THREE.Group,
  rng: () => number,
  x: number,
  z: number,
  side: -1 | 1,
  stoneMat: THREE.Material,
  slateMat: THREE.Material,
  snowMat: THREE.Material,
  windowDarkMat: THREE.Material,
  windowAmberMat: THREE.Material,
) {
  const bGroup = new THREE.Group();
  const w = 4.6 + rng() * 2.2;
  const d = 3.6 + rng() * 1.4;
  const h = 5.4 + rng() * 3.8;

  // Main limestone facade descending solidly to y = -1.0
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(w, h + 1.0, d),
    stoneMat,
  );
  body.position.set(0, h * 0.5 - 0.5, 0);
  bGroup.add(body);

  // Horizontal string-course stone ledges
  for (const frac of [0.35, 0.72, 1.0]) {
    const ledge = new THREE.Mesh(
      new THREE.BoxGeometry(w + 0.28, 0.22, d + 0.28),
      stoneMat,
    );
    ledge.position.set(0, h * frac, 0);
    bGroup.add(ledge);
    if (frac === 1.0) {
      const lSnow = new THREE.Mesh(
        new THREE.BoxGeometry(w + 0.32, 0.14, d + 0.32),
        snowMat,
      );
      lSnow.position.set(0, h + 0.17, 0);
      bGroup.add(lSnow);
    }
  }

  // Steep sloped zinc-slate Haussmann mansard roof
  const roofH = 2.0 + rng() * 0.7;
  const roof = new THREE.Mesh(
    new THREE.CylinderGeometry(
      Math.max(w, d) * 0.4,
      Math.max(w, d) * 0.68,
      roofH,
      4,
    ),
    slateMat,
  );
  roof.rotation.y = Math.PI * 0.25;
  roof.scale.set(w / Math.max(w, d), 1, d / Math.max(w, d));
  roof.position.set(0, h + roofH * 0.5, 0);
  bGroup.add(roof);

  // Thick blanket of snow atop mansard crown
  const roofSnow = new THREE.Mesh(
    new THREE.BoxGeometry(w * 0.58, 0.26, d * 0.58),
    snowMat,
  );
  roofSnow.position.set(0, h + roofH + 0.08, 0);
  bGroup.add(roofSnow);

  // Tall Parisian chimney stack
  const chim = new THREE.Mesh(
    new THREE.BoxGeometry(0.65, 1.8, 0.9),
    stoneMat,
  );
  chim.position.set((rng() - 0.5) * (w * 0.55), h + roofH + 0.45, 0);
  bGroup.add(chim);

  // Shuttered windows facing toward the train tracks (local -Z if side=1, +Z if side=-1)
  const cols = 3;
  const rows = 2 + (h > 7.2 ? 1 : 0);
  const faceZ = side === 1 ? -d * 0.5 - 0.04 : d * 0.5 + 0.04;
  for (let r = 0; r < rows; r++) {
    const wy = 1.6 + r * ((h - 2.2) / Math.max(1, rows));
    for (let c = 0; c < cols; c++) {
      const wx = (c - 1) * (w * 0.28);
      const isLit = rng() < 0.2;
      const pane = new THREE.Mesh(
        new THREE.BoxGeometry(0.68, 1.15, 0.12),
        isLit ? windowAmberMat : windowDarkMat,
      );
      pane.position.set(wx, wy, faceZ);
      bGroup.add(pane);
    }
  }

  // Slight post-collapse lean
  bGroup.position.set(x, 0, z);
  bGroup.rotation.y = (rng() - 0.5) * 0.16;
  bGroup.rotation.z = (rng() - 0.5) * 0.035;
  group.add(bGroup);
}

function addAlpineViaductArch(
  group: THREE.Group,
  rng: () => number,
  x: number,
  z: number,
  stoneMat: THREE.Material,
  darkStoneMat: THREE.Material,
  snowMat: THREE.Material,
) {
  const vGroup = new THREE.Group();
  const span = 6.4;
  const pierW = 1.5;
  const depth = 2.6;
  const deckY = 5.8 + rng() * 1.6;

  // Two masonry piers extending safely below ground to y = -1.0
  for (const sx of [-1, 1] as const) {
    const pier = new THREE.Mesh(
      new THREE.BoxGeometry(pierW, deckY + 1.0, depth),
      stoneMat,
    );
    pier.position.set(sx * (span * 0.5), deckY * 0.5 - 0.5, 0);
    vGroup.add(pier);

    // Cutwater buttress pilaster
    const butt = new THREE.Mesh(
      new THREE.BoxGeometry(pierW * 0.65, deckY * 0.62 + 1.0, depth + 0.55),
      darkStoneMat,
    );
    butt.position.set(sx * (span * 0.5), deckY * 0.31 - 0.5, 0);
    vGroup.add(butt);
  }

  // Upper lintel deck spanning between piers
  const bridgeLen = span + pierW * 1.15;
  const deck = new THREE.Mesh(
    new THREE.BoxGeometry(bridgeLen, 1.35, depth + 0.3),
    stoneMat,
  );
  deck.position.set(0, deckY + 0.45, 0);
  vGroup.add(deck);

  // Semicircular masonry arch voussoir ring segments
  const archR = span * 0.5 - pierW * 0.42;
  const springY = deckY - archR * 0.85;
  const segs = 9;
  for (let i = 0; i < segs; i++) {
    const a = ((i + 0.5) / segs) * Math.PI;
    const vx = Math.cos(a) * archR;
    const vy = springY + Math.sin(a) * archR * 0.85;
    const voussoir = new THREE.Mesh(
      new THREE.BoxGeometry(0.95, 0.72, depth * 0.92),
      darkStoneMat,
    );
    voussoir.position.set(vx, vy, 0);
    voussoir.rotation.z = a - Math.PI * 0.5;
    vGroup.add(voussoir);
  }

  // Heavy Alpine snow cornice capping the parapet
  const capSnow = new THREE.Mesh(
    new THREE.BoxGeometry(bridgeLen + 0.25, 0.42, depth + 0.55),
    snowMat,
  );
  capSnow.position.set(0, deckY + 1.28, 0);
  vGroup.add(capSnow);

  vGroup.position.set(x, 0, z);
  group.add(vGroup);
}

function buildSceneryChunk(chunkIndex: number, side: -1 | 1): THREE.Group {
  const group = new THREE.Group();
  group.name = `europe_chunk_${chunkIndex}_${side > 0 ? "pos" : "neg"}`;
  const seed = Math.imul(chunkIndex + 1013, 0x9e3779b1) ^ Math.imul(side + 3, 0x85ebca6b);
  const rng = mulberry32(seed);

  const stoneMat = new THREE.MeshStandardMaterial({
    color: 0x868c92,
    roughness: 0.9,
    metalness: 0.04,
  });
  const darkStoneMat = new THREE.MeshStandardMaterial({
    color: 0x5c626a,
    roughness: 0.92,
    metalness: 0.05,
  });
  const slateMat = new THREE.MeshStandardMaterial({
    color: 0x353f49,
    roughness: 0.72,
    metalness: 0.18,
  });
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xdde7f0,
    roughness: 0.92,
    metalness: 0.02,
  });
  const barkMat = new THREE.MeshStandardMaterial({
    color: 0x382c25,
    roughness: 0.95,
  });
  const needleMat = new THREE.MeshStandardMaterial({
    color: 0x1a2e29,
    roughness: 0.9,
  });
  const windowDarkMat = new THREE.MeshStandardMaterial({
    color: 0x19202a,
    roughness: 0.45,
    metalness: 0.35,
  });
  const windowAmberMat = new THREE.MeshStandardMaterial({
    color: 0xffbe63,
    emissive: 0xff9b2d,
    emissiveIntensity: 1.5,
    roughness: 0.3,
  });
  const lampIronMat = new THREE.MeshStandardMaterial({
    color: 0x262d32,
    metalness: 0.65,
    roughness: 0.5,
  });

  // Ground snowdrift skirt strictly at |z| >= 11.5 (base anchored at y = -1.0)
  const driftCount = 2;
  for (let i = 0; i < driftCount; i++) {
    const r = 2.4 + rng() * 1.4;
    const drift = new THREE.Mesh(
      new THREE.CylinderGeometry(r * 0.62, r, 1.85, 8),
      snowMat,
    );
    const dx = -5.5 + i * 10.5 + (rng() - 0.5) * 2.0;
    const clampX = THREE.MathUtils.clamp(dx, -8.9 + r, 8.9 - r);
    const dz = side * (12.2 + r + rng() * 4.5);
    drift.position.set(clampX, -0.08, dz);
    group.add(drift);
  }

  // Primary architectural archetype alternates cleanly per chunk
  const archetype = ((chunkIndex % 3) + 3) % 3;
  if (archetype === 0) {
    // Haussmann mansard roof ruin centered inside X ∈ [-4.5, 4.5], |z| >= 15.8
    addHaussmannRuin(
      group,
      rng,
      (rng() - 0.5) * 4.2,
      side * (16.5 + rng() * 4.8),
      side,
      stoneMat,
      slateMat,
      snowMat,
      windowDarkMat,
      windowAmberMat,
    );
    // Flanking European cypresses & Alpine pines
    addPineOrCypress(group, rng, -6.2, side * (13.6 + rng() * 2.0), true, barkMat, needleMat, snowMat);
    addPineOrCypress(group, rng, 6.2, side * (13.8 + rng() * 2.5), false, barkMat, needleMat, snowMat);
  } else if (archetype === 1) {
    // Alpine stone viaduct arches set well back behind pine clusters
    addAlpineViaductArch(
      group,
      rng,
      0,
      side * (21.5 + rng() * 5.0),
      stoneMat,
      darkStoneMat,
      snowMat,
    );
    const trees = 3 + Math.floor(rng() * 2);
    for (let i = 0; i < trees; i++) {
      const tx = THREE.MathUtils.clamp(-6.2 + i * 3.8 + (rng() - 0.5) * 1.2, -6.5, 6.5);
      const tz = side * (13.5 + rng() * 3.4);
      addPineOrCypress(group, rng, tx, tz, i % 2 === 0, barkMat, needleMat, snowMat);
    }
  } else {
    // Mixed Paris Basin grove + smaller ruined mansard corner + frosted streetlamp
    addHaussmannRuin(
      group,
      rng,
      (side === 1 ? 1 : -1) * 2.2,
      side * (19.5 + rng() * 4.0),
      side,
      stoneMat,
      slateMat,
      snowMat,
      windowDarkMat,
      windowAmberMat,
    );
    for (let i = 0; i < 4; i++) {
      const tx = THREE.MathUtils.clamp(-6.4 + i * 3.4 + (rng() - 0.5) * 1.1, -6.5, 6.5);
      const tz = side * (13.6 + rng() * 4.8);
      addPineOrCypress(group, rng, tx, tz, rng() < 0.48, barkMat, needleMat, snowMat);
    }
  }

  // Occasional frosted cast-iron Parisian streetlamp near track embankment (safely at |z| >= 11.8)
  if (rng() < 0.65) {
    const lx = (rng() - 0.5) * 11.0;
    const lz = side * (12.0 + rng() * 1.8);
    const pole = new THREE.Mesh(
      new THREE.CylinderGeometry(0.08, 0.14, 4.4, 6),
      lampIronMat,
    );
    pole.position.set(lx, 1.2, lz); // Extends down to y = -1.0
    group.add(pole);

    const globe = new THREE.Mesh(
      new THREE.SphereGeometry(0.24, 8, 8),
      rng() < 0.55 ? windowAmberMat : windowDarkMat,
    );
    globe.position.set(lx, 3.55, lz);
    group.add(globe);

    const lCap = new THREE.Mesh(
      new THREE.ConeGeometry(0.32, 0.25, 6),
      snowMat,
    );
    lCap.position.set(lx, 3.85, lz);
    group.add(lCap);
  }

  return group;
}

export const europeContinent: ContinentModule = {
  config,
  buildLandmark,
  buildSceneryChunk,
};
