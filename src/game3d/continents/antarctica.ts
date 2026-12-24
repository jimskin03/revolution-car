import * as THREE from "three";
import type { ContinentConfig, ContinentModule } from "./types";

const config: ContinentConfig = {
  id: "antarctica",
  name: "Antarctica",
  region: "90° South · Amundsen Plateau",
  icon: "🧊",
  landmarkName: "South Pole Dome & Ceremonial Pole",
  landmarkTagline: "Humanity's last outpost beneath roaring emerald auroras",
  landmarkAssetId: "landmark_antarctica",
  landmarkScale: 48,
  landmarkZ: -46,
  hasViaductBridge: false,
  auroraBase: 0.92,
  starsVisible: true,
  sky: {
    top: [4, 9, 22],
    mid: [14, 58, 72],
    horizon: [104, 152, 182],
    haze: [78, 124, 154],
    ground: [
      [196, 220, 236],
      [164, 198, 222],
      [122, 162, 194],
    ],
  },
  baseTempC: [-72, -48],
  weatherWeights: {
    aurora_storm: 0.34,
    coldsnap: 0.24,
    whiteout: 0.18,
    icestorm: 0.14,
    snow: 0.1,
  },
  eventSeeds: [
    {
      id: "ant_dome_vault",
      kicker: "90° South · Geodesic Airlock",
      title: "The South Pole Dome Vault",
      body: "Searchlights catch a warm amber glow spilling from the arched snow-tunnel beneath the aluminum dome. Half-buried shelving holds cryo-sealed antibiotics, thermal exchange panels, and a still-pressurized atrium built for humanity's last winter.",
      choices: [
        {
          label: "Extract the cryo-medical lockers",
          detail: "Secure intact antibiotics and plasma packs before the tunnel shutters ice shut.",
          res: { medicine: 16, heat: -4, morale: 4 },
          faction: { commons: 6, rear: 4 },
        },
        {
          label: "Strip aluminum trusses & heater relays",
          detail: "Feed the workshops with polar-grade alloys and spare conduit couplings.",
          res: { parts: 18, heat: 5, order: -2 },
          faction: { guild: 8, directorate: 3 },
        },
        {
          label: "Open the amber atrium for passenger respite",
          detail: "Trade precious fuel and docking time to let weary cars stand beneath warm glass.",
          res: { morale: 14, heat: -6, food: -4 },
          faction: { commons: 8, rear: 7, directorate: -3 },
        },
      ],
    },
    {
      id: "ant_aurora_surge",
      kicker: "Amundsen Plateau · Geomagnetic Alert",
      title: "Roaring Emerald Aurora Storm",
      body: "Curtains of violet-emerald light ignite overhead from horizon to zenith. Induced DC currents hum along the wide-gauge steel rails, frying unshielded gauges while the locomotive's traction coils spike dangerously hot.",
      choices: [
        {
          label: "Ground the bogies with scrap copper shunts",
          detail: "Sacrifice spare wiring to protect vital cabin heat exchangers and instruments.",
          res: { parts: -8, heat: 8, order: 5 },
          faction: { guild: 7, directorate: 4 },
          condAll: 3,
        },
        {
          label: "Divert the induction surge into the boiler banks",
          detail: "Ride the storm edge for free thermal charge, risking frayed nerves and minor burns.",
          res: { heat: 15, medicine: -6, morale: -4 },
          faction: { directorate: 6, guild: -4 },
        },
        {
          label: "Black out the carriages and watch the sky",
          detail: "Shut non-essential lighting while engineers steer purely by amber trail beacons.",
          res: { heat: -4, morale: 10, order: -3 },
          faction: { independents: 7, commons: 5, directorate: -4 },
        },
      ],
    },
    {
      id: "ant_ice_core",
      kicker: "Polar Borehole · Deep Archive",
      title: "Brine-Conduit & Ice-Core Station",
      body: "Twin spherical radomes tick softly in the wind beside a drilled polar borehole. Inside the elevated wing, automated pumps still circulate heated brine water—alongside fragile glass vials of pre-Freeze atmospheric records.",
      choices: [
        {
          label: "Tap the insulated brine meltwater line",
          detail: "Top off cisterns with crystal glacial water at the cost of a cold-soaked crew shift.",
          res: { water: 18, medicine: -5, heat: -3 },
          faction: { commons: 6, guild: 4 },
        },
        {
          label: "Recover the climate logs & radome transponders",
          detail: "Preserve orbital ephemeris data and precision sensors for the next crossing.",
          res: { parts: 10, order: 8, morale: 4 },
          faction: { directorate: 7, independents: 5 },
        },
        {
          label: "Seal the wing before katabatic gusts collapse it",
          detail: "Prioritize hull integrity and keep all hands inside warm berths.",
          res: { heat: 4, medicine: 5, morale: -3 },
          faction: { rear: 5, guild: 3, independents: -4 },
        },
      ],
    },
    {
      id: "ant_barber_pole",
      kicker: "Ceremonial South Pole · Meridian Crossing",
      title: "Twelve Flags at the End of the Earth",
      body: "Every direction ahead points north. The red-and-white striped pole and chrome globe blaze faintly in the train's sweeping headlamp, ringed by torn expedition flags snapping horizontally in seventy-knot gusts.",
      choices: [
        {
          label: "Hold a lantern vigil at the meridian marker",
          detail: "Let representatives from every car mark the passage across the final latitude.",
          res: { morale: 15, water: -3, heat: -5 },
          faction: { commons: 7, rear: 8, independents: 6 },
        },
        {
          label: "Clear rime ice from the undercarriage at pace",
          detail: "Use the flat plateau to chip bogie ice and tighten couplers while keeping strict order.",
          res: { parts: 8, order: 9, morale: -5 },
          faction: { directorate: 8, guild: 5, rear: -6 },
          condAll: 4,
        },
        {
          label: "Issue hot broth rations beneath the aurora",
          detail: "Share heated galley stock across the rear berths to celebrate reaching 90° South.",
          res: { food: -8, morale: 12, order: 4 },
          faction: { rear: 9, commons: 5, directorate: -2 },
        },
      ],
    },
  ],
};

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

