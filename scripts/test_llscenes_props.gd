extends SceneTree

# Headless verification: LLScenes (LLLab) snow-weathered industrial biome props.

var _passed: int = 0
var _failed: int = 0
var _suite: String = ""

const PROPS: Array[String] = [
	"llscenes_frozen_containers",
	"llscenes_frozen_silo_conveyor",
	"llscenes_frozen_storage_tanks",
	"llscenes_frozen_pipe_gantry",
]
const EXPECTED_SECTORS: Dictionary = {
	"llscenes_frozen_containers": ["europe", "asia", "north_america", "oceania", "antarctica"],
	"llscenes_frozen_silo_conveyor": ["africa", "north_america", "south_america", "antarctica"],
	"llscenes_frozen_storage_tanks": ["asia", "africa", "north_america", "oceania"],
	"llscenes_frozen_pipe_gantry": ["europe", "asia", "north_america", "south_america"],
}
# Train corridor half-width allowance (cars, rails, catenary masts) in metres.
# Zero-area faces already present in the extracted, decimated source GLBs (photogrammetry leftovers).
const PREEXISTING_DEGEN: Dictionary = {"llscenes_frozen_storage_tanks": 360}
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

func _is_finite_vec3(v: Vector3) -> bool:
	return is_finite(v.x) and is_finite(v.y) and is_finite(v.z)

func _is_finite_xf(xf: Transform3D) -> bool:
	return _is_finite_vec3(xf.origin) and _is_finite_vec3(xf.basis.x) and _is_finite_vec3(xf.basis.y) and _is_finite_vec3(xf.basis.z)

var _ran: bool = false

func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_run_all()
	return true

# Gather mesh instances with transforms relative to the scene root.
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

func _triangles(parts: Array) -> Array:
	# Returns Array of [a, b, c] Vector3 in root space.
	var tris: Array = []
	for p in parts:
		var mi: MeshInstance3D = p["mi"]
		var xf: Transform3D = p["xf"]
		for s in range(mi.mesh.get_surface_count()):
			var arr: Array = mi.mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
			if idx.is_empty():
				for i in range(0, verts.size() - 2, 3):
					tris.append([xf * verts[i], xf * verts[i + 1], xf * verts[i + 2]])
			else:
				for i in range(0, idx.size() - 2, 3):
					tris.append([xf * verts[idx[i]], xf * verts[idx[i + 1]], xf * verts[idx[i + 2]]])
	return tris

func _ray_hits(tris: Array, origin: Vector3, dir: Vector3, max_d: float) -> bool:
	for t in tris:
		var hit: Variant = Geometry3D.ray_intersects_triangle(origin, dir, t[0], t[1], t[2])
		if hit != null and (hit as Vector3).distance_to(origin) <= max_d:
			return true
	return false

