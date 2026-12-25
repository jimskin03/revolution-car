import * as THREE from "three";
import * as SkeletonUtils from "three/examples/jsm/utils/SkeletonUtils.js";
import { loadColabCharacter } from "./colabRegistry";
import type { TrackSpline } from "./trackSpline";
import {
  CAR_LEN,
  LADDER_Z,
  LOWER_Y,
  UPPER_Y,
  deckBaseY,
  ladderWorldX,
  simToWorldX,
  type CrowdSpec,
  type NpcSnapshot,
  type SceneSnapshot,
} from "./types3d";

interface GeoCache {
  shadow: THREE.CircleGeometry;
  ring: THREE.RingGeometry;
  head: THREE.BufferGeometry;
  neck: THREE.CylinderGeometry;
  nose: THREE.BufferGeometry;
  brow: THREE.BoxGeometry;
  ear: THREE.SphereGeometry;
  sclera: THREE.SphereGeometry;
  iris: THREE.SphereGeometry;
  mouth: THREE.BoxGeometry;
  glassesRim: THREE.TorusGeometry;
  glassesBridge: THREE.BoxGeometry;
  beard: THREE.SphereGeometry;
  mustache: THREE.BoxGeometry;
  torso: THREE.BufferGeometry;
  chestV: THREE.BufferGeometry;
  lapel: THREE.BoxGeometry;
  skirt: THREE.BufferGeometry;
  pelvis: THREE.SphereGeometry;
  belt: THREE.CylinderGeometry;
  buckle: THREE.BoxGeometry;
  pouch: THREE.BoxGeometry;
  button: THREE.CylinderGeometry;
  epaulette: THREE.BoxGeometry;
  collar: THREE.CylinderGeometry;
  deltoid: THREE.SphereGeometry;
  upperArm: THREE.CylinderGeometry;
  forearm: THREE.CylinderGeometry;
  cuff: THREE.CylinderGeometry;
  hand: THREE.SphereGeometry;
  thumb: THREE.CylinderGeometry;
  thigh: THREE.CylinderGeometry;
  shin: THREE.CylinderGeometry;
  bootAnkle: THREE.CylinderGeometry;
  bootFoot: THREE.BoxGeometry;
  bootSole: THREE.BoxGeometry;
  capCrown: THREE.CylinderGeometry;
  capBand: THREE.CylinderGeometry;
  capBrim: THREE.BoxGeometry;
  beanie: THREE.SphereGeometry;
  goggleStrap: THREE.CylinderGeometry;
  goggleRim: THREE.TorusGeometry;
  goggleLens: THREE.CylinderGeometry;
  hairCap: THREE.SphereGeometry;
  hairFringe: THREE.SphereGeometry;
  bun: THREE.SphereGeometry;
  hood: THREE.SphereGeometry;
  hoodTrim: THREE.TorusGeometry;
  scarfNeck: THREE.CylinderGeometry;
  scarfTail: THREE.BoxGeometry;
  stethLoop: THREE.TorusGeometry;
  tacticalPlate: THREE.BoxGeometry;
  lanternFrame: THREE.CylinderGeometry;
  lanternGlass: THREE.BoxGeometry;
  diamond: THREE.OctahedronGeometry;
  puff: THREE.SphereGeometry;
  hitCyl: THREE.CylinderGeometry;
}

