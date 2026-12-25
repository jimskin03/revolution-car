import type {
  ContinentConfig,
  ContinentEventSeed,
  FactionKey,
  ResKey,
  WeatherId,
} from "./game3d/continents/types";
import type { TurbulenceCauseId } from "./game3d/types3d";

export interface DynamicWeatherState {
  id: WeatherId;
  label: string;
  tempC: number;
  windKmh: number;
  heatDrain: number;
  speedMult: number;
  wearMult: number;
  moraleDelta: number;
  forecast: string;
}

interface WeatherMeta {
  label: string;
  tempShift: [number, number];
  windRange: [number, number];
  heatDrain: number;
  speedMult: number;
  wearMult: number;
  moraleDelta: number;
  forecasts: string[];
}

const WEATHER_META: Record<WeatherId, WeatherMeta> = {
  clear: {
    label: "Clear skies",
    tempShift: [2, 8],
    windRange: [12, 34],
    heatDrain: -0.02,
    speedMult: 1.06,
    wearMult: 0.94,
    moraleDelta: 0.022,
    forecasts: [
      "Sharp visibility across the line — passengers crowd the windows.",
      "Pale sunlight fractures across the frost; rails hum clean.",
      "Still air and high horizons. The Meridian runs smooth.",
    ],
  },
  snow: {
    label: "Snowfall",
    tempShift: [-4, 2],
    windRange: [28, 62],
    heatDrain: 0.02,
    speedMult: 0.95,
    wearMult: 1.0,
    moraleDelta: 0,
    forecasts: [
      "Steady flakes drift sideways past the observation panes.",
      "Snow pillows along the couplings as the plow throws bright plumes.",
      "Soft winter squalls sweep across the embankment.",
    ],
  },
  whiteout: {
    label: "Whiteout",
    tempShift: [-12, -5],
    windRange: [88, 138],
    heatDrain: 0.08,
    speedMult: 0.58,
    wearMult: 1.18,
    moraleDelta: -0.025,
    forecasts: [
      "Visibility collapses to zero beyond the prow searchlights.",
      "Blizzard gusts slam the hull; bogies shudder against hard drifts.",
      "The world vanishes into roaring white.",
    ],
  },
  coldsnap: {
    label: "Cold snap",
    tempShift: [-18, -9],
    windRange: [35, 76],
    heatDrain: 0.16,
    speedMult: 0.84,
    wearMult: 1.14,
    moraleDelta: -0.02,
    forecasts: [
      "Frost creeps inward from every seal as temperatures plummet.",
      "Metal groans and ticks along the spine. Heat is bleeding out fast.",
      "Brittle polar air cracks the ice along the track bed.",
    ],
  },
  duststorm: {
    label: "Frozen duststorm",
    tempShift: [-3, 6],
    windRange: [74, 128],
    heatDrain: 0.04,
    speedMult: 0.72,
    wearMult: 1.28,
    moraleDelta: -0.018,
    forecasts: [
      "Amber grit and ice crystals scour the armored windows.",
      "Intake filters choke with frosted ochre dust — wear spikes.",
      "Screaming desert gusts paint the horizon bruised gold.",
    ],
  },
  icestorm: {
    label: "Icestorm",
    tempShift: [-11, -4],
    windRange: [70, 122],
    heatDrain: 0.11,
    speedMult: 0.68,
    wearMult: 1.32,
    moraleDelta: -0.022,
    forecasts: [
      "Freezing sleet hammers the vaulted roof like buckshot.",
      "Glaze ice locks down the catwalks and stiffens the couplings.",
      "Jagged ice needles lash across the track bed.",
    ],
  },
  aurora_storm: {
    label: "Aurora storm",
    tempShift: [-14, -6],
    windRange: [44, 86],
    heatDrain: 0.09,
    speedMult: 0.9,
    wearMult: 1.06,
    moraleDelta: 0.032,
    forecasts: [
      "Emerald geomagnetic curtains roar overhead, sparking the aerials.",
      "Static dances along the handrails while the sky burns neon teal.",
      "Radios crackle with singing polar interference — awe grips the train.",
    ],
  },
};

