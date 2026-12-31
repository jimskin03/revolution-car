class_name GameState
extends Node

signal state_changed
signal log_message(text: String)
signal event_raised(ev: Dictionary, kind: String)
signal event_closed
signal landmark_entered(info: Dictionary)
signal sfx_requested(name: String)
signal weather_changed(weather_id: String)
signal carriage_jump_requested(car_idx: int)

const SEG_KM: float = 110.0
const FADE_KM: float = 11.0

# Core game state
var started: bool = false
var paused: bool = false
var over_reason: String = ""
var ending_title: String = ""
var sandbox: bool = false
var catastrophe_events: bool = true

var distance: float = 0.0
var day: int = 1
var pop: float = 8000.0
var health: float = 100.0
var speed_boost: float = 0.0
var pace: float = 0.0
# Visual world-scroll (metres) — decoupled from simulation distance (km) so the
# scenery can whip past at FAST without changing continent / km / revolution pacing.
var visual_scroll_m: float = 0.0
var visual_speed_mps: float = 0.0
var time_elapsed: float = 0.0

var throttle: float = 1.0
var throttle_cur: float = 1.0
var resume_throttle: float = 1.0
var stop_left: float = 0.0
var steam_t: float = 0.0

var res: Dictionary = {}
var factions: Dictionary = {}
var carriages: Array = []
var npcs: Array = []

# Player logical state (train-local coordinates)
var player_x: float = 8.5 * GameData.CAR_LEN # starts inside Executive (car 8)
var player_z: float = 0.0
var player_yaw: float = PI # facing -X toward rear
var floor_idx: int = 0
var walking: bool = false
var sprinting: bool = false
var turning: bool = false
var climb_active: bool = false
var climb_from: int = 0
var climb_to: int = 1
var climb_t: float = 0.0
var climb_x: float = 0.0

var chapter_idx: int = 0
var phase: String = "intro" # "intro" | "objectives" | "climax" | "done"
var flags: Dictionary = {}
var policies: Dictionary = {"ration": "standard", "movement": "passes", "labour": "standard"}
var policy_cd: float = 0.0
var counters: Dictionary = {"actions": 0, "repairs": 0, "upgrades": 0, "talks": 0}
var seen_event_seeds: Dictionary = {}
var log_entries: Array[String] = []
var flash_text: String = ""

# Weather & biome state
var weather_id: String = "snow"
var weather_state: Dictionary = {}
var weather_t: float = 38.0
var next_event_in: float = 48.0
var _run_seed: int = 1847
var _biome_manual_shift: float = 0.0
var _prev_biome_id: String = "europe"
var _last_biome_blend: Dictionary = {}

# Active decision event & dialogue state
var active_event: Dictionary = {}
var active_event_kind: String = ""
var event_left: float = 20.0
var dialogue_npc_id: String = ""
var active_log_id: String = ""
var unlocked_logs: Dictionary = {}
var prop_cooldowns: Dictionary = {}
var inspected_props: Dictionary = {}
var active_inspection: Dictionary = {}
var carrying_label: String = ""
var active_prop_world_pos: Vector3 = Vector3.ZERO
var active_prop_has_target: bool = false
var hold_prop_id: String = ""
var hold_label: String = ""
var rear_door_open: Array[bool] = [false, false]

# Phase 1 survival: per-carriage thermal zones, sealable bulkheads, reactor overdrive
var sealed_bulkheads: Array[bool] = [false, false, false, false, false, false, false, false, false]
var overdrive_on: bool = false
var core_stress: float = 0.0
var scram_cd: float = 0.0
var vent_cd: float = 0.0
var bulkhead_hint_t: float = 0.0
var _thermal_warn_cd: float = 0.0
var _thermal_was_cold: bool = false
var _seal_penalty_done: Dictionary = {}

# Interactive survival: hold-to-crank progress, radiator boosts, Phase 2 hazards & repair minigame
var hold_kind: String = "" # "" | "bulkhead" | "vent" | "radiator"
var hold_progress: float = 0.0 # 0..1
var hold_target: int = -1
var camera_thud_t: float = 0.0
var vent_burst_t: float = 0.0
var radiator_boost: Array[float] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
var radiator_fx_t: Array[float] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
var bulkhead_slam_t: Array[float] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
var active_hazards: Array[Dictionary] = []
var _hazard_next_id: int = 1
var _hazard_roll_in: float = 26.0
var _prev_turb_sev: String = "none"
var repair_active: bool = false
var repair_hazard_id: int = -1
var repair_hits: int = 0
var repair_needed: int = 3
var repair_needle: float = 0.0
var repair_dir: float = 1.0
var repair_zone_c: float = 0.5
var repair_zone_half: float = 0.09
var repair_helper: bool = false
var repair_flash_t: float = 0.0
var repair_flash_ok: bool = false
var repair_misses: int = 0

# Medical sickness & triage (Phase 2)
var sick: int = 0
var gravely_ill: int = 0
var triage_policy: String = "treat_all"
var carrying_crate: String = "" # "" | "herb_crate"
var herb_crate_ready: bool = true
var herb_crate_cd: float = 0.0
var med_ward_pulse_t: float = 0.0
var _sick_onset_acc: float = 0.0
var _sick_treat_acc: float = 0.0
var _sick_esc_acc: float = 0.0
var _med_warn_cd: float = 0.0

# Locomotive interactive state
var headlight_mode: int = 0 # 0=STD, 1=HIGH, 2=AMBER FOG
var loco_valve_spin_t: float = 0.0
var loco_valve_cd: float = 0.0
var loco_horn_pull_t: float = 0.0
var loco_horn_day: int = -1
var loco_tannoy_t: float = 0.0
var loco_tannoy_cd: float = 0.0
var loco_scan_t: float = 0.0
var loco_spark_t: float = 0.0

# Turbulence state
var turb_severity: String = "none" # "none" | "mild" | "severe"
var turb_cause_id: String = ""
var turb_cause_label: String = ""
var turb_intensity: float = 0.0
var turb_time_left: float = 0.0
var turb_duration: float = 0.0
var turb_next_in: float = 22.0
var turb_emergency_lock: bool = false

# Sector tracking injected from TrackSpline HUD
var current_sector_label: String = "Mountain Ledge"

var _prev_brownout: bool = false
var _last_car_idx: int = -1
var _prev_revolution: int = 1


func _ready() -> void:
	randomize()
	sandbox = read_pref_bool(GameData.SANDBOX_KEY, false)
	catastrophe_events = read_pref_bool(GameData.CATASTROPHE_KEY, true)
	_run_seed = randi() % 1000000
	reset_state(false)


func reset_state(start_immediately: bool) -> void:
	started = start_immediately
	paused = false
	over_reason = ""
	ending_title = ""
	distance = 0.0
	visual_scroll_m = 0.0
	visual_speed_mps = 0.0
	day = 1
	pop = 8000.0
	health = 100.0
	speed_boost = 0.0
	pace = 0.0
	time_elapsed = 0.0
	throttle = 1.0
	throttle_cur = 1.0
	resume_throttle = 1.0
	stop_left = 0.0
	steam_t = 0.0
	_biome_manual_shift = 0.0
	_run_seed = randi() % 1000000

	res = {"food": 62.0, "water": 58.0, "heat": 55.0, "medicine": 48.0, "parts": 42.0, "morale": 52.0, "order": 58.0}
	factions = {"directorate": 55.0, "guild": 52.0, "commons": 46.0, "rear": 34.0, "independents": 50.0}
	carriages = GameData.initial_carriages()

	npcs.clear()
	for i in range(GameData.NPC_DEFS.size()):
		var d: Dictionary = GameData.NPC_DEFS[i].duplicate(true)
		var ci: int = find_car_idx(d["car"])
		var fx: float = float(d["fx"])
		if d["car"] == "loco":
			fx = clampf(fx, 0.16, 0.56)
		d["x"] = ci * GameData.CAR_LEN + fx * GameData.CAR_LEN
		d["z"] = (1.0 if i % 2 == 0 else -1.0) * (0.72 + float(i % 3) * 0.22)
		d["dir"] = 1.0 if i % 2 == 1 else -1.0
		d["pause_t"] = float(i) * 0.65
		d["phase"] = float(i) * 1.7
		d["listened_ch"] = -1
		d["helped_ch"] = -1
		d["role_id"] = ""
		npcs.append(d)

	player_x = 8.5 * GameData.CAR_LEN
	player_z = 0.0
	player_yaw = PI
	floor_idx = 0
	walking = false
	sprinting = false
	turning = false
	climb_active = false
	rear_door_open = [false, false]
	sealed_bulkheads = [false, false, false, false, false, false, false, false, false]
	overdrive_on = false
	core_stress = 0.0
	scram_cd = 0.0
	vent_cd = 0.0
	bulkhead_hint_t = 0.0
	_thermal_warn_cd = 0.0
	_thermal_was_cold = false
	_seal_penalty_done = {}
	hold_kind = ""
	hold_progress = 0.0
	hold_target = -1
	hold_prop_id = ""
	hold_label = ""
	camera_thud_t = 0.0
	vent_burst_t = 0.0
	radiator_boost = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
	radiator_fx_t = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
	bulkhead_slam_t = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
	active_hazards = []
	_hazard_next_id = 1
	_hazard_roll_in = 26.0
	_prev_turb_sev = "none"
	repair_active = false
	repair_hazard_id = -1
	sick = 0
	gravely_ill = 0
	triage_policy = "treat_all"
	carrying_crate = ""
	carrying_label = ""
	herb_crate_ready = true
	herb_crate_cd = 0.0
	med_ward_pulse_t = 0.0
	_sick_onset_acc = 0.0
	_sick_treat_acc = 0.0
	_sick_esc_acc = 0.0
	_med_warn_cd = 0.0
	_init_carriage_temps()
	chapter_idx = 0
	phase = "intro"
	flags = {}
	policies = {"ration": "standard", "movement": "passes", "labour": "standard"}
	policy_cd = 0.0
	counters = {"actions": 0, "repairs": 0, "upgrades": 0, "talks": 0}
	seen_event_seeds = {}
	active_event = {}
	active_event_kind = ""
	dialogue_npc_id = ""
	active_log_id = ""
	unlocked_logs = {}
	prop_cooldowns = {}
	inspected_props = {}
	active_inspection = {}
	active_prop_world_pos = Vector3.ZERO
	active_prop_has_target = false

	headlight_mode = 0
	loco_valve_spin_t = 0.0
	loco_valve_cd = 0.0
	loco_horn_pull_t = 0.0
	loco_horn_day = -1
	loco_tannoy_t = 0.0
	loco_tannoy_cd = 0.0
	loco_scan_t = 0.0
	loco_spark_t = 0.0

	turb_severity = "none"
	turb_cause_id = ""
	turb_cause_label = ""
	turb_intensity = 0.0
	turb_time_left = 0.0
	turb_duration = 0.0
	turb_next_in = 18.0 + randf() * 18.0
	turb_emergency_lock = false

	weather_state = DynamicEvents.roll_dynamic_weather(GameData.CONTINENTS["europe"])
	weather_id = String(weather_state["id"])
	weather_t = 34.0 + randf() * 20.0
	next_event_in = 48.0
	_prev_biome_id = "europe"
	_last_biome_blend = _compute_biome_blend(0.0)
	_prev_brownout = false
	_last_car_idx = get_player_car_idx()
	_prev_revolution = 1

	log_entries.clear()
	say("Day 1 — You take command of the Meridian.")
	if sandbox:
		_apply_sandbox_sustain(1.0, true)
	state_changed.emit()


func start_game() -> void:
	started = true
	if sandbox:
		_apply_sandbox_sustain(1.0, true)
		clear_sandbox_crises()
	sfx_requested.emit("horn")
	var bh: Dictionary = get_biome_hud()
	landmark_entered.emit({
		"icon": bh["icon"],
		"name": bh["label"],
		"region": bh["region"],
		"landmark": bh["landmark_name"],
		"tagline": bh["landmark_tagline"],
	})
	say("Day 1 — You take command of the Meridian in %s (%s)." % [bh["label"], bh["landmark_name"]])
	open_chapter_event(0, "intro")
	state_changed.emit()


func restart_game() -> void:
	reset_state(true)
	sfx_requested.emit("horn")
	open_chapter_event(0, "intro")
	state_changed.emit()


func is_crisis_message(msg: String) -> bool:
	# Survival hazard / turbulence / crisis alert lines shown as flash toasts
	if msg.begins_with("[!]"):
		return true
	if msg.begins_with("Emergency brake lock"):
		return true
	for c in GameData.TURBULENCE_CAUSES:
		if msg == String(c["mild_line"]) or msg == String(c["severe_line"]):
			return true
	return false


