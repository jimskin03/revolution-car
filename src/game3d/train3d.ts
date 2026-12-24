import * as THREE from "three";
import { loadColabCarriage } from "./colabRegistry";
import { attachGlbProp } from "./propsLoader";
import {
  CAR_HALF_W,
  CAR_LEN,
  DOOR_HALF_Z,
  LADDER_Z,
  LOWER_Y,
  ROOF_Y,
  UPPER_Y,
  ladderLocalX,
  simToWorldX,
  type CarriageSnapshot,
  type SceneSnapshot,
} from "./types3d";

interface DoorPair {
  worldX: number;
  floor: 0 | 1;
  left: THREE.Object3D;
  right: THREE.Object3D;
  open: number;
}

interface CarriageRig {
  index: number;
  id: string;
  group: THREE.Group;
  wallNegZ: THREE.Object3D;
  wallPosZ: THREE.Object3D;
  roofShell: THREE.Object3D;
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
  colabApplied: boolean;
}

interface SteamPuff {
  mesh: THREE.Mesh;
  phase: number;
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
    new THREE.PlaneGeometry(2.2, 1.1),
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
    new THREE.PlaneGeometry(4.4, 2.0),
    new THREE.MeshStandardMaterial({ map: tex, emissive: 0x3b4d38, emissiveIntensity: 0.25, roughness: 0.8 })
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
  private headlightL: THREE.Mesh;
  private headlightR: THREE.Mesh;

  // Shared materials
  private steelDark = new THREE.MeshStandardMaterial({ color: 0x1b2229, roughness: 0.58, metalness: 0.72 });
  private steelMid = new THREE.MeshStandardMaterial({ color: 0x34404b, roughness: 0.50, metalness: 0.68 });
  private brassMat = new THREE.MeshStandardMaterial({ color: 0xc99c4e, roughness: 0.34, metalness: 0.82 });
  private snowMat = new THREE.MeshStandardMaterial({ color: 0xdce6ee, roughness: 0.92, metalness: 0.02 });
  private glassMat = new THREE.MeshStandardMaterial({
    color: 0xaad0e6,
    emissive: 0x203546,
    emissiveIntensity: 0.22,
    transparent: true,
    opacity: 0.28,
    roughness: 0.14,
    metalness: 0.25,
    side: THREE.DoubleSide,
  });
  private grateMat = new THREE.MeshStandardMaterial({ color: 0x262d33, roughness: 0.68, metalness: 0.55 });
  private woodMat = new THREE.MeshStandardMaterial({ color: 0x563f2a, roughness: 0.78, metalness: 0.06 });