function randInt(lo: number, hi: number): number {
  return Math.round(lo + Math.random() * (hi - lo));
}

function pick<T>(arr: readonly T[]): T {
  return arr[Math.floor(Math.random() * arr.length)];
}

export function rollDynamicWeather(
  continent: ContinentConfig,
  prev?: WeatherId
): DynamicWeatherState {
  const entries = Object.entries(continent.weatherWeights).filter(
    ([, w]) => typeof w === "number" && w > 0
  ) as [WeatherId, number][];
  if (entries.length === 0) {
    entries.push(["snow", 0.5], ["clear", 0.3], ["coldsnap", 0.2]);
  }
  // Slightly down-weight the exact same weather back-to-back for variety
  const adjusted = entries.map(([id, w]) => [
    id,
    id === prev && entries.length > 1 ? w * 0.42 : w,
  ] as [WeatherId, number]);
  const total = adjusted.reduce((acc, [, w]) => acc + w, 0);
  let r = Math.random() * total;
  let chosen: WeatherId = adjusted[0][0];
  for (const [id, w] of adjusted) {
    r -= w;
    if (r <= 0) {
      chosen = id;
      break;
    }
  }

  const meta = WEATHER_META[chosen];
  const baseTemp = randInt(continent.baseTempC[0], continent.baseTempC[1]);
  const tempC = baseTemp + randInt(meta.tempShift[0], meta.tempShift[1]);
  const windKmh = randInt(meta.windRange[0], meta.windRange[1]);
  const forecast = `${pick(meta.forecasts)} (${continent.name}: ${tempC}°C, ${windKmh} km/h)`;

  return {
    id: chosen,
    label: meta.label,
    tempC,
    windKmh,
    heatDrain: meta.heatDrain,
    speedMult: meta.speedMult,
    wearMult: meta.wearMult,
    moraleDelta: meta.moraleDelta,
    forecast,
  };
}

export interface DynamicEventContext {
  continent: ContinentConfig;
  weather: DynamicWeatherState;
  lowestRes: ResKey;
  worstCarName: string;
  hostileFaction?: { key: FactionKey; name: string; leader: string };
  seenSeedIds: Set<string>;
}

const RES_LABELS: Record<ResKey, string> = {
  food: "food stores",
  water: "water reserves",
  heat: "heating pressure",
  medicine: "medical stocks",
  parts: "spare parts",
  morale: "passenger morale",
  order: "corridor order",
};

