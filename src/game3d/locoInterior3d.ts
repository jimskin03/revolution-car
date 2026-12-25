import * as THREE from "three";
import {
  CAR_HALF_W,
  CAR_LEN,
  LOWER_Y,
  ROOF_Y,
  UPPER_Y,
  type LocoObjectId,
  type SceneSnapshot,
} from "./types3d";

export interface LocoInteractableSpec {
  id: LocoObjectId;
  label: string;
  floor: 0 | 1;
  localX: number;
  localZ: number;
  standX: number;
  standZ: number;
  promptY: number;
}

/** Single source of truth for all 10 interactive Locomotive stations. */
export const LOCO_INTERACTABLES: readonly LocoInteractableSpec[] = [
  // Lower Deck — Reactor Cathedral
  {
    id: "reactor_overdrive",
    label: "Overdrive Reactor",
    floor: 0,
    localX: 9.0,
    localZ: 2.05,
    standX: 9.0,
    standZ: 1.45,
    promptY: LOWER_Y + 1.95,
  },
  {
    id: "coolant_valve",
    label: "Flush Cryo-Coolant",
    floor: 0,
    localX: 12.2,
    localZ: -2.10,
    standX: 12.2,
    standZ: -1.50,
    promptY: LOWER_Y + 2.00,
  },
  {
    id: "breaker_panel",
    label: "Grid Master Breakers",
    floor: 0,
    localX: 5.4,
    localZ: 2.45,
    standX: 5.4,
    standZ: 1.65,
    promptY: LOWER_Y + 2.15,
  },
  {
    id: "diagnostic_bench",
    label: "50 Hz Core Diagnostics",
    floor: 0,
    localX: 6.6,
    localZ: -2.30,
    standX: 6.6,
    standZ: -1.60,
    promptY: LOWER_Y + 1.90,
  },
  {
    id: "work_bench",
    label: "Emergency Repair Bench",
    floor: 0,
    localX: 2.6,
    localZ: 2.30,
    standX: 2.6,
    standZ: 1.60,
    promptY: LOWER_Y + 1.90,
  },
  // Upper Deck — Panoramic Command Bridge
  {
    id: "throttle_quadrant",
    label: "Master Throttle Lever",
    floor: 1,
    localX: 14.65,
    localZ: -1.25,
    standX: 14.05,
    standZ: -1.05,
    promptY: UPPER_Y + 2.05,
  },
  {
    id: "foghorn_pull",
    label: "Blast Foghorn",
    floor: 1,
    localX: 14.65,
    localZ: 1.25,
    standX: 14.05,
    standZ: 1.05,
    promptY: UPPER_Y + 2.45,
  },
  {
    id: "headlight_switch",
    label: "Prow Searchlight Mode",
    floor: 1,
    localX: 14.15,
    localZ: 2.18,
    standX: 13.75,
    standZ: 1.55,
    promptY: UPPER_Y + 2.00,
  },
  {
    id: "tannoy_mic",
    label: "Train-Wide PA Broadcast",
    floor: 1,
    localX: 11.4,
    localZ: 2.32,
    standX: 11.4,
    standZ: 1.60,
    promptY: UPPER_Y + 1.95,
  },
  {
    id: "nav_map",
    label: "4,100 km Loop Chart",
    floor: 1,
    localX: 8.8,
    localZ: -2.25,
    standX: 8.8,
    standZ: -1.55,
    promptY: UPPER_Y + 1.85,
  },
];

export function getLocoObjectWorldPos(
  id: LocoObjectId,
  locoCarIdx = 9
): { x: number; y: number; z: number } | null {
  const spec = LOCO_INTERACTABLES.find((o) => o.id === id);
  if (!spec) return null;
  return {
    x: locoCarIdx * CAR_LEN + spec.localX,
    y: spec.promptY,
    z: spec.localZ,
  };
}

interface DynamicCanvas {
  cv: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  tex: THREE.CanvasTexture;
}

function makeCanvas(w: number, h: number): DynamicCanvas {
  const cv = document.createElement("canvas");
  cv.width = w;
  cv.height = h;
  const ctx = cv.getContext("2d")!;
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return { cv, ctx, tex };
}

