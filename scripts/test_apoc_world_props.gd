extends SceneTree

# Headless verification for the 7 core post-apocalyptic world assets + 3 bonus storytelling assets,
# roadside convoy placement/safety gating, vehicle shading, and world-scene atmospheric improvements.

var _passed: int = 0
var _failed: int = 0
var _suite: String = ""
var _ran: bool = false

const ALL_NEW_PROPS: Array[String] = [
	"apoc_abandoned_car",
	"apoc_abandoned_suv",
	"apoc_abandoned_truck",
	"apoc_abandoned_bus",
	"apoc_ruined_apartment",
	"apoc_ruined_factory",
	"apoc_highway_pileup",
	"apoc_derailed_tanker",
	"apoc_evac_checkpoint",
	"apoc_frozen_billboard",
]

const TRACK_CORRIDOR_HALF_W: float = 8.0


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


func _collect(n: Node, xf: Transform3D, out: Array) -> void:
	var here: Transform3D = xf
	if n is Node3D:
		here = xf * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
		out.append({"mi": n, "xf": here})
	for ch in n.get_children():
		_collect(ch, here, out)


func _scene_aabb(parts: Array) -> AABB:
	var acc := AABB()
	var first: bool = true
	for p in parts:
		var mi: MeshInstance3D = p["mi"]
		var a: AABB = (p["xf"] as Transform3D) * mi.mesh.get_aabb()
		if first:
			acc = a
			first = false
		else:
			acc = acc.merge(a)
	return acc


func _count_tris(parts: Array) -> Dictionary:
	var tris: int = 0
	var degen: int = 0
	for p in parts:
		var mi: MeshInstance3D = p["mi"]
		var xf: Transform3D = p["xf"]
		for s in range(mi.mesh.get_surface_count()):
			var arr: Array = mi.mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
			if idx.is_empty():
				for i in range(0, verts.size() - 2, 3):
					tris += 1
					if ((xf * verts[i + 1]) - (xf * verts[i])).cross((xf * verts[i + 2]) - (xf * verts[i])).length() < 1e-9:
						degen += 1
			else:
				for i in range(0, idx.size() - 2, 3):
					tris += 1
					if ((xf * verts[idx[i + 1]]) - (xf * verts[idx[i]])).cross((xf * verts[idx[i + 2]]) - (xf * verts[idx[i]])).length() < 1e-9:
						degen += 1
	return {"tris": tris, "degen": degen}


