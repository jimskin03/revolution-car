class_name MeridianMainController
extends Node3D

var _gs: GameState
var _sound: SoundEngine
var _track: TrackSpline
var _world: MeridianWorldGenerator
var _weather: MeridianWeatherSystem
var _train: TrainManager
var _npcs: NpcManager
var _player: MeridianPlayerController
var _ui: MeridianWorldUI
var _mobile: MobileTouchControls

# Hold-to-interact state (keyboard E, on-screen E, floating prompt)
var _hold_sources: Dictionary = {}
var _hold_time: float = 0.0
var _hold_need: float = 1.0
var _hold_lockout: bool = false


func _ready() -> void:
	_gs = get_node("GameState") as GameState
	_sound = get_node("SoundEngine") as SoundEngine
	_world = get_node("WorldGenerator") as MeridianWorldGenerator
	_weather = get_node("WeatherSystem") as MeridianWeatherSystem
	_train = get_node("TrainManager") as TrainManager
	_npcs = get_node("NpcManager") as NpcManager
	_player = get_node("PlayerController") as MeridianPlayerController
	_ui = get_node("WorldUI") as MeridianWorldUI
	_mobile = get_node("WorldUI/MobileControls") as MobileTouchControls

	_track = TrackSpline.new()
	_ui.setup(_gs, _player, _track, _sound)

	# Wire signals
	_gs.sfx_requested.connect(func(s: String): _sound.play(s))
	_ui.start_requested.connect(func(): _sound.unlock(); _gs.start_game(); _player.set_camera_mode("follow"))
	_ui.restart_requested.connect(func(): _sound.unlock(); _gs.restart_game(); _player.set_camera_mode("follow"))
	_ui.sandbox_toggled.connect(func(): _sound.unlock(); _gs.toggle_sandbox())
	_ui.catastrophe_toggled.connect(func(): _sound.unlock(); _gs.toggle_catastrophes())
	_ui.throttle_selected.connect(func(v: float): _sound.unlock(); _gs.set_throttle(v))
	_ui.camera_cycle_requested.connect(func(): _sound.unlock(); _sound.play("camera"); _player.cycle_camera_mode(); _ui.refresh_hud())
	_ui.zoom_requested.connect(func(dir: float): _sound.unlock(); _sound.play("camera"); _player.zoom_by(dir))
	_ui.biome_cycle_requested.connect(func(): _sound.unlock(); _gs.cycle_biome())
	_ui.track_cycle_requested.connect(func(): _sound.unlock(); _cycle_track())
	_ui.carriage_clicked.connect(func(idx: int): _sound.unlock(); _player.jump_to_carriage(_gs, idx))
	_ui.interact_clicked.connect(func(): _sound.unlock())
	_ui.interact_hold_changed.connect(func(p: bool): _sound.unlock(); _set_hold_source("prompt", p))
	_ui.repair_strike_requested.connect(func(): _sound.unlock(); if _gs.repair_active: _gs.repair_strike())
	_ui.repair_cancel_requested.connect(func(): _gs.cancel_repair())
	_ui.climb_clicked.connect(func(): _sound.unlock(); _player.try_climb(_gs, 1 if _gs.floor_idx == 0 else 0))
	_ui.pause_toggled.connect(func(): _gs.paused = not _gs.paused; _ui.refresh_hud())
	_ui.mute_toggled.connect(func(): _sound.unlock(); _sound.set_muted(not _sound.muted); _ui.refresh_hud())
	_ui.volume_changed.connect(func(v: float): _sound.unlock(); _sound.set_muted(false); _sound.set_volume(v))

	_mobile.move_key_changed.connect(func(k: String, p: bool): _player.set_touch_key(k, p))
	_mobile.climb_requested.connect(func(): _sound.unlock(); _player.try_climb(_gs, 1 if _gs.floor_idx == 0 else 0))
	_mobile.interact_hold_changed.connect(func(p: bool): _sound.unlock(); _set_hold_source("touch", p))
	_mobile.look_dragged.connect(func(rel: Vector2): _player.apply_look_drag(rel))


func _cycle_track() -> void:
	var nxt: Dictionary = _track.cycle_sector()
	_sound.play("biome")
	_gs.say("%s %s — %s" % [nxt["icon"], nxt["label"], nxt["tagline"]])
	_ui.refresh_hud()


