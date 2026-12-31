class_name CarriageInteractions
extends RefCounted

# Spatial prop interaction registry, 2D/3D proximity & click-snap queries,
# contextual floating prompt formatting, cooldown & carryable enforcement,
# diegetic Inspection Card activation, and safe visual FX triggering across
# all 10 carriages (both Lower and Upper decks).

const AFT_SCRIPT_PATH: String = "res://scripts/carriage_props_aft.gd"
const FWD_SCRIPT_PATH: String = "res://scripts/carriage_props_fwd.gd"

const SHORT_RES_NAMES: Dictionary = {
	"food": "FOD",
	"water": "WTR",
	"heat": "HEAT",
	"medicine": "MED",
	"parts": "PRT",
	"morale": "MOR",
	"order": "ORD",
}

var _aft_loaded: bool = false
var _fwd_loaded: bool = false
var _aft_entries: Array[Dictionary] = []
var _fwd_entries: Array[Dictionary] = []
var _all_props: Array[Dictionary] = []
var _by_id: Dictionary = {}
var _by_car_floor: Dictionary = {}


func _init() -> void:
	ensure_loaded()


func reload() -> void:
	_aft_loaded = false
	_fwd_loaded = false
	_aft_entries.clear()
	_fwd_entries.clear()
	_rebuild_index()
	ensure_loaded()


func ensure_loaded() -> void:
	var changed: bool = false
	if not _aft_loaded and ResourceLoader.exists(AFT_SCRIPT_PATH):
		var loaded_aft: Array = _try_load_interactables(AFT_SCRIPT_PATH)
		if bool(loaded_aft[0]):
			_aft_loaded = true
			_aft_entries = _normalize_list(loaded_aft[1] as Array)
			changed = true
	if not _fwd_loaded and ResourceLoader.exists(FWD_SCRIPT_PATH):
		var loaded_fwd: Array = _try_load_interactables(FWD_SCRIPT_PATH)
		if bool(loaded_fwd[0]):
			_fwd_loaded = true
			_fwd_entries = _normalize_list(loaded_fwd[1] as Array)
			changed = true
	if changed or (_all_props.is_empty() and (_aft_loaded or _fwd_loaded)):
		_rebuild_index()
	elif _all_props.is_empty() and not _aft_loaded and not _fwd_loaded:
		_rebuild_index()


func _try_load_interactables(path: String) -> Array:
	var res: Resource = load(path)
	if not (res is Script):
		return [false, []]
	var scr: Script = res as Script
	if scr.has_method("get_interactables"):
		var raw = scr.call("get_interactables")
		if raw is Array:
			return [true, raw]
	if scr.can_instantiate():
		var inst = scr.new()
		if inst != null and inst.has_method("get_interactables"):
			var raw_inst = inst.call("get_interactables")
			if raw_inst is Array:
				return [true, raw_inst]
	return [false, []]


func _fallback_fwd_entries() -> Array[Dictionary]:
	var fb: Array[Dictionary] = []
	for item in GameData.LOCO_INTERACTABLES:
		var oid: String = String(item["id"])
		if oid == "reactor_overdrive" or oid == "coolant_valve":
			continue
		var fl: int = int(item["floor"])
		fb.append(_normalize_entry({
			"id": "loco_" + oid,
			"car": "loco",
			"floor": fl,
			"local_x": float(item["local_x"]),
			"local_z": float(item["local_z"]),
			"stand_x": float(item["stand_x"]),
			"stand_z": float(item["stand_z"]),
			"prompt_y_off": float(item["prompt_y"]) - GameData.deck_base_y(fl),
			"radius": 1.9,
			"prompt": String(item["label"]),
			"mode": "instant",
			"cooldown": 2.0,
			"sfx": "confirm",
			"loco_delegate": oid,
		}))
	return fb


func _normalize_list(raw_list: Array) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for item in raw_list:
		if item is Dictionary:
			var norm: Dictionary = _normalize_entry(item as Dictionary)
			if String(norm["id"]) != "" and String(norm["car"]) != "":
				out.append(norm)
	return out