export function generateDynamicEvent(ctx: DynamicEventContext): {
  ev: Omit<ContinentEventSeed, "id">;
  seedId?: string;
} {
  const { continent, weather, lowestRes, worstCarName, hostileFaction, seenSeedIds } = ctx;

  // 60% chance to pull an unseen continent landmark event seed if available
  const unseen = continent.eventSeeds.filter((s) => !seenSeedIds.has(s.id));
  if (unseen.length > 0 && Math.random() < 0.62) {
    const seed = pick(unseen);
    seenSeedIds.add(seed.id);
    return {
      ev: {
        kicker: seed.kicker,
        title: seed.title,
        body: seed.body,
        choices: seed.choices,
      },
      seedId: seed.id,
    };
  }

  // Dynamic situational templates woven from live continent, landmark, weather & train state
  const templates: Array<Omit<ContinentEventSeed, "id">> = [
    {
      kicker: `${continent.name} · ${weather.label}`,
      title: `Relay signal near ${continent.landmarkName}`,
      body: `Through ${weather.tempC}°C ${weather.label.toLowerCase()} and ${weather.windKmh} km/h crosswinds, operators catch a repeating salvage beacon near ${continent.landmarkName}. Stopping risks hull chill, yet the caches look intact.`,
      choices: [
        {
          label: "Slow & send an expedition sled",
          detail: "Salvage parts and water before the front closes",
          res: { parts: 11, water: 6, heat: -6 },
          faction: { guild: 5, independents: 3 },
        },
        {
          label: "Broadcast coordinates and press on",
          detail: "Keep speed steady and boost spirits",
          res: { morale: 5, order: 2 },
          faction: { directorate: 3, commons: 2 },
        },
      ],
    },
    {
      kicker: `${continent.name} Crossing`,
      title: `${weather.label} strains ${worstCarName}`,
      body: `Gusts of ${weather.windKmh} km/h sweeping off ${continent.region} force snow and grit into ${worstCarName}. Meanwhile ${RES_LABELS[lowestRes]} sit dangerously thin.`,
      choices: [
        {
          label: "Divert crews to brace the hull",
          detail: "Spend parts to protect every carriage",
          res: { parts: -6, heat: 3 },
          condAll: 5,
          faction: { guild: 6 },
        },
        {
          label: "Keep crews on core production",
          detail: `Prioritise ${RES_LABELS[lowestRes]}, accept wear`,
          res: { [lowestRes]: 9 } as Partial<Record<ResKey, number>>,
          condAll: -4,
          faction: { commons: 3, guild: -4 },
        },
      ],
    },
    {
      kicker: `${continent.landmarkName} Sighting`,
      title: `Lantern vigil for ${continent.name}`,
      body: `As the silhouette of ${continent.landmarkName} glides past the frosted glass, older passengers gather to share pre-freeze memories of ${continent.name}. Even the guards pause their rounds.`,
      choices: [
        {
          label: "Dim the hallway lights & join them",
          detail: "Save heat and lift morale train-wide",
          res: { morale: 9, heat: 4 },
          faction: { commons: 5, rear: 6, directorate: -2 },
        },
        {
          label: "Keep full shifts & broadcast a history log",
          detail: "Order holds steady, extra rations saved",
          res: { order: 6, food: 4 },
          faction: { directorate: 5, rear: -3 },
        },
      ],
    },
  ];

  if (hostileFaction) {
    templates.push({
      kicker: `${continent.name} · Unrest`,
      title: `${hostileFaction.name} seize the ${continent.name} window`,
      body: `${hostileFaction.leader} uses the ${weather.label.toLowerCase()} outside ${continent.landmarkName} as leverage, blocking the coupling until command addresses ${RES_LABELS[lowestRes]}.`,
      choices: [
        {
          label: "Negotiate concessions on the spot",
          detail: "Ease tensions before the coupling freezes",
          res: { morale: 4, parts: -5, food: -4 },
          faction: { [hostileFaction.key]: 12 } as Partial<Record<FactionKey, number>>,
        },
        {
          label: "Clear the passage by directive",
          detail: "Hold order firm at the cost of loyalty",
          res: { order: 6, morale: -4 },
          faction: {
            [hostileFaction.key]: -8,
            directorate: 4,
          } as Partial<Record<FactionKey, number>>,
        },
      ],
    });
  }

  return { ev: pick(templates) };
}

export interface TurbulenceEventRoll {
  severity: "mild" | "severe";
  causeId: TurbulenceCauseId;
  causeLabel: string;
  headline: string;
  duration: number;
  wearHit: number;
  moraleHit: number;
}

interface TurbulenceCauseMeta {
  id: TurbulenceCauseId;
  label: string;
  mildLine: string;
  severeLine: string;
  baseWeight: number;
}

