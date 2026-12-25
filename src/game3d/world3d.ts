import * as THREE from "three";
import { syncBiome3D, type BiomeId } from "../biomes";
import { loadColabBiomeProp } from "./colabRegistry";
import { CONTINENT_ORDER, CONTINENTS } from "./continents";
import type { TrackSample, TrackSpline } from "./trackSpline";
import {
  CAR_HALF_W,
  ROOF_Y,
  TRAIN_TOTAL_LEN,
  simToWorldX,
  type CameraMode,
  type SceneSnapshot,
} from "./types3d";

interface SceneryChunk {
  group: THREE.Group;
  baseX: number;
  biomeGroups: Record<BiomeId, THREE.Group>;
}

type ApocAssetId =
  | "apoc_ruined_skyscraper"
  | "apoc_broken_overpass"
  | "apoc_volcanic_crag"
  | "apoc_wrecked_ship";

interface MidRuinSlot {
  group: THREE.Group;
  baseX: number;
  side: -1 | 1;
  distZ: number;
  assetId: ApocAssetId | "crane" | "tower";
  scale: number;
  rotY: number;
  spindriftMesh?: THREE.Mesh;
  colabApplied: boolean;
}

interface PortalSlot {
  group: THREE.Group;
  phase: number;
  colabApplied: boolean;
}

const APOC_MID_ASSETS: readonly (ApocAssetId | "crane" | "tower")[] = [
  "apoc_ruined_skyscraper",
  "apoc_broken_overpass",
  "apoc_volcanic_crag",
  "apoc_wrecked_ship",
  "crane",
  "tower",
];

const SPAN_X = 480;
const CHUNK_COUNT = 20;
const CHUNK_SPACING = SPAN_X / CHUNK_COUNT;

const FAR_SNOW_COUNT = 1000;
const STREAK_COUNT = 700;
const SPINDRIFT_BILLBOARD_COUNT = 44;
const BOGIE_SNOW_COUNT = 450;

const RIBBON_SEGS = 180;
const RIBBON_U_MIN = -200;
const RIBBON_U_MAX = 320;
const TERRAIN_SEGS_U = 90;
const TERRAIN_SEGS_Z = 10;

const MID_SLOT_COUNT = 24;
const MID_SPAN_X = 520;
const FAR_RING_COUNT = 26;
const BRIDGE_PYLON_COUNT = 5;
const TUNNEL_ARCH_COUNT = 14;
const CATENARY_COUNT = 28;
const GANTRY_COUNT = 6;
const RETAINING_WALL_COUNT = 32;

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
      indices.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geo.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  return geo;
}

function createBoxRibbonGeometry(segs: number): THREE.BufferGeometry {
  const vCount = (segs + 1) * 4;
  const positions = new Float32Array(vCount * 3);
  const indices: number[] = [];
  for (let i = 0; i < segs; i++) {
    const o = i * 4;
    const n = (i + 1) * 4;
    indices.push(o + 0, n + 0, o + 1, o + 1, n + 0, n + 1);
    indices.push(o + 1, n + 1, o + 2, o + 2, n + 1, n + 2);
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
  const positions = new Float32Array(cols * rows * 3);
  const colors = new Float32Array(cols * rows * 3);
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

function makeSoftDiscTexture(inner: string, mid: string): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = 128;
  cv.height = 128;
  const ctx = cv.getContext("2d")!;
  const g = ctx.createRadialGradient(64, 64, 4, 64, 64, 62);
  g.addColorStop(0, inner);
  g.addColorStop(0.5, mid);
  g.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeProceduralFrozenRuin(assetId: ApocAssetId | "crane" | "tower"): THREE.Group {
  const g = new THREE.Group();
  const conc = new THREE.MeshStandardMaterial({ color: 0x333d48, roughness: 0.92, metalness: 0.08 });
  const steel = new THREE.MeshStandardMaterial({ color: 0x262f38, roughness: 0.68, metalness: 0.68 });
  const snow = new THREE.MeshStandardMaterial({ color: 0x9cb0c4, roughness: 0.92, metalness: 0.02 });
  const ice = new THREE.MeshStandardMaterial({ color: 0x5c84a4, roughness: 0.32, metalness: 0.14 });

  if (assetId === "apoc_ruined_skyscraper") {
    const m = new THREE.Mesh(new THREE.BoxGeometry(10, 34, 9), conc);
    m.position.y = 17;
    const cap = new THREE.Mesh(new THREE.BoxGeometry(10.4, 1.2, 9.4), snow);
    cap.position.y = 34.4;
    const top = new THREE.Mesh(new THREE.BoxGeometry(6, 9, 5), conc);
    top.position.set(-1.5, 38, 0.8);
    top.rotation.z = 0.06;
    g.add(m, cap, top);
  } else if (assetId === "apoc_broken_overpass") {
    const p1 = new THREE.Mesh(new THREE.BoxGeometry(2.6, 11, 5.2), conc);
    p1.position.set(-6, 5.5, 0);
    const deck = new THREE.Mesh(new THREE.BoxGeometry(18, 1.4, 7.6), conc);
    deck.position.set(1, 10.5, 0);
    deck.rotation.z = -0.22;
    const cap = new THREE.Mesh(new THREE.BoxGeometry(17.8, 0.5, 7.8), snow);
    cap.position.set(1, 11.4, 0);
    cap.rotation.z = -0.22;
    g.add(p1, deck, cap);
  } else if (assetId === "apoc_volcanic_crag") {
    const c = new THREE.Mesh(new THREE.ConeGeometry(11, 28, 7), conc);
    c.position.y = 14;
    const glacier = new THREE.Mesh(new THREE.ConeGeometry(5.5, 18, 5), ice);
    glacier.position.set(3.2, 9, 2.8);
    glacier.rotation.z = -0.2;
    g.add(c, glacier);
  } else if (assetId === "apoc_wrecked_ship") {
    const hull = new THREE.Mesh(new THREE.BoxGeometry(22, 6, 7), steel);
    hull.position.y = 3;
    hull.rotation.x = 0.24;
    const bridge = new THREE.Mesh(new THREE.BoxGeometry(5, 7, 5), conc);
    bridge.position.set(-7, 7.5, 0);
    bridge.rotation.x = 0.24;
    g.add(hull, bridge);
  } else if (assetId === "crane") {
    const mast = new THREE.Mesh(new THREE.BoxGeometry(2.2, 28, 2.2), steel);
    mast.position.y = 14;
    mast.rotation.z = 0.14;
    const boom = new THREE.Mesh(new THREE.BoxGeometry(24, 1.4, 1.5), steel);
    boom.position.set(9, 26, 0);
    boom.rotation.z = -0.22;
    const drift = new THREE.Mesh(new THREE.ConeGeometry(7, 4.5, 6), snow);
    drift.position.y = 2.0;
    g.add(mast, boom, drift);
  } else {
    // Snowed-in steel transmission tower
    const base = new THREE.Mesh(new THREE.CylinderGeometry(1.0, 4.2, 32, 4), steel);
    base.position.y = 16;
    base.rotation.y = Math.PI * 0.25;
    base.rotation.z = -0.09;
    const arm1 = new THREE.Mesh(new THREE.BoxGeometry(14, 0.9, 0.9), steel);
    arm1.position.set(0.9, 23, 0);
    arm1.rotation.z = -0.09;
    const arm2 = new THREE.Mesh(new THREE.BoxGeometry(10, 0.8, 0.8), steel);
    arm2.position.set(1.4, 28, 0);
    arm2.rotation.z = -0.09;
    const drift = new THREE.Mesh(new THREE.ConeGeometry(6.5, 4.2, 6), snow);
    drift.position.y = 1.8;
    g.add(base, arm1, arm2, drift);
  }
  return g;
}

function makeProceduralBridgePylon(): THREE.Group {
  const g = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0x333e4a, roughness: 0.64, metalness: 0.70 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x1b232c, roughness: 0.60, metalness: 0.74 });
  const beacon = new THREE.MeshBasicMaterial({ color: 0xffc668 });
  for (const sz of [-7.6, 7.6]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(3.2, 34, 2.4), steel);
    leg.position.set(0, 16, sz);
    const tip = new THREE.Mesh(new THREE.SphereGeometry(0.46, 8, 8), beacon);
    tip.position.set(0, 35.5, sz);
    g.add(leg, tip);
  }
  for (const by of [16.8, 25.5, 31.8]) {
    const beam = new THREE.Mesh(new THREE.BoxGeometry(2.6, 2.0, 16.5), dark);
    beam.position.set(0, by, 0);
    g.add(beam);
  }
  const footing = new THREE.Mesh(
    new THREE.BoxGeometry(5.8, 68, 20.5),
    new THREE.MeshStandardMaterial({ color: 0x202933, roughness: 0.88, metalness: 0.40 })
  );
  footing.position.set(0, -35.2, 0);
  g.add(footing);
  return g;
}