let cachedGeo: GeoCache | null = null;
function getGeos(): GeoCache {
  if (cachedGeo) return cachedGeo;

  // Sculpted anatomical head (jaw taper + cheekbones + rounded cranium, ~0.23m tall)
  const headPts = [
    new THREE.Vector2(0.002, -0.115),
    new THREE.Vector2(0.044, -0.104), // chin
    new THREE.Vector2(0.072, -0.068), // jawline
    new THREE.Vector2(0.088, -0.015), // cheekbones
    new THREE.Vector2(0.094, 0.036),  // temples
    new THREE.Vector2(0.088, 0.084),  // upper brow
    new THREE.Vector2(0.060, 0.114),
    new THREE.Vector2(0.002, 0.125),  // crown
  ];
  const head = new THREE.LatheGeometry(headPts, 18);
  head.scale(1.06, 1.0, 0.92); // slightly deeper front-to-back (+X facing)

  // Sculpted anatomical upper torso (broad deltoid chest tapering naturally to waist)
  const torsoPts = [
    new THREE.Vector2(0.118, 0.00), // natural waist
    new THREE.Vector2(0.132, 0.10), // lower ribs
    new THREE.Vector2(0.156, 0.24), // ribcage
    new THREE.Vector2(0.172, 0.36), // chest / upper back
    new THREE.Vector2(0.152, 0.44), // trapezius slope
    new THREE.Vector2(0.072, 0.47), // neck opening
  ];
  const torso = new THREE.LatheGeometry(torsoPts, 16);
  torso.scale(0.76, 1.0, 1.24); // chest depth along X, shoulder breadth along Z

  // Tailored flared greatcoat skirt over hips/thighs
  const skirtPts = [
    new THREE.Vector2(0.215, -0.34), // coat hem near knee
    new THREE.Vector2(0.188, -0.16),
    new THREE.Vector2(0.158, 0.00),  // hip line
    new THREE.Vector2(0.130, 0.11),  // belted waist
  ];
  const skirt = new THREE.LatheGeometry(skirtPts, 16);
  skirt.scale(0.78, 1.0, 1.18);

  const nose = new THREE.ConeGeometry(0.017, 0.056, 6);
  nose.rotateZ(-Math.PI / 2 - 0.18);
  nose.scale(1.0, 1.05, 0.85);

  const chestV = new THREE.ConeGeometry(0.075, 0.18, 3);
  chestV.rotateZ(Math.PI);
  chestV.scale(0.32, 1.0, 1.0);

  cachedGeo = {
    shadow: new THREE.CircleGeometry(0.36, 18),
    ring: new THREE.RingGeometry(0.44, 0.58, 24),
    head,
    neck: new THREE.CylinderGeometry(0.048, 0.058, 0.12, 12),
    nose,
    brow: new THREE.BoxGeometry(0.024, 0.016, 0.105),
    ear: new THREE.SphereGeometry(0.024, 8, 8),
    sclera: new THREE.SphereGeometry(0.014, 8, 8),
    iris: new THREE.SphereGeometry(0.008, 6, 6),
    mouth: new THREE.BoxGeometry(0.012, 0.009, 0.044),
    glassesRim: new THREE.TorusGeometry(0.022, 0.004, 6, 12),
    glassesBridge: new THREE.BoxGeometry(0.008, 0.005, 0.022),
    beard: new THREE.SphereGeometry(0.072, 10, 8, 0, Math.PI * 2, Math.PI * 0.45, Math.PI * 0.55),
    mustache: new THREE.BoxGeometry(0.028, 0.016, 0.068),
    torso,
    chestV,
    lapel: new THREE.BoxGeometry(0.025, 0.24, 0.058),
    skirt,
    pelvis: new THREE.SphereGeometry(0.145, 12, 10),
    belt: new THREE.CylinderGeometry(0.136, 0.142, 0.055, 16),
    buckle: new THREE.BoxGeometry(0.032, 0.064, 0.072),
    pouch: new THREE.BoxGeometry(0.052, 0.082, 0.068),
    button: new THREE.CylinderGeometry(0.011, 0.011, 0.014, 8),
    epaulette: new THREE.BoxGeometry(0.075, 0.022, 0.095),
    collar: new THREE.CylinderGeometry(0.096, 0.132, 0.095, 14),
    deltoid: new THREE.SphereGeometry(0.062, 10, 8),
    upperArm: new THREE.CylinderGeometry(0.052, 0.044, 0.28, 10),
    forearm: new THREE.CylinderGeometry(0.042, 0.034, 0.25, 10),
    cuff: new THREE.CylinderGeometry(0.044, 0.046, 0.045, 10),
    hand: new THREE.SphereGeometry(0.036, 8, 8),
    thumb: new THREE.CylinderGeometry(0.010, 0.012, 0.032, 6),
    thigh: new THREE.CylinderGeometry(0.078, 0.060, 0.40, 12),
    shin: new THREE.CylinderGeometry(0.058, 0.045, 0.36, 12),
    bootAnkle: new THREE.CylinderGeometry(0.054, 0.056, 0.14, 12),
    bootFoot: new THREE.BoxGeometry(0.22, 0.075, 0.108),
    bootSole: new THREE.BoxGeometry(0.23, 0.026, 0.116),
    capCrown: new THREE.CylinderGeometry(0.115, 0.102, 0.085, 14),
    capBand: new THREE.CylinderGeometry(0.104, 0.104, 0.032, 14),
    capBrim: new THREE.BoxGeometry(0.105, 0.016, 0.178),
    beanie: new THREE.SphereGeometry(0.108, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.62),
    goggleStrap: new THREE.CylinderGeometry(0.109, 0.109, 0.026, 14),
    goggleRim: new THREE.TorusGeometry(0.028, 0.008, 6, 12),
    goggleLens: new THREE.CylinderGeometry(0.024, 0.024, 0.016, 10),
    hairCap: new THREE.SphereGeometry(0.104, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.62),
    hairFringe: new THREE.SphereGeometry(0.082, 10, 8),
    bun: new THREE.SphereGeometry(0.052, 10, 8),
    hood: new THREE.SphereGeometry(0.132, 14, 10),
    hoodTrim: new THREE.TorusGeometry(0.106, 0.028, 8, 16),
    scarfNeck: new THREE.CylinderGeometry(0.098, 0.125, 0.10, 12),
    scarfTail: new THREE.BoxGeometry(0.042, 0.44, 0.11),
    stethLoop: new THREE.TorusGeometry(0.095, 0.010, 6, 16, Math.PI * 1.4),
    tacticalPlate: new THREE.BoxGeometry(0.20, 0.24, 0.26),
    lanternFrame: new THREE.CylinderGeometry(0.068, 0.068, 0.22, 6),
    lanternGlass: new THREE.BoxGeometry(0.098, 0.14, 0.098),
    diamond: new THREE.OctahedronGeometry(0.09, 0),
    puff: new THREE.SphereGeometry(0.058, 8, 6),
    hitCyl: new THREE.CylinderGeometry(0.46, 0.46, 1.88, 8),
  };
  return cachedGeo;
}

const CROWD_PALETTES: Record<
  string,
  { coat: string; skin: string; hair: string; hairStyle: number; scale?: number }
> = {
  guard: { coat: "#2c3844", skin: "#b88968", hair: "#1a1410", hairStyle: 0 },
  prisoner: { coat: "#5a544c", skin: "#c8a286", hair: "#32261e", hairStyle: 3 },
  tail: { coat: "#5e4a44", skin: "#b48264", hair: "#261b14", hairStyle: 2 },
  child: {
    coat: "#7d5d44",
    skin: "#d8b496",
    hair: "#2b1d14",
    hairStyle: 2,
    scale: 0.68,
  },
  worker: { coat: "#4b5e4c", skin: "#c99672", hair: "#1f1814", hairStyle: 0 },
  engineer: { coat: "#7a5230", skin: "#c79a78", hair: "#2f221b", hairStyle: 0 },
  technician: { coat: "#4a5a68", skin: "#d8b596", hair: "#1e1a18", hairStyle: 3 },
  water_tech: { coat: "#345b6e", skin: "#e0bd9a", hair: "#1c1a18", hairStyle: 0 },
  grower: { coat: "#4d6d3b", skin: "#bc845a", hair: "#2a1b12", hairStyle: 1 },
  patient: { coat: "#9aa8a4", skin: "#d6b296", hair: "#4a3c32", hairStyle: 3 },
  steward: { coat: "#4b4139", skin: "#dfc0a4", hair: "#2a201b", hairStyle: 0 },
};

function makeLabelSprite(text: string, color = "#e8e2d4", amberBg = false): THREE.Sprite {
  const cv = document.createElement("canvas");
  cv.width = 256;
  cv.height = 64;
  const ctx = cv.getContext("2d")!;
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.font = "600 26px 'IBM Plex Mono', monospace";
  const w = Math.min(244, Math.max(88, ctx.measureText(text).width + 32));
  const x = (cv.width - w) / 2;
  ctx.fillStyle = amberBg ? "rgba(36, 25, 10, 0.90)" : "rgba(10, 14, 18, 0.72)";
  ctx.beginPath();
  ctx.roundRect(x, 12, w, 40, 18);
  ctx.fill();
  ctx.strokeStyle = amberBg ? "rgba(255, 184, 77, 0.9)" : "rgba(232, 226, 212, 0.35)";
  ctx.lineWidth = amberBg ? 3 : 2;
  ctx.stroke();
  ctx.fillStyle = color;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, cv.width / 2, 33);

  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  const mat = new THREE.SpriteMaterial({
    map: tex,
    transparent: true,
    depthTest: false,
    depthWrite: false,
  });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(1.35, 0.34, 1);
  sprite.renderOrder = 10;
  return sprite;
}