func _find_near_npc() -> Dictionary:
	var best: Dictionary = {}
	var best_d: float = 2.8
	for n in _gs.npcs:
		if int(n["floor"]) != _gs.floor_idx:
			continue
		var d: float = Vector2(float(n["x"]) - _gs.player_x, float(n["z"]) - _gs.player_z).length()
		if d < best_d:
			best_d = d
			best = n
	return best


func _find_near_log() -> Dictionary:
	var best: Dictionary = {}
	var best_d: float = 2.6
	var cur_ci: int = _gs.get_player_car_idx()
	var cur_car_id: String = String(_gs.carriages[cur_ci]["id"])
	for entry in GameData.ENGINEERING_LOGS:
		if String(entry["car"]) != cur_car_id or int(entry["floor"]) != _gs.floor_idx:
			continue
		var tx: float = float(cur_ci) * GameData.CAR_LEN + float(entry["local_x"])
		var tz: float = float(entry["local_z"]) + 0.65
		var d: float = Vector2(tx - _gs.player_x, tz - _gs.player_z).length()
		if d < best_d:
			best_d = d
			best = entry
	return best


func _is_near_rear_door() -> bool:
	return _gs.started and _gs.player_x > -2.35 and _gs.player_x < 2.30 and absf(_gs.player_z) < 1.65


func _rear_door_has_priority(nn: Dictionary) -> bool:
	if not _is_near_rear_door():
		return false
	if nn.is_empty():
		return true
	var npc_d: float = Vector2(float(nn["x"]) - _gs.player_x, float(nn["z"]) - _gs.player_z).length()
	return _gs.player_x < 1.55 or absf(_gs.player_x) <= npc_d


func _find_near_loco_control() -> String:
	# Physical reactor controls in 10 · Loco (lower deck)
	if not _gs.started or _gs.floor_idx != 0:
		return ""
	var loco_i: int = _gs.find_car_idx("loco")
	var base_x: float = float(loco_i) * GameData.CAR_LEN
	var best: String = ""
	var best_d: float = 2.3
	for entry in GameData.LOCO_INTERACTABLES:
		var oid: String = String(entry["id"])
		if oid != "reactor_overdrive" and oid != "coolant_valve":
			continue
		if int(entry["floor"]) != _gs.floor_idx:
			continue
		var d: float = Vector2(base_x + float(entry["stand_x"]) - _gs.player_x, float(entry["stand_z"]) - _gs.player_z).length()
		if d < best_d:
			best_d = d
			best = oid
	return best


func _medical_prop_choice(nn: Dictionary) -> String:
	# Physical medical props (Agri herb table, Medical triage board / supply locker) win over
	# talking only when the Commander is closer to the prop than to the NPC.
	var mp: String = _gs.nearest_medical_prop(2.2)
	if mp == "":
		return ""
	if nn.is_empty():
		return mp
	var pp: Vector2 = _gs.medical_prop_pos(mp)
	var pd: float = Vector2(pp.x - _gs.player_x, pp.y - _gs.player_z).length()
	var nd: float = Vector2(float(nn["x"]) - _gs.player_x, float(nn["z"]) - _gs.player_z).length()
	return mp if pd <= nd + 0.3 else ""


func _do_interact() -> void:
	if not _gs.started or _gs.over_reason != "" or _gs.dialogue_npc_id != "" or _gs.active_log_id != "":
		return
	var nn: Dictionary = _find_near_npc()
	if not _rear_door_has_priority(nn):
		var hz: Dictionary = _gs.nearest_hazard(2.3)
		if not hz.is_empty() and _hazard_beats_npc(hz, nn):
			_gs.start_repair(int(hz["id"]))
			return
		var loco_ctl: String = _find_near_loco_control()
		if loco_ctl == "reactor_overdrive":
			_gs.toggle_overdrive()
			return
		elif loco_ctl == "coolant_valve":
			return # vent is hold-to-spin
		var bj: int = _gs.nearest_bulkhead(2.2)
		if bj >= 0 and nn.is_empty():
			return # bulkhead is hold-to-crank
		if nn.is_empty() and _gs.nearest_radiator(2.0) >= 0:
			return # radiator is hold-to-purge
		var mp_i: String = _medical_prop_choice(nn)
		if mp_i != "":
			_gs.interact_medical_prop(mp_i)
			return
	if _rear_door_has_priority(nn):
		_gs.toggle_rear_door(_gs.floor_idx)
		return
	if not nn.is_empty():
		_ui.open_dialogue(String(nn["id"]))
		return
	var nl: Dictionary = _find_near_log()
	if not nl.is_empty():
		_ui.open_engineering_log(String(nl["id"]))
		return
	_gs.run_carriage_action(_gs.get_player_car_idx())