func _normalize_entry(d: Dictionary) -> Dictionary:
	var lx: float = float(d.get("local_x", 9.0))
	var lz: float = float(d.get("local_z", 0.0))
	var mode_s: String = String(d.get("mode", "instant"))
	var default_sfx: String = "page" if mode_s == "inspect" else ("cratePickup" if mode_s == "pickup" else ("crateDeliver" if mode_s == "deliver" else "confirm"))
	return {
		"id": String(d.get("id", "")),
		"car": String(d.get("car", "")),
		"floor": int(d.get("floor", 0)),
		"local_x": lx,
		"local_z": lz,
		"stand_x": float(d.get("stand_x", lx)),
		"stand_z": float(d.get("stand_z", lz)),
		"prompt_y_off": float(d.get("prompt_y_off", 1.65)),
		"radius": maxf(0.6, float(d.get("radius", 1.85))),
		"prompt": String(d.get("prompt", "Interact")),
		"mode": mode_s,
		"hold_sec": maxf(0.25, float(d.get("hold_sec", 1.4))) if mode_s == "hold" else float(d.get("hold_sec", 0.0)),
		"cooldown": maxf(0.0, float(d.get("cooldown", 0.0))),
		"sfx": String(d.get("sfx", default_sfx)),
		"carry_item": String(d.get("carry_item", "")),
		"carry_label": String(d.get("carry_label", "")),
		"cost": (d.get("cost", {}) as Dictionary).duplicate() if (d.get("cost", {}) is Dictionary) else {},
		"gain": (d.get("gain", {}) as Dictionary).duplicate() if (d.get("gain", {}) is Dictionary) else {},
		"car_temp_boost": float(d.get("car_temp_boost", 0.0)),
		"cond_gain": float(d.get("cond_gain", 0.0)),
		"faction": (d.get("faction", {}) as Dictionary).duplicate() if (d.get("faction", {}) is Dictionary) else {},
		"flag": String(d.get("flag", "")),
		"loco_delegate": String(d.get("loco_delegate", "")),
		"title": String(d.get("title", "")),
		"kicker": String(d.get("kicker", "")),
		"body": String(d.get("body", "")),
		"say": String(d.get("say", "")),
	}


func _rebuild_index() -> void:
	_all_props.clear()
	_by_id.clear()
	_by_car_floor.clear()

	for e in _aft_entries:
		_index_entry(e)
	var fwd_src: Array[Dictionary] = _fwd_entries if _fwd_loaded else _fallback_fwd_entries()
	for e in fwd_src:
		_index_entry(e)


func _index_entry(e: Dictionary) -> void:
	var pid: String = String(e["id"])
	if pid == "" or _by_id.has(pid):
		return
	_all_props.append(e)
	_by_id[pid] = e
	var key: String = "%s:%d" % [String(e["car"]), int(e["floor"])]
	if not _by_car_floor.has(key):
		var bucket: Array[Dictionary] = []
		_by_car_floor[key] = bucket
	(_by_car_floor[key] as Array).append(e)


func get_all_interactables() -> Array[Dictionary]:
	ensure_loaded()
	return _all_props


func get_car_interactables(car_id: String, floor_i: int = -1) -> Array[Dictionary]:
	ensure_loaded()
	var out: Array[Dictionary] = []
	if floor_i >= 0:
		var key: String = "%s:%d" % [car_id, floor_i]
		if _by_car_floor.has(key):
			for e in (_by_car_floor[key] as Array):
				out.append(e as Dictionary)
		return out
	for fl in [0, 1]:
		var key_fl: String = "%s:%d" % [car_id, fl]
		if _by_car_floor.has(key_fl):
			for e in (_by_car_floor[key_fl] as Array):
				out.append(e as Dictionary)
	return out


func get_prop_by_id(prop_id: String) -> Dictionary:
	ensure_loaded()
	return _by_id.get(prop_id, {}) as Dictionary


func get_prop_distance(gs: GameState, entry: Dictionary) -> float:
	if entry.is_empty():
		return INF
	var ci: int = gs.find_car_idx(String(entry["car"]))
	var base_x: float = float(ci) * GameData.CAR_LEN
	var d_stand: float = Vector2(base_x + float(entry["stand_x"]) - gs.player_x, float(entry["stand_z"]) - gs.player_z).length()
	var d_local: float = Vector2(base_x + float(entry["local_x"]) - gs.player_x, float(entry["local_z"]) - gs.player_z).length()
	return minf(d_stand, d_local)


