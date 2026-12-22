/* Procedural Web Audio engine — no external audio files. */

export type SfxName = "step" | "couple" | "repair" | "confirm" | "alert" | "power";

const VOL_KEY = "meridian.volume";
const MUTE_KEY = "meridian.muted";

function loadVolume(){
  try{
    const raw = localStorage.getItem(VOL_KEY);
    if(raw==null) return 0.65;
    const n = Number(raw);
    if(Number.isFinite(n)) return Math.min(1, Math.max(0, n));
  }catch{ /* private mode */ }
  return 0.65;
}
function loadMuted(){
  try{ return localStorage.getItem(MUTE_KEY)==="1"; }catch{ return false; }
}

class SoundEngine{
  volume = loadVolume();
  muted = loadMuted();
  private ctx: AudioContext | null = null;
  private master: GainNode | null = null;
  private ambient: GainNode | null = null;
  private rumble: OscillatorNode | null = null;
  private rumbleGain: GainNode | null = null;
  private windFilter: BiquadFilterNode | null = null;
  private windGain: GainNode | null = null;
  private noise: AudioBuffer | null = null;
  private ready = false;
  private unlocked = false;
  private clackAcc = 0;
  private stepAcc = 0;
  private clackPhase = 0;

  unlock(){
    const AC = window.AudioContext
      || (window as unknown as {webkitAudioContext?: typeof AudioContext}).webkitAudioContext;
    if(!AC) return;
    if(!this.ctx) this.ctx = new AC();
    if(this.ctx.state==="suspended") void this.ctx.resume();
    this.unlocked = true;
    this.ensure();
  }

  private ensure(){
    if(!this.ctx || this.ready) return;
    const ctx = this.ctx;
    this.master = ctx.createGain();
    this.master.gain.value = this.muted ? 0 : this.volume;
    this.master.connect(ctx.destination);

    this.ambient = ctx.createGain();
    this.ambient.gain.value = 0;
    this.ambient.connect(this.master);

    this.rumble = ctx.createOscillator();
    this.rumble.type = "sine";
    this.rumble.frequency.value = 46;
    const sub = ctx.createOscillator();
    sub.type = "triangle";
    sub.frequency.value = 23;
    const low = ctx.createBiquadFilter();
    low.type = "lowpass";
    low.frequency.value = 160;
    low.Q.value = 0.7;
    this.rumbleGain = ctx.createGain();
    this.rumbleGain.gain.value = 0;
    this.rumble.connect(low);
    sub.connect(low);
    low.connect(this.rumbleGain);
    this.rumbleGain.connect(this.ambient);
    this.rumble.start();
    sub.start();

    this.noise = this.makeNoise(2);
    const wind = ctx.createBufferSource();
    wind.buffer = this.noise;
    wind.loop = true;
    this.windFilter = ctx.createBiquadFilter();
    this.windFilter.type = "bandpass";
    this.windFilter.frequency.value = 880;
    this.windFilter.Q.value = 0.65;
    this.windGain = ctx.createGain();
    this.windGain.gain.value = 0;
    wind.connect(this.windFilter);
    this.windFilter.connect(this.windGain);
    this.windGain.connect(this.ambient);
    wind.start();

    this.ready = true;
  }

  private makeNoise(seconds:number){
    const ctx = this.ctx!;
    const len = Math.floor(ctx.sampleRate*seconds);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    let v = 0;
    for(let i=0;i<len;i++){
      const white = Math.random()*2-1;
      v = v*0.96 + white*0.04;
      data[i] = white*0.65 + v*8;
    }
    return buf;
  }

  setVolume(v:number){
    this.volume = Math.min(1, Math.max(0, v));
    this.applyMaster();
    try{ localStorage.setItem(VOL_KEY, String(this.volume)); }catch{ /* ignore */ }
  }

  setMuted(m:boolean){
    this.muted = m;
    this.applyMaster();
    try{ localStorage.setItem(MUTE_KEY, m?"1":"0"); }catch{ /* ignore */ }
  }

  private applyMaster(){
    if(!this.master || !this.ctx) return;
    this.master.gain.setTargetAtTime(this.muted?0:this.volume, this.ctx.currentTime, 0.04);
  }

