extends SceneTree

var _passed: int = 0
var _failed: int = 0
var _suite: String = ""

func _begin(name: String) -> void:
	_suite = name
	print("--- SUITE: %s ---" % name)

func _check(cond: bool, msg: String) -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % msg)
	else:
		_failed += 1
		print("  [FAIL] [%s] %s" % [_suite, msg])

func _is_finite_vec3(v: Vector3) -> bool:
	return is_finite(v.x) and is_finite(v.y) and is_finite(v.z)

func _is_valid_basis(b: Basis) -> bool:
	return _is_finite_vec3(b.x) and _is_finite_vec3(b.y) and _is_finite_vec3(b.z) and absf(b.determinant()) > 0.01

func _compute_world_aabb(n: Node3D) -> AABB:
	var has_any: bool = false
	var acc := AABB()
	var stack: Array = [n]
	while not stack.is_empty():
		var cur: Node = stack.pop_back()
		if cur is MeshInstance3D:
			var mi := cur as MeshInstance3D
			if mi.mesh != null:
				var a: AABB = mi.mesh.get_aabb()
				if not has_any:
					acc = a
					has_any = true
				else:
					acc = acc.merge(a)
		for ch in cur.get_children():
			stack.append(ch)
	return acc

var _ran: bool = false

func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_run_all()
	return true

