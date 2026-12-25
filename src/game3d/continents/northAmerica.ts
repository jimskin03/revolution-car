import * as THREE from "three";
import type { ContinentConfig, ContinentModule } from "./types";

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

/** Build an 11-point Fort Wood star-bastion THREE.Shape centered on (0, 0). */
function createStarBastionShape(
  points: number,
  outerR: number,
  innerR: number
): THREE.Shape {
  const shape = new THREE.Shape();
  const total = points * 2;
  for (let i = 0; i < total; i++) {
    const angle = (i / total) * Math.PI * 2 - Math.PI / 2;
    const r = i % 2 === 0 ? outerR : innerR;
    const px = Math.cos(angle) * r;
    const py = Math.sin(angle) * r;
    if (i === 0) shape.moveTo(px, py);
    else shape.lineTo(px, py);
  }
  shape.closePath();
  return shape;
}

/** Build a tapered classical tube mesh along a smooth 3D curve. */
function makeLimbSegment(
  a: THREE.Vector3,
  b: THREE.Vector3,
  rTop: number,
  rBottom: number,
  material: THREE.Material,
  radialSegments = 10
): THREE.Mesh {
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = Math.max(dir.length(), 0.0001);
  const geo = new THREE.CylinderGeometry(rTop, rBottom, len, radialSegments);
  const mesh = new THREE.Mesh(geo, material);
  mesh.position.copy(a).add(b).multiplyScalar(0.5);
  mesh.quaternion.setFromUnitVectors(
    new THREE.Vector3(0, 1, 0),
    dir.normalize()
  );
  return mesh;
}

/** Add a flat-topped rectangular slab with optional frost cap. */
function addBox(
  parent: THREE.Object3D,
  w: number,
  h: number,
  d: number,
  x: number,
  y: number,
  z: number,
  material: THREE.Material
): THREE.Mesh {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  m.position.set(x, y, z);
  parent.add(m);
  return m;
}

const config: ContinentConfig = {
  id: "north_america",
  name: "North America",
  region: "Hudson Strait · Liberty Viaduct",
  icon: "🗽",
  landmarkName: "Statue of Liberty",
  landmarkTagline: "Her amber torch still burns across the frozen harbor span",
  landmarkAssetId: "landmark_north_america",
  landmarkScale: 54,
  landmarkZ: -46,
  hasViaductBridge: true,
  auroraBase: 0.22,
  starsVisible: true,
  sky: {
    top: [11, 21, 32],
    mid: [40, 58, 76],
    horizon: [102, 122, 142],
    haze: [62, 82, 102],
    ground: [
      [138, 158, 178],
      [84, 104, 124],
      [34, 46, 60],
    ],
  },
  baseTempC: [-48, -28],
  weatherWeights: {
    snow: 0.34,
    icestorm: 0.24,
    whiteout: 0.16,
    coldsnap: 0.16,
    clear: 0.1,
  },
  eventSeeds: [
    {
      id: "na_torch_relay",
      kicker: "HUDSON BEACON",
      title: "The Torch Still Burns",
      body: "An automated diesel siphon buried beneath Fort Wood keeps Lady Liberty's amber beacon pulsing through the gale. Scouts can strip its high-grade fuel cells to warm the rear cars—or leave the harbor light blazing for the morale of every passenger watching through the frost.",
      choices: [
        {
          label: "Siphon the reserve cells",
          detail: "Boost heat and spare parts, but extinguishing the harbor light shakes morale.",
          res: { heat: 16, parts: 8, morale: -7 },
          faction: { guild: 6, rear: 5, commons: -5 },
        },
        {
          label: "Top up the beacon & salute",
          detail: "Spend fuel heat to steady the flame; morale and civic order climb.",
          res: { heat: -6, morale: 14, order: 7 },
          faction: { commons: 8, directorate: 4, guild: -3 },
        },
        {
          label: "Harvest copper relay coils",
          detail: "Salvage corroded switching hardware while keeping the low pilot flame lit.",
          res: { parts: 11, morale: 3, water: -3 },
          faction: { independents: 5, guild: 4 },
        },
      ],
    },
    {
      id: "na_viaduct_cables",
      kicker: "LIBERTY VIADUCT",
      title: "Singing Suspension Cables",
      body: "Crosswinds howling down the Hudson Strait have turned the viaduct's red-steel suspension cables into deafening harp strings glazed with black rime. The Guild flags harmonic strain near pylon twelve.",
      choices: [
        {
          label: "Halt & brace the dampers",
          detail: "Slow the train to pack grease and salvage braided cable steel.",
          res: { parts: 14, heat: -5, order: 4 },
          faction: { guild: 8, directorate: -3 },
          condAll: 4,
        },
        {
          label: "Throttle through the resonance",
          detail: "Ride the wind tunnel fast to conserve heat, risking carriage wear.",
          res: { heat: 8, order: -4, morale: 3 },
          faction: { directorate: 6, rear: -4 },
          condAll: -5,
        },
        {
          label: "Send ice-chippers along the span",
          detail: "Draft volunteers to shatter rime casings for clean meltwater.",
          res: { water: 15, medicine: -4, morale: -2 },
          faction: { commons: 5, rear: 3, guild: -2 },
        },
      ],
    },
    {
      id: "na_manhattan_vault",
      kicker: "LOWER MANHATTAN",
      title: "The Frozen Depository",
      body: "Where the suspension viaduct skims past a shattered Art-Deco tower, brass vault doors jut above the snowpack. Inside lie sealed emergency rations and pre-freeze antibiotics locked behind buckled steel.",
      choices: [
        {
          label: "Breach with thermite torches",
          detail: "Recover medical crates and tinned rations at the cost of spare parts.",
          res: { medicine: 15, food: 12, parts: -9 },
          faction: { commons: 6, rear: 6, guild: -4 },
        },
        {
          label: "Seal & log for Directorate charter",
          detail: "Maintain strict cargo quotas; modest ration share with high order.",
          res: { order: 10, food: 5, morale: -5 },
          faction: { directorate: 9, rear: -7 },
        },
        {
          label: "Let independents barter the floor",
          detail: "Trade access for reclaimed brass parts and morale lift.",
          res: { parts: 10, medicine: 6, order: -4, morale: 6 },
          faction: { independents: 10, directorate: -5 },
        },
      ],
    },
    {
      id: "na_harbor_refugees",
      kicker: "STAR BASTION",
      title: "Flares Inside Fort Wood",
      body: "Three amber flares crack skyward from the snow-banked casemates of Fort Wood. A weathered caravan of harbor engineers and dock families is waving sled lamps across the ice shelf, begging for boarding or supplies.",
      choices: [
        {
          label: "Open the airlock & bring them aboard",
          detail: "Gain skilled hands and hope, straining food and heating margins.",
          res: { food: -10, heat: -6, morale: 12, parts: 6 },
          faction: { commons: 9, rear: 5, directorate: -5 },
          pop: 8,
        },
        {
          label: "Winch down a supply sled",
          detail: "Drop rations and medicine without slowing the locomotive.",
          res: { food: -7, medicine: -5, order: 6, morale: 5 },
          faction: { independents: 6, commons: 3 },
        },
        {
          label: "Sound the horn & hold schedule",
          detail: "Preserve every calorie and degree inside the train at a steep human cost.",
          res: { order: 5, food: 4, morale: -12 },
          faction: { directorate: 5, rear: -8, commons: -7 },
        },
      ],
    },
  ],
};

