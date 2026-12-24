import type * as THREE from "three";

export type ContinentId =
  | "europe"
  | "asia"
  | "africa"
  | "north_america"
  | "south_america"
  | "oceania"
  | "antarctica";

export type WeatherId =
  | "clear"
  | "snow"
  | "whiteout"
  | "coldsnap"
  | "duststorm"
  | "icestorm"
  | "aurora_storm";

export type ResKey =
  | "food"
  | "water"
  | "heat"
  | "medicine"
  | "parts"
  | "morale"
  | "order";

export type FactionKey =
  | "directorate"
  | "guild"
  | "commons"
  | "rear"
  | "independents";

export interface SkyPalette {
  top: [number, number, number];
  mid: [number, number, number];
  horizon: [number, number, number];
  haze: [number, number, number];
  ground: [
    [number, number, number],
    [number, number, number],
    [number, number, number],
  ];
}

export interface ContinentEventSeed {
  id: string;
  kicker: string;
  title: string;
  body: string;
  choices: Array<{
    label: string;
    detail: string;
    res?: Partial<Record<ResKey, number>>;
    faction?: Partial<Record<FactionKey, number>>;
    pop?: number;
    condAll?: number;
  }>;
}

export interface ContinentConfig {
  id: ContinentId;
  name: string;
  region: string;
  icon: string;
  landmarkName: string;
  landmarkTagline: string;
  landmarkAssetId: string;
  landmarkScale: number;
  landmarkZ: number;
  hasViaductBridge?: boolean;
  auroraBase: number;
  starsVisible: boolean;
  sky: SkyPalette;
  baseTempC: [number, number];
  weatherWeights: Partial<Record<WeatherId, number>>;
  eventSeeds: ContinentEventSeed[];
}

export interface ContinentModule {
  config: ContinentConfig;
  buildLandmark: () => THREE.Group;
  buildSceneryChunk: (chunkIndex: number, side: -1 | 1) => THREE.Group;
}
