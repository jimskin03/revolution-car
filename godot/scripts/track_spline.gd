class_name TrackSpline
extends RefCounted

const SECTOR_LEN: float = 900.0
const TRACK_CYCLE_LEN: float = SECTOR_LEN * 12.0 # 10800m repeating transcontinental 12-route loop
const U_MIN: float = -900.0
const U_MAX: float = 1600.0
const SAMPLE_COUNT: int = 626
const DU: float = (U_MAX - U_MIN) / float(SAMPLE_COUNT - 1) # 4.0m
const INV_DU: float = 1.0 / DU
const U_REF: float = GameData.TRAIN_TOTAL_LEN * 0.5 # 90m

# Spiral Descent (sector 4: world_s 3600..4500) — full 360-degree R=115 m helical descent
const SPIRAL_SECTOR_START: float = 3600.0
const SPIRAL_SECTOR_END: float = 4500.0
const SPIRAL_CENTER_S: float = 4050.0
const SPIRAL_RADIUS_M: float = 115.0
const SPIRAL_DROP_M: float = 60.0
const SPIRAL_GRADE: float = -0.083
const SPIRAL_RAMP_M: float = 32.0
const SPIRAL_PITCH: float = atan(SPIRAL_GRADE)
const SPIRAL_KAPPA: float = -cos(SPIRAL_PITCH) / SPIRAL_RADIUS_M
const SPIRAL_EFF_LEN: float = TAU / absf(SPIRAL_KAPPA)
const SPIRAL_HALF_SPAN: float = 0.5 * (SPIRAL_EFF_LEN + SPIRAL_RAMP_M)
const SPIRAL_HELIX_START: float = SPIRAL_CENTER_S - SPIRAL_HALF_SPAN
const SPIRAL_HELIX_END: float = SPIRAL_CENTER_S + SPIRAL_HALF_SPAN

const TRACK_SECTORS: Array = [
	{"id": "meridian_straight", "icon": "-", "label": "Meridian Straight", "tagline": "Arrow-straight transcontinental main line across vast frozen plains", "start_s": 0.0, "end_s": 900.0, "jump_s": 450.0},
	{"id": "mountain_ascent", "icon": "^", "label": "Mountain Ledge", "tagline": "Long steady climb ascending sheer rock-and-ice canyon walls", "start_s": 900.0, "end_s": 1800.0, "jump_s": 1350.0},
	{"id": "abyssal_bridge", "icon": "=", "label": "Abyssal Viaduct", "tagline": "Arrow-straight monumental steel span over a deep glacial chasm", "start_s": 1800.0, "end_s": 2700.0, "jump_s": 2250.0},
	{"id": "eastbound_sweep", "icon": ">", "label": "Eastbound Sweep", "tagline": "Gentle sweeping left curve skirting frozen megacity ruins", "start_s": 2700.0, "end_s": 3600.0, "jump_s": 3150.0},
	{"id": "spiral_descent", "icon": "v", "label": "Spiral Descent", "tagline": "Full 360-degree stone-arched alpine spiral viaduct plunging down a sheer mountain chasm", "start_s": 3600.0, "end_s": 4500.0, "jump_s": 4050.0},
	{"id": "trestle_gorge", "icon": "n", "label": "Avalanche Tunnel", "tagline": "Arrow-straight snow-crusted avalanche sheds across the gorge", "start_s": 4500.0, "end_s": 5400.0, "jump_s": 4950.0},
	{"id": "frozen_strait", "icon": "#", "label": "Frozen Strait Causeway", "tagline": "Arrow-straight endless sea-ice viaduct across a shattered glacier strait", "start_s": 5400.0, "end_s": 6300.0, "jump_s": 5850.0},
	{"id": "crater_sbend", "icon": "~", "label": "Glacier S-Bend", "tagline": "Wide, graceful gentle S-skew through frozen river valleys", "start_s": 6300.0, "end_s": 7200.0, "jump_s": 6750.0},
	{"id": "ice_canyon", "icon": "|", "label": "Rift Ice Canyon", "tagline": "Arrow-straight sheer twin-walled glacier fissure", "start_s": 7200.0, "end_s": 8100.0, "jump_s": 7650.0},
	{"id": "highland_climb", "icon": "@", "label": "Highland Climb", "tagline": "Gentle right-skewed mountain climb beneath towering ice spires", "start_s": 8100.0, "end_s": 9000.0, "jump_s": 8550.0},
	{"id": "sky_trestle", "icon": "+", "label": "Highland Sky-Bridge", "tagline": "Arrow-straight high-altitude steel trestle soaring above a whiteout abyss", "start_s": 9000.0, "end_s": 9900.0, "jump_s": 9450.0},
	{"id": "bore_tunnel", "icon": "O", "label": "Sub-Glacial Bore", "tagline": "Gentle descending rock-and-ice mountain bore tunnel", "start_s": 9900.0, "end_s": 10800.0, "jump_s": 10350.0},
]