function makeProceduralTunnelArch(): THREE.Group {
  const g = new THREE.Group();
  const conc = new THREE.MeshStandardMaterial({ color: 0x29323c, roughness: 0.92, metalness: 0.08 });
  const snow = new THREE.MeshStandardMaterial({ color: 0x9cb0c4, roughness: 0.92, metalness: 0.02 });
  const lamp = new THREE.MeshBasicMaterial({ color: 0xffb84d });
  for (const sz of [-7.4, 7.4]) {
    const wall = new THREE.Mesh(new THREE.BoxGeometry(12.8, 10.2, 2.2), conc);
    wall.position.set(0, 4.5, sz);
    const bulb = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.35, 0.3), lamp);
    bulb.position.set(0, 7.6, sz > 0 ? sz - 1.2 : sz + 1.2);
    g.add(wall, bulb);
  }
  const roof = new THREE.Mesh(new THREE.BoxGeometry(12.8, 1.9, 17.2), conc);
  roof.position.set(0, 11.9, 0);
  const crust = new THREE.Mesh(new THREE.BoxGeometry(12.9, 0.75, 17.6), snow);
  crust.position.set(0, 13.1, 0);
  const pierBase = new THREE.Mesh(
    new THREE.BoxGeometry(13.2, 68, 18.8),
    new THREE.MeshStandardMaterial({ color: 0x1f2832, roughness: 0.90, metalness: 0.25 })
  );
  pierBase.position.set(0, -35.2, 0);
  g.add(roof, crust, pierBase);
  return g;
}

function makeSignalGantry(): THREE.Group {
  const g = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0x2a3440, roughness: 0.56, metalness: 0.78 });
  const snow = new THREE.MeshStandardMaterial({ color: 0xa2b6ca, roughness: 0.92 });
  const lamp = new THREE.MeshBasicMaterial({ color: 0xffbe5c });
  const lampCool = new THREE.MeshBasicMaterial({ color: 0x9ed4ea });
  for (const sz of [-6.0, 6.0]) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.42, 12.6, 0.42), steel);
    post.position.set(0, 5.5, sz);
    g.add(post);
  }
  const beam = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.78, 12.8), steel);
  beam.position.set(0, 11.6, 0);
  const frost = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.24, 13.0), snow);
  frost.position.set(0, 12.12, 0);
  g.add(beam, frost);
  for (const [lx, mat] of [[-1.6, lamp], [1.6, lampCool]] as const) {
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.86, 0.48), steel);
    box.position.set(-0.36, 11.0, lx);
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.18, 6, 6), mat);
    bulb.position.set(-0.62, 11.0, lx);
    g.add(box, bulb);
  }
  return g;
}

function makeCatenaryPylon(): THREE.Group {
  const g = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0x2d3844, roughness: 0.58, metalness: 0.76 });
  const snow = new THREE.MeshStandardMaterial({ color: 0xa6bacd, roughness: 0.92 });
  const mast = new THREE.Mesh(new THREE.BoxGeometry(0.32, 11.8, 0.34), steel);
  mast.position.set(0, 5.0, 0);
  const arm = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.22, 3.2), steel);
  arm.position.set(0, 10.65, -1.55);
  const cap = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.14, 3.2), snow);
  cap.position.set(0, 10.82, -1.55);
  const base = new THREE.Mesh(new THREE.BoxGeometry(0.95, 1.3, 0.95), snow);
  base.position.set(0, -0.4, 0);
  g.add(mast, arm, cap, base);
  return g;
}

