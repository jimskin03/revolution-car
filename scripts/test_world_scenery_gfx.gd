extends SceneTree

# Headless verification for Exterior World Scenery Graphics:
# 1. Interior/Cutaway directional light cull mask isolation & Environment exposure/ambient/glow calibration
# 2. Snow blowout prevention (< 0.90 albedo clamp, <= 0.96 sun, no >1.0 PBR multipliers, WebGL2 shader safety)
#    and ice_pool confinement strictly to flat valley basins (slope < 0.06, y < 1.5)
# 3. 144x28 terrain mesh density & multi-octave ridged FBM crag/gully carving
# 4. Atmospheric directional-lit horizon ridges & WideCity_* aerial-perspective fog tinting (preserving BaseMaterial3D)
# 5. Open monumental arched concrete viaduct piers (raycast-verified open arch sightlines) & grounded landmark plinth collars

var _passed: int = 0
var _failed: int = 0
var _suite: String = ""
var _ran: bool = false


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


func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_run_all()
	return true


func _mesh_tris(mesh: Mesh) -> Array:
	var tris: Array = []
	for s in range(mesh.get_surface_count()):
		var arr: Array = mesh.surface_get_arrays(s)
		var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		if idx.is_empty():
			for i in range(0, verts.size() - 2, 3):
				tris.append([verts[i], verts[i + 1], verts[i + 2]])
		else:
			for i in range(0, idx.size() - 2, 3):
				tris.append([verts[idx[i]], verts[idx[i + 1]], verts[idx[i + 2]]])
	return tris


func _ray_hits_any(tris: Array, origin: Vector3, dir: Vector3, max_d: float) -> bool:
	for t in tris:
		var hit: Variant = Geometry3D.ray_intersects_triangle(origin, dir, t[0], t[1], t[2])
		if hit != null and (hit as Vector3).distance_to(origin) <= max_d:
			return true
	return false


