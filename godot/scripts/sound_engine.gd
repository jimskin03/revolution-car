class_name SoundEngine
extends Node

const SAMPLE_RATE: float = 22050.0

var volume: float = 0.65
var muted: bool = false
var _unlocked: bool = false
var _player: AudioStreamPlayer
var _playback: AudioStreamGeneratorPlayback

# Continuous synth oscillators & filters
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

# Active one-shot voices: {type, t, dur, f0, f1, gain, phase}
var _voices: Array = []


func _ready() -> void:
	_rng.randomize()
	var gs: GameState = get_node_or_null("../GameState") as GameState
	if gs != null:
		volume = clampf(float(gs.read_pref_str(GameData.VOL_KEY, "0.65")), 0.0, 1.0)
		muted = gs.read_pref_bool(GameData.MUTE_KEY, false)

	_player = AudioStreamPlayer.new()
	_player.name = "ProceduralAudio"
	_player.playback_type = AudioServer.PLAYBACK_TYPE_STREAM
	var gen := AudioStreamGenerator.new()
	gen.mix_rate = SAMPLE_RATE
	gen.buffer_length = 0.12
	_player.stream = gen
	_player.volume_db = linear_to_db(maxf(0.0001, 0.0 if muted else volume))
	add_child(_player)


func unlock() -> void:
	if _unlocked:
		return
	_unlocked = true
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
	if _player != null:
		var lin: float = 0.0 if muted else volume
		_player.volume_db = -80.0 if lin <= 0.001 else linear_to_db(lin)


func sync_ambient(dt: float, running: bool, pace: float, walking: bool, sprinting: bool, climbing: bool, weather_id: String, camera_mode: String, turb: float) -> void:
	if not _unlocked:
		return
	if _playback == null and _player != null:
		if not _player.playing:
			_player.play()
		_playback = _player.get_stream_playback() as AudioStreamGeneratorPlayback

	var halted: bool = running and pace < 0.004
	_pace_norm = clampf(pace / 0.16, 0.18, 1.4) if (running and not halted) else 0.0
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
		var interval: float = maxf(0.18, 0.58 - _pace_norm * 0.24 - _turb * 0.16)
		_clack_acc += dt
		if _clack_acc >= interval:
			_clack_acc = fmod(_clack_acc, interval)
			var g: float = (0.095 if (_clack_phase % 2 == 0) else 0.125) * (1.15 if camera_mode == "fulltrain" else 0.9)
			_clack_phase += 1
			_add_noise_voice(0.055, g)
			_add_tone_voice(96.0, 62.0, 0.075, g * 0.65, "sine")
	else:
		_clack_acc = 0.0

	if running and walking and not climbing and camera_mode != "fulltrain":
		var step_int: float = 0.24 if sprinting else 0.36
		_step_acc += dt
		if _step_acc >= step_int:
			_step_acc = 0.0
			_add_noise_voice(0.042, 0.045 * (1.25 if sprinting else 1.0))
	else:
		_step_acc = 0.0

	if running and climbing and camera_mode != "fulltrain":
		_climb_acc += dt
		if _climb_acc >= 0.15:
			_climb_acc = 0.0
			_add_tone_voice(680.0, 420.0, 0.05, 0.045, "tri")
	else:
		_climb_acc = 0.0

	_fill_buffer()


func play(sfx_name: String) -> void:
	if not _unlocked or muted:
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
		"turbulenceSevere":
			_add_tone_voice(54.0, 28.0, 0.95, 0.18, "sine")
			_add_tone_voice(92.0, 46.0, 1.25, 0.09, "saw")
			_add_noise_voice(1.25, 0.17)
			_add_tone_voice(1880.0, 940.0, 0.95, 0.045, "sine")


func _add_tone_voice(f0: float, f1: float, dur: float, gain: float, kind: String) -> void:
	if _voices.size() > 14:
		return
	_voices.append({"type": kind, "t": 0.0, "dur": dur, "f0": f0, "f1": f1, "gain": gain, "phase": 0.0})


func _add_noise_voice(dur: float, gain: float) -> void:
	if _voices.size() > 14:
		return
	_voices.append({"type": "noise", "t": 0.0, "dur": dur, "f0": 0.0, "f1": 0.0, "gain": gain, "phase": 0.0})


func _fill_buffer() -> void:
	if _playback == null:
		return
	var frames_avail: int = _playback.get_frames_available()
	if frames_avail <= 0:
		return
	var inv_sr: float = 1.0 / SAMPLE_RATE
	var rumble_freq: float = 38.0 + _pace_norm * 27.0
	var rumble_gain: float = 0.048 + _pace_norm * 0.072 + _turb * 0.085
	var wind_gain: float = (0.015 + _pace_norm * 0.022 + _turb * 0.03) * _wind_scale
	var wind_alpha: float = clampf(0.08 + _pace_norm * 0.09 + _turb * 0.08, 0.05, 0.35)

	for _i in range(frames_avail):
		_ambient_cur += (_ambient_target - _ambient_cur) * 0.0025
		var sample: float = 0.0

		# Continuous train rumble + filtered wind bed
		if _ambient_cur > 0.002:
			_rumble_phase = fmod(_rumble_phase + rumble_freq * inv_sr, 1.0)
			_sub_phase = fmod(_sub_phase + (rumble_freq * 0.5) * inv_sr, 1.0)
			var r_sig: float = sin(_rumble_phase * TAU) * 0.65 + (absf(_sub_phase * 4.0 - 2.0) - 1.0) * 0.35
			var n: float = _rng.randf() * 2.0 - 1.0
			_wind_lp += (n - _wind_lp) * wind_alpha
			_wind_lp2 += (_wind_lp - _wind_lp2) * (wind_alpha * 0.6)
			var w_sig: float = (_wind_lp - _wind_lp2) * 2.2
			sample += (r_sig * rumble_gain + w_sig * wind_gain) * _ambient_cur

		# One-shot procedural SFX voices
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
				else: # saw
					osc = ph * 2.0 - 1.0
				sample += osc * float(v["gain"]) * env
			v["t"] = vt + inv_sr
			vi -= 1

		sample = clampf(sample, -0.92, 0.92)
		_playback.push_frame(Vector2(sample, sample))
