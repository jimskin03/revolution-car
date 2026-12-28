extends SceneTree

# Headless verification for the 7 wide, sparsely scattered far-horizon continent cities:
# GLB import integrity, grounding, zero degenerate triangles, native Cycles AO PBR preservation,
# continent switching, tunnel/avalanche/spiral hiding, and full track curvature clearance.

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
	_begin("All 7 wide continent city GLBs load, span >= 1 km, are grounded, and have zero degenerate tris")
	for cid in GameData.CONTINENT_ORDER:
		var aid: String = "apoc_wide_city_%s" % cid
		var path: String = "res://models/biomes/%s.glb" % aid
		_check(ResourceLoader.exists(path), "%s exists & imported" % aid)
		var packed: PackedScene = load(path) as PackedScene
		_check(packed != null, "%s loads as PackedScene" % aid)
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
		print("  [INFO] %s: meshes=%d tris=%d degen=%d bytes=%d min_y=%.4f size=%s" % [aid, parts.size(), int(stats["tris"]), int(stats["degen"]), bytes, aabb.position.y, str(aabb.size)])
		_check(parts.size() >= 7 and parts.size() <= 12, "%s has 7-12 merged draw calls (got %d)" % [aid, parts.size()])
		_check(int(stats["tris"]) >= 2000 and int(stats["tris"]) <= 8000, "%s tri count web-safe (%d)" % [aid, int(stats["tris"])])
		_check(int(stats["degen"]) == 0, "%s has zero degenerate triangles" % aid)
		_check(absf(aabb.position.y) < 0.05, "%s grounded at y=0 (min_y=%.4f)" % [aid, aabb.position.y])
		_check(aabb.size.x >= 1050.0, "%s spans >= 1050 m wide (got %.1f m)" % [aid, aabb.size.x])
		_check(aabb.size.y >= 100.0, "%s rises >= 100 m tall (got %.1f m)" % [aid, aabb.size.y])
		_check(bytes > 200000 and bytes < 1024 * 1024, "%s GLB under 1 MB (%d bytes)" % [aid, bytes])
		inst.queue_free()

	_begin("World generator wide city wiring, native PBR preservation, visibility gating & curvature clearance")
	var gs := GameState.new()
	root.add_child(gs)
	if gs.has_method("init_run"):
		gs.init_run()
	var wg := MeridianWorldGenerator.new()
	root.add_child(wg)
	if wg._wide_cities.is_empty():
		wg._ready()
	var track := TrackSpline.new()
	track.update(0.0)

	_check(wg._wide_cities.size() == 7, "all 7 wide cities registered in _wide_cities")
	for cid in GameData.CONTINENT_ORDER:
		var wc: Node3D = wg._wide_cities.get(cid, null)
		_check(wc != null, "WideCity_%s node created" % cid)
		if wc == null:
			continue
		var parts: Array = []
		_collect(wc, Transform3D.IDENTITY, parts)
		var has_pbr: bool = false
		var cull_ok: bool = true
		var shadow_off: bool = true
		for p in parts:
			var mi: MeshInstance3D = p["mi"]
			if mi.extra_cull_margin < 1500.0:
				cull_ok = false
			if mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				shadow_off = false
			for si in range(mi.mesh.get_surface_count()):
				var mat: Material = mi.get_active_material(si)
				if mat is BaseMaterial3D:
					has_pbr = true
		_check(has_pbr, "WideCity_%s preserves native BaseMaterial3D (Cycles AO PBR)" % cid)
		_check(cull_ok, "WideCity_%s sets extra_cull_margin >= 1500 m" % cid)
		_check(shadow_off, "WideCity_%s disables real-time shadow casting" % cid)

	# Check all 7 continents on open track + across curved/enclosed sectors
	var open_visible_continents: Dictionary = {}
	var enclosed_leaks: int = 0
	var min_clearance_m: float = 1e9
	var test_offsets: Array[float] = [0.0, 450.0, 1350.0, 2250.0, 3150.0, 3960.0, 4950.0, 5850.0, 6750.0, 7650.0, 8550.0, 9450.0, 10350.0]

	for ci in range(GameData.CONTINENT_ORDER.size()):
		for off in test_offsets:
			track.track_manual_offset = off
			track.update(0.0)
			wg.update_world(gs, track, 2.0 + off * 0.004, "fulltrain", Color(0.45, 0.55, 0.65), 0.0014)
			var bid: String = String(gs.get_biome_blend()["id"])
			track.eval_frame(90.0)
			var enclosed: bool = (
				wg._avalanche_w(track.ev_world_s) > 0.05
				or wg._spiral_terrain_suppress_w(track.ev_world_s) > 0.05
				or track.ev_spiral_w > 0.05
				or track.ev_tunnel_w > 0.35
			)
			var vis_count: int = 0
			for cid in GameData.CONTINENT_ORDER:
				var wc: Node3D = wg._wide_cities[cid]
				if wc.visible:
					vis_count += 1
					if enclosed or cid != bid:
						enclosed_leaks += 1
					else:
						open_visible_continents[cid] = true
						# Verify track never clips inside this visible city's rotated footprint
						var meta: Dictionary = wg._wide_city_meta[cid]
						var hx: float = float(meta["half_x"])
						var hz: float = float(meta["half_z"])
						var inv_xf: Transform3D = wc.transform.affine_inverse()
						var u_chk: float = -650.0
						while u_chk <= 1250.0:
							track.eval_pose(u_chk)
							var loc: Vector3 = inv_xf * track.ev_pos
							var dx: float = maxf(0.0, absf(loc.x) - hx)
							var dz: float = maxf(0.0, absf(loc.z) - hz)
							var dist_2d: float = sqrt(dx * dx + dz * dz)
							min_clearance_m = minf(min_clearance_m, dist_2d)
							u_chk += 25.0
			if vis_count > 1:
				enclosed_leaks += 1
		gs.cycle_biome()

	print("  [INFO] visible_continents=%d/7 enclosed_leaks=%d min_track_clearance=%.2f m" % [open_visible_continents.size(), enclosed_leaks, min_clearance_m])
	_check(open_visible_continents.size() == 7, "all 7 continents display their wide city on open track (%d/7)" % open_visible_continents.size())
	_check(enclosed_leaks == 0, "zero wide cities leak into tunnels/avalanche/spiral or wrong continent (got %d)" % enclosed_leaks)
	_check(min_clearance_m >= 60.0, "wide city maintains >= 60 m clearance from track on all curved sectors (min=%.2f m)" % min_clearance_m)

	print("")
	print("Wide cities: %d passed, %d failed" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
