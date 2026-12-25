export const CAR_SIM_W = 380;
export const CAR_COUNT = 10;
export const CAR_LEN = 18.0; // meters per carriage; 10 carriages span [0, 180]
export const TRAIN_TOTAL_LEN = CAR_LEN * CAR_COUNT;
export const SCALE_X = CAR_LEN / CAR_SIM_W;

export const CAR_HALF_W = 3.55; // 7.10m super-gauge Snowpiercer hull width, z in [-3.55, +3.55]
export const LOWER_Y = 0.45; // raised clearance for heavy armored undercarriage & triple-axle bogies
export const UPPER_Y = 4.05; // 3.60m lower deck height
export const ROOF_Y = 7.65; // 3.60m upper deck height; vaulted crown & spine rise to ~8.55m
export const DECK_HEIGHT = UPPER_Y - LOWER_Y; // 3.60m

export const WALK_HALF_Z = 1.95; // grand central walkthrough hall z in [-1.95, +1.95]
export const DOOR_HALF_Z = 1.15; // 2.30m wide double-leaf armored gangway doors on both decks
export const LADDER_Z = -1.92;

export const simToWorldX = (simX: number): number => simX * SCALE_X;
export const worldToSimX = (worldX: number): number => worldX / SCALE_X;

export const ladderLocalX = (carIdx: number): number =>
  (carIdx % 2 === 0 ? 0.84 : 0.16) * CAR_LEN;

export const ladderWorldX = (carIdx: number): number =>
  carIdx * CAR_LEN + ladderLocalX(carIdx);

export const deckBaseY = (floor: 0 | 1): number =>
  floor === 1 ? UPPER_Y : LOWER_Y;

export type CameraMode = "follow" | "exterior" | "cutaway" | "fulltrain";

export type TurbulenceSeverity = "none" | "mild" | "severe";

export type TurbulenceCauseId =
  | "avalanche"
  | "broken_track"
  | "seismic"
  | "storm_gust"
  | "icefall"
  | "debris_strike"
  | "rail_snap"
  | "bridge_resonance";

export type LocoObjectId =
  | "reactor_overdrive"
  | "coolant_valve"
  | "breaker_panel"
  | "diagnostic_bench"
  | "work_bench"
  | "throttle_quadrant"
  | "foghorn_pull"
  | "headlight_switch"
  | "tannoy_mic"
  | "nav_map";

export type ClickTarget3D =
  | { kind: "floor"; worldX: number; worldZ: number; floor: 0 | 1 }
  | { kind: "npc"; npcId: string }
  | { kind: "ladder"; carIdx: number }
  | { kind: "action"; carIdx: number }
  | {
      kind: "locoObj";
      objId: LocoObjectId;
      floor: 0 | 1;
      worldX: number;
      worldZ: number;
    };

export interface PromptAnchor3D {
  x: number;
  y: number;
  visible: boolean;
  ladderX: number;
  ladderY: number;
  ladderVisible: boolean;
}

export interface ColabManifest {
  version: number;
  carriageVersion?: number;
  characterVersion?: number;
  biomeVersion?: number;
  generatedBy: string;
  carriages: string[];
  characters: string[];
  biomes: string[];
  envMap?: string;
}

export interface CarriageSnapshot {
  id: string;
  short: string;
  condition: number;
  power: number;
  color: string;
  glow: string;
  upgradesBought: boolean[];
}

export interface NpcSnapshot {
  id: string;
  name: string;
  role: string;
  car: string;
  floor: 0 | 1;
  x: number; // simX
  z: number; // worldZ
  dir: number;
  pauseT: number;
  phase: number;
  coat: string;
  skin: string;
  hair: string;
  hairStyle: number;
  leader?: boolean;
}

export interface SceneSnapshot {
  started: boolean;
  paused: boolean;
  over: string | null;
  time: number;
  distance: number;
  weather: string;
  playerX: number; // simX
  playerZ: number; // worldZ
  playerYaw: number;
  floor: 0 | 1;
  walking: boolean;
  sprinting: boolean;
  turning: boolean;
  climb: { from: 0 | 1; to: 0 | 1; t: number; x: number } | null;
  throttleCur: number;
  throttleTarget: number;
  speedBoost: number;
  headlightMode: 0 | 1 | 2;
  locoValveSpinT: number;
  locoHornPullT: number;
  locoTannoyT: number;
  locoScanT: number;
  locoSparkT: number;
  steamT: number;
  muralFlag: boolean;
  nearCarIdx: number;
  nearNpcId: string | null;
  nearLocoObjId: LocoObjectId | null;
  turbulenceSeverity: TurbulenceSeverity;
  turbulenceIntensity: number; // 0..1 smooth envelope
  turbulenceCause: TurbulenceCauseId | null;
  carriages: CarriageSnapshot[];
  npcs: NpcSnapshot[];
  totalPower: number;
}

export interface CrowdSpec {
  sprite: string;
  floor: 0 | 1;
  minFx: number;
  maxFx: number;
  speed: number;
  phase: number;
}
