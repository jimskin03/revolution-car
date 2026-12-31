class_name SoundEngine
extends Node

# Dual-backend procedural audio engine:
# - Web (HTML5/WASM): Native off-main-thread Web Audio API (AudioContext +
#   DynamicsCompressorNode + hardware oscillators + looping filtered noise +
#   setTargetAtTime ramping) via JavaScriptBridge -> ZERO stuttering or underruns.
# - Desktop (native): Batched AudioStreamGenerator with push_buffer() and 0.35s buffer.

const SAMPLE_RATE: float = 16000.0

var volume: float = 0.65
var muted: bool = false
var _unlocked: bool = false
var _is_web: bool = false

# Web Audio bridge throttling
var _web_ready: bool = false
var _web_sync_acc: float = 0.0

# Desktop fallback synth
var _player: AudioStreamPlayer
var _playback: AudioStreamGeneratorPlayback
var _rumble_phase: float = 0.0
var _sub_phase: float = 0.0
var _wind_lp: float = 0.0
var _wind_lp2: float = 0.0
var _rng := RandomNumberGenerator.new()

# Ambient parameters updated from main loop
var _ambient_target: float = 0.0
var _ambient_cur: float = 0.0
var _pace_norm: float = 0.0
var _wind_scale: float = 1.0
var _turb: float = 0.0
var _clack_acc: float = 0.0
var _clack_phase: int = 0
var _step_acc: float = 0.0
var _climb_acc: float = 0.0
var _voices: Array = []


func _ready() -> void:
	_rng.randomize()
	_is_web = OS.has_feature("web")
	var gs: GameState = get_node_or_null("../GameState") as GameState
	if gs != null:
		volume = clampf(float(gs.read_pref_str(GameData.VOL_KEY, "0.65")), 0.0, 1.0)
		muted = gs.read_pref_bool(GameData.MUTE_KEY, false)

	if not _is_web:
		_player = AudioStreamPlayer.new()
		_player.name = "ProceduralAudio"
		_player.playback_type = AudioServer.PLAYBACK_TYPE_STREAM
		var gen := AudioStreamGenerator.new()
		gen.mix_rate = SAMPLE_RATE
		gen.buffer_length = 0.35
		_player.stream = gen
		_player.volume_db = -80.0 if (muted or volume <= 0.001) else linear_to_db(volume)
		add_child(_player)


func _exit_tree() -> void:
	_playback = null
	if _player != null:
		_player.stop()
		_player.stream = null


