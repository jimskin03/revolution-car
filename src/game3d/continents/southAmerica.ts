import * as THREE from "three";
import type { ContinentConfig, ContinentModule } from "./types";

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

const config: ContinentConfig = {
  id: "south_america",
  name: "South America",
  region: "Corcovado Crest · Andean Spine",
  icon: "⛰️",
  landmarkName: "Christ the Redeemer & Machu Picchu",
  landmarkTagline:
    "Outstretched soapstone arms stand sentinel above frosted Inca terraces",
  landmarkAssetId: "landmark_south_america",
  landmarkScale: 56,
  landmarkZ: -50,
  hasViaductBridge: false,
  auroraBase: 0.05,
  starsVisible: true,
  sky: {
    top: [14, 16, 44],
    mid: [34, 52, 74],
    horizon: [158, 168, 142],
    haze: [118, 134, 138],
    ground: [
      [148, 158, 162],
      [86, 98, 98],
      [46, 56, 58],
    ],
  },
  baseTempC: [-38, -18],
  weatherWeights: {
    clear: 0.28,
    snow: 0.28,
    icestorm: 0.18,
    whiteout: 0.14,
    coldsnap: 0.12,
  },
  eventSeeds: [
    {
      id: "sa_corcovado_beacon",
      kicker: "CORCOVADO RIDGE · SIGNAL",
      title: "The Uplights Still Burn",
      body: "High above the cloud sea, someone wired a wind-turbine relay to Christ the Redeemer's floodlights. Below the outstretched soapstone arms, warm amber lamps pulse three times—an old maritime distress code from the high cordillera.",
      choices: [
        {
          label: "Stop at the saddle & haul aboard survivors",
          detail: "Risk the cold stop for mountaineers sheltering in the chapel base",
          pop: 6,
          res: { food: -8, medicine: -5, morale: 10 },
          faction: { commons: 7, rear: 5, directorate: -4 },
        },
        {
          label: "Salvage the wind-relay copper & batteries",
          detail: "Leave the ridge dark, harvest high-grade electrical parts",
          res: { parts: 14, heat: 5, morale: -7 },
          faction: { guild: 6, independents: 4, commons: -5 },
        },
      ],
    },
    {
      id: "sa_inca_seed_vault",
      kicker: "SACRED VALLEY · TERRACES",
      title: "Frosted Andenes of Machu Picchu",
      body: "Beneath the snow-draped ashlar terraces, your scouts uncover sealed ceramic amphorae packed with high-altitude quinoa, freeze-hardy potato tubers, and dry alpaca wool—preserved for centuries in the thin Andean cold.",
      choices: [
        {
          label: "Share the harvest across every carriage",
          detail: "Boost rations and warmth for the whole consist",
          res: { food: 16, heat: 4, morale: 6 },
          faction: { commons: 8, rear: 6, directorate: -3 },
        },
        {
          label: "Reserve seeds strictly for the Agri racks",
          detail: "Long-term cultivar yield & disciplined rationing",
          res: { food: 9, medicine: 6, order: 5 },
          faction: { directorate: 5, guild: 5, rear: -5 },
        },
      ],
    },
    {
      id: "sa_condor_pass_ice",
      kicker: "ANDEAN SPINE · VIADUCT",
      title: "Condor Pass Shear Ice",
      body: "Downdrafts off the cordillera coat the overhead catenaries and bogie linkages in blue Andean rime. Ahead, the stone archway clinging to the cliff wall marks the tightest switchback on the continent.",
      choices: [
        {
          label: "Bleed reactor steam to de-ice the rails",
          detail: "Burn heat now to preserve hull & running gear",
          res: { heat: -10, water: -4, order: 4 },
          condAll: 4,
          faction: { guild: 6, directorate: 3 },
        },
        {
          label: "Push hard through the ice curtain",
          detail: "Save precious heat; absorb heavy suspension strain",
          res: { parts: -9, morale: -4, heat: 6 },
          condAll: -5,
          faction: { independents: 5, guild: -6 },
        },
      ],
    },
    {
      id: "sa_araucaria_hermits",
      kicker: "HIGHLAND GROVE · ENCOUNTER",
      title: "Keepers of the Monkey Puzzle",
      body: "In a sheltered bowl ringed by frost-rimed araucaria trees, an Andean radio guild trades resin pitch, smoked charqui, and altitude fever tinctures for machine bearings and clean water.",
      choices: [
        {
          label: "Trade spare bearings for medicine & pitch",
          detail: "Fair exchange strengthens goodwill and infirmary stock",
          res: { parts: -8, water: -6, medicine: 13, food: 6 },
          faction: { independents: 7, commons: 4 },
        },
        {
          label: "Levy a transit toll under Directorate guard",
          detail: "Requisition supplies while keeping our parts intact",
          res: { medicine: 9, order: 6, morale: -8 },
          faction: { directorate: 6, rear: -5, independents: -8 },
        },
      ],
    },
  ],
};