# Typed parallel buffers eliminate per-frame Dictionary allocations across thousands of samples.
var _pos := PackedVector3Array()
var _tan := PackedVector3Array()
var _right := PackedVector3Array()
var _up := PackedVector3Array()
var _yaw := PackedFloat32Array()
var _pitch := PackedFloat32Array()
var _bank := PackedFloat32Array()
var _curv := PackedFloat32Array()
var _bridge_w := PackedFloat32Array()
var _trestle_w := PackedFloat32Array()
var _tunnel_w := PackedFloat32Array()
var _canyon_w := PackedFloat32Array()
var _spiral_w := PackedFloat32Array()
var _cliff_side := PackedFloat32Array()
var _cliff_height := PackedFloat32Array()
var _valley_depth := PackedFloat32Array()
var _world_s := PackedFloat32Array()

# Zero-allocation scratch output populated by eval_frame(u)
var ev_pos: Vector3 = Vector3.ZERO
var ev_tan: Vector3 = Vector3.RIGHT
var ev_right: Vector3 = Vector3.BACK
var ev_up: Vector3 = Vector3.UP
var ev_yaw: float = 0.0
var ev_pitch: float = 0.0
var ev_bank: float = 0.0
var ev_curv: float = 0.0
var ev_bridge_w: float = 0.0
var ev_trestle_w: float = 0.0
var ev_tunnel_w: float = 0.0
var ev_canyon_w: float = 0.0
var ev_spiral_w: float = 0.0
var ev_cliff_side: float = 0.0
var ev_cliff_height: float = 0.0
var ev_valley_depth: float = 0.0
var ev_world_s: float = 0.0

# Internal raw profile scratch populated by _eval_profile_raw()
var _pf_curv: float = 0.0
var _pf_grade: float = 0.0
var _pf_bank: float = 0.0
var _pf_bridge_w: float = 0.0
var _pf_trestle_w: float = 0.0
var _pf_tunnel_w: float = 0.0
var _pf_canyon_w: float = 0.0
var _pf_spiral_w: float = 0.0
var _pf_cliff_side: float = 0.0
var _pf_cliff_height: float = 0.0
var _pf_valley_depth: float = 0.0
var _pf_sector_idx: int = 0

var world_heading_rad: float = 0.0
var scroll_s: float = 0.0
var track_manual_offset: float = 250.0
var _last_ref_world_s: float = 250.0 + U_REF
var _ref_idx: int = 0
var _has_prev: bool = false
var _prev_scroll_s: float = 0.0


func _init() -> void:
	_ref_idx = int(round((U_REF - U_MIN) * INV_DU))
	_pos.resize(SAMPLE_COUNT)
	_tan.resize(SAMPLE_COUNT)
	_right.resize(SAMPLE_COUNT)
	_up.resize(SAMPLE_COUNT)
	_yaw.resize(SAMPLE_COUNT)
	_pitch.resize(SAMPLE_COUNT)
	_bank.resize(SAMPLE_COUNT)
	_curv.resize(SAMPLE_COUNT)
	_bridge_w.resize(SAMPLE_COUNT)
	_trestle_w.resize(SAMPLE_COUNT)
	_tunnel_w.resize(SAMPLE_COUNT)
	_canyon_w.resize(SAMPLE_COUNT)
	_spiral_w.resize(SAMPLE_COUNT)
	_cliff_side.resize(SAMPLE_COUNT)
	_cliff_height.resize(SAMPLE_COUNT)
	_valley_depth.resize(SAMPLE_COUNT)
	_world_s.resize(SAMPLE_COUNT)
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
	elif d < -TRACK_CYCLE_LEN * 0.5:
		d += TRACK_CYCLE_LEN
	var ad: float = absf(d)
	if ad >= half + blend:
		return 0.0
	if ad <= half - blend:
		return 1.0
	return 1.0 - smoothstep(half - blend, half + blend, ad)


