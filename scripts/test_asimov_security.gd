extends SceneTree

# Headless verification: Asimov-1 as the Security role model.

var _passed: int = 0
var _failed: int = 0
var _suite: String = ""

const LIMBS: Array[String] = ["Pelvis", "Spine", "Head", "ArmL", "ArmR", "LegL", "LegR"]
const ASIMOV := "res://models/characters/asimov_1_security.glb"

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

var _ran: bool = false

func _process(_delta: float) -> bool:
	if _ran:
		return false
	_ran = true
	_run_all()
	return false

func _inst(path: String) -> Node3D:
	var packed: PackedScene = load(path) as PackedScene
	return packed.instantiate() as Node3D

# World-space AABB of all meshes, relative to `base`'s local space.
func _aabb_in(base: Node3D, n: Node, acc: Array) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if mi.mesh != null:
			var inv: Transform3D = base.global_transform.affine_inverse() if base.is_inside_tree() else Transform3D.IDENTITY
			var xf: Transform3D = inv * mi.global_transform
			var a: AABB = xf * mi.mesh.get_aabb()
			if acc.is_empty():
				acc.append(a)
			else:
				acc[0] = (acc[0] as AABB).merge(a)
	for ch in n.get_children():
		_aabb_in(base, ch, acc)

func _find(root: Node, name: String) -> Node3D:
	if root.name == name and root is Node3D:
		return root as Node3D
	for ch in root.get_children():
		var f := _find(ch, name)
		if f != null:
			return f
	return null

func _model_root_name(model_parent: Node) -> String:
	if model_parent.get_child_count() == 0:
		return ""
	var m: Node = model_parent.get_child(0)
	var path: String = m.scene_file_path
	if path == "":
		return String(m.name)
	return path.get_file().get_basename()

