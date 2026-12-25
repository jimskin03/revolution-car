class_name TrackSpline
extends RefCounted

const SECTOR_LEN: float = 240.0
const TRACK_CYCLE_LEN: float = SECTOR_LEN * 6.0 # 1440m repeating loop
const U_MIN: float = -320.0
const U_MAX: float = 520.0
const SAMPLE_COUNT: int = 421
const DU: float = (U_MAX - U_MIN) / float(SAMPLE_COUNT - 1)
const U_REF: float = GameData.TRAIN_TOTAL_LEN * 0.5 # 90m

const TRACK_SECTORS: Array = [
	{"id": "mountain_ascent", "icon": "^", "label": "Mountain Ledge", "tagline": "Ascending sheer rock-and-ice canyon walls through the storm", "start_s": 0.0, "end_s": 240.0, "jump_s": 120.0},
	{"id": "abyssal_bridge", "icon": "=", "label": "Abyssal Viaduct", "tagline": "Towering frosted steel span over a deep glacial chasm", "start_s": 240.0, "end_s": 480.0, "jump_s": 360.0},
	{"id": "hairpin_turn", "icon": ">", "label": "Hairpin Gorge", "tagline": "Sharp banked curve skirting frozen megacity ruins", "start_s": 480.0, "end_s": 720.0, "jump_s": 600.0},
	{"id": "mountain_descent", "icon": "v", "label": "Ridge Descent", "tagline": "Plunging steep grade down a windswept glacier pass", "start_s": 720.0, "end_s": 960.0, "jump_s": 840.0},
	{"id": "trestle_gorge", "icon": "n", "label": "Avalanche Tunnel", "tagline": "Snow-crusted avalanche sheds plunging through darkness over the gorge", "start_s": 960.0, "end_s": 1200.0, "jump_s": 1080.0},
	{"id": "crater_sbend", "icon": "~", "label": "Glacier S-Bend", "tagline": "Banking alternating S-curves through frozen river gorges", "start_s": 1200.0, "end_s": 1440.0, "jump_s": 1320.0},
]

var samples: Array[Dictionary] = []
var world_heading_rad: float = 0.0
var scroll_s: float = 0.0
var track_manual_offset: float = 140.0
var _last_ref_world_s: float = 140.0 + U_REF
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
			"curvature": 0.0, "bridge_w": 0.0, "trestle_w": 0.0, "tunnel_w": 0.0,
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
	var w_asc: float = _sector_envelope(m, 0.0, 240.0, 42.0)
	var w_brg: float = _sector_envelope(m, 240.0, 480.0, 42.0)
	var w_hpn: float = _sector_envelope(m, 480.0, 720.0, 42.0)
	var w_dsc: float = _sector_envelope(m, 720.0, 960.0, 42.0)
	var w_trs: float = _sector_envelope(m, 960.0, 1200.0, 42.0)
	var w_sbn: float = _sector_envelope(m, 1200.0, 1440.0, 42.0)
	var total_w: float = maxf(0.00001, w_asc + w_brg + w_hpn + w_dsc + w_trs + w_sbn)

	var sbn_phase: float = clampf((m - 1200.0) / 240.0, 0.0, 1.0)
	var sbn_kappa: float = sin(sbn_phase * TAU) * 0.0062

	var curvature: float = (
		w_asc * 0.0028 + w_brg * -0.0018 + w_hpn * -0.0064 +
		w_dsc * 0.0034 + w_trs * -0.0032 + w_sbn * sbn_kappa
	) / total_w

	var grade: float = (
		w_asc * 0.16 + w_brg * 0.005 + w_hpn * 0.025 +
		w_dsc * -0.165 + w_trs * -0.02 + w_sbn * sin(sbn_phase * TAU) * 0.045
	) / total_w

	var bank: float = clampf(curvature * 16.5, -0.115, 0.115)
	var bridge_w: float = clampf(w_brg / total_w, 0.0, 1.0)
	var trestle_w: float = clampf(w_trs / total_w, 0.0, 1.0)
	var tunnel_w: float = smoothstep(0.18, 0.55, trestle_w)
	var cliff_side: float = (w_asc * -1.0 + w_hpn * -0.75 + w_dsc * -0.85 + w_sbn * -0.35) / total_w
	var cliff_height: float = (w_asc * 58.0 + w_hpn * 44.0 + w_dsc * 62.0 + w_trs * 24.0 + w_sbn * 30.0) / total_w
	var valley_depth: float = (w_asc * 38.0 + w_brg * 60.0 + w_hpn * 28.0 + w_dsc * 44.0 + w_trs * 54.0 + w_sbn * 22.0) / total_w
	var idx: int = mini(5, int(floor(m / SECTOR_LEN)))
	return {
		"curvature": curvature, "grade": grade, "bank": bank,
		"bridge_w": bridge_w, "trestle_w": trestle_w, "tunnel_w": tunnel_w,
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
	var cur_idx: int = mini(5, int(floor(cur_mod / SECTOR_LEN)))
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
