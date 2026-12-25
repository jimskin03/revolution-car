import * as THREE from "three";
import { CAR_LEN, TRAIN_TOTAL_LEN } from "./types3d";

export type TrackSectorId =
  | "mountain_ascent"
  | "abyssal_bridge"
  | "hairpin_turn"
  | "mountain_descent"
  | "trestle_gorge"
  | "crater_sbend";

export interface TrackSectorInfo {
  id: TrackSectorId;
  icon: string;
  label: string;
  tagline: string;
  startS: number;
  endS: number;
  jumpOffsetS: number;
}

export const SECTOR_LEN = 240;
export const TRACK_CYCLE_LEN = SECTOR_LEN * 6; // 1440m repeating loop

export const TRACK_SECTORS: readonly TrackSectorInfo[] = [
  {
    id: "mountain_ascent",
    icon: "⛰️",
    label: "Mountain Ledge",
    tagline: "Ascending sheer rock-and-ice canyon walls through the storm",
    startS: 0,
    endS: 240,
    jumpOffsetS: 120,
  },
  {
    id: "abyssal_bridge",
    icon: "🌉",
    label: "Abyssal Viaduct",
    tagline: "Towering frosted steel span over a deep glacial chasm",
    startS: 240,
    endS: 480,
    jumpOffsetS: 360,
  },
  {
    id: "hairpin_turn",
    icon: "↪",
    label: "Hairpin Gorge",
    tagline: "Sharp banked curve skirting frozen megacity ruins",
    startS: 480,
    endS: 720,
    jumpOffsetS: 600,
  },
  {
    id: "mountain_descent",
    icon: "↘",
    label: "Ridge Descent",
    tagline: "Plunging steep grade down a windswept glacier pass",
    startS: 720,
    endS: 960,
    jumpOffsetS: 840,
  },
  {
    id: "trestle_gorge",
    icon: "🚇",
    label: "Avalanche Tunnel",
    tagline: "Snow-crusted avalanche sheds plunging through darkness over the gorge",
    startS: 960,
    endS: 1200,
    jumpOffsetS: 1080,
  },
  {
    id: "crater_sbend",
    icon: "❄️",
    label: "Glacier S-Bend",
    tagline: "Banking alternating S-curves through frozen river gorges",
    startS: 1200,
    endS: 1440,
    jumpOffsetS: 1320,
  },
];

export interface TrackProfile {
  curvature: number; // rad/m (+ turns toward +Z right, - turns toward -Z left)
  grade: number; // tan(pitch)
  bank: number; // radians roll around tangent
  bridgeW: number; // 0..1 suspension viaduct over chasm
  trestleW: number; // 0..1 high steel trestle over gorge
  tunnelW: number; // 0..1 ruined avalanche snow-shed arches
  cliffSide: number; // -1 cliff on -Z, +1 cliff on +Z, 0 balanced/chasm
  cliffHeight: number; // meters
  valleyDepth: number; // meters
  sectorId: TrackSectorId;
}

export interface TrackSample {
  u: number;
  pos: THREE.Vector3;
  tangent: THREE.Vector3;
  right: THREE.Vector3;
  up: THREE.Vector3;
  quat: THREE.Quaternion;
  yaw: number;
  pitch: number;
  bank: number;
  curvature: number;
  bridgeW: number;
  trestleW: number;
  tunnelW: number;
  cliffSide: number;
  cliffHeight: number;
  valleyDepth: number;
  worldS: number;
}

export interface TrackHudInfo {
  id: TrackSectorId;
  icon: string;
  label: string;
  tagline: string;
  gradeDeg: number;
  curveDeg: number;
  isBridge: boolean;
  isTunnel: boolean;
}

// Start right on an ascending curve cresting toward the Abyssal Bridge
let trackManualOffset = 140;
let lastRefWorldS = 140 + TRAIN_TOTAL_LEN * 0.5;