/**
 * Monumental multi-mesh Statue of Liberty normalized to base y = 0,
 * centered on (0, 0, 0), height ≈ 1.0 unit, facing +Z.
 * When facing +Z, Liberty's right arm (raised torch) sits on -X
 * and her left arm (cradled tablet) sits on +X.
 */
function buildLandmark(): THREE.Group {
  const root = new THREE.Group();
  root.name = "StatueOfLibertyLandmark";

  // Materials
  const graniteMat = new THREE.MeshStandardMaterial({
    color: 0x5c6268,
    roughness: 0.9,
    metalness: 0.06,
  });
  const graniteDarkMat = new THREE.MeshStandardMaterial({
    color: 0x3b4046,
    roughness: 0.92,
    metalness: 0.08,
  });
  const limestoneMat = new THREE.MeshStandardMaterial({
    color: 0x8e8d84,
    roughness: 0.84,
    metalness: 0.05,
  });
  const recessMat = new THREE.MeshStandardMaterial({
    color: 0x1b2229,
    roughness: 0.95,
    metalness: 0.12,
  });
  const bronzeMat = new THREE.MeshStandardMaterial({
    color: 0x5c4734,
    roughness: 0.52,
    metalness: 0.68,
  });
  const copperMat = new THREE.MeshStandardMaterial({
    color: 0x4f9a88,
    emissive: 0x132c26,
    emissiveIntensity: 0.12,
    roughness: 0.48,
    metalness: 0.36,
  });
  const copperDarkMat = new THREE.MeshStandardMaterial({
    color: 0x3b786a,
    emissive: 0x0e221d,
    emissiveIntensity: 0.1,
    roughness: 0.54,
    metalness: 0.38,
  });
  const snowFrostMat = new THREE.MeshStandardMaterial({
    color: 0xd8e8f2,
    roughness: 0.92,
    metalness: 0.02,
  });
  const uplightMat = new THREE.MeshStandardMaterial({
    color: 0xffd27a,
    emissive: 0xffa833,
    emissiveIntensity: 2.2,
    roughness: 0.25,
    metalness: 0.0,
  });
  const torchGoldMat = new THREE.MeshStandardMaterial({
    color: 0xffcf5a,
    emissive: 0xff9f24,
    emissiveIntensity: 1.5,
    roughness: 0.28,
    metalness: 0.82,
  });
  const flameOuterMat = new THREE.MeshBasicMaterial({
    color: 0xffae2e,
    fog: false,
  });
  const flameCoreMat = new THREE.MeshBasicMaterial({
    color: 0xfff3b8,
    fog: false,
  });
  const haloInnerMat = new THREE.MeshBasicMaterial({
    color: 0xffbe44,
    transparent: true,
    opacity: 0.34,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    fog: false,
  });
  const haloOuterMat = new THREE.MeshBasicMaterial({
    color: 0xff9c2a,
    transparent: true,
    opacity: 0.14,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    fog: false,
  });

  // ── 1. FORT WOOD 11-POINT STAR BASTION (y: 0.00 -> 0.145) ──────────────
  const lowerStarGeo = new THREE.ExtrudeGeometry(
    createStarBastionShape(11, 0.215, 0.155),
    { depth: 0.056, bevelEnabled: true, bevelThickness: 0.006, bevelSize: 0.005, bevelSegments: 1 }
  );
  lowerStarGeo.rotateX(-Math.PI / 2);
  const lowerStar = new THREE.Mesh(lowerStarGeo, graniteDarkMat);
  lowerStar.position.y = 0.006; // bevel sits at y = 0.000
  root.add(lowerStar);

  const upperStarGeo = new THREE.ExtrudeGeometry(
    createStarBastionShape(11, 0.185, 0.132),
    { depth: 0.072, bevelEnabled: true, bevelThickness: 0.004, bevelSize: 0.004, bevelSegments: 1 }
  );
  upperStarGeo.rotateX(-Math.PI / 2);
  const upperStar = new THREE.Mesh(upperStarGeo, graniteMat);
  upperStar.position.y = 0.064;
  root.add(upperStar);

  // Frosted parapet cap lip atop the star bastion
  const starSnowGeo = new THREE.ExtrudeGeometry(
    createStarBastionShape(11, 0.187, 0.133),
    { depth: 0.008, bevelEnabled: false }
  );
  starSnowGeo.rotateX(-Math.PI / 2);
  const starSnow = new THREE.Mesh(starSnowGeo, snowFrostMat);
  starSnow.position.y = 0.14;
  root.add(starSnow);

  // Recessed front sally-port entrance on +Z side of Fort Wood
  addBox(root, 0.044, 0.046, 0.016, 0, 0.088, 0.156, graniteDarkMat);
  addBox(root, 0.024, 0.034, 0.018, 0, 0.084, 0.16, recessMat);

  // Perimeter uplight strips hugging the star bastion deck
  for (let i = 0; i < 4; i++) {
    const angle = (i / 4) * Math.PI * 2 + Math.PI / 4;
    const lx = Math.cos(angle) * 0.118;
    const lz = Math.sin(angle) * 0.118;
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.005, 0.009), uplightMat);
    strip.position.set(lx, 0.15, lz);
    strip.rotation.y = -angle + Math.PI / 2;
    root.add(strip);
  }

  // ── 2. CLASSICAL LIMESTONE PEDESTAL (y: 0.145 -> 0.455) ────────────────
  // Heavy stepped plinth
  addBox(root, 0.196, 0.036, 0.196, 0, 0.166, 0, graniteMat);
  addBox(root, 0.172, 0.034, 0.172, 0, 0.2, 0, limestoneMat);
  addBox(root, 0.184, 0.01, 0.184, 0, 0.219, 0, snowFrostMat);

  // Main battered pedestal shaft + 4 corner buttress pilasters
  const shaftGeo = new THREE.CylinderGeometry(0.098, 0.112, 0.118, 4);
  shaftGeo.rotateY(Math.PI / 4);
  const shaft = new THREE.Mesh(shaftGeo, limestoneMat);
  shaft.position.y = 0.28;
  root.add(shaft);

  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      addBox(root, 0.028, 0.122, 0.028, sx * 0.068, 0.282, sz * 0.068, graniteMat);
    }
  }

  // Recessed bronze tablet plaque on +Z face of pedestal
  addBox(root, 0.056, 0.052, 0.008, 0, 0.284, 0.075, bronzeMat);
  addBox(root, 0.044, 0.04, 0.008, 0, 0.284, 0.077, recessMat);

  // Mid molding band under colonnade
  addBox(root, 0.162, 0.014, 0.162, 0, 0.342, 0, graniteMat);

  // Recessed arched loggia colonnade (y: 0.349 -> 0.398)
  addBox(root, 0.118, 0.049, 0.118, 0, 0.373, 0, recessMat);
  const colGeo = new THREE.CylinderGeometry(0.0075, 0.0085, 0.049, 8);
  const colOffsets = [-0.042, -0.014, 0.014, 0.042];
  for (const off of colOffsets) {
    for (const s of [-1, 1]) {
      // Front/back (+Z/-Z)
      const cFB = new THREE.Mesh(colGeo, limestoneMat);
      cFB.position.set(off, 0.373, s * 0.066);
      root.add(cFB);
      // Left/right (+X/-X)
      const cLR = new THREE.Mesh(colGeo, limestoneMat);
      cLR.position.set(s * 0.066, 0.373, off);
      root.add(cLR);
    }
  }

  // Warm recessed gallery glow strips inside the loggia colonnade
  for (let i = 0; i < 4; i++) {
    const glowBar = new THREE.Mesh(new THREE.BoxGeometry(0.088, 0.006, 0.005), uplightMat);
    const angle = (i * Math.PI) / 2;
    glowBar.position.set(Math.sin(angle) * 0.061, 0.354, Math.cos(angle) * 0.061);
    glowBar.rotation.y = angle;
    root.add(glowBar);
  }

  // Overhanging classical cornice ledge & observation parapet balcony
  addBox(root, 0.172, 0.016, 0.172, 0, 0.405, 0, limestoneMat);
  addBox(root, 0.182, 0.012, 0.182, 0, 0.419, 0, graniteDarkMat);
  addBox(root, 0.184, 0.006, 0.184, 0, 0.427, 0, snowFrostMat);

  // Parapet railing walls
  const railH = 0.018;
  const railY = 0.436;
  addBox(root, 0.16, railH, 0.01, 0, railY, 0.075, limestoneMat);
  addBox(root, 0.16, railH, 0.01, 0, railY, -0.075, limestoneMat);
  addBox(root, 0.01, railH, 0.16, 0.075, railY, 0, limestoneMat);
  addBox(root, 0.01, railH, 0.16, -0.075, railY, 0, limestoneMat);

  // Upper stepped bronze statue plinth
  addBox(root, 0.128, 0.022, 0.128, 0, 0.44, 0, graniteMat);
  addBox(root, 0.106, 0.016, 0.106, 0, 0.457, 0, bronzeMat);

  // Warm perimeter uplight bars at cornice level illuminating her verdigris robes
  for (let i = 0; i < 4; i++) {
    const angle = (i * Math.PI) / 2;
    const up = new THREE.Mesh(new THREE.BoxGeometry(0.056, 0.005, 0.008), uplightMat);
    up.position.set(Math.sin(angle) * 0.068, 0.432, Math.cos(angle) * 0.068);
    up.rotation.y = angle;
    root.add(up);
  }

  // ── 3. VERDIGRIS-COPPER STATUE OF LIBERTY (y: 0.465 -> 1.000) ──────────
  const statue = new THREE.Group();
  statue.position.y = 0.465;
  root.add(statue);

  // Flowing draped robed torso & pleated skirt via LatheGeometry
  const robeProfile = [
    new THREE.Vector2(0.0, 0.0),
    new THREE.Vector2(0.066, 0.0),
    new THREE.Vector2(0.063, 0.03),
    new THREE.Vector2(0.057, 0.085),
    new THREE.Vector2(0.052, 0.145),
    new THREE.Vector2(0.047, 0.19),
    new THREE.Vector2(0.042, 0.22), // waist cinch
    new THREE.Vector2(0.047, 0.25),
    new THREE.Vector2(0.05, 0.278), // draped chest/shoulders
    new THREE.Vector2(0.041, 0.296),
    new THREE.Vector2(0.02, 0.308), // neck collar
    new THREE.Vector2(0.0, 0.31),
  ];
  const robeGeo = new THREE.LatheGeometry(robeProfile, 18);
  robeGeo.scale(1.04, 1.0, 0.86); // broader across shoulders/hips facing +Z
  const robe = new THREE.Mesh(robeGeo, copperMat);
  statue.add(robe);

  // Sculpted vertical skirt pleats catching harbor side-light
  for (let i = 0; i < 11; i++) {
    const a = (i / 11) * Math.PI * 2;
    const pleatGeo = new THREE.CylinderGeometry(0.0045, 0.0115, 0.205, 6);
    const pleat = new THREE.Mesh(pleatGeo, i % 2 === 0 ? copperDarkMat : copperMat);
    pleat.position.set(Math.sin(a) * 0.048, 0.105, Math.cos(a) * 0.041);
    pleat.rotation.z = -Math.sin(a) * 0.075;
    pleat.rotation.x = Math.cos(a) * 0.06;
    statue.add(pleat);
  }

  // Diagonal shoulder cape sash (stola) draping from left shoulder (+X) down to right hip (-X)
  const sashCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0.042, 0.285, 0.002),
    new THREE.Vector3(0.024, 0.24, 0.042),
    new THREE.Vector3(-0.008, 0.195, 0.046),
    new THREE.Vector3(-0.042, 0.155, 0.032),
    new THREE.Vector3(-0.056, 0.09, 0.01),
  ]);
  const sash = new THREE.Mesh(
    new THREE.TubeGeometry(sashCurve, 14, 0.014, 7, false),
    copperDarkMat
  );
  statue.add(sash);

  // Subtle back toga mantle drape
  const mantleCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0.042, 0.284, -0.008),
    new THREE.Vector3(0.016, 0.23, -0.042),
    new THREE.Vector3(-0.024, 0.16, -0.044),
    new THREE.Vector3(-0.048, 0.08, -0.032),
  ]);
  statue.add(
    new THREE.Mesh(new THREE.TubeGeometry(mantleCurve, 12, 0.015, 7, false), copperMat)
  );

  // Light frost caps dusted across shoulders and robe folds
  const frostL = new THREE.Mesh(new THREE.SphereGeometry(0.02, 8, 6), snowFrostMat);
  frostL.scale.set(1.25, 0.35, 0.85);
  frostL.position.set(0.042, 0.286, 0.002);
  statue.add(frostL);

  const frostR = new THREE.Mesh(new THREE.SphereGeometry(0.018, 8, 6), snowFrostMat);
  frostR.scale.set(1.2, 0.32, 0.82);
  frostR.position.set(-0.042, 0.288, 0.004);
  statue.add(frostR);

  // Subtle forward-stepping right foot & broken shackle hint on plinth (+Z front edge)
  const foot = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.014, 0.032), copperDarkMat);
  foot.position.set(-0.024, 0.008, 0.056);
  statue.add(foot);
  const shackle = new THREE.Mesh(new THREE.TorusGeometry(0.012, 0.0025, 6, 12, Math.PI * 1.45), bronzeMat);
  shackle.rotation.x = Math.PI / 2;
  shackle.position.set(0.02, 0.004, 0.068);
  statue.add(shackle);

  // ── Head, Hair & Unmistakable 7-Spike Ray Crown (y: 0.77 -> 0.86 world) ─
  const headGroup = new THREE.Group();
  headGroup.position.set(0, 0.332, 0.004);
  statue.add(headGroup);

  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.019, 0.034, 10), copperMat);
  neck.position.set(0, -0.018, -0.002);
  headGroup.add(neck);

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.026, 14, 12), copperMat);
  head.scale.set(0.86, 1.12, 0.96);
  headGroup.add(head);

  // Classical brow ridge & nose bridge facing +Z
  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.0045, 0.015, 5), copperMat);
  nose.rotation.x = Math.PI * 0.56;
  nose.position.set(0, 0.0, 0.025);
  headGroup.add(nose);

  const hairBun = new THREE.Mesh(new THREE.SphereGeometry(0.016, 10, 8), copperDarkMat);
  hairBun.position.set(0, -0.002, -0.022);
  headGroup.add(hairBun);

  // Crown base band with dark recessed observation windows
  const crownBand = new THREE.Mesh(
    new THREE.CylinderGeometry(0.025, 0.0235, 0.011, 16),
    copperDarkMat
  );
  crownBand.position.set(0, 0.018, 0.001);
  crownBand.rotation.x = -0.14;
  headGroup.add(crownBand);

  const crownWin = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0256, 0.0246, 0.0045, 16),
    uplightMat
  );
  crownWin.position.set(0, 0.018, 0.002);
  crownWin.rotation.x = -0.14;
  headGroup.add(crownWin);

  // Iconic 7-spike ray crown fanning unmistakably around her brow (+Z forward arc)
  const spikeCount = 7;
  for (let i = 0; i < spikeCount; i++) {
    const t = i / (spikeCount - 1); // 0..1
    const fanAngle = (t - 0.5) * Math.PI * 1.16; // -104 deg .. +104 deg around forehead
    const spikeLen = i === 3 ? 0.044 : 0.039 - Math.abs(i - 3) * 0.002;
    const spikeGeo = new THREE.ConeGeometry(0.0048, spikeLen, 4);
    spikeGeo.translate(0, spikeLen * 0.5, 0);
    const spike = new THREE.Mesh(spikeGeo, copperMat);

    const anchorR = 0.023;
    spike.position.set(
      Math.sin(fanAngle) * anchorR,
      0.022,
      Math.cos(fanAngle) * anchorR * 0.72 + 0.004
    );
    const dir = new THREE.Vector3(
      Math.sin(fanAngle) * 0.94,
      0.56 + (1 - Math.abs(t - 0.5) * 1.4) * 0.25,
      Math.cos(fanAngle) * 0.28 + 0.14
    ).normalize();
    spike.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    headGroup.add(spike);
  }

  // ── Left Arm (+X) Cradling Angled Tabula Ansata Tablet ──────────────────
  const lShoulder = new THREE.Vector3(0.046, 0.276, 0.004);
  const lElbow = new THREE.Vector3(0.068, 0.214, 0.014);
  const lWrist = new THREE.Vector3(0.046, 0.198, 0.044);
  statue.add(makeLimbSegment(lShoulder, lElbow, 0.015, 0.021, copperDarkMat, 10));
  statue.add(makeLimbSegment(lElbow, lWrist, 0.012, 0.015, copperMat, 10));

  const lShoulderCap = new THREE.Mesh(new THREE.SphereGeometry(0.02, 10, 8), copperDarkMat);
  lShoulderCap.position.copy(lShoulder);
  statue.add(lShoulderCap);

  const tabletGroup = new THREE.Group();
  tabletGroup.position.set(0.056, 0.218, 0.036);
  tabletGroup.rotation.set(-0.24, 0.52, -0.22);
  const tabBody = new THREE.Mesh(new THREE.BoxGeometry(0.048, 0.072, 0.013), copperMat);
  tabletGroup.add(tabBody);
  const tabInset = new THREE.Mesh(new THREE.BoxGeometry(0.038, 0.06, 0.0145), copperDarkMat);
  tabletGroup.add(tabInset);
  const tabSnow = new THREE.Mesh(new THREE.BoxGeometry(0.049, 0.005, 0.015), snowFrostMat);
  tabSnow.position.y = 0.037;
  tabletGroup.add(tabSnow);
  statue.add(tabletGroup);

  // ── Right Arm (-X) Soaring High with Golden Blazing Torch ──────────────
  const rShoulder = new THREE.Vector3(-0.046, 0.279, 0.006);
  const rElbow = new THREE.Vector3(-0.068, 0.352, 0.018);
  const rWrist = new THREE.Vector3(-0.071, 0.436, 0.032);
  statue.add(makeLimbSegment(rShoulder, rElbow, 0.016, 0.022, copperDarkMat, 10));
  statue.add(makeLimbSegment(rElbow, rWrist, 0.0115, 0.0155, copperMat, 10));

  const rShoulderCap = new THREE.Mesh(new THREE.SphereGeometry(0.021, 10, 8), copperDarkMat);
  rShoulderCap.position.copy(rShoulder);
  statue.add(rShoulderCap);

  const rElbowJoint = new THREE.Mesh(new THREE.SphereGeometry(0.0155, 8, 8), copperMat);
  rElbowJoint.position.copy(rElbow);
  statue.add(rElbowJoint);

  // Hand gripping torch
  const rHand = new THREE.Mesh(new THREE.SphereGeometry(0.012, 8, 8), copperMat);
  rHand.position.copy(rWrist);
  statue.add(rHand);

  // Torch assembly topping precisely at world y ≈ 1.000 (local y ≈ 0.535)
  const torchGroup = new THREE.Group();
  torchGroup.position.copy(rWrist);
  statue.add(torchGroup);

  const handle = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0085, 0.006, 0.032, 10),
    copperDarkMat
  );
  handle.position.y = 0.015;
  torchGroup.add(handle);

  // Flared torch balcony cuff
  const cuffBase = new THREE.Mesh(
    new THREE.CylinderGeometry(0.022, 0.0095, 0.016, 14),
    copperMat
  );
  cuffBase.position.y = 0.034;
  torchGroup.add(cuffBase);

  const balconyRim = new THREE.Mesh(
    new THREE.TorusGeometry(0.0225, 0.0032, 6, 16),
    torchGoldMat
  );
  balconyRim.rotation.x = Math.PI / 2;
  balconyRim.position.y = 0.043;
  torchGroup.add(balconyRim);

  // Sculpted blazing amber/gold flame cone + bright white-gold core
  const flameOuter = new THREE.Mesh(
    new THREE.ConeGeometry(0.016, 0.056, 12),
    flameOuterMat
  );
  flameOuter.position.set(0.002, 0.071, 0);
  flameOuter.rotation.z = -0.1; // wind-swept harbor flame tip
  torchGroup.add(flameOuter);

  const flameCore = new THREE.Mesh(
    new THREE.ConeGeometry(0.009, 0.038, 10),
    flameCoreMat
  );
  flameCore.position.set(0.001, 0.064, 0);
  flameCore.rotation.z = -0.06;
  torchGroup.add(flameCore);

  // Warm additive glow halos (keep centered at flame without inflating silhouette box wildly)
  const haloInner = new THREE.Mesh(new THREE.SphereGeometry(0.036, 12, 10), haloInnerMat);
  haloInner.position.set(0.001, 0.068, 0);
  torchGroup.add(haloInner);

  const haloOuter = new THREE.Mesh(new THREE.SphereGeometry(0.068, 12, 10), haloOuterMat);
  haloOuter.position.set(0.001, 0.068, 0);
  torchGroup.add(haloOuter);

  return root;
}

