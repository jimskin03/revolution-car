/* Procedural Web Audio engine — no external audio files. */

export type SfxName =
  | "step"
  | "couple"
  | "doorOpen"
  | "doorClose"
  | "climb"
  | "horn"
  | "brake"
  | "throttle"
  | "steam"
  | "repair"
  | "upgrade"
  | "confirm"
  | "alert"
  | "chapter"
  | "decree"
  | "power"
  | "brownout"
  | "talk"
  | "camera"
  | "biome"
  | "weather"
  | "drawer"
  | "deny"
  | "turbulenceMild"
  | "turbulenceSevere";

export interface SoundSyncOptions {
  running: boolean;
  pace: number;
  walking: boolean;
  sprinting?: boolean;
  climbing?: boolean;
  carriageId?: string;
  weather?: string;
  biomeId?: string;
  cameraMode?: string;
  brownout?: boolean;
  turbulence?: number;
}

const VOL_KEY = "meridian.volume";
const MUTE_KEY = "meridian.muted";

function loadVolume() {
  try {
    const raw = localStorage.getItem(VOL_KEY);
    if (raw == null) return 0.65;
    const n = Number(raw);
    if (Number.isFinite(n)) return Math.min(1, Math.max(0, n));
  } catch {
    /* private mode */
  }
  return 0.65;
}
function loadMuted() {
  try {
    return localStorage.getItem(MUTE_KEY) === "1";
  } catch {
    return false;
  }
}

function hashStr(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0) / 4294967296;
}

function jitter(pct = 0.10): number {
  return 1 + (Math.random() * 2 - 1) * pct;
}

class SoundEngine {
  volume = loadVolume();
  muted = loadMuted();
  private ctx: AudioContext | null = null;
  private comp: DynamicsCompressorNode | null = null;
  private master: GainNode | null = null;
  private ambient: GainNode | null = null;
  private rumble: OscillatorNode | null = null;
  private rumbleSub: OscillatorNode | null = null;
  private rumbleGain: GainNode | null = null;
  private windFilter: BiquadFilterNode | null = null;
  private windGain: GainNode | null = null;
  private droneOsc: OscillatorNode | null = null;
  private droneFilter: BiquadFilterNode | null = null;
  private droneGain: GainNode | null = null;
  private noise: AudioBuffer | null = null;
  private ready = false;
  private unlocked = false;
  private clackAcc = 0;
  private stepAcc = 0;
  private climbAcc = 0;
  private atmoAcc = 0;
  private nextAtmo = 14;
  private clackPhase = 0;
  private climbToggle = 0;