function makeBlueprintTex(): THREE.CanvasTexture {
  const cv = document.createElement("canvas");
  cv.width = 512;
  cv.height = 256;
  const ctx = cv.getContext("2d")!;
  ctx.fillStyle = "#12263a";
  ctx.fillRect(0, 0, 512, 256);
  ctx.strokeStyle = "rgba(130, 195, 240, 0.14)";
  ctx.lineWidth = 1;
  for (let x = 0; x <= 512; x += 24) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, 256);
    ctx.stroke();
  }
  for (let y = 0; y <= 256; y += 24) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(512, y);
    ctx.stroke();
  }
  ctx.strokeStyle = "#d9f0ff";
  ctx.lineWidth = 2.5;
  ctx.strokeRect(14, 14, 484, 228);
  // Stylized Eternal Engine cutaway schematic
  ctx.beginPath();
  ctx.moveTo(56, 175);
  ctx.lineTo(420, 175);
  ctx.lineTo(466, 118);
  ctx.lineTo(405, 68);
  ctx.lineTo(56, 68);
  ctx.closePath();
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(215, 130, 34, 0, Math.PI * 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(215, 130, 22, 0, Math.PI * 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(365, 132, 26, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = "#ffe0a0";
  ctx.font = "700 16px 'IBM Plex Mono', monospace";
  ctx.fillText("ETERNAL ENGINE · MK-IV SCHEMATIC", 34, 44);
  ctx.fillStyle = "rgba(217, 240, 255, 0.8)";
  ctx.font = "500 12px 'IBM Plex Mono', monospace";
  ctx.fillText("CORE 50.0 HZ  |  SUPER-GAUGE 7.10M  |  4,100 KM LOOP", 34, 220);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

interface SteamPuff {
  mesh: THREE.Mesh;
  phase: number;
  driftZ: number;
}

interface SparkMesh {
  mesh: THREE.Mesh;
  vx: number;
  vy: number;
  vz: number;
  phase: number;
}

export class LocoInterior3D {
  private readonly lo = LOWER_Y;
  private readonly up = UPPER_Y;
  private lastDraw = -10;

  // Shared PBR Art-Deco materials
  private steelDark = new THREE.MeshStandardMaterial({ color: 0x181f26, roughness: 0.48, metalness: 0.82 });
  private steelMid = new THREE.MeshStandardMaterial({ color: 0x313c47, roughness: 0.42, metalness: 0.78 });
  private steelBrushed = new THREE.MeshStandardMaterial({ color: 0x62707d, roughness: 0.30, metalness: 0.90 });
  private brassMat = new THREE.MeshStandardMaterial({ color: 0xd0a24f, roughness: 0.26, metalness: 0.88 });
  private copperMat = new THREE.MeshStandardMaterial({ color: 0xb66942, roughness: 0.34, metalness: 0.86 });
  private walnutMat = new THREE.MeshStandardMaterial({ color: 0x4b2c1a, roughness: 0.56, metalness: 0.08 });
  private leatherMat = new THREE.MeshStandardMaterial({ color: 0x5c201b, roughness: 0.62, metalness: 0.06 });
  private redPaintMat = new THREE.MeshStandardMaterial({ color: 0xb43025, roughness: 0.44, metalness: 0.42 });
  private glassClear = new THREE.MeshStandardMaterial({
    color: 0xb2dcf0,
    emissive: 0x1b3f54,
    emissiveIntensity: 0.2,
    transparent: true,
    opacity: 0.32,
    roughness: 0.1,
    metalness: 0.25,
    side: THREE.DoubleSide,
    depthWrite: false,
  });

  // Animated hero parts
  private reactorInnerMat!: THREE.MeshStandardMaterial;
  private reactorShellMat!: THREE.MeshStandardMaterial;
  private reactorRings: THREE.Object3D[] = [];
  private pistons: Array<{ mesh: THREE.Object3D; baseY: number; phase: number }> = [];
  private overdriveLever!: THREE.Object3D;
  private coolantMat!: THREE.MeshStandardMaterial;
  private coolantWheel!: THREE.Object3D;
  private valvePuffs: SteamPuff[] = [];
  private flywheel!: THREE.Object3D;
  private flywheelBeacons: THREE.MeshStandardMaterial[] = [];
  private trenchMat!: THREE.MeshStandardMaterial;
  private uplightMat!: THREE.MeshStandardMaterial;
  private breakerKnife!: THREE.Object3D;
  private workSparks: SparkMesh[] = [];
  private throttleLever!: THREE.Object3D;
  private throttleLeds: THREE.MeshBasicMaterial[] = [];
  private hornHandle!: THREE.Object3D;
  private hornBaseY = 0;
  private headlightLever!: THREE.Object3D;
  private headlightLeds: THREE.MeshBasicMaterial[] = [];
  private onAirMat!: THREE.MeshStandardMaterial;
  private radarSweep!: THREE.Object3D;
  private proxyRings = new Map<LocoObjectId, THREE.Mesh>();

  // Live throttled CanvasTextures
  private scopeCv: DynamicCanvas;
  private dialsCv: DynamicCanvas;
  private gridCv: DynamicCanvas;
  private holoCv: DynamicCanvas;
  private mapCv: DynamicCanvas;
  private vuCv: DynamicCanvas;

  constructor(parent: THREE.Group, pickMeshes: THREE.Object3D[], locoCarIdx: number) {
    this.scopeCv = makeCanvas(256, 128);
    this.dialsCv = makeCanvas(256, 96);
    this.gridCv = makeCanvas(256, 192);
    this.holoCv = makeCanvas(512, 192);
    this.mapCv = makeCanvas(384, 256);
    this.vuCv = makeCanvas(192, 96);

    this.buildCathedralShell(parent);
    this.buildReactorCathedral(parent);
    this.buildCoolantManifold(parent);
    this.buildKineticFlywheel(parent);
    this.buildDiagnosticsBench(parent);
    this.buildBreakerPanel(parent);
    this.buildWorkBench(parent);
    this.buildCommandBridge(parent);
    this.buildNavAndRadar(parent);
    this.buildTannoyBooth(parent);
    this.buildCrewAlcove(parent);
    this.buildInteractableHitboxes(parent, pickMeshes, locoCarIdx);

    // Draw initial crisp canvas frames
    this.redrawScope(0, 62, 0, 0);
    this.redrawDials(62, 1, 0);
    this.redrawGrid(
      [
        { short: "SEC", power: 1, condition: 76 },
        { short: "REAR", power: 0, condition: 44 },
        { short: "HOMES", power: 1, condition: 72 },
        { short: "ENG", power: 2, condition: 66 },
        { short: "IND", power: 1, condition: 68 },
        { short: "WATER", power: 2, condition: 58 },
        { short: "AGRI", power: 2, condition: 74 },
        { short: "MED", power: 2, condition: 70 },
        { short: "EXEC", power: 2, condition: 88 },
        { short: "LOCO", power: 3, condition: 62 },
      ],
      16
    );
    this.redrawHolo(0.18, 0, 1, 62, "snow");
    this.redrawMap(0, 0, 0);
    this.redrawVu(0, 0);
  }

  private buildCathedralShell(parent: THREE.Group): void {
    const lo = this.lo;
    const up = this.up;

    this.uplightMat = new THREE.MeshStandardMaterial({
      color: 0xffd28a,
      emissive: 0xffa638,
      emissiveIntensity: 1.5,
      roughness: 0.25,
    });
    this.trenchMat = new THREE.MeshStandardMaterial({
      color: 0xffbd64,
      emissive: 0xff8b24,
      emissiveIntensity: 1.2,
      roughness: 0.3,
    });

    // 5 monumental Art-Deco gunmetal & riveted-brass cathedral ribs spanning full height
    const ribXs = [1.6, 5.2, 8.8, 12.4, 15.6];
    const wallZ = CAR_HALF_W - 0.23;
    const fullH = ROOF_Y - lo - 0.14;
    for (const rx of ribXs) {
      for (const side of [-1, 1]) {
        const col = new THREE.Mesh(
          new THREE.BoxGeometry(0.42, fullH, 0.28),
          this.steelDark
        );
        col.position.set(rx, lo + fullH * 0.5, side * wallZ);
        const brassTrim = new THREE.Mesh(
          new THREE.BoxGeometry(0.12, fullH - 0.2, 0.32),
          this.brassMat
        );
        brassTrim.position.set(rx, lo + fullH * 0.5, side * (wallZ - side * 0.04));
        const strip = new THREE.Mesh(
          new THREE.BoxGeometry(0.06, fullH - 0.8, 0.05),
          this.uplightMat
        );
        strip.position.set(rx + 0.23, lo + fullH * 0.5, side * (wallZ - side * 0.12));
        parent.add(col, brassTrim, strip);

        // Haunched Art-Deco knee bracket into ceiling
        const knee = new THREE.Mesh(
          new THREE.BoxGeometry(0.36, 0.26, 1.35),
          this.steelDark
        );
        knee.position.set(rx, ROOF_Y - 0.52, side * (wallZ - 0.45));
        knee.rotation.x = side * 0.52;
        parent.add(knee);
      }

      // Upper ceiling arch rib
      const beam = new THREE.Mesh(
        new THREE.BoxGeometry(0.42, 0.28, (wallZ - 0.1) * 2),
        this.steelDark
      );
      beam.position.set(rx, ROOF_Y - 0.18, 0);
      const beamTrim = new THREE.Mesh(
        new THREE.BoxGeometry(0.14, 0.08, (wallZ - 0.3) * 2),
        this.brassMat
      );
      beamTrim.position.set(rx, ROOF_Y - 0.33, 0);
      parent.add(beam, beamTrim);
    }

    // Lower deck recessed amber copper power-bus trenches flanking central hall
    for (const side of [-1, 1]) {
      const trenchFrame = new THREE.Mesh(
        new THREE.BoxGeometry(14.4, 0.032, 0.34),
        this.steelDark
      );
      trenchFrame.position.set(8.0, lo + 0.018, side * 1.42);
      const glow = new THREE.Mesh(
        new THREE.BoxGeometry(14.0, 0.026, 0.16),
        this.trenchMat
      );
      glow.position.set(8.0, lo + 0.024, side * 1.42);
      parent.add(trenchFrame, glow);
    }

    // Skybridge brass perimeter handrails & structural dark-steel I-beams (x = 5.4..11.4, z = ±1.62)
    for (const side of [-1, 1]) {
      const beam = new THREE.Mesh(
        new THREE.BoxGeometry(6.2, 0.24, 0.20),
        this.steelDark
      );
      beam.position.set(8.4, up - 0.14, side * 1.62);
      const topRail = new THREE.Mesh(
        new THREE.CylinderGeometry(0.036, 0.036, 6.0, 8).rotateZ(Math.PI / 2),
        this.brassMat
      );
      topRail.position.set(8.4, up + 0.96, side * 1.62);
      const midRail = new THREE.Mesh(
        new THREE.CylinderGeometry(0.022, 0.022, 6.0, 8).rotateZ(Math.PI / 2),
        this.brassMat
      );
      midRail.position.set(8.4, up + 0.50, side * 1.62);
      parent.add(beam, topRail, midRail);
      for (let px = 5.5; px <= 11.4; px += 1.45) {
        const post = new THREE.Mesh(
          new THREE.CylinderGeometry(0.032, 0.032, 0.98, 8),
          this.steelMid
        );
        post.position.set(px, up + 0.49, side * 1.62);
        parent.add(post);
      }
    }

    // Two-story vertical copper-and-brass coolant/plasma risers rising to the roof crown
    for (const rx of [9.0, 11.2]) {
      for (const side of [-1, 1]) {
        const pipe = new THREE.Mesh(
          new THREE.CylinderGeometry(0.16, 0.16, fullH, 12),
          this.copperMat
        );
        pipe.position.set(rx, lo + fullH * 0.5, side * 3.06);
        const jacket = new THREE.Mesh(
          new THREE.CylinderGeometry(0.22, 0.22, 0.22, 12),
          this.brassMat
        );
        jacket.position.set(rx, lo + 1.8, side * 3.06);
        const jacket2 = jacket.clone();
        jacket2.position.y = up + 1.8;
        parent.add(pipe, jacket, jacket2);
      }
    }

    // Warm Art-Deco brass wall sconces on both decks
    const sconceGlass = new THREE.MeshBasicMaterial({ color: 0xffdea0 });
    for (const sx of [3.4, 7.0, 10.6, 14.0]) {
      for (const side of [-1, 1]) {
        for (const sy of [lo + 2.35, up + 2.30]) {
          if (sy > up && sx > 13.0) continue;
          const back = new THREE.Mesh(
            new THREE.BoxGeometry(0.22, 0.46, 0.08),
            this.brassMat
          );
          back.position.set(sx, sy, side * (CAR_HALF_W - 0.19));
          const tube = new THREE.Mesh(
            new THREE.CylinderGeometry(0.055, 0.055, 0.36, 8),
            sconceGlass
          );
          tube.position.set(sx, sy, side * (CAR_HALF_W - 0.26));
          parent.add(back, tube);
        }
      }
    }
  }

  private buildReactorCathedral(parent: THREE.Group): void {
    const lo = this.lo;
    const cx = 9.0;
    const cz = 2.48;

    // Octagonal armored containment pedestal
    const base = new THREE.Mesh(
      new THREE.CylinderGeometry(1.18, 1.38, 0.56, 8),
      this.steelDark
    );
    base.position.set(cx, lo + 0.28, cz);
    const collar = new THREE.Mesh(
      new THREE.CylinderGeometry(1.12, 1.20, 0.18, 8),
      this.brassMat
    );
    collar.position.set(cx, lo + 0.62, cz);
    parent.add(base, collar);

    // Quartz plasma containment cylinder (two-story visual presence rising near upper mezzanine!)
    const chamber = new THREE.Mesh(
      new THREE.CylinderGeometry(0.96, 0.96, 3.3, 18, 1, true),
      this.glassClear
    );
    chamber.position.set(cx, lo + 2.35, cz);
    const topCap = new THREE.Mesh(
      new THREE.CylinderGeometry(1.12, 1.02, 0.32, 8),
      this.steelDark
    );
    topCap.position.set(cx, lo + 4.02, cz);
    const crownRing = new THREE.Mesh(
      new THREE.TorusGeometry(1.06, 0.09, 10, 24).rotateX(Math.PI / 2),
      this.brassMat
    );
    crownRing.position.set(cx, lo + 3.88, cz);
    parent.add(chamber, topCap, crownRing);

    // Layered glowing Eternal Engine Plasma Core + 3 counter-rotating brass gyro rings
    this.reactorInnerMat = new THREE.MeshStandardMaterial({
      color: 0xfff5d6,
      emissive: 0xffd27a,
      emissiveIntensity: 2.8,
      roughness: 0.1,
    });
    this.reactorShellMat = new THREE.MeshStandardMaterial({
      color: 0xffaa38,
      emissive: 0xff7b1c,
      emissiveIntensity: 1.5,
      transparent: true,
      opacity: 0.42,
      roughness: 0.15,
      depthWrite: false,
    });
    const inner = new THREE.Mesh(new THREE.SphereGeometry(0.54, 18, 14), this.reactorInnerMat);
    inner.position.set(cx, lo + 2.15, cz);
    const shell = new THREE.Mesh(new THREE.SphereGeometry(0.78, 18, 14), this.reactorShellMat);
    shell.position.copy(inner.position);
    parent.add(inner, shell);

    for (let k = 0; k < 3; k++) {
      const r = new THREE.Mesh(
        new THREE.TorusGeometry(0.86 + k * 0.18, 0.055, 8, 28),
        k === 1 ? this.copperMat : this.brassMat
      );
      r.position.copy(inner.position);
      parent.add(r);
      this.reactorRings.push(r);
    }

    // 4 animated reciprocating copper-and-steel drive pistons flanking the core
    const pistonXs = [7.45, 8.15, 9.85, 10.55];
    pistonXs.forEach((px, idx) => {
      const sleeve = new THREE.Mesh(
        new THREE.CylinderGeometry(0.24, 0.28, 1.55, 12),
        this.steelMid
      );
      sleeve.position.set(px, lo + 0.78, cz + 0.22);
      const brassRim = new THREE.Mesh(
        new THREE.CylinderGeometry(0.28, 0.28, 0.12, 12),
        this.brassMat
      );
      brassRim.position.set(px, lo + 1.56, cz + 0.22);
      const rod = new THREE.Group();
      const shaft = new THREE.Mesh(
        new THREE.CylinderGeometry(0.11, 0.11, 2.2, 10),
        this.steelBrushed
      );
      const head = new THREE.Mesh(
        new THREE.CylinderGeometry(0.21, 0.21, 0.24, 12),
        this.copperMat
      );
      head.position.y = 0.85;
      rod.add(shaft, head);
      rod.position.set(px, lo + 1.9, cz + 0.22);
      parent.add(sleeve, brassRim, rod);
      this.pistons.push({ mesh: rod, baseY: lo + 1.95, phase: idx * (Math.PI * 0.5) });
    });

    // Interactive Overdrive Pedestal (reactor_overdrive)
    const ped = new THREE.Mesh(
      new THREE.BoxGeometry(0.68, 1.06, 0.56),
      this.steelDark
    );
    ped.position.set(9.0, lo + 0.53, 1.88);
    const guard = new THREE.Mesh(
      new THREE.BoxGeometry(0.76, 0.08, 0.62),
      new THREE.MeshStandardMaterial({ color: 0xe69f28, roughness: 0.45, metalness: 0.35 })
    );
    guard.position.set(9.0, lo + 1.08, 1.88);
    const levPiv = new THREE.Group();
    levPiv.position.set(9.0, lo + 1.12, 1.88);
    const stem = new THREE.Mesh(
      new THREE.CylinderGeometry(0.032, 0.038, 0.52, 8),
      this.steelBrushed
    );
    stem.position.y = 0.26;
    const knob = new THREE.Mesh(
      new THREE.SphereGeometry(0.078, 10, 8),
      this.redPaintMat
    );
    knob.position.y = 0.54;
    levPiv.add(stem, knob);
    levPiv.rotation.x = -0.35;
    this.overdriveLever = levPiv;
    parent.add(ped, guard, levPiv);
  }

  private buildCoolantManifold(parent: THREE.Group): void {
    const lo = this.lo;
    this.coolantMat = new THREE.MeshStandardMaterial({
      color: 0x5cd8f5,
      emissive: 0x1e9bc4,
      emissiveIntensity: 1.4,
      roughness: 0.16,
    });

    // 3 vertical copper & steel cryo-coolant pressure vessels
    for (const vx of [11.55, 12.2, 12.85]) {
      const tank = new THREE.Mesh(
        new THREE.CylinderGeometry(0.32, 0.32, 2.55, 14),
        this.steelMid
      );
      tank.position.set(vx, lo + 1.28, -2.62);
      const cap = new THREE.Mesh(
        new THREE.SphereGeometry(0.32, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.5),
        this.copperMat
      );
      cap.position.set(vx, lo + 2.55, -2.62);
      const sightTube = new THREE.Mesh(
        new THREE.CylinderGeometry(0.065, 0.065, 1.85, 8),
        this.coolantMat
      );
      sightTube.position.set(vx, lo + 1.32, -2.28);
      parent.add(tank, cap, sightTube);
    }

    // Overhead insulated coolant pipes bridging across ceiling to reactor core
    for (const px of [11.7, 12.3]) {
      const bridgePipe = new THREE.Mesh(
        new THREE.CylinderGeometry(0.11, 0.11, 5.2, 10).rotateX(Math.PI / 2),
        this.copperMat
      );
      bridgePipe.position.set(px, this.up - 0.36, 0);
      const clamp = new THREE.Mesh(
        new THREE.CylinderGeometry(0.15, 0.15, 0.16, 10).rotateX(Math.PI / 2),
        this.brassMat
      );
      clamp.position.set(px, this.up - 0.36, 0);
      parent.add(bridgePipe, clamp);
    }

    // Interactive Red-and-Brass Spoked Handwheel (coolant_valve)
    const wheelGroup = new THREE.Group();
    wheelGroup.position.set(12.2, lo + 1.28, -2.02);
    const rim = new THREE.Mesh(
      new THREE.TorusGeometry(0.34, 0.045, 8, 20),
      this.redPaintMat
    );
    wheelGroup.add(rim);
    for (let s = 0; s < 4; s++) {
      const sp = new THREE.Mesh(
        new THREE.CylinderGeometry(0.025, 0.025, 0.66, 6),
        this.brassMat
      );
      sp.rotation.z = (s * Math.PI) / 4;
      wheelGroup.add(sp);
    }
    const hub = new THREE.Mesh(
      new THREE.CylinderGeometry(0.08, 0.08, 0.18, 10).rotateX(Math.PI / 2),
      this.brassMat
    );
    wheelGroup.add(hub);
    this.coolantWheel = wheelGroup;
    parent.add(wheelGroup);

    // 8 animated interior relief steam puff meshes erupting upward when flushed
    const puffGeo = new THREE.SphereGeometry(0.24, 8, 6);
    for (let i = 0; i < 8; i++) {
      const mesh = new THREE.Mesh(
        puffGeo,
        new THREE.MeshBasicMaterial({
          color: 0xe6f4ff,
          transparent: true,
          opacity: 0,
          depthWrite: false,
        })
      );
      mesh.visible = false;
      parent.add(mesh);
      this.valvePuffs.push({ mesh, phase: i / 8, driftZ: (i % 2 === 0 ? 1 : -1) * 0.18 });
    }
  }

  private buildKineticFlywheel(parent: THREE.Group): void {
    const lo = this.lo;
    // Housing framing forward end of lower deck
    const housing = new THREE.Mesh(
      new THREE.BoxGeometry(1.1, 2.8, 3.6),
      this.steelDark
    );
    housing.position.set(16.65, lo + 1.4, 0);
    parent.add(housing);

    const fw = new THREE.Group();
    fw.position.set(15.85, lo + 1.55, 0);
    fw.rotation.y = Math.PI / 2;
    const fwSpin = new THREE.Group();
    const outerRim = new THREE.Mesh(
      new THREE.TorusGeometry(1.42, 0.16, 10, 28),
      this.steelMid
    );
    const brassBand = new THREE.Mesh(
      new THREE.TorusGeometry(1.24, 0.06, 8, 28),
      this.brassMat
    );
    fwSpin.add(outerRim, brassBand);
    for (let k = 0; k < 6; k++) {
      const sp = new THREE.Mesh(
        new THREE.BoxGeometry(0.16, 2.75, 0.14),
        this.steelBrushed
      );
      sp.rotation.z = (k * Math.PI) / 6;
      fwSpin.add(sp);
    }
    const hub = new THREE.Mesh(
      new THREE.CylinderGeometry(0.32, 0.32, 0.56, 12).rotateX(Math.PI / 2),
      this.brassMat
    );
    fwSpin.add(hub);
    fw.add(fwSpin);
    this.flywheel = fwSpin;
    parent.add(fw);

    // Twin amber warning indicator beacons flanking flywheel
    for (const side of [-1, 1]) {
      const mat = new THREE.MeshStandardMaterial({
        color: 0xffc66e,
        emissive: 0xff8c1a,
        emissiveIntensity: 1.6,
      });
      this.flywheelBeacons.push(mat);
      const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.14, 10, 8), mat);
      lamp.position.set(15.85, lo + 2.85, side * 1.68);
      parent.add(lamp);
    }
  }

  private buildDiagnosticsBench(parent: THREE.Group): void {
    const lo = this.lo;
    const desk = new THREE.Mesh(
      new THREE.BoxGeometry(2.1, 0.96, 0.88),
      this.steelMid
    );
    desk.position.set(6.6, lo + 0.48, -2.55);
    const top = new THREE.Mesh(
      new THREE.BoxGeometry(2.2, 0.08, 0.96),
      this.steelDark
    );
    top.position.set(6.6, lo + 0.98, -2.55);

    // Live animated CRT oscilloscope monitor
    const hood = new THREE.Mesh(
      new THREE.BoxGeometry(1.12, 0.66, 0.46),
      this.steelDark
    );
    hood.position.set(6.2, lo + 1.38, -2.66);
    const scopeScreen = new THREE.Mesh(
      new THREE.PlaneGeometry(0.98, 0.49),
      new THREE.MeshBasicMaterial({ map: this.scopeCv.tex })
    );
    scopeScreen.position.set(6.2, lo + 1.38, -2.42);

    // Live 3-dial Analog Brass Gauge Cluster
    const dialBox = new THREE.Mesh(
      new THREE.BoxGeometry(0.92, 0.42, 0.16),
      this.brassMat
    );
    dialBox.position.set(7.28, lo + 1.26, -2.64);
    const dialFace = new THREE.Mesh(
      new THREE.PlaneGeometry(0.84, 0.32),
      new THREE.MeshBasicMaterial({ map: this.dialsCv.tex })
    );
    dialFace.position.set(7.28, lo + 1.26, -2.55);

    parent.add(desk, top, hood, scopeScreen, dialBox, dialFace);
  }

  private buildBreakerPanel(parent: THREE.Group): void {
    const lo = this.lo;
    const cab = new THREE.Mesh(
      new THREE.BoxGeometry(1.95, 2.38, 0.62),
      this.steelDark
    );
    cab.position.set(5.4, lo + 1.19, 2.98);
    const frame = new THREE.Mesh(
      new THREE.BoxGeometry(1.78, 1.32, 0.08),
      this.brassMat
    );
    frame.position.set(5.4, lo + 1.56, 2.66);
    const matrix = new THREE.Mesh(
      new THREE.PlaneGeometry(1.66, 1.22),
      new THREE.MeshBasicMaterial({ map: this.gridCv.tex })
    );
    matrix.position.set(5.4, lo + 1.56, 2.61);
    matrix.rotation.y = Math.PI;

    // Master copper busbars & knife-switch lever
    for (const bx of [4.85, 5.4, 5.95]) {
      const bus = new THREE.Mesh(
        new THREE.BoxGeometry(0.06, 0.56, 0.06),
        this.copperMat
      );
      bus.position.set(bx, lo + 0.56, 2.64);
      parent.add(bus);
    }
    const knife = new THREE.Group();
    knife.position.set(5.4, lo + 0.78, 2.62);
    const handle = new THREE.Mesh(
      new THREE.BoxGeometry(0.46, 0.08, 0.08),
      this.redPaintMat
    );
    handle.position.z = -0.22;
    knife.add(handle);
    knife.rotation.x = 0.45;
    this.breakerKnife = knife;

    parent.add(cab, frame, matrix, knife);
  }

  private buildWorkBench(parent: THREE.Group): void {
    const lo = this.lo;
    const table = new THREE.Mesh(
      new THREE.BoxGeometry(2.35, 0.12, 0.92),
      this.walnutMat
    );
    table.position.set(2.6, lo + 0.90, 2.62);
    for (const lx of [1.6, 3.6]) {
      for (const lz of [2.25, 2.98]) {
        const leg = new THREE.Mesh(
          new THREE.BoxGeometry(0.10, 0.90, 0.10),
          this.steelDark
        );
        leg.position.set(lx, lo + 0.45, lz);
        parent.add(leg);
      }
    }
    // Pegboard with hanging brass wrenches & tools
    const board = new THREE.Mesh(
      new THREE.BoxGeometry(2.2, 1.05, 0.06),
      this.steelMid
    );
    board.position.set(2.6, lo + 1.56, 3.16);
    parent.add(table, board);
    for (let i = 0; i < 4; i++) {
      const tool = new THREE.Mesh(
        new THREE.BoxGeometry(0.08, 0.48 - (i % 2) * 0.12, 0.04),
        this.brassMat
      );
      tool.position.set(1.95 + i * 0.42, lo + 1.56, 3.10);
      parent.add(tool);
    }

    // Steel vice + emerald glass banker/work lamp + spare amber plasma cells
    const vice = new THREE.Mesh(
      new THREE.BoxGeometry(0.28, 0.22, 0.24),
      this.steelBrushed
    );
    vice.position.set(3.32, lo + 1.07, 2.38);
    const lampStem = new THREE.Mesh(
      new THREE.CylinderGeometry(0.03, 0.04, 0.46, 8),
      this.brassMat
    );
    lampStem.position.set(1.82, lo + 1.19, 2.86);
    const shade = new THREE.Mesh(
      new THREE.CylinderGeometry(0.11, 0.19, 0.14, 12),
      new THREE.MeshStandardMaterial({
        color: 0x2f8e5e,
        emissive: 0x1e6e42,
        emissiveIntensity: 0.9,
      })
    );
    shade.position.set(1.82, lo + 1.44, 2.76);
    parent.add(vice, lampStem, shade);

    const cellMat = new THREE.MeshStandardMaterial({
      color: 0xffd27a,
      emissive: 0xff8b1f,
      emissiveIntensity: 1.4,
    });
    for (let c = 0; c < 3; c++) {
      const cell = new THREE.Mesh(
        new THREE.CylinderGeometry(0.09, 0.09, 0.34, 10),
        cellMat
      );
      cell.position.set(2.38 + c * 0.24, lo + 1.13, 2.72);
      parent.add(cell);
    }

    // Animated welding/repair spark burst meshes
    const sparkGeo = new THREE.BoxGeometry(0.045, 0.045, 0.14);
    const sparkMat = new THREE.MeshBasicMaterial({ color: 0xffe488 });
    for (let i = 0; i < 10; i++) {
      const m = new THREE.Mesh(sparkGeo, sparkMat);
      m.position.set(2.85, lo + 1.15, 2.48);
      m.visible = false;
      parent.add(m);
      const a = (i / 10) * Math.PI * 2;
      this.workSparks.push({
        mesh: m,
        vx: Math.cos(a) * (0.9 + (i % 3) * 0.4),
        vy: 1.1 + (i % 4) * 0.35,
        vz: Math.sin(a) * (0.9 + (i % 3) * 0.35),
        phase: (i * 0.17) % 1,
      });
    }
  }

  private buildCommandBridge(parent: THREE.Group): void {
    const up = this.up;
    const daisY = up + 0.24;

    // Raised Captain's Bridge Dais (+0.24m) with 2 brass-edged steps
    const dais = new THREE.Mesh(
      new THREE.BoxGeometry(3.2, 0.24, 5.4),
      this.steelDark
    );
    dais.position.set(15.2, up + 0.12, 0);
    const step1 = new THREE.Mesh(
      new THREE.BoxGeometry(0.45, 0.12, 3.2),
      this.steelMid
    );
    step1.position.set(13.42, up + 0.06, 0);
    const stepEdge = new THREE.Mesh(
      new THREE.BoxGeometry(0.08, 0.04, 3.22),
      this.brassMat
    );
    stepEdge.position.set(13.21, up + 0.12, 0);
    const daisEdge = new THREE.Mesh(
      new THREE.BoxGeometry(0.08, 0.04, 5.42),
      this.brassMat
    );
    daisEdge.position.set(13.61, daisY, 0);
    parent.add(dais, step1, stepEdge, daisEdge);

    // Sculpted Oxblood-Leather Captain's Swivel Chair facing forward (+X)
    const chair = new THREE.Group();
    chair.position.set(15.05, daisY, 0);
    const pedestal = new THREE.Mesh(
      new THREE.CylinderGeometry(0.14, 0.28, 0.46, 12),
      this.brassMat
    );
    pedestal.position.y = 0.23;
    const seat = new THREE.Mesh(
      new THREE.BoxGeometry(0.68, 0.14, 0.72),
      this.leatherMat
    );
    seat.position.y = 0.50;
    const back = new THREE.Mesh(
      new THREE.BoxGeometry(0.14, 0.88, 0.68),
      this.leatherMat
    );
    back.position.set(-0.28, 0.96, 0);
    back.rotation.z = 0.14;
    const headrest = new THREE.Mesh(
      new THREE.BoxGeometry(0.16, 0.24, 0.48),
      this.brassMat
    );
    headrest.position.set(-0.36, 1.44, 0);
    for (const side of [-1, 1]) {
      const arm = new THREE.Mesh(
        new THREE.BoxGeometry(0.56, 0.10, 0.11),
        this.walnutMat
      );
      arm.position.set(0.02, 0.76, side * 0.36);
      chair.add(arm);
    }
    chair.add(pedestal, seat, back, headrest);
    parent.add(chair);

    // Wrap-Around Art-Deco Walnut & Gunmetal Helm Console
    const helmCenter = new THREE.Mesh(
      new THREE.BoxGeometry(0.88, 1.02, 2.75),
      this.walnutMat
    );
    helmCenter.position.set(16.05, daisY + 0.51, 0);
    const helmTop = new THREE.Mesh(
      new THREE.BoxGeometry(0.96, 0.08, 2.86),
      this.steelDark
    );
    helmTop.position.set(16.05, daisY + 1.04, 0);
    parent.add(helmCenter, helmTop);

    for (const side of [-1, 1]) {
      const wing = new THREE.Mesh(
        new THREE.BoxGeometry(1.75, 0.98, 0.72),
        this.walnutMat
      );
      wing.position.set(15.25, daisY + 0.49, side * 1.56);
      wing.rotation.y = side * -0.24;
      parent.add(wing);
    }

    // Backlit glowing button strips on helm
    const btnColors = [0xffb84d, 0x52e59d, 0xff5a48, 0x62e5ff];
    btnColors.forEach((col, i) => {
      const btn = new THREE.Mesh(
        new THREE.BoxGeometry(0.12, 0.06, 0.24),
        new THREE.MeshBasicMaterial({ color: col })
      );
      btn.position.set(15.78, daisY + 1.10, -0.78 + i * 0.52);
      parent.add(btn);
    });

    // Live Holographic Track & Telemetry HUD hovering straight and level above helm
    const holoW = 2.45;
    const holoH = 0.78;
    const holoY = daisY + 1.46;
    const holoX = 16.02;
    const holoFrame = new THREE.Mesh(
      new THREE.PlaneGeometry(holoW, holoH),
      new THREE.MeshBasicMaterial({
        map: this.holoCv.tex,
        transparent: true,
        opacity: 0.80,
        side: THREE.DoubleSide,
      })
    );
    holoFrame.position.set(holoX, holoY, 0);
    holoFrame.rotation.set(0, -Math.PI / 2, 0);
    const bezelTop = new THREE.Mesh(
      new THREE.BoxGeometry(0.05, 0.04, holoW + 0.06),
      this.brassMat
    );
    bezelTop.position.set(holoX, holoY + holoH * 0.5 + 0.02, 0);
    const bezelBot = bezelTop.clone();
    bezelBot.position.y = holoY - holoH * 0.5 - 0.02;
    parent.add(holoFrame, bezelTop, bezelBot);

    // Interactive Master Brass Throttle Quadrant (throttle_quadrant)
    const tBox = new THREE.Mesh(
      new THREE.BoxGeometry(0.56, 0.34, 0.42),
      this.steelDark
    );
    tBox.position.set(14.65, daisY + 1.04, -1.25);
    const tArc = new THREE.Mesh(
      new THREE.CylinderGeometry(0.24, 0.24, 0.08, 12, 1, false, 0, Math.PI).rotateX(Math.PI / 2),
      this.brassMat
    );
    tArc.position.set(14.65, daisY + 1.22, -1.25);
    const tLever = new THREE.Group();
    tLever.position.set(14.65, daisY + 1.20, -1.25);
    const tRod = new THREE.Mesh(
      new THREE.CylinderGeometry(0.026, 0.032, 0.48, 8),
      this.brassMat
    );
    tRod.position.y = 0.24;
    const tBar = new THREE.Mesh(
      new THREE.CylinderGeometry(0.042, 0.042, 0.30, 8).rotateX(Math.PI / 2),
      this.walnutMat
    );
    tBar.position.y = 0.48;
    tLever.add(tRod, tBar);
    this.throttleLever = tLever;
    parent.add(tBox, tArc, tLever);

    for (let i = 0; i < 4; i++) {
      const m = new THREE.MeshBasicMaterial({ color: i === 2 ? 0xffb84d : 0x333c44 });
      this.throttleLeds.push(m);
      const led = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.05, 0.06), m);
      led.position.set(14.44 + i * 0.14, daisY + 1.22, -1.46);
      parent.add(led);
    }

    // Interactive Overhead Brass Foghorn Lever & Chain (foghorn_pull)
    const whistleBase = new THREE.Mesh(
      new THREE.CylinderGeometry(0.14, 0.16, 0.28, 10),
      this.brassMat
    );
    whistleBase.position.set(14.65, up + 3.12, 1.25);
    const pullGroup = new THREE.Group();
    const chain = new THREE.Mesh(
      new THREE.CylinderGeometry(0.016, 0.016, 1.05, 6),
      this.brassMat
    );
    chain.position.y = -0.52;
    const grip = new THREE.Mesh(
      new THREE.CylinderGeometry(0.042, 0.042, 0.28, 8).rotateX(Math.PI / 2),
      this.redPaintMat
    );
    grip.position.y = -1.06;
    pullGroup.add(chain, grip);
    this.hornBaseY = up + 3.05;
    pullGroup.position.set(14.65, this.hornBaseY, 1.25);
    this.hornHandle = pullGroup;
    parent.add(whistleBase, pullGroup);

    // Interactive Prow Searchlight Switchbank (headlight_switch)
    const hlCab = new THREE.Mesh(
      new THREE.BoxGeometry(0.46, 0.52, 0.34),
      this.steelDark
    );
    hlCab.position.set(14.15, daisY + 1.18, 2.24);
    const hlLever = new THREE.Group();
    hlLever.position.set(14.15, daisY + 1.22, 2.06);
    const hlStem = new THREE.Mesh(
      new THREE.CylinderGeometry(0.025, 0.028, 0.26, 8),
      this.brassMat
    );
    hlStem.rotation.x = -Math.PI / 2;
    hlStem.position.z = -0.13;
    hlLever.add(hlStem);
    this.headlightLever = hlLever;
    parent.add(hlCab, hlLever);

    const hlColors = [0xfff0c4, 0xd8f3ff, 0xffb347];
    hlColors.forEach((col, i) => {
      const m = new THREE.MeshBasicMaterial({ color: i === 0 ? col : 0x2a3238 });
      this.headlightLeds.push(m);
      const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.042, 8, 6), m);
      bulb.position.set(14.01 + i * 0.14, daisY + 1.36, 2.06);
      parent.add(bulb);
    });
  }

  private buildNavAndRadar(parent: THREE.Group): void {
    const up = this.up;
    // Mahogany-and-brass 4,100 km Loop Cartography Table (nav_map)
    const base = new THREE.Mesh(
      new THREE.BoxGeometry(2.3, 0.92, 1.24),
      this.walnutMat
    );
    base.position.set(8.8, up + 0.46, -2.42);
    const rim = new THREE.Mesh(
      new THREE.BoxGeometry(2.42, 0.08, 1.34),
      this.brassMat
    );
    rim.position.set(8.8, up + 0.94, -2.42);
    const mapPlane = new THREE.Mesh(
      new THREE.PlaneGeometry(2.18, 1.12),
      new THREE.MeshBasicMaterial({ map: this.mapCv.tex })
    );
    mapPlane.rotation.x = -Math.PI / 2;
    mapPlane.position.set(8.8, up + 0.99, -2.42);

    // Hooded brass desk lamp & rolled map tubes
    const lampArm = new THREE.Mesh(
      new THREE.CylinderGeometry(0.028, 0.035, 0.48, 8),
      this.brassMat
    );
    lampArm.position.set(7.8, up + 1.18, -2.86);
    const shade = new THREE.Mesh(
      new THREE.ConeGeometry(0.16, 0.18, 10),
      this.brassMat
    );
    shade.position.set(7.86, up + 1.44, -2.76);
    shade.rotation.x = 0.45;
    parent.add(base, rim, mapPlane, lampArm, shade);

    for (let i = 0; i < 3; i++) {
      const tube = new THREE.Mesh(
        new THREE.CylinderGeometry(0.055, 0.055, 0.72, 8).rotateZ(Math.PI / 2),
        new THREE.MeshStandardMaterial({ color: 0xddd4be, roughness: 0.9 })
      );
      tube.position.set(9.82, up + 1.04 + (i === 2 ? 0.08 : 0), -2.82 + i * 0.11);
      parent.add(tube);
    }

    // Forward Ice-Radar Cabinet (x = 12.2, z = -2.65)
    const rCab = new THREE.Mesh(
      new THREE.BoxGeometry(1.15, 1.92, 0.65),
      this.steelDark
    );
    rCab.position.set(12.2, up + 0.96, -2.78);
    const scopeRim = new THREE.Mesh(
      new THREE.TorusGeometry(0.38, 0.05, 8, 22),
      this.brassMat
    );
    scopeRim.position.set(12.2, up + 1.46, -2.44);
    const scopeFace = new THREE.Mesh(
      new THREE.CircleGeometry(0.36, 22),
      new THREE.MeshBasicMaterial({ color: 0x0b2a22 })
    );
    scopeFace.position.set(12.2, up + 1.46, -2.43);
    const sweep = new THREE.Group();
    sweep.position.set(12.2, up + 1.46, -2.42);
    const needle = new THREE.Mesh(
      new THREE.BoxGeometry(0.03, 0.34, 0.02),
      new THREE.MeshBasicMaterial({ color: 0x52ffad })
    );
    needle.position.y = 0.16;
    sweep.add(needle);
    this.radarSweep = sweep;
    parent.add(rCab, scopeRim, scopeFace, sweep);
  }

  private buildTannoyBooth(parent: THREE.Group): void {
    const up = this.up;
    const desk = new THREE.Mesh(
      new THREE.BoxGeometry(1.45, 0.98, 0.82),
      this.steelDark
    );
    desk.position.set(11.4, up + 0.49, 2.55);
    const top = new THREE.Mesh(
      new THREE.BoxGeometry(1.52, 0.08, 0.88),
      this.walnutMat
    );
    top.position.set(11.4, up + 1.00, 2.55);

    // Vintage chrome gooseneck broadcast microphone
    const micBase = new THREE.Mesh(
      new THREE.CylinderGeometry(0.10, 0.12, 0.08, 10),
      this.brassMat
    );
    micBase.position.set(11.4, up + 1.08, 2.38);
    const micNeck = new THREE.Mesh(
      new THREE.CylinderGeometry(0.018, 0.022, 0.44, 8),
      this.steelBrushed
    );
    micNeck.position.set(11.4, up + 1.30, 2.34);
    micNeck.rotation.x = -0.25;
    const micHead = new THREE.Mesh(
      new THREE.SphereGeometry(0.068, 10, 8),
      this.steelBrushed
    );
    micHead.position.set(11.4, up + 1.50, 2.28);

    // Glowing red ON AIR lamp + live VU Meter
    this.onAirMat = new THREE.MeshStandardMaterial({
      color: 0x62221c,
      emissive: 0xff2b1f,
      emissiveIntensity: 0.25,
      roughness: 0.25,
    });
    const onAirBox = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.22, 0.16), this.onAirMat);
    onAirBox.position.set(11.4, up + 2.02, 2.94);
    const vu = new THREE.Mesh(
      new THREE.PlaneGeometry(0.86, 0.42),
      new THREE.MeshBasicMaterial({ map: this.vuCv.tex })
    );
    vu.position.set(11.4, up + 1.52, 2.90);
    vu.rotation.y = Math.PI;
    parent.add(desk, top, micBase, micNeck, micHead, onAirBox, vu);
  }

  private buildCrewAlcove(parent: THREE.Group): void {
    const up = this.up;
    // Tufted oxblood-leather bench
    const seat = new THREE.Mesh(
      new THREE.BoxGeometry(1.75, 0.46, 0.68),
      this.leatherMat
    );
    seat.position.set(6.2, up + 0.23, 2.92);
    const back = new THREE.Mesh(
      new THREE.BoxGeometry(1.75, 0.62, 0.14),
      this.leatherMat
    );
    back.position.set(6.2, up + 0.66, 3.22);

    // Brass side table with coffee urn & mug
    const tblTop = new THREE.Mesh(
      new THREE.CylinderGeometry(0.32, 0.32, 0.05, 16),
      this.brassMat
    );
    tblTop.position.set(7.35, up + 0.68, 2.68);
    const tblLeg = new THREE.Mesh(
      new THREE.CylinderGeometry(0.05, 0.16, 0.68, 10),
      this.steelDark
    );
    tblLeg.position.set(7.35, up + 0.34, 2.68);
    const urn = new THREE.Mesh(
      new THREE.CylinderGeometry(0.11, 0.13, 0.34, 12),
      this.copperMat
    );
    urn.position.set(7.35, up + 0.87, 2.68);
    const mug = new THREE.Mesh(
      new THREE.CylinderGeometry(0.045, 0.04, 0.09, 8),
      new THREE.MeshStandardMaterial({ color: 0xe6dfd0, roughness: 0.45 })
    );
    mug.position.set(7.16, up + 0.75, 2.58);

    // Framed Eternal Engine blueprint mounted on starboard bulkhead
    const bpTex = makeBlueprintTex();
    const bpFrame = new THREE.Mesh(
      new THREE.BoxGeometry(2.38, 1.24, 0.06),
      this.brassMat
    );
    bpFrame.position.set(6.3, up + 1.88, CAR_HALF_W - 0.18);
    const bpFace = new THREE.Mesh(
      new THREE.PlaneGeometry(2.24, 1.12),
      new THREE.MeshBasicMaterial({ map: bpTex })
    );
    bpFace.position.set(6.3, up + 1.88, CAR_HALF_W - 0.22);
    bpFace.rotation.y = Math.PI;
    parent.add(seat, back, tblTop, tblLeg, urn, mug, bpFrame, bpFace);
  }

  private buildInteractableHitboxes(
    parent: THREE.Group,
    pickMeshes: THREE.Object3D[],
    locoCarIdx: number
  ): void {
    const baseX = locoCarIdx * CAR_LEN;
    const hitMat = new THREE.MeshBasicMaterial({ visible: false });
    for (const item of LOCO_INTERACTABLES) {
      const floorY = item.floor === 1 ? this.up : this.lo;
      const box = new THREE.Mesh(new THREE.BoxGeometry(1.15, 1.85, 1.15), hitMat);
      box.position.set(item.localX, floorY + 0.95, item.localZ);
      box.userData = {
        clickKind: "locoObj",
        objId: item.id,
        floor: item.floor,
        worldX: baseX + item.localX,
        worldZ: item.localZ,
      };
      parent.add(box);
      pickMeshes.push(box);

      const ring = new THREE.Mesh(
        new THREE.RingGeometry(0.46, 0.60, 20).rotateX(-Math.PI / 2),
        new THREE.MeshBasicMaterial({
          color: 0xffb84d,
          transparent: true,
          opacity: 0.22,
          side: THREE.DoubleSide,
          depthWrite: false,
        })
      );
      ring.position.set(item.standX, floorY + 0.04, item.standZ);
      parent.add(ring);
      this.proxyRings.set(item.id, ring);
    }
  }

  // ===== LIVE THROTTLED CANVAS REDRAWS =====

  private redrawScope(t: number, cond: number, boost: number, scanT: number): void {
    const { ctx, cv, tex } = this.scopeCv;
    ctx.fillStyle = "#081814";
    ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.strokeStyle = "rgba(80, 220, 165, 0.16)";
    ctx.lineWidth = 1;
    for (let x = 0; x <= cv.width; x += 32) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, cv.height);
      ctx.stroke();
    }
    for (let y = 0; y <= cv.height; y += 32) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(cv.width, y);
      ctx.stroke();
    }
    const unstable = cond < 50 || boost > 0;
    ctx.strokeStyle = unstable ? "#ffaa42" : "#52ffad";
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    for (let x = 0; x <= cv.width; x += 4) {
      const jitter = unstable ? Math.sin(x * 0.4 + t * 18) * 14 : 0;
      const y =
        cv.height * 0.52 +
        Math.sin(x * 0.08 + t * (boost > 0 ? 14 : 7)) * 28 +
        jitter;
      if (x === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
    if (scanT > 0) {
      const sx = ((t * 140) % cv.width);
      ctx.fillStyle = "rgba(110, 240, 255, 0.25)";
      ctx.fillRect(sx - 8, 0, 16, cv.height);
    }
    const hz = (50 + (unstable ? Math.sin(t * 9) * 3.4 : Math.sin(t * 1.3) * 0.1)).toFixed(1);
    ctx.fillStyle = unstable ? "#ffd178" : "#9effcf";
    ctx.font = "700 16px 'IBM Plex Mono', monospace";
    ctx.fillText(`${hz} HZ`, 10, 22);
    tex.needsUpdate = true;
  }

  private redrawDials(cond: number, thr: number, boost: number): void {
    const { ctx, cv, tex } = this.dialsCv;
    ctx.fillStyle = "#171c22";
    ctx.fillRect(0, 0, cv.width, cv.height);
    const items = [
      { label: "BAR", val: Math.min(1, 0.25 + thr * 0.4 + (boost > 0 ? 0.3 : 0)) },
      { label: "CORE°", val: Math.min(1, (100 - cond) * 0.008 + thr * 0.25 + 0.2) },
      { label: "KW", val: Math.min(1, 0.3 + thr * 0.42 + (boost > 0 ? 0.25 : 0)) },
    ];
    items.forEach((it, i) => {
      const cx = 44 + i * 84;
      const cy = 48;
      ctx.strokeStyle = "#c9a050";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(cx, cy, 30, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = "#efe8d4";
      ctx.beginPath();
      ctx.arc(cx, cy, 27, 0, Math.PI * 2);
      ctx.fill();
      const ang = -Math.PI * 0.8 + it.val * Math.PI * 1.6;
      ctx.strokeStyle = it.val > 0.78 ? "#c92c20" : "#1c2026";
      ctx.lineWidth = 2.6;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(ang) * 21, cy + Math.sin(ang) * 21);
      ctx.stroke();
      ctx.fillStyle = "#1c2026";
      ctx.font = "700 10px 'IBM Plex Mono', monospace";
      ctx.textAlign = "center";
      ctx.fillText(it.label, cx, cy + 19);
    });
    tex.needsUpdate = true;
  }

  private redrawGrid(
    cars: Array<{ short: string; power: number; condition: number }>,
    totalPower: number
  ): void {
    const { ctx, cv, tex } = this.gridCv;
    ctx.fillStyle = "#11161c";
    ctx.fillRect(0, 0, cv.width, cv.height);
    const brownout = totalPower > 16;
    ctx.fillStyle = brownout ? "#ff5242" : "#ffd284";
    ctx.font = "700 15px 'IBM Plex Mono', monospace";
    ctx.textAlign = "left";
    ctx.fillText(brownout ? `BROWNOUT · ${totalPower}/16` : `GRID LOAD · ${totalPower}/16`, 12, 22);
    cars.slice(0, 10).forEach((c, i) => {
      const col = i < 5 ? 0 : 1;
      const row = i % 5;
      const x = 12 + col * 122;
      const y = 38 + row * 29;
      ctx.fillStyle = "#cbd6de";
      ctx.font = "600 11px 'IBM Plex Mono', monospace";
      ctx.fillText(c.short, x, y + 14);
      for (let p = 0; p < 3; p++) {
        ctx.fillStyle =
          p < c.power ? (c.condition < 40 ? "#ff6848" : "#52e59d") : "#28313a";
        ctx.fillRect(x + 48 + p * 16, y + 4, 12, 13);
      }
    });
    tex.needsUpdate = true;
  }

  private redrawHolo(
    thrCur: number,
    dist: number,
    thrTarget: number,
    cond: number,
    weather: string
  ): void {
    const { ctx, cv, tex } = this.holoCv;
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.fillStyle = "rgba(8, 28, 42, 0.72)";
    ctx.fillRect(6, 6, cv.width - 12, cv.height - 12);
    ctx.strokeStyle = "rgba(98, 229, 255, 0.85)";
    ctx.lineWidth = 2.5;
    ctx.strokeRect(6, 6, cv.width - 12, cv.height - 12);

    // Animated forward perspective track rails
    const vx = 256;
    const vy = 48;
    ctx.strokeStyle = "rgba(98, 229, 255, 0.55)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(vx - 18, vy);
    ctx.lineTo(130, 178);
    ctx.moveTo(vx + 18, vy);
    ctx.lineTo(382, 178);
    ctx.stroke();
    const off = (dist * 8) % 1;
    for (let i = 0; i < 6; i++) {
      const k = (i + off) / 6;
      const py = vy + k * k * 130;
      const hw = 18 + k * k * 108;
      ctx.beginPath();
      ctx.moveTo(vx - hw, py);
      ctx.lineTo(vx + hw, py);
      ctx.stroke();
    }

    const kmh = Math.round(thrCur * 220);
    const notch =
      thrTarget === 0 ? "STOP" : thrTarget < 0.8 ? "SLOW" : thrTarget > 1.2 ? "FAST" : "1×";
    ctx.fillStyle = "#b8f4ff";
    ctx.font = "700 32px 'IBM Plex Mono', monospace";
    ctx.textAlign = "left";
    ctx.fillText(`${kmh}`, 24, 62);
    ctx.font = "600 13px 'IBM Plex Mono', monospace";
    ctx.fillText("KM/H", 24, 82);
    ctx.fillStyle = "#ffd980";
    ctx.fillText(`THROTTLE ${notch}`, 24, 122);
    ctx.fillStyle = "#b8f4ff";
    ctx.fillText(`DIST ${dist.toFixed(1)} KM`, 24, 148);

    ctx.textAlign = "right";
    ctx.fillStyle = cond < 40 ? "#ff6b52" : "#78ffb8";
    ctx.font = "700 26px 'IBM Plex Mono', monospace";
    ctx.fillText(`${Math.round(cond)}%`, cv.width - 24, 62);
    ctx.font = "600 13px 'IBM Plex Mono', monospace";
    ctx.fillText("CORE INTEGRITY", cv.width - 24, 82);
    ctx.fillStyle = "#b8f4ff";
    ctx.fillText(weather.toUpperCase(), cv.width - 24, 122);
    tex.needsUpdate = true;
  }

  private redrawMap(dist: number, t: number, scanT: number): void {
    const { ctx, cv, tex } = this.mapCv;
    ctx.fillStyle = "#0e1d29";
    ctx.fillRect(0, 0, cv.width, cv.height);
    const cx = 192;
    const cy = 128;
    const rx = 142;
    const ry = 88;
    ctx.strokeStyle = "rgba(180, 224, 245, 0.25)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, 48, 0, Math.PI * 2);
    ctx.stroke();

    // Mysterious dotted spur line
    ctx.setLineDash([6, 5]);
    ctx.strokeStyle = "#ff9d52";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx + rx * 0.65, cy - ry * 0.72);
    ctx.lineTo(356, 26);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "#ffbd80";
    ctx.font = "600 10px 'IBM Plex Mono', monospace";
    ctx.fillText("SPUR ?", 320, 22);

    // 4,100 km loop track
    ctx.strokeStyle = "#62d6ff";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    ctx.stroke();

    const sectors = ["VALLEY", "PASS", "BRIDGE", "RUINS", "AURORA"];
    ctx.font = "700 11px 'IBM Plex Mono', monospace";
    ctx.textAlign = "center";
    ctx.fillStyle = "#9ad8ee";
    sectors.forEach((sec, i) => {
      const a = (i / 5) * Math.PI * 2 - Math.PI / 2;
      ctx.fillText(sec, cx + Math.cos(a) * (rx - 28), cy + Math.sin(a) * (ry - 22) + 4);
    });

    // Live pulsing train marker
    const trainA = ((dist / 60) * Math.PI * 2) - Math.PI / 2;
    const tx = cx + Math.cos(trainA) * rx;
    const ty = cy + Math.sin(trainA) * ry;
    const pulse = 8 + Math.sin(t * 5) * 3;
    ctx.strokeStyle = "rgba(255, 198, 92, 0.7)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(tx, ty, pulse, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = "#ffd166";
    ctx.beginPath();
    ctx.arc(tx, ty, 5, 0, Math.PI * 2);
    ctx.fill();

    if (scanT > 0) {
      const pr = ((t * 90) % 160);
      ctx.strokeStyle = `rgba(98, 255, 210, ${Math.max(0, 1 - pr / 160)})`;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(tx, ty, pr, 0, Math.PI * 2);
      ctx.stroke();
    }

    ctx.fillStyle = "#e8f4fa";
    ctx.font = "700 12px 'IBM Plex Mono', monospace";
    ctx.fillText(`4,100 KM LOOP · ${dist.toFixed(1)} KM`, cx, 240);
    tex.needsUpdate = true;
  }

  private redrawVu(t: number, tannoyT: number): void {
    const { ctx, cv, tex } = this.vuCv;
    ctx.fillStyle = "#161b20";
    ctx.fillRect(0, 0, cv.width, cv.height);
    const active = tannoyT > 0;
    ctx.fillStyle = active ? "#ff5242" : "#788692";
    ctx.font = "700 13px 'IBM Plex Mono', monospace";
    ctx.fillText(active ? "● ON AIR · ALL CARS" : "STANDBY", 12, 22);
    for (let i = 0; i < 12; i++) {
      const amp = active
        ? 0.25 + 0.72 * Math.abs(Math.sin(t * 11 + i * 0.9))
        : 0.08 + 0.06 * Math.abs(Math.sin(t * 2 + i));
      const h = amp * 52;
      ctx.fillStyle = i > 9 ? "#ff5a48" : i > 6 ? "#ffbe52" : "#52e59d";
      ctx.fillRect(14 + i * 14, 82 - h, 10, h);
    }
    tex.needsUpdate = true;
  }

  update(s: SceneSnapshot, _dt: number, t: number, active: boolean): void {
    if (!active) return;

    const loco = s.carriages[s.carriages.length - 1];
    const cond = loco?.condition ?? 60;
    const thr = s.throttleCur;
    const boostMult = s.speedBoost > 0 ? 2.15 : 1.0;

    // Hero gyroscope rings & glowing plasma shell
    if (this.reactorRings.length >= 3) {
      this.reactorRings[0].rotation.x = t * 1.15 * boostMult;
      this.reactorRings[0].rotation.y = t * 0.65 * boostMult;
      this.reactorRings[1].rotation.y = -t * 1.45 * boostMult;
      this.reactorRings[1].rotation.z = t * 0.85 * boostMult;
      this.reactorRings[2].rotation.x = -t * 0.75 * boostMult;
      this.reactorRings[2].rotation.z = -t * 1.05 * boostMult;
    }
    this.reactorInnerMat.emissiveIntensity =
      (s.speedBoost > 0 ? 3.8 : 2.3) + Math.sin(t * (s.speedBoost > 0 ? 9 : 3.5)) * 0.65;
    this.reactorInnerMat.emissive.setHex(cond < 38 ? 0xff5a2e : 0xffc864);
    this.reactorShellMat.emissive.setHex(s.speedBoost > 0 ? 0xffea8a : cond < 38 ? 0xff4022 : 0xff7b1c);
    this.reactorShellMat.opacity = 0.34 + 0.14 * Math.sin(t * 4.2);

    // 4 reciprocating drive pistons & kinetic flywheel driven by throttleCur
    const pistonRate = 1.6 + thr * 6.5 * boostMult;
    for (const p of this.pistons) {
      p.mesh.position.y = p.baseY + Math.sin(t * pistonRate + p.phase) * 0.34;
    }
    this.flywheel.rotation.z += _dt * (0.35 + thr * 2.8 * boostMult);
    const beaconFlash = cond < 42 || s.speedBoost > 0 ? 0.5 + 0.5 * Math.sin(t * 8) : 0.75;
    for (const bm of this.flywheelBeacons) {
      bm.emissive.setHex(cond < 42 ? 0xff3b24 : 0xff9a2e);
      bm.emissiveIntensity = beaconFlash * 2.2;
    }

    // Trench & uplight pulse
    this.trenchMat.emissiveIntensity = 0.85 + 0.55 * Math.sin(t * (2.5 + thr * 3));
    this.uplightMat.emissiveIntensity = cond < 40 ? 0.8 + 0.6 * Math.sin(t * 6) : 1.45;

    // Interactive overdrive lever tilt
    const targetOv = s.speedBoost > 0 ? 0.58 : -0.35;
    this.overdriveLever.rotation.x += (targetOv - this.overdriveLever.rotation.x) * Math.min(1, _dt * 8);

    // Cryo-coolant color, handwheel spin & interior relief steam puffs
    this.coolantMat.emissive.setHex(
      cond < 45 || s.speedBoost > 0 ? 0xff7c2e : 0x1e9bc4
    );
    if (s.locoValveSpinT > 0) {
      this.coolantWheel.rotation.z += _dt * 9.5;
      for (const pf of this.valvePuffs) {
        const ph = (t * 1.4 + pf.phase) % 1;
        pf.mesh.visible = true;
        pf.mesh.position.set(12.2 + Math.sin(t * 5 + pf.phase * 10) * 0.14, this.lo + 1.5 + ph * 2.0, -2.05 + pf.driftZ * ph);
        pf.mesh.scale.setScalar(0.55 + ph * 1.6);
        (pf.mesh.material as THREE.MeshBasicMaterial).opacity = 0.55 * (1 - ph);
      }
    } else {
      for (const pf of this.valvePuffs) pf.mesh.visible = false;
    }

    // Breaker knife-switch lever
    this.breakerKnife.rotation.x = s.totalPower > 16 ? -0.55 : 0.45;

    // Workbench repair sparks
    if (s.locoSparkT > 0) {
      for (const sp of this.workSparks) {
        const ph = (t * 3.8 + sp.phase) % 1;
        sp.mesh.visible = true;
        sp.mesh.position.set(
          2.85 + sp.vx * ph * 0.55,
          this.lo + 1.15 + sp.vy * ph * 0.65 - 1.6 * ph * ph,
          2.48 + sp.vz * ph * 0.55
        );
      }
    } else {
      for (const sp of this.workSparks) sp.mesh.visible = false;
    }

    // Master Throttle Quadrant handle & notch LEDs
    const notchIdx =
      s.throttleTarget === 0 ? 0 : s.throttleTarget < 0.8 ? 1 : s.throttleTarget > 1.2 ? 3 : 2;
    const targetAng = 0.72 - notchIdx * 0.48;
    this.throttleLever.rotation.z += (targetAng - this.throttleLever.rotation.z) * Math.min(1, _dt * 8);
    this.throttleLeds.forEach((m, i) => {
      m.color.setHex(i === notchIdx ? (i === 0 ? 0xff4538 : 0xffc652) : 0x262e36);
    });

    // Overhead Foghorn pull displacement
    const targetHornY = this.hornBaseY - (s.locoHornPullT > 0 ? 0.34 : 0);
    this.hornHandle.position.y += (targetHornY - this.hornHandle.position.y) * Math.min(1, _dt * 12);

    // Prow Searchlight Switch lever & mode LEDs
    const hlAng = (s.headlightMode - 1) * 0.42;
    this.headlightLever.rotation.y += (hlAng - this.headlightLever.rotation.y) * Math.min(1, _dt * 10);
    const hlCols = [0xfff0c4, 0x9cecff, 0xffaa38];
    this.headlightLeds.forEach((m, i) => {
      m.color.setHex(i === s.headlightMode ? hlCols[i] : 0x242c34);
    });

    // Tannoy ON AIR lamp & ice-radar sweep
    this.onAirMat.emissiveIntensity =
      s.locoTannoyT > 0 ? 2.2 + 0.8 * Math.sin(t * 10) : 0.12;
    this.radarSweep.rotation.z = -t * 1.9;

    // Highlight proximity ring for nearest interactive object
    this.proxyRings.forEach((ring, id) => {
      const mat = ring.material as THREE.MeshBasicMaterial;
      if (s.nearLocoObjId === id) {
        mat.opacity = 0.65 + 0.25 * Math.sin(t * 6);
        ring.scale.setScalar(1.0 + 0.08 * Math.sin(t * 6));
      } else {
        mat.opacity = 0.18;
        ring.scale.setScalar(1.0);
      }
    });

    // Throttled live CanvasTexture redraws (~7 Hz)
    if (t - this.lastDraw >= 0.14) {
      this.lastDraw = t;
      this.redrawScope(t, cond, s.speedBoost, s.locoScanT);
      this.redrawDials(cond, thr, s.speedBoost);
      this.redrawGrid(s.carriages, s.totalPower);
      this.redrawHolo(thr, s.distance, s.throttleTarget, cond, s.weather);
      this.redrawMap(s.distance, t, s.locoScanT);
      this.redrawVu(t, s.locoTannoyT);
    }
  }
}