function createGlowTexture(): THREE.CanvasTexture {
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    const grad = ctx.createRadialGradient(
      size / 2,
      size / 2,
      2,
      size / 2,
      size / 2,
      size / 2
    );
    grad.addColorStop(0, "rgba(255, 224, 152, 0.92)");
    grad.addColorStop(0.28, "rgba(255, 204, 110, 0.45)");
    grad.addColorStop(0.62, "rgba(255, 178, 86, 0.14)");
    grad.addColorStop(1, "rgba(255, 165, 70, 0.0)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

interface SceneryMaterials {
  graniteDark: THREE.MeshStandardMaterial;
  graniteMid: THREE.MeshStandardMaterial;
  ashlarStone: THREE.MeshStandardMaterial;
  ashlarDark: THREE.MeshStandardMaterial;
  snowCap: THREE.MeshStandardMaterial;
  mossSlate: THREE.MeshStandardMaterial;
  trunk: THREE.MeshStandardMaterial;
  araucariaFoliage: THREE.MeshStandardMaterial;
  rimeFrost: THREE.MeshStandardMaterial;
}

let cachedSceneryMats: SceneryMaterials | null = null;
let cachedGlowTex: THREE.CanvasTexture | null = null;

function getSceneryMaterials(): SceneryMaterials {
  if (cachedSceneryMats) return cachedSceneryMats;
  cachedSceneryMats = {
    graniteDark: new THREE.MeshStandardMaterial({
      color: 0x353e46,
      roughness: 0.9,
      metalness: 0.06,
      flatShading: true,
    }),
    graniteMid: new THREE.MeshStandardMaterial({
      color: 0x4d565e,
      roughness: 0.86,
      metalness: 0.05,
      flatShading: true,
    }),
    ashlarStone: new THREE.MeshStandardMaterial({
      color: 0x767268,
      roughness: 0.92,
      metalness: 0.04,
      flatShading: true,
    }),
    ashlarDark: new THREE.MeshStandardMaterial({
      color: 0x524f49,
      roughness: 0.94,
      metalness: 0.03,
      flatShading: true,
    }),
    snowCap: new THREE.MeshStandardMaterial({
      color: 0xdce6ed,
      roughness: 0.88,
      metalness: 0.02,
      flatShading: true,
    }),
    mossSlate: new THREE.MeshStandardMaterial({
      color: 0x3b4e44,
      roughness: 0.95,
      metalness: 0.02,
      flatShading: true,
    }),
    trunk: new THREE.MeshStandardMaterial({
      color: 0x3f332c,
      roughness: 0.95,
      metalness: 0.02,
    }),
    araucariaFoliage: new THREE.MeshStandardMaterial({
      color: 0x263f38,
      roughness: 0.9,
      metalness: 0.02,
      flatShading: true,
    }),
    rimeFrost: new THREE.MeshStandardMaterial({
      color: 0xcfe0e8,
      roughness: 0.85,
      metalness: 0.04,
      flatShading: true,
    }),
  };
  return cachedSceneryMats;
}

/** Displace a cone/cylinder geometry radially with deterministic craggy facets. */
function craggyRockGeo(
  radiusTop: number,
  radiusBottom: number,
  height: number,
  radialSegs: number,
  heightSegs: number,
  seed: number,
  roughness: number
): THREE.BufferGeometry {
  const geo = new THREE.CylinderGeometry(
    radiusTop,
    radiusBottom,
    height,
    radialSegs,
    heightSegs
  );
  const pos = geo.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const r = Math.hypot(x, z);
    if (r < 0.0005) continue;
    const ny = (y + height * 0.5) / Math.max(height, 0.0001);
    const ang = Math.atan2(z, x);
    // Keep base skirt broad while carving sharper granite ridges on mid/upper cliff face
    const ridge =
      0.5 * Math.sin(ang * 3 + seed * 1.7) +
      0.32 * Math.cos(ang * 5 - ny * 2.8 + seed * 0.9) +
      0.18 * (seeded(i * 7 + seed * 31) * 2 - 1);
    // Flatten slightly on the +Z front side for Corcovado's iconic vertical granite face
    const faceFlatten = z > 0 && ny > 0.25 && ny < 0.88 ? 0.86 : 1.0;
    const scale = Math.max(0.45, 1 + ridge * roughness * (0.45 + 0.55 * (1 - ny * 0.35)));
    pos.setX(i, x * scale);
    pos.setZ(i, z * scale * faceFlatten);
  }
  geo.computeVertexNormals();
  return geo;
}

/** Tiny snow-dusted Inca ashlar gable temple house perched on Machu Picchu terraces. */
function buildIncaHouse(
  w: number,
  h: number,
  d: number,
  stoneMat: THREE.Material,
  darkMat: THREE.Material,
  snowMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();

  // Slightly battered wall body
  const wallGeo = new THREE.CylinderGeometry(w * 0.48, w * 0.54, h, 4);
  wallGeo.rotateY(Math.PI / 4);
  wallGeo.scale(1, 1, d / w);
  const walls = new THREE.Mesh(wallGeo, stoneMat);
  walls.position.y = h * 0.5;
  g.add(walls);

  // Dark recessed trapezoidal doorway silhouette on +Z face
  const door = new THREE.Mesh(
    new THREE.BoxGeometry(w * 0.22, h * 0.56, d * 0.14),
    darkMat
  );
  door.position.set(0, h * 0.3, d * 0.47);
  g.add(door);

  // Triangular pitched gable roof (stone eaves + snow cap)
  const roofH = h * 0.88;
  const roofShape = new THREE.Shape();
  roofShape.moveTo(-d * 0.58, 0);
  roofShape.lineTo(d * 0.58, 0);
  roofShape.lineTo(0, roofH);
  roofShape.closePath();

  const roofGeo = new THREE.ExtrudeGeometry(roofShape, {
    depth: w * 1.08,
    bevelEnabled: false,
  });
  roofGeo.translate(0, 0, -w * 0.54);
  roofGeo.rotateY(Math.PI / 2);
  const roof = new THREE.Mesh(roofGeo, darkMat);
  roof.position.y = h * 0.92;
  g.add(roof);

  const snowCapShape = new THREE.Shape();
  snowCapShape.moveTo(-d * 0.6, 0.002);
  snowCapShape.lineTo(d * 0.6, 0.002);
  snowCapShape.lineTo(0, roofH * 1.05);
  snowCapShape.closePath();
  const snowRoofGeo = new THREE.ExtrudeGeometry(snowCapShape, {
    depth: w * 1.02,
    bevelEnabled: false,
  });
  snowRoofGeo.translate(0, 0, -w * 0.51);
  snowRoofGeo.rotateY(Math.PI / 2);
  const snowRoof = new THREE.Mesh(snowRoofGeo, snowMat);
  snowRoof.position.y = h * 0.96;
  g.add(snowRoof);

  return g;
}

/** Build Christ the Redeemer atop Corcovado Peak flanked by Machu Picchu Terraces. */
function buildLandmark(): THREE.Group {
  const root = new THREE.Group();
  root.name = "landmark_south_america";

  const modelGroup = new THREE.Group();
  root.add(modelGroup);

  const graniteDark = new THREE.MeshStandardMaterial({
    color: 0x323a42,
    roughness: 0.9,
    metalness: 0.06,
    flatShading: true,
  });
  const graniteMid = new THREE.MeshStandardMaterial({
    color: 0x4c555e,
    roughness: 0.85,
    metalness: 0.05,
    flatShading: true,
  });
  const graniteLedge = new THREE.MeshStandardMaterial({
    color: 0x626b72,
    roughness: 0.84,
    metalness: 0.04,
    flatShading: true,
  });
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xdbe5ec,
    roughness: 0.86,
    metalness: 0.02,
    flatShading: true,
  });
  const mossMat = new THREE.MeshStandardMaterial({
    color: 0x394d42,
    roughness: 0.94,
    metalness: 0.02,
    flatShading: true,
  });
  const ashlarMat = new THREE.MeshStandardMaterial({
    color: 0x7c766b,
    roughness: 0.91,
    metalness: 0.04,
    flatShading: true,
  });
  const ashlarDarkMat = new THREE.MeshStandardMaterial({
    color: 0x524e47,
    roughness: 0.94,
    metalness: 0.03,
    flatShading: true,
  });
  const pedestalMat = new THREE.MeshStandardMaterial({
    color: 0xa2a09a,
    roughness: 0.78,
    metalness: 0.08,
    emissive: 0x5a411f,
    emissiveIntensity: 0.18,
    flatShading: true,
  });
  const soapstoneMat = new THREE.MeshStandardMaterial({
    color: 0xdfd8cb,
    roughness: 0.62,
    metalness: 0.05,
    emissive: 0xffd27d,
    emissiveIntensity: 0.28,
    flatShading: false,
  });
  const soapstoneFoldMat = new THREE.MeshStandardMaterial({
    color: 0xc8bfae,
    roughness: 0.68,
    metalness: 0.04,
    emissive: 0xe6b562,
    emissiveIntensity: 0.18,
    flatShading: true,
  });
  const uplightAmberMat = new THREE.MeshBasicMaterial({
    color: 0xffd27d,
  });

  // --- 1. CORCOVADO GRANITE SUMMIT MASSIF (y: 0 -> ~0.58) ---
  const mainPeak = new THREE.Mesh(
    craggyRockGeo(0.085, 0.44, 0.565, 13, 6, 11, 0.24),
    graniteDark
  );
  mainPeak.position.set(-0.02, 0.2825, -0.02);
  modelGroup.add(mainPeak);

  // Sheer front-facing Corcovado cliff buttress (+Z)
  const frontButtress = new THREE.Mesh(
    craggyRockGeo(0.068, 0.26, 0.5, 9, 5, 23, 0.22),
    graniteMid
  );
  frontButtress.position.set(-0.04, 0.25, 0.09);
  frontButtress.rotation.z = 0.04;
  modelGroup.add(frontButtress);

  // Flanking crag shoulders for a sweeping Andean skyline
  const shoulders: Array<{
    x: number;
    z: number;
    rt: number;
    rb: number;
    h: number;
    seed: number;
    rotZ: number;
    mat: THREE.Material;
    snow: boolean;
  }> = [
    { x: -0.34, z: -0.04, rt: 0.045, rb: 0.26, h: 0.36, seed: 31, rotZ: 0.12, mat: graniteMid, snow: true },
    { x: -0.5, z: -0.1, rt: 0.028, rb: 0.19, h: 0.24, seed: 47, rotZ: 0.18, mat: graniteDark, snow: true },
    { x: -0.19, z: -0.22, rt: 0.055, rb: 0.27, h: 0.42, seed: 53, rotZ: 0.06, mat: graniteDark, snow: true },
    { x: 0.24, z: -0.15, rt: 0.052, rb: 0.28, h: 0.38, seed: 61, rotZ: -0.09, mat: graniteMid, snow: true },
    { x: 0.44, z: -0.08, rt: 0.04, rb: 0.25, h: 0.27, seed: 73, rotZ: -0.14, mat: graniteDark, snow: true },
    { x: -0.25, z: 0.14, rt: 0.04, rb: 0.18, h: 0.22, seed: 89, rotZ: 0.08, mat: graniteLedge, snow: false },
  ];

  for (const sh of shoulders) {
    const mesh = new THREE.Mesh(
      craggyRockGeo(sh.rt, sh.rb, sh.h, 8, 4, sh.seed, 0.26),
      sh.mat
    );
    mesh.position.set(sh.x, sh.h * 0.48, sh.z);
    mesh.rotation.z = sh.rotZ;
    modelGroup.add(mesh);

    if (sh.snow) {
      const capH = sh.h * 0.34;
      const cap = new THREE.Mesh(
        craggyRockGeo(sh.rt * 0.85, sh.rb * 0.56, capH, 7, 2, sh.seed + 5, 0.18),
        snowMat
      );
      cap.position.set(sh.x, sh.h * 0.79, sh.z + 0.01);
      cap.rotation.z = sh.rotZ;
      modelGroup.add(cap);
    }
  }

  // Frost-dusted ledges and snow shoulders clinging asymmetrically to Corcovado
  const snowLedges: Array<[number, number, number, number, number, number, number]> = [
    [-0.08, 0.44, 0.08, 0.11, 0.045, 0.08, 0.22],
    [0.06, 0.39, 0.07, 0.12, 0.04, 0.09, -0.2],
    [-0.14, 0.3, 0.14, 0.14, 0.048, 0.09, 0.28],
    [0.02, 0.52, 0.04, 0.095, 0.032, 0.07, -0.1],
    [-0.04, 0.555, -0.02, 0.115, 0.025, 0.115, 0.0],
    [-0.22, 0.22, 0.06, 0.13, 0.04, 0.1, 0.18],
  ];
  for (const [lx, ly, lz, sx, sy, sz, rz] of snowLedges) {
    const ledge = new THREE.Mesh(new THREE.DodecahedronGeometry(0.5, 0), snowMat);
    ledge.scale.set(sx, sy, sz);
    ledge.position.set(lx, ly, lz);
    ledge.rotation.set(0.18, rz * 2.2, rz);
    modelGroup.add(ledge);
  }

  // Dark moss-slate lower base outcrops around the massif skirt
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 1.4 - 0.35;
    const rad = 0.3 + seeded(i * 13 + 7) * 0.2;
    const moss = new THREE.Mesh(new THREE.DodecahedronGeometry(0.11, 0), mossMat);
    moss.scale.set(1.4, 0.45, 1.0);
    moss.position.set(Math.cos(a) * rad, 0.035, Math.sin(a) * rad * 0.68);
    moss.rotation.y = a;
    modelGroup.add(moss);
  }

  // --- 2. STEPPED MACHU PICCHU STONE TERRACES (front-right & front slopes + left flank) ---
  const terraceTiers = 7;
  for (let i = 0; i < terraceTiers; i++) {
    const frac = i / (terraceTiers - 1);
    const tierY = 0.028 + i * 0.044;
    const tierH = 0.044;
    const outerR = 0.46 - frac * 0.19;
    const spanAngle = Math.PI * (0.72 - frac * 0.18);
    const wallGeo = new THREE.CylinderGeometry(
      outerR * 0.96,
      outerR,
      tierH,
      14,
      1,
      false,
      -0.38 - frac * 0.05,
      spanAngle
    );
    const wall = new THREE.Mesh(wallGeo, i % 2 === 0 ? ashlarMat : ashlarDarkMat);
    wall.position.set(0.18 - frac * 0.06, tierY, 0.05 - frac * 0.02);
    wall.scale.set(1.18, 1, 0.72);
    modelGroup.add(wall);

    // Snow-dusted terrace shelf lip
    const shelfGeo = new THREE.CylinderGeometry(
      outerR * 0.965,
      outerR * 0.975,
      0.011,
      14,
      1,
      false,
      -0.38 - frac * 0.05,
      spanAngle
    );
    const shelf = new THREE.Mesh(shelfGeo, snowMat);
    shelf.position.set(0.18 - frac * 0.06, tierY + tierH * 0.52, 0.05 - frac * 0.02);
    shelf.scale.set(1.18, 1, 0.72);
    modelGroup.add(shelf);

    // Subtle moss strip along the terrace riser edge
    if (i < 4) {
      const mossLip = new THREE.Mesh(
        new THREE.BoxGeometry(0.16 - frac * 0.04, 0.012, 0.028),
        mossMat
      );
      mossLip.position.set(0.28 - frac * 0.07, tierY + tierH * 0.42, 0.25 - frac * 0.04);
      mossLip.rotation.y = -0.35 + frac * 0.12;
      modelGroup.add(mossLip);
    }
  }

  // Secondary lower-left terrace cluster for balanced Andean ruin composition
  for (let i = 0; i < 4; i++) {
    const ty = 0.024 + i * 0.038;
    const tw = 0.26 - i * 0.035;
    const td = 0.13 - i * 0.012;
    const wall = new THREE.Mesh(
      new THREE.BoxGeometry(tw, 0.038, td),
      i % 2 === 0 ? ashlarMat : ashlarDarkMat
    );
    wall.position.set(-0.31 + i * 0.03, ty, 0.17 - i * 0.028);
    wall.rotation.y = 0.26;
    modelGroup.add(wall);

    const snowTop = new THREE.Mesh(
      new THREE.BoxGeometry(tw * 1.02, 0.009, td * 1.02),
      snowMat
    );
    snowTop.position.set(-0.31 + i * 0.03, ty + 0.022, 0.17 - i * 0.028);
    snowTop.rotation.y = 0.26;
    modelGroup.add(snowTop);
  }

  // Diagonal Inca stairway lines cutting up the front-right terraces
  const stairSteps = 12;
  for (let s = 0; s < stairSteps; s++) {
    const f = s / (stairSteps - 1);
    const step = new THREE.Mesh(
      new THREE.BoxGeometry(0.034, 0.016, 0.042),
      graniteLedge
    );
    step.position.set(
      0.24 - f * 0.16,
      0.03 + f * 0.27,
      0.34 - f * 0.17
    );
    step.rotation.y = 0.35;
    modelGroup.add(step);
  }

  // Tiny snow-dusted stone Inca gable houses & Torreón temple tower
  const houses: Array<{ x: number; y: number; z: number; w: number; h: number; d: number; ry: number }> = [
    { x: 0.37, y: 0.18, z: 0.2, w: 0.068, h: 0.038, d: 0.044, ry: -0.45 },
    { x: 0.29, y: 0.225, z: 0.15, w: 0.058, h: 0.034, d: 0.038, ry: -0.25 },
    { x: 0.21, y: 0.27, z: 0.13, w: 0.054, h: 0.032, d: 0.036, ry: -0.1 },
    { x: 0.44, y: 0.138, z: 0.14, w: 0.05, h: 0.03, d: 0.034, ry: -0.62 },
    { x: -0.29, y: 0.118, z: 0.13, w: 0.052, h: 0.032, d: 0.036, ry: 0.28 },
  ];
  for (const hSpec of houses) {
    const h = buildIncaHouse(
      hSpec.w,
      hSpec.h,
      hSpec.d,
      ashlarMat,
      ashlarDarkMat,
      snowMat
    );
    h.position.set(hSpec.x, hSpec.y, hSpec.z);
    h.rotation.y = hSpec.ry;
    modelGroup.add(h);
  }

  // Curved Sun Temple (Torreón) accent on the upper terrace shoulder
  const torreon = new THREE.Mesh(
    new THREE.CylinderGeometry(0.032, 0.036, 0.048, 10),
    ashlarMat
  );
  torreon.position.set(0.14, 0.33, 0.11);
  modelGroup.add(torreon);
  const torreonCap = new THREE.Mesh(
    new THREE.CylinderGeometry(0.034, 0.034, 0.008, 10),
    snowMat
  );
  torreonCap.position.set(0.14, 0.356, 0.11);
  modelGroup.add(torreonCap);

  // --- 3. SUMMIT DECK & OCTAGONAL ART-DECO PEDESTAL (y: 0.56 -> 0.665) ---
  const statueCenterX = -0.02;
  const statueCenterZ = -0.01;

  const summitDeck = new THREE.Mesh(
    new THREE.CylinderGeometry(0.11, 0.125, 0.024, 8),
    graniteLedge
  );
  summitDeck.position.set(statueCenterX, 0.572, statueCenterZ);
  summitDeck.rotation.y = Math.PI / 8;
  modelGroup.add(summitDeck);

  // Low parapet rim around observation deck
  const parapet = new THREE.Mesh(
    new THREE.CylinderGeometry(0.106, 0.108, 0.012, 8, 1, true),
    pedestalMat
  );
  parapet.position.set(statueCenterX, 0.588, statueCenterZ);
  parapet.rotation.y = Math.PI / 8;
  modelGroup.add(parapet);

  // Octagonal stepped Art-Deco granite pedestal
  const pedBase = new THREE.Mesh(
    new THREE.CylinderGeometry(0.068, 0.078, 0.024, 8),
    pedestalMat
  );
  pedBase.position.set(statueCenterX, 0.596, statueCenterZ);
  pedBase.rotation.y = Math.PI / 8;
  modelGroup.add(pedBase);

  const pedShaft = new THREE.Mesh(
    new THREE.CylinderGeometry(0.054, 0.062, 0.052, 8),
    pedestalMat
  );
  pedShaft.position.set(statueCenterX, 0.634, statueCenterZ);
  pedShaft.rotation.y = Math.PI / 8;
  modelGroup.add(pedShaft);

  // Art-Deco fluted vertical pilasters on pedestal faces
  for (let i = 0; i < 8; i++) {
    const ang = (i / 8) * Math.PI * 2;
    const pil = new THREE.Mesh(
      new THREE.BoxGeometry(0.008, 0.054, 0.008),
      graniteLedge
    );
    pil.position.set(
      statueCenterX + Math.cos(ang) * 0.056,
      0.632,
      statueCenterZ + Math.sin(ang) * 0.056
    );
    pil.rotation.y = -ang;
    modelGroup.add(pil);
  }

  // Pedestal cornice cap
  const pedCap = new THREE.Mesh(
    new THREE.CylinderGeometry(0.064, 0.056, 0.012, 8),
    pedestalMat
  );
  pedCap.position.set(statueCenterX, 0.664, statueCenterZ);
  pedCap.rotation.y = Math.PI / 8;
  modelGroup.add(pedCap);

  // Small recessed chapel portal on the +Z pedestal face
  const chapelDoor = new THREE.Mesh(
    new THREE.BoxGeometry(0.022, 0.032, 0.012),
    ashlarDarkMat
  );
  chapelDoor.position.set(statueCenterX, 0.606, statueCenterZ + 0.062);
  modelGroup.add(chapelDoor);

  // Warm amber floodlight uplight collar hugging the pedestal base & top ledge
  const uplightRingLow = new THREE.Mesh(
    new THREE.TorusGeometry(0.078, 0.0045, 6, 16),
    uplightAmberMat
  );
  uplightRingLow.rotation.x = Math.PI / 2;
  uplightRingLow.position.set(statueCenterX, 0.59, statueCenterZ);
  modelGroup.add(uplightRingLow);

  const uplightRingTop = new THREE.Mesh(
    new THREE.TorusGeometry(0.058, 0.004, 6, 16),
    uplightAmberMat
  );
  uplightRingTop.rotation.x = Math.PI / 2;
  uplightRingTop.position.set(statueCenterX, 0.671, statueCenterZ);
  modelGroup.add(uplightRingTop);

  // --- 4. CHRIST THE REDEEMER SOAPSTONE STATUE (y: 0.670 -> 1.000, wide outstretched arms along X) ---
  const statue = new THREE.Group();
  statue.position.set(statueCenterX, 0.67, statueCenterZ);
  modelGroup.add(statue);

  // Statue plinth base
  const plinth = new THREE.Mesh(
    new THREE.CylinderGeometry(0.036, 0.044, 0.018, 8),
    soapstoneMat
  );
  plinth.position.y = 0.009;
  statue.add(plinth);

  // Robed columnar skirt & torso
  const robeLower = new THREE.Mesh(
    new THREE.CylinderGeometry(0.028, 0.035, 0.145, 10),
    soapstoneMat
  );
  robeLower.scale.set(1.06, 1, 0.72);
  robeLower.position.y = 0.088;
  statue.add(robeLower);

  const robeUpper = new THREE.Mesh(
    new THREE.CylinderGeometry(0.034, 0.027, 0.105, 10),
    soapstoneMat
  );
  robeUpper.scale.set(1.16, 1, 0.74);
  robeUpper.position.y = 0.205;
  statue.add(robeUpper);

  // Sculpted Art-Deco vertical drapery folds along front (+Z) and back (-Z)
  for (let i = -3; i <= 3; i++) {
    const fx = i * 0.0085;
    const pleatH = 0.225 - Math.abs(i) * 0.008;
    const pleatFront = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0042, 0.0052, pleatH, 5),
      i % 2 === 0 ? soapstoneMat : soapstoneFoldMat
    );
    pleatFront.position.set(fx, 0.022 + pleatH * 0.5, 0.021 - Math.abs(i) * 0.0018);
    statue.add(pleatFront);

    const pleatBack = pleatFront.clone();
    pleatBack.position.z = -(0.02 - Math.abs(i) * 0.0018);
    statue.add(pleatBack);
  }

  // Diagonal Art-Deco mantle sash across the chest (+Z)
  const mantle = new THREE.Mesh(
    new THREE.BoxGeometry(0.068, 0.02, 0.012),
    soapstoneFoldMat
  );
  mantle.position.set(0.002, 0.215, 0.024);
  mantle.rotation.z = -0.44;
  statue.add(mantle);

  // Subtle carved Sacred Heart chest medallion relief
  const heartRelief = new THREE.Mesh(
    new THREE.SphereGeometry(0.007, 8, 6),
    uplightAmberMat
  );
  heartRelief.scale.set(0.95, 1.15, 0.5);
  heartRelief.position.set(0, 0.222, 0.028);
  statue.add(heartRelief);

  // Broad Art-Deco shoulder yoke
  const shouldersBar = new THREE.Mesh(
    new THREE.BoxGeometry(0.092, 0.028, 0.044),
    soapstoneMat
  );
  shouldersBar.position.set(0, 0.252, 0);
  statue.add(shouldersBar);

  // Unmistakable WIDE HORIZONTAL OUTSTRETCHED ARMS along X
  const armSpanHalf = 0.168;
  for (const sgn of [-1, 1] as const) {
    // Upper arm beam
    const arm = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0115, 0.0165, armSpanHalf - 0.032, 8),
      soapstoneMat
    );
    arm.rotation.z = sgn * Math.PI * 0.5;
    arm.scale.set(1, 1, 0.85);
    arm.position.set(sgn * (0.04 + (armSpanHalf - 0.032) * 0.5), 0.254, 0.001);
    statue.add(arm);

    // Sculpted wide Art-Deco hanging sleeve drape beneath each arm
    const sleeveShape = new THREE.Shape();
    sleeveShape.moveTo(0, 0.012);
    sleeveShape.lineTo(sgn * (armSpanHalf - 0.048), 0.008);
    sleeveShape.lineTo(sgn * (armSpanHalf - 0.056), -0.026);
    sleeveShape.lineTo(0, -0.068);
    sleeveShape.closePath();

    const sleeveGeo = new THREE.ExtrudeGeometry(sleeveShape, {
      depth: 0.022,
      bevelEnabled: false,
    });
    sleeveGeo.translate(0, 0, -0.011);
    const sleeve = new THREE.Mesh(sleeveGeo, soapstoneFoldMat);
    sleeve.position.set(sgn * 0.034, 0.25, 0.001);
    statue.add(sleeve);

    // Open wrist & sculpted palm facing +Z
    const hand = new THREE.Mesh(
      new THREE.BoxGeometry(0.028, 0.019, 0.009),
      soapstoneMat
    );
    hand.position.set(sgn * (armSpanHalf + 0.012), 0.253, 0.004);
    hand.rotation.y = sgn * -0.14;
    statue.add(hand);

    // Subtle golden edge cuff accent facing downward
    const armUplight = new THREE.Mesh(
      new THREE.BoxGeometry(armSpanHalf - 0.045, 0.003, 0.01),
      uplightAmberMat
    );
    armUplight.position.set(sgn * (0.045 + (armSpanHalf - 0.045) * 0.5), 0.241, 0.01);
    statue.add(armUplight);
  }

  // Neck & gently bowed Art-Deco head facing +Z
  const neck = new THREE.Mesh(
    new THREE.CylinderGeometry(0.014, 0.019, 0.018, 8),
    soapstoneMat
  );
  neck.position.set(0, 0.273, 0.002);
  statue.add(neck);

  const headGroup = new THREE.Group();
  headGroup.position.set(0, 0.302, 0.007);
  headGroup.rotation.x = 0.16; // Gently bowed downward toward the train
  statue.add(headGroup);

  const head = new THREE.Mesh(
    new THREE.SphereGeometry(0.025, 10, 8),
    soapstoneMat
  );
  head.scale.set(0.86, 1.15, 0.94);
  headGroup.add(head);

  // Swept Art-Deco hair mass framing sides & back of head
  const hair = new THREE.Mesh(
    new THREE.SphereGeometry(0.0265, 9, 7),
    soapstoneFoldMat
  );
  hair.scale.set(0.96, 1.06, 0.92);
  hair.position.set(0, 0.003, -0.005);
  headGroup.add(hair);

  // Normalize strictly so base sits at y = 0, centered near x = 0, total height = 1.0
  modelGroup.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(modelGroup);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  box.getCenter(center);
  const normScale = 1.0 / Math.max(size.y, 0.001);
  modelGroup.scale.setScalar(normScale);
  modelGroup.position.set(
    -center.x * normScale,
    -box.min.y * normScale,
    -center.z * normScale
  );

  // Soft additive golden halo planes positioned AFTER normalization so they don't skew bounds
  if (!cachedGlowTex) cachedGlowTex = createGlowTexture();
  const haloMat = new THREE.MeshBasicMaterial({
    map: cachedGlowTex,
    color: 0xffd27d,
    transparent: true,
    opacity: 0.48,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
    fog: false,
  });

  const haloSX = (statueCenterX - center.x) * normScale;
  const haloSY = (0.86 - box.min.y) * normScale;
  const haloSZ = (statueCenterZ - center.z) * normScale;

  // Backlit soft golden halo behind statue shoulders & outstretched arms
  const mainHalo = new THREE.Mesh(new THREE.PlaneGeometry(0.68, 0.56), haloMat);
  mainHalo.position.set(haloSX, haloSY, haloSZ - 0.045);
  root.add(mainHalo);

  // Warm pedestal uplight pool halo
  const pedHaloMat = haloMat.clone();
  pedHaloMat.opacity = 0.36;
  const pedHalo = new THREE.Mesh(new THREE.PlaneGeometry(0.36, 0.28), pedHaloMat);
  pedHalo.position.set(haloSX, (0.635 - box.min.y) * normScale, haloSZ + 0.065);
  root.add(pedHalo);

  return root;
}

