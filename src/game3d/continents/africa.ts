import * as THREE from "three";
import type { ContinentConfig, ContinentModule } from "./types";

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

const config: ContinentConfig = {
  id: "africa",
  name: "Africa",
  region: "Giza Plateau · Frozen Sahara",
  icon: "🔺",
  landmarkName: "Great Pyramids & Sphinx",
  landmarkTagline:
    "Ancient golden limestone enduring under drifting frost and dust",
  landmarkAssetId: "landmark_africa",
  landmarkScale: 52,
  landmarkZ: -50,
  hasViaductBridge: false,
  auroraBase: 0.0,
  starsVisible: true,
  sky: {
    top: [20, 34, 62],
    mid: [136, 98, 66],
    horizon: [242, 188, 122],
    haze: [196, 158, 120],
    ground: [
      [184, 150, 108],
      [148, 118, 86],
      [206, 192, 174],
    ],
  },
  baseTempC: [-28, -12],
  weatherWeights: {
    duststorm: 0.36,
    clear: 0.34,
    coldsnap: 0.16,
    snow: 0.1,
    whiteout: 0.04,
  },
  eventSeeds: [
    {
      id: "af_giza_sarcophagus",
      kicker: "GIZA PLATEAU · SUB-TEMPLE VAULT",
      title: "The Sealed Khufu Gallery",
      body: "Ground-penetrating radar cuts through frozen limestone beneath the causeway, revealing an airtight granite vault stacked with pre-Freeze seed tins, brass survey optics, and coiled copper cable.",
      choices: [
        {
          label: "Send Guild sappers for the copper & optics",
          detail: "+12 parts · +4 medicine · -6 heat · Guild +8",
          res: { parts: 12, medicine: 4, heat: -6 },
          faction: { guild: 8, commons: -2 },
        },
        {
          label: "Open the seed vault for the Commons",
          detail: "+14 food · +6 morale · -4 parts · Commons +9",
          res: { food: 14, morale: 6, parts: -4 },
          faction: { commons: 9, directorate: -2 },
        },
        {
          label: "Seal the gallery and log its coordinates",
          detail: "+5 order · +3 heat · Directorate +5 · Rear -3",
          res: { order: 5, heat: 3 },
          faction: { directorate: 5, rear: -3 },
        },
      ],
    },
    {
      id: "af_khamsin_squall",
      kicker: "FROZEN SAHARA · HABOOB ALERT",
      title: "The White Khamsin",
      body: "A towering wall of pulverized quartz sand and needle-sharp ice crystals roars across the dunes, threatening to pack the radiator louvers solid and scour painted steel raw.",
      choices: [
        {
          label: "Blast steam purge vents through the intakes",
          detail: "+6 order · +3 morale · -9 heat · -5 water",
          res: { order: 6, morale: 3, heat: -9, water: -5 },
          faction: { guild: 4, rear: 2 },
        },
        {
          label: "Crawl slow in the lee of the sandstone escarpment",
          detail: "-5 food · -4 morale · +6 parts saved · Independents +6",
          res: { food: -5, morale: -4, parts: 6 },
          faction: { independents: 6, directorate: -3 },
        },
        {
          label: "Trap windblown frost-dust in condensate baffles",
          detail: "+11 water · -6 parts · -3 medicine · Commons +4",
          res: { water: 11, parts: -6, medicine: -3 },
          faction: { commons: 4, guild: -3 },
        },
      ],
    },
    {
      id: "af_sphinx_beacon",
      kicker: "GREAT SPHINX · SOLAR RELAY",
      title: "Amber Light Between the Paws",
      body: "As the locomotive rolls past the crouched monolith, pre-Freeze heliostat beacons beneath the Sphinx's forepaws wake in sequence, flashing a clear-text meridian relay cipher into the apricot haze.",
      choices: [
        {
          label: "Dispatch a sled crew to salvage the mirror array",
          detail: "+10 parts · +6 heat · -5 morale · Guild +6",
          res: { parts: 10, heat: 6, morale: -5 },
          faction: { guild: 6, rear: -2 },
        },
        {
          label: "Echo the beacon onward down the rail",
          detail: "+10 morale · +3 order · Independents +7 · Commons +5",
          res: { morale: 10, order: 3 },
          faction: { independents: 7, commons: 5 },
        },
        {
          label: "Jam the frequency and enforce blackout protocol",
          detail: "+8 order · -6 morale · Directorate +7",
          res: { order: 8, morale: -6 },
          faction: { directorate: 7, independents: -5 },
        },
      ],
    },
    {
      id: "af_oasis_qanat",
      kicker: "WESTERN DEPRESSION · FOSSIL AQUIFER",
      title: "Salt-Crusted Qanat Shaft",
      body: "Tilted granite obelisks mark a sunken stone cistern where deep geothermal brine resists the global freeze. Steam curls weakly from bronze grates half-buried in drifted sand.",
      choices: [
        {
          label: "Lower steam coils to thaw and filter potable water",
          detail: "+16 water · -7 heat · -4 parts · Commons +6",
          res: { water: 16, heat: -7, parts: -4 },
          faction: { commons: 6, rear: 4 },
        },
        {
          label: "Distill brine minerals for the medbay",
          detail: "+11 medicine · +4 water · -5 order · Rear +7",
          res: { medicine: 11, water: 4, order: -5 },
          faction: { rear: 7, directorate: -3 },
        },
        {
          label: "Bypass the shaft and double hot-tea rations",
          detail: "+7 morale · -5 water · -3 food · Guild +3",
          res: { morale: 7, water: -5, food: -3 },
          faction: { guild: 3, commons: 3 },
        },
      ],
    },
  ],
};

interface PyramidOpts {
  radius: number;
  height: number;
  tiers: number;
  capRatio: number;
  intactOverhang?: boolean;
  graniteBand?: boolean;
  edgeBeacons?: boolean;
  baseBeacons?: boolean;
  coreMat: THREE.Material;
  tierMat: THREE.Material;
  capMat: THREE.Material;
  frostMat: THREE.Material;
  graniteMat: THREE.Material;
  beaconMat: THREE.Material;
}