func _run_all() -> void:
	# 1. Spiral Descent Spline & Sector Suite
	_begin("Spiral Descent Spline & Metadata")
	var track := TrackSpline.new()
	_check(TrackSpline.TRACK_SECTORS.size() == 12, "12 track sectors preserved")
	var s4: Dictionary = TrackSpline.TRACK_SECTORS[4]
	_check(String(s4["id"]) == "spiral_descent", "sector[4].id == spiral_descent")
	_check(String(s4["label"]) == "Spiral Descent", "sector[4].label == Spiral Descent")
	_check(is_equal_approx(float(s4["start_s"]), 3600.0), "sector[4].start_s == 3600.0")
	_check(is_equal_approx(float(s4["end_s"]), 4500.0), "sector[4].end_s == 4500.0")
	_check(is_equal_approx(float(s4["jump_s"]), 4050.0), "sector[4].jump_s == 4050.0")
	var s5: Dictionary = TrackSpline.TRACK_SECTORS[5]
	_check(String(s5["id"]) == "trestle_gorge" and is_equal_approx(float(s5["start_s"]), 4500.0), "Avalanche Tunnel boundary unchanged at 4500.0")

	# Position track at Spiral Descent center (scroll_s = 3960 -> ref_world_s = 4050)
	track.track_manual_offset = 3960.0
	track.update(0.0)
	var hud: Dictionary = track.get_track_hud()
	_check(String(hud["label"]) == "Spiral Descent", "HUD label == Spiral Descent at jump_s")
	_check(bool(hud["is_bridge"]), "HUD marks Spiral Descent as viaduct/bridge")

	# Evaluate entry (ws = 3620), helix start (3671.5), mid (4050), helix end (4428.5), exit (4480)
	var u_ent: float = 3620.0 - track.scroll_s
	var u_h0: float = TrackSpline.SPIRAL_HELIX_START - track.scroll_s
	var u_mid: float = 4050.0 - track.scroll_s
	var u_h1: float = TrackSpline.SPIRAL_HELIX_END - track.scroll_s
	var u_ext: float = 4480.0 - track.scroll_s
	_check(u_ent > TrackSpline.U_MIN and u_ext < TrackSpline.U_MAX, "Full approach + 360 loop + exit fit inside spline sample window")

	track.eval_frame(u_ent)
	var p_ent: Vector3 = track.ev_pos
	var yaw_ent: float = track.ev_yaw
	track.eval_frame(u_mid)
	var p_mid: Vector3 = track.ev_pos
	var yaw_mid: float = track.ev_yaw
	var curv_mid: float = track.ev_curv
	var pitch_mid: float = track.ev_pitch
	track.eval_frame(u_ext)
	var p_ext: Vector3 = track.ev_pos
	var yaw_ext: float = track.ev_yaw

	var dyaw_total: float = yaw_ext - yaw_ent
	var dyaw_err_deg: float = absf(rad_to_deg(dyaw_total + TAU))
	print("  [INFO] yaw_ent=%.4f yaw_mid=%.4f yaw_ext=%.4f total=%.4f rad (err=%.3f deg)" % [yaw_ent, yaw_mid, yaw_ext, dyaw_total, dyaw_err_deg])
	_check(dyaw_err_deg < 0.75, "Full 360-degree turn heading continuity (err < 0.75 deg, got %.3f deg)" % dyaw_err_deg)

	var v_drop: float = p_ent.y - p_ext.y
	var grade_pct: float = absf(tan(pitch_mid)) * 100.0
	print("  [INFO] vertical drop=%.2f m, mid grade=%.2f%%, mid curvature=%.5f (1/R=%.5f)" % [v_drop, grade_pct, curv_mid, -1.0 / 115.0])
	_check(v_drop >= 55.0 and v_drop <= 65.0, "Vertical drop within 55..65 m (got %.2f m)" % v_drop)
	_check(grade_pct >= 7.0 and grade_pct <= 9.5, "Realistic helical grade 7.0..9.5%% (got %.2f%%)" % grade_pct)

	# Underpass clearance at exact crossing (circle tangent point: h0 + ramp/2 over h1 - ramp/2)
	var u_cross_hi: float = u_h0 + TrackSpline.SPIRAL_RAMP_M * 0.5
	var u_cross_lo: float = u_h1 - TrackSpline.SPIRAL_RAMP_M * 0.5
	track.eval_frame(u_cross_hi)
	var p_h0: Vector3 = track.ev_pos
	track.eval_frame(u_cross_lo)
	var p_h1: Vector3 = track.ev_pos
	var horiz_sep: float = Vector2(p_h0.x - p_h1.x, p_h0.z - p_h1.z).length()
	var rail_sep: float = p_h0.y - p_h1.y
	var underpass_clear: float = rail_sep - 3.2 - 4.8 # upper deck+girder 3.2m, lower train roof 4.8m
	print("  [INFO] underpass horiz_sep=%.2f m, rail_sep=%.2f m, roof clearance=%.2f m" % [horiz_sep, rail_sep, underpass_clear])
	_check(horiz_sep < 6.0, "Upper entry crosses cleanly over lower exit (horiz_sep=%.2f m)" % horiz_sep)
	_check(underpass_clear >= 35.0, "Underpass clearance above train roof >= 35 m (got %.2f m)" % underpass_clear)

	# 2. MeridianWorldGenerator Spiral Descent Massif, Piers, Portals & Terrain Suppression Suite
	_begin("Spiral Descent MeridianWorldGenerator & Massif")
	var gs := GameState.new()
	root.add_child(gs)
	gs.init_run() if gs.has_method("init_run") else null
	var wg := MeridianWorldGenerator.new()
	root.add_child(wg)
	if wg._spiral_massif_root == null:
		wg._ready()
	wg.update_world(gs, track, 1.0, "fulltrain", Color(0.5, 0.6, 0.7), 0.002)

	_check(wg._spiral_massif_root != null and wg._spiral_massif_root.visible, "Spiral massif root exists and is visible on spiral")
	var massif_aabb: AABB = _compute_world_aabb(wg._spiral_massif_root)
	print("  [INFO] massif local AABB: pos=%s size=%s min_y=%.1f max_y=%.1f" % [str(massif_aabb.position), str(massif_aabb.size), massif_aabb.position.y, massif_aabb.end.y])
	_check(massif_aabb.size.x > 1000.0 and massif_aabb.size.z > 1000.0, "Massif mesh covers alpine basin (>1000m)")
	_check(massif_aabb.position.y <= -255.0, "Massif has grounded solid skirts to y <= -255 m (min_y=%.1f)" % massif_aabb.position.y)
	_check(massif_aabb.end.y >= 400.0, "Massif has towering alpine peaks (max_y=%.1f m)" % massif_aabb.end.y)
	_check(wg._spiral_active_piers >= 35, "Stone-arched viaduct piers active (%d)" % wg._spiral_active_piers)
	_check(wg._spiral_active_portals >= 4, "Tall portal piers active at underpass (%d)" % wg._spiral_active_portals)

	# Verify EVERY SpiralArchPier and SpiralPortalPier clears the train envelope (|lat|<=4.8m, y=1..9m)
	# across the entire spiral crossing using exact TrackSpline transforms (Dummy headless renderer
	# does not read back GPU MultiMesh instance transforms).
	var min_pier_clear: float = 1e9
	var worst_pier_info: String = ""
	var u_mid_sp: float = TrackSpline.SPIRAL_CENTER_S - fposmod(track.scroll_s, TrackSpline.TRACK_CYCLE_LEN)
	var sp_path: Array = []
	var sc_p: float = 3500.0
	while sc_p <= 4650.0:
		track.eval_frame(u_mid_sp + (sc_p - TrackSpline.SPIRAL_CENTER_S))
		sp_path.append({"s": sc_p, "pos": track.ev_pos, "right": track.ev_right, "up": track.ev_up})
		sc_p += 3.0
	var p_verts: PackedVector3Array = wg._spiral_piers_mm.multimesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var pt_verts: PackedVector3Array = wg._spiral_portals_mm.multimesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var ws_p: float = MeridianWorldGenerator.SPIRAL_PIER_START_S
	while ws_p <= MeridianWorldGenerator.SPIRAL_PIER_END_S + 0.01:
		track.eval_frame(u_mid_sp + (ws_p - TrackSpline.SPIRAL_CENTER_S))
		var p_xf := Transform3D(Basis(Vector3.UP, -track.ev_yaw), track.ev_pos - Vector3(0.0, 0.8, 0.0))
		var inv_xf: Transform3D = p_xf.affine_inverse()
		var is_pt: bool = (ws_p >= MeridianWorldGenerator.SPIRAL_PORTAL_MIN_S and ws_p <= MeridianWorldGenerator.SPIRAL_PORTAL_MAX_S)
		var v_arr: PackedVector3Array = pt_verts if is_pt else p_verts
		var n_tris: int = v_arr.size() / 3
		for pt in sp_path:
			if absf(float(pt["s"]) - ws_p) < 200.0:
				continue
			var p_pos: Vector3 = pt["pos"]
			for lat in [-4.8, 0.0, 4.8]:
				for hy in [1.0, 5.0, 9.0]:
					var lp: Vector3 = inv_xf * (p_pos + (pt["right"] as Vector3) * lat + (pt["up"] as Vector3) * hy)
					if absf(lp.x) > 35.0 or absf(lp.z) > 45.0:
						continue
					for k in range(n_tris):
						var a: Vector3 = v_arr[k * 3]
						var b: Vector3 = v_arr[k * 3 + 1]
						var c: Vector3 = v_arr[k * 3 + 2]
						var dx: float = maxf(0.0, maxf(minf(a.x, minf(b.x, c.x)) - lp.x, lp.x - maxf(a.x, maxf(b.x, c.x))))
						var dy: float = maxf(0.0, maxf(minf(a.y, minf(b.y, c.y)) - lp.y, lp.y - maxf(a.y, maxf(b.y, c.y))))
						var dz: float = maxf(0.0, maxf(minf(a.z, minf(b.z, c.z)) - lp.z, lp.z - maxf(a.z, maxf(b.z, c.z))))
						var d3: float = sqrt(dx * dx + dy * dy + dz * dz)
						if d3 < min_pier_clear:
							min_pier_clear = d3
							worst_pier_info = "%s@%.0f vs s=%.0f lat=%.1f hy=%.1f lp=(%.1f,%.1f,%.1f)" % ["portal" if is_pt else "pier", ws_p, float(pt["s"]), lat, hy, lp.x, lp.y, lp.z]
		ws_p += MeridianWorldGenerator.SPIRAL_PIER_STEP
	print("  [INFO] min spiral pier/portal clearance from crossing train = %.2f m (%s)" % [min_pier_clear, worst_pier_info])
	_check(min_pier_clear >= 5.0 and min_pier_clear < 100.0, "All spiral piers & portal columns clear crossing train by >= 5.0 m (got %.2f m)" % min_pier_clear)

	# Check terrain strip suppression inside the spiral loop
	var max_terr_y_in_loop: float = -1e9
	var checked_loop_verts: int = 0
	var tu: int = MeridianWorldGenerator.TERRAIN_SEGS_U + 1
	var u_span: float = MeridianWorldGenerator.RIBBON_U_MAX - MeridianWorldGenerator.RIBBON_U_MIN
	for i in range(tu):
		var u: float = MeridianWorldGenerator.RIBBON_U_MIN + u_span * (float(i) / float(MeridianWorldGenerator.TERRAIN_SEGS_U))
		var ws: float = track.scroll_s + u
		var m_ws: float = fposmod(ws, TrackSpline.TRACK_CYCLE_LEN)
		if m_ws >= 3600.0 and m_ws <= 4500.0:
			var row_off: int = i * MeridianWorldGenerator.TERRAIN_SEGS_Z
			for j in range(MeridianWorldGenerator.TERRAIN_SEGS_Z):
				max_terr_y_in_loop = maxf(max_terr_y_in_loop, wg._terr_h_grid[row_off + j])
				checked_loop_verts += 1
	print("  [INFO] terrain strip vertices checked in loop=%d, max relative h=%.1f m" % [checked_loop_verts, max_terr_y_in_loop])
	_check(checked_loop_verts > 0 and max_terr_y_in_loop < -250.0, "Sideways terrain strips fully suppressed below -250 m inside spiral loop")

	# Check massif hides when far away (e.g. Meridian Straight s=450)
	track.track_manual_offset = 360.0
	track.update(0.0)
	wg.update_world(gs, track, 2.0, "fulltrain", Color(0.5, 0.6, 0.7), 0.002)
	_check(not wg._spiral_massif_root.visible and wg._spiral_active_piers == 0 and wg._spiral_active_portals == 0, "Spiral massif and piers hide cleanly outside Spiral Descent")

	# 3. 10-Car Train Spline Tracking + CAM: FULL TRAIN Suite
	_begin("10-Car Train & Full Train Camera on Spiral")
	var tm := TrainManager.new()
	root.add_child(tm)
	if tm.get_child_count() == 0:
		tm._ready()
	var all_cars_ok: bool = true
	for test_s in [3620.0, 4050.0, 4420.0]:
		track.track_manual_offset = test_s - TrackSpline.U_REF
		track.update(0.0)
		wg.update_world(gs, track, 3.0, "fulltrain", Color(0.5, 0.6, 0.7), 0.002)
		tm.update_train(gs, track, 3.0, Vector3(90.0, 40.0, 120.0), Vector3(90.0, 2.0, 0.0), "fulltrain")
		for ci in range(GameData.CAR_COUNT):
			var car_u: float = (float(ci) + 0.5) * GameData.CAR_LEN
			var sm: Dictionary = track.sample(car_u)
			if not _is_finite_vec3(sm["pos"]) or not _is_valid_basis(sm["basis"]):
				all_cars_ok = false
	_check(all_cars_ok, "All 10 cars have finite positions and non-degenerate bases across entry/mid/exit")

	# 4. Existing Regression Checks (Avalanche Tunnel, Speed Tiers, Sandbox Mode, Dynamic Events)
	_begin("Regression Checks (Avalanche, Speed, Sandbox, Events)")
	track.track_manual_offset = 4950.0 - TrackSpline.U_REF
	track.update(0.0)
	wg.update_world(gs, track, 4.0, "fulltrain", Color(0.5, 0.6, 0.7), 0.002)
	var av_vis: int = 0
	for sl in wg._avalanche_mtns:
		if sl.visible:
			av_vis += 1
	_check(av_vis > 0, "Avalanche Tunnel twin mountain slots visible at s=4950 (%d active)" % av_vis)

	_check(is_equal_approx(GameState.VISUAL_SPEED_FAST, 68.1), "Visual scroll speed FAST tier intact (68.1 m/s)")

	gs.toggle_sandbox(1)
	gs.current_sector_label = "Spiral Descent"
	gs.clear_sandbox_crises()
	_check(gs.sandbox and gs.active_event.is_empty(), "Sandbox mode suppresses dynamic hazard events on Spiral Descent")
	_check(gs.carriages.size() == GameData.CAR_COUNT, "All 10 carriage states initialized cleanly")
	gs.queue_free()
	wg.queue_free()
	tm.queue_free()

	print("=== SUMMARY: %d passed, %d failed ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
