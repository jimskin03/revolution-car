import * as THREE from "three";
import type { ContinentModule } from "./types";

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

/* -------------------------------------------------------------------------- */
/*  Shared Material Cache (keeps draw-state churn low across 40 chunks)       */
/* -------------------------------------------------------------------------- */

let cachedSceneryMats: {
  bollardSteel: THREE.MeshStandardMaterial;
  bollardFrost: THREE.MeshStandardMaterial;
  seaIce: THREE.MeshStandardMaterial;
  iceTopSnow: THREE.MeshStandardMaterial;
  outbackRock: THREE.MeshStandardMaterial;
  outbackStrata: THREE.MeshStandardMaterial;
  gumBark: THREE.MeshStandardMaterial;
  gumFoliage: THREE.MeshStandardMaterial;
  gumFrost: THREE.MeshStandardMaterial;
} | null = null;

function getSceneryMats() {
  if (cachedSceneryMats) return cachedSceneryMats;
  cachedSceneryMats = {
    bollardSteel: new THREE.MeshStandardMaterial({
      color: 0x2c343d,
      roughness: 0.62,
      metalness: 0.72,
    }),
    bollardFrost: new THREE.MeshStandardMaterial({
      color: 0xd0dce5,
      roughness: 0.88,
      metalness: 0.04,
    }),
    seaIce: new THREE.MeshStandardMaterial({
      color: 0x7395ad,
      roughness: 0.28,
      metalness: 0.14,
      transparent: true,
      opacity: 0.9,
    }),
    iceTopSnow: new THREE.MeshStandardMaterial({
      color: 0xdce7ef,
      roughness: 0.9,
      metalness: 0.02,
    }),
    outbackRock: new THREE.MeshStandardMaterial({
      color: 0x94462f,
      roughness: 0.92,
      metalness: 0.04,
    }),
    outbackStrata: new THREE.MeshStandardMaterial({
      color: 0x763421,
      roughness: 0.94,
      metalness: 0.03,
    }),
    gumBark: new THREE.MeshStandardMaterial({
      color: 0xc5c2b9,
      roughness: 0.86,
      metalness: 0.02,
    }),
    gumFoliage: new THREE.MeshStandardMaterial({
      color: 0x5c7268,
      roughness: 0.88,
      metalness: 0.02,
    }),
    gumFrost: new THREE.MeshStandardMaterial({
      color: 0xd4dfe6,
      roughness: 0.9,
      metalness: 0.02,
    }),
  };
  return cachedSceneryMats;
}

/* -------------------------------------------------------------------------- */
/*  Parametric Sydney Opera House Vaulted Sail Shell Geometry                 */
/* -------------------------------------------------------------------------- */

interface ShellSpec {
  width: number;
  height: number;
  depth: number;
  overhang: number;
  thickness: number;
  pos: [number, number, number];
  rotY: number;
  tiltX?: number;
  hasGlass?: boolean;
  glassInset?: number;
}

function evalShellPoint(
  v: number,
  t: number,
  width: number,
  height: number,
  depth: number,
  overhang: number,
): THREE.Vector3 {
  const a = Math.abs(t);
  const sinV = Math.sin(v * Math.PI * 0.5);
  const hw = width * 0.5 * Math.pow(sinV, 0.72);
  const hRidge = height * Math.pow(sinV, 0.78);
  const archX = Math.sign(t) * hw * Math.sin(a * Math.PI * 0.5);
  // Subtle pointed Utzon crest ridge along t = 0 with convex billowing cheeks
  const archCos = Math.cos(a * Math.PI * 0.5);
  const archY = hRidge * Math.pow(Math.max(0, archCos), 0.8) + hRidge * 0.045 * (1 - a);
  const zBack = -depth * 0.44;
  const zCheek = depth * 0.16;
  const zBase = zBack + (zCheek - zBack) * Math.pow(v, 0.9);
  const zForward = overhang * Math.pow(v, 1.25) * Math.pow(Math.max(0, archCos), 0.72);
  return new THREE.Vector3(archX, Math.max(0, archY), zBase + zForward);
}

