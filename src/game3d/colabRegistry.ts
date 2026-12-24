import { GLTFLoader, type GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { ColabManifest } from "./types3d";

const MIN_CARRIAGE_VERSION = 3;
const MIN_CHARACTER_VERSION = 2;
const MIN_BIOME_VERSION = 2;

const DEFAULT_MANIFEST: ColabManifest = {
  version: 1,
  carriageVersion: 1,
  characterVersion: 1,
  biomeVersion: 1,
  generatedBy: "builtin-hybrid",
  carriages: [],
  characters: [],
  biomes: [],
};

const loader = new GLTFLoader();
let manifest: ColabManifest = { ...DEFAULT_MANIFEST };
let manifestPromise: Promise<ColabManifest> | null = null;
const carriageCache = new Map<string, Promise<GLTF | null>>();
const characterCache = new Map<string, Promise<GLTF | null>>();
const biomeCache = new Map<string, Promise<GLTF | null>>();

export function loadColabManifest(): Promise<ColabManifest> {
  if (manifestPromise) return manifestPromise;
  manifestPromise = fetch("./models/3d/manifest.json", { cache: "no-store" })
    .then(async (res) => {
      if (!res.ok) return { ...DEFAULT_MANIFEST };
      const data = (await res.json()) as Partial<ColabManifest>;
      manifest = {
        version: typeof data.version === "number" ? data.version : 1,
        carriageVersion:
          typeof data.carriageVersion === "number" ? data.carriageVersion : 1,
        characterVersion:
          typeof data.characterVersion === "number" ? data.characterVersion : 1,
        biomeVersion:
          typeof data.biomeVersion === "number" ? data.biomeVersion : 1,
        generatedBy:
          typeof data.generatedBy === "string"
            ? data.generatedBy
            : "builtin-hybrid",
        carriages: Array.isArray(data.carriages) ? data.carriages : [],
        characters: Array.isArray(data.characters) ? data.characters : [],
        biomes: Array.isArray(data.biomes) ? data.biomes : [],
        envMap: typeof data.envMap === "string" ? data.envMap : undefined,
      };
      return manifest;
    })
    .catch(() => ({ ...DEFAULT_MANIFEST }));
  return manifestPromise;
}

export function getColabManifest(): ColabManifest {
  return manifest;
}

export function getColabStatus(): {
  active: boolean;
  count: number;
  generatedBy: string;
} {
  const carCount =
    (manifest.carriageVersion ?? 1) >= MIN_CARRIAGE_VERSION
      ? manifest.carriages.length
      : 0;
  const charCount =
    (manifest.characterVersion ?? 1) >= MIN_CHARACTER_VERSION
      ? manifest.characters.length
      : 0;
  const biomeCount = manifest.biomes.filter(
    (id) =>
      !id.startsWith("landmark_") ||
      (manifest.biomeVersion ?? 1) >= MIN_BIOME_VERSION
  ).length;
  const count = carCount + charCount + biomeCount;
  return {
    active: count > 0,
    count,
    generatedBy: manifest.generatedBy,
  };
}

function loadCached(
  cache: Map<string, Promise<GLTF | null>>,
  url: string
): Promise<GLTF | null> {
  const existing = cache.get(url);
  if (existing) return existing;
  const p = new Promise<GLTF | null>((resolve) => {
    loader.load(
      url,
      (gltf) => resolve(gltf),
      undefined,
      () => resolve(null)
    );
  });
  cache.set(url, p);
  return p;
}

export async function loadColabCarriage(id: string): Promise<GLTF | null> {
  const m = await loadColabManifest();
  if ((m.carriageVersion ?? 1) < MIN_CARRIAGE_VERSION) return null;
  if (!m.carriages.includes(id)) return null;
  return loadCached(carriageCache, `./models/3d/carriages/${id}.glb`);
}

export async function loadColabCharacter(id: string): Promise<GLTF | null> {
  const m = await loadColabManifest();
  if ((m.characterVersion ?? 1) < MIN_CHARACTER_VERSION) return null;
  if (!m.characters.includes(id)) return null;
  return loadCached(characterCache, `./models/3d/characters/${id}.glb`);
}

export async function loadColabBiomeProp(id: string): Promise<GLTF | null> {
  const m = await loadColabManifest();
  if (id.startsWith("landmark_") && (m.biomeVersion ?? 1) < MIN_BIOME_VERSION) {
    return null;
  }
  if (!m.biomes.includes(id)) return null;
  return loadCached(biomeCache, `./models/3d/biomes/${id}.glb`);
}
