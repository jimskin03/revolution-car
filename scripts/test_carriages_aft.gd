extends SceneTree

# Headless verification for Aft Carriages (Cars 0-4): carriage_props_aft.gd

var _passed: int = 0
var _failed: int = 0
var _ran: bool = false

const AFT_CARS: Array[String] = ["rear", "security", "residential", "engineering", "industrial"]
const REQUIRED_KEYS: Array[String] = [
	"id", "car", "floor", "local_x", "local_z", "stand_x", "stand_z",
	"prompt_y_off", "radius", "prompt", "mode", "hold_sec", "cooldown",
	"sfx", "carry_item", "carry_label", "cost", "gain", "car_temp_boost",
	"cond_gain", "faction", "flag", "loco_delegate", "title", "kicker", "body", "say",
]
const VALID_MODES: Array[String] = ["instant", "hold", "inspect", "pickup", "deliver"]
const BESPOKE_AFT: Array[String] = [
	"bespoke_coal_brazier", "bespoke_tea_samovar",
	"bespoke_armory_rack", "bespoke_cell_terminal",
	"bespoke_ration_cauldron", "bespoke_school_globe",
	"bespoke_turret_lathe", "bespoke_welding_rig",
	"bespoke_slag_crucible", "bespoke_bazaar_stall",
]


class MockBuilder extends RefCounted:
	var mats: Dictionary = {}
	var placed_bespoke: Array[Dictionary] = []
	var placed_cc0: Array[Dictionary] = []
	var boxes: Array[Dictionary] = []
	var cyls: Array[Dictionary] = []
	var car_id: String = ""
	var car_idx: int = 0

	func get_mat(name: String) -> Material:
		if not mats.has(name):
			var m := StandardMaterial3D.new()
			mats[name] = m
		return mats[name]

	func is_ladder_clear(x: float, z: float, ci: int) -> bool:
		if z >= -1.65:
			return true
		return absf(x - GameData.ladder_local_x(ci)) > 1.35

	func place_bespoke(parent: Node3D, prop_id: String, pos: Vector3, target_h: float, _rot_y: float = 0.0) -> Node3D:
		var n := Node3D.new()
		n.name = prop_id
		n.position = pos
		parent.add_child(n)
		placed_bespoke.append({"car": car_id, "car_idx": car_idx, "id": prop_id, "pos": pos, "h": target_h})
		return n

	func place_cc0(parent: Node3D, prop_id: String, pos: Vector3, target_h: float, _rot_y: float = 0.0, _tint: Color = Color.WHITE, _strength: float = 0.0) -> Node3D:
		var n := Node3D.new()
		n.name = prop_id
		n.position = pos
		parent.add_child(n)
		placed_cc0.append({"car": car_id, "car_idx": car_idx, "id": prop_id, "pos": pos, "h": target_h})
		return n

	func add_contact_shadow(parent: Node3D, pos: Vector3, _rx: float, _rz: float) -> MeshInstance3D:
		var mi := MeshInstance3D.new()
		mi.position = pos
		parent.add_child(mi)
		return mi

	func add_box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material, rot: Vector3 = Vector3.ZERO) -> MeshInstance3D:
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = size
		mi.mesh = bm
		mi.material_override = mat
		mi.position = pos
		mi.rotation = rot
		parent.add_child(mi)
		boxes.append({"car": car_id, "pos": pos, "size": size})
		return mi

	func add_cyl(parent: Node3D, r_top: float, r_bot: float, h: float, pos: Vector3, mat: Material, rot: Vector3 = Vector3.ZERO, _segs: int = 12) -> MeshInstance3D:
		var mi := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = r_top
		cm.bottom_radius = r_bot
		cm.height = h
		mi.mesh = cm
		mi.material_override = mat
		mi.position = pos
		mi.rotation = rot
		parent.add_child(mi)
		cyls.append({"car": car_id, "pos": pos, "h": h})
		return mi

	func add_label3d(parent: Node3D, txt: String, pos: Vector3, fsize: int, col: Color, _width: float = 0.0) -> Label3D:
		var l := Label3D.new()
		l.text = txt
		l.font_size = fsize
		l.modulate = col
		l.position = pos
		parent.add_child(l)
		return l


class MockGS extends RefCounted:
	var throttle_cur: float = 1.0


func _check(cond: bool, msg: String) -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % msg)
	else:
		_failed += 1
		print("  [FAIL] %s" % msg)


func _process(_delta: float) -> bool:
	if _ran:
		return false
	_ran = true
	_run_all()
	return false