function createVaultShellGeometry(
  width: number,
  height: number,
  depth: number,
  overhang: number,
  thickness: number,
  vSegs = 12,
  tSegs = 16,
): THREE.BufferGeometry {
  const cols = tSegs + 1;
  const rows = vSegs + 1;
  const count = rows * cols;
  const positions: number[] = [];
  const indices: number[] = [];

  const outerPts: THREE.Vector3[] = new Array(count);
  for (let i = 0; i < rows; i++) {
    const v = i / vSegs;
    for (let j = 0; j < cols; j++) {
      const t = (j / tSegs) * 2 - 1;
      outerPts[i * cols + j] = evalShellPoint(v, t, width, height, depth, overhang);
    }
  }

  // Approximate outward normals from parametric neighbors for clean thick-shell extrusion
  const normals: THREE.Vector3[] = new Array(count);
  const dv = new THREE.Vector3();
  const dt = new THREE.Vector3();
  for (let i = 0; i < rows; i++) {
    const i0 = Math.max(0, i - 1);
    const i1 = Math.min(rows - 1, i + 1);
    for (let j = 0; j < cols; j++) {
      const j0 = Math.max(0, j - 1);
      const j1 = Math.min(cols - 1, j + 1);
      dv.subVectors(outerPts[i1 * cols + j], outerPts[i0 * cols + j]);
      dt.subVectors(outerPts[i * cols + j1], outerPts[i * cols + j0]);
      const n = new THREE.Vector3().crossVectors(dv, dt);
      if (n.lengthSq() < 1e-10) {
        n.set(0, 1, 0.25).normalize();
      } else {
        n.normalize();
      }
      normals[i * cols + j] = n;
    }
  }

  // Outer surface vertices [0 .. count - 1]
  for (let k = 0; k < count; k++) {
    const p = outerPts[k];
    positions.push(p.x, p.y, p.z);
  }
  // Inner soffit vertices [count .. 2 * count - 1]
  for (let k = 0; k < count; k++) {
    const p = outerPts[k];
    const n = normals[k];
    positions.push(
      p.x - n.x * thickness,
      Math.max(0, p.y - n.y * thickness),
      p.z - n.z * thickness,
    );
  }

  // Outer skin triangles (outward winding)
  for (let i = 0; i < vSegs; i++) {
    for (let j = 0; j < tSegs; j++) {
      const a = i * cols + j;
      const b = (i + 1) * cols + j;
      const c = (i + 1) * cols + (j + 1);
      const d = i * cols + (j + 1);
      indices.push(a, b, c, a, c, d);
    }
  }

  // Inner soffit triangles (reversed winding)
  for (let i = 0; i < vSegs; i++) {
    for (let j = 0; j < tSegs; j++) {
      const a = count + i * cols + j;
      const b = count + (i + 1) * cols + j;
      const c = count + (i + 1) * cols + (j + 1);
      const d = count + i * cols + (j + 1);
      indices.push(a, c, b, a, d, c);
    }
  }

  // Close front open mouth rim lip (i = vSegs)
  const frontRow = vSegs * cols;
  for (let j = 0; j < tSegs; j++) {
    const o0 = frontRow + j;
    const o1 = frontRow + j + 1;
    const in0 = count + o0;
    const in1 = count + o1;
    indices.push(o0, in0, in1, o0, in1, o1);
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

function createCurtainGlassGeometry(
  width: number,
  height: number,
  depth: number,
  overhang: number,
  insetScale: number,
  tSegs = 14,
): THREE.BufferGeometry {
  const vGlass = 0.87;
  const positions: number[] = [];
  const indices: number[] = [];

  // Build pleated glass curtain wall fanning down to the podium apron
  const apexZ = depth * 0.14;
  positions.push(0, 0.002, apexZ * insetScale); // bottom fan center anchor (index 0)

  for (let j = 0; j <= tSegs; j++) {
    const t = (j / tSegs) * 2 - 1;
    const rim = evalShellPoint(vGlass, t, width * insetScale, height * insetScale, depth, overhang * insetScale);
    const botX = rim.x * 0.9;
    const botZ = rim.z * 0.86 + depth * 0.05;
    positions.push(botX, 0.002, botZ); // base arc point
    positions.push(rim.x, Math.max(0.004, rim.y), rim.z); // top arch rim point
  }

  for (let j = 0; j < tSegs; j++) {
    const b0 = 1 + j * 2;
    const t0 = b0 + 1;
    const b1 = b0 + 2;
    const t1 = b0 + 3;
    indices.push(b0, b1, t1, b0, t1, t0);
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

function addShellAssembly(
  parent: THREE.Group,
  spec: ShellSpec,
  mats: {
    shellMat: THREE.MeshStandardMaterial;
    ribMat: THREE.MeshStandardMaterial;
    glassMat: THREE.MeshStandardMaterial;
    bronzeMat: THREE.MeshStandardMaterial;
  },
): void {
  const unit = new THREE.Group();
  unit.position.set(spec.pos[0], spec.pos[1], spec.pos[2]);
  unit.rotation.y = spec.rotY;
  if (spec.tiltX) unit.rotation.x = spec.tiltX;

  const shellGeo = createVaultShellGeometry(
    spec.width,
    spec.height,
    spec.depth,
    spec.overhang,
    spec.thickness,
  );
  const shellMesh = new THREE.Mesh(shellGeo, mats.shellMat);
  shellMesh.castShadow = true;
  shellMesh.receiveShadow = true;
  unit.add(shellMesh);

  // Subtle glossy ceramic rib ridges radiating across the curved vault surface
  const ribTs = [-0.68, -0.34, 0, 0.34, 0.68];
  for (const rt of ribTs) {
    const pts: THREE.Vector3[] = [];
    for (let s = 0; s <= 10; s++) {
      const v = 0.06 + (s / 10) * 0.94;
      const p = evalShellPoint(v, rt, spec.width, spec.height, spec.depth, spec.overhang);
      const lift = rt === 0 ? 0.0038 : 0.0022;
      p.y += lift;
      p.z += lift * 0.55;
      p.x *= 1.012;
      pts.push(p);
    }
    const curve = new THREE.CatmullRomCurve3(pts);
    const radius = rt === 0 ? 0.0046 : 0.0024;
    const ribMesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 12, radius, 5, false), mats.ribMat);
    unit.add(ribMesh);
  }

  // Front arch rim rib trim in darker tile lip tone
  const rimPts: THREE.Vector3[] = [];
  for (let j = 0; j <= 12; j++) {
    const t = (j / 12) * 2 - 1;
    const p = evalShellPoint(1.0, t, spec.width, spec.height, spec.depth, spec.overhang);
    rimPts.push(p);
  }
  const rimCurve = new THREE.CatmullRomCurve3(rimPts);
  const rimMesh = new THREE.Mesh(new THREE.TubeGeometry(rimCurve, 16, 0.004, 6, false), mats.ribMat);
  unit.add(rimMesh);

  // Recessed warm amber glowing bronze-framed curtain glass wall inside the shell mouth
  if (spec.hasGlass) {
    const inset = spec.glassInset ?? 0.91;
    const glassGeo = createCurtainGlassGeometry(
      spec.width,
      spec.height,
      spec.depth,
      spec.overhang,
      inset,
    );
    const glassMesh = new THREE.Mesh(glassGeo, mats.glassMat);
    unit.add(glassMesh);

    // Dark-bronze fanned mullion ribs across the glowing glass wall
    for (const mt of [-0.72, -0.38, 0, 0.38, 0.72]) {
      const top = evalShellPoint(
        0.87,
        mt,
        spec.width * inset,
        spec.height * inset,
        spec.depth,
        spec.overhang * inset,
      );
      const bot = new THREE.Vector3(top.x * 0.9, 0.002, top.z * 0.86 + spec.depth * 0.05);
      const mullionCurve = new THREE.LineCurve3(bot, top);
      const mullion = new THREE.Mesh(
        new THREE.TubeGeometry(mullionCurve, 1, 0.0032, 4, false),
        mats.bronzeMat,
      );
      unit.add(mullion);
    }
  }

  parent.add(unit);
}

/* -------------------------------------------------------------------------- */
/*  Sculpted Uluru (Ayers Rock) Monolith with Eroded Vertical Gullies         */
/* -------------------------------------------------------------------------- */

function createUluruGeometry(): THREE.BufferGeometry {
  const radSegs = 64;
  const hSegs = 18;
  const rx = 0.45;
  const rz = 0.195;
  const height = 0.43;

  const positions: number[] = [];
  const colors: number[] = [];
  const indices: number[] = [];

  const cBase = new THREE.Color(0x9e4830); // iconic rust-red sandstone
  const cRidge = new THREE.Color(0xbc6444); // warmer sunlit terracotta ridges
  const cGully = new THREE.Color(0x5a2518); // deep iron-oxide eroded fissures
  const cStrata = new THREE.Color(0x7d3623); // darker sedimentary strata bands
  const cSnow = new THREE.Color(0xdce6f0); // wind-blown frost & snow dustings
  const tmpColor = new THREE.Color();

  // Rings from ground y = 0 up to flat crown rim (hSegs + 1 rings)
  for (let i = 0; i <= hSegs; i++) {
    const v = i / hSegs;
    // Steep escarpment walls that shoulder abruptly into a rounded flat mesa plateau
    const taper =
      v < 0.72
        ? 1.0 - 0.14 * Math.pow(v / 0.72, 1.45)
        : 0.86 - 0.24 * Math.pow((v - 0.72) / 0.28, 1.75);
    const yBase = height * Math.pow(v, 0.84);

    for (let j = 0; j <= radSegs; j++) {
      const theta = (j / radSegs) * Math.PI * 2;
      const cosT = Math.cos(theta);
      const sinT = Math.sin(theta);

      // Elongated kidney-lozenge footprint characteristic of Uluru
      const planWarp =
        1.0 + 0.065 * Math.sin(theta * 2 + 0.55) + 0.04 * Math.cos(theta * 3 - 0.8);
      // Iconic vertical eroded sandstone gully ribs carved radially along the slopes
      const gullyWave =
        Math.sin(theta * 13 + 0.4) * 0.032 +
        Math.sin(theta * 23 - 1.1) * 0.017 +
        Math.sin(theta * 37 + 0.9) * 0.009;
      const gullyMask = Math.sin(Math.min(1, v / 0.95) * Math.PI) * 0.9 + 0.1;
      const rFactor = taper * planWarp + gullyWave * gullyMask;

      const x = cosT * rx * rFactor;
      const z = sinT * rz * rFactor;
      // Gently undulating flat mesa crown
      const crownRipple =
        (Math.sin(theta * 5 + 0.3) * 0.011 + Math.cos(theta * 9 - 0.6) * 0.006) *
        Math.pow(v, 1.8);
      const y = i === 0 ? 0 : Math.max(0.004, yBase + crownRipple);

      positions.push(x, y, z);

      // Vertex color shading: strata + gullies + frost dustings on crest & vertical fissures
      tmpColor.copy(cBase);
      if (gullyWave > 0.005) {
        tmpColor.lerp(cRidge, Math.min(1, gullyWave * 16) * 0.62);
      } else if (gullyWave < -0.005) {
        tmpColor.lerp(cGully, Math.min(1, -gullyWave * 18) * 0.72);
      }
      const strata = 0.5 + 0.5 * Math.sin(v * 34 + theta * 0.5);
      tmpColor.lerp(cStrata, strata * 0.22);

      // Wind-blown frost/snow dustings along top crest shoulder and deep shaded vertical gullies
      const frostCrest = Math.max(0, (v - 0.8) / 0.2) * (0.48 + 0.38 * Math.sin(theta * 6 + 0.7));
      const frostGully =
        gullyWave < -0.016 && v > 0.28 ? Math.min(0.45, (-gullyWave - 0.016) * 14) : 0;
      const frostAmt = Math.min(0.76, Math.max(frostCrest, frostGully));
      tmpColor.lerp(cSnow, frostAmt);
      colors.push(tmpColor.r, tmpColor.g, tmpColor.b);
    }
  }

  const cols = radSegs + 1;
  for (let i = 0; i < hSegs; i++) {
    for (let j = 0; j < radSegs; j++) {
      const a = i * cols + j;
      const b = (i + 1) * cols + j;
      const c = (i + 1) * cols + (j + 1);
      const d = i * cols + (j + 1);
      // Outward winding around +Y axis
      indices.push(a, b, c, a, c, d);
    }
  }

  // Broad flat-topped undulating plateau cap with frost dusting
  const capRingStart = positions.length / 3;
  const topRow = hSegs * cols;
  for (let j = 0; j <= radSegs; j++) {
    const src = topRow + j;
    positions.push(
      positions[src * 3],
      positions[src * 3 + 1],
      positions[src * 3 + 2],
    );
    colors.push(
      Math.min(1, colors[src * 3] * 0.6 + cSnow.r * 0.4),
      Math.min(1, colors[src * 3 + 1] * 0.6 + cSnow.g * 0.4),
      Math.min(1, colors[src * 3 + 2] * 0.6 + cSnow.b * 0.4),
    );
  }
  const centerIdx = positions.length / 3;
  positions.push(0, height * 1.025, 0);
  const centerCol = cBase.clone().lerp(cSnow, 0.46);
  colors.push(centerCol.r, centerCol.g, centerCol.b);
  for (let j = 0; j < radSegs; j++) {
    indices.push(capRingStart + j + 1, capRingStart + j, centerIdx);
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

/* -------------------------------------------------------------------------- */
/*  Landmark Builder: Sydney Opera House & Uluru                              */
/* -------------------------------------------------------------------------- */

function buildLandmark(): THREE.Group {
  const root = new THREE.Group();
  const assembly = new THREE.Group();

  // Materials
  const shellMat = new THREE.MeshStandardMaterial({
    color: 0xebe7de,
    roughness: 0.34,
    metalness: 0.08,
  });
  const ribMat = new THREE.MeshStandardMaterial({
    color: 0xd4cfc5,
    roughness: 0.28,
    metalness: 0.14,
  });
  const glassMat = new THREE.MeshStandardMaterial({
    color: 0x3b2614,
    emissive: 0xffbd59,
    emissiveIntensity: 1.55,
    roughness: 0.18,
    metalness: 0.35,
    side: THREE.DoubleSide,
  });
  const bronzeMat = new THREE.MeshStandardMaterial({
    color: 0x36281c,
    roughness: 0.48,
    metalness: 0.72,
  });
  const graniteMat = new THREE.MeshStandardMaterial({
    color: 0x353b44,
    roughness: 0.86,
    metalness: 0.08,
  });
  const graniteLightMat = new THREE.MeshStandardMaterial({
    color: 0x4b515b,
    roughness: 0.84,
    metalness: 0.05,
  });
  const frostMat = new THREE.MeshStandardMaterial({
    color: 0xd4e0e9,
    roughness: 0.9,
    metalness: 0.02,
  });
  const seaIceMat = new THREE.MeshStandardMaterial({
    color: 0x708fa5,
    roughness: 0.26,
    metalness: 0.14,
  });
  const uluruMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.93,
    metalness: 0.04,
  });
  const screeMat = new THREE.MeshStandardMaterial({
    color: 0x7f3825,
    roughness: 0.95,
    metalness: 0.03,
  });
  const lampGlowMat = new THREE.MeshBasicMaterial({ color: 0xffc76e });

  /* --- Sydney Opera House (Foreground center-left, z ≈ +0.18) --- */
  const opera = new THREE.Group();
  opera.position.set(-0.24, 0, 0.18);
  // Subtle oblique harbour angle so all three billowing clusters read crisply from +Z
  opera.rotation.y = 0.46;

  // Frozen harbor sea-ice shelf beneath Bennelong Point podium
  const iceApron = new THREE.Mesh(
    new THREE.CylinderGeometry(0.49, 0.52, 0.016, 20),
    seaIceMat,
  );
  iceApron.scale.set(1.06, 1, 0.92);
  iceApron.position.set(0, 0.008, 0.04);
  opera.add(iceApron);

  // Scattered frosted sea-ice floes around the podium sea-wall
  const floeSpecs: Array<[number, number, number, number, number]> = [
    [-0.42, 0.24, 0.14, 0.09, 0.3],
    [-0.22, 0.38, 0.18, 0.11, -0.2],
    [0.24, 0.35, 0.16, 0.1, 0.45],
    [0.44, 0.16, 0.12, 0.08, -0.5],
    [-0.48, -0.08, 0.13, 0.09, 0.15],
  ];
  for (const [fx, fz, fw, fd, fyaw] of floeSpecs) {
    const floe = new THREE.Mesh(new THREE.BoxGeometry(fw, 0.02, fd), frostMat);
    floe.position.set(fx, 0.01, fz);
    floe.rotation.y = fyaw;
    opera.add(floe);
  }

  // Broad stepped dark-granite harbor podium apron
  const lowerPodium = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.056, 0.64), graniteMat);
  lowerPodium.position.set(0, 0.028, 0.02);
  opera.add(lowerPodium);

  // Rounded northern harbour nose promenade
  const quayNose = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.3, 0.054, 16), graniteMat);
  quayNose.scale.set(1.18, 1, 0.65);
  quayNose.position.set(0, 0.027, -0.26);
  opera.add(quayNose);

  // Upper podium terrace supporting the three shell clusters
  const upperPodium = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.052, 0.52), graniteLightMat);
  upperPodium.position.set(0.01, 0.08, -0.02);
  opera.add(upperPodium);

  // Frost rim ledge caps along podium edges
  const podiumFrostFront = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.008, 0.045), frostMat);
  podiumFrostFront.position.set(0.01, 0.109, 0.22);
  opera.add(podiumFrostFront);

  // Monumental broad ceremonial granite steps facing +Z
  const stepCount = 7;
  for (let s = 0; s < stepCount; s++) {
    const frac = s / (stepCount - 1);
    const stepH = 0.016 + frac * 0.084;
    const stepW = 0.44 - frac * 0.03;
    const stepZ = 0.38 - frac * 0.135;
    const stepMesh = new THREE.Mesh(
      new THREE.BoxGeometry(stepW, stepH, 0.034),
      s % 2 === 0 ? graniteMat : graniteLightMat,
    );
    stepMesh.position.set(0, stepH * 0.5, stepZ);
    opera.add(stepMesh);
  }

  // Bronze low cheek-walls flanking the ceremonial steps with warm harbor lamp nodes
  for (const sx of [-0.22, 0.22]) {
    const cheek = new THREE.Mesh(new THREE.BoxGeometry(0.024, 0.082, 0.21), graniteMat);
    cheek.position.set(sx, 0.041, 0.30);
    opera.add(cheek);
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.012, 0.018), lampGlowMat);
    lamp.position.set(sx, 0.09, 0.39);
    opera.add(lamp);
  }
  for (const lx of [-0.14, 0, 0.14]) {
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.01, 0.014), lampGlowMat);
    lamp.position.set(lx, 0.062, 0.33);
    opera.add(lamp);
  }

  const shellMats = { shellMat, ribMat, glassMat, bronzeMat };
  const deckY = 0.105;

  // Cluster 1 — Concert Hall (tallest interlocking soaring vaulted sails, center-left)
  const concertShells: ShellSpec[] = [
    {
      width: 0.19,
      height: 0.27,
      depth: 0.16,
      overhang: 0.055,
      thickness: 0.012,
      pos: [-0.11, deckY, 0.11],
      rotY: 0,
      hasGlass: false,
    },
    {
      width: 0.25,
      height: 0.42,
      depth: 0.21,
      overhang: 0.078,
      thickness: 0.014,
      pos: [-0.11, deckY, 0.03],
      rotY: 0,
      hasGlass: false,
    },
    {
      width: 0.30,
      height: 0.575,
      depth: 0.26,
      overhang: 0.11,
      thickness: 0.016,
      pos: [-0.11, deckY, -0.06],
      rotY: 0,
      hasGlass: true,
      glassInset: 0.9,
    },
    {
      width: 0.255,
      height: 0.435,
      depth: 0.22,
      overhang: 0.082,
      thickness: 0.014,
      pos: [-0.11, deckY, -0.155],
      rotY: 0,
      hasGlass: true,
      glassInset: 0.91,
    },
    // Opposing curved rear foyer shell facing back (+Z)
    {
      width: 0.23,
      height: 0.34,
      depth: 0.19,
      overhang: 0.072,
      thickness: 0.013,
      pos: [-0.11, deckY, 0.10],
      rotY: Math.PI,
      hasGlass: true,
      glassInset: 0.91,
    },
  ];
  for (const s of concertShells) addShellAssembly(opera, s, shellMats);

  // Cluster 2 — Joan Sutherland Theatre (medium parallel soaring sails, center-right)
  const theatreShells: ShellSpec[] = [
    {
      width: 0.15,
      height: 0.21,
      depth: 0.13,
      overhang: 0.044,
      thickness: 0.01,
      pos: [0.14, deckY, 0.13],
      rotY: 0.05,
      hasGlass: false,
    },
    {
      width: 0.20,
      height: 0.325,
      depth: 0.17,
      overhang: 0.065,
      thickness: 0.012,
      pos: [0.14, deckY, 0.05],
      rotY: 0.05,
      hasGlass: false,
    },
    {
      width: 0.24,
      height: 0.445,
      depth: 0.21,
      overhang: 0.088,
      thickness: 0.014,
      pos: [0.14, deckY, -0.04],
      rotY: 0.05,
      hasGlass: true,
      glassInset: 0.9,
    },
    {
      width: 0.20,
      height: 0.33,
      depth: 0.17,
      overhang: 0.068,
      thickness: 0.012,
      pos: [0.14, deckY, -0.12],
      rotY: 0.05,
      hasGlass: true,
      glassInset: 0.91,
    },
    // Opposing curved rear foyer shell
    {
      width: 0.18,
      height: 0.26,
      depth: 0.15,
      overhang: 0.055,
      thickness: 0.011,
      pos: [0.14, deckY, 0.12],
      rotY: Math.PI + 0.05,
      hasGlass: true,
      glassInset: 0.91,
    },
  ];
  for (const s of theatreShells) addShellAssembly(opera, s, shellMats);

  // Cluster 3 — Bennelong Restaurant (small twin tilted sails perched on forward apron)
  const bennelongShells: ShellSpec[] = [
    {
      width: 0.145,
      height: 0.215,
      depth: 0.13,
      overhang: 0.052,
      thickness: 0.01,
      pos: [-0.25, 0.056, 0.24],
      rotY: -0.35,
      hasGlass: true,
      glassInset: 0.9,
    },
    {
      width: 0.115,
      height: 0.16,
      depth: 0.105,
      overhang: 0.038,
      thickness: 0.009,
      pos: [-0.23, 0.056, 0.27],
      rotY: Math.PI - 0.35,
      hasGlass: true,
      glassInset: 0.91,
    },
  ];
  for (const s of bennelongShells) addShellAssembly(opera, s, shellMats);

  assembly.add(opera);

  /* --- Uluru (Ayers Rock) Monolith (Backdrop center-right, z ≈ -0.45) --- */
  const uluruGroup = new THREE.Group();
  uluruGroup.position.set(0.32, 0, -0.45);
  uluruGroup.rotation.y = -0.18;

  const uluruMesh = new THREE.Mesh(createUluruGeometry(), uluruMat);
  uluruMesh.castShadow = true;
  uluruMesh.receiveShadow = true;
  uluruGroup.add(uluruMesh);

  // Wind-blown frost/snow drift ribbons perched along the flat crest rim
  const driftSpecs: Array<[number, number, number, number, number]> = [
    [-0.14, 0.422, 0.02, 0.21, 0.075],
    [0.12, 0.424, -0.015, 0.24, 0.08],
    [0.01, 0.426, 0.045, 0.15, 0.06],
  ];
  for (const [dx, dy, dz, dw, dd] of driftSpecs) {
    const drift = new THREE.Mesh(new THREE.CylinderGeometry(dw * 0.45, dw * 0.55, 0.014, 10), frostMat);
    drift.scale.set(1, 1, dd / dw);
    drift.position.set(dx, dy, dz);
    uluruGroup.add(drift);
  }

  // Basal eroded talus/scree boulders grounding Uluru softly into the plain
  for (let b = 0; b < 10; b++) {
    const ang = (b / 10) * Math.PI * 2 + seeded(b * 7.3) * 0.4;
    const bx = Math.cos(ang) * (0.43 + seeded(b * 3.1) * 0.06);
    const bz = Math.sin(ang) * (0.185 + seeded(b * 5.2) * 0.035);
    const br = 0.022 + seeded(b * 11.7) * 0.024;
    const boulder = new THREE.Mesh(new THREE.DodecahedronGeometry(br, 0), screeMat);
    boulder.scale.set(1.35, 0.58, 1.0);
    boulder.position.set(bx, br * 0.28, bz);
    boulder.rotation.set(seeded(b) * 0.5, seeded(b + 3) * Math.PI, 0);
    uluruGroup.add(boulder);
  }

  assembly.add(uluruGroup);
  root.add(assembly);

  // Normalize precisely so base rests at y = 0, height ~0.66 (within 0.62-0.75), width ~1.55
  assembly.scale.setScalar(0.88);
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(assembly);
  const center = new THREE.Vector3();
  box.getCenter(center);
  assembly.position.set(-center.x, -box.min.y, -center.z * 0.35);

  return root;
}

