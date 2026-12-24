import { africaContinent } from "./africa";
import { antarcticaContinent } from "./antarctica";
import { asiaContinent } from "./asia";
import { europeContinent } from "./europe";
import { northAmericaContinent } from "./northAmerica";
import { oceaniaContinent } from "./oceania";
import { southAmericaContinent } from "./southAmerica";
import type { ContinentId, ContinentModule } from "./types";

export const CONTINENT_ORDER: readonly ContinentId[] = [
  "europe",
  "asia",
  "africa",
  "north_america",
  "south_america",
  "oceania",
  "antarctica",
];

export const CONTINENTS: Record<ContinentId, ContinentModule> = {
  europe: europeContinent,
  asia: asiaContinent,
  africa: africaContinent,
  north_america: northAmericaContinent,
  south_america: southAmericaContinent,
  oceania: oceaniaContinent,
  antarctica: antarcticaContinent,
};

export const CONTINENT_LIST: ContinentModule[] = CONTINENT_ORDER.map(
  (id) => CONTINENTS[id]
);

export type {
  ContinentConfig,
  ContinentEventSeed,
  ContinentId,
  ContinentModule,
  FactionKey,
  ResKey,
  SkyPalette,
  WeatherId,
} from "./types";