/**
 * Build a clean upper hemisphere from an icosahedron by clipping triangles
 * whose centroids lie below the equator and clamping near-equator vertices to y = 0.
 */
function buildClippedDomeGeometry(radius: number, detail: number): THREE.BufferGeometry {
  const base = new THREE.IcosahedronGeometry(radius, detail);
  const nonIdx = base.index ? base.toNonIndexed() : base.clone();
  const pos = nonIdx.getAttribute("position") as THREE.BufferAttribute;
  const kept: number[] = [];

  for (let i = 0; i < pos.count; i += 3) {
    const y0 = pos.getY(i);
    const y1 = pos.getY(i + 1);
    const y2 = pos.getY(i + 2);
    const maxY = Math.max(y0, y1, y2);
    const avgY = (y0 + y1 + y2) / 3;
    if (avgY < -radius * 0.04 || maxY < radius * 0.02) continue;

    for (let k = 0; k < 3; k++) {
      const idx = i + k;
      const vx = pos.getX(idx);
      const vy = pos.getY(idx);
      const vz = pos.getZ(idx);
      if (vy < 0) {
        const lenXZ = Math.hypot(vx, vz) || 1;
        kept.push((vx / lenXZ) * radius, 0, (vz / lenXZ) * radius);
      } else {
        kept.push(vx, vy, vz);
      }
    }
  }

  base.dispose();
  if (nonIdx !== base) nonIdx.dispose();

  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.Float32BufferAttribute(kept, 3));
  out.computeVertexNormals();
  return out;
}

/**
 * Create a sculpted flat-topped tabular blue iceberg with sheer translucent
 * glacial ice cliffs, subtle subsurface cyan glow, and a snow-capped plateau.
 */
function buildTabularIceberg(
  width: number,
  depth: number,
  height: number,
  seed: number,
  iceMat: THREE.Material,
  deepIceMat: THREE.Material,
  snowMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const sides = 7 + Math.floor(seeded(seed + 1) * 3);
  const topR = 0.92;
  const botR = 1.06;
  const geo = new THREE.CylinderGeometry(topR, botR, height, sides, 2, false);
  const pos = geo.getAttribute("position") as THREE.BufferAttribute;

  for (let i = 0; i < pos.count; i++) {
    let vx = pos.getX(i);
    let vy = pos.getY(i);
    let vz = pos.getZ(i);
    const angle = Math.atan2(vz, vx);
    const ny = (vy + height * 0.5) / height;
    const facet =
      0.86 +
      0.24 * Math.sin(angle * 3.0 + seed * 1.7) +
      0.14 * Math.cos(angle * 5.0 - seed * 2.3);
    const stepFactor = ny > 0.72 ? 0.94 : ny < 0.25 ? 1.08 : 1.0;
    vx *= width * 0.5 * facet * stepFactor;
    vz *= depth * 0.5 * facet * stepFactor;
    // Keep top mostly tabular with subtle wind-sculpted undulation
    if (ny > 0.96) {
      vy = height * 0.5 + (seeded(seed + Math.round(angle * 10) + 17) - 0.5) * height * 0.045;
    } else if (ny < 0.04) {
      vy = -height * 0.5;
    }
    pos.setXYZ(i, vx, vy, vz);
  }
  geo.computeVertexNormals();

  const mainSlab = new THREE.Mesh(geo, iceMat);
  mainSlab.position.y = height * 0.5;
  g.add(mainSlab);

  // Subtle recessed dark-cyan strata band near base
  const strata = new THREE.Mesh(
    new THREE.CylinderGeometry(topR * 0.98, botR * 1.03, height * 0.24, sides),
    deepIceMat
  );
  strata.scale.set(width * 0.51, 1, depth * 0.51);
  strata.rotation.y = seeded(seed + 5) * Math.PI * 0.4;
  strata.position.y = height * 0.14;
  g.add(strata);

  // Flat wind-packed snow plateau cap
  const capGeo = new THREE.CylinderGeometry(topR * 0.9, topR * 0.98, Math.max(0.02, height * 0.09), sides);
  const capPos = capGeo.getAttribute("position") as THREE.BufferAttribute;
  for (let i = 0; i < capPos.count; i++) {
    const vx = capPos.getX(i);
    const vz = capPos.getZ(i);
    const angle = Math.atan2(vz, vx);
    const facet =
      0.86 +
      0.24 * Math.sin(angle * 3.0 + seed * 1.7) +
      0.14 * Math.cos(angle * 5.0 - seed * 2.3);
    capPos.setX(i, vx * width * 0.47 * facet);
    capPos.setZ(i, vz * depth * 0.47 * facet);
  }
  capGeo.computeVertexNormals();
  const cap = new THREE.Mesh(capGeo, snowMat);
  cap.position.y = height * 0.98;
  g.add(cap);

  // Flanking calved ice buttress
  const buttressH = height * (0.42 + seeded(seed + 9) * 0.22);
  const bGeo = new THREE.ConeGeometry(Math.min(width, depth) * 0.34, buttressH, 6);
  const buttress = new THREE.Mesh(bGeo, deepIceMat);
  const sideSign = seeded(seed + 11) > 0.5 ? 1 : -1;
  buttress.position.set(sideSign * width * 0.36, buttressH * 0.44, depth * 0.18);
  buttress.rotation.z = -sideSign * 0.18;
  g.add(buttress);

  return g;
}

/**
 * Create a crisp jagged glacial ice spire cluster with faint cyan subsurface glow.
 */
