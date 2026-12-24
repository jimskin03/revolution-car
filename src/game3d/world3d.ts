import * as THREE from "three";
import { syncBiome3D, type BiomeId } from "../biomes";
import { loadColabBiomeProp } from "./colabRegistry";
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

const SPAN_X = 420;
const CHUNK_COUNT = 20;
const CHUNK_SPACING = SPAN_X / CHUNK_COUNT;
const SNOW_COUNT = 1100;

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

function rgbColor(c: [number, number, number]): THREE.Color {
  return new THREE.Color(c[0] / 255, c[1] / 255, c[2] / 255);
}

export class World3D {
  readonly group = new THREE.Group();
  private skyMat: THREE.ShaderMaterial;
  private fog: THREE.FogExp2;
  private groundMat: THREE.MeshStandardMaterial;
  private groundMesh: THREE.Mesh;
  private abyssMesh: THREE.Mesh;
  private sleepers: THREE.InstancedMesh;
  private sleeperCount = 260;
  private chunks: SceneryChunk[] = [];
  private auroraGroup = new THREE.Group();
  private auroraMeshes: THREE.Mesh[] = [];
  private stars: THREE.Points;
  private moon: THREE.Mesh;
  private snow: THREE.Points;
  private snowPositions: Float32Array;
  private snowSeeds: Float32Array;
  private bridgeDeckGroup = new THREE.Group();
  private colabGltfAttached = new Set<string>();
  private scene: THREE.Scene;

  private farMat: THREE.MeshBasicMaterial;
  private farTexCache = new Map<BiomeId, THREE.Texture>();
  private lastFarBiome: BiomeId | null = null;