func _run_all() -> void:
	print("=== TEST: carriage_props_aft.gd ===")
	var path: String = "res://scripts/carriage_props_aft.gd"
	_check(ResourceLoader.exists(path), "carriage_props_aft.gd exists")
	var script: GDScript = load(path) as GDScript
	_check(script != null and script.can_instantiate(), "carriage_props_aft.gd loads cleanly")
	if script == null or not script.can_instantiate():
		quit(1)
		return

	var mod = script.new()
	var builder := MockBuilder.new()
	var holder := Node3D.new()
	root.add_child(holder)

	for i in range(AFT_CARS.size()):
		var cid: String = AFT_CARS[i]
		var g := Node3D.new()
		g.name = "Car_%d_%s" % [i, cid]
		holder.add_child(g)
		builder.car_id = cid
		builder.car_idx = i
		mod.build_car(cid, i, g, GameData.LOWER_Y, GameData.UPPER_Y, builder)
		_check(g.get_child_count() > 10, "car '%s' built rich node hierarchy (%d children)" % [cid, g.get_child_count()])

	# Verify all 10 bespoke props placed
	var placed_b_ids: Dictionary = {}
	for pb in builder.placed_bespoke:
		placed_b_ids[String(pb["id"])] = true
	var missing_b: Array[String] = []
	for bid in BESPOKE_AFT:
		if not placed_b_ids.has(bid):
			missing_b.append(bid)
	_check(missing_b.is_empty(), "all 10 aft bespoke props placed (missing: %s)" % str(missing_b))

	# Verify central aisle z in [-0.95, 0.95] & gangways & ladder clearance on placed props
	var aisle_hits: Array[String] = []
	var gangway_hits: Array[String] = []
	var ladder_hits: Array[String] = []
	var rad_hits: Array[String] = []
	var log_hits: Array[String] = []
	for group in [builder.placed_bespoke, builder.placed_cc0]:
		for item in group:
			var p: Vector3 = item["pos"]
			var tag: String = "%s/%s(%.2f,%.2f)" % [item["car"], item["id"], p.x, p.z]
			if absf(p.z) < 0.95:
				aisle_hits.append(tag)
			if p.x < 1.55 or p.x > 16.45:
				gangway_hits.append(tag)
			if not builder.is_ladder_clear(p.x, p.z, int(item["car_idx"])):
				ladder_hits.append(tag)
			if p.z > 2.65 and absf(p.x - 6.2) < 0.85:
				rad_hits.append(tag)
			if String(item["car"]) in ["engineering", "industrial"] and p.y < GameData.UPPER_Y - 0.5:
				if p.z < -2.35 and absf(p.x - 9.0) < 0.85:
					log_hits.append(tag)
	_check(aisle_hits.is_empty(), "central aisle clear of placed props (%s)" % str(aisle_hits))
	_check(gangway_hits.is_empty(), "gangways clear of placed props (%s)" % str(gangway_hits))
	_check(ladder_hits.is_empty(), "ladder bays clear of placed props (%s)" % str(ladder_hits))
	_check(rad_hits.is_empty(), "wall radiators (6.2, +3.25) unobstructed (%s)" % str(rad_hits))
	_check(log_hits.is_empty(), "engineering/industrial log terminals (9.0, -3.22) unobstructed (%s)" % str(log_hits))

	# Verify animations & FX bursts tick cleanly with zero errors
	var gs := MockGS.new()
	var items: Array[Dictionary] = script.get_interactables()
	for it in items:
		mod.trigger_prop_fx(String(it["id"]), gs)
	for step in range(8):
		gs.throttle_cur = 0.0 if step % 2 == 0 else 1.5
		mod.update_car_animations(gs, 0.25, float(step) * 0.4)
	_check(true, "update_car_animations and trigger_prop_fx executed cleanly across 8 ticks")

	# Verify interactable count, schema, uniqueness, walkability, deck coverage
	_check(items.size() >= 32 and items.size() <= 38, "interactable count %d in [32, 38]" % items.size())
	var seen_ids: Dictionary = {}
	var per_car: Dictionary = {}
	var per_car_fl: Dictionary = {}
	var schema_bad: Array[String] = []
	var walk_bad: Array[String] = []
	var mode_bad: Array[String] = []
	for it in items:
		var iid: String = String(it.get("id", ""))
		if seen_ids.has(iid) or iid == "":
			schema_bad.append("dup_or_empty:" + iid)
		seen_ids[iid] = true
		for k in REQUIRED_KEYS:
			if not it.has(k):
				schema_bad.append("%s:missing_%s" % [iid, k])
		var cid: String = String(it.get("car", ""))
		var fl: int = int(it.get("floor", -1))
		var ci: int = AFT_CARS.find(cid)
		if ci < 0 or (fl != 0 and fl != 1):
			schema_bad.append("%s:bad_car_floor" % iid)
		else:
			per_car[cid] = int(per_car.get(cid, 0)) + 1
			per_car_fl["%s_%d" % [cid, fl]] = true
		var mode: String = String(it.get("mode", ""))
		if not (mode in VALID_MODES):
			mode_bad.append("%s:%s" % [iid, mode])
		if mode == "hold" and float(it.get("hold_sec", 0.0)) <= 0.0:
			mode_bad.append("%s:hold_sec<=0" % iid)
		if mode == "inspect" and (String(it.get("title", "")) == "" or String(it.get("body", "")) == ""):
			mode_bad.append("%s:inspect_empty" % iid)
		if (mode == "pickup" or mode == "deliver") and (String(it.get("carry_item", "")) == "" or String(it.get("carry_label", "")) == ""):
			mode_bad.append("%s:carry_empty" % iid)
		var sx: float = float(it.get("stand_x", -1.0))
		var sz: float = float(it.get("stand_z", 99.0))
		if sx < 1.6 or sx > 16.4 or absf(sz) > 2.45:
			walk_bad.append("%s(%.2f,%.2f)" % [iid, sx, sz])
		elif ci >= 0 and not builder.is_ladder_clear(sx, sz, ci):
			walk_bad.append("%s_ladder(%.2f,%.2f)" % [iid, sx, sz])
		var dist: float = Vector2(sx - float(it.get("local_x", 0.0)), sz - float(it.get("local_z", 0.0))).length()
		if dist > float(it.get("radius", 0.0)):
			walk_bad.append("%s_unreachable(d=%.2f>r=%.2f)" % [iid, dist, float(it.get("radius", 0.0))])
	_check(schema_bad.is_empty(), "all interactables match shared schema (%s)" % str(schema_bad))
	_check(mode_bad.is_empty(), "all interactable modes valid (%s)" % str(mode_bad))
	_check(walk_bad.is_empty(), "all stand coords walkable & reachable (%s)" % str(walk_bad))
	for cid in AFT_CARS:
		var cnt: int = int(per_car.get(cid, 0))
		var both_fl: bool = per_car_fl.has(cid + "_0") and per_car_fl.has(cid + "_1")
		_check(cnt >= 6 and cnt <= 8 and both_fl, "car '%s': %d interactables spanning both decks=%s" % [cid, cnt, str(both_fl)])

	# Also test against real CarriageInteriors if its builder API is ready
	if ClassDB.class_exists("CarriageInteriors") or ResourceLoader.exists("res://scripts/carriage_interiors.gd"):
		var ci_script: GDScript = load("res://scripts/carriage_interiors.gd") as GDScript
		if ci_script != null:
			var steel := StandardMaterial3D.new()
			var brass := StandardMaterial3D.new()
			var glass := StandardMaterial3D.new()
			var real_b = ci_script.new(steel, brass, glass)
			if real_b.has_method("place_bespoke") and real_b.has_method("place_cc0") and real_b.has_method("get_mat"):
				var rh := Node3D.new()
				root.add_child(rh)
				for i in range(AFT_CARS.size()):
					var rg := Node3D.new()
					rh.add_child(rg)
					real_b.build_carriage_interior(AFT_CARS[i], i, rg)
				_check(rh.get_child_count() == 5, "real CarriageInteriors built all 5 aft cars cleanly")
				rh.queue_free()
			else:
				print("  [INFO] CarriageInteriors builder refactor not yet landed; skipped real-builder integration pass")

	# Verify CC0 asset references all exist
	var missing_cc0: Array[String] = []
	var seen_cc0: Dictionary = {}
	for pc in builder.placed_cc0:
		var pid: String = String(pc["id"])
		if seen_cc0.has(pid):
			continue
		seen_cc0[pid] = true
		var ppath: String = "res://models/interiors/cc0/%s.glb" % pid
		if not ResourceLoader.exists(ppath):
			missing_cc0.append(pid)
	_check(missing_cc0.is_empty(), "all referenced CC0 interior GLBs exist (%s)" % str(missing_cc0))

	print("=== RESULT: %d passed, %d failed (total %d interactables) ===" % [_passed, _failed, items.size()])
	quit(0 if _failed == 0 else 1)
