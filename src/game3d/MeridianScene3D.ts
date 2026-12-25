import * as THREE from "three";
import { CharactersManager3D } from "./characters3d";
import { loadColabManifest } from "./colabRegistry";
import { getLocoObjectWorldPos } from "./locoInterior3d";
import { preloadAllItemProps } from "./propsLoader";
import { TrackSpline } from "./trackSpline";
import { Train3D } from "./train3d";
import {
  CAR_HALF_W,
  CAR_LEN,
  DECK_HEIGHT,
  DOOR_HALF_Z,
  LADDER_Z,
  LOWER_Y,
  ROOF_Y,
  TRAIN_TOTAL_LEN,
  UPPER_Y,
  deckBaseY,
  ladderWorldX,
  simToWorldX,
  type CameraMode,
  type ClickTarget3D,
  type CrowdSpec,
  type PromptAnchor3D,
  type SceneSnapshot,
} from "./types3d";
import { World3D } from "./world3d";

export interface MeridianSceneCallbacks {
  onSceneClick: (target: ClickTarget3D) => void;
  onCameraModeChange?: (mode: CameraMode) => void;
  onDoorEvent?: (open: boolean) => void;
}

function wrapAngle(a: number): number {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

export class MeridianScene3D {
  private container: HTMLElement;
  private renderer: THREE.WebGLRenderer;
  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private world: World3D;
  private train: Train3D;
  private chars: CharactersManager3D;
  private track = new TrackSpline();
  private hemiLight: THREE.HemisphereLight;
  private dirLight: THREE.DirectionalLight;
  private tunnelDim = 0;
  private tmpTunnelSample: ReturnType<TrackSpline["sample"]> | null = null;
  private callbacks: MeridianSceneCallbacks;

  private mode: CameraMode = "follow";
  private camYaw = Math.PI; // looking toward -X (rear of train from Executive)
  private camPitch = 0.18;
  private camDist = 3.2;
  private targetCamDist = 3.2;
  private camInitialized = false;
  private manualOrbitCooldown = 0;
  private smoothTarget = new THREE.Vector3(152, 1.8, 0);
  private smoothCamPos = new THREE.Vector3(155, 2.5, 0.3);

  private raycaster = new THREE.Raycaster();
  private pointerDown = false;
  private downX = 0;
  private downY = 0;
  private lastX = 0;
  private lastY = 0;
  private dragged = false;
  private resizeObs: ResizeObserver;
  private lastSnap: SceneSnapshot | null = null;
  private tmpLantern = new THREE.Vector3();
  private tmpAnchor = new THREE.Vector3();
  private tmpLadder = new THREE.Vector3();
  private tmpFloorLocal = new THREE.Vector3();
  private tmpPlayerWorld = new THREE.Vector3();
  private tmpWorldTarget = new THREE.Vector3();
  private tmpWorldCam = new THREE.Vector3();

  constructor(
    container: HTMLElement,
    initial: SceneSnapshot,
    carOrder: readonly string[],
    crowdByCar: Record<string, CrowdSpec[]>,
    callbacks: MeridianSceneCallbacks
  ) {
    this.container = container;
    this.callbacks = callbacks;
    this.lastSnap = initial;

    void loadColabManifest();
    preloadAllItemProps();

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x283848);

    const w = Math.max(1, container.clientWidth);
    const h = Math.max(1, container.clientHeight);
    this.camera = new THREE.PerspectiveCamera(56, w / h, 0.12, 1200);

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: "high-performance",
    });
    this.renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    this.renderer.setSize(w, h);
    this.renderer.shadowMap.enabled = false;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;

    const canvas = this.renderer.domElement;
    canvas.style.display = "block";
    canvas.style.width = "100%";
    canvas.style.height = "100%";
    canvas.style.cursor = "grab";
    container.innerHTML = "";
    container.appendChild(canvas);

    // 2 global lights (leaves 6 of 8 budget for Train3D interior pool + lantern)
    // Cold desaturated sub-zero Snowpiercer exterior lighting
    this.hemiLight = new THREE.HemisphereLight(0x8ea8c2, 0x223040, 0.85);
    this.dirLight = new THREE.DirectionalLight(0xc8dff2, 0.95);
    this.dirLight.position.set(60, 78, 54);
    this.scene.add(this.hemiLight, this.dirLight);

    this.world = new World3D(this.scene);
    this.train = new Train3D(this.scene, initial.carriages, callbacks.onDoorEvent);
    this.chars = new CharactersManager3D(initial.npcs, carOrder, crowdByCar);
    this.scene.add(this.world.group, this.train.group, this.chars.group);

    this.bindEvents(canvas);
    this.resizeObs = new ResizeObserver(() => this.handleResize());
    this.resizeObs.observe(container);
  }

  private handleResize(): void {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
  }

  private bindEvents(canvas: HTMLCanvasElement): void {
    const onDown = (e: PointerEvent) => {
      if (e.button !== 0 && e.pointerType === "mouse") return;
      this.pointerDown = true;
      this.dragged = false;
      this.downX = e.clientX;
      this.downY = e.clientY;
      this.lastX = e.clientX;
      this.lastY = e.clientY;
      canvas.style.cursor = "grabbing";
    };

    const onMove = (e: PointerEvent) => {
      if (!this.pointerDown) return;
      const dx = e.clientX - this.lastX;
      const dy = e.clientY - this.lastY;
      this.lastX = e.clientX;
      this.lastY = e.clientY;

      if (!this.dragged && Math.hypot(e.clientX - this.downX, e.clientY - this.downY) > 6) {
        this.dragged = true;
      }
      if (!this.dragged) return;

      if (this.mode === "cutaway" && Math.abs(e.clientX - this.downX) > 18) {
        this.mode = "exterior";
        this.camDist = 12.0;
        this.targetCamDist = 12.0;
        this.camPitch = 0.28;
        this.callbacks.onCameraModeChange?.("exterior");
      }

      this.camYaw = wrapAngle(this.camYaw + dx * 0.0048);
      if (this.mode === "follow") {
        this.manualOrbitCooldown = 1.8;
      }
      if (this.mode === "fulltrain") {
        this.camPitch = Math.max(0.04, Math.min(0.95, this.camPitch + dy * 0.0038));
      } else {
        this.camPitch = Math.max(-0.18, Math.min(0.72, this.camPitch + dy * 0.0038));
      }
    };

    const onUp = (e: PointerEvent) => {
      if (!this.pointerDown) return;
      this.pointerDown = false;
      canvas.style.cursor = "grab";
      if (!this.dragged) {
        this.handleClick(e.clientX, e.clientY);
      }
    };

    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      if (this.mode === "fulltrain") {
        this.targetCamDist = Math.max(24.0, Math.min(185.0, this.targetCamDist + e.deltaY * 0.065));
        return;
      }
      if (this.mode === "cutaway") {
        this.targetCamDist = Math.max(6.0, Math.min(32.0, this.targetCamDist + e.deltaY * 0.012));
        return;
      }
      this.targetCamDist = Math.max(1.9, Math.min(24.0, this.targetCamDist + e.deltaY * 0.006));
      if (this.targetCamDist > 5.0 && this.mode === "follow") {
        this.mode = "exterior";
        this.callbacks.onCameraModeChange?.("exterior");
      } else if (this.targetCamDist <= 4.4 && this.mode === "exterior") {
        this.mode = "follow";
        this.manualOrbitCooldown = 0;
        this.callbacks.onCameraModeChange?.("follow");
      }
    };

    canvas.addEventListener("pointerdown", onDown);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    canvas.addEventListener("wheel", onWheel, { passive: false });

    this.cleanupListeners = () => {
      canvas.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("wheel", onWheel);
    };
  }

  private cleanupListeners: () => void = () => {};

  private handleClick(clientX: number, clientY: number): void {
    const s = this.lastSnap;
    if (!s || !s.started || s.over || this.mode === "fulltrain") return;
    const rect = this.renderer.domElement.getBoundingClientRect();
    const ndcX = ((clientX - rect.left) / rect.width) * 2 - 1;
    const ndcY = -((clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), this.camera);

    const targets = [...this.chars.pickMeshes, ...this.train.pickMeshes];
    const hits = this.raycaster.intersectObjects(targets, false);
    if (hits.length === 0) return;

    const topSpecial = hits.find(
      (h) =>
        h.object.userData?.clickKind === "npc" ||
        h.object.userData?.clickKind === "ladder" ||
        h.object.userData?.clickKind === "action" ||
        h.object.userData?.clickKind === "locoObj"
    );
    if (topSpecial && topSpecial.distance < hits[0].distance + 1.8) {
      const ud = topSpecial.object.userData;
      if (ud.clickKind === "npc") {
        this.callbacks.onSceneClick({ kind: "npc", npcId: ud.npcId });
        return;
      }
      if (ud.clickKind === "ladder") {
        this.callbacks.onSceneClick({ kind: "ladder", carIdx: ud.carIdx });
        return;
      }
      if (ud.clickKind === "action") {
        this.callbacks.onSceneClick({ kind: "action", carIdx: ud.carIdx });
        return;
      }
      if (ud.clickKind === "locoObj") {
        this.callbacks.onSceneClick({
          kind: "locoObj",
          objId: ud.objId,
          floor: ud.floor,
          worldX: ud.worldX,
          worldZ: ud.worldZ,
        });
        return;
      }
    }

    const floorHit =
      (this.mode === "follow"
        ? hits.find(
            (h) =>
              h.object.userData?.clickKind === "floor" &&
              h.object.userData?.floor === s.floor
          )
        : undefined) ?? hits.find((h) => h.object.userData?.clickKind === "floor");

    if (floorHit) {
      const hitCarIdx = typeof floorHit.object.userData.carIdx === "number"
        ? floorHit.object.userData.carIdx
        : Math.max(0, Math.min(9, Math.floor(floorHit.point.x / CAR_LEN)));
      this.track.worldToLocalAt(floorHit.point, hitCarIdx, this.tmpFloorLocal);
      this.callbacks.onSceneClick({
        kind: "floor",
        worldX: this.tmpFloorLocal.x,
        worldZ: this.tmpFloorLocal.z,
        floor: floorHit.object.userData.floor as 0 | 1,
      });
    }
  }

  getCameraMode(): CameraMode {
    return this.mode;
  }

  getCameraYaw(): number {
    return this.camYaw;
  }

  clearManualOrbit(): void {
    this.manualOrbitCooldown = 0;
  }

  isManualOrbitActive(): boolean {
    return this.pointerDown || this.manualOrbitCooldown > 0;
  }

  zoomBy(direction: -1 | 1): void {
    if (this.mode === "fulltrain") {
      const step = Math.max(10, this.targetCamDist * 0.22);
      this.targetCamDist = Math.max(24.0, Math.min(185.0, this.targetCamDist + direction * step));
      return;
    }
    if (this.mode === "cutaway") {
      this.targetCamDist = Math.max(6.0, Math.min(32.0, this.targetCamDist + direction * 2.8));
      return;
    }
    const step = this.targetCamDist <= 5.5 ? 0.85 : 2.4;
    this.targetCamDist = Math.max(1.9, Math.min(24.0, this.targetCamDist + direction * step));
    if (this.targetCamDist > 5.0 && this.mode === "follow") {
      this.mode = "exterior";
      this.callbacks.onCameraModeChange?.("exterior");
    } else if (this.targetCamDist <= 4.4 && this.mode === "exterior") {
      this.mode = "follow";
      this.manualOrbitCooldown = 0;
      this.callbacks.onCameraModeChange?.("follow");
    }
  }

  zoomIn(): void {
    this.zoomBy(-1);
  }

  zoomOut(): void {
    this.zoomBy(1);
  }

  setCameraMode(mode: CameraMode): void {
    this.mode = mode;
    if (mode === "follow") {
      this.camDist = 3.2;
      this.targetCamDist = 3.2;
      this.camPitch = 0.18;
      this.manualOrbitCooldown = 0;
      if (this.lastSnap) {
        this.camYaw = wrapAngle(this.lastSnap.playerYaw);
      }
    } else if (mode === "exterior") {
      this.camDist = 12.0;
      this.targetCamDist = 12.0;
      this.camPitch = 0.28;
    } else if (mode === "cutaway") {
      this.camYaw = -Math.PI / 2;
      this.camDist = 16.5;
      this.targetCamDist = 16.5;
      this.camPitch = 0.15;
    } else {
      // Full Train Exterior View: wide dramatic 3/4 view framing the entire 180m Snowpiercer
      this.camYaw = -Math.PI * 0.62;
      this.camDist = 86.0;
      this.targetCamDist = 86.0;
      this.camPitch = 0.22;
    }
    this.callbacks.onCameraModeChange?.(mode);
  }

  cycleCameraMode(): CameraMode {
    const order: CameraMode[] = ["follow", "exterior", "cutaway", "fulltrain"];
    const next = order[(order.indexOf(this.mode) + 1) % order.length];
    this.setCameraMode(next);
    return next;
  }

  snapBehindPlayer(yaw: number): void {
    this.camYaw = wrapAngle(yaw);
    this.camPitch = 0.18;
    this.camDist = 3.2;
    this.targetCamDist = 3.2;
    this.mode = "follow";
    this.camInitialized = false;
    this.manualOrbitCooldown = 0;
    this.callbacks.onCameraModeChange?.("follow");
  }

  private updateCamera(s: SceneSnapshot, dt: number, t: number): void {
    if (!s.started) {
      // Title screen cinematic sweep beside the curving, climbing Snowpiercer against the apocalyptic skyline
      const focusX = 112 + Math.sin(t * 0.14) * 34;
      this.track.localToWorld(focusX, 4.5, 0, this.tmpWorldTarget);
      const orbitA = t * 0.12;
      const cx = this.tmpWorldTarget.x + Math.cos(orbitA) * 38;
      const cz = this.tmpWorldTarget.z + 44 + Math.sin(t * 0.18) * 8;
      const cy = this.tmpWorldTarget.y + 13 + Math.sin(t * 0.15) * 4;
      this.camera.position.set(cx, cy, cz);
      this.camera.lookAt(this.tmpWorldTarget);
      return;
    }

    this.camDist += (this.targetCamDist - this.camDist) * (1 - Math.exp(-dt * 12));

    if (this.mode === "fulltrain") {
      this.track.localToWorld(TRAIN_TOTAL_LEN * 0.5, ROOF_Y * 0.50, 0, this.tmpWorldTarget);
      const fwdX = Math.cos(this.camYaw);
      const fwdZ = Math.sin(this.camYaw);
      const horDist = Math.cos(this.camPitch) * this.camDist;
      const desiredCam = new THREE.Vector3(
        this.tmpWorldTarget.x - fwdX * horDist,
        this.tmpWorldTarget.y + Math.sin(this.camPitch) * this.camDist + 4.0,
        this.tmpWorldTarget.z - fwdZ * horDist
      );
      if (!this.camInitialized) {
        this.smoothTarget.copy(this.tmpWorldTarget);
        this.smoothCamPos.copy(desiredCam);
        this.camInitialized = true;
      } else {
        const k = Math.min(1, dt * 7);
        this.smoothTarget.lerp(this.tmpWorldTarget, k);
        this.smoothCamPos.lerp(desiredCam, k);
      }
      this.camera.position.copy(this.smoothCamPos);
      this.camera.lookAt(this.smoothTarget);
      this.applyTurbulenceShake(s, t, "fulltrain");
      return;
    }

    const px = simToWorldX(s.playerX);
    const pz = s.playerZ;
    let deckY = deckBaseY(s.floor);
    if (s.climb) {
      const e =
        s.climb.t < 0.5
          ? 2 * s.climb.t * s.climb.t
          : 1 - Math.pow(-2 * s.climb.t + 2, 2) / 2;
      deckY = deckBaseY(s.climb.from) + (deckBaseY(s.climb.to) - deckBaseY(s.climb.from)) * e;
    }

    if (this.pointerDown && this.dragged) {
      this.manualOrbitCooldown = 1.8;
    } else if (this.manualOrbitCooldown > 0) {
      this.manualOrbitCooldown = Math.max(0, this.manualOrbitCooldown - dt * (s.walking ? 1.5 : 1.0));
    }

    if (this.mode === "follow" && !this.pointerDown && !s.climb && this.manualOrbitCooldown <= 0) {
      const yawDiff = wrapAngle(s.playerYaw - this.camYaw);
      if (s.turning) {
        this.camYaw = wrapAngle(this.camYaw + yawDiff * (1 - Math.exp(-dt * 11)));
      } else if (s.walking) {
        this.camYaw = wrapAngle(this.camYaw + yawDiff * (1 - Math.exp(-dt * 5.8)));
      }
      if (s.walking || s.turning) {
        this.camPitch += (0.18 - this.camPitch) * (1 - Math.exp(-dt * 2.5));
      }
    }

    const fwdX = Math.cos(this.camYaw);
    const fwdZ = Math.sin(this.camYaw);
    const rightX = -fwdZ;
    const rightZ = fwdX;

    if (this.mode === "cutaway") {
      this.camYaw = -Math.PI / 2;
    }

    const desiredTarget = new THREE.Vector3(px, deckY + (this.mode === "follow" ? 1.38 : 2.35), pz);
    const shoulder = this.mode === "follow" ? 0.30 : 0;
    const horDist = Math.cos(this.camPitch) * this.camDist;
    const desiredCam = new THREE.Vector3(
      desiredTarget.x - fwdX * horDist + rightX * shoulder,
      desiredTarget.y + Math.sin(this.camPitch) * this.camDist + (this.mode === "follow" ? 0.30 : 1.5),
      desiredTarget.z - fwdZ * horDist + rightZ * shoulder
    );

    // Interior spring-arm wall & bulkhead collision clamp in follow mode
    if (this.mode === "follow" && this.camDist <= 4.7) {
      desiredCam.y = Math.max(deckY + 0.52, Math.min(deckY + DECK_HEIGHT - 0.35, desiredCam.y));
      desiredCam.z = Math.max(-CAR_HALF_W + 0.38, Math.min(CAR_HALF_W - 0.38, desiredCam.z));

      const dx = desiredCam.x - desiredTarget.x;
      if (Math.abs(dx) > 0.01) {
        const minCar = Math.floor(Math.min(desiredTarget.x, desiredCam.x) / CAR_LEN);
        const maxCar = Math.floor(Math.max(desiredTarget.x, desiredCam.x) / CAR_LEN);
        for (let k = Math.max(0, minCar); k <= Math.min(10, maxCar + 1); k++) {
          const bx = k * CAR_LEN;
          const u = (bx - desiredTarget.x) / dx;
          if (u > 0.02 && u < 1.0) {
            const zHit = desiredTarget.z + (desiredCam.z - desiredTarget.z) * u;
            const isSolid = k === 0 || k === 10 || Math.abs(zHit) > DOOR_HALF_Z - 0.10;
            if (isSolid) {
              const safeU = Math.max(0.08, u - 0.12);
              desiredCam.lerpVectors(desiredTarget, desiredCam, safeU);
              break;
            }
          }
        }
      }
      desiredCam.x = Math.max(0.45, Math.min(CAR_LEN * 10 - 2.9, desiredCam.x));
    }

    // Transform train-local clamped target & camera into curved 3D rail world space
    this.track.localToWorld(desiredTarget.x, desiredTarget.y, desiredTarget.z, this.tmpWorldTarget);
    this.track.localToWorld(desiredCam.x, desiredCam.y, desiredCam.z, this.tmpWorldCam);

    if (!this.camInitialized) {
      this.smoothTarget.copy(this.tmpWorldTarget);
      this.smoothCamPos.copy(this.tmpWorldCam);
      this.camInitialized = true;
    } else {
      const k = 1 - Math.exp(-dt * 10);
      this.smoothTarget.lerp(this.tmpWorldTarget, k);
      this.smoothCamPos.lerp(this.tmpWorldCam, k);
    }

    this.camera.position.copy(this.smoothCamPos);
    this.camera.lookAt(this.smoothTarget);
    this.applyTurbulenceShake(s, t, this.mode);
  }

  private applyTurbulenceShake(s: SceneSnapshot, t: number, mode: CameraMode): void {
    const turb = s.started ? Math.max(0, Math.min(1, s.turbulenceIntensity ?? 0)) : 0;
    if (turb <= 0.004) return;
    const isSevere = s.turbulenceSeverity === "severe";
    // Calibrated smooth harmonic tremor — evocative & cinematic, never jarring or disruptive
    const ampPos =
      mode === "follow"
        ? isSevere ? 0.072 : 0.026
        : mode === "fulltrain"
        ? isSevere ? 0.46 : 0.17
        : isSevere ? 0.18 : 0.068;
    const ampRoll =
      mode === "follow"
        ? isSevere ? 0.013 : 0.005
        : mode === "fulltrain"
        ? isSevere ? 0.016 : 0.006
        : isSevere ? 0.020 : 0.008;

    const sx = (Math.sin(t * 11.4) * 0.65 + Math.sin(t * 21.8 + 1.2) * 0.35) * ampPos * turb;
    const sy = (Math.sin(t * 14.2 + 0.7) * 0.6 + Math.cos(t * 24.5) * 0.4) * ampPos * turb;
    const sr = Math.sin(t * 8.1 + 0.4) * ampRoll * turb;
    this.camera.translateX(sx);
    this.camera.translateY(sy);
    this.camera.rotateZ(sr);
  }

  private projectPoint(v: THREE.Vector3): { x: number; y: number; visible: boolean } {
    const p = v.clone().project(this.camera);
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (p.z < -1 || p.z > 1) return { x: 0, y: 0, visible: false };
    return {
      x: (p.x * 0.5 + 0.5) * w,
      y: (-p.y * 0.5 + 0.5) * h,
      visible: true,
    };
  }

  renderFrame(s: SceneSnapshot, dt: number): PromptAnchor3D {
    this.lastSnap = s;
    const t = performance.now() / 1000;
    const scrollM = s.distance * 48 + (s.started ? 0 : t * 4.2);

    this.track.update(scrollM);

    // Dynamic tunnel darkness plunge when passing through avalanche sheds / rock tunnels
    const sampleU = s.started ? simToWorldX(s.playerX) : TRAIN_TOTAL_LEN * 0.5;
    const tSample = this.track.sample(
      Math.max(0, Math.min(TRAIN_TOTAL_LEN, sampleU)),
      this.tmpTunnelSample ?? undefined
    );
    const targetDim = tSample.tunnelW > 0.2 ? Math.min(1, (tSample.tunnelW - 0.15) / 0.55) : 0;
    this.tunnelDim += (targetDim - this.tunnelDim) * Math.min(1, dt * 3.5);
    const lightScale = 1 - this.tunnelDim * 0.84;
    this.hemiLight.intensity = 0.85 * lightScale;
    this.dirLight.intensity = 0.95 * lightScale;

    const hideInterior = this.mode === "fulltrain" || !s.started;
    this.chars.group.visible = !hideInterior;
    if (!hideInterior) {
      this.chars.update(s, dt, t, this.track);
    }
    this.updateCamera(s, dt, t);
    this.chars.getHeroLanternWorldPos(this.tmpLantern);
    this.train.update(s, dt, t, this.camera.position, this.tmpLantern, this.mode, this.track);
    this.world.update(s, dt, t, this.camera.position, this.mode, this.track);

    this.renderer.render(this.scene, this.camera);

    // Hide floating interaction & ladder prompts in exterior fulltrain view
    if (!s.started || s.over || this.mode === "fulltrain") {
      return { x: 0, y: 0, visible: false, ladderX: 0, ladderY: 0, ladderVisible: false };
    }
    const npcPos = s.nearNpcId ? this.chars.getNpcWorldPos(s.nearNpcId) : null;
    const locoLocalPos = s.nearLocoObjId ? getLocoObjectWorldPos(s.nearLocoObjId, 9) : null;
    const pwx = simToWorldX(s.playerX);
    this.track.localToWorld(pwx, deckBaseY(s.floor), s.playerZ, this.tmpPlayerWorld);
    const locoWorldPos = locoLocalPos
      ? this.track.localToWorld(locoLocalPos.x, locoLocalPos.y, locoLocalPos.z, new THREE.Vector3())
      : null;
    const dNpc = npcPos ? npcPos.distanceTo(this.tmpPlayerWorld) : Infinity;
    const dLoco = locoWorldPos ? locoWorldPos.distanceTo(this.tmpPlayerWorld) : Infinity;
    if (locoWorldPos && dLoco <= dNpc) {
      this.tmpAnchor.copy(locoWorldPos);
    } else if (npcPos) {
      this.tmpAnchor.set(npcPos.x, npcPos.y + 2.12, npcPos.z);
    } else {
      this.track.localToWorld(pwx, deckBaseY(s.floor) + 2.08, s.playerZ, this.tmpAnchor);
    }
    const main = this.projectPoint(this.tmpAnchor);

    const lwx = ladderWorldX(s.nearCarIdx);
    const nearLadder =
      !s.climb && Math.abs(simToWorldX(s.playerX) - lwx) < 1.65 && Math.abs(s.playerZ - LADDER_Z) < 1.6;
    let ladder = { x: 0, y: 0, visible: false };
    if (nearLadder) {
      this.track.localToWorld(lwx, (s.floor === 0 ? LOWER_Y : UPPER_Y) + 1.85, LADDER_Z + 0.15, this.tmpLadder);
      ladder = this.projectPoint(this.tmpLadder);
    }

    return {
      x: main.x,
      y: main.y,
      visible: main.visible,
      ladderX: ladder.x,
      ladderY: ladder.y,
      ladderVisible: ladder.visible,
    };
  }

  dispose(): void {
    this.resizeObs.disconnect();
    this.cleanupListeners();
    this.renderer.dispose();
    if (this.renderer.domElement.parentNode === this.container) {
      this.container.removeChild(this.renderer.domElement);
    }
  }
}