/**
 * Deterministic side scenery chunk along the Hudson Strait Liberty Viaduct.
 * All geometry is strictly confined to X ∈ [-9, +9], |Z| >= 11, base y = -1.0
 * so the viaduct train envelope and overhead clearance stay completely clear.
 */
function buildSceneryChunk(chunkIndex: number, side: -1 | 1): THREE.Group {
  const g = new THREE.Group();
  const r1 = seeded(chunkIndex * 19 + side * 7);
  const r2 = seeded(chunkIndex * 23 + side * 13);
  const r3 = seeded(chunkIndex * 29 + side * 5);

  const bridgeRedMat = new THREE.MeshStandardMaterial({
    color: 0x7b2d26,
    roughness: 0.62,
    metalness: 0.56,
  });
  const bridgeDarkMat = new THREE.MeshStandardMaterial({
    color: 0x4f1f1b,
    roughness: 0.72,
    metalness: 0.6,
  });
  const cableMat = new THREE.MeshStandardMaterial({
    color: 0x62707a,
    roughness: 0.45,
    metalness: 0.78,
  });
  const graniteMat = new THREE.MeshStandardMaterial({
    color: 0x43505c,
    roughness: 0.9,
    metalness: 0.08,
  });
  const skyscraperMat = new THREE.MeshStandardMaterial({
    color: 0x324252,
    roughness: 0.76,
    metalness: 0.28,
  });
  const skyscraperTrimMat = new THREE.MeshStandardMaterial({
    color: 0x5c7284,
    roughness: 0.62,
    metalness: 0.42,
  });
  const litWinMat = new THREE.MeshStandardMaterial({
    color: 0xffd088,
    emissive: 0xe69a38,
    emissiveIntensity: 0.95,
    roughness: 0.3,
  });
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xd8e6f0,
    roughness: 0.92,
    metalness: 0.02,
  });
  const spruceMat = new THREE.MeshStandardMaterial({
    color: 0x1e3830,
    roughness: 0.94,
  });
  const trunkMat = new THREE.MeshStandardMaterial({
    color: 0x3b2c22,
    roughness: 0.95,
  });
  const beaconMat = new THREE.MeshBasicMaterial({
    color: 0xffa633,
    fog: false,
  });

  // ── 1. Iconic Red-Steel Art-Deco Suspension Bridge Pylon & Side Cables ─
  // Placed every other chunk on alternating flanks for monumental harbor rhythm
  const hasPylon = (chunkIndex + (side === 1 ? 0 : 1)) % 2 === 0;
  const cableZ = side * 14.2;

  if (hasPylon) {
    const px = (r3 - 0.5) * 4.0;
    const pylonH = 26 + r1 * 8;
    const baseY = -1.0;

    // Granite pier footing (kept within |z| >= 11.4 and x within [-9, +9])
    addBox(g, 5.2, 4.0, 4.6, px, baseY + 2.0, cableZ, graniteMat);
    addBox(g, 5.4, 0.35, 4.8, px, baseY + 4.15, cableZ, snowMat);

    // Twin Art-Deco stepped red-steel legs running parallel to the track (in X),
    // leaving a vertical portal slot parallel to Z so no part enters |z| < 11!
    for (const lxOff of [-1.55, 1.55]) {
      const leg = addBox(g, 1.15, pylonH, 1.9, px + lxOff, baseY + 4.0 + pylonH * 0.5, cableZ, bridgeRedMat);
      leg.castShadow = false;
      // Stepped Art-Deco setback flange near top
      addBox(g, 1.48, 2.2, 2.2, px + lxOff, baseY + 4.0 + pylonH * 0.72, cableZ, bridgeDarkMat);
      // Frost shelf on steel setback
      addBox(g, 1.52, 0.25, 2.24, px + lxOff, baseY + 4.0 + pylonH * 0.72 + 1.2, cableZ, snowMat);
    }

    // Art-Deco cross-beams linking the twin parallel legs
    for (const frac of [0.36, 0.64, 0.94]) {
      const by = baseY + 4.0 + pylonH * frac;
      addBox(g, 4.4, 1.25, 1.65, px, by, cableZ, bridgeRedMat);
      addBox(g, 4.6, 0.3, 1.85, px, by + 0.76, cableZ, snowMat);
    }
    // Crowned top saddle + amber aviation beacon
    const capY = baseY + 4.0 + pylonH;
    addBox(g, 4.8, 0.9, 2.3, px, capY + 0.45, cableZ, bridgeDarkMat);
    const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.32, 8, 8), beaconMat);
    beacon.position.set(px, capY + 1.25, cableZ);
    g.add(beacon);

    // Sweeping side catenary cables & vertical suspender rods (strictly along X ∈ [-8.8, +8.8])
    const sideCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-8.8, 12.5, cableZ),
      new THREE.Vector3(px - 2.2, capY - 0.5, cableZ),
      new THREE.Vector3(px + 2.2, capY - 0.5, cableZ),
      new THREE.Vector3(8.8, 12.5, cableZ),
    ]);
    g.add(new THREE.Mesh(new THREE.TubeGeometry(sideCurve, 18, 0.2, 6, false), cableMat));

    for (let sx = -7.5; sx <= 7.5; sx += 2.5) {
      if (Math.abs(sx - px) < 2.2) continue;
      const tNorm = (sx + 8.8) / 17.6;
      const topPt = sideCurve.getPoint(Math.min(0.99, Math.max(0.01, tNorm)));
      const rodH = Math.max(0.5, topPt.y - baseY);
      const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, rodH, 5), cableMat);
      rod.position.set(sx, baseY + rodH * 0.5, cableZ);
      g.add(rod);
    }
  } else {
    // Low longitudinal harbor fender cable span linking between pylons
    const lowCable = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-8.8, 12.5, cableZ),
      new THREE.Vector3(0, 7.6 + r1 * 1.4, cableZ),
      new THREE.Vector3(8.8, 12.5, cableZ),
    ]);
    g.add(new THREE.Mesh(new THREE.TubeGeometry(lowCable, 16, 0.18, 6, false), cableMat));
    for (let sx = -7.0; sx <= 7.0; sx += 3.5) {
      const tNorm = (sx + 8.8) / 17.6;
      const topPt = lowCable.getPoint(tNorm);
      const rodH = Math.max(0.5, topPt.y + 1.0);
      const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, rodH, 5), cableMat);
      rod.position.set(sx, -1.0 + rodH * 0.5, cableZ);
      g.add(rod);
    }
  }

  // ── 2. Frost-Encased Manhattan Art-Deco Skyscraper Shells ──────────────
  const bCount = 2;
  for (let b = 0; b < bCount; b++) {
    const rb = seeded(chunkIndex * 41 + b * 17 + side * 9);
    const w = 4.6 + rb * 3.0; // max 7.6 -> half 3.8
    const d = 5.2 + r2 * 3.4;
    const h = 18 + rb * 26 + b * 8;
    const bx = b === 0 ? -4.2 + rb * 2.0 : 3.2 - r1 * 1.6;
    // Clamp center X so rotated footprint stays strictly within [-9, +9]
    const safeBx = Math.max(-9 + w * 0.58, Math.min(9 - w * 0.58, bx));
    const bz = side * (30 + b * 18 + rb * 16);

    const bldg = new THREE.Group();
    bldg.position.set(safeBx, -1.0, bz);
    g.add(bldg);

    // Tier 1 main shaft
    addBox(bldg, w, h * 0.58, d, 0, h * 0.29, 0, skyscraperMat);
    addBox(bldg, w + 0.16, 0.45, d + 0.16, 0, h * 0.58, 0, snowMat);

    // Tier 2 Art-Deco setback
    const w2 = w * 0.72;
    const d2 = d * 0.72;
    addBox(bldg, w2, h * 0.26, d2, 0, h * 0.71, 0, skyscraperTrimMat);
    addBox(bldg, w2 + 0.14, 0.4, d2 + 0.14, 0, h * 0.84, 0, snowMat);

    // Tier 3 crown + stepped spire
    const w3 = w * 0.42;
    const d3 = d * 0.42;
    addBox(bldg, w3, h * 0.14, d3, 0, h * 0.91, 0, skyscraperMat);
    const spireH = 4.5 + rb * 5.0;
    const spire = new THREE.Mesh(
      new THREE.CylinderGeometry(0.14, Math.min(w3, d3) * 0.28, spireH, 4),
      skyscraperTrimMat
    );
    spire.rotation.y = Math.PI / 4;
    spire.position.y = h * 0.98 + spireH * 0.5;
    bldg.add(spire);

    // Sparse warm survivor window slits facing the viaduct track
    if (rb > 0.35) {
      for (let wi = 0; wi < 3; wi++) {
        const wy = 6 + wi * (h * 0.16);
        const win = new THREE.Mesh(new THREE.BoxGeometry(w * 0.16, 0.55, 0.12), litWinMat);
        win.position.set((wi - 1) * (w * 0.24), wy, -side * (d * 0.5 + 0.04));
        bldg.add(win);
      }
    }
  }

  // ── 3. Snow-Coated Spruce Trees on Frozen Bluff Rocks ──────────────────
  const rockR = 2.6 + r3 * 1.1;
  const rockHalfX = rockR * 1.2;
  const rockMaxX = Math.max(0.5, 8.9 - rockHalfX);
  const rockX = Math.max(-rockMaxX, Math.min(rockMaxX, (r1 - 0.5) * 9.0));
  const rockZ = side * (21.5 + r2 * 6.5);
  const rock = new THREE.Mesh(new THREE.DodecahedronGeometry(rockR, 0), graniteMat);
  rock.scale.set(1.2, 0.65, 1.0);
  rock.position.set(rockX, -1.0 + rockR * 0.65 * 0.85, rockZ);
  g.add(rock);

  const rockSnow = new THREE.Mesh(new THREE.CylinderGeometry(rockR * 0.82, rockR * 0.98, 0.38, 7), snowMat);
  rockSnow.position.set(rockX, -1.0 + rockR * 0.65 * 1.48, rockZ);
  g.add(rockSnow);

  for (let t = 0; t < 2; t++) {
    const rt = seeded(chunkIndex * 53 + t * 11 + side * 3);
    const boughR = 1.45 + rt * 0.4;
    const txMax = 8.9 - boughR;
    const tx = Math.max(-txMax, Math.min(txMax, rockX + (t === 0 ? -1.4 : 1.5)));
    const tz = rockZ + (rt - 0.5) * 2.4;
    const th = 4.6 + rt * 3.8;

    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.28, th * 0.3, 6), trunkMat);
    trunk.position.set(tx, -1.0 + th * 0.15, tz);
    g.add(trunk);

    const bough1 = new THREE.Mesh(new THREE.ConeGeometry(boughR, th * 0.55, 7), spruceMat);
    bough1.position.set(tx, -1.0 + th * 0.48, tz);
    g.add(bough1);

    const cap1 = new THREE.Mesh(new THREE.ConeGeometry(1.05 + rt * 0.25, th * 0.24, 7), snowMat);
    cap1.position.set(tx, -1.0 + th * 0.68, tz);
    g.add(cap1);

    const bough2 = new THREE.Mesh(new THREE.ConeGeometry(0.95 + rt * 0.25, th * 0.4, 7), spruceMat);
    bough2.position.set(tx, -1.0 + th * 0.78, tz);
    g.add(bough2);

    const cap2 = new THREE.Mesh(new THREE.ConeGeometry(0.68 + rt * 0.15, th * 0.2, 7), snowMat);
    cap2.position.set(tx, -1.0 + th * 0.94, tz);
    g.add(cap2);
  }

  return g;
}

export const northAmericaContinent: ContinentModule = {
  config,
  buildLandmark,
  buildSceneryChunk,
};