interface RigParts {
  root: THREE.Group;
  body: THREE.Group;
  procGroup: THREE.Group;
  torsoPivot: THREE.Group;
  headPivot: THREE.Group;
  legL: THREE.Group;
  legR: THREE.Group;
  shinL: THREE.Group;
  shinR: THREE.Group;
  armL: THREE.Group;
  armR: THREE.Group;
  forearmL: THREE.Group;
  forearmR: THREE.Group;
  scarfTail?: THREE.Mesh;
  lanternPivot?: THREE.Group;
  ring?: THREE.Mesh;
  diamond?: THREE.Mesh;
  label?: THREE.Sprite;
  labelAmber?: THREE.Sprite;
  hitMesh?: THREE.Mesh;
  mixer?: THREE.AnimationMixer;
  actions?: Record<string, THREE.AnimationAction>;
  activeAction?: string;
  colabApplied: boolean;
}

function buildRig(opts: {
  id: string;
  coat: string;
  skin: string;
  hair: string;
  hairStyle: number;
  hero?: boolean;
  leader?: boolean;
  labelText?: string;
  scale?: number;
  npcId?: string;
}): RigParts {
  const g = getGeos();
  const root = new THREE.Group();
  const scale = opts.scale ?? 1.0;

  // Ground contact shadow disc
  const shadow = new THREE.Mesh(
    g.shadow,
    new THREE.MeshBasicMaterial({
      color: 0x050709,
      transparent: true,
      opacity: 0.52,
      depthWrite: false,
    })
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = 0.015;
  shadow.scale.setScalar(scale);
  root.add(shadow);

  let ring: THREE.Mesh | undefined;
  if (opts.npcId) {
    ring = new THREE.Mesh(
      g.ring,
      new THREE.MeshBasicMaterial({
        color: 0xffb84d,
        transparent: true,
        opacity: 0.85,
        side: THREE.DoubleSide,
        depthWrite: false,
      })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.03;
    ring.visible = false;
    root.add(ring);
  }

  const body = new THREE.Group();
  body.scale.setScalar(scale);
  root.add(body);

  const procGroup = new THREE.Group();
  body.add(procGroup);

  const coatMat = new THREE.MeshStandardMaterial({
    color: opts.coat,
    roughness: 0.82,
    metalness: 0.06,
  });
  const lapelMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(opts.coat).multiplyScalar(0.76),
    roughness: 0.86,
    metalness: 0.04,
  });
  const shirtMat = new THREE.MeshStandardMaterial({
    color: opts.hero ? "#26292e" : "#c8c2b6",
    roughness: 0.88,
  });
  const trouserMat = new THREE.MeshStandardMaterial({
    color: "#1c222a",
    roughness: 0.86,
    metalness: 0.05,
  });
  const bootMat = new THREE.MeshStandardMaterial({
    color: "#14161a",
    roughness: 0.62,
    metalness: 0.18,
  });
  const leatherMat = new THREE.MeshStandardMaterial({
    color: "#2a1f16",
    roughness: 0.68,
    metalness: 0.12,
  });
  const skinMat = new THREE.MeshStandardMaterial({
    color: opts.skin,
    roughness: 0.62,
    metalness: 0.02,
  });
  const hairMat = new THREE.MeshStandardMaterial({
    color: opts.hair,
    roughness: 0.76,
    metalness: 0.06,
  });
  const furMat = new THREE.MeshStandardMaterial({
    color: "#8b7d6b",
    roughness: 0.96,
  });
  const brassMat = new THREE.MeshStandardMaterial({
    color: "#d4a652",
    roughness: 0.30,
    metalness: 0.86,
  });
  const gloveMat = new THREE.MeshStandardMaterial({
    color: "#202226",
    roughness: 0.78,
  });

  // ===== ARTICULATED LEGS (Hip y=0.88, Knee y=0.48, Boot sole rests accurately at y=0.0) =====
  const makeLeg = (zOff: number) => {
    const hipPiv = new THREE.Group();
    hipPiv.position.set(0, 0.88, zOff);

    const thigh = new THREE.Mesh(g.thigh, trouserMat);
    thigh.position.y = -0.20;
    hipPiv.add(thigh);

    const kneePiv = new THREE.Group();
    kneePiv.position.set(0, -0.40, 0);

    const shin = new THREE.Mesh(g.shin, trouserMat);
    shin.position.y = -0.18;
    kneePiv.add(shin);

    // Heavy winter boot resting at local y = -0.48 (world y = 0.88 - 0.40 - 0.48 = 0.00!)
    const ankle = new THREE.Mesh(g.bootAnkle, bootMat);
    ankle.position.set(0, -0.36, 0);
    const foot = new THREE.Mesh(g.bootFoot, bootMat);
    foot.position.set(0.055, -0.422, 0);
    const sole = new THREE.Mesh(g.bootSole, leatherMat);
    sole.position.set(0.055, -0.467, 0);
    kneePiv.add(ankle, foot, sole);

    hipPiv.add(kneePiv);
    procGroup.add(hipPiv);
    return { hipPiv, kneePiv };
  };
  const { hipPiv: legL, kneePiv: shinL } = makeLeg(-0.105);
  const { hipPiv: legR, kneePiv: shinR } = makeLeg(0.105);

  // Pelvis & flared tailored greatcoat skirt
  const pelvis = new THREE.Mesh(g.pelvis, trouserMat);
  pelvis.position.set(0, 0.88, 0);
  pelvis.scale.set(0.75, 0.72, 1.05);
  procGroup.add(pelvis);

  const skirt = new THREE.Mesh(g.skirt, coatMat);
  skirt.position.set(0, 0.89, 0);
  procGroup.add(skirt);

  // ===== TORSO PIVOT (at natural waist y = 0.96, rises to neck base y = 1.43) =====
  const torsoPivot = new THREE.Group();
  torsoPivot.position.set(0, 0.96, 0);
  procGroup.add(torsoPivot);

  const torso = new THREE.Mesh(g.torso, coatMat);
  torsoPivot.add(torso);

  // Belt, brass buckle & utility pouches at waist
  const belt = new THREE.Mesh(g.belt, leatherMat);
  belt.scale.set(0.80, 1.0, 1.24);
  belt.position.set(0, 0.02, 0);
  const buckle = new THREE.Mesh(g.buckle, brassMat);
  buckle.position.set(0.118, 0.02, 0);
  const pouchL = new THREE.Mesh(g.pouch, leatherMat);
  pouchL.position.set(-0.02, -0.02, -0.175);
  const pouchR = new THREE.Mesh(g.pouch, leatherMat);
  pouchR.position.set(0.02, -0.02, 0.175);
  torsoPivot.add(belt, buckle, pouchL, pouchR);

  // Shirt V-insert & angled coat lapels + double-breasted brass buttons
  const chestV = new THREE.Mesh(g.chestV, shirtMat);
  chestV.position.set(0.115, 0.36, 0);
  torsoPivot.add(chestV);

  for (const side of [-1, 1]) {
    const lapel = new THREE.Mesh(g.lapel, lapelMat);
    lapel.position.set(0.118, 0.31, side * 0.056);
    lapel.rotation.x = side * 0.28;
    lapel.rotation.z = -0.10;
    torsoPivot.add(lapel);
  }
  for (let row = 0; row < 3; row++) {
    for (const side of [-1, 1]) {
      const btn = new THREE.Mesh(g.button, brassMat);
      btn.rotation.z = Math.PI / 2;
      btn.position.set(0.125 - row * 0.004, 0.10 + row * 0.075, side * 0.045);
      torsoPivot.add(btn);
    }
  }

  // Raised collar
  const collar = new THREE.Mesh(
    g.collar,
    opts.hero
      ? new THREE.MeshStandardMaterial({ color: "#8a2f22", roughness: 0.9 })
      : lapelMat
  );
  collar.position.set(0, 0.45, 0);
  torsoPivot.add(collar);

  // Role-specific torso gear
  const baseRole = opts.id.replace(/_\d+$/, "");
  if (opts.hero || opts.id === "voss" || opts.id === "dara") {
    for (const side of [-1, 1]) {
      const ep = new THREE.Mesh(g.epaulette, brassMat);
      ep.position.set(0, 0.435, side * 0.182);
      ep.rotation.x = side * 0.16;
      torsoPivot.add(ep);
    }
  }
  if (opts.id === "amara" || opts.id === "yusuf") {
    const steth = new THREE.Mesh(
      g.stethLoop,
      new THREE.MeshStandardMaterial({ color: "#222a30", roughness: 0.5, metalness: 0.4 })
    );
    steth.position.set(0.06, 0.41, 0);
    steth.rotation.y = Math.PI / 2;
    steth.rotation.x = Math.PI * 0.72;
    torsoPivot.add(steth);
  }
  if (opts.id === "dara" || baseRole === "guard") {
    const plate = new THREE.Mesh(
      g.tacticalPlate,
      new THREE.MeshStandardMaterial({ color: "#1d242c", roughness: 0.45, metalness: 0.55 })
    );
    plate.position.set(0.035, 0.25, 0);
    torsoPivot.add(plate);
  }

  // Commander crimson scarf
  let scarfTail: THREE.Mesh | undefined;
  if (opts.hero) {
    const scarfMat = new THREE.MeshStandardMaterial({
      color: "#8a2f22",
      roughness: 0.88,
    });
    const neckWrap = new THREE.Mesh(g.scarfNeck, scarfMat);
    neckWrap.position.set(0, 0.46, 0);
    torsoPivot.add(neckWrap);
    scarfTail = new THREE.Mesh(g.scarfTail, scarfMat);
    scarfTail.position.set(-0.155, 0.26, -0.055);
    scarfTail.rotation.z = -0.22;
    torsoPivot.add(scarfTail);
  }

  // ===== ARTICULATED 2-SEGMENT ARMS (Shoulder -> Upper Arm -> Elbow -> Forearm -> Hand) =====
  const makeArm = (zOff: number) => {
    const shoulderPiv = new THREE.Group();
    shoulderPiv.position.set(0, 0.40, zOff);

    const delt = new THREE.Mesh(g.deltoid, coatMat);
    shoulderPiv.add(delt);

    const upper = new THREE.Mesh(g.upperArm, coatMat);
    upper.position.y = -0.14;
    shoulderPiv.add(upper);

    const elbowPiv = new THREE.Group();
    elbowPiv.position.set(0, -0.28, 0);

    const fore = new THREE.Mesh(g.forearm, coatMat);
    fore.position.y = -0.125;
    elbowPiv.add(fore);

    const cuff = new THREE.Mesh(g.cuff, lapelMat);
    cuff.position.y = -0.235;
    elbowPiv.add(cuff);

    const handMat = opts.hero || baseRole === "guard" ? gloveMat : skinMat;
    const hand = new THREE.Mesh(g.hand, handMat);
    hand.scale.set(0.95, 1.25, 0.72);
    hand.position.set(0.008, -0.285, 0);
    const thumb = new THREE.Mesh(g.thumb, handMat);
    thumb.position.set(0.032, -0.275, zOff > 0 ? -0.02 : 0.02);
    thumb.rotation.z = 0.45;
    elbowPiv.add(hand, thumb);

    shoulderPiv.add(elbowPiv);
    torsoPivot.add(shoulderPiv);
    return { shoulderPiv, elbowPiv };
  };
  const { shoulderPiv: armL, elbowPiv: forearmL } = makeArm(-0.225);
  const { shoulderPiv: armR, elbowPiv: forearmR } = makeArm(0.225);

  // Commander brass storm lantern carried in right hand
  let lanternPivot: THREE.Group | undefined;
  if (opts.hero) {
    armR.rotation.z = 0.42;
    forearmR.rotation.z = 0.56;
    lanternPivot = new THREE.Group();
    lanternPivot.position.set(0.02, -0.30, 0.01);
    const frameMat = new THREE.MeshStandardMaterial({
      color: "#3a2c1c",
      roughness: 0.42,
      metalness: 0.84,
    });
    const glassMat = new THREE.MeshStandardMaterial({
      color: "#ffdd96",
      emissive: "#ffb347",
      emissiveIntensity: 2.3,
      roughness: 0.18,
    });
    const topCap = new THREE.Mesh(g.lanternFrame, frameMat);
    topCap.scale.set(1.15, 0.25, 1.15);
    topCap.position.y = -0.04;
    const glass = new THREE.Mesh(g.lanternGlass, glassMat);
    glass.position.y = -0.14;
    const botCap = new THREE.Mesh(g.lanternFrame, frameMat);
    botCap.scale.set(1.1, 0.2, 1.1);
    botCap.position.y = -0.24;
    lanternPivot.add(topCap, glass, botCap);
    forearmR.add(lanternPivot);
  }

  // ===== SCULPTED ANATOMICAL HEAD & NECK (total height ~1.76m!) =====
  const neck = new THREE.Mesh(g.neck, skinMat);
  neck.position.set(0, 0.51, 0);
  torsoPivot.add(neck);

  const headPivot = new THREE.Group();
  headPivot.position.set(0.008, 0.655, 0);
  torsoPivot.add(headPivot);

  const head = new THREE.Mesh(g.head, skinMat);
  headPivot.add(head);

  // Nose, brow ridge, ears, sclera+iris eyes, mouth
  const nose = new THREE.Mesh(g.nose, skinMat);
  nose.position.set(0.102, -0.008, 0);
  const brow = new THREE.Mesh(g.brow, skinMat);
  brow.position.set(0.092, 0.032, 0);
  const earL = new THREE.Mesh(g.ear, skinMat);
  earL.scale.set(0.6, 1.15, 0.45);
  earL.position.set(-0.012, 0.00, -0.088);
  const earR = earL.clone();
  earR.position.z = 0.088;
  headPivot.add(nose, brow, earL, earR);

  const scleraMat = new THREE.MeshBasicMaterial({ color: 0xf4f4f0 });
  const irisMat = new THREE.MeshBasicMaterial({ color: 0x1e262e });
  for (const ez of [-0.036, 0.036]) {
    const sc = new THREE.Mesh(g.sclera, scleraMat);
    sc.position.set(0.089, 0.012, ez);
    const ir = new THREE.Mesh(g.iris, irisMat);
    ir.position.set(0.099, 0.012, ez);
    headPivot.add(sc, ir);
  }
  const mouth = new THREE.Mesh(
    g.mouth,
    new THREE.MeshStandardMaterial({ color: "#76463b", roughness: 0.78 })
  );
  mouth.position.set(0.086, -0.056, 0);
  headPivot.add(mouth);

  // Eyeglasses (Tomas, Ana)
  if (opts.id === "tomas" || opts.id === "ana") {
    const rimMat = new THREE.MeshStandardMaterial({
      color: 0xc29c58,
      metalness: 0.85,
      roughness: 0.25,
    });
    for (const ez of [-0.036, 0.036]) {
      const r = new THREE.Mesh(g.glassesRim, rimMat);
      r.rotation.y = Math.PI / 2;
      r.position.set(0.106, 0.012, ez);
      headPivot.add(r);
    }
    const br = new THREE.Mesh(g.glassesBridge, rimMat);
    br.position.set(0.106, 0.012, 0);
    headPivot.add(br);
  }

  // Beard / Mustache (Boris, Sef, Ilya)
  if (opts.id === "boris" || opts.id === "sef") {
    const bd = new THREE.Mesh(g.beard, hairMat);
    bd.position.set(0.036, -0.048, 0);
    bd.scale.set(0.95, 1.0, 0.92);
    headPivot.add(bd);
  } else if (opts.id === "ilya") {
    const ms = new THREE.Mesh(g.mustache, hairMat);
    ms.position.set(0.092, -0.042, 0);
    headPivot.add(ms);
  }

  // ===== DISTINCTIVE HAIRSTYLES & HEADGEAR =====
  const isEngineer =
    opts.id === "mara" ||
    opts.id === "boris" ||
    opts.id === "kenji" ||
    baseRole === "engineer";
  if (opts.hero || opts.id === "dara" || baseRole === "guard") {
    // Officer peaked cap with brass badge
    const crown = new THREE.Mesh(g.capCrown, bootMat);
    crown.position.set(-0.008, 0.095, 0);
    const band = new THREE.Mesh(g.capBand, lapelMat);
    band.position.set(-0.005, 0.056, 0);
    const brim = new THREE.Mesh(g.capBrim, bootMat);
    brim.position.set(0.088, 0.045, 0);
    brim.rotation.z = -0.14;
    const badge = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.028, 0.032), brassMat);
    badge.position.set(0.106, 0.085, 0);
    headPivot.add(crown, band, brim, badge);
  } else if (isEngineer) {
    // Knit winter beanie + brass welding goggles pushed up on forehead
    const beanie = new THREE.Mesh(g.beanie, lapelMat);
    beanie.position.set(-0.008, 0.032, 0);
    const strap = new THREE.Mesh(g.goggleStrap, leatherMat);
    strap.position.set(-0.006, 0.068, 0);
    headPivot.add(beanie, strap);
    const lensMat = new THREE.MeshStandardMaterial({
      color: 0x62a8bc,
      emissive: 0x1e4c5c,
      emissiveIntensity: 0.35,
      metalness: 0.7,
      roughness: 0.15,
    });
    for (const gz of [-0.034, 0.034]) {
      const gRim = new THREE.Mesh(g.goggleRim, brassMat);
      gRim.rotation.y = Math.PI / 2;
      gRim.position.set(0.098, 0.068, gz);
      const gLens = new THREE.Mesh(g.goggleLens, lensMat);
      gLens.rotation.z = Math.PI / 2;
      gLens.position.set(0.098, 0.068, gz);
      headPivot.add(gRim, gLens);
    }
  } else if (opts.hairStyle === 1) {
    // Layered swept hair + rear chignon / braided bun
    const cap = new THREE.Mesh(g.hairCap, hairMat);
    cap.position.set(-0.01, 0.024, 0);
    const fringe = new THREE.Mesh(g.hairFringe, hairMat);
    fringe.scale.set(0.75, 0.42, 1.05);
    fringe.position.set(0.052, 0.072, 0);
    const bun = new THREE.Mesh(g.bun, hairMat);
    bun.position.set(-0.118, 0.022, 0);
    headPivot.add(cap, fringe, bun);
  } else if (opts.hairStyle === 2) {
    // Fur-trimmed parka hood framing face
    const hood = new THREE.Mesh(g.hood, coatMat);
    hood.position.set(-0.036, 0.016, 0);
    hood.scale.set(0.95, 1.04, 1.0);
    const hTrim = new THREE.Mesh(g.hoodTrim, furMat);
    hTrim.rotation.y = Math.PI / 2;
    hTrim.position.set(0.052, 0.012, 0);
    headPivot.add(hood, hTrim);
  } else {
    // Sculpted layered hair cap with front sweep
    const cap = new THREE.Mesh(g.hairCap, hairMat);
    cap.position.set(-0.010, 0.024, 0);
    cap.scale.set(1.04, 0.96, 1.02);
    const fringe = new THREE.Mesh(g.hairFringe, hairMat);
    fringe.scale.set(0.78, 0.44, 1.08);
    fringe.position.set(0.048, 0.076, 0);
    headPivot.add(cap, fringe);
  }

  let diamond: THREE.Mesh | undefined;
  let label: THREE.Sprite | undefined;
  let labelAmber: THREE.Sprite | undefined;
  if (opts.leader) {
    diamond = new THREE.Mesh(
      g.diamond,
      new THREE.MeshStandardMaterial({
        color: "#ffd980",
        emissive: "#ffb84d",
        emissiveIntensity: 1.2,
        roughness: 0.25,
        metalness: 0.6,
      })
    );
    diamond.position.y = 2.08 * scale;
    root.add(diamond);
  }
  if (opts.labelText) {
    label = makeLabelSprite(opts.labelText, opts.leader ? "#ffe4ad" : "#e8e2d4", false);
    label.position.y = (opts.leader ? 2.38 : 2.18) * scale;
    label.visible = !!opts.leader;
    root.add(label);
    labelAmber = makeLabelSprite(opts.labelText, "#ffcf7a", true);
    labelAmber.position.y = (opts.leader ? 2.38 : 2.18) * scale;
    labelAmber.visible = false;
    root.add(labelAmber);
  }

  let hitMesh: THREE.Mesh | undefined;
  if (opts.npcId) {
    hitMesh = new THREE.Mesh(
      g.hitCyl,
      new THREE.MeshBasicMaterial({ visible: false })
    );
    hitMesh.position.y = 0.94 * scale;
    hitMesh.userData = { clickKind: "npc", npcId: opts.npcId };
    root.add(hitMesh);
  }

  const rig: RigParts = {
    root,
    body,
    procGroup,
    torsoPivot,
    headPivot,
    legL,
    legR,
    shinL,
    shinR,
    armL,
    armR,
    forearmL,
    forearmR,
    scarfTail,
    lanternPivot,
    ring,
    diamond,
    label,
    labelAmber,
    hitMesh,
    colabApplied: false,
  };

  // Progressive v2 Colab GPU skeletal character upgrade (gated to characterVersion >= 2 in colabRegistry.ts)
  void loadColabCharacter(opts.id).then((gltf) => {
    if (!gltf || rig.colabApplied) return;
    rig.colabApplied = true;
    const cloned = SkeletonUtils.clone(gltf.scene);
    cloned.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(cloned);
    const size = new THREE.Vector3();
    box.getSize(size);
    const h = size.y;
    const s = h > 0.5 && h < 3.0 ? 1.76 / h : 1.0;
    cloned.scale.setScalar(s);
    cloned.position.y = Number.isFinite(box.min.y) ? -box.min.y * s : 0;
    cloned.traverse((obj) => {
      if (!(obj as THREE.Mesh).isMesh) return;
      const mesh = obj as THREE.Mesh;
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      const nextMats = mats.map((orig) => {
        if (!orig || !(orig as THREE.MeshStandardMaterial).isMeshStandardMaterial) return orig;
        const sm = (orig as THREE.MeshStandardMaterial).clone();
        if (sm.map) {
          sm.aoMap = sm.map;
          sm.aoMap.channel = 0;
          sm.aoMapIntensity = 0.72;
          sm.map = null;
        }
        if (/coat/i.test(sm.name)) sm.color.set(opts.coat);
        else if (/scarf/i.test(sm.name)) sm.color.set("#8a2f22");
        else if (/skin/i.test(sm.name)) sm.color.set(opts.skin);
        else if (/hair/i.test(sm.name)) sm.color.set(opts.hair);
        else if (/boot/i.test(sm.name)) sm.color.set("#181c22");
        sm.needsUpdate = true;
        return sm;
      });
      mesh.material = Array.isArray(mesh.material) ? nextMats : nextMats[0];
    });
    procGroup.visible = false;
    body.add(cloned);

    if (opts.hero) {
      const colabLantern = new THREE.Group();
      colabLantern.position.set(0.28, 0.96, 0.34);
      const frameMat = new THREE.MeshStandardMaterial({
        color: "#3a2c1c",
        roughness: 0.42,
        metalness: 0.84,
      });
      const glassMat = new THREE.MeshStandardMaterial({
        color: "#ffdd96",
        emissive: "#ffb347",
        emissiveIntensity: 2.3,
        roughness: 0.18,
      });
      const topCap = new THREE.Mesh(g.lanternFrame, frameMat);
      topCap.scale.set(1.15, 0.25, 1.15);
      topCap.position.y = -0.04;
      const glass = new THREE.Mesh(g.lanternGlass, glassMat);
      glass.position.y = -0.14;
      const botCap = new THREE.Mesh(g.lanternFrame, frameMat);
      botCap.scale.set(1.1, 0.2, 1.1);
      botCap.position.y = -0.24;
      colabLantern.add(topCap, glass, botCap);
      body.add(colabLantern);
      rig.lanternPivot = colabLantern;
    }

    if (gltf.animations && gltf.animations.length > 0) {
      const mixer = new THREE.AnimationMixer(cloned);
      const actions: Record<string, THREE.AnimationAction> = {};
      for (const clip of gltf.animations) {
        actions[clip.name.toLowerCase()] = mixer.clipAction(clip);
      }
      rig.mixer = mixer;
      rig.actions = actions;
      const idleKey =
        Object.keys(actions).find((k) => k === "idle" || k.includes("idle")) ??
        Object.keys(actions)[0];
      if (idleKey && actions[idleKey]) {
        actions[idleKey].play();
        rig.activeAction = idleKey;
      }
    }
  });

  return rig;
}