/* -------------------------------------------------------------------------- */
/*  Scenery Chunk Builder (strictly |z| >= 11, x within [-9, +9], y = -1.0)   */
/* -------------------------------------------------------------------------- */

function buildGumTree(
  mats: ReturnType<typeof getSceneryMats>,
  seed: number,
  scale: number,
): THREE.Group {
  const tree = new THREE.Group();
  const h = (3.4 + seeded(seed + 1) * 1.6) * scale;
  const leanX = (seeded(seed + 2) - 0.5) * 0.48 * scale;
  const leanZ = (seeded(seed + 3) - 0.5) * 0.34 * scale;

  // Sweeping pale ghost-gum trunk
  const trunkCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, 0, 0),
    new THREE.Vector3(leanX * 0.45, h * 0.38, leanZ * 0.4),
    new THREE.Vector3(leanX, h * 0.72, leanZ),
  ]);
  const trunk = new THREE.Mesh(
    new THREE.TubeGeometry(trunkCurve, 6, 0.14 * scale, 6, false),
    mats.gumBark,
  );
  tree.add(trunk);

  // 2-3 forked pale limbs with sparse frosted eucalyptus canopy tufts
  const branchCount = 2 + Math.floor(seeded(seed + 4) * 2);
  for (let b = 0; b < branchCount; b++) {
    const ang = (b / branchCount) * Math.PI * 2 + seeded(seed + 5 + b) * 0.9;
    const reach = (0.75 + seeded(seed + 9 + b) * 0.55) * scale;
    const tipX = leanX + Math.cos(ang) * reach;
    const tipY = h * (0.86 + seeded(seed + 12 + b) * 0.22);
    const tipZ = leanZ + Math.sin(ang) * reach;

    const limbCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(leanX * 0.85, h * 0.62, leanZ * 0.85),
      new THREE.Vector3((leanX + tipX) * 0.5, (h * 0.62 + tipY) * 0.54, (leanZ + tipZ) * 0.5),
      new THREE.Vector3(tipX, tipY, tipZ),
    ]);
    const limb = new THREE.Mesh(
      new THREE.TubeGeometry(limbCurve, 5, 0.068 * scale, 5, false),
      mats.gumBark,
    );
    tree.add(limb);

    const puffR = (0.58 + seeded(seed + 16 + b) * 0.34) * scale;
    const foliage = new THREE.Mesh(new THREE.DodecahedronGeometry(puffR, 0), mats.gumFoliage);
    foliage.scale.set(1.25, 0.52, 1.05);
    foliage.position.set(tipX, tipY + puffR * 0.14, tipZ);
    foliage.rotation.y = seeded(seed + 20 + b) * Math.PI;
    tree.add(foliage);

    const frostCap = new THREE.Mesh(new THREE.DodecahedronGeometry(puffR * 0.78, 0), mats.gumFrost);
    frostCap.scale.set(1.15, 0.28, 0.95);
    frostCap.position.set(tipX, tipY + puffR * 0.36, tipZ);
    frostCap.rotation.y = seeded(seed + 24 + b) * Math.PI;
    tree.add(frostCap);
  }

  return tree;
}