func find_nearest_prop(gs: GameState, max_scale: float = 1.0) -> Dictionary:
	ensure_loaded()
	if gs == null or gs.carriages.is_empty():
		return {}
	var ci: int = gs.get_player_car_idx()
	var car_id: String = String(gs.carriages[ci]["id"])
	var key: String = "%s:%d" % [car_id, gs.floor_idx]
	if not _by_car_floor.has(key):
		return {}
	var base_x: float = float(ci) * GameData.CAR_LEN
	var best: Dictionary = {}
	var best_score: float = INF
	var best_exact_stand: bool = false
	for item in (_by_car_floor[key] as Array):
		var e: Dictionary = item as Dictionary
		var d_stand: float = Vector2(base_x + float(e["stand_x"]) - gs.player_x, float(e["stand_z"]) - gs.player_z).length()
		var d_local: float = Vector2(base_x + float(e["local_x"]) - gs.player_x, float(e["local_z"]) - gs.player_z).length()
		var d: float = minf(d_stand, d_local)
		var max_r: float = float(e["radius"]) * max_scale
		if d > max_r:
			continue
		var exact_stand: bool = d_stand <= 0.12
		var score: float = d
		if gs.carrying_crate != "" and String(e["mode"]) == "deliver" and String(e["carry_item"]) == gs.carrying_crate:
			score -= 0.55
		if exact_stand and not best_exact_stand:
			best_exact_stand = true
			best_score = score
			best = e
		elif exact_stand == best_exact_stand and score < best_score:
			best_score = score
			best = e
	return best


func find_prop_near_local_point(gs: GameState, train_x: float, train_z: float, floor_i: int, snap_r: float = 1.8) -> Dictionary:
	ensure_loaded()
	if gs == null or gs.carriages.is_empty():
		return {}
	var center_ci: int = clampi(int(floor(train_x / GameData.CAR_LEN)), 0, gs.carriages.size() - 1)
	var best: Dictionary = {}
	var best_score: float = INF
	for ci in [center_ci, center_ci - 1, center_ci + 1]:
		if ci < 0 or ci >= gs.carriages.size():
			continue
		var car_id: String = String(gs.carriages[ci]["id"])
		var key: String = "%s:%d" % [car_id, floor_i]
		if not _by_car_floor.has(key):
			continue
		var base_x: float = float(ci) * GameData.CAR_LEN
		for item in (_by_car_floor[key] as Array):
			var e: Dictionary = item as Dictionary
			var d_stand: float = Vector2(base_x + float(e["stand_x"]) - train_x, float(e["stand_z"]) - train_z).length()
			var d_local: float = Vector2(base_x + float(e["local_x"]) - train_x, float(e["local_z"]) - train_z).length()
			var d: float = minf(d_stand, d_local)
			if d > snap_r:
				continue
			var score: float = d
			if gs.carrying_crate != "" and String(e["mode"]) == "deliver" and String(e["carry_item"]) == gs.carrying_crate:
				score -= 0.55
			if score < best_score:
				best_score = score
				best = e
	return best


static func prop_stand_pos(gs: GameState, entry: Dictionary) -> Vector2:
	var ci: int = gs.find_car_idx(String(entry["car"]))
	return Vector2(float(ci) * GameData.CAR_LEN + float(entry["stand_x"]), float(entry["stand_z"]))


static func prop_world_anchor(gs: GameState, track: TrackSpline, entry: Dictionary) -> Vector3:
	var ci: int = gs.find_car_idx(String(entry["car"]))
	var tx: float = float(ci) * GameData.CAR_LEN + float(entry["local_x"])
	var ty: float = GameData.deck_base_y(int(entry["floor"])) + float(entry.get("prompt_y_off", 1.65))
	var tz: float = float(entry["local_z"])
	return track.local_to_world(tx, ty, tz)


static func prop_world_floor_pos(gs: GameState, track: TrackSpline, entry: Dictionary) -> Vector3:
	var ci: int = gs.find_car_idx(String(entry["car"]))
	var tx: float = float(ci) * GameData.CAR_LEN + float(entry["local_x"])
	var ty: float = GameData.deck_base_y(int(entry["floor"])) + 0.025
	var tz: float = float(entry["local_z"])
	return track.local_to_world(tx, ty, tz)


