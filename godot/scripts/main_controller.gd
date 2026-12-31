class_name MeridianMainController
extends Node3D

const CarriageInteractionsScript = preload("res://scripts/carriage_interactions.gd")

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
var _interactions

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
	_interactions = CarriageInteractionsScript.new()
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

	_player.world_click_requested.connect(_on_world_click_requested)
	_player.auto_walk_arrived.connect(_on_auto_walk_arrived)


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


func _rear_door_has_priority(nn: Dictionary, other_dist: float = INF) -> bool:
	if not _is_near_rear_door():
		return false
	if _gs.player_x < 1.25 and absf(_gs.player_z) < 1.25:
		return true
	var rear_d: float = Vector2(maxf(0.0, _gs.player_x), _gs.player_z).length()
	if rear_d > other_dist:
		return false
	if nn.is_empty():
		return true
	var npc_d: float = Vector2(float(nn["x"]) - _gs.player_x, float(nn["z"]) - _gs.player_z).length()
	return rear_d <= npc_d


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


func _resolve_interaction_target() -> Dictionary:
	if not _gs.started or _gs.over_reason != "" or _gs.dialogue_npc_id != "" or _gs.active_log_id != "" or not _gs.active_inspection.is_empty():
		return {}

	var px: float = _gs.player_x
	var pz: float = _gs.player_z
	var fl: int = _gs.floor_idx
	var cur_ci: int = _gs.get_player_car_idx()
	var deck_y: float = GameData.deck_base_y(fl)
	var nn: Dictionary = _find_near_npc()

	# 1. Active repair hazard right next to Commander
	var hz: Dictionary = _gs.nearest_hazard(2.3)
	if not hz.is_empty() and _hazard_beats_npc(hz, nn) and not (_gs.player_x < 1.20 and absf(_gs.player_z) < 1.20):
		var hp: Vector2 = _gs.hazard_world_pos(hz)
		var hy: float = GameData.deck_base_y(int(hz["floor"]))
		return {
			"kind": "hazard",
			"hazard": hz,
			"prompt_kind": "hazard",
			"prompt_text": "",
			"anchor": _track.local_to_world(hp.x, hy + 2.2, hp.y),
			"ring_pos": _track.local_to_world(hp.x, hy + 0.025, hp.y),
			"has_ring": true,
		}

	var prop: Dictionary = _interactions.find_nearest_prop(_gs, 1.0) if _interactions != null else {}
	var prop_d: float = _interactions.get_prop_distance(_gs, prop) if not prop.is_empty() else INF

	# 2. Rear airlock exterior door
	if _rear_door_has_priority(nn, prop_d):
		return {
			"kind": "rear_door",
			"rear_prio": true,
			"prompt_kind": "",
			"prompt_text": "",
			"anchor": _track.local_to_world(0.0, deck_y + 1.62, 0.0),
			"ring_pos": Vector3.ZERO,
			"has_ring": false,
		}

	# 3. Closer-wins comparison among NPC, Loco overdrive/vent, Bulkhead crank,
	#    Radiator, Medical herb/triage/locker, Engineering Log screen, and CarriageInteractions prop!
	var best: Dictionary = {}
	var best_score: float = INF

	if not nn.is_empty():
		var nd: float = Vector2(float(nn["x"]) - px, float(nn["z"]) - pz).length()
		var n_score: float = nd + 0.16
		if n_score < best_score:
			best_score = n_score
			best = {
				"kind": "npc",
				"npc": nn,
				"prompt_kind": "",
				"prompt_text": "",
				"anchor": _npcs.get_npc_world_pos(String(nn["id"])) + Vector3.UP * 2.15,
				"ring_pos": Vector3.ZERO,
				"has_ring": false,
			}

	if fl == 0:
		var loco_i: int = _gs.find_car_idx("loco")
		var loco_base: float = float(loco_i) * GameData.CAR_LEN
		for entry in GameData.LOCO_INTERACTABLES:
			var oid: String = String(entry["id"])
			if oid != "reactor_overdrive" and oid != "coolant_valve":
				continue
			var sx: float = loco_base + float(entry["stand_x"])
			var sz: float = float(entry["stand_z"])
			var lx: float = loco_base + float(entry["local_x"])
			var lz: float = float(entry["local_z"])
			var ld: float = minf(Vector2(sx - px, sz - pz).length(), Vector2(lx - px, lz - pz).length())
			if ld <= 2.3 and ld - 0.05 < best_score:
				best_score = ld - 0.05
				var pkind_l: String = ("overdrive_off" if _gs.overdrive_on else "overdrive_on") if oid == "reactor_overdrive" else "vent"
				best = {
					"kind": "loco_ctl",
					"loco_id": oid,
					"prompt_kind": pkind_l,
					"prompt_text": "",
					"anchor": _track.local_to_world(lx, GameData.deck_base_y(0) + 1.8, lz),
					"ring_pos": _track.local_to_world(lx, GameData.deck_base_y(0) + 0.025, lz),
					"has_ring": true,
				}

	var bj: int = _gs.nearest_bulkhead(2.2)
	if bj >= 0:
		var jx: float = float(bj + 1) * GameData.CAR_LEN
		var bd: float = absf(px - jx) if (_gs.is_bulkhead_sealed(bj) and absf(pz) < 1.25) else minf(Vector2(jx - px, pz).length(), Vector2(jx - px, 3.1 - pz).length())
		if bd <= 2.2 and bd < best_score:
			best_score = bd
			best = {
				"kind": "bulkhead",
				"bulkhead_idx": bj,
				"prompt_kind": "bulkhead_open" if _gs.is_bulkhead_sealed(bj) else "bulkhead_seal",
				"prompt_text": "",
				"anchor": _track.local_to_world(jx, deck_y + 1.7, 0.0),
				"ring_pos": _track.local_to_world(jx, deck_y + 0.025, 0.0),
				"has_ring": true,
			}

	var rad_i: int = _gs.nearest_radiator(2.0)
	if rad_i >= 0:
		var rp: Vector2 = _gs.radiator_world_pos(rad_i)
		var rd: float = Vector2(rp.x - px, rp.y - pz).length()
		if rd < best_score:
			best_score = rd
			best = {
				"kind": "radiator",
				"radiator_idx": rad_i,
				"prompt_kind": "radiator",
				"prompt_text": "",
				"anchor": _track.local_to_world(rp.x, deck_y + 1.6, rp.y - 0.3),
				"ring_pos": _track.local_to_world(rp.x, deck_y + 0.025, rp.y - 0.35),
				"has_ring": true,
			}

	var mp: String = _gs.nearest_medical_prop(2.2)
	if mp != "":
		var mpp: Vector2 = _gs.medical_prop_pos(mp)
		var md: float = Vector2(mpp.x - px, mpp.y - pz).length()
		if md - 0.05 < best_score:
			best_score = md - 0.05
			best = {
				"kind": "medical",
				"med_id": mp,
				"prompt_kind": "med_" + mp,
				"prompt_text": "",
				"anchor": _track.local_to_world(mpp.x, GameData.deck_base_y(0) + 2.3, mpp.y + 0.2),
				"ring_pos": _track.local_to_world(mpp.x, GameData.deck_base_y(0) + 0.025, mpp.y + 0.2),
				"has_ring": true,
			}

	var nl: Dictionary = _find_near_log()
	if not nl.is_empty():
		var ltx: float = float(cur_ci) * GameData.CAR_LEN + float(nl["local_x"])
		var ltz: float = float(nl["local_z"]) + 0.65
		var log_d: float = Vector2(ltx - px, ltz - pz).length()
		if log_d < best_score:
			best_score = log_d
			best = {
				"kind": "log",
				"log": nl,
				"prompt_kind": "",
				"prompt_text": "",
				"anchor": _track.local_to_world(ltx, GameData.deck_base_y(int(nl["floor"])) + 1.85, float(nl["local_z"]) + 0.2),
				"ring_pos": _track.local_to_world(ltx, GameData.deck_base_y(int(nl["floor"])) + 0.025, float(nl["local_z"]) + 0.55),
				"has_ring": true,
			}

	if not prop.is_empty() and prop_d < best_score:
		best_score = prop_d
		best = {
			"kind": "prop",
			"prop": prop,
			"prompt_kind": "prop",
			"prompt_text": CarriageInteractionsScript.format_prop_prompt(_gs, prop),
			"anchor": CarriageInteractionsScript.prop_world_anchor(_gs, _track, prop),
			"ring_pos": CarriageInteractionsScript.prop_world_floor_pos(_gs, _track, prop),
			"has_ring": true,
		}

	return best