func _ensure_web_audio() -> void:
	if not _is_web:
		return
	if _web_ready:
		JavaScriptBridge.eval("try{if(window.__meridianAudio){window.__meridianAudio.unlock();}}catch(e){}")
		return
	var gain_init: float = 0.0 if muted else volume
	var js := """
(function(){
  try {
    if (!window.__meridianAudio) {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return false;
      var ctx = new AC();
      var comp = ctx.createDynamicsCompressor();
      comp.threshold.value = -14;
      comp.knee.value = 18;
      comp.ratio.value = 4;
      comp.attack.value = 0.008;
      comp.release.value = 0.14;
      comp.connect(ctx.destination);

      var master = ctx.createGain();
      master.gain.value = """ + str(gain_init) + """;
      master.connect(comp);

      var ambient = ctx.createGain();
      ambient.gain.value = 0.0;
      ambient.connect(master);

      var rumble = ctx.createOscillator();
      rumble.type = 'sine';
      rumble.frequency.value = 42;
      var rumbleSub = ctx.createOscillator();
      rumbleSub.type = 'triangle';
      rumbleSub.frequency.value = 21;
      var low = ctx.createBiquadFilter();
      low.type = 'lowpass';
      low.frequency.value = 165;
      low.Q.value = 0.7;
      var rumbleGain = ctx.createGain();
      rumbleGain.gain.value = 0.0;
      rumble.connect(low);
      rumbleSub.connect(low);
      low.connect(rumbleGain);
      rumbleGain.connect(ambient);
      rumble.start();
      rumbleSub.start();

      var bufLen = Math.floor(ctx.sampleRate * 2.5);
      var noiseBuf = ctx.createBuffer(1, bufLen, ctx.sampleRate);
      var nd = noiseBuf.getChannelData(0);
      var b0 = 0, b1 = 0, b2 = 0;
      for (var i = 0; i < bufLen; i++) {
        var w = Math.random() * 2 - 1;
        b0 = 0.997 * b0 + w * 0.029;
        b1 = 0.985 * b1 + w * 0.032;
        b2 = 0.950 * b2 + w * 0.048;
        nd[i] = Math.max(-1, Math.min(1, (b0 + b1 + b2 + w * 0.18) * 1.4));
      }

      var windSrc = ctx.createBufferSource();
      windSrc.buffer = noiseBuf;
      windSrc.loop = true;
      var windFilter = ctx.createBiquadFilter();
      windFilter.type = 'bandpass';
      windFilter.frequency.value = 420;
      windFilter.Q.value = 0.9;
      var windGain = ctx.createGain();
      windGain.gain.value = 0.0;
      windSrc.connect(windFilter);
      windFilter.connect(windGain);
      windGain.connect(ambient);
      windSrc.start();

      function tone(type, f0, f1, dur, gain) {
        var now = ctx.currentTime;
        var o = ctx.createOscillator();
        var g = ctx.createGain();
        o.type = type;
        o.frequency.setValueAtTime(Math.max(20, f0), now);
        o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), now + dur);
        g.gain.setValueAtTime(0.0001, now);
        g.gain.linearRampToValueAtTime(gain, now + Math.min(0.018, dur * 0.2));
        g.gain.exponentialRampToValueAtTime(0.0001, now + dur);
        o.connect(g);
        g.connect(master);
        o.start(now);
        o.stop(now + dur + 0.04);
      }

      function burst(dur, gain, freq, q) {
        var now = ctx.currentTime;
        var s = ctx.createBufferSource();
        s.buffer = noiseBuf;
        s.loop = true;
        var f = ctx.createBiquadFilter();
        f.type = 'bandpass';
        f.frequency.value = freq || 750;
        f.Q.value = q || 0.85;
        var g = ctx.createGain();
        g.gain.setValueAtTime(0.0001, now);
        g.gain.linearRampToValueAtTime(gain, now + Math.min(0.012, dur * 0.2));
        g.gain.exponentialRampToValueAtTime(0.0001, now + dur);
        s.connect(f);
        f.connect(g);
        g.connect(master);
        s.start(now, Math.random() * 1.5);
        s.stop(now + dur + 0.04);
      }

      window.__meridianAudio = {
        ctx: ctx,
        unlock: function() {
          if (ctx.state === 'suspended') ctx.resume().catch(function(){});
        },
        setGain: function(v) {
          master.gain.setTargetAtTime(Math.max(0, Math.min(1, v)), ctx.currentTime, 0.04);
        },
        sync: function(amb, paceNorm, windScale, turb) {
          var t = ctx.currentTime;
          ambient.gain.setTargetAtTime(amb, t, 0.16);
          var rf = 38 + paceNorm * 27;
          rumble.frequency.setTargetAtTime(rf, t, 0.18);
          rumbleSub.frequency.setTargetAtTime(rf * 0.5, t, 0.18);
          rumbleGain.gain.setTargetAtTime(0.055 + paceNorm * 0.085 + turb * 0.095, t, 0.16);
          windFilter.frequency.setTargetAtTime(280 + paceNorm * 240 + turb * 340, t, 0.18);
          windGain.gain.setTargetAtTime((0.022 + paceNorm * 0.032 + turb * 0.045) * windScale, t, 0.16);
        },
        play: function(name) {
          if (ctx.state === 'suspended') return;
          if (name === 'clackA') { burst(0.052, 0.095, 520, 1.3); tone('sine', 96, 62, 0.075, 0.062); }
          else if (name === 'clackB') { burst(0.056, 0.12, 460, 1.2); tone('sine', 88, 56, 0.082, 0.078); }
          else if (name === 'step') { burst(0.04, 0.048, 340, 1.5); }
          else if (name === 'stepFast') { burst(0.042, 0.062, 410, 1.4); }
          else if (name === 'climb') { tone('triangle', 680, 420, 0.05, 0.045); }
          else if (name === 'horn') { tone('sawtooth', 110, 108, 1.35, 0.095); tone('sawtooth', 138.6, 136, 1.3, 0.065); tone('sine', 55, 54, 1.45, 0.11); }
          else if (name === 'brake') { burst(0.62, 0.13, 1400, 0.9); tone('sine', 1880, 1080, 0.55, 0.032); }
          else if (name === 'throttle') { burst(0.06, 0.10, 820, 1.2); tone('triangle', 145, 340, 0.36, 0.055); }
          else if (name === 'steam') { burst(0.55, 0.14, 1650, 0.6); }
          else if (name === 'repair') { tone('triangle', 210, 140, 0.15, 0.075); burst(0.11, 0.09, 1200, 1.4); }
          else if (name === 'upgrade') { tone('triangle', 392, 587.3, 0.28, 0.075); }
          else if (name === 'confirm') { tone('sine', 523, 784, 0.18, 0.055); }
          else if (name === 'alert') { tone('triangle', 466, 698, 0.22, 0.055); }
          else if (name === 'chapter') { tone('sawtooth', 130.8, 130.8, 1.0, 0.075); tone('triangle', 196, 196, 1.1, 0.06); tone('sine', 523.25, 659.25, 0.9, 0.04); }
          else if (name === 'decree') { burst(0.08, 0.12, 420, 1.0); tone('triangle', 110, 82, 0.25, 0.085); }
          else if (name === 'power' || name === 'camera' || name === 'drawer') { tone('triangle', 880, 520, 0.04, 0.04); }
          else if (name === 'brownout') { tone('sawtooth', 125, 52, 0.52, 0.08); }
          else if (name === 'talk') { tone('sine', 340 + Math.random() * 180, 440, 0.12, 0.05); }
          else if (name === 'couple' || name === 'doorOpen' || name === 'doorClose') { burst(0.10, 0.085, 540, 1.1); tone('triangle', 170, 105, 0.09, 0.045); }
          else if (name === 'biome') { tone('sine', 293.66, 440, 0.45, 0.048); }
          else if (name === 'deny') { tone('sawtooth', 190, 120, 0.16, 0.068); }
          else if (name === 'turbulenceMild') { tone('triangle', 68, 38, 0.55, 0.11); burst(0.32, 0.12, 320, 0.8); }
          else if (name === 'bulkheadSlam') { tone('triangle', 120, 48, 0.32, 0.16); burst(0.16, 0.16, 900, 1.6); burst(0.55, 0.09, 2600, 0.5); tone('sine', 62, 40, 0.36, 0.12); }
          else if (name === 'bulkheadOpen') { burst(0.45, 0.10, 2400, 0.5); tone('triangle', 150, 90, 0.22, 0.09); burst(0.12, 0.12, 700, 1.4); }
          else if (name === 'ventRoar') { burst(1.25, 0.22, 1900, 0.45); tone('sawtooth', 70, 42, 0.9, 0.06); }
          else if (name === 'radiatorHiss') { burst(0.9, 0.12, 3200, 0.4); tone('sine', 220, 180, 0.5, 0.03); }
          else if (name === 'cratePickup') { burst(0.14, 0.10, 900, 1.2); tone('triangle', 330, 494, 0.14, 0.055); }
          else if (name === 'crateDeliver') { tone('sine', 659.25, 659.25, 0.16, 0.055); tone('sine', 987.77, 1318.5, 0.30, 0.045); burst(0.10, 0.08, 2400, 1.0); }
          else if (name === 'triageSwitch') { tone('triangle', 740, 740, 0.05, 0.045); tone('sine', 1108.7, 1108.7, 0.09, 0.035); }
          else if (name === 'weldHit') { burst(0.18, 0.16, 4200, 1.2); tone('triangle', 1400, 700, 0.08, 0.05); }
          else if (name === 'weldMiss') { burst(0.10, 0.08, 1800, 1.5); tone('sawtooth', 240, 150, 0.12, 0.04); }
          else if (name === 'weldDone') { burst(0.22, 0.16, 3800, 1.2); tone('triangle', 210, 140, 0.15, 0.08); tone('sine', 523, 784, 0.22, 0.05); }
          else if (name === 'turbulenceSevere') { tone('sine', 54, 28, 0.95, 0.16); tone('sawtooth', 92, 46, 1.25, 0.08); burst(1.25, 0.15, 290, 0.7); tone('sine', 1880, 940, 0.95, 0.036); }
          else if (name === 'forge') { tone('triangle', 980, 660, 0.18, 0.085); tone('sine', 1560, 1180, 0.24, 0.05); tone('triangle', 180, 95, 0.14, 0.09); burst(0.14, 0.11, 2600, 1.3); }
          else if (name === 'bubble') { tone('sine', 360, 580, 0.11, 0.055); tone('sine', 510, 820, 0.14, 0.048); burst(0.22, 0.075, 920, 1.6); }
          else if (name === 'gramophone') { tone('triangle', 440, 437, 0.65, 0.052); tone('sine', 554.37, 551, 0.62, 0.045); tone('sine', 659.25, 655, 0.68, 0.042); burst(0.12, 0.032, 3200, 1.1); }
          else if (name === 'chalk') { burst(0.085, 0.085, 2900, 1.4); burst(0.05, 0.06, 1650, 1.2); tone('triangle', 640, 480, 0.045, 0.035); }
          else if (name === 'scanner') { tone('sine', 880, 1320, 0.12, 0.052); tone('triangle', 1320, 1760, 0.16, 0.04); burst(0.04, 0.04, 3400, 1.8); }
          else if (name === 'valve') { tone('triangle', 680, 490, 0.16, 0.052); tone('triangle', 145, 92, 0.14, 0.07); burst(0.28, 0.10, 2200, 0.8); }
          else if (name === 'brazier') { burst(0.32, 0.11, 620, 0.85); burst(0.10, 0.08, 2800, 1.5); tone('triangle', 240, 130, 0.18, 0.055); }
          else if (name === 'page') { burst(0.11, 0.078, 2400, 1.1); tone('triangle', 250, 165, 0.07, 0.032); }
          else { tone('sine', 523, 660, 0.12, 0.045); }
        }
      };
    }
    window.__meridianAudio.unlock();
    return true;
  } catch (e) {
    return false;
  }
})();
"""
	JavaScriptBridge.eval(js)
	_web_ready = true


