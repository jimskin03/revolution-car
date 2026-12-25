class_name TrackSpline
extends RefCounted

const SECTOR_LEN: float = 900.0
const TRACK_CYCLE_LEN: float = SECTOR_LEN * 12.0 # 10800m repeating transcontinental 12-route loop
const U_MIN: float = -900.0
const U_MAX: float = 1600.0
const SAMPLE_COUNT: int = 626
const DU: float = (U_MAX - U_MIN) / float(SAMPLE_COUNT - 1) # 4.0m
const U_REF: float = GameData.TRAIN_TOTAL_LEN * 0.5 # 90m

const TRACK_SECTORS: Array = [
	{"id": "meridian_straight", "icon": "-", "label": "Meridian Straight", "tagline": "Arrow-straight transcontinental main line across vast frozen plains", "start_s": 0.0, "end_s": 900.0, "jump_s": 450.0},
	{"id": "mountain_ascent", "icon": "^", "label": "Mountain Ledge", "tagline": "Long steady climb ascending sheer rock-and-ice canyon walls", "start_s": 900.0, "end_s": 1800.0, "jump_s": 1350.0},
	{"id": "abyssal_bridge", "icon": "=", "label": "Abyssal Viaduct", "tagline": "Arrow-straight monumental steel span over a deep glacial chasm", "start_s": 1800.0, "end_s": 2700.0, "jump_s": 2250.0},
	{"id": "eastbound_sweep", "icon": ">", "label": "Eastbound Sweep", "tagline": "Gentle sweeping left curve skirting frozen megacity ruins", "start_s": 2700.0, "end_s": 3600.0, "jump_s": 3150.0},
	{"id": "mountain_descent", "icon": "v", "label": "Ridge Descent", "tagline": "Long steady downhill grade plunging down a windswept glacier pass", "start_s": 3600.0, "end_s": 4500.0, "jump_s": 4050.0},
	{"id": "trestle_gorge", "icon": "n", "label": "Avalanche Tunnel", "tagline": "Arrow-straight snow-crusted avalanche sheds across the gorge", "start_s": 4500.0, "end_s": 5400.0, "jump_s": 4950.0},
	{"id": "frozen_strait", "icon": "#", "label": "Frozen Strait Causeway", "tagline": "Arrow-straight endless sea-ice viaduct across a shattered glacier strait", "start_s": 5400.0, "end_s": 6300.0, "jump_s": 5850.0},
	{"id": "crater_sbend", "icon": "~", "label": "Glacier S-Bend", "tagline": "Wide, graceful gentle S-skew through frozen river valleys", "start_s": 6300.0, "end_s": 7200.0, "jump_s": 6750.0},
	{"id": "ice_canyon", "icon": "|", "label": "Rift Ice Canyon", "tagline": "Arrow-straight sheer twin-walled glacier fissure", "start_s": 7200.0, "end_s": 8100.0, "jump_s": 7650.0},
	{"id": "highland_climb", "icon": "@", "label": "Highland Climb", "tagline": "Gentle right-skewed mountain climb beneath towering ice spires", "start_s": 8100.0, "end_s": 9000.0, "jump_s": 8550.0},
	{"id": "sky_trestle", "icon": "+", "label": "Highland Sky-Bridge", "tagline": "Arrow-straight high-altitude steel trestle soaring above a whiteout abyss", "start_s": 9000.0, "end_s": 9900.0, "jump_s": 9450.0},
	{"id": "bore_tunnel", "icon": "O", "label": "Sub-Glacial Bore", "tagline": "Gentle descending rock-and-ice mountain bore tunnel", "start_s": 9900.0, "end_s": 10800.0, "jump_s": 10350.0},
]

var samples: Array[Dictionary] = []
var world_heading_rad: float = 0.0
var scroll_s: float = 0.0
var track_manual_offset: float = 250.0
var _last_ref_world_s: float = 250.0 + U_REF
var _ref_idx: int = 0
var _has_prev: bool = false
var _prev_scroll_s: float = 0.0


func _init() -> void:
	_ref_idx = int(round((U_REF - U_MIN) / DU))
	for i in range(SAMPLE_COUNT):
		var u: float = U_MIN + float(i) * DU
		samples.append({
			"u": u, "pos": Vector3(u, 0, 0),
			"tangent": Vector3.RIGHT, "right": Vector3.BACK, "up": Vector3.UP,
			"basis": Basis.IDENTITY, "yaw": 0.0, "pitch": 0.0, "bank": 0.0,
			"curvature": 0.0, "bridge_w": 0.0, "trestle_w": 0.0, "tunnel_w": 0.0, "canyon_w": 0.0,
			"cliff_side": 0.0, "cliff_height": 0.0, "valley_depth": 0.0, "world_s": u,
		})
	update(0.0)