function buildSceneryChunk(chunkIndex: number, side: -1 | 1): THREE.Group {
  const g = new THREE.Group();
  const mats = getSceneryMats();
  const baseSeed = chunkIndex * 43 + (side === 1 ? 1009 : 313);
  const groundY = -1.0;

  // 1. Frozen steel harbor bollard pylons & sea-ice slabs (nearest band: |z| ∈ [12.4, 18.0])
  const iceSlabCount = 1 + Math.floor(seeded(baseSeed + 1) * 2);
  for (let i = 0; i < iceSlabCount; i++) {
    const sw = 2.0 + seeded(baseSeed + 2 + i * 3) * 1.8;
    const sd = 1.6 + seeded(baseSeed + 3 + i * 3) * 1.4;
    const sh = 0.24 + seeded(baseSeed + 4 + i * 3) * 0.22;
    const x = (seeded(baseSeed + 5 + i * 3) - 0.5) * 11.6; // well inside [-9, +9]
    const absZ = 12.6 + sd * 0.6 + seeded(baseSeed + 6 + i * 3) * 5.2;
    const slab = new THREE.Mesh(new THREE.BoxGeometry(sw, sh, sd), mats.seaIce);
    slab.position.set(x, groundY + sh * 0.35, side * absZ);
    slab.rotation.set(
      (seeded(baseSeed + 7 + i) - 0.5) * 0.08,
      seeded(baseSeed + 8 + i) * Math.PI,
      (seeded(baseSeed + 9 + i) - 0.5) * 0.08,
    );
    g.add(slab);

    const snowCap = new THREE.Mesh(new THREE.BoxGeometry(sw * 0.88, 0.07, sd * 0.86), mats.iceTopSnow);
    snowCap.position.set(x, groundY + sh * 0.72, side * absZ);
    snowCap.rotation.y = slab.rotation.y;
    g.add(snowCap);
  }

  // Harbor mooring bollard pylon cluster
  const bollardX = (seeded(baseSeed + 14) - 0.5) * 11.0;
  const bollardZ = side * (12.2 + seeded(baseSeed + 15) * 4.5);
  const bollardGroup = new THREE.Group();
  bollardGroup.position.set(bollardX, groundY, bollardZ);
  for (let p = 0; p < 2; p++) {
    const ph = 1.15 + seeded(baseSeed + 17 + p) * 0.85;
    const px = p * 0.75 - 0.35;
    const pylon = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, ph, 8), mats.bollardSteel);
    pylon.position.set(px, ph * 0.5, p * 0.25);
    bollardGroup.add(pylon);

    const head = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.18, 0.16, 8), mats.bollardSteel);
    head.position.set(px, ph + 0.05, p * 0.25);
    bollardGroup.add(head);

    const frost = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.24, 0.08, 8), mats.bollardFrost);
    frost.position.set(px, ph + 0.14, p * 0.25);
    bollardGroup.add(frost);
  }
  // Crossbar mooring beam linking the twin pilings
  const crossBeam = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.14, 0.14), mats.bollardSteel);
  crossBeam.position.set(0.02, 0.82, 0.12);
  crossBeam.rotation.y = -0.32;
  bollardGroup.add(crossBeam);
  g.add(bollardGroup);

  // 2. Weathered rust-ochre outback mesa outcrops (mid-far band: |z| ∈ [15.5, 29.0])
  if (seeded(baseSeed + 21) > 0.2) {
    const mw = 2.6 + seeded(baseSeed + 22) * 2.2;
    const mh = 1.6 + seeded(baseSeed + 23) * 2.8;
    const md = 1.9 + seeded(baseSeed + 24) * 1.5;
    const mx = (seeded(baseSeed + 25) - 0.5) * 9.6; // stays comfortably inside [-9, +9]
    const mz = side * (16.5 + md * 0.65 + seeded(baseSeed + 26) * 10.5);

    const mesa = new THREE.Group();
    mesa.position.set(mx, groundY, mz);
    mesa.rotation.y = seeded(baseSeed + 27) * Math.PI;

    const baseTier = new THREE.Mesh(
      new THREE.CylinderGeometry(mw * 0.42, mw * 0.56, mh * 0.55, 7),
      mats.outbackStrata,
    );
    baseTier.scale.set(1, 1, md / mw);
    baseTier.position.y = mh * 0.275;
    mesa.add(baseTier);

    const upperTier = new THREE.Mesh(
      new THREE.CylinderGeometry(mw * 0.34, mw * 0.42, mh * 0.45, 7),
      mats.outbackRock,
    );
    upperTier.scale.set(0.94, 1, (md / mw) * 0.92);
    upperTier.position.y = mh * 0.775;
    mesa.add(upperTier);

    const frostLedge = new THREE.Mesh(
      new THREE.CylinderGeometry(mw * 0.31, mw * 0.34, 0.14, 7),
      mats.iceTopSnow,
    );
    frostLedge.scale.set(0.92, 1, (md / mw) * 0.9);
    frostLedge.position.y = mh + 0.04;
    mesa.add(frostLedge);

    g.add(mesa);
  }

  // 3. Frost-dusted eucalyptus / ghost-gum silhouettes (|z| ∈ [13.5, 25.5])
  if (seeded(baseSeed + 31) > 0.28) {
    const tScale = 0.78 + seeded(baseSeed + 32) * 0.48;
    const tx = (seeded(baseSeed + 33) - 0.5) * 11.4;
    const tz = side * (13.8 + seeded(baseSeed + 34) * 10.2);
    const gum = buildGumTree(mats, baseSeed + 40, tScale);
    gum.position.set(tx, groundY, tz);
    g.add(gum);
  }

  return g;
}