func clear_sandbox_crises() -> void:
	# Sandbox Mode: wipe every active survival hazard, turbulence event, repair minigame,
	# sickness and crisis alert so only stress-free play remains.
	active_hazards = []
	repair_active = false
	repair_hazard_id = -1
	repair_hits = 0
	repair_misses = 0
	repair_flash_t = 0.0
	_hazard_roll_in = 28.0
	var was_locked: bool = turb_emergency_lock
	turb_severity = "none"
	turb_cause_id = ""
	turb_cause_label = ""
	turb_intensity = 0.0
	turb_time_left = 0.0
	turb_duration = 0.0
	turb_emergency_lock = false
	turb_next_in = maxf(turb_next_in, 22.0)
	if was_locked and throttle == 0.0:
		throttle = resume_throttle if resume_throttle > 0.0 else 1.0
		stop_left = 0.0
	sick = 0
	gravely_ill = 0
	_sick_onset_acc = 0.0
	_sick_treat_acc = 0.0
	_sick_esc_acc = 0.0
	_med_warn_cd = 0.0
	_thermal_was_cold = false
	if is_crisis_message(flash_text):
		flash_text = ""
		log_message.emit("")


func toggle_sandbox(force_on: int = -1) -> void:
	sandbox = (not sandbox) if force_on < 0 else (force_on == 1)
	write_pref_bool(GameData.SANDBOX_KEY, sandbox)
	if sandbox:
		_apply_sandbox_sustain(1.0, true)
		clear_sandbox_crises()
		if over_reason != "":
			over_reason = ""
			ending_title = ""
			if phase == "done":
				phase = "objectives"
		if not active_event.is_empty() and active_event_kind in ["random", "demand"]:
			active_event = {}
			event_closed.emit()
		next_event_in = maxf(next_event_in, 45.0)
	sfx_requested.emit("confirm")
	if started:
		say("Sandbox on — continuous journey, unlimited resources." if sandbox else "Sandbox off — survival rules restored.")
	state_changed.emit()


func toggle_catastrophes(force_on: int = -1) -> void:
	catastrophe_events = (not catastrophe_events) if force_on < 0 else (force_on == 1)
	write_pref_bool(GameData.CATASTROPHE_KEY, catastrophe_events)
	if not catastrophe_events:
		var was_locked: bool = turb_emergency_lock
		turb_severity = "none"
		turb_cause_id = ""
		turb_cause_label = ""
		turb_intensity = 0.0
		turb_time_left = 0.0
		turb_duration = 0.0
		turb_emergency_lock = false
		if was_locked and throttle == 0.0:
			throttle = resume_throttle if resume_throttle > 0.0 else 1.0
			stop_left = 0.0
	else:
		turb_next_in = 18.0 + randf() * 18.0
	sfx_requested.emit("confirm")
	if started:
		say("Catastrophe events on — avalanches, rail snaps & hazards active." if catastrophe_events else "Catastrophe events off — smooth track ahead.")
	state_changed.emit()


func say(msg: String) -> void:
	flash_text = msg
	log_entries.push_front(msg)
	if log_entries.size() > 7:
		log_entries.resize(7)
	log_message.emit(msg)


func find_car_idx(car_id: String) -> int:
	for i in range(carriages.size()):
		if carriages[i]["id"] == car_id:
			return i
	return 0


func get_car(car_id: String) -> Dictionary:
	return carriages[find_car_idx(car_id)]


func get_player_car_idx() -> int:
	return clampi(int(floor(player_x / GameData.CAR_LEN)), 0, carriages.size() - 1)


func is_rear_door_open(fl: int) -> bool:
	return rear_door_open[clampi(fl, 0, 1)]


func toggle_rear_door(fl: int) -> void:
	var idx_f: int = clampi(fl, 0, 1)
	rear_door_open[idx_f] = not rear_door_open[idx_f]
	sfx_requested.emit("power")
	if rear_door_open[idx_f]:
		say("Rear bulkhead door unlatched — open-air observation walkway ahead.")
	else:
		say("Rear bulkhead door sealed tight against the polar slipstream.")
	state_changed.emit()


# --- Phase 1 survival loop: thermal zones, bulkheads, reactor overdrive ---

const START_TEMPS: Dictionary = {
	"rear": 9.0, "security": 9.0, "residential": 14.0, "engineering": 12.0, "industrial": 12.0,
	"water": 12.0, "agri": 14.0, "medical": 14.0, "exec": 18.0, "loco": 18.0,
}


func _init_carriage_temps() -> void:
	for c in carriages:
		c["temp"] = float(START_TEMPS.get(String(c["id"]), 12.0))


func get_thermal_tier(temp: float) -> Dictionary:
	if temp >= 16.0:
		return {"name": "Comfortable", "label": "Comfortable", "color": "#f2c14e", "level": 0}
	elif temp >= 6.0:
		return {"name": "Livable", "label": "Livable", "color": "#a8d88a", "level": 1}
	elif temp >= -4.0:
		return {"name": "Chilly", "label": "Chilly", "color": "#9fd4e8", "level": 2}
	elif temp >= -15.0:
		return {"name": "Cold", "label": "Cold", "color": "#4f86d9", "level": 3}
	return {"name": "Freezing", "label": "FREEZING", "color": "#7ff3ff", "level": 4}


func get_carriage_temp(idx: int) -> float:
	if idx < 0 or idx >= carriages.size():
		return 12.0
	return float(carriages[idx].get("temp", 12.0))


func format_temp(temp: float) -> String:
	var tier: Dictionary = get_thermal_tier(temp)
	return "%d°C · %s" % [int(round(temp)), tier["label"]]


func boost_carriage_temp(car_idx: int, delta_c: float) -> void:
	if car_idx < 0 or car_idx >= carriages.size():
		return
	var cur: float = float(carriages[car_idx].get("temp", 12.0))
	carriages[car_idx]["temp"] = clampf(cur + delta_c, -45.0, 38.0)
	if delta_c > 0.0 and car_idx < radiator_boost.size():
		radiator_boost[car_idx] = maxf(radiator_boost[car_idx], minf(8.0, delta_c))
	state_changed.emit()


func get_prop_cooldown(prop_id: String) -> float:
	if prop_id == "":
		return 0.0
	return maxf(0.0, float(prop_cooldowns.get(prop_id, 0.0)))


func set_prop_cooldown(prop_id: String, sec: float) -> void:
	if prop_id == "":
		return
	if sec <= 0.0:
		prop_cooldowns.erase(prop_id)
	else:
		prop_cooldowns[prop_id] = sec


func _tick_prop_cooldowns(dt: float) -> void:
	if prop_cooldowns.is_empty():
		return
	var expired: Array[String] = []
	for k in prop_cooldowns.keys():
		var left: float = float(prop_cooldowns[k]) - dt
		if left <= 0.0:
			expired.append(String(k))
		else:
			prop_cooldowns[k] = left
	for k in expired:
		prop_cooldowns.erase(k)


func get_carrying_display_label() -> String:
	if carrying_crate == "":
		return ""
	if carrying_label != "":
		return carrying_label
	match carrying_crate:
		"herb_crate": return "Herb Crate"
		"hot_ration_kettle": return "Hot Ration Kettle"
		"forged_parts_kit": return "Forged Parts Kit"
		"archive_dossier": return "Archive Dossier"
	return carrying_crate.replace("_", " ").capitalize()


func drop_carried_item() -> bool:
	if carrying_crate == "":
		return false
	var lbl: String = get_carrying_display_label()
	carrying_crate = ""
	carrying_label = ""
	sfx_requested.emit("doorClose")
	say("Set down %s." % lbl)
	state_changed.emit()
	return true


func close_inspection() -> void:
	if active_inspection.is_empty():
		return
	active_inspection = {}
	state_changed.emit()


func get_inspection_live_telemetry(car_id: String = "", fl: int = -1) -> String:
	var ci: int = find_car_idx(car_id) if car_id != "" else get_player_car_idx()
	var c: Dictionary = carriages[clampi(ci, 0, carriages.size() - 1)]
	var deck_i: int = fl if fl >= 0 else floor_idx
	var kmh: int = int(round(pace * 3600.0))
	return "LIVE TELEMETRY · %s (%s DECK) · Cabin %s · Integrity %d%% · Power %d/3 · %d km/h" % [
		String(c["short"]),
		"UPPER" if deck_i == 1 else "LOWER",
		format_temp(get_carriage_temp(ci)),
		int(round(float(c["condition"]))),
		int(c["power"]),
		kmh,
	]


func grid_capacity() -> int:
	return 20 if overdrive_on else 16


func is_bulkhead_sealed(j: int) -> bool:
	return j >= 0 and j < sealed_bulkheads.size() and sealed_bulkheads[j]


func nearest_bulkhead(max_dist: float = 2.2) -> int:
	if player_x < 0.4:
		return -1
	var best: int = -1
	var best_d: float = max_dist
	for j in range(sealed_bulkheads.size()):
		var jx: float = float(j + 1) * GameData.CAR_LEN
		var d: float = absf(player_x - jx)
		if d <= best_d:
			best_d = d
			best = j
	return best


func toggle_bulkhead(junction_idx: int) -> void:
	if junction_idx < 0 or junction_idx >= sealed_bulkheads.size():
		return
	var a: Dictionary = carriages[junction_idx]
	var b: Dictionary = carriages[junction_idx + 1]
	sealed_bulkheads[junction_idx] = not sealed_bulkheads[junction_idx]
	bulkhead_slam_t[junction_idx] = 0.55
	camera_thud_t = 0.42
	sfx_requested.emit("bulkheadSlam" if sealed_bulkheads[junction_idx] else "bulkheadOpen")
	if sealed_bulkheads[junction_idx]:
		say("Bulkhead %s ↔ %s sealed — steel blast doors locked, heat stays put." % [a["short"], b["short"]])
		# Sealing off a freezing populated carriage traps people in the cold
		for side in [junction_idx, junction_idx + 1]:
			var c: Dictionary = carriages[side]
			var cid: String = String(c["id"])
			if cid in ["rear", "residential"] and float(c.get("temp", 12.0)) < -4.0 and not bool(_seal_penalty_done.get(cid, false)) and not sandbox:
				_seal_penalty_done[cid] = true
				res["morale"] = clampf(float(res["morale"]) - 3.0, 0.0, 100.0)
				var fk: String = "rear" if cid == "rear" else "commons"
				factions[fk] = clampf(float(factions[fk]) - 4.0, 0.0, 100.0)
				say("People are sealed inside the freezing %s — morale dips, and they won't forget it." % c["short"])
	else:
		say("Bulkhead %s ↔ %s opened — passage and heat flow restored." % [a["short"], b["short"]])
	state_changed.emit()


func unseal_path_to(car_idx: int) -> void:
	var from_i: int = get_player_car_idx()
	var lo: int = mini(from_i, car_idx)
	var hi: int = maxi(from_i, car_idx)
	var opened: int = 0
	for j in range(lo, hi):
		if j >= 0 and j < sealed_bulkheads.size() and sealed_bulkheads[j]:
			sealed_bulkheads[j] = false
			opened += 1
	if opened > 0:
		say("Crew unsealed %d bulkhead%s on the way to %s." % [opened, "" if opened == 1 else "s", carriages[car_idx]["short"]])
		state_changed.emit()


func toggle_overdrive() -> void:
	if overdrive_on:
		overdrive_on = false
		sfx_requested.emit("steam")
		say("Reactor Overdrive disengaged — core stress bleeding off.")
	elif scram_cd > 0.0:
		sfx_requested.emit("deny")
		say("Reactor SCRAM lockout — overdrive unavailable for %ds." % int(ceil(scram_cd)))
		return
	else:
		overdrive_on = true
		sfx_requested.emit("horn")
		say("REACTOR OVERDRIVE engaged — +4 grid capacity, +14°C train-wide. Watch core stress!")
	state_changed.emit()


func vent_reactor() -> void:
	if vent_cd > 0.0:
		sfx_requested.emit("deny")
		say("Emergency steam vent recharging (%ds)." % int(ceil(vent_cd)))
		return
	if core_stress <= 0.5:
		sfx_requested.emit("deny")
		say("Core stress already at zero — nothing to vent.")
		return
	var before: float = core_stress
	core_stress = maxf(0.0, core_stress - 25.0)
	vent_cd = 8.0
	loco_valve_spin_t = 2.6
	vent_burst_t = 3.0
	camera_thud_t = 0.3
	sfx_requested.emit("ventRoar")
	say("Emergency steam vent blasted — core stress %d%% → %d%%." % [int(round(before)), int(round(core_stress))])
	state_changed.emit()