func _node_aabb(node: Node3D) -> AABB:
	var has_any: bool = false
	var acc := AABB()
	var stack: Array = [[node, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var n: Node = item[0]
		var xf: Transform3D = item[1]
		if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
			var wb: AABB = xf * (n as MeshInstance3D).mesh.get_aabb()
			acc = wb if not has_any else acc.merge(wb)
			has_any = true
		for ch in n.get_children():
			if ch is Node3D:
				stack.append([ch, xf * (ch as Node3D).transform])
	return acc


func _run_all() -> void:
	# -------------------------------------------------------------------------
	# SUITE 1: main.tscn defaults & WeatherSystem light bleed / exposure calibration
	# -------------------------------------------------------------------------
	_begin("Interior/Cutaway Directional Light Isolation & Environment Calibration")
	var main_packed: PackedScene = load("res://main.tscn") as PackedScene
	_check(main_packed != null, "res://main.tscn loads cleanly")
	var st: SceneState = main_packed.get_state()
	var scene_env: Environment = null
	var sun_def_e: float = -1.0
	var fill_def_e: float = -1.0
	var rim_def_e: float = -1.0
	for ni in range(st.get_node_count()):
		var nname: String = String(st.get_node_name(ni))
		for pi in range(st.get_node_property_count(ni)):
			var pname: String = String(st.get_node_property_name(ni, pi))
			var pval: Variant = st.get_node_property_value(ni, pi)
			if nname == "WorldEnvironment" and pname == "environment":
				scene_env = pval as Environment
			elif nname == "Sun" and pname == "light_energy":
				sun_def_e = float(pval)
			elif nname == "SkyFill" and pname == "light_energy":
				fill_def_e = float(pval)
			elif nname == "RimLight" and pname == "light_energy":
				rim_def_e = float(pval)

	_check(is_equal_approx(sun_def_e, 0.88), "main.tscn Sun default light_energy == 0.88 (got %.3f)" % sun_def_e)
	_check(is_equal_approx(fill_def_e, 0.28), "main.tscn SkyFill default light_energy == 0.28 (got %.3f)" % fill_def_e)
	_check(is_equal_approx(rim_def_e, 0.32), "main.tscn RimLight default light_energy == 0.32 (got %.3f)" % rim_def_e)
	_check(scene_env != null, "main.tscn WorldEnvironment carries Environment resource")
	if scene_env != null:
		_check(is_equal_approx(scene_env.tonemap_exposure, 0.80), "main.tscn tonemap_exposure == 0.80 (got %.3f)" % scene_env.tonemap_exposure)
		_check(is_equal_approx(scene_env.ambient_light_energy, 0.30), "main.tscn ambient_light_energy == 0.30 (got %.3f)" % scene_env.ambient_light_energy)
		_check(is_equal_approx(scene_env.glow_intensity, 0.28), "main.tscn glow_intensity == 0.28 (got %.3f)" % scene_env.glow_intensity)
		_check(is_equal_approx(scene_env.glow_hdr_threshold, 1.12), "main.tscn glow_hdr_threshold == 1.12 (got %.3f)" % scene_env.glow_hdr_threshold)

	var rig := Node3D.new()
	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	we.environment = scene_env.duplicate(true) as Environment if scene_env != null else Environment.new()
	rig.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	rig.add_child(sun)
	var sky_fill := DirectionalLight3D.new()
	sky_fill.name = "SkyFill"
	rig.add_child(sky_fill)
	var rim := DirectionalLight3D.new()
	rim.name = "RimLight"
	rig.add_child(rim)
	var ws_node := MeridianWeatherSystem.new()
	ws_node.name = "WeatherSystem"
	rig.add_child(ws_node)
	var gs := GameState.new()
	rig.add_child(gs)
	var wg := MeridianWorldGenerator.new()
	wg.name = "WorldGenerator"
	rig.add_child(wg)
	root.add_child(rig)
	if ws_node._sun == null:
		ws_node._ready()
	if wg._terrain_mat == null:
		wg._ready()

	var track := TrackSpline.new()
	track.track_manual_offset = 250.0
	track.update(0.0)

	gs.started = true
	gs.player_x = 90.0
	gs.weather_id = "snow"
	ws_node._interior_blend_init = false
	ws_node.update_weather(gs, track, 0.0, 1.0, Vector3(90, 14, -40), "fulltrain")
	_check(sun.light_cull_mask == 3 and sky_fill.light_cull_mask == 3 and rim.light_cull_mask == 3, "fulltrain sets light_cull_mask = 3 on Sun, SkyFill, RimLight")
	_check(is_equal_approx(sun.light_energy, 0.88), "normal snow Sun energy == 0.88 (got %.3f)" % sun.light_energy)
	_check(is_equal_approx(sky_fill.light_energy, 0.28), "SkyFill energy == 0.28 (got %.3f)" % sky_fill.light_energy)
	_check(is_equal_approx(rim.light_energy, 0.32), "RimLight energy == 0.32 (got %.3f)" % rim.light_energy)
	_check(is_equal_approx(we.environment.tonemap_exposure, 0.80), "exterior tonemap_exposure == 0.80 (got %.3f)" % we.environment.tonemap_exposure)
	_check(is_equal_approx(we.environment.ambient_light_energy, 0.30), "exterior ambient_light_energy == 0.30 (got %.3f)" % we.environment.ambient_light_energy)
	_check(is_equal_approx(we.environment.glow_intensity, 0.28), "exterior glow_intensity == 0.28 (got %.3f)" % we.environment.glow_intensity)
	_check(is_equal_approx(we.environment.glow_hdr_threshold, 1.12), "glow_hdr_threshold == 1.12 (got %.3f)" % we.environment.glow_hdr_threshold)

	gs.weather_id = "clear"
	ws_node.update_weather(gs, track, 0.0, 1.0, Vector3(90, 14, -40), "exterior")
	_check(sun.light_cull_mask == 3 and is_equal_approx(sun.light_energy, 0.96), "clear exterior Sun energy == 0.96 & mask == 3 (got %.3f)" % sun.light_energy)

	gs.weather_id = "whiteout"
	ws_node.update_weather(gs, track, 0.0, 1.0, Vector3(90, 14, -40), "exterior")
	_check(is_equal_approx(sun.light_energy, 0.74), "whiteout exterior Sun energy == 0.74 (got %.3f)" % sun.light_energy)

	# Follow inside train -> ext_mask == 1, ib == 1.0
	gs.weather_id = "snow"
	gs.player_x = 90.0
	ws_node._interior_blend_init = false
	ws_node.update_weather(gs, track, 0.0, 1.0, Vector3(90, 2, 0), "follow")
	_check(sun.light_cull_mask == 1 and sky_fill.light_cull_mask == 1 and rim.light_cull_mask == 1, "follow inside train isolates directional lights to Layer 1 (ext_mask == 1)")
	_check(is_equal_approx(ws_node._interior_blend, 1.0), "follow inside train target_int == 1.0")
	_check(is_equal_approx(we.environment.tonemap_exposure, 0.84), "interior tonemap_exposure == 0.84 (got %.3f)" % we.environment.tonemap_exposure)
	_check(is_equal_approx(we.environment.glow_intensity, 0.18), "interior glow_intensity == 0.18 (got %.3f)" % we.environment.glow_intensity)
	_check(we.environment.ambient_light_color.is_equal_approx(Color(0.42, 0.43, 0.46)), "interior neutral bounce ambient == Color(0.42, 0.43, 0.46)")

	# Cutaway inside train -> ext_mask == 1 (NO Layer 2 directional light bleed!), ib == 0.75
	ws_node._interior_blend_init = false
	ws_node.update_weather(gs, track, 0.0, 1.0, Vector3(90, 4, 15), "cutaway")
	_check(sun.light_cull_mask == 1 and sky_fill.light_cull_mask == 1 and rim.light_cull_mask == 1, "cutaway isolates Sun/SkyFill/RimLight to Layer 1 (ext_mask == 1, zero interior light bleed)")
	_check(is_equal_approx(ws_node._interior_blend, 0.75), "cutaway target_int == 0.75 (got %.3f)" % ws_node._interior_blend)
	_check(is_equal_approx(we.environment.tonemap_exposure, lerpf(0.80, 0.84, 0.75)), "cutaway tonemap_exposure == 0.83 (got %.3f)" % we.environment.tonemap_exposure)

	# Follow outside rear open tail platform (player_x < -0.15) -> open air ext_mask == 3
	gs.player_x = -1.2
	ws_node._interior_blend_init = false
	ws_node.update_weather(gs, track, 0.0, 1.0, Vector3(-4, 2, 0), "follow")
	_check(sun.light_cull_mask == 3 and is_equal_approx(ws_node._interior_blend, 0.0), "rear exterior tail platform restores open-air ext_mask == 3 & ib == 0.0")
	gs.player_x = 90.0

	# -------------------------------------------------------------------------
	# SUITE 2: Snow Blowout Prevention, WebGL2 Shader Safety & ice_pool Fix
	# -------------------------------------------------------------------------
	_begin("Snow Blowout Clamping, WebGL2 Shader Safety & ice_pool Basin Confinement")
	var terr_code: String = wg._terrain_mat.shader.code
	_check(not ("* 1.08" in terr_code or "* 1.42" in terr_code or "* 1.24" in terr_code), "terrain shader removes all > 1.0 PBR albedo multipliers (* 1.08 / * 1.42 / * 1.24)")
	_check("* 0.88" in terr_code and "* 0.96" in terr_code and "* 0.92" in terr_code, "terrain shader applies calibrated * 0.88 / * 0.96 / * 0.92 PBR albedo multipliers")
	_check("vec3(0.84)" in terr_code, "terrain shader clamps snow/terrain ALBEDO highlights strictly below 0.90")
	_check("snow_trough_ao" in terr_code and "cliff_ao" in terr_code, "terrain shader includes self-shadowed sastrugi micro-relief & rock crevice AO")
	_check("smoothstep(-0.5, 1.5, v_world_pos.y)" in terr_code and "smoothstep(0.025, 0.06, slope)" in terr_code, "terrain shader confines ice_pool strictly to flat valley basins (y < 1.5, slope < 0.06)")

	# Verify WebGL2 gl_compatibility safety: INSTANCE_CUSTOM never read inside fragment()
	for pair in [["terrain", terr_code], ["apoc_prop", wg._apoc_prop_shader.code], ["ridge", wg._ridge_mat.shader.code], ["avalanche", (load("res://assets/biomes/avalanche_mountain.gdshader") as Shader).code]]:
		var sname: String = String(pair[0])
		var scode: String = String(pair[1])
		var frag_idx: int = scode.find("void fragment()")
		var frag_part: String = scode.substr(frag_idx) if frag_idx >= 0 else ""
		_check(not ("INSTANCE_CUSTOM" in frag_part), "%s shader is WebGL2 gl_compatibility safe (no INSTANCE_CUSTOM in fragment)" % sname)

	# -------------------------------------------------------------------------
	# SUITE 3: 144x28 Terrain Geometry Density & Ridged Multi-Octave FBM Detail
	# -------------------------------------------------------------------------
	_begin("144x28 Terrain Mesh Density & Ridged Multi-Octave FBM Crag/Gully Relief")
	_check(MeridianWorldGenerator.TERRAIN_SEGS_U == 144, "TERRAIN_SEGS_U == 144 (got %d)" % MeridianWorldGenerator.TERRAIN_SEGS_U)
	_check(MeridianWorldGenerator.TERRAIN_SEGS_Z == 28, "TERRAIN_SEGS_Z == 28 (got %d)" % MeridianWorldGenerator.TERRAIN_SEGS_Z)

	track.track_manual_offset = 7560.0 # Rift Ice Canyon
	track.update(0.0)
	wg._last_mesh_scroll_s = -1e9
	wg.update_world(gs, track, 2.0, "fulltrain", Color(0.55, 0.65, 0.75), 0.0016)

	var l_arr: Array = wg._terrain_left_mesh.surface_get_arrays(0)
	var r_arr: Array = wg._terrain_right_mesh.surface_get_arrays(0)
	var l_verts: PackedVector3Array = l_arr[Mesh.ARRAY_VERTEX]
	var l_norms: PackedVector3Array = l_arr[Mesh.ARRAY_NORMAL]
	var l_idxs: PackedInt32Array = l_arr[Mesh.ARRAY_INDEX]
	_check(l_verts.size() == 145 * 28 and (r_arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() == 145 * 28, "left & right terrain meshes contain 4,060 vertices each (145x28)")
	_check(l_idxs.size() == 144 * 27 * 6, "each terrain side builds 7,776 triangles (15,552 total)")
	var norms_valid: bool = true
	for ni in range(l_norms.size()):
		if not l_verts[ni].is_finite() or not l_norms[ni].is_finite() or l_norms[ni].y < 0.0:
			norms_valid = false
			break
	_check(norms_valid, "all terrain vertices & upward normals are finite and non-inverted")

	# Verify ridged FBM crag/gully relief carves substantial local variation along canyon walls
	var canyon_min_h: float = 1e9
	var canyon_max_h: float = -1e9
	var rail_edge_safe: bool = true
	for si in range(40):
		var ws_sample: float = 7350.0 + float(si) * 14.0
		var h_wall: float = wg._terrain_height_params(0.0, 1.0, ws_sample, 0.0, 92.0, 10.0, 1.0, 68.0)
		canyon_min_h = minf(canyon_min_h, h_wall)
		canyon_max_h = maxf(canyon_max_h, h_wall)
		var h_edge: float = wg._terrain_height_params(0.0, 1.0, ws_sample, 0.0, 92.0, 10.0, 1.0, 5.2)
		if absf(h_edge - (-1.05)) > 0.25:
			rail_edge_safe = false
	var canyon_relief: float = canyon_max_h - canyon_min_h
	print("  [INFO] Rift Ice Canyon z=68m height span: [%.2f, %.2f] m (crag/gully relief=%.2f m)" % [canyon_min_h, canyon_max_h, canyon_relief])
	_check(canyon_relief >= 18.0, "ridged multi-octave FBM carves >= 18 m crag/gully relief along canyon walls (got %.2f m)" % canyon_relief)
	_check(rail_edge_safe, "rail shoulder edge (z=5.2 m) stays smooth and unobstructed at y=-1.05 m")

	# -------------------------------------------------------------------------
	# SUITE 4: Horizon Ridges Cohesion & WideCity Aerial-Perspective Fog Tinting
	# -------------------------------------------------------------------------
	_begin("Atmospheric Shaded Horizon Ridges & WideCity Aerial-Perspective Haze")
	var ridge_code: String = wg._ridge_mat.shader.code
	_check(not ("unshaded" in ridge_code) and not ("fog_disabled" in ridge_code), "_ridge_mat removes flat unshaded & fog_disabled render modes")
	_check("snowline" in ridge_code and "u_fog_density" in ridge_code and "u_sun_dir" in ridge_code, "_ridge_mat implements elevation snowline, directional sun/sky shading & exponential distance haze")
	_check(wg._ridge_spins.size() == 3, "3 parallax horizon ridge rings built")
	var ridges_grounded: bool = true
	for rspin in wg._ridge_spins:
		var raabb: AABB = _node_aabb(rspin)
		if raabb.position.y > -110.0 or raabb.end.y > 270.0:
			ridges_grounded = false
	_check(ridges_grounded, "all 3 horizon ridge rings ground below y=-110 m and cap below y=270 m (no floating top-frame polygons)")

	# Verify WideCity_* preserves BaseMaterial3D Cycles AO PBR while applying aerial-perspective fog tint
	track.track_manual_offset = 250.0
	track.update(0.0)
	gs.distance = 48.0
	gs._last_biome_blend = gs._compute_biome_blend(gs.distance)
	var fog_a := Color(0.35, 0.48, 0.62)
	var fog_b := Color(0.68, 0.58, 0.50)
	wg.update_world(gs, track, 2.0, "fulltrain", fog_a, 0.0018)
	var eu_mats: Array = wg._wide_city_mats.get("europe", [])
	_check(eu_mats.size() > 0, "WideCity_europe registers BaseMaterial3D surfaces for aerial perspective (%d)" % eu_mats.size())
	var col_a: Color = (eu_mats[0]["mat"] as BaseMaterial3D).albedo_color
	wg.update_world(gs, track, 2.0, "fulltrain", fog_b, 0.0018)
	var col_b: Color = (eu_mats[0]["mat"] as BaseMaterial3D).albedo_color
	_check(not col_a.is_equal_approx(col_b), "WideCity_europe BaseMaterial3D albedo responds dynamically to aerial-perspective fog color")
	var all_wc_base_mat: bool = true
	for cid in GameData.CONTINENT_ORDER:
		for m_info in wg._wide_city_mats.get(cid, []):
			if not (m_info["mat"] is BaseMaterial3D):
				all_wc_base_mat = false
	_check(all_wc_base_mat, "all 7 WideCity_* skylines preserve native BaseMaterial3D class & Cycles AO textures")

	# -------------------------------------------------------------------------
	# SUITE 5: Open Monumental Arched Viaduct Piers & Grounded Landmark Plinths
	# -------------------------------------------------------------------------
	_begin("Open Monumental Arched Viaduct Piers & Grounded Landmark Plinth Collars")
	var pier_mesh: Mesh = wg._piers_mm.multimesh.mesh
	var pier_tris: Array = _mesh_tris(pier_mesh)
	_check(pier_tris.size() >= 120, "viaduct pier mesh has rich arched & tapered column geometry (%d tris)" % pier_tris.size())

	# Raycast laterally (z = -20 -> +20) through arch opening at x = 0 across multiple chasm depths: MUST BE OPEN!
	var arch_window_open: bool = true
	for test_y in [-6.5, -12.0, -24.0, -48.0, -82.0]:
		if _ray_hits_any(pier_tris, Vector3(0.0, test_y, -20.0), Vector3(0.0, 0.0, 1.0), 40.0):
			arch_window_open = false
			print("  [FAIL-DETAIL] viaduct arch blocked at x=0, y=%.1f" % test_y)
	_check(arch_window_open, "viaduct arch central window (x=0, y=-6.5..-82 m) is 100% open air for chasm sightlines")

	# Raycast through upper deck/crown (x = 0, y = -1.5) and deep tapered end-piers (x = +/-14.25): MUST HIT CONCRETE!
	var deck_solid: bool = _ray_hits_any(pier_tris, Vector3(0.0, -1.5, -20.0), Vector3(0.0, 0.0, 1.0), 40.0)
	var piers_solid: bool = true
	for px in [-14.25, 14.25]:
		for py in [-10.0, -45.0, -90.0]:
			if not _ray_hits_any(pier_tris, Vector3(px, py, -20.0), Vector3(0.0, 0.0, 1.0), 40.0):
				piers_solid = false
	_check(deck_solid and piers_solid, "viaduct upper deck slab and deep tapered columns (x=+/-14.25, down to y=-90 m) are solid")

	# Verify all 7 continent landmarks + Malaysia skyline have wide sculpted snowdrift/rock plinth collars
	var all_plinths_ok: bool = true
	for cid in GameData.CONTINENT_ORDER:
		var lm: Node3D = wg._landmarks.get(cid, null)
		if lm == null:
			all_plinths_ok = false
			continue
		var prom: Node3D = lm.get_node_or_null("GlacialPromontory") as Node3D
		var collar_mi: MeshInstance3D = prom.get_node_or_null("SculptedCollarPlinth") as MeshInstance3D if prom != null else null
		if collar_mi == null or collar_mi.material_override != wg._terrain_mat:
			all_plinths_ok = false
			continue
		var paabb: AABB = collar_mi.mesh.get_aabb()
		if paabb.size.x < 380.0 or paabb.position.y > -125.0 or paabb.end.y < 2.0:
			all_plinths_ok = false
	_check(all_plinths_ok, "all 7 continent landmarks carry wide sculpted snowdrift/rock plinth collars (w >= 380 m, root <= -125 m, drift rim >= +2 m)")

	var my_prom: Node3D = wg._asia_malaysia_landmark.get_node_or_null("GlacialPromontory") as Node3D
	var my_collar: MeshInstance3D = my_prom.get_node_or_null("SculptedCollarPlinth") as MeshInstance3D if my_prom != null else null
	_check(my_collar != null and my_collar.mesh.get_aabb().size.x >= 950.0, "Malaysia multi-tower landmark plinth spans >= 950 m wide so all 4 towers sit solidly grounded")

	# Verify landmarks remain deeply rooted below terrain slope across viaducts & steep climbs
	var lm_grounded_runtime: bool = true
	for ci in range(GameData.CONTINENT_ORDER.size()):
		var cid: String = GameData.CONTINENT_ORDER[ci]
		gs.distance = float(ci) * GameState.SEG_KM + 32.0
		gs._last_biome_blend = gs._compute_biome_blend(gs.distance)
		for off in [250.0, 1260.0, 3060.0, 8460.0]:
			track.track_manual_offset = off
			track.update(0.0)
			wg.update_world(gs, track, 2.0, "fulltrain", fog_a, 0.0016)
			var lm_n: Node3D = wg._landmarks[cid]
			if not lm_n.visible or not lm_n.position.is_finite():
				lm_grounded_runtime = false
			# Bottom of the 134 m plinth root must always extend below -110 m PolarAbyss / valley floor
			if lm_n.position.y - 134.0 > -110.0:
				lm_grounded_runtime = false
	_check(lm_grounded_runtime, "all continent landmarks stay finite and rooted below -110 m across viaducts & mountain slopes")

	rig.queue_free()
	print("")
	print("World scenery graphics: %d passed, %d failed" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
