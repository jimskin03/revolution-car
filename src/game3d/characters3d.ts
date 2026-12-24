import * as THREE from "three";
import * as SkeletonUtils from "three/examples/jsm/utils/SkeletonUtils.js";
import { loadColabCharacter } from "./colabRegistry";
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
  torso: THREE.BoxGeometry;
  skirt: THREE.CylinderGeometry;
  belt: THREE.BoxGeometry;
  buckle: THREE.BoxGeometry;
  collar: THREE.CylinderGeometry;
  head: THREE.SphereGeometry;
  eye: THREE.SphereGeometry;
  leg: THREE.BoxGeometry;
  boot: THREE.BoxGeometry;
  arm: THREE.BoxGeometry;
  mitten: THREE.SphereGeometry;
  capCrown: THREE.CylinderGeometry;
  capBrim: THREE.BoxGeometry;
  bun: THREE.SphereGeometry;
  hood: THREE.SphereGeometry;
  hairTop: THREE.SphereGeometry;
  scarfNeck: THREE.CylinderGeometry;
  scarfTail: THREE.BoxGeometry;
  lanternFrame: THREE.CylinderGeometry;
  lanternGlass: THREE.BoxGeometry;
  diamond: THREE.OctahedronGeometry;
  puff: THREE.SphereGeometry;
  hitCyl: THREE.CylinderGeometry;
}

