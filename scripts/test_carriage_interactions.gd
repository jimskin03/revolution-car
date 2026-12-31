extends SceneTree

const CarriageInteractionsScript = preload("res://scripts/carriage_interactions.gd")

# Headless end-to-end verification for CarriageInteractions, GameState & SoundEngine
# extensions, 3D click/tap-to-walk + auto-interact, WorldUI contextual prompts,
# HUD carry badge + [Q] drop, Diegetic Inspection Card modal, and zero regressions
# across bulkheads, radiators, hazards, rear airlock, medical props, logs, and NPCs.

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


func _make_mouse_btn(pos: Vector2, pressed: bool, btn: MouseButton = MOUSE_BUTTON_LEFT) -> InputEventMouseButton:
	var ev := InputEventMouseButton.new()
	ev.button_index = btn
	ev.pressed = pressed
	ev.position = pos
	return ev


func _make_mouse_motion(pos: Vector2, rel: Vector2) -> InputEventMouseMotion:
	var ev := InputEventMouseMotion.new()
	ev.position = pos
	ev.relative = rel
	return ev


func _make_key(kc: Key, pressed: bool = true) -> InputEventKey:
	var ev := InputEventKey.new()
	ev.keycode = kc
	ev.physical_keycode = kc
	ev.pressed = pressed
	ev.echo = false
	return ev


func _park_npcs_away(gs: GameState) -> void:
	# Keep wandering NPCs paused at carriage midpoint aisle so deterministic prop stand tests don't race random patrol
	for n in gs.npcs:
		var ci: int = gs.find_car_idx(String(n["car"]))
		n["x"] = float(ci) * GameData.CAR_LEN + 9.0
		n["z"] = 0.0
		n["pause_t"] = 999.0