function buildIceSpireCluster(
  baseHeight: number,
  seed: number,
  spireMat: THREE.Material,
  glowMat: THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const count = 3 + Math.floor(seeded(seed + 2) * 2);
  for (let i = 0; i < count; i++) {
    const h = baseHeight * (i === 0 ? 1.0 : 0.45 + seeded(seed + i * 7) * 0.38);
    const r = h * (0.16 + seeded(seed + i * 11) * 0.08);
    const cone = new THREE.Mesh(
      new THREE.ConeGeometry(r, h, 5 + (i % 2)),
      i === 0 ? spireMat : glowMat
    );
    const ang = seeded(seed + i * 13) * Math.PI * 2;
    const dist = i === 0 ? 0 : r * 1.4;
    cone.position.set(Math.cos(ang) * dist, h * 0.46, Math.sin(ang) * dist);
    cone.rotation.z = (seeded(seed + i * 17) - 0.5) * 0.38;
    cone.rotation.x = (seeded(seed + i * 19) - 0.5) * 0.28;
    cone.rotation.y = seeded(seed + i * 23) * Math.PI;
    g.add(cone);
  }
  return g;
}

/**
 * Build an unmistakable red-and-white barber-pole Ceremonial South Pole marker
 * with a true 3D helical red stripe, reflective chrome globe, and flag ring.
 */
function buildCeremonialSouthPole(
  snowMat: THREE.Material,
  chromeMat: THREE.Material
): THREE.Group {
  const poleGroup = new THREE.Group();

  const moundMat = snowMat;
  const whiteMat = new THREE.MeshStandardMaterial({
    color: 0xf4f8fc,
    roughness: 0.34,
    metalness: 0.1,
  });
  const redMat = new THREE.MeshStandardMaterial({
    color: 0xd92626,
    roughness: 0.32,
    metalness: 0.12,
  });
  const brassMat = new THREE.MeshStandardMaterial({
    color: 0xc9a04e,
    roughness: 0.28,
    metalness: 0.85,
  });
  const steelPoleMat = new THREE.MeshStandardMaterial({
    color: 0xc6d4e0,
    roughness: 0.3,
    metalness: 0.86,
  });

  // Compacted snow drift pad & circular brass collar
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.185, 0.215, 0.022, 18), moundMat);
  pad.position.y = 0.011;
  poleGroup.add(pad);

  const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.044, 0.018, 12), brassMat);
  plinth.position.y = 0.029;
  poleGroup.add(plinth);

  // White barber-pole shaft
  const shaftH = 0.165;
  const shaftR = 0.0165;
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(shaftR, shaftR, shaftH, 16), whiteMat);
  shaft.position.y = 0.038 + shaftH * 0.5;
  poleGroup.add(shaft);

  // True 3D helical red barber-pole stripe wrapping the shaft
  const pts: THREE.Vector3[] = [];
  const turns = 3.2;
  const segs = 56;
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const ang = t * Math.PI * 2 * turns;
    pts.push(
      new THREE.Vector3(
        Math.cos(ang) * (shaftR + 0.0018),
        0.042 + t * (shaftH - 0.008),
        Math.sin(ang) * (shaftR + 0.0018)
      )
    );
  }
  const helixCurve = new THREE.CatmullRomCurve3(pts);
  const stripe = new THREE.Mesh(new THREE.TubeGeometry(helixCurve, 64, 0.0046, 6, false), redMat);
  poleGroup.add(stripe);

  // Secondary top/bottom red bands & chrome globe collar
  const baseBand = new THREE.Mesh(new THREE.CylinderGeometry(shaftR + 0.003, shaftR + 0.003, 0.014, 14), redMat);
  baseBand.position.y = 0.044;
  poleGroup.add(baseBand);

  const topCollar = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.02, 0.018, 14), brassMat);
  topCollar.position.y = 0.038 + shaftH + 0.006;
  poleGroup.add(topCollar);

  // Gleaming reflective chrome globe atop the pole
  const globe = new THREE.Mesh(new THREE.SphereGeometry(0.034, 22, 16), chromeMat);
  globe.position.y = 0.038 + shaftH + 0.045;
  poleGroup.add(globe);

  // Subtle amber uplight beacons circling the ceremonial monument
  const beaconMat = new THREE.MeshBasicMaterial({ color: 0xffc66d });
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2 + Math.PI * 0.25;
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.0055, 8, 6), beaconMat);
    bulb.position.set(Math.cos(a) * 0.068, 0.024, Math.sin(a) * 0.068);
    poleGroup.add(bulb);
  }

  // Semicircular ring of colorful expedition flagpoles on tilted snowdrifts
  const flagColors = [
    0x1e66b8, // Antarctic Treaty blue
    0xd93838, // Crimson
    0x27a368, // Emerald
    0xf2c12e, // Gold
    0xe8732a, // Polar Orange
    0x23a9b8, // Cyan
    0xf0f4f8, // White
    0x8f3ec4, // Violet
    0x3347b5, // Royal Blue
    0xc42f6f, // Berry
    0x4bbf5a, // Kelly Green
    0xeb5338, // Vermilion
  ];

  const flagCount = 12;
  const ringR = 0.145;
  for (let i = 0; i < flagCount; i++) {
    // Semicircle framing the pole from the back and flanks (-160° to -20° in XZ so +Z stays clear)
    const t = i / (flagCount - 1);
    const angle = -Math.PI * 0.94 + t * Math.PI * 0.88;
    const fx = Math.cos(angle) * ringR;
    const fz = Math.sin(angle) * ringR;

    const flagUnit = new THREE.Group();
    flagUnit.position.set(fx, 0.014, fz);

    // Tilted local drift mound anchoring each pole
    const drift = new THREE.Mesh(new THREE.ConeGeometry(0.022, 0.026, 7), moundMat);
    drift.position.y = 0.004;
    flagUnit.add(drift);

    // Slight wind tilt along +X katabatic gust
    const tiltGroup = new THREE.Group();
    tiltGroup.rotation.z = -0.09 + (seeded(i * 19 + 3) - 0.5) * 0.08;
    tiltGroup.rotation.x = (seeded(i * 23 + 7) - 0.5) * 0.07;

    const mastH = 0.138 + (seeded(i * 13 + 5) - 0.5) * 0.018;
    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.0028, 0.0036, mastH, 6), steelPoleMat);
    mast.position.y = mastH * 0.5;
    tiltGroup.add(mast);

    const finial = new THREE.Mesh(new THREE.SphereGeometry(0.0048, 8, 6), brassMat);
    finial.position.y = mastH + 0.002;
    tiltGroup.add(finial);

    // Slightly rippled fluttering expedition flag
    const flagGeo = new THREE.PlaneGeometry(0.048, 0.03, 4, 1);
    const fPos = flagGeo.getAttribute("position") as THREE.BufferAttribute;
    for (let v = 0; v < fPos.count; v++) {
      const lx = fPos.getX(v);
      const u = (lx + 0.024) / 0.048;
      fPos.setZ(v, Math.sin(u * Math.PI * 1.8 + i) * 0.005 * u);
    }
    flagGeo.computeVertexNormals();
    const flagMat = new THREE.MeshStandardMaterial({
      color: flagColors[i % flagColors.length],
      emissive: flagColors[i % flagColors.length],
      emissiveIntensity: 0.16,
      roughness: 0.72,
      side: THREE.DoubleSide,
    });
    const flag = new THREE.Mesh(flagGeo, flagMat);
    flag.position.set(0.025, mastH - 0.018, 0);
    tiltGroup.add(flag);

    flagUnit.add(tiltGroup);
    poleGroup.add(flagUnit);
  }

  return poleGroup;
}