func _tick_reactor(dt: float) -> void:
	scram_cd = maxf(0.0, scram_cd - dt)
	vent_cd = maxf(0.0, vent_cd - dt)
	bulkhead_hint_t = maxf(0.0, bulkhead_hint_t - dt)
	var fast: bool = throttle_cur >= 1.3
	if overdrive_on:
		core_stress += (3.0 if fast else 4.5) * dt
	else:
		core_stress -= (6.5 if fast else 3.0) * dt
	core_stress = clampf(core_stress, 0.0, 100.0)
	if sandbox:
		core_stress = minf(core_stress, 85.0)
	elif core_stress >= 100.0:
		overdrive_on = false
		core_stress = 60.0
		scram_cd = 15.0
		var loco: Dictionary = get_car("loco")
		loco["condition"] = clampf(float(loco["condition"]) - 12.0, 0.0, 100.0)
		loco_valve_spin_t = 2.6
		sfx_requested.emit("brownout")
		say("[!] EMERGENCY SCRAM — core stress hit 100%%! Overdrive cut, Loco integrity -12%%, 15s lockout.")
		state_changed.emit()


func _carriage_target_temp(i: int) -> float:
	var c: Dictionary = carriages[i]
	var outside: float = float(weather_state.get("temp_c", -35))
	var pw: int = int(c["power"])
	var cond: float = float(c["condition"]) / 100.0
	var base: float = 6.0 + float(pw) * 2.2 + (cond - 0.5) * 6.0 + float(i) * 0.45
	base += 0.16 * (outside + 35.0)
	base += (float(res.get("heat", 50.0)) - 50.0) * 0.05
	# Insulation upgrades hold heat
	var ups: Array = c["upgrades"]
	if ups.size() > 0 and bool(ups[0]["bought"]) and String(c["id"]) in ["rear", "loco"]:
		base += 3.0
	# Kinetic bogie heat actuators — motion makes heat; the tail loses it first when slow/stopped
	var spd: float = throttle_cur
	var kinetic: float = 0.0
	if i <= 3:
		if spd < 0.08:
			kinetic = -24.0
		elif spd < 0.75:
			kinetic = -7.0
		else:
			kinetic = 2.0 + 2.5 * clampf((spd - 1.0) / 0.65, 0.0, 1.0)
	else:
		if spd < 0.08:
			kinetic = -3.5
		elif spd < 0.75:
			kinetic = -1.5
		else:
			kinetic = 1.5 + 1.5 * clampf((spd - 1.0) / 0.65, 0.0, 1.0)
	if i >= 8:
		base += 3.0 # direct reactor heat for Exec / Loco
	base += kinetic
	if overdrive_on:
		base += 14.0
	if i < radiator_boost.size():
		base += radiator_boost[i]
	return base


func _tick_thermal(dt: float) -> void:
	var n: int = carriages.size()
	if n == 0:
		return
	var k: float = 1.0 - exp(-dt * 0.10)
	for i in range(n):
		var cur: float = float(carriages[i].get("temp", 12.0))
		carriages[i]["temp"] = cur + (_carriage_target_temp(i) - cur) * k
	# Neighbour conduction through open gangways (sealed bulkheads block it completely)
	var kc: float = minf(0.5, dt * 0.16)
	var snap: Array[float] = []
	for i in range(n):
		snap.append(float(carriages[i]["temp"]))
	for j in range(n - 1):
		if is_bulkhead_sealed(j):
			continue
		var flow: float = (snap[j] - snap[j + 1]) * kc
		carriages[j]["temp"] = float(carriages[j]["temp"]) - flow
		carriages[j + 1]["temp"] = float(carriages[j + 1]["temp"]) + flow
	if sandbox:
		for i in range(n):
			if float(carriages[i]["temp"]) < 10.0:
				carriages[i]["temp"] = lerpf(float(carriages[i]["temp"]), 10.0, minf(1.0, dt * 0.8))
				if float(carriages[i]["temp"]) < 4.0:
					carriages[i]["temp"] = 4.0
		return
	# Consequences (normal mode only)
	var cold_n: int = 0
	var frz_n: int = 0
	var worst_i: int = -1
	for i in range(n):
		var tv: float = float(carriages[i]["temp"])
		if tv < -15.0:
			frz_n += 1
			if worst_i < 0 or tv < float(carriages[worst_i]["temp"]):
				worst_i = i
		elif tv < -4.0:
			cold_n += 1
			if worst_i < 0 or tv < float(carriages[worst_i]["temp"]):
				worst_i = i
	if cold_n + frz_n > 0:
		health = clampf(health - dt * (0.035 * float(cold_n) + 0.09 * float(frz_n)), 0.0, 100.0)
		res["morale"] = clampf(float(res["morale"]) - dt * (0.03 * float(cold_n) + 0.07 * float(frz_n)), 0.0, 100.0)
		_thermal_warn_cd -= dt
		if not _thermal_was_cold or _thermal_warn_cd <= 0.0:
			_thermal_warn_cd = 45.0
			var wc: Dictionary = carriages[worst_i]
			say("[!] %s is %s — cold carriages are draining health and morale. Seal bulkheads, add power, or speed up." % [wc["short"], format_temp(float(wc["temp"]))])
		_thermal_was_cold = true
	else:
		_thermal_was_cold = false


func total_power() -> int:
	var total: int = 0
	for c in carriages:
		total += int(c["power"])
	return total


func is_brownout() -> bool:
	return total_power() > grid_capacity() and not sandbox


func get_crew_stats(car_id: String) -> Dictionary:
	var assigned: int = 0
	for n in npcs:
		if n["car"] == car_id:
			assigned += 1
	var base: int = 0
	for d in GameData.NPC_DEFS:
		if d["car"] == car_id:
			base += 1
	base = maxi(1, base)
	var delta: int = assigned - base
	var mult: float = clampf(1.0 + float(delta) * 0.08, 0.72, 1.48)
	return {"assigned": assigned, "base": base, "delta": delta, "mult": mult, "pct": int(round((mult - 1.0) * 100.0))}


func can_afford(cost: Dictionary) -> bool:
	if sandbox:
		return true
	for k in cost.keys():
		if float(res.get(k, 0.0)) < float(cost[k]):
			return false
	return true


func apply_res(r: Dictionary) -> void:
	for k in r.keys():
		res[k] = clampf(float(res.get(k, 0.0)) + float(r[k]), 0.0, 100.0)


func apply_faction(f: Dictionary) -> void:
	for k in f.keys():
		factions[k] = clampf(float(factions.get(k, 50.0)) + float(f[k]), 0.0, 100.0)


func set_throttle(v: float) -> void:
	if v > 0.0 and turb_emergency_lock:
		sfx_requested.emit("deny")
		say("Emergency brake lock — %s active (%ds)." % [turb_cause_label if turb_cause_label != "" else "turbulence", int(ceil(turb_time_left))])
		state_changed.emit()
		return
	var was_stopped: bool = (throttle == 0.0)
	if v == 0.0:
		if throttle != 0.0:
			resume_throttle = throttle if throttle > 0.0 else 1.0
			stop_left = GameData.STOP_AUTO_RESUME
		throttle = 0.0
		sfx_requested.emit("brake")
		say("Brakes applied — bogie actuators offline, cryo-seize in 5:00. Rear freezes first.")
	else:
		throttle = v
		resume_throttle = v
		stop_left = 0.0
		if was_stopped:
			sfx_requested.emit("horn")
		sfx_requested.emit("throttle")
	state_changed.emit()


func run_carriage_action(car_idx: int) -> void:
	if car_idx < 0 or car_idx >= carriages.size():
		return
	var c: Dictionary = carriages[car_idx]
	var a: Dictionary = c["action"]
	var cost: Dictionary = a.get("cost", {})
	if not can_afford(cost):
		sfx_requested.emit("deny")
		say("Not enough supplies for: %s." % a["label"])
		state_changed.emit()
		return
	if not sandbox:
		for k in cost.keys():
			res[k] = clampf(float(res[k]) - float(cost[k]), 0.0, 100.0)
	apply_res(a.get("gain", {}))
	apply_faction(a.get("faction", {}))
	if a.has("cond"):
		c["condition"] = clampf(float(c["condition"]) + float(a["cond"]), 0.0, 100.0)
	if c["id"] == "engineering":
		for x in carriages:
			x["condition"] = clampf(float(x["condition"]) + 4.0, 0.0, 100.0)
	if c["id"] == "loco":
		speed_boost = 18.0
	if c["id"] == "medical":
		pop = minf(8600.0, pop + 26.0)
	flags["action_%s" % c["id"]] = true
	counters["actions"] = int(counters["actions"]) + 1
	sfx_requested.emit("steam" if c["id"] == "loco" else "confirm")
	say("%s: %s." % [c["short"], a["label"]])
	state_changed.emit()


func repair_carriage(car_idx: int) -> void:
	if car_idx < 0 or car_idx >= carriages.size():
		return
	var c: Dictionary = carriages[car_idx]
	if float(res["parts"]) < 8.0 and not sandbox:
		sfx_requested.emit("deny")
		say("Repair needs 8 parts. Forge more in Industrial.")
		state_changed.emit()
		return
	if not sandbox:
		res["parts"] = clampf(float(res["parts"]) - 8.0, 0.0, 100.0)
	c["condition"] = clampf(float(c["condition"]) + 20.0, 0.0, 100.0)
	factions["guild"] = clampf(float(factions["guild"]) + 2.0, 0.0, 100.0)
	flags["repair_%s" % c["id"]] = true
	counters["repairs"] = int(counters["repairs"]) + 1
	sfx_requested.emit("repair")
	say("%s repaired to %d%%." % [c["short"], int(round(c["condition"]))])
	state_changed.emit()


func buy_upgrade(car_idx: int, up_idx: int) -> void:
	var c: Dictionary = carriages[car_idx]
	var u: Dictionary = c["upgrades"][up_idx]
	if bool(u["bought"]):
		return
	var cost: float = float(u["cost"])
	if float(res["parts"]) < cost and not sandbox:
		sfx_requested.emit("deny")
		say("%s needs %d parts." % [u["name"], int(cost)])
		state_changed.emit()
		return
	if not sandbox:
		res["parts"] = clampf(float(res["parts"]) - cost, 0.0, 100.0)
	u["bought"] = true
	counters["upgrades"] = int(counters["upgrades"]) + 1
	flags["upgrade_bought"] = true
	if c["id"] == "rear":
		factions["rear"] = clampf(float(factions["rear"]) + 6.0, 0.0, 100.0)
	elif c["id"] == "residential":
		factions["commons"] = clampf(float(factions["commons"]) + 5.0, 0.0, 100.0)
	elif c["id"] == "engineering":
		factions["guild"] = clampf(float(factions["guild"]) + 5.0, 0.0, 100.0)
	sfx_requested.emit("upgrade")
	say("Built: %s (%s)." % [u["name"], c["short"]])
	state_changed.emit()


func set_power(car_idx: int, delta_p: int) -> void:
	var c: Dictionary = carriages[car_idx]
	c["power"] = clampi(int(c["power"]) + delta_p, 0, 3)
	sfx_requested.emit("power")
	state_changed.emit()


func set_policy(key: String, opt_id: String) -> void:
	if String(policies.get(key, "")) == opt_id or policy_cd > 0.0:
		return
	policies[key] = opt_id
	policy_cd = 15.0
	flags["policy_changed"] = true
	flags["policy_%s" % key] = true
	res["order"] = clampf(float(res["order"]) - 1.0, 0.0, 100.0)
	var pname: String = key
	var olabel: String = opt_id
	for p in GameData.POLICIES:
		if p["key"] == key:
			pname = p["name"]
			for o in p["options"]:
				if o["id"] == opt_id:
					olabel = o["label"]
	sfx_requested.emit("decree")
	say("Decree — %s: %s." % [pname, olabel])
	state_changed.emit()


func reassign_npc_role(npc_id: String, role_key: String) -> void:
	var def: Dictionary = GameData.get_default_npc(npc_id)
	if def.is_empty():
		return
	var target: Dictionary = {}
	for n in npcs:
		if n["id"] == npc_id:
			target = n
			break
	if target.is_empty():
		return
	if role_key == "__default__":
		target["role"] = def["role"]
		target["car"] = def["car"]
		target["floor"] = def["floor"]
		target["role_id"] = ""
	else:
		var found: Dictionary = {}
		for r in GameData.ROLE_CATALOG:
			if r["id"] == role_key:
				found = r
				break
		if found.is_empty():
			return
		target["role"] = found["title"]
		target["car"] = found["car"]
		target["floor"] = found["floor"]
		target["role_id"] = found["id"]
	var ci: int = find_car_idx(target["car"])
	var max_fx: float = 0.56 if target["car"] == "loco" else 0.78
	var safe_fx: float = clampf(float(def["fx"]), 0.20, max_fx)
	target["x"] = ci * GameData.CAR_LEN + safe_fx * GameData.CAR_LEN
	target["pause_t"] = 0.5
	sfx_requested.emit("confirm")
	say("Reassigned %s → %s (%s, %s deck)." % [target["name"], target["role"], carriages[ci]["short"], "upper" if int(target["floor"]) == 1 else "lower"])
	state_changed.emit()