function buildPyramid(opts: PyramidOpts): THREE.Group {
  const g = new THREE.Group();
  const { radius, height, tiers, capRatio, intactOverhang, graniteBand } = opts;

  // Main stepped core mass
  const core = new THREE.Mesh(
    new THREE.ConeGeometry(radius, height * (1 - capRatio * 0.4), 4),
    opts.coreMat
  );
  core.rotation.y = Math.PI / 4;
  core.position.y = height * (1 - capRatio * 0.4) * 0.5;
  core.castShadow = true;
  core.receiveShadow = true;
  g.add(core);

  // Stepped horizontal limestone masonry tiers for silhouette and grazing light
  const maxTierY = height * (1 - capRatio);
  for (let i = 0; i < tiers; i++) {
    const f0 = i / tiers;
    const f1 = (i + 0.78) / tiers;
    const y0 = f0 * maxTierY;
    const y1 = f1 * maxTierY;
    const tierH = y1 - y0;
    const r0 = radius * (1 - y0 / height) * 1.018;
    const r1 = radius * (1 - y1 / height) * 1.006;
    const mat = graniteBand && f0 < 0.22 ? opts.graniteMat : i % 2 === 0 ? opts.tierMat : opts.coreMat;
    const tierMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(r1, r0, tierH, 4),
      mat
    );
    tierMesh.rotation.y = Math.PI / 4;
    tierMesh.position.y = y0 + tierH * 0.5;
    tierMesh.castShadow = true;
    tierMesh.receiveShadow = true;
    g.add(tierMesh);

    // Thin windward frost ledge along upper course rim
    if (i % 2 === 1 && i > 0) {
      const frostLip = new THREE.Mesh(
        new THREE.CylinderGeometry(r1 * 0.992, r1 * 1.012, tierH * 0.16, 4),
        opts.frostMat
      );
      frostLip.rotation.y = Math.PI / 4;
      frostLip.position.y = y1 + tierH * 0.05;
      g.add(frostLip);
    }
  }

  // Smooth frosted alabaster/limestone casing cap / pyramidion
  const capH = height * capRatio;
  const capBaseY = height - capH;
  const capR = radius * (capH / height) * (intactOverhang ? 1.09 : 1.025);
  const cap = new THREE.Mesh(new THREE.ConeGeometry(capR, capH, 4), opts.capMat);
  cap.rotation.y = Math.PI / 4;
  cap.position.y = capBaseY + capH * 0.5;
  cap.castShadow = true;
  cap.receiveShadow = true;
  g.add(cap);

  // Subtle overhanging frost collar below intact cap (Khafre signature)
  if (intactOverhang) {
    const collar = new THREE.Mesh(
      new THREE.CylinderGeometry(capR * 0.98, capR * 1.03, capH * 0.08, 4),
      opts.frostMat
    );
    collar.rotation.y = Math.PI / 4;
    collar.position.y = capBaseY + capH * 0.02;
    g.add(collar);
  }

  // Warm amber solar-beacon uplight strips along base edges
  const sideLen = radius * Math.SQRT2;
  const halfSide = sideLen * 0.5;
  if (opts.baseBeacons) {
    const stripThick = Math.max(0.008, radius * 0.028);
    const stripLen = sideLen * 0.72;
    const offsets: Array<[number, number, number]> = [
      [0, halfSide + stripThick * 0.7, 0],
      [0, -halfSide - stripThick * 0.7, 0],
      [halfSide + stripThick * 0.7, 0, Math.PI / 2],
      [-halfSide - stripThick * 0.7, 0, Math.PI / 2],
    ];
    for (const [ox, oz, ry] of offsets) {
      const strip = new THREE.Mesh(
        new THREE.BoxGeometry(stripLen, stripThick * 0.65, stripThick),
        opts.beaconMat
      );
      strip.position.set(ox, stripThick * 0.35, oz);
      strip.rotation.y = ry;
      g.add(strip);
    }
  }

  // Ascending diagonal solar-beacon edge rails along Khufu's arrises
  if (opts.edgeBeacons) {
    const startF = 0.04;
    const endF = 0.84;
    const corners: Array<[number, number]> = [
      [1, 1],
      [-1, 1],
      [-1, -1],
      [1, -1],
    ];
    const upVec = new THREE.Vector3(0, 1, 0);
    for (const [sx, sz] of corners) {
      const p0 = new THREE.Vector3(
        sx * halfSide * (1 - startF) * 1.015,
        height * startF,
        sz * halfSide * (1 - startF) * 1.015
      );
      const p1 = new THREE.Vector3(
        sx * halfSide * (1 - endF) * 1.015,
        height * endF,
        sz * halfSide * (1 - endF) * 1.015
      );
      const dir = new THREE.Vector3().subVectors(p1, p0);
      const len = dir.length();
      const rail = new THREE.Mesh(
        new THREE.BoxGeometry(0.008, len, 0.008),
        opts.beaconMat
      );
      rail.position.copy(p0).addScaledVector(dir, 0.5);
      rail.quaternion.setFromUnitVectors(upVec, dir.normalize());
      g.add(rail);
    }
  }

  return g;
}

