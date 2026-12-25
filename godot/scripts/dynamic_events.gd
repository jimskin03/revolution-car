class_name DynamicEvents
extends RefCounted


static func _rand_int(lo: int, hi: int) -> int:
	return int(round(lerpf(float(lo), float(hi), randf())))


static func _pick(arr: Array):
	if arr.is_empty():
		return null
	return arr[randi() % arr.size()]


static func roll_dynamic_weather(continent: Dictionary, prev_id: String = "") -> Dictionary:
	var weights: Dictionary = continent.get("weather_weights", {})
	var entries: Array = []
	for k in weights.keys():
		var w: float = float(weights[k])
		if w > 0.0:
			var adj: float = w * 0.42 if (String(k) == prev_id and weights.size() > 1) else w
			entries.append([String(k), adj])
	if entries.is_empty():
		entries = [["snow", 0.5], ["clear", 0.3], ["coldsnap", 0.2]]
	var total: float = 0.0
	for e in entries:
		total += float(e[1])
	var r: float = randf() * total
	var chosen: String = entries[0][0]
	for e in entries:
		r -= float(e[1])
		if r <= 0.0:
			chosen = e[0]
			break

	var meta: Dictionary = GameData.WEATHER_META.get(chosen, GameData.WEATHER_META["snow"])
	var bt: Array = continent.get("base_temp_c", [-40, -20])
	var ts: Array = meta["temp_shift"]
	var wr: Array = meta["wind_range"]
	var temp_c: int = _rand_int(int(bt[0]), int(bt[1])) + _rand_int(int(ts[0]), int(ts[1]))
	var wind_kmh: int = _rand_int(int(wr[0]), int(wr[1]))
	var forecast_line: String = String(_pick(meta["forecasts"]))
	var forecast: String = "%s (%s: %d°C, %d km/h)" % [forecast_line, continent["name"], temp_c, wind_kmh]

	return {
		"id": chosen,
		"label": meta["label"],
		"temp_c": temp_c,
		"wind_kmh": wind_kmh,
		"heat_drain": float(meta["heat_drain"]),
		"speed_mult": float(meta["speed_mult"]),
		"wear_mult": float(meta["wear_mult"]),
		"morale_delta": float(meta["morale_delta"]),
		"forecast": forecast,
	}


static func generate_dynamic_event(
	continent: Dictionary,
	weather: Dictionary,
	lowest_res: String,
	worst_car_name: String,
	hostile_faction: Dictionary,
	seen_seed_ids: Dictionary
) -> Dictionary:
	var seeds: Array = continent.get("event_seeds", [])
	var unseen: Array = []
	for sd in seeds:
		if not seen_seed_ids.has(sd["id"]):
			unseen.append(sd)
	if not unseen.is_empty() and randf() < 0.62:
		var chosen: Dictionary = _pick(unseen)
		seen_seed_ids[chosen["id"]] = true
		return chosen.duplicate(true)

	var cname: String = String(continent["name"])
	var lm: String = String(continent["landmark_name"])
	var region: String = String(continent["region"])
	var wlabel: String = String(weather["label"])
	var wtemp: int = int(weather["temp_c"])
	var wwind: int = int(weather["wind_kmh"])
	var res_label: String = String(GameData.RES_LABELS.get(lowest_res, "supplies"))

	var templates: Array = [
		{
			"kicker": "%s · %s" % [cname, wlabel],
			"title": "Relay signal near %s" % lm,
			"body": "Through %d°C %s and %d km/h crosswinds, operators catch a repeating salvage beacon near %s. Stopping risks hull chill, yet the caches look intact." % [wtemp, wlabel.to_lower(), wwind, lm],
			"choices": [
				{"label": "Slow & send an expedition sled", "detail": "Salvage parts and water before the front closes", "res": {"parts": 11, "water": 6, "heat": -6}, "faction": {"guild": 5, "independents": 3}},
				{"label": "Broadcast coordinates and press on", "detail": "Keep speed steady and boost spirits", "res": {"morale": 5, "order": 2}, "faction": {"directorate": 3, "commons": 2}},
			],
		},
		{
			"kicker": "%s Crossing" % cname,
			"title": "%s strains %s" % [wlabel, worst_car_name],
			"body": "Gusts of %d km/h sweeping off %s force snow and grit into %s. Meanwhile %s sit dangerously thin." % [wwind, region, worst_car_name, res_label],
			"choices": [
				{"label": "Divert crews to brace the hull", "detail": "Spend parts to protect every carriage", "res": {"parts": -6, "heat": 3}, "cond_all": 5, "faction": {"guild": 6}},
				{"label": "Keep crews on core production", "detail": "Prioritise %s, accept wear" % res_label, "res": {lowest_res: 9}, "cond_all": -4, "faction": {"commons": 3, "guild": -4}},
			],
		},
		{
			"kicker": "%s Sighting" % lm,
			"title": "Lantern vigil for %s" % cname,
			"body": "As the silhouette of %s glides past the frosted glass, older passengers gather to share pre-freeze memories of %s." % [lm, cname],
			"choices": [
				{"label": "Dim the hallway lights & join them", "detail": "Save heat and lift morale train-wide", "res": {"morale": 9, "heat": 4}, "faction": {"commons": 5, "rear": 6, "directorate": -2}},
				{"label": "Keep full shifts & log history", "detail": "Order holds steady, extra rations saved", "res": {"order": 6, "food": 4}, "faction": {"directorate": 5, "rear": -3}},
			],
		},
	]

	if not hostile_faction.is_empty():
		var hkey: String = String(hostile_faction["key"])
		templates.append({
			"kicker": "%s · Unrest" % cname,
			"title": "%s seize the %s window" % [hostile_faction["name"], cname],
			"body": "%s uses the %s outside %s as leverage, blocking the coupling until command addresses %s." % [hostile_faction["leader"], wlabel.to_lower(), lm, res_label],
			"choices": [
				{"label": "Negotiate concessions on the spot", "detail": "Ease tensions before the coupling freezes", "res": {"morale": 4, "parts": -5, "food": -4}, "faction": {hkey: 12}},
				{"label": "Clear the passage by directive", "detail": "Hold order firm at the cost of loyalty", "res": {"order": 6, "morale": -4}, "faction": {hkey: -8, "directorate": 4}},
			],
		})

	return _pick(templates)