func unlock() -> void:
	_unlocked = true
	if _is_web:
		_ensure_web_audio()
		return
	if _player != null and not _player.playing:
		_player.play()
		_playback = _player.get_stream_playback() as AudioStreamGeneratorPlayback


func set_volume(v: float) -> void:
	volume = clampf(v, 0.0, 1.0)
	_apply_gain()
	var gs: GameState = get_node_or_null("../GameState") as GameState
	if gs != null:
		gs.write_pref_str(GameData.VOL_KEY, str(volume))


func set_muted(m: bool) -> void:
	muted = m
	_apply_gain()
	var gs: GameState = get_node_or_null("../GameState") as GameState
	if gs != null:
		gs.write_pref_bool(GameData.MUTE_KEY, muted)


func _apply_gain() -> void:
	var lin: float = 0.0 if muted else volume
	if _is_web:
		if _web_ready:
			JavaScriptBridge.eval("try{if(window.__meridianAudio){window.__meridianAudio.setGain(%f);}}catch(e){}" % lin)
		return
	if _player != null:
		_player.volume_db = -80.0 if lin <= 0.001 else linear_to_db(lin)


func sync_ambient(dt: float, running: bool, pace: float, walking: bool, sprinting: bool, climbing: bool, weather_id: String, camera_mode: String, turb: float, visual_mps: float = -1.0) -> void:
	if not _unlocked:
		return

	var halted: bool = running and pace < 0.004
	_pace_norm = clampf(pace / 0.16, 0.18, 1.4) if (running and not halted) else 0.0
	# Speed feel from visual scroll speed: FAST pushes wind rush / rail rumble well past 1x
	var feel: float = GameState.speed_feel(visual_mps) if (visual_mps >= 0.0 and running and not halted) else 0.0
	if visual_mps >= 0.0 and running and not halted:
		_pace_norm = maxf(_pace_norm, 0.18) + feel * feel * 1.3
	_ambient_target = 1.0 if running else 0.0
	_turb = clampf(turb, 0.0, 1.0)

	var cam_mult: float = 1.85 if camera_mode == "fulltrain" else (1.35 if camera_mode == "exterior" else 0.65)
	var w_mult: float = 1.0
	match weather_id:
		"whiteout": w_mult = 2.05
		"duststorm": w_mult = 1.85
		"icestorm": w_mult = 1.65
		"coldsnap": w_mult = 1.35
		"aurora_storm": w_mult = 1.15
		"clear": w_mult = 0.52
	_wind_scale = w_mult * cam_mult

	if running and not halted:
		var interval: float = maxf(0.20, 0.58 - _pace_norm * 0.24 - _turb * 0.14)
		if visual_mps >= 0.0:
			# Rail-clack cadence follows visual speed: ~0.40 s at 1x, ~0.09 s at FAST
			interval = lerpf(0.62, 0.09, GameState.speed_feel(visual_mps))
			interval = maxf(0.08, interval - _turb * 0.03)
		_clack_acc += dt
		if _clack_acc >= interval:
			_clack_acc = fmod(_clack_acc, interval)
			if _is_web:
				play("clackA" if (_clack_phase % 2 == 0) else "clackB")
			else:
				var g: float = (0.095 if (_clack_phase % 2 == 0) else 0.125) * (1.15 if camera_mode == "fulltrain" else 0.9)
				_add_noise_voice(0.055, g)
				_add_tone_voice(96.0, 62.0, 0.075, g * 0.65, "sine")
			_clack_phase += 1
	else:
		_clack_acc = 0.0

	if running and walking and not climbing and camera_mode != "fulltrain":
		var step_int: float = 0.24 if sprinting else 0.36
		_step_acc += dt
		if _step_acc >= step_int:
			_step_acc = 0.0
			if _is_web:
				play("stepFast" if sprinting else "step")
			else:
				_add_noise_voice(0.042, 0.045 * (1.25 if sprinting else 1.0))
	else:
		_step_acc = 0.0

	if running and climbing and camera_mode != "fulltrain":
		_climb_acc += dt
		if _climb_acc >= 0.15:
			_climb_acc = 0.0
			if _is_web:
				play("climb")
			else:
				_add_tone_voice(680.0, 420.0, 0.05, 0.045, "tri")
	else:
		_climb_acc = 0.0

	if _is_web:
		if _web_ready:
			_web_sync_acc += dt
			if _web_sync_acc >= 0.10:
				_web_sync_acc = 0.0
				JavaScriptBridge.eval("try{if(window.__meridianAudio){window.__meridianAudio.sync(%f,%f,%f,%f);}}catch(e){}" % [_ambient_target, _pace_norm, _wind_scale, _turb])
		return

	if _playback == null and _player != null:
		if not _player.playing:
			_player.play()
		_playback = _player.get_stream_playback() as AudioStreamGeneratorPlayback
	_fill_buffer()


