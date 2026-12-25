import * as THREE from "three";
import { syncBiome3D, type BiomeId } from "../biomes";
import { loadColabBiomeProp } from "./colabRegistry";
import { CONTINENT_ORDER, CONTINENTS } from "./continents";
import type { TrackSample, TrackSpline } from "./trackSpline";
import {
  CAR_COUNT,
  CAR_HALF_W,
  CAR_LEN,
  ROOF_Y,
  TRAIN_TOTAL_LEN,
  type CameraMode,
  type SceneSnapshot,
} from "./types3d";

interface SceneryChunk {
  group: THREE.Group;
  baseX: number;
  biomeGroups: Record<BiomeId, THREE.Group>;
}

interface MidRuinSlot {
  group: THREE.Group;
  baseX: number;
  side: -1 | 1;
  distZ: number;
  assetId: ApocAssetId;
  scale: number;
  rotY: number;
  hasSmoke: boolean;
  smokeMesh?: THREE.Mesh;
  emberGlow?: THREE.Mesh;
  colabApplied: boolean;
}

interface PortalSlot {
  group: THREE.Group;
  phase: number;
  colabApplied: boolean;
}

type ApocAssetId =
  | "apoc_ruined_skyscraper"
  | "apoc_broken_overpass"
  | "apoc_volcanic_crag"
  | "apoc_wrecked_ship";

const APOC_MID_ASSETS: readonly ApocAssetId[] = [
  "apoc_ruined_skyscraper",
  "apoc_broken_overpass",
  "apoc_volcanic_crag",
  "apoc_wrecked_ship",
];

const SPAN_X = 480;
const CHUNK_COUNT = 20;
const CHUNK_SPACING = SPAN_X / CHUNK_COUNT;
const SNOW_COUNT = 1200;
const EMBER_COUNT = 520;

const RIBBON_SEGS = 180;
const RIBBON_U_MIN = -200;
const RIBBON_U_MAX = 320;
const TERRAIN_SEGS_U = 90;
const TERRAIN_SEGS_Z = 10;

const MID_SLOT_COUNT = 22;
const MID_SPAN_X = 520;
const FAR_RING_COUNT = 26;
const BRIDGE_PYLON_COUNT = 5;
const TUNNEL_ARCH_COUNT = 7;

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

function rgbColor(c: [number, number, number]): THREE.Color {
  return new THREE.Color(c[0] / 255, c[1] / 255, c[2] / 255);
}

function createRibbonStripGeometry(segs: number): THREE.BufferGeometry {
  const vCount = (segs + 1) * 2;
  const positions = new Float32Array(vCount * 3);
  const uvs = new Float32Array(vCount * 2);
  const indices: number[] = [];
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    uvs[i * 4 + 0] = t * 18;
    uvs[i * 4 + 1] = 0;
    uvs[i * 4 + 2] = t * 18;
    uvs[i * 4 + 3] = 1;
    if (i < segs) {
      const a = i * 2;
      const b = a + 1;
      const c = a + 2;
      const d = a + 3;
      indices.push(a, c, b, b, c, d);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geo.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  return geo;
}

function createBoxRibbonGeometry(segs: number): THREE.BufferGeometry {
  // 4 vertices per ring (left-top, right-top, right-bottom, left-bottom) — 3 visible faces (top + 2 sides)
  const vCount = (segs + 1) * 4;
  const positions = new Float32Array(vCount * 3);
  const indices: number[] = [];
  for (let i = 0; i < segs; i++) {
    const o = i * 4;
    const n = (i + 1) * 4;
    // Top face
    indices.push(o + 0, n + 0, o + 1, o + 1, n + 0, n + 1);
    // Right face
    indices.push(o + 1, n + 1, o + 2, o + 2, n + 1, n + 2);
    // Left face
    indices.push(o + 3, n + 3, o + 0, o + 0, n + 3, n + 0);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geo.setIndex(indices);
  return geo;
}

function createTerrainRibbonGeometry(): THREE.BufferGeometry {
  const cols = TERRAIN_SEGS_U + 1;
  const rows = TERRAIN_SEGS_Z;
  const vCount = cols * rows;
  const positions = new Float32Array(vCount * 3);
  const colors = new Float32Array(vCount * 3);
  const indices: number[] = [];
  for (let i = 0; i < TERRAIN_SEGS_U; i++) {
    for (let j = 0; j < rows - 1; j++) {
      const a = i * rows + j;
      const b = a + 1;
      const c = (i + 1) * rows + j;
      const d = c + 1;
      indices.push(a, c, b, b, c, d);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  geo.setIndex(indices);
  return geo;
}

function makeSoftDiscTexture(innerHex: string, outerHex: string): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = 128;
  cv.height = 128;
  const ctx = cv.getContext("2d")!;
  const g = ctx.createRadialGradient(64, 64, 4, 64, 64, 62);
  g.addColorStop(0, innerHex);
  g.addColorStop(0.45, outerHex);
  g.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeProceduralFallbackRuin(assetId: ApocAssetId): THREE.Group {
  const g = new THREE.Group();
  const conc = new THREE.MeshStandardMaterial({ color: 0x2a282c, roughness: 0.94, metalness: 0.08 });
  const rust = new THREE.MeshStandardMaterial({ color: 0x4b261a, roughness: 0.78, metalness: 0.62 });
  const ember = new THREE.MeshBasicMaterial({ color: 0xff5a22 });
  if (assetId === "apoc_ruined_skyscraper") {
    const h = 34;
    const m = new THREE.Mesh(new THREE.BoxGeometry(10, h, 9), conc);
    m.position.y = h * 0.5;
    const top = new THREE.Mesh(new THREE.BoxGeometry(6, 9, 5), conc);
    top.position.set(-1.5, h + 3.2, 0.8);
    top.rotation.z = 0.08;
    const glow = new THREE.Mesh(new THREE.BoxGeometry(3.2, 1.0, 9.2), ember);
    glow.position.y = 14;
    g.add(m, top, glow);
  } else if (assetId === "apoc_broken_overpass") {
    const p1 = new THREE.Mesh(new THREE.BoxGeometry(2.6, 11, 5.2), conc);
    p1.position.set(-6, 5.5, 0);
    const deck = new THREE.Mesh(new THREE.BoxGeometry(18, 1.4, 7.6), conc);
    deck.position.set(1, 10.5, 0);
    deck.rotation.z = -0.22;
    g.add(p1, deck);
  } else if (assetId === "apoc_volcanic_crag") {
    const c = new THREE.Mesh(new THREE.ConeGeometry(10, 26, 7), conc);
    c.position.y = 13;
    const vein = new THREE.Mesh(new THREE.BoxGeometry(0.9, 14, 1.2), ember);
    vein.position.set(2.4, 8, 2.2);
    vein.rotation.z = 0.25;
    g.add(c, vein);
  } else {
    const hull = new THREE.Mesh(new THREE.BoxGeometry(22, 6, 7), rust);
    hull.position.y = 3;
    hull.rotation.x = 0.24;
    const bridge = new THREE.Mesh(new THREE.BoxGeometry(5, 7, 5), conc);
    bridge.position.set(-7, 7.5, 0);
    bridge.rotation.x = 0.24;
    g.add(hull, bridge);
  }
  return g;
}

function makeProceduralBridgePylon(): THREE.Group {
  const g = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0x3b221e, roughness: 0.68, metalness: 0.68 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x1b1e24, roughness: 0.62, metalness: 0.72 });
  const beacon = new THREE.MeshBasicMaterial({ color: 0xff2f1a });
  for (const sz of [-7.6, 7.6]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(3.2, 34, 2.4), steel);
    leg.position.set(0, 16, sz);
    const tip = new THREE.Mesh(new THREE.SphereGeometry(0.5, 8, 8), beacon);
    tip.position.set(0, 35.5, sz);
    g.add(leg, tip);
  }
  for (const by of [16.8, 25.5, 31.8]) {
    const beam = new THREE.Mesh(new THREE.BoxGeometry(2.6, 2.0, 16.5), dark);
    beam.position.set(0, by, 0);
    g.add(beam);
  }
  return g;
}

function makeProceduralTunnelArch(): THREE.Group {
  const g = new THREE.Group();
  const conc = new THREE.MeshStandardMaterial({ color: 0x2b2d32, roughness: 0.92, metalness: 0.08 });
  const lamp = new THREE.MeshBasicMaterial({ color: 0xffa83c });
  for (const sz of [-7.4, 7.4]) {
    const wall = new THREE.Mesh(new THREE.BoxGeometry(7.6, 10.0, 2.1), conc);
    wall.position.set(0, 4.5, sz);
    const bulb = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.35, 0.3), lamp);
    bulb.position.set(0, 7.6, sz > 0 ? sz - 1.15 : sz + 1.15);
    g.add(wall, bulb);
  }
  const roof = new THREE.Mesh(new THREE.BoxGeometry(7.6, 1.8, 17.0), conc);
  roof.position.set(0, 11.9, 0);
  g.add(roof);
  return g;
}