func _on_world_click_requested(screen_pos: Vector2) -> void:
	if not _gs.started or _gs.paused or _gs.over_reason != "" or _gs.dialogue_npc_id != "" or _gs.active_log_id != "" or not _gs.active_inspection.is_empty() or _gs.repair_active or _gs.climb_active:
		return
	var ray_origin: Vector3 = _player.camera.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = _player.camera.project_ray_normal(screen_pos)
	var cur_ci: int = _gs.get_player_car_idx()
	var deck_ly: float = GameData.deck_base_y(_gs.floor_idx) + 0.6
	var center_u: float = (float(cur_ci) + 0.5) * GameData.CAR_LEN
	_track.eval_pose(center_u)
	var plane_n: Vector3 = _track.ev_up
	var plane_pt: Vector3 = _track.ev_pos + _track.ev_up * deck_ly
	var denom: float = ray_dir.dot(plane_n)
	if absf(denom) < 0.0001:
		return
	var hit_t: float = (plane_pt - ray_origin).dot(plane_n) / denom
	if hit_t <= 0.05 or hit_t > 260.0:
		return
	var hit_world: Vector3 = ray_origin + ray_dir * hit_t
	var loc: Vector3 = _track.world_to_local_at(hit_world, cur_ci)
	var hit_ci: int = clampi(int(floor(loc.x / GameData.CAR_LEN)), 0, _gs.carriages.size() - 1)
	if hit_ci != cur_ci:
		loc = _track.world_to_local_at(hit_world, hit_ci)
		hit_ci = clampi(int(floor(loc.x / GameData.CAR_LEN)), 0, _gs.carriages.size() - 1)

	if loc.x < -3.0 or loc.x > GameData.TRAIN_TOTAL_LEN + 1.0 or absf(loc.z) > GameData.CAR_HALF_W + 1.6:
		return

	var lx: float = loc.x
	var lz: float = loc.z
	var fl: int = _gs.floor_idx
	var snap_r: float = 1.8
	var best_d: float = snap_r
	var target_x: float = lx
	var target_z: float = clampf(lz, -GameData.WALK_HALF_Z + 0.1, GameData.WALK_HALF_Z - 0.1)
	var pend_kind: String = ""
	var pend_id: String = ""

	# Check active hazards on active floor
	for h in _gs.active_hazards:
		if int(h["floor"]) != fl:
			continue
		var hp: Vector2 = _gs.hazard_world_pos(h)
		var hd: float = Vector2(hp.x - lx, hp.y - lz).length()
		if hd <= best_d:
			best_d = hd
			target_x = hp.x
			target_z = clampf(hp.y + (0.65 if hp.y < 0.0 else -0.65), -2.3, 2.3)
			pend_kind = "hazard"
			pend_id = str(int(h["id"]))

	# Check NPCs on active floor
	for n in _gs.npcs:
		if int(n["floor"]) != fl:
			continue
		var nd: float = Vector2(float(n["x"]) - lx, float(n["z"]) - lz).length()
		if nd <= best_d:
			best_d = nd
			target_x = float(n["x"])
			target_z = clampf(float(n["z"]), -2.3, 2.3)
			pend_kind = "npc"
			pend_id = String(n["id"])

	# Check Loco overdrive / coolant valve
	if fl == 0:
		var loco_base: float = float(_gs.find_car_idx("loco")) * GameData.CAR_LEN
		for entry in GameData.LOCO_INTERACTABLES:
			var oid: String = String(entry["id"])
			if oid != "reactor_overdrive" and oid != "coolant_valve":
				continue
			var ox: float = loco_base + float(entry["local_x"])
			var oz: float = float(entry["local_z"])
			var sx: float = loco_base + float(entry["stand_x"])
			var sz: float = float(entry["stand_z"])
			var od: float = minf(Vector2(ox - lx, oz - lz).length(), Vector2(sx - lx, sz - lz).length())
			if od <= best_d:
				best_d = od
				target_x = sx
				target_z = sz
				pend_kind = "loco_ctl"
				pend_id = oid

		# Check Medical / Agri survival stations
		for pair in [["herb", _gs.herb_table_pos()], ["triage", _gs.med_triage_pos()], ["locker", _gs.med_locker_pos()]]:
			var mpos: Vector2 = pair[1]
			var md: float = Vector2(mpos.x - lx, mpos.y - lz).length()
			if md <= best_d:
				best_d = md
				target_x = mpos.x
				target_z = clampf(mpos.y + 0.55, -2.35, 2.35)
				pend_kind = "medical"
				pend_id = String(pair[0])

	# Check radiator in clicked carriage
	var rp: Vector2 = _gs.radiator_world_pos(hit_ci)
	var rd: float = Vector2(rp.x - lx, rp.y - lz).length()
	if rd <= best_d:
		best_d = rd
		target_x = rp.x
		target_z = 2.15
		pend_kind = "radiator"
		pend_id = str(hit_ci)

	# Check Engineering Log screens
	var hit_car_id: String = String(_gs.carriages[hit_ci]["id"])
	for entry in GameData.ENGINEERING_LOGS:
		if String(entry["car"]) != hit_car_id or int(entry["floor"]) != fl:
			continue
		var ltx: float = float(hit_ci) * GameData.CAR_LEN + float(entry["local_x"])
		var ltz: float = float(entry["local_z"])
		var ld: float = minf(Vector2(ltx - lx, ltz - lz).length(), Vector2(ltx - lx, (ltz + 0.85) - lz).length())
		if ld <= best_d:
			best_d = ld
			target_x = ltx
			target_z = clampf(ltz + 0.95, -2.35, 2.35)
			pend_kind = "log"
			pend_id = String(entry["id"])

	# Check CarriageInteractions spatial props
	if _interactions != null:
		var snapped_prop: Dictionary = _interactions.find_prop_near_local_point(_gs, lx, lz, fl, snap_r)
		if not snapped_prop.is_empty():
			var p_ci: int = _gs.find_car_idx(String(snapped_prop["car"]))
			var p_base: float = float(p_ci) * GameData.CAR_LEN
			var pd: float = minf(
				Vector2(p_base + float(snapped_prop["stand_x"]) - lx, float(snapped_prop["stand_z"]) - lz).length(),
				Vector2(p_base + float(snapped_prop["local_x"]) - lx, float(snapped_prop["local_z"]) - lz).length()
			)
			if pd <= best_d:
				best_d = pd
				target_x = p_base + float(snapped_prop["stand_x"])
				target_z = float(snapped_prop["stand_z"])
				pend_kind = "prop"
				pend_id = String(snapped_prop["id"])

	_player.walk_to_local_target(_gs, target_x, target_z, pend_kind, pend_id)