func play(sfx_name: String) -> void:
	if not _unlocked or muted:
		return
	if _is_web:
		if _web_ready:
			var safe_name: String = sfx_name.replace("'", "").replace("\\", "")
			JavaScriptBridge.eval("try{if(window.__meridianAudio){window.__meridianAudio.play('%s');}}catch(e){}" % safe_name)
		return
	match sfx_name:
		"horn":
			_add_tone_voice(110.0, 108.0, 1.35, 0.11, "saw")
			_add_tone_voice(138.6, 136.0, 1.30, 0.08, "saw")
			_add_tone_voice(55.0, 54.0, 1.45, 0.10, "sine")
		"brake":
			_add_noise_voice(0.62, 0.14)
			_add_tone_voice(1880.0, 1080.0, 0.55, 0.04, "sine")
		"throttle":
			_add_noise_voice(0.06, 0.11)
			_add_tone_voice(145.0, 340.0, 0.36, 0.06, "tri")
		"steam":
			_add_noise_voice(0.55, 0.15)
		"repair":
			_add_tone_voice(210.0, 140.0, 0.15, 0.08, "tri")
			_add_noise_voice(0.11, 0.10)
		"upgrade":
			_add_tone_voice(392.0, 587.3, 0.28, 0.08, "tri")
		"confirm":
			_add_tone_voice(523.0, 784.0, 0.18, 0.06, "sine")
		"alert":
			_add_tone_voice(466.0, 698.0, 0.22, 0.06, "tri")
		"chapter":
			_add_tone_voice(130.8, 130.8, 1.0, 0.09, "saw")
			_add_tone_voice(196.0, 196.0, 1.1, 0.07, "tri")
			_add_tone_voice(523.25, 659.25, 0.9, 0.045, "sine")
		"decree":
			_add_noise_voice(0.08, 0.14)
			_add_tone_voice(110.0, 82.0, 0.25, 0.09, "tri")
		"power", "camera", "drawer":
			_add_tone_voice(880.0, 520.0, 0.04, 0.045, "tri")
		"brownout":
			_add_tone_voice(125.0, 52.0, 0.52, 0.09, "saw")
		"talk":
			_add_tone_voice(340.0 + _rng.randf() * 180.0, 440.0, 0.12, 0.055, "sine")
		"couple", "doorOpen", "doorClose":
			_add_noise_voice(0.10, 0.09)
			_add_tone_voice(170.0, 105.0, 0.09, 0.05, "tri")
		"biome":
			_add_tone_voice(293.66, 440.0, 0.45, 0.05, "sine")
		"deny":
			_add_tone_voice(190.0, 120.0, 0.16, 0.075, "saw")
		"turbulenceMild":
			_add_tone_voice(68.0, 38.0, 0.55, 0.12, "tri")
			_add_noise_voice(0.32, 0.13)
		"bulkheadSlam":
			_add_tone_voice(120.0, 48.0, 0.32, 0.16, "tri")
			_add_noise_voice(0.16, 0.16)
			_add_tone_voice(62.0, 40.0, 0.36, 0.12, "sine")
		"bulkheadOpen":
			_add_noise_voice(0.45, 0.10)
			_add_tone_voice(150.0, 90.0, 0.22, 0.09, "tri")
		"ventRoar":
			_add_noise_voice(1.25, 0.22)
			_add_tone_voice(70.0, 42.0, 0.9, 0.06, "saw")
		"radiatorHiss":
			_add_noise_voice(0.9, 0.12)
		"cratePickup":
			_add_noise_voice(0.14, 0.10)
			_add_tone_voice(330.0, 494.0, 0.14, 0.06, "tri")
		"crateDeliver":
			_add_tone_voice(659.25, 659.25, 0.16, 0.06, "sine")
			_add_tone_voice(987.77, 1318.5, 0.30, 0.05, "sine")
			_add_noise_voice(0.10, 0.08)
		"triageSwitch":
			_add_tone_voice(740.0, 740.0, 0.05, 0.05, "tri")
			_add_tone_voice(1108.7, 1108.7, 0.09, 0.04, "sine")
		"weldHit":
			_add_noise_voice(0.18, 0.16)
			_add_tone_voice(1400.0, 700.0, 0.08, 0.05, "tri")
		"weldMiss":
			_add_noise_voice(0.10, 0.08)
			_add_tone_voice(240.0, 150.0, 0.12, 0.04, "saw")
		"weldDone":
			_add_noise_voice(0.22, 0.16)
			_add_tone_voice(523.0, 784.0, 0.22, 0.05, "sine")
		"turbulenceSevere":
			_add_tone_voice(54.0, 28.0, 0.95, 0.18, "sine")
			_add_tone_voice(92.0, 46.0, 1.25, 0.09, "saw")
			_add_noise_voice(1.25, 0.17)
			_add_tone_voice(1880.0, 940.0, 0.95, 0.045, "sine")
		"forge":
			_add_tone_voice(980.0, 660.0, 0.18, 0.085, "tri")
			_add_tone_voice(1560.0, 1180.0, 0.24, 0.05, "sine")
			_add_tone_voice(180.0, 95.0, 0.14, 0.09, "tri")
			_add_noise_voice(0.14, 0.10)
		"bubble":
			_add_tone_voice(360.0, 580.0, 0.11, 0.06, "sine")
			_add_tone_voice(510.0, 820.0, 0.14, 0.05, "sine")
			_add_noise_voice(0.20, 0.06)
		"gramophone":
			_add_tone_voice(440.0, 437.0, 0.65, 0.055, "tri")
			_add_tone_voice(554.37, 551.0, 0.62, 0.048, "sine")
			_add_tone_voice(659.25, 655.0, 0.68, 0.045, "sine")
			_add_noise_voice(0.10, 0.03)
		"chalk":
			_add_noise_voice(0.085, 0.085)
			_add_tone_voice(640.0, 480.0, 0.045, 0.038, "tri")
		"scanner":
			_add_tone_voice(880.0, 1320.0, 0.12, 0.055, "sine")
			_add_tone_voice(1320.0, 1760.0, 0.16, 0.042, "tri")
			_add_noise_voice(0.04, 0.035)
		"valve":
			_add_tone_voice(680.0, 490.0, 0.16, 0.055, "tri")
			_add_tone_voice(145.0, 92.0, 0.14, 0.072, "tri")
			_add_noise_voice(0.26, 0.095)
		"brazier":
			_add_noise_voice(0.30, 0.105)
			_add_tone_voice(240.0, 130.0, 0.18, 0.058, "tri")
		"page":
			_add_noise_voice(0.11, 0.078)
			_add_tone_voice(250.0, 165.0, 0.07, 0.035, "tri")
		_:
			_add_tone_voice(523.0, 660.0, 0.12, 0.045, "sine")