export class World3D {
  readonly group = new THREE.Group();
  private skyGroup = new THREE.Group();
  private skyMat: THREE.ShaderMaterial;
  private fog: THREE.FogExp2;
  private groundBaseColor = new THREE.Color(0x2a2428);
  private emberTintColor = new THREE.Color(0xff5222);

  private farMat: THREE.MeshBasicMaterial;
  private farCyl: THREE.Mesh;
  private midCylMat: THREE.MeshBasicMaterial;
  private midCyl: THREE.Mesh;
  private farTexCache = new Map<BiomeId, THREE.Texture>();
  private lastFarBiome: BiomeId | null = null;

  private auroraGroup = new THREE.Group();
  private auroraMeshes: THREE.Mesh[] = [];
  private stars: THREE.Points;
  private moonGroup = new THREE.Group();

  // Dynamic curved/pitched/banked track geometry
  private railLeftMesh: THREE.Mesh;
  private railRightMesh: THREE.Mesh;
  private ballastMesh: THREE.Mesh;
  private girderLeftMesh: THREE.Mesh;
  private girderRightMesh: THREE.Mesh;
  private sleepers: THREE.InstancedMesh;
  private sleeperCount = 260;
  private piers: THREE.InstancedMesh;
  private pierCount = 36;
  private bridgePylons: PortalSlot[] = [];
  private tunnelArches: PortalSlot[] = [];

  // Dynamic sculpted 3D apocalyptic terrain ribbons + abyss
  private terrainLeft: THREE.Mesh;
  private terrainRight: THREE.Mesh;
  private abyssMesh: THREE.Mesh;

  // Multi-layer scenery
  private chunks: SceneryChunk[] = [];
  private midRuins: MidRuinSlot[] = [];
  private farRingGroup = new THREE.Group();
  private farRingItems: Array<{ obj: THREE.Object3D; angle: number; dist: number; h: number }> = [];
  private landmarks = new Map<BiomeId, THREE.Group>();
  private colabGltfAttached = new Set<string>();
  private colabApocCache = new Map<string, THREE.Group>();

  // Weather + apocalyptic ember particles
  private snow: THREE.Points;
  private snowMat: THREE.PointsMaterial;
  private snowPositions: Float32Array;
  private snowSeeds: Float32Array;
  private embers: THREE.Points;
  private emberMat: THREE.PointsMaterial;
  private emberPositions: Float32Array;
  private emberSeeds: Float32Array;

  private scene: THREE.Scene;
  private tmpMat = new THREE.Matrix4();
  private tmpPos = new THREE.Vector3();
  private tmpScale = new THREE.Vector3(1, 1, 1);
  private tmpQuat = new THREE.Quaternion();
  private tmpColor = new THREE.Color();
  private tmpColorB = new THREE.Color();
  private tmpColorC = new THREE.Color();
  private tmpEmber = new THREE.Color(0xff4210);
  private tmpSnowTint = new THREE.Color(0x88848e);
  private tmpSample: TrackSample = {
    u: 0,
    pos: new THREE.Vector3(),
    tangent: new THREE.Vector3(1, 0, 0),
    right: new THREE.Vector3(0, 0, 1),
    up: new THREE.Vector3(0, 1, 0),
    quat: new THREE.Quaternion(),
    yaw: 0,
    pitch: 0,
    bank: 0,
    curvature: 0,
    bridgeW: 0,
    trestleW: 0,
    tunnelW: 0,
    cliffSide: 0,
    cliffHeight: 0,
    valleyDepth: 0,
    worldS: 0,
  };
  private tmpYawQuat = new THREE.Quaternion();
  private upAxis = new THREE.Vector3(0, 1, 0);
  private smokeTex: THREE.CanvasTexture;
  private emberGlowTex: THREE.CanvasTexture;