static func humanize_carry_item(item_id: String, explicit_label: String = "") -> String:
	if explicit_label != "":
		return explicit_label
	match item_id:
		"herb_crate": return "Herb Crate"
		"hot_ration_kettle": return "Hot Ration Kettle"
		"forged_parts_kit": return "Forged Parts Kit"
		"archive_dossier": return "Archive Dossier"
	return item_id.replace("_", " ").capitalize()


static func clean_short_label(entry: Dictionary) -> String:
	var raw: String = String(entry.get("prompt", "Interact")).strip_edges()
	if raw.begins_with("Hold [E] "):
		raw = raw.substr(9).strip_edges()
	elif raw.begins_with("HOLD [E] "):
		raw = raw.substr(9).strip_edges()
	elif raw.begins_with("[E] "):
		raw = raw.substr(4).strip_edges()
	if raw == "" and String(entry.get("title", "")) != "":
		raw = String(entry["title"])
	return raw if raw != "" else "Interact"


static func _format_bonus_summary(entry: Dictionary) -> String:
	var parts: Array[String] = []
	var gain: Dictionary = entry.get("gain", {}) as Dictionary
	for k in gain.keys():
		var v: int = int(round(float(gain[k])))
		if v != 0:
			var tag: String = String(SHORT_RES_NAMES.get(String(k), String(k).to_upper()))
			parts.append("%s%d %s" % ["+" if v > 0 else "", v, tag])
	var tb: float = float(entry.get("car_temp_boost", 0.0))
	if absf(tb) >= 0.5:
		parts.append("%s%d°C" % ["+" if tb > 0.0 else "", int(round(tb))])
	var cg: float = float(entry.get("cond_gain", 0.0))
	if absf(cg) >= 0.5:
		parts.append("%s%d%% COND" % ["+" if cg > 0.0 else "", int(round(cg))])
	if parts.is_empty():
		return ""
	return " (%s)" % ", ".join(parts)


static func get_effective_cooldown(gs: GameState, entry: Dictionary) -> float:
	var pid: String = String(entry.get("id", ""))
	var cd: float = gs.get_prop_cooldown(pid)
	var loco_del: String = String(entry.get("loco_delegate", ""))
	if loco_del == "tannoy_mic":
		cd = maxf(cd, gs.loco_tannoy_cd)
	elif loco_del == "coolant_valve":
		cd = maxf(cd, gs.loco_valve_cd)
	return cd


static func format_prop_prompt(gs: GameState, entry: Dictionary) -> String:
	if entry.is_empty():
		return "[E] Interact"
	var short_lbl: String = clean_short_label(entry)
	var mode: String = String(entry.get("mode", "instant"))
	var carry_item: String = String(entry.get("carry_item", ""))
	var carry_lbl: String = humanize_carry_item(carry_item, String(entry.get("carry_label", "")))

	# Dual-purpose delivery override if carrying matching item
	if mode != "pickup" and mode != "deliver" and carry_item != "" and gs.carrying_crate == carry_item:
		mode = "deliver"

	var cd: float = get_effective_cooldown(gs, entry)
	if cd > 0.0:
		var cd_lbl: String = short_lbl
		var paren_idx: int = cd_lbl.find(" (")
		if paren_idx > 0:
			cd_lbl = cd_lbl.substr(0, paren_idx)
		return "(%ds) %s" % [int(ceil(cd)), cd_lbl]

	match mode:
		"hold":
			return "Hold [E] %s" % short_lbl
		"inspect":
			var lo: String = short_lbl.to_lower()
			if lo.begins_with("inspect") or lo.begins_with("read") or lo.begins_with("examine") or lo.begins_with("spin"):
				return "[E] %s" % short_lbl
			return "[E] Inspect %s" % short_lbl
		"pickup":
			if gs.carrying_crate != "":
				return "[E] Carrying %s ([Q] Drop)" % gs.get_carrying_display_label()
			var lo_p: String = short_lbl.to_lower()
			if lo_p.begins_with("pick up") or lo_p.begins_with("collect") or lo_p.begins_with("take"):
				return "[E] %s" % short_lbl
			return "[E] Pick Up %s" % (carry_lbl if carry_lbl != "" else short_lbl)
		"deliver":
			if gs.carrying_crate == carry_item and carry_item != "":
				if "(" in short_lbl:
					return "[E] %s" % short_lbl
				var bonus: String = _format_bonus_summary(entry)
				if short_lbl.to_lower().begins_with("deliver") or short_lbl.to_lower().begins_with("install") or short_lbl.to_lower().begins_with("cross-reference"):
					return "[E] %s%s" % [short_lbl, bonus]
				return "[E] Deliver %s%s" % [carry_lbl, bonus]
			var base_d: String = short_lbl
			var p_idx: int = base_d.find(" (")
			if p_idx > 0:
				base_d = base_d.substr(0, p_idx)
			return "[E] %s · Need %s" % [base_d, carry_lbl]
	return "[E] %s" % short_lbl


