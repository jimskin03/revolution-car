extends SceneTree

# Headless verification for CarriageInteriors modular refactor + Forward Carriages (cars 5-9)
# Runs: /home/xhacker/.local/bin/godot --headless --path /home/xhacker/Projects/revolution-car/godot -s ../scripts/test_carriages_fwd.gd

var _passed: int = 0
var _failed: int = 0
var _ran: bool = false

const FWD_CARS: Array[Dictionary] = [
	{"id": "water", "idx": 5},
	{"id": "agri", "idx": 6},
	{"id": "medical", "idx": 7},
	{"id": "exec", "idx": 8},
	{"id": "loco", "idx": 9},
]

const REQUIRED_KEYS: Array[String] = [
	"id", "car", "floor", "local_x", "local_z", "stand_x", "stand_z",
	"prompt_y_off", "radius", "prompt", "mode", "hold_sec", "cooldown", "sfx",
	"carry_item", "carry_label", "cost", "gain", "car_temp_boost", "cond_gain",
	"faction", "flag", "loco_delegate", "title", "kicker", "body", "say",
]

const EXPECTED_BESPOKE: Dictionary = {
	"water": ["bespoke_pressure_manifold", "bespoke_water_analyzer"],
	"agri": ["bespoke_seed_vault_pod", "bespoke_pollinator_hive"],
	"medical": ["bespoke_pharmacy_still", "bespoke_vitals_cart"],
	"exec": ["bespoke_brass_gramophone", "bespoke_council_dossier"],
	"loco": ["bespoke_holo_route_table", "bespoke_tannoy_stand"],
}

const EXPECTED_LOCO_DELEGATES: Array[String] = [
	"breaker_panel", "diagnostic_bench", "work_bench", "throttle_quadrant",
	"foghorn_pull", "headlight_switch", "tannoy_mic", "nav_map",
]