func _on_auto_walk_arrived(pending_kind: String, _pending_id: String) -> void:
	if pending_kind == "":
		return
	_do_interact()


func _do_interact() -> void:
	if not _gs.started or _gs.over_reason != "" or _gs.dialogue_npc_id != "" or _gs.active_log_id != "" or not _gs.active_inspection.is_empty():
		return
	var target: Dictionary = _resolve_interaction_target()
	if target.is_empty():
		_gs.run_carriage_action(_gs.get_player_car_idx())
		return
	var kind: String = String(target["kind"])
	match kind:
		"hazard":
			_gs.start_repair(int((target["hazard"] as Dictionary)["id"]))
		"rear_door":
			_gs.toggle_rear_door(_gs.floor_idx)
		"npc":
			_ui.open_dialogue(String((target["npc"] as Dictionary)["id"]))
		"loco_ctl":
			var lid: String = String(target["loco_id"])
			if lid == "reactor_overdrive":
				_gs.toggle_overdrive()
		"bulkhead", "radiator":
			return
		"medical":
			_gs.interact_medical_prop(String(target["med_id"]))
		"log":
			_ui.open_engineering_log(String((target["log"] as Dictionary)["id"]))
		"prop":
			_interactions.execute_prop(_gs, target["prop"] as Dictionary, _train, false)