func _mod_cycle(s: float) -> float:
	var m: float = fmod(s, TRACK_CYCLE_LEN)
	if m < 0.0:
		m += TRACK_CYCLE_LEN
	return m


func _sector_envelope(m: float, start_s: float, end_s: float, blend: float = 42.0) -> float:
	var center: float = (start_s + end_s) * 0.5
	var half: float = (end_s - start_s) * 0.5
	var d: float = m - center
	if d > TRACK_CYCLE_LEN * 0.5:
		d -= TRACK_CYCLE_LEN
	if d < -TRACK_CYCLE_LEN * 0.5:
		d += TRACK_CYCLE_LEN
	var ad: float = absf(d)
	if ad >= half + blend:
		return 0.0
	if ad <= half - blend:
		return 1.0
	return 1.0 - smoothstep(half - blend, half + blend, ad)


func eval_profile(world_s: float) -> Dictionary:
	var m: float = _mod_cycle(world_s)
	var b: float = 160.0
	var w_str: float = _sector_envelope(m, 0.0, 900.0, b)
	var w_asc: float = _sector_envelope(m, 900.0, 1800.0, b)
	var w_brg: float = _sector_envelope(m, 1800.0, 2700.0, b)
	var w_swp: float = _sector_envelope(m, 2700.0, 3600.0, b)
	var w_dsc: float = _sector_envelope(m, 3600.0, 4500.0, b)
	var w_trs: float = _sector_envelope(m, 4500.0, 5400.0, b)
	var w_fst: float = _sector_envelope(m, 5400.0, 6300.0, b)
	var w_sbn: float = _sector_envelope(m, 6300.0, 7200.0, b)
	var w_cyn: float = _sector_envelope(m, 7200.0, 8100.0, b)
	var w_hgc: float = _sector_envelope(m, 8100.0, 9000.0, b)
	var w_sky: float = _sector_envelope(m, 9000.0, 9900.0, b)
	var w_bor: float = _sector_envelope(m, 9900.0, 10800.0, b)
	var total_w: float = maxf(0.00001, w_str + w_asc + w_brg + w_swp + w_dsc + w_trs + w_fst + w_sbn + w_cyn + w_hgc + w_sky + w_bor)

	var sbn_phase: float = clampf((m - 6300.0) / 900.0, 0.0, 1.0)
	var sbn_kappa: float = sin(sbn_phase * TAU) * 0.0014

	var curvature: float = (
		w_str * 0.0 + w_asc * 0.00035 + w_brg * 0.0 + w_swp * -0.0013 +
		w_dsc * 0.0004 + w_trs * 0.0 + w_fst * 0.0 + w_sbn * sbn_kappa +
		w_cyn * 0.0 + w_hgc * 0.0012 + w_sky * 0.0 + w_bor * -0.0007
	) / total_w

	var grade: float = (
		w_str * 0.0 + w_asc * 0.085 + w_brg * 0.0 + w_swp * -0.035 +
		w_dsc * -0.095 + w_trs * -0.025 + w_fst * 0.0 + w_sbn * 0.020 +
		w_cyn * 0.030 + w_hgc * 0.080 + w_sky * 0.0 + w_bor * -0.060
	) / total_w

	var bank: float = clampf(curvature * 14.0, -0.055, 0.055)
	var bridge_w: float = clampf((w_brg + w_fst * 0.95 + w_sky * 1.0) / total_w, 0.0, 1.0)
	var trestle_w: float = clampf((w_trs + w_bor * 0.45) / total_w, 0.0, 1.0)
	var bore_w: float = clampf(w_bor / total_w, 0.0, 1.0)
	var tunnel_w: float = smoothstep(0.18, 0.55, maxf(trestle_w, bore_w))
	var canyon_w: float = clampf(w_cyn / total_w, 0.0, 1.0)
	var cliff_side: float = (
		w_asc * -1.0 + w_swp * -0.65 + w_dsc * -0.85 + w_sbn * -0.30 +
		w_hgc * 1.0 + w_bor * -0.75
	) / total_w
	var cliff_height: float = (
		w_asc * 78.0 + w_swp * 52.0 + w_dsc * 82.0 + w_trs * 58.0 + w_sbn * 54.0 +
		w_hgc * 94.0 + w_cyn * 92.0 + w_bor * 90.0
	) / total_w
	var valley_depth: float = (
		w_str * 18.0 + w_asc * 54.0 + w_brg * 95.0 + w_swp * 38.0 + w_dsc * 64.0 + w_trs * 74.0 +
		w_fst * 78.0 + w_sbn * 36.0 + w_cyn * 10.0 + w_hgc * 52.0 + w_sky * 115.0 + w_bor * 42.0
	) / total_w
	var idx: int = mini(TRACK_SECTORS.size() - 1, int(floor(m / SECTOR_LEN)))
	return {
		"curvature": curvature, "grade": grade, "bank": bank,
		"bridge_w": bridge_w, "trestle_w": trestle_w, "tunnel_w": tunnel_w, "canyon_w": canyon_w,
		"cliff_side": cliff_side, "cliff_height": cliff_height, "valley_depth": valley_depth,
		"sector_id": TRACK_SECTORS[idx]["id"],
	}