func _add_tone_voice(f0: float, f1: float, dur: float, gain: float, kind: String) -> void:
	if _voices.size() > 20:
		return
	_voices.append({"type": kind, "t": 0.0, "dur": dur, "f0": f0, "f1": f1, "gain": gain, "phase": 0.0})


func _add_noise_voice(dur: float, gain: float) -> void:
	if _voices.size() > 20:
		return
	_voices.append({"type": "noise", "t": 0.0, "dur": dur, "f0": 0.0, "f1": 0.0, "gain": gain, "phase": 0.0})


func _fill_buffer() -> void:
	if _playback == null:
		return
	var frames_avail: int = _playback.get_frames_available()
	if frames_avail <= 0:
		return
	var buf := PackedVector2Array()
	buf.resize(frames_avail)
	var inv_sr: float = 1.0 / SAMPLE_RATE
	var rumble_freq: float = 38.0 + _pace_norm * 27.0
	var rumble_gain: float = 0.048 + _pace_norm * 0.072 + _turb * 0.085
	var wind_gain: float = (0.015 + _pace_norm * 0.022 + _turb * 0.03) * _wind_scale
	var wind_alpha: float = clampf(0.08 + _pace_norm * 0.09 + _turb * 0.08, 0.05, 0.35)

	for i in range(frames_avail):
		_ambient_cur += (_ambient_target - _ambient_cur) * 0.0025
		var sample: float = 0.0

		if _ambient_cur > 0.002:
			_rumble_phase = fmod(_rumble_phase + rumble_freq * inv_sr, 1.0)
			_sub_phase = fmod(_sub_phase + (rumble_freq * 0.5) * inv_sr, 1.0)
			var r_sig: float = sin(_rumble_phase * TAU) * 0.65 + (absf(_sub_phase * 4.0 - 2.0) - 1.0) * 0.35
			var n: float = _rng.randf() * 2.0 - 1.0
			_wind_lp += (n - _wind_lp) * wind_alpha
			_wind_lp2 += (_wind_lp - _wind_lp2) * (wind_alpha * 0.6)
			var w_sig: float = (_wind_lp - _wind_lp2) * 2.2
			sample += (r_sig * rumble_gain + w_sig * wind_gain) * _ambient_cur

		var vi: int = _voices.size() - 1
		while vi >= 0:
			var v: Dictionary = _voices[vi]
			var vt: float = float(v["t"])
			var vdur: float = float(v["dur"])
			if vt >= vdur:
				_voices.remove_at(vi)
				vi -= 1
				continue
			var u: float = vt / vdur
			var env: float = (1.0 - u) * minf(1.0, vt * 45.0)
			var vtype: String = String(v["type"])
			if vtype == "noise":
				sample += (_rng.randf() * 2.0 - 1.0) * float(v["gain"]) * env
			else:
				var freq: float = lerpf(float(v["f0"]), float(v["f1"]), u)
				var ph: float = fmod(float(v["phase"]) + freq * inv_sr, 1.0)
				v["phase"] = ph
				var osc: float = 0.0
				if vtype == "sine":
					osc = sin(ph * TAU)
				elif vtype == "tri":
					osc = absf(ph * 4.0 - 2.0) - 1.0
				else:
					osc = ph * 2.0 - 1.0
				sample += osc * float(v["gain"]) * env
			v["t"] = vt + inv_sr

		var clamped: float = clampf(sample, -0.95, 0.95)
		buf[i] = Vector2(clamped, clamped)

	_playback.push_buffer(buf)