/** Distinctive flat-topped frost-rimed araucaria ("monkey puzzle") tree. */
function buildAraucariaTree(
  height: number,
  seed: number,
  mats: SceneryMaterials
): THREE.Group {
  const g = new THREE.Group();

  const trunk = new THREE.Mesh(
    new THREE.CylinderGeometry(height * 0.022, height * 0.046, height * 0.92, 7),
    mats.trunk
  );
  trunk.position.y = height * 0.46;
  g.add(trunk);

  // Layered flat umbrella-topped whorls near the crown
  const tiers = [
    { y: 0.66, r: height * 0.28, count: 5, bend: 0.28 },
    { y: 0.81, r: height * 0.34, count: 6, bend: 0.16 },
    { y: 0.94, r: height * 0.24, count: 5, bend: 0.06 },
  ];

  for (let ti = 0; ti < tiers.length; ti++) {
    const tier = tiers[ti];
    for (let bi = 0; bi < tier.count; bi++) {
      const ang =
        (bi / tier.count) * Math.PI * 2 + seed * 1.3 + ti * 0.72;
      const bLen = tier.r * (0.85 + seeded(seed + ti * 17 + bi * 5) * 0.3);

      // Sweeping upturned candelabrum limb aligned cleanly from trunk to pad
      const startPt = new THREE.Vector3(0, height * tier.y, 0);
      const padX = Math.cos(ang) * bLen * 0.9;
      const padY = height * tier.y + bLen * tier.bend * 0.72;
      const padZ = Math.sin(ang) * bLen * 0.9;
      const endPt = new THREE.Vector3(padX, padY, padZ);
      const dir = new THREE.Vector3().subVectors(endPt, startPt);
      const segLen = dir.length();

      const branch = new THREE.Mesh(
        new THREE.CylinderGeometry(height * 0.008, height * 0.015, segLen, 5),
        mats.trunk
      );
      branch.position.copy(startPt).addScaledVector(dir, 0.5);
      branch.quaternion.setFromUnitVectors(
        new THREE.Vector3(0, 1, 0),
        dir.normalize()
      );
      g.add(branch);

      // Flat dark-green foliage pad at limb tip
      const padR = height * (0.095 + seeded(seed + ti * 29 + bi * 11) * 0.045);

      const pad = new THREE.Mesh(
        new THREE.CylinderGeometry(padR * 1.05, padR * 0.72, height * 0.052, 7),
        mats.araucariaFoliage
      );
      pad.position.set(padX, padY, padZ);
      g.add(pad);

      // Rime frost cap dusting the top of the flat canopy pad
      const frost = new THREE.Mesh(
        new THREE.CylinderGeometry(padR * 0.96, padR * 1.02, height * 0.022, 7),
        mats.rimeFrost
      );
      frost.position.set(padX, padY + height * 0.032, padZ);
      g.add(frost);
    }
  }

  // Broad flat central crown umbrella cap
  const crownPad = new THREE.Mesh(
    new THREE.CylinderGeometry(height * 0.22, height * 0.14, height * 0.06, 8),
    mats.araucariaFoliage
  );
  crownPad.position.y = height * 0.98;
  g.add(crownPad);

  const crownFrost = new THREE.Mesh(
    new THREE.CylinderGeometry(height * 0.2, height * 0.215, height * 0.024, 8),
    mats.rimeFrost
  );
  crownFrost.position.y = height * 1.015;
  g.add(crownFrost);

  return g;
}