func _run_all() -> void:
	_begin("1. CarriageInteractions Dynamic Registry & 10-Carriage Coverage")
	var ci = CarriageInteractionsScript.new()
	var all_props: Array[Dictionary] = ci.get_all_interactables()
	print("  [INFO] Total spatial interactables loaded: %d" % all_props.size())
	_check(all_props.size() >= 65, "Loaded >= 65 total interactables across aft + fwd (%d)" % all_props.size())

	var per_car_ok: bool = true
	var both_decks_ok: bool = true
	for car_id in GameData.CARRIAGE_ORDER:
		var car_all: Array[Dictionary] = ci.get_car_interactables(car_id)
		var lo_all: Array[Dictionary] = ci.get_car_interactables(car_id, 0)
		var up_all: Array[Dictionary] = ci.get_car_interactables(car_id, 1)
		print("  [INFO] %s: %d total (%d lower, %d upper)" % [car_id, car_all.size(), lo_all.size(), up_all.size()])
		if car_all.size() < 6:
			per_car_ok = false
		if lo_all.is_empty() or up_all.is_empty():
			both_decks_ok = false
	_check(per_car_ok, "Every single one of the 10 carriages has >= 6 distinct spatial interactables")
	_check(both_decks_ok, "Every single one of the 10 carriages populates BOTH lower and upper decks")

	_begin("2. SoundEngine WebGL-Safe Procedural Foley Synthesis")
	var snd_scene: PackedScene = load("res://main.tscn") as PackedScene
	var main: MeridianMainController = snd_scene.instantiate() as MeridianMainController
	root.add_child(main)
	await process_frame
	await process_frame

	var gs: GameState = main._gs
	var ui: MeridianWorldUI = main._ui
	var player: MeridianPlayerController = main._player
	var snd: SoundEngine = main._sound

	snd.set_muted(false)
	snd.unlock()
	var foley_cues: Array[String] = ["forge", "bubble", "gramophone", "chalk", "scanner", "valve", "brazier", "page"]
	var foley_ok: bool = true
	for cue in foley_cues:
		var before_v: int = snd._voices.size()
		snd.play(cue)
		if snd._voices.size() <= before_v:
			foley_ok = false
		snd._voices.clear()
	_check(foley_ok, "All 8 new procedural Foley cues synthesize active audio voices cleanly")

	_begin("3. Proximity Detection, Floor Ring & Contextual Prompts Across All 10 Carriages")
	gs.sandbox = false
	gs.reset_state(false)
	gs.sandbox = false
	gs.start_game()
	# Close chapter 1 intro card so HUD is clean
	if not gs.active_event.is_empty():
		gs.apply_event_choice(0)
	gs.active_hazards.clear()
	_park_npcs_away(gs)

	var detected_count: int = 0
	var prompt_visible_count: int = 0
	var ring_active_count: int = 0
	var executed_count: int = 0
	for p in all_props:
		var pid: String = String(p["id"])
		var pmode: String = String(p["mode"])
		var car_i: int = gs.find_car_idx(String(p["car"]))
		var sx: float = float(car_i) * GameData.CAR_LEN + float(p["stand_x"])
		var sz: float = float(p["stand_z"])
		gs.active_hazards.clear()
		gs.close_inspection()
		gs.set_prop_cooldown(pid, 0.0)
		gs.loco_tannoy_cd = 0.0
		gs.loco_valve_cd = 0.0
		for rk in GameData.RES_KEYS:
			gs.res[rk] = 70.0
		if pmode == "pickup":
			gs.carrying_crate = ""
			gs.carrying_label = ""
		elif pmode == "deliver":
			gs.carrying_crate = String(p["carry_item"])
			gs.carrying_label = String(p["carry_label"])
		else:
			gs.carrying_crate = ""
			gs.carrying_label = ""
		gs.floor_idx = int(p["floor"])
		gs.player_x = sx
		gs.player_z = sz
		gs.player_yaw = PI * 0.5 if float(p["local_z"]) > 0.0 else -PI * 0.5
		main._process(0.016)
		var found: Dictionary = ci.find_nearest_prop(gs)
		if not found.is_empty():
			detected_count += 1
		if gs.active_prop_has_target and gs.active_prop_world_pos.is_finite():
			ring_active_count += 1
		if ui._prompt_btn.visible and (ui._prompt_btn.text.begins_with("[E]") or ui._prompt_btn.text.begins_with("Hold [E]") or ui._prompt_btn.text.begins_with("(")):
			prompt_visible_count += 1
		else:
			print("  [WARN] Prompt not visible at %s (%s, vis=%s, txt='%s')" % [pid, String(p["car"]), str(ui._prompt_btn.visible), ui._prompt_btn.text])
		var ok_exec: bool = main._interactions.execute_prop(gs, p, main._train, pmode == "hold")
		if ok_exec:
			executed_count += 1
		else:
			print("  [WARN] execute_prop returned false for %s (mode=%s)" % [pid, pmode])
		gs.close_inspection()
		gs.set_prop_cooldown(pid, 0.0)
		gs.carrying_crate = ""
		gs.carrying_label = ""

	gs.inspected_props.clear()
	_check(detected_count == all_props.size(), "find_nearest_prop detects prop at all %d/%d stand positions" % [detected_count, all_props.size()])
	_check(ring_active_count == all_props.size(), "active_prop_has_target & active_prop_world_pos activate at all %d/%d stand positions" % [ring_active_count, all_props.size()])
	_check(prompt_visible_count == all_props.size(), "Floating [E] / Hold [E] prompt surfaces at all %d/%d stand positions" % [prompt_visible_count, all_props.size()])
	_check(executed_count == all_props.size(), "All %d/%d spatial interactables across 10 carriages execute cleanly with 0 errors" % [executed_count, all_props.size()])

	# Point-snap query verification
	var council_p: Dictionary = ci.get_prop_by_id("exec_council_dossier")
	var exec_base: float = float(gs.find_car_idx("exec")) * GameData.CAR_LEN
	var snapped_council: Dictionary = ci.find_prop_near_local_point(gs, exec_base + float(council_p["local_x"]) + 0.3, float(council_p["local_z"]) - 0.3, 1, 1.8)
	_check(String(snapped_council.get("id", "")) == "exec_council_dossier", "find_prop_near_local_point snaps 3D click point to exec_council_dossier")

	_begin("4. Instant, Cooldown, Hold, Inspect & Loco-Delegate Execution Flows")
	# 4a. Instant + Cooldown + Temp Boost (rear_coal_brazier_lo)
	var brazier: Dictionary = ci.get_prop_by_id("rear_coal_brazier_lo")
	var rear_i: int = gs.find_car_idx("rear")
	gs.res["parts"] = 30.0
	gs.res["morale"] = 50.0
	var rear_temp_before: float = gs.get_carriage_temp(rear_i)
	gs.floor_idx = 0
	gs.player_x = float(rear_i) * GameData.CAR_LEN + float(brazier["stand_x"])
	gs.player_z = float(brazier["stand_z"])
	main._process(0.016)
	_check(ui._prompt_btn.text == "[E] Stoke Warming Brazier", "Contextual instant prompt reads '[E] Stoke Warming Brazier' (got '%s')" % ui._prompt_btn.text)
	main._do_interact()
	_check(gs.get_carriage_temp(rear_i) > rear_temp_before + 3.0, "Instant brazier boosts Rear carriage temperature (+3.5°C)")
	_check(gs.get_prop_cooldown("rear_coal_brazier_lo") > 17.0, "Cooldown set on rear_coal_brazier_lo (%.1fs)" % gs.get_prop_cooldown("rear_coal_brazier_lo"))
	main._process(0.016)
	_check(ui._prompt_btn.text.begins_with("(") and "Stoke Warming Brazier" in ui._prompt_btn.text, "Cooldown floating prompt shows '(<sec>s) Stoke Warming Brazier' (got '%s')" % ui._prompt_btn.text)
	var blocked_on_cd: bool = not main._interactions.execute_prop(gs, brazier, main._train, false)
	_check(blocked_on_cd, "Cooldown enforcement blocks repeat instant execution while cooling down")
	gs.tick(20.0)
	_check(gs.get_prop_cooldown("rear_coal_brazier_lo") == 0.0, "GameState.tick(dt) decays prop_cooldowns down to 0.0")
	_park_npcs_away(gs)

	# 4b. Hold Mode + Progress Bar UI (eng_turret_lathe)
	var lathe: Dictionary = ci.get_prop_by_id("eng_turret_lathe")
	var eng_i: int = gs.find_car_idx("engineering")
	gs.floor_idx = 0
	gs.player_x = float(eng_i) * GameData.CAR_LEN + float(lathe["stand_x"])
	gs.player_z = float(lathe["stand_z"])
	var parts_before_lathe: float = float(gs.res["parts"])
	var cond_before_lathe: float = float(gs.carriages[eng_i]["condition"])
	main._process(0.016)
	_check(ui._prompt_btn.text == "Hold [E] Machine Replacement Bearings", "Contextual hold prompt reads 'Hold [E] Machine Replacement Bearings' (got '%s')" % ui._prompt_btn.text)
	main._set_hold_source("key", true)
	main._process(0.05)
	_check(gs.hold_kind == "prop" and gs.hold_progress > 0.0, "Holding [E] starts prop hold progress")
	_check(ui._hold_bar_bg.visible and "Machine Replacement Bearings" in ui._hold_bar_lbl.text, "Hold progress bar displays prop label '%s'" % ui._hold_bar_lbl.text)
	# Step past hold_sec (2.5s)
	for _step in range(60):
		main._process(0.05)
	main._set_hold_source("key", false)
	_check(float(gs.res["parts"]) >= parts_before_lathe + 4.5 and float(gs.carriages[eng_i]["condition"]) > cond_before_lathe + 2.0, "Completing lathe hold grants parts + carriage condition")
	_check(gs.get_prop_cooldown("eng_turret_lathe") > 20.0, "Completing lathe hold starts prop cooldown")
	_park_npcs_away(gs)

	# 4c. Inspect Mode + Diegetic Inspection Card Modal (exec_council_dossier)
	gs.floor_idx = 1
	gs.player_x = exec_base + float(council_p["stand_x"])
	gs.player_z = float(council_p["stand_z"])
	main._process(0.016)
	_check(ui._prompt_btn.text == "[E] Inspect Council Dossier", "Contextual inspect prompt reads '[E] Inspect Council Dossier' (got '%s')" % ui._prompt_btn.text)
	var mor_before_insp: float = float(gs.res["morale"])
	main._do_interact()
	main._process(0.016)
	_check(bool(gs.flags.get("clue_council_goblets", false)), "Inspecting Council Dossier sets forensic flag 'clue_council_goblets'")
	_check(not gs.active_inspection.is_empty() and ui._inspection_overlay.visible, "Inspection Card modal opens and is visible")
	_check("Seven Chairs" in ui._insp_title.text and "LIVE TELEMETRY" in ui._insp_telemetry.text, "Inspection Card shows title, kicker, body, and live carriage telemetry")
	var mor_after_first_insp: float = float(gs.res["morale"])
	# Close via [E] key
	main._unhandled_input(_make_key(KEY_E, true))
	main._process(0.016)
	_check(gs.active_inspection.is_empty() and not ui._inspection_overlay.visible, "Inspection Card closes cleanly on [E] keypress")
	# Re-open and close via [Space] — verify no infinite morale farming
	main._do_interact()
	main._process(0.016)
	_check(ui._inspection_overlay.visible and absf(float(gs.res["morale"]) - mor_after_first_insp) < 0.05 and mor_after_first_insp >= mor_before_insp + 1.9, "Re-inspecting reopens modal without infinite resource farming")
	main._unhandled_input(_make_key(KEY_SPACE, true))
	main._process(0.016)
	_check(not ui._inspection_overlay.visible and not gs.climb_active, "Inspection Card closes on [Space] without triggering ladder climb")

	# 4d. Loco Delegate Stations (tannoy_mic & nav_map)
	var loco_base: float = float(gs.find_car_idx("loco")) * GameData.CAR_LEN
	var tannoy_p: Dictionary = ci.get_prop_by_id("loco_tannoy_mic")
	var nav_p: Dictionary = ci.get_prop_by_id("loco_nav_map")
	gs.loco_tannoy_cd = 0.0
	gs.floor_idx = 1
	gs.player_x = loco_base + float(tannoy_p["stand_x"])
	gs.player_z = float(tannoy_p["stand_z"])
	var ord_before_pa: float = float(gs.res["order"])
	main._process(0.016)
	main._do_interact()
	_check(gs.loco_tannoy_cd > 15.0 and float(gs.res["order"]) >= ord_before_pa + 1.9, "Loco delegate 'tannoy_mic' broadcasts PA (+morale, +order, cooldown)")
	gs.player_x = loco_base + float(nav_p["stand_x"])
	gs.player_z = float(nav_p["stand_z"])
	main._process(0.016)
	main._do_interact()
	_check(gs.loco_scan_t > 2.0 and "World Loop:" in gs.flash_text, "Loco delegate 'nav_map' scans 4,100 km World Loop telemetry")
	_park_npcs_away(gs)

	_begin("5. All 4 Carryable Loops, Top HUD Carry Badge & [Q] Drop")
	gs.drop_carried_item()
	# Loop 1: Existing Herb Crate (07 · AGRI -> 08 · MED)
	gs.herb_crate_ready = true
	gs.sick = 3
	gs.gravely_ill = 1
	gs.floor_idx = 0
	var hp_herb: Vector2 = gs.herb_table_pos()
	gs.player_x = hp_herb.x
	gs.player_z = hp_herb.y + 0.5
	main._process(0.016)
	main._do_interact()
	ui.refresh_hud()
	_check(gs.carrying_crate == "herb_crate" and ui._carry_panel.visible and "HERB CRATE" in ui._carry_lbl.text, "Agri herb crate pickup shows HERB CRATE in top HUD badge")
	var lp_med: Vector2 = gs.med_locker_pos()
	gs.player_x = lp_med.x
	gs.player_z = lp_med.y + 0.5
	main._process(0.016)
	main._do_interact()
	ui.refresh_hud()
	_check(gs.carrying_crate == "" and not ui._carry_panel.visible and gs.sick == 0 and gs.gravely_ill == 0, "Medical locker herb crate delivery treats ward and clears carry badge")

	# Loop 2: Hot Ration Kettle (Residential -> [Q] Drop -> Re-pickup -> Rear delivery)
	var kettle_up: Dictionary = ci.get_prop_by_id("res_kettle_pickup")
	var kettle_drop_rear: Dictionary = ci.get_prop_by_id("rear_kettle_drop")
	var res_base: float = float(gs.find_car_idx("residential")) * GameData.CAR_LEN
	gs.floor_idx = 0
	gs.player_x = res_base + float(kettle_up["stand_x"])
	gs.player_z = float(kettle_up["stand_z"])
	main._process(0.016)
	_check(ui._prompt_btn.text == "[E] Pick Up Hot Ration Kettle", "Kettle pickup prompt reads '[E] Pick Up Hot Ration Kettle'")
	main._do_interact()
	ui.refresh_hud()
	_check(gs.carrying_crate == "hot_ration_kettle" and ui._carry_panel.visible and "HOT RATION KETTLE" in ui._carry_lbl.text, "HUD carry badge displays HOT RATION KETTLE")
	# Test [Q] key drop
	main._unhandled_input(_make_key(KEY_Q, true))
	ui.refresh_hud()
	_check(gs.carrying_crate == "" and gs.carrying_label == "" and not ui._carry_panel.visible, "[Q] key drops carried item cleanly and hides HUD carry badge")
	# Re-pickup and deliver to Rear
	gs.set_prop_cooldown("res_kettle_pickup", 0.0)
	main._do_interact()
	gs.player_x = float(rear_i) * GameData.CAR_LEN + float(kettle_drop_rear["stand_x"])
	gs.player_z = float(kettle_drop_rear["stand_z"])
	var rear_t_pre: float = gs.get_carriage_temp(rear_i)
	main._process(0.016)
	_check("Deliver Hot Ration Kettle" in ui._prompt_btn.text, "Rear kettle delivery prompt shows '[E] Deliver Hot Ration Kettle (+6 MOR, +3°C)' (got '%s')" % ui._prompt_btn.text)
	main._do_interact()
	_check(gs.carrying_crate == "" and gs.get_carriage_temp(rear_i) >= rear_t_pre + 2.9, "Delivering Hot Ration Kettle warms Rear (+3°C) and clears carry state")

	# Loop 3: Forged Parts Kit (Engineering -> Water Pressure Manifold)
	var parts_up: Dictionary = ci.get_prop_by_id("eng_parts_pickup")
	var water_del: Dictionary = ci.get_prop_by_id("water_manifold_deliver")
	var water_i: int = gs.find_car_idx("water")
	gs.floor_idx = 0
	gs.player_x = float(eng_i) * GameData.CAR_LEN + float(parts_up["stand_x"])
	gs.player_z = float(parts_up["stand_z"])
	main._process(0.016)
	main._do_interact()
	ui.refresh_hud()
	_check(gs.carrying_crate == "forged_parts_kit" and "FORGED PARTS KIT" in ui._carry_lbl.text, "Picked up Forged Parts Kit with HUD label")
	gs.carriages[water_i]["condition"] = 60.0
	gs.res["water"] = 50.0
	gs.player_x = float(water_i) * GameData.CAR_LEN + float(water_del["stand_x"])
	gs.player_z = float(water_del["stand_z"])
	main._process(0.016)
	main._do_interact()
	_check(gs.carrying_crate == "" and float(gs.carriages[water_i]["condition"]) >= 67.5 and float(gs.res["water"]) >= 59.5, "Delivered Forged Parts Kit to Water manifold (+10 water, +8% cond)")

	# Loop 4: Archive Dossier (Executive -> Locomotive Bridge Chart Table)
	var arch_up: Dictionary = ci.get_prop_by_id("exec_archive_pickup")
	var arch_del: Dictionary = ci.get_prop_by_id("loco_nav_deliver_dossier")
	gs.floor_idx = 0
	gs.player_x = exec_base + float(arch_up["stand_x"])
	gs.player_z = float(arch_up["stand_z"])
	main._process(0.016)
	main._do_interact()
	ui.refresh_hud()
	_check(gs.carrying_crate == "archive_dossier" and "ARCHIVE DOSSIER" in ui._carry_lbl.text, "Picked up Archive Dossier in Executive")
	gs.floor_idx = 1
	gs.player_x = loco_base + float(arch_del["stand_x"])
	gs.player_z = float(arch_del["stand_z"])
	main._process(0.016)
	main._do_interact()
	_check(gs.carrying_crate == "" and bool(gs.flags.get("delivered_archive_dossier", false)), "Delivered Archive Dossier to Locomotive Bridge chart table")
	_park_npcs_away(gs)

	_begin("6. 3D Click/Tap-to-Walk (X & Z Steering) & Auto-Interact on Arrival")
	# 6a. Pointer drag threshold (< 6px = click, >= 6px = orbit drag)
	var click_count: Array[int] = [0]
	var click_cb := func(_sp: Vector2): click_count[0] += 1
	player.world_click_requested.connect(click_cb)
	var yaw_before_drag: float = player._cam_yaw
	player.handle_unhandled_input(_make_mouse_btn(Vector2(500, 360), true))
	player.handle_unhandled_input(_make_mouse_motion(Vector2(503, 362), Vector2(3, 2)))
	player.handle_unhandled_input(_make_mouse_btn(Vector2(503, 362), false))
	_check(click_count[0] == 1 and absf(player._cam_yaw - yaw_before_drag) < 0.0001, "Mouse click with < 6px movement emits world_click_requested without orbiting")

	player.handle_unhandled_input(_make_mouse_btn(Vector2(500, 360), true))
	player.handle_unhandled_input(_make_mouse_motion(Vector2(540, 360), Vector2(40, 0)))
	player.handle_unhandled_input(_make_mouse_btn(Vector2(540, 360), false))
	_check(click_count[0] == 1 and absf(player._cam_yaw - yaw_before_drag) > 0.05, "Mouse drag >= 6px orbits camera and does NOT emit world_click_requested")
	player.world_click_requested.disconnect(click_cb)

	# 6b. 3D Ray-plane click on Executive Brass Gramophone -> X & Z auto-walk -> auto-interact!
	player.set_camera_mode("cutaway")
	gs.set_prop_cooldown("exec_brass_gramophone", 0.0)
	gs.floor_idx = 0
	gs.player_x = exec_base + 3.0
	gs.player_z = -0.5
	for _f in range(5):
		main._process(0.03)
	var gramo: Dictionary = ci.get_prop_by_id("exec_brass_gramophone")
	var gramo_floor_w: Vector3 = main._track.local_to_world(exec_base + float(gramo["local_x"]), GameData.deck_base_y(0) + 0.6, float(gramo["local_z"]))
	var gramo_screen: Vector2 = player.camera.unproject_position(gramo_floor_w)
	var mor_pre_click: float = float(gs.res["morale"])
	main._on_world_click_requested(gramo_screen)
	_check(player._auto_walk_active and player._auto_walk_pending_kind == "prop" and player._auto_walk_pending_id == "exec_brass_gramophone", "3D screen click ray-intersects deck plane and snaps to exec_brass_gramophone")
	for _step in range(80):
		main._process(0.04)
		if not player._auto_walk_active:
			break
	var expected_sx: float = exec_base + float(gramo["stand_x"])
	var expected_sz: float = float(gramo["stand_z"])
	_check(not player._auto_walk_active and Vector2(gs.player_x - expected_sx, gs.player_z - expected_sz).length() < 0.30, "Auto-walk steers smoothly in both X and Z to stand_x, stand_z (%.2f, %.2f)" % [gs.player_x - exec_base, gs.player_z])
	_check(gs.get_prop_cooldown("exec_brass_gramophone") > 5.0 and float(gs.res["morale"]) > mor_pre_click + 2.0, "Arrival at clicked 3D prop auto-triggers _do_interact() cleanly")

	# 6c. Full 78-prop auto-walk reachability (including Bridge helm stand_x = 15.1 -> world_x = 177.1)
	var walked_all_ok: int = 0
	for p in all_props:
		var p_car_i: int = gs.find_car_idx(String(p["car"]))
		var goal_x: float = float(p_car_i) * GameData.CAR_LEN + float(p["stand_x"])
		var goal_z: float = float(p["stand_z"])
		gs.floor_idx = int(p["floor"])
		gs.player_x = float(p_car_i) * GameData.CAR_LEN + 9.0
		gs.player_z = 0.0
		player.walk_to_local_target(gs, goal_x, goal_z, "", "")
		for _ws in range(60):
			player.update_movement_and_camera(gs, main._track, 0.04, 1.0)
			if not player._auto_walk_active:
				break
		if Vector2(gs.player_x - goal_x, gs.player_z - goal_z).length() <= 0.25:
			walked_all_ok += 1
		else:
			print("  [WARN] Walk fell short on %s: got (%.2f, %.2f), expected (%.2f, %.2f)" % [String(p["id"]), gs.player_x, gs.player_z, goal_x, goal_z])
	_check(walked_all_ok == all_props.size(), "Commander walks cleanly to all %d/%d stand_x, stand_z targets (incl. Bridge helm 177.1)" % [walked_all_ok, all_props.size()])
	player.set_camera_mode("follow")

	_begin("7. Zero Regressions on Existing Survival, Log & NPC Interactions")
	_park_npcs_away(gs)

	# 7a. Bulkhead hold-to-seal & hold-to-open
	gs.floor_idx = 0
	gs.player_x = 18.0
	gs.player_z = 0.0
	main._process(0.016)
	_check(ui._prompt_btn.text == "Hold [E] Crank Bulkhead Shut", "Bulkhead gangway prompt preserved")
	main._set_hold_source("key", true)
	for _b in range(28):
		main._process(0.05)
	main._set_hold_source("key", false)
	_check(gs.is_bulkhead_sealed(0), "Bulkhead 0 seals via hold-to-crank")
	gs.toggle_bulkhead(0)
	_check(not gs.is_bulkhead_sealed(0), "Bulkhead 0 unseals cleanly")

	# 7b. Wall radiator hold-to-purge
	var rp0: Vector2 = gs.radiator_world_pos(2)
	gs.player_x = rp0.x
	gs.player_z = rp0.y - 0.55
	main._process(0.016)
	_check(ui._prompt_btn.text == "Hold [E] Purge Radiator (+8°C)", "Wall radiator prompt preserved")
	main._set_hold_source("key", true)
	for _r in range(28):
		main._process(0.05)
	main._set_hold_source("key", false)
	_check(gs.radiator_boost[2] >= 7.0, "Radiator purge applies +8°C boost")

	# 7c. Active repair hazard priority
	gs.active_hazards.clear()
	var hz: Dictionary = gs.spawn_hazard("engineering", 0)
	var hpos: Vector2 = gs.hazard_world_pos(hz)
	gs.player_x = hpos.x
	gs.player_z = hpos.y + 0.5
	main._process(0.016)
	_check(ui._prompt_btn.text == "[E] Repair Hazard", "Active hazard takes priority right next to Commander")
	main._do_interact()
	_check(gs.repair_active, "Interacting with hazard starts timing-bar repair")
	gs.cancel_repair()
	gs.active_hazards.clear()

	# 7d. Rear airlock door
	gs.player_x = 0.65
	gs.player_z = 0.0
	var door_was: bool = gs.is_rear_door_open(0)
	main._process(0.016)
	main._do_interact()
	_check(gs.is_rear_door_open(0) != door_was, "Rear airlock exterior door toggles cleanly")
	gs.rear_door_open[0] = false

	# 7e. Medical triage board
	var tp_med: Vector2 = gs.med_triage_pos()
	gs.player_x = tp_med.x
	gs.player_z = tp_med.y + 0.5
	var pol_before: String = gs.triage_policy
	main._process(0.016)
	main._do_interact()
	_check(gs.triage_policy != pol_before, "Medical triage board cycles policy")

	# 7f. Engineering Log wall terminal
	gs.player_x = float(eng_i) * GameData.CAR_LEN + 9.0
	gs.player_z = -2.50
	main._process(0.016)
	main._do_interact()
	_check(gs.active_log_id == "bogie_actuators" and ui._log_overlay.visible, "Engineering Log screen opens bogie_actuators modal")
	ui.close_modals()

	# 7g. NPC dialogue
	var mara_npc: Dictionary = {}
	for n in gs.npcs:
		if String(n["id"]) == "mara":
			mara_npc = n
			break
	gs.floor_idx = int(mara_npc["floor"])
	gs.player_x = float(mara_npc["x"])
	gs.player_z = float(mara_npc["z"]) + 0.35
	main._process(0.016)
	main._do_interact()
	_check(gs.dialogue_npc_id == "mara" and ui._dlg_overlay.visible, "Standing next to Mara opens NPC dialogue modal")
	ui.close_modals()

	print("=== SUMMARY: %d passed, %d failed ===" % [_passed, _failed])
	main.queue_free()
	await process_frame
	await process_frame
	quit(0 if _failed == 0 else 1)