function buildSphinx(mats: {
  sandstone: THREE.Material;
  darkStone: THREE.Material;
  frost: THREE.Material;
  lapis: THREE.Material;
  gold: THREE.Material;
  basalt: THREE.Material;
  beacon: THREE.Material;
  granite: THREE.Material;
}): THREE.Group {
  const s = new THREE.Group();

  // Solar uplight plinth beneath the Sphinx (bottom y = 0)
  const plinthBase = new THREE.Mesh(
    new THREE.BoxGeometry(0.24, 0.014, 0.44),
    mats.basalt
  );
  plinthBase.position.set(0, 0.007, 0.01);
  plinthBase.receiveShadow = true;
  s.add(plinthBase);

  const plinthTop = new THREE.Mesh(
    new THREE.BoxGeometry(0.21, 0.012, 0.40),
    mats.darkStone
  );
  plinthTop.position.set(0, 0.02, 0.01);
  plinthTop.receiveShadow = true;
  s.add(plinthTop);

  // Recessed amber uplight strips along plinth rim
  const frontLight = new THREE.Mesh(
    new THREE.BoxGeometry(0.185, 0.006, 0.009),
    mats.beacon
  );
  frontLight.position.set(0, 0.016, 0.215);
  s.add(frontLight);
  for (const side of [-1, 1]) {
    const sideLight = new THREE.Mesh(
      new THREE.BoxGeometry(0.009, 0.006, 0.34),
      mats.beacon
    );
    sideLight.position.set(side * 0.109, 0.016, 0.02);
    s.add(sideLight);
    // Low brass-amber uplight sconce aimed toward paws
    const sconce = new THREE.Mesh(
      new THREE.BoxGeometry(0.016, 0.014, 0.016),
      mats.beacon
    );
    sconce.position.set(side * 0.095, 0.029, 0.18);
    s.add(sconce);
  }

  const py = 0.026; // Top of plinth

  // Outstretched lion paws (+Z forward)
  for (const side of [-1, 1]) {
    const px = side * 0.056;
    const leg = new THREE.Mesh(
      new THREE.BoxGeometry(0.044, 0.036, 0.155),
      mats.sandstone
    );
    leg.position.set(px, py + 0.018, 0.105);
    leg.castShadow = true;
    leg.receiveShadow = true;
    s.add(leg);

    // Foreleg upper bevel / muscle block
    const forearm = new THREE.Mesh(
      new THREE.BoxGeometry(0.040, 0.016, 0.105),
      mats.darkStone
    );
    forearm.position.set(px, py + 0.038, 0.075);
    s.add(forearm);

    // Rounded lion paw block with toe ridges
    const paw = new THREE.Mesh(
      new THREE.BoxGeometry(0.052, 0.028, 0.046),
      mats.sandstone
    );
    paw.position.set(px, py + 0.014, 0.175);
    paw.castShadow = true;
    s.add(paw);

    for (const toe of [-0.015, 0, 0.015]) {
      const ridge = new THREE.Mesh(
        new THREE.BoxGeometry(0.011, 0.020, 0.022),
        mats.darkStone
      );
      ridge.position.set(px + toe, py + 0.010, 0.194);
      s.add(ridge);
    }

    // Frost dusting atop each paw
    const pawFrost = new THREE.Mesh(
      new THREE.BoxGeometry(0.042, 0.005, 0.034),
      mats.frost
    );
    pawFrost.position.set(px, py + 0.030, 0.170);
    s.add(pawFrost);
  }

  // Dream Stele tablet centered between forepaws
  const stele = new THREE.Mesh(
    new THREE.BoxGeometry(0.032, 0.062, 0.009),
    mats.granite
  );
  stele.position.set(0, py + 0.031, 0.118);
  stele.castShadow = true;
  s.add(stele);
  const steleCap = new THREE.Mesh(
    new THREE.CylinderGeometry(0.016, 0.016, 0.009, 10, 1, false, 0, Math.PI),
    mats.granite
  );
  steleCap.rotation.z = Math.PI / 2;
  steleCap.rotation.y = Math.PI / 2;
  steleCap.position.set(0, py + 0.062, 0.118);
  s.add(steleCap);

  // Subtle snow drift between the paws
  const pawDrift = new THREE.Mesh(
    new THREE.SphereGeometry(0.038, 10, 6),
    mats.frost
  );
  pawDrift.scale.set(1.1, 0.25, 1.5);
  pawDrift.position.set(0, py + 0.004, 0.155);
  s.add(pawDrift);

  // Deep ribcage torso & weathered stratified limestone courses
  const shoulder = new THREE.Mesh(
    new THREE.BoxGeometry(0.142, 0.098, 0.105),
    mats.sandstone
  );
  shoulder.position.set(0, py + 0.052, 0.025);
  shoulder.castShadow = true;
  shoulder.receiveShadow = true;
  s.add(shoulder);

  const midRib = new THREE.Mesh(
    new THREE.BoxGeometry(0.128, 0.088, 0.115),
    mats.darkStone
  );
  midRib.position.set(0, py + 0.044, -0.068);
  midRib.castShadow = true;
  s.add(midRib);

  const strataBand = new THREE.Mesh(
    new THREE.BoxGeometry(0.132, 0.014, 0.22),
    mats.sandstone
  );
  strataBand.position.set(0, py + 0.056, -0.035);
  s.add(strataBand);

  // Arched lion spine & back frost mantle
  const spine = new THREE.Mesh(
    new THREE.BoxGeometry(0.110, 0.028, 0.195),
    mats.sandstone
  );
  spine.position.set(0, py + 0.094, -0.042);
  s.add(spine);

  const backFrost = new THREE.Mesh(
    new THREE.BoxGeometry(0.096, 0.008, 0.178),
    mats.frost
  );
  backFrost.position.set(0, py + 0.110, -0.044);
  s.add(backFrost);

  // Rounded crouching hind haunches & tucked thighs
  const rump = new THREE.Mesh(
    new THREE.BoxGeometry(0.136, 0.082, 0.088),
    mats.sandstone
  );
  rump.position.set(0, py + 0.041, -0.142);
  rump.castShadow = true;
  s.add(rump);

  for (const side of [-1, 1]) {
    const haunch = new THREE.Mesh(
      new THREE.SphereGeometry(0.048, 10, 8),
      mats.darkStone
    );
    haunch.scale.set(0.68, 0.92, 1.38);
    haunch.position.set(side * 0.060, py + 0.042, -0.118);
    s.add(haunch);
  }

  // Sculpted tail wrapping right haunch
  const tail = new THREE.Mesh(
    new THREE.BoxGeometry(0.020, 0.018, 0.105),
    mats.sandstone
  );
  tail.position.set(0.080, py + 0.016, -0.125);
  tail.rotation.y = -0.18;
  s.add(tail);

  // Proud upright chest / breastplate
  const chest = new THREE.Mesh(
    new THREE.BoxGeometry(0.118, 0.092, 0.048),
    mats.sandstone
  );
  chest.position.set(0, py + 0.072, 0.072);
  chest.rotation.x = -0.16;
  chest.castShadow = true;
  s.add(chest);

  const chestFrost = new THREE.Mesh(
    new THREE.BoxGeometry(0.100, 0.008, 0.036),
    mats.frost
  );
  chestFrost.position.set(0, py + 0.116, 0.064);
  s.add(chestFrost);

  // Neck pedestal
  const neck = new THREE.Mesh(
    new THREE.CylinderGeometry(0.030, 0.042, 0.036, 8),
    mats.darkStone
  );
  neck.position.set(0, py + 0.124, 0.042);
  s.add(neck);

  // Head assembly
  const headY = py + 0.168;
  const headZ = 0.046;

  // Main face block
  const face = new THREE.Mesh(
    new THREE.BoxGeometry(0.056, 0.062, 0.054),
    mats.sandstone
  );
  face.position.set(0, headY, headZ);
  face.castShadow = true;
  s.add(face);

  // Brow ridge & weathered nose bridge
  const brow = new THREE.Mesh(
    new THREE.BoxGeometry(0.052, 0.010, 0.012),
    mats.darkStone
  );
  brow.position.set(0, headY + 0.015, headZ + 0.026);
  s.add(brow);

  const nose = new THREE.Mesh(
    new THREE.BoxGeometry(0.013, 0.018, 0.010),
    mats.darkStone
  );
  nose.position.set(0, headY + 0.001, headZ + 0.026);
  s.add(nose);

  // Subtle carved ceremonial beard block
  const beard = new THREE.Mesh(
    new THREE.BoxGeometry(0.016, 0.034, 0.016),
    mats.darkStone
  );
  beard.position.set(0, headY - 0.034, headZ + 0.024);
  s.add(beard);

  // Flared Nemes headdress — crown vault
  const crown = new THREE.Mesh(
    new THREE.BoxGeometry(0.078, 0.024, 0.078),
    mats.sandstone
  );
  crown.position.set(0, headY + 0.032, headZ - 0.006);
  s.add(crown);

  const crownFrost = new THREE.Mesh(
    new THREE.BoxGeometry(0.070, 0.007, 0.070),
    mats.frost
  );
  crownFrost.position.set(0, headY + 0.047, headZ - 0.006);
  s.add(crownFrost);

  // Nemes forehead band + golden uraeus cobra crest
  const browBand = new THREE.Mesh(
    new THREE.BoxGeometry(0.068, 0.010, 0.010),
    mats.lapis
  );
  browBand.position.set(0, headY + 0.028, headZ + 0.028);
  s.add(browBand);

  const uraeus = new THREE.Mesh(
    new THREE.BoxGeometry(0.011, 0.022, 0.012),
    mats.gold
  );
  uraeus.position.set(0, headY + 0.038, headZ + 0.032);
  s.add(uraeus);

  // Flared left & right Nemes wings with lapis stripe accents
  for (const side of [-1, 1]) {
    const wing = new THREE.Mesh(
      new THREE.BoxGeometry(0.028, 0.092, 0.050),
      mats.sandstone
    );
    wing.position.set(side * 0.044, headY - 0.008, headZ + 0.002);
    wing.rotation.z = side * 0.28;
    wing.castShadow = true;
    s.add(wing);

    // Front flared lappet draping onto chest
    const lappet = new THREE.Mesh(
      new THREE.BoxGeometry(0.024, 0.056, 0.016),
      mats.sandstone
    );
    lappet.position.set(side * 0.046, headY - 0.046, headZ + 0.020);
    lappet.rotation.z = side * 0.06;
    s.add(lappet);

    // Alternating weathered lapis-blue bands across the nemes
    for (let bi = 0; bi < 4; bi++) {
      const stripe = new THREE.Mesh(
        new THREE.BoxGeometry(0.026, 0.006, 0.019),
        bi % 2 === 0 ? mats.lapis : mats.gold
      );
      stripe.position.set(
        side * (0.042 + bi * 0.003),
        headY + 0.012 - bi * 0.018,
        headZ + 0.022
      );
      stripe.rotation.z = side * 0.14;
      s.add(stripe);
    }
  }

  // Rear nemes pigtail tapering onto upper back
  const tailNemes = new THREE.Mesh(
    new THREE.BoxGeometry(0.032, 0.068, 0.026),
    mats.darkStone
  );
  tailNemes.position.set(0, headY - 0.024, headZ - 0.042);
  tailNemes.rotation.x = 0.24;
  s.add(tailNemes);

  return s;
}