const clamp01 = (v: number): number => Math.max(0, Math.min(1, v));
const smoothstep = (e0: number, e1: number, x: number): number => {
  const t = clamp01((x - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
};

function modCycle(s: number): number {
  let m = s % TRACK_CYCLE_LEN;
  if (m < 0) m += TRACK_CYCLE_LEN;
  return m;
}

// Smooth window that is 1 inside [start+blend, end-blend] and fades cleanly across boundaries
function sectorEnvelope(m: number, start: number, end: number, blend = 38): number {
  // Handle wrap-around cleanly via shortest signed distance to center
  const center = (start + end) * 0.5;
  const half = (end - start) * 0.5;
  let d = m - center;
  if (d > TRACK_CYCLE_LEN * 0.5) d -= TRACK_CYCLE_LEN;
  if (d < -TRACK_CYCLE_LEN * 0.5) d += TRACK_CYCLE_LEN;
  const ad = Math.abs(d);
  if (ad >= half + blend) return 0;
  if (ad <= half - blend) return 1;
  return 1 - smoothstep(half - blend, half + blend, ad);
}

export function evalTrackProfile(worldS: number): TrackProfile {
  const m = modCycle(worldS);

  const wAsc = sectorEnvelope(m, 0, 240, 42);
  const wBrg = sectorEnvelope(m, 240, 480, 42);
  const wHpn = sectorEnvelope(m, 480, 720, 42);
  const wDsc = sectorEnvelope(m, 720, 960, 42);
  const wTrs = sectorEnvelope(m, 960, 1200, 42);
  const wSbn = sectorEnvelope(m, 1200, 1440, 42);

  const totalW = Math.max(1e-5, wAsc + wBrg + wHpn + wDsc + wTrs + wSbn);

  // S-curve alternating curvature within crater_sbend
  const sbnPhase = clamp01((m - 1200) / 240);
  const sbnKappa = Math.sin(sbnPhase * Math.PI * 2) * 0.0062;

  const curvature =
    (wAsc * 0.0028 +
      wBrg * -0.0018 +
      wHpn * -0.0064 +
      wDsc * 0.0034 +
      wTrs * -0.0032 +
      wSbn * sbnKappa) /
    totalW;

  const grade =
    (wAsc * 0.16 +
      wBrg * 0.005 +
      wHpn * 0.025 +
      wDsc * -0.165 +
      wTrs * -0.02 +
      wSbn * Math.sin(sbnPhase * Math.PI * 2) * 0.045) /
    totalW;

  // Realistic canted banking proportional to curvature (up to ~6.0° on hairpin)
  const bank = Math.max(-0.115, Math.min(0.115, curvature * 16.5));

  const bridgeW = clamp01(wBrg / totalW);
  const trestleW = clamp01(wTrs / totalW);
  const tunnelW = smoothstep(0.18, 0.55, trestleW);

  const cliffSide = (wAsc * -1.0 + wHpn * -0.75 + wDsc * -0.85 + wSbn * -0.35) / totalW;
  const cliffHeight =
    (wAsc * 58 + wBrg * 0 + wHpn * 44 + wDsc * 62 + wTrs * 24 + wSbn * 30) / totalW;
  const valleyDepth =
    (wAsc * 38 + wBrg * 60 + wHpn * 28 + wDsc * 44 + wTrs * 54 + wSbn * 22) / totalW;

  const idx = Math.min(5, Math.floor(m / SECTOR_LEN));
  const sectorId = TRACK_SECTORS[idx].id;

  return {
    curvature,
    grade,
    bank,
    bridgeW,
    trestleW,
    tunnelW,
    cliffSide,
    cliffHeight,
    valleyDepth,
    sectorId,
  };
}

export function getTrackManualOffset(): number {
  return trackManualOffset;
}

/** Jump the rail spline forward to the sweet spot of the next rail sector without changing gameplay distance. */
export function cycleTrackSegment(): TrackSectorInfo {
  const curMod = modCycle(lastRefWorldS);
  const curIdx = Math.min(5, Math.floor(curMod / SECTOR_LEN));
  const nextIdx = (curIdx + 1) % TRACK_SECTORS.length;
  const target = TRACK_SECTORS[nextIdx];
  let delta = target.jumpOffsetS - curMod;
  if (delta <= 20) delta += TRACK_CYCLE_LEN;
  trackManualOffset += delta;
  return target;
}

export function getTrackHud(): TrackHudInfo {
  const p = evalTrackProfile(lastRefWorldS);
  const info = TRACK_SECTORS.find((s) => s.id === p.sectorId) ?? TRACK_SECTORS[0];
  const gradeDeg = Math.round((Math.atan(p.grade) * 180) / Math.PI);
  const curveDeg = Math.round((p.curvature * TRAIN_TOTAL_LEN * 180) / Math.PI);
  return {
    id: info.id,
    icon: info.icon,
    label: info.label,
    tagline: info.tagline,
    gradeDeg,
    curveDeg,
    isBridge: p.bridgeW > 0.35 || p.trestleW > 0.35,
    isTunnel: p.tunnelW > 0.35,
  };
}

const U_MIN = -210;
const U_MAX = 330;
const SAMPLE_COUNT = 261;
const DU = (U_MAX - U_MIN) / (SAMPLE_COUNT - 1); // ~2.077m
const U_REF = TRAIN_TOTAL_LEN * 0.5; // 90m
const WORLD_UP = new THREE.Vector3(0, 1, 0);

function makeSample(u: number): TrackSample {
  return {
    u,
    pos: new THREE.Vector3(u, 0, 0),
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
    worldS: u,
  };
}

/**
 * Relative-anchor 3D rail spline evaluated over u in [-210, +330].
 * Anchored at u_ref = TRAIN_TOTAL_LEN * 0.5 = (90, 0, 0) with horizontal relYaw = 0 (+X),
 * while true pitch and banking cant are preserved so the entire train snakes up/down hills and leans into curves.
 */
export class TrackSpline {
  readonly uMin = U_MIN;
  readonly uMax = U_MAX;
  readonly sampleCount = SAMPLE_COUNT;
  readonly samples: TrackSample[] = [];
  worldHeadingRad = 0;
  scrollS = 0;

  private refIdx: number;
  private prevScrollS: number | null = null;
  private tmpRotMat = new THREE.Matrix4();
  private tmpRollQuat = new THREE.Quaternion();
  private tmpYawQuat = new THREE.Quaternion();
  private tmpDelta = new THREE.Vector3();
  private tmpSample: TrackSample = makeSample(0);
  private tmpCarSample: TrackSample = makeSample(0);

  constructor() {
    for (let i = 0; i < SAMPLE_COUNT; i++) {
      this.samples.push(makeSample(U_MIN + i * DU));
    }
    this.refIdx = Math.round((U_REF - U_MIN) / DU);
    this.update(0);
  }

  private fillFrame(
    s: TrackSample,
    x: number,
    y: number,
    z: number,
    yaw: number,
    prof: TrackProfile,
    worldS: number
  ): void {
    const pitch = Math.atan(prof.grade);
    const cp = Math.cos(pitch);
    const sp = Math.sin(pitch);
    const cy = Math.cos(yaw);
    const sy = Math.sin(yaw);

    s.pos.set(x, y, z);
    s.tangent.set(cp * cy, sp, cp * sy).normalize();

    // Unbanked horizontal right = tangent x worldUp (points +Z when tangent is +X)
    s.right.set(-sy, 0, cy).normalize();
    // Unbanked up = right x tangent (Wait: check right-hand rule! right=(0,0,1), tangent=(1,0,0) -> (0,0,1)x(1,0,0)=(0,1,0)!)
    s.up.crossVectors(s.right, s.tangent).normalize();

    // Apply banking cant around tangent axis
    this.tmpRollQuat.setFromAxisAngle(s.tangent, prof.bank);
    s.right.applyQuaternion(this.tmpRollQuat).normalize();
    s.up.applyQuaternion(this.tmpRollQuat).normalize();

    // Basis matrix: local +X = tangent, local +Y = up, local +Z = right
    this.tmpRotMat.makeBasis(s.tangent, s.up, s.right);
    s.quat.setFromRotationMatrix(this.tmpRotMat);

    s.yaw = yaw;
    s.pitch = pitch;
    s.bank = prof.bank;
    s.curvature = prof.curvature;
    s.bridgeW = prof.bridgeW;
    s.trestleW = prof.trestleW;
    s.tunnelW = prof.tunnelW;
    s.cliffSide = prof.cliffSide;
    s.cliffHeight = prof.cliffHeight;
    s.valleyDepth = prof.valleyDepth;
    s.worldS = worldS;
  }

  update(baseScrollM: number): void {
    const scrollS = baseScrollM + trackManualOffset;
    if (this.prevScrollS !== null) {
      const ds = scrollS - this.prevScrollS;
      if (Math.abs(ds) < 600) {
        const refProf = evalTrackProfile(scrollS + U_REF);
        this.worldHeadingRad += refProf.curvature * ds;
      }
    }
    this.prevScrollS = scrollS;
    this.scrollS = scrollS;
    lastRefWorldS = scrollS + U_REF;

    const rIdx = this.refIdx;
    const refU = U_MIN + rIdx * DU;
    const refProf = evalTrackProfile(scrollS + refU);
    this.fillFrame(this.samples[rIdx], refU, 0, 0, 0, refProf, scrollS + refU);

    // Integrate forward from u_ref -> U_MAX
    let x = refU;
    let y = 0;
    let z = 0;
    let yaw = 0;
    for (let i = rIdx + 1; i < SAMPLE_COUNT; i++) {
      const uMid = U_MIN + (i - 0.5) * DU;
      const midProf = evalTrackProfile(scrollS + uMid);
      const midPitch = Math.atan(midProf.grade);
      const midYaw = yaw + midProf.curvature * (DU * 0.5);
      const cp = Math.cos(midPitch);
      x += cp * Math.cos(midYaw) * DU;
      y += Math.sin(midPitch) * DU;
      z += cp * Math.sin(midYaw) * DU;
      yaw += midProf.curvature * DU;

      const u = U_MIN + i * DU;
      this.fillFrame(this.samples[i], x, y, z, yaw, evalTrackProfile(scrollS + u), scrollS + u);
    }

    // Integrate backward from u_ref -> U_MIN
    x = refU;
    y = 0;
    z = 0;
    yaw = 0;
    for (let i = rIdx - 1; i >= 0; i--) {
      const uMid = U_MIN + (i + 0.5) * DU;
      const midProf = evalTrackProfile(scrollS + uMid);
      const midPitch = Math.atan(midProf.grade);
      const midYaw = yaw - midProf.curvature * (DU * 0.5);
      const cp = Math.cos(midPitch);
      x -= cp * Math.cos(midYaw) * DU;
      y -= Math.sin(midPitch) * DU;
      z -= cp * Math.sin(midYaw) * DU;
      yaw -= midProf.curvature * DU;

      const u = U_MIN + i * DU;
      this.fillFrame(this.samples[i], x, y, z, yaw, evalTrackProfile(scrollS + u), scrollS + u);
    }
  }

  sample(u: number, out: TrackSample = this.tmpSample): TrackSample {
    const f = Math.max(0, Math.min(SAMPLE_COUNT - 1.0001, (u - U_MIN) / DU));
    const i0 = Math.floor(f);
    const i1 = Math.min(SAMPLE_COUNT - 1, i0 + 1);
    const t = f - i0;
    const a = this.samples[i0];
    const b = this.samples[i1];

    out.u = u;
    out.pos.lerpVectors(a.pos, b.pos, t);
    out.tangent.lerpVectors(a.tangent, b.tangent, t).normalize();
    out.right.lerpVectors(a.right, b.right, t).normalize();
    out.up.lerpVectors(a.up, b.up, t).normalize();
    out.quat.slerpQuaternions(a.quat, b.quat, t);
    out.yaw = a.yaw + (b.yaw - a.yaw) * t;
    out.pitch = a.pitch + (b.pitch - a.pitch) * t;
    out.bank = a.bank + (b.bank - a.bank) * t;
    out.curvature = a.curvature + (b.curvature - a.curvature) * t;
    out.bridgeW = a.bridgeW + (b.bridgeW - a.bridgeW) * t;
    out.trestleW = a.trestleW + (b.trestleW - a.trestleW) * t;
    out.tunnelW = a.tunnelW + (b.tunnelW - a.tunnelW) * t;
    out.cliffSide = a.cliffSide + (b.cliffSide - a.cliffSide) * t;
    out.cliffHeight = a.cliffHeight + (b.cliffHeight - a.cliffHeight) * t;
    out.valleyDepth = a.valleyDepth + (b.valleyDepth - a.valleyDepth) * t;
    out.worldS = a.worldS + (b.worldS - a.worldS) * t;
    return out;
  }

  localToWorld(lx: number, ly: number, lz: number, out: THREE.Vector3): THREE.Vector3 {
    const s = this.sample(lx, this.tmpSample);
    out.copy(s.pos);
    out.addScaledVector(s.up, ly);
    out.addScaledVector(s.right, lz);
    return out;
  }

  /** Place an object in carriage/train-local coordinates aligned to the curved, pitched, banked rail. */
  placeObjectOnTrain(
    obj: THREE.Object3D,
    lx: number,
    ly: number,
    lz: number,
    localYaw = 0
  ): void {
    const s = this.sample(lx, this.tmpSample);
    obj.position.copy(s.pos).addScaledVector(s.up, ly).addScaledVector(s.right, lz);
    if (localYaw === 0) {
      obj.quaternion.copy(s.quat);
    } else {
      // Three.js +X forward yaw convention matches characters3d/MeridianScene3D (angle around -Y for sin/cos(x,z))
      this.tmpYawQuat.setFromAxisAngle(WORLD_UP, localYaw);
      obj.quaternion.copy(s.quat).multiply(this.tmpYawQuat);
    }
  }

  /** Convert a world-space point (e.g., floor raycast hit or camera pos) back into carriage `carIdx`'s local frame. */
  worldToLocalAt(
    worldPos: THREE.Vector3,
    carIdx: number,
    out: THREE.Vector3 = new THREE.Vector3()
  ): THREE.Vector3 {
    const centerU = (carIdx + 0.5) * CAR_LEN;
    const s = this.sample(centerU, this.tmpCarSample);
    this.tmpDelta.subVectors(worldPos, s.pos);
    const localXFromCenter = this.tmpDelta.dot(s.tangent);
    const localY = this.tmpDelta.dot(s.up);
    const localZ = this.tmpDelta.dot(s.right);
    return out.set(centerU + localXFromCenter, localY, localZ);
  }
}