func _fill_frame(s: Dictionary, x: float, y: float, z: float, yaw: float, prof: Dictionary, world_s: float) -> void:
	var pitch: float = atan(float(prof["grade"]))
	var cp: float = cos(pitch)
	var sp: float = sin(pitch)
	var cy: float = cos(yaw)
	var sy: float = sin(yaw)

	var tangent := Vector3(cp * cy, sp, cp * sy).normalized()
	var right := Vector3(-sy, 0.0, cy).normalized()
	var up := right.cross(tangent).normalized()

	var roll_basis := Basis(tangent, float(prof["bank"]))
	right = (roll_basis * right).normalized()
	up = (roll_basis * up).normalized()

	s["pos"] = Vector3(x, y, z)
	s["tangent"] = tangent
	s["right"] = right
	s["up"] = up
	s["basis"] = Basis(tangent, up, right)
	s["yaw"] = yaw
	s["pitch"] = pitch
	s["bank"] = float(prof["bank"])
	s["curvature"] = float(prof["curvature"])
	s["bridge_w"] = float(prof["bridge_w"])
	s["trestle_w"] = float(prof["trestle_w"])
	s["tunnel_w"] = float(prof["tunnel_w"])
	s["canyon_w"] = float(prof["canyon_w"])
	s["cliff_side"] = float(prof["cliff_side"])
	s["cliff_height"] = float(prof["cliff_height"])
	s["valley_depth"] = float(prof["valley_depth"])
	s["world_s"] = world_s


func update(base_scroll_m: float) -> void:
	var cur_s: float = base_scroll_m + track_manual_offset
	if _has_prev:
		var ds: float = cur_s - _prev_scroll_s
		if absf(ds) < 600.0:
			var ref_prof: Dictionary = eval_profile(cur_s + U_REF)
			world_heading_rad += float(ref_prof["curvature"]) * ds
	_has_prev = true
	_prev_scroll_s = cur_s
	scroll_s = cur_s
	_last_ref_world_s = cur_s + U_REF

	var ref_u: float = U_MIN + float(_ref_idx) * DU
	_fill_frame(samples[_ref_idx], ref_u, 0.0, 0.0, 0.0, eval_profile(cur_s + ref_u), cur_s + ref_u)

	var x: float = ref_u
	var y: float = 0.0
	var z: float = 0.0
	var yaw: float = 0.0
	for i in range(_ref_idx + 1, SAMPLE_COUNT):
		var u_mid: float = U_MIN + (float(i) - 0.5) * DU
		var mid_p: Dictionary = eval_profile(cur_s + u_mid)
		var mid_pitch: float = atan(float(mid_p["grade"]))
		var mid_yaw: float = yaw + float(mid_p["curvature"]) * (DU * 0.5)
		var cp: float = cos(mid_pitch)
		x += cp * cos(mid_yaw) * DU
		y += sin(mid_pitch) * DU
		z += cp * sin(mid_yaw) * DU
		yaw += float(mid_p["curvature"]) * DU
		var u: float = U_MIN + float(i) * DU
		_fill_frame(samples[i], x, y, z, yaw, eval_profile(cur_s + u), cur_s + u)

	x = ref_u
	y = 0.0
	z = 0.0
	yaw = 0.0
	for i in range(_ref_idx - 1, -1, -1):
		var u_mid: float = U_MIN + (float(i) + 0.5) * DU
		var mid_p: Dictionary = eval_profile(cur_s + u_mid)
		var mid_pitch: float = atan(float(mid_p["grade"]))
		var mid_yaw: float = yaw - float(mid_p["curvature"]) * (DU * 0.5)
		var cp: float = cos(mid_pitch)
		x -= cp * cos(mid_yaw) * DU
		y -= sin(mid_pitch) * DU
		z -= cp * sin(mid_yaw) * DU
		yaw -= float(mid_p["curvature"]) * DU
		var u: float = U_MIN + float(i) * DU
		_fill_frame(samples[i], x, y, z, yaw, eval_profile(cur_s + u), cur_s + u)