function buildLandmark(): THREE.Group {
  const outer = new THREE.Group();
  const inner = new THREE.Group();

  const coreMat = new THREE.MeshStandardMaterial({
    color: 0xc9a063,
    roughness: 0.9,
    metalness: 0.04,
  });
  const tierMat = new THREE.MeshStandardMaterial({
    color: 0xa67c46,
    roughness: 0.93,
    metalness: 0.03,
  });
  const capMat = new THREE.MeshStandardMaterial({
    color: 0xefe3ca,
    roughness: 0.36,
    metalness: 0.18,
    emissive: 0x3b2a14,
    emissiveIntensity: 0.18,
  });
  const frostMat = new THREE.MeshStandardMaterial({
    color: 0xdce4ea,
    roughness: 0.86,
    metalness: 0.02,
  });
  const graniteMat = new THREE.MeshStandardMaterial({
    color: 0x825144,
    roughness: 0.84,
    metalness: 0.08,
  });
  const sandstoneMat = new THREE.MeshStandardMaterial({
    color: 0xc49558,
    roughness: 0.91,
    metalness: 0.03,
  });
  const darkStoneMat = new THREE.MeshStandardMaterial({
    color: 0x8c683d,
    roughness: 0.94,
    metalness: 0.04,
  });
  const basaltMat = new THREE.MeshStandardMaterial({
    color: 0x3b3530,
    roughness: 0.86,
    metalness: 0.12,
  });
  const lapisMat = new THREE.MeshStandardMaterial({
    color: 0x2c4f72,
    roughness: 0.62,
    metalness: 0.16,
  });
  const goldMat = new THREE.MeshStandardMaterial({
    color: 0xdfb155,
    roughness: 0.32,
    metalness: 0.72,
    emissive: 0x4f320d,
    emissiveIntensity: 0.25,
  });
  const beaconMat = new THREE.MeshStandardMaterial({
    color: 0xffc670,
    emissive: 0xff9e2c,
    emissiveIntensity: 1.9,
    roughness: 0.25,
    metalness: 0.2,
  });
  const plateauMat = new THREE.MeshStandardMaterial({
    color: 0xb78f5c,
    roughness: 0.95,
    metalness: 0.02,
  });

  // Frosted desert plateau sandstone base apron (bottom at y = 0)
  const apronLower = new THREE.Mesh(
    new THREE.BoxGeometry(1.74, 0.018, 1.38),
    darkStoneMat
  );
  apronLower.position.set(0, 0.009, 0.04);
  apronLower.receiveShadow = true;
  inner.add(apronLower);

  const plateauTop = 0.032;
  const apronUpper = new THREE.Mesh(
    new THREE.BoxGeometry(1.56, 0.014, 1.2),
    plateauMat
  );
  apronUpper.position.set(0, 0.025, 0.03);
  apronUpper.receiveShadow = true;
  inner.add(apronUpper);

  // Subtle wind-swept frost patches clinging to the plateau ledges
  const frostPatchSpecs: Array<[number, number, number, number]> = [
    [-0.64, -0.34, 0.34, 0.22],
    [0.58, 0.42, 0.32, 0.20],
    [-0.08, 0.48, 0.42, 0.16],
    [0.12, -0.46, 0.40, 0.18],
  ];
  for (const [px, pz, sx, sz] of frostPatchSpecs) {
    const patch = new THREE.Mesh(
      new THREE.CylinderGeometry(0.5, 0.56, 0.006, 9),
      frostMat
    );
    patch.scale.set(sx, 1, sz);
    patch.position.set(px, plateauTop + 0.001, pz);
    inner.add(patch);
  }

  // Low sweeping plateau edge dune drifts
  const driftSpecs: Array<[number, number, number, number, number]> = [
    [-0.78, 0.44, 0.28, 0.042, 0.22],
    [0.74, -0.38, 0.32, 0.046, 0.24],
    [0.72, 0.34, 0.24, 0.034, 0.22],
    [-0.74, -0.40, 0.26, 0.038, 0.18],
  ];
  for (const [dx, dz, rx, ry, rz] of driftSpecs) {
    const drift = new THREE.Mesh(
      new THREE.SphereGeometry(1, 10, 6),
      sandstoneMat
    );
    drift.scale.set(rx, ry, rz);
    drift.position.set(dx, plateauTop * 0.45, dz);
    inner.add(drift);
  }

  // Khufu (Great Pyramid) — massive left-back focal silhouette
  const khufu = buildPyramid({
    radius: 0.43,
    height: 0.88,
    tiers: 10,
    capRatio: 0.13,
    edgeBeacons: true,
    baseBeacons: true,
    coreMat,
    tierMat,
    capMat,
    frostMat,
    graniteMat,
    beaconMat,
  });
  khufu.position.set(-0.24, plateauTop, -0.04);
  inner.add(khufu);

  // Khafre — taller-seeming flanking pyramid on raised bedrock plinth with intact casing cap
  const khafrePlinthH = 0.055;
  const khafrePlinth = new THREE.Mesh(
    new THREE.BoxGeometry(0.64, khafrePlinthH, 0.64),
    darkStoneMat
  );
  khafrePlinth.position.set(0.29, plateauTop + khafrePlinthH * 0.5, -0.20);
  khafrePlinth.receiveShadow = true;
  inner.add(khafrePlinth);

  const khafre = buildPyramid({
    radius: 0.385,
    height: 0.895,
    tiers: 8,
    capRatio: 0.27,
    intactOverhang: true,
    baseBeacons: true,
    coreMat,
    tierMat,
    capMat,
    frostMat,
    graniteMat,
    beaconMat,
  });
  khafre.position.set(0.29, plateauTop + khafrePlinthH, -0.20);
  inner.add(khafre);

  // Menkaure — smaller third pyramid forward-left with red-granite lower band
  const menkaure = buildPyramid({
    radius: 0.20,
    height: 0.42,
    tiers: 6,
    capRatio: 0.16,
    graniteBand: true,
    coreMat,
    tierMat,
    capMat,
    frostMat,
    graniteMat,
    beaconMat,
  });
  menkaure.position.set(-0.56, plateauTop, 0.22);
  inner.add(menkaure);

  // Three Queen Pyramids flanking foreground between Menkaure and Sphinx
  const queens: Array<[number, number, number, number]> = [
    [-0.33, 0.345, 0.070, 0.145],
    [-0.19, 0.345, 0.066, 0.134],
    [-0.055, 0.345, 0.062, 0.125],
  ];
  for (const [qx, qz, qr, qh] of queens) {
    const q = buildPyramid({
      radius: qr,
      height: qh,
      tiers: 4,
      capRatio: 0.2,
      coreMat,
      tierMat,
      capMat,
      frostMat,
      graniteMat,
      beaconMat,
    });
    q.position.set(qx, plateauTop, qz);
    inner.add(q);
  }

  // Processional causeway linking Khafre terrace toward the Sphinx court
  const causewayYaw = 0.22;
  const causeway = new THREE.Mesh(
    new THREE.BoxGeometry(0.11, 0.014, 0.22),
    plateauMat
  );
  causeway.position.set(0.32, plateauTop + 0.007, 0.17);
  causeway.rotation.y = causewayYaw;
  inner.add(causeway);
  for (const side of [-1, 1]) {
    const px = 0.32 + Math.cos(causewayYaw) * side * 0.05;
    const pz = 0.17 - Math.sin(causewayYaw) * side * 0.05;
    const parapet = new THREE.Mesh(
      new THREE.BoxGeometry(0.014, 0.022, 0.22),
      darkStoneMat
    );
    parapet.position.set(px, plateauTop + 0.011, pz);
    parapet.rotation.y = causewayYaw;
    inner.add(parapet);
    const bollard = new THREE.Mesh(
      new THREE.BoxGeometry(0.012, 0.016, 0.012),
      beaconMat
    );
    bollard.position.set(
      px + Math.sin(causewayYaw) * 0.07,
      plateauTop + 0.026,
      pz + Math.cos(causewayYaw) * 0.07
    );
    inner.add(bollard);
  }

  // The Great Sphinx — crouched forward-right facing +Z/+X toward viewer/train
  const sphinx = buildSphinx({
    sandstone: sandstoneMat,
    darkStone: darkStoneMat,
    frost: frostMat,
    lapis: lapisMat,
    gold: goldMat,
    basalt: basaltMat,
    beacon: beaconMat,
    granite: graniteMat,
  });
  sphinx.position.set(0.36, plateauTop, 0.40);
  sphinx.rotation.y = 0.28;
  inner.add(sphinx);

  // Normalize strictly so base min.y = 0 and max height = 1.0 unit
  inner.updateMatrixWorld(true);
  const rawBox = new THREE.Box3().setFromObject(inner);
  const rawSize = new THREE.Vector3();
  rawBox.getSize(rawSize);
  const normScale = 1.0 / Math.max(rawSize.y, 0.001);
  inner.scale.setScalar(normScale);
  inner.position.set(
    -((rawBox.min.x + rawBox.max.x) * 0.5) * normScale,
    -rawBox.min.y * normScale,
    -((rawBox.min.z + rawBox.max.z) * 0.5) * normScale
  );
  outer.add(inner);
  outer.name = "Africa_GreatPyramids_Sphinx";

  return outer;
}

