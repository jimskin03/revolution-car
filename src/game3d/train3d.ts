import * as THREE from "three";
import { loadColabCarriage } from "./colabRegistry";
import { LocoInterior3D } from "./locoInterior3d";
import { attachGlbProp } from "./propsLoader";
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

export class Train3D {
  readonly group = new THREE.Group();
  readonly pickMeshes: THREE.Object3D[] = [];
  readonly rigs: CarriageRig[] = [];
  private doors: DoorPair[] = [];
  private steamPuffs: SteamPuff[] = [];
  private interiorLights: THREE.PointLight[] = [];
  private lanternLight: THREE.PointLight;
  private headlightCenter: THREE.Mesh;
  private headlightL: THREE.Mesh;
  private headlightR: THREE.Mesh;
  private onDoorEvent?: (open: boolean) => void;
  private carCount = 10;

  // Shared armored Snowpiercer materials
  private steelDark = new THREE.MeshStandardMaterial({ color: 0x161c22, roughness: 0.56, metalness: 0.78 });
  private steelMid = new THREE.MeshStandardMaterial({ color: 0x2f3a44, roughness: 0.48, metalness: 0.74 });
  private steelBrushed = new THREE.MeshStandardMaterial({ color: 0x5c6874, roughness: 0.36, metalness: 0.86 });
  private bellowsMat = new THREE.MeshStandardMaterial({ color: 0x111519, roughness: 0.84, metalness: 0.32 });
  private brassMat = new THREE.MeshStandardMaterial({ color: 0xc99c4e, roughness: 0.32, metalness: 0.84 });
  private snowMat = new THREE.MeshStandardMaterial({ color: 0xdce6ee, roughness: 0.92, metalness: 0.02 });
  private glassMat = new THREE.MeshStandardMaterial({
    color: 0xaad0e6,
    emissive: 0x203546,
    emissiveIntensity: 0.22,
    transparent: true,
    opacity: 0.26,
    roughness: 0.14,
    metalness: 0.28,
    side: THREE.DoubleSide,
  });
  private grateMat = new THREE.MeshStandardMaterial({ color: 0x232930, roughness: 0.68, metalness: 0.60 });
  private woodMat = new THREE.MeshStandardMaterial({ color: 0x563f2a, roughness: 0.78, metalness: 0.06 });