  constructor(scene: THREE.Scene, carriages: CarriageSnapshot[]) {
    // Fixed light pool (<= 8 total scene lights): 5 interior PointLights + 1 Commander Lantern
    for (let i = 0; i < 5; i++) {
      const pl = new THREE.PointLight(0xffcb82, 2.2, 22, 1.35);
      pl.position.set(140, 2.4, 0);
      scene.add(pl);
      this.interiorLights.push(pl);
    }
    this.lanternLight = new THREE.PointLight(0xffba5c, 2.8, 11, 1.6);
    scene.add(this.lanternLight);

    // Build all 10 carriages along +X
    carriages.forEach((c, idx) => {
      const rig = this.buildCarriage(c, idx, carriages.length);
      this.rigs.push(rig);
      this.group.add(rig.group);
    });

    // Locomotive forward volumetric headlight cones (attached at x=181.6)
    const beamGeo = new THREE.ConeGeometry(2.6, 22, 16, 1, true);
    beamGeo.rotateZ(Math.PI / 2);
    const beamMat = new THREE.MeshBasicMaterial({
      color: 0xffe09c,
      transparent: true,
      opacity: 0.14,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    this.headlightL = new THREE.Mesh(beamGeo, beamMat);
    this.headlightL.position.set(CAR_LEN * carriages.length + 12.2, 2.1, -1.1);
    this.headlightR = new THREE.Mesh(beamGeo, beamMat);
    this.headlightR.position.set(CAR_LEN * carriages.length + 12.2, 2.1, 1.1);
    this.group.add(this.headlightL, this.headlightR);

    // Locomotive exhaust steam puffs
    const puffGeo = new THREE.SphereGeometry(0.55, 8, 6);
    for (let i = 0; i < 12; i++) {
      const mesh = new THREE.Mesh(
        puffGeo,
        new THREE.MeshBasicMaterial({
          color: 0xdce6ec,
          transparent: true,
          opacity: 0.34,
          depthWrite: false,
        })
      );
      this.group.add(mesh);
      this.steamPuffs.push({ mesh, phase: i / 12 });
    }
  }

  private buildCarriage(c: CarriageSnapshot, idx: number, total: number): CarriageRig {
    const isLoco = c.id === "loco";
    const isRear = idx === 0;
    const group = new THREE.Group();
    group.position.x = idx * CAR_LEN;

    const hullColor = new THREE.Color(c.color);
    const hullMat = new THREE.MeshStandardMaterial({
      color: hullColor,
      roughness: 0.62,
      metalness: 0.56,
    });
    const innerMat = new THREE.MeshStandardMaterial({
      color: c.id === "exec" ? 0x4b3222 : c.id === "medical" ? 0x5c6f68 : c.id === "agri" ? 0x2f432b : 0x3b352d,
      roughness: 0.84,
      metalness: 0.14,
    });
    const floorMat = new THREE.MeshStandardMaterial({
      color: c.id === "exec" ? 0x422b1d : c.id === "medical" ? 0x4a5753 : 0x2b2824,
      roughness: 0.80,
      metalness: 0.16,
    });

    // Separate procedural shell group so Colab GPU-baked GLB replaces structural geometry cleanly (zero Z-fighting)
    const procShellGroup = new THREE.Group();
    group.add(procShellGroup);

    // 1. Chassis & bogies + 4 spinning steel wheelsets
    const chassis = new THREE.Mesh(new THREE.BoxGeometry(CAR_LEN - 0.1, 0.32, CAR_HALF_W * 1.96), this.steelDark);
    chassis.position.set(CAR_LEN * 0.5, 0.04, 0);
    procShellGroup.add(chassis);

    const wheels: THREE.Object3D[] = [];
    const wheelGeo = new THREE.CylinderGeometry(0.46, 0.46, 0.16, 16);
    wheelGeo.rotateX(Math.PI / 2);
    const hubGeo = new THREE.CylinderGeometry(0.16, 0.16, 0.22, 8);
    hubGeo.rotateX(Math.PI / 2);
    for (const bx of [3.4, CAR_LEN - 3.4]) {
      const bolster = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.34, 2.5), this.steelMid);
      bolster.position.set(bx, -0.22, 0);
      group.add(bolster);
      for (const ax of [-0.95, 0.95]) {
        const axleGroup = new THREE.Group();
        axleGroup.name = `Wheel_${wheels.length}`;
        axleGroup.position.set(bx + ax, -0.34, 0);
        const axleRod = new THREE.Mesh(
          new THREE.CylinderGeometry(0.08, 0.08, 2.3, 8).rotateX(Math.PI / 2),
          this.steelDark
        );
        axleGroup.add(axleRod);
        for (const wz of [-1.06, 1.06]) {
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

    // Inter-carriage bellows & coupling hoses at right junction (except loco nose)
    if (idx < total - 1) {
      const bTop = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.35, 2.5), this.steelDark);
      bTop.position.set(CAR_LEN, 5.38, 0);
      const bL = new THREE.Mesh(new THREE.BoxGeometry(0.42, 5.2, 0.25), this.steelDark);
      bL.position.set(CAR_LEN, 2.8, -1.18);
      const bR = bL.clone();
      bR.position.z = 1.18;
      group.add(bTop, bL, bR);
    }

    // 2. Lower deck floor + central runner grate + clickable collider
    const loFloor = new THREE.Mesh(new THREE.BoxGeometry(CAR_LEN - 0.12, 0.12, CAR_HALF_W * 1.96), floorMat);
    loFloor.position.set(CAR_LEN * 0.5, LOWER_Y - 0.06, 0);
    procShellGroup.add(loFloor);

    const loRunner = new THREE.Mesh(new THREE.BoxGeometry(CAR_LEN - 0.3, 0.02, 1.8), this.grateMat);
    loRunner.position.set(CAR_LEN * 0.5, LOWER_Y + 0.022, 0);
    group.add(loRunner);
    for (const tz of [-0.90, 0.90]) {
      const strip = new THREE.Mesh(new THREE.BoxGeometry(CAR_LEN - 0.3, 0.025, 0.06), this.brassMat);
      strip.position.set(CAR_LEN * 0.5, LOWER_Y + 0.026, tz);
      group.add(strip);
    }

    const loHit = new THREE.Mesh(
      new THREE.PlaneGeometry(CAR_LEN - 0.2, 2.45).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    loHit.position.set(CAR_LEN * 0.5, LOWER_Y + 0.03, 0);
    loHit.userData = { clickKind: "floor", floor: 0, carIdx: idx };
    group.add(loHit);
    this.pickMeshes.push(loHit);

    // 3. Upper deck mezzanine slab with framed ladder hatch cutout
    const lx = ladderLocalX(idx);
    const hatchHalfX = 0.65;
    const upY = UPPER_Y - 0.07;
    const seg1Len = lx - hatchHalfX;
    if (seg1Len > 0.2) {
      const s1 = new THREE.Mesh(new THREE.BoxGeometry(seg1Len, 0.14, CAR_HALF_W * 1.94), floorMat);
      s1.position.set(seg1Len * 0.5, upY, 0);
      procShellGroup.add(s1);
    }
    const upperEndX = isLoco ? CAR_LEN - 0.65 : CAR_LEN;
    const seg2Start = lx + hatchHalfX;
    const seg2Len = upperEndX - seg2Start;
    if (seg2Len > 0.2) {
      const s2 = new THREE.Mesh(new THREE.BoxGeometry(seg2Len, 0.14, CAR_HALF_W * 1.94), floorMat);
      s2.position.set(seg2Start + seg2Len * 0.5, upY, 0);
      procShellGroup.add(s2);
    }
    const hatchBridge = new THREE.Mesh(new THREE.BoxGeometry(hatchHalfX * 2, 0.14, 3.05), floorMat);
    hatchBridge.position.set(lx, upY, 0.98);
    procShellGroup.add(hatchBridge);
    const backStrip = new THREE.Mesh(new THREE.BoxGeometry(hatchHalfX * 2, 0.14, 0.72), floorMat);
    backStrip.position.set(lx, upY, -2.18);
    procShellGroup.add(backStrip);

    // Brass safety railing around ladder hatch
    const railL = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.92, 0.06), this.brassMat);
    railL.position.set(lx - hatchHalfX, UPPER_Y + 0.46, LADDER_Z + 0.58);
    const railR = railL.clone();
    railR.position.x = lx + hatchHalfX;
    const railBar = new THREE.Mesh(new THREE.BoxGeometry(hatchHalfX * 2, 0.06, 0.06), this.brassMat);
    railBar.position.set(lx, UPPER_Y + 0.90, LADDER_Z + 0.58);
    group.add(railL, railR, railBar);

    const upRunner = new THREE.Mesh(new THREE.BoxGeometry(upperEndX - 0.4, 0.02, 1.65), this.grateMat);
    upRunner.position.set(upperEndX * 0.5, UPPER_Y + 0.025, 0.05);
    group.add(upRunner);

    const upHit = new THREE.Mesh(
      new THREE.PlaneGeometry(upperEndX - 0.3, 2.35).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    upHit.position.set(upperEndX * 0.5, UPPER_Y + 0.03, 0);
    upHit.userData = { clickKind: "floor", floor: 1, carIdx: idx };
    group.add(upHit);
    this.pickMeshes.push(upHit);

    // 4. 3D Steel Ladder between Lower and Upper Decks
    const ladderGroup = new THREE.Group();
    const lRailL = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 3.65, 8), this.brassMat);
    lRailL.position.set(lx - 0.34, 1.98, LADDER_Z);
    const lRailR = lRailL.clone();
    lRailR.position.x = lx + 0.34;
    ladderGroup.add(lRailL, lRailR);
    for (let r = 0; r < 10; r++) {
      const rung = new THREE.Mesh(
        new THREE.CylinderGeometry(0.026, 0.026, 0.68, 6).rotateZ(Math.PI / 2),
        this.steelMid
      );
      rung.position.set(lx, LOWER_Y + 0.32 + r * 0.30, LADDER_Z);
      ladderGroup.add(rung);
    }
    const marker = new THREE.Mesh(
      new THREE.RingGeometry(0.32, 0.44, 16).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0xffb84d, transparent: true, opacity: 0.55 })
    );
    marker.position.set(lx, LOWER_Y + 0.032, LADDER_Z + 0.48);
    ladderGroup.add(marker);
    group.add(ladderGroup);

    const ladHit = new THREE.Mesh(
      new THREE.BoxGeometry(1.1, 3.4, 1.0),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    ladHit.position.set(lx, 1.85, LADDER_Z + 0.15);
    ladHit.userData = { clickKind: "ladder", carIdx: idx };
    group.add(ladHit);
    this.pickMeshes.push(ladHit);

    // 5. Side walls with panoramic double-deck frosted windows (separable for Smart Cutaway!)
    const buildSideWall = (zPos: number, name: string) => {
      const wg = new THREE.Group();
      wg.name = name;
      const wallLen = isLoco ? CAR_LEN - 2.6 : CAR_LEN;
      const cx = wallLen * 0.5;
      const skirt = new THREE.Mesh(new THREE.BoxGeometry(wallLen, 1.15, 0.16), hullMat);
      skirt.position.set(cx, LOWER_Y + 0.52, zPos);
      const midBand = new THREE.Mesh(new THREE.BoxGeometry(wallLen, 1.08, 0.18), hullMat);
      midBand.position.set(cx, UPPER_Y - 0.14, zPos);
      const topBand = new THREE.Mesh(new THREE.BoxGeometry(wallLen, 0.48, 0.18), hullMat);
      topBand.position.set(cx, ROOF_Y - 0.24, zPos);
      wg.add(skirt, midBand, topBand);

      const ribCount = isLoco ? 5 : 6;
      for (let r = 0; r <= ribCount; r++) {
        const rx = (r / ribCount) * wallLen;
        const rib = new THREE.Mesh(new THREE.BoxGeometry(0.28, ROOF_Y - LOWER_Y, 0.22), this.steelDark);
        rib.position.set(rx, (ROOF_Y + LOWER_Y) * 0.5, zPos);
        wg.add(rib);
      }

      for (const wy of [LOWER_Y + 1.62, UPPER_Y + 1.24]) {
        const win = new THREE.Mesh(new THREE.BoxGeometry(wallLen - 0.4, 1.28, 0.06), this.glassMat);
        win.position.set(cx, wy, zPos);
        wg.add(win);
        const sill = new THREE.Mesh(new THREE.BoxGeometry(wallLen - 0.2, 0.08, 0.24), innerMat);
        sill.position.set(cx, wy - 0.66, zPos > 0 ? zPos - 0.06 : zPos + 0.06);
        wg.add(sill);
      }

      return wg;
    };

    const wallNegZ = buildSideWall(-CAR_HALF_W, "Wall_NegZ");
    const wallPosZ = buildSideWall(CAR_HALF_W, "Wall_PosZ");
    procShellGroup.add(wallNegZ, wallPosZ);

    // 6. Roof Shell (separable for Smart Cutaway when camera rises above hull)
    const roofShell = new THREE.Group();
    roofShell.name = "Roof_Shell";
    const roofLen = isLoco ? CAR_LEN - 2.6 : CAR_LEN + 0.16;
    const roofPanel = new THREE.Mesh(new THREE.BoxGeometry(roofLen, 0.22, CAR_HALF_W * 2.08), this.steelDark);
    roofPanel.position.set(roofLen * 0.5, ROOF_Y + 0.08, 0);
    roofShell.add(roofPanel);
    const snowCap = new THREE.Mesh(new THREE.BoxGeometry(roofLen * 0.85, 0.12, CAR_HALF_W * 1.45), this.snowMat);
    snowCap.position.set(roofLen * 0.46, ROOF_Y + 0.24, 0.12);
    roofShell.add(snowCap);
    for (const vx of [4.2, 11.4]) {
      const vent = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.42, 1.35), this.steelMid);
      vent.position.set(vx, ROOF_Y + 0.36, -0.35);
      roofShell.add(vent);
    }
    if (c.id === "agri" || c.id === "exec") {
      const panel = new THREE.Mesh(
        new THREE.BoxGeometry(6.2, 0.08, 2.2),
        new THREE.MeshStandardMaterial({ color: 0x1e3a58, roughness: 0.25, metalness: 0.7 })
      );
      panel.position.set(9.0, ROOF_Y + 0.52, 0);
      panel.rotation.x = 0.25;
      roofShell.add(panel);
    }
    if (c.id === "exec") {
      const dish = new THREE.Mesh(
        new THREE.SphereGeometry(0.95, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.45),
        this.steelMid
      );
      dish.position.set(14.5, ROOF_Y + 0.9, 0);
      dish.rotation.x = -0.6;
      roofShell.add(dish);
    }
    procShellGroup.add(roofShell);

    // 7. End Bulkheads & Sliding Armored Doors (on BOTH Lower & Upper decks!)
    const buildBulkhead = (xLocal: number, hasDoor: boolean) => {
      for (const floor of [0, 1] as const) {
        const fy = floor === 1 ? UPPER_Y : LOWER_Y;
        const h = 2.75;
        if (hasDoor) {
          const sideW = CAR_HALF_W - DOOR_HALF_Z;
          const bL = new THREE.Mesh(new THREE.BoxGeometry(0.18, h, sideW), innerMat);
          bL.position.set(xLocal, fy + h * 0.5, -(DOOR_HALF_Z + sideW * 0.5));
          const bR = bL.clone();
          bR.position.z = DOOR_HALF_Z + sideW * 0.5;
          const header = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.48, DOOR_HALF_Z * 2 + 0.1), this.steelDark);
          header.position.set(xLocal, fy + h - 0.24, 0);
          procShellGroup.add(bL, bR, header);

          for (const dz of [-DOOR_HALF_Z, DOOR_HALF_Z]) {
            const post = new THREE.Mesh(new THREE.BoxGeometry(0.24, h - 0.4, 0.10), this.brassMat);
            post.position.set(xLocal, fy + (h - 0.4) * 0.5, dz);
            procShellGroup.add(post);
          }

          if (xLocal === 0) {
            const dMat = new THREE.MeshStandardMaterial({
              color: 0x3b464f,
              roughness: 0.45,
              metalness: 0.72,
            });
            const dL = new THREE.Mesh(new THREE.BoxGeometry(0.08, h - 0.48, DOOR_HALF_Z + 0.02), dMat);
            dL.position.set(xLocal, fy + (h - 0.48) * 0.5, -DOOR_HALF_Z * 0.5);
            const dR = dL.clone();
            dR.position.z = DOOR_HALF_Z * 0.5;
            group.add(dL, dR);
            this.doors.push({
              worldX: idx * CAR_LEN + xLocal,
              floor,
              left: dL,
              right: dR,
              open: 0,
            });
          }
        } else {
          const solid = new THREE.Mesh(new THREE.BoxGeometry(0.20, h, CAR_HALF_W * 2), hullMat);
          solid.position.set(xLocal, fy + h * 0.5, 0);
          procShellGroup.add(solid);
          const obsWin = new THREE.Mesh(new THREE.BoxGeometry(0.24, 1.0, 2.2), this.glassMat);
          obsWin.position.set(xLocal, fy + 1.55, 0);
          group.add(obsWin);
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
        emissiveIntensity: 1.8,
      });
      for (const tz of [-1.45, 1.45]) {
        const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.22, 10, 8), tailLightMat);
        lamp.position.set(-0.14, 2.1, tz);
        group.add(lamp);
      }
    }

    // Compact flat carriage number plaques above doorway archways on both decks
    const plaqueTex = makeLintelPlaqueTex(`${String(idx + 1).padStart(2, "0")} · ${c.short}`);
    const plaqueMat = new THREE.MeshBasicMaterial({ map: plaqueTex });
    const plaqueGeo = new THREE.PlaneGeometry(1.12, 0.24);
    for (const fy of [LOWER_Y + 2.50, UPPER_Y + 2.50]) {
      if (idx > 0) {
        const pRear = new THREE.Mesh(plaqueGeo, plaqueMat);
        pRear.position.set(0.16, fy, 0);
        pRear.rotation.y = Math.PI / 2;
        group.add(pRear);
      }
      if (idx < total - 1) {
        const pFront = new THREE.Mesh(plaqueGeo, plaqueMat);
        pFront.position.set(CAR_LEN - 0.16, fy, 0);
        pFront.rotation.y = -Math.PI / 2;
        group.add(pFront);
      }
    }

    // 8. Ceiling emissive lamp strips (both decks)
    const lampMats: THREE.MeshStandardMaterial[] = [];
    const lampGeo = new THREE.BoxGeometry(1.6, 0.08, 0.32);
    for (const lxPos of [3.5, 9.0, 14.2]) {
      if (isLoco && lxPos > 13.5) continue;
      for (const lyPos of [UPPER_Y - 0.22, ROOF_Y - 0.14]) {
        const mat = new THREE.MeshStandardMaterial({
          color: c.glow,
          emissive: c.glow,
          emissiveIntensity: c.power > 0 ? 1.4 : 0.05,
          roughness: 0.2,
        });
        lampMats.push(mat);
        const strip = new THREE.Mesh(lampGeo, mat);
        strip.position.set(lxPos, lyPos, 0);
        group.add(strip);
      }
    }

    // 9. Interactive Carriage Action Console (mounted at z = -1.65 mid-carriage)
    const consoleBase = new THREE.Mesh(new THREE.BoxGeometry(0.95, 1.05, 0.58), this.steelMid);
    consoleBase.position.set(CAR_LEN * 0.5, LOWER_Y + 0.525, -1.78);
    const consoleScreen = new THREE.Mesh(
      new THREE.PlaneGeometry(0.76, 0.42),
      new THREE.MeshBasicMaterial({ color: c.glow })
    );
    consoleScreen.position.set(CAR_LEN * 0.5, LOWER_Y + 1.12, -1.48);
    consoleScreen.rotation.x = -0.35;
    group.add(consoleBase, consoleScreen);

    const actionHit = new THREE.Mesh(
      new THREE.BoxGeometry(1.2, 1.5, 0.85),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    actionHit.position.set(CAR_LEN * 0.5, LOWER_Y + 0.78, -1.78);
    actionHit.userData = { clickKind: "action", carIdx: idx };
    group.add(actionHit);
    this.pickMeshes.push(actionHit);

    // 10. Distinctive 3D Interiors & existing repo .glb item props
    const rig: CarriageRig = {
      index: idx,
      id: c.id,
      group,
      wallNegZ,
      wallPosZ,
      roofShell,
      wheels,
      lampMats,
      tailLightMat,
      colabApplied: false,
    };
    const procNose = this.populateInterior(rig, c, hullMat);
    if (procNose) {
      procShellGroup.add(procNose);
    }

    // Progressive Colab GPU carriage upgrade (replaces procedural structural shell with Cycles OptiX AO-baked GLB)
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
      const hullTint = new THREE.Color(c.color).lerp(new THREE.Color(0x3e4852), 0.22);

      root.traverse((obj) => {
        // Hide static Colab lamp boxes so dynamic power/brownout strips stay flicker-free with zero Z-fighting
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
              sm.color.setHex(0xaad0e6);
              sm.transparent = true;
              sm.opacity = 0.28;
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
            else if (/trim/i.test(sm.name)) sm.color.setHex(0x2c3640);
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

  private populateInterior(rig: CarriageRig, c: CarriageSnapshot, hullMat: THREE.MeshStandardMaterial): THREE.Object3D | null {
    const g = rig.group;
    const lo = LOWER_Y;
    const up = UPPER_Y;
    let procNose: THREE.Object3D | null = null;

    switch (c.id) {
      case "security": {
        attachGlbProp(g, "security-console", 1.55, [4.2, lo, -1.85], 0);
        attachGlbProp(g, "order", 0.9, [5.8, up, 1.85], Math.PI);
        // Steel detention cell bars enclosing side bays
        const barMat = new THREE.MeshStandardMaterial({ color: 0x7b8892, roughness: 0.4, metalness: 0.85 });
        for (const fy of [lo, up]) {
          for (let bx = 10.6; bx <= 16.4; bx += 0.55) {
            const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 2.55, 6), barMat);
            bar.position.set(bx, fy + 1.28, 1.38);
            g.add(bar);
          }
          const rail = new THREE.Mesh(new THREE.BoxGeometry(6.0, 0.08, 0.08), barMat);
          rail.position.set(13.5, fy + 2.5, 1.38);
          g.add(rail);
        }
        rig.beaconMat = new THREE.MeshStandardMaterial({
          color: 0xff4538,
          emissive: 0xff2b1f,
          emissiveIntensity: 2.0,
        });
        const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.18, 10, 8), rig.beaconMat);
        beacon.position.set(3.2, lo + 2.42, 0);
        g.add(beacon);
        break;
      }

      case "rear": {
        for (const x of [3.5, 12.8]) {
          attachGlbProp(g, "bunk-bed", 2.0, [x, lo, 1.92], Math.PI);
          attachGlbProp(g, "bunk-bed", 2.0, [x, up, 1.92], Math.PI);
        }
        attachGlbProp(g, "cargo-crate", 1.1, [6.2, lo, -1.92], 0.25);
        attachGlbProp(g, "cargo-crate", 1.0, [14.8, lo, -1.92], -0.2);
        const mural = makeMuralMesh();
        mural.position.set(9.0, up + 1.45, -2.42);
        g.add(mural);
        rig.muralMesh = mural;
        break;
      }

      case "residential": {
        attachGlbProp(g, "bunk-bed", 2.0, [4.2, lo, 1.9], Math.PI);
        attachGlbProp(g, "bunk-bed", 2.0, [13.2, lo, 1.9], Math.PI);
        attachGlbProp(g, "food", 0.72, [9.0, lo + 0.78, 1.92], 0);
        // Communal dining table
        const tableTop = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.1, 1.05), this.woodMat);
        tableTop.position.set(9.0, lo + 0.76, 1.92);
        g.add(tableTop);
        const board = makeChalkboard();
        board.position.set(9.0, up + 1.48, -2.40);
        g.add(board);
        break;
      }

      case "engineering": {
        attachGlbProp(g, "workshop-gear", 1.85, [5.4, lo, 1.88], Math.PI * 0.5);
        attachGlbProp(g, "parts", 0.85, [13.0, lo, -1.85], 0);
        attachGlbProp(g, "workshop-gear", 1.7, [12.0, up, 1.88], 0);
        // Rotating brass wall cogwheels
        const cogs: THREE.Object3D[] = [];
        for (let k = 0; k < 2; k++) {
          const cog = new THREE.Group();
          const rim = new THREE.Mesh(new THREE.TorusGeometry(0.75 + k * 0.25, 0.12, 8, 16), this.brassMat);
          cog.add(rim);
          for (let s = 0; s < 6; s++) {
            const sp = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.55 + k * 0.45, 0.08), this.brassMat);
            sp.rotation.z = (s * Math.PI) / 3;
            cog.add(sp);
          }
          cog.position.set(6.5 + k * 2.2, up + 1.45, -2.35);
          g.add(cog);
          cogs.push(cog);
        }
        rig.cogWheels = cogs;
        rig.weldingLightMat = new THREE.MeshStandardMaterial({
          color: 0xffd088,
          emissive: 0xff922e,
          emissiveIntensity: 2.0,
        });
        const weld = new THREE.Mesh(new THREE.SphereGeometry(0.16, 8, 6), rig.weldingLightMat);
        weld.position.set(13.0, lo + 0.9, -1.65);
        g.add(weld);
        break;
      }

      case "industrial": {
        attachGlbProp(g, "heat", 1.8, [5.8, lo, 1.86], Math.PI);
        attachGlbProp(g, "cargo-crate", 1.25, [12.6, lo, 1.9], 0.15);
        attachGlbProp(g, "parts", 0.95, [14.2, lo, -1.85], 0.4);
        attachGlbProp(g, "cargo-crate", 1.15, [6.2, up, 1.88], -0.2);
        const furnaceGlow = new THREE.Mesh(
          new THREE.BoxGeometry(1.8, 1.1, 0.55),
          new THREE.MeshStandardMaterial({
            color: 0xffb85c,
            emissive: 0xff6e1a,
            emissiveIntensity: 1.9,
          })
        );
        furnaceGlow.position.set(5.8, lo + 0.9, -2.18);
        g.add(furnaceGlow);
        break;
      }

      case "water": {
        attachGlbProp(g, "water-tank", 2.1, [4.6, lo, 1.88], 0);
        attachGlbProp(g, "water-tank", 2.1, [13.2, lo, 1.88], 0);
        attachGlbProp(g, "water", 0.9, [8.8, up, -1.88], 0);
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
          const vat = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.62, 2.25, 16), vatMat);
          vat.position.set(vx, lo + 1.18, -1.92);
          g.add(vat);
          for (let b = 0; b < 3; b++) {
            const bub = new THREE.Mesh(
              new THREE.SphereGeometry(0.08, 6, 6),
              new THREE.MeshBasicMaterial({ color: 0xe2f6ff, transparent: true, opacity: 0.78 })
            );
            bub.position.set(vx + (b - 1) * 0.2, lo + 0.4 + b * 0.6, -1.92);
            g.add(bub);
            bubbles.push(bub);
          }
        }
        rig.bubbles = bubbles;
        break;
      }

      case "agri": {
        for (const fx of [4.2, 13.4]) {
          attachGlbProp(g, "hydro-rack", 2.1, [fx, lo, 1.86], Math.PI);
          attachGlbProp(g, "hydro-rack", 2.0, [fx, up, 1.86], Math.PI);
        }
        attachGlbProp(g, "food", 0.85, [9.0, up, -1.88], 0);
        // Full-spectrum green grow lamp strips
        const growMat = new THREE.MeshBasicMaterial({ color: 0xa6ef82 });
        for (const fx of [4.2, 13.4]) {
          const strip = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.06, 0.4), growMat);
          strip.position.set(fx, lo + 2.38, 1.86);
          g.add(strip);
        }
        const seedVault = new THREE.Group();
        const vaultFrame = new THREE.Mesh(
          new THREE.BoxGeometry(2.6, 2.2, 1.1),
          new THREE.MeshStandardMaterial({
            color: 0xb7ffd2,
            emissive: 0x3ea868,
            emissiveIntensity: 0.45,
            transparent: true,
            opacity: 0.36,
          })
        );
        vaultFrame.position.set(9.0, lo + 1.1, 1.88);
        seedVault.add(vaultFrame);
        seedVault.visible = false;
        g.add(seedVault);
        rig.seedVaultGroup = seedVault;
        break;
      }

      case "medical": {
        for (const bx of [4.2, 12.8]) {
          attachGlbProp(g, "med-bed", 1.25, [bx, lo, 1.88], Math.PI * 0.5);
          attachGlbProp(g, "med-bed", 1.25, [bx, up, 1.88], Math.PI * 0.5);
        }
        attachGlbProp(g, "medicine", 0.9, [8.8, lo, -1.9], 0);
        const crossMat = new THREE.MeshStandardMaterial({
          color: 0xff5a48,
          emissive: 0xd93c2b,
          emissiveIntensity: 0.9,
        });
        const vBar = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.72, 0.08), crossMat);
        const hBar = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.18, 0.08), crossMat);
        vBar.position.set(9.0, lo + 2.0, -2.42);
        hBar.position.set(9.0, lo + 2.0, -2.42);
        g.add(vBar, hBar);
        break;
      }

      case "exec": {
        attachGlbProp(g, "council-table", 1.05, [9.0, lo, 1.82], 0);
        attachGlbProp(g, "morale", 0.85, [13.5, up, -1.85], 0);
        // Warm mahogany pilasters & glowing gilt Council portrait
        const trimMat = new THREE.MeshStandardMaterial({ color: 0x6e472a, roughness: 0.55 });
        for (let px = 2.5; px <= 15.5; px += 3.2) {
          const pil = new THREE.Mesh(new THREE.BoxGeometry(0.24, 5.2, 0.18), trimMat);
          pil.position.set(px, 2.8, -2.44);
          g.add(pil);
        }
        const execGlass = new THREE.Group();
        const pane = new THREE.Mesh(new THREE.BoxGeometry(5.2, 2.4, 0.08), this.glassMat);
        pane.position.set(9.0, lo + 1.2, 1.26);
        execGlass.add(pane);
        execGlass.visible = false;
        g.add(execGlass);
        rig.execGlassGroup = execGlass;
        break;
      }

      case "loco": {
        // Colossal Eternal Engine Reactor Core in lower bay
        attachGlbProp(g, "reactor-core", 2.35, [8.6, lo, 1.65], 0);
        const coreMat = new THREE.MeshStandardMaterial({
          color: 0xffe4a0,
          emissive: 0xff9a2e,
          emissiveIntensity: 2.2,
          roughness: 0.12,
        });
        rig.reactorCoreMat = coreMat;
        const core = new THREE.Mesh(new THREE.SphereGeometry(0.72, 18, 14), coreMat);
        core.position.set(11.6, lo + 1.45, -1.82);
        g.add(core);
        const rings: THREE.Object3D[] = [];
        for (let k = 0; k < 2; k++) {
          const ring = new THREE.Mesh(new THREE.TorusGeometry(1.05 + k * 0.25, 0.08, 10, 24), this.brassMat);
          ring.position.copy(core.position);
          g.add(ring);
          rings.push(ring);
        }
        rig.reactorRings = rings;

        // Streamlined aerodynamic bullet-nose armored hull + panoramic cockpit windshield
        const noseShape = new THREE.Shape();
        noseShape.moveTo(CAR_LEN - 2.6, 0.0);
        noseShape.lineTo(CAR_LEN + 2.4, 0.0);
        noseShape.quadraticCurveTo(CAR_LEN + 1.6, 2.2, CAR_LEN + 0.15, 3.8);
        noseShape.quadraticCurveTo(CAR_LEN - 1.1, 5.2, CAR_LEN - 2.6, ROOF_Y + 0.18);
        noseShape.closePath();
        const noseGeo = new THREE.ExtrudeGeometry(noseShape, {
          depth: CAR_HALF_W * 2,
          bevelEnabled: false,
        });
        noseGeo.translate(0, 0, -CAR_HALF_W);
        const noseMesh = new THREE.Mesh(noseGeo, hullMat);
        noseMesh.position.set(0, 0.0, 0);
        // Replaced cleanly when Colab GPU loco.glb loads
        procNose = noseMesh;

        const visor = new THREE.Mesh(
          new THREE.BoxGeometry(0.18, 1.85, CAR_HALF_W * 1.72),
          new THREE.MeshStandardMaterial({
            color: 0x8fd6f2,
            emissive: 0x245672,
            emissiveIntensity: 0.45,
            transparent: true,
            opacity: 0.62,
            roughness: 0.08,
            metalness: 0.35,
          })
        );
        visor.position.set(CAR_LEN - 0.55, UPPER_Y + 1.35, 0);
        visor.rotation.z = 0.62;
        g.add(visor);

        // V-ribbed armored snowplow
        const plow = new THREE.Mesh(new THREE.ConeGeometry(2.65, 2.8, 4), this.steelDark);
        plow.rotation.z = -Math.PI / 2;
        plow.rotation.x = Math.PI / 4;
        plow.scale.set(0.65, 1.0, 1.0);
        plow.position.set(CAR_LEN + 2.2, 0.62, 0);
        g.add(plow);

        // Exhaust stack
        const stack = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.58, 1.35, 12), this.steelDark);
        stack.position.set(CAR_LEN - 4.4, ROOF_Y + 0.65, 0);
        g.add(stack);

        // Upper helm cockpit console + pilot seat
        const helm = new THREE.Mesh(new THREE.BoxGeometry(0.9, 1.05, 2.2), this.steelMid);
        helm.position.set(CAR_LEN - 3.0, up + 0.55, 0);
        const holo = new THREE.Mesh(
          new THREE.PlaneGeometry(1.7, 0.5),
          new THREE.MeshBasicMaterial({ color: 0x62e5ff, transparent: true, opacity: 0.72, side: THREE.DoubleSide })
        );
        holo.position.set(CAR_LEN - 3.25, up + 1.35, 0);
        holo.rotation.y = -Math.PI / 2;
        holo.rotation.z = -0.25;
        g.add(helm, holo);

        // Dual headlight lenses on nose
        const lensMat = new THREE.MeshBasicMaterial({ color: 0xffe8b0 });
        for (const lz of [-1.1, 1.1]) {
          const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.14, 12).rotateZ(Math.PI / 2), lensMat);
          lens.position.set(CAR_LEN + 1.35, 2.1, lz);
          g.add(lens);
        }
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
    heroLanternPos: THREE.Vector3
  ): void {
    const px = simToWorldX(s.playerX);
    const brownout = s.totalPower > 16;
    const wheelAngle = s.distance * 105 + (s.started ? 0 : t * 8);

    // Move Commander's lantern light
    this.lanternLight.position.copy(heroLanternPos);
    this.lanternLight.intensity = s.started ? 2.6 + Math.sin(t * 9) * 0.2 : 0;

    // Position the 5 pooled interior PointLights around the active carriage (total lights <= 8)
    const activeCar = s.started ? s.nearCarIdx : 8;
    const activeX = (activeCar + 0.5) * CAR_LEN;
    const offsets: Array<[number, number, number]> = [
      [0, LOWER_Y + 2.25, 0],
      [0, UPPER_Y + 2.2, 0],
      [-CAR_LEN, LOWER_Y + 2.15, 0],
      [CAR_LEN, LOWER_Y + 2.15, 0],
      [CAR_LEN * 0.5, UPPER_Y + 2.0, 0],
    ];
    for (let i = 0; i < this.interiorLights.length; i++) {
      const [ox, oy, oz] = offsets[i];
      const lx = Math.max(4, Math.min(CAR_LEN * s.carriages.length - 4, activeX + ox));
      const cIdx = Math.min(s.carriages.length - 1, Math.max(0, Math.floor(lx / CAR_LEN)));
      const car = s.carriages[cIdx];
      const pl = this.interiorLights[i];
      pl.position.set(lx, oy, oz);
      const flick = brownout ? 0.65 + 0.35 * Math.abs(Math.sin(t * 21 + cIdx * 5)) : 1.0;
      const lit = car.power > 0;
      pl.color.set(car.condition < 38 ? "#ff6848" : car.glow);
      pl.intensity = lit ? (1.6 + car.power * 0.55) * flick : 0.25;
    }

    // Smart Cutaway: hide outer wall facing an exterior camera, keep fully solid inside 3rd-person follow
    const camOutsidePosZ = camPos.z > CAR_HALF_W + 0.08;
    const camOutsideNegZ = camPos.z < -(CAR_HALF_W + 0.08);
    const camAboveRoof = camPos.y > ROOF_Y + 0.12;

    for (let i = 0; i < this.rigs.length; i++) {
      const rig = this.rigs[i];
      const c = s.carriages[i];
      if (!c) continue;

      rig.wallPosZ.visible = !camOutsidePosZ;
      rig.wallNegZ.visible = !camOutsideNegZ;
      rig.roofShell.visible = !camAboveRoof;

      for (const w of rig.wheels) {
        w.rotation.z = -wheelAngle;
      }

      const lit = c.power > 0;
      const flick = brownout ? 0.65 + 0.35 * Math.abs(Math.sin(t * 23 + i * 7)) : 1;
      for (const m of rig.lampMats) {
        m.emissive.set(c.condition < 38 ? "#ff5c42" : c.glow);
        m.emissiveIntensity = lit ? (0.9 + c.power * 0.4) * flick : 0.05;
      }
      if (rig.beaconMat) {
        rig.beaconMat.emissiveIntensity = Math.sin(t * 5) > 0 ? 2.4 : 0.25;
      }
      if (rig.tailLightMat) {
        rig.tailLightMat.emissiveIntensity = 0.8 + 1.2 * (0.5 + 0.5 * Math.sin(t * 3.2));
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
          b.position.y = LOWER_Y + 0.35 + ((t * 0.65 + bi * 0.37) % 1.85);
        });
      }
      if (rig.weldingLightMat) {
        rig.weldingLightMat.emissiveIntensity =
          Math.sin(t * 19) * Math.sin(t * 7.3) > 0.35 ? 3.0 : 0.35;
      }
    }

    // Animated sliding gangway doors open automatically when Commander approaches
    for (const d of this.doors) {
      const dist = Math.abs(px - d.worldX);
      const wantOpen = s.started && d.floor === s.floor && dist < 4.2 ? 1 : 0;
      d.open += (wantOpen - d.open) * Math.min(1, dt * 8.5);
      d.left.position.z = -DOOR_HALF_Z * 0.5 - d.open * 0.92;
      d.right.position.z = DOOR_HALF_Z * 0.5 + d.open * 0.92;
    }

    // Exhaust steam plume trailing back from locomotive stack
    const steamDriver = s.started ? s.steamT : t;
    for (const p of this.steamPuffs) {
      const ph = (steamDriver * 0.42 + p.phase) % 1;
      const baseX = CAR_LEN * s.carriages.length - 4.4;
      p.mesh.position.set(baseX - ph * 18.0, ROOF_Y + 1.35 + ph * 4.8, Math.sin(t * 1.4 + p.phase * 12) * 0.6);
      p.mesh.scale.setScalar(0.75 + ph * 3.1);
      (p.mesh.material as THREE.MeshBasicMaterial).opacity = 0.36 * (1 - ph);
    }

    this.headlightL.visible = s.carriages[s.carriages.length - 1]?.power > 0;
    this.headlightR.visible = this.headlightL.visible;
  }
}