func _spiral_helix_w(m: float) -> float:
	if m <= SPIRAL_HELIX_START or m >= SPIRAL_HELIX_END:
		return 0.0
	if m < SPIRAL_HELIX_START + SPIRAL_RAMP_M:
		return smoothstep(SPIRAL_HELIX_START, SPIRAL_HELIX_START + SPIRAL_RAMP_M, m)
	if m > SPIRAL_HELIX_END - SPIRAL_RAMP_M:
		return 1.0 - smoothstep(SPIRAL_HELIX_END - SPIRAL_RAMP_M, SPIRAL_HELIX_END, m)
	return 1.0


func _eval_profile_raw(world_s: float) -> void:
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
	var inv_w: float = 1.0 / maxf(0.00001, w_str + w_asc + w_brg + w_swp + w_dsc + w_trs + w_fst + w_sbn + w_cyn + w_hgc + w_sky + w_bor)

	# Prevent Eastbound Sweep and Avalanche Tunnel envelopes from bleeding into the 360-degree helix
	if m > 3500.0 and m < 3800.0:
		w_swp *= 1.0 - smoothstep(3550.0, 3655.0, m)
	if m > 4300.0 and m < 4600.0:
		w_trs *= smoothstep(4445.0, 4550.0, m)
	inv_w = 1.0 / maxf(0.00001, w_str + w_asc + w_brg + w_swp + w_dsc + w_trs + w_fst + w_sbn + w_cyn + w_hgc + w_sky + w_bor)

	var w_helix: float = _spiral_helix_w(m)
	var w_sp_sector: float = _sector_envelope(m, SPIRAL_SECTOR_START, SPIRAL_SECTOR_END, 55.0)
	_pf_spiral_w = w_sp_sector

	var sbn_phase: float = clampf((m - 6300.0) * (1.0 / 900.0), 0.0, 1.0)
	var sbn_kappa: float = sin(sbn_phase * TAU) * 0.0014

	_pf_curv = (
		w_asc * 0.00035 + w_swp * -0.0013 +
		w_sbn * sbn_kappa +
		w_hgc * 0.0012 + w_bor * -0.0007
	) * inv_w + w_helix * SPIRAL_KAPPA

	_pf_grade = (
		w_asc * 0.085 + w_swp * -0.035 +
		w_trs * -0.025 + w_sbn * 0.020 +
		w_cyn * 0.030 + w_hgc * 0.080 + w_bor * -0.060
	) * inv_w + w_helix * SPIRAL_GRADE

	_pf_bank = clampf(_pf_curv * 14.0, -0.055, 0.055)
	_pf_bridge_w = clampf((w_brg + w_fst * 0.95 + w_sky) * inv_w, 0.0, 1.0)
	_pf_trestle_w = clampf((w_trs + w_bor * 0.45) * inv_w, 0.0, 1.0)
	var bore_w: float = clampf(w_bor * inv_w, 0.0, 1.0)
	_pf_tunnel_w = smoothstep(0.18, 0.55, maxf(_pf_trestle_w, bore_w))
	_pf_canyon_w = clampf(w_cyn * inv_w, 0.0, 1.0)
	_pf_cliff_side = (
		w_asc * -1.0 + w_swp * -0.65 + w_dsc * -1.0 + w_sbn * -0.30 +
		w_hgc * 1.0 + w_bor * -0.75
	) * inv_w
	_pf_cliff_height = (
		w_asc * 78.0 + w_swp * 52.0 + w_dsc * 140.0 + w_trs * 58.0 + w_sbn * 54.0 +
		w_hgc * 94.0 + w_cyn * 92.0 + w_bor * 90.0
	) * inv_w
	_pf_valley_depth = (
		w_str * 18.0 + w_asc * 54.0 + w_brg * 95.0 + w_swp * 38.0 + w_dsc * 180.0 + w_trs * 74.0 +
		w_fst * 78.0 + w_sbn * 36.0 + w_cyn * 10.0 + w_hgc * 52.0 + w_sky * 115.0 + w_bor * 42.0
	) * inv_w
	_pf_sector_idx = mini(TRACK_SECTORS.size() - 1, int(floor(m / SECTOR_LEN)))


func eval_profile(world_s: float) -> Dictionary:
	_eval_profile_raw(world_s)
	return {
		"curvature": _pf_curv, "grade": _pf_grade, "bank": _pf_bank,
		"bridge_w": _pf_bridge_w, "trestle_w": _pf_trestle_w, "tunnel_w": _pf_tunnel_w, "canyon_w": _pf_canyon_w, "spiral_w": _pf_spiral_w,
		"cliff_side": _pf_cliff_side, "cliff_height": _pf_cliff_height, "valley_depth": _pf_valley_depth,
		"sector_id": TRACK_SECTORS[_pf_sector_idx]["id"],
	}


