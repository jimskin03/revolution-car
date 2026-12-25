import * as THREE from "three";
import { loadColabCarriage } from "./colabRegistry";
import { LocoInterior3D } from "./locoInterior3d";
import { attachGlbProp } from "./propsLoader";
import type { TrackSample, TrackSpline } from "./trackSpline";
import {
  CAR_HALF_W,
  CAR_LEN,
  DECK_HEIGHT,
  DOOR_HALF_Z,
  LADDER_Z,
  LOWER_Y,
  ROOF_Y,
  UPPER_Y,
  WALK_HALF_Z,
  ladderLocalX,
  simToWorldX,
  type CameraMode,
  type CarriageSnapshot,
  type SceneSnapshot,
} from "./types3d";

interface DoorPair {
  worldX: number;
  floor: 0 | 1;
  left: THREE.Object3D;
  right: THREE.Object3D;
  open: number;
  prevOpen: number;
}

interface CarriageRig {
  index: number;
  id: string;
  pivotGroup: THREE.Group;
  group: THREE.Group;
  interiorGroup: THREE.Group;
  extSealGroup: THREE.Group;
  wallNegZ: THREE.Object3D;
  wallPosZ: THREE.Object3D;
  roofShell: THREE.Object3D;
  windowMeshes: THREE.Mesh[];
  extWindowMat: THREE.MeshStandardMaterial;
  wheels: THREE.Object3D[];
  lampMats: THREE.MeshStandardMaterial[];
  beaconMat?: THREE.MeshStandardMaterial;
  muralMesh?: THREE.Mesh;
  execGlassGroup?: THREE.Group;
  seedVaultGroup?: THREE.Group;
  reactorRings?: THREE.Object3D[];
  reactorCoreMat?: THREE.MeshStandardMaterial;
  cogWheels?: THREE.Object3D[];
  bubbles?: THREE.Mesh[];
  weldingLightMat?: THREE.MeshStandardMaterial;
  tailLightMat?: THREE.MeshStandardMaterial;
  deicerMat?: THREE.MeshStandardMaterial;
  locoInterior?: LocoInterior3D;
  colabApplied: boolean;
}

interface SteamPuff {
  mesh: THREE.Mesh;
  phase: number;
  stackOffset: number;
}

function makeLintelPlaqueTex(text: string): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = 256;
  cv.height = 64;
  const ctx = cv.getContext("2d")!;
  ctx.fillStyle = "rgba(11, 15, 20, 0.92)";
  ctx.fillRect(6, 8, 244, 48);
  ctx.strokeStyle = "#c9a86a";
  ctx.lineWidth = 3;
  ctx.strokeRect(6, 8, 244, 48);
  ctx.fillStyle = "#ffe0a0";
  ctx.font = "700 26px 'IBM Plex Mono', monospace";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, 128, 33);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeChalkboard(): THREE.Mesh {
  const cv = document.createElement("canvas");
  cv.width = 256;
  cv.height = 128;
  const ctx = cv.getContext("2d")!;
  ctx.fillStyle = "#243b2f";
  ctx.fillRect(0, 0, 256, 128);
  ctx.strokeStyle = "#6a5236";
  ctx.lineWidth = 10;
  ctx.strokeRect(5, 5, 246, 118);
  ctx.strokeStyle = "rgba(180,220,175,0.65)";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(28, 66);
  ctx.quadraticCurveTo(90, 26, 150, 62);
  ctx.quadraticCurveTo(195, 86, 224, 48);
  ctx.stroke();
  ctx.fillStyle = "#e8e2d4";
  ctx.font = "600 24px 'IBM Plex Mono', monospace";
  ctx.textAlign = "center";
  ctx.fillText("THE WORLD", 128, 102);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Mesh(
    new THREE.PlaneGeometry(2.6, 1.3),
    new THREE.MeshStandardMaterial({ map: tex, roughness: 0.9 })
  );
}

function makeMuralMesh(): THREE.Mesh {
  const cv = document.createElement("canvas");
  cv.width = 512;
  cv.height = 256;
  const ctx = cv.getContext("2d")!;
  const sky = ctx.createLinearGradient(0, 0, 0, 180);
  sky.addColorStop(0, "#7fb6c9");
  sky.addColorStop(1, "#e8ecd8");
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 512, 256);
  ctx.fillStyle = "#f2df9b";
  ctx.beginPath();
  ctx.arc(360, 68, 34, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#6d9d5e";
  ctx.beginPath();
  ctx.moveTo(0, 256);
  ctx.lineTo(0, 155);
  ctx.quadraticCurveTo(160, 110, 320, 165);
  ctx.quadraticCurveTo(440, 130, 512, 150);
  ctx.lineTo(512, 256);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = "#4886a4";
  ctx.beginPath();
  ctx.moveTo(190, 256);
  ctx.quadraticCurveTo(235, 195, 290, 170);
  ctx.lineTo(318, 176);
  ctx.quadraticCurveTo(270, 205, 245, 256);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = "#2b3036";
  ctx.fillRect(60, 148, 128, 22);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(5.2, 2.3),
    new THREE.MeshStandardMaterial({
      map: tex,
      emissive: 0x3b4d38,
      emissiveIntensity: 0.25,
      roughness: 0.8,
    })
  );
  mesh.visible = false;
  return mesh;
}