function makeFogCylinderShader(opacity: number, isMid: boolean): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    side: THREE.BackSide,
    transparent: true,
    depthWrite: false,
    uniforms: {
      uMap: { value: null },
      uHasMap: { value: 0 },
      uOffsetX: { value: 0 },
      uRepeatX: { value: isMid ? 4.0 : 3.0 },
      uFogColor: { value: new THREE.Color(0x465a6e) },
      uFogMix: { value: isMid ? 0.52 : 0.62 },
      uOpacity: { value: opacity },
      uIsMid: { value: isMid ? 1.0 : 0.0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D uMap;
      uniform float uHasMap;
      uniform float uOffsetX;
      uniform float uRepeatX;
      uniform vec3 uFogColor;
      uniform float uFogMix;
      uniform float uOpacity;
      uniform float uIsMid;
      varying vec2 vUv;
      void main() {
        if (uHasMap < 0.5) discard;
        vec2 suv = vec2(fract(vUv.x * uRepeatX + uOffsetX), vUv.y);
        vec4 tex = texture2D(uMap, suv);
        // Smooth top & bottom vertical fade so zero flat-ground or horizon seams ever show
        float bottomFade = smoothstep(0.0, 0.22, vUv.y);
        float topFade = 1.0 - smoothstep(0.72, 1.0, vUv.y);
        float mask = uIsMid > 0.5 ? tex.a : 1.0;
        float alpha = mask * bottomFade * topFade * uOpacity;
        if (alpha < 0.015) discard;
        // Desaturate slightly toward Snowpiercer steel-blue whiteout mist
        float lum = dot(tex.rgb, vec3(0.299, 0.587, 0.114));
        vec3 cold = mix(tex.rgb, vec3(lum) * vec3(0.84, 0.94, 1.05), 0.35);
        vec3 col = mix(cold, uFogColor, clamp(uFogMix + (1.0 - vUv.y) * 0.22, 0.0, 0.94));
        gl_FragColor = vec4(col, alpha);
      }
    `,
  });
}

export class World3D {
  readonly group = new THREE.Group();
  private skyGroup = new THREE.Group();
  private skyMat: THREE.ShaderMaterial;
  private fog: THREE.FogExp2;
  private groundBaseColor = new THREE.Color(0x889cb0);
  private fogColorVec = new THREE.Color(0x465a6e);

  private farCylMat: THREE.ShaderMaterial;
  private farCyl: THREE.Mesh;
  private midCylMat: THREE.ShaderMaterial;
  private midCyl: THREE.Mesh;
  private farTexCache = new Map<BiomeId, THREE.Texture>();
  private lastFarBiome: BiomeId | null = null;

  private auroraGroup = new THREE.Group();
  private auroraMeshes: THREE.Mesh[] = [];
  private stars: THREE.Points;
  private moon: THREE.Mesh;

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

  // High-speed foreground parallax trackside elements
  private catenaryPylons: THREE.Group[] = [];
  private signalGantries: THREE.Group[] = [];
  private retainingWalls: THREE.InstancedMesh;

  // Dynamic sculpted 3D terrain ribbons + polar chasm abyss
  private terrainLeft: THREE.Mesh;
  private terrainRight: THREE.Mesh;
  private abyssMesh: THREE.Mesh;

  // Multi-layer scenery
  private chunks: SceneryChunk[] = [];
  private midRuins: MidRuinSlot[] = [];
  private farRingGroup = new THREE.Group();
  private landmarks = new Map<BiomeId, THREE.Group>();
  private colabGltfAttached = new Set<string>();

  // 4-Layer relentless Snowpiercer blizzard system
  private farSnow: THREE.Points;
  private farSnowMat: THREE.PointsMaterial;
  private farSnowPos: Float32Array;
  private farSnowSeeds: Float32Array;

  private snowStreaks: THREE.LineSegments;
  private snowStreakMat: THREE.LineBasicMaterial;
  private streakPos: Float32Array;
  private streakSeeds: Float32Array;

  private spindriftBillboards: THREE.Mesh[] = [];
  private spindriftSeeds: Float32Array;

  private bogieSnow: THREE.Points;
  private bogieSnowMat: THREE.PointsMaterial;
  private bogieSnowPos: Float32Array;
  private bogieSnowSeeds: Float32Array;

  // Outside-view & window-visible dynamic turbulence VFX (zero extra lights)
  private turbGroup = new THREE.Group();
  private turbBoulders: Array<{ mesh: THREE.Mesh; phase: number; ratio: number; side: -1 | 1; size: number; speed: number; spin: THREE.Vector3 }> = [];
  private turbBoulderMat: THREE.MeshStandardMaterial;
  private turbPlumes: Array<{ mesh: THREE.Mesh; phase: number; ratio: number; side: -1 | 1; speed: number; baseScale: number }> = [];
  private turbPlumeMat: THREE.MeshBasicMaterial;

  private scene: THREE.Scene;
  private tmpMat = new THREE.Matrix4();
  private tmpPos = new THREE.Vector3();
  private tmpScale = new THREE.Vector3(1, 1, 1);
  private tmpQuat = new THREE.Quaternion();
  private tmpColor = new THREE.Color();
  private tmpColorRock = new THREE.Color(0x222c38);
  private tmpColorIce = new THREE.Color(0x6b92b2);
  private tmpColorSnow = new THREE.Color(0xb8c8d8);
  private tmpYawQuat = new THREE.Quaternion();
  private upAxis = new THREE.Vector3(0, 1, 0);
  private spindriftTex: THREE.CanvasTexture;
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

  constructor(scene: THREE.Scene) {
    this.scene = scene;
    this.fog = new THREE.FogExp2(0x465a6e, 0.0092);
    scene.fog = this.fog;

    this.spindriftTex = makeSoftDiscTexture("rgba(210,226,240,0.52)", "rgba(148,172,194,0.22)");

    this.skyGroup.position.set(TRAIN_TOTAL_LEN * 0.5, 0, 0);
    this.group.add(this.skyGroup);

    // 1. Snowpiercer Heavy Overcast Polar Twilight Sky Dome (#0d1722 -> #2c3e50 -> #6c8094)
    this.skyMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uTop: { value: new THREE.Color(0x0d1722) },
        uMid: { value: new THREE.Color(0x2c3e50) },
        uHorizon: { value: new THREE.Color(0x6c8094) },
        uSunShaft: { value: new THREE.Color(0xa6bed4) },
        uTime: { value: 0 },
        uAurora: { value: 0.1 },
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
        uniform vec3 uSunShaft;
        uniform float uTime;
        uniform float uAurora;
        varying vec3 vDir;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
        }
        float vnoise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          vec2 u = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
            mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
            u.y
          );
        }
        float fbm(vec2 p) {
          float v = 0.0;
          float a = 0.5;
          for (int i = 0; i < 4; i++) {
            v += a * vnoise(p);
            p *= 2.05;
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

          // Low-hanging oppressive overcast storm clouds
          vec2 uv = vec2(atan(vDir.z, vDir.x) * 1.5 + uTime * 0.015, hc * 5.6 - uTime * 0.005);
          float c1 = fbm(uv * 2.0);
          float c2 = fbm(uv * 4.3 + vec2(2.4, -uTime * 0.009));
          float cloud = smoothstep(0.32, 0.78, c1 * 0.62 + c2 * 0.38);
          float cloudBand = smoothstep(0.0, 0.14, hc) * (1.0 - smoothstep(0.72, 0.98, hc));
          col = mix(col, mix(uTop * 1.15, uHorizon * 0.72, 1.0 - hc), cloud * cloudBand * 0.76);

          // Thin pale shaft of frozen sunlight breaking weakly through overcast
          float sunDir = max(0.0, dot(normalize(vec2(vDir.x, vDir.z)), normalize(vec2(0.55, -0.82))));
          float shaft = pow(sunDir, 18.0) * smoothstep(0.02, 0.26, hc) * (1.0 - smoothstep(0.28, 0.68, hc));
          col += uSunShaft * shaft * (0.34 * (1.0 - uAurora * 0.6));

          // Eerie polar aurora glow band when active
          float aur = smoothstep(0.08, 0.36, hc) * (1.0 - smoothstep(0.45, 0.76, hc));
          col += vec3(0.14, 0.68, 0.56) * aur * uAurora * (0.28 * (0.5 + 0.5 * c1));

          // Soft whiteout horizon haze blend
          float horMist = exp(-abs(h) * 11.0);
          col = mix(col, uHorizon, horMist * 0.55);

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    const sky = new THREE.Mesh(new THREE.SphereGeometry(560, 28, 18), this.skyMat);
    this.skyGroup.add(sky);

    // 2. Seamless Fog-Swallowed Horizon Panorama Cylinders
    const farGeo = new THREE.CylinderGeometry(385, 385, 190, 40, 1, true);
    this.farCylMat = makeFogCylinderShader(0.92, false);
    this.farCyl = new THREE.Mesh(farGeo, this.farCylMat);
    this.farCyl.position.y = 38;
    this.skyGroup.add(this.farCyl);

    const midGeo = new THREE.CylinderGeometry(230, 230, 108, 40, 1, true);
    this.midCylMat = makeFogCylinderShader(0.84, true);
    this.midCyl = new THREE.Mesh(midGeo, this.midCylMat);
    this.midCyl.position.y = 14;
    this.skyGroup.add(this.midCyl);
    this.preloadFarTextures();

    // 3. Faint stars & pale frost-veiled moon
    const starPos = new Float32Array(320 * 3);
    for (let i = 0; i < 320; i++) {
      const th = seeded(i * 3) * Math.PI * 2;
      const phi = seeded(i * 3 + 1) * Math.PI * 0.42 + 0.14;
      const r = 490;
      starPos[i * 3] = Math.cos(th) * Math.cos(phi) * r;
      starPos[i * 3 + 1] = Math.sin(phi) * r;
      starPos[i * 3 + 2] = Math.sin(th) * Math.cos(phi) * r;
    }
    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
    this.stars = new THREE.Points(
      starGeo,
      new THREE.PointsMaterial({ color: 0xdce8f4, size: 1.4, sizeAttenuation: false, transparent: true, opacity: 0.42 })
    );
    this.skyGroup.add(this.stars);

    this.moon = new THREE.Mesh(
      new THREE.SphereGeometry(15, 18, 14),
      new THREE.MeshBasicMaterial({ color: 0xc8d9ea, fog: false, transparent: true, opacity: 0.72 })
    );
    this.moon.position.set(220, 148, -260);
    this.skyGroup.add(this.moon);

    // Eerie green-teal aurora ribbons (polar / aurora_storm)
    const auroraGeo = new THREE.PlaneGeometry(320, 66, 24, 2);
    for (let i = 0; i < 3; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: i === 0 ? 0x24d69e : i === 1 ? 0x1ea896 : 0x4ca6c8,
        transparent: true,
        opacity: 0.20,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        fog: false,
      });
      const m = new THREE.Mesh(auroraGeo, mat);
      m.position.set((i - 1) * 72, 84 + i * 12, -165 - i * 28);
      m.rotation.y = (i - 1) * 0.22;
      this.auroraMeshes.push(m);
      this.auroraGroup.add(m);
    }
    this.skyGroup.add(this.auroraGroup);

    // 4. Sculpted Sub-Zero Terrain Ribbons & Frozen Polar Abyss
    const terrainMat = new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.90,
      metalness: 0.08,
      flatShading: true,
    });
    this.terrainLeft = new THREE.Mesh(createTerrainRibbonGeometry(), terrainMat);
    this.terrainRight = new THREE.Mesh(createTerrainRibbonGeometry(), terrainMat);
    this.terrainLeft.frustumCulled = false;
    this.terrainRight.frustumCulled = false;
    this.group.add(this.terrainLeft, this.terrainRight);

    this.abyssMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1100, 900),
      new THREE.MeshBasicMaterial({ color: 0x162433 })
    );
    this.abyssMesh.rotation.x = -Math.PI / 2;
    this.abyssMesh.position.set(TRAIN_TOTAL_LEN * 0.5, -62, 0);
    this.group.add(this.abyssMesh);

    // 5. Dynamic Curved/Pitched/Banked Steel Rails, Ballast & Towering Viaduct Girders
    const railMat = new THREE.MeshStandardMaterial({ color: 0x768899, roughness: 0.30, metalness: 0.88 });
    const ballastMat = new THREE.MeshStandardMaterial({ color: 0x26303b, roughness: 0.95, metalness: 0.08 });
    const girderMat = new THREE.MeshStandardMaterial({ color: 0x2e3945, roughness: 0.62, metalness: 0.72 });

    this.ballastMesh = new THREE.Mesh(createRibbonStripGeometry(RIBBON_SEGS), ballastMat);
    this.railLeftMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), railMat);
    this.railRightMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), railMat);
    this.girderLeftMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), girderMat);
    this.girderRightMesh = new THREE.Mesh(createBoxRibbonGeometry(RIBBON_SEGS), girderMat);
    for (const m of [this.ballastMesh, this.railLeftMesh, this.railRightMesh, this.girderLeftMesh, this.girderRightMesh]) {
      m.frustumCulled = false;
      this.group.add(m);
    }

    this.sleepers = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.36, 0.14, 4.9),
      new THREE.MeshStandardMaterial({ color: 0x1f252c, roughness: 0.92 }),
      this.sleeperCount
    );
    this.sleepers.frustumCulled = false;
    this.group.add(this.sleepers);

    this.piers = new THREE.InstancedMesh(
      new THREE.BoxGeometry(2.8, 66, 8.6),
      new THREE.MeshStandardMaterial({ color: 0x28323e, roughness: 0.76, metalness: 0.45 }),
      this.pierCount
    );
    this.piers.frustumCulled = false;
    this.group.add(this.piers);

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

    // 6. High-Speed Foreground Parallax Elements (catenary pylons, signal gantries, ice embankments/retaining walls)
    for (let i = 0; i < CATENARY_COUNT; i++) {
      const p = makeCatenaryPylon();
      this.group.add(p);
      this.catenaryPylons.push(p);
    }
    for (let i = 0; i < GANTRY_COUNT; i++) {
      const g = makeSignalGantry();
      this.group.add(g);
      this.signalGantries.push(g);
    }
    this.retainingWalls = new THREE.InstancedMesh(
      new THREE.BoxGeometry(11.5, 4.8, 1.8),
      new THREE.MeshStandardMaterial({ color: 0x3b4856, roughness: 0.90, metalness: 0.14 }),
      RETAINING_WALL_COUNT
    );
    this.retainingWalls.frustumCulled = false;
    this.group.add(this.retainingWalls);

    // 7. Build multi-layer scenery
    this.buildChunks();
    this.buildMidRuins();
    this.buildFarRing();
    this.buildLandmarks();
    this.tryAttachColabLandmarks();
    this.tryAttachColabApocAssets();

    // 8. 4-Layer Relentless Snowpiercer Blizzard System
    // Layer 1: Fine distant snow veil
    this.farSnowPos = new Float32Array(FAR_SNOW_COUNT * 3);
    this.farSnowSeeds = new Float32Array(FAR_SNOW_COUNT * 3);
    for (let i = 0; i < FAR_SNOW_COUNT; i++) {
      this.farSnowSeeds[i * 3] = seeded(i * 11 + 1);
      this.farSnowSeeds[i * 3 + 1] = seeded(i * 11 + 2);
      this.farSnowSeeds[i * 3 + 2] = seeded(i * 11 + 3);
      this.farSnowPos[i * 3] = (this.farSnowSeeds[i * 3] - 0.5) * 180 + TRAIN_TOTAL_LEN * 0.5;
      this.farSnowPos[i * 3 + 1] = this.farSnowSeeds[i * 3 + 1] * 42 - 4;
      this.farSnowPos[i * 3 + 2] = (this.farSnowSeeds[i * 3 + 2] - 0.5) * 120;
    }
    const farSnowGeo = new THREE.BufferGeometry();
    farSnowGeo.setAttribute("position", new THREE.BufferAttribute(this.farSnowPos, 3));
    this.farSnowMat = new THREE.PointsMaterial({ color: 0xdce8f2, size: 0.16, transparent: true, opacity: 0.62, depthWrite: false });
    this.farSnow = new THREE.Points(farSnowGeo, this.farSnowMat);
    this.farSnow.frustumCulled = false;
    this.group.add(this.farSnow);

    // Layer 2: Fast horizontal wind-whipped snow streaks (LineSegments)
    this.streakPos = new Float32Array(STREAK_COUNT * 2 * 3);
    this.streakSeeds = new Float32Array(STREAK_COUNT * 3);
    for (let i = 0; i < STREAK_COUNT; i++) {
      this.streakSeeds[i * 3] = seeded(i * 13 + 7);
      this.streakSeeds[i * 3 + 1] = seeded(i * 13 + 11);
      this.streakSeeds[i * 3 + 2] = seeded(i * 13 + 17);
      const sx = (this.streakSeeds[i * 3] - 0.5) * 160 + TRAIN_TOTAL_LEN * 0.5;
      const sy = this.streakSeeds[i * 3 + 1] * 30 - 1;
      const sz = (this.streakSeeds[i * 3 + 2] - 0.5) * 90;
      const o = i * 6;
      this.streakPos[o] = sx;
      this.streakPos[o + 1] = sy;
      this.streakPos[o + 2] = sz;
      this.streakPos[o + 3] = sx - 2.4;
      this.streakPos[o + 4] = sy - 0.18;
      this.streakPos[o + 5] = sz;
    }
    const streakGeo = new THREE.BufferGeometry();
    streakGeo.setAttribute("position", new THREE.BufferAttribute(this.streakPos, 3));
    this.snowStreakMat = new THREE.LineBasicMaterial({ color: 0xe6f0f8, transparent: true, opacity: 0.44, depthWrite: false });
    this.snowStreaks = new THREE.LineSegments(streakGeo, this.snowStreakMat);
    this.snowStreaks.frustumCulled = false;
    this.group.add(this.snowStreaks);

    // Layer 3: Blurred foreground spindrift snow-sheets whipping close past camera
    this.spindriftSeeds = new Float32Array(SPINDRIFT_BILLBOARD_COUNT * 3);
    const spinGeo = new THREE.PlaneGeometry(14, 5.2);
    for (let i = 0; i < SPINDRIFT_BILLBOARD_COUNT; i++) {
      this.spindriftSeeds[i * 3] = seeded(i * 23 + 1);
      this.spindriftSeeds[i * 3 + 1] = seeded(i * 23 + 2);
      this.spindriftSeeds[i * 3 + 2] = seeded(i * 23 + 3);
      const mat = new THREE.MeshBasicMaterial({
        map: this.spindriftTex,
        transparent: true,
        opacity: 0.24,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
      const m = new THREE.Mesh(spinGeo, mat);
      m.position.set(
        (this.spindriftSeeds[i * 3] - 0.5) * 180 + TRAIN_TOTAL_LEN * 0.5,
        this.spindriftSeeds[i * 3 + 1] * 22 + 0.5,
        (i % 2 === 0 ? 1 : -1) * (6.2 + this.spindriftSeeds[i * 3 + 2] * 38)
      );
      this.group.add(m);
      this.spindriftBillboards.push(m);
    }

    // Layer 4: Low swirling undercarriage & bogie spindrift kicked up along plow & rails
    this.bogieSnowPos = new Float32Array(BOGIE_SNOW_COUNT * 3);
    this.bogieSnowSeeds = new Float32Array(BOGIE_SNOW_COUNT * 3);
    for (let i = 0; i < BOGIE_SNOW_COUNT; i++) {
      this.bogieSnowSeeds[i * 3] = seeded(i * 29 + 3);
      this.bogieSnowSeeds[i * 3 + 1] = seeded(i * 29 + 5);
      this.bogieSnowSeeds[i * 3 + 2] = seeded(i * 29 + 7);
    }
    const bogieGeo = new THREE.BufferGeometry();
    bogieGeo.setAttribute("position", new THREE.BufferAttribute(this.bogieSnowPos, 3));
    this.bogieSnowMat = new THREE.PointsMaterial({ color: 0xe6eff6, size: 0.44, transparent: true, opacity: 0.42, depthWrite: false });
    this.bogieSnow = new THREE.Points(bogieGeo, this.bogieSnowMat);
    this.bogieSnow.frustumCulled = false;
    this.group.add(this.bogieSnow);

    // 9. Cause-specific outside & window-visible turbulence VFX pool (avalanche boulders, icefall, seismic plumes, gust sheets, ballast debris)
    this.turbBoulderMat = new THREE.MeshStandardMaterial({
      color: 0xc2d5e6,
      roughness: 0.78,
      metalness: 0.10,
      flatShading: true,
    });
    const boulderGeo = new THREE.IcosahedronGeometry(0.66, 0);
    for (let i = 0; i < 36; i++) {
      const m = new THREE.Mesh(boulderGeo, this.turbBoulderMat);
      m.frustumCulled = false;
      this.turbGroup.add(m);
      this.turbBoulders.push({
        mesh: m,
        phase: seeded(i * 37 + 1),
        ratio: seeded(i * 37 + 5),
        side: i % 2 === 0 ? 1 : -1,
        size: 0.45 + seeded(i * 37 + 9) * 1.15,
        speed: 0.65 + seeded(i * 37 + 13) * 0.85,
        spin: new THREE.Vector3(
          1.2 + seeded(i * 19 + 1) * 2.8,
          1.0 + seeded(i * 19 + 3) * 2.4,
          0.9 + seeded(i * 19 + 7) * 2.2
        ),
      });
    }
    this.turbPlumeMat = new THREE.MeshBasicMaterial({
      map: this.spindriftTex,
      color: 0xdce8f4,
      transparent: true,
      opacity: 0.44,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const plumeGeo = new THREE.PlaneGeometry(11.5, 5.4);
    for (let i = 0; i < 20; i++) {
      const m = new THREE.Mesh(plumeGeo, this.turbPlumeMat);
      m.frustumCulled = false;
      this.turbGroup.add(m);
      this.turbPlumes.push({
        mesh: m,
        phase: seeded(i * 41 + 2),
        ratio: seeded(i * 41 + 6),
        side: i % 2 === 0 ? 1 : -1,
        speed: 0.55 + seeded(i * 41 + 11) * 0.72,
        baseScale: 0.78 + seeded(i * 41 + 17) * 0.95,
      });
    }
    this.turbGroup.visible = false;
    this.group.add(this.turbGroup);
  }

  private preloadFarTextures(): void {
    const loader = new THREE.TextureLoader();
    for (const id of CONTINENT_ORDER) {
      loader.load(
        `./assets/biomes/${id}-far.png`,
        (tex) => {
          tex.wrapS = THREE.RepeatWrapping;
          tex.colorSpace = THREE.SRGBColorSpace;
          this.farTexCache.set(id, tex);
          if (this.lastFarBiome === id || !this.farCylMat.uniforms.uMap.value) {
            this.farCylMat.uniforms.uMap.value = tex;
            this.farCylMat.uniforms.uHasMap.value = 1;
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
        tex.colorSpace = THREE.SRGBColorSpace;
        this.midCylMat.uniforms.uMap.value = tex;
        this.midCylMat.uniforms.uHasMap.value = 1;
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
      const distZ = 34 + seeded(i * 19 + 3) * 68;
      const scale =
        assetId === "apoc_ruined_skyscraper"
          ? 0.95 + seeded(i * 7) * 0.65
          : assetId === "apoc_volcanic_crag"
          ? 1.05 + seeded(i * 11) * 0.72
          : 0.95 + seeded(i * 13) * 0.45;
      const rotY = seeded(i * 23) * Math.PI * 2;
      const group = new THREE.Group();
      const mesh = makeProceduralFrozenRuin(assetId);
      mesh.scale.setScalar(scale);
      mesh.rotation.y = rotY;
      group.add(mesh);

      // Blowing spindrift veil skimming across the buried base of each ruin
      const spindriftMesh = new THREE.Mesh(
        new THREE.PlaneGeometry(38, 13),
        new THREE.MeshBasicMaterial({
          map: this.spindriftTex,
          transparent: true,
          opacity: 0.34,
          depthWrite: false,
          side: THREE.DoubleSide,
        })
      );
      spindriftMesh.position.set(0, 6.0, 0);
      group.add(spindriftMesh);

      this.group.add(group);
      this.midRuins.push({
        group,
        baseX: (i / MID_SLOT_COUNT) * MID_SPAN_X - 100,
        side,
        distZ,
        assetId,
        scale,
        rotY,
        spindriftMesh,
        colabApplied: false,
      });
    }
  }

  private buildFarRing(): void {
    const peakMat = new THREE.MeshStandardMaterial({ color: 0x3b4d5f, roughness: 0.95, metalness: 0.06, flatShading: true });
    const spireMat = new THREE.MeshStandardMaterial({ color: 0x2f3e4d, roughness: 0.90, metalness: 0.18 });
    for (let i = 0; i < FAR_RING_COUNT; i++) {
      const angle = (i / FAR_RING_COUNT) * Math.PI * 2;
      const dist = 148 + seeded(i * 31) * 62;
      const h = 52 + seeded(i * 17) * 78;
      const isCity = i % 3 === 0;
      const geo = isCity
        ? new THREE.BoxGeometry(14 + seeded(i * 5) * 14, h, 14 + seeded(i * 9) * 12)
        : new THREE.ConeGeometry(30 + seeded(i * 13) * 26, h, 6);
      const mesh = new THREE.Mesh(geo, isCity ? spireMat : peakMat);
      mesh.position.set(Math.cos(angle) * dist, h * 0.34 - 16, Math.sin(angle) * dist);
      mesh.rotation.y = seeded(i * 7) * Math.PI;
      if (isCity) mesh.rotation.z = (seeded(i * 11) - 0.5) * 0.10;
      this.farRingGroup.add(mesh);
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
      mesh.position.y = Number.isFinite(box.min.y) ? -box.min.y : 0;
      const plinth = new THREE.Mesh(
        new THREE.CylinderGeometry(30, 50, 72, 11),
        new THREE.MeshStandardMaterial({ color: 0x3b4d5e, roughness: 0.94, flatShading: true })
      );
      plinth.position.y = -36;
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
          new THREE.CylinderGeometry(30, 50, 72, 11),
          new THREE.MeshStandardMaterial({ color: 0x3b4d5e, roughness: 0.94, flatShading: true })
        );
        plinth.position.y = -36;
        wrapper.clear();
        wrapper.add(plinth, clone);
      });
    }
  }

  private tryAttachColabApocAssets(): void {
    const ids: string[] = ["apoc_ruined_skyscraper", "apoc_broken_overpass", "apoc_volcanic_crag", "apoc_wrecked_ship", "apoc_bridge_pylon", "apoc_tunnel_arch"];
    for (const assetId of ids) {
      void loadColabBiomeProp(assetId).then((gltf) => {
        if (!gltf) return;
        if (assetId === "apoc_bridge_pylon") {
          for (const slot of this.bridgePylons) {
            if (slot.colabApplied) continue;
            slot.colabApplied = true;
            slot.group.clear();
            const pylon = gltf.scene.clone(true);
            const footing = new THREE.Mesh(
              new THREE.BoxGeometry(5.8, 68, 20.5),
              new THREE.MeshStandardMaterial({ color: 0x202933, roughness: 0.88, metalness: 0.40 })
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
              new THREE.BoxGeometry(13.2, 68, 18.8),
              new THREE.MeshStandardMaterial({ color: 0x1f2832, roughness: 0.90, metalness: 0.25 })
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
          const keep = slot.spindriftMesh ? [slot.spindriftMesh] : [];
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
      Math.sin(s.worldS * 0.038 + side * 1.4 + absZ * 0.045) * 9.0 +
      Math.cos(s.worldS * 0.085 - absZ * 0.072) * 4.6 +
      Math.sin(s.worldS * 0.017 + side * 2.1) * 12.0;

    const chasmH = -58 + ridgeNoise * 0.55 * tZ;
    const sideMatch = s.cliffSide * side;
    const cliffFactor = Math.max(0, sideMatch);
    const valleyFactor = Math.max(0, -sideMatch);
    const cliffH = Math.pow(tZ, 0.72) * s.cliffHeight * (0.65 + 0.55 * (0.5 + 0.5 * Math.sin(s.worldS * 0.029)));
    const valleyH = -Math.pow(tZ, 0.65) * s.valleyDepth;

    const normalH =
      -1.05 +
      cliffFactor * cliffH +
      valleyFactor * valleyH +
      Math.pow(tZ, 0.85) * ridgeNoise * 1.4 +
      (Math.abs(sideMatch) < 0.2 ? Math.pow(tZ, 1.25) * 16.0 : 0);

    const edgeDrop = Math.min(1, Math.max(0, (absZ - 5.0) / 18.0));
    return THREE.MathUtils.lerp(normalH, chasmH, wBridge * Math.pow(edgeDrop, 0.55));
  }

  private updateRibbons(track: TrackSpline): void {
    const ballPos = (this.ballastMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const rlPos = (this.railLeftMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const rrPos = (this.railRightMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const glPos = (this.girderLeftMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const grPos = (this.girderRightMesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;

    const writeBoxRing = (arr: Float32Array, idx: number, s: TrackSample, zCenter: number, halfW: number, yTop: number, yBot: number) => {
      const o = idx * 12;
      const zl = zCenter - halfW;
      const zr = zCenter + halfW;
      arr[o + 0] = s.pos.x + s.right.x * zl + s.up.x * yTop;
      arr[o + 1] = s.pos.y + s.right.y * zl + s.up.y * yTop;
      arr[o + 2] = s.pos.z + s.right.z * zl + s.up.z * yTop;
      arr[o + 3] = s.pos.x + s.right.x * zr + s.up.x * yTop;
      arr[o + 4] = s.pos.y + s.right.y * zr + s.up.y * yTop;
      arr[o + 5] = s.pos.z + s.right.z * zr + s.up.z * yTop;
      arr[o + 6] = s.pos.x + s.right.x * zr + s.up.x * yBot;
      arr[o + 7] = s.pos.y + s.right.y * zr + s.up.y * yBot;
      arr[o + 8] = s.pos.z + s.right.z * zr + s.up.z * yBot;
      arr[o + 9] = s.pos.x + s.right.x * zl + s.up.x * yBot;
      arr[o + 10] = s.pos.y + s.right.y * zl + s.up.y * yBot;
      arr[o + 11] = s.pos.z + s.right.z * zl + s.up.z * yBot;
    };

    for (let i = 0; i <= RIBBON_SEGS; i++) {
      const u = RIBBON_U_MIN + ((RIBBON_U_MAX - RIBBON_U_MIN) * i) / RIBBON_SEGS;
      const s = track.sample(u, this.tmpSample);
      const wBridge = Math.max(s.bridgeW, s.trestleW);
      const bHalfW = THREE.MathUtils.lerp(4.6, 3.85, wBridge);
      const bY = -0.92;
      const bo = i * 6;
      ballPos[bo + 0] = s.pos.x - s.right.x * bHalfW + s.up.x * bY;
      ballPos[bo + 1] = s.pos.y - s.right.y * bHalfW + s.up.y * bY;
      ballPos[bo + 2] = s.pos.z - s.right.z * bHalfW + s.up.z * bY;
      ballPos[bo + 3] = s.pos.x + s.right.x * bHalfW + s.up.x * bY;
      ballPos[bo + 4] = s.pos.y + s.right.y * bHalfW + s.up.y * bY;
      ballPos[bo + 5] = s.pos.z + s.right.z * bHalfW + s.up.z * bY;

      writeBoxRing(rlPos, i, s, -1.62, 0.14, -0.66, -0.88);
      writeBoxRing(rrPos, i, s, 1.62, 0.14, -0.66, -0.88);

      const gTop = THREE.MathUtils.lerp(-0.98, -0.14, wBridge);
      const gBot = THREE.MathUtils.lerp(-1.32, -2.25, wBridge);
      writeBoxRing(glPos, i, s, -4.32, 0.44, gTop, gBot);
      writeBoxRing(grPos, i, s, 4.32, 0.44, gTop, gBot);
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

    // Sleepers
    const sleeperStep = 1.95;
    const sleeperOff = ((track.scrollS % sleeperStep) + sleeperStep) % sleeperStep;
    for (let i = 0; i < this.sleeperCount; i++) {
      const u = -180 + i * sleeperStep - sleeperOff;
      const s = track.sample(u, this.tmpSample);
      this.tmpPos.copy(s.pos).addScaledVector(s.up, -0.86);
      this.tmpMat.compose(this.tmpPos, s.quat, this.tmpScale.set(1, 1, 1));
      this.sleepers.setMatrixAt(i, this.tmpMat);
    }
    this.sleepers.instanceMatrix.needsUpdate = true;

    // Bridge/trestle piers
    const pierStep = 24;
    const pierOff = ((track.scrollS % pierStep) + pierStep) % pierStep;
    for (let i = 0; i < this.pierCount; i++) {
      const u = -190 + i * pierStep - pierOff;
      if (u > 315) {
        this.tmpMat.makeScale(0, 0, 0);
        this.piers.setMatrixAt(i, this.tmpMat);
        continue;
      }
      const s = track.sample(u, this.tmpSample);
      if (Math.max(s.bridgeW, s.trestleW) > 0.22) {
        this.tmpPos.set(s.pos.x, s.pos.y - 34.5, s.pos.z);
        this.tmpYawQuat.setFromAxisAngle(this.upAxis, -s.yaw);
        this.tmpMat.compose(this.tmpPos, this.tmpYawQuat, this.tmpScale.set(1, 1, 1));
      } else {
        this.tmpMat.makeScale(0, 0, 0);
      }
      this.piers.setMatrixAt(i, this.tmpMat);
    }
    this.piers.instanceMatrix.needsUpdate = true;

    // Suspension bridge pylons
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

    // Continuous snow-crusted avalanche-shed / rock tunnel gallery along trestle_gorge
    const archStep = 14;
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

    // High-speed foreground parallax: frosted steel catenary pylons
    const catStep = 18;
    const catOff = ((track.scrollS % catStep) + catStep) % catStep;
    for (let i = 0; i < this.catenaryPylons.length; i++) {
      const p = this.catenaryPylons[i];
      const u = -190 + i * catStep - catOff;
      const s = track.sample(u, this.tmpSample);
      if (s.tunnelW > 0.3 || u > 310) {
        p.visible = false;
        continue;
      }
      p.visible = true;
      const side = i % 2 === 0 ? 1 : -1;
      const dist = 5.9;
      p.position.copy(s.pos).addScaledVector(s.right, side * dist);
      p.rotation.set(0, -s.yaw + (side === -1 ? Math.PI : 0), 0);
    }

    // High-speed foreground parallax: snow-caked overhead signal gantries
    const ganStep = 84;
    const ganOff = ((track.scrollS % ganStep) + ganStep) % ganStep;
    for (let i = 0; i < this.signalGantries.length; i++) {
      const g = this.signalGantries[i];
      const u = -160 + i * ganStep - ganOff;
      const s = track.sample(u, this.tmpSample);
      if (s.tunnelW > 0.25 || s.bridgeW > 0.4 || u > 305) {
        g.visible = false;
        continue;
      }
      g.visible = true;
      g.position.copy(s.pos);
      g.quaternion.copy(s.quat);
    }

    // High-speed foreground parallax: concrete retaining walls & ice embankments on cliffs
    const wallStep = 15;
    const wallOff = ((track.scrollS % wallStep) + wallStep) % wallStep;
    for (let i = 0; i < RETAINING_WALL_COUNT; i++) {
      const u = -180 + i * wallStep - wallOff;
      const s = track.sample(u, this.tmpSample);
      if (Math.max(s.bridgeW, s.trestleW) > 0.32 || u > 305) {
        this.tmpMat.makeScale(0, 0, 0);
      } else {
        const side = s.cliffSide < -0.15 ? -1 : i % 2 === 0 ? -1 : 1;
        this.tmpPos.copy(s.pos).addScaledVector(s.right, side * 6.4).addScaledVector(s.up, 1.3);
        this.tmpYawQuat.setFromAxisAngle(this.upAxis, -s.yaw);
        this.tmpMat.compose(this.tmpPos, this.tmpYawQuat, this.tmpScale.set(1, 1, 1));
      }
      this.retainingWalls.setMatrixAt(i, this.tmpMat);
    }
    this.retainingWalls.instanceMatrix.needsUpdate = true;
  }

  private updateTerrainSide(mesh: THREE.Mesh, track: TrackSpline, side: -1 | 1): void {
    const pos = (mesh.geometry.getAttribute("position") as THREE.BufferAttribute).array as Float32Array;
    const col = (mesh.geometry.getAttribute("color") as THREE.BufferAttribute).array as Float32Array;
    const rows = TERRAIN_SEGS_Z;
    for (let i = 0; i <= TERRAIN_SEGS_U; i++) {
      const u = RIBBON_U_MIN + ((RIBBON_U_MAX - RIBBON_U_MIN) * i) / TERRAIN_SEGS_U;
      const s = track.sample(u, this.tmpSample);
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

        // Cold Snowpiercer vertex shading: dark wet rock canyons, blue-white glacier ice, snowdrifts
        const iceBand = h < -16 ? Math.min(1, (-h - 16) / 36) : 0;
        const rockSlope = h > 6 && Math.sin(s.worldS * 0.11 + absZ * 0.08) > 0.25 ? 0.65 : 0;
        this.tmpColor.copy(this.groundBaseColor).lerp(this.tmpColorSnow, Math.max(0, Math.min(1, (h + 2) / 32)) * 0.55);
        if (rockSlope > 0) this.tmpColor.lerp(this.tmpColorRock, rockSlope);
        if (iceBand > 0) this.tmpColor.lerp(this.tmpColorIce, iceBand * 0.78);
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

    const topC = rgbColor(b.top);
    const midC = rgbColor(b.mid);
    const horC = rgbColor(b.horizon);
    const hazeC = rgbColor(b.haze);
    const gndC = rgbColor(b.ground[0]);

    if (s.weather === "whiteout") {
      hazeC.lerp(new THREE.Color(0x9cb0c2), 0.72);
      horC.lerp(new THREE.Color(0xaec0d2), 0.65);
    } else if (s.weather === "coldsnap") {
      hazeC.lerp(new THREE.Color(0x3a5874), 0.48);
    } else if (s.weather === "duststorm") {
      hazeC.lerp(new THREE.Color(0x6c7a86), 0.58);
      horC.lerp(new THREE.Color(0x8896a2), 0.52);
    } else if (s.weather === "icestorm") {
      hazeC.lerp(new THREE.Color(0x4f6880), 0.62);
      horC.lerp(new THREE.Color(0x7892aa), 0.56);
    } else if (s.weather === "aurora_storm") {
      midC.lerp(new THREE.Color(0x145058), 0.52);
      horC.lerp(new THREE.Color(0x389c94), 0.36);
    }

    const auroraStrength = Math.min(
      1.0,
      Math.max(b.auroraBase, s.weather === "aurora_storm" ? 0.96 : s.weather === "clear" ? 0.25 : 0.05)
    );

    this.skyMat.uniforms.uTop.value.copy(topC);
    this.skyMat.uniforms.uMid.value.copy(midC);
    this.skyMat.uniforms.uHorizon.value.copy(horC);
    this.skyMat.uniforms.uTime.value = t;
    this.skyMat.uniforms.uAurora.value = auroraStrength;
    this.groundBaseColor.copy(gndC);
    this.fogColorVec.copy(hazeC);

    // Dense Snowpiercer FogExp2 swallowing far horizon + deepening inside avalanche tunnels
    const activeTunnelW = track.sample(TRAIN_TOTAL_LEN * 0.5, this.tmpSample).tunnelW;
    this.scene.background = hazeC;
    this.fog.color.copy(hazeC).lerp(new THREE.Color(0x0c131c), activeTunnelW * 0.65);

    const baseDensity =
      s.weather === "whiteout"
        ? 0.0175
        : s.weather === "icestorm"
        ? 0.0145
        : s.weather === "coldsnap"
        ? 0.0115
        : s.weather === "duststorm"
        ? 0.0128
        : 0.0094;
    const fogScale = cameraMode === "fulltrain" ? 0.60 : 0.96;
    const targetDensity = Math.min(
      cameraMode === "fulltrain" ? 0.0102 : 0.021,
      baseDensity * fogScale + activeTunnelW * 0.0045
    );
    this.fog.density += (targetDensity - this.fog.density) * Math.min(1, dt * 2.2);

    this.skyGroup.rotation.y = -track.worldHeadingRad;

    if (this.lastFarBiome !== b.id && this.farTexCache.has(b.id)) {
      this.farCylMat.uniforms.uMap.value = this.farTexCache.get(b.id)!;
      this.farCylMat.uniforms.uHasMap.value = 1;
      this.lastFarBiome = b.id;
    }
    const scrollM = s.distance * 48 + (s.started ? 0 : t * 4.2);
    this.farCylMat.uniforms.uOffsetX.value = (scrollM * 0.00045) % 1;
    this.farCylMat.uniforms.uFogColor.value.copy(this.fogColorVec);
    this.midCylMat.uniforms.uOffsetX.value = (scrollM * 0.0010) % 1;
    this.midCylMat.uniforms.uFogColor.value.copy(this.fogColorVec);

    this.auroraGroup.visible = auroraStrength > 0.14;
    for (let i = 0; i < this.auroraMeshes.length; i++) {
      const m = this.auroraMeshes[i];
      const wave = s.weather === "aurora_storm" ? 0.24 + 0.16 * Math.sin(t * 1.3 + i * 1.9) : 0.12 + 0.08 * Math.sin(t * 0.7 + i * 2.1);
      (m.material as THREE.MeshBasicMaterial).opacity = auroraStrength * wave;
      m.position.y = 84 + i * 12 + Math.sin(t * 0.35 + i) * 4.6;
    }

    this.updateRibbons(track);
    this.updateTerrainSide(this.terrainLeft, track, -1);
    this.updateTerrainSide(this.terrainRight, track, 1);
    this.abyssMesh.position.set(TRAIN_TOTAL_LEN * 0.5, -62, 0);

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
      if (slot.spindriftMesh) {
        slot.spindriftMesh.lookAt(camPos);
      }
    }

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

    // 4-Layer Blizzard Physics (intensified during turbulence / extreme storm gusts)
    const turb = s.started ? Math.max(0, Math.min(1, s.turbulenceIntensity ?? 0)) : 0;
    const isSevereTurb = s.turbulenceSeverity === "severe";
    const turbCause = s.turbulenceCause;
    const isGustTurb = turbCause === "storm_gust" || turbCause === "bridge_resonance";
    const isAvalancheTurb = turbCause === "avalanche" || turbCause === "icefall";
    const isSeismicTurb = turbCause === "seismic";
    const isTrackTurb =
      turbCause === "broken_track" || turbCause === "rail_snap" || turbCause === "debris_strike";

    const intensity = Math.min(
      1.35,
      (s.weather === "whiteout" ? 1.0 : s.weather === "icestorm" ? 0.92 : s.weather === "coldsnap" ? 0.68 : s.weather === "clear" ? 0.35 : 0.78) +
        turb * (isGustTurb ? 0.45 : 0.20)
    );
    const windSpeed = (28 + intensity * 34) + s.throttleCur * 28 + turb * (isGustTurb ? (isSevereTurb ? 74 : 42) : 22);
    const isWide = cameraMode === "fulltrain";
    const halfX = isWide ? 145 : 62;
    const halfZ = isWide ? 92 : 40;
    const maxY = isWide ? 44 : 24;
    const cx = isWide ? TRAIN_TOTAL_LEN * 0.5 : camPos.x;
    const cy = isWide ? 6 : camPos.y;
    const cz = isWide ? 0 : camPos.z;

    // Exact active-carriage oriented box for preventing snow clipping inside cabins on sharp bends (e.g. Hairpin Gorge)
    const activeCarSample = track.sample(simToWorldX(s.playerX), this.tmpSample);
    const acPosX = activeCarSample.pos.x;
    const acPosY = activeCarSample.pos.y;
    const acPosZ = activeCarSample.pos.z;
    const acTx = activeCarSample.tangent.x;
    const acTy = activeCarSample.tangent.y;
    const acTz = activeCarSample.tangent.z;
    const acRx = activeCarSample.right.x;
    const acRy = activeCarSample.right.y;
    const acRz = activeCarSample.right.z;
    const acUx = activeCarSample.up.x;
    const acUy = activeCarSample.up.y;
    const acUz = activeCarSample.up.z;

    // Layer 1: Fine distant snow veil
    this.farSnowMat.opacity = 0.35 + intensity * 0.42;
    for (let i = 0; i < FAR_SNOW_COUNT; i++) {
      const ix = i * 3;
      let sx = this.farSnowPos[ix] - windSpeed * 0.45 * dt;
      let sy = this.farSnowPos[ix + 1] - (3.2 + intensity * 3.8) * dt;
      let sz = this.farSnowPos[ix + 2];
      if (sx - cx < -halfX) sx += halfX * 2;
      else if (sx - cx > halfX) sx -= halfX * 2;
      if (sy - cy < -20) sy += maxY + 20;
      else if (sy - cy > maxY) sy -= maxY + 20;
      if (sz - cz < -halfZ) sz += halfZ * 2;
      else if (sz - cz > halfZ) sz -= halfZ * 2;
      const dx1 = sx - acPosX, dy1 = sy - acPosY, dz1 = sz - acPosZ;
      const locX1 = dx1 * acTx + dy1 * acTy + dz1 * acTz;
      const locY1 = dx1 * acUx + dy1 * acUy + dz1 * acUz;
      const locZ1 = dx1 * acRx + dy1 * acRy + dz1 * acRz;
      if (Math.abs(locX1) < 28 && locY1 > -0.5 && locY1 < ROOF_Y + 1.4 && Math.abs(locZ1) < CAR_HALF_W + 1.2) {
        const push = (locZ1 >= 0 ? 1 : -1) * (CAR_HALF_W + 1.8 - Math.abs(locZ1));
        sx += acRx * push;
        sy += acRy * push;
        sz += acRz * push;
      }
      this.farSnowPos[ix] = sx;
      this.farSnowPos[ix + 1] = sy;
      this.farSnowPos[ix + 2] = sz;
    }
    this.farSnow.geometry.attributes.position.needsUpdate = true;

    // Layer 2: Fast horizontal wind-whipped snow streaks aligned to track tangent
    this.snowStreakMat.opacity = 0.20 + intensity * 0.40;
    const streakLen = 1.6 + intensity * 2.2;
    for (let i = 0; i < STREAK_COUNT; i++) {
      const o = i * 6;
      const spd = windSpeed * (0.78 + this.streakSeeds[i * 3 + 1] * 0.55);
      let sx = this.streakPos[o] - spd * dt;
      let sy = this.streakPos[o + 1] - (2.2 + intensity * 2.5) * dt;
      let sz = this.streakPos[o + 2];
      if (sx - cx < -halfX) sx += halfX * 2;
      else if (sx - cx > halfX) sx -= halfX * 2;
      if (sy - cy < -18) sy += maxY + 18;
      else if (sy - cy > maxY) sy -= maxY + 18;
      if (sz - cz < -halfZ) sz += halfZ * 2;
      else if (sz - cz > halfZ) sz -= halfZ * 2;
      const dx2 = sx - acPosX, dy2 = sy - acPosY, dz2 = sz - acPosZ;
      const locX2 = dx2 * acTx + dy2 * acTy + dz2 * acTz;
      const locY2 = dx2 * acUx + dy2 * acUy + dz2 * acUz;
      const locZ2 = dx2 * acRx + dy2 * acRy + dz2 * acRz;
      if (Math.abs(locX2) < 30 && locY2 > -0.6 && locY2 < ROOF_Y + 1.5 && Math.abs(locZ2) < CAR_HALF_W + 1.4) {
        const push = (locZ2 >= 0 ? 1 : -1) * (CAR_HALF_W + 2.2 - Math.abs(locZ2));
        sx += acRx * push;
        sy += acRy * push;
        sz += acRz * push;
      }
      // Align streak line segment strictly along active track tangent so curved bends never slice streaks through glass
      this.streakPos[o] = sx;
      this.streakPos[o + 1] = sy;
      this.streakPos[o + 2] = sz;
      this.streakPos[o + 3] = sx - acTx * streakLen;
      this.streakPos[o + 4] = sy - acTy * streakLen - 0.14;
      this.streakPos[o + 5] = sz - acTz * streakLen;
    }
    this.snowStreaks.geometry.attributes.position.needsUpdate = true;

    // Layer 3: Blurred foreground spindrift puffs whipping close past camera
    for (let i = 0; i < this.spindriftBillboards.length; i++) {
      const m = this.spindriftBillboards[i];
      m.position.x -= windSpeed * 1.15 * dt;
      if (m.position.x < -30) m.position.x += TRAIN_TOTAL_LEN + 90;
      const dx3 = m.position.x - acPosX, dy3 = m.position.y - acPosY, dz3 = m.position.z - acPosZ;
      const locX3 = dx3 * acTx + dy3 * acTy + dz3 * acTz;
      const locZ3 = dx3 * acRx + dy3 * acRy + dz3 * acRz;
      if (Math.abs(locX3) < 28 && Math.abs(locZ3) < CAR_HALF_W + 3.2) {
        const push = (locZ3 >= 0 ? 1 : -1) * (CAR_HALF_W + 4.0 - Math.abs(locZ3));
        m.position.x += acRx * push;
        m.position.y += acRy * push;
        m.position.z += acRz * push;
      }
      m.lookAt(camPos);
      (m.material as THREE.MeshBasicMaterial).opacity = 0.09 + intensity * 0.16;
    }

    // Layer 4: Low swirling undercarriage & bogie spindrift kicked up along plow & rails
    this.bogieSnowMat.opacity = 0.24 + intensity * 0.28;
    for (let i = 0; i < BOGIE_SNOW_COUNT; i++) {
      const ph = ((t * (1.2 + s.throttleCur * 1.4) + this.bogieSnowSeeds[i * 3] * 10) % 1);
      const u = this.bogieSnowSeeds[i * 3 + 1] * (TRAIN_TOTAL_LEN + 18) - 4;
      const side = i % 2 === 0 ? 1 : -1;
      const ts = track.sample(u - ph * 14, this.tmpSample);
      const offZ = side * (3.65 + ph * 2.8 + this.bogieSnowSeeds[i * 3 + 2] * 0.9);
      const offY = -0.45 + ph * 2.35 + Math.sin(t * 7 + i) * 0.25;
      const ix = i * 3;
      this.bogieSnowPos[ix] = ts.pos.x + ts.right.x * offZ + ts.up.x * offY;
      this.bogieSnowPos[ix + 1] = ts.pos.y + ts.right.y * offZ + ts.up.y * offY;
      this.bogieSnowPos[ix + 2] = ts.pos.z + ts.right.z * offZ + ts.up.z * offY;
    }
    this.bogieSnow.geometry.attributes.position.needsUpdate = true;

    // 5. Cause-specific outside & window-visible turbulence VFX
    const showTurbVfx = turb > 0.02 && turbCause !== null;
    this.turbGroup.visible = showTurbVfx;
    if (showTurbVfx) {
      const playerWorldX = simToWorldX(s.playerX);
      const focusWindow = !isWide;
      const spreadScale = isSevereTurb ? 1.25 : 0.85;

      // Update shared boulder / debris material tint per cause
      if (isAvalancheTurb) {
        this.turbBoulderMat.color.setHex(turbCause === "icefall" ? 0x9ec8e6 : 0xd4e2ee);
        this.turbPlumeMat.color.setHex(0xe2edf6);
      } else if (isSeismicTurb) {
        this.turbBoulderMat.color.setHex(0x4b5866);
        this.turbPlumeMat.color.setHex(0x9fb0be);
      } else if (isTrackTurb) {
        this.turbBoulderMat.color.setHex(turbCause === "debris_strike" ? 0x5c6874 : 0x3b4652);
        this.turbPlumeMat.color.setHex(0xc2ced8);
      } else {
        this.turbBoulderMat.color.setHex(0xc0d4e6);
        this.turbPlumeMat.color.setHex(0xdce8f4);
      }

      // Dynamic boulders / ice chunks / ballast debris (strictly outside CAR_HALF_W + 0.75 so cabins stay clear)
      const showBoulders = isAvalancheTurb || isSeismicTurb || isTrackTurb;
      for (let i = 0; i < this.turbBoulders.length; i++) {
        const bItem = this.turbBoulders[i];
        bItem.mesh.visible = showBoulders;
        if (!showBoulders) continue;
        const ph = (t * bItem.speed * (isSevereTurb ? 1.18 : 0.82) + bItem.phase) % 1;
        // In follow/exterior/cutaway views, concentrate 70% right outside the player's carriage window
        const uBase =
          focusWindow && i % 3 !== 0
            ? Math.max(2, Math.min(TRAIN_TOTAL_LEN - 2, playerWorldX + (bItem.ratio - 0.5) * 24))
            : 4 + bItem.ratio * (TRAIN_TOTAL_LEN - 8);
        let u = uBase;
        let offZ = bItem.side * (CAR_HALF_W + 1.05);
        let offY = 4.0;
        let sMult = 1.0;

        if (isAvalancheTurb) {
          // Snow/ice boulders cascading diagonally down past both upper & lower windows
          u = uBase - ph * 11.0;
          offZ = bItem.side * (CAR_HALF_W + 1.0 + (1 - ph) * 1.6 + (i % 4) * 0.72);
          offY = 10.6 - ph * 11.8;
          sMult = turbCause === "icefall" ? 1.25 : 1.02;
        } else if (isSeismicTurb) {
          // Rock/ice shards violently ejected upward from the trembling ground/chasm flanks
          u = uBase - ph * 6.5;
          offZ = bItem.side * (CAR_HALF_W + 1.15 + ph * 2.6 + (i % 3) * 0.85);
          offY = -1.6 + Math.sin(ph * Math.PI) * (8.8 + (i % 3) * 1.4);
          sMult = 0.96;
        } else {
          // Broken track / thermal rail snap / debris strike — low ballast & steel shards whipping past glass
          u = uBase - ph * 14.0;
          offZ = bItem.side * (CAR_HALF_W + 0.95 + ph * 1.6 + (i % 3) * 0.55);
          offY = -0.3 + Math.sin(ph * Math.PI) * (5.8 + (i % 4) * 0.85);
          sMult = turbCause === "debris_strike" ? 0.96 : 0.72;
        }

        const ts = track.sample(u, this.tmpSample);
        bItem.mesh.position
          .copy(ts.pos)
          .addScaledVector(ts.right, offZ)
          .addScaledVector(ts.up, offY);
        bItem.mesh.rotation.set(t * bItem.spin.x, t * bItem.spin.y, t * bItem.spin.z);
        bItem.mesh.scale.setScalar(bItem.size * sMult * (0.45 + turb * 0.65) * spreadScale);
      }

      // Billowing cascade / shockwave / whiteout gust sheets clearly visible right outside the carriage windows
      this.turbPlumeMat.opacity = Math.min(
        0.62,
        (isAvalancheTurb ? 0.48 : isGustTurb ? 0.44 : isSeismicTurb ? 0.42 : 0.28) *
          turb *
          (isSevereTurb ? 1.15 : 0.78)
      );
      for (let i = 0; i < this.turbPlumes.length; i++) {
        const pItem = this.turbPlumes[i];
        const ph = (t * pItem.speed * (isGustTurb ? 1.45 : isSevereTurb ? 1.1 : 0.78) + pItem.phase) % 1;
        const uBase =
          focusWindow && i % 4 !== 0
            ? Math.max(2, Math.min(TRAIN_TOTAL_LEN - 2, playerWorldX + (pItem.ratio - 0.5) * 38))
            : 2 + pItem.ratio * (TRAIN_TOTAL_LEN - 4);
        let u = uBase;
        let offZ = pItem.side * (CAR_HALF_W + 1.4);
        let offY = 3.5;

        if (isAvalancheTurb) {
          u = uBase - ph * 16;
          offZ = pItem.side * (CAR_HALF_W + 1.05 + (i % 3) * 1.45);
          offY = 10.6 - ph * 10.4;
        } else if (isSeismicTurb) {
          u = uBase - ph * 8;
          offZ = pItem.side * (CAR_HALF_W + 1.6 + ph * 3.2);
          offY = -2.2 + ph * 10.6;
        } else if (isGustTurb) {
          u = uBase - ph * 34;
          offZ = pItem.side * (CAR_HALF_W + 1.1 + (i % 3) * 1.55);
          offY = 1.6 + (i % 4) * 1.85 + Math.sin(t * 4.2 + i) * 0.75;
        } else {
          u = uBase - ph * 22;
          offZ = pItem.side * (CAR_HALF_W + 1.0 + ph * 2.2);
          offY = -0.3 + ph * 4.1;
        }

        const ts = track.sample(u, this.tmpSample);
        pItem.mesh.position
          .copy(ts.pos)
          .addScaledVector(ts.right, offZ)
          .addScaledVector(ts.up, offY);
        pItem.mesh.lookAt(camPos);
        pItem.mesh.scale.setScalar(pItem.baseScale * (0.75 + ph * 0.95) * (isSevereTurb ? 1.18 : 0.88));
      }
    }
  }
}