function buildDuneMound(
  widthX: number,
  heightY: number,
  depthZ: number,
  duneMat: THREE.Material,
  frostMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const base = new THREE.Mesh(
    new THREE.SphereGeometry(1, 14, 8, 0, Math.PI * 2, 0, Math.PI * 0.55),
    duneMat
  );
  base.scale.set(widthX, heightY, depthZ);
  base.position.y = 0;
  base.receiveShadow = true;
  g.add(base);

  // Asymmetric leeward frost-dusted crest
  const crest = new THREE.Mesh(
    new THREE.SphereGeometry(1, 12, 6, 0, Math.PI * 2, 0, Math.PI * 0.5),
    frostMat
  );
  crest.scale.set(widthX * 0.78, heightY * 0.26, depthZ * 0.46);
  crest.position.set(0, heightY * 0.78, depthZ * 0.14);
  g.add(crest);
  return g;
}

function buildObelisk(
  height: number,
  tiltX: number,
  tiltZ: number,
  graniteMat: THREE.Material,
  goldTipMat: THREE.Material,
  frostMat: THREE.Material,
  brokenTop: boolean
): THREE.Group {
  const g = new THREE.Group();
  const pedH = 0.75;
  const ped = new THREE.Mesh(
    new THREE.BoxGeometry(1.5, pedH, 1.5),
    graniteMat
  );
  ped.position.y = pedH * 0.5;
  g.add(ped);

  const pedFrost = new THREE.Mesh(
    new THREE.BoxGeometry(1.54, 0.14, 1.54),
    frostMat
  );
  pedFrost.position.y = pedH;
  g.add(pedFrost);

  const shaftPivot = new THREE.Group();
  shaftPivot.position.y = pedH;
  shaftPivot.rotation.set(tiltX, 0, tiltZ);

  const shaftH = brokenTop ? height * 0.62 : height;
  const rBot = 0.52;
  const rTop = brokenTop ? 0.36 : 0.24;
  const shaft = new THREE.Mesh(
    new THREE.CylinderGeometry(rTop, rBot, shaftH, 4),
    graniteMat
  );
  shaft.rotation.y = Math.PI / 4;
  shaft.position.y = shaftH * 0.5;
  shaft.castShadow = true;
  shaftPivot.add(shaft);

  if (!brokenTop) {
    const tipH = height * 0.14;
    const tip = new THREE.Mesh(
      new THREE.ConeGeometry(rTop * 1.02, tipH, 4),
      goldTipMat
    );
    tip.rotation.y = Math.PI / 4;
    tip.position.y = shaftH + tipH * 0.5;
    shaftPivot.add(tip);
  } else {
    // Fallen cracked upper shaft resting right beside pedestal (kept tight within footprint)
    const fallen = new THREE.Mesh(
      new THREE.CylinderGeometry(0.22, 0.34, height * 0.34, 4),
      graniteMat
    );
    fallen.rotation.set(Math.PI * 0.44, 0.3, 0.6);
    fallen.position.set(1.05, 0.34, 0.42);
    g.add(fallen);
    const fallenTip = new THREE.Mesh(
      new THREE.ConeGeometry(0.22, height * 0.11, 4),
      goldTipMat
    );
    fallenTip.rotation.set(Math.PI * 0.44, 0.3, 0.6);
    fallenTip.position.set(1.05 + Math.sin(0.6) * height * 0.20, 0.34, 0.42 + Math.cos(0.6) * height * 0.08);
    g.add(fallenTip);
  }

  g.add(shaftPivot);
  return g;
}

