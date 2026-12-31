extends SceneTree

# Headless verification suite for Train Interior Graphics:
# 1. Procedural PBR textures (wood planks, brushed rivet-steel, clinical diamond-tile, woven deck-grate, window frost)
# 2. Cycles-baked AO preservation on UV2 + triplanar PBR normal maps across all 10 carriages
# 3. 6-light Layer-2 pooled interior OmniLight3D rig + calibrated Commander lantern
# 4. Clean cutaway foreground hiding, polar blue-slate window glazing, and diegetic 3D interactive floor ring
# 5. Character contact-shadow grounding discs (y = 0.018) and <= 0.58 skin/coat luminance clamp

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
		return false
	_ran = true
	_run_all()
	return false


func _normal_has_relief(tex: ImageTexture) -> bool:
	if tex == null:
		return false
	var img: Image = tex.get_image()
	if img == null or img.get_width() < 32:
		return false
	var max_dev: float = 0.0
	for y in range(0, img.get_height(), 4):
		for x in range(0, img.get_width(), 4):
			var c: Color = img.get_pixel(x, y)
			var dev: float = absf(c.r - 0.5) + absf(c.g - 0.5)
			if dev > max_dev:
				max_dev = dev
	return max_dev > 0.06


func _rough_has_detail(tex: ImageTexture) -> bool:
	if tex == null:
		return false
	var img: Image = tex.get_image()
	if img == null:
		return false
	var lo: float = 1.0
	var hi: float = 0.0
	for y in range(0, img.get_height(), 4):
		for x in range(0, img.get_width(), 4):
			var v: float = img.get_pixel(x, y).r
			lo = minf(lo, v)
			hi = maxf(hi, v)
	return (hi - lo) > 0.08


func _find_node_by_type(n: Node, script_cls) -> Node:
	if is_instance_of(n, script_cls):
		return n
	for ch in n.get_children():
		var f := _find_node_by_type(ch, script_cls)
		if f != null:
			return f
	return null