/* -------------------------------------------------------------------------- */
/*  Continent Module Export                                                   */
/* -------------------------------------------------------------------------- */

export const oceaniaContinent: ContinentModule = {
  config: {
    id: "oceania",
    name: "Oceania",
    region: "Bennelong Ice Harbor · Red Centre",
    icon: "🐚",
    landmarkName: "Sydney Opera House & Uluru",
    landmarkTagline: "Billowing white sails gleam before the frosted rust-red monolith",
    landmarkAssetId: "landmark_oceania",
    landmarkScale: 46,
    landmarkZ: -44,
    hasViaductBridge: false,
    auroraBase: 0.14,
    starsVisible: true,
    sky: {
      top: [14, 34, 54], // deep Pacific twilight teal-blue
      mid: [104, 72, 86], // terracotta-mauve twilight transition
      horizon: [228, 138, 108], // warm sunset rust-coral & peach horizon
      haze: [158, 178, 192], // crisp sea-frost haze
      ground: [
        [46, 58, 70], // dark frosted harbor slate
        [88, 62, 54], // weathered basalt-ochre edge
        [144, 76, 52], // rust-red outback ochre
      ],
    },
    baseTempC: [-30, -14],
    weatherWeights: {
      clear: 32,
      duststorm: 26,
      snow: 16,
      icestorm: 14,
      coldsnap: 12,
    },
    eventSeeds: [
      {
        id: "oceania_bennelong_acoustics",
        kicker: "BENNELONG POINT",
        title: "The Frozen Concert Hall",
        body: "Scouts cross the sea-ice to the intact vaulted sails of the Sydney Opera House. Inside the granite podium, a jury-rigged wind relay still keeps amber lamps glowing across the bronze curtain glass.",
        choices: [
          {
            label: "Broadcast a recorded symphony",
            detail: "Pipe music from the Concert Hall relay through every car's speakers to thaw morale.",
            res: { morale: 14, order: 4 },
            faction: { commons: 6, rear: 6, independents: 4 },
          },
          {
            label: "Strip the acoustic copper & bronze",
            detail: "Salvage wiring and heat-exchanger valves from the stagehouse before the squall hits.",
            res: { parts: 14, heat: 8, morale: -5 },
            faction: { guild: 8, rear: -4 },
          },
          {
            label: "Secure the foyer dispensary",
            detail: "Lock down the harbor pier and recover sealed medical cabinets left by evacuees.",
            res: { medicine: 12, order: 6, parts: -4 },
            faction: { directorate: 7, commons: -3 },
          },
        ],
      },
      {
        id: "oceania_uluru_ochre",
        kicker: "RED CENTRE",
        title: "Frost Over Uluru",
        body: "Iron-oxide dust whipped off Uluru's eroded gullies stains the evening frost rust-coral. Beneath the monolith's sheltered lee lies a stone rainwater cistern crusted in thin clear ice.",
        choices: [
          {
            label: "Drill the buried cistern",
            detail: "Tap clean mineral meltwater and harvest hardy rock lichen along the fissure rim.",
            res: { water: 15, medicine: 6, heat: -6 },
            faction: { commons: 6, guild: 4 },
          },
          {
            label: "Gather wind-sheltered scrub stores",
            detail: "Retrieve sealed Outback emergency rations stowed inside a ranger cairn.",
            res: { food: 12, morale: 5 },
            faction: { rear: 7, directorate: -3 },
          },
          {
            label: "Hold speed through the dust front",
            detail: "Seal intake louvers and push the boiler past the monolith before grit fouls the axles.",
            res: { heat: 8, order: 8, water: -4 },
            faction: { directorate: 6, commons: -4, independents: -3 },
          },
        ],
      },
      {
        id: "oceania_harbor_salvage",
        kicker: "PORT JACKSON",
        title: "Ice-Locked Ferry Quay",
        body: "Frosted steel bollards trap a listing coastal trawler beside the harbor approach. Its brine-free hold preserves kelp crates, diesel antifreeze drums, and intact bilge pumps.",
        choices: [
          {
            label: "Let the Guild haul the pumps",
            detail: "Strip marine alloys and fuel additives straight into the locomotive tender.",
            res: { parts: 12, heat: 10 },
            faction: { guild: 9, rear: -5 },
          },
          {
            label: "Share the hold & take survivors",
            detail: "Bring two frostbitten dockhands aboard and divide the preserved kelp rations evenly.",
            res: { food: 10, morale: 8, heat: -5 },
            faction: { commons: 7, rear: 8, directorate: -5 },
            pop: 2,
          },
          {
            label: "Quarantine the trawler under guard",
            detail: "Confiscate sterile dressings and enforce strict watch rotation along the pier.",
            res: { medicine: 10, order: 8, food: -4 },
            faction: { directorate: 8, independents: -4 },
          },
        ],
      },
      {
        id: "oceania_southerly_buster",
        kicker: "SOUTHERN BIGHT",
        title: "Southerly Buster",
        body: "A howling polar-Pacific front sweeps north off the frozen Tasman shelf, plastering the pantographs and carriage flanks in heavy sea-rime as temperatures plunge.",
        choices: [
          {
            label: "Over-pressure the steam coils",
            detail: "Burn spare fittings and pressure gaskets to keep every sleeper car warm through the gale.",
            res: { heat: 14, morale: 6, parts: -8 },
            faction: { commons: 5, rear: 6, guild: -4 },
            condAll: 4,
          },
          {
            label: "Rally passenger de-icing crews",
            detail: "Send roped volunteers onto the walkways to chip rime and protect the running gear.",
            res: { parts: 8, order: 6, morale: -6 },
            faction: { guild: 5, independents: 6, directorate: 3 },
          },
          {
            label: "Capture clean sea-rime meltwater",
            detail: "Route runoff from the thaw ducts straight into the tender cisterns.",
            res: { water: 12, food: 4, heat: -6, order: -3 },
            faction: { commons: 4, independents: 5 },
          },
        ],
      },
    ],
  },
  buildLandmark,
  buildSceneryChunk,
};
