export const CAR_SIM_W = 380;
export const CAR_COUNT = 10;
export const CAR_LEN = 18.0; // meters per carriage; 10 carriages span [0, 180]
export const TRAIN_TOTAL_LEN = CAR_LEN * CAR_COUNT;
export const SCALE_X = CAR_LEN / CAR_SIM_W;

export const CAR_HALF_W = 2.6; // 5.2m hull width, z in [-2.6, +2.6]
export const LOWER_Y = 0.22;
export const UPPER_Y = 3.02;
export const ROOF_Y = 5.76;
export const DECK_HEIGHT = UPPER_Y - LOWER_Y; // 2.80m

export const WALK_HALF_Z = 1.18; // central walkthrough aisle z in [-1.18, +1.18]
export const DOOR_HALF_Z = 0.90; // 1.80m wide gangway doorway on both decks
export const LADDER_Z = -1.16;

export const simToWorldX = (simX: number): number => simX * SCALE_X;
export const worldToSimX = (worldX: number): number => worldX / SCALE_X;

export const ladderLocalX = (carIdx: number): number =>
  (carIdx % 2 === 0 ? 0.84 : 0.16) * CAR_LEN;

export const ladderWorldX = (carIdx: number): number =>
  carIdx * CAR_LEN + ladderLocalX(carIdx);

export const deckBaseY = (floor: 0 | 1): number =>
  floor === 1 ? UPPER_Y : LOWER_Y;

export type CameraMode = "follow" | "exterior" | "cutaway";

export type ClickTarget3D =
  | { kind: "floor"; worldX: number; worldZ: number; floor: 0 | 1 }
  | { kind: "npc"; npcId: string }
  | { kind: "ladder"; carIdx: number }
  | { kind: "action"; carIdx: number };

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
  climb: { from: 0 | 1; to: 0 | 1; t: number; x: number } | null;
  throttleCur: number;
  steamT: number;
  muralFlag: boolean;
  nearCarIdx: number;
  nearNpcId: string | null;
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