func _run_all() -> void:
	_begin("Asimov-1 GLB geometry")
	_check(ResourceLoader.exists(ASIMOV), "asimov_1_security.glb is imported and loadable")
	var holder := Node3D.new()
	root.add_child(holder)
	var asimov := _inst(ASIMOV)
	holder.add_child(asimov)
	var commander := _inst("res://models/characters/commander.glb")
	holder.add_child(commander)
	var guard := _inst("res://models/characters/guard_1.glb")
	holder.add_child(guard)

	var aa: Array = []
	_aabb_in(holder, asimov, aa)
	var ab: AABB = aa[0]
	var ca: Array = []
	_aabb_in(holder, commander, ca)
	var cb: AABB = ca[0]
	var ga: Array = []
	_aabb_in(holder, guard, ga)
	var gb: AABB = ga[0]
	var ah: float = ab.position.y + ab.size.y
	var ch: float = cb.position.y + cb.size.y
	print("  [INFO] Asimov AABB pos=%s size=%s | Commander height=%.3f min_y=%.3f | guard_1 height=%.3f" % [str(ab.position), str(ab.size), ch, cb.position.y, gb.position.y + gb.size.y])
	_check(ah >= 1.75 and ah <= 1.80, "Asimov-1 height %.3f m within 1.75-1.80 m" % ah)
	_check(absf(ah - ch) < 0.02, "Asimov-1 height matches Commander (%.3f vs %.3f m)" % [ah, ch])
	_check(absf(ab.position.y) < 0.01, "Asimov-1 feet grounded at y=%.4f" % ab.position.y)

	# Facing: the feet/toes protrude forward. Compare the centroid of the foot region
	# (lowest 8% of the height) against the body centre on X, for Asimov and the cast.
	# Toe direction: within the foot region the toe tip reaches further forward of the
	# ankle than the heel reaches backward. Measure against each model's leg pivots.
	var a_toe: Vector2 = _foot_extent_x(asimov, holder, ab)
	var c_toe: Vector2 = _foot_extent_x(commander, holder, cb)
	var g_toe: Vector2 = _foot_extent_x(guard, holder, gb)
	var a_ankle: float = ((limbs_x(asimov, "LegL") + limbs_x(asimov, "LegR")) * 0.5)
	var c_ankle: float = ((limbs_x(commander, "LegL") + limbs_x(commander, "LegR")) * 0.5)
	var g_ankle: float = ((limbs_x(guard, "LegL") + limbs_x(guard, "LegR")) * 0.5)
	print("  [INFO] foot region x range vs ankle x: Asimov [%.3f, %.3f] ankle %.3f | Commander [%.3f, %.3f] ankle %.3f | guard_1 [%.3f, %.3f] ankle %.3f" % [a_toe.x, a_toe.y, a_ankle, c_toe.x, c_toe.y, c_ankle, g_toe.x, g_toe.y, g_ankle])
	_check((a_toe.y - a_ankle) > (a_ankle - a_toe.x) and (c_toe.y - c_ankle) > (c_ankle - c_toe.x) and (g_toe.y - g_ankle) > (g_ankle - g_toe.x), "Asimov-1 toes point +X, same facing as commander.glb and guard_1.glb")
	_check(ab.size.z > ab.size.x, "Asimov-1 shoulders span Z like the cast (not rotated sideways)")

	_begin("NpcManager limb pivots and walk animation")
	var nm := NpcManager.new()
	root.add_child(nm)
	var limbs: Dictionary = {}
	nm._find_limbs(asimov, limbs)
	var missing: Array[String] = []
	for l in LIMBS:
		if not limbs.has(l):
			missing.append(l)
	_check(missing.is_empty(), "NpcManager finds all 7 limb pivots on Asimov-1 (missing: %s)" % str(missing))

	# Pivots must sit at their joints, not collapsed to the origin.
	var piv_ok: bool = true
	for l in LIMBS:
		if limbs.has(l):
			var p: Vector3 = (limbs[l] as Node3D).global_position - holder.global_position
			print("  [INFO] pivot %s at %s" % [l, str(p)])
			if p.length() < 0.05:
				piv_ok = false
	var leg_l: Vector3 = (limbs["LegL"] as Node3D).global_position
	var leg_r: Vector3 = (limbs["LegR"] as Node3D).global_position
	var arm_l: Vector3 = (limbs["ArmL"] as Node3D).global_position
	var arm_r: Vector3 = (limbs["ArmR"] as Node3D).global_position
	_check(piv_ok and leg_l.z < leg_r.z and arm_l.z < arm_r.z, "Limb pivots are at the joints; LegL/ArmL on -Z, LegR/ArmR on +Z like the cast")

	# Walk step: legs and arms must swing, and the swung limb geometry must stay attached.
	var leg_mesh_before: Transform3D = _first_mesh_under(limbs["LegL"]).global_transform
	var rest: Dictionary = {}
	for l in LIMBS:
		rest[l] = (limbs[l] as Node3D).rotation
	var moved: bool = true
	for i in range(12):
		var ph: float = float(i) * 0.6
		nm._animate_limbs(limbs, 0.34, ph)
		var swing: float = sin(ph) * 0.34
		if absf((limbs["LegL"] as Node3D).rotation.z - swing) > 0.001 or absf((limbs["LegR"] as Node3D).rotation.z + swing) > 0.001:
			moved = false
		if absf((limbs["ArmL"] as Node3D).rotation.z + swing * 0.72) > 0.001:
			moved = false
	_check(moved, "Walk cycle drives Asimov-1 LegL/LegR/ArmL/ArmR rotations exactly like the cast")
	nm._animate_limbs(limbs, 0.34, PI * 0.5)
	var leg_mesh_after: Transform3D = _first_mesh_under(limbs["LegL"]).global_transform
	var foot_shift: float = leg_mesh_before.origin.distance_to(leg_mesh_after.origin)
	var pelvis: Node3D = limbs["Pelvis"]
	print("  [INFO] LegL mesh origin shift at full swing %.4f m; pelvis y %.3f" % [foot_shift, pelvis.position.y])
	_check(leg_mesh_before.basis.is_equal_approx(leg_mesh_after.basis) == false, "Leg mesh rotates with the LegL pivot during the walk")
	# A leg swinging about its hip moves the foot; mesh origin is at the hip pivot for these parts, so check a far vertex instead.
	var foot_delta: float = _far_point_shift(limbs["LegL"], leg_mesh_before, leg_mesh_after)
	print("  [INFO] lowest LegL vertex displacement at full swing %.3f m" % foot_delta)
	_check(foot_delta > 0.05 and foot_delta < 0.6, "Leg swings about the hip joint (foot moves %.3f m, stays attached)" % foot_delta)
	var aa2: Array = []
	_aabb_in(holder, asimov, aa2)
	var ab2: AABB = aa2[0]
	_check(ab2.position.y > -0.25 and ab2.position.y + ab2.size.y < 2.0, "Asimov-1 stays upright and near the floor mid-stride (min y %.3f)" % ab2.position.y)
	for l in LIMBS:
		(limbs[l] as Node3D).rotation = rest[l]

	_begin("Security role mapping in the live game")
	var scene: PackedScene = load("res://main.tscn") as PackedScene
	var game: Node = scene.instantiate()
	root.add_child(game)
	await process_frame
	await process_frame
	var mgr: NpcManager = _find_mgr(game)
	_check(mgr != null, "NpcManager present in main scene")
	if mgr != null:
		var sec_named: Array[String] = []
		var other_named_bad: Array[String] = []
		var named_count: int = 0
		for nid in mgr._npc_nodes.keys():
			named_count += 1
			var r: Node3D = mgr._npc_nodes[nid]["root"]
			var mname: String = _model_root_name(r)
			var is_asimov: bool = mname == "asimov_1_security"
			if String(nid) == "dara":
				if is_asimov:
					sec_named.append(String(nid))
			else:
				if is_asimov or mname != String(nid):
					other_named_bad.append("%s=%s" % [nid, mname])
		_check(named_count == GameData.NPC_DEFS.size(), "All %d named cast NPCs spawned" % named_count)
		_check(sec_named == ["dara"], "Dara Okonkwo (Captain of Security) uses Asimov-1")
		_check(other_named_bad.is_empty(), "All other named cast keep their own CharacterRig models (%s)" % str(other_named_bad))
		var hero_name: String = _model_root_name(mgr._hero_node)
		_check(hero_name == "commander", "Commander keeps commander.glb (%s)" % hero_name)

		# Crowd: rebuild mapping from CAR_CROWD order, same iteration order as _build_crowd.
		var idx: int = 0
		var guard_total: int = 0
		var guard_asimov: int = 0
		var nonsec_total: int = 0
		var nonsec_bad: Array[String] = []
		var prisoners_ok: int = 0
		var limb_bad: Array[String] = []
		for cid in GameData.CARRIAGE_ORDER:
			var specs: Array = GameData.CAR_CROWD.get(cid, [])
			for sp in specs:
				var item: Dictionary = mgr._crowd_items[idx]
				idx += 1
				var sid: String = String(sp["sprite"])
				var mname: String = _model_root_name(item["root"])
				var is_asimov: bool = mname == "asimov_1_security"
				if sid in ["guard_1", "guard_2"]:
					guard_total += 1
					if is_asimov:
						guard_asimov += 1
					var lb: Dictionary = item["limbs"]
					for l in LIMBS:
						if not lb.has(l):
							limb_bad.append("%s missing %s" % [sid, l])
				else:
					nonsec_total += 1
					if is_asimov:
						nonsec_bad.append(sid)
					if sid.begins_with("prisoner_") and mname == sid:
						prisoners_ok += 1
		_check(idx == mgr._crowd_items.size(), "Crowd item count matches CAR_CROWD (%d)" % idx)
		_check(guard_total == 3 and guard_asimov == 3, "All %d Security guards (guard_1 x2, guard_2 x1) use Asimov-1 (%d)" % [guard_total, guard_asimov])
		_check(limb_bad.is_empty(), "Every Security guard instance has all 7 limb pivots (%s)" % str(limb_bad))
		_check(nonsec_bad.is_empty(), "None of the %d non-Security crowd members use Asimov-1 (%s)" % [nonsec_total, str(nonsec_bad)])
		_check(prisoners_ok == 4, "Security carriage prisoners keep their own models (%d/4)" % prisoners_ok)
		var dl: Dictionary = mgr._npc_nodes["dara"]["limbs"]
		var dmiss: Array[String] = []
		for l in LIMBS:
			if not dl.has(l):
				dmiss.append(l)
		_check(dmiss.is_empty(), "Dara's Asimov-1 instance has all 7 limb pivots")

		# Let the game run a few frames so NPC updates animate the robots.
		for f in range(10):
			await process_frame
		var droot: Node3D = mgr._npc_nodes["dara"]["root"]
		var dacc: Array = []
		_aabb_in(droot, droot, dacc)
		var dbb: AABB = dacc[0]
		print("  [INFO] Dara in-game AABB pos=%s size=%s" % [str(dbb.position), str(dbb.size)])
		_check(dbb.position.y > -0.1 and dbb.size.y > 1.5 and dbb.size.y < 1.85, "Dara's Asimov-1 stands on the deck at human height in game")

	print("=== SUMMARY: %d passed, %d failed ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)

func limbs_x(model: Node3D, limb: String) -> float:
	var n := _find(model, limb)
	return n.global_position.x - model.global_position.x + model.position.x

func _foot_extent_x(model: Node3D, base: Node3D, box: AABB) -> Vector2:
	var limit: float = box.position.y + box.size.y * 0.06
	var lo: float = INF
	var hi: float = -INF
	var stack: Array = [model]
	var inv: Transform3D = base.global_transform.affine_inverse()
	while not stack.is_empty():
		var c: Node = stack.pop_back()
		if c is MeshInstance3D and (c as MeshInstance3D).mesh != null:
			var mi := c as MeshInstance3D
			var xf: Transform3D = inv * mi.global_transform
			for si in range(mi.mesh.get_surface_count()):
				var verts: PackedVector3Array = mi.mesh.surface_get_arrays(si)[Mesh.ARRAY_VERTEX]
				for v in verts:
					var w: Vector3 = xf * v
					if w.y <= limit:
						lo = minf(lo, w.x)
						hi = maxf(hi, w.x)
		for ch in c.get_children():
			stack.append(ch)
	return Vector2(lo, hi)

func _first_mesh_under(n: Node) -> MeshInstance3D:
	if n is MeshInstance3D:
		return n as MeshInstance3D
	for ch in n.get_children():
		var m := _first_mesh_under(ch)
		if m != null:
			return m
	return null

func _far_point_shift(leg: Node3D, before: Transform3D, after: Transform3D) -> float:
	var m := _first_mesh_under(leg)
	# find the mesh whose vertices reach lowest (the foot)
	var best: MeshInstance3D = null
	var best_y: float = INF
	var stack: Array = [leg]
	while not stack.is_empty():
		var c: Node = stack.pop_back()
		if c is MeshInstance3D and (c as MeshInstance3D).mesh != null:
			var mi := c as MeshInstance3D
			var a: AABB = mi.global_transform * mi.mesh.get_aabb()
			if a.position.y < best_y:
				best_y = a.position.y
				best = mi
		for ch in c.get_children():
			stack.append(ch)
	m = best
	var arr: Array = m.mesh.surface_get_arrays(0)
	var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
	var low := Vector3.ZERO
	var ly: float = INF
	for v in verts:
		var w: Vector3 = m.global_transform * v
		if w.y < ly:
			ly = w.y
			low = v
	# transform that same local vertex by before/after of this mesh
	var pb: Vector3 = before * low if m == _first_mesh_under(leg) else (m.global_transform * low)
	# compute using stored transforms of this mesh: reconstruct from current global (after) and delta
	var p_after: Vector3 = m.global_transform * low
	var p_before: Vector3 = before * ( (_first_mesh_under(leg).global_transform.affine_inverse()) * m.global_transform ) * low
	return p_before.distance_to(p_after)

func _find_mgr(n: Node) -> NpcManager:
	if n is NpcManager:
		return n as NpcManager
	for ch in n.get_children():
		var f := _find_mgr(ch)
		if f != null:
			return f
	return null