  unlock() {
    const AC =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!AC) return;
    if (!this.ctx) this.ctx = new AC();
    if (this.ctx.state === "suspended") void this.ctx.resume();
    this.unlocked = true;
    this.ensure();
  }

  private ensure() {
    if (!this.ctx || this.ready) return;
    const ctx = this.ctx;

    this.comp = ctx.createDynamicsCompressor();
    this.comp.threshold.value = -14;
    this.comp.knee.value = 18;
    this.comp.ratio.value = 4;
    this.comp.attack.value = 0.008;
    this.comp.release.value = 0.14;
    this.comp.connect(ctx.destination);

    this.master = ctx.createGain();
    this.master.gain.value = this.muted ? 0 : this.volume;
    this.master.connect(this.comp);

    this.ambient = ctx.createGain();
    this.ambient.gain.value = 0;
    this.ambient.connect(this.master);

    this.rumble = ctx.createOscillator();
    this.rumble.type = "sine";
    this.rumble.frequency.value = 46;
    this.rumbleSub = ctx.createOscillator();
    this.rumbleSub.type = "triangle";
    this.rumbleSub.frequency.value = 23;
    const low = ctx.createBiquadFilter();
    low.type = "lowpass";
    low.frequency.value = 170;
    low.Q.value = 0.7;
    this.rumbleGain = ctx.createGain();
    this.rumbleGain.gain.value = 0;
    this.rumble.connect(low);
    this.rumbleSub.connect(low);
    low.connect(this.rumbleGain);
    this.rumbleGain.connect(this.ambient);
    this.rumble.start();
    this.rumbleSub.start();

    this.noise = this.makeNoise(2.5);
    const wind = ctx.createBufferSource();
    wind.buffer = this.noise;
    wind.loop = true;
    this.windFilter = ctx.createBiquadFilter();
    this.windFilter.type = "bandpass";
    this.windFilter.frequency.value = 880;
    this.windFilter.Q.value = 0.7;
    this.windGain = ctx.createGain();
    this.windGain.gain.value = 0;
    wind.connect(this.windFilter);
    this.windFilter.connect(this.windGain);
    this.windGain.connect(this.ambient);
    wind.start();

    // Subtle carriage-specific ambient drone (reactor hum, workshop buzz, clinical tone)
    this.droneOsc = ctx.createOscillator();
    this.droneOsc.type = "sawtooth";
    this.droneOsc.frequency.value = 50;
    this.droneFilter = ctx.createBiquadFilter();
    this.droneFilter.type = "lowpass";
    this.droneFilter.frequency.value = 140;
    this.droneFilter.Q.value = 1.4;
    this.droneGain = ctx.createGain();
    this.droneGain.gain.value = 0;
    this.droneOsc.connect(this.droneFilter);
    this.droneFilter.connect(this.droneGain);
    this.droneGain.connect(this.ambient);
    this.droneOsc.start();

    this.ready = true;
  }

  private makeNoise(seconds: number) {
    const ctx = this.ctx!;
    const len = Math.floor(ctx.sampleRate * seconds);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    let v = 0;
    for (let i = 0; i < len; i++) {
      const white = Math.random() * 2 - 1;
      v = v * 0.96 + white * 0.04;
      data[i] = white * 0.65 + v * 8;
    }
    return buf;
  }

  setVolume(v: number) {
    this.volume = Math.min(1, Math.max(0, v));
    this.applyMaster();
    try {
      localStorage.setItem(VOL_KEY, String(this.volume));
    } catch {
      /* ignore */
    }
  }

  setMuted(m: boolean) {
    this.muted = m;
    this.applyMaster();
    try {
      localStorage.setItem(MUTE_KEY, m ? "1" : "0");
    } catch {
      /* ignore */
    }
  }

  private applyMaster() {
    if (!this.master || !this.ctx) return;
    this.master.gain.setTargetAtTime(
      this.muted ? 0 : this.volume,
      this.ctx.currentTime,
      0.04
    );
  }

  /** Train ambient bed: camera-aware wind, rumble, carriage drone, rail clacks, footsteps, climbs & hull groans. */
  sync(dt: number, opts: SoundSyncOptions) {
    if (
      !this.unlocked ||
      !this.ctx ||
      !this.ready ||
      !this.ambient ||
      !this.rumble ||
      !this.rumbleGain ||
      !this.windGain ||
      !this.windFilter ||
      !this.droneOsc ||
      !this.droneFilter ||
      !this.droneGain
    ) {
      return;
    }
    const t = this.ctx.currentTime;
    const halted = opts.running && opts.pace < 0.004;
    const p =
      opts.running && !halted
        ? Math.min(1.4, Math.max(0.18, opts.pace / 0.16))
        : 0;
    const cam = opts.cameraMode || "follow";
    const isExterior = cam === "fulltrain" || cam === "exterior";
    const isWide = cam === "fulltrain";

    // Weather-modulated wind intensity & resonance
    let weatherWind = 1.0;
    let weatherFreq = 680;
    let weatherQ = 0.7;
    if (opts.weather === "whiteout") {
      weatherWind = 2.15;
      weatherFreq = 1040;
      weatherQ = 1.25;
    } else if (opts.weather === "coldsnap") {
      weatherWind = 1.35;
      weatherFreq = 1480;
      weatherQ = 2.1;
    } else if (opts.weather === "duststorm") {
      weatherWind = 1.95;
      weatherFreq = 560;
      weatherQ = 1.65;
    } else if (opts.weather === "icestorm") {
      weatherWind = 1.75;
      weatherFreq = 1620;
      weatherQ = 1.9;
    } else if (opts.weather === "aurora_storm") {
      weatherWind = 1.15;
      weatherFreq = 820;
      weatherQ = 2.4;
    } else if (opts.weather === "clear") {
      weatherWind = 0.55;
      weatherFreq = 520;
      weatherQ = 0.6;
    }
    const gust = 0.85 + 0.30 * Math.sin(t * 0.42) * Math.sin(t * 0.19);
    const windMix = isWide ? 1.95 : isExterior ? 1.45 : 0.62;

    const turb = Math.max(0, Math.min(1, opts.turbulence ?? 0));
    this.ambient.gain.setTargetAtTime(opts.running ? 1 : 0, t, 0.25);
    const rumbleBoost = (isWide ? 1.28 : isExterior ? 1.12 : 1.0) * (1 + turb * 1.15);
    const rumbleJitter = turb > 0.02 ? Math.sin(t * 24) * 6.5 * turb : 0;
    this.rumble.frequency.setTargetAtTime(38 + p * 27 + rumbleJitter, t, 0.14);
    this.rumbleGain.gain.setTargetAtTime(
      opts.running ? (0.048 + p * 0.075 + turb * 0.055) * rumbleBoost : 0,
      t,
      0.16
    );

    this.windFilter.frequency.setTargetAtTime(
      (weatherFreq + p * 950 + turb * 420) * (isWide ? 1.12 : 1.0) * (0.94 + 0.12 * gust),
      t,
      0.26
    );
    this.windFilter.Q.setTargetAtTime(weatherQ, t, 0.4);
    this.windGain.gain.setTargetAtTime(
      opts.running ? (0.014 + p * 0.022 + turb * 0.025) * weatherWind * windMix * gust : 0,
      t,
      0.22
    );

    // Carriage-specific subtle ambient drone (muted in exterior fulltrain view)
    const car = opts.carriageId || "exec";
    let dFreq = 50;
    let dCut = 120;
    let dVol = 0.0;
    if (!isExterior && opts.running) {
      if (car === "loco") {
        dFreq = opts.brownout ? 44 : 50;
        dCut = 180;
        dVol = 0.032;
      } else if (car === "engineering" || car === "industrial") {
        dFreq = 62;
        dCut = 220;
        dVol = 0.022;
      } else if (car === "water") {
        dFreq = 74;
        dCut = 260;
        dVol = 0.016;
      } else if (car === "medical") {
        dFreq = 98;
        dCut = 160;
        dVol = 0.008;
      } else if (car === "agri") {
        dFreq = 60;
        dCut = 140;
        dVol = 0.011;
      }
    }
    this.droneOsc.frequency.setTargetAtTime(dFreq, t, 0.35);
    this.droneFilter.frequency.setTargetAtTime(dCut, t, 0.35);
    this.droneGain.gain.setTargetAtTime(dVol, t, 0.45);

    // Bridge-resonant rhythmic rail clacks
    if (opts.running && !halted) {
      const interval = Math.max(0.18, 0.58 - p * 0.24 - turb * 0.16);
      this.clackAcc += dt;
      if (this.clackAcc >= interval) {
        this.clackAcc %= interval;
        const onBridge = opts.biomeId === "north_america" || opts.biomeId === "bridge";
        this.clack(
          (0.88 + (this.clackPhase++ % 2) * 0.24) * (isWide ? 1.18 : 1.0),
          onBridge
        );
      }
    } else {
      this.clackAcc = 0;
    }

    // Surface-tailored footsteps
    if (opts.running && opts.walking && !opts.climbing && !isWide) {
      const stepInterval = opts.sprinting ? 0.24 : 0.36;
      this.stepAcc += dt;
      if (this.stepAcc >= stepInterval) {
        this.stepAcc = 0;
        this.playStep(car, !!opts.sprinting);
      }
    } else {
      this.stepAcc = 0;
    }

    // Rhythmic metallic ladder climb clinks
    if (opts.running && opts.climbing && !isWide) {
      this.climbAcc += dt;
      if (this.climbAcc >= 0.15) {
        this.climbAcc = 0;
        this.play("climb");
      }
    } else {
      this.climbAcc = 0;
    }

    // Periodic atmospheric one-shots: thermal hull groans, steam vents, arctic gusts
    if (opts.running) {
      this.atmoAcc += dt;
      if (this.atmoAcc >= this.nextAtmo) {
        this.atmoAcc = 0;
        this.nextAtmo = 12 + Math.random() * 12;
        const roll = Math.random();
        if (isExterior && roll < 0.45) {
          this.arcticGust();
        } else if (
          (opts.weather === "coldsnap" || opts.weather === "whiteout") &&
          roll < 0.72
        ) {
          this.hullGroan();
        } else {
          this.distantSteamVent();
        }
      }
    } else {
      this.atmoAcc = 0;
    }
  }

  playStep(carriageId: string, sprinting: boolean) {
    if (!this.unlocked || !this.ctx || !this.master) return;
    const j = jitter(0.12);
    const v = sprinting ? 1.35 : 1.0;
    if (
      carriageId === "loco" ||
      carriageId === "engineering" ||
      carriageId === "industrial" ||
      carriageId === "water"
    ) {
      // Metallic steel grate clank
      this.blip({ noise: 2100 * j, dur: 0.048, gain: 0.052 * v, q: 2.2 });
      this.tone(165 * j, 0.055, 0.025 * v, "triangle", 0);
    } else if (carriageId === "exec" || carriageId === "residential") {
      // Warm muffled wood / carpet step
      this.blip({ noise: 620 * j, dur: 0.052, gain: 0.048 * v, q: 0.9 });
      this.tone(110 * j, 0.048, 0.024 * v, "sine", 0);
    } else if (carriageId === "medical") {
      // Crisp hard clinical tile click
      this.blip({ noise: 3200 * j, dur: 0.028, gain: 0.04 * v, q: 2.8 });
    } else if (carriageId === "agri") {
      // Muted damp soil / deck mat step
      this.blip({ noise: 940 * j, dur: 0.055, gain: 0.036 * v, q: 0.6 });
    } else {
      // Echoing iron corridor (security / rear)
      this.blip({ noise: 1650 * j, dur: 0.05, gain: 0.048 * v, q: 1.5 });
      this.tone(132 * j, 0.065, 0.022 * v, "triangle", 0.01);
    }
  }

  playTalk(npcId: string) {
    if (!this.unlocked || !this.ctx || !this.master) return;
    const h = hashStr(npcId);
    const base = 310 + h * 260;
    this.tone(base, 0.10, 0.055, "sine", 0);
    this.tone(base * 1.25, 0.14, 0.045, "triangle", 0.06);
    this.blip({ noise: 2200 + h * 900, dur: 0.03, gain: 0.025, q: 1.8 });
  }

  playWeather(weather: string) {
    if (!this.unlocked || !this.ctx || !this.master) return;
    if (weather === "whiteout") {
      this.sweepNoise(420, 1650, 0.85, 0.11, 1.4);
      this.tone(110, 0.65, 0.045, "triangle", 0);
    } else if (weather === "coldsnap") {
      // Brittle ice-crack shimmer
      this.blip({ noise: 4200, dur: 0.045, gain: 0.08, q: 3.5 });
      this.tone(1760, 0.28, 0.03, "sine", 0.04);
      this.tone(2349, 0.24, 0.022, "sine", 0.12);
    } else if (weather === "clear") {
      // Crystalline aurora shimmer chord
      this.tone(440, 0.72, 0.035, "sine", 0);
      this.tone(659.25, 0.78, 0.03, "sine", 0.08);
      this.tone(880, 0.82, 0.025, "sine", 0.16);
    } else if (weather === "duststorm") {
      // Low desert roar & sand grit sweep
      this.sweepNoise(280, 920, 0.9, 0.11, 1.8);
      this.tone(86, 0.65, 0.04, "sawtooth", 0);
    } else if (weather === "icestorm") {
      // Sharp sleet lash + icy chime
      this.sweepNoise(1400, 3200, 0.65, 0.09, 2.2);
      this.blip({ noise: 4600, dur: 0.05, gain: 0.075, q: 3.2 });
    } else if (weather === "aurora_storm") {
      // Geomagnetic resonant harmonic chord
      this.tone(293.66, 0.95, 0.032, "sine", 0);
      this.tone(440, 0.95, 0.028, "triangle", 0.1);
      this.tone(587.33, 1.0, 0.024, "sine", 0.22);
      this.tone(880, 1.05, 0.018, "sine", 0.34);
    } else {
      this.sweepNoise(900, 520, 0.5, 0.06, 0.9);
    }
  }

  play(name: SfxName) {
    if (!this.unlocked || !this.ctx || !this.master) return;
    const j = jitter(0.08);
    switch (name) {
      case "step":
        this.playStep("exec", false);
        break;
      case "couple":
        this.blip({ noise: 860 * j, dur: 0.075, gain: 0.15, q: 1.4 });
        this.tone(175 * j, 0.095, 0.07, "triangle", 0);
        this.tone(410 * j, 0.055, 0.038, "square", 0.02);
        break;
      case "doorOpen":
        this.sweepNoise(2400, 950, 0.24, 0.085, 2.0);
        this.tone(260, 0.14, 0.035, "sawtooth", 0.02, 420);
        break;
      case "doorClose":
        this.sweepNoise(1200, 2600, 0.18, 0.075, 2.0);
        this.tone(92, 0.09, 0.09, "triangle", 0.15);
        this.blip({ noise: 540, dur: 0.05, gain: 0.10, q: 1.5, delay: 0.15 });
        break;
      case "climb": {
        const hi = this.climbToggle++ % 2 === 0 ? 1.15 : 0.92;
        this.tone(720 * hi * j, 0.055, 0.04, "triangle", 0);
        this.blip({ noise: 2900 * hi, dur: 0.032, gain: 0.042, q: 3.2 });
        break;
      }
      case "horn":
        // Iconic deep multi-harmonic Snowpiercer foghorn
        this.hornTone(110, 1.55, 0.095, "sawtooth", 0);
        this.hornTone(138.6, 1.45, 0.068, "sawtooth", 0.02);
        this.hornTone(164.8, 1.40, 0.052, "triangle", 0.04);
        this.hornTone(55, 1.65, 0.085, "sine", 0);
        this.sweepNoise(280, 620, 0.95, 0.045, 1.6);
        break;
      case "brake":
        // Pressurized air-brake dump hiss + iron shoe squeal
        this.sweepNoise(3200, 820, 0.65, 0.12, 1.2);
        this.tone(1980 * j, 0.58, 0.032, "sine", 0.08, 1180);
        this.tone(1340 * j, 0.50, 0.022, "triangle", 0.14, 760);
        break;
      case "throttle":
        // Heavy mechanical detent clunk + turbine spool
        this.blip({ noise: 640, dur: 0.06, gain: 0.12, q: 1.8 });
        this.tone(140, 0.09, 0.075, "square", 0);
        this.tone(180, 0.42, 0.045, "triangle", 0.05, 420);
        break;
      case "steam":
        this.sweepNoise(1600, 680, 0.55, 0.14, 1.1);
        this.tone(95, 0.28, 0.07, "sine", 0);
        break;
      case "repair":
        this.tone(210 * j, 0.16, 0.09, "square", 0);
        this.tone(640 * j, 0.12, 0.045, "square", 0.03);
        this.blip({ noise: 1850 * j, dur: 0.10, gain: 0.11, q: 2.2 });
        this.tone(140 * j, 0.20, 0.06, "triangle", 0.06);
        break;
      case "upgrade":
        this.blip({ noise: 1400, dur: 0.09, gain: 0.08, q: 1.8 });
        this.tone(392, 0.18, 0.055, "triangle", 0.02);
        this.tone(493.88, 0.20, 0.055, "triangle", 0.10);
        this.tone(587.33, 0.26, 0.065, "sine", 0.18);
        break;
      case "confirm":
        this.tone(523 * j, 0.12, 0.055, "sine", 0);
        this.tone(784 * j, 0.16, 0.048, "sine", 0.08);
        break;
      case "alert":
        this.tone(466 * j, 0.18, 0.052, "sine", 0);
        this.tone(698 * j, 0.22, 0.045, "triangle", 0.09);
        break;
      case "chapter":
        // Dramatic sweeping brass + shimmer chord
        this.hornTone(130.8, 1.15, 0.068, "sawtooth", 0);
        this.hornTone(196.0, 1.25, 0.055, "triangle", 0.06);
        this.tone(523.25, 0.95, 0.038, "sine", 0.14);
        this.tone(659.25, 1.05, 0.032, "sine", 0.22);
        break;
      case "decree":
        // Resonant ceremonial metallic stamp + low chime
        this.blip({ noise: 480, dur: 0.08, gain: 0.15, q: 1.4 });
        this.tone(110, 0.22, 0.09, "triangle", 0);
        this.tone(329.6, 0.42, 0.055, "sine", 0.06);
        break;
      case "power":
        this.tone(1400 * j, 0.035, 0.045, "square", 0);
        this.blip({ noise: 3200, dur: 0.03, gain: 0.045, q: 1 });
        break;
      case "brownout":
        this.tone(120, 0.55, 0.075, "sawtooth", 0, 52);
        this.blip({ noise: 2200, dur: 0.04, gain: 0.07, q: 2.5, delay: 0.08 });
        this.blip({ noise: 1800, dur: 0.03, gain: 0.06, q: 2.5, delay: 0.20 });
        break;
      case "talk":
        this.playTalk("default");
        break;
      case "camera":
        this.blip({ noise: 3400, dur: 0.024, gain: 0.065, q: 2.4 });
        this.tone(860 * j, 0.03, 0.035, "square", 0);
        break;
      case "biome":
        this.sweepNoise(380, 1100, 0.45, 0.055, 1.2);
        this.tone(293.66, 0.42, 0.04, "sine", 0.04);
        this.tone(440.0, 0.48, 0.035, "sine", 0.12);
        break;
      case "weather":
        this.playWeather("snow");
        break;
      case "drawer":
        this.sweepNoise(1800, 900, 0.09, 0.055, 1.8);
        this.tone(320, 0.045, 0.032, "triangle", 0.02);
        break;
      case "deny":
        this.tone(190, 0.09, 0.07, "square", 0, 145);
        this.tone(145, 0.12, 0.07, "square", 0.11, 110);
        break;
      case "turbulenceMild":
        // Sub-bass track shudder + rapid metallic rattle + short hull groan
        this.tone(68 * j, 0.55, 0.11, "triangle", 0, 38);
        this.blip({ noise: 520 * j, dur: 0.16, gain: 0.12, q: 1.4 });
        this.blip({ noise: 1650 * j, dur: 0.09, gain: 0.08, q: 2.2, delay: 0.14 });
        this.blip({ noise: 1320 * j, dur: 0.08, gain: 0.065, q: 2.0, delay: 0.30 });
        this.tone(86 * j, 0.85, 0.048, "sawtooth", 0.06, 60);
        break;
      case "turbulenceSevere":
        // Deep shockwave thud + steel stress groan + emergency air-brake dump & iron shoe squeal
        this.tone(54, 0.95, 0.17, "sine", 0, 28);
        this.tone(92 * j, 1.35, 0.085, "sawtooth", 0.02, 46);
        this.blip({ noise: 390 * j, dur: 0.28, gain: 0.18, q: 1.1 });
        this.sweepNoise(2800, 620, 1.45, 0.16, 1.15);
        this.tone(1920 * j, 1.1, 0.042, "sine", 0.18, 980);
        this.tone(1310 * j, 0.95, 0.030, "triangle", 0.26, 720);
        this.blip({ noise: 2150 * j, dur: 0.14, gain: 0.09, q: 2.6, delay: 0.38 });
        break;
    }
  }

  private clack(gainScale: number, onBridge = false) {
    const j = jitter(0.10);
    this.blip({ noise: 480 * j, dur: 0.045, gain: 0.13 * gainScale, q: 1.6 });
    this.tone(96 * j, 0.07, 0.058 * gainScale, "sine", 0);
    this.blip({
      noise: 700 * j,
      dur: 0.032,
      gain: 0.068 * gainScale,
      q: 2,
      delay: 0.11,
    });
    this.tone(140 * j, 0.042, 0.03 * gainScale, "triangle", 0.11);
    if (onBridge) {
      // Hollow steel bridge girder ring
      this.tone(220 * j, 0.22, 0.032 * gainScale, "triangle", 0.02, 195);
    }
  }

  private hullGroan() {
    this.tone(72 * jitter(0.15), 1.4, 0.038, "sawtooth", 0, 56);
    this.sweepNoise(240, 160, 0.9, 0.03, 3.0);
  }

  private distantSteamVent() {
    this.sweepNoise(1400, 560, 0.72, 0.048, 1.4);
  }

  private arcticGust() {
    this.sweepNoise(520, 1380, 1.15, 0.062, 1.8);
  }

  private hornTone(
    freq: number,
    dur: number,
    gain: number,
    type: OscillatorType,
    delay: number
  ) {
    const ctx = this.ctx!,
      master = this.master!;
    const t = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t);
    osc.frequency.linearRampToValueAtTime(freq * 0.985, t + dur);
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(620, t);
    filter.frequency.exponentialRampToValueAtTime(240, t + dur);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(gain, t + 0.14);
    g.gain.setValueAtTime(gain * 0.9, t + dur * 0.52);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(filter);
    filter.connect(g);
    g.connect(master);
    osc.start(t);
    osc.stop(t + dur + 0.05);
  }

  private tone(
    freq: number,
    dur: number,
    gain: number,
    type: OscillatorType,
    delay: number,
    endFreq?: number
  ) {
    const ctx = this.ctx!,
      master = this.master!;
    const t = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t);
    osc.frequency.exponentialRampToValueAtTime(
      Math.max(30, endFreq ?? freq * 0.72),
      t + dur
    );
    g.gain.setValueAtTime(gain, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(g);
    g.connect(master);
    osc.start(t);
    osc.stop(t + dur + 0.02);
  }

  private blip(opts: {
    noise: number;
    dur: number;
    gain: number;
    q: number;
    delay?: number;
  }) {
    if (!this.noise) return;
    const ctx = this.ctx!,
      master = this.master!;
    const t = ctx.currentTime + (opts.delay || 0);
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    const f = ctx.createBiquadFilter();
    f.type = "bandpass";
    f.frequency.value = opts.noise;
    f.Q.value = opts.q;
    const g = ctx.createGain();
    g.gain.setValueAtTime(opts.gain, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + opts.dur);
    src.connect(f);
    f.connect(g);
    g.connect(master);
    src.start(t);
    src.stop(t + opts.dur + 0.02);
  }

  private sweepNoise(
    startFreq: number,
    endFreq: number,
    dur: number,
    gain: number,
    q: number
  ) {
    if (!this.noise) return;
    const ctx = this.ctx!,
      master = this.master!;
    const t = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    const f = ctx.createBiquadFilter();
    f.type = "bandpass";
    f.Q.value = q;
    f.frequency.setValueAtTime(startFreq, t);
    f.frequency.exponentialRampToValueAtTime(Math.max(80, endFreq), t + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(gain, t + Math.min(0.08, dur * 0.2));
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    src.connect(f);
    f.connect(g);
    g.connect(master);
    src.start(t);
    src.stop(t + dur + 0.04);
  }
}

export const sound = new SoundEngine();