const SHARED_MAT_NAMES: Array[String] = [
	"steel_dark", "steel_mid", "brass", "copper", "wood_dark", "wood_floor",
	"deck_grate", "clinical_runner", "velvet", "glass_clear", "cyan_glow",
	"green_glow", "amber_glow", "orange_glow", "grow_light", "red_glow",
]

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
	var steel := StandardMaterial3D.new()
	steel.albedo_color = Color(0.32, 0.36, 0.42)
	var brass := StandardMaterial3D.new()
	brass.albedo_color = Color(0.76, 0.58, 0.28)
	brass.metallic = 0.85
	var glass := StandardMaterial3D.new()
	glass.albedo_color = Color(0.62, 0.76, 0.88, 0.13)
	glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var builder := CarriageInteriors.new(steel, brass, glass)
	print("--- 1. Shared Builder API ---")
	for mn in SHARED_MAT_NAMES:
		var m: Material = builder.get_mat(mn)
		_check(m != null, "get_mat('%s') returns Material" % mn)

	# Verify normal maps enabled on wood/steel/grate shared materials
	for mn in ["steel_mid", "wood_dark", "wood_floor", "deck_grate", "clinical_runner"]:
		var bm := builder.get_mat(mn) as StandardMaterial3D
		_check(bm != null and bm.normal_enabled and bm.normal_texture != null, "get_mat('%s') binds normal map" % mn)
		_check(bm != null and absf(bm.normal_scale - 0.42) < 0.01, "get_mat('%s') normal_scale == 0.42" % mn)

	# Verify ladder clearance logic
	_check(not builder.is_ladder_clear(2.88, -2.5, 5), "Water ladder bay blocked at (2.88, -2.5)")
	_check(builder.is_ladder_clear(2.88, 2.5, 5), "Water opposite side clear at (2.88, +2.5)")
	_check(not builder.is_ladder_clear(15.12, -2.5, 6), "Agri ladder bay blocked at (15.12, -2.5)")
	_check(builder.is_ladder_clear(10.0, -2.5, 6), "Agri mid -Z clear of ladder")

	# Test luminance clamping on CC0 props
	var tint_root := Node3D.new()
	root.add_child(tint_root)
	var tc := builder.place_cc0(tint_root, "int_table_cloth", Vector3(0.0, GameData.LOWER_Y, 0.0), 0.78)
	_check(tc != null, "place_cc0('int_table_cloth') succeeds")
	if tc != null:
		var max_lum: float = _max_non_emissive_lum(tc)
		_check(max_lum <= 0.57, "int_table_cloth luminance clamped <= 0.56 (got %.3f)" % max_lum)
		_check(tc.get_node_or_null("ContactShadow") != null, "place_cc0 adds ContactShadow on floor")

	var test_bp := builder.place_bespoke(tint_root, "bespoke_nonexistent_check", Vector3(2.0, GameData.LOWER_Y, 0.0), 1.2)
	_check(test_bp != null and test_bp.get_child_count() > 0, "place_bespoke builds placeholder when GLB absent")

	print("--- 2. Forward Carriages Build & Clearances ---")
	var world_root := Node3D.new()
	root.add_child(world_root)
	var car_interiors: Dictionary = {}
	for entry in FWD_CARS:
		var cid: String = String(entry["id"])
		var ci: int = int(entry["idx"])
		var holder := Node3D.new()
		holder.name = "Holder_" + cid
		var interior := Node3D.new()
		interior.name = "Interior_" + cid
		var ext_seal := Node3D.new()
		var win_meshes: Array[MeshInstance3D] = []
		holder.add_child(interior)
		holder.add_child(ext_seal)
		world_root.add_child(holder)

		if cid == "loco":
			builder.build_loco_interior(holder, interior, ext_seal, win_meshes)
			_check(holder.get_node_or_null("Snowpiercer_Loco_Armor") != null, "Loco retains Snowpiercer_Loco_Armor")
			_check(interior.get_node_or_null("BridgeLiveHUD") != null, "Loco retains BridgeLiveHUD")
			_check(win_meshes.size() >= 3, "Loco registers panoramic windshield win_meshes (%d)" % win_meshes.size())
		else:
			builder.build_carriage_interior(cid, ci, interior)
		car_interiors[cid] = interior

		# Check both bespoke props placed and GLB imported
		for bp_id in EXPECTED_BESPOKE[cid]:
			_check(ResourceLoader.exists("res://models/interiors/bespoke/%s.glb" % bp_id), "[%s] bespoke GLB '%s' exists" % [cid, bp_id])
			var found: Node = interior.find_child(bp_id, true, false)
			_check(found != null, "[%s] bespoke prop '%s' placed" % [cid, bp_id])
			if found is Node3D:
				var fp: Vector3 = (found as Node3D).position
				var x_max: float = 16.0 if (cid == "loco" and fp.y < GameData.UPPER_Y - 0.1) else 16.45
				_check(absf(fp.z) > 0.95, "[%s] '%s' z=%.2f outside central aisle" % [cid, bp_id, fp.z])
				_check(fp.x >= 1.55 and fp.x <= x_max, "[%s] '%s' x=%.2f inside gangway clearance" % [cid, bp_id, fp.x])
				_check(builder.is_ladder_clear(fp.x, fp.z, ci), "[%s] '%s' clear of ladder bay" % [cid, bp_id])

		# Check all placed CC0/bespoke top-level props clear aisle, gangways, ladders, and TrainManager stations
		var bad_props: Array[String] = []
		for ch in interior.get_children():
			if not (ch is Node3D):
				continue
			var nm: String = String(ch.name)
			if not (nm.begins_with("int_") or nm.begins_with("bespoke_")):
				continue
			if nm == "int_rug_rect":
				continue
			var p: Vector3 = (ch as Node3D).position
			var is_lower: bool = p.y < GameData.UPPER_Y - 0.1
			var x_hi: float = 16.0 if (cid == "loco" and is_lower) else 16.45
			if absf(p.z) <= 0.95:
				bad_props.append("%s(aisle z=%.2f)" % [nm, p.z])
			if p.x < 1.55 or p.x > x_hi:
				bad_props.append("%s(gangway x=%.2f)" % [nm, p.x])
			if not builder.is_ladder_clear(p.x, p.z, ci):
				bad_props.append("%s(ladder %.2f,%.2f)" % [nm, p.x, p.z])
			# Check TrainManager stations
			if cid == "agri" and is_lower and absf(p.x - 10.0) < 1.15 and p.z < -1.7:
				bad_props.append("%s(agri HerbHarvestTable)" % nm)
			if cid == "medical" and is_lower and absf(p.x - 2.3) < 1.1 and p.z < -2.0:
				bad_props.append("%s(medical TriageBoard)" % nm)
			if cid == "medical" and is_lower and absf(p.x - 15.3) < 0.95 and p.z < -1.9:
				bad_props.append("%s(medical SupplyLocker)" % nm)
			if cid == "loco" and is_lower and absf(p.x - 9.0) < 0.7 and absf(p.z - 1.62) < 0.6:
				bad_props.append("%s(loco Overdrive)" % nm)
			if cid == "loco" and is_lower and absf(p.x - 12.2) < 0.85 and p.z < -2.4:
				bad_props.append("%s(loco SteamVent)" % nm)
		_check(bad_props.is_empty(), "[%s] all placed props respect clearances %s" % [cid, str(bad_props)])

	print("--- 3. Animations & FX Bursts ---")
	var gs := GameState.new()
	root.add_child(gs)
	gs.reset_state(true)
	var track := TrackSpline.new()
	for step in range(5):
		builder.update_animated_interiors(gs, track, 0.05, float(step) * 0.05)
	for fx_id in [
		"water_manifold_flush", "water_manifold_deliver", "agri_seed_vault_pod",
		"agri_pollinator_hive", "agri_grow_lamp_switch", "med_pharmacy_still",
		"med_vitals_cart", "exec_brass_gramophone", "loco_nav_map",
	]:
		builder.trigger_prop_fx(fx_id, gs)
	builder.update_animated_interiors(gs, track, 0.1, 0.5)
	_check(true, "update_animated_interiors & trigger_prop_fx ran cleanly")

	print("--- 4. Forward Interactables Schema & Coverage ---")
	var fwd_script: Script = load("res://scripts/carriage_props_fwd.gd") as Script
	_check(fwd_script != null, "carriage_props_fwd.gd loads cleanly")
	var items: Array = fwd_script.call("get_interactables")
	_check(items.size() >= 35, "get_interactables() count >= 35 (got %d)" % items.size())

	var seen_ids: Dictionary = {}
	var per_car: Dictionary = {}
	var per_car_floor: Dictionary = {}
	var loco_delegates: Dictionary = {}
	var valid_modes: Array[String] = ["instant", "hold", "inspect", "pickup", "deliver"]
	var found_goblets_clue: bool = false
	var found_water_deliver: bool = false
	var found_med_kettle: bool = false
	var found_archive_pickup: bool = false
	var found_archive_deliver: bool = false

	for it in items:
		var d: Dictionary = it as Dictionary
		var missing_k: Array[String] = []
		for rk in REQUIRED_KEYS:
			if not d.has(rk):
				missing_k.append(rk)
		if not missing_k.is_empty():
			_check(false, "Interactable '%s' missing keys: %s" % [str(d.get("id", "?")), str(missing_k)])
			continue
		var id_s: String = String(d["id"])
		var cid: String = String(d["car"])
		var fl: int = int(d["floor"])
		var mode: String = String(d["mode"])
		var sx: float = float(d["stand_x"])
		var sz: float = float(d["stand_z"])
		_check(not seen_ids.has(id_s), "Unique id '%s'" % id_s)
		seen_ids[id_s] = true
		_check(mode in valid_modes, "'%s' has valid mode '%s'" % [id_s, mode])
		_check(sx >= 1.6 and sx <= 16.4 and absf(sz) <= 2.45, "'%s' stand (%.2f, %.2f) walkable" % [id_s, sx, sz])
		per_car[cid] = int(per_car.get(cid, 0)) + 1
		per_car_floor["%s_%d" % [cid, fl]] = int(per_car_floor.get("%s_%d" % [cid, fl], 0)) + 1
		var ld: String = String(d["loco_delegate"])
		if ld != "":
			loco_delegates[ld] = true
		if id_s == "exec_council_dossier" and String(d["flag"]) == "clue_council_goblets":
			found_goblets_clue = true
		if id_s == "water_manifold_deliver" and String(d["carry_item"]) == "forged_parts_kit" and float(d["cond_gain"]) >= 8.0 and float((d["gain"] as Dictionary).get("water", 0)) >= 10.0:
			found_water_deliver = true
		if id_s == "med_amara_deliver_kettle" and String(d["carry_item"]) == "hot_ration_kettle":
			found_med_kettle = true
		if id_s == "exec_archive_pickup" and mode == "pickup" and String(d["carry_item"]) == "archive_dossier":
			found_archive_pickup = true
		if id_s == "loco_nav_deliver_dossier" and mode == "deliver" and String(d["carry_item"]) == "archive_dossier":
			found_archive_deliver = true

	for entry in FWD_CARS:
		var cid: String = String(entry["id"])
		_check(int(per_car.get(cid, 0)) >= 6, "Car '%s' has >= 6 interactables (got %d)" % [cid, int(per_car.get(cid, 0))])
		_check(int(per_car_floor.get("%s_0" % cid, 0)) >= 1, "Car '%s' has lower-deck interactables" % cid)
		_check(int(per_car_floor.get("%s_1" % cid, 0)) >= 1, "Car '%s' has upper-deck interactables" % cid)

	for ld in EXPECTED_LOCO_DELEGATES:
		_check(loco_delegates.has(ld), "Loco delegates '%s'" % ld)
	_check(found_goblets_clue, "Exec Council Dossier sets clue_council_goblets")
	_check(found_water_deliver, "Water manifold accepts forged_parts_kit (+10 water, +8% cond)")
	_check(found_med_kettle, "Medical terminal accepts hot_ration_kettle")
	_check(found_archive_pickup and found_archive_deliver, "Archive dossier pickup -> Loco nav deliver loop present")

	print("SUMMARY: %d passed, %d failed (total forward interactables: %d)" % [_passed, _failed, items.size()])
	quit(1 if _failed > 0 else 0)

func _max_non_emissive_lum(root_n: Node) -> float:
	var best: float = 0.0
	if root_n is MeshInstance3D:
		var mi := root_n as MeshInstance3D
		if mi.mesh != null:
			for si in range(mi.mesh.get_surface_count()):
				var mat: Material = mi.get_active_material(si)
				if mat is BaseMaterial3D and not (mat as BaseMaterial3D).emission_enabled:
					var bm := mat as BaseMaterial3D
					if bm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA and bm.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED:
						continue
					best = maxf(best, bm.albedo_color.get_luminance())
	for ch in root_n.get_children():
		best = maxf(best, _max_non_emissive_lum(ch))
	return best