/** Weathered Inca trapezoidal stone archway ruin with snow-draped lintel. */
function buildIncaArchway(
  scale: number,
  mats: SceneryMaterials
): THREE.Group {
  const g = new THREE.Group();
  const s = scale;

  // Battered left and right jamb pillars framing a classic trapezoidal doorway
  for (const sgn of [-1, 1] as const) {
    const pillar = new THREE.Mesh(
      new THREE.BoxGeometry(0.95 * s, 3.4 * s, 0.95 * s),
      mats.ashlarStone
    );
    pillar.position.set(sgn * 1.25 * s, 1.7 * s, 0);
    pillar.rotation.z = sgn * 0.095;
    g.add(pillar);

    // Flank ruined wing wall step
    const wing = new THREE.Mesh(
      new THREE.BoxGeometry(1.15 * s, (sgn < 0 ? 1.9 : 1.35) * s, 0.8 * s),
      mats.ashlarDark
    );
    wing.position.set(sgn * 2.25 * s, (sgn < 0 ? 0.95 : 0.675) * s, 0);
    g.add(wing);
  }

  // Heavy dressed monolith lintel beam
  const lintel = new THREE.Mesh(
    new THREE.BoxGeometry(3.5 * s, 0.72 * s, 1.05 * s),
    mats.ashlarStone
  );
  lintel.position.set(0, 3.65 * s, 0);
  g.add(lintel);

  // Drifted snow cap resting on the lintel and wing walls
  const cap = new THREE.Mesh(
    new THREE.BoxGeometry(3.45 * s, 0.24 * s, 1.08 * s),
    mats.snowCap
  );
  cap.position.set(0, 4.12 * s, 0);
  g.add(cap);

  return g;
}