  /** Train bed: rumble + icy wind + rail clacks, plus footsteps while walking. */
  sync(dt:number, opts:{running:boolean; pace:number; walking:boolean}){
    if(!this.unlocked || !this.ctx || !this.ready || !this.ambient || !this.rumble || !this.rumbleGain || !this.windGain || !this.windFilter) return;
    const t = this.ctx.currentTime;
    const halted = opts.running && opts.pace < 0.004; // throttle STOP: wheels still, no clacks
    const p = opts.running && !halted ? Math.min(1.35, Math.max(0.18, opts.pace/0.16)) : 0;
    this.ambient.gain.setTargetAtTime(opts.running ? 1 : 0, t, 0.25);
    this.rumble.frequency.setTargetAtTime(40 + p*26, t, 0.25);
    this.rumbleGain.gain.setTargetAtTime(opts.running ? 0.05 + p*0.07 : 0, t, 0.25);
    this.windFilter.frequency.setTargetAtTime(640 + p*1100, t, 0.4);
    this.windGain.gain.setTargetAtTime(opts.running ? 0.015 + p*0.028 : 0, t, 0.35);

    if(opts.running && !halted){
      const interval = Math.max(0.26, 0.58 - p*0.24);
      this.clackAcc += dt;
      if(this.clackAcc >= interval){
        this.clackAcc %= interval;
        this.clack(0.9 + (this.clackPhase++%2)*0.25);
      }
    }else{
      this.clackAcc = 0;
    }

    if(opts.running && opts.walking){
      this.stepAcc += dt;
      if(this.stepAcc >= 0.36){
        this.stepAcc = 0;
        this.play("step");
      }
    }else{
      this.stepAcc = 0;
    }
  }

  play(name:SfxName){
    if(!this.unlocked || !this.ctx || !this.master) return;
    if(name==="step") this.blip({noise:2400, dur:0.045, gain:0.045, q:0.8});
    else if(name==="couple"){
      this.blip({noise:900, dur:0.07, gain:0.16, q:1.4});
      this.tone(180, 0.09, 0.07, "triangle", 0);
      this.tone(420, 0.05, 0.04, "square", 0.02);
    }
    else if(name==="repair"){
      this.tone(210, 0.16, 0.1, "square", 0);
      this.tone(640, 0.12, 0.05, "square", 0.03);
      this.blip({noise:1800, dur:0.1, gain:0.12, q:2.2});
      this.tone(140, 0.2, 0.06, "triangle", 0.06);
    }
    else if(name==="confirm"){
      this.tone(523, 0.12, 0.06, "sine", 0);
      this.tone(784, 0.16, 0.05, "sine", 0.08);
    }
    else if(name==="alert"){
      this.tone(466, 0.18, 0.05, "sine", 0);
      this.tone(698, 0.22, 0.045, "triangle", 0.09);
    }
    else if(name==="power"){
      this.tone(1400, 0.035, 0.05, "square", 0);
      this.blip({noise:3200, dur:0.03, gain:0.05, q:1});
    }
  }

  private clack(gainScale:number){
    this.blip({noise:480, dur:0.045, gain:0.14*gainScale, q:1.6});
    this.tone(96, 0.07, 0.06*gainScale, "sine", 0);
    this.blip({noise:700, dur:0.03, gain:0.07*gainScale, q:2, delay:0.11});
    this.tone(140, 0.04, 0.03*gainScale, "triangle", 0.11);
  }

  private tone(freq:number, dur:number, gain:number, type:OscillatorType, delay:number){
    const ctx = this.ctx!, master = this.master!;
    const t = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t);
    osc.frequency.exponentialRampToValueAtTime(Math.max(40, freq*0.72), t+dur);
    g.gain.setValueAtTime(gain, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t+dur);
    osc.connect(g); g.connect(master);
    osc.start(t); osc.stop(t+dur+0.02);
  }

  private blip(opts:{noise:number; dur:number; gain:number; q:number; delay?:number}){
    if(!this.noise) return;
    const ctx = this.ctx!, master = this.master!;
    const t = ctx.currentTime + (opts.delay||0);
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    const f = ctx.createBiquadFilter();
    f.type = "bandpass";
    f.frequency.value = opts.noise;
    f.Q.value = opts.q;
    const g = ctx.createGain();
    g.gain.setValueAtTime(opts.gain, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t+opts.dur);
    src.connect(f); f.connect(g); g.connect(master);
    src.start(t); src.stop(t+opts.dur+0.02);
  }
}

export const sound = new SoundEngine();