function buildColonnade(
  count: number,
  seed: number,
  sandstoneMat: THREE.Material,
  darkStoneMat: THREE.Material,
  frostMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const spacing = 2.15;
  const startX = -((count - 1) * spacing) * 0.5;
  const colHeights: number[] = [];

  for (let i = 0; i < count; i++) {
    const cx = startX + i * spacing;
    const broken = seeded(seed + i * 7.3) > 0.72;
    const colH = broken ? 2.4 + seeded(seed + i * 11.1) * 1.4 : 4.2 + seeded(seed + i * 5.7) * 0.3;
    colHeights.push(broken ? 0 : colH);

    // Base plinth
    const base = new THREE.Mesh(
      new THREE.BoxGeometry(1.15, 0.42, 1.15),
      darkStoneMat
    );
    base.position.set(cx, 0.21, 0);
    g.add(base);

    // Stacked sandstone column drums with subtle seismic drift
    const drums = broken ? 3 : 5;
    const drumH = colH / drums;
    for (let d = 0; d < drums; d++) {
      const r = 0.42 - d * 0.022;
      const offX = (seeded(seed + i * 19 + d * 3) - 0.5) * 0.08;
      const offZ = (seeded(seed + i * 23 + d * 5) - 0.5) * 0.08;
      const drum = new THREE.Mesh(
        new THREE.CylinderGeometry(r * 0.96, r, drumH * 0.96, 10),
        d % 2 === 0 ? sandstoneMat : darkStoneMat
      );
      drum.position.set(cx + offX, 0.42 + d * drumH + drumH * 0.5, offZ);
      g.add(drum);
    }

    if (!broken) {
      // Flared lotus/papyrus capital
      const cap = new THREE.Mesh(
        new THREE.CylinderGeometry(0.68, 0.36, 0.62, 10),
        sandstoneMat
      );
      cap.position.set(cx, 0.42 + colH + 0.31, 0);
      g.add(cap);
      const abacus = new THREE.Mesh(
        new THREE.BoxGeometry(1.24, 0.24, 1.18),
        frostMat
      );
      abacus.position.set(cx, 0.42 + colH + 0.72, 0);
      g.add(abacus);
    } else {
      const snowCap = new THREE.Mesh(
        new THREE.CylinderGeometry(0.32, 0.36, 0.14, 10),
        frostMat
      );
      snowCap.position.set(cx, 0.42 + colH + 0.07, 0);
      g.add(snowCap);
    }
  }

  // Span intact adjacent columns with weathered frosted architrave lintel
  for (let i = 0; i < count - 1; i++) {
    if (colHeights[i] > 0 && colHeights[i + 1] > 0) {
      const ly = 0.42 + Math.min(colHeights[i], colHeights[i + 1]) + 1.02;
      const lintel = new THREE.Mesh(
        new THREE.BoxGeometry(spacing + 0.95, 0.46, 0.96),
        sandstoneMat
      );
      lintel.position.set(startX + i * spacing + spacing * 0.5, ly, 0);
      g.add(lintel);

      const frostTop = new THREE.Mesh(
        new THREE.BoxGeometry(spacing + 0.9, 0.11, 0.92),
        frostMat
      );
      frostTop.position.set(startX + i * spacing + spacing * 0.5, ly + 0.28, 0);
      g.add(frostTop);
    }
  }

  return g;
}