func _fill_frame_idx(idx: int, x: float, y: float, z: float, yaw: float, world_s: float) -> void:
	var pitch: float = atan(_pf_grade)
	var cp: float = cos(pitch)
	var sp: float = sin(pitch)
	var cy: float = cos(yaw)
	var sy: float = sin(yaw)

	var tangent := Vector3(cp * cy, sp, cp * sy).normalized()
	var right := Vector3(-sy, 0.0, cy).normalized()
	var up := right.cross(tangent).normalized()

	if absf(_pf_bank) > 0.0001:
		var roll_basis := Basis(tangent, _pf_bank)
		right = (roll_basis * right).normalized()
		up = (roll_basis * up).normalized()

	_pos[idx] = Vector3(x, y, z)
	_tan[idx] = tangent
	_right[idx] = right
	_up[idx] = up
	_yaw[idx] = yaw
	_pitch[idx] = pitch
	_bank[idx] = _pf_bank
	_curv[idx] = _pf_curv
	_bridge_w[idx] = _pf_bridge_w
	_trestle_w[idx] = _pf_trestle_w
	_tunnel_w[idx] = _pf_tunnel_w
	_canyon_w[idx] = _pf_canyon_w
	_spiral_w[idx] = _pf_spiral_w
	_cliff_side[idx] = _pf_cliff_side
	_cliff_height[idx] = _pf_cliff_height
	_valley_depth[idx] = _pf_valley_depth
	_world_s[idx] = world_s


func update(base_scroll_m: float) -> void:
	var cur_s: float = base_scroll_m + track_manual_offset
	if _has_prev and absf(cur_s - _prev_scroll_s) < 0.0005:
		return
	if _has_prev:
		var ds: float = cur_s - _prev_scroll_s
		if absf(ds) < 600.0:
			_eval_profile_raw(cur_s + U_REF)
			world_heading_rad += _pf_curv * ds
	_has_prev = true
	_prev_scroll_s = cur_s
	scroll_s = cur_s
	_last_ref_world_s = cur_s + U_REF

	var ref_u: float = U_MIN + float(_ref_idx) * DU
	_eval_profile_raw(cur_s + ref_u)
	_fill_frame_idx(_ref_idx, ref_u, 0.0, 0.0, 0.0, cur_s + ref_u)

	var x: float = ref_u
	var y: float = 0.0
	var z: float = 0.0
	var yaw: float = 0.0
	for i in range(_ref_idx + 1, SAMPLE_COUNT):
		var u_mid: float = U_MIN + (float(i) - 0.5) * DU
		_eval_profile_raw(cur_s + u_mid)
		var mid_pitch: float = atan(_pf_grade)
		var mid_yaw: float = yaw + _pf_curv * (DU * 0.5)
		var cp: float = cos(mid_pitch)
		x += cp * cos(mid_yaw) * DU
		y += sin(mid_pitch) * DU
		z += cp * sin(mid_yaw) * DU
		yaw += _pf_curv * DU
		var u: float = U_MIN + float(i) * DU
		_eval_profile_raw(cur_s + u)
		_fill_frame_idx(i, x, y, z, yaw, cur_s + u)

	x = ref_u
	y = 0.0
	z = 0.0
	yaw = 0.0
	for i in range(_ref_idx - 1, -1, -1):
		var u_mid: float = U_MIN + (float(i) + 0.5) * DU
		_eval_profile_raw(cur_s + u_mid)
		var mid_pitch: float = atan(_pf_grade)
		var mid_yaw: float = yaw - _pf_curv * (DU * 0.5)
		var cp: float = cos(mid_pitch)
		x -= cp * cos(mid_yaw) * DU
		y -= sin(mid_pitch) * DU
		z -= cp * sin(mid_yaw) * DU
		yaw -= _pf_curv * DU
		var u: float = U_MIN + float(i) * DU
		_eval_profile_raw(cur_s + u)
		_fill_frame_idx(i, x, y, z, yaw, cur_s + u)