func reset_all_roles() -> void:
	var changed: int = 0
	for n in npcs:
		var def: Dictionary = GameData.get_default_npc(n["id"])
		if def.is_empty():
			continue
		if n["role"] != def["role"] or n["car"] != def["car"] or int(n["floor"]) != int(def["floor"]):
			n["role"] = def["role"]
			n["car"] = def["car"]
			n["floor"] = def["floor"]
			n["role_id"] = ""
			var ci: int = find_car_idx(n["car"])
			n["x"] = ci * GameData.CAR_LEN + float(def["fx"]) * GameData.CAR_LEN
			changed += 1
	if changed > 0:
		sfx_requested.emit("confirm")
		say("Restored all passengers to their original posts.")
		state_changed.emit()


func interact_loco_object(obj_id: String) -> void:
	var loco_idx: int = find_car_idx("loco")
	var loco: Dictionary = carriages[loco_idx]
	match obj_id:
		"reactor_overdrive":
			run_carriage_action(loco_idx)
			if speed_boost > 0.0:
				sfx_requested.emit("horn")
		"coolant_valve":
			if loco_valve_cd > 0.0:
				sfx_requested.emit("deny")
				say("Cryo-coolant manifold recharging (%ds)." % int(ceil(loco_valve_cd)))
				return
			if float(res["water"]) < 2.0 and not sandbox:
				sfx_requested.emit("deny")
				say("Coolant flush requires 2 water.")
				return
			if not sandbox:
				res["water"] = clampf(float(res["water"]) - 2.0, 0.0, 100.0)
			loco_valve_spin_t = 2.6
			loco_valve_cd = 12.0
			loco["condition"] = clampf(float(loco["condition"]) + 6.0, 0.0, 100.0)
			res["heat"] = clampf(float(res["heat"]) + 4.0, 0.0, 100.0)
			flags["action_loco"] = true
			sfx_requested.emit("steam")
			say("Cryo-coolant flushed — reactor stabilized (+6% core, +4 heat).")
		"breaker_panel":
			var tp: int = total_power()
			var cap_b: int = grid_capacity()
			flags["action_loco"] = true
			if tp > cap_b and not sandbox:
				var excess: int = tp - cap_b
				for c in carriages:
					if excess <= 0 or c["id"] == "loco" or int(c["power"]) <= 0:
						continue
					var take: int = mini(int(c["power"]), excess)
					c["power"] = int(c["power"]) - take
					excess -= take
				sfx_requested.emit("power")
				say("Master Breakers tripped — shed excess load down to %d/%d." % [cap_b, cap_b])
			else:
				sfx_requested.emit("power")
				say("Grid Master Breakers — load %d/%d nominal." % [tp, cap_b])
		"diagnostic_bench":
			loco_scan_t = 3.2
			flags["action_loco"] = true
			sfx_requested.emit("confirm")
			if float(loco["condition"]) < 95.0 and (float(res["parts"]) >= 4.0 or sandbox):
				if not sandbox:
					res["parts"] = clampf(float(res["parts"]) - 4.0, 0.0, 100.0)
				loco["condition"] = clampf(float(loco["condition"]) + 8.0, 0.0, 100.0)
				flags["repair_loco"] = true
				say("50 Hz Core tuned (+8%% integrity) — now %d%%." % int(round(loco["condition"])))
			else:
				say("Diagnostics: %s · Core %d%% · Load %d/%d." % ["50.0 Hz NOMINAL" if float(loco["condition"]) >= 50.0 else "DRIFT", int(round(loco["condition"])), total_power(), grid_capacity()])
		"work_bench":
			var before: float = float(loco["condition"])
			repair_carriage(loco_idx)
			if float(loco["condition"]) > before:
				loco_spark_t = 1.8
		"throttle_quadrant":
			flags["action_loco"] = true
			var seq: Array[float] = [0.0, 0.45, 1.0, 1.65]
			var next_idx: int = 0
			for i in range(seq.size()):
				if absf(seq[i] - throttle) < 0.05:
					next_idx = (i + 1) % seq.size()
					break
			set_throttle(seq[next_idx])
		"foghorn_pull":
			loco_horn_pull_t = 1.6
			flags["action_loco"] = true
			sfx_requested.emit("horn")
			if loco_horn_day != day:
				loco_horn_day = day
				res["morale"] = clampf(float(res["morale"]) + 1.0, 0.0, 100.0)
				say("The Eternal Engine foghorn thunders across the frozen line (+1 morale).")
			else:
				say("The Eternal Engine foghorn thunders across the frozen line.")
		"headlight_switch":
			headlight_mode = (headlight_mode + 1) % 3
			flags["action_loco"] = true
			sfx_requested.emit("power")
			var labels: Array[String] = ["STANDARD", "HIGH BEAM", "AMBER FOG"]
			say("Prow Searchlights: %s." % labels[headlight_mode])
		"tannoy_mic":
			if loco_tannoy_cd > 0.0:
				sfx_requested.emit("deny")
				say("PA Broadcast cooling down (%ds)." % int(ceil(loco_tannoy_cd)))
				return
			loco_tannoy_t = 5.5
			loco_tannoy_cd = 20.0
			flags["action_loco"] = true
			res["morale"] = clampf(float(res["morale"]) + 3.0, 0.0, 100.0)
			res["order"] = clampf(float(res["order"]) + 2.0, 0.0, 100.0)
			sfx_requested.emit("alert")
			say("Bridge PA: \"Hold steady, Meridian. The Engine endures.\" (+3 morale, +2 order).")
		"nav_map":
			loco_scan_t = 3.0
			flags["action_loco"] = true
			sfx_requested.emit("biome")
			var bh: Dictionary = get_biome_hud()
			var wx_lbl: String = String(weather_state.get("label", "Snowfall"))
			var wx_tc: int = int(weather_state.get("temp_c", -30))
			say("World Loop: %.1f/%.0f km · %s (%s) · %s, %d°C." % [distance, GameData.GOAL_KM, bh["label"], bh["landmark_name"], wx_lbl, wx_tc])
	state_changed.emit()


func open_chapter_event(idx: int, kind: String) -> void:
	if idx < 0 or idx >= GameData.CHAPTERS.size():
		return
	phase = "intro" if kind == "intro" else "climax"
	if kind == "climax":
		sfx_requested.emit("chapter")
	var ch: Dictionary = GameData.CHAPTERS[idx]
	var ev: Dictionary = ch["intro"].duplicate(true) if kind == "intro" else ch["climax"].duplicate(true)
	if kind == "climax" and idx == 2 and bool(flags.get("inquiry", false)) and ev.has("body_inquiry"):
		ev["body"] = ev["body_inquiry"]
	if kind == "intro" and idx == 4 and bool(flags.get("evidence", false)) and ev.has("body_evidence"):
		ev["body"] = ev["body_evidence"]
	raise_event(ev, kind)


func raise_event(ev: Dictionary, kind: String) -> void:
	active_event = ev
	active_event_kind = kind
	event_left = 20.0
	sfx_requested.emit("alert")
	event_raised.emit(ev, kind)


func apply_event_choice(idx: int) -> void:
	if active_event.is_empty():
		return
	var choices: Array = active_event.get("choices", [])
	if idx < 0 or idx >= choices.size():
		return
	var c: Dictionary = choices[idx]
	if c.has("locked_flag") and not bool(flags.get(String(c["locked_flag"]), false)):
		return
	apply_res(c.get("res", {}))
	apply_faction(c.get("faction", {}))
	if c.has("pop"):
		pop = maxf(0.0, pop + float(c["pop"]))
	if c.has("cond_all"):
		var cd: float = float(c["cond_all"])
		for car in carriages:
			car["condition"] = clampf(float(car["condition"]) + cd, 0.0, 100.0)
	if c.has("flag"):
		flags[String(c["flag"])] = true
	sfx_requested.emit("confirm")
	say("\"%s\" — the train feels it." % c["label"])

	var was_final: bool = bool(active_event.get("final", false))
	var kind: String = active_event_kind
	active_event = {}
	active_event_kind = ""
	event_closed.emit()

	if was_final:
		var ending: String = String(c.get("ending", "The Eternal Journey"))
		if ending == "The Eternal Journey" and float(res["order"]) >= 68.0 and float(factions["directorate"]) >= 62.0:
			ending = "The Iron Order"
		if ending == "The People's Train" and float(factions["rear"]) < 30.0:
			ending = "The Broken Meridian"
		if sandbox:
			phase = "done"
			say("The decision is made — but in Sandbox the Meridian keeps rolling.")
		else:
			ending_title = ending
			over_reason = "ending"
			phase = "done"
	elif kind == "intro":
		phase = "objectives"
		say("%s — objectives in the Story tab." % GameData.CHAPTERS[chapter_idx]["title"])
	elif kind == "climax":
		chapter_idx += 1
		sfx_requested.emit("chapter")
		if chapter_idx < GameData.CHAPTERS.size():
			open_chapter_event(chapter_idx, "intro")
	state_changed.emit()


func check_objective(obj_id: String) -> bool:
	match obj_id:
		"mara": return bool(flags.get("talk_mara", false))
		"rear": return bool(flags.get("visit_rear", false))
		"loco": return bool(flags.get("action_loco", false)) or bool(flags.get("repair_loco", false))
		"decree": return bool(flags.get("policy_changed", false))
		"nia": return bool(flags.get("talk_nia", false))
		"sef": return bool(flags.get("talk_sef", false))
		"food": return bool(flags.get("action_agri", false)) or float(res["food"]) >= 58.0
		"med": return bool(flags.get("visit_medical", false))
		"roxy": return bool(flags.get("talk_roxy", false))
		"ilya": return bool(flags.get("talk_ilya", false))
		"parts": return float(res["parts"]) >= 35.0
		"tomas": return bool(flags.get("talk_tomas", false))
		"voss": return bool(flags.get("talk_voss", false))
		"juno": return bool(flags.get("talk_juno", false))
		"ally":
			var any_high: bool = false
			var all_ok: bool = true
			for k in factions.keys():
				if float(factions[k]) >= 65.0:
					any_high = true
				if float(factions[k]) < 38.0:
					all_ok = false
			return any_high or all_ok
		"move": return bool(flags.get("policy_movement", false))
		"leaders":
			var cnt: int = 0
			for f in ["talk_voss", "talk_mara", "talk_nia", "talk_juno", "talk_roxy"]:
				if bool(flags.get(f, false)):
					cnt += 1
			return cnt >= 3
		"reactor": return float(get_car("loco")["condition"]) >= 55.0
		"spirit": return float(res["morale"]) >= 55.0 or float(res["order"]) >= 55.0
		"exec": return bool(flags.get("visit_exec", false))
	return false


func trigger_turbulence(forced_sev: String = "", forced_cause: String = "") -> void:
	if sandbox:
		return
	if not catastrophe_events and forced_sev == "":
		return
	var roll: Dictionary = DynamicEvents.roll_turbulence_event(weather_id, current_sector_label, forced_sev, forced_cause)
	turb_severity = String(roll["severity"])
	turb_cause_id = String(roll["cause_id"])
	turb_cause_label = String(roll["cause_label"])
	turb_duration = float(roll["duration"])
	turb_time_left = turb_duration
	turb_intensity = 0.25
	turb_emergency_lock = (turb_severity == "severe")
	if not sandbox:
		for c in carriages:
			c["condition"] = clampf(float(c["condition"]) - float(roll["wear_hit"]), 0.0, 100.0)
		res["morale"] = clampf(float(res["morale"]) - float(roll["morale_hit"]), 0.0, 100.0)
	if turb_severity == "severe":
		if started:
			spawn_hazard("")
		if throttle > 0.0:
			resume_throttle = throttle
		throttle = 0.0
		stop_left = maxf(stop_left, 22.0)
		sfx_requested.emit("turbulenceSevere")
	else:
		sfx_requested.emit("turbulenceMild")
	say(String(roll["headline"]))
	state_changed.emit()