function makeMeridianCrestTex(): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = 256;
  cv.height = 256;
  const ctx = cv.getContext("2d")!;
  ctx.clearRect(0, 0, 256, 256);

  // Subtle dark medallion backing
  ctx.fillStyle = "rgba(10, 14, 19, 0.88)";
  ctx.beginPath();
  ctx.arc(128, 128, 114, 0, Math.PI * 2);
  ctx.fill();

  // Outer burnished gold ring
  ctx.strokeStyle = "#e8c06e";
  ctx.lineWidth = 14;
  ctx.beginPath();
  ctx.arc(128, 128, 102, 0, Math.PI * 2);
  ctx.stroke();

  ctx.strokeStyle = "rgba(255, 226, 152, 0.55)";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.arc(128, 128, 86, 0, Math.PI * 2);
  ctx.stroke();

  // Geometric Art-Deco monogram matching the circular emblem in the reference photo
  ctx.strokeStyle = "#f2cf84";
  ctx.lineWidth = 13;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(64, 82);
  ctx.lineTo(94, 186);
  ctx.lineTo(128, 92);
  ctx.lineTo(162, 186);
  ctx.lineTo(192, 82);
  ctx.stroke();

  // Central compass pinnacle accent
  ctx.fillStyle = "#ffe39d";
  ctx.beginPath();
  ctx.moveTo(128, 52);
  ctx.lineTo(138, 88);
  ctx.lineTo(128, 78);
  ctx.lineTo(118, 88);
  ctx.closePath();
  ctx.fill();

  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class Train3D {
  readonly group = new THREE.Group();
  readonly pickMeshes: THREE.Object3D[] = [];
  readonly rigs: CarriageRig[] = [];
  private doors: DoorPair[] = [];
  private steamPuffs: SteamPuff[] = [];
  private couplingMist: Array<{ mesh: THREE.Mesh; junctionIdx: number; side: -1 | 1; phase: number; isBrake: boolean }> = [];
  private brakeSparks: THREE.Points;
  private brakeSparkMat: THREE.PointsMaterial;
  private brakeSparkPos: Float32Array;
  private brakeSparkSeeds: Float32Array;
  private interiorLights: THREE.PointLight[] = [];
  private lanternLight: THREE.PointLight;
  private headlightCenter: THREE.Mesh;
  private headlightL: THREE.Mesh;
  private headlightR: THREE.Mesh;
  private onDoorEvent?: (open: boolean) => void;
  private carCount = 10;
  private crestMat: THREE.MeshBasicMaterial;
  private tmpVec = new THREE.Vector3();
  private tmpCamLocal = new THREE.Vector3();
  private tmpTurbQuat = new THREE.Quaternion();
  private tmpTurbAxis = new THREE.Vector3(1, 0, 0);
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

  // Shared obsidian matte-gunmetal Snowpiercer materials (matching reference photo)
  private steelDark = new THREE.MeshStandardMaterial({ color: 0x0b0f14, roughness: 0.44, metalness: 0.80 });
  private steelMid = new THREE.MeshStandardMaterial({ color: 0x151b23, roughness: 0.42, metalness: 0.78 });
  private steelBrushed = new THREE.MeshStandardMaterial({ color: 0x5c6874, roughness: 0.30, metalness: 0.88 });
  private bellowsMat = new THREE.MeshStandardMaterial({ color: 0x0b0e12, roughness: 0.84, metalness: 0.32 });
  private brassMat = new THREE.MeshStandardMaterial({ color: 0xd6a856, roughness: 0.28, metalness: 0.88 });
  private snowMat = new THREE.MeshStandardMaterial({ color: 0xe2eaf2, roughness: 0.92, metalness: 0.02 });
  private glassMat = new THREE.MeshStandardMaterial({
    color: 0xaad0e6,
    emissive: 0x203546,
    emissiveIntensity: 0.22,
    transparent: true,
    opacity: 0.24,
    roughness: 0.14,
    metalness: 0.28,
    side: THREE.DoubleSide,
  });
  private grateMat = new THREE.MeshStandardMaterial({ color: 0x1c2228, roughness: 0.62, metalness: 0.64 });
  private woodMat = new THREE.MeshStandardMaterial({ color: 0x3f2d1e, roughness: 0.68, metalness: 0.08 });

  constructor(
    scene: THREE.Scene,
    carriages: CarriageSnapshot[],
    onDoorEvent?: (open: boolean) => void
  ) {
    this.onDoorEvent = onDoorEvent;
    this.carCount = carriages.length;
    this.crestMat = new THREE.MeshBasicMaterial({
      map: makeMeridianCrestTex(),
      transparent: true,
      depthWrite: false,
    });

    // Fixed light pool (<= 8 total scene lights): 5 interior PointLights + 1 Commander Lantern
    for (let i = 0; i < 5; i++) {
      const pl = new THREE.PointLight(0xffcb82, 2.5, 28, 1.3);
      pl.position.set(140, LOWER_Y + 2.95, 0);
      scene.add(pl);
      this.interiorLights.push(pl);
    }
    this.lanternLight = new THREE.PointLight(0xffba5c, 2.9, 13, 1.55);
    scene.add(this.lanternLight);

    // Build all 10 super-gauge Snowpiercer carriages articulated via pivotGroup around center
    carriages.forEach((c, idx) => {
      const rig = this.buildCarriage(c, idx, carriages.length);
      this.rigs.push(rig);
      this.group.add(rig.pivotGroup);
    });

    // Iconic Snowpiercer long-range volumetric floodlight cones parented to the locomotive rig so they curve & pitch!
    const beamGeo = new THREE.ConeGeometry(3.1, 38, 18, 1, true);
    beamGeo.rotateZ(Math.PI / 2);
    const beamMat = new THREE.MeshBasicMaterial({
      color: 0xffe4a8,
      transparent: true,
      opacity: 0.14,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const centerBeamGeo = new THREE.ConeGeometry(3.6, 48, 18, 1, true);
    centerBeamGeo.rotateZ(Math.PI / 2);
    const centerBeamMat = new THREE.MeshBasicMaterial({
      color: 0xfff0c8,
      transparent: true,
      opacity: 0.18,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const locoRig = this.rigs[this.rigs.length - 1];
    this.headlightCenter = new THREE.Mesh(centerBeamGeo, centerBeamMat);
    this.headlightCenter.position.set(CAR_LEN + 25.0, ROOF_Y + 0.10, 0);
    this.headlightCenter.rotation.z = -0.09;
    this.headlightL = new THREE.Mesh(beamGeo, beamMat);
    this.headlightL.position.set(CAR_LEN + 22.8, 2.55, -1.75);
    this.headlightR = new THREE.Mesh(beamGeo, beamMat);
    this.headlightR.position.set(CAR_LEN + 22.8, 2.55, 1.75);
    if (locoRig) {
      locoRig.group.add(this.headlightCenter, this.headlightL, this.headlightR);
    } else {
      this.group.add(this.headlightCenter, this.headlightL, this.headlightR);
    }

    // Twin locomotive exhaust stack steam plumes
    const puffGeo = new THREE.SphereGeometry(0.75, 8, 6);
    for (let i = 0; i < 18; i++) {
      const mesh = new THREE.Mesh(
        puffGeo,
        new THREE.MeshBasicMaterial({
          color: 0xdce6ec,
          transparent: true,
          opacity: 0.36,
          depthWrite: false,
        })
      );
      this.group.add(mesh);
      this.steamPuffs.push({
        mesh,
        phase: (i % 9) / 9,
        stackOffset: i < 9 ? -1.3 : 1.3,
      });
    }

    // Cold mist & pneumatic steam venting from inter-carriage couplings & undercarriage brake lines
    const mistGeo = new THREE.SphereGeometry(0.55, 7, 5);
    for (let i = 0; i < 24; i++) {
      const mesh = new THREE.Mesh(
        mistGeo,
        new THREE.MeshBasicMaterial({
          color: 0xd8e8f2,
          transparent: true,
          opacity: 0.28,
          depthWrite: false,
        })
      );
      this.group.add(mesh);
      this.couplingMist.push({
        mesh,
        junctionIdx: 1 + (i % Math.max(1, carriages.length - 1)),
        side: i % 2 === 0 ? 1 : -1,
        phase: (i * 0.37) % 1,
        isBrake: i % 3 === 0,
      });
    }

    // Undercarriage rail & emergency brake sparks (visible outside & arcing past lower windows)
    const sparkCount = 160;
    this.brakeSparkPos = new Float32Array(sparkCount * 3);
    this.brakeSparkSeeds = new Float32Array(sparkCount * 4);
    for (let i = 0; i < sparkCount; i++) {
      this.brakeSparkSeeds[i * 4 + 0] = Math.random(); // phase
      this.brakeSparkSeeds[i * 4 + 1] = Math.random(); // along-train ratio
      this.brakeSparkSeeds[i * 4 + 2] = i % 2 === 0 ? 1 : -1; // side
      this.brakeSparkSeeds[i * 4 + 3] = 0.5 + Math.random() * 0.9; // lift/speed variance
    }
    const sparkGeo = new THREE.BufferGeometry();
    sparkGeo.setAttribute("position", new THREE.BufferAttribute(this.brakeSparkPos, 3));
    this.brakeSparkMat = new THREE.PointsMaterial({
      color: 0xffa642,
      size: 0.28,
      transparent: true,
      opacity: 0.92,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.brakeSparks = new THREE.Points(sparkGeo, this.brakeSparkMat);
    this.brakeSparks.frustumCulled = false;
    this.brakeSparks.visible = false;
    this.group.add(this.brakeSparks);
  }

  private buildCarriage(c: CarriageSnapshot, idx: number, total: number): CarriageRig {
    const isLoco = c.id === "loco";
    const isRear = idx === 0;
    const pivotGroup = new THREE.Group();
    pivotGroup.position.x = (idx + 0.5) * CAR_LEN;
    const group = new THREE.Group();
    group.position.x = -CAR_LEN * 0.5;
    pivotGroup.add(group);

    // Separate interior-only group hidden completely in fulltrain exterior view
    const interiorGroup = new THREE.Group();
    interiorGroup.name = "Interior_Group";
    group.add(interiorGroup);

    // Opaque interior seal plates shown ONLY in fulltrain mode so no gaps leak light
    const extSealGroup = new THREE.Group();
    extSealGroup.name = "Exterior_Seal";
    extSealGroup.visible = false;
    group.add(extSealGroup);

    // Unified obsidian matte-gunmetal hull matching the reference photo across all 10 carriages
    const hullColor = new THREE.Color(0x141920).lerp(new THREE.Color(c.color), 0.14);
    const hullMat = new THREE.MeshStandardMaterial({
      color: hullColor,
      roughness: 0.44,
      metalness: 0.78,
    });
    const innerMat = new THREE.MeshStandardMaterial({
      color:
        c.id === "exec"
          ? 0x261e18
          : c.id === "medical"
          ? 0x3b4d48
          : c.id === "agri"
          ? 0x223320
          : 0x1d1f22,
      roughness: 0.68,
      metalness: 0.18,
    });
    const floorMat = new THREE.MeshStandardMaterial({
      color: c.id === "exec" ? 0x1b1612 : c.id === "medical" ? 0x333e3c : 0x17181a,
      roughness: 0.30,
      metalness: 0.36,
    });

    // Opaque exterior lit frosted window material (warm golden amber vs crisp cool ice contrast matching Panel 1!)
    const isCoolCar = c.id === "medical" || c.id === "water" || c.id === "security";
    const winGlowHex = isCoolCar ? 0xd8f1ff : 0xffd27a;
    const extWindowMat = new THREE.MeshStandardMaterial({
      color: isCoolCar ? 0x355064 : 0x4b3818,
      emissive: new THREE.Color(winGlowHex),
      emissiveIntensity: c.power > 0 ? 0.78 : 0.04,
      transparent: false,
      opacity: 1.0,
      roughness: 0.20,
      metalness: 0.38,
      side: THREE.DoubleSide,
    });
    const windowMeshes: THREE.Mesh[] = [];

    // Separate procedural shell group so v2 Colab GPU-baked GLB replaces structural shell cleanly
    const procShellGroup = new THREE.Group();
    group.add(procShellGroup);

    // 1. Armored Chassis + Lower Ice-Deflector Skirts + Heavy Triple-Axle Wide-Gauge Bogies
    const chassisLen = isLoco ? CAR_LEN + 2.2 : CAR_LEN - 0.08;
    const chassis = new THREE.Mesh(
      new THREE.BoxGeometry(chassisLen, 0.48, CAR_HALF_W * 1.98),
      this.steelDark
    );
    chassis.position.set(chassisLen * 0.5, 0.18, 0);
    procShellGroup.add(chassis);

    // Armored lower ice-deflector skirts flanking the undercarriage between bogies
    for (const side of [-1, 1]) {
      const skirtMid = new THREE.Mesh(
        new THREE.BoxGeometry(CAR_LEN - 10.6, 0.72, 0.24),
        this.steelDark
      );
      skirtMid.position.set(CAR_LEN * 0.5, 0.06, side * (CAR_HALF_W - 0.04));
      skirtMid.rotation.x = side * -0.18;
      procShellGroup.add(skirtMid);

      // End skirt aprons shielding coupler bays
      for (const ex of [0.85, CAR_LEN - 0.85]) {
        const apron = new THREE.Mesh(
          new THREE.BoxGeometry(1.65, 0.64, 0.22),
          this.steelDark
        );
        apron.position.set(ex, 0.10, side * (CAR_HALF_W - 0.06));
        apron.rotation.x = side * -0.16;
        procShellGroup.add(apron);
      }

      // Horizontal brushed-steel skirt trim rail
      const trim = new THREE.Mesh(
        new THREE.BoxGeometry(CAR_LEN - 0.2, 0.10, 0.16),
        this.steelBrushed
      );
      trim.position.set(CAR_LEN * 0.5, LOWER_Y + 0.04, side * (CAR_HALF_W + 0.08));
      procShellGroup.add(trim);
    }

    // Heavy triple-axle wide-gauge bogies (rails at z = ±1.62)
    const wheels: THREE.Object3D[] = [];
    const wheelGeo = new THREE.CylinderGeometry(0.56, 0.56, 0.20, 18);
    wheelGeo.rotateX(Math.PI / 2);
    const hubGeo = new THREE.CylinderGeometry(0.20, 0.20, 0.28, 8);
    hubGeo.rotateX(Math.PI / 2);
    for (const bx of [3.6, CAR_LEN - 3.6]) {
      const bolster = new THREE.Mesh(
        new THREE.BoxGeometry(4.4, 0.44, 4.1),
        this.steelMid
      );
      bolster.position.set(bx, -0.06, 0);
      group.add(bolster);

      // Massive armored bogie side-frames
      for (const side of [-1, 1]) {
        const sideFrame = new THREE.Mesh(
          new THREE.BoxGeometry(4.65, 0.54, 0.26),
          this.steelDark
        );
        sideFrame.position.set(bx, -0.14, side * 1.98);
        const damperBar = new THREE.Mesh(
          new THREE.BoxGeometry(3.8, 0.16, 0.30),
          this.steelBrushed
        );
        damperBar.position.set(bx, -0.02, side * 2.02);
        group.add(sideFrame, damperBar);
      }

      for (const ax of [-1.25, 0, 1.25]) {
        const axleGroup = new THREE.Group();
        axleGroup.name = `Wheel_${wheels.length}`;
        axleGroup.position.set(bx + ax, -0.22, 0);
        const axleRod = new THREE.Mesh(
          new THREE.CylinderGeometry(0.11, 0.11, 3.55, 8).rotateX(Math.PI / 2),
          this.steelDark
        );
        axleGroup.add(axleRod);
        for (const wz of [-1.62, 1.62]) {
          const w = new THREE.Mesh(wheelGeo, this.steelMid);
          w.position.z = wz;
          const hub = new THREE.Mesh(hubGeo, this.brassMat);
          hub.position.z = wz;
          axleGroup.add(w, hub);
        }
        group.add(axleGroup);
        wheels.push(axleGroup);
      }
    }

    // Full-height corrugated armored inter-carriage bellows (widened to seal sharp hairpin bends & grades)
    if (idx < total - 1) {
      const bellowH = ROOF_Y - LOWER_Y - 0.12;
      const bellowMidY = LOWER_Y + bellowH * 0.5;
      const bellowHalfZ = CAR_HALF_W * 0.86;
      for (const rx of [-0.36, -0.18, 0.0, 0.18, 0.36]) {
        const bTop = new THREE.Mesh(
          new THREE.BoxGeometry(0.16, 0.44, bellowHalfZ * 2 + 0.18),
          this.bellowsMat
        );
        bTop.position.set(CAR_LEN + rx, ROOF_Y - 0.22, 0);
        const bL = new THREE.Mesh(
          new THREE.BoxGeometry(0.16, bellowH, 0.48),
          this.bellowsMat
        );
        bL.position.set(CAR_LEN + rx, bellowMidY, -bellowHalfZ);
        const bR = bL.clone();
        bR.position.z = bellowHalfZ;
        group.add(bTop, bL, bR);
      }
      // Solid opaque seal plate visible ONLY in fulltrain mode to keep interior hidden
      const sealPlate = new THREE.Mesh(
        new THREE.BoxGeometry(0.88, bellowH + 0.12, bellowHalfZ * 2),
        this.bellowsMat
      );
      sealPlate.position.set(CAR_LEN, bellowMidY, 0);
      extSealGroup.add(sealPlate);
    }

    // Rear solid seal backup for exterior view
    if (isRear) {
      const rearSeal = new THREE.Mesh(
        new THREE.BoxGeometry(0.28, ROOF_Y - LOWER_Y, CAR_HALF_W * 1.96),
        hullMat
      );
      rearSeal.position.set(-0.08, (ROOF_Y + LOWER_Y) * 0.5, 0);
      extSealGroup.add(rearSeal);
    }

    // 2. Lower deck floor + central runner grate + clickable collider (inside interiorGroup)
    const loFloor = new THREE.Mesh(
      new THREE.BoxGeometry(CAR_LEN - 0.12, 0.14, CAR_HALF_W * 1.96),
      floorMat
    );
    loFloor.position.set(CAR_LEN * 0.5, LOWER_Y - 0.07, 0);
    procShellGroup.add(loFloor);

    const loRunner = new THREE.Mesh(
      new THREE.BoxGeometry(CAR_LEN - 0.3, 0.025, 2.75),
      this.grateMat
    );
    loRunner.position.set(CAR_LEN * 0.5, LOWER_Y + 0.022, 0);
    interiorGroup.add(loRunner);
    for (const tz of [-1.38, 1.38]) {
      const strip = new THREE.Mesh(
        new THREE.BoxGeometry(CAR_LEN - 0.3, 0.03, 0.08),
        this.brassMat
      );
      strip.position.set(CAR_LEN * 0.5, LOWER_Y + 0.028, tz);
      interiorGroup.add(strip);
    }

    const loHit = new THREE.Mesh(
      new THREE.PlaneGeometry(CAR_LEN - 0.2, WALK_HALF_Z * 2 + 0.6).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    loHit.position.set(CAR_LEN * 0.5, LOWER_Y + 0.03, 0);
    loHit.userData = { clickKind: "floor", floor: 0, carIdx: idx };
    interiorGroup.add(loHit);
    this.pickMeshes.push(loHit);

    // 3. Upper deck mezzanine slab with framed ladder hatch cutout around LADDER_Z = -1.92
    const lx = ladderLocalX(idx);
    const hatchHalfX = 0.72;
    const upY = UPPER_Y - 0.08;
    const slabHalfZ = CAR_HALF_W * 0.96;
    const seg1Len = lx - hatchHalfX;
    if (seg1Len > 0.2) {
      const s1 = new THREE.Mesh(
        new THREE.BoxGeometry(seg1Len, 0.16, slabHalfZ * 2),
        floorMat
      );
      s1.position.set(seg1Len * 0.5, upY, 0);
      interiorGroup.add(s1);
    }
    const upperEndX = isLoco ? CAR_LEN - 0.8 : CAR_LEN;
    const seg2Start = lx + hatchHalfX;
    const seg2Len = upperEndX - seg2Start;
    if (isLoco) {
      // Aft solid upper deck up to x = 5.4
      const aftEnd = 5.4;
      const aftLen = aftEnd - seg2Start;
      if (aftLen > 0.2) {
        const sAft = new THREE.Mesh(
          new THREE.BoxGeometry(aftLen, 0.16, slabHalfZ * 2),
          floorMat
        );
        sAft.position.set(seg2Start + aftLen * 0.5, upY, 0);
        interiorGroup.add(sAft);
      }

      // Smoked tempered-glass skybridge (x = 5.4..11.4, z = -1.62..+1.62) overlooking lower reactor cathedral
      const skyLen = 6.0;
      const skyGlass = new THREE.Mesh(
        new THREE.BoxGeometry(skyLen, 0.10, 3.24),
        new THREE.MeshStandardMaterial({
          color: 0x7cb0c8,
          emissive: 0x162e3d,
          emissiveIntensity: 0.22,
          transparent: true,
          opacity: 0.24,
          roughness: 0.12,
          metalness: 0.35,
        })
      );
      skyGlass.position.set(5.4 + skyLen * 0.5, upY + 0.02, 0);
      interiorGroup.add(skyGlass);

      // Solid steel balcony ledges supporting nav_map (port) & crew alcove (starboard) — leaving open shafts over Reactor Core & Coolant!
      const navBalc = new THREE.Mesh(
        new THREE.BoxGeometry(3.2, 0.16, slabHalfZ - 1.62),
        floorMat
      );
      navBalc.position.set(8.8, upY, -(1.62 + (slabHalfZ - 1.62) * 0.5));
      const crewBalc = new THREE.Mesh(
        new THREE.BoxGeometry(2.2, 0.16, slabHalfZ - 1.62),
        floorMat
      );
      crewBalc.position.set(6.5, upY, 1.62 + (slabHalfZ - 1.62) * 0.5);
      interiorGroup.add(navBalc, crewBalc);

      // Forward Command Bridge solid floor slab (x = 11.4..upperEndX)
      const fwdStart = 11.4;
      const fwdLen = upperEndX - fwdStart;
      if (fwdLen > 0.2) {
        const sFwd = new THREE.Mesh(
          new THREE.BoxGeometry(fwdLen, 0.16, slabHalfZ * 2),
          floorMat
        );
        sFwd.position.set(fwdStart + fwdLen * 0.5, upY, 0);
        interiorGroup.add(sFwd);
      }
      // Small support ledge under Tannoy booth right at x=11.4
      const tanLedge = new THREE.Mesh(
        new THREE.BoxGeometry(1.6, 0.16, slabHalfZ - 1.62),
        floorMat
      );
      tanLedge.position.set(11.4, upY, 1.62 + (slabHalfZ - 1.62) * 0.5);
      interiorGroup.add(tanLedge);
    } else if (seg2Len > 0.2) {
      const s2 = new THREE.Mesh(
        new THREE.BoxGeometry(seg2Len, 0.16, slabHalfZ * 2),
        floorMat
      );
      s2.position.set(seg2Start + seg2Len * 0.5, upY, 0);
      interiorGroup.add(s2);
    }
    // Front bridge slab covering z in [-1.30, +slabHalfZ]
    const frontMinZ = -1.30;
    const frontDepth = slabHalfZ - frontMinZ;
    const hatchBridge = new THREE.Mesh(
      new THREE.BoxGeometry(hatchHalfX * 2, 0.16, frontDepth),
      floorMat
    );
    hatchBridge.position.set(lx, upY, frontMinZ + frontDepth * 0.5);
    interiorGroup.add(hatchBridge);

    // Back strip covering z in [-slabHalfZ, -2.30]
    const backMaxZ = -2.30;
    const backDepth = Math.max(0.2, backMaxZ - -slabHalfZ);
    const backStrip = new THREE.Mesh(
      new THREE.BoxGeometry(hatchHalfX * 2, 0.16, backDepth),
      floorMat
    );
    backStrip.position.set(lx, upY, -slabHalfZ + backDepth * 0.5);
    interiorGroup.add(backStrip);

    // Brass safety railing around ladder hatch
    const railL = new THREE.Mesh(new THREE.BoxGeometry(0.07, 1.0, 0.07), this.brassMat);
    railL.position.set(lx - hatchHalfX, UPPER_Y + 0.5, frontMinZ + 0.04);
    const railR = railL.clone();
    railR.position.x = lx + hatchHalfX;
    const railBar = new THREE.Mesh(
      new THREE.BoxGeometry(hatchHalfX * 2, 0.07, 0.07),
      this.brassMat
    );
    railBar.position.set(lx, UPPER_Y + 0.96, frontMinZ + 0.04);
    interiorGroup.add(railL, railR, railBar);

    if (!isLoco) {
      const upRunner = new THREE.Mesh(
        new THREE.BoxGeometry(upperEndX - 0.4, 0.025, 2.55),
        this.grateMat
      );
      upRunner.position.set(upperEndX * 0.5, UPPER_Y + 0.025, 0.12);
      interiorGroup.add(upRunner);
    }

    const upHit = new THREE.Mesh(
      new THREE.PlaneGeometry(upperEndX - 0.3, WALK_HALF_Z * 2 + 0.6).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    upHit.position.set(upperEndX * 0.5, UPPER_Y + 0.03, 0);
    upHit.userData = { clickKind: "floor", floor: 1, carIdx: idx };
    interiorGroup.add(upHit);
    this.pickMeshes.push(upHit);

    // 4. Tall 13-rung Steel Ladder spanning 3.60m DECK_HEIGHT
    const ladderGroup = new THREE.Group();
    const ladderH = DECK_HEIGHT + 0.85;
    const lRailL = new THREE.Mesh(
      new THREE.CylinderGeometry(0.045, 0.045, ladderH, 8),
      this.brassMat
    );
    lRailL.position.set(lx - 0.38, LOWER_Y + ladderH * 0.5 - 0.04, LADDER_Z);
    const lRailR = lRailL.clone();
    lRailR.position.x = lx + 0.38;
    ladderGroup.add(lRailL, lRailR);
    for (let r = 0; r < 13; r++) {
      const rung = new THREE.Mesh(
        new THREE.CylinderGeometry(0.028, 0.028, 0.76, 6).rotateZ(Math.PI / 2),
        this.steelMid
      );
      rung.position.set(lx, LOWER_Y + 0.28 + r * 0.30, LADDER_Z);
      ladderGroup.add(rung);
    }
    const marker = new THREE.Mesh(
      new THREE.RingGeometry(0.36, 0.49, 18).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0xffb84d, transparent: true, opacity: 0.58 })
    );
    marker.position.set(lx, LOWER_Y + 0.032, LADDER_Z + 0.52);
    ladderGroup.add(marker);
    interiorGroup.add(ladderGroup);

    const ladHit = new THREE.Mesh(
      new THREE.BoxGeometry(1.2, DECK_HEIGHT + 0.6, 1.1),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    ladHit.position.set(lx, LOWER_Y + DECK_HEIGHT * 0.5 + 0.2, LADDER_Z + 0.15);
    ladHit.userData = { clickKind: "ladder", carIdx: idx };
    interiorGroup.add(ladHit);
    this.pickMeshes.push(ladHit);

    // 5. Photo-accurate Obsidian Armored Side Walls (9-bay passenger windows vs solid armored locomotive flank)
    const buildSideWall = (side: -1 | 1, name: string) => {
      const zPos = side * CAR_HALF_W;
      const wg = new THREE.Group();
      wg.name = name;
      const wallLen = isLoco ? CAR_LEN - 0.8 : CAR_LEN;
      const cx = wallLen * 0.5;
      const eaveH = 0.86;
      const eaveTilt = side * Math.atan2(0.46, 0.72);

      if (isLoco) {
        // Solid obsidian locomotive armor flank with louver vents + 2 compact aft engineering windows (Panel 1!)
        const loArmor = new THREE.Mesh(
          new THREE.BoxGeometry(wallLen, 3.60, 0.30),
          hullMat
        );
        loArmor.position.set(cx, LOWER_Y + 1.80, zPos);

        const aftTop = new THREE.Mesh(new THREE.BoxGeometry(2.10, 3.00, 0.30), hullMat);
        aftTop.position.set(1.05, UPPER_Y + 1.50, zPos);
        const aftSill = new THREE.Mesh(new THREE.BoxGeometry(3.10, 1.00, 0.30), hullMat);
        aftSill.position.set(3.65, UPPER_Y + 0.50, zPos);
        const aftHdr = new THREE.Mesh(new THREE.BoxGeometry(3.10, 0.90, 0.30), hullMat);
        aftHdr.position.set(3.65, ROOF_Y - 0.80, zPos);
        const fwdArmor = new THREE.Mesh(new THREE.BoxGeometry(12.00, 3.00, 0.32), hullMat);
        fwdArmor.position.set(11.20, UPPER_Y + 1.50, zPos);

        const win = new THREE.Mesh(new THREE.BoxGeometry(3.08, 1.44, 0.08), this.glassMat);
        win.position.set(3.65, UPPER_Y + 1.72, zPos);
        windowMeshes.push(win);
        const wMull = new THREE.Mesh(new THREE.BoxGeometry(0.18, 1.48, 0.30), this.steelDark);
        wMull.position.set(3.65, UPPER_Y + 1.72, zPos);

        wg.add(loArmor, aftTop, aftSill, aftHdr, fwdArmor, win, wMull);

        // Recessed industrial louver exhaust vents
        for (const lxPos of [6.8, 9.6, 12.6, 15.2]) {
          const frame = new THREE.Mesh(new THREE.BoxGeometry(1.95, 2.55, 0.10), this.steelDark);
          frame.position.set(lxPos, UPPER_Y + 0.65, zPos + side * 0.14);
          wg.add(frame);
          for (let sl = 0; sl < 7; sl++) {
            const slat = new THREE.Mesh(new THREE.BoxGeometry(1.76, 0.11, 0.08), this.steelBrushed);
            slat.position.set(lxPos, UPPER_Y - 0.35 + sl * 0.32, zPos + side * 0.17);
            wg.add(slat);
          }
        }

        // Heavy vertical armor panel buttress ribs
        const ribH = ROOF_Z_LEN(ROOF_Y, LOWER_Y);
        for (const rx of [0.18, 5.3, 8.2, 11.1, 14.0, 17.0]) {
          const rib = new THREE.Mesh(new THREE.BoxGeometry(0.34, ribH, 0.38), this.steelDark);
          rib.position.set(rx, LOWER_Y + ribH * 0.5, zPos + side * 0.08);
          wg.add(rib);
        }
      } else {
        // Double-deck obsidian passenger flank with 9 crisp framed rectangular window bays per deck
        const bayCount = 9;
        const skirt = new THREE.Mesh(new THREE.BoxGeometry(wallLen, 1.20, 0.26), hullMat);
        skirt.position.set(cx, LOWER_Y + 0.60, zPos);

        const midBand = new THREE.Mesh(new THREE.BoxGeometry(wallLen, 1.24, 0.28), hullMat);
        midBand.position.set(cx, UPPER_Y - 0.18, zPos);

        const topBand = new THREE.Mesh(new THREE.BoxGeometry(wallLen, 0.58, 0.26), hullMat);
        topBand.position.set(cx, ROOF_Y - 0.88, zPos);

        wg.add(skirt, midBand, topBand);

        const ribH = ROOF_Z_LEN(ROOF_Y, LOWER_Y);
        for (const ex of [0.14, wallLen - 0.14]) {
          const endRib = new THREE.Mesh(new THREE.BoxGeometry(0.30, ribH, 0.36), this.steelDark);
          endRib.position.set(ex, LOWER_Y + ribH * 0.5, zPos + side * 0.05);
          wg.add(endRib);
        }

        for (let b = 1; b < bayCount; b++) {
          const mx = (b / bayCount) * wallLen;
          const isMajor = b % 3 === 0;
          const mW = isMajor ? 0.26 : 0.14;
          const mD = isMajor ? 0.34 : 0.24;
          const mull = new THREE.Mesh(new THREE.BoxGeometry(mW, ribH, mD), this.steelDark);
          mull.position.set(mx, LOWER_Y + ribH * 0.5, zPos + side * (isMajor ? 0.04 : 0.01));
          wg.add(mull);
          if (isMajor) {
            const mEave = new THREE.Mesh(new THREE.BoxGeometry(mW + 0.02, eaveH, 0.36), this.steelDark);
            mEave.position.set(mx, ROOF_Y - 0.34, zPos - side * 0.21);
            mEave.rotation.x = eaveTilt;
            wg.add(mEave);
          }
        }

        // Continuous recessed panoramic window ribbons with crisp steel sills & headers
        for (const wy of [LOWER_Z_WIN(LOWER_Y), UPPER_Z_WIN(UPPER_Y)]) {
          const win = new THREE.Mesh(new THREE.BoxGeometry(wallLen - 0.32, 1.54, 0.07), this.glassMat);
          win.position.set(cx, wy, zPos);
          wg.add(win);
          windowMeshes.push(win);

          const sill = new THREE.Mesh(new THREE.BoxGeometry(wallLen - 0.10, 0.08, 0.32), this.steelBrushed);
          sill.position.set(cx, wy - 0.79, zPos + side * 0.03);
          const hdr = new THREE.Mesh(new THREE.BoxGeometry(wallLen - 0.10, 0.08, 0.30), this.steelDark);
          hdr.position.set(cx, wy + 0.79, zPos + side * 0.02);
          wg.add(sill, hdr);
        }
      }

      // Shared brushed-steel beltline, Art-Deco gold brow pinstripe & rounded tumblehome eave
      const belt = new THREE.Mesh(new THREE.BoxGeometry(wallLen + 0.04, 0.14, 0.09), this.steelBrushed);
      belt.position.set(cx, UPPER_Y - 0.04, zPos + side * 0.15);
      const pinMid = new THREE.Mesh(new THREE.BoxGeometry(wallLen + 0.04, 0.04, 0.06), this.brassMat);
      pinMid.position.set(cx, UPPER_Y - 0.16, zPos + side * 0.16);
      const pinBrow = new THREE.Mesh(new THREE.BoxGeometry(wallLen + 0.06, 0.06, 0.08), this.brassMat);
      pinBrow.position.set(cx, ROOF_Y - 0.62, zPos + side * 0.13);
      const eave = new THREE.Mesh(new THREE.BoxGeometry(wallLen + 0.02, eaveH, 0.28), this.steelDark);
      eave.position.set(cx, ROOF_Y - 0.34, zPos - side * 0.23);
      eave.rotation.x = eaveTilt;
      wg.add(belt, pinMid, pinBrow, eave);

      return wg;
    };

    const ROOF_Z_LEN = (ry: number, ly: number) => ry - ly - 0.62;
    const LOWER_Z_WIN = (ly: number) => ly + 2.02;
    const UPPER_Z_WIN = (uy: number) => uy + 1.66;

    const wallNegZ = buildSideWall(-1, "Wall_NegZ");
    const wallPosZ = buildSideWall(1, "Wall_PosZ");
    procShellGroup.add(wallNegZ, wallPosZ);

    // 6. Sleek Low-Profile Aerodynamic Roof Shell (matches Panel 1 curved roofline)
    const roofShell = new THREE.Group();
    roofShell.name = "Roof_Shell";
    const roofLen = isLoco ? CAR_LEN - 0.8 : CAR_LEN + 0.16;
    const crownW = (CAR_HALF_W - 0.36) * 2;

    const roofPanel = new THREE.Mesh(new THREE.BoxGeometry(roofLen, 0.24, crownW), this.steelDark);
    roofPanel.position.set(roofLen * 0.5, ROOF_Y + 0.10, 0);
    const roofFairing = new THREE.Mesh(new THREE.BoxGeometry(roofLen + 0.04, 0.26, crownW - 1.35), hullMat);
    roofFairing.position.set(roofLen * 0.5, ROOF_Y + 0.30, 0);
    roofShell.add(roofPanel, roofFairing);

    // Low flush HVAC cowlings
    for (const vx of [4.5, 13.0]) {
      if (isLoco && vx > 11.5) continue;
      const vent = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.20, 1.8), this.steelBrushed);
      vent.position.set(vx, ROOF_Y + 0.48, 0);
      roofShell.add(vent);
    }

    // Crisp wind-swept shoulder snowdrifts hugging the roof ledges
    for (const side of [-1, 1]) {
      const snowCap = new THREE.Mesh(new THREE.BoxGeometry(roofLen * 0.90, 0.10, 1.25), this.snowMat);
      snowCap.position.set(roofLen * 0.48, ROOF_Y + 0.25, side * (CAR_HALF_W - 1.32));
      roofShell.add(snowCap);
    }

    if (c.id === "agri" || c.id === "exec") {
      const panel = new THREE.Mesh(
        new THREE.BoxGeometry(6.4, 0.08, 2.5),
        new THREE.MeshStandardMaterial({ color: 0x162b42, roughness: 0.24, metalness: 0.72 })
      );
      panel.position.set(9.0, ROOF_Y + 0.50, 0);
      panel.rotation.x = 0.16;
      roofShell.add(panel);
    }
    if (c.id === "exec") {
      const dish = new THREE.Mesh(
        new THREE.SphereGeometry(0.95, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.45),
        this.steelBrushed
      );
      dish.position.set(14.5, ROOF_Y + 0.95, 0);
      dish.rotation.x = -0.6;
      roofShell.add(dish);
    }
    procShellGroup.add(roofShell);

    // 7. End Bulkheads & Sliding Armored Doors (2.30m wide on BOTH decks)
    const buildBulkhead = (xLocal: number, hasDoor: boolean) => {
      for (const floor of [0, 1] as const) {
        const fy = floor === 1 ? UPPER_Y : LOWER_Y;
        const h = DECK_HEIGHT - 0.05;
        if (hasDoor) {
          const sideW = CAR_HALF_W - DOOR_HALF_Z;
          const bL = new THREE.Mesh(
            new THREE.BoxGeometry(0.22, h, sideW),
            innerMat
          );
          bL.position.set(xLocal, fy + h * 0.5, -(DOOR_HALF_Z + sideW * 0.5));
          const bR = bL.clone();
          bR.position.z = DOOR_HALF_Z + sideW * 0.5;
          const doorOpenH = 2.75;
          const headerH = h - doorOpenH;
          const header = new THREE.Mesh(
            new THREE.BoxGeometry(0.24, headerH, DOOR_HALF_Z * 2 + 0.14),
            this.steelDark
          );
          header.position.set(xLocal, fy + doorOpenH + headerH * 0.5, 0);
          procShellGroup.add(bL, bR, header);

          for (const dz of [-DOOR_HALF_Z, DOOR_HALF_Z]) {
            const post = new THREE.Mesh(
              new THREE.BoxGeometry(0.28, doorOpenH, 0.12),
              this.brassMat
            );
            post.position.set(xLocal, fy + doorOpenH * 0.5, dz);
            procShellGroup.add(post);
          }

          if (xLocal === 0) {
            const dMat = new THREE.MeshStandardMaterial({
              color: 0x3b464f,
              roughness: 0.42,
              metalness: 0.76,
            });
            const dL = new THREE.Mesh(
              new THREE.BoxGeometry(0.10, doorOpenH, DOOR_HALF_Z + 0.02),
              dMat
            );
            dL.position.set(xLocal, fy + doorOpenH * 0.5, -DOOR_HALF_Z * 0.5);
            const dR = dL.clone();
            dR.position.z = DOOR_HALF_Z * 0.5;
            interiorGroup.add(dL, dR);
            this.doors.push({
              worldX: idx * CAR_LEN + xLocal,
              floor,
              left: dL,
              right: dR,
              open: 0,
              prevOpen: 0,
            });
          }
        } else {
          const solid = new THREE.Mesh(
            new THREE.BoxGeometry(0.24, h, CAR_HALF_W * 2),
            hullMat
          );
          solid.position.set(xLocal, fy + h * 0.5, 0);
          procShellGroup.add(solid);
          const obsWin = new THREE.Mesh(
            new THREE.BoxGeometry(0.28, 1.35, 3.0),
            this.glassMat
          );
          obsWin.position.set(xLocal, fy + 1.95, 0);
          group.add(obsWin);
          windowMeshes.push(obsWin);
        }
      }
    };

    buildBulkhead(0, !isRear);
    if (!isLoco) {
      buildBulkhead(CAR_LEN, true);
    }

    // Rear sloped armored tail fairing & pulsing red tail bars on carriage 0 (matching Panel 1)
    let tailLightMat: THREE.MeshStandardMaterial | undefined;
    if (isRear) {
      const tailShape = new THREE.Shape();
      tailShape.moveTo(-1.65, 0.25);
      tailShape.lineTo(0.05, 0.25);
      tailShape.lineTo(0.05, ROOF_Y + 0.18);
      tailShape.lineTo(-0.65, ROOF_Y - 0.18);
      tailShape.lineTo(-1.45, UPPER_Y + 0.40);
      tailShape.closePath();
      const tailGeo = new THREE.ExtrudeGeometry(tailShape, {
        depth: CAR_HALF_W * 1.92,
        bevelEnabled: true,
        bevelThickness: 0.08,
        bevelSize: 0.06,
        bevelSegments: 2,
      });
      tailGeo.translate(0, 0, -CAR_HALF_W * 0.96);
      const tailFairing = new THREE.Mesh(tailGeo, hullMat);
      procShellGroup.add(tailFairing);

      tailLightMat = new THREE.MeshStandardMaterial({
        color: 0xff5a42,
        emissive: 0xff3b24,
        emissiveIntensity: 1.9,
      });
      for (const tz of [-2.05, 2.05]) {
        const bar = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.22, 0.72), tailLightMat);
        bar.position.set(-1.52, 2.95, tz);
        group.add(bar);
      }
    }

    // Compact flat carriage number plaques above doorway archways + circular gold Meridian crests on bulkheads
    const plaqueTex = makeLintelPlaqueTex(`${String(idx + 1).padStart(2, "0")} · ${c.short}`);
    const plaqueMat = new THREE.MeshBasicMaterial({ map: plaqueTex });
    const plaqueGeo = new THREE.PlaneGeometry(1.36, 0.28);
    const crestBackGeo = new THREE.CylinderGeometry(0.42, 0.42, 0.04, 24).rotateZ(Math.PI / 2);
    const crestRingGeo = new THREE.TorusGeometry(0.40, 0.03, 8, 24).rotateY(Math.PI / 2);
    const crestFaceGeo = new THREE.CircleGeometry(0.38, 24);
    for (const fy of [LOWER_Y + 3.15, UPPER_Y + 3.15]) {
      const crestY = fy - 1.30; // LOWER_Y + 1.85 / UPPER_Y + 1.85 matching Blender BulkCrest
      if (idx > 0) {
        const pRear = new THREE.Mesh(plaqueGeo, plaqueMat);
        pRear.position.set(0.18, fy, 0);
        pRear.rotation.y = Math.PI / 2;
        interiorGroup.add(pRear);

        const cBack = new THREE.Mesh(crestBackGeo, this.steelDark);
        cBack.position.set(0.14, crestY, -2.25);
        const cRing = new THREE.Mesh(crestRingGeo, this.brassMat);
        cRing.position.set(0.165, crestY, -2.25);
        const cFace = new THREE.Mesh(crestFaceGeo, this.crestMat);
        cFace.position.set(0.175, crestY, -2.25);
        cFace.rotation.y = Math.PI / 2;
        interiorGroup.add(cBack, cRing, cFace);
      }
      if (idx < total - 1) {
        const pFront = new THREE.Mesh(plaqueGeo, plaqueMat);
        pFront.position.set(CAR_LEN - 0.18, fy, 0);
        pFront.rotation.y = -Math.PI / 2;
        interiorGroup.add(pFront);

        const cBack = new THREE.Mesh(crestBackGeo, this.steelDark);
        cBack.position.set(CAR_LEN - 0.14, crestY, -2.25);
        const cRing = new THREE.Mesh(crestRingGeo, this.brassMat);
        cRing.position.set(CAR_LEN - 0.165, crestY, -2.25);
        const cFace = new THREE.Mesh(crestFaceGeo, this.crestMat);
        cFace.position.set(CAR_LEN - 0.175, crestY, -2.25);
        cFace.rotation.y = -Math.PI / 2;
        interiorGroup.add(cBack, cRing, cFace);
      }
    }

    // 8. Ceiling emissive lamp strips + indirect warm amber ceiling cove strips (Panels 3 & 4)
    const lampMats: THREE.MeshStandardMaterial[] = [];
    const lampGeo = new THREE.BoxGeometry(2.0, 0.09, 0.38);
    const coveGeo = new THREE.BoxGeometry(3.8, 0.06, 0.10);
    for (const lxPos of [3.5, 9.0, 14.2]) {
      if (isLoco && lxPos > 13.5) continue;
      for (const lyPos of [UPPER_Y - 0.18, ROOF_Y - 0.16]) {
        const mat = new THREE.MeshStandardMaterial({
          color: c.glow,
          emissive: c.glow,
          emissiveIntensity: c.power > 0 ? 1.5 : 0.05,
          roughness: 0.2,
        });
        lampMats.push(mat);
        const strip = new THREE.Mesh(lampGeo, mat);
        strip.position.set(lxPos, lyPos, 0);
        interiorGroup.add(strip);

        for (const side of [-1, 1]) {
          const cove = new THREE.Mesh(coveGeo, mat);
          cove.position.set(lxPos, lyPos - 0.04, side * (CAR_HALF_W - 0.45));
          interiorGroup.add(cove);
        }
      }
    }

    // 9. Interactive Carriage Action Console (skipped in Locomotive — has 10 bespoke interactive stations)
    if (!isLoco) {
      const consoleBase = new THREE.Mesh(new THREE.BoxGeometry(1.05, 1.12, 0.64), this.steelMid);
      consoleBase.position.set(CAR_LEN * 0.5, LOWER_Y + 0.56, -2.55);
      const consoleScreen = new THREE.Mesh(
        new THREE.PlaneGeometry(0.84, 0.46),
        new THREE.MeshBasicMaterial({ color: c.glow })
      );
      consoleScreen.position.set(CAR_LEN * 0.5, LOWER_Y + 1.18, -2.22);
      consoleScreen.rotation.x = -0.35;
      interiorGroup.add(consoleBase, consoleScreen);

      const actionHit = new THREE.Mesh(
        new THREE.BoxGeometry(1.3, 1.6, 0.92),
        new THREE.MeshBasicMaterial({ visible: false })
      );
      actionHit.position.set(CAR_LEN * 0.5, LOWER_Y + 0.82, -2.55);
      actionHit.userData = { clickKind: "action", carIdx: idx };
      interiorGroup.add(actionHit);
      this.pickMeshes.push(actionHit);
    }

    // 10. Distinctive 3D Interiors & Snowpiercer Locomotive Exterior Armor
    const rig: CarriageRig = {
      index: idx,
      id: c.id,
      pivotGroup,
      group,
      interiorGroup,
      extSealGroup,
      wallNegZ,
      wallPosZ,
      roofShell,
      windowMeshes,
      extWindowMat,
      wheels,
      lampMats,
      tailLightMat,
      colabApplied: false,
    };
    const procNose = this.populateInterior(rig, c, hullMat);
    if (procNose) {
      // Exterior locomotive prow/plow/visors stay outside interiorGroup so fulltrain shows solid armor
      procShellGroup.add(procNose);
    }

    // Progressive v3 Colab GPU carriage upgrade (gated to schema version >= 3 in colabRegistry.ts)
    void loadColabCarriage(c.id).then((gltf) => {
      if (!gltf || rig.colabApplied) return;
      rig.colabApplied = true;
      const root = gltf.scene.clone(true);
      const wn = root.getObjectByName("Wall_NegZ");
      const wp = root.getObjectByName("Wall_PosZ");
      const rf = root.getObjectByName("Roof_Shell");

      const innerPalette: Record<string, number> = {
        exec: 0x261e18,
        medical: 0x3b4d48,
        agri: 0x223320,
        water: 0x1d2d36,
        loco: 0x2a221c,
      };
      const floorPalette: Record<string, number> = {
        exec: 0x1b1612,
        medical: 0x333e3c,
      };
      const innerHex = innerPalette[c.id] ?? 0x1d1f22;
      const floorHex = floorPalette[c.id] ?? 0x17181a;
      const hullTint = new THREE.Color(0x141920).lerp(new THREE.Color(c.color), 0.14);

      root.traverse((obj) => {
        if (obj.name.startsWith("Lamp_") || obj.name.startsWith("LampCove_")) {
          obj.visible = false;
          return;
        }
        if ((obj as THREE.Mesh).isMesh) {
          const mesh = obj as THREE.Mesh;
          const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
          const nextMats = mats.map((m) => {
            if (!m || !(m as THREE.MeshStandardMaterial).isMeshStandardMaterial) return m;
            const sm = (m as THREE.MeshStandardMaterial).clone();
            if (/glass/i.test(sm.name)) {
              rig.windowMeshes.push(mesh);
              sm.color.setHex(0xaad0e6);
              sm.transparent = true;
              sm.opacity = 0.24;
              sm.depthWrite = false;
              sm.side = THREE.DoubleSide;
              sm.needsUpdate = true;
              return sm;
            }
            if (/headlight|emblem|glow|tail_red/i.test(sm.name)) {
              sm.needsUpdate = true;
              return sm;
            }
            if (sm.map) {
              sm.aoMap = sm.map;
              sm.aoMap.channel = 0;
              sm.aoMapIntensity = 0.45;
              sm.map = null;
            }
            if (/hull/i.test(sm.name)) sm.color.copy(hullTint);
            else if (/inner/i.test(sm.name)) sm.color.setHex(innerHex);
            else if (/floor/i.test(sm.name)) {
              sm.color.setHex(floorHex);
              sm.roughness = 0.28;
              sm.metalness = 0.36;
            } else if (/trim/i.test(sm.name)) sm.color.setHex(0x0b0f14);
            else if (/stripe/i.test(sm.name)) sm.color.setHex(0x5c6874);
            else if (/snow/i.test(sm.name)) {
              sm.color.setHex(0xe2eaf2);
              sm.roughness = 0.92;
              sm.metalness = 0.02;
            } else if (/brass/i.test(sm.name)) sm.color.setHex(0xd6a856);
            sm.needsUpdate = true;
            return sm;
          });
          mesh.material = Array.isArray(mesh.material) ? nextMats : nextMats[0];
        }
      });

      procShellGroup.visible = false;
      group.add(root);
      if (wn) rig.wallNegZ = wn;
      if (wp) rig.wallPosZ = wp;
      if (rf) rig.roofShell = rf;
    });

    return rig;
  }

  private populateInterior(
    rig: CarriageRig,
    c: CarriageSnapshot,
    hullMat: THREE.MeshStandardMaterial
  ): THREE.Object3D | null {
    const g = rig.interiorGroup;
    const lo = LOWER_Y;
    const up = UPPER_Y;
    const sideZ = 2.65; // wide Snowpiercer flanking bay offset
    let procNose: THREE.Object3D | null = null;

    const addTableLantern = (x: number, y: number, z: number) => {
      const base = new THREE.Mesh(
        new THREE.CylinderGeometry(0.08, 0.11, 0.06, 8),
        this.brassMat
      );
      base.position.set(x, y + 0.03, z);
      const glass = new THREE.Mesh(
        new THREE.CylinderGeometry(0.062, 0.062, 0.22, 8),
        new THREE.MeshBasicMaterial({ color: 0xffd27a })
      );
      glass.position.set(x, y + 0.17, z);
      const cap = new THREE.Mesh(
        new THREE.CylinderGeometry(0.035, 0.105, 0.07, 8),
        this.brassMat
      );
      cap.position.set(x, y + 0.315, z);
      g.add(base, glass, cap);
    };

    switch (c.id) {
      case "security": {
        attachGlbProp(g, "security-console", 1.75, [4.2, lo, -sideZ], 0);
        attachGlbProp(g, "order", 1.0, [5.8, up, sideZ], Math.PI);
        const barMat = new THREE.MeshStandardMaterial({ color: 0x7b8892, roughness: 0.4, metalness: 0.85 });
        for (const fy of [lo, up]) {
          for (let bx = 10.6; bx <= 16.4; bx += 0.55) {
            const bar = new THREE.Mesh(
              new THREE.CylinderGeometry(0.036, 0.036, DECK_HEIGHT - 0.35, 6),
              barMat
            );
            bar.position.set(bx, fy + (DECK_HEIGHT - 0.35) * 0.5, 2.08);
            g.add(bar);
          }
          const rail = new THREE.Mesh(new THREE.BoxGeometry(6.0, 0.09, 0.09), barMat);
          rail.position.set(13.5, fy + DECK_HEIGHT - 0.36, 2.08);
          g.add(rail);
        }
        rig.beaconMat = new THREE.MeshStandardMaterial({
          color: 0xff4538,
          emissive: 0xff2b1f,
          emissiveIntensity: 2.0,
        });
        const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.22, 10, 8), rig.beaconMat);
        beacon.position.set(3.2, lo + 3.12, 0);
        g.add(beacon);
        break;
      }

      case "rear": {
        for (const x of [3.5, 12.8]) {
          attachGlbProp(g, "bunk-bed", 2.25, [x, lo, sideZ], Math.PI);
          attachGlbProp(g, "bunk-bed", 2.25, [x, up, sideZ], Math.PI);
        }
        attachGlbProp(g, "cargo-crate", 1.2, [6.2, lo, -sideZ], 0.25);
        attachGlbProp(g, "cargo-crate", 1.1, [14.8, lo, -sideZ], -0.2);
        const mural = makeMuralMesh();
        mural.position.set(9.0, up + 1.85, -CAR_HALF_W + 0.22);
        g.add(mural);
        rig.muralMesh = mural;
        break;
      }

      case "residential": {
        attachGlbProp(g, "bunk-bed", 2.25, [4.2, lo, sideZ], Math.PI);
        attachGlbProp(g, "bunk-bed", 2.25, [13.2, lo, sideZ], Math.PI);
        attachGlbProp(g, "food", 0.80, [9.0, lo + 0.82, sideZ], 0);
        const tableTop = new THREE.Mesh(new THREE.BoxGeometry(3.6, 0.12, 1.25), this.woodMat);
        tableTop.position.set(9.0, lo + 0.78, sideZ);
        g.add(tableTop);
        addTableLantern(7.65, lo + 0.84, sideZ);
        addTableLantern(10.35, lo + 0.84, sideZ);
        const board = makeChalkboard();
        board.position.set(9.0, up + 1.85, -CAR_HALF_W + 0.24);
        g.add(board);
        break;
      }

      case "engineering": {
        attachGlbProp(g, "workshop-gear", 2.1, [5.4, lo, sideZ], Math.PI * 0.5);
        attachGlbProp(g, "parts", 0.95, [13.0, lo, -sideZ], 0);
        attachGlbProp(g, "workshop-gear", 1.95, [12.0, up, sideZ], 0);
        const cogs: THREE.Object3D[] = [];
        for (let k = 0; k < 2; k++) {
          const cog = new THREE.Group();
          const rim = new THREE.Mesh(
            new THREE.TorusGeometry(0.95 + k * 0.28, 0.14, 8, 18),
            this.brassMat
          );
          cog.add(rim);
          for (let s = 0; s < 6; s++) {
            const sp = new THREE.Mesh(
              new THREE.BoxGeometry(0.16, 1.9 + k * 0.52, 0.09),
              this.brassMat
            );
            sp.rotation.z = (s * Math.PI) / 3;
            cog.add(sp);
          }
          cog.position.set(6.5 + k * 2.6, up + 1.85, -CAR_HALF_W + 0.28);
          g.add(cog);
          cogs.push(cog);
        }
        rig.cogWheels = cogs;
        rig.weldingLightMat = new THREE.MeshStandardMaterial({
          color: 0xffd088,
          emissive: 0xff922e,
          emissiveIntensity: 2.0,
        });
        const weld = new THREE.Mesh(new THREE.SphereGeometry(0.18, 8, 6), rig.weldingLightMat);
        weld.position.set(13.0, lo + 1.0, -sideZ + 0.25);
        g.add(weld);
        break;
      }

      case "industrial": {
        attachGlbProp(g, "heat", 2.05, [5.8, lo, sideZ], Math.PI);
        attachGlbProp(g, "cargo-crate", 1.38, [12.6, lo, sideZ], 0.15);
        attachGlbProp(g, "parts", 1.05, [14.2, lo, -sideZ], 0.4);
        attachGlbProp(g, "cargo-crate", 1.25, [6.2, up, sideZ], -0.2);
        const furnaceGlow = new THREE.Mesh(
          new THREE.BoxGeometry(2.1, 1.4, 0.6),
          new THREE.MeshStandardMaterial({
            color: 0xffb85c,
            emissive: 0xff6e1a,
            emissiveIntensity: 1.9,
          })
        );
        furnaceGlow.position.set(5.8, lo + 1.1, -CAR_HALF_W + 0.45);
        g.add(furnaceGlow);
        break;
      }

      case "water": {
        attachGlbProp(g, "water-tank", 2.45, [4.6, lo, sideZ], 0);
        attachGlbProp(g, "water-tank", 2.45, [13.2, lo, sideZ], 0);
        attachGlbProp(g, "water", 1.0, [8.8, up, -sideZ], 0);
        const bubbles: THREE.Mesh[] = [];
        const vatMat = new THREE.MeshStandardMaterial({
          color: 0x5ab9dc,
          emissive: 0x164a66,
          emissiveIntensity: 0.4,
          transparent: true,
          opacity: 0.55,
          roughness: 0.12,
        });
        for (const vx of [4.6, 9.0, 13.4]) {
          const vat = new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0.72, 2.85, 16), vatMat);
          vat.position.set(vx, lo + 1.48, -sideZ);
          g.add(vat);
          for (let b = 0; b < 3; b++) {
            const bub = new THREE.Mesh(
              new THREE.SphereGeometry(0.09, 6, 6),
              new THREE.MeshBasicMaterial({ color: 0xe2f6ff, transparent: true, opacity: 0.78 })
            );
            bub.position.set(vx + (b - 1) * 0.24, lo + 0.45 + b * 0.75, -sideZ);
            g.add(bub);
            bubbles.push(bub);
          }
        }
        rig.bubbles = bubbles;
        break;
      }

      case "agri": {
        for (const fx of [4.2, 13.4]) {
          attachGlbProp(g, "hydro-rack", 2.45, [fx, lo, sideZ], Math.PI);
          attachGlbProp(g, "hydro-rack", 2.35, [fx, up, sideZ], Math.PI);
        }
        attachGlbProp(g, "food", 0.95, [9.0, up, -sideZ], 0);
        const growMat = new THREE.MeshBasicMaterial({ color: 0xa6ef82 });
        for (const fx of [4.2, 13.4]) {
          const strip = new THREE.Mesh(new THREE.BoxGeometry(2.9, 0.07, 0.46), growMat);
          strip.position.set(fx, lo + 3.05, sideZ);
          g.add(strip);
        }
        const seedVault = new THREE.Group();
        const vaultFrame = new THREE.Mesh(
          new THREE.BoxGeometry(2.8, 2.6, 1.2),
          new THREE.MeshStandardMaterial({
            color: 0xb7ffd2,
            emissive: 0x3ea868,
            emissiveIntensity: 0.45,
            transparent: true,
            opacity: 0.36,
          })
        );
        vaultFrame.position.set(9.0, lo + 1.3, sideZ);
        seedVault.add(vaultFrame);
        seedVault.visible = false;
        g.add(seedVault);
        rig.seedVaultGroup = seedVault;
        break;
      }

      case "medical": {
        for (const bx of [4.2, 12.8]) {
          attachGlbProp(g, "med-bed", 1.38, [bx, lo, sideZ], Math.PI * 0.5);
          attachGlbProp(g, "med-bed", 1.38, [bx, up, sideZ], Math.PI * 0.5);
        }
        attachGlbProp(g, "medicine", 1.0, [8.8, lo, -sideZ], 0);
        const crossMat = new THREE.MeshStandardMaterial({
          color: 0xff5a48,
          emissive: 0xd93c2b,
          emissiveIntensity: 0.9,
        });
        const vBar = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.90, 0.09), crossMat);
        const hBar = new THREE.Mesh(new THREE.BoxGeometry(0.90, 0.22, 0.09), crossMat);
        vBar.position.set(9.0, lo + 2.45, -CAR_HALF_W + 0.24);
        hBar.position.set(9.0, lo + 2.45, -CAR_HALF_W + 0.24);
        g.add(vBar, hBar);
        break;
      }

      case "exec": {
        attachGlbProp(g, "council-table", 1.2, [9.0, lo, sideZ], 0);
        addTableLantern(7.2, lo + 0.86, sideZ);
        addTableLantern(10.8, lo + 0.86, sideZ);
        attachGlbProp(g, "morale", 0.95, [13.5, up, -sideZ], 0);
        const trimMat = new THREE.MeshStandardMaterial({ color: 0x6e472a, roughness: 0.55 });
        for (let px = 2.5; px <= 15.5; px += 3.2) {
          const pil = new THREE.Mesh(
            new THREE.BoxGeometry(0.28, ROOF_Y - LOWER_Y - 0.3, 0.22),
            trimMat
          );
          pil.position.set(px, (ROOF_Y + LOWER_Y) * 0.5, -CAR_HALF_W + 0.20);
          g.add(pil);
        }
        const execGlass = new THREE.Group();
        const pane = new THREE.Mesh(new THREE.BoxGeometry(5.6, 2.9, 0.08), this.glassMat);
        pane.position.set(9.0, lo + 1.45, 2.04);
        execGlass.add(pane);
        execGlass.visible = false;
        g.add(execGlass);
        rig.execGlassGroup = execGlass;
        break;
      }

      case "loco": {
        // Art-Deco Brutalist Eternal Engine Sanctuary & 10 interactive stations
        rig.locoInterior = new LocoInterior3D(g, this.pickMeshes, rig.index);

        // ===== PHOTO-ACCURATE OBSIDIAN SNOWPIERCER LOCOMOTIVE EXTERIOR (Panel 2) =====
        // Starts at CAR_LEN - 0.8 = 17.2m so LocoInterior3D flywheel & helm stay unobstructed.
        const locoExt = new THREE.Group();
        locoExt.name = "Snowpiercer_Loco_Armor";
        const hoodStart = CAR_LEN - 0.8; // 17.2m
        const lensMat = new THREE.MeshBasicMaterial({ color: 0xffecc2 });

        // 1. Stepped aerodynamic sloped obsidian lower hood shield (stops at windshield sill y = 4.98)
        const hoodShape = new THREE.Shape();
        hoodShape.moveTo(hoodStart, 0.05);
        hoodShape.lineTo(22.9, 0.05);
        hoodShape.lineTo(22.75, 1.85);
        hoodShape.lineTo(22.0, 2.85);
        hoodShape.lineTo(20.6, 4.98);
        hoodShape.lineTo(hoodStart, 4.98);
        hoodShape.closePath();
        const hoodGeo = new THREE.ExtrudeGeometry(hoodShape, {
          depth: CAR_HALF_W * 1.98,
          bevelEnabled: true,
          bevelThickness: 0.10,
          bevelSize: 0.08,
          bevelSegments: 2,
        });
        hoodGeo.translate(0, 0, -CAR_HALF_W * 0.99);
        const hoodMesh = new THREE.Mesh(hoodGeo, hullMat);
        locoExt.add(hoodMesh);

        // Raised central chamfered armor shield face + longitudinal brushed-steel crease ribs on lower prow
        const lowerSlopeAngle = Math.atan2(22.0 - 20.6, 4.98 - 2.85);
        const centerShield = new THREE.Mesh(
          new THREE.BoxGeometry(0.42, 2.52, 3.55),
          this.steelDark
        );
        centerShield.position.set(21.36, 3.92, 0);
        centerShield.rotation.z = lowerSlopeAngle;
        locoExt.add(centerShield);

        for (const side of [-1, 1]) {
          const rib = new THREE.Mesh(
            new THREE.BoxGeometry(0.28, 2.65, 0.22),
            this.steelBrushed
          );
          rib.position.set(21.32, 3.92, side * 1.88);
          rib.rotation.z = lowerSlopeAngle;
          locoExt.add(rib);

          const cheek = new THREE.Mesh(
            new THREE.BoxGeometry(2.8, 2.35, 1.48),
            hullMat
          );
          cheek.position.set(21.02, 3.62, side * 2.82);
          cheek.rotation.set(side * -0.06, side * -0.22, lowerSlopeAngle * 0.90);
          locoExt.add(cheek);

          // Gold shoulder brow pinstripe running from roof edge into sloped cab brow
          const browPin = new THREE.Mesh(
            new THREE.BoxGeometry(2.4, 0.06, 0.08),
            this.brassMat
          );
          browPin.position.set(18.55, 7.28, side * (CAR_HALF_W - 0.14));
          browPin.rotation.z = -0.18;
          locoExt.add(browPin);
        }

        // 2. Sloped Panoramic Front Windshield Cab (y = 4.98..7.18, clear glass from inside!)
        const sillX = 20.55;
        const sillY = 4.98;
        const browX = 19.05;
        const browY = 7.18;
        const glassMidX = (sillX + browX) * 0.5;
        const glassMidY = (sillY + browY) * 0.5;
        const glassSlopeLen = Math.hypot(sillX - browX, browY - sillY);
        const glassSlopeAngle = Math.atan2(sillX - browX, browY - sillY);

        // Upper roof brow / visor header seamlessly meeting the cyclops searchlight pod
        const roofBrow = new THREE.Mesh(
          new THREE.BoxGeometry(2.15, 0.48, CAR_HALF_W * 1.98),
          hullMat
        );
        roofBrow.position.set(hoodStart + 1.05, 7.40, 0);
        locoExt.add(roofBrow);

        const browLip = new THREE.Mesh(
          new THREE.BoxGeometry(0.42, 0.16, CAR_HALF_W * 1.98),
          this.steelDark
        );
        browLip.position.set(browX + 0.12, browY + 0.04, 0);
        browLip.rotation.z = -0.24;
        locoExt.add(browLip);

        // Armored horizontal windshield sill beam
        const sillBeam = new THREE.Mesh(
          new THREE.BoxGeometry(0.48, 0.20, CAR_HALF_W * 1.96),
          this.steelDark
        );
        sillBeam.position.set(sillX, sillY + 0.02, 0);
        locoExt.add(sillBeam);

        // Main sloped panoramic front windshield glass screen (registered in windowMeshes for interior clarity & sealed fulltrain glow)
        const frontGlass = new THREE.Mesh(
          new THREE.BoxGeometry(0.08, glassSlopeLen - 0.08, 6.44),
          this.glassMat
        );
        frontGlass.position.set(glassMidX - 0.02, glassMidY, 0);
        frontGlass.rotation.z = glassSlopeAngle;
        locoExt.add(frontGlass);
        rig.windowMeshes.push(frontGlass);

        // Heavy sloped corner A-pillars (z = ±3.34)
        for (const side of [-1, 1]) {
          const pillar = new THREE.Mesh(
            new THREE.BoxGeometry(0.32, glassSlopeLen + 0.16, 0.34),
            this.steelDark
          );
          pillar.position.set(glassMidX, glassMidY, side * 3.34);
          pillar.rotation.z = glassSlopeAngle;
          locoExt.add(pillar);

          // Side-cheek cab triangle glass window + rear vertical post
          const sideTri = new THREE.Shape();
          sideTri.moveTo(hoodStart, sillY);
          sideTri.lineTo(sillX, sillY);
          sideTri.lineTo(browX, browY);
          sideTri.lineTo(hoodStart, browY);
          sideTri.closePath();
          const sideGlass = new THREE.Mesh(
            new THREE.ShapeGeometry(sideTri),
            this.glassMat
          );
          sideGlass.position.z = side * 3.46;
          locoExt.add(sideGlass);
          rig.windowMeshes.push(sideGlass);

          const rearPost = new THREE.Mesh(
            new THREE.BoxGeometry(0.24, browY - sillY + 0.12, 0.24),
            this.steelDark
          );
          rearPost.position.set(hoodStart + 0.08, glassMidY, side * 3.44);
          locoExt.add(rearPost);
        }

        // Two slim vertical brushed-steel windshield mullions framing panoramic bays
        for (const mz of [-1.45, 1.45]) {
          const mullion = new THREE.Mesh(
            new THREE.BoxGeometry(0.18, glassSlopeLen + 0.06, 0.12),
            this.steelBrushed
          );
          mullion.position.set(glassMidX + 0.02, glassMidY, mz);
          mullion.rotation.z = glassSlopeAngle;
          locoExt.add(mullion);
        }

        // Heavy armored windshield wipers resting along lower sill
        for (const wz of [-2.35, 0.0, 2.35]) {
          const wiper = new THREE.Mesh(
            new THREE.BoxGeometry(0.06, 1.05, 0.05),
            this.steelDark
          );
          wiper.position.set(sillX - 0.18, sillY + 0.42, wz + 0.14);
          wiper.rotation.set(0.28, 0, glassSlopeAngle);
          locoExt.add(wiper);
        }

        // 3. Flush Circular Gold Meridian Crest Medallion on lower sloped armor shield face
        const emblemGroup = new THREE.Group();
        emblemGroup.position.set(21.56, 4.04, 0);
        emblemGroup.rotation.z = lowerSlopeAngle;
        emblemGroup.scale.setScalar(0.84);
        const emblemBack = new THREE.Mesh(
          new THREE.CylinderGeometry(0.76, 0.76, 0.10, 24).rotateZ(Math.PI / 2),
          this.steelDark
        );
        const emblemRim = new THREE.Mesh(
          new THREE.TorusGeometry(0.74, 0.05, 8, 28).rotateY(Math.PI / 2),
          this.brassMat
        );
        emblemRim.position.x = 0.055;
        const emblemFace = new THREE.Mesh(
          new THREE.CircleGeometry(0.70, 28),
          this.crestMat
        );
        emblemFace.position.x = 0.065;
        emblemFace.rotation.y = Math.PI / 2;
        emblemGroup.add(emblemBack, emblemRim, emblemFace);
        locoExt.add(emblemGroup);

        // 3. Roof-crown Cyclops Searchlight Pod (x = 17.95, y = ROOF_Y + 0.32)
        const pod = new THREE.Mesh(
          new THREE.BoxGeometry(2.45, 0.92, 2.25),
          this.steelDark
        );
        pod.position.set(17.95, ROOF_Y + 0.32, 0);
        const podBrow = new THREE.Mesh(
          new THREE.BoxGeometry(0.68, 0.22, 1.95),
          this.steelBrushed
        );
        podBrow.position.set(19.05, ROOF_Y + 0.56, 0);
        podBrow.rotation.z = -0.26;
        const cycBezel = new THREE.Mesh(
          new THREE.TorusGeometry(0.36, 0.05, 8, 20).rotateY(Math.PI / 2),
          this.brassMat
        );
        cycBezel.position.set(19.22, ROOF_Y + 0.28, 0);
        const cycLens = new THREE.Mesh(
          new THREE.CylinderGeometry(0.34, 0.34, 0.18, 20).rotateZ(Math.PI / 2),
          lensMat
        );
        cycLens.position.set(19.16, ROOF_Y + 0.28, 0);
        locoExt.add(pod, podBrow, cycBezel, cycLens);

        // 4. Swept V-Slash Diagonal Emissive Headlight Bars + Twin Inner Lower Projector Bulbs
        const upAxis = new THREE.Vector3(0, 1, 0);
        for (const side of [-1, 1]) {
          const pOuter = new THREE.Vector3(21.22, 3.66, side * 3.05);
          const pInner = new THREE.Vector3(22.38, 2.48, side * 1.48);
          const dir = pInner.clone().sub(pOuter);
          const slashLen = dir.length();
          const mid = pOuter.clone().add(pInner).multiplyScalar(0.5);
          const zAxis = dir.clone().normalize();
          const xAxis = upAxis.clone().cross(zAxis).normalize();
          const yAxis = zAxis.clone().cross(xAxis);
          const basis = new THREE.Matrix4().makeBasis(xAxis, yAxis, zAxis);

          const slashGroup = new THREE.Group();
          slashGroup.position.copy(mid);
          slashGroup.quaternion.setFromRotationMatrix(basis);
          const slashBezel = new THREE.Mesh(
            new THREE.BoxGeometry(0.28, 0.22, slashLen + 0.08),
            this.steelDark
          );
          const slashLed = new THREE.Mesh(
            new THREE.BoxGeometry(0.34, 0.10, slashLen * 0.96),
            lensMat
          );
          slashGroup.add(slashBezel, slashLed);
          locoExt.add(slashGroup);

          const lampHousing = new THREE.Mesh(
            new THREE.CylinderGeometry(0.28, 0.28, 0.24, 16).rotateZ(Math.PI / 2),
            this.steelDark
          );
          lampHousing.position.set(22.26, 2.48, side * 1.48);
          const bulb = new THREE.Mesh(
            new THREE.CylinderGeometry(0.22, 0.22, 0.26, 16).rotateZ(Math.PI / 2),
            lensMat
          );
          bulb.position.set(22.32, 2.48, side * 1.48);
          locoExt.add(lampHousing, bulb);
        }

        // 5. Recessed 14-Bar Vertical-Slat Air Intake Grille (x = 22.32, y = 1.78)
        const grilleFrame = new THREE.Mesh(
          new THREE.BoxGeometry(0.58, 1.04, 3.62),
          this.steelDark
        );
        grilleFrame.position.set(22.32, 1.78, 0);
        const grilleRecess = new THREE.Mesh(
          new THREE.BoxGeometry(0.34, 0.84, 3.30),
          new THREE.MeshBasicMaterial({ color: 0x050709 })
        );
        grilleRecess.position.set(22.42, 1.78, 0);
        locoExt.add(grilleFrame, grilleRecess);

        const deicerMat = new THREE.MeshStandardMaterial({
          color: 0xffaa52,
          emissive: 0xff6218,
          emissiveIntensity: 1.5,
          roughness: 0.3,
        });
        rig.deicerMat = deicerMat;
        for (const dy of [-0.18, 0.18]) {
          const heatBar = new THREE.Mesh(
            new THREE.BoxGeometry(0.10, 0.08, 3.0),
            deicerMat
          );
          heatBar.position.set(22.48, 1.78 + dy, 0);
          locoExt.add(heatBar);
        }
        for (let i = 0; i < 14; i++) {
          const gz = -1.50 + (i / 13) * 3.0;
          const slat = new THREE.Mesh(
            new THREE.BoxGeometry(0.14, 0.78, 0.08),
            this.steelBrushed
          );
          slat.position.set(22.58, 1.78, gz);
          locoExt.add(slat);
        }

        // 6. Colossal Vertical-Ribbed Snow-Encrusted V-Plow Cowcatcher (16 steel strakes + snow crust)
        const plowGroup = new THREE.Group();
        const vAngle = Math.atan2(2.35, 3.25);
        for (const side of [-1, 1]) {
          const wingGroup = new THREE.Group();
          wingGroup.position.set(23.48, 0.40, side * 1.66);
          wingGroup.rotation.y = side * -vAngle;
          wingGroup.rotation.z = 0.44; // bottom edge leans forward toward +X

          const plate = new THREE.Mesh(
            new THREE.BoxGeometry(0.28, 2.20, 4.00),
            this.steelDark
          );
          wingGroup.add(plate);

          // 8 bold vertical steel rib strakes per wing = 16 cowcatcher ribs matching Panel 2
          for (let k = 0; k < 8; k++) {
            const rz = -1.72 + (k / 7) * 3.44;
            const strake = new THREE.Mesh(
              new THREE.BoxGeometry(0.28, 2.26, 0.14),
              this.steelBrushed
            );
            strake.position.set(0.16, 0.02, rz);
            wingGroup.add(strake);
          }

          // Packed snow crust along lower edge & outer cheek wedge
          const lowerSnow = new THREE.Mesh(
            new THREE.BoxGeometry(0.46, 0.56, 3.92),
            this.snowMat
          );
          lowerSnow.position.set(0.20, -0.78, 0);
          const flankSnow = new THREE.Mesh(
            new THREE.BoxGeometry(0.52, 1.10, 1.35),
            this.snowMat
          );
          flankSnow.position.set(0.24, -0.35, side * 1.28);
          wingGroup.add(lowerSnow, flankSnow);
          plowGroup.add(wingGroup);
        }

        const keel = new THREE.Mesh(
          new THREE.BoxGeometry(0.56, 2.36, 0.36),
          this.steelBrushed
        );
        keel.position.set(24.58, 0.46, 0);
        keel.rotation.z = 0.46;
        const noseSnow = new THREE.Mesh(
          new THREE.BoxGeometry(0.95, 0.50, 0.90),
          this.snowMat
        );
        noseSnow.position.set(24.82, -0.32, 0);
        plowGroup.add(keel, noseSnow);
        locoExt.add(plowGroup);

        // Interior seal backing inside extSealGroup so fulltrain exterior shows zero interior bleed
        const cockpitSeal = new THREE.Mesh(
          new THREE.BoxGeometry(0.32, ROOF_Y - LOWER_Y, CAR_HALF_W * 1.92),
          this.steelDark
        );
        cockpitSeal.position.set(hoodStart - 0.08, (ROOF_Y + LOWER_Y) * 0.5, 0);
        rig.extSealGroup.add(cockpitSeal);

        // 7. Sleek low-profile sloped roof cowling + flush angled exhaust vents behind cyclops pod
        const cowl = new THREE.Mesh(
          new THREE.BoxGeometry(3.8, 0.58, 3.6),
          this.steelDark
        );
        cowl.position.set(CAR_LEN - 4.1, ROOF_Y + 0.46, 0);
        locoExt.add(cowl);
        for (const sz of [-1.25, 1.25]) {
          const vent = new THREE.Mesh(
            new THREE.BoxGeometry(1.55, 0.24, 0.72),
            this.steelBrushed
          );
          vent.position.set(CAR_LEN - 4.2, ROOF_Y + 0.76, sz);
          vent.rotation.z = -0.14;
          locoExt.add(vent);
        }

        procNose = locoExt;
        break;
      }
    }
    return procNose;
  }

  update(
    s: SceneSnapshot,
    dt: number,
    t: number,
    camPos: THREE.Vector3,
    heroLanternPos: THREE.Vector3,
    cameraMode: CameraMode = "follow",
    track?: TrackSpline
  ): void {
    const px = simToWorldX(s.playerX);
    const brownout = s.totalPower > 16;
    const wheelAngle = s.distance * 88 + (s.started ? 0 : t * 7);

    const solidExterior = cameraMode === "fulltrain" || !s.started;
    const allowCutaway = cameraMode === "exterior" || cameraMode === "cutaway";
    const isFollowMode = cameraMode === "follow";
    const turb = s.started ? Math.max(0, Math.min(1, s.turbulenceIntensity ?? 0)) : 0;
    const isSevereTurb = s.turbulenceSeverity === "severe";
    const sparkCause =
      s.turbulenceCause === "broken_track" ||
      s.turbulenceCause === "rail_snap" ||
      s.turbulenceCause === "debris_strike";

    // Articulate every carriage pivot along the 3D curved, pitched, banked rail spline
    // plus subtle phase-offset rocking during turbulence events
    if (track) {
      for (let i = 0; i < this.rigs.length; i++) {
        const rig = this.rigs[i];
        const ts = track.sample(i * CAR_LEN + CAR_LEN * 0.5, this.tmpSample);
        rig.pivotGroup.position.copy(ts.pos);
        rig.pivotGroup.quaternion.copy(ts.quat);
        if (turb > 0.005) {
          const ph = i * 0.92;
          const vertAmp = isSevereTurb ? 0.13 : 0.045;
          const latAmp = isSevereTurb ? 0.095 : 0.032;
          const rollAmp = isSevereTurb ? 0.024 : 0.008;
          const dy =
            (Math.sin(t * 14.5 + ph) * 0.65 + Math.sin(t * 23.0 + ph * 1.3) * 0.35) *
            turb *
            vertAmp;
          const dz =
            (Math.sin(t * 11.2 + ph * 1.7) * 0.7 + Math.cos(t * 19.3 + ph) * 0.3) *
            turb *
            latAmp;
          const roll = Math.sin(t * 8.6 + ph * 1.1) * turb * rollAmp;
          rig.pivotGroup.position.addScaledVector(ts.up, dy).addScaledVector(ts.right, dz);
          this.tmpTurbQuat.setFromAxisAngle(this.tmpTurbAxis, roll);
          rig.pivotGroup.quaternion.multiply(this.tmpTurbQuat);
        }
      }
    }

    // Move Commander's lantern light (turned off in solid exterior mode to eliminate light bleed)
    this.lanternLight.position.copy(heroLanternPos);
    this.lanternLight.intensity = !solidExterior && s.started ? 2.8 + Math.sin(t * 9) * 0.22 : 0;

    // Position the 5 pooled interior PointLights around the active carriage (total lights <= 8)
    const activeCar = s.started ? s.nearCarIdx : 8;
    const activeX = (activeCar + 0.5) * CAR_LEN;
    const offsets: Array<[number, number, number]> = [
      [0, LOWER_Y + 2.95, 0],
      [0, UPPER_Y + 2.95, 0],
      [-CAR_LEN, LOWER_Y + 2.85, 0],
      [CAR_LEN, LOWER_Y + 2.85, 0],
      [CAR_LEN * 0.5, UPPER_Y + 2.8, 0],
    ];
    for (let i = 0; i < this.interiorLights.length; i++) {
      const [ox, oy, oz] = offsets[i];
      const lx = Math.max(4, Math.min(CAR_LEN * s.carriages.length - 4, activeX + ox));
      const cIdx = Math.min(s.carriages.length - 1, Math.max(0, Math.floor(lx / CAR_LEN)));
      const car = s.carriages[cIdx];
      const pl = this.interiorLights[i];
      if (track) {
        track.localToWorld(lx, oy, oz, this.tmpVec);
        pl.position.copy(this.tmpVec);
      } else {
        pl.position.set(lx, oy, oz);
      }
      if (solidExterior) {
        pl.intensity = 0;
        continue;
      }
      const flick = brownout ? 0.65 + 0.35 * Math.abs(Math.sin(t * 21 + cIdx * 5)) : 1.0;
      const turbFlick =
        turb > 0.02
          ? 1 -
            turb *
              (isSevereTurb ? 0.42 : 0.16) *
              (0.5 + 0.5 * Math.sin(t * 31 + cIdx * 4.1) * Math.sin(t * 13 + cIdx * 1.9))
          : 1.0;
      const lit = car.power > 0;
      pl.color.set(car.condition < 38 ? "#ff6848" : car.glow);
      pl.intensity = lit ? (1.9 + car.power * 0.65) * flick * turbFlick : 0.25;
    }

    // Smart Cutaway: transform camera into active carriage local coordinates so curves never invert cutaway walls
    const camLocal = track
      ? track.worldToLocalAt(camPos, activeCar, this.tmpCamLocal)
      : camPos;
    const camOutsidePosZ = camLocal.z > CAR_HALF_W + 0.12;
    const camOutsideNegZ = camLocal.z < -(CAR_HALF_W + 0.12);
    const camAboveRoof = camLocal.y > ROOF_Y + 0.9;

    for (let i = 0; i < this.rigs.length; i++) {
      const rig = this.rigs[i];
      const c = s.carriages[i];
      if (!c) continue;

      const visible = !s.started || !isFollowMode || Math.abs(i - activeCar) <= 2;
      rig.pivotGroup.visible = visible;
      if (!visible) continue;

      const lit = c.power > 0;
      const flick = brownout ? 0.65 + 0.35 * Math.abs(Math.sin(t * 23 + i * 7)) : 1;
      const carTurbFlick =
        turb > 0.02
          ? 1 -
            turb *
              (isSevereTurb ? 0.44 : 0.18) *
              (0.5 + 0.5 * Math.sin(t * 29 + i * 3.7) * Math.sin(t * 11 + i * 2.1))
          : 1;

      if (solidExterior) {
        rig.wallPosZ.visible = true;
        rig.wallNegZ.visible = true;
        rig.roofShell.visible = true;
        rig.interiorGroup.visible = false;
        rig.extSealGroup.visible = true;

        const isCoolCar = c.id === "medical" || c.id === "water" || c.id === "security";
        rig.extWindowMat.emissive.set(
          c.condition < 38 ? "#ff5c42" : isCoolCar ? "#c8ecff" : "#ffc868"
        );
        // Stronger warm amber glow cuts sharply through the cold slate blizzard & tunnel darkness
        rig.extWindowMat.emissiveIntensity = lit ? (0.82 + c.power * 0.28) * flick * carTurbFlick : 0.03;
        for (const wm of rig.windowMeshes) {
          if (wm.material !== rig.extWindowMat) wm.material = rig.extWindowMat;
        }
      } else {
        rig.interiorGroup.visible = true;
        rig.extSealGroup.visible = false;
        rig.wallPosZ.visible = !(allowCutaway && camOutsidePosZ);
        rig.wallNegZ.visible = !(allowCutaway && camOutsideNegZ);
        rig.roofShell.visible = !(allowCutaway && camAboveRoof);

        for (const wm of rig.windowMeshes) {
          if (wm.material !== this.glassMat) wm.material = this.glassMat;
        }
      }

      for (const w of rig.wheels) {
        w.rotation.z = -wheelAngle;
      }

      for (const m of rig.lampMats) {
        m.emissive.set(c.condition < 38 ? "#ff5c42" : c.glow);
        m.emissiveIntensity = lit ? (0.95 + c.power * 0.42) * flick * carTurbFlick : 0.05;
      }
      if (rig.beaconMat) {
        rig.beaconMat.emissiveIntensity = Math.sin(t * 5) > 0 ? 2.4 : 0.25;
      }
      if (rig.tailLightMat) {
        rig.tailLightMat.emissiveIntensity = 0.9 + 1.3 * (0.5 + 0.5 * Math.sin(t * 3.2));
      }
      if (rig.deicerMat) {
        rig.deicerMat.emissiveIntensity = lit ? 1.45 + Math.sin(t * 2.5) * 0.35 : 0.1;
      }
      if (rig.muralMesh) rig.muralMesh.visible = s.muralFlag;
      if (rig.execGlassGroup) rig.execGlassGroup.visible = !!c.upgradesBought[0];
      if (rig.seedVaultGroup) rig.seedVaultGroup.visible = !!c.upgradesBought[1];
      if (rig.reactorRings) {
        rig.reactorRings[0].rotation.x = t * 1.1;
        rig.reactorRings[0].rotation.y = t * 0.6;
        rig.reactorRings[1].rotation.y = -t * 1.4;
        rig.reactorRings[1].rotation.z = t * 0.8;
      }
      if (rig.reactorCoreMat) {
        rig.reactorCoreMat.emissiveIntensity = 1.6 + Math.sin(t * 3.5) * 0.7;
      }
      if (rig.cogWheels) {
        rig.cogWheels[0].rotation.z = t * 0.85;
        rig.cogWheels[1].rotation.z = -t * 0.65;
      }
      if (rig.bubbles) {
        rig.bubbles.forEach((b, bi) => {
          b.position.y = LOWER_Y + 0.45 + ((t * 0.65 + bi * 0.37) % 2.25);
        });
      }
      if (rig.weldingLightMat) {
        rig.weldingLightMat.emissiveIntensity =
          Math.sin(t * 19) * Math.sin(t * 7.3) > 0.35 ? 3.0 : 0.35;
      }
      if (rig.locoInterior) {
        rig.locoInterior.update(s, dt, t, !solidExterior && activeCar >= 8);
      }
    }

    // Animated sliding gangway doors open automatically when Commander approaches
    for (const d of this.doors) {
      d.prevOpen = d.open;
      const dist = Math.abs(px - d.worldX);
      const wantOpen = s.started && d.floor === s.floor && dist < 4.4 ? 1 : 0;
      d.open += (wantOpen - d.open) * Math.min(1, dt * 8.5);
      d.left.position.z = -DOOR_HALF_Z * 0.5 - d.open * 1.15;
      d.right.position.z = DOOR_HALF_Z * 0.5 + d.open * 1.15;

      if (s.started && !s.paused && !solidExterior && this.onDoorEvent) {
        if (d.prevOpen < 0.2 && d.open >= 0.2) this.onDoorEvent(true);
        else if (d.prevOpen > 0.8 && d.open <= 0.8) this.onDoorEvent(false);
      }
    }

    // Twin exhaust steam plumes trailing back along the curved rail spline from dorsal exhaust vents
    const hornBoost = s.locoHornPullT > 0 ? 1.55 : 1.0;
    const steamDriver = s.started ? s.steamT : t;
    const baseU = CAR_LEN * this.carCount - 4.4;
    for (const p of this.steamPuffs) {
      const ph = (steamDriver * 0.38 + p.phase) % 1;
      if (track) {
        const ts = track.sample(baseU - ph * 26.0, this.tmpSample);
        this.tmpVec
          .copy(ts.pos)
          .addScaledVector(ts.up, ROOF_Y + 0.85 + ph * 6.2 * hornBoost)
          .addScaledVector(ts.right, p.stackOffset + Math.sin(t * 1.4 + p.phase * 12) * 0.85);
        p.mesh.position.copy(this.tmpVec);
      } else {
        p.mesh.position.set(
          baseU - ph * 26.0,
          ROOF_Y + 0.85 + ph * 6.2 * hornBoost,
          p.stackOffset + Math.sin(t * 1.4 + p.phase * 12) * 0.85
        );
      }
      p.mesh.scale.setScalar((0.85 + ph * 3.8) * hornBoost);
      (p.mesh.material as THREE.MeshBasicMaterial).opacity =
        Math.min(0.62, 0.34 * hornBoost) * (1 - ph);
    }

    // Cold mist / pneumatic steam venting from inter-carriage couplings & brake lines
    // Intensifies dramatically on severe turbulence (emergency air-brake dump)
    const mistBoost = 1 + turb * (isSevereTurb ? 2.3 : 0.72);
    for (const cm of this.couplingMist) {
      const rate = cm.isBrake ? 0.95 + turb * (isSevereTurb ? 1.7 : 0.55) : 0.58 + turb * (isSevereTurb ? 0.9 : 0.35);
      const ph = (t * rate + cm.phase) % 1;
      const ju = cm.junctionIdx * CAR_LEN - (cm.isBrake ? 3.5 : 0);
      const outSpread = cm.isBrake ? 1.9 + ph * (2.4 + turb * 1.4) : 2.9 + ph * (2.6 + turb * 1.2);
      const upLift = (cm.isBrake ? 0.15 : 1.35) + ph * ((cm.isBrake ? 0.65 : 1.45) + turb * 0.9);
      if (track) {
        const ts = track.sample(ju - ph * (5.2 + turb * 2.5), this.tmpSample);
        this.tmpVec
          .copy(ts.pos)
          .addScaledVector(ts.right, cm.side * outSpread)
          .addScaledVector(ts.up, upLift);
        cm.mesh.position.copy(this.tmpVec);
      } else {
        cm.mesh.position.set(
          ju - ph * 5.2,
          upLift,
          cm.side * (2.6 + ph * 2.4)
        );
      }
      cm.mesh.scale.setScalar((0.6 + ph * 2.1) * (1 + turb * (isSevereTurb ? 0.85 : 0.25)));
      (cm.mesh.material as THREE.MeshBasicMaterial).opacity =
        Math.min(0.72, (cm.isBrake ? 0.24 : 0.30) * mistBoost * (1 - ph));
    }

    // Undercarriage emergency brake & broken-rail sparks arcing outside bogies & past lower windows
    const showSparks = turb > 0.05 && (isSevereTurb || sparkCause);
    this.brakeSparks.visible = showSparks;
    if (showSparks) {
      const sparkCount = this.brakeSparkSeeds.length / 4;
      const trainLen = CAR_LEN * this.carCount;
      const playerWorldX = px;
      const isWide = cameraMode === "fulltrain";
      for (let i = 0; i < sparkCount; i++) {
        const ph0 = this.brakeSparkSeeds[i * 4 + 0];
        const ratio = this.brakeSparkSeeds[i * 4 + 1];
        const side = this.brakeSparkSeeds[i * 4 + 2];
        const vel = this.brakeSparkSeeds[i * 4 + 3];
        const ph = (t * (1.8 + vel * 1.1) + ph0) % 1;
        // In interior/exterior modes, concentrate half the sparks near player's carriage window
        const uBase = !isWide && i % 2 === 0
          ? Math.max(2, Math.min(trainLen - 2, playerWorldX + (ratio - 0.5) * 26))
          : 4 + ratio * (trainLen - 8);
        const u = uBase - ph * (8.5 + vel * 6.5);
        const arcZ = side * (3.75 + ph * (1.6 + vel * 0.9));
        const arcY = -0.35 + Math.sin(ph * Math.PI) * (2.6 * vel + (isSevereTurb ? 1.1 : 0.4));
        const ix = i * 3;
        if (track) {
          const ts = track.sample(u, this.tmpSample);
          this.brakeSparkPos[ix] = ts.pos.x + ts.right.x * arcZ + ts.up.x * arcY;
          this.brakeSparkPos[ix + 1] = ts.pos.y + ts.right.y * arcZ + ts.up.y * arcY;
          this.brakeSparkPos[ix + 2] = ts.pos.z + ts.right.z * arcZ + ts.up.z * arcY;
        } else {
          this.brakeSparkPos[ix] = u;
          this.brakeSparkPos[ix + 1] = arcY;
          this.brakeSparkPos[ix + 2] = arcZ;
        }
      }
      this.brakeSparks.geometry.attributes.position.needsUpdate = true;
      this.brakeSparkMat.opacity = Math.min(0.95, 0.35 + turb * 0.65);
      this.brakeSparkMat.size = isSevereTurb ? 0.32 : 0.24;
    }

    // Apply prow searchlight mode (0 = STD, 1 = HIGH BEAM, 2 = AMBER FOG)
    const locoLit = s.carriages[s.carriages.length - 1]?.power > 0;
    this.headlightCenter.visible = locoLit;
    this.headlightL.visible = locoLit;
    this.headlightR.visible = locoLit;
    if (locoLit) {
      const hlMode = s.headlightMode ?? 0;
      const cColor = hlMode === 2 ? 0xffae38 : hlMode === 1 ? 0xf2fbff : 0xfff0c8;
      const sColor = hlMode === 2 ? 0xff9f28 : hlMode === 1 ? 0xe0f6ff : 0xffe4a8;
      const lenScale = hlMode === 1 ? 1.42 : hlMode === 2 ? 0.96 : 1.12;
      const opMult = hlMode === 1 ? 1.95 : hlMode === 2 ? 1.45 : 1.35;
      const cm = this.headlightCenter.material as THREE.MeshBasicMaterial;
      const sm = this.headlightL.material as THREE.MeshBasicMaterial;
      cm.color.setHex(cColor);
      sm.color.setHex(sColor);
      cm.opacity = Math.min(0.38, 0.22 * opMult);
      sm.opacity = Math.min(0.32, 0.17 * opMult);
      this.headlightCenter.scale.set(lenScale, hlMode === 2 ? 1.25 : 1.0, hlMode === 2 ? 1.25 : 1.0);
      this.headlightL.scale.set(lenScale, hlMode === 2 ? 1.2 : 1.0, hlMode === 2 ? 1.2 : 1.0);
      this.headlightR.scale.set(lenScale, hlMode === 2 ? 1.2 : 1.0, hlMode === 2 ? 1.2 : 1.0);
    }
  }
}