function setColabAnim(rig: RigParts, state: "idle" | "walk" | "run" | "climb", dt: number) {
  if (!rig.mixer || !rig.actions) return;
  const keys = Object.keys(rig.actions);
  const findKey = (name: string) =>
    rig.actions![name] ? name : keys.find((k) => k.includes(name));
  const target =
    findKey(state) ??
    (state === "run" ? findKey("walk") : undefined) ??
    findKey("idle") ??
    keys[0];
  if (target && rig.activeAction !== target) {
    const prev = rig.activeAction ? rig.actions[rig.activeAction] : undefined;
    const next = rig.actions[target];
    if (next) {
      next.reset().fadeIn(0.18).play();
      prev?.fadeOut(0.18);
      rig.activeAction = target;
    }
  }
  rig.mixer.update(dt);
}

function animateProcedural(
  rig: RigParts,
  phase: number,
  speedNorm: number,
  climbing: boolean,
  t: number,
  hero: boolean
) {
  if (climbing) {
    const c = Math.sin(t * 7.8);
    rig.legL.rotation.z = c * 0.45 + 0.52;
    rig.legR.rotation.z = -c * 0.45 + 0.52;
    rig.shinL.rotation.z = -Math.max(0.25, 0.72 + c * 0.35);
    rig.shinR.rotation.z = -Math.max(0.25, 0.72 - c * 0.35);
    rig.armL.rotation.z = 0.95 - c * 0.52;
    rig.armR.rotation.z = 0.95 + c * 0.52;
    rig.forearmL.rotation.z = 0.65 + c * 0.25;
    rig.forearmR.rotation.z = 0.65 - c * 0.25;
    rig.torsoPivot.rotation.y = c * 0.08;
    rig.torsoPivot.rotation.z = -0.10;
    rig.headPivot.rotation.z = 0.22;
    rig.procGroup.position.y = Math.abs(c) * 0.04;
    return;
  }

  if (speedNorm <= 0.05) {
    // Natural relaxed idle breathing & gentle head glance
    const breathe = Math.sin(t * 1.85 + phase);
    rig.legL.rotation.z = 0;
    rig.legR.rotation.z = 0;
    rig.shinL.rotation.z = 0;
    rig.shinR.rotation.z = 0;
    rig.torsoPivot.rotation.y = 0;
    rig.torsoPivot.rotation.z = -breathe * 0.014;
    rig.torsoPivot.position.y = 0.96 + breathe * 0.010;
    rig.headPivot.rotation.y = Math.sin(t * 0.65 + phase * 1.7) * 0.14;
    rig.headPivot.rotation.z = breathe * 0.012;
    rig.armL.rotation.z = breathe * 0.025;
    rig.forearmL.rotation.z = 0.14;
    if (!hero) {
      rig.armR.rotation.z = -breathe * 0.025;
      rig.forearmR.rotation.z = 0.14;
    } else {
      rig.armR.rotation.z = 0.42;
      rig.forearmR.rotation.z = 0.56;
      if (rig.lanternPivot) {
        rig.lanternPivot.rotation.z = -0.92 + Math.sin(t * 2.8) * 0.05;
      }
      if (rig.scarfTail) {
        rig.scarfTail.rotation.z = -0.22 + Math.sin(t * 4.2) * 0.06;
      }
    }
    rig.procGroup.position.y = 0;
    return;
  }

  // Articulated Walk & Run with knee flexion, elbow bend & counter-rotating shoulders
  const s = Math.sin(phase);
  const c = Math.cos(phase);
  const hipAmp = 0.22 + 0.50 * speedNorm;
  rig.legL.rotation.z = s * hipAmp;
  rig.legR.rotation.z = -s * hipAmp;

  // Bend knee backward on leg lift, extend straight prior to heel strike
  rig.shinL.rotation.z = -Math.max(0.02, -c * 0.68 * speedNorm + 0.12 * speedNorm);
  rig.shinR.rotation.z = -Math.max(0.02, c * 0.68 * speedNorm + 0.12 * speedNorm);

  rig.armL.rotation.z = -s * hipAmp * 0.72;
  rig.forearmL.rotation.z = 0.24 + Math.max(0, -s) * (0.48 * speedNorm);

  if (!hero) {
    rig.armR.rotation.z = s * hipAmp * 0.72;
    rig.forearmR.rotation.z = 0.24 + Math.max(0, s) * (0.48 * speedNorm);
  } else {
    rig.armR.rotation.z = 0.42 + s * 0.06;
    rig.forearmR.rotation.z = 0.56 + Math.max(0, c) * 0.08;
    if (rig.lanternPivot) {
      rig.lanternPivot.rotation.z = -0.92 + Math.sin(t * 3.1 + phase * 0.5) * (0.06 + 0.12 * speedNorm);
    }
    if (rig.scarfTail) {
      rig.scarfTail.rotation.z = -0.22 - speedNorm * 0.50 + Math.sin(t * 6.5) * 0.10;
    }
  }

  // Subtle shoulder counter-twist, forward lean & head stabilization
  rig.torsoPivot.rotation.y = -s * 0.08 * speedNorm;
  rig.torsoPivot.rotation.z = -0.04 * speedNorm;
  rig.torsoPivot.position.y = 0.96;
  rig.headPivot.rotation.y = s * 0.06 * speedNorm;
  rig.headPivot.rotation.z = 0.03 * speedNorm;
  rig.procGroup.position.y = Math.abs(s) * (0.028 + 0.038 * speedNorm);
}