# Zero-allocation frame sampler — writes into ev_* fields on self.
func eval_frame(u: float) -> void:
	var f: float = clampf((u - U_MIN) * INV_DU, 0.0, float(SAMPLE_COUNT) - 1.0001)
	var i0: int = int(f)
	var i1: int = i0 + 1
	var t: float = f - float(i0)
	ev_pos = _pos[i0].lerp(_pos[i1], t)
	ev_tan = _tan[i0].lerp(_tan[i1], t).normalized()
	ev_right = _right[i0].lerp(_right[i1], t).normalized()
	ev_up = _up[i0].lerp(_up[i1], t).normalized()
	ev_yaw = lerpf(_yaw[i0], _yaw[i1], t)
	ev_pitch = lerpf(_pitch[i0], _pitch[i1], t)
	ev_bank = lerpf(_bank[i0], _bank[i1], t)
	ev_curv = lerpf(_curv[i0], _curv[i1], t)
	ev_bridge_w = lerpf(_bridge_w[i0], _bridge_w[i1], t)
	ev_trestle_w = lerpf(_trestle_w[i0], _trestle_w[i1], t)
	ev_tunnel_w = lerpf(_tunnel_w[i0], _tunnel_w[i1], t)
	ev_canyon_w = lerpf(_canyon_w[i0], _canyon_w[i1], t)
	ev_spiral_w = lerpf(_spiral_w[i0], _spiral_w[i1], t)
	ev_cliff_side = lerpf(_cliff_side[i0], _cliff_side[i1], t)
	ev_cliff_height = lerpf(_cliff_height[i0], _cliff_height[i1], t)
	ev_valley_depth = lerpf(_valley_depth[i0], _valley_depth[i1], t)
	ev_world_s = lerpf(_world_s[i0], _world_s[i1], t)


# Ultra-fast position + axes sampler (skips terrain/structure floats).
func eval_pose(u: float) -> void:
	var f: float = clampf((u - U_MIN) * INV_DU, 0.0, float(SAMPLE_COUNT) - 1.0001)
	var i0: int = int(f)
	var i1: int = i0 + 1
	var t: float = f - float(i0)
	ev_pos = _pos[i0].lerp(_pos[i1], t)
	ev_tan = _tan[i0].lerp(_tan[i1], t).normalized()
	ev_right = _right[i0].lerp(_right[i1], t).normalized()
	ev_up = _up[i0].lerp(_up[i1], t).normalized()
	ev_yaw = lerpf(_yaw[i0], _yaw[i1], t)
	ev_world_s = lerpf(_world_s[i0], _world_s[i1], t)


func sample(u: float) -> Dictionary:
	eval_frame(u)
	return {
		"u": u,
		"pos": ev_pos,
		"tangent": ev_tan,
		"right": ev_right,
		"up": ev_up,
		"basis": Basis(ev_tan, ev_up, ev_right),
		"yaw": ev_yaw,
		"pitch": ev_pitch,
		"bank": ev_bank,
		"curvature": ev_curv,
		"bridge_w": ev_bridge_w,
		"trestle_w": ev_trestle_w,
		"tunnel_w": ev_tunnel_w,
		"canyon_w": ev_canyon_w,
		"spiral_w": ev_spiral_w,
		"cliff_side": ev_cliff_side,
		"cliff_height": ev_cliff_height,
		"valley_depth": ev_valley_depth,
		"world_s": ev_world_s,
	}


func local_to_world(lx: float, ly: float, lz: float) -> Vector3:
	eval_pose(lx)
	return ev_pos + ev_up * ly + ev_right * lz


func world_to_local_at(world_pos: Vector3, car_idx: int) -> Vector3:
	var center_u: float = (float(car_idx) + 0.5) * GameData.CAR_LEN
	eval_pose(center_u)
	var delta: Vector3 = world_pos - ev_pos
	return Vector3(
		center_u + delta.dot(ev_tan),
		delta.dot(ev_up),
		delta.dot(ev_right)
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
	_eval_profile_raw(_last_ref_world_s)
	var info: Dictionary = TRACK_SECTORS[_pf_sector_idx]
	return {
		"id": info["id"],
		"icon": info["icon"],
		"label": info["label"],
		"tagline": info["tagline"],
		"grade_deg": int(round(rad_to_deg(atan(_pf_grade)))),
		"curve_deg": int(round(rad_to_deg(_pf_curv * GameData.TRAIN_TOTAL_LEN))),
		"is_bridge": _pf_bridge_w > 0.35 or _pf_trestle_w > 0.35 or _pf_spiral_w > 0.35,
		"is_tunnel": _pf_tunnel_w > 0.35,
	}