func tick(dt: float) -> void:
	# Drift biome gently on title screen
	if not started:
		_biome_manual_shift += dt * 0.22
		_last_biome_blend = _compute_biome_blend(0.0)
		return
	if paused or over_reason != "":
		return

	# Auto-resolve countdown on floating decision event
	if not active_event.is_empty():
		event_left = maxf(0.0, event_left - dt)
		if event_left <= 0.0:
			var choices: Array = active_event.get("choices", [])
			var pick_i: int = 0
			for i in range(choices.size()):
				var ch: Dictionary = choices[i]
				if not (ch.has("locked_flag") and not bool(flags.get(String(ch["locked_flag"]), false))):
					pick_i = i
					break
			apply_event_choice(pick_i)

	_tick_prop_cooldowns(dt)
	if not active_inspection.is_empty():
		var ox: float = float(active_inspection.get("origin_x", player_x))
		var oz: float = float(active_inspection.get("origin_z", player_z))
		var ofl: int = int(active_inspection.get("origin_floor", floor_idx))
		if floor_idx != ofl or Vector2(player_x - ox, player_z - oz).length() > 0.55:
			active_inspection = {}
		else:
			return
	if dialogue_npc_id != "" or active_log_id != "":
		return

	time_elapsed += dt
	loco_valve_spin_t = maxf(0.0, loco_valve_spin_t - dt)
	loco_valve_cd = maxf(0.0, loco_valve_cd - dt)
	loco_horn_pull_t = maxf(0.0, loco_horn_pull_t - dt)
	loco_tannoy_t = maxf(0.0, loco_tannoy_t - dt)
	loco_tannoy_cd = maxf(0.0, loco_tannoy_cd - dt)
	loco_scan_t = maxf(0.0, loco_scan_t - dt)
	loco_spark_t = maxf(0.0, loco_spark_t - dt)
	if policy_cd > 0.0:
		policy_cd = maxf(0.0, policy_cd - dt)

	# Track current carriage & visit flags
	var cur_car_i: int = get_player_car_idx()
	if _last_car_idx >= 0 and _last_car_idx != cur_car_i:
		sfx_requested.emit("couple")
	_last_car_idx = cur_car_i
	flags["visit_%s" % carriages[cur_car_i]["id"]] = true

	# Wander NPCs within their assigned carriages (Loco strictly clamped by reactor core!)
	for n in npcs:
		if float(n["pause_t"]) > 0.0:
			n["pause_t"] = float(n["pause_t"]) - dt
			continue
		var ci: int = find_car_idx(n["car"])
		var lo: float = ci * GameData.CAR_LEN + 2.2
		var hi: float = (ci * GameData.CAR_LEN + GameData.CAR_LEN * 0.56) if n["car"] == "loco" else ((ci + 1) * GameData.CAR_LEN - 2.2)
		n["x"] = float(n["x"]) + float(n["dir"]) * 1.25 * dt
		n["phase"] = float(n["phase"]) + dt * 7.0
		if float(n["x"]) < lo:
			n["x"] = lo
			n["dir"] = 1.0
			n["pause_t"] = 1.0 + randf() * 2.5
		elif float(n["x"]) > hi:
			n["x"] = hi
			n["dir"] = -1.0
			n["pause_t"] = 1.0 + randf() * 2.5
		if randf() < dt * 0.08:
			n["pause_t"] = 1.0 + randf() * 3.0

	# Continent biome sync & transition
	_last_biome_blend = _compute_biome_blend(distance)
	var cur_rev: int = get_revolution()
	var rev_completed: int = 0
	if cur_rev > _prev_revolution:
		rev_completed = _prev_revolution
		_prev_revolution = cur_rev
	var b_id: String = _last_biome_blend["id"]
	if b_id != _prev_biome_id:
		_prev_biome_id = b_id
		sfx_requested.emit("biome")
		var cont: Dictionary = GameData.CONTINENTS[b_id]
		weather_state = DynamicEvents.roll_dynamic_weather(cont, weather_id)
		weather_id = String(weather_state["id"])
		weather_t = 30.0 + randf() * 24.0
		weather_changed.emit(weather_id)
		landmark_entered.emit({
			"icon": cont["icon"],
			"name": cont["name"],
			"region": cont["region"],
			"landmark": cont["landmark_name"],
			"tagline": cont["landmark_tagline"],
		})
		if rev_completed > 0:
			sfx_requested.emit("horn")
			say("Rev %d complete! Entering Rev %d — %s (%s, %d°C)." % [rev_completed, cur_rev, cont["name"], weather_state["label"], int(weather_state["temp_c"])])
		else:
			say("Entering %s — Landmark: %s (%s, %d°C)." % [cont["name"], cont["landmark_name"], weather_state["label"], int(weather_state["temp_c"])])
	elif rev_completed > 0:
		sfx_requested.emit("horn")
		say("Global Revolution %d complete — all 7 continents crossed! Entering Revolution %d." % [rev_completed, cur_rev])

	# Dynamic continent-aware weather changes
	weather_t -= dt
	if weather_t <= 0.0:
		var cont_w: Dictionary = GameData.CONTINENTS[b_id]
		weather_state = DynamicEvents.roll_dynamic_weather(cont_w, weather_id)
		weather_id = String(weather_state["id"])
		weather_t = 32.0 + randf() * 26.0
		weather_changed.emit(weather_id)
		say(String(weather_state["forecast"]))

	# Stopped auto-resume
	if throttle == 0.0 and stop_left > 0.0:
		stop_left -= dt
		if stop_left <= 0.0:
			stop_left = 0.0
			throttle = resume_throttle if resume_throttle > 0.0 else 1.0
			say("Auto-resume — the Meridian rolls again at %s." % ("cruise" if throttle == 1.0 else ("slow" if throttle < 1.0 else "fast")))

	# Turbulence envelope & random rolls
	if turb_severity != "none":
		turb_time_left = maxf(0.0, turb_time_left - dt)
		var elapsed: float = turb_duration - turb_time_left
		var attack: float = clampf(elapsed / 0.7, 0.0, 1.0)
		var release: float = clampf(turb_time_left / 1.4, 0.0, 1.0)
		turb_intensity = minf(attack, release)
		if turb_time_left <= 0.0:
			var was_sev: bool = (turb_severity == "severe")
			turb_severity = "none"
			turb_cause_id = ""
			turb_cause_label = ""
			turb_intensity = 0.0
			turb_emergency_lock = false
			turb_next_in = 26.0 + randf() * 28.0
			if was_sev:
				say("Turbulence cleared — brakes unlocked. You may resume throttle.")
	elif catastrophe_events and not sandbox and throttle_cur > 0.08:
		turb_next_in -= dt
		if turb_next_in <= 0.0:
			trigger_turbulence()

	var brake_rate: float = 2.8 if (turb_severity == "severe" and throttle == 0.0) else 0.9
	throttle_cur += (throttle - throttle_cur) * (1.0 - exp(-dt * brake_rate))
	if absf(throttle - throttle_cur) < 0.004:
		throttle_cur = throttle
	steam_t += dt * throttle_cur

	_tick_reactor(dt)
	_tick_interactive(dt)
	_tick_thermal(dt)
	_tick_medical_sickness(dt)

	# Stopped health drain in normal mode
	if throttle == 0.0 and not sandbox:
		health = clampf(health - dt * GameData.STOP_HEALTH_DRAIN_PER_SEC, 0.0, 100.0)

	# Systems economy
	var brownout_now: bool = is_brownout()
	if brownout_now and not _prev_brownout:
		sfx_requested.emit("brownout")
	_prev_brownout = brownout_now

	var labour_mult: float = 1.16 if policies["labour"] == "conscription" else (0.88 if policies["labour"] == "rest" else 1.0)
	var eff = func(car_id: String) -> float:
		var c: Dictionary = get_car(car_id)
		var pw: int = int(c["power"])
		var pm: float = 0.15 if pw == 0 else (0.6 if pw == 1 else (1.0 if pw == 2 else 1.35))
		return pm * (0.35 + float(c["condition"]) / 130.0) * (0.65 if brownout_now else 1.0) * labour_mult * float(get_crew_stats(car_id)["mult"]) * sickness_work_penalty(car_id)
	var up = func(car_id: String, idx: int) -> float:
		var c: Dictionary = get_car(car_id)
		return 1.0 if (bool(c["upgrades"][idx]["bought"]) and int(c["power"]) > 0) else 0.0

	var loco_eff: float = eff.call("loco")
	var mild_drag: float = (1.0 - 0.14 * turb_intensity) if turb_severity == "mild" else 1.0
	pace = (0.075 + 0.115 * loco_eff) * (1.7 if speed_boost > 0.0 else 1.0) * float(weather_state.get("speed_mult", 1.0)) * (1.0 + 0.12 * up.call("loco", 1)) * throttle_cur * mild_drag
	distance += pace * dt
	visual_speed_mps = visual_speed_for(throttle_cur, pace)
	visual_scroll_m += visual_speed_mps * dt
	day = 1 + int(floor(distance / 88.0))
	if speed_boost > 0.0:
		speed_boost = maxf(0.0, speed_boost - dt)

	var exec_d: float = float(get_crew_stats("exec")["delta"])
	var home_d: float = float(get_crew_stats("residential")["delta"])
	var rear_d: float = float(get_crew_stats("rear")["delta"])
	var eng_d: float = float(get_crew_stats("engineering")["delta"])

	var ration_food: float = 0.07 if policies["ration"] == "austerity" else (-0.05 if policies["ration"] == "equal" else 0.0)
	res["food"] = clampf(float(res["food"]) + (0.68 * eff.call("agri") * (1.0 + 0.3 * up.call("agri", 0) + 0.2 * up.call("agri", 1)) - 0.62 + ration_food) * dt, 0.0, 100.0)
	res["water"] = clampf(float(res["water"]) + (0.66 * eff.call("water") * (1.0 + 0.3 * up.call("water", 0) + 0.2 * up.call("water", 1)) - 0.55) * dt, 0.0, 100.0)
	res["heat"] = clampf(float(res["heat"]) + (0.50 * loco_eff + 0.15 * eff.call("engineering") + 0.10 * up.call("loco", 0) + 0.06 * up.call("rear", 0) - 0.68 - float(weather_state.get("heat_drain", 0.0))) * dt, 0.0, 100.0)
	res["medicine"] = clampf(float(res["medicine"]) + (0.18 * eff.call("medical") * (1.0 + 0.6 * up.call("medical", 0)) - 0.16) * dt, 0.0, 100.0)
	res["parts"] = clampf(float(res["parts"]) + (0.38 * eff.call("industrial") * (1.0 + 0.3 * up.call("industrial", 0) + 0.2 * up.call("industrial", 1)) - 0.14) * dt, 0.0, 100.0)

	var avg_fac: float = 0.0
	for k in factions.keys():
		avg_fac += float(factions[k])
	avg_fac /= 5.0
	var shortage: float = (1.0 if float(res["food"]) < 25.0 else 0.0) + (1.0 if float(res["water"]) < 25.0 else 0.0) + (1.0 if float(res["heat"]) < 25.0 else 0.0)
	var pol_morale: float = (0.035 if policies["ration"] == "equal" else (-0.045 if policies["ration"] == "austerity" else 0.0)) \
		+ (0.03 if policies["movement"] == "open" else (-0.035 if policies["movement"] == "curfew" else 0.0)) \
		+ (0.035 if policies["labour"] == "rest" else (-0.04 if policies["labour"] == "conscription" else 0.0)) \
		+ 0.02 * up.call("residential", 0) + 0.015 * up.call("rear", 1) + 0.015 * up.call("agri", 1) \
		+ home_d * 0.014 + rear_d * 0.01 + exec_d * 0.005 + float(weather_state.get("morale_delta", 0.0))
	res["morale"] = clampf(float(res["morale"]) + ((avg_fac - 50.0) * 0.006 - shortage * 0.16 + pol_morale) * dt, 0.0, 100.0)

	var pol_order: float = (0.04 if policies["movement"] == "curfew" else (-0.03 if policies["movement"] == "open" else 0.0)) \
		+ 0.02 * up.call("exec", 0) + 0.015 * up.call("security", 0) + 0.015 * up.call("exec", 1) + exec_d * 0.014
	res["order"] = clampf(float(res["order"]) + ((float(res["morale"]) - 48.0) * 0.008 + 0.18 * eff.call("security") - 0.16 + pol_order) * dt, 0.0, 100.0)

	# Decree faction drift
	if policies["ration"] == "equal":
		factions["commons"] = clampf(float(factions["commons"]) + 0.02 * dt, 0.0, 100.0)
		factions["rear"] = clampf(float(factions["rear"]) + 0.02 * dt, 0.0, 100.0)
		factions["directorate"] = clampf(float(factions["directorate"]) - 0.015 * dt, 0.0, 100.0)
	elif policies["ration"] == "austerity":
		factions["commons"] = clampf(float(factions["commons"]) - 0.015 * dt, 0.0, 100.0)
		factions["rear"] = clampf(float(factions["rear"]) - 0.015 * dt, 0.0, 100.0)
	if policies["movement"] == "open":
		factions["rear"] = clampf(float(factions["rear"]) + 0.015 * dt, 0.0, 100.0)
		factions["directorate"] = clampf(float(factions["directorate"]) - 0.01 * dt, 0.0, 100.0)
	elif policies["movement"] == "curfew":
		factions["directorate"] = clampf(float(factions["directorate"]) + 0.015 * dt, 0.0, 100.0)
		factions["rear"] = clampf(float(factions["rear"]) - 0.02 * dt, 0.0, 100.0)
	if policies["labour"] == "conscription":
		factions["commons"] = clampf(float(factions["commons"]) - 0.02 * dt, 0.0, 100.0)
		factions["guild"] = clampf(float(factions["guild"]) + 0.01 * dt, 0.0, 100.0)
	elif policies["labour"] == "rest":
		factions["commons"] = clampf(float(factions["commons"]) + 0.015 * dt, 0.0, 100.0)
	if rear_d > 0.0:
		factions["rear"] = clampf(float(factions["rear"]) + rear_d * 0.008 * dt, 0.0, 100.0)

	# Carriage wear
	var wear_mult: float = clampf(1.0 - 0.35 * up.call("engineering", 0) - maxf(0.0, eng_d) * 0.06, 0.45, 1.2) * float(weather_state.get("wear_mult", 1.0))
	for c in carriages:
		var baf: float = 0.6 if (c["id"] == "loco" and bool(c["upgrades"][1]["bought"])) else 1.0
		c["condition"] = clampf(float(c["condition"]) - dt * (0.025 + float(c["power"]) * 0.013) * wear_mult * baf, 0.0, 100.0)

	if float(res["food"]) <= 1.0 or float(res["water"]) <= 1.0 or float(res["heat"]) <= 1.0:
		pop = maxf(0.0, pop - dt * 14.0)
	elif float(res["morale"]) > 55.0 and float(res["food"]) > 40.0:
		pop = minf(8600.0, pop + dt * 1.2)

	if sandbox:
		_apply_sandbox_sustain(dt, false)
		over_reason = ""
	else:
		var loco_c: Dictionary = get_car("loco")
		if float(loco_c["condition"]) <= 1.0:
			over_reason = "The reactor failed. The Meridian slowed, shuddered, and stopped — and the cold came in through every seam."
		elif pop < 5200.0:
			over_reason = "Too many bunks stand empty. There are no longer enough hands to run a civilisation, only enough to mourn one."
		elif float(res["order"]) <= 1.0:
			over_reason = "The couplings were cut in the night. By dawn the Meridian was three trains, then none."
		elif float(res["morale"]) <= 1.0:
			over_reason = "No one reported for their shift. Then no one reported for anything. A train of 8,000 people, silent."
		elif health <= 0.0:
			over_reason = "The Meridian stood still too long. Bearings cryo-seized to the rails, ram-condensers choked, and the tail froze first."

	# Story progression
	if over_reason == "" and active_event.is_empty() and phase == "objectives" and chapter_idx < GameData.CHAPTERS.size():
		var ch: Dictionary = GameData.CHAPTERS[chapter_idx]
		var all_done: bool = true
		for o in ch["objectives"]:
			if not check_objective(String(o["id"])):
				all_done = false
				break
		if all_done:
			res["morale"] = clampf(float(res["morale"]) + 4.0, 0.0, 100.0)
			say("Objectives complete. The chapter turns.")
			open_chapter_event(chapter_idx, "climax")
		elif not sandbox and distance >= float(ch["cap"]):
			say("Time runs out. The chapter decides without you being ready.")
			open_chapter_event(chapter_idx, "climax")

	# Random / dynamic / faction-demand events
	if over_reason == "" and active_event.is_empty() and phase == "objectives" and not sandbox:
		next_event_in -= dt
		if next_event_in <= 0.0:
			next_event_in = 46.0 + randf() * 30.0
			var hostile: Array = []
			for f in GameData.FACTIONS:
				if float(factions[f["key"]]) < 32.0:
					hostile.append(f)
			if not hostile.is_empty() and randf() < 0.42:
				var hf: Dictionary = hostile[randi() % hostile.size()]
				var hk: String = String(hf["key"])
				raise_event({
					"kicker": "A demand arrives",
					"title": "%s demand an audience" % hf["name"],
					"body": "%s waits in the coupling with a written list. %s Their patience is not on the list." % [hf["leader"], hf["note"]],
					"choices": [
						{"label": "Meet the demand", "detail": "Concessions, supplies, respect", "res": {"food": -5, "heat": -4, "morale": 4}, "faction": {hk: 12}},
						{"label": "Promise, vaguely", "detail": "Words are cheaper than soup", "res": {"order": -2}, "faction": {hk: 3}},
						{"label": "Refuse, publicly", "detail": "No faction dictates to command", "res": {"order": 5, "morale": -4}, "faction": {hk: -9, "directorate": 3}},
					],
				}, "demand")
			elif randf() < 0.72:
				var low_k: String = "heat"
				var low_v: float = 999.0
				for rk in GameData.RES_KEYS:
					if float(res[rk]) < low_v:
						low_v = float(res[rk])
						low_k = rk
				var worst_car: Dictionary = carriages[0]
				for c in carriages:
					if float(c["condition"]) < float(worst_car["condition"]):
						worst_car = c
				var h_arg: Dictionary = hostile[0] if not hostile.is_empty() else {}
				var dyn_ev: Dictionary = DynamicEvents.generate_dynamic_event(
					GameData.CONTINENTS[b_id], weather_state, low_k, String(worst_car["name"]), h_arg, seen_event_seeds
				)
				raise_event(dyn_ev, "random")
			else:
				raise_event(GameData.RANDOM_EVENTS[randi() % GameData.RANDOM_EVENTS.size()].duplicate(true), "random")