  constructor(scene: THREE.Scene) {
    this.scene = scene;
    this.fog = new THREE.FogExp2(0x3a2020, 0.0052);
    scene.fog = this.fog;

    this.smokeTex = makeSoftDiscTexture("rgba(30,24,26,0.72)", "rgba(18,16,18,0.28)");
    this.emberGlowTex = makeSoftDiscTexture("rgba(255,110,36,0.68)", "rgba(210,44,12,0.20)");

    // Rotating sky / backdrop group anchored at train center so sharp turns swing the horizon
    this.skyGroup.position.set(TRAIN_TOTAL_LEN * 0.5, 0, 0);
    this.group.add(this.skyGroup);

    // 1. Apocalyptic Animated Storm-Cloud Sky Dome
    this.skyMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uTop: { value: new THREE.Color(0x0c0816) },
        uMid: { value: new THREE.Color(0x441c24) },
        uHorizon: { value: new THREE.Color(0xc64e2e) },
        uEmber: { value: new THREE.Color(0xff4a18) },
        uTime: { value: 0 },
        uLightning: { value: 0 },
      },
      vertexShader: `
        varying vec3 vDir;
        void main() {
          vDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uTop;
        uniform vec3 uMid;
        uniform vec3 uHorizon;
        uniform vec3 uEmber;
        uniform float uTime;
        uniform float uLightning;
        varying vec3 vDir;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
        }
        float vnoise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          vec2 u = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
            mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
            u.y
          );
        }
        float fbm(vec2 p) {
          float v = 0.0;
          float a = 0.5;
          for (int i = 0; i < 4; i++) {
            v += a * vnoise(p);
            p *= 2.07;
            a *= 0.5;
          }
          return v;
        }
        void main() {
          float h = clamp(vDir.y, -0.1, 1.0);
          float hc = max(0.0, h);
          vec3 col = hc < 0.28
            ? mix(uHorizon, uMid, hc / 0.28)
            : mix(uMid, uTop, (hc - 0.28) / 0.72);

          // Scrolling apocalyptic ash & storm clouds
          vec2 uv = vec2(atan(vDir.z, vDir.x) * 1.4 + uTime * 0.012, hc * 5.2 - uTime * 0.004);
          float c1 = fbm(uv * 2.1);
          float c2 = fbm(uv * 4.2 + vec2(3.7, -uTime * 0.008));
          float cloud = smoothstep(0.36, 0.80, c1 * 0.65 + c2 * 0.35);
          float cloudBand = smoothstep(0.01, 0.16, hc) * (1.0 - smoothstep(0.68, 0.96, hc));
          col = mix(col, col * 0.42 + uEmber * 0.26 * (1.0 - hc), cloud * cloudBand * 0.72);

          // Smoldering horizon inferno band
          float glow = exp(-abs(h - 0.02) * 13.0);
          col += uEmber * glow * 0.38;

          // Periodic distant lightning wash behind storm clouds
          col += vec3(0.85, 0.78, 1.0) * uLightning * cloud * cloudBand * 0.55;

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    const sky = new THREE.Mesh(new THREE.SphereGeometry(560, 28, 18), this.skyMat);
    this.skyGroup.add(sky);

    // 2. Outer Far Apocalyptic Horizon Panorama Cylinder (Colab Cycles 1920x720)
    const farGeo = new THREE.CylinderGeometry(385, 385, 172, 40, 1, true);
    this.farMat = new THREE.MeshBasicMaterial({
      side: THREE.BackSide,
      transparent: true,
      opacity: 0.86,
      fog: false,
      depthWrite: false,
    });
    this.farCyl = new THREE.Mesh(farGeo, this.farMat);
    this.farCyl.position.y = 42;
    this.skyGroup.add(this.farCyl);

    // 3. Inner Mid-Far Parallax Silhouette Cylinder (Colab Cycles transparent RGBA)
    const midGeo = new THREE.CylinderGeometry(235, 235, 96, 40, 1, true);
    this.midCylMat = new THREE.MeshBasicMaterial({
      side: THREE.BackSide,
      transparent: true,
      opacity: 0.82,
      alphaTest: 0.04,
      fog: true,
      depthWrite: false,
    });
    this.midCyl = new THREE.Mesh(midGeo, this.midCylMat);
    this.midCyl.position.y = 14;
    this.skyGroup.add(this.midCyl);
    this.preloadFarTextures();

    // 4. Stars & Shattered Apocalyptic Moon + Orbital Debris Ring
    const starPos = new Float32Array(480 * 3);
    for (let i = 0; i < 480; i++) {
      const th = seeded(i * 3) * Math.PI * 2;
      const phi = seeded(i * 3 + 1) * Math.PI * 0.44 + 0.08;
      const r = 490;
      starPos[i * 3] = Math.cos(th) * Math.cos(phi) * r;
      starPos[i * 3 + 1] = Math.sin(phi) * r;
      starPos[i * 3 + 2] = Math.sin(th) * Math.cos(phi) * r;
    }
    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
    this.stars = new THREE.Points(
      starGeo,
      new THREE.PointsMaterial({
        color: 0xf4e4dc,
        size: 1.5,
        sizeAttenuation: false,
        transparent: true,
        opacity: 0.65,
      })
    );
    this.skyGroup.add(this.stars);

    this.moonGroup.position.set(220, 132, -260);
    const moonCore = new THREE.Mesh(
      new THREE.SphereGeometry(18, 20, 14),
      new THREE.MeshBasicMaterial({ color: 0xf2a878, fog: false })
    );
    this.moonGroup.add(moonCore);
    // Dark fracture fissures & orbiting shattered moon chunks
    const shardMat = new THREE.MeshBasicMaterial({ color: 0x201518, fog: false });
    const crack = new THREE.Mesh(new THREE.BoxGeometry(2.8, 36, 19), shardMat);
    crack.rotation.z = 0.46;
    crack.position.set(-2, 0, 8);
    this.moonGroup.add(crack);
    for (let i = 0; i < 9; i++) {
      const a = (i / 9) * Math.PI * 2;
      const ch = new THREE.Mesh(
        new THREE.DodecahedronGeometry(2.1 + seeded(i * 7) * 2.8, 0),
        new THREE.MeshBasicMaterial({ color: i % 2 === 0 ? 0xdc9068 : 0x382022, fog: false })
      );
      ch.position.set(Math.cos(a) * (27 + seeded(i * 5) * 9), Math.sin(a) * 8, Math.sin(a) * 14);
      this.moonGroup.add(ch);
    }
    this.skyGroup.add(this.moonGroup);

    // Aurora ribbons (emerald/violet polar storm accents)
    const auroraGeo = new THREE.PlaneGeometry(310, 62, 24, 2);
    for (let i = 0; i < 3; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: i === 0 ? 0x26e5a8 : i === 1 ? 0x18b498 : 0x8c56ff,
        transparent: true,
        opacity: 0.22,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        fog: false,
      });
      const m = new THREE.Mesh(auroraGeo, mat);
      m.position.set((i - 1) * 70, 82 + i * 11, -155 - i * 28);
      m.rotation.y = (i - 1) * 0.22;
      this.auroraMeshes.push(m);
      this.auroraGroup.add(m);
    }
    this.skyGroup.add(this.auroraGroup);

    // 5. Dynamic Sculpted 3D Apocalyptic Terrain Ribbons (left -Z & right +Z)
    const terrainMat = new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.94,
      metalness: 0.06,
      flatShading: true,
    });
    this.terrainLeft = new THREE.Mesh(createTerrainRibbonGeometry(), terrainMat);
    this.terrainRight = new THREE.Mesh(createTerrainRibbonGeometry(), terrainMat);
    this.terrainLeft.frustumCulled = false;
    this.terrainRight.frustumCulled = false;
    this.group.add(this.terrainLeft, this.terrainRight);

    // Abyssal chasm floor beneath suspension bridges & deep valleys
    this.abyssMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1100, 900),
      new THREE.MeshBasicMaterial({ color: 0x160a0c })
    );
    this.abyssMesh.rotation.x = -Math.PI / 2;
    this.abyssMesh.position.set(TRAIN_TOTAL_LEN * 0.5, -62, 0);
    this.group.add(this.abyssMesh);

    // 6. Dynamic Curved/Pitched/Banked Steel Rails, Ballast & Viaduct Girders
    const railMat = new THREE.MeshStandardMaterial({
      color: 0x6f7a86,
      roughness: 0.34,
      metalness: 0.88,
    });
    const ballastMat = new THREE.MeshStandardMaterial({
      color: 0x242326,
      roughness: 0.95,
      metalness: 0.06,
    });
    const girderMat = new THREE.MeshStandardMaterial({
      color: 0x3b2a26,
      roughness: 0.64,
      metalness: 0.72,
    });

    this.ballastMesh = new THREE.Mesh(createRibbonStripGeometry(RIBBON_SEGS), ballastMat);
    this.railLeftMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), railMat);
    this.railRightMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), railMat);
    this.girderLeftMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), girderMat);
    this.girderRightMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), girderMat);
    for (const m of [
      this.ballastMesh,
      this.railLeftMesh,
      this.railRightMesh,
      this.girderLeftMesh,
      this.girderRightMesh,
    ]) {
      m.frustumCulled = false;
      this.group.add(m);
    }

    // Instanced wide-gauge railway sleepers aligned to spline
    this.sleepers = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.36, 0.14, 4.9),
      new THREE.MeshStandardMaterial({ color: 0x221c18, roughness: 0.92 }),
      this.sleeperCount
    );
    this.sleepers.frustumCulled = false;
    this.group.add(this.sleepers);

    // Instanced vertical steel viaduct/trestle piers dropping -65m beneath bridge spans
    this.piers = new THREE.InstancedMesh(
      new THREE.BoxGeometry(2.6, 65, 8.2),
      new THREE.MeshStandardMaterial({ color: 0x2c2426, roughness: 0.72, metalness: 0.56 }),
      this.pierCount
    );
    this.piers.frustumCulled = false;
    this.group.add(this.piers);

    // Scrolling Bridge Pylons & Ruined Tunnel / Avalanche Snow-Shed Arches
    for (let i = 0; i < BRIDGE_PYLON_COUNT; i++) {
      const grp = makeProceduralBridgePylon();
      grp.visible = false;
      this.group.add(grp);
      this.bridgePylons.push({ group: grp, phase: i, colabApplied: false });
    }
    for (let i = 0; i < TUNNEL_ARCH_COUNT; i++) {
      const grp = makeProceduralTunnelArch();
      grp.visible = false;
      this.group.add(grp);
      this.tunnelArches.push({ group: grp, phase: i, colabApplied: false });
    }

    // 7. Build multi-layer scenery: 7-continent chunks, mid-field ruins, far silhouette ring, landmarks
    this.buildChunks();
    this.buildMidRuins();
    this.buildFarRing();
    this.buildLandmarks();
    this.tryAttachColabLandmarks();
    this.tryAttachColabApocAssets();

    // 8. Weather particles (snow/dust/sleet) + Glowing Apocalyptic Ember/Ash Cinders
    this.snowPositions = new Float32Array(SNOW_COUNT * 3);
    this.snowSeeds = new Float32Array(SNOW_COUNT * 3);
    for (let i = 0; i < SNOW_COUNT; i++) {
      this.snowSeeds[i * 3] = seeded(i * 11 + 1);
      this.snowSeeds[i * 3 + 1] = seeded(i * 11 + 2);
      this.snowSeeds[i * 3 + 2] = seeded(i * 11 + 3);
      this.snowPositions[i * 3] = (this.snowSeeds[i * 3] - 0.5) * 140 + TRAIN_TOTAL_LEN * 0.6;
      this.snowPositions[i * 3 + 1] = this.snowSeeds[i * 3 + 1] * 34 - 1;
      this.snowPositions[i * 3 + 2] = (this.snowSeeds[i * 3 + 2] - 0.5) * 90;
    }
    const snowGeo = new THREE.BufferGeometry();
    snowGeo.setAttribute("position", new THREE.BufferAttribute(this.snowPositions, 3));
    this.snowMat = new THREE.PointsMaterial({
      color: 0xdcd6d8,
      size: 0.16,
      transparent: true,
      opacity: 0.68,
      depthWrite: false,
    });
    this.snow = new THREE.Points(snowGeo, this.snowMat);
    this.snow.frustumCulled = false;
    this.group.add(this.snow);

    this.emberPositions = new Float32Array(EMBER_COUNT * 3);
    this.emberSeeds = new Float32Array(EMBER_COUNT * 3);
    for (let i = 0; i < EMBER_COUNT; i++) {
      this.emberSeeds[i * 3] = seeded(i * 17 + 5);
      this.emberSeeds[i * 3 + 1] = seeded(i * 17 + 9);
      this.emberSeeds[i * 3 + 2] = seeded(i * 17 + 13);
      this.emberPositions[i * 3] = (this.emberSeeds[i * 3] - 0.5) * 180 + TRAIN_TOTAL_LEN * 0.5;
      this.emberPositions[i * 3 + 1] = this.emberSeeds[i * 3 + 1] * 36 - 4;
      this.emberPositions[i * 3 + 2] = (this.emberSeeds[i * 3 + 2] - 0.5) * 120;
    }
    const emberGeo = new THREE.BufferGeometry();
    emberGeo.setAttribute("position", new THREE.BufferAttribute(this.emberPositions, 3));
    this.emberMat = new THREE.PointsMaterial({
      color: 0xff6a28,
      size: 0.28,
      transparent: true,
      opacity: 0.85,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.embers = new THREE.Points(emberGeo, this.emberMat);
    this.embers.frustumCulled = false;
    this.group.add(this.embers);
  }

  private preloadFarTextures(): void {
    const loader = new THREE.TextureLoader();
    for (const id of CONTINENT_ORDER) {
      loader.load(
        `./assets/biomes/${id}-far.png`,
        (tex) => {
          tex.wrapS = THREE.RepeatWrapping;
          tex.repeat.set(3, 1);
          tex.colorSpace = THREE.SRGBColorSpace;
          this.farTexCache.set(id, tex);
          if (this.lastFarBiome === id || !this.farMat.map) {
            this.farMat.map = tex;
            this.farMat.needsUpdate = true;
          }
        },
        undefined,
        () => {}
      );
    }
    loader.load(
      `./assets/biomes/apoc-midlayer.png`,
      (tex) => {
        tex.wrapS = THREE.RepeatWrapping;
        tex.repeat.set(4, 1);
        tex.colorSpace = THREE.SRGBColorSpace;
        this.midCylMat.map = tex;
        this.midCylMat.needsUpdate = true;
      },
      undefined,
      () => {}
    );
  }

  private buildChunks(): void {
    for (let i = 0; i < CHUNK_COUNT; i++) {
      const group = new THREE.Group();
      const baseX = i * CHUNK_SPACING - 80;
      const biomeGroups = {} as Record<BiomeId, THREE.Group>;
      for (const id of CONTINENT_ORDER) {
        const bg = new THREE.Group();
        const mod = CONTINENTS[id];
        for (const side of [-1, 1] as const) {
          bg.add(mod.buildSceneryChunk(i, side));
        }
        bg.visible = false;
        group.add(bg);
        biomeGroups[id] = bg;
      }
      this.group.add(group);
      this.chunks.push({ group, baseX, biomeGroups });
    }
  }

  private buildMidRuins(): void {
    for (let i = 0; i < MID_SLOT_COUNT; i++) {
      const assetId = APOC_MID_ASSETS[i % APOC_MID_ASSETS.length];
      const side: -1 | 1 = i % 2 === 0 ? -1 : 1;
      const distZ = 34 + seeded(i * 19 + 3) * 66;
      const scale =
        assetId === "apoc_ruined_skyscraper"
          ? 0.95 + seeded(i * 7) * 0.65
          : assetId === "apoc_volcanic_crag"
          ? 1.05 + seeded(i * 11) * 0.75
          : 0.95 + seeded(i * 13) * 0.45;
      const rotY = seeded(i * 23) * Math.PI * 2;
      const group = new THREE.Group();
      const mesh = makeProceduralFallbackRuin(assetId);
      mesh.scale.setScalar(scale);
      mesh.rotation.y = rotY;
      group.add(mesh);

      const hasSmoke = i % 3 === 0;
      let smokeMesh: THREE.Mesh | undefined;
      let emberGlow: THREE.Mesh | undefined;
      if (hasSmoke) {
        smokeMesh = new THREE.Mesh(
          new THREE.PlaneGeometry(24, 56),
          new THREE.MeshBasicMaterial({
            map: this.smokeTex,
            transparent: true,
            opacity: 0.56,
            depthWrite: false,
            side: THREE.DoubleSide,
          })
        );
        smokeMesh.position.set(0, 32, 0);
        group.add(smokeMesh);
      }
      if (i % 2 === 0) {
        emberGlow = new THREE.Mesh(
          new THREE.PlaneGeometry(26, 26).rotateX(-Math.PI / 2),
          new THREE.MeshBasicMaterial({
            map: this.emberGlowTex,
            transparent: true,
            opacity: 0.55,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
          })
        );
        emberGlow.position.set(0, 0.8, 0);
        group.add(emberGlow);
      }

      this.group.add(group);
      this.midRuins.push({
        group,
        baseX: (i / MID_SLOT_COUNT) * MID_SPAN_X - 100,
        side,
        distZ,
        assetId,
        scale,
        rotY,
        hasSmoke,
        smokeMesh,
        emberGlow,
        colabApplied: false,
      });
    }
  }

  private buildFarRing(): void {
    const peakMat = new THREE.MeshStandardMaterial({
      color: 0x1e181c,
      roughness: 0.96,
      metalness: 0.08,
      flatShading: true,
    });
    const spireMat = new THREE.MeshStandardMaterial({
      color: 0x261a1e,
      roughness: 0.88,
      metalness: 0.22,
    });
    for (let i = 0; i < FAR_RING_COUNT; i++) {
      const angle = (i / FAR_RING_COUNT) * Math.PI * 2;
      const dist = 148 + seeded(i * 31) * 58;
      const h = 48 + seeded(i * 17) * 74;
      const isCity = i % 3 === 0;
      const geo = isCity
        ? new THREE.BoxGeometry(14 + seeded(i * 5) * 14, h, 14 + seeded(i * 9) * 12)
        : new THREE.ConeGeometry(28 + seeded(i * 13) * 24, h, 6);
      const mesh = new THREE.Mesh(geo, isCity ? spireMat : peakMat);
      mesh.position.set(Math.cos(angle) * dist, h * 0.34 - 16, Math.sin(angle) * dist);
      mesh.rotation.y = seeded(i * 7) * Math.PI;
      if (isCity) mesh.rotation.z = (seeded(i * 11) - 0.5) * 0.16;
      this.farRingGroup.add(mesh);
      this.farRingItems.push({ obj: mesh, angle, dist, h });
    }
    this.skyGroup.add(this.farRingGroup);
  }

  private buildLandmarks(): void {
    for (const id of CONTINENT_ORDER) {
      const mod = CONTINENTS[id];
      const cfg = mod.config;
      const wrapper = new THREE.Group();
      const mesh = mod.buildLandmark();
      mesh.scale.setScalar(cfg.landmarkScale);
      const box = new THREE.Box3().setFromObject(mesh);
      const yOffset = Number.isFinite(box.min.y) ? -box.min.y : 0;
      mesh.position.y = yOffset;
      // Grounded dark rock plinth extending deep into slopes/chasms so landmarks never float
      const plinth = new THREE.Mesh(
        new THREE.CylinderGeometry(30, 48, 68, 11),
        new THREE.MeshStandardMaterial({ color: 0x1a171c, roughness: 0.96, flatShading: true })
      );
      plinth.position.y = -34;
      wrapper.add(plinth, mesh);
      wrapper.visible = false;
      this.group.add(wrapper);
      this.landmarks.set(id, wrapper);
    }
  }

  private tryAttachColabLandmarks(): void {
    for (const id of CONTINENT_ORDER) {
      const cfg = CONTINENTS[id].config;
      const assetId = cfg.landmarkAssetId;
      void loadColabBiomeProp(assetId).then((gltf) => {
        if (!gltf || this.colabGltfAttached.has(assetId)) return;
        this.colabGltfAttached.add(assetId);
        const wrapper = this.landmarks.get(id);
        if (!wrapper) return;
        const box = new THREE.Box3().setFromObject(gltf.scene);
        const sz = new THREE.Vector3();
        box.getSize(sz);
        const norm = cfg.landmarkScale / Math.max(sz.y, 0.01);
        const clone = gltf.scene.clone(true);
        clone.scale.setScalar(norm);
        clone.position.y = -box.min.y * norm;
        const plinth = new THREE.Mesh(
          new THREE.CylinderGeometry(30, 48, 68, 11),
          new THREE.MeshStandardMaterial({ color: 0x1a171c, roughness: 0.96, flatShading: true })
        );
        plinth.position.y = -34;
        wrapper.clear();
        wrapper.add(plinth, clone);
      });
    }
  }

  private tryAttachColabApocAssets(): void {
    const ids: string[] = [...APOC_MID_ASSETS, "apoc_bridge_pylon", "apoc_tunnel_arch"];
    for (const assetId of ids) {
      void loadColabBiomeProp(assetId).then((gltf) => {
        if (!gltf) return;
        this.colabApocCache.set(assetId, gltf.scene);

        if (assetId === "apoc_bridge_pylon") {
          for (const slot of this.bridgePylons) {
            if (slot.colabApplied) continue;
            slot.colabApplied = true;
            slot.group.clear();
            const pylon = gltf.scene.clone(true);
            const footing = new THREE.Mesh(
              new THREE.BoxGeometry(5.8, 68, 20.5),
              new THREE.MeshStandardMaterial({ color: 0x221d1f, roughness: 0.85, metalness: 0.45 })
            );
            footing.position.set(0, -35.2, 0);
            slot.group.add(pylon, footing);
          }
          return;
        }
        if (assetId === "apoc_tunnel_arch") {
          for (const slot of this.tunnelArches) {
            if (slot.colabApplied) continue;
            slot.colabApplied = true;
            slot.group.clear();
            const arch = gltf.scene.clone(true);
            const pierBase = new THREE.Mesh(
              new THREE.BoxGeometry(9.2, 68, 18.6),
              new THREE.MeshStandardMaterial({ color: 0x242226, roughness: 0.90, metalness: 0.30 })
            );
            pierBase.position.set(0, -35.2, 0);
            slot.group.add(arch, pierBase);
          }
          return;
        }
        for (const slot of this.midRuins) {
          if (slot.assetId !== assetId || slot.colabApplied) continue;
          slot.colabApplied = true;
          const clone = gltf.scene.clone(true);
          clone.scale.setScalar(slot.scale);
          clone.rotation.y = slot.rotY;
          const keep = [slot.smokeMesh, slot.emberGlow].filter(Boolean) as THREE.Object3D[];
          slot.group.clear();
          slot.group.add(clone, ...keep);
        }
      });
    }
  }

  private terrainHeightAt(s: TrackSample, side: -1 | 1, absZ: number): number {
    const wBridge = Math.max(s.bridgeW, s.trestleW);
    const tZ = Math.min(1, Math.max(0, (absZ - 5.4) / 170));
    const ridgeNoise =
      Math.sin(s.worldS * 0.038 + side * 1.4 + absZ * 0.045) * 8.5 +
      Math.cos(s.worldS * 0.085 - absZ * 0.072) * 4.2 +
      Math.sin(s.worldS * 0.017 + side * 2.1) * 11.0;

    // Base roadbed shoulder
    let h = -1.05;

    // Bridge / trestle chasm drops sharply outside the track
    const chasmH = -58 + ridgeNoise * 0.55 * tZ;

    // Mountain cliff side rises steeply; opposite side plunges into valley
    const sideMatch = s.cliffSide * side; // +1 if this side is the cliff side, -1 if valley side
    const cliffFactor = Math.max(0, sideMatch);
    const valleyFactor = Math.max(0, -sideMatch);
    const cliffH = Math.pow(tZ, 0.72) * s.cliffHeight * (0.65 + 0.55 * (0.5 + 0.5 * Math.sin(s.worldS * 0.029)));
    const valleyH = -Math.pow(tZ, 0.65) * s.valleyDepth;

    const normalH =
      -1.05 +
      cliffFactor * cliffH +
      valleyFactor * valleyH +
      Math.pow(tZ, 0.85) * ridgeNoise * 1.35 +
      (Math.abs(sideMatch) < 0.2 ? Math.pow(tZ, 1.3) * 14.0 : 0);

    // Drop near edge smoothly on bridge spans
    const edgeDrop = Math.min(1, Math.max(0, (absZ - 5.0) / 18.0));
    h = THREE.MathUtils.lerp(normalH, chasmH, wBridge * Math.pow(edgeDrop, 0.55));
    return h;
  }

  private updateRibbons(track: TrackSpline): void {
    const ballPos = (this.ballastMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const rlPos = (this.railLeftMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const rrPos = (this.railRightMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const glPos = (this.girderLeftMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const grPos = (this.girderRightMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;

    const writeBoxRing = (
      arr: Float32Array,
      idx: number,
      s: TrackSample,
      zCenter: number,
      halfW: number,
      yTop: number,
      yBot: number
    ) => {
      const o = idx * 12;
      const px = s.pos.x;
      const py = s.pos.y;
      const pz = s.pos.z;
      const rx = s.right.x;
      const ry = s.right.y;
      const rz = s.right.z;
      const ux = s.up.x;
      const uy = s.up.y;
      const uz = s.up.z;
      const zl = zCenter - halfW;
      const zr = zCenter + halfW;
      // 0: left-top, 1: right-top, 2: right-bottom, 3: left-bottom
      arr[o + 0] = px + rx * zl + ux * yTop;
      arr[o + 1] = py + ry * zl + uy * yTop;
      arr[o + 2] = pz + rz * zl + uz * yTop;
      arr[o + 3] = px + rx * zr + ux * yTop;
      arr[o + 4] = py + ry * zr + uy * yTop;
      arr[o + 5] = pz + rz * zr + uz * yTop;
      arr[o + 6] = px + rx * zr + ux * yBot;
      arr[o + 7] = py + ry * zr + uy * yBot;
      arr[o + 8] = pz + rz * zr + uz * yBot;
      arr[o + 9] = px + rx * zl + ux * yBot;
      arr[o + 10] = py + ry * zl + uy * yBot;
      arr[o + 11] = pz + rz * zl + uz * yBot;
    };

    for (let i = 0; i <= RIBBON_SEGS; i++) {
      const u = RIBBON_U_MIN + ((RIBBON_U_MAX - RIBBON_U_MIN) * i) / RIBBON_SEGS;
      const s = track.sample(u, this.tmpSample);
      const wBridge = Math.max(s.bridgeW, s.trestleW);

      // Ballast strip widens off bridges, narrows to tight steel deck on bridges
      const bHalfW = THREE.MathUtils.lerp(4.4, 3.8, wBridge);
      const bY = -0.92;
      const bo = i * 6;
      ballPos[bo + 0] = s.pos.x - s.right.x * bHalfW + s.up.x * bY;
      ballPos[bo + 1] = s.pos.y - s.right.y * bHalfW + s.up.y * bY;
      ballPos[bo + 2] = s.pos.z - s.right.z * bHalfW + s.up.z * bY;
      ballPos[bo + 3] = s.pos.x + s.right.x * bHalfW + s.up.x * bY;
      ballPos[bo + 4] = s.pos.y + s.right.y * bHalfW + s.up.y * bY;
      ballPos[bo + 5] = s.pos.z + s.right.z * bHalfW + s.up.z * bY;

      // Twin wide-gauge steel rails at z = ±1.62
      writeBoxRing(rlPos, i, s, -1.62, 0.14, -0.66, -0.88);
      writeBoxRing(rrPos, i, s, 1.62, 0.14, -0.66, -0.88);

      // Heavy steel viaduct side girders raised visibly on bridges/trestles, tucked low on embankment
      const gTop = THREE.MathUtils.lerp(-0.98, -0.18, wBridge);
      const gBot = THREE.MathUtils.lerp(-1.32, -2.15, wBridge);
      writeBoxRing(glPos, i, s, -4.32, 0.42, gTop, gBot);
      writeBoxRing(grPos, i, s, 4.32, 0.42, gTop, gBot);
    }

    (this.ballastMesh.geometry.getAttribute("position") as THREE.BufferAttribute).needsUpdate = true;
    (this.railLeftMesh.geometry.getAttribute("position") as THREE.BufferAttribute).needsUpdate = true;
    (this.railRightMesh.geometry.getAttribute("position") as THREE.BufferAttribute).needsUpdate = true;
    (this.girderLeftMesh.geometry.getAttribute("position") as THREE.BufferAttribute).needsUpdate = true;
    (this.girderRightMesh.geometry.getAttribute("position") as THREE.BufferAttribute).needsUpdate = true;
    this.ballastMesh.geometry.computeVertexNormals();
    this.railLeftMesh.geometry.computeVertexNormals();
    this.railRightMesh.geometry.computeVertexNormals();
    this.girderLeftMesh.geometry.computeVertexNormals();
    this.girderRightMesh.geometry.computeVertexNormals();

    // Update instanced sleepers
    const sleeperStep = 1.95;
    const sleeperOff = track.scrollS % sleeperStep;
    for (let i = 0; i < this.sleeperCount; i++) {
      const u = -180 + i * sleeperStep - sleeperOff;
      const s = track.sample(u, this.tmpSample);
      this.tmpPos.copy(s.pos).addScaledVector(s.up, -0.86);
      this.tmpMat.compose(this.tmpPos, s.quat, this.tmpScale.set(1, 1, 1));
      this.sleepers.setMatrixAt(i, this.tmpMat);
    }
    this.sleepers.instanceMatrix.needsUpdate = true;

    // Update instanced bridge/trestle piers dropping vertically below bridge deck
    const pierStep = 24;
    const pierOff = track.scrollS % pierStep;
    let pUsed = 0;
    for (let i = 0; i < this.pierCount; i++) {
      const u = -190 + i * pierStep - pierOff;
      if (u > 315) {
        this.tmpMat.makeScale(0, 0, 0);
        this.piers.setMatrixAt(i, this.tmpMat);
        continue;
      }
      const s = track.sample(u, this.tmpSample);
      if (Math.max(s.bridgeW, s.trestleW) > 0.22) {
        this.tmpPos.set(s.pos.x, s.pos.y - 34.0, s.pos.z);
        this.tmpYawQuat.setFromAxisAngle(this.upAxis, -s.yaw);
        this.tmpMat.compose(this.tmpPos, this.tmpYawQuat, this.tmpScale.set(1, 1, 1));
        pUsed++;
      } else {
        this.tmpMat.makeScale(0, 0, 0);
      }
      this.piers.setMatrixAt(i, this.tmpMat);
    }
    void pUsed;
    this.piers.instanceMatrix.needsUpdate = true;

    // Update scrolling suspension bridge pylons over bridgeW > 0.35
    const pylonStep = 78;
    const pylonOff = ((track.scrollS % pylonStep) + pylonStep) % pylonStep;
    for (let i = 0; i < this.bridgePylons.length; i++) {
      const slot = this.bridgePylons[i];
      const u = -120 + i * pylonStep - pylonOff;
      const s = track.sample(u, this.tmpSample);
      if (s.bridgeW > 0.30 && u > -180 && u < 310) {
        slot.group.visible = true;
        slot.group.position.set(s.pos.x, s.pos.y - 1.0, s.pos.z);
        slot.group.rotation.set(0, -s.yaw, 0);
      } else {
        slot.group.visible = false;
      }
    }

    // Update scrolling ruined avalanche-shed tunnel arches over tunnelW > 0.25
    const archStep = 34;
    const archOff = ((track.scrollS % archStep) + archStep) % archStep;
    for (let i = 0; i < this.tunnelArches.length; i++) {
      const slot = this.tunnelArches[i];
      const u = -110 + i * archStep - archOff;
      const s = track.sample(u, this.tmpSample);
      if (s.tunnelW > 0.22 && u > -170 && u < 300) {
        slot.group.visible = true;
        slot.group.position.copy(s.pos).addScaledVector(s.up, -0.8);
        slot.group.quaternion.copy(s.quat);
      } else {
        slot.group.visible = false;
      }
    }
  }

  private updateTerrainSide(mesh: THREE.Mesh, track: TrackSpline, side: -1 | 1): void {
    const pos = (mesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const col = (mesh.geometry.getAttribute("color") as THREE.BufferAttribute).array as Float32Array;

    this.tmpColorB.copy(this.groundBaseColor).multiplyScalar(0.55);
    this.tmpColorC.copy(this.groundBaseColor).lerp(this.tmpSnowTint, 0.45);

    const rows = TERRAIN_SEGS_Z;
    for (let i = 0; i <= TERRAIN_SEGS_U; i++) {
      const u = RIBBON_U_MIN + ((RIBBON_U_MAX - RIBBON_U_MIN) * i) / TERRAIN_SEGS_U;
      const s = track.sample(u, this.tmpSample);
      // Horizontal perpendicular vector so cliffs rise straight upward regardless of banking
      const horizLen = Math.hypot(s.tangent.x, s.tangent.z) || 1;
      const rx = -s.tangent.z / horizLen;
      const rz = s.tangent.x / horizLen;

      for (let j = 0; j < rows; j++) {
        const tZ = j / (rows - 1);
        const absZ = 5.4 + Math.pow(tZ, 1.45) * 185;
        const h = this.terrainHeightAt(s, side, absZ);
        const idx = (i * rows + j) * 3;
        pos[idx + 0] = s.pos.x + rx * side * absZ;
        pos[idx + 1] = s.pos.y + h;
        pos[idx + 2] = s.pos.z + rz * side * absZ;

        // Vertex color: glowing magma fissure in deep chasm, dark basalt mid, ash-frost ridge high
        const fissure =
          h < -26 && Math.sin(s.worldS * 0.14 + absZ * 0.19) > 0.86
            ? 0.82
            : 0.0;
        const high = Math.max(0, Math.min(1, (h - 14) / 34));
        const low = Math.max(0, Math.min(1, (-h - 12) / 34));
        this.tmpColor.copy(this.groundBaseColor);
        if (low > 0) this.tmpColor.lerp(this.tmpColorB, low);
        if (high > 0) this.tmpColor.lerp(this.tmpColorC, high * 0.72);
        if (fissure > 0) this.tmpColor.lerp(this.tmpEmber, fissure);
        col[idx + 0] = this.tmpColor.r;
        col[idx + 1] = this.tmpColor.g;
        col[idx + 2] = this.tmpColor.b;
      }
    }
    (mesh.geometry.getAttribute("position") as THREE.BufferAttribute).needsUpdate = true;
    (mesh.geometry.getAttribute("color") as THREE.BufferAttribute).needsUpdate = true;
    mesh.geometry.computeVertexNormals();
  }

  update(
    s: SceneSnapshot,
    dt: number,
    t: number,
    camPos: THREE.Vector3,
    cameraMode: CameraMode = "follow",
    track: TrackSpline
  ): void {
    const running = s.started && !s.paused && !s.over;
    const b = syncBiome3D(s.distance, running);

    // Sky & fog palette blend (rich apocalyptic grading)
    const topC = rgbColor(b.top);
    const midC = rgbColor(b.mid);
    const horC = rgbColor(b.horizon);
    const hazeC = rgbColor(b.haze);
    const gndC = rgbColor(b.ground[0]);

    if (b.id === "antarctica") {
      this.emberTintColor.setHex(0x28e8a8);
      this.tmpEmber.setHex(0x1fd6a0);
    } else if (b.id === "africa") {
      this.emberTintColor.setHex(0xff8420);
      this.tmpEmber.setHex(0xff6a14);
    } else {
      this.emberTintColor.setHex(0xff4a18);
      this.tmpEmber.setHex(0xff3e10);
    }

    if (s.weather === "whiteout") {
      hazeC.lerp(new THREE.Color(0x6e6872), 0.62);
      horC.lerp(new THREE.Color(0x9a8280), 0.50);
    } else if (s.weather === "coldsnap") {
      hazeC.lerp(new THREE.Color(0x283e54), 0.42);
    } else if (s.weather === "duststorm") {
      hazeC.lerp(new THREE.Color(0x7c4a26), 0.64);
      horC.lerp(new THREE.Color(0xb8662c), 0.58);
      topC.lerp(new THREE.Color(0x2c1a12), 0.40);
    } else if (s.weather === "icestorm") {
      hazeC.lerp(new THREE.Color(0x3a4e60), 0.52);
      horC.lerp(new THREE.Color(0x687e92), 0.44);
    } else if (s.weather === "aurora_storm") {
      midC.lerp(new THREE.Color(0x0c5c52), 0.52);
      horC.lerp(new THREE.Color(0x28d6a0), 0.36);
    }

    // Subtle distant storm lightning flicker
    const lWave = Math.sin(t * 0.73) * Math.sin(t * 2.11) * Math.sin(t * 7.3);
    const lightning = lWave > 0.88 ? (lWave - 0.88) / 0.12 : 0;

    this.skyMat.uniforms.uTop.value.copy(topC);
    this.skyMat.uniforms.uMid.value.copy(midC);
    this.skyMat.uniforms.uHorizon.value.copy(horC);
    this.skyMat.uniforms.uEmber.value.copy(this.emberTintColor);
    this.skyMat.uniforms.uTime.value = t;
    this.skyMat.uniforms.uLightning.value = lightning;
    this.groundBaseColor.copy(gndC);

    this.scene.background = hazeC;
    this.fog.color.copy(hazeC);
    const baseDensity =
      s.weather === "whiteout"
        ? 0.0115
        : s.weather === "duststorm"
        ? 0.0098
        : s.weather === "icestorm"
        ? 0.0085
        : s.weather === "coldsnap"
        ? 0.0068
        : 0.0046;
    const fogScale = cameraMode === "fulltrain" ? 0.52 : 0.90;
    const targetDensity = Math.min(cameraMode === "fulltrain" ? 0.0048 : 0.014, baseDensity * fogScale);
    this.fog.density += (targetDensity - this.fog.density) * Math.min(1, dt * 1.6);

    // Rotate the entire sky/moon/stars/panoramas opposite the train's accumulated curve heading!
    this.skyGroup.rotation.y = -track.worldHeadingRad;

    // Far horizon panorama texture swap + 2-layer parallax scrolling
    if (this.lastFarBiome !== b.id && this.farTexCache.has(b.id)) {
      this.farMat.map = this.farTexCache.get(b.id)!;
      this.farMat.needsUpdate = true;
      this.lastFarBiome = b.id;
    }
    const scrollM = s.distance * 48 + (s.started ? 0 : t * 4.2);
    if (this.farMat.map) {
      this.farMat.map.offset.x = (scrollM * 0.00045) % 1;
    }
    if (this.midCylMat.map) {
      // Inner layer scrolls 2.2x faster for true parallax depth
      this.midCylMat.map.offset.x = (scrollM * 0.001) % 1;
    }

    // Stars & Aurora
    const auroraStrength = Math.min(
      1.0,
      Math.max(b.auroraBase, s.weather === "aurora_storm" ? 0.98 : s.weather === "clear" ? 0.32 : 0.08)
    );
    this.auroraGroup.visible = auroraStrength > 0.05;
    this.stars.visible = true;
    for (let i = 0; i < this.auroraMeshes.length; i++) {
      const m = this.auroraMeshes[i];
      const wave =
        s.weather === "aurora_storm"
          ? 0.24 + 0.16 * Math.sin(t * 1.35 + i * 1.9)
          : 0.12 + 0.08 * Math.sin(t * 0.7 + i * 2.1);
      (m.material as THREE.MeshBasicMaterial).opacity = auroraStrength * wave;
      m.position.y = 82 + i * 11 + Math.sin(t * 0.35 + i) * 4.8;
    }

    // Update curved/pitched/banked rails, sleepers, piers, bridge pylons, tunnel arches & sculpted terrain
    this.updateRibbons(track);
    this.updateTerrainSide(this.terrainLeft, track, -1);
    this.updateTerrainSide(this.terrainRight, track, 1);

    // Keep abyss floor centered below train
    this.abyssMesh.position.set(TRAIN_TOTAL_LEN * 0.5, -62, 0);

    // Scrolling 7-continent scenery chunks placed cleanly along curved track (hidden over open chasm!)
    for (const ch of this.chunks) {
      let wx = (ch.baseX - scrollM) % SPAN_X;
      if (wx < -120) wx += SPAN_X;
      const u = Math.max(RIBBON_U_MIN + 5, Math.min(RIBBON_U_MAX - 5, wx));
      const ts = track.sample(u, this.tmpSample);
      const overChasm = Math.max(ts.bridgeW, ts.trestleW) > 0.35;
      ch.group.visible = !overChasm;
      if (!overChasm) {
        ch.group.position.copy(ts.pos);
        ch.group.rotation.set(0, -ts.yaw, 0);
        for (const id of CONTINENT_ORDER) {
          ch.biomeGroups[id].visible = b.weights[id] > 0.2;
        }
      }
    }

    // Mid-field apocalyptic ruins, volcanic crags & wrecks (|z| = 34..100)
    for (const slot of this.midRuins) {
      let wx = (slot.baseX - scrollM) % MID_SPAN_X;
      if (wx < -140) wx += MID_SPAN_X;
      const u = Math.max(RIBBON_U_MIN + 8, Math.min(RIBBON_U_MAX - 8, wx));
      const ts = track.sample(u, this.tmpSample);
      const hLen = Math.hypot(ts.tangent.x, ts.tangent.z) || 1;
      const rx = -ts.tangent.z / hLen;
      const rz = ts.tangent.x / hLen;
      const groundY = ts.pos.y + this.terrainHeightAt(ts, slot.side, slot.distZ);
      slot.group.position.set(
        ts.pos.x + rx * slot.side * slot.distZ,
        groundY - 4.5,
        ts.pos.z + rz * slot.side * slot.distZ
      );
      slot.group.visible = true;
      if (slot.smokeMesh) {
        slot.smokeMesh.lookAt(camPos);
      }
      if (slot.emberGlow) {
        (slot.emberGlow.material as THREE.MeshBasicMaterial).opacity =
          0.36 + 0.22 * Math.sin(t * 2.2 + slot.baseX * 0.1);
      }
    }

    // Monumental 3D Landmarks gliding smoothly along the horizon (-Z side), grounded on rock plinth
    const landmarkU = Math.max(-60, Math.min(280, 235 - b.localProgress * 280));
    for (const id of CONTINENT_ORDER) {
      const lm = this.landmarks.get(id);
      if (!lm) continue;
      const isCurrent = id === b.id;
      lm.visible = isCurrent;
      if (isCurrent) {
        const ts = track.sample(landmarkU, this.tmpSample);
        const hLen = Math.hypot(ts.tangent.x, ts.tangent.z) || 1;
        const rx = -ts.tangent.z / hLen;
        const rz = ts.tangent.x / hLen;
        const dist = Math.abs(CONTINENTS[id].config.landmarkZ) + 26;
        const groundY = Math.max(-24, ts.pos.y + this.terrainHeightAt(ts, -1, dist));
        lm.position.set(ts.pos.x - rx * dist, groundY - 2, ts.pos.z - rz * dist);
        lm.rotation.set(0, -ts.yaw, 0);
      }
    }

    // Exterior weather particles wrapping around camera, strictly excluded from curved interior hull
    let activeSnow = Math.floor(SNOW_COUNT * 0.6);
    let windBase = 10.5;
    let fallSpeed = 3.4;
    let pColor = 0xd6ccd0;
    let pSize = 0.16;
    let pOpacity = 0.64;

    switch (s.weather) {
      case "whiteout":
        activeSnow = SNOW_COUNT;
        windBase = 23;
        fallSpeed = 5.8;
        pOpacity = 0.85;
        pSize = 0.18;
        break;
      case "duststorm":
        activeSnow = Math.floor(SNOW_COUNT * 0.92);
        windBase = 26;
        fallSpeed = 1.6;
        pColor = 0xd6965c;
        pSize = 0.2;
        pOpacity = 0.72;
        break;
      case "icestorm":
        activeSnow = Math.floor(SNOW_COUNT * 0.95);
        windBase = 19;
        fallSpeed = 9.8;
        pColor = 0xc2dce8;
        pSize = 0.14;
        pOpacity = 0.8;
        break;
      case "aurora_storm":
        activeSnow = Math.floor(SNOW_COUNT * 0.48);
        windBase = 8.5;
        fallSpeed = 2.0;
        pColor = 0x8ef0d0;
        pSize = 0.19;
        pOpacity = 0.64;
        break;
      case "coldsnap":
        activeSnow = Math.floor(SNOW_COUNT * 0.36);
        windBase = 12;
        fallSpeed = 2.6;
        pColor = 0xd2e8f8;
        pOpacity = 0.56;
        break;
      case "clear":
        activeSnow = Math.floor(SNOW_COUNT * 0.22);
        windBase = 6.5;
        fallSpeed = 1.8;
        pOpacity = 0.38;
        break;
      default:
        break;
    }

    this.snow.geometry.setDrawRange(0, activeSnow);
    this.snowMat.color.setHex(pColor);
    this.snowMat.size = pSize;
    this.snowMat.opacity = pOpacity;

    const windSpeed = windBase + s.throttleCur * 15;
    const isWide = cameraMode === "fulltrain";
    const halfX = isWide ? 140 : 54;
    const halfZ = isWide ? 90 : 36;
    const maxY = isWide ? 48 : 26;
    const centerSnowX = isWide ? TRAIN_TOTAL_LEN * 0.5 : camPos.x;
    const centerSnowY = isWide ? 6 : camPos.y;
    const centerSnowZ = isWide ? 0 : camPos.z;

    for (let i = 0; i < activeSnow; i++) {
      const ix = i * 3;
      let sx = this.snowPositions[ix] - windSpeed * dt;
      let sy = this.snowPositions[ix + 1] - fallSpeed * dt;
      let sz = this.snowPositions[ix + 2];

      const dx = sx - centerSnowX;
      if (dx < -halfX) sx += halfX * 2;
      else if (dx > halfX) sx -= halfX * 2;
      const dy = sy - centerSnowY;
      if (dy < -24) sy += maxY + 24;
      else if (dy > maxY) sy -= maxY + 24;
      const dz = sz - centerSnowZ;
      if (dz < -halfZ) sz += halfZ * 2;
      else if (dz > halfZ) sz -= halfZ * 2;

      // Push outside curved train envelope
      if (sx > -4 && sx < TRAIN_TOTAL_LEN + 8) {
        const ts = track.sample(sx, this.tmpSample);
        const relY = sy - ts.pos.y;
        const distZ = Math.abs((sz - ts.pos.z) * ts.right.z + (sx - ts.pos.x) * ts.right.x);
        if (relY > 0.1 && relY < ROOF_Y + 1.2 && distZ < CAR_HALF_W + 0.5) {
          sz += distZ >= 0 ? CAR_HALF_W + 1.2 : -(CAR_HALF_W + 1.2);
        }
      }
      this.snowPositions[ix] = sx;
      this.snowPositions[ix + 1] = sy;
      this.snowPositions[ix + 2] = sz;
    }
    this.snow.geometry.attributes.position.needsUpdate = true;

    // Glowing apocalyptic rising ember/cinder particles
    this.emberMat.color.copy(this.emberTintColor);
    for (let i = 0; i < EMBER_COUNT; i++) {
      const ix = i * 3;
      let ex = this.emberPositions[ix] - (windSpeed * 0.65) * dt;
      let ey = this.emberPositions[ix + 1] + (1.8 + this.emberSeeds[ix + 1] * 3.8) * dt;
      let ez = this.emberPositions[ix + 2] + Math.sin(t * 1.4 + i) * 1.1 * dt;

      if (ex - centerSnowX < -halfX) ex += halfX * 2;
      else if (ex - centerSnowX > halfX) ex -= halfX * 2;
      if (ey - centerSnowY > maxY + 14) ey -= maxY + 42;
      else if (ey - centerSnowY < -28) ey += maxY + 42;
      if (ez - centerSnowZ < -halfZ) ez += halfZ * 2;
      else if (ez - centerSnowZ > halfZ) ez -= halfZ * 2;

      if (ex > -4 && ex < TRAIN_TOTAL_LEN + 8) {
        const ts = track.sample(ex, this.tmpSample);
        const relY = ey - ts.pos.y;
        const distZ = Math.abs((ez - ts.pos.z) * ts.right.z + (ex - ts.pos.x) * ts.right.x);
        if (relY > 0.1 && relY < ROOF_Y + 1.2 && distZ < CAR_HALF_W + 0.5) {
          ez += CAR_HALF_W + 1.4;
        }
      }
      this.emberPositions[ix] = ex;
      this.emberPositions[ix + 1] = ey;
      this.emberPositions[ix + 2] = ez;
    }
    this.embers.geometry.attributes.position.needsUpdate = true;

    void CAR_COUNT;
  }
}