func _hazard_beats_npc(hz: Dictionary, nn: Dictionary) -> bool:
	# A hazard right next to the Commander takes priority over talking, unless the NPC is clearly closer
	if nn.is_empty():
		return true
	var hp: Vector2 = _gs.hazard_world_pos(hz)
	var hd: float = Vector2(hp.x - _gs.player_x, hp.y - _gs.player_z).length()
	var nd: float = Vector2(float(nn["x"]) - _gs.player_x, float(nn["z"]) - _gs.player_z).length()
	return hd <= nd + 0.6


func _hold_target() -> Dictionary:
	# Returns {"kind": ..., "target": int, "need": float} for the hold interaction under the prompt
	if not _gs.started or _gs.over_reason != "" or _gs.dialogue_npc_id != "" or _gs.active_log_id != "" or _gs.repair_active:
		return {}
	var nn: Dictionary = _find_near_npc()
	if _rear_door_has_priority(nn):
		return {}
	var loco_ctl: String = _find_near_loco_control()
	if loco_ctl == "coolant_valve":
		return {"kind": "vent", "target": 0, "need": 1.2}
	if loco_ctl == "reactor_overdrive":
		return {}
	var hz: Dictionary = _gs.nearest_hazard(2.3)
	if not hz.is_empty() and nn.is_empty():
		return {}
	var bj: int = _gs.nearest_bulkhead(2.2)
	if bj >= 0 and nn.is_empty():
		return {"kind": "bulkhead", "target": bj, "need": 1.0}
	if nn.is_empty():
		var ri: int = _gs.nearest_radiator(2.0)
		if ri >= 0:
			return {"kind": "radiator", "target": ri, "need": 1.0}
	return {}


func _any_hold_source() -> bool:
	for k in _hold_sources.keys():
		if bool(_hold_sources[k]):
			return true
	return false


func _set_hold_source(src: String, pressed: bool) -> void:
	var was: bool = _any_hold_source()
	_hold_sources[src] = pressed
	var now: bool = _any_hold_source()
	if pressed and not was:
		if _gs.repair_active:
			if src != "key":
				_gs.repair_strike()
			return
		var ht: Dictionary = _hold_target()
		if ht.is_empty():
			_do_interact()
			_hold_lockout = true
			return
		_hold_lockout = false
		_hold_time = 0.0
		_gs.hold_kind = String(ht["kind"])
		_gs.hold_target = int(ht["target"])
		_gs.hold_progress = 0.0
		_hold_need = float(ht["need"])
		if _gs.hold_kind == "vent" and (_gs.vent_cd > 0.0 or _gs.core_stress <= 0.5):
			_gs.vent_reactor() # emits the deny message
			_gs.hold_kind = ""
			_hold_lockout = true
	elif not pressed and was == false:
		pass
	if not now:
		_hold_lockout = false
		if _gs.hold_kind != "":
			_gs.hold_kind = ""
			_gs.hold_progress = 0.0
			_hold_time = 0.0


func _update_hold(dt: float) -> void:
	if _gs.hold_kind == "":
		return
	if not _any_hold_source():
		_gs.hold_kind = ""
		_gs.hold_progress = 0.0
		return
	var ht: Dictionary = _hold_target()
	if ht.is_empty() or String(ht["kind"]) != _gs.hold_kind or int(ht["target"]) != _gs.hold_target:
		_gs.hold_kind = ""
		_gs.hold_progress = 0.0
		return
	_hold_time += dt
	_gs.hold_progress = clampf(_hold_time / _hold_need, 0.0, 1.0)
	if _hold_time >= _hold_need:
		var kind: String = _gs.hold_kind
		var tgt: int = _gs.hold_target
		_gs.hold_kind = ""
		_gs.hold_progress = 0.0
		_hold_time = 0.0
		# Require release before another hold starts
		for k in _hold_sources.keys():
			_hold_sources[k] = false
		match kind:
			"bulkhead": _gs.toggle_bulkhead(tgt)
			"vent": _gs.vent_reactor()
			"radiator": _gs.purge_radiator(tgt)