func _apply_sandbox_sustain(dt: float, snap: bool) -> void:
	var k: float = 1.0 if snap else minf(1.0, dt * 1.4)
	for rk in GameData.RES_KEYS:
		var v: float = float(res[rk])
		if v < GameData.SANDBOX_RES_FLOOR:
			v = clampf(v + (GameData.SANDBOX_RES_FLOOR - v) * k + dt * 2.0, 0.0, 100.0)
		if v < GameData.SANDBOX_RES_FLOOR - 8.0:
			v = GameData.SANDBOX_RES_FLOOR - 8.0
		res[rk] = v
	for c in carriages:
		var cv: float = float(c["condition"])
		if cv < GameData.SANDBOX_COND_FLOOR:
			c["condition"] = clampf(cv + (GameData.SANDBOX_COND_FLOOR - cv) * k + dt * 2.0, 0.0, 100.0)
	for fk in factions.keys():
		var fv: float = float(factions[fk])
		if fv < GameData.SANDBOX_FACTION_FLOOR:
			factions[fk] = clampf(fv + (GameData.SANDBOX_FACTION_FLOOR - fv) * k, 0.0, 100.0)
	if pop < GameData.SANDBOX_POP_FLOOR:
		pop = GameData.SANDBOX_POP_FLOOR
	health = 100.0 if snap else minf(100.0, health + (100.0 - health) * k + dt * 2.0)


# --- 7-Continent Biome Logic (ported from src/biomes.ts) ---
func _loop_order(loop_i: int) -> Array[String]:
	if loop_i <= 0:
		return GameData.CONTINENT_ORDER.duplicate()
	var arr: Array[String] = GameData.CONTINENT_ORDER.duplicate()
	var rng := RandomNumberGenerator.new()
	rng.seed = _run_seed + loop_i * 7919
	for i in range(arr.size() - 1, 0, -1):
		var j: int = rng.randi_range(0, i)
		var tmp: String = arr[i]
		arr[i] = arr[j]
		arr[j] = tmp
	var prev_last: String = _loop_order(loop_i - 1).back()
	if arr[0] == prev_last:
		var t2: String = arr[0]
		arr[0] = arr[1]
		arr[1] = t2
	return arr


func _compute_biome_blend(km: float) -> Dictionary:
	var d: float = maxf(0.0, km) + _biome_manual_shift
	var count: int = GameData.CONTINENT_ORDER.size()
	var loop_len: float = SEG_KM * float(count)
	var loop_i: int = int(floor(d / loop_len))
	var within: float = d - float(loop_i) * loop_len
	var seg: int = mini(count - 1, int(floor(within / SEG_KM)))
	var local: float = within - float(seg) * SEG_KM
	var order: Array[String] = _loop_order(loop_i)
	var from_id: String = order[seg]
	var to_id: String = from_id
	var k: float = 0.0
	if local > SEG_KM - FADE_KM:
		k = smoothstep(0.0, 1.0, (local - (SEG_KM - FADE_KM)) / FADE_KM)
		to_id = order[seg + 1] if seg < count - 1 else _loop_order(loop_i + 1)[0]
	var active_id: String = to_id if k > 0.5 else from_id
	var cf: Dictionary = GameData.CONTINENTS[from_id]
	var ct: Dictionary = GameData.CONTINENTS[to_id]
	return {
		"id": active_id,
		"from": from_id,
		"to": to_id,
		"k": k,
		"local_progress": clampf(local / SEG_KM, 0.0, 1.0),
		"aurora_base": lerpf(float(cf["aurora_base"]), float(ct["aurora_base"]), k),
		"sky_top": (cf["sky_top"] as Color).lerp(ct["sky_top"] as Color, k),
		"sky_mid": (cf["sky_mid"] as Color).lerp(ct["sky_mid"] as Color, k),
		"sky_horizon": (cf["sky_horizon"] as Color).lerp(ct["sky_horizon"] as Color, k),
		"haze": (cf["haze"] as Color).lerp(ct["haze"] as Color, k),
		"ground0": (cf["ground"][0] as Color).lerp(ct["ground"][0] as Color, k),
		"ground1": (cf["ground"][1] as Color).lerp(ct["ground"][1] as Color, k),
		"ground2": (cf["ground"][2] as Color).lerp(ct["ground"][2] as Color, k),
	}


func unlock_engineering_log(log_id: String) -> bool:
	var entry: Dictionary = GameData.get_engineering_log(log_id)
	if entry.is_empty():
		return false
	var was_new: bool = not bool(unlocked_logs.get(log_id, false))
	unlocked_logs[log_id] = true
	if was_new:
		say("Engineering Log recorded: %s — %s." % [entry["code"], entry["title"]])
	state_changed.emit()
	return was_new


func get_log_live_telemetry(log_id: String) -> String:
	var kmh: int = int(round(pace * 3600.0))
	var temp_c: int = int(weather_state.get("temp_c", -30))
	var moving: bool = throttle_cur > 0.08
	match log_id:
		"bogie_actuators":
			return "LIVE TELEMETRY · Speed %d km/h · Bogie actuators: %s · Heat %d%% · Rear cond %d%%" % [
				kmh, "GENERATING" if moving else "OFFLINE (TAIL FREEZING)", int(round(res["heat"])), int(round(get_car("rear")["condition"]))
			]
		"cryo_seize":
			if throttle == 0.0:
				return "LIVE TELEMETRY · Rail %d°C · CRYO-SEIZE TIMER %s · Hull HP %d%%" % [
					temp_c, "%d:%02d" % [maxi(0, int(ceil(stop_left))) / 60, maxi(0, int(ceil(stop_left))) % 60], int(round(health))
				]
			return "LIVE TELEMETRY · Rail %d°C · Eddy warmers: ACTIVE (%d km/h) · Hull HP %d%%" % [
				temp_c, kmh, int(round(health))
			]
		"ram_condensers":
			var sink_state: String = "BROWNOUT" if is_brownout() else ("NOMINAL" if moving else "OVERHEAT / THROTTLE DOWN")
			return "LIVE TELEMETRY · Intake air %d°C · Airflow %d km/h · Condenser: %s · Grid %d/16" % [
				temp_c, kmh, sink_state, total_power()
			]
		"snow_ram_water":
			return "LIVE TELEMETRY · Ram-intake plows: %s · Water %d%% · Food %d%%" % [
				"HARVESTING" if moving else "DRY TRENCH", int(round(res["water"])), int(round(res["food"]))
			]
		"meridian_chase":
			var bh: Dictionary = get_biome_hud()
			return "LIVE TELEMETRY · %s · %s · Wind %d km/h · %.1f km logged" % [
				bh["label"], current_sector_label, int(weather_state.get("wind_kmh", 40)), distance
			]
	return ""


const VISUAL_SPEED_SLOW: float = 10.0
const VISUAL_SPEED_NORMAL: float = 22.8
const VISUAL_SPEED_FAST: float = 68.1


static func visual_speed_for(thr: float, pace_kms: float) -> float:
	# Exact visual scroll speeds (m/s): STOP 0 · SLOW 10.0 · 1x 22.8 · FAST 68.1.
	# Intermediate throttle values interpolate smoothly while accelerating or braking.
	var tc: float = clampf(thr, 0.0, 1.65)
	if tc <= 0.001 or pace_kms <= 0.0005:
		return 0.0
	if tc <= 0.45:
		return lerpf(0.0, VISUAL_SPEED_SLOW, tc / 0.45)
	elif tc <= 1.0:
		return lerpf(VISUAL_SPEED_SLOW, VISUAL_SPEED_NORMAL, (tc - 0.45) / 0.55)
	return lerpf(VISUAL_SPEED_NORMAL, VISUAL_SPEED_FAST, (tc - 1.0) / 0.65)