func sample(u: float) -> Dictionary:
	var f: float = clampf((u - U_MIN) / DU, 0.0, float(SAMPLE_COUNT) - 1.0001)
	var i0: int = int(floor(f))
	var i1: int = mini(SAMPLE_COUNT - 1, i0 + 1)
	var t: float = f - float(i0)
	var a: Dictionary = samples[i0]
	var b: Dictionary = samples[i1]

	var tang: Vector3 = (a["tangent"] as Vector3).lerp(b["tangent"] as Vector3, t).normalized()
	var right: Vector3 = (a["right"] as Vector3).lerp(b["right"] as Vector3, t).normalized()
	var up: Vector3 = (a["up"] as Vector3).lerp(b["up"] as Vector3, t).normalized()
	return {
		"u": u,
		"pos": (a["pos"] as Vector3).lerp(b["pos"] as Vector3, t),
		"tangent": tang,
		"right": right,
		"up": up,
		"basis": Basis(tang, up, right),
		"yaw": lerpf(float(a["yaw"]), float(b["yaw"]), t),
		"pitch": lerpf(float(a["pitch"]), float(b["pitch"]), t),
		"bank": lerpf(float(a["bank"]), float(b["bank"]), t),
		"curvature": lerpf(float(a["curvature"]), float(b["curvature"]), t),
		"bridge_w": lerpf(float(a["bridge_w"]), float(b["bridge_w"]), t),
		"trestle_w": lerpf(float(a["trestle_w"]), float(b["trestle_w"]), t),
		"tunnel_w": lerpf(float(a["tunnel_w"]), float(b["tunnel_w"]), t),
		"canyon_w": lerpf(float(a["canyon_w"]), float(b["canyon_w"]), t),
		"cliff_side": lerpf(float(a["cliff_side"]), float(b["cliff_side"]), t),
		"cliff_height": lerpf(float(a["cliff_height"]), float(b["cliff_height"]), t),
		"valley_depth": lerpf(float(a["valley_depth"]), float(b["valley_depth"]), t),
		"world_s": lerpf(float(a["world_s"]), float(b["world_s"]), t),
	}


func local_to_world(lx: float, ly: float, lz: float) -> Vector3:
	var s: Dictionary = sample(lx)
	return (s["pos"] as Vector3) + (s["up"] as Vector3) * ly + (s["right"] as Vector3) * lz


func world_to_local_at(world_pos: Vector3, car_idx: int) -> Vector3:
	var center_u: float = (float(car_idx) + 0.5) * GameData.CAR_LEN
	var s: Dictionary = sample(center_u)
	var delta: Vector3 = world_pos - (s["pos"] as Vector3)
	return Vector3(
		center_u + delta.dot(s["tangent"] as Vector3),
		delta.dot(s["up"] as Vector3),
		delta.dot(s["right"] as Vector3)
	)


func cycle_sector() -> Dictionary:
	var cur_mod: float = _mod_cycle(_last_ref_world_s)
	var cur_idx: int = mini(TRACK_SECTORS.size() - 1, int(floor(cur_mod / SECTOR_LEN)))
	var next_idx: int = (cur_idx + 1) % TRACK_SECTORS.size()
	var target: Dictionary = TRACK_SECTORS[next_idx]
	var delta: float = float(target["jump_s"]) - cur_mod
	if delta <= 20.0:
		delta += TRACK_CYCLE_LEN
	track_manual_offset += delta
	return target


func get_track_hud() -> Dictionary:
	var p: Dictionary = eval_profile(_last_ref_world_s)
	var info: Dictionary = TRACK_SECTORS[0]
	for s in TRACK_SECTORS:
		if s["id"] == p["sector_id"]:
			info = s
			break
	return {
		"id": info["id"],
		"icon": info["icon"],
		"label": info["label"],
		"tagline": info["tagline"],
		"grade_deg": int(round(rad_to_deg(atan(float(p["grade"]))))),
		"curve_deg": int(round(rad_to_deg(float(p["curvature"]) * GameData.TRAIN_TOTAL_LEN))),
		"is_bridge": float(p["bridge_w"]) > 0.35 or float(p["trestle_w"]) > 0.35,
		"is_tunnel": float(p["tunnel_w"]) > 0.35,
	}