interface CrowdActor {
  carIdx: number;
  spec: CrowdSpec;
  rig: RigParts;
  laneZ: number;
}

interface BreathPuff {
  mesh: THREE.Mesh;
  age: number;
  vx: number;
  vy: number;
  vz: number;
}

export class CharactersManager3D {
  readonly group = new THREE.Group();
  readonly hero: RigParts;
  readonly npcRigs = new Map<string, RigParts>();
  readonly pickMeshes: THREE.Object3D[] = [];
  private crowd: CrowdActor[] = [];
  private breathPuffs: BreathPuff[] = [];
  private lastBreath = 0;

  constructor(
    npcs: NpcSnapshot[],
    carOrder: readonly string[],
    crowdByCar: Record<string, CrowdSpec[]>
  ) {
    this.hero = buildRig({
      id: "commander",
      coat: "#c97a26",
      skin: "#d8a878",
      hair: "#2c1c12",
      hairStyle: 0,
      hero: true,
      scale: 1.02,
    });
    this.group.add(this.hero.root);

    // Cold breath puffs for Commander
    const g = getGeos();
    for (let i = 0; i < 6; i++) {
      const mesh = new THREE.Mesh(
        g.puff,
        new THREE.MeshBasicMaterial({
          color: 0xe6eef2,
          transparent: true,
          opacity: 0,
          depthWrite: false,
        })
      );
      mesh.visible = false;
      this.group.add(mesh);
      this.breathPuffs.push({ mesh, age: 99, vx: 0, vy: 0, vz: 0 });
    }

    for (const n of npcs) {
      const rig = buildRig({
        id: n.id,
        coat: n.coat,
        skin: n.skin,
        hair: n.hair,
        hairStyle: n.hairStyle,
        leader: n.leader,
        labelText: `${n.leader ? "◆ " : ""}${n.name.split(" ")[0]}`,
        npcId: n.id,
      });
      this.npcRigs.set(n.id, rig);
      this.group.add(rig.root);
      if (rig.hitMesh) this.pickMeshes.push(rig.hitMesh);
    }

    carOrder.forEach((carId, carIdx) => {
      const specs = crowdByCar[carId] || [];
      specs.forEach((spec, idx) => {
        const prefix = spec.sprite.replace(/_\d+$/, "");
        const pal = CROWD_PALETTES[prefix] || CROWD_PALETTES.worker;
        const rig = buildRig({
          id: spec.sprite,
          coat: pal.coat,
          skin: pal.skin,
          hair: pal.hair,
          hairStyle: pal.hairStyle,
          scale: pal.scale ?? 0.96,
        });
        const laneZ = (idx % 2 === 0 ? -1 : 1) * (1.35 + (idx % 3) * 0.16);
        this.crowd.push({ carIdx, spec, rig, laneZ });
        this.group.add(rig.root);
      });
    });
  }