let cachedGeo: GeoCache | null = null;
function getGeos(): GeoCache {
  if (cachedGeo) return cachedGeo;
  cachedGeo = {
    shadow: new THREE.CircleGeometry(0.36, 16),
    ring: new THREE.RingGeometry(0.42, 0.56, 24),
    torso: new THREE.BoxGeometry(0.30, 0.56, 0.42),
    skirt: new THREE.CylinderGeometry(0.20, 0.28, 0.36, 10),
    belt: new THREE.BoxGeometry(0.32, 0.06, 0.44),
    buckle: new THREE.BoxGeometry(0.05, 0.075, 0.10),
    collar: new THREE.CylinderGeometry(0.16, 0.21, 0.10, 10),
    head: new THREE.SphereGeometry(0.145, 14, 12),
    eye: new THREE.SphereGeometry(0.018, 6, 6),
    leg: new THREE.BoxGeometry(0.13, 0.58, 0.14),
    boot: new THREE.BoxGeometry(0.22, 0.10, 0.15),
    arm: new THREE.BoxGeometry(0.11, 0.50, 0.12),
    mitten: new THREE.SphereGeometry(0.06, 8, 8),
    capCrown: new THREE.CylinderGeometry(0.155, 0.15, 0.11, 12),
    capBrim: new THREE.BoxGeometry(0.14, 0.025, 0.24),
    bun: new THREE.SphereGeometry(0.07, 8, 8),
    hood: new THREE.SphereGeometry(0.175, 12, 10),
    hairTop: new THREE.SphereGeometry(0.152, 12, 10),
    scarfNeck: new THREE.CylinderGeometry(0.14, 0.17, 0.11, 10),
    scarfTail: new THREE.BoxGeometry(0.07, 0.44, 0.14),
    lanternFrame: new THREE.CylinderGeometry(0.07, 0.07, 0.22, 6),
    lanternGlass: new THREE.BoxGeometry(0.10, 0.14, 0.10),
    diamond: new THREE.OctahedronGeometry(0.09, 0),
    puff: new THREE.SphereGeometry(0.06, 8, 6),
    hitCyl: new THREE.CylinderGeometry(0.45, 0.45, 1.85, 8),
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
  headPivot: THREE.Group;
  legL: THREE.Group;
  legR: THREE.Group;
  armL: THREE.Group;
  armR: THREE.Group;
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

  // Contact shadow disc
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
    metalness: 0.08,
  });
  const trouserMat = new THREE.MeshStandardMaterial({
    color: "#1e242c",
    roughness: 0.85,
    metalness: 0.05,
  });
  const bootMat = new THREE.MeshStandardMaterial({
    color: "#14161a",
    roughness: 0.72,
    metalness: 0.15,
  });
  const skinMat = new THREE.MeshStandardMaterial({
    color: opts.skin,
    roughness: 0.65,
    metalness: 0.02,
  });
  const hairMat = new THREE.MeshStandardMaterial({
    color: opts.hair,
    roughness: 0.8,
    metalness: 0.05,
  });
  const brassMat = new THREE.MeshStandardMaterial({
    color: "#d4a652",
    roughness: 0.35,
    metalness: 0.82,
  });
  const gloveMat = new THREE.MeshStandardMaterial({
    color: "#222428",
    roughness: 0.82,
  });

  // Legs (pivot at hip y = 0.66)
  const makeLeg = (zOff: number) => {
    const piv = new THREE.Group();
    piv.position.set(0, 0.66, zOff);
    const leg = new THREE.Mesh(g.leg, trouserMat);
    leg.position.y = -0.29;
    piv.add(leg);
    const boot = new THREE.Mesh(g.boot, bootMat);
    boot.position.set(0.04, -0.61, 0);
    piv.add(boot);
    procGroup.add(piv);
    return piv;
  };
  const legL = makeLeg(-0.105);
  const legR = makeLeg(0.105);

  // Coat skirt + torso (facing +X in local space)
  const skirt = new THREE.Mesh(g.skirt, coatMat);
  skirt.position.set(0, 0.72, 0);
  skirt.scale.set(0.84, 1, 1.06);
  procGroup.add(skirt);

  const torso = new THREE.Mesh(g.torso, coatMat);
  torso.position.set(0, 1.08, 0);
  procGroup.add(torso);

  const belt = new THREE.Mesh(g.belt, bootMat);
  belt.position.set(0, 0.88, 0);
  procGroup.add(belt);
  const buckle = new THREE.Mesh(g.buckle, brassMat);
  buckle.position.set(0.155, 0.88, 0);
  procGroup.add(buckle);

  const collar = new THREE.Mesh(
    g.collar,
    new THREE.MeshStandardMaterial({
      color: opts.hero ? "#8a2f22" : "#2e2c2a",
      roughness: 0.9,
    })
  );
  collar.position.set(0, 1.38, 0);
  procGroup.add(collar);

  let scarfTail: THREE.Mesh | undefined;
  if (opts.hero) {
    const scarfMat = new THREE.MeshStandardMaterial({
      color: "#8a2f22",
      roughness: 0.85,
    });
    const neck = new THREE.Mesh(g.scarfNeck, scarfMat);
    neck.position.set(0, 1.40, 0);
    procGroup.add(neck);
    scarfTail = new THREE.Mesh(g.scarfTail, scarfMat);
    scarfTail.position.set(-0.19, 1.18, -0.06);
    scarfTail.rotation.z = -0.22;
    procGroup.add(scarfTail);
  }

  // Arms (pivot at shoulder y = 1.30)
  const makeArm = (zOff: number) => {
    const piv = new THREE.Group();
    piv.position.set(0, 1.30, zOff);
    const arm = new THREE.Mesh(g.arm, coatMat);
    arm.position.y = -0.23;
    piv.add(arm);
    const mitten = new THREE.Mesh(g.mitten, gloveMat);
    mitten.position.y = -0.50;
    piv.add(mitten);
    procGroup.add(piv);
    return piv;
  };
  const armL = makeArm(-0.27);
  const armR = makeArm(0.27);

  let lanternPivot: THREE.Group | undefined;
  if (opts.hero) {
    armR.rotation.z = 0.62;
    lanternPivot = new THREE.Group();
    lanternPivot.position.set(0.06, -0.52, 0.02);
    const frameMat = new THREE.MeshStandardMaterial({
      color: "#3a2c1c",
      roughness: 0.45,
      metalness: 0.8,
    });
    const glassMat = new THREE.MeshStandardMaterial({
      color: "#ffdd96",
      emissive: "#ffb347",
      emissiveIntensity: 2.2,
      roughness: 0.2,
    });
    const topCap = new THREE.Mesh(g.lanternFrame, frameMat);
    topCap.scale.set(1.15, 0.25, 1.15);
    topCap.position.y = -0.04;
    lanternPivot.add(topCap);
    const glass = new THREE.Mesh(g.lanternGlass, glassMat);
    glass.position.y = -0.14;
    lanternPivot.add(glass);
    const botCap = new THREE.Mesh(g.lanternFrame, frameMat);
    botCap.scale.set(1.1, 0.2, 1.1);
    botCap.position.y = -0.24;
    lanternPivot.add(botCap);
    armR.add(lanternPivot);
  }

  // Head
  const headPivot = new THREE.Group();
  headPivot.position.set(0, 1.54, 0);
  const head = new THREE.Mesh(g.head, skinMat);
  headPivot.add(head);

  const eyeMat = new THREE.MeshBasicMaterial({ color: 0x161412 });
  const eyeL = new THREE.Mesh(g.eye, eyeMat);
  eyeL.position.set(0.125, 0.02, -0.048);
  const eyeR = new THREE.Mesh(g.eye, eyeMat);
  eyeR.position.set(0.125, 0.02, 0.048);
  headPivot.add(eyeL, eyeR);

  // Hair / headgear styles 0..3
  if (opts.hairStyle === 0) {
    const crown = new THREE.Mesh(g.capCrown, opts.hero ? bootMat : hairMat);
    crown.position.set(-0.005, 0.095, 0);
    headPivot.add(crown);
    const brim = new THREE.Mesh(g.capBrim, bootMat);
    brim.position.set(0.11, 0.055, 0);
    brim.rotation.z = -0.12;
    headPivot.add(brim);
    if (opts.hero) {
      const badge = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.04, 0.04), brassMat);
      badge.position.set(0.148, 0.11, 0);
      headPivot.add(badge);
    }
  } else if (opts.hairStyle === 1) {
    const top = new THREE.Mesh(g.hairTop, hairMat);
    top.position.set(-0.02, 0.045, 0);
    headPivot.add(top);
    const bun = new THREE.Mesh(g.bun, hairMat);
    bun.position.set(-0.15, 0.05, 0);
    headPivot.add(bun);
  } else if (opts.hairStyle === 2) {
    const hood = new THREE.Mesh(g.hood, coatMat);
    hood.position.set(-0.04, 0.02, 0);
    headPivot.add(hood);
  } else {
    const hair = new THREE.Mesh(g.hairTop, hairMat);
    hair.position.set(-0.015, 0.05, 0);
    hair.scale.set(1.04, 0.92, 1.02);
    headPivot.add(hair);
  }
  procGroup.add(headPivot);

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
    diamond.position.y = 2.02 * scale;
    root.add(diamond);
  }
  if (opts.labelText) {
    label = makeLabelSprite(opts.labelText, opts.leader ? "#ffe4ad" : "#e8e2d4", false);
    label.position.y = (opts.leader ? 2.34 : 2.12) * scale;
    label.visible = !!opts.leader;
    root.add(label);
    labelAmber = makeLabelSprite(opts.labelText, "#ffcf7a", true);
    labelAmber.position.y = (opts.leader ? 2.34 : 2.12) * scale;
    labelAmber.visible = false;
    root.add(labelAmber);
  }

  let hitMesh: THREE.Mesh | undefined;
  if (opts.npcId) {
    hitMesh = new THREE.Mesh(
      g.hitCyl,
      new THREE.MeshBasicMaterial({ visible: false })
    );
    hitMesh.position.y = 0.92 * scale;
    hitMesh.userData = { clickKind: "npc", npcId: opts.npcId };
    root.add(hitMesh);
  }

  const rig: RigParts = {
    root,
    body,
    procGroup,
    headPivot,
    legL,
    legR,
    armL,
    armR,
    scarfTail,
    lanternPivot,
    ring,
    diamond,
    label,
    labelAmber,
    hitMesh,
    colabApplied: false,
  };

  // Progressive Colab GPU skeletal character upgrade
  void loadColabCharacter(opts.id).then((gltf) => {
    if (!gltf || rig.colabApplied) return;
    rig.colabApplied = true;
    const cloned = SkeletonUtils.clone(gltf.scene);
    cloned.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(cloned);
    const size = new THREE.Vector3();
    box.getSize(size);
    const h = size.y;
    const s = h > 0.5 && h < 3.0 ? 1.72 / h : 1.0;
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

    // Preserve a visible glowing brass lantern on the upgraded Colab Commander
    if (opts.hero) {
      const colabLantern = new THREE.Group();
      colabLantern.position.set(0.28, 0.92, 0.34);
      const frameMat = new THREE.MeshStandardMaterial({
        color: "#3a2c1c",
        roughness: 0.45,
        metalness: 0.8,
      });
      const glassMat = new THREE.MeshStandardMaterial({
        color: "#ffdd96",
        emissive: "#ffb347",
        emissiveIntensity: 2.2,
        roughness: 0.2,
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
    const c = Math.sin(t * 7.5);
    rig.legL.rotation.z = c * 0.52 + 0.18;
    rig.legR.rotation.z = -c * 0.52 + 0.18;
    rig.armL.rotation.z = -c * 0.72 + 1.0;
    rig.armR.rotation.z = c * 0.72 + 1.0;
    rig.procGroup.position.y = Math.abs(c) * 0.04;
    return;
  }
  const swing = Math.sin(phase) * (0.15 + 0.58 * speedNorm);
  rig.legL.rotation.z = speedNorm > 0.05 ? swing : 0;
  rig.legR.rotation.z = speedNorm > 0.05 ? -swing : 0;
  rig.armL.rotation.z = speedNorm > 0.05 ? -swing * 0.75 : Math.sin(t * 1.4 + phase) * 0.03;
  if (!hero) {
    rig.armR.rotation.z = speedNorm > 0.05 ? swing * 0.75 : -Math.sin(t * 1.4 + phase) * 0.03;
  } else {
    rig.armR.rotation.z = 0.62 + (speedNorm > 0.05 ? Math.sin(phase) * 0.08 : 0);
    if (rig.lanternPivot) {
      rig.lanternPivot.rotation.z = -0.58 + Math.sin(t * 3.1 + phase * 0.5) * (0.06 + 0.12 * speedNorm);
    }
    if (rig.scarfTail) {
      rig.scarfTail.rotation.z = -0.22 - speedNorm * 0.48 + Math.sin(t * 6.0) * 0.08;
    }
  }
  rig.procGroup.position.y =
    speedNorm > 0.05
      ? Math.abs(Math.sin(phase)) * (0.035 + 0.04 * speedNorm)
      : Math.sin(t * 1.9 + phase) * 0.012;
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
        const laneZ = (idx % 2 === 0 ? -1 : 1) * (0.94 + (idx % 3) * 0.08);
        this.crowd.push({ carIdx, spec, rig, laneZ });
        this.group.add(rig.root);
      });
    });
  }

  getNpcWorldPos(id: string): THREE.Vector3 | null {
    const r = this.npcRigs.get(id);
    return r ? r.root.position.clone() : null;
  }

  getHeroLanternWorldPos(out: THREE.Vector3): THREE.Vector3 {
    if (this.hero.lanternPivot) {
      this.hero.lanternPivot.getWorldPosition(out);
    } else {
      out.copy(this.hero.root.position).add(new THREE.Vector3(0, 1.15, 0));
    }
    return out;
  }

  update(s: SceneSnapshot, dt: number, t: number): void {
    const px = simToWorldX(s.playerX);
    const pz = s.playerZ;
    let py = deckBaseY(s.floor);
    if (s.climb) {
      const e =
        s.climb.t < 0.5
          ? 2 * s.climb.t * s.climb.t
          : 1 - Math.pow(-2 * s.climb.t + 2, 2) / 2;
      py = deckBaseY(s.climb.from) + (deckBaseY(s.climb.to) - deckBaseY(s.climb.from)) * e;
      this.hero.root.position.set(simToWorldX(s.climb.x), py, LADDER_Z + 0.34);
      // Face -Z toward the ladder rungs
      this.hero.body.rotation.y = Math.PI / 2;
    } else {
      this.hero.root.position.set(px, py, pz);
      // Model forward is +X; yaw in world space satisfies vx=cos(yaw), vz=sin(yaw) => rotY = -yaw
      this.hero.body.rotation.y = -s.playerYaw;
    }
    this.hero.root.visible = s.started;
    const speedNorm = s.walking ? (s.sprinting ? 1.0 : 0.65) : 0;
    const heroPhase = s.walking ? t * (s.sprinting ? 13 : 9.5) : 0;
    if (this.hero.colabApplied) {
      setColabAnim(
        this.hero,
        s.climb ? "climb" : s.walking ? (s.sprinting ? "run" : "walk") : "idle",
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
        slot.mesh.position.set(px + fx * 0.22, py + 1.50, pz + fz * 0.22);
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
      rig.root.position.set(nx, ny, n.z);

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
        rig.diamond.position.y = 2.02 + Math.sin(t * 2.6 + n.phase) * 0.05;
      }
      if (rig.label && rig.labelAmber) {
        rig.labelAmber.visible = isTarget;
        rig.label.visible = !isTarget && (!!n.leader || near);
      }
    }

    // Update background crowd (hide those far from active player carriage to save GPU vertex work when walking)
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
      // Avoid clipping directly into ladder hatch
      const lwx = ladderWorldX(c.carIdx);
      const lz = Math.abs(wx - lwx) < 1.1 && c.laneZ < 0 ? 1.02 : c.laneZ;
      c.rig.root.position.set(wx, wy, lz);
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