function buildFrozenPalm(
  height: number,
  leanX: number,
  leanZ: number,
  seed: number,
  trunkMat: THREE.Material,
  frondMat: THREE.Material,
  frostMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const segments = 6;
  const segH = height / segments;
  let cx = 0;
  let cy = 0;
  let cz = 0;

  for (let i = 0; i < segments; i++) {
    const f = i / segments;
    const rBot = 0.26 * (1 - f * 0.38);
    const rTop = 0.26 * (1 - (f + 1 / segments) * 0.38);
    const seg = new THREE.Mesh(
      new THREE.CylinderGeometry(rTop, rBot, segH * 1.08, 7),
      trunkMat
    );
    const stepX = leanX * (0.25 + f * 0.55) / segments;
    const stepZ = leanZ * (0.25 + f * 0.55) / segments;
    seg.position.set(cx + stepX * 0.5, cy + segH * 0.5, cz + stepZ * 0.5);
    seg.rotation.set(stepZ * 2.2, 0, -stepX * 2.2);
    g.add(seg);
    cx += stepX;
    cy += segH;
    cz += stepZ;
  }

  // Crown of drooping frozen frond silhouettes
  const frondCount = 7;
  for (let i = 0; i < frondCount; i++) {
    const ang = (i / frondCount) * Math.PI * 2 + seeded(seed + i * 3.1) * 0.35;
    const frondLen = 1.75 + seeded(seed + i * 5.3) * 0.55;
    const droop = 0.52 + seeded(seed + i * 7.7) * 0.34;
    const frondGroup = new THREE.Group();
    frondGroup.position.set(cx, cy - 0.08, cz);
    frondGroup.rotation.y = ang;

    const blade = new THREE.Mesh(
      new THREE.BoxGeometry(frondLen, 0.06, 0.32),
      frondMat
    );
    blade.position.set(frondLen * 0.48, -Math.sin(droop) * frondLen * 0.24, 0);
    blade.rotation.z = -droop;
    frondGroup.add(blade);

    const frostEdge = new THREE.Mesh(
      new THREE.BoxGeometry(frondLen * 0.86, 0.03, 0.16),
      frostMat
    );
    frostEdge.position.set(frondLen * 0.46, -Math.sin(droop) * frondLen * 0.24 + 0.045, 0);
    frostEdge.rotation.z = -droop;
    frondGroup.add(frostEdge);

    g.add(frondGroup);
  }

  return g;
}