static func speed_feel(gs_visual_mps: float) -> float:
	# Preserve each throttle mode's previous effect intensity on the new speed scale:
	# 0 at STOP, ~0.077 at SLOW, ~0.253 at 1x, 1.0 at FAST.
	var v: float = maxf(gs_visual_mps, 0.0)
	var slow_feel: float = 22.0 / 285.0
	var normal_feel: float = 72.0 / 285.0
	if v <= VISUAL_SPEED_SLOW:
		return lerpf(0.0, slow_feel, v / VISUAL_SPEED_SLOW)
	elif v <= VISUAL_SPEED_NORMAL:
		return lerpf(slow_feel, normal_feel, (v - VISUAL_SPEED_SLOW) / (VISUAL_SPEED_NORMAL - VISUAL_SPEED_SLOW))
	return lerpf(normal_feel, 1.0, clampf((v - VISUAL_SPEED_NORMAL) / (VISUAL_SPEED_FAST - VISUAL_SPEED_NORMAL), 0.0, 1.0))


func get_revolution() -> int:
	var loop_len: float = SEG_KM * float(GameData.CONTINENT_ORDER.size())
	var d: float = maxf(0.0, distance) + _biome_manual_shift
	return int(floor(d / loop_len)) + 1


func get_biome_blend() -> Dictionary:
	if _last_biome_blend.is_empty():
		_last_biome_blend = _compute_biome_blend(distance)
	return _last_biome_blend


func get_biome_hud() -> Dictionary:
	var b: Dictionary = get_biome_blend()
	var c: Dictionary = GameData.CONTINENTS[b["id"]]
	return {
		"id": b["id"],
		"icon": c["icon"],
		"label": c["name"],
		"region": c["region"],
		"landmark_name": c["landmark_name"],
		"landmark_tagline": c["landmark_tagline"],
		"local_progress": b["local_progress"],
	}


func cycle_biome() -> void:
	var d: float = maxf(0.0, distance) + _biome_manual_shift
	var next_d: float = (floor(d / SEG_KM) + 1.0) * SEG_KM + SEG_KM * 0.36
	_biome_manual_shift += maxf(0.05, next_d - d)
	_last_biome_blend = _compute_biome_blend(distance)
	sfx_requested.emit("biome")
	state_changed.emit()


# --- Cross-platform persistence (localStorage on Web, user://meridian.cfg on desktop) ---
func read_pref_str(key: String, default_val: String) -> String:
	if OS.has_feature("web"):
		var js: String = "try{window.localStorage.getItem('%s')??'';}catch(e){'';}" % key
		var res_val = JavaScriptBridge.eval(js)
		if res_val != null and String(res_val) != "":
			return String(res_val)
		return default_val
	var cfg := ConfigFile.new()
	if cfg.load("user://meridian.cfg") == OK:
		return String(cfg.get_value("prefs", key, default_val))
	return default_val


func write_pref_str(key: String, value: String) -> void:
	if OS.has_feature("web"):
		var safe: String = value.replace("'", "")
		JavaScriptBridge.eval("try{window.localStorage.setItem('%s','%s');}catch(e){}" % [key, safe])
		return
	var cfg := ConfigFile.new()
	cfg.load("user://meridian.cfg")
	cfg.set_value("prefs", key, value)
	cfg.save("user://meridian.cfg")


func read_pref_bool(key: String, default_val: bool) -> bool:
	var raw: String = read_pref_str(key, "1" if default_val else "0")
	return raw == "1" or raw == "true"


func write_pref_bool(key: String, val: bool) -> void:
	write_pref_str(key, "1" if val else "0")


# --- Interactive survival: radiators, hold progress, Phase 2 hazards & timing-bar repairs ---

const RADIATOR_LOCAL_X: float = 6.2
const RADIATOR_Z: float = 3.12
const HAZARD_KINDS: Dictionary = {
	"engineering": {"kind": "sparking_junction", "label": "Sparking Junction Box"},
	"water": {"kind": "frozen_pipe", "label": "Frozen Burst Pipe"},
	"agri": {"kind": "cracked_dome", "label": "Cracked Dome Glass"},
	"industrial": {"kind": "steam_rupture", "label": "Steam Line Rupture"},
	"rear": {"kind": "frost_breach", "label": "Frost Hull Breach"},
	"security": {"kind": "frost_breach", "label": "Frost Hull Breach"},
	"loco": {"kind": "condenser_fault", "label": "Cryo-Condenser Fault"},
	"residential": {"kind": "sparking_junction", "label": "Sparking Heater Conduit"},
	"medical": {"kind": "frozen_pipe", "label": "Frozen Steriliser Line"},
	"exec": {"kind": "sparking_junction", "label": "Sparking Command Relay"},
}


func radiator_world_pos(car_idx: int) -> Vector2:
	return Vector2(float(car_idx) * GameData.CAR_LEN + RADIATOR_LOCAL_X, RADIATOR_Z)


func nearest_radiator(max_dist: float = 2.0) -> int:
	var ci: int = get_player_car_idx()
	var rp: Vector2 = radiator_world_pos(ci)
	if Vector2(rp.x - player_x, rp.y - player_z).length() <= max_dist:
		return ci
	return -1


func purge_radiator(car_idx: int) -> void:
	if car_idx < 0 or car_idx >= carriages.size():
		return
	var c: Dictionary = carriages[car_idx]
	radiator_boost[car_idx] = 8.0
	radiator_fx_t[car_idx] = 4.0
	c["temp"] = float(c.get("temp", 12.0)) + 3.0
	sfx_requested.emit("radiatorHiss")
	say("%s radiator purged — ice cleared, local heat +8°C and climbing." % c["short"])
	state_changed.emit()


func hazard_world_pos(h: Dictionary) -> Vector2:
	return Vector2(float(int(h["car_idx"])) * GameData.CAR_LEN + float(h["fx"]), float(h["fz"]))


func nearest_hazard(max_dist: float = 2.3) -> Dictionary:
	var best: Dictionary = {}
	var best_d: float = max_dist
	for h in active_hazards:
		if int(h["floor"]) != floor_idx:
			continue
		var hp: Vector2 = hazard_world_pos(h)
		var d: float = Vector2(hp.x - player_x, hp.y - player_z).length()
		if d <= best_d:
			best_d = d
			best = h
	return best


func find_hazard(hid: int) -> Dictionary:
	for h in active_hazards:
		if int(h["id"]) == hid:
			return h
	return {}


func carriage_has_hazard(car_idx: int) -> bool:
	for h in active_hazards:
		if int(h["car_idx"]) == car_idx:
			return true
	return false


func spawn_hazard(car_id: String = "", floor_pref: int = -1) -> Dictionary:
	if sandbox:
		return {}
	if active_hazards.size() >= 2:
		return {}
	var candidates: Array[String] = []
	if car_id != "":
		candidates.append(car_id)
	else:
		candidates = ["engineering", "water", "agri", "industrial", "rear", "security", "loco", "residential", "medical", "exec"]
		candidates.shuffle()
	for cid in candidates:
		var ci: int = find_car_idx(cid)
		if carriage_has_hazard(ci):
			continue
		var info: Dictionary = HAZARD_KINDS.get(cid, {"kind": "sparking_junction", "label": "Sparking Conduit"})
		var fl: int = floor_pref if floor_pref >= 0 else (0 if randf() < 0.7 else 1)
		if cid == "loco":
			fl = 0
		var h: Dictionary = {
			"id": _hazard_next_id, "car_idx": ci, "floor": fl,
			"fx": 10.6 if cid != "loco" else 4.4, "fz": -2.35,
			"kind": String(info["kind"]), "label": String(info["label"]),
			"progress": 0, "max_hits": 3, "age": 0.0, "warned": false,
		}
		_hazard_next_id += 1
		active_hazards.append(h)
		sfx_requested.emit("alert")
		say("[!] %s in %s (%s deck) — get there and repair it before it spreads!" % [h["label"], carriages[ci]["short"], "upper" if fl == 1 else "lower"])
		state_changed.emit()
		return h
	return {}


func hazard_helper_nearby(h: Dictionary) -> bool:
	var ci: int = int(h["car_idx"])
	for n in npcs:
		if find_car_idx(String(n["car"])) != ci or int(n["floor"]) != int(h["floor"]):
			continue
		if Vector2(float(n["x"]) - player_x, float(n["z"]) - player_z).length() <= 5.0:
			return true
	return false


func start_repair(hid: int) -> bool:
	if sandbox:
		return false
	var h: Dictionary = find_hazard(hid)
	if h.is_empty() or repair_active:
		return false
	repair_active = true
	repair_hazard_id = hid
	repair_helper = hazard_helper_nearby(h)
	repair_needed = 2 if repair_helper else 3
	h["max_hits"] = repair_needed
	repair_hits = int(h["progress"])
	repair_misses = 0
	repair_needle = 0.0
	repair_dir = 1.0
	repair_zone_c = 0.35 + randf() * 0.3
	repair_zone_half = 0.15 if repair_helper else 0.085
	repair_flash_t = 0.0
	sfx_requested.emit("confirm")
	state_changed.emit()
	return true


func cancel_repair() -> void:
	repair_active = false
	repair_hazard_id = -1
	state_changed.emit()


func repair_strike() -> void:
	if not repair_active:
		return
	var h: Dictionary = find_hazard(repair_hazard_id)
	if h.is_empty():
		cancel_repair()
		return
	if absf(repair_needle - repair_zone_c) <= repair_zone_half:
		repair_hits += 1
		h["progress"] = repair_hits
		repair_flash_ok = true
		repair_flash_t = 0.45
		repair_zone_c = 0.25 + randf() * 0.5
		sfx_requested.emit("weldHit")
		if repair_hits >= repair_needed:
			_complete_repair(h)
	else:
		repair_misses += 1
		repair_flash_ok = false
		repair_flash_t = 0.45
		sfx_requested.emit("weldMiss")


func _complete_repair(h: Dictionary) -> void:
	var ci: int = int(h["car_idx"])
	var c: Dictionary = carriages[ci]
	var cost: float = 3.0
	if not sandbox:
		res["parts"] = clampf(float(res["parts"]) - minf(cost, float(res["parts"])), 0.0, 100.0)
	c["condition"] = clampf(float(c["condition"]) + 12.0, 0.0, 100.0)
	c["temp"] = float(c.get("temp", 12.0)) + 6.0
	counters["repairs"] = int(counters.get("repairs", 0)) + 1
	active_hazards.erase(h)
	repair_active = false
	repair_hazard_id = -1
	camera_thud_t = 0.25
	sfx_requested.emit("weldDone")
	say("%s repaired in %s — +12%% condition, +6°C%s." % [h["label"], c["short"], "" if sandbox else ", -3 parts"])
	state_changed.emit()


func _tick_interactive(dt: float) -> void:
	camera_thud_t = maxf(0.0, camera_thud_t - dt)
	vent_burst_t = maxf(0.0, vent_burst_t - dt)
	repair_flash_t = maxf(0.0, repair_flash_t - dt)
	for j in range(bulkhead_slam_t.size()):
		bulkhead_slam_t[j] = maxf(0.0, bulkhead_slam_t[j] - dt)
	for i in range(radiator_boost.size()):
		radiator_boost[i] = maxf(0.0, radiator_boost[i] - dt * 0.22)
		radiator_fx_t[i] = maxf(0.0, radiator_fx_t[i] - dt)

	# Repair minigame needle sweep
	if repair_active:
		if find_hazard(repair_hazard_id).is_empty():
			cancel_repair()
		else:
			var spd: float = (0.85 if repair_helper else 1.15) * sickness_repair_mult()
			repair_needle += repair_dir * spd * dt
			if repair_needle >= 1.0:
				repair_needle = 1.0
				repair_dir = -1.0
			elif repair_needle <= 0.0:
				repair_needle = 0.0
				repair_dir = 1.0
			# Walking away abandons the repair
			var hh: Dictionary = find_hazard(repair_hazard_id)
			var hp: Vector2 = hazard_world_pos(hh)
			if Vector2(hp.x - player_x, hp.y - player_z).length() > 3.4 or int(hh["floor"]) != floor_idx:
				cancel_repair()

	if sandbox:
		# Sandbox Mode: no in-carriage hazards, no hazard wear, no repair minigame
		if not active_hazards.is_empty() or repair_active:
			active_hazards = []
			repair_active = false
			repair_hazard_id = -1
		return

	# Hazard ageing: ignored hazards slowly wear their carriage (never lethal)
	for h in active_hazards:
		h["age"] = float(h["age"]) + dt
		if float(h["age"]) > 35.0:
			var c: Dictionary = carriages[int(h["car_idx"])]
			c["condition"] = clampf(float(c["condition"]) - 0.22 * dt, 0.0, 100.0)
			c["temp"] = float(c.get("temp", 12.0)) - 0.08 * dt

	# Spawn rolls: cold snaps, high core stress, labour strain
	_hazard_roll_in -= dt
	if _hazard_roll_in <= 0.0:
		_hazard_roll_in = 28.0 + randf() * 22.0
		var chance: float = 0.30
		if weather_id in ["coldsnap", "icestorm", "whiteout"]:
			chance += 0.30
		if core_stress > 70.0:
			chance += 0.25
		if String(policies.get("labour", "standard")) in ["conscription"]:
			chance += 0.15
		if randf() < chance:
			if core_stress > 70.0 and randf() < 0.5:
				spawn_hazard("loco", 0)
			elif weather_id in ["coldsnap", "icestorm", "whiteout"] and randf() < 0.5:
				spawn_hazard("rear" if randf() < 0.5 else "security")
			else:
				spawn_hazard("")