func _run_all() -> void:
	_begin("All 10 new GLBs load, are grounded, non-degenerate, and lightweight")
	for pid in ALL_NEW_PROPS:
		var path: String = "res://models/biomes/%s.glb" % pid
		_check(ResourceLoader.exists(path), "%s exists & imported" % pid)
		var packed: PackedScene = load(path) as PackedScene
		_check(packed != null, "%s loads as PackedScene" % pid)
		if packed == null:
			continue
		var inst: Node3D = packed.instantiate() as Node3D
		root.add_child(inst)
		var parts: Array = []
		_collect(inst, Transform3D.IDENTITY, parts)
		var stats: Dictionary = _count_tris(parts)
		var aabb: AABB = _scene_aabb(parts)
		var f: FileAccess = FileAccess.open(path, FileAccess.READ)
		var bytes: int = f.get_length() if f != null else -1
		print("  [INFO] %s: meshes=%d tris=%d degen=%d bytes=%d min_y=%.4f size=%s" % [pid, parts.size(), int(stats["tris"]), int(stats["degen"]), bytes, aabb.position.y, str(aabb.size)])
		_check(parts.size() >= 3 and int(stats["tris"]) >= 80, "%s has rich multi-part geometry (%d meshes, %d tris)" % [pid, parts.size(), int(stats["tris"])])
		_check(int(stats["degen"]) == 0, "%s has zero degenerate triangles" % pid)
		_check(absf(aabb.position.y) < 0.05, "%s grounded at y=0 (min_y=%.4f)" % [pid, aabb.position.y])
		_check(bytes > 5000 and bytes < 200 * 1024, "%s size lightweight (%d bytes)" % [pid, bytes])
		inst.queue_free()

	_begin("World generator integration, shading, roadside convoys & safety gating")
	var gs := GameState.new()
	root.add_child(gs)
	if gs.has_method("init_run"):
		gs.init_run()
	var wg := MeridianWorldGenerator.new()
	root.add_child(wg)
	if wg._prop_root == null:
		wg._ready()
	var track := TrackSpline.new()
	track.update(0.0)

	_check(MeridianWorldGenerator.CLUSTER_COUNT == 8, "CLUSTER_COUNT == 8")
	_check(MeridianWorldGenerator.CLUSTER_DEBRIS == 11, "CLUSTER_DEBRIS == 11")
	_check(MeridianWorldGenerator.ROADSIDE_CLUSTER_COUNT == 10, "ROADSIDE_CLUSTER_COUNT == 10")
	_check(MeridianWorldGenerator.MAX_RUBBLE_PER_CONTINENT == 120, "MAX_RUBBLE_PER_CONTINENT == 120")
	_check(wg._ridge_mat != null, "continent-reactive _ridge_mat initialized")
	_check(wg._mileposts_mm != null, "trackside _mileposts_mm initialized")
	_check(wg._ground_drift_mm != null, "trackside _ground_drift_mm initialized")

	# Verify material kinds & procedural window exclusion
	var car_parts: Dictionary = wg._extract_frosted_mesh_parts("apoc_abandoned_car")
	var saw_paint: bool = false
	var saw_rubber: bool = false
	var car_no_win: bool = true
	for p in car_parts["parts"]:
		for m in p["mats"]:
			var sm: ShaderMaterial = m as ShaderMaterial
			var mk: float = float(sm.get_shader_parameter("u_mat_kind"))
			if is_equal_approx(mk, 5.0):
				saw_paint = true
			elif is_equal_approx(mk, 6.0):
				saw_rubber = true
			if float(sm.get_shader_parameter("u_allow_proc_win")) > 0.5:
				car_no_win = false
	_check(saw_paint, "apoc_abandoned_car routes paint to u_mat_kind = 5.0")
	_check(saw_rubber, "apoc_abandoned_car routes rubber to u_mat_kind = 6.0")
	_check(car_no_win, "apoc_abandoned_car skips procedural building windows")

	var pile_parts: Dictionary = wg._extract_frosted_mesh_parts("apoc_highway_pileup")
	var pile_no_win: bool = true
	var pile_asphalt: bool = false
	for p in pile_parts["parts"]:
		for m in p["mats"]:
			var sm: ShaderMaterial = m as ShaderMaterial
			if float(sm.get_shader_parameter("u_allow_proc_win")) > 0.5:
				pile_no_win = false
			if is_equal_approx(float(sm.get_shader_parameter("u_mat_kind")), 6.0):
				pile_asphalt = true
	_check(pile_no_win, "apoc_highway_pileup excludes procedural building windows")
	_check(pile_asphalt, "apoc_highway_pileup routes asphalt/rubber to u_mat_kind = 6.0")

	var veh_seat: Vector2 = wg._prop_seat("apoc_abandoned_car", "vehicle", 0)
	_check(is_equal_approx(veh_seat.x, 0.18) and is_equal_approx(veh_seat.y, 0.78), "vehicle seating == Vector2(0.18, 0.78)")

	# Verify roadside convoy presence & clearance across all 7 continents
	var roadside_total: int = 0
	var roadside_clear_ok: bool = true
	var spawned_ids: Dictionary = {}
	for cid in GameData.CONTINENT_ORDER:
		var cid_roadside: int = 0
		for entry in wg._continent_mm_data[cid]:
			for sl in entry["slots"]:
				var pid: String = String(sl["prop_id"])
				spawned_ids[pid] = int(spawned_ids.get(pid, 0)) + 1
				if bool(sl.get("is_roadside", false)):
					cid_roadside += 1
					roadside_total += 1
					var dz: float = float(sl["dist_z"])
					var wr: float = float(sl["world_r"])
					if dz - wr < TRACK_CORRIDOR_HALF_W + 6.0:
						roadside_clear_ok = false
		_check(cid_roadside >= 20, "%s spawns >= 20 roadside convoy slots (got %d)" % [cid, cid_roadside])
	_check(roadside_clear_ok, "all roadside slots maintain >= 6 m lateral margin beyond track corridor")
	for pid in ALL_NEW_PROPS:
		_check(int(spawned_ids.get(pid, 0)) > 0, "%s spawns in continent pools (%d total slots)" % [pid, int(spawned_ids.get(pid, 0))])

	# Verify safety gating: roadside wrecks hide on Avalanche Tunnel, Spiral Descent, viaducts, and chasm drops
	var unsafe_visible: int = 0
	var safe_visible: int = 0
	var test_offsets: Array[float] = [0.0, 450.0, 2250.0, 3150.0, 3960.0, 4950.0, 5850.0, 6750.0, 8550.0, 9450.0, 10350.0]
	for off in test_offsets:
		track.track_manual_offset = off
		track.update(0.0)
		gs.cycle_biome()
		wg.update_world(gs, track, 2.0 + off * 0.005, "fulltrain", Color(0.45, 0.55, 0.65), 0.002)
		var scroll_m: float = gs.visual_scroll_m + (0.0 if gs.started else (2.0 + off * 0.005) * 4.2)
		for cid in wg._continent_mm_data.keys():
			if not (wg._continent_prop_groups[cid] as Node3D).visible:
				continue
			for entry in wg._continent_mm_data[cid]:
				for sl in entry["slots"]:
					if not bool(sl.get("is_roadside", false)):
						continue
					if bool(sl["hidden"]):
						continue
					var wx: float = fposmod(float(sl["base_x"]) - scroll_m + 820.0, MeridianWorldGenerator.PROP_SPAN_X) - 820.0
					var u: float = clampf(wx, MeridianWorldGenerator.RIBBON_U_MIN + 15.0, MeridianWorldGenerator.RIBBON_U_MAX - 15.0)
					track.eval_frame(u)
					var on_v: bool = wg._on_real_viaduct(track.ev_bridge_w, track.ev_trestle_w, wg._opening_viaduct_w(track.ev_world_s), track.ev_tunnel_w)
					var th: float = wg._terrain_height_ev(track, float(sl["side"]), float(sl["dist_z"]))
					var bad: bool = (
						wg._avalanche_w(track.ev_world_s) > 0.05
						or wg._spiral_terrain_suppress_w(track.ev_world_s) > 0.05
						or on_v
						or track.ev_bridge_w > 0.12
						or track.ev_trestle_w > 0.12
						or track.ev_tunnel_w > 0.18
						or th < -12.0
					)
					if bad:
						unsafe_visible += 1
					else:
						safe_visible += 1
	print("  [INFO] roadside runtime visibility: safe_visible=%d unsafe_visible=%d" % [safe_visible, unsafe_visible])
	_check(safe_visible > 0, "roadside wrecks appear on safe non-viaduct terrain (%d sampled)" % safe_visible)
	_check(unsafe_visible == 0, "zero roadside wrecks visible on viaducts/tunnels/avalanche/spiral/chasms (found %d)" % unsafe_visible)

	print("")
	print("Apoc world props: %d passed, %d failed" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