func _run_all() -> void:
	_begin("1. Procedural PBR Textures & Normals")
	var sets := {
		"wood_planks": MeridianProceduralTextures.get_wood_planks_textures(),
		"brushed_steel": MeridianProceduralTextures.get_brushed_steel_textures(),
		"clinical_tile": MeridianProceduralTextures.get_clinical_tile_textures(),
		"deck_grate": MeridianProceduralTextures.get_deck_grate_textures(),
		"concrete": MeridianProceduralTextures.get_concrete_textures(),
	}
	for k in sets.keys():
		var d: Dictionary = sets[k]
		var has_all: bool = d.has("albedo") and d.has("normal") and d.has("rough") and d["albedo"] != null and d["normal"] != null and d["rough"] != null
		_check(has_all, "%s provides non-null albedo, normal, and rough textures" % k)
		if has_all:
			_check(_normal_has_relief(d["normal"] as ImageTexture), "%s normal map has crisp non-flat relief gradients" % k)
			_check(_rough_has_detail(d["rough"] as ImageTexture), "%s roughness map has micro-surface contrast" % k)
	var wf_tex: ImageTexture = MeridianProceduralTextures.get_window_frost_texture()
	_check(wf_tex != null and wf_tex.get_width() == 64, "Window frost rim texture generated (64x64)")
	if wf_tex != null:
		var wf_img: Image = wf_tex.get_image()
		var center_a: float = wf_img.get_pixel(32, 32).a
		var rim_a: float = wf_img.get_pixel(1, 32).a
		_check(rim_a > center_a, "Window frost rim alpha (%.2f) exceeds clear center alpha (%.2f)" % [rim_a, center_a])

	# Instantiate interior systems directly (isolated from sibling main_controller edits)
	var scene_root := Node3D.new()
	root.add_child(scene_root)
	var gs := GameState.new()
	scene_root.add_child(gs)
	var train := TrainManager.new()
	scene_root.add_child(train)
	var npcs := NpcManager.new()
	scene_root.add_child(npcs)
	var track := TrackSpline.new()
	await process_frame
	await process_frame
	_check(train != null and npcs != null and gs != null and track != null, "Instantiated TrainManager, NpcManager, GameState, and TrackSpline cleanly")

	_begin("2. Cycles Baked AO Preservation & PBR Normals across All 10 Carriages")
	_check(train.rigs.size() == 10, "All 10 carriage rigs built")
	var cars_with_ao: int = 0
	var triplanar_uv2_bad: Array[String] = []
	var normal_missing: Array[String] = []
	var exec_inner_col := Color.WHITE
	var res_inner_col := Color.WHITE
	for rig in train.rigs:
		var cid: String = String(rig["id"])
		var ao_path := "res://models/carriages/%s_%s_ao.png" % [cid, cid]
		_check(ResourceLoader.exists(ao_path), "Cycles AO texture exists for %s (%s)" % [cid, ao_path])
		var holder: Node3D = rig["holder"]
		var glb_root: Node = holder.get_child(0)
		var car_ao_hits: int = 0
		var stack: Array[Node] = [glb_root]
		while not stack.is_empty():
			var n: Node = stack.pop_back()
			if n is MeshInstance3D and (n as MeshInstance3D).visible:
				var mi := n as MeshInstance3D
				if mi.mesh != null:
					for si in range(mi.mesh.get_surface_count()):
						var mat: Material = mi.get_active_material(si)
						if mat is StandardMaterial3D:
							var sm := mat as StandardMaterial3D
							var mn: String = sm.resource_name.to_lower()
							var fmt: int = mi.mesh.surface_get_format(si)
							var has_uv2: bool = (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) != 0
							if sm.ao_enabled and sm.ao_texture != null:
								car_ao_hits += 1
								if sm.uv1_triplanar and (not sm.ao_on_uv2 or not has_uv2 or sm.uv2_triplanar):
									triplanar_uv2_bad.append("%s:%s" % [cid, mn])
							var is_override_grp: bool = (
								(("hull" in mn) or ("steel" in mn) or ("rib" in mn) or ("inner" in mn) or ("rawiron" in mn) or ("darkiron" in mn) or ("patchplate" in mn) or ("rust" in mn) or ("grime" in mn))
								and not (("glass" in mn) or ("glazing" in mn) or ("sightgauge" in mn) or ("glow" in mn) or ("snow" in mn) or ("foliage" in mn))
							)
							if is_override_grp:
								if sm.normal_texture == null or absf(sm.normal_scale - 0.45) > 0.02 or sm.normal_enabled:
									normal_missing.append("%s:%s(en=%s,sc=%.2f)" % [cid, mn, str(sm.normal_enabled), sm.normal_scale])
							if "inner" in mn:
								if cid == "exec":
									exec_inner_col = sm.albedo_color
								elif cid == "residential":
									res_inner_col = sm.albedo_color
			for ch in n.get_children():
				stack.append(ch)
		if car_ao_hits > 0:
			cars_with_ao += 1
	_check(cars_with_ao == 10, "All 10 carriages preserve Cycles-baked AO maps (%d/10)" % cars_with_ao)
	_check(triplanar_uv2_bad.is_empty(), "Every triplanar-PBR material binds Cycles AO cleanly onto UV2 without UV1 scrambling (%s)" % str(triplanar_uv2_bad.slice(0, 5)))
	_check(normal_missing.is_empty(), "All hull/inner/rust overrides bind normal_texture (normal_scale=0.45, normal_enabled=false for gl_compatibility stability) (%s)" % str(normal_missing.slice(0, 5)))
	_check(exec_inner_col.is_equal_approx(Color(0.58, 0.45, 0.35)) and res_inner_col.is_equal_approx(Color(0.58, 0.45, 0.35)), "Exec & Residential inner mahogany/walnut albedo toned to Color(0.58, 0.45, 0.35) (got %s, %s)" % [str(exec_inner_col), str(res_inner_col)])

	_begin("3. Pooled 6-Light Layer-2 Interior Lighting & Lantern Calibration")
	_check(train._interior_lights.size() == 6, "Expanded _interior_lights pool from 4 to 6 OmniLight3Ds (%d)" % train._interior_lights.size())
	var bad_light_masks: Array[String] = []
	for i in range(train._interior_lights.size()):
		var pl: OmniLight3D = train._interior_lights[i]
		if pl.light_cull_mask != 2 or pl.shadow_enabled:
			bad_light_masks.append("L%d(mask=%d,shad=%s)" % [i, pl.light_cull_mask, str(pl.shadow_enabled)])
	_check(bad_light_masks.is_empty(), "All 6 interior OmniLight3Ds are shadowless with light_cull_mask=2 (%s)" % str(bad_light_masks))
	_check(train._lantern_light != null and train._lantern_light.light_cull_mask == 3 and not train._lantern_light.shadow_enabled, "Commander lantern light uses light_cull_mask=3 and shadow_enabled=false")

	gs.start_game()
	gs.active_event = {}
	gs.turb_intensity = 0.0
	gs.turb_severity = "none"
	gs.overdrive_on = false
	var exec_idx: int = 8
	gs.floor_idx = 0
	gs.player_x = (float(exec_idx) + 0.5) * GameData.CAR_LEN
	gs.player_z = 0.0
	gs.player_yaw = 0.0
	track.update(0.0)
	var active_x: float = (float(exec_idx) + 0.5) * GameData.CAR_LEN
	var cam_follow: Vector3 = track.local_to_world(active_x - 3.0, GameData.LOWER_Y + 1.6, 0.0)
	train.update_train(gs, track, 1.0, cam_follow, track.local_to_world(active_x, 1.6, 0.0), "follow")

	var pwr: float = float(gs.carriages[exec_idx]["power"])
	var expected_e: float = 0.52 + pwr * 0.14
	_check(absf(train._interior_lights[0].light_energy - expected_e) < 0.02 and absf(train._interior_lights[1].light_energy - expected_e) < 0.02 and absf(train._interior_lights[2].light_energy - expected_e) < 0.02,
		"Active deck 3 lights match calibrated energy %.2f (got %.2f)" % [expected_e, train._interior_lights[0].light_energy])
	_check(absf(train._interior_lights[0].omni_range - 9.2) < 0.02 and absf(train._interior_lights[0].omni_attenuation - 1.48) < 0.02,
		"Interior lights use omni_range=9.2 and omni_attenuation=1.48 (got %.2f, %.2f)" % [train._interior_lights[0].omni_range, train._interior_lights[0].omni_attenuation])
	_check(absf(train._lantern_light.light_energy - 0.38) < 0.01, "Commander lantern energy calibrated to 0.38 (got %.3f)" % train._lantern_light.light_energy)

	# Verify exact X spacing along active deck (active_x - 5.4, active_x, active_x + 5.4) and other deck (active_x - 4.4, active_x + 4.4)
	var p0_loc: Vector3 = track.world_to_local_at(train._interior_lights[0].global_position, exec_idx)
	var p1_loc: Vector3 = track.world_to_local_at(train._interior_lights[1].global_position, exec_idx)
	var p2_loc: Vector3 = track.world_to_local_at(train._interior_lights[2].global_position, exec_idx)
	var p3_loc: Vector3 = track.world_to_local_at(train._interior_lights[3].global_position, exec_idx)
	var p4_loc: Vector3 = track.world_to_local_at(train._interior_lights[4].global_position, exec_idx)
	_check(absf((p0_loc.x - active_x) - (-5.4)) < 0.15 and absf(p1_loc.x - active_x) < 0.15 and absf((p2_loc.x - active_x) - 5.4) < 0.15,
		"Active deck lights spaced at (active_x - 5.4, active_x, active_x + 5.4) (got %.2f, %.2f, %.2f)" % [p0_loc.x - active_x, p1_loc.x - active_x, p2_loc.x - active_x])
	_check(absf((p3_loc.x - active_x) - (-4.4)) < 0.15 and absf((p4_loc.x - active_x) - 4.4) < 0.15 and p3_loc.y > GameData.UPPER_Y,
		"Other deck lights spaced at (active_x - 4.4, active_x + 4.4) on upper deck (got dx=%.2f, %.2f y=%.2f)" % [p3_loc.x - active_x, p4_loc.x - active_x, p3_loc.y])

	# Verify unpowered carriage fallback energy (0.16)
	var saved_pwr: int = int(gs.carriages[exec_idx]["power"])
	gs.carriages[exec_idx]["power"] = 0
	train.update_train(gs, track, 1.1, cam_follow, track.local_to_world(active_x, 1.6, 0.0), "follow")
	_check(absf(train._interior_lights[0].light_energy - 0.16) < 0.01, "Unpowered carriage interior light drops to 0.16 (got %.3f)" % train._interior_lights[0].light_energy)
	gs.carriages[exec_idx]["power"] = saved_pwr

	_begin("4. Clean Cutaway Framing, Window Frost Tint & 3D Interactive Floor Ring")
	var gmat: StandardMaterial3D = train._interior_glass_mat
	_check(gmat.albedo_color.is_equal_approx(Color(0.62, 0.76, 0.88, 0.13)) and absf(gmat.roughness - 0.18) < 0.01,
		"Polar glazing _interior_glass_mat uses Color(0.62, 0.76, 0.88, 0.13) & roughness=0.18 (got %s, r=%.2f)" % [str(gmat.albedo_color), gmat.roughness])

	var cam_cut_pos: Vector3 = track.local_to_world(active_x, GameData.LOWER_Y + 3.4, 15.8)
	train.update_train(gs, track, 1.2, cam_cut_pos, track.local_to_world(active_x, 1.6, 0.0), "cutaway")
	var exec_rig: Dictionary = train.rigs[exec_idx]
	var pos_vis_any: bool = false
	for w in exec_rig["walls_pos"]:
		if (w as Node3D).visible:
			pos_vis_any = true
	var neg_all_vis: bool = true
	for w in exec_rig["walls_neg"]:
		if not (w as Node3D).visible:
			neg_all_vis = false
	_check(not pos_vis_any and exec_rig["walls_pos"].size() > 8, "Cutaway (+Z camera) hides Wall_PosZ AND foreground pilasters/cranks/radiators/ribs (%d nodes hidden)" % exec_rig["walls_pos"].size())
	_check(neg_all_vis, "Cutaway (+Z camera) keeps -Z backdrop walls & fixtures visible")

	# Returning to follow restores foreground pilasters/radiators/walls
	train.update_train(gs, track, 1.3, cam_follow, track.local_to_world(active_x, 1.6, 0.0), "follow")
	var restored_all: bool = true
	for w in exec_rig["walls_pos"]:
		if not (w as Node3D).visible:
			restored_all = false
	_check(restored_all, "Switching back to follow mode restores all +Z walls, pilasters, cranks, and radiators")

	# Interactive floor ring checks
	_check(train._interact_ring != null, "_interact_ring exists on TrainManager")
	if train._interact_ring != null:
		gs.set("active_prop_has_target", false)
		train.update_train(gs, track, 1.4, cam_follow, track.local_to_world(active_x, 1.6, 0.0), "follow")
		_check(not train._interact_ring.visible, "_interact_ring hidden when active_prop_has_target is false")
		var target_wpos: Vector3 = track.local_to_world(active_x + 2.0, GameData.LOWER_Y, 1.6)
		gs.set("active_prop_world_pos", target_wpos)
		gs.set("active_prop_has_target", true)
		train.update_train(gs, track, 1.5, cam_follow, track.local_to_world(active_x, 1.6, 0.0), "follow")
		_check(train._interact_ring.visible and train._interact_ring.global_position.distance_to(target_wpos) < 0.05,
			"_interact_ring visible and positioned on deck floor at active_prop_world_pos")
		var ring_torus: MeshInstance3D = train._interact_ring.get_node_or_null("OuterTorus") as MeshInstance3D
		_check(ring_torus != null and (ring_torus.mesh is TorusMesh) and ring_torus.layers == 2 and train._interact_chevron != null,
			"_interact_ring has Layer-2 TorusMesh and 3D TargetChevron")
		gs.set("active_prop_has_target", false)

	_begin("5. Character Grounding Contact-Shadow Discs & <= 0.58 Luminance Clamp")
	var hero_shadow: MeshInstance3D = npcs._hero_node.get_node_or_null("ContactShadow") as MeshInstance3D
	_check(hero_shadow != null and absf(hero_shadow.position.y - 0.018) < 0.001, "Commander has ContactShadow disc at y=0.018")
	_check(npcs._hero_node.get_child(0).name != "ContactShadow", "Commander GLB model remains get_child(0) for test_asimov_security compatibility")
	if hero_shadow != null:
		var smat := hero_shadow.material_override as StandardMaterial3D
		_check(smat != null and smat.albedo_color.is_equal_approx(Color(0.02, 0.03, 0.04, 0.42)) and smat.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED and smat.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA and smat.albedo_texture != null,
			"ContactShadow uses unshaded alpha-blended Color(0.02, 0.03, 0.04, 0.42) with radial falloff texture")
		if smat != null and smat.albedo_texture != null:
			var simg: Image = (smat.albedo_texture as ImageTexture).get_image()
			_check(simg.get_pixel(32, 32).a > 0.90 and simg.get_pixel(0, 0).a == 0.0, "ContactShadow radial alpha falloff smoothly decays from center to 0 at edges")

	var named_shadows: int = 0
	for nid in npcs._npc_nodes.keys():
		var nr: Node3D = npcs._npc_nodes[nid]["root"]
		var cs := nr.get_node_or_null("ContactShadow") as MeshInstance3D
		if cs != null and absf(cs.position.y - 0.018) < 0.001 and nr.get_child(0) != cs:
			named_shadows += 1
	_check(named_shadows == 16, "All 16 named NPCs have ContactShadow discs at y=0.018 (%d/16)" % named_shadows)

	var crowd_shadows: int = 0
	for item in npcs._crowd_items:
		var cr: Node3D = item["root"]
		var cs2 := cr.get_node_or_null("ContactShadow") as MeshInstance3D
		if cs2 != null and absf(cs2.position.y - 0.018) < 0.001 and cr.get_child(0) != cs2:
			crowd_shadows += 1
	_check(crowd_shadows == npcs._crowd_items.size() and crowd_shadows > 0, "All %d crowd characters have ContactShadow discs at y=0.018 (%d)" % [npcs._crowd_items.size(), crowd_shadows])

	# Check max non-emissive luminance <= 0.58 across all characters under NpcManager
	var over_bright: Array[String] = []
	var cstack: Array[Node] = [npcs]
	while not cstack.is_empty():
		var cn: Node = cstack.pop_back()
		if cn is MeshInstance3D and cn.name != "ContactShadow":
			var cmi := cn as MeshInstance3D
			if cmi.mesh != null:
				for si in range(cmi.mesh.get_surface_count()):
					var cm: Material = cmi.get_active_material(si)
					if cm is BaseMaterial3D and not (cm as BaseMaterial3D).emission_enabled:
						var lum: float = (cm as BaseMaterial3D).albedo_color.get_luminance()
						if lum > 0.585:
							over_bright.append("%s(lum=%.3f)" % [cmi.name, lum])
		for cch in cn.get_children():
			cstack.append(cch)
	_check(over_bright.is_empty(), "All character non-emissive skin/coat/clothing surfaces clamped <= 0.58 luminance (%s)" % str(over_bright.slice(0, 6)))

	print("=== SUMMARY: %d passed, %d failed ===" % [_passed, _failed])
	quit(0 if _failed == 0 else 1)