# --- Medical Sickness & Triage (Phase 2) -------------------------------------
const TRIAGE_POLICIES: Array[String] = ["treat_all", "workers_first", "ration_meds"]
const TRIAGE_LABELS: Dictionary = {"treat_all": "Treat All", "workers_first": "Essential Crew First", "ration_meds": "Ration Medicine"}
const HERB_TABLE_LX: float = 10.0
const HERB_TABLE_LZ: float = -2.35
const MED_TRIAGE_LX: float = 2.3
const MED_TRIAGE_LZ: float = -2.45
const MED_LOCKER_LX: float = 15.3
const MED_LOCKER_LZ: float = -2.40
const HERB_CRATE_REGEN: float = 25.0


func get_med_beds() -> int:
	var med: Dictionary = get_car("medical")
	var ups: Array = med.get("upgrades", [])
	for u in ups:
		if bool((u as Dictionary).get("bought", false)):
			return 20
	return 12


func triage_label(policy: String = "") -> String:
	var p: String = triage_policy if policy == "" else policy
	return String(TRIAGE_LABELS.get(p, p))


func med_patients() -> int:
	return sick + gravely_ill


func med_ward_overflow() -> bool:
	return med_patients() > get_med_beds()


func set_triage_policy(policy: String) -> void:
	if not (policy in TRIAGE_POLICIES):
		return
	triage_policy = policy
	sfx_requested.emit("triageSwitch")
	match policy:
		"treat_all":
			say("Triage policy: TREAT ALL — fastest recovery, Commons & Rear approve, medicine burns faster.")
		"workers_first":
			say("Triage policy: ESSENTIAL CREW FIRST — engineers, machinists and reactor crew treated first; the Rear resents the queue.")
		"ration_meds":
			say("Triage policy: RATION MEDICINE — medicine lasts twice as long, recovery slows, more patients turn gravely ill.")
	state_changed.emit()


func cycle_triage_policy() -> void:
	var i: int = TRIAGE_POLICIES.find(triage_policy)
	set_triage_policy(TRIAGE_POLICIES[(i + 1) % TRIAGE_POLICIES.size()])


func _med_prop_pos(car_id: String, lx: float, lz: float) -> Vector2:
	return Vector2(float(find_car_idx(car_id)) * GameData.CAR_LEN + lx, lz)


func herb_table_pos() -> Vector2:
	return _med_prop_pos("agri", HERB_TABLE_LX, HERB_TABLE_LZ)


func med_triage_pos() -> Vector2:
	return _med_prop_pos("medical", MED_TRIAGE_LX, MED_TRIAGE_LZ)


func med_locker_pos() -> Vector2:
	return _med_prop_pos("medical", MED_LOCKER_LX, MED_LOCKER_LZ)


func _near_med_prop(p: Vector2, max_dist: float) -> bool:
	if not started or floor_idx != 0:
		return false
	return Vector2(p.x - player_x, p.y - player_z).length() <= max_dist


func near_herb_table(max_dist: float = 2.2) -> bool:
	return _near_med_prop(herb_table_pos(), max_dist)


func near_med_triage(max_dist: float = 2.2) -> bool:
	return _near_med_prop(med_triage_pos(), max_dist)


func near_med_locker(max_dist: float = 2.2) -> bool:
	return _near_med_prop(med_locker_pos(), max_dist)


func nearest_medical_prop(max_dist: float = 2.2) -> String:
	# Returns "herb" | "triage" | "locker" | "" for the closest medical prop on the lower deck
	var best: String = ""
	var best_d: float = max_dist + 0.001
	var opts: Array = [["herb", herb_table_pos()], ["triage", med_triage_pos()], ["locker", med_locker_pos()]]
	if not started or floor_idx != 0:
		return ""
	for o in opts:
		var p: Vector2 = o[1]
		var d: float = Vector2(p.x - player_x, p.y - player_z).length()
		if d < best_d:
			best_d = d
			best = String(o[0])
	return best


func medical_prop_pos(kind: String) -> Vector2:
	match kind:
		"herb": return herb_table_pos()
		"triage": return med_triage_pos()
		"locker": return med_locker_pos()
	return Vector2.ZERO


func pickup_herb_crate() -> bool:
	if carrying_crate != "":
		sfx_requested.emit("deny")
		if carrying_crate == "herb_crate":
			say("Your hands are already full — deliver the herb crate to 08 · MED first.")
		else:
			say("Your hands are already full (%s) — deliver it or press [Q] to drop." % get_carrying_display_label())
		return false
	if not herb_crate_ready:
		sfx_requested.emit("deny")
		var agri_p: int = int(get_car("agri")["power"])
		if agri_p <= 0:
			say("The herb beds are dark — 07 · AGRI has no power, so no crate is growing.")
		else:
			say("Herbs regrowing... next medical crate in %ds." % int(ceil(herb_crate_cd)))
		return false
	carrying_crate = "herb_crate"
	carrying_label = "Herb Crate"
	herb_crate_ready = false
	herb_crate_cd = HERB_CRATE_REGEN
	sfx_requested.emit("cratePickup")
	say("Herb crate lifted — carry it forward through the gangway to the supply locker in 08 · MED.")
	state_changed.emit()
	return true


func deliver_herb_crate() -> bool:
	if carrying_crate != "herb_crate":
		sfx_requested.emit("deny")
		say("The supply locker is waiting for a herb crate from 07 · AGRI.")
		return false
	carrying_crate = ""
	carrying_label = ""
	res["medicine"] = clampf(float(res["medicine"]) + 12.0, 0.0, 100.0)
	var cured_s: int = mini(4, sick)
	sick -= cured_s
	var cured_g: int = mini(2, gravely_ill)
	gravely_ill -= cured_g
	med_ward_pulse_t = 1.6
	sfx_requested.emit("crateDeliver")
	say("Herb crate delivered — +12 MED, %d sick and %d gravely ill treated. The ward breathes easier." % [cured_s, cured_g])
	state_changed.emit()
	return true


func interact_medical_prop(kind: String) -> void:
	match kind:
		"herb":
			pickup_herb_crate()
		"triage":
			cycle_triage_policy()
		"locker":
			deliver_herb_crate()


func _tick_medical_sickness(dt: float) -> void:
	med_ward_pulse_t = maxf(0.0, med_ward_pulse_t - dt)

	# Herb crate regrowth (only while 07 · AGRI is powered)
	if not herb_crate_ready:
		if int(get_car("agri")["power"]) > 0:
			herb_crate_cd = maxf(0.0, herb_crate_cd - dt)
			if herb_crate_cd <= 0.0:
				herb_crate_ready = true

	# --- Onset ---
	var cold_n: int = 0
	for c in carriages:
		if float(c.get("temp", 12.0)) < 5.0:
			cold_n += 1
	var onset: float = 0.020 * float(cold_n)
	if float(res["food"]) < 25.0:
		onset += 0.030
	if float(res["water"]) < 25.0:
		onset += 0.030
	var labour: String = String(policies.get("labour", "standard"))
	if labour == "overtime" or labour == "conscription":
		onset += 0.022
	if sandbox:
		# Sandbox Mode: nobody falls ill, no escalation, no outbreak alerts
		sick = 0
		gravely_ill = 0
		_sick_onset_acc = 0.0
		_sick_treat_acc = 0.0
		_sick_esc_acc = 0.0
		return
	_sick_onset_acc += onset * dt
	# Natural mild recovery when nothing is making people sick
	if onset <= 0.0 and sick > 0:
		_sick_onset_acc -= 0.010 * dt
	while _sick_onset_acc >= 1.0:
		_sick_onset_acc -= 1.0
		sick += 1
	if _sick_onset_acc < -1.0:
		_sick_onset_acc = 0.0
		sick = maxi(0, sick - 1)

	# --- Treatment ---
	var beds: int = get_med_beds()
	var med_powered: bool = int(get_car("medical")["power"]) > 0
	var has_meds: bool = float(res["medicine"]) > 0.05
	var patients: int = sick + gravely_ill
	var capacity: int = beds if (med_powered and has_meds) else 0
	var treated: int = mini(patients, capacity)
	var overflow: int = patients - treated
	var rec_mult: float = 1.0
	var burn_mult: float = 1.0
	var esc_mult: float = 1.0
	match triage_policy:
		"treat_all":
			rec_mult = 1.25
			burn_mult = 1.3
		"workers_first":
			rec_mult = 1.0
			burn_mult = 1.0
		"ration_meds":
			rec_mult = 0.65
			burn_mult = 0.5
			esc_mult = 1.7
	if treated > 0:
		_sick_treat_acc += 0.075 * rec_mult * float(treated) * dt
		res["medicine"] = clampf(float(res["medicine"]) - 0.010 * burn_mult * float(treated) * dt, 0.0, 100.0)
		while _sick_treat_acc >= 1.0:
			_sick_treat_acc -= 1.0
			if gravely_ill > 0 and (sick == 0 or randf() < 0.4):
				gravely_ill -= 1
			elif sick > 0:
				sick -= 1
			elif gravely_ill > 0:
				gravely_ill -= 1
	if triage_policy == "treat_all" and treated > 0:
		res["morale"] = clampf(float(res["morale"]) + 0.010 * dt, 0.0, 100.0)
		factions["commons"] = clampf(float(factions["commons"]) + 0.006 * dt, 0.0, 100.0)
		factions["rear"] = clampf(float(factions["rear"]) + 0.006 * dt, 0.0, 100.0)

	# --- Escalation: untreated sick -> gravely ill ---
	var untreated_sick: int = mini(sick, overflow)
	if untreated_sick > 0:
		_sick_esc_acc += 0.030 * esc_mult * float(untreated_sick) * dt
		while _sick_esc_acc >= 1.0:
			_sick_esc_acc -= 1.0
			if sick > 0:
				sick -= 1
				gravely_ill += 1
	if triage_policy == "workers_first" and overflow > 0 and not sandbox:
		factions["rear"] = clampf(float(factions["rear"]) - (0.15 / 60.0) * dt, 0.0, 100.0)

	# --- Gravely ill drain ---
	if gravely_ill > 0 and not sandbox:
		health = clampf(health - 0.010 * float(gravely_ill) * dt, 0.0, 100.0)
		res["morale"] = clampf(float(res["morale"]) - 0.018 * float(gravely_ill) * dt, 0.0, 100.0)

	# Warnings
	_med_warn_cd = maxf(0.0, _med_warn_cd - dt)
	if not sandbox and _med_warn_cd <= 0.0:
		if sick + gravely_ill > beds:
			_med_warn_cd = 60.0
			say("[!] 08 · MED ward is full (%d patients, %d beds) — untreated sick are turning gravely ill. Bring herb crates from 07 · AGRI." % [sick + gravely_ill, beds])
		elif gravely_ill > 0:
			_med_warn_cd = 75.0
			say("[!] %d gravely ill in 08 · MED — deliver herb crates from 07 · AGRI." % gravely_ill)


func sickness_work_penalty(car_id: String) -> float:
	# Sick crews slow production; "workers_first" keeps the working carriages protected
	var burden: float = float(sick) + 2.0 * float(gravely_ill)
	if burden <= 0.0:
		return 1.0
	if triage_policy == "workers_first" and car_id in ["engineering", "industrial", "loco"]:
		return 1.0
	return clampf(1.0 - 0.012 * burden, 0.80, 1.0)


func sickness_repair_mult() -> float:
	# Needle sweep multiplier for the repair minigame: sickness makes repairs fiddlier
	# (faster needle) unless Essential Crew First keeps the repair crews healthy
	if triage_policy == "workers_first":
		return 1.0
	var burden: float = float(sick) + 2.0 * float(gravely_ill)
	return clampf(1.0 + 0.02 * burden, 1.0, 1.35)