static func roll_turbulence_event(
	weather_id: String,
	sector_label: String,
	forced_sev: String = "",
	forced_cause: String = ""
) -> Dictionary:
	var high_risk_w: bool = weather_id in ["whiteout", "icestorm", "duststorm"]
	var high_risk_s: bool = sector_label in ["Abyssal Viaduct", "Hairpin Gorge", "Ridge Descent", "Mountain Ledge", "Highland Sky-Bridge", "Switchback Spiral", "Frozen Strait Causeway", "Tundra Chicane"]
	var sev_prob: float = 0.34 + (0.08 if high_risk_w else 0.0) + (0.07 if high_risk_s else 0.0)
	var severity: String = forced_sev if forced_sev in ["mild", "severe"] else ("severe" if randf() < sev_prob else "mild")

	var meta: Dictionary = GameData.TURBULENCE_CAUSES[0]
	if forced_cause != "":
		for c in GameData.TURBULENCE_CAUSES:
			if c["id"] == forced_cause:
				meta = c
				break
	else:
		var weighted: Array = []
		var total: float = 0.0
		for c in GameData.TURBULENCE_CAUSES:
			var w: float = float(c["base_weight"])
			var cid: String = String(c["id"])
			if weather_id in ["whiteout", "icestorm"] and cid in ["storm_gust", "avalanche", "icefall"]:
				w *= 1.65
			if weather_id == "coldsnap" and cid == "rail_snap":
				w *= 1.9
			if weather_id == "duststorm" and cid in ["debris_strike", "storm_gust"]:
				w *= 1.5
			if sector_label in ["Abyssal Viaduct", "Hairpin Gorge", "Highland Sky-Bridge", "Frozen Strait Causeway"] and cid == "bridge_resonance":
				w *= 2.4
			if sector_label in ["Mountain Ledge", "Ridge Descent", "Avalanche Tunnel", "Switchback Spiral", "Rift Ice Canyon", "Sub-Glacial Bore"] and cid in ["avalanche", "icefall"]:
				w *= 1.75
			if sector_label in ["Glacier S-Bend", "Tundra Chicane"] and cid in ["broken_track", "rail_snap"]:
				w *= 1.4
			weighted.append([c, w])
			total += w
		var r: float = randf() * total
		for item in weighted:
			r -= float(item[1])
			if r <= 0.0:
				meta = item[0]
				break

	return {
		"severity": severity,
		"cause_id": meta["id"],
		"cause_label": meta["label"],
		"headline": meta["severe_line"] if severity == "severe" else meta["mild_line"],
		"duration": (7.5 + randf() * 2.5) if severity == "severe" else (5.5 + randf() * 3.0),
		"wear_hit": 2.8 if severity == "severe" else 0.8,
		"morale_hit": 4.0 if severity == "severe" else 1.0,
	}
