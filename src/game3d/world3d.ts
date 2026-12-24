import * as THREE from "three";
import { syncBiome3D, type BiomeId } from "../biomes";
import { loadColabBiomeProp } from "./colabRegistry";
import { CONTINENT_ORDER, CONTINENTS } from "./continents";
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
const SNOW_COUNT = 1200;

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
  private landmarks = new Map<BiomeId, THREE.Group>();
  private landmarkBaseY = new Map<BiomeId, number>();
  private colabGltfAttached = new Set<string>();
  private auroraGroup = new THREE.Group();
  private auroraMeshes: THREE.Mesh[] = [];
  private stars: THREE.Points;
  private moon: THREE.Mesh;
  private snow: THREE.Points;
  private snowMat: THREE.PointsMaterial;
  private snowPositions: Float32Array;
  private snowSeeds: Float32Array;
  private bridgeDeckGroup = new THREE.Group();
  private scene: THREE.Scene;

  private farMat: THREE.MeshBasicMaterial;
  private farTexCache = new Map<BiomeId, THREE.Texture>();
  private lastFarBiome: BiomeId | null = null;
  private sleeperMatrix = new THREE.Matrix4();

  constructor(scene: THREE.Scene) {
    this.scene = scene;
    this.fog = new THREE.FogExp2(0x1f2b3a, 0.0072);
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
    const sky = new THREE.Mesh(
      new THREE.SphereGeometry(540, 24, 16),
      this.skyMat
    );
    sky.position.set(TRAIN_TOTAL_LEN * 0.5, 0, 0);
    this.group.add(sky);

    // Distant curved panorama backdrop (loads ./assets/biomes/<continent>-far.png)
    const farGeo = new THREE.CylinderGeometry(360, 360, 130, 36, 1, true);
    this.farMat = new THREE.MeshBasicMaterial({
      side: THREE.BackSide,
      transparent: true,
      opacity: 0.44,
      fog: false,
      depthWrite: false,
    });
    const farCyl = new THREE.Mesh(farGeo, this.farMat);
    farCyl.position.set(TRAIN_TOTAL_LEN * 0.5, 40, 0);
    this.group.add(farCyl);
    this.preloadFarTextures();

    // Stars
    const starPos = new Float32Array(420 * 3);
    for (let i = 0; i < 420; i++) {
      const th = seeded(i * 3) * Math.PI * 2;
      const phi = seeded(i * 3 + 1) * Math.PI * 0.44 + 0.05;
      const r = 480;
      starPos[i * 3] = TRAIN_TOTAL_LEN * 0.5 + Math.cos(th) * Math.cos(phi) * r;
      starPos[i * 3 + 1] = Math.sin(phi) * r;
      starPos[i * 3 + 2] = Math.sin(th) * Math.cos(phi) * r;
    }
    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
    this.stars = new THREE.Points(
      starGeo,
      new THREE.PointsMaterial({
        color: 0xe6f0fa,
        size: 1.5,
        sizeAttenuation: false,
        transparent: true,
        opacity: 0.72,
      })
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
    const auroraGeo = new THREE.PlaneGeometry(310, 58, 24, 2);
    for (let i = 0; i < 3; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: i === 0 ? 0x38e59d : i === 1 ? 0x2ec4b6 : 0x56a8ff,
        transparent: true,
        opacity: 0.22,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        fog: false,
      });
      const m = new THREE.Mesh(auroraGeo, mat);
      m.position.set(
        TRAIN_TOTAL_LEN * 0.5 + (i - 1) * 70,
        78 + i * 11,
        -135 - i * 28
      );
      m.rotation.y = (i - 1) * 0.22;
      this.auroraMeshes.push(m);
      this.auroraGroup.add(m);
    }
    this.group.add(this.auroraGroup);

    // Embankment ground plane (hidden over abyss during viaduct continents)
    this.groundMat = new THREE.MeshStandardMaterial({
      color: 0xaabcc8,
      roughness: 0.94,
      metalness: 0.02,
    });
    this.groundMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1100, 900),
      this.groundMat
    );
    this.groundMesh.rotation.x = -Math.PI / 2;
    this.groundMesh.position.set(TRAIN_TOTAL_LEN * 0.5, -1.05, 0);
    this.group.add(this.groundMesh);

    // Dark misty harbor / abyss floor visible beneath viaduct bridges
    this.abyssMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1100, 900),
      new THREE.MeshBasicMaterial({ color: 0x0e1824 })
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
      const rail = new THREE.Mesh(new THREE.BoxGeometry(640, 0.2, 0.22), railMat);
      rail.position.set(TRAIN_TOTAL_LEN * 0.5, -0.78, rz);
      this.group.add(rail);
    }

    // Instanced scrolling wide-gauge railway sleepers
    const sleeperGeo = new THREE.BoxGeometry(0.36, 0.12, 4.9);
    const sleeperMat = new THREE.MeshStandardMaterial({
      color: 0x26231e,
      roughness: 0.9,
    });
    this.sleepers = new THREE.InstancedMesh(
      sleeperGeo,
      sleeperMat,
      this.sleeperCount
    );
    this.group.add(this.sleepers);

    // Continuous steel viaduct deck (shown on bridge continents like North America)
    const steelMat = new THREE.MeshStandardMaterial({
      color: 0x3b4149,
      roughness: 0.62,
      metalness: 0.72,
    });
    for (const bz of [-4.25, 4.25]) {
      const girder = new THREE.Mesh(
        new THREE.BoxGeometry(640, 1.05, 0.68),
        steelMat
      );
      girder.position.set(TRAIN_TOTAL_LEN * 0.5, -1.22, bz);
      this.bridgeDeckGroup.add(girder);
    }
    this.bridgeDeckGroup.visible = false;
    this.group.add(this.bridgeDeckGroup);

    // Build recycled continent scenery chunks + monumental 3D landmarks
    this.buildChunks();
    this.buildLandmarks();
    this.tryAttachColabLandmarks();

    // 3D Exterior weather particles (snow / dust / sleet / aurora diamond dust)
    this.snowPositions = new Float32Array(SNOW_COUNT * 3);
    this.snowSeeds = new Float32Array(SNOW_COUNT * 3);
    for (let i = 0; i < SNOW_COUNT; i++) {
      this.snowSeeds[i * 3] = seeded(i * 11 + 1);
      this.snowSeeds[i * 3 + 1] = seeded(i * 11 + 2);
      this.snowSeeds[i * 3 + 2] = seeded(i * 11 + 3);
      this.snowPositions[i * 3] =
        (this.snowSeeds[i * 3] - 0.5) * 140 + TRAIN_TOTAL_LEN * 0.6;
      this.snowPositions[i * 3 + 1] = this.snowSeeds[i * 3 + 1] * 34 - 1;
      this.snowPositions[i * 3 + 2] = (this.snowSeeds[i * 3 + 2] - 0.5) * 90;
    }
    const snowGeo = new THREE.BufferGeometry();
    snowGeo.setAttribute(
      "position",
      new THREE.BufferAttribute(this.snowPositions, 3)
    );
    this.snowMat = new THREE.PointsMaterial({
      color: 0xeef5fa,
      size: 0.16,
      transparent: true,
      opacity: 0.72,
      depthWrite: false,
    });
    this.snow = new THREE.Points(snowGeo, this.snowMat);
    this.group.add(this.snow);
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
  }

  private buildChunks(): void {
    for (let i = 0; i < CHUNK_COUNT; i++) {
      const group = new THREE.Group();
      const baseX = i * CHUNK_SPACING - 50;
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

      group.position.x = baseX;
      this.group.add(group);
      this.chunks.push({ group, baseX, biomeGroups });
    }
  }

  private buildLandmarks(): void {
    for (const id of CONTINENT_ORDER) {
      const mod = CONTINENTS[id];
      const cfg = mod.config;
      const wrapper = new THREE.Group();
      const mesh = mod.buildLandmark();
      mesh.scale.setScalar(cfg.landmarkScale);
      // Ensure base rests cleanly on ground at y = -1.05
      const box = new THREE.Box3().setFromObject(mesh);
      const yOffset = Number.isFinite(box.min.y) ? -1.05 - box.min.y : -1.05;
      mesh.position.y = yOffset;
      wrapper.add(mesh);
      wrapper.position.set(130, 0, cfg.landmarkZ);
      wrapper.visible = false;
      this.group.add(wrapper);
      this.landmarks.set(id, wrapper);
      this.landmarkBaseY.set(id, yOffset);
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

        // Replace procedural placeholder with baked Colab GPU Cycles GLB
        const box = new THREE.Box3().setFromObject(gltf.scene);
        const sz = new THREE.Vector3();
        box.getSize(sz);
        const maxDim = Math.max(sz.y, 0.01);
        const norm = cfg.landmarkScale / maxDim;
        const clone = gltf.scene.clone(true);
        clone.scale.setScalar(norm);
        clone.position.y = -1.05 - box.min.y * norm;
        wrapper.clear();
        wrapper.add(clone);
      });
    }
  }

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
    } else if (s.weather === "duststorm") {
      hazeC.lerp(new THREE.Color(0xb88952), 0.62);
      horC.lerp(new THREE.Color(0xd6a465), 0.58);
      topC.lerp(new THREE.Color(0x523b26), 0.35);
    } else if (s.weather === "icestorm") {
      hazeC.lerp(new THREE.Color(0x7aa0b8), 0.55);
      horC.lerp(new THREE.Color(0x9dc0d6), 0.5);
    } else if (s.weather === "aurora_storm") {
      midC.lerp(new THREE.Color(0x136f6a), 0.48);
      horC.lerp(new THREE.Color(0x3ad1aa), 0.32);
    }

    this.skyMat.uniforms.uTop.value.copy(topC);
    this.skyMat.uniforms.uMid.value.copy(midC);
    this.skyMat.uniforms.uHorizon.value.copy(horC);
    this.scene.background = hazeC;
    this.fog.color.copy(hazeC);
    const baseDensity =
      s.weather === "whiteout"
        ? 0.017
        : s.weather === "duststorm"
        ? 0.014
        : s.weather === "icestorm"
        ? 0.012
        : s.weather === "coldsnap"
        ? 0.0095
        : s.weather === "aurora_storm"
        ? 0.0058
        : 0.0062;
    const fogScale = cameraMode === "fulltrain" ? 0.36 : 0.85;
    const targetDensity = Math.min(
      cameraMode === "fulltrain" ? 0.0056 : 0.02,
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
    const auroraStrength = Math.min(
      1.0,
      Math.max(
        b.auroraBase,
        s.weather === "aurora_storm"
          ? 0.98
          : s.weather === "clear"
          ? 0.42
          : 0.0
      )
    );
    this.auroraGroup.visible = auroraStrength > 0.05;
    this.stars.visible =
      b.starsVisible || s.weather === "clear" || s.weather === "aurora_storm";
    for (let i = 0; i < this.auroraMeshes.length; i++) {
      const m = this.auroraMeshes[i];
      const wave =
        s.weather === "aurora_storm"
          ? 0.24 + 0.16 * Math.sin(t * 1.35 + i * 1.9)
          : 0.13 + 0.1 * Math.sin(t * 0.7 + i * 2.1);
      (m.material as THREE.MeshBasicMaterial).opacity = auroraStrength * wave;
      m.position.y = 78 + i * 11 + Math.sin(t * 0.35 + i) * 4.8;
      m.position.x =
        TRAIN_TOTAL_LEN * 0.5 + (i - 1) * 68 + Math.cos(t * 0.18 + i) * 14;
    }

    // Bridge viaduct vs solid ground
    const onBridge = b.hasViaductBridge;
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

    // Scrolling recycled scenery chunks across all 7 continents
    for (const ch of this.chunks) {
      let wx = (ch.baseX - scrollM) % SPAN_X;
      if (wx < -80) wx += SPAN_X;
      ch.group.position.x = wx;
      for (const id of CONTINENT_ORDER) {
        ch.biomeGroups[id].visible = b.weights[id] > 0.2;
      }
    }

    // Monumental 3D Landmarks gliding smoothly along the horizon (-Z side)
    const landmarkX = 245 - b.localProgress * 310;
    for (const id of CONTINENT_ORDER) {
      const lm = this.landmarks.get(id);
      if (!lm) continue;
      const isCurrent = id === b.id;
      lm.visible = isCurrent;
      if (isCurrent) {
        lm.position.x = landmarkX;
        lm.position.z = CONTINENTS[id].config.landmarkZ;
      }
    }

    // 3D Weather particles wrapping around camera, STRICTLY EXCLUDED from interior hull
    let activeSnow = Math.floor(SNOW_COUNT * 0.6);
    let windBase = 10.5;
    let fallSpeed = 3.4;
    let pColor = 0xeef5fa;
    let pSize = 0.16;
    let pOpacity = 0.68;

    switch (s.weather) {
      case "whiteout":
        activeSnow = SNOW_COUNT;
        windBase = 23;
        fallSpeed = 5.8;
        pOpacity = 0.88;
        pSize = 0.18;
        break;
      case "duststorm":
        activeSnow = Math.floor(SNOW_COUNT * 0.92);
        windBase = 26;
        fallSpeed = 1.6;
        pColor = 0xd6a66c;
        pSize = 0.2;
        pOpacity = 0.72;
        break;
      case "icestorm":
        activeSnow = Math.floor(SNOW_COUNT * 0.95);
        windBase = 19;
        fallSpeed = 9.8;
        pColor = 0xc2e6f7;
        pSize = 0.14;
        pOpacity = 0.82;
        break;
      case "aurora_storm":
        activeSnow = Math.floor(SNOW_COUNT * 0.48);
        windBase = 8.5;
        fallSpeed = 2.0;
        pColor = 0x9ef0d8;
        pSize = 0.19;
        pOpacity = 0.64;
        break;
      case "coldsnap":
        activeSnow = Math.floor(SNOW_COUNT * 0.36);
        windBase = 12;
        fallSpeed = 2.6;
        pColor = 0xdaf0ff;
        pOpacity = 0.56;
        break;
      case "clear":
        activeSnow = Math.floor(SNOW_COUNT * 0.16);
        windBase = 6.5;
        fallSpeed = 1.5;
        pOpacity = 0.32;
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

      // Push particles outside the Snowpiercer interior envelope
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
  }
}