function buildSceneryChunk(chunkIndex: number, side: -1 | 1): THREE.Group {
  const g = new THREE.Group();
  const s = chunkIndex * 31.7 + (side > 0 ? 113.9 : 17.3);

  const duneMat = new THREE.MeshStandardMaterial({
    color: 0xb9915d,
    roughness: 0.94,
    metalness: 0.02,
  });
  const sandstoneMat = new THREE.MeshStandardMaterial({
    color: 0xc2975e,
    roughness: 0.92,
    metalness: 0.03,
  });
  const darkStoneMat = new THREE.MeshStandardMaterial({
    color: 0x84643c,
    roughness: 0.95,
    metalness: 0.03,
  });
  const graniteMat = new THREE.MeshStandardMaterial({
    color: 0x6f4a40,
    roughness: 0.82,
    metalness: 0.08,
  });
  const goldTipMat = new THREE.MeshStandardMaterial({
    color: 0xe7bd66,
    roughness: 0.34,
    metalness: 0.72,
    emissive: 0x855517,
    emissiveIntensity: 0.48,
  });
  const frostMat = new THREE.MeshStandardMaterial({
    color: 0xd9e1e7,
    roughness: 0.88,
    metalness: 0.02,
  });
  const trunkMat = new THREE.MeshStandardMaterial({
    color: 0x453528,
    roughness: 0.96,
  });
  const frondMat = new THREE.MeshStandardMaterial({
    color: 0x4d5b49,
    roughness: 0.88,
  });

  // Base sits at y = -1.0; ALL geometry kept strictly at |z| >= 11 and x in [-9, +9]

  // 1. Sweeping wind-sculpted frost-dusted sand dune mounds
  const duneCount = 2;
  for (let i = 0; i < duneCount; i++) {
    const wX = 3.2 + seeded(s + i * 5.1) * 1.9; // max 5.1
    const hY = 1.15 + seeded(s + i * 7.3) * 1.65;
    const dZ = 2.6 + seeded(s + i * 9.7) * 1.8; // max 4.4
    const dune = buildDuneMound(wX, hY, dZ, duneMat, frostMat);
    const maxOffsetX = Math.max(0.2, 8.8 - wX);
    const dx = (seeded(s + i * 13.3) * 2 - 1) * maxOffsetX;
    const minAbsZ = 11.4 + dZ; // guarantees |z| - dZ >= 11.4 > 11.0
    const dz = side * (minAbsZ + seeded(s + i * 17.9) * 8.5 + i * 3.8);
    dune.position.set(dx, -1.0, dz);
    g.add(dune);
  }

  // 2. Archetype feature per chunk: obelisk, colonnade, or oasis cluster
  const roll = seeded(s + 41.2);
  if (roll < 0.36) {
    // Tilted cracked granite obelisk with faint gold tip
    const h = 5.4 + seeded(s + 43.1) * 3.4;
    const broken = seeded(s + 47.9) > 0.58;
    const ob = buildObelisk(
      h,
      (seeded(s + 51.3) - 0.5) * 0.22,
      (seeded(s + 53.7) - 0.5) * 0.24,
      graniteMat,
      goldTipMat,
      frostMat,
      broken
    );
    const ox = (seeded(s + 59.1) * 2 - 1) * 4.2;
    const oz = side * (14.2 + seeded(s + 61.7) * 7.5);
    ob.position.set(ox, -1.0, oz);
    ob.rotation.y = seeded(s + 67.3) * Math.PI * 2;
    g.add(ob);
  } else if (roll < 0.7) {
    // Weathered temple colonnade pillars
    const count = seeded(s + 71.9) > 0.45 ? 3 : 2;
    const col = buildColonnade(count, s + 73.1, sandstoneMat, darkStoneMat, frostMat);
    const cx = (seeded(s + 79.3) * 2 - 1) * 3.6;
    const cz = side * (14.8 + seeded(s + 83.5) * 8.2);
    col.position.set(cx, -1.0, cz);
    // Keep narrow along Z so rotation never dips below |z| = 11
    col.rotation.y = (seeded(s + 89.7) - 0.5) * 0.35;
    g.add(col);
  } else {
    // Sparse frozen oasis palm tree silhouette cluster
    const palmCount = seeded(s + 91.1) > 0.4 ? 2 : 1;
    for (let i = 0; i < palmCount; i++) {
      const h = 4.6 + seeded(s + 97.3 + i * 11) * 2.6;
      const palm = buildFrozenPalm(
        h,
        (seeded(s + 101.7 + i * 7) - 0.5) * 1.4,
        (seeded(s + 103.9 + i * 5) - 0.5) * 1.1,
        s + 107 + i * 19,
        trunkMat,
        frondMat,
        frostMat
      );
      const px = (seeded(s + 109.3 + i * 13) * 2 - 1) * 4.8;
      const pz = side * (14.2 + seeded(s + 113.1 + i * 17) * 6.8 + i * 2.4);
      palm.position.set(px, -1.0, pz);
      g.add(palm);
    }
  }

  // 3. Occasional lone distant frozen palm accent on obelisk/colonnade chunks
  if (roll < 0.7 && seeded(s + 127.4) > 0.52) {
    const palm = buildFrozenPalm(
      4.2 + seeded(s + 131.2) * 2.0,
      (seeded(s + 137.8) - 0.5) * 1.1,
      (seeded(s + 139.6) - 0.5) * 0.9,
      s + 149,
      trunkMat,
      frondMat,
      frostMat
    );
    const px = (seeded(s + 151.4) * 2 - 1) * 5.2;
    const pz = side * (19.5 + seeded(s + 157.8) * 6.2);
    palm.position.set(px, -1.0, pz);
    g.add(palm);
  }

  return g;
}

export const africaContinent: ContinentModule = {
  config,
  buildLandmark,
  buildSceneryChunk,
};