  getNpcWorldPos(id: string): THREE.Vector3 | null {
    const r = this.npcRigs.get(id);
    if (!r) return null;
    r.root.updateWorldMatrix(true, false);
    const out = new THREE.Vector3();
    return r.root.getWorldPosition(out);
  }

  getHeroLanternWorldPos(out: THREE.Vector3): THREE.Vector3 {
    if (this.hero.lanternPivot) {
      this.hero.root.updateWorldMatrix(true, true);
      this.hero.lanternPivot.getWorldPosition(out);
    } else {
      out.copy(this.hero.root.position).add(new THREE.Vector3(0, 1.2, 0));
    }
    return out;
  }

  update(s: SceneSnapshot, dt: number, t: number, track?: TrackSpline): void {
    const px = simToWorldX(s.playerX);
    const pz = s.playerZ;
    let py = deckBaseY(s.floor);
    if (s.climb) {
      const e =
        s.climb.t < 0.5
          ? 2 * s.climb.t * s.climb.t
          : 1 - Math.pow(-2 * s.climb.t + 2, 2) / 2;
      py = deckBaseY(s.climb.from) + (deckBaseY(s.climb.to) - deckBaseY(s.climb.from)) * e;
      if (track) {
        track.placeObjectOnTrain(this.hero.root, simToWorldX(s.climb.x), py, LADDER_Z + 0.36, 0);
      } else {
        this.hero.root.position.set(simToWorldX(s.climb.x), py, LADDER_Z + 0.36);
      }
      this.hero.body.rotation.y = Math.PI / 2;
    } else {
      if (track) {
        track.placeObjectOnTrain(this.hero.root, px, py, pz, 0);
      } else {
        this.hero.root.position.set(px, py, pz);
      }
      this.hero.body.rotation.y = -s.playerYaw;
    }
    this.hero.root.visible = s.started;
    const speedNorm = s.walking ? (s.sprinting ? 1.0 : 0.65) : s.turning ? 0.32 : 0;
    const heroPhase = s.walking ? t * (s.sprinting ? 13 : 9.5) : s.turning ? t * 7.0 : 0;
    if (this.hero.colabApplied) {
      setColabAnim(
        this.hero,
        s.climb ? "climb" : s.walking ? (s.sprinting ? "run" : "walk") : s.turning ? "walk" : "idle",
        dt
      );
    } else {
      animateProcedural(this.hero, heroPhase, speedNorm, !!s.climb, t, true);
    }

    // Breath puffs
    if (s.started && t - this.lastBreath > 1.8) {
      this.lastBreath = t;
      const slot = this.breathPuffs.find((p) => p.age > 1.5);
      if (slot) {
        slot.age = 0;
        const fx = Math.cos(s.playerYaw);
        const fz = Math.sin(s.playerYaw);
        if (track) {
          track.localToWorld(px + fx * 0.22, py + 1.58, pz + fz * 0.22, slot.mesh.position);
        } else {
          slot.mesh.position.set(px + fx * 0.22, py + 1.58, pz + fz * 0.22);
        }
        slot.vx = fx * 0.28;
        slot.vy = 0.26;
        slot.vz = fz * 0.28;
        slot.mesh.visible = true;
      }
    }
    for (const p of this.breathPuffs) {
      if (p.age > 1.5) continue;
      p.age += dt;
      if (p.age >= 1.5) {
        p.mesh.visible = false;
        continue;
      }
      const k = p.age / 1.5;
      p.mesh.position.x += p.vx * dt;
      p.mesh.position.y += p.vy * dt;
      p.mesh.position.z += p.vz * dt;
      p.mesh.scale.setScalar(0.6 + k * 2.1);
      (p.mesh.material as THREE.MeshBasicMaterial).opacity = 0.28 * (1 - k);
    }

    // Update named NPCs
    for (const n of s.npcs) {
      const rig = this.npcRigs.get(n.id);
      if (!rig) continue;
      const nx = simToWorldX(n.x);
      const ny = deckBaseY(n.floor);
      if (track) {
        track.placeObjectOnTrain(rig.root, nx, ny, n.z, 0);
      } else {
        rig.root.position.set(nx, ny, n.z);
      }

      const dx = px - nx;
      const dz = pz - n.z;
      const distSq = dx * dx + dz * dz;
      const near = distSq < 36 && n.floor === s.floor;
      const isTarget = s.nearNpcId === n.id && s.started;

      if (isTarget || (near && n.pauseT > 0)) {
        const targetYaw = Math.atan2(dz, dx);
        rig.body.rotation.y = -targetYaw;
      } else {
        rig.body.rotation.y = n.dir >= 0 ? 0 : Math.PI;
      }

      const moving = n.pauseT <= 0;
      if (rig.colabApplied) {
        setColabAnim(rig, moving ? "walk" : "idle", dt);
      } else {
        animateProcedural(rig, moving ? n.phase : 0, moving ? 0.55 : 0, false, t, false);
      }

      if (rig.ring) rig.ring.visible = isTarget;
      if (rig.diamond) {
        rig.diamond.rotation.y = t * 1.8 + n.phase;
        rig.diamond.position.y = 2.08 + Math.sin(t * 2.6 + n.phase) * 0.05;
      }
      if (rig.label && rig.labelAmber) {
        rig.labelAmber.visible = isTarget;
        rig.label.visible = !isTarget && (!!n.leader || near);
      }
    }

    // Update background crowd (culled beyond ±2 carriages from player)
    const activeCar = s.started ? s.nearCarIdx : 8;
    for (const c of this.crowd) {
      const visible = !s.started || Math.abs(c.carIdx - activeCar) <= 2;
      c.rig.root.visible = visible;
      if (!visible) continue;
      const osc = Math.sin(t * c.spec.speed + c.spec.phase);
      const vel = Math.cos(t * c.spec.speed + c.spec.phase);
      const fx = c.spec.minFx + (osc * 0.5 + 0.5) * (c.spec.maxFx - c.spec.minFx);
      const wx = c.carIdx * CAR_LEN + 1.0 + fx * (CAR_LEN - 2.0);
      const wy = c.spec.floor === 1 ? UPPER_Y : LOWER_Y;
      const lwx = ladderWorldX(c.carIdx);
      const lz = Math.abs(wx - lwx) < 1.2 && Math.abs(c.laneZ - LADDER_Z) < 1.1 ? 1.48 : c.laneZ;
      if (track) {
        track.placeObjectOnTrain(c.rig.root, wx, wy, lz, 0);
      } else {
        c.rig.root.position.set(wx, wy, lz);
      }
      c.rig.body.rotation.y = vel >= 0 ? 0 : Math.PI;
      const moving = Math.abs(vel) > 0.22;
      if (c.rig.colabApplied) {
        setColabAnim(c.rig, moving ? "walk" : "idle", dt);
      } else {
        animateProcedural(
          c.rig,
          moving ? t * 6.0 + c.spec.phase : 0,
          moving ? 0.5 : 0,
          false,
          t,
          false
        );
      }
    }
  }
}