static func hold_progress_label(entry: Dictionary) -> String:
	var s: String = clean_short_label(entry)
	var p_idx: int = s.find(" (")
	if p_idx > 0:
		s = s.substr(0, p_idx)
	return s


func can_begin_hold(gs: GameState, entry: Dictionary, emit_feedback: bool = false) -> bool:
	if entry.is_empty() or not gs.started or gs.over_reason != "":
		return false
	var cd: float = get_effective_cooldown(gs, entry)
	var short_lbl: String = clean_short_label(entry)
	if cd > 0.0:
		if emit_feedback:
			gs.sfx_requested.emit("deny")
			gs.say("%s cooling down (%ds)." % [short_lbl, int(ceil(cd))])
		return false
	var cost: Dictionary = entry.get("cost", {}) as Dictionary
	if not gs.can_afford(cost):
		if emit_feedback:
			gs.sfx_requested.emit("deny")
			gs.say("Not enough supplies for: %s." % short_lbl)
		return false
	return true


func execute_prop(gs: GameState, entry: Dictionary, train: Node = null, from_hold_complete: bool = false) -> bool:
	if entry.is_empty() or gs == null or not gs.started or gs.over_reason != "":
		return false
	var pid: String = String(entry.get("id", ""))
	var car_id: String = String(entry.get("car", ""))
	var car_idx: int = gs.find_car_idx(car_id)
	var mode: String = String(entry.get("mode", "instant"))
	var carry_item: String = String(entry.get("carry_item", ""))
	var carry_lbl: String = humanize_carry_item(carry_item, String(entry.get("carry_label", "")))
	var short_lbl: String = clean_short_label(entry)
	var cost: Dictionary = entry.get("cost", {}) as Dictionary
	var gain: Dictionary = entry.get("gain", {}) as Dictionary
	var faction_d: Dictionary = entry.get("faction", {}) as Dictionary
	var temp_boost: float = float(entry.get("car_temp_boost", 0.0))
	var cond_gain: float = float(entry.get("cond_gain", 0.0))
	var flag_name: String = String(entry.get("flag", ""))
	var sfx: String = String(entry.get("sfx", "confirm"))
	var say_txt: String = String(entry.get("say", ""))
	var cd_sec: float = float(entry.get("cooldown", 0.0))
	var loco_del: String = String(entry.get("loco_delegate", ""))

	# Dual-purpose delivery override when holding matching item
	if mode != "pickup" and mode != "deliver" and carry_item != "" and gs.carrying_crate == carry_item:
		mode = "deliver"

	# Hold-mode gate when invoked as a quick tap rather than completed hold
	if mode == "hold" and not from_hold_complete:
		if not can_begin_hold(gs, entry, true):
			return false
		gs.say("Hold [E] — %s." % short_lbl)
		return false

	# Loco delegate stations
	if loco_del != "":
		var cur_cd_l: float = get_effective_cooldown(gs, entry)
		if cur_cd_l > 0.0:
			gs.sfx_requested.emit("deny")
			gs.say("%s cooling down (%ds)." % [short_lbl, int(ceil(cur_cd_l))])
			return false
		gs.interact_loco_object(loco_del)
		if cd_sec > 0.0:
			gs.set_prop_cooldown(pid, cd_sec)
		_trigger_visual_fx(pid, gs, train)
		return true

	# Inspect mode: open diegetic Inspection Card modal
	if mode == "inspect":
		var manual_cd: float = gs.get_prop_cooldown(pid)
		if manual_cd > 0.0:
			gs.sfx_requested.emit("deny")
			gs.say("%s cooling down (%ds)." % [short_lbl, int(ceil(manual_cd))])
			return false
		var first_time: bool = not bool(gs.inspected_props.get(pid, false))
		if first_time and gs.can_afford(cost):
			if not gs.sandbox:
				for k in cost.keys():
					gs.res[k] = clampf(float(gs.res.get(k, 0.0)) - float(cost[k]), 0.0, 100.0)
			if not gain.is_empty():
				gs.apply_res(gain)
			if not faction_d.is_empty():
				gs.apply_faction(faction_d)
			if absf(temp_boost) > 0.001:
				gs.boost_carriage_temp(car_idx, temp_boost)
			if absf(cond_gain) > 0.001 and car_idx >= 0 and car_idx < gs.carriages.size():
				gs.carriages[car_idx]["condition"] = clampf(float(gs.carriages[car_idx]["condition"]) + cond_gain, 0.0, 100.0)
		if flag_name != "":
			gs.flags[flag_name] = true
		gs.inspected_props[pid] = true
		var car_short: String = String(gs.carriages[car_idx]["short"]) if (car_idx >= 0 and car_idx < gs.carriages.size()) else car_id.to_upper()
		var kicker_txt: String = String(entry.get("kicker", ""))
		if kicker_txt == "":
			kicker_txt = "%s · %s DECK INSPECTION" % [car_short, "UPPER" if int(entry.get("floor", 0)) == 1 else "LOWER"]
		var title_txt: String = String(entry.get("title", ""))
		if title_txt == "":
			title_txt = short_lbl
		var body_txt: String = String(entry.get("body", ""))
		if body_txt == "":
			body_txt = say_txt if say_txt != "" else "Standard shipboard inspection logged."
		gs.active_inspection = {
			"id": pid,
			"car": car_id,
			"floor": int(entry.get("floor", 0)),
			"kicker": kicker_txt,
			"title": title_txt,
			"body": body_txt,
			"origin_x": gs.player_x,
			"origin_z": gs.player_z,
			"origin_floor": gs.floor_idx,
		}
		gs.sfx_requested.emit(sfx if sfx != "" else "page")
		_trigger_visual_fx(pid, gs, train)
		if say_txt != "":
			gs.say(say_txt)
		gs.state_changed.emit()
		return true

	# Cooldown enforcement for instant / hold / pickup / deliver
	var rem_cd: float = gs.get_prop_cooldown(pid)
	if rem_cd > 0.0:
		gs.sfx_requested.emit("deny")
		gs.say("%s cooling down (%ds)." % [short_lbl, int(ceil(rem_cd))])
		return false

	# Pickup mode
	if mode == "pickup":
		if gs.carrying_crate != "":
			gs.sfx_requested.emit("deny")
			gs.say("Hands full (%s) — deliver it or press [Q] to drop." % gs.get_carrying_display_label())
			return false
		if not gs.can_afford(cost):
			gs.sfx_requested.emit("deny")
			gs.say("Not enough supplies for: %s." % short_lbl)
			return false
		if not gs.sandbox:
			for k in cost.keys():
				gs.res[k] = clampf(float(gs.res.get(k, 0.0)) - float(cost[k]), 0.0, 100.0)
		var item_key: String = carry_item if carry_item != "" else pid
		gs.carrying_crate = item_key
		gs.carrying_label = humanize_carry_item(item_key, String(entry.get("carry_label", "")))
		if not gain.is_empty():
			gs.apply_res(gain)
		if not faction_d.is_empty():
			gs.apply_faction(faction_d)
		if flag_name != "":
			gs.flags[flag_name] = true
		if cd_sec > 0.0:
			gs.set_prop_cooldown(pid, cd_sec)
		gs.sfx_requested.emit(sfx if (sfx != "" and sfx != "confirm") else "cratePickup")
		_trigger_visual_fx(pid, gs, train)
		gs.say(say_txt if say_txt != "" else ("Picked up %s." % gs.carrying_label))
		gs.counters["actions"] = int(gs.counters.get("actions", 0)) + 1
		gs.state_changed.emit()
		return true

	# Deliver mode
	if mode == "deliver":
		if gs.carrying_crate == "" or (carry_item != "" and gs.carrying_crate != carry_item):
			gs.sfx_requested.emit("deny")
			gs.say("Requires %s to complete this delivery." % carry_lbl)
			return false
		if not gs.can_afford(cost):
			gs.sfx_requested.emit("deny")
			gs.say("Not enough supplies for: %s." % short_lbl)
			return false
		var delivered_name: String = gs.get_carrying_display_label()
		gs.carrying_crate = ""
		gs.carrying_label = ""
		if not gs.sandbox:
			for k in cost.keys():
				gs.res[k] = clampf(float(gs.res.get(k, 0.0)) - float(cost[k]), 0.0, 100.0)
		if not gain.is_empty():
			gs.apply_res(gain)
		if not faction_d.is_empty():
			gs.apply_faction(faction_d)
		if absf(temp_boost) > 0.001:
			gs.boost_carriage_temp(car_idx, temp_boost)
		if absf(cond_gain) > 0.001 and car_idx >= 0 and car_idx < gs.carriages.size():
			gs.carriages[car_idx]["condition"] = clampf(float(gs.carriages[car_idx]["condition"]) + cond_gain, 0.0, 100.0)
			gs.flags["repair_%s" % car_id] = true
		if flag_name != "":
			gs.flags[flag_name] = true
		gs.flags["action_%s" % car_id] = true
		if cd_sec > 0.0:
			gs.set_prop_cooldown(pid, cd_sec)
		gs.sfx_requested.emit(sfx if (sfx != "" and sfx != "confirm") else "crateDeliver")
		_trigger_visual_fx(pid, gs, train)
		gs.say(say_txt if say_txt != "" else ("Delivered %s." % delivered_name))
		gs.counters["actions"] = int(gs.counters.get("actions", 0)) + 1
		gs.state_changed.emit()
		return true

	# Instant & completed Hold modes
	if not gs.can_afford(cost):
		gs.sfx_requested.emit("deny")
		gs.say("Not enough supplies for: %s." % short_lbl)
		return false
	if not gs.sandbox:
		for k in cost.keys():
			gs.res[k] = clampf(float(gs.res.get(k, 0.0)) - float(cost[k]), 0.0, 100.0)
	if not gain.is_empty():
		gs.apply_res(gain)
	if not faction_d.is_empty():
		gs.apply_faction(faction_d)
	if absf(temp_boost) > 0.001:
		gs.boost_carriage_temp(car_idx, temp_boost)
	if absf(cond_gain) > 0.001 and car_idx >= 0 and car_idx < gs.carriages.size():
		gs.carriages[car_idx]["condition"] = clampf(float(gs.carriages[car_idx]["condition"]) + cond_gain, 0.0, 100.0)
		if cond_gain > 0.0:
			gs.flags["repair_%s" % car_id] = true
	if flag_name != "":
		gs.flags[flag_name] = true
	gs.flags["action_%s" % car_id] = true
	if cd_sec > 0.0:
		gs.set_prop_cooldown(pid, cd_sec)
	gs.sfx_requested.emit(sfx if sfx != "" else "confirm")
	_trigger_visual_fx(pid, gs, train)
	var car_lbl: String = String(gs.carriages[car_idx]["short"]) if (car_idx >= 0 and car_idx < gs.carriages.size()) else car_id.to_upper()
	gs.say(say_txt if say_txt != "" else ("%s: %s." % [car_lbl, short_lbl]))
	gs.counters["actions"] = int(gs.counters.get("actions", 0)) + 1
	gs.state_changed.emit()
	return true


func _trigger_visual_fx(prop_id: String, gs: GameState, train: Node) -> void:
	if train == null or prop_id == "":
		return
	var interiors = train.get("_interiors")
	if interiors != null and interiors.has_method("trigger_prop_fx"):
		interiors.call("trigger_prop_fx", prop_id, gs)