  constructor(scene: THREE.Scene) {
    this.scene = scene;
    this.fog = new THREE.FogExp2(0x1f2b3a, 0.0085);
    scene.fog = this.fog;

    // Sky Dome
    this.skyMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uTop: { value: new THREE.Color(0x0c1424) },
        uMid: { value: new THREE.Color(0x283e56) },
        uHorizon: { value: new THREE.Color(0x7c97aa) },
      },
      vertexShader: `
        varying vec3 vPos;
        void main() {
          vPos = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uTop;
        uniform vec3 uMid;
        uniform vec3 uHorizon;
        varying vec3 vPos;
        void main() {
          float h = clamp(normalize(vPos).y, 0.0, 1.0);
          vec3 col = h < 0.35
            ? mix(uHorizon, uMid, h / 0.35)
            : mix(uMid, uTop, (h - 0.35) / 0.65);
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    const sky = new THREE.Mesh(new THREE.SphereGeometry(540, 24, 16), this.skyMat);
    sky.position.set(TRAIN_TOTAL_LEN * 0.5, 0, 0);
    this.group.add(sky);

    // Distant curved panorama backdrop (reuses ./assets/biomes/<id>-far.png)
    const farGeo = new THREE.CylinderGeometry(360, 360, 120, 36, 1, true);
    this.farMat = new THREE.MeshBasicMaterial({
      side: THREE.BackSide,
      transparent: true,
      opacity: 0.42,
      fog: false,
      depthWrite: false,
    });
    const farCyl = new THREE.Mesh(farGeo, this.farMat);
    farCyl.position.set(TRAIN_TOTAL_LEN * 0.5, 36, 0);
    this.group.add(farCyl);
    this.preloadFarTextures();

    // Stars
    const starPos = new Float32Array(360 * 3);
    for (let i = 0; i < 360; i++) {
      const th = seeded(i * 3) * Math.PI * 2;
      const phi = seeded(i * 3 + 1) * Math.PI * 0.42 + 0.06;
      const r = 480;
      starPos[i * 3] = TRAIN_TOTAL_LEN * 0.5 + Math.cos(th) * Math.cos(phi) * r;
      starPos[i * 3 + 1] = Math.sin(phi) * r;
      starPos[i * 3 + 2] = Math.sin(th) * Math.cos(phi) * r;
    }
    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
    this.stars = new THREE.Points(
      starGeo,
      new THREE.PointsMaterial({ color: 0xe6f0fa, size: 1.5, sizeAttenuation: false, transparent: true, opacity: 0.7 })
    );
    this.group.add(this.stars);

    // Moon
    this.moon = new THREE.Mesh(
      new THREE.SphereGeometry(14, 16, 12),
      new THREE.MeshBasicMaterial({ color: 0xeef3f8, fog: false })
    );
    this.moon.position.set(TRAIN_TOTAL_LEN * 0.5 + 240, 145, -240);
    this.group.add(this.moon);

    // Aurora ribbons
    const auroraGeo = new THREE.PlaneGeometry(290, 52, 24, 2);
    for (let i = 0; i < 3; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: i === 0 ? 0x38e59d : i === 1 ? 0x2ec4b6 : 0x56a8ff,
        transparent: true,
        opacity: 0.20,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        fog: false,
      });
      const m = new THREE.Mesh(auroraGeo, mat);
      m.position.set(TRAIN_TOTAL_LEN * 0.5 + (i - 1) * 70, 76 + i * 11, -135 - i * 28);
      m.rotation.y = (i - 1) * 0.22;
      this.auroraMeshes.push(m);
      this.auroraGroup.add(m);
    }
    this.group.add(this.auroraGroup);

    // Snow embankment ground plane (hidden over abyss during bridge biome)
    this.groundMat = new THREE.MeshStandardMaterial({
      color: 0xaabcc8,
      roughness: 0.94,
      metalness: 0.02,
    });
    this.groundMesh = new THREE.Mesh(new THREE.PlaneGeometry(1100, 900), this.groundMat);
    this.groundMesh.rotation.x = -Math.PI / 2;
    this.groundMesh.position.set(TRAIN_TOTAL_LEN * 0.5, -1.05, 0);
    this.group.add(this.groundMesh);

    // Dark misty abyss floor visible beneath bridge
    this.abyssMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1100, 900),
      new THREE.MeshBasicMaterial({ color: 0x0e151d })
    );
    this.abyssMesh.rotation.x = -Math.PI / 2;
    this.abyssMesh.position.set(TRAIN_TOTAL_LEN * 0.5, -44, 0);
    this.abyssMesh.visible = false;
    this.group.add(this.abyssMesh);

    // Wide-gauge steel rails running full horizon (matching triple-axle bogies at z = ±1.62)
    const railMat = new THREE.MeshStandardMaterial({
      color: 0x62707c,
      roughness: 0.36,
      metalness: 0.86,
    });
    const ballast = new THREE.Mesh(
      new THREE.BoxGeometry(640, 0.28, 6.8),
      new THREE.MeshStandardMaterial({ color: 0x2d3238, roughness: 0.96 })
    );
    ballast.position.set(TRAIN_TOTAL_LEN * 0.5, -0.96, 0);
    this.group.add(ballast);

    for (const rz of [-1.62, 1.62]) {
      const rail = new THREE.Mesh(new THREE.BoxGeometry(640, 0.20, 0.22), railMat);
      rail.position.set(TRAIN_TOTAL_LEN * 0.5, -0.78, rz);
      this.group.add(rail);
    }

    // Instanced scrolling wide-gauge railway sleepers
    const sleeperGeo = new THREE.BoxGeometry(0.36, 0.12, 4.9);
    const sleeperMat = new THREE.MeshStandardMaterial({ color: 0x26231e, roughness: 0.9 });
    this.sleepers = new THREE.InstancedMesh(sleeperGeo, sleeperMat, this.sleeperCount);
    this.group.add(this.sleepers);

    // Wide bridge continuous girder deck (shown during bridge biome)
    const steelMat = new THREE.MeshStandardMaterial({ color: 0x303942, roughness: 0.65, metalness: 0.72 });
    for (const bz of [-4.25, 4.25]) {
      const girder = new THREE.Mesh(new THREE.BoxGeometry(640, 1.05, 0.68), steelMat);
      girder.position.set(TRAIN_TOTAL_LEN * 0.5, -1.22, bz);
      this.bridgeDeckGroup.add(girder);
    }
    this.bridgeDeckGroup.visible = false;
    this.group.add(this.bridgeDeckGroup);

    // Build recycled biome chunks on BOTH -Z and +Z sides of the train
    this.buildChunks();
    this.tryAttachColabBiomes();

    // 3D Exterior Snowstorm Particles (excluded from train interior hull)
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
    this.snow = new THREE.Points(
      snowGeo,
      new THREE.PointsMaterial({
        color: 0xeef5fa,
        size: 0.16,
        transparent: true,
        opacity: 0.72,
        depthWrite: false,
      })
    );
    this.group.add(this.snow);
  }

  private preloadFarTextures(): void {
    const loader = new THREE.TextureLoader();
    const ids: BiomeId[] = ["valley", "mountain", "bridge", "ruins", "aurora"];
    for (const id of ids) {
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
  }

  private buildChunks(): void {
    const pineMat = new THREE.MeshStandardMaterial({ color: 0x22382f, roughness: 0.92 });
    const snowCapMat = new THREE.MeshStandardMaterial({ color: 0xdce6ee, roughness: 0.9 });
    const trunkMat = new THREE.MeshStandardMaterial({ color: 0x3b2c22, roughness: 0.95 });
    const rockMat = new THREE.MeshStandardMaterial({ color: 0x4b5c68, roughness: 0.88, flatShading: true });
    const bridgeSteel = new THREE.MeshStandardMaterial({ color: 0x2a333c, roughness: 0.62, metalness: 0.76 });
    const ruinMat = new THREE.MeshStandardMaterial({ color: 0x3e4042, roughness: 0.92 });
    const iceMat = new THREE.MeshStandardMaterial({
      color: 0x8ed4eb,
      emissive: 0x164458,
      emissiveIntensity: 0.35,
      roughness: 0.22,
      metalness: 0.15,
      transparent: true,
      opacity: 0.82,
    });

    for (let i = 0; i < CHUNK_COUNT; i++) {
      const group = new THREE.Group();
      const baseX = i * CHUNK_SPACING - 50;

      const makeBiome = (): THREE.Group => {
        const g = new THREE.Group();
        group.add(g);
        return g;
      };

      const valley = makeBiome();
      const mountain = makeBiome();
      const bridge = makeBiome();
      const ruins = makeBiome();
      const aurora = makeBiome();

      for (const side of [-1, 1]) {
        const r1 = seeded(i * 19 + side * 7);
        const r2 = seeded(i * 23 + side * 13);
        const r3 = seeded(i * 29 + side * 5);

        // Valley: snow-covered pine trees
        for (let t = 0; t < 3; t++) {
          const tx = (seeded(i * 31 + t + side) - 0.5) * 14;
          const tz = side * (11.5 + t * 5.5 + r1 * 16);
          const h = 5.5 + seeded(i * 37 + t * 3 + side) * 6.5;
          const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.42, h * 0.3, 6), trunkMat);
          trunk.position.set(tx, h * 0.15 - 1.0, tz);
          valley.add(trunk);
          const cone = new THREE.Mesh(new THREE.ConeGeometry(1.9 + r2 * 1.1, h * 0.82, 7), pineMat);
          cone.position.set(tx, h * 0.62 - 1.0, tz);
          valley.add(cone);
          const cap = new THREE.Mesh(new THREE.ConeGeometry(1.25 + r2 * 0.5, h * 0.34, 7), snowCapMat);
          cap.position.set(tx, h * 0.90 - 1.0, tz);
          valley.add(cap);
        }

        // Mountain: jagged alpine peaks
        const peakH = 22 + r1 * 34;
        const peak = new THREE.Mesh(new THREE.ConeGeometry(16 + r2 * 14, peakH, 6), rockMat);
        peak.position.set((r3 - 0.5) * 10, peakH * 0.45 - 2, side * (42 + r2 * 44));
        peak.rotation.y = r1 * Math.PI;
        mountain.add(peak);
        const pCap = new THREE.Mesh(new THREE.ConeGeometry(8.2 + r2 * 5.5, peakH * 0.38, 6), snowCapMat);
        pCap.position.set(peak.position.x, peak.position.y + peakH * 0.34, peak.position.z);
        pCap.rotation.y = peak.rotation.y;
        mountain.add(pCap);

        // Ruins: tilted concrete shells & industrial stacks
        const rw = 4.8 + r1 * 5.0;
        const rh = 13 + r2 * 25;
        const bldg = new THREE.Mesh(new THREE.BoxGeometry(rw, rh, rw * 0.85), ruinMat);
        bldg.position.set((r3 - 0.5) * 8, rh * 0.42 - 1.2, side * (18 + r2 * 32));
        bldg.rotation.z = (r1 - 0.5) * 0.14;
        bldg.rotation.y = r3 * 0.5;
        ruins.add(bldg);

        // Aurora: crystalline glacial ice spires
        const ih = 8 + r2 * 16;
        const spire = new THREE.Mesh(new THREE.ConeGeometry(2.6 + r1 * 2.0, ih, 5), iceMat);
        spire.position.set((r3 - 0.5) * 10, ih * 0.44 - 1.0, side * (15 + r1 * 28));
        spire.rotation.z = (r2 - 0.5) * 0.25;
        aurora.add(spire);
      }

      // Bridge: wide & tall riveted steel overhead gantry & deep canyon pier
      const pillarL = new THREE.Mesh(new THREE.BoxGeometry(1.15, 44, 1.15), bridgeSteel);
      pillarL.position.set(0, -23, -4.9);
      const pillarR = pillarL.clone();
      pillarR.position.z = 4.9;
      const archL = new THREE.Mesh(new THREE.BoxGeometry(0.9, 12.6, 0.9), bridgeSteel);
      archL.position.set(0, 5.3, -4.9);
      const archR = archL.clone();
      archR.position.z = 4.9;
      const cross = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.92, 10.8), bridgeSteel);
      cross.position.set(0, 11.4, 0);
      bridge.add(pillarL, pillarR, archL, archR, cross);

      group.position.x = baseX;
      this.group.add(group);
      this.chunks.push({
        group,
        baseX,
        biomeGroups: { valley, mountain, bridge, ruins, aurora },
      });
    }
  }

  private tryAttachColabBiomes(): void {
    const map: Array<{ biome: BiomeId; asset: string; yOff: number; scale: number; zMin: number }> = [
      { biome: "valley", asset: "pine_cluster", yOff: -1.0, scale: 6.5, zMin: 12 },
      { biome: "mountain", asset: "alpine_peak", yOff: -2.0, scale: 26, zMin: 40 },
      { biome: "ruins", asset: "ruined_tower", yOff: -1.2, scale: 18, zMin: 18 },
      { biome: "aurora", asset: "ice_spire", yOff: -1.0, scale: 12, zMin: 14 },
    ];
    for (const entry of map) {
      void loadColabBiomeProp(entry.asset).then((gltf) => {
        if (!gltf || this.colabGltfAttached.has(entry.asset)) return;
        this.colabGltfAttached.add(entry.asset);
        const palette: Record<string, { color: number; transparent?: boolean; opacity?: number }> = {
          pine_bark: { color: 0x3d2b1f },
          pine_needles: { color: 0x213c31 },
          pine_snow: { color: 0xdce8f0 },
          peak_rock: { color: 0x4b5d69 },
          peak_snow: { color: 0xe2ecf4 },
          ruin_conc: { color: 0x46494c },
          ruin_rust: { color: 0x5e3c2a },
          spire_ice: { color: 0x8ed4eb, transparent: true, opacity: 0.84 },
        };
        gltf.scene.traverse((obj) => {
          if (!(obj as THREE.Mesh).isMesh) return;
          const mesh = obj as THREE.Mesh;
          const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
          for (const m of mats) {
            if (!m || !(m as THREE.MeshStandardMaterial).isMeshStandardMaterial) continue;
            const sm = m as THREE.MeshStandardMaterial;
            if (sm.map) {
              sm.aoMap = sm.map;
              sm.aoMap.channel = 0;
              sm.aoMapIntensity = 0.75;
              sm.map = null;
            }
            const spec = palette[sm.name];
            if (spec) {
              sm.color.setHex(spec.color);
              if (spec.transparent) {
                sm.transparent = true;
                sm.opacity = spec.opacity ?? 0.84;
              }
            }
            sm.needsUpdate = true;
          }
        });
        const box = new THREE.Box3().setFromObject(gltf.scene);
        const sz = new THREE.Vector3();
        box.getSize(sz);
        const norm = entry.scale / Math.max(sz.y, 0.01);
        for (let i = 0; i < this.chunks.length; i += 2) {
          const target = this.chunks[i].biomeGroups[entry.biome];
          const clone = gltf.scene.clone(true);
          clone.scale.setScalar(norm);
          const side = i % 4 === 0 ? -1 : 1;
          clone.position.set(0, entry.yOff - box.min.y * norm, side * (entry.zMin + seeded(i) * 14));
          target.add(clone);
        }
      });
    }
  }

  private sleeperMatrix = new THREE.Matrix4();

  update(
    s: SceneSnapshot,
    dt: number,
    t: number,
    camPos: THREE.Vector3,
    cameraMode: CameraMode = "follow"
  ): void {
    const running = s.started && !s.paused && !s.over;
    const b = syncBiome3D(s.distance, running);

    // Sky & fog palette blend
    const topC = rgbColor(b.top);
    const midC = rgbColor(b.mid);
    const horC = rgbColor(b.horizon);
    const hazeC = rgbColor(b.haze);
    const gndC = rgbColor(b.ground[0]);

    if (s.weather === "whiteout") {
      hazeC.lerp(new THREE.Color(0xd2dee6), 0.72);
      horC.lerp(new THREE.Color(0xd8e4ea), 0.65);
    } else if (s.weather === "coldsnap") {
      hazeC.lerp(new THREE.Color(0x6e9cc2), 0.35);
    }

    this.skyMat.uniforms.uTop.value.copy(topC);
    this.skyMat.uniforms.uMid.value.copy(midC);
    this.skyMat.uniforms.uHorizon.value.copy(horC);
    this.scene.background = hazeC;
    this.fog.color.copy(hazeC);
    const baseDensity =
      s.weather === "whiteout" ? 0.022 : s.weather === "coldsnap" ? 0.011 : 0.0072;
    const fogScale = cameraMode === "fulltrain" ? 0.38 : 1.0;
    const targetDensity = Math.min(
      cameraMode === "fulltrain" ? 0.0062 : 0.025,
      baseDensity * fogScale
    );
    this.fog.density += (targetDensity - this.fog.density) * Math.min(1, dt * 1.6);
    this.groundMat.color.copy(gndC);

    // Far horizon panorama texture swap
    if (this.lastFarBiome !== b.id && this.farTexCache.has(b.id)) {
      this.farMat.map = this.farTexCache.get(b.id)!;
      this.farMat.needsUpdate = true;
      this.lastFarBiome = b.id;
    }

    const scrollM = s.distance * 48 + (s.started ? 0 : t * 4.2);
    if (this.farMat.map) {
      this.farMat.map.offset.x = (scrollM * 0.0005) % 1;
    }

    // Stars & Aurora
    const auroraStrength = Math.max(
      b.weights.aurora,
      s.weather === "clear" ? 0.55 : 0.0
    );
    this.auroraGroup.visible = auroraStrength > 0.05;
    this.stars.visible = b.id === "aurora" || b.id === "mountain" || s.weather === "clear";
    for (let i = 0; i < this.auroraMeshes.length; i++) {
      const m = this.auroraMeshes[i];
      (m.material as THREE.MeshBasicMaterial).opacity =
        auroraStrength * (0.14 + 0.12 * Math.sin(t * 0.7 + i * 2.1));
      m.position.y = 76 + i * 11 + Math.sin(t * 0.35 + i) * 4.5;
      m.position.x = TRAIN_TOTAL_LEN * 0.5 + (i - 1) * 68 + Math.cos(t * 0.18 + i) * 14;
    }

    // Bridge abyss vs solid ground
    const onBridge = b.weights.bridge > 0.45;
    this.groundMesh.visible = !onBridge;
    this.abyssMesh.visible = onBridge;
    this.bridgeDeckGroup.visible = onBridge;

    // Scrolling wide-gauge railway sleepers spanning [-140, +354]
    const sleeperStep = 1.9;
    const sleeperOff = scrollM % sleeperStep;
    for (let i = 0; i < this.sleeperCount; i++) {
      const sx = -140 + i * sleeperStep - sleeperOff;
      this.sleeperMatrix.makeTranslation(sx, -0.88, 0);
      this.sleepers.setMatrixAt(i, this.sleeperMatrix);
    }
    this.sleepers.instanceMatrix.needsUpdate = true;

    // Scrolling recycled scenery chunks
    for (const ch of this.chunks) {
      let wx = (ch.baseX - scrollM) % SPAN_X;
      if (wx < -80) wx += SPAN_X;
      ch.group.position.x = wx;
      ch.biomeGroups.valley.visible = b.weights.valley > 0.25;
      ch.biomeGroups.mountain.visible = b.weights.mountain > 0.25;
      ch.biomeGroups.bridge.visible = b.weights.bridge > 0.25;
      ch.biomeGroups.ruins.visible = b.weights.ruins > 0.25;
      ch.biomeGroups.aurora.visible = b.weights.aurora > 0.25;
    }

    // 3D Snow particles wrapping around camera, STRICTLY EXCLUDED from train interior AABB
    const activeSnow =
      s.weather === "whiteout"
        ? SNOW_COUNT
        : s.weather === "snow"
        ? Math.floor(SNOW_COUNT * 0.65)
        : s.weather === "coldsnap"
        ? Math.floor(SNOW_COUNT * 0.35)
        : Math.floor(SNOW_COUNT * 0.18);
    this.snow.geometry.setDrawRange(0, activeSnow);
    const windSpeed =
      (s.weather === "whiteout" ? 21 : 10.5) + s.throttleCur * 15;
    const fallSpeed = s.weather === "whiteout" ? 5.6 : 3.4;

    const isWide = cameraMode === "fulltrain";
    const halfX = isWide ? 115 : 50;
    const halfZ = isWide ? 75 : 32;
    const maxY = isWide ? 42 : 24;
    const centerSnowX = isWide ? TRAIN_TOTAL_LEN * 0.5 : camPos.x;
    const centerSnowZ = isWide ? 0 : camPos.z;

    for (let i = 0; i < activeSnow; i++) {
      const ix = i * 3;
      let sx = this.snowPositions[ix] - windSpeed * dt;
      let sy = this.snowPositions[ix + 1] - fallSpeed * dt;
      let sz = this.snowPositions[ix + 2];

      const dx = sx - centerSnowX;
      if (dx < -halfX) sx += halfX * 2;
      else if (dx > halfX) sx -= halfX * 2;
      if (sy < -2) sy += maxY + 2;
      else if (sy > maxY) sy -= maxY + 2;
      const dz = sz - centerSnowZ;
      if (dz < -halfZ) sz += halfZ * 2;
      else if (dz > halfZ) sz -= halfZ * 2;

      // Push snow outside the Snowpiercer interior envelope so it never snows indoors
      if (
        sx > -1.0 &&
        sx < CAR_LEN * CAR_COUNT + 6.5 &&
        sy > 0.2 &&
        sy < ROOF_Y + 1.0 &&
        Math.abs(sz) < CAR_HALF_W + 0.35
      ) {
        sz = sz >= 0 ? CAR_HALF_W + 0.85 : -(CAR_HALF_W + 0.85);
      }

      this.snowPositions[ix] = sx;
      this.snowPositions[ix + 1] = sy;
      this.snowPositions[ix + 2] = sz;
    }
    this.snow.geometry.attributes.position.needsUpdate = true;
    (this.snow.material as THREE.PointsMaterial).opacity =
      s.weather === "whiteout" ? 0.88 : s.weather === "clear" ? 0.32 : 0.68;
  }
}