const TURBULENCE_CAUSES: readonly TurbulenceCauseMeta[] = [
  {
    id: "avalanche",
    label: "Avalanche",
    mildLine: "A loose snow slide hammers the outer armor plates.",
    severeLine: "Avalanche! A wall of snow and ice slams the hull — emergency stop engaged.",
    baseWeight: 1.35,
  },
  {
    id: "broken_track",
    label: "Broken track",
    mildLine: "The bogies jolt sharply over a frost-heaved rail joint.",
    severeLine: "Broken track ahead! Buckled steel jars every carriage — emergency brakes dumped.",
    baseWeight: 1.3,
  },
  {
    id: "seismic",
    label: "Seismic shift",
    mildLine: "A permafrost tremor ripples up through the embankment.",
    severeLine: "Seismic shift! Tectonic cracks jar the viaduct — full emergency halt.",
    baseWeight: 1.0,
  },
  {
    id: "storm_gust",
    label: "Extreme storm gust",
    mildLine: "Katabatic crosswinds shove the carriages laterally.",
    severeLine: "Extreme storm gust! Violent wind shear rocks the train — halting to hold the rails.",
    baseWeight: 1.25,
  },
  {
    id: "icefall",
    label: "Glacier icefall",
    mildLine: "Shattered ice chunks glance off the upper window sills.",
    severeLine: "Glacier icefall! Heavy ice boulders crash beside the hull — emergency stop.",
    baseWeight: 0.9,
  },
  {
    id: "debris_strike",
    label: "Frozen debris strike",
    mildLine: "Wind-borne wreckage scrapes loud across the lower skirts.",
    severeLine: "Frozen debris strike! Torn steel slams the plow — braking to a complete stop.",
    baseWeight: 0.8,
  },
  {
    id: "rail_snap",
    label: "Thermal rail snap",
    mildLine: "Sub-zero steel cracks sharp under the axles.",
    severeLine: "Thermal rail snap! Brittle rail split sparks under the bogies — halting immediately.",
    baseWeight: 0.85,
  },
  {
    id: "bridge_resonance",
    label: "Viaduct harmonic sway",
    mildLine: "Crosswinds set the steel girders humming underfoot.",
    severeLine: "Viaduct harmonic sway! Dangerous oscillation across the span — stopping to damp sway.",
    baseWeight: 0.75,
  },
];

export function rollTurbulenceEvent(
  weatherId: WeatherId,
  sectorLabel: string,
  forcedSeverity?: "mild" | "severe",
  forcedCause?: TurbulenceCauseId
): TurbulenceEventRoll {
  const highRiskWeather =
    weatherId === "whiteout" || weatherId === "icestorm" || weatherId === "duststorm";
  const highRiskSector =
    sectorLabel === "Abyssal Viaduct" ||
    sectorLabel === "Hairpin Gorge" ||
    sectorLabel === "Ridge Descent" ||
    sectorLabel === "Mountain Ledge";

  const severeProb = 0.34 + (highRiskWeather ? 0.08 : 0) + (highRiskSector ? 0.07 : 0);
  const severity: "mild" | "severe" =
    forcedSeverity ?? (Math.random() < severeProb ? "severe" : "mild");

  let meta: TurbulenceCauseMeta;
  if (forcedCause) {
    meta = TURBULENCE_CAUSES.find((c) => c.id === forcedCause) ?? TURBULENCE_CAUSES[0];
  } else {
    const weighted = TURBULENCE_CAUSES.map((c) => {
      let w = c.baseWeight;
      if ((weatherId === "whiteout" || weatherId === "icestorm") && (c.id === "storm_gust" || c.id === "avalanche" || c.id === "icefall")) {
        w *= 1.65;
      }
      if (weatherId === "coldsnap" && c.id === "rail_snap") {
        w *= 1.9;
      }
      if (weatherId === "duststorm" && (c.id === "debris_strike" || c.id === "storm_gust")) {
        w *= 1.5;
      }
      if ((sectorLabel === "Abyssal Viaduct" || sectorLabel === "Hairpin Gorge") && c.id === "bridge_resonance") {
        w *= 2.4;
      }
      if ((sectorLabel === "Mountain Ledge" || sectorLabel === "Ridge Descent" || sectorLabel === "Avalanche Tunnel") && (c.id === "avalanche" || c.id === "icefall")) {
        w *= 1.75;
      }
      if (sectorLabel === "Glacier S-Bend" && (c.id === "broken_track" || c.id === "rail_snap")) {
        w *= 1.4;
      }
      return [c, w] as const;
    });
    const total = weighted.reduce((acc, [, w]) => acc + w, 0);
    let r = Math.random() * total;
    meta = weighted[0][0];
    for (const [c, w] of weighted) {
      r -= w;
      if (r <= 0) {
        meta = c;
        break;
      }
    }
  }

  return {
    severity,
    causeId: meta.id,
    causeLabel: meta.label,
    headline: severity === "severe" ? meta.severeLine : meta.mildLine,
    duration:
      severity === "severe"
        ? 7.5 + Math.random() * 2.5
        : 5.5 + Math.random() * 3.0,
    wearHit: severity === "severe" ? 2.8 : 0.8,
    moraleHit: severity === "severe" ? 4 : 1,
  };
}