func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and not _gs.active_event.is_empty():
		var kc_ev: int = (event as InputEventKey).physical_keycode
		if kc_ev == KEY_1:
			_sound.unlock(); _gs.apply_event_choice(0); get_viewport().set_input_as_handled()
		elif kc_ev == KEY_2:
			_sound.unlock(); _gs.apply_event_choice(1); get_viewport().set_input_as_handled()
		elif kc_ev == KEY_3:
			_sound.unlock(); _gs.apply_event_choice(2); get_viewport().set_input_as_handled()
		elif kc_ev == KEY_4:
			_sound.unlock(); _gs.apply_event_choice(3); get_viewport().set_input_as_handled()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and not event.pressed and (event as InputEventKey).keycode == KEY_E:
		_set_hold_source("key", false)
	if event is InputEventKey and event.pressed and not event.echo:
		_sound.unlock()
		var kc: int = (event as InputEventKey).keycode
		if kc == KEY_ESCAPE and (_gs.dialogue_npc_id != "" or _gs.active_log_id != ""):
			_ui.close_modals()
			get_viewport().set_input_as_handled()
			return
		if kc == KEY_TAB:
			_ui.toggle_drawer("car")
			get_viewport().set_input_as_handled()
			return
		elif kc == KEY_P:
			_ui.toggle_drawer("passengers")
			get_viewport().set_input_as_handled()
			return
		elif kc == KEY_B:
			_gs.cycle_biome()
			return
		elif kc == KEY_T:
			_cycle_track()
			return
		elif kc == KEY_V:
			_sound.play("camera")
			_player.cycle_camera_mode()
			_ui.refresh_hud()
			return
		elif kc == KEY_E:
			if _gs.repair_active:
				_gs.repair_strike()
			else:
				_set_hold_source("key", true)
			return
		elif kc == KEY_SPACE:
			if _gs.repair_active:
				_gs.repair_strike()
				get_viewport().set_input_as_handled()
				return
			_player.try_climb(_gs, 1 if _gs.floor_idx == 0 else 0)
			return
		elif kc == KEY_ESCAPE and _gs.repair_active:
			_gs.cancel_repair()
			return
		elif kc == KEY_EQUAL or kc == KEY_PLUS:
			_player.zoom_by(-1.0)
			return
		elif kc == KEY_MINUS:
			_player.zoom_by(1.0)
			return
		elif not _gs.active_event.is_empty():
			if kc == KEY_1: _gs.apply_event_choice(0)
			elif kc == KEY_2: _gs.apply_event_choice(1)
			elif kc == KEY_3: _gs.apply_event_choice(2)
			elif kc == KEY_4: _gs.apply_event_choice(3)

	if event is InputEventMouseButton and event.pressed:
		_sound.unlock()
	if _gs.started and _gs.dialogue_npc_id == "" and _gs.active_log_id == "":
		_player.handle_unhandled_input(event)