/** Build deterministic recycled Andean scenery chunk. All vertices stay at |z| >= 11, x in [-9, +9], base y = -1.0. */
function buildSceneryChunk(chunkIndex: number, side: -1 | 1): THREE.Group {
  const g = new THREE.Group();
  const mats = getSceneryMaterials();
  const baseSeed = chunkIndex * 37 + (side > 0 ? 17 : 5);
  const r1 = seeded(baseSeed + 1);
  const r2 = seeded(baseSeed + 2);
  const r3 = seeded(baseSeed + 3);
  const r4 = seeded(baseSeed + 4);

  // 1. Stepped Andean stone terrace walls near track embankment (|z| >= 11, x in [-9, +9])
  const terraceCount = chunkIndex % 2 === 0 ? 2 : 1;
  for (let i = 0; i < terraceCount; i++) {
    const tWidth = 4.2 + seeded(baseSeed + 11 + i * 3) * 2.6; // half <= 3.4
    const tDepth = 1.6 + seeded(baseSeed + 13 + i * 3) * 0.9; // half <= 1.25
    const tHeight = 1.25 + i * 1.1 + r1 * 0.65;
    const maxTX = Math.max(0.5, 8.6 - Math.hypot(tWidth * 0.51, tDepth * 0.51));
    const tx = (seeded(baseSeed + 19 + i) - 0.5) * 2 * maxTX;
    const tz = side * (14.4 + i * 2.8 + r2 * 3.8);

    const wall = new THREE.Mesh(
      new THREE.BoxGeometry(tWidth, tHeight, tDepth),
      i === 0 ? mats.ashlarStone : mats.ashlarDark
    );
    wall.position.set(tx, tHeight * 0.5 - 1.0, tz);
    wall.rotation.y = (r3 - 0.5) * 0.18;
    g.add(wall);

    const snowTop = new THREE.Mesh(
      new THREE.BoxGeometry(tWidth * 1.02, 0.24, tDepth * 1.03),
      mats.snowCap
    );
    snowTop.position.set(wall.position.x, tHeight - 0.88, tz);
    snowTop.rotation.y = wall.rotation.y;
    g.add(snowTop);
  }

  // 2. Flat-topped frost-rimed araucaria ("monkey puzzle") trees
  const treeCount = 2 + (chunkIndex % 2);
  for (let t = 0; t < treeCount; t++) {
    const rs = baseSeed + 40 + t * 9;
    const h = 4.8 + seeded(rs) * 4.0;
    const crownRadius = h * 0.52;
    const tree = buildAraucariaTree(h, rs, mats);
    const maxTreeX = Math.max(0.8, 8.75 - crownRadius);
    const tx = (seeded(rs + 2) - 0.5) * 2 * maxTreeX;
    const minAbsZ = Math.max(15.2, 11.4 + crownRadius);
    const tz = side * (minAbsZ + t * 5.0 + seeded(rs + 3) * 6.0);
    tree.position.set(tx, -1.0, tz);
    tree.rotation.y = seeded(rs + 4) * Math.PI * 2;
    g.add(tree);
  }

  // 3. Weathered Inca archway ruin on alternating chunks
  if ((chunkIndex + (side > 0 ? 1 : 0)) % 3 === 0) {
    const archScale = 0.72 + r4 * 0.34; // half-extent <= ~3.1
    const arch = buildIncaArchway(archScale, mats);
    const maxAX = Math.max(1.0, 8.6 - 3.05 * archScale);
    const ax = (r2 - 0.5) * 2 * maxAX;
    const az = side * (19.5 + r1 * 8.5);
    arch.position.set(ax, -1.0, az);
    arch.rotation.y = (r3 - 0.5) * 0.45;
    g.add(arch);
  }

  // 4. Jagged frosted cordillera pinnacles framing the back edge (|z| 36..62)
  const spireCount = 1 + (chunkIndex % 2);
  for (let p = 0; p < spireCount; p++) {
    const ps = baseSeed + 80 + p * 17;
    const pRadius = 2.8 + seeded(ps + 1) * 1.4; // max vertex radius <= 4.2 * 1.28 = 5.38
    const pHeight = 14 + seeded(ps + 2) * 20;
    const maxPX = Math.max(0.8, 8.65 - pRadius * 1.28);
    const px = (seeded(ps + 3) - 0.5) * 2 * maxPX;
    const pz = side * (36 + p * 11 + seeded(ps + 4) * 14);

    const spire = new THREE.Mesh(
      craggyRockGeo(0.45 + seeded(ps + 5) * 0.45, pRadius, pHeight, 7, 3, ps, 0.28),
      p % 2 === 0 ? mats.graniteDark : mats.graniteMid
    );
    spire.position.set(px, pHeight * 0.5 - 1.0, pz);
    spire.rotation.y = seeded(ps + 6) * Math.PI * 2;
    g.add(spire);

    const capH = pHeight * 0.36;
    const cap = new THREE.Mesh(
      craggyRockGeo(0.3, pRadius * 0.58, capH, 6, 2, ps + 7, 0.2),
      mats.snowCap
    );
    cap.position.set(px, pHeight * 0.81 - 1.0, pz);
    cap.rotation.y = spire.rotation.y;
    g.add(cap);
  }

  return g;
}

export const southAmericaContinent: ContinentModule = {
  config,
  buildLandmark,
  buildSceneryChunk,
};