func _hazard_beats_npc(hz: Dictionary, nn: Dictionary) -> bool:
	# A hazard right next to the Commander takes priority over talking, unless the NPC is clearly closer
	if nn.is_empty():
		return true
	var hp: Vector2 = _gs.hazard_world_pos(hz)
	var hd: float = Vector2(hp.x - _gs.player_x, hp.y - _gs.player_z).length()
	var nd: float = Vector2(float(nn["x"]) - _gs.player_x, float(nn["z"]) - _gs.player_z).length()
	return hd <= nd + 0.6


func _hold_target() -> Dictionary:
	# Returns {"kind": ..., "target": int, "need": float, ...} for the hold interaction under the prompt
	if not _gs.started or _gs.over_reason != "" or _gs.dialogue_npc_id != "" or _gs.active_log_id != "" or not _gs.active_inspection.is_empty() or _gs.repair_active:
		return {}
	var resolved: Dictionary = _resolve_interaction_target()
	if resolved.is_empty():
		return {}
	var kind: String = String(resolved["kind"])
	match kind:
		"loco_ctl":
			if String(resolved["loco_id"]) == "coolant_valve":
				return {"kind": "vent", "target": 0, "need": 1.2, "prop_id": "", "label": ""}
		"bulkhead":
			return {"kind": "bulkhead", "target": int(resolved["bulkhead_idx"]), "need": 1.0, "prop_id": "", "label": ""}
		"radiator":
			return {"kind": "radiator", "target": int(resolved["radiator_idx"]), "need": 1.0, "prop_id": "", "label": ""}
		"prop":
			var p: Dictionary = resolved["prop"] as Dictionary
			var mode_p: String = String(p.get("mode", "instant"))
			var carry_p: String = String(p.get("carry_item", ""))
			if mode_p == "hold" and not (carry_p != "" and _gs.carrying_crate == carry_p):
				return {
					"kind": "prop",
					"target": 0,
					"need": maxf(0.25, float(p.get("hold_sec", 1.4))),
					"prop_id": String(p["id"]),
					"label": CarriageInteractionsScript.hold_progress_label(p),
					"prop": p,
				}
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
		_gs.hold_prop_id = String(ht.get("prop_id", ""))
		_gs.hold_label = String(ht.get("label", ""))
		_gs.hold_progress = 0.0
		_hold_need = float(ht["need"])
		if _gs.hold_kind == "vent" and (_gs.vent_cd > 0.0 or _gs.core_stress <= 0.5):
			_gs.vent_reactor() # emits the deny message
			_gs.hold_kind = ""
			_gs.hold_prop_id = ""
			_gs.hold_label = ""
			_hold_lockout = true
		elif _gs.hold_kind == "prop" and _interactions != null:
			var p_entry: Dictionary = ht.get("prop", {}) as Dictionary
			if not _interactions.can_begin_hold(_gs, p_entry, true):
				_gs.hold_kind = ""
				_gs.hold_prop_id = ""
				_gs.hold_label = ""
				_hold_lockout = true
	elif not pressed and was == false:
		pass
	if not now:
		_hold_lockout = false
		if _gs.hold_kind != "":
			_gs.hold_kind = ""
			_gs.hold_prop_id = ""
			_gs.hold_label = ""
			_gs.hold_progress = 0.0
			_hold_time = 0.0


