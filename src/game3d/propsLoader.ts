import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

const loader = new GLTFLoader();
const templateCache = new Map<string, Promise<THREE.Group | null>>();

const ITEM_IDS = [
  "reactor-core",
  "council-table",
  "security-console",
  "med-bed",
  "hydro-rack",
  "water-tank",
  "cargo-crate",
  "workshop-gear",
  "bunk-bed",
  "food",
  "water",
  "heat",
  "medicine",
  "parts",
  "morale",
  "order",
] as const;

export type ItemPropId = (typeof ITEM_IDS)[number];

function loadNormalizedItem(id: string): Promise<THREE.Group | null> {
  const existing = templateCache.get(id);
  if (existing) return existing;

  const p = new Promise<THREE.Group | null>((resolve) => {
    loader.load(
      `./models/items/${id}.glb`,
      (gltf) => {
        const root = new THREE.Group();
        const model = gltf.scene;
        model.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(model);
        const size = new THREE.Vector3();
        const center = new THREE.Vector3();
        box.getSize(size);
        box.getCenter(center);

        const maxDim = Math.max(size.y, 0.001);
        const s = 1.0 / maxDim;
        model.position.set(-center.x, -box.min.y, -center.z);
        const norm = new THREE.Group();
        norm.add(model);
        norm.scale.setScalar(s);
        root.add(norm);
        root.traverse((obj) => {
          if ((obj as THREE.Mesh).isMesh) {
            const m = obj as THREE.Mesh;
            m.castShadow = false;
            m.receiveShadow = false;
            const mat = m.material;
            if (mat && (mat as THREE.MeshStandardMaterial).isMeshStandardMaterial) {
              (mat as THREE.MeshStandardMaterial).envMapIntensity = 0.7;
            }
          }
        });
        resolve(root);
      },
      undefined,
      () => resolve(null)
    );
  });

  templateCache.set(id, p);
  return p;
}

export function attachGlbProp(
  parent: THREE.Object3D,
  itemId: string,
  targetHeight: number,
  pos: [number, number, number],
  rotY = 0,
  onAttached?: (group: THREE.Group) => void
): void {
  void loadNormalizedItem(itemId).then((tpl) => {
    if (!tpl) return;
    const inst = tpl.clone(true);
    inst.scale.setScalar(targetHeight);
    inst.position.set(pos[0], pos[1], pos[2]);
    inst.rotation.y = rotY;
    parent.add(inst);
    onAttached?.(inst);
  });
}

export function preloadAllItemProps(): void {
  for (const id of ITEM_IDS) {
    void loadNormalizedItem(id);
  }
}