  constructor(
    scene: THREE.Scene,
    carriages: CarriageSnapshot[],
    onDoorEvent?: (open: boolean) => void
  ) {
    this.onDoorEvent = onDoorEvent;
    this.carCount = carriages.length;

    // Fixed light pool (<= 8 total scene lights): 5 interior PointLights + 1 Commander Lantern
    for (let i = 0; i < 5; i++) {
      const pl = new THREE.PointLight(0xffcb82, 2.5, 28, 1.3);
      pl.position.set(140, LOWER_Y + 2.95, 0);
      scene.add(pl);
      this.interiorLights.push(pl);
    }
    this.lanternLight = new THREE.PointLight(0xffba5c, 2.9, 13, 1.55);
    scene.add(this.lanternLight);

    // Build all 10 super-gauge Snowpiercer carriages along +X
    carriages.forEach((c, idx) => {
      const rig = this.buildCarriage(c, idx, carriages.length);
      this.rigs.push(rig);
      this.group.add(rig.group);
    });

    // Iconic Snowpiercer long-range volumetric floodlight cones cutting forward through the blizzard
    const beamGeo = new THREE.ConeGeometry(3.4, 38, 18, 1, true);
    beamGeo.rotateZ(Math.PI / 2);
    const beamMat = new THREE.MeshBasicMaterial({
      color: 0xffe4a8,
      transparent: true,
      opacity: 0.14,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const centerBeamGeo = new THREE.ConeGeometry(3.8, 44, 18, 1, true);
    centerBeamGeo.rotateZ(Math.PI / 2);
    const centerBeamMat = new THREE.MeshBasicMaterial({
      color: 0xfff0c8,
      transparent: true,
      opacity: 0.17,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const locoBase = CAR_LEN * carriages.length;
    this.headlightCenter = new THREE.Mesh(centerBeamGeo, centerBeamMat);
    this.headlightCenter.position.set(locoBase + 25.4, 3.2, 0);
    this.headlightL = new THREE.Mesh(beamGeo, beamMat);
    this.headlightL.position.set(locoBase + 21.8, 2.45, -2.1);
    this.headlightR = new THREE.Mesh(beamGeo, beamMat);
    this.headlightR.position.set(locoBase + 21.8, 2.45, 2.1);
    this.group.add(this.headlightCenter, this.headlightL, this.headlightR);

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
  }

  private buildCarriage(c: CarriageSnapshot, idx: number, total: number): CarriageRig {
    const isLoco = c.id === "loco";
    const isRear = idx === 0;
    const group = new THREE.Group();
    group.position.x = idx * CAR_LEN;

    // Separate interior-only group hidden completely in fulltrain exterior view
    const interiorGroup = new THREE.Group();
    interiorGroup.name = "Interior_Group";
    group.add(interiorGroup);

    // Opaque interior seal plates shown ONLY in fulltrain mode so no gaps leak light
    const extSealGroup = new THREE.Group();
    extSealGroup.name = "Exterior_Seal";
    extSealGroup.visible = false;
    group.add(extSealGroup);

    const hullColor = new THREE.Color(c.color).lerp(new THREE.Color(0x232b34), 0.28);
    const hullMat = new THREE.MeshStandardMaterial({
      color: hullColor,
      roughness: 0.56,
      metalness: 0.68,
    });
    const innerMat = new THREE.MeshStandardMaterial({
      color:
        c.id === "exec"
          ? 0x4e3322
          : c.id === "medical"
          ? 0x5c7068
          : c.id === "agri"
          ? 0x2f432b
          : 0x3b352d,
      roughness: 0.84,
      metalness: 0.14,
    });
    const floorMat = new THREE.MeshStandardMaterial({
      color: c.id === "exec" ? 0x422b1d : c.id === "medical" ? 0x4a5753 : 0x2b2824,
      roughness: 0.80,
      metalness: 0.16,
    });

    // Opaque exterior lit frosted window material (swapped onto windowMeshes in fulltrain mode)
    const extWindowMat = new THREE.MeshStandardMaterial({
      color: 0x243442,
      emissive: new THREE.Color(c.glow),
      emissiveIntensity: c.power > 0 ? 0.65 : 0.04,
      transparent: false,
      opacity: 1.0,
      roughness: 0.22,
      metalness: 0.45,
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

    // Full-height corrugated armored inter-carriage bellows
    if (idx < total - 1) {
      const bellowH = ROOF_Y - LOWER_Y - 0.12;
      const bellowMidY = LOWER_Y + bellowH * 0.5;
      const bellowHalfZ = CAR_HALF_W * 0.86;
      for (const rx of [-0.20, 0.0, 0.20]) {
        const bTop = new THREE.Mesh(
          new THREE.BoxGeometry(0.14, 0.42, bellowHalfZ * 2 + 0.16),
          this.bellowsMat
        );
        bTop.position.set(CAR_LEN + rx, ROOF_Y - 0.22, 0);
        const bL = new THREE.Mesh(
          new THREE.BoxGeometry(0.14, bellowH, 0.44),
          this.bellowsMat
        );
        bL.position.set(CAR_LEN + rx, bellowMidY, -bellowHalfZ);
        const bR = bL.clone();
        bR.position.z = bellowHalfZ;
        group.add(bTop, bL, bR);
      }
      // Solid opaque seal plate visible ONLY in fulltrain mode to keep interior hidden
      const sealPlate = new THREE.Mesh(
        new THREE.BoxGeometry(0.46, bellowH + 0.1, bellowHalfZ * 2),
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

    // 5. Snowpiercer Armored Side Walls with Tumblehome Eaves & Continuous Window Ribbons
    const buildSideWall = (side: -1 | 1, name: string) => {
      const zPos = side * CAR_HALF_W;
      const wg = new THREE.Group();
      wg.name = name;
      const wallLen = isLoco ? CAR_LEN - 0.8 : CAR_LEN;
      const cx = wallLen * 0.5;

      // Lower armored hull band
      const skirt = new THREE.Mesh(
        new THREE.BoxGeometry(wallLen, 1.25, 0.24),
        hullMat
      );
      skirt.position.set(cx, LOWER_Y + 0.625, zPos);

      // Horizontal armored mid-deck belt + brushed-steel Snowpiercer livery stripe
      const midBand = new THREE.Mesh(
        new THREE.BoxGeometry(wallLen, 1.38, 0.26),
        hullMat
      );
      midBand.position.set(cx, UPPER_Y - 0.16, zPos);

      const beltStripe = new THREE.Mesh(
        new THREE.BoxGeometry(wallLen + 0.04, 0.34, 0.10),
        this.steelBrushed
      );
      beltStripe.position.set(cx, UPPER_Y + 0.12, zPos + side * 0.14);

      const brassPin = new THREE.Mesh(
        new THREE.BoxGeometry(wallLen + 0.04, 0.06, 0.12),
        this.brassMat
      );
      brassPin.position.set(cx, UPPER_Y - 0.10, zPos + side * 0.15);

      // Upper fascia plate
      const topBand = new THREE.Mesh(
        new THREE.BoxGeometry(wallLen, 0.64, 0.24),
        hullMat
      );
      topBand.position.set(cx, ROOF_Y - 0.90, zPos);

      // Inward-canted Snowpiercer tumblehome eaves angling inward by ~0.42m to ROOF_Y
      const eaveH = 0.84;
      const eaveTilt = side * Math.atan2(0.42, 0.72);
      const eave = new THREE.Mesh(
        new THREE.BoxGeometry(wallLen + 0.02, eaveH, 0.26),
        this.steelDark
      );
      eave.position.set(cx, ROOF_Y - 0.36, zPos - side * 0.21);
      eave.rotation.x = eaveTilt;

      wg.add(skirt, midBand, beltStripe, brassPin, topBand, eave);

      // Heavy protruding external exoskeleton buttress ribs
      const ribCount = isLoco ? 5 : 6;
      for (let r = 0; r <= ribCount; r++) {
        const rx = (r / ribCount) * wallLen;
        const ribMain = new THREE.Mesh(
          new THREE.BoxGeometry(0.34, ROOF_Y - LOWER_Y - 0.68, 0.36),
          this.steelDark
        );
        ribMain.position.set(rx, LOWER_Y + (ROOF_Y - LOWER_Y - 0.68) * 0.5, zPos + side * 0.04);
        const ribEave = new THREE.Mesh(
          new THREE.BoxGeometry(0.34, 0.88, 0.38),
          this.steelDark
        );
        ribEave.position.set(rx, ROOF_Y - 0.36, zPos - side * 0.18);
        ribEave.rotation.x = eaveTilt;
        wg.add(ribMain, ribEave);
      }

      // Continuous double-deck armored panoramic window ribbons with steel mullions
      for (const wy of [LOWER_Y + 1.98, UPPER_Y + 1.68]) {
        const win = new THREE.Mesh(
          new THREE.BoxGeometry(wallLen - 0.36, 1.42, 0.08),
          this.glassMat
        );
        win.position.set(cx, wy, zPos);
        wg.add(win);
        windowMeshes.push(win);

        // Dark steel window sill & header frame
        const sill = new THREE.Mesh(
          new THREE.BoxGeometry(wallLen - 0.1, 0.10, 0.30),
          this.steelMid
        );
        sill.position.set(cx, wy - 0.72, zPos);
        const hdr = new THREE.Mesh(
          new THREE.BoxGeometry(wallLen - 0.1, 0.10, 0.30),
          this.steelDark
        );
        hdr.position.set(cx, wy + 0.72, zPos);
        wg.add(sill, hdr);

        // Secondary vertical mullions between bays
        const mCount = ribCount * 2;
        for (let m = 1; m < mCount; m++) {
          if (m % 2 === 0) continue;
          const mx = (m / mCount) * wallLen;
          const mullion = new THREE.Mesh(
            new THREE.BoxGeometry(0.11, 1.44, 0.18),
            this.steelDark
          );
          mullion.position.set(mx, wy, zPos);
          wg.add(mullion);
        }
      }

      return wg;
    };

    const wallNegZ = buildSideWall(-1, "Wall_NegZ");
    const wallPosZ = buildSideWall(1, "Wall_PosZ");
    procShellGroup.add(wallNegZ, wallPosZ);

    // 6. Vaulted Snowpiercer Roof Shell with Continuous Dorsal Armored Mechanical Spine
    const roofShell = new THREE.Group();
    roofShell.name = "Roof_Shell";
    const roofLen = isLoco ? CAR_LEN - 0.8 : CAR_LEN + 0.16;
    const crownW = (CAR_HALF_W - 0.36) * 2;

    const roofPanel = new THREE.Mesh(
      new THREE.BoxGeometry(roofLen, 0.28, crownW),
      this.steelDark
    );
    roofPanel.position.set(roofLen * 0.5, ROOF_Y + 0.12, 0);
    roofShell.add(roofPanel);

    // Continuous raised central dorsal clerestory / mechanical spine (~ROOF_Y + 0.74 => 8.39m!)
    const spineW = 2.35;
    const spine = new THREE.Mesh(
      new THREE.BoxGeometry(roofLen + 0.08, 0.62, spineW),
      this.steelMid
    );
    spine.position.set(roofLen * 0.5, ROOF_Y + 0.48, 0);
    const spineCap = new THREE.Mesh(
      new THREE.BoxGeometry(roofLen + 0.12, 0.16, spineW + 0.36),
      this.steelDark
    );
    spineCap.position.set(roofLen * 0.5, ROOF_Y + 0.80, 0);
    roofShell.add(spine, spineCap);

    // Transverse armor ribs across roof spine
    for (let rx = 1.5; rx < roofLen - 0.8; rx += 3.0) {
      const rRib = new THREE.Mesh(
        new THREE.BoxGeometry(0.26, 0.22, crownW + 0.1),
        this.steelDark
      );
      rRib.position.set(rx, ROOF_Y + 0.28, 0);
      roofShell.add(rRib);
    }

    // Shoulder snowdrifts hugging the roof ledges
    for (const side of [-1, 1]) {
      const snowCap = new THREE.Mesh(
        new THREE.BoxGeometry(roofLen * 0.90, 0.14, 1.45),
        this.snowMat
      );
      snowCap.position.set(roofLen * 0.48, ROOF_Y + 0.30, side * (CAR_HALF_W - 1.38));
      roofShell.add(snowCap);
    }

    // Ribbed radiator louver vents along dorsal spine
    for (const vx of [4.2, 11.4]) {
      if (isLoco && vx > 10.5) continue;
      const vent = new THREE.Mesh(
        new THREE.BoxGeometry(2.4, 0.34, 1.75),
        this.steelBrushed
      );
      vent.position.set(vx, ROOF_Y + 0.92, 0);
      roofShell.add(vent);
    }

    if (c.id === "agri" || c.id === "exec") {
      const panel = new THREE.Mesh(
        new THREE.BoxGeometry(6.8, 0.10, 2.8),
        new THREE.MeshStandardMaterial({ color: 0x1e3a58, roughness: 0.25, metalness: 0.7 })
      );
      panel.position.set(9.0, ROOF_Y + 0.98, 0);
      panel.rotation.x = 0.22;
      roofShell.add(panel);
    }
    if (c.id === "exec") {
      const dish = new THREE.Mesh(
        new THREE.SphereGeometry(1.15, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.45),
        this.steelBrushed
      );
      dish.position.set(14.5, ROOF_Y + 1.45, 0);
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

    // Rear pulsing red tail lights on carriage 0
    let tailLightMat: THREE.MeshStandardMaterial | undefined;
    if (isRear) {
      tailLightMat = new THREE.MeshStandardMaterial({
        color: 0xff5a42,
        emissive: 0xff3b24,
        emissiveIntensity: 1.9,
      });
      for (const tz of [-2.15, 2.15]) {
        const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.28, 10, 8), tailLightMat);
        lamp.position.set(-0.22, 2.95, tz);
        group.add(lamp);
      }
    }

    // Compact flat carriage number plaques above doorway archways on both decks
    const plaqueTex = makeLintelPlaqueTex(`${String(idx + 1).padStart(2, "0")} · ${c.short}`);
    const plaqueMat = new THREE.MeshBasicMaterial({ map: plaqueTex });
    const plaqueGeo = new THREE.PlaneGeometry(1.36, 0.28);
    for (const fy of [LOWER_Y + 3.15, UPPER_Y + 3.15]) {
      if (idx > 0) {
        const pRear = new THREE.Mesh(plaqueGeo, plaqueMat);
        pRear.position.set(0.18, fy, 0);
        pRear.rotation.y = Math.PI / 2;
        interiorGroup.add(pRear);
      }
      if (idx < total - 1) {
        const pFront = new THREE.Mesh(plaqueGeo, plaqueMat);
        pFront.position.set(CAR_LEN - 0.18, fy, 0);
        pFront.rotation.y = -Math.PI / 2;
        interiorGroup.add(pFront);
      }
    }

    // 8. Ceiling emissive lamp strips (both decks, interior only)
    const lampMats: THREE.MeshStandardMaterial[] = [];
    const lampGeo = new THREE.BoxGeometry(2.0, 0.09, 0.38);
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

    // Progressive v2 Colab GPU carriage upgrade (gated to schema version >= 2 in colabRegistry.ts)
    void loadColabCarriage(c.id).then((gltf) => {
      if (!gltf || rig.colabApplied) return;
      rig.colabApplied = true;
      const root = gltf.scene.clone(true);
      const wn = root.getObjectByName("Wall_NegZ");
      const wp = root.getObjectByName("Wall_PosZ");
      const rf = root.getObjectByName("Roof_Shell");

      const innerPalette: Record<string, number> = {
        exec: 0x63432e,
        medical: 0x647b74,
        agri: 0x3d5738,
        water: 0x365260,
        loco: 0x524434,
      };
      const innerHex = innerPalette[c.id] ?? 0x4d4339;
      const hullTint = new THREE.Color(c.color).lerp(new THREE.Color(0x2d3741), 0.25);

      root.traverse((obj) => {
        if (obj.name.startsWith("Lamp_")) {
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
              sm.opacity = 0.26;
              sm.depthWrite = false;
              sm.side = THREE.DoubleSide;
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
            else if (/trim/i.test(sm.name)) sm.color.setHex(0x1f2832);
            else if (/snow/i.test(sm.name)) sm.color.setHex(0xdce6ee);
            else if (/brass/i.test(sm.name)) sm.color.setHex(0xc99c4e);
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
    const extG = rig.group;
    const lo = LOWER_Y;
    const up = UPPER_Y;
    const sideZ = 2.65; // wide Snowpiercer flanking bay offset
    let procNose: THREE.Object3D | null = null;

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

        // ===== ICONIC ORIGINAL SNOWPIERCER LOCOMOTIVE EXTERIOR =====
        const locoExt = new THREE.Group();
        locoExt.name = "Snowpiercer_Loco_Armor";

        // Lower armored wedge prow (starts at CAR_LEN - 0.8 = 17.2m so flywheel & helm stay unobstructed!)
        const lowerShape = new THREE.Shape();
        lowerShape.moveTo(CAR_LEN - 0.8, 0.05);
        lowerShape.lineTo(CAR_LEN + 4.8, 0.05);
        lowerShape.lineTo(CAR_LEN + 4.2, 2.1);
        lowerShape.lineTo(CAR_LEN + 2.5, 4.4);
        lowerShape.lineTo(CAR_LEN + 1.2, UPPER_Y + 1.40);
        lowerShape.lineTo(CAR_LEN - 0.8, UPPER_Y + 1.40);
        lowerShape.closePath();
        const lowerGeo = new THREE.ExtrudeGeometry(lowerShape, {
          depth: CAR_HALF_W * 1.98,
          bevelEnabled: true,
          bevelThickness: 0.12,
          bevelSize: 0.10,
          bevelSegments: 2,
        });
        lowerGeo.translate(0, 0, -CAR_HALF_W * 0.99);
        const lowerMesh = new THREE.Mesh(lowerGeo, hullMat);
        locoExt.add(lowerMesh);

        // Upper armored brow roof cap overhanging the open panoramic cockpit glass (y = 7.15..8.50)
        const browShape = new THREE.Shape();
        browShape.moveTo(CAR_LEN - 0.8, ROOF_Y - 0.50);
        browShape.lineTo(CAR_LEN + 0.45, ROOF_Y - 0.50);
        browShape.lineTo(CAR_LEN + 0.15, ROOF_Y + 0.15);
        browShape.lineTo(CAR_LEN - 0.45, ROOF_Y + 0.45);
        browShape.lineTo(CAR_LEN - 0.8, ROOF_Y + 0.85);
        browShape.closePath();
        const browGeo = new THREE.ExtrudeGeometry(browShape, {
          depth: CAR_HALF_W * 1.98,
          bevelEnabled: true,
          bevelThickness: 0.10,
          bevelSize: 0.08,
          bevelSegments: 2,
        });
        browGeo.translate(0, 0, -CAR_HALF_W * 0.99);
        const browCap = new THREE.Mesh(browGeo, this.steelDark);
        locoExt.add(browCap);

        // Slanted armored cockpit A-pillars & 2 sleek center mullions framing the panoramic windshield
        for (const pz of [-(CAR_HALF_W - 0.16), -1.15, 1.15, CAR_HALF_W - 0.16]) {
          const isOuter = Math.abs(pz) > 2.0;
          const pillar = new THREE.Mesh(
            new THREE.BoxGeometry(isOuter ? 0.42 : 0.16, 1.92, isOuter ? 0.36 : 0.14),
            this.steelDark
          );
          pillar.position.set(CAR_LEN + 0.82, UPPER_Y + 2.25, pz);
          pillar.rotation.z = 0.42;
          locoExt.add(pillar);
        }

        // Angled armored cheek plates framing the prow with brushed-steel chevron trim
        for (const side of [-1, 1]) {
          const cheek = new THREE.Mesh(
            new THREE.BoxGeometry(5.6, 3.6, 0.36),
            this.steelDark
          );
          cheek.position.set(CAR_LEN + 1.0, 2.5, side * (CAR_HALF_W - 0.12));
          cheek.rotation.y = side * -0.18;
          cheek.rotation.z = -0.22;
          locoExt.add(cheek);

          const chevron = new THREE.Mesh(
            new THREE.BoxGeometry(5.4, 0.34, 0.14),
            this.brassMat
          );
          chevron.position.set(CAR_LEN + 1.2, 3.65, side * (CAR_HALF_W + 0.06));
          chevron.rotation.y = side * -0.18;
          chevron.rotation.z = -0.34;
          locoExt.add(chevron);

          // Hydraulic stabilizer cylinders along prow flank
          const cyl = new THREE.Mesh(
            new THREE.CylinderGeometry(0.14, 0.14, 3.2, 8).rotateZ(Math.PI * 0.38),
            this.steelBrushed
          );
          cyl.position.set(CAR_LEN + 2.5, 1.35, side * 2.5);
          locoExt.add(cyl);
        }

        // Colossal V-shaped serrated armored snowplow / ice-ram sweeping to CAR_LEN + 6.4 down to rail level
        const plowGroup = new THREE.Group();
        for (const side of [-1, 1]) {
          const blade = new THREE.Mesh(
            new THREE.BoxGeometry(4.8, 2.25, 0.32),
            this.steelDark
          );
          blade.position.set(CAR_LEN + 4.35, 0.38, side * 1.72);
          blade.rotation.y = side * -0.78;
          blade.rotation.z = 0.28;
          plowGroup.add(blade);

          // Serrated horizontal ice-cleaver ribs across plow blade
          for (let gRow = 0; gRow < 4; gRow++) {
            const tooth = new THREE.Mesh(
              new THREE.BoxGeometry(4.9, 0.14, 0.44),
              this.steelBrushed
            );
            tooth.position.set(CAR_LEN + 4.45 - gRow * 0.12, -0.35 + gRow * 0.48, side * 1.76);
            tooth.rotation.y = side * -0.78;
            plowGroup.add(tooth);
          }
        }
        // Central steel ramming keel spine at rail height
        const keel = new THREE.Mesh(
          new THREE.BoxGeometry(3.4, 2.6, 0.46),
          this.steelBrushed
        );
        keel.position.set(CAR_LEN + 5.2, 0.58, 0);
        keel.rotation.z = 0.32;
        plowGroup.add(keel);
        locoExt.add(plowGroup);

        // Glowing orange de-icer heat grilles along lower prow cheeks
        const deicerMat = new THREE.MeshStandardMaterial({
          color: 0xffaa52,
          emissive: 0xff6218,
          emissiveIntensity: 1.6,
          roughness: 0.3,
        });
        rig.deicerMat = deicerMat;
        for (const side of [-1, 1]) {
          for (let k = 0; k < 3; k++) {
            const bar = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.12, 0.12), deicerMat);
            bar.position.set(CAR_LEN + 2.8, 0.95 + k * 0.28, side * (CAR_HALF_W - 0.32));
            bar.rotation.y = side * -0.32;
            locoExt.add(bar);
          }
        }

        // Signature vertical recessed tri-beam floodlight visor in prow center
        const visorFrame = new THREE.Mesh(
          new THREE.BoxGeometry(0.45, 2.95, 1.35),
          this.steelDark
        );
        visorFrame.position.set(CAR_LEN + 3.65, 3.25, 0);
        visorFrame.rotation.z = 0.42;
        const lensMat = new THREE.MeshBasicMaterial({ color: 0xfff0c4 });
        const centerLens = new THREE.Mesh(
          new THREE.BoxGeometry(0.28, 2.45, 0.72),
          lensMat
        );
        centerLens.position.set(CAR_LEN + 3.82, 3.25, 0);
        centerLens.rotation.z = 0.42;
        locoExt.add(visorFrame, centerLens);

        // Twin flanking armored side floodlights
        for (const lz of [-2.1, 2.1]) {
          const pod = new THREE.Mesh(
            new THREE.BoxGeometry(0.75, 0.72, 0.78),
            this.steelDark
          );
          pod.position.set(CAR_LEN + 3.4, 2.45, lz);
          const lens = new THREE.Mesh(
            new THREE.CylinderGeometry(0.26, 0.26, 0.16, 12).rotateZ(Math.PI / 2),
            lensMat
          );
          lens.position.set(CAR_LEN + 3.76, 2.45, lz);
          locoExt.add(pod, lens);
        }

        // Open panoramic armored cockpit windshield (transparent in interior view; opaque dark in fulltrain via rig.windowMeshes!)
        const cockpitVisor = new THREE.Mesh(
          new THREE.BoxGeometry(0.12, 1.92, CAR_HALF_W * 1.88),
          this.glassMat
        );
        cockpitVisor.position.set(CAR_LEN + 0.82, UPPER_Y + 2.25, 0);
        cockpitVisor.rotation.z = 0.42;
        extG.add(cockpitVisor);
        rig.windowMeshes.push(cockpitVisor);

        // Solid dark backing inside extSealGroup so fulltrain exterior shows zero interior through windshield
        const cockpitSeal = new THREE.Mesh(
          new THREE.BoxGeometry(0.22, 1.96, CAR_HALF_W * 1.90),
          this.steelDark
        );
        cockpitSeal.position.set(CAR_LEN + 0.68, UPPER_Y + 2.25, 0);
        cockpitSeal.rotation.z = 0.42;
        rig.extSealGroup.add(cockpitSeal);

        // Flanking wrap-around side-cockpit glazing bridging x = 17.2m to the windshield A-pillars
        for (const side of [-1, 1]) {
          const sideGlass = new THREE.Mesh(
            new THREE.BoxGeometry(1.85, 1.72, 0.10),
            this.glassMat
          );
          sideGlass.position.set(CAR_LEN + 0.10, UPPER_Y + 2.25, side * (CAR_HALF_W - 0.12));
          extG.add(sideGlass);
          rig.windowMeshes.push(sideGlass);

          const sideSeal = new THREE.Mesh(
            new THREE.BoxGeometry(1.90, 1.76, 0.20),
            this.steelDark
          );
          sideSeal.position.set(CAR_LEN + 0.10, UPPER_Y + 2.25, side * (CAR_HALF_W - 0.18));
          rig.extSealGroup.add(sideSeal);
        }

        // Twin angled armored exhaust stacks + dorsal turbine vents behind cockpit
        for (const sz of [-1.3, 1.3]) {
          const stack = new THREE.Mesh(
            new THREE.CylinderGeometry(0.42, 0.56, 1.75, 12),
            this.steelDark
          );
          stack.position.set(CAR_LEN - 4.2, ROOF_Y + 1.05, sz);
          stack.rotation.z = 0.22;
          const rim = new THREE.Mesh(
            new THREE.CylinderGeometry(0.48, 0.48, 0.16, 12),
            this.steelBrushed
          );
          rim.position.set(CAR_LEN - 4.4, ROOF_Y + 1.88, sz);
          rim.rotation.z = 0.22;
          extG.add(stack, rim);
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
    cameraMode: CameraMode = "follow"
  ): void {
    const px = simToWorldX(s.playerX);
    const brownout = s.totalPower > 16;
    const wheelAngle = s.distance * 88 + (s.started ? 0 : t * 7);

    const solidExterior = cameraMode === "fulltrain" || !s.started;
    const allowCutaway = cameraMode === "exterior" || cameraMode === "cutaway";
    const isFollowMode = cameraMode === "follow";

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
      pl.position.set(lx, oy, oz);
      if (solidExterior) {
        pl.intensity = 0;
        continue;
      }
      const flick = brownout ? 0.65 + 0.35 * Math.abs(Math.sin(t * 21 + cIdx * 5)) : 1.0;
      const lit = car.power > 0;
      pl.color.set(car.condition < 38 ? "#ff6848" : car.glow);
      pl.intensity = lit ? (1.9 + car.power * 0.65) * flick : 0.25;
    }

    // Smart Cutaway: hide outer wall/roof facing exterior/cutaway cameras, keep sealed solid in fulltrain
    const camOutsidePosZ = camPos.z > CAR_HALF_W + 0.12;
    const camOutsideNegZ = camPos.z < -(CAR_HALF_W + 0.12);
    const camAboveRoof = camPos.y > ROOF_Y + 0.9;

    for (let i = 0; i < this.rigs.length; i++) {
      const rig = this.rigs[i];
      const c = s.carriages[i];
      if (!c) continue;

      const visible = !s.started || !isFollowMode || Math.abs(i - activeCar) <= 2;
      rig.group.visible = visible;
      if (!visible) continue;

      const lit = c.power > 0;
      const flick = brownout ? 0.65 + 0.35 * Math.abs(Math.sin(t * 23 + i * 7)) : 1;

      if (solidExterior) {
        rig.wallPosZ.visible = true;
        rig.wallNegZ.visible = true;
        rig.roofShell.visible = true;
        rig.interiorGroup.visible = false;
        rig.extSealGroup.visible = true;

        rig.extWindowMat.emissive.set(c.condition < 38 ? "#ff5c42" : c.glow);
        rig.extWindowMat.emissiveIntensity = lit ? (0.42 + c.power * 0.24) * flick : 0.03;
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
        m.emissiveIntensity = lit ? (0.95 + c.power * 0.42) * flick : 0.05;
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

    // Twin exhaust steam plumes trailing back from locomotive angled stacks (boosted when foghorn blasts!)
    const hornBoost = s.locoHornPullT > 0 ? 1.55 : 1.0;
    const steamDriver = s.started ? s.steamT : t;
    const baseX = CAR_LEN * this.carCount - 4.4;
    for (const p of this.steamPuffs) {
      const ph = (steamDriver * 0.38 + p.phase) % 1;
      p.mesh.position.set(
        baseX - ph * 26.0,
        ROOF_Y + 1.95 + ph * 6.2 * hornBoost,
        p.stackOffset + Math.sin(t * 1.4 + p.phase * 12) * 0.85
      );
      p.mesh.scale.setScalar((0.85 + ph * 3.8) * hornBoost);
      (p.mesh.material as THREE.MeshBasicMaterial).opacity =
        Math.min(0.62, 0.34 * hornBoost) * (1 - ph);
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
      const lenScale = hlMode === 1 ? 1.35 : hlMode === 2 ? 0.90 : 1.0;
      const opMult = hlMode === 1 ? 1.75 : hlMode === 2 ? 1.25 : 1.0;
      const cm = this.headlightCenter.material as THREE.MeshBasicMaterial;
      const sm = this.headlightL.material as THREE.MeshBasicMaterial;
      cm.color.setHex(cColor);
      sm.color.setHex(sColor);
      cm.opacity = Math.min(0.32, 0.17 * opMult);
      sm.opacity = Math.min(0.26, 0.14 * opMult);
      this.headlightCenter.scale.set(lenScale, hlMode === 2 ? 1.25 : 1.0, hlMode === 2 ? 1.25 : 1.0);
      this.headlightL.scale.set(lenScale, hlMode === 2 ? 1.2 : 1.0, hlMode === 2 ? 1.2 : 1.0);
      this.headlightR.scale.set(lenScale, hlMode === 2 ? 1.2 : 1.0, hlMode === 2 ? 1.2 : 1.0);
    }
  }
}