func _update_hold(dt: float) -> void:
	if _gs.hold_kind == "":
		return
	if not _any_hold_source():
		_gs.hold_kind = ""
		_gs.hold_prop_id = ""
		_gs.hold_label = ""
		_gs.hold_progress = 0.0
		return
	var ht: Dictionary = _hold_target()
	if ht.is_empty() or String(ht["kind"]) != _gs.hold_kind or int(ht["target"]) != _gs.hold_target or String(ht.get("prop_id", "")) != _gs.hold_prop_id:
		_gs.hold_kind = ""
		_gs.hold_prop_id = ""
		_gs.hold_label = ""
		_gs.hold_progress = 0.0
		return
	_hold_time += dt
	_gs.hold_progress = clampf(_hold_time / _hold_need, 0.0, 1.0)
	if _hold_time >= _hold_need:
		var kind: String = _gs.hold_kind
		var tgt: int = _gs.hold_target
		var prop_done: Dictionary = ht.get("prop", {}) as Dictionary
		_gs.hold_kind = ""
		_gs.hold_prop_id = ""
		_gs.hold_label = ""
		_gs.hold_progress = 0.0
		_hold_time = 0.0
		# Require release before another hold starts
		for k in _hold_sources.keys():
			_hold_sources[k] = false
		match kind:
			"bulkhead": _gs.toggle_bulkhead(tgt)
			"vent": _gs.vent_reactor()
			"radiator": _gs.purge_radiator(tgt)
			"prop":
				if _interactions != null:
					_interactions.execute_prop(_gs, prop_done, _train, true)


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
		if not _gs.active_inspection.is_empty() and (kc == KEY_ESCAPE or kc == KEY_E or kc == KEY_SPACE):
			_hold_sources["key"] = false
			_ui.close_modals()
			get_viewport().set_input_as_handled()
			return
		if kc == KEY_ESCAPE and (_gs.dialogue_npc_id != "" or _gs.active_log_id != ""):
			_ui.close_modals()
			get_viewport().set_input_as_handled()
			return
		if kc == KEY_Q:
			if _gs.started and _gs.over_reason == "" and _gs.dialogue_npc_id == "" and _gs.active_log_id == "" and _gs.active_inspection.is_empty():
				_gs.drop_carried_item()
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
	if _gs.started and _gs.dialogue_npc_id == "" and _gs.active_log_id == "" and _gs.active_inspection.is_empty():
		_player.handle_unhandled_input(event)