function buildLandmark(): THREE.Group {
  const root = new THREE.Group();
  root.name = "landmark_antarctica";

  // Core shared PBR materials
  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xd8ecf8,
    roughness: 0.92,
    metalness: 0.02,
  });
  const aluminumMat = new THREE.MeshStandardMaterial({
    color: 0xd2e0ea,
    roughness: 0.28,
    metalness: 0.76,
    side: THREE.DoubleSide,
  });
  const steelMat = new THREE.MeshStandardMaterial({
    color: 0x3b4d5f,
    roughness: 0.44,
    metalness: 0.78,
  });
  const wingHullMat = new THREE.MeshStandardMaterial({
    color: 0xe2edf4,
    roughness: 0.36,
    metalness: 0.34,
  });
  const wingTrimMat = new THREE.MeshStandardMaterial({
    color: 0x264459,
    roughness: 0.46,
    metalness: 0.62,
  });
  const radomeMat = new THREE.MeshStandardMaterial({
    color: 0xf2f7fc,
    roughness: 0.28,
    metalness: 0.12,
  });
  const warmAmberMat = new THREE.MeshStandardMaterial({
    color: 0xffc668,
    emissive: 0xff9426,
    emissiveIntensity: 1.55,
    roughness: 0.22,
    metalness: 0.05,
  });
  const amberPortalMat = new THREE.MeshBasicMaterial({
    color: 0xffb147,
  });
  const redStrobeMat = new THREE.MeshBasicMaterial({
    color: 0xff2b2b,
  });
  const cyanBeaconMat = new THREE.MeshBasicMaterial({
    color: 0x38f2ff,
  });
  const chromeMat = new THREE.MeshStandardMaterial({
    color: 0xf0f7ff,
    roughness: 0.06,
    metalness: 0.98,
  });
  const iceMat = new THREE.MeshStandardMaterial({
    color: 0x7ecce6,
    emissive: 0x1c6985,
    emissiveIntensity: 0.28,
    roughness: 0.18,
    metalness: 0.08,
    transparent: true,
    opacity: 0.9,
  });
  const deepIceMat = new THREE.MeshStandardMaterial({
    color: 0x4ba8cc,
    emissive: 0x134e69,
    emissiveIntensity: 0.24,
    roughness: 0.22,
    metalness: 0.1,
    transparent: true,
    opacity: 0.92,
  });

  // 1. Snow plateau foundation apron keeping outpost grounded at y = 0
  const snowApron = new THREE.Mesh(
    new THREE.CylinderGeometry(0.58, 0.66, 0.036, 20),
    snowMat
  );
  snowApron.scale.set(1.06, 1.0, 0.84);
  snowApron.position.set(0, 0.018, 0.02);
  root.add(snowApron);

  // 2. Towering Tabular Blue Icebergs framing the flanks behind the dome
  const leftBerg = buildTabularIceberg(0.32, 0.25, 0.56, 17, iceMat, deepIceMat, snowMat);
  leftBerg.position.set(-0.44, 0.0, -0.22);
  leftBerg.rotation.y = 0.28;
  root.add(leftBerg);

  const leftSpire = buildIceSpireCluster(0.34, 41, iceMat, deepIceMat);
  leftSpire.position.set(-0.41, 0.01, 0.04);
  root.add(leftSpire);

  const rightBerg = buildTabularIceberg(0.34, 0.26, 0.62, 73, iceMat, deepIceMat, snowMat);
  rightBerg.position.set(0.45, 0.0, -0.28);
  rightBerg.rotation.y = -0.35;
  root.add(rightBerg);

  const rearRidgeBerg = buildTabularIceberg(0.3, 0.19, 0.4, 97, deepIceMat, iceMat, snowMat);
  rearRidgeBerg.position.set(0.02, 0.0, -0.39);
  rearRidgeBerg.rotation.y = 0.12;
  root.add(rearRidgeBerg);

  const rightSpire = buildIceSpireCluster(0.28, 129, iceMat, deepIceMat);
  rightSpire.position.set(0.48, 0.01, -0.02);
  root.add(rightSpire);

  // 3. Geodesic Aluminum Research Dome (center-left)
  const domeGroup = new THREE.Group();
  const domeX = -0.14;
  const domeZ = 0.04;
  const domeR = 0.275;
  const deckY = 0.056;
  domeGroup.position.set(domeX, 0, domeZ);

  // Elevated steel snow-bridge legs & concrete footings supporting the collar deck
  const legCount = 10;
  for (let i = 0; i < legCount; i++) {
    const a = (i / legCount) * Math.PI * 2;
    const lx = Math.cos(a) * (domeR * 0.94);
    const lz = Math.sin(a) * (domeR * 0.94);
    // Keep clear of the front entry tunnel arch
    if (lz > domeR * 0.72 && Math.abs(lx) < 0.09) continue;

    const leg = new THREE.Mesh(
      new THREE.CylinderGeometry(0.011, 0.015, deckY, 6),
      steelMat
    );
    leg.position.set(lx, deckY * 0.5, lz);
    domeGroup.add(leg);

    const foot = new THREE.Mesh(
      new THREE.BoxGeometry(0.036, 0.014, 0.036),
      steelMat
    );
    foot.position.set(lx, 0.007, lz);
    domeGroup.add(foot);
  }

  // Structural circular base collar deck
  const collar = new THREE.Mesh(
    new THREE.CylinderGeometry(domeR * 1.03, domeR * 1.06, 0.026, 20),
    steelMat
  );
  collar.position.y = deckY;
  domeGroup.add(collar);

  // Main clipped icosahedral brushed-aluminum dome shell
  const domeGeo = buildClippedDomeGeometry(domeR, 2);
  const domeShell = new THREE.Mesh(domeGeo, aluminumMat);
  domeShell.position.y = deckY + 0.008;
  domeGroup.add(domeShell);

  // Crisp geodesic wireframe truss overlay (slightly offset to eliminate z-fighting)
  const wireGeo = new THREE.WireframeGeometry(domeGeo);
  const wireMat = new THREE.LineBasicMaterial({ color: 0x2c4257 });
  const wireMesh = new THREE.LineSegments(wireGeo, wireMat);
  wireMesh.scale.setScalar(1.007);
  wireMesh.position.y = deckY + 0.008;
  domeGroup.add(wireMesh);

  // Illuminated ring of warm amber interior skylight windows
  const winCount = 12;
  const winLat = 0.56; // elevation angle in radians
  const winRingR = Math.cos(winLat) * domeR * 1.012;
  const winY = deckY + 0.008 + Math.sin(winLat) * domeR * 1.012;
  for (let i = 0; i < winCount; i++) {
    const a = (i / winCount) * Math.PI * 2;
    const winPanel = new THREE.Mesh(new THREE.BoxGeometry(0.056, 0.034, 0.009), warmAmberMat);
    winPanel.position.set(Math.cos(a) * winRingR, winY, Math.sin(a) * winRingR);
    winPanel.lookAt(
      domeX + Math.cos(a) * winRingR * 2,
      winY + Math.sin(winLat) * 0.28,
      domeZ + Math.sin(a) * winRingR * 2
    );
    domeGroup.add(winPanel);
  }

  // Secondary lower porthole windows on the dome skirt
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2 + 0.2;
    if (Math.sin(a) > 0.72) continue; // skip entry tunnel area
    const pr = domeR * 0.985;
    const pWin = new THREE.Mesh(new THREE.BoxGeometry(0.034, 0.022, 0.01), warmAmberMat);
    pWin.position.set(Math.cos(a) * pr, deckY + 0.052, Math.sin(a) * pr);
    pWin.rotation.y = -a + Math.PI * 0.5;
    domeGroup.add(pWin);
  }

  // Apex cupola ring & glowing amber lantern crown + red aviation strobes
  const cupola = new THREE.Mesh(new THREE.CylinderGeometry(0.068, 0.088, 0.032, 12), steelMat);
  cupola.position.y = deckY + domeR - 0.004;
  domeGroup.add(cupola);

  const cupolaGlow = new THREE.Mesh(new THREE.CylinderGeometry(0.061, 0.064, 0.016, 12), amberPortalMat);
  cupolaGlow.position.y = deckY + domeR + 0.012;
  domeGroup.add(cupolaGlow);

  const cupolaCap = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.072, 0.018, 12), aluminumMat);
  cupolaCap.position.y = deckY + domeR + 0.028;
  domeGroup.add(cupolaCap);

  const apexMast = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.006, 0.09, 6), steelMat);
  apexMast.position.y = deckY + domeR + 0.075;
  domeGroup.add(apexMast);

  const apexStrobe = new THREE.Mesh(new THREE.SphereGeometry(0.011, 10, 8), redStrobeMat);
  apexStrobe.position.y = deckY + domeR + 0.123;
  domeGroup.add(apexStrobe);

  // Cardinal red aviation strobes along upper dome perimeter
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2 + Math.PI * 0.25;
    const sr = domeR * 0.62;
    const st = new THREE.Mesh(new THREE.SphereGeometry(0.0075, 8, 6), redStrobeMat);
    st.position.set(Math.cos(a) * sr, deckY + domeR * 0.78 + 0.015, Math.sin(a) * sr);
    domeGroup.add(st);
  }

  // Glowing warm amber arched entry tunnel facing +Z
  const tunnelLen = 0.21;
  const tunnelR = 0.068;
  const tunnelZ = domeR * 0.8 + tunnelLen * 0.42;

  const archShell = new THREE.Mesh(
    new THREE.CylinderGeometry(tunnelR, tunnelR, tunnelLen, 16, 1, false, 0, Math.PI),
    aluminumMat
  );
  archShell.rotation.z = Math.PI * 0.5;
  archShell.rotation.y = Math.PI * 0.5;
  archShell.position.set(0, 0.042, tunnelZ);
  domeGroup.add(archShell);

  // Side walls lifting the arch off the snow pad
  for (const sx of [-1, 1]) {
    const wall = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.044, tunnelLen), steelMat);
    wall.position.set(sx * (tunnelR - 0.004), 0.022, tunnelZ);
    domeGroup.add(wall);
  }

  // Reinforced corrugated arch ribs along the tunnel
  for (let r = 0; r < 4; r++) {
    const rib = new THREE.Mesh(
      new THREE.TorusGeometry(tunnelR + 0.003, 0.006, 6, 14, Math.PI),
      steelMat
    );
    rib.position.set(0, 0.042, tunnelZ - tunnelLen * 0.42 + r * (tunnelLen * 0.28));
    domeGroup.add(rib);
  }

  // Radiant warm amber entry portal facing +Z
  const portalArch = new THREE.Mesh(
    new THREE.CircleGeometry(tunnelR * 0.84, 16, 0, Math.PI),
    amberPortalMat
  );
  portalArch.position.set(0, 0.042, tunnelZ + tunnelLen * 0.5 + 0.002);
  domeGroup.add(portalArch);

  const portalDoor = new THREE.Mesh(
    new THREE.PlaneGeometry(tunnelR * 1.66, 0.042),
    amberPortalMat
  );
  portalDoor.position.set(0, 0.021, tunnelZ + tunnelLen * 0.5 + 0.002);
  domeGroup.add(portalDoor);

  // Exterior flood beacons flanking tunnel mouth
  for (const sx of [-1, 1]) {
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.008, 8, 6), amberPortalMat);
    lamp.position.set(sx * (tunnelR + 0.016), 0.064, tunnelZ + tunnelLen * 0.5);
    domeGroup.add(lamp);

    const driftBank = new THREE.Mesh(
      new THREE.SphereGeometry(0.062, 10, 8),
      snowMat
    );
    driftBank.scale.set(0.85, 0.42, 1.45);
    driftBank.position.set(sx * (tunnelR + 0.03), 0.012, tunnelZ - 0.01);
    domeGroup.add(driftBank);
  }

  root.add(domeGroup);

  // 4. Elevated Science & Radome Wing (right-rear)
  const wingGroup = new THREE.Group();
  const wingX = 0.28;
  const wingZ = -0.05;
  const wingW = 0.34;
  const wingH = 0.125;
  const wingD = 0.165;
  const stiltH = 0.105;
  wingGroup.position.set(wingX, 0, wingZ);

  // Enclosed elevated skybridge connecting dome collar to science wing
  const bridge = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.068, 0.072), wingHullMat);
  bridge.position.set(-0.22, stiltH + 0.025, 0.03);
  wingGroup.add(bridge);

  const bridgeWindow = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.02, 0.006), warmAmberMat);
  bridgeWindow.position.set(-0.22, stiltH + 0.028, 0.068);
  wingGroup.add(bridgeWindow);

  // Eight stout steel stilts raising station box clear of snowdrifts
  for (const sx of [-0.14, -0.045, 0.045, 0.14]) {
    for (const sz of [-0.062, 0.062]) {
      const stilt = new THREE.Mesh(
        new THREE.BoxGeometry(0.018, stiltH, 0.018),
        steelMat
      );
      stilt.position.set(sx, stiltH * 0.5, sz);
      wingGroup.add(stilt);

      const stiltPad = new THREE.Mesh(new THREE.BoxGeometry(0.034, 0.012, 0.034), steelMat);
      stiltPad.position.set(sx, 0.006, sz);
      wingGroup.add(stiltPad);
    }
  }

  // Diagonal X-brace crossbars between front-end stilts
  for (const sx of [-0.092, 0.092]) {
    const brace = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.008, 0.008), steelMat);
    brace.position.set(sx, stiltH * 0.52, 0.062);
    brace.rotation.z = 0.72;
    wingGroup.add(brace);
  }

  // Main raised insulated polar station box
  const hull = new THREE.Mesh(new THREE.BoxGeometry(wingW, wingH, wingD), wingHullMat);
  hull.position.y = stiltH + wingH * 0.5;
  wingGroup.add(hull);

  // Steel base skirt & roof trim fascia
  const skirt = new THREE.Mesh(new THREE.BoxGeometry(wingW + 0.014, 0.018, wingD + 0.014), wingTrimMat);
  skirt.position.y = stiltH + 0.006;
  wingGroup.add(skirt);

  const fascia = new THREE.Mesh(new THREE.BoxGeometry(wingW + 0.016, 0.016, wingD + 0.016), wingTrimMat);
  fascia.position.y = stiltH + wingH - 0.004;
  wingGroup.add(fascia);

  // Row of warm amber glowing lab windows along +Z facade
  for (let i = 0; i < 6; i++) {
    const wx = -0.125 + i * 0.05;
    const win = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.026, 0.006), warmAmberMat);
    win.position.set(wx, stiltH + wingH * 0.54, wingD * 0.5 + 0.002);
    wingGroup.add(win);
  }

  // Steel access stair ramp descending from wing front-left to snow pad
  const stair = new THREE.Mesh(new THREE.BoxGeometry(0.038, 0.01, 0.165), steelMat);
  stair.position.set(0.11, stiltH * 0.48, wingD * 0.5 + 0.062);
  stair.rotation.x = 0.62;
  wingGroup.add(stair);

  // Twin white spherical satellite radomes mounted on roof collars
  const roofY = stiltH + wingH;
  const radomeSpecs = [
    { x: -0.055, z: -0.01, r: 0.068 },
    { x: 0.09, z: -0.012, r: 0.056 },
  ];
  for (const rs of radomeSpecs) {
    const ped = new THREE.Mesh(
      new THREE.CylinderGeometry(rs.r * 0.68, rs.r * 0.78, 0.032, 10),
      steelMat
    );
    ped.position.set(rs.x, roofY + 0.016, rs.z);
    wingGroup.add(ped);

    const domeGeoRd = new THREE.IcosahedronGeometry(rs.r, 2);
    const domeRd = new THREE.Mesh(domeGeoRd, radomeMat);
    domeRd.position.set(rs.x, roofY + 0.028 + rs.r * 0.88, rs.z);
    wingGroup.add(domeRd);

    const seamWire = new THREE.LineSegments(
      new THREE.WireframeGeometry(domeGeoRd),
      new THREE.LineBasicMaterial({ color: 0xbfd0de })
    );
    seamWire.scale.setScalar(1.006);
    seamWire.position.copy(domeRd.position);
    wingGroup.add(seamWire);
  }

  // Tall lattice meteorological mast with glowing cyan & red beacon tips
  const mastBaseX = -0.14;
  const mastBaseZ = -0.04;
  const mastH = 0.625;
  const mastGroup = new THREE.Group();
  mastGroup.position.set(mastBaseX, roofY, mastBaseZ);

  const legSpanBot = 0.032;
  const legSpanTop = 0.009;
  const legCorners: Array<[number, number]> = [
    [-1, -1],
    [1, -1],
    [1, 1],
    [-1, 1],
  ];
  for (const [cx, cz] of legCorners) {
    const p0 = new THREE.Vector3(cx * legSpanBot, 0, cz * legSpanBot);
    const p1 = new THREE.Vector3(cx * legSpanTop, mastH, cz * legSpanTop);
    const delta = new THREE.Vector3().subVectors(p1, p0);
    const strut = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0028, 0.0046, delta.length(), 5),
      steelMat
    );
    strut.position.addVectors(p0, p1).multiplyScalar(0.5);
    strut.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), delta.normalize());
    mastGroup.add(strut);
  }

  // Lattice horizontal tie rings along tower height
  const tiers = 6;
  for (let t = 1; t <= tiers; t++) {
    const f = t / (tiers + 0.5);
    const span = legSpanBot + (legSpanTop - legSpanBot) * f;
    const ty = f * mastH;
    const ring = new THREE.Mesh(new THREE.BoxGeometry(span * 2.08, 0.005, span * 2.08), steelMat);
    ring.position.y = ty;
    mastGroup.add(ring);
  }

  // Meteorological cross-arm & glowing cyan lidar beacon + mid red aviation strobe
  const crossArm = new THREE.Mesh(new THREE.BoxGeometry(0.098, 0.006, 0.006), steelMat);
  crossArm.position.y = mastH * 0.72;
  mastGroup.add(crossArm);

  for (const sx of [-0.048, 0.048]) {
    const cyanTip = new THREE.Mesh(new THREE.SphereGeometry(0.008, 8, 6), cyanBeaconMat);
    cyanTip.position.set(sx, mastH * 0.72 + 0.004, 0);
    mastGroup.add(cyanTip);
  }

  const midRed = new THREE.Mesh(new THREE.SphereGeometry(0.0085, 8, 6), redStrobeMat);
  midRed.position.y = mastH * 0.45;
  mastGroup.add(midRed);

  const topTip = new THREE.Mesh(new THREE.SphereGeometry(0.013, 10, 8), redStrobeMat);
  topTip.position.y = mastH + 0.01;
  mastGroup.add(topTip);

  wingGroup.add(mastGroup);

  // Tilted parabolic satellite dish on east roof edge
  const dishPedestal = new THREE.Group();
  dishPedestal.position.set(0.145, roofY, 0.052);
  const dPost = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.011, 0.055, 8), steelMat);
  dPost.position.y = 0.027;
  dishPedestal.add(dPost);

  const dishPivot = new THREE.Group();
  dishPivot.position.y = 0.055;
  dishPivot.rotation.set(-0.68, 0.48, 0);

  const dishPts = [
    new THREE.Vector2(0.0, 0.0),
    new THREE.Vector2(0.02, 0.004),
    new THREE.Vector2(0.042, 0.014),
    new THREE.Vector2(0.058, 0.028),
  ];
  const dishMesh = new THREE.Mesh(
    new THREE.LatheGeometry(dishPts, 18),
    new THREE.MeshStandardMaterial({
      color: 0xf4f9fd,
      roughness: 0.28,
      metalness: 0.35,
      side: THREE.DoubleSide,
    })
  );
  dishPivot.add(dishMesh);

  const feedHorn = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.048, 6), steelMat);
  feedHorn.position.y = 0.024;
  dishPivot.add(feedHorn);

  const feedTip = new THREE.Mesh(new THREE.SphereGeometry(0.006, 8, 6), cyanBeaconMat);
  feedTip.position.y = 0.05;
  dishPivot.add(feedTip);

  dishPedestal.add(dishPivot);
  wingGroup.add(dishPedestal);

  root.add(wingGroup);

  // 5. Ceremonial South Pole Marker (foreground center-right, z ≈ +0.44)
  const ceremonial = buildCeremonialSouthPole(snowMat, chromeMat);
  ceremonial.position.set(0.19, 0.0, 0.44);
  root.add(ceremonial);

  // 6. Ground base at y = 0 and normalize cleanly to target height (~0.88) & width (~1.35)
  root.updateMatrixWorld(true);
  const rawBox = new THREE.Box3().setFromObject(root);
  const rawSize = new THREE.Vector3();
  const rawCenter = new THREE.Vector3();
  rawBox.getSize(rawSize);
  rawBox.getCenter(rawCenter);

  const targetHeight = 0.88;
  const scaleFactor = rawSize.y > 0.001 ? targetHeight / rawSize.y : 1.0;
  root.scale.setScalar(scaleFactor);
  root.updateMatrixWorld(true);

  const finalBox = new THREE.Box3().setFromObject(root);
  const finalCenter = new THREE.Vector3();
  finalBox.getCenter(finalCenter);
  root.position.set(-finalCenter.x, -finalBox.min.y, -finalCenter.z);
  root.updateMatrixWorld(true);

  return root;
}