func _run_all() -> void:
	_begin("GLB assets load, are non-degenerate and grounded")
	var loaded: Dictionary = {}
	for pid in PROPS:
		var path: String = "res://models/biomes/%s.glb" % pid
		_check(ResourceLoader.exists(path), "%s exists and is imported" % pid)
		var packed: PackedScene = load(path) as PackedScene
		_check(packed != null, "%s loads as PackedScene" % pid)
		if packed == null:
			continue
		var inst: Node3D = packed.instantiate() as Node3D
		root.add_child(inst)
		var parts: Array = []
		_collect(inst, Transform3D.IDENTITY, parts)
		var tris: Array = _triangles(parts)
		var aabb: AABB = _scene_aabb(parts)
		var degen: int = 0
		for t in tris:
			if (t[1] - t[0]).cross(t[2] - t[0]).length() < 1e-9:
				degen += 1
		var f: FileAccess = FileAccess.open(path, FileAccess.READ)
		var bytes: int = f.get_length() if f != null else -1
		print("  [INFO] %s: meshes=%d tris=%d degenerate=%d bytes=%d aabb pos=%s size=%s" % [pid, parts.size(), tris.size(), degen, bytes, str(aabb.position), str(aabb.size)])
		_check(parts.size() > 0 and tris.size() > 500, "%s has valid mesh geometry (%d tris)" % [pid, tris.size()])
		_check(degen <= int(PREEXISTING_DEGEN.get(pid, 0)), "%s adds no degenerate triangles (%d zero-area faces, %d already in the extracted source)" % [pid, degen, int(PREEXISTING_DEGEN.get(pid, 0))])
		_check(absf(aabb.position.y) < 0.05, "%s grounded: min_y=%.4f" % [pid, aabb.position.y])
		_check(bytes > 0 and bytes < 500 * 1024, "%s is under 500 KB (%d bytes)" % [pid, bytes])
		_check(aabb.size.y > 1.0 and aabb.size.x > 1.0 and aabb.size.z > 1.0, "%s has sensible dimensions" % pid)
		loaded[pid] = {"inst": inst, "parts": parts, "tris": tris, "aabb": aabb, "bytes": bytes}

	_begin("Patched storage tanks: middle band sealed")
	if loaded.has("llscenes_frozen_storage_tanks"):
		var tk: Dictionary = loaded["llscenes_frozen_storage_tanks"]
		var tris: Array = tk["tris"]
		_check(int(tk["bytes"]) < 500 * 1024, "patched storage tanks GLB < 500 KB (%d bytes)" % int(tk["bytes"]))
		_check(tris.size() >= 8146 + 400, "storage tanks include the added seal ring (%d tris, was 8,146)" % tris.size())
		# Big tank axis (Godot coords: x, y=up, z). Derived from the source band fit.
		var cx: float = 4.948
		var cz: float = 4.373
		var total: int = 0
		var missed: int = 0
		var miss_list: Array[String] = []
		for yi in range(7):
			var y: float = 3.1 + float(yi) * 0.2 # gap band ran ~2.95..4.4 before the patch
			for k in range(48):
				var a: float = TAU * float(k) / 48.0
				var out_dir := Vector3(cos(a), 0.0, sin(a))
				var origin := Vector3(cx, y, cz) + out_dir * 12.0
				total += 1
				if not _ray_hits(tris, origin, -out_dir, 12.0 - 1.0):
					missed += 1
					miss_list.append("y=%.1f a=%d" % [y, int(rad_to_deg(a))])
		print("  [INFO] mid-band inward rays: %d, misses: %d %s" % [total, missed, str(miss_list.slice(0, 12))])
		_check(missed == 0, "every horizontal ray toward the big tank axis in the former gap hits the sealed wall (%d/%d)" % [total - missed, total])
		# Silhouette: vertical rays downward just outside should not be needed; check the wall radius is continuous
		var radii_ok: bool = true
		for k in range(24):
			var a2: float = TAU * float(k) / 24.0
			var d := Vector3(cos(a2), 0.0, sin(a2))
			var o := Vector3(cx, 3.7, cz)
			var best: float = INF
			for t in tris:
				var hit: Variant = Geometry3D.ray_intersects_triangle(o, d, t[0], t[1], t[2])
				if hit != null:
					best = minf(best, (hit as Vector3).distance_to(o))
			if not is_finite(best) or best < 5.0 or best > 8.5:
				# allow misses where stairs/pipes are irrelevant; only count if nothing at all within 8.5
				if not is_finite(best):
					radii_ok = false
		_check(radii_ok, "outward rays from the tank axis at mid-band height hit a wall all around")

	_begin("Biome pools register the LLScenes props in the intended continents")
	var pools: Dictionary = MeridianWorldGenerator.CONTINENT_PROP_POOLS
	for pid in PROPS:
		var found: Array[String] = []
		for cid in pools.keys():
			if pid in (pools[cid] as Array):
				found.append(String(cid))
		found.sort()
		var want: Array = (EXPECTED_SECTORS[pid] as Array).duplicate()
		want.sort()
		_check(found == want, "%s registered in %s" % [pid, str(found)])
		var hr: Array = MeridianWorldGenerator.PROP_HEIGHT_RANGE.get(pid, [])
		_check(hr.size() == 2, "%s has an explicit height range %s" % [pid, str(hr)])

	_begin("Spawned instances: placement, clearance, grounding, finite transforms")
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

	var slot_counts: Dictionary = {}
	var continents_with: Dictionary = {}
	var clearance_ok: bool = true
	var upright_ok: bool = true
	var min_clear: Dictionary = {}
	var worst_dz: Dictionary = {}
	for cid in wg._continent_mm_data.keys():
		for entry in wg._continent_mm_data[cid]:
			for sl in entry["slots"]:
				var pid: String = String(sl["prop_id"])
				if not (pid in PROPS):
					continue
				slot_counts[pid] = int(slot_counts.get(pid, 0)) + 1
				if not continents_with.has(pid):
					continents_with[pid] = []
				if not (String(cid) in continents_with[pid]):
					(continents_with[pid] as Array).append(String(cid))
				var dz: float = float(sl["dist_z"])
				var wr: float = float(sl["world_r"])
				var clear: float = dz - wr
				if not min_clear.has(pid) or clear < float(min_clear[pid]):
					min_clear[pid] = clear
					worst_dz[pid] = dz
				if dz < float(sl["min_safe_z"]) - 0.001 or clear < TRACK_CORRIDOR_HALF_W + 12.0:
					clearance_ok = false
					print("  [FAIL-DETAIL] %s in %s dz=%.1f r=%.1f clear=%.1f" % [pid, cid, dz, wr, clear])
				if int(sl["collapse_state"]) != 0 or absf(float(sl["pitch"])) > 0.05 or absf(float(sl["roll"])) > 0.05:
					upright_ok = false
				var parts: Array = entry["parts"]
				_check_parts_meshes(parts, pid)
	for pid in PROPS:
		var cs: Array = continents_with.get(pid, [])
		cs.sort()
		print("  [INFO] %s: %d slots across %s; min lateral clearance (dist - footprint radius) = %.1f m at dist %.1f m" % [pid, int(slot_counts.get(pid, 0)), str(cs), float(min_clear.get(pid, -1.0)), float(worst_dz.get(pid, -1.0))])
		_check(int(slot_counts.get(pid, 0)) > 0, "%s is spawned by the continent prop builder" % pid)
		var want2: Array = (EXPECTED_SECTORS[pid] as Array).duplicate()
		want2.sort()
		_check(cs == want2, "%s spawns exactly in its target continents %s" % [pid, str(cs)])
	_check(clearance_ok, "all LLScenes instances keep >= %.0f m clearance beyond the %.0f m track corridor" % [12.0, TRACK_CORRIDOR_HALF_W])
	_check(upright_ok, "LLScenes industrial props stay upright (no collapse lean)")

	# Drive the world across the route. Headless MultiMesh buffers cannot be read back
	# (dummy renderer), so the runtime pose is recomputed exactly as
	# _update_continent_props does, and the slot "hidden" flags it writes are checked.
	var finite_ok: bool = true
	var grounded_ok: bool = true
	var runtime_clear_ok: bool = true
	var runtime_min_clear: float = INF
	var visible_instances: int = 0
	var special_visible: int = 0
	var worst_ground: float = -INF
	var best_ground: float = INF
	var offsets: Array[float] = [0.0, 600.0, 1500.0, 2600.0, 3960.0, 4050.0, 4300.0, 4700.0, 4950.0, 5300.0, 6200.0, 7500.0, 9000.0, 10200.0]
	for off in offsets:
		track.track_manual_offset = off
		track.update(0.0)
		for ci in range(GameData.CONTINENT_ORDER.size()):
			gs.cycle_biome()
			wg.update_world(gs, track, 1.0 + off * 0.01, "fulltrain", Color(0.5, 0.6, 0.7), 0.002)
			var blend: Dictionary = gs.get_biome_blend()
			var scroll_m: float = gs.visual_scroll_m + (0.0 if gs.started else (1.0 + off * 0.01) * 4.2)
			for cid in wg._continent_mm_data.keys():
				# Only continent groups updated this frame carry current "hidden" flags;
				# the others are invisible anyway.
				if not (wg._continent_prop_groups[cid] as Node3D).visible:
					continue
				for entry in wg._continent_mm_data[cid]:
					var slots: Array = entry["slots"]
					var parts: Array = entry["parts"]
					for si in range(slots.size()):
						var sl: Dictionary = slots[si]
						var pid: String = String(sl["prop_id"])
						if not (pid in PROPS):
							continue
						var wx: float = fposmod(float(sl["base_x"]) - scroll_m + 820.0, MeridianWorldGenerator.PROP_SPAN_X) - 820.0
						var u: float = clampf(wx, MeridianWorldGenerator.RIBBON_U_MIN + 15.0, MeridianWorldGenerator.RIBBON_U_MAX - 15.0)
						track.eval_frame(u)
						var in_special: bool = wg._avalanche_w(track.ev_world_s) > 0.05 or wg._spiral_terrain_suppress_w(track.ev_world_s) > 0.05
						if bool(sl["hidden"]):
							continue
						if in_special and float(sl["dist_z"]) <= 520.0:
							special_visible += 1
						var tang: Vector3 = track.ev_tan
						var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
						var rx: float = -tang.z / hlen
						var rz: float = tang.x / hlen
						var side: float = float(sl["side"])
						var dz: float = float(sl["dist_z"])
						var c_k: float = maxf(0.0, track.ev_curv * side)
						if c_k > 0.0004:
							dz = maxf(float(sl["min_safe_z"]), minf(dz, 0.68 / c_k))
						var wr: float = float(sl["world_r"])
						var seat: Dictionary = wg._slope_frame(track, side, rx, rz, dz, wr, float(sl["tilt_k"]))
						var ground_up: Vector3 = seat["up"]
						var surf: Vector3 = seat["surf"]
						var flat_basis: Basis = Basis(Vector3.UP, float(sl["yaw"])) * (sl["lean_basis"] as Basis)
						var posed: Basis = wg._reup(flat_basis, ground_up)
						var bury: float = float(sl["bury_k"]) * float(sl["vert_h"])
						var pos: Vector3 = surf + ground_up * (float(sl["bottom"]) - bury)
						var parent_xf := Transform3D(posed, pos)
						if not _is_finite_xf(parent_xf):
							finite_ok = false
						visible_instances += 1
						# Footprint clearance: transform the prop AABB corners and measure the
						# horizontal distance of every corner to the track centreline polyline.
						var lo := Vector3(INF, INF, INF)
						var hi := Vector3(-INF, -INF, -INF)
						for part in parts:
							var wxf: Transform3D = parent_xf * (part["local_xf"] as Transform3D)
							var ma: AABB = ((part["mm"] as MultiMesh).mesh as Mesh).get_aabb()
							for ci2 in range(8):
								var c: Vector3 = wxf * ma.get_endpoint(ci2)
								lo = lo.min(c)
								hi = hi.max(c)
								var dmin: float = INF
								var prev := Vector3.ZERO
								var have_prev: bool = false
								var uu: float = MeridianWorldGenerator.RIBBON_U_MIN
								while uu <= MeridianWorldGenerator.RIBBON_U_MAX:
									track.eval_frame(uu)
									var tp: Vector3 = track.ev_pos
									if have_prev:
										var a2 := Vector2(prev.x, prev.z)
										var b2 := Vector2(tp.x, tp.z)
										var cp := Vector2(c.x, c.z)
										var ab: Vector2 = b2 - a2
										var tt: float = clampf((cp - a2).dot(ab) / maxf(ab.length_squared(), 1e-6), 0.0, 1.0)
										dmin = minf(dmin, cp.distance_to(a2 + ab * tt))
									prev = tp
									have_prev = true
									uu += 6.0
								runtime_min_clear = minf(runtime_min_clear, dmin)
								if dmin < TRACK_CORRIDOR_HALF_W + 6.0:
									runtime_clear_ok = false
									print("  [FAIL-DETAIL] clearance %s in %s corner dist %.1f" % [pid, cid, dmin])
						# Grounding: lowest corner vs terrain height under the prop centre.
						track.eval_frame(u)
						var terr: float = wg._terrain_height_ev(track, side, dz)
						var bottom_rel: float = lo.y - (track.ev_pos.y + terr)
						worst_ground = maxf(worst_ground, bottom_rel)
						best_ground = minf(best_ground, bottom_rel)
						var hgt: float = hi.y - lo.y
						if bottom_rel > 1.0 or bottom_rel < -0.5 * hgt - 2.0:
							grounded_ok = false
							if grounded_prints < 8:
								grounded_prints += 1
								print("  [FAIL-DETAIL] grounding %s in %s bottom_rel=%.2f height=%.2f dz=%.1f" % [pid, cid, bottom_rel, hgt, dz])
	print("  [INFO] runtime LLScenes placements sampled: %d; min footprint-corner distance to track centreline: %.1f m; bottom vs terrain range [%.2f, %.2f] m" % [visible_instances, runtime_min_clear, best_ground, worst_ground])
	_check(visible_instances > 0, "LLScenes props are placed while driving the route")
	_check(finite_ok, "all LLScenes instance transforms are finite")
	_check(runtime_clear_ok, "every LLScenes footprint corner stays >= %.0f m from the track centreline (min %.1f m)" % [TRACK_CORRIDOR_HALF_W + 6.0, runtime_min_clear])
	_check(grounded_ok, "LLScenes props sit grounded on the terrain (no floating)")
	_check(special_visible == 0, "no LLScenes props visible inside Spiral Descent / Avalanche Tunnel (found %d)" % special_visible)

	print("")
	print("LLScenes props: %d passed, %d failed" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)


var grounded_prints: int = 0
var _mesh_checked: Dictionary = {}
func _check_parts_meshes(parts: Array, pid: String) -> void:
	if _mesh_checked.has(pid):
		return
	_mesh_checked[pid] = true
	var ok: bool = parts.size() > 0
	for part in parts:
		var mm: MultiMesh = part["mm"]
		if mm.mesh == null or mm.mesh.get_surface_count() == 0:
			ok = false
	_check(ok, "%s MultiMesh parts carry valid meshes (%d parts)" % [pid, parts.size()])