func _process(delta: float) -> void:
	var dt: float = minf(delta, 0.05)
	if not _gs.active_inspection.is_empty():
		var ox: float = float(_gs.active_inspection.get("origin_x", _gs.player_x))
		var oz: float = float(_gs.active_inspection.get("origin_z", _gs.player_z))
		var ofl: int = int(_gs.active_inspection.get("origin_floor", _gs.floor_idx))
		if _gs.floor_idx != ofl or Vector2(_gs.player_x - ox, _gs.player_z - oz).length() > 0.55:
			_gs.close_inspection()
	_update_hold(dt)
	var t: float = float(Time.get_ticks_msec()) / 1000.0

	_gs.current_sector_label = String(_track.get_track_hud()["label"])
	_gs.tick(dt)

	var scroll_m: float = _gs.visual_scroll_m + (0.0 if _gs.started else t * 4.2)
	_track.update(scroll_m)

	_player.update_movement_and_camera(_gs, _track, dt, t)
	var cam_pos: Vector3 = _player.camera.global_position

	# Resolve current spatial interaction target BEFORE TrainManager updates so _interact_ring highlights on the exact frame
	var resolved: Dictionary = _resolve_interaction_target()
	var has_ring: bool = bool(resolved.get("has_ring", false))
	_gs.active_prop_has_target = has_ring
	if has_ring:
		_gs.active_prop_world_pos = resolved["ring_pos"] as Vector3

	_npcs.update_characters(_gs, _track, dt, t, _player.camera_mode)
	_train.update_train(_gs, _track, t, cam_pos, _npcs.get_hero_lantern_world_pos(), _player.camera_mode)
	_weather.update_weather(_gs, _track, dt, t, cam_pos, _player.camera_mode)
	_world.update_world(_gs, _track, t, _player.camera_mode, _weather.get_fog_color(), _weather.get_fog_density())

	var running_now: bool = _gs.started and not _gs.paused and _gs.over_reason == "" and _gs.dialogue_npc_id == "" and _gs.active_log_id == "" and _gs.active_inspection.is_empty()
	_sound.sync_ambient(dt, running_now, _gs.pace, _gs.walking, _gs.sprinting, _gs.climb_active, _gs.weather_id, _player.camera_mode, _gs.turb_intensity if running_now else 0.0, _gs.visual_speed_mps)

	_mobile.visible = _gs.started and _gs.over_reason == "" and _gs.dialogue_npc_id == "" and _gs.active_log_id == "" and _gs.active_inspection.is_empty()

	var near_npc_ui: Dictionary = resolved.get("npc", {}) as Dictionary if String(resolved.get("kind", "")) == "npc" else {}
	var near_log_ui: Dictionary = resolved.get("log", {}) as Dictionary if String(resolved.get("kind", "")) == "log" else {}
	var rear_prio: bool = bool(resolved.get("rear_prio", false))
	var prompt_kind: String = String(resolved.get("prompt_kind", ""))
	var prompt_text: String = String(resolved.get("prompt_text", ""))
	var vis_p: bool = false
	var anchor_w: Vector3 = Vector3.ZERO
	if _gs.started and not resolved.is_empty():
		anchor_w = resolved["anchor"] as Vector3
		vis_p = not _player.camera.is_position_behind(anchor_w)
		if not vis_p:
			anchor_w = _track.local_to_world(_gs.player_x, GameData.deck_base_y(_gs.floor_idx) + 1.95, _gs.player_z)
			vis_p = not _player.camera.is_position_behind(anchor_w)
	var sp: Vector2 = _player.camera.unproject_position(anchor_w) if vis_p else Vector2.ZERO
	_ui.update_ui(dt, t, near_npc_ui, near_log_ui, sp, vis_p, rear_prio, prompt_kind, prompt_text)