function buildSceneryChunk(chunkIndex: number, side: -1 | 1): THREE.Group {
  const group = new THREE.Group();
  group.name = `antarctica_chunk_${chunkIndex}_${side > 0 ? "pos" : "neg"}`;

  const sBase = (chunkIndex + 1) * 97 + (side > 0 ? 13 : 53);

  const snowMat = new THREE.MeshStandardMaterial({
    color: 0xd2e8f6,
    roughness: 0.94,
    metalness: 0.02,
  });
  const iceMat = new THREE.MeshStandardMaterial({
    color: 0x7ecce6,
    emissive: 0x1b6d8a,
    emissiveIntensity: 0.25,
    roughness: 0.2,
    metalness: 0.08,
    transparent: true,
    opacity: 0.88,
  });
  const deepIceMat = new THREE.MeshStandardMaterial({
    color: 0x4ca9cc,
    emissive: 0x14536e,
    emissiveIntensity: 0.22,
    roughness: 0.24,
    metalness: 0.1,
    transparent: true,
    opacity: 0.92,
  });
  const poleSteelMat = new THREE.MeshStandardMaterial({
    color: 0x425160,
    roughness: 0.45,
    metalness: 0.78,
  });
  const markerRedMat = new THREE.MeshStandardMaterial({
    color: 0xe0322c,
    emissive: 0x7a120f,
    emissiveIntensity: 0.4,
    roughness: 0.35,
  });
  const markerAmberMat = new THREE.MeshBasicMaterial({
    color: 0xffb347,
  });

  // Base ground offset strictly at y = -1.0; keep ALL geometry safely at |z| >= 11 and |x| <= 9
  const baseY = -1.0;

  // 1. Flat-topped tabular blue iceberg farther out from the track
  const bergW = 4.2 + seeded(sBase + 1) * 3.0;
  const bergD = 3.8 + seeded(sBase + 2) * 2.6;
  const bergH = 5.4 + seeded(sBase + 3) * 8.6;
  const bergZMag = 21.5 + seeded(sBase + 4) * 14.0;
  const bergX = (seeded(sBase + 5) - 0.5) * 5.2;
  const berg = buildTabularIceberg(bergW, bergD, bergH, sBase + 7, iceMat, deepIceMat, snowMat);
  berg.position.set(bergX, baseY, side * bergZMag);
  berg.rotation.y = seeded(sBase + 8) * Math.PI * 2;
  group.add(berg);

  // Optional secondary smaller tabular shelf berg when deterministic seed allows
  if (seeded(sBase + 9) > 0.35) {
    const subW = 2.8 + seeded(sBase + 10) * 2.0;
    const subD = 2.6 + seeded(sBase + 11) * 1.8;
    const subH = 3.2 + seeded(sBase + 12) * 4.4;
    const subZMag = 16.5 + seeded(sBase + 13) * 6.5;
    const subX = bergX > 0 ? -3.4 - seeded(sBase + 14) * 1.4 : 3.4 + seeded(sBase + 14) * 1.4;
    const subBerg = buildTabularIceberg(subW, subD, subH, sBase + 19, deepIceMat, iceMat, snowMat);
    subBerg.position.set(THREE.MathUtils.clamp(subX, -4.6, 4.6), baseY, side * Math.max(15.6, subZMag));
    subBerg.rotation.y = seeded(sBase + 15) * Math.PI * 2;
    group.add(subBerg);
  }

  // 2. Crystalline jagged glacial ice spire cluster with cyan subsurface glow
  const spireH = 3.4 + seeded(sBase + 21) * 4.8;
  const spireZMag = 14.8 + seeded(sBase + 22) * 9.0;
  const spireX = (seeded(sBase + 23) - 0.5) * 8.4;
  const spire = buildIceSpireCluster(spireH, sBase + 29, iceMat, deepIceMat);
  spire.position.set(THREE.MathUtils.clamp(spireX, -5.2, 5.2), baseY, side * spireZMag);
  group.add(spire);

  // 3. Buried red/amber expedition trail marker beacon (safely |z| >= 12.6)
  if (seeded(sBase + 31) > 0.25) {
    const mGroup = new THREE.Group();
    const mx = THREE.MathUtils.clamp((seeded(sBase + 32) - 0.5) * 10.0, -6.5, 6.5);
    const mz = side * (12.8 + seeded(sBase + 33) * 3.8);
    mGroup.position.set(mx, baseY, mz);

    // Snow drift mound burying the marker base
    const drift = new THREE.Mesh(new THREE.SphereGeometry(0.95, 10, 8), snowMat);
    drift.scale.set(1.25, 0.55, 1.0);
    drift.position.y = 0.24;
    mGroup.add(drift);

    // Tilted steel marker mast with red/amber reflector bands
    const tilt = new THREE.Group();
    tilt.rotation.z = (seeded(sBase + 34) - 0.5) * 0.28;
    tilt.rotation.x = side * (0.08 + seeded(sBase + 35) * 0.14);

    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 2.35, 8), poleSteelMat);
    mast.position.y = 1.18;
    tilt.add(mast);

    for (let b = 0; b < 3; b++) {
      const band = new THREE.Mesh(
        new THREE.CylinderGeometry(0.115, 0.115, 0.22, 8),
        b % 2 === 0 ? markerRedMat : markerAmberMat
      );
      band.position.y = 1.35 + b * 0.34;
      tilt.add(band);
    }

    const lanternHousing = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.18, 0.32), poleSteelMat);
    lanternHousing.position.y = 2.36;
    tilt.add(lanternHousing);

    const useAmber = seeded(sBase + 36) > 0.45;
    const beaconBulb = new THREE.Mesh(
      new THREE.SphereGeometry(0.17, 10, 8),
      useAmber ? markerAmberMat : new THREE.MeshBasicMaterial({ color: 0xff3b30 })
    );
    beaconBulb.position.y = 2.54;
    tilt.add(beaconBulb);

    mGroup.add(tilt);
    group.add(mGroup);
  }

  return group;
}

export const antarcticaContinent: ContinentModule = {
  config,
  buildLandmark,
  buildSceneryChunk,
};