func _process(delta: float) -> void:
	var dt: float = minf(delta, 0.05)
	_update_hold(dt)
	var t: float = float(Time.get_ticks_msec()) / 1000.0

	_gs.current_sector_label = String(_track.get_track_hud()["label"])
	_gs.tick(dt)

	var scroll_m: float = _gs.visual_scroll_m + (0.0 if _gs.started else t * 4.2)
	_track.update(scroll_m)

	_player.update_movement_and_camera(_gs, _track, dt, t)
	var cam_pos: Vector3 = _player.camera.global_position

	_npcs.update_characters(_gs, _track, dt, t, _player.camera_mode)
	_train.update_train(_gs, _track, t, cam_pos, _npcs.get_hero_lantern_world_pos(), _player.camera_mode)
	_weather.update_weather(_gs, _track, dt, t, cam_pos, _player.camera_mode)
	_world.update_world(_gs, _track, t, _player.camera_mode, _weather.get_fog_color(), _weather.get_fog_density())

	var running_now: bool = _gs.started and not _gs.paused and _gs.over_reason == "" and _gs.dialogue_npc_id == "" and _gs.active_log_id == ""
	_sound.sync_ambient(dt, running_now, _gs.pace, _gs.walking, _gs.sprinting, _gs.climb_active, _gs.weather_id, _player.camera_mode, _gs.turb_intensity if running_now else 0.0, _gs.visual_speed_mps)

	_mobile.visible = _gs.started and _gs.over_reason == "" and _gs.dialogue_npc_id == "" and _gs.active_log_id == ""

	var nn: Dictionary = _find_near_npc()
	var rear_prio: bool = _rear_door_has_priority(nn)
	var loco_ctl: String = "" if rear_prio else _find_near_loco_control()
	var hz_near: Dictionary = {}
	if not rear_prio and loco_ctl == "":
		var hz_cand: Dictionary = _gs.nearest_hazard(2.3)
		if not hz_cand.is_empty() and _hazard_beats_npc(hz_cand, nn):
			hz_near = hz_cand
			nn = {}
	var bj: int = -1
	if not rear_prio and loco_ctl == "" and nn.is_empty() and hz_near.is_empty():
		bj = _gs.nearest_bulkhead(2.2)
	var rad_i: int = -1
	if not rear_prio and loco_ctl == "" and nn.is_empty() and hz_near.is_empty() and bj < 0:
		rad_i = _gs.nearest_radiator(2.0)
	var med_prop: String = ""
	if not rear_prio and loco_ctl == "" and hz_near.is_empty() and bj < 0 and rad_i < 0:
		med_prop = _medical_prop_choice(nn)
		if med_prop != "":
			nn = {}
	var nl: Dictionary = _find_near_log() if (nn.is_empty() and not rear_prio and loco_ctl == "" and bj < 0 and hz_near.is_empty() and rad_i < 0 and med_prop == "") else {}
	var prompt_kind: String = ""
	var anchor_w: Vector3
	var vis_p: bool = false
	if _gs.started and not hz_near.is_empty():
		var hp: Vector2 = _gs.hazard_world_pos(hz_near)
		anchor_w = _track.local_to_world(hp.x, GameData.deck_base_y(int(hz_near["floor"])) + 2.2, hp.y)
		vis_p = not _player.camera.is_position_behind(anchor_w)
		prompt_kind = "hazard"
	elif _gs.started and med_prop != "":
		var mpp: Vector2 = _gs.medical_prop_pos(med_prop)
		anchor_w = _track.local_to_world(mpp.x, GameData.deck_base_y(0) + 2.3, mpp.y + 0.2)
		vis_p = not _player.camera.is_position_behind(anchor_w)
		prompt_kind = "med_" + med_prop
	elif _gs.started and rad_i >= 0:
		var rp: Vector2 = _gs.radiator_world_pos(rad_i)
		anchor_w = _track.local_to_world(rp.x, GameData.deck_base_y(_gs.floor_idx) + 1.6, rp.y - 0.3)
		vis_p = not _player.camera.is_position_behind(anchor_w)
		prompt_kind = "radiator"
	elif _gs.started and loco_ctl != "":
		var loco_base: float = float(_gs.find_car_idx("loco")) * GameData.CAR_LEN
		var lx_off: float = 9.0 if loco_ctl == "reactor_overdrive" else 12.2
		var lz_off: float = 1.55 if loco_ctl == "reactor_overdrive" else -1.55
		anchor_w = _track.local_to_world(loco_base + lx_off, GameData.deck_base_y(0) + 1.8, lz_off)
		vis_p = not _player.camera.is_position_behind(anchor_w)
		if loco_ctl == "reactor_overdrive":
			prompt_kind = "overdrive_off" if _gs.overdrive_on else "overdrive_on"
		else:
			prompt_kind = "vent"
	elif _gs.started and bj >= 0:
		anchor_w = _track.local_to_world(float(bj + 1) * GameData.CAR_LEN, GameData.deck_base_y(_gs.floor_idx) + 1.7, 0.0)
		vis_p = not _player.camera.is_position_behind(anchor_w)
		prompt_kind = "bulkhead_open" if _gs.is_bulkhead_sealed(bj) else "bulkhead_seal"
	elif _gs.started and rear_prio:
		anchor_w = _track.local_to_world(0.0, GameData.deck_base_y(_gs.floor_idx) + 1.62, 0.0)
		vis_p = not _player.camera.is_position_behind(anchor_w)
	elif _gs.started and not nn.is_empty():
		anchor_w = _npcs.get_npc_world_pos(String(nn["id"])) + Vector3.UP * 2.15
		vis_p = not _player.camera.is_position_behind(anchor_w)
	elif _gs.started and not nl.is_empty():
		var tx: float = float(_gs.get_player_car_idx()) * GameData.CAR_LEN + float(nl["local_x"])
		anchor_w = _track.local_to_world(tx, GameData.deck_base_y(int(nl["floor"])) + 1.85, float(nl["local_z"]) + 0.2)
		vis_p = not _player.camera.is_position_behind(anchor_w)
	elif _gs.started:
		anchor_w = _track.local_to_world(_gs.player_x, GameData.deck_base_y(_gs.floor_idx) + 2.05, _gs.player_z)
		vis_p = false
	var sp: Vector2 = _player.camera.unproject_position(anchor_w) if vis_p else Vector2.ZERO
	_ui.update_ui(dt, t, nn, nl, sp, vis_p, rear_prio, prompt_kind)
