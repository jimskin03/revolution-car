extends RefCounted

# Modular prop layout, environmental storytelling, animations, FX bursts, and
# spatial interactables for Aft Carriages 1-5:
#   0: rear        (Rear Compartments)
#   1: security    (Security — Detention)
#   2: residential (Residential — The Commons)
#   3: engineering (Engineering — Workshops)
#   4: industrial  (Industrial — Recycling & Roxy's Bazaar)
#
# Loaded dynamically by CarriageInteriors and CarriageInteractions (no class_name).
# Strict clearance invariants:
#   - Central aisle z in [-0.95, 0.95] kept 100% clear.
#   - Gangways x < 1.55 and x > 16.45 kept clear (except wall-flush Rear mural).
#   - Ladder bays checked via builder.is_ladder_clear(x, z, car_idx).
#   - Wall radiators at x = 6.2, z = +3.25 (both decks) kept clear.
#   - Bulkhead cranks at x = 1.15 & 16.85, z = +3.39 kept clear.
#   - Engineering Log wall screens at (9.0, -3.22) floor 0 in engineering & industrial kept clear.

# --- Local reusable accent materials ---
var _mat_mural_frame: StandardMaterial3D
var _mat_mural_valley: StandardMaterial3D
var _mat_mural_sky: StandardMaterial3D
var _mat_mural_sun: StandardMaterial3D
var _mat_chalkboard: StandardMaterial3D
var _mat_chalk_frame: StandardMaterial3D
var _mat_blanket_a: StandardMaterial3D
var _mat_blanket_b: StandardMaterial3D
var _mat_bazaar_canopy: StandardMaterial3D
var _mat_cell_plate: StandardMaterial3D
var _mat_amber_lantern: StandardMaterial3D
var _mat_steam_mat_cache: Dictionary = {}

# --- Animated handles ---
var _brazier_glows: Array[Dictionary] = []     # {mat, base_e, fx_key, phase, embers}
var _samovar_puffs: Array[Dictionary] = []     # {node, mat, base_pos, phase, fx_key}
var _cauldron_puffs: Array[Dictionary] = []    # {node, mat, base_pos, phase, fx_key}
var _lamp_glows: Array[Dictionary] = []        # {mat, base_e, fx_key, phase}
var _sec_monitors: Array[Dictionary] = []      # {mat, base_col, base_e, fx_key, phase}
var _school_globe: Node3D = null
var _eng_flywheel: Node3D = null
var _eng_lathe_glow: StandardMaterial3D = null
var _eng_weld_glow: StandardMaterial3D = null
var _eng_weld_flash: MeshInstance3D = null
var _ind_furnace_mat: StandardMaterial3D = null
var _ind_crucible_mat: StandardMaterial3D = null
var _ind_crucible_puffs: Array[Dictionary] = []
var _ind_conveyor_beacon: StandardMaterial3D = null
var _bazaar_lantern_pivot: Node3D = null
var _bazaar_lantern_mat: StandardMaterial3D = null

# Active FX burst timers keyed by prop_id (or short group key)
var _fx_timers: Dictionary = {}


func _ensure_materials() -> void:
	if _mat_mural_frame != null:
		return
	_mat_mural_frame = _mk_mat(Color(0.32, 0.22, 0.14), 0.05, 0.72)
	_mat_mural_valley = _mk_mat(Color(0.28, 0.45, 0.30), 0.02, 0.86)
	_mat_mural_sky = _mk_mat(Color(0.36, 0.54, 0.62), 0.02, 0.86)
	_mat_mural_sun = _mk_emissive(Color(0.92, 0.78, 0.44), 0.55)
	_mat_chalkboard = _mk_mat(Color(0.14, 0.24, 0.19), 0.02, 0.90)
	_mat_chalk_frame = _mk_mat(Color(0.36, 0.25, 0.16), 0.05, 0.74)
	_mat_blanket_a = _mk_mat(Color(0.42, 0.20, 0.18), 0.0, 0.90)
	_mat_blanket_b = _mk_mat(Color(0.28, 0.32, 0.28), 0.0, 0.90)
	_mat_bazaar_canopy = _mk_mat(Color(0.48, 0.19, 0.24), 0.0, 0.86)
	_mat_cell_plate = _mk_mat(Color(0.20, 0.24, 0.28), 0.60, 0.45)
	_mat_amber_lantern = _mk_emissive(Color(1.0, 0.72, 0.30), 1.35)


func _mk_mat(col: Color, metal: float, rough: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.metallic = metal
	m.roughness = rough
	return m


func _mk_emissive(col: Color, energy: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.emission_enabled = true
	m.emission = col
	m.emission_energy_multiplier = energy
	m.roughness = 0.28
	return m


func _mk_puff_mesh(parent: Node3D, pos: Vector3, radius: float, col: Color) -> Dictionary:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	var mi := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = radius
	sm.height = radius * 1.65
	sm.radial_segments = 8
	sm.rings = 4
	mi.mesh = sm
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return {"node": mi, "mat": mat, "base_pos": pos}


func _mk_ember_puff(parent: Node3D, pos: Vector3, radius: float) -> Dictionary:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(1.0, 0.56, 0.18, 0.85)
	mat.emission_enabled = true
	mat.emission = Color(1.0, 0.44, 0.12)
	mat.emission_energy_multiplier = 1.6
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var mi := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = radius
	sm.height = radius * 2.0
	sm.radial_segments = 6
	sm.rings = 3
	mi.mesh = sm
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return {"node": mi, "mat": mat, "base_pos": pos}


# ==============================================================================
# BUILD ENTRY POINT
# ==============================================================================
func build_car(cid: String, car_idx: int, g: Node3D, ly: float, uy: float, builder) -> void:
	_ensure_materials()
	match cid:
		"rear":
			_build_rear(car_idx, g, ly, uy, builder)
		"security":
			_build_security(car_idx, g, ly, uy, builder)
		"residential":
			_build_residential(car_idx, g, ly, uy, builder)
		"engineering":
			_build_engineering(car_idx, g, ly, uy, builder)
		"industrial":
			_build_industrial(car_idx, g, ly, uy, builder)


# ==============================================================================
# CAR 0: REAR COMPARTMENTS
# Ladder bay on -Z at x = 15.12 (clear x < 13.77). Radiator at x = 6.2, z = +3.25.
# ==============================================================================
func _build_rear(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var steel_dark: Material = b.get_mat("steel_dark")
	var wood_dark: Material = b.get_mat("wood_dark")
	var brass: Material = b.get_mat("brass")

	# --- LOWER DECK ---
	# Painted green-valley community mural flush on aft port bulkhead (keeps x = 0.0 doorway clear!)
	b.add_box(g, Vector3(0.05, 1.56, 2.16), Vector3(0.15, ly + 1.62, 2.32), _mat_mural_frame)
	b.add_box(g, Vector3(0.06, 0.96, 2.04), Vector3(0.18, ly + 1.38, 2.32), _mat_mural_valley)
	b.add_box(g, Vector3(0.06, 0.48, 2.04), Vector3(0.18, ly + 2.10, 2.32), _mat_mural_sky)
	b.add_cyl(g, 0.14, 0.14, 0.04, Vector3(0.20, ly + 2.04, 1.72), _mat_mural_sun, Vector3(0.0, 0.0, PI * 0.5), 12)
	b.add_label3d(g, "REMEMBER THE VALLEY", Vector3(0.22, ly + 1.00, 2.32), 24, Color(0.86, 0.90, 0.78))

	# Bunk beds (+Z outer edges, keeping radiator bay x in [5.4, 7.0] clear!)
	for bx in [3.0, 15.0]:
		b.place_cc0(g, "int_bed_bunk", Vector3(bx, ly, 2.46), 1.85, 0.0, Color("#564c46"), 0.48)
		# Draped privacy blanket / makeshift curtain
		b.add_box(g, Vector3(0.03, 0.62, 0.86), Vector3(bx - 0.32, ly + 1.18, 1.98), _mat_blanket_a if bx < 8.0 else _mat_blanket_b)
	# Bunk beds (-Z side, checked against ladder at x = 15.12)
	for bx in [3.2, 7.2, 11.2]:
		if b.is_ladder_clear(bx, -2.5, ci):
			b.place_cc0(g, "int_bed_bunk", Vector3(bx, ly, -2.46), 1.85, PI, Color("#524844"), 0.50)
			b.add_box(g, Vector3(0.72, 0.06, 0.62), Vector3(bx + 0.15, ly + 0.58, -2.38), _mat_blanket_b if bx < 8.0 else _mat_blanket_a)

	# Bespoke coal warming braziers (lower deck)
	_place_brazier(g, b, Vector3(4.9, ly, 2.02), "rear_coal_brazier_lo", 0.4)
	_place_brazier(g, b, Vector3(12.9, ly, 2.02), "rear_kettle_drop", 1.9)

	# Tea table + bespoke copper samovar (lower deck, x = 9.4)
	b.add_box(g, Vector3(1.18, 0.08, 0.82), Vector3(9.4, ly + 0.72, 2.34), wood_dark)
	for lx in [-0.48, 0.48]:
		for lz in [-0.30, 0.30]:
			b.add_box(g, Vector3(0.07, 0.72, 0.07), Vector3(9.4 + lx, ly + 0.36, 2.34 + lz), steel_dark)
	b.add_contact_shadow(g, Vector3(9.4, ly, 2.34), 0.72, 0.52)
	b.place_bespoke(g, "bespoke_tea_samovar", Vector3(9.4, ly + 0.76, 2.34), 0.64, PI)
	for k in range(3):
		var sp: Dictionary = _mk_puff_mesh(g, Vector3(9.4 + (float(k) - 1.0) * 0.06, ly + 1.44, 2.34), 0.070, Color(0.90, 0.92, 0.94, 0.34))
		sp["phase"] = float(k) * 0.33
		sp["fx_key"] = "rear_tea_samovar"
		_samovar_puffs.append(sp)

	# Salvage crates & barrels between samovar and aft brazier
	b.place_cc0(g, "int_crate_large", Vector3(11.1, ly, 2.55), 0.72, 0.22, Color("#5a4d42"), 0.35)
	b.place_cc0(g, "int_barrel", Vector3(11.9, ly, 2.62), 0.80, 0.0, Color("#52453c"), 0.40)

	# Side floor runner under -Z bunk walkway (stays outside central aisle [-0.95, 0.95]!)
	b.place_cc0(g, "int_rug_rect", Vector3(7.2, ly + 0.025, -1.78), 0.025, 0.0, Color("#52322b"), 0.72)

	# --- UPPER DECK ---
	for bx in [3.0, 10.6, 14.8]:
		b.place_cc0(g, "int_bed_bunk", Vector3(bx, uy, 2.46), 1.85, 0.0, Color("#504644"), 0.50)
		b.add_box(g, Vector3(0.68, 0.06, 0.58), Vector3(bx, uy + 1.32, 2.40), _mat_blanket_a if bx > 9.0 else _mat_blanket_b)

	b.place_cc0(g, "int_chest", Vector3(5.0, uy, 2.55), 0.58, 0.14, Color("#4e3e34"), 0.35)
	b.place_cc0(g, "int_cardboard_box", Vector3(12.8, uy, 2.60), 0.52, -0.28, Color("#5e5042"), 0.30)

	# Warm floor lamp with animated dimmer/flare
	b.place_cc0(g, "int_lamp_floor", Vector3(8.6, uy, 2.62), 1.48, 0.0)
	var lamp_mat: StandardMaterial3D = _mk_emissive(Color(1.0, 0.76, 0.42), 1.05)
	b.add_cyl(g, 0.16, 0.22, 0.20, Vector3(8.6, uy + 1.38, 2.62), lamp_mat, Vector3.ZERO, 10)
	_lamp_glows.append({"mat": lamp_mat, "base_e": 1.05, "fx_key": "rear_work_lamp", "phase": 0.7})

	# Benches & upper deck coal brazier (-Z side, clear of ladder 15.12)
	for bx in [3.8, 8.0]:
		if b.is_ladder_clear(bx, -2.42, ci):
			b.place_cc0(g, "int_bench", Vector3(bx, uy, -2.42), 0.56, PI, Color("#52443a"), 0.45)
	if b.is_ladder_clear(11.4, -2.02, ci):
		_place_brazier(g, b, Vector3(11.4, uy, -2.02), "rear_brazier_up", 3.1)

	# Subtle brass hanging rail for drying clothes along upper +Z eaves
	b.add_cyl(g, 0.018, 0.018, 4.4, Vector3(8.6, uy + 2.38, 2.95), brass, Vector3(0.0, 0.0, PI * 0.5), 8)


func _place_brazier(g: Node3D, b, pos: Vector3, fx_key: String, phase: float) -> void:
	b.place_bespoke(g, "bespoke_coal_brazier", pos, 0.85, 0.0)
	var ember_mat: StandardMaterial3D = _mk_emissive(Color(1.0, 0.46, 0.14), 1.35)
	b.add_cyl(g, 0.19, 0.18, 0.05, pos + Vector3(0.0, 0.74, 0.0), ember_mat, Vector3.ZERO, 10)
	var embers: Array[Dictionary] = []
	for k in range(3):
		var em: Dictionary = _mk_ember_puff(g, pos + Vector3((float(k) - 1.0) * 0.08, 0.84, 0.0), 0.030)
		em["phase"] = phase + float(k) * 0.31
		embers.append(em)
	_brazier_glows.append({"mat": ember_mat, "base_e": 1.35, "fx_key": fx_key, "phase": phase, "embers": embers})


# ==============================================================================
# CAR 1: SECURITY — DETENTION
# Ladder bay on -Z at x = 2.88 (clear x > 4.23). Radiator at x = 6.2, z = +3.25.
# ==============================================================================
func _build_security(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var steel_dark: Material = b.get_mat("steel_dark")
	var steel_mid: Material = b.get_mat("steel_mid")

	# --- LOWER DECK ---
	# Bespoke biometric detention dossier terminal beside cell wing
	if b.is_ladder_clear(5.4, -2.10, ci):
		b.place_bespoke(g, "bespoke_cell_terminal", Vector3(5.4, ly, -2.10), 1.53, 0.0)
		var term_mat: StandardMaterial3D = _mk_emissive(Color(0.32, 0.82, 0.94), 1.15)
		b.add_box(g, Vector3(0.38, 0.04, 0.03), Vector3(5.4, ly + 1.44, -1.82), term_mat)
		_sec_monitors.append({"mat": term_mat, "base_col": Color(0.32, 0.82, 0.94), "base_e": 1.15, "fx_key": "sec_cell_terminal", "phase": 0.2})

	# Barred detention cells on -Z with numbered cell plates
	var cell_xs: Array[float] = [9.0, 13.6]
	for idx_c in range(cell_xs.size()):
		var bx: float = cell_xs[idx_c]
		if not b.is_ladder_clear(bx, -2.55, ci):
			continue
		b.place_cc0(g, "int_bed_single", Vector3(bx, ly, -2.56), 0.68, PI * 0.5, Color("#566068"), 0.55)
		for bar_i in range(5):
			var lx: float = bx - 1.10 + float(bar_i) * 0.55
			b.add_cyl(g, 0.03, 0.03, 2.55, Vector3(lx, ly + 1.28, -1.68), steel_mid, Vector3.ZERO, 6)
		b.add_box(g, Vector3(2.40, 0.09, 0.11), Vector3(bx, ly + 2.52, -1.68), steel_dark)
		# Cell number plate
		b.add_box(g, Vector3(0.76, 0.22, 0.04), Vector3(bx, ly + 2.66, -1.61), _mat_cell_plate)
		var cl: Label3D = b.add_label3d(g, "CELL 0%d" % (idx_c + 1), Vector3(bx, ly + 2.66, -1.58), 26, Color(0.84, 0.90, 0.94))
		cl.rotation = Vector3.ZERO

	# +Z checkpoint console (clear of radiator at x = 6.2, z = 3.25)
	b.place_cc0(g, "int_desk_console", Vector3(4.5, ly, 2.52), 1.15, -PI * 0.5, Color("#3a4856"), 0.40)
	b.place_cc0(g, "int_chair_desk", Vector3(4.5, ly, 1.56), 0.94, 0.0)
	var chk_mat: StandardMaterial3D = _mk_emissive(Color(0.32, 0.80, 0.92), 1.05)
	b.add_box(g, Vector3(1.10, 0.12, 0.05), Vector3(4.5, ly + 2.18, 3.30), chk_mat)
	_sec_monitors.append({"mat": chk_mat, "base_col": Color(0.32, 0.80, 0.92), "base_e": 1.05, "fx_key": "sec_checkpoint_console", "phase": 1.4})

	# Secondary monitor desk, locker cabinet, bespoke armory rack & steel crate
	b.place_cc0(g, "int_desk_screen", Vector3(9.0, ly, 2.52), 1.20, -PI * 0.5)
	b.place_cc0(g, "int_cabinet", Vector3(11.4, ly, 2.62), 1.18, PI, Color("#34404a"), 0.55)
	b.place_bespoke(g, "bespoke_armory_rack", Vector3(13.8, ly, 2.42), 1.72, PI)
	var arm_mat: StandardMaterial3D = _mk_emissive(Color(0.90, 0.34, 0.24), 0.95)
	b.add_box(g, Vector3(0.14, 0.045, 0.04), Vector3(13.8, ly + 1.66, 2.12), arm_mat)
	_sec_monitors.append({"mat": arm_mat, "base_col": Color(0.90, 0.34, 0.24), "base_e": 0.95, "fx_key": "sec_armory_rack", "phase": 2.7})
	b.place_cc0(g, "int_crate_large", Vector3(15.4, ly, 2.55), 0.78, 0.0, Color("#36424c"), 0.55)

	# --- UPPER DECK ---
	# Briefing tables + chairs
	for bx in [4.6, 13.4]:
		b.place_cc0(g, "int_table", Vector3(bx, uy, 2.28), 0.78, 0.0, Color("#3e4852"), 0.50)
		b.place_cc0(g, "int_chair_desk", Vector3(bx - 0.62, uy, 1.56), 0.94, 0.22)
		b.place_cc0(g, "int_chair_desk", Vector3(bx + 0.62, uy, 1.56), 0.94, -0.22)
	b.place_cc0(g, "int_comms_rig", Vector3(9.4, uy, 2.56), 1.56, -PI * 0.5)
	var comms_mat: StandardMaterial3D = _mk_emissive(Color(1.0, 0.72, 0.34), 0.95)
	b.add_box(g, Vector3(1.12, 0.12, 0.05), Vector3(9.4, uy + 2.18, 3.30), comms_mat)
	_sec_monitors.append({"mat": comms_mat, "base_col": Color(1.0, 0.72, 0.34), "base_e": 0.95, "fx_key": "sec_comms_rig", "phase": 3.5})

	# Archive bookcase, bench & crate on -Z (clear of ladder x = 2.88)
	if b.is_ladder_clear(9.2, -2.72, ci):
		b.place_cc0(g, "int_bookcase_wide", Vector3(9.2, uy, -2.72), 1.85, 0.0, Color("#3e464e"), 0.50)
	if b.is_ladder_clear(13.4, -2.48, ci):
		b.place_cc0(g, "int_bench", Vector3(13.4, uy, -2.48), 0.56, PI, Color("#3c444c"), 0.45)
	if b.is_ladder_clear(15.0, -2.55, ci):
		b.place_cc0(g, "int_crate_large", Vector3(15.0, uy, -2.55), 0.72, -0.18, Color("#3a4650"), 0.50)


# ==============================================================================
# CAR 2: RESIDENTIAL — THE COMMONS
# Ladder bay on -Z at x = 15.12 (clear x < 13.77). Radiator at x = 6.2, z = +3.25.
# ==============================================================================
func _build_residential(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	# --- LOWER DECK ---
	# Communal soup kitchen dining tables (+Z)
	for bx in [3.8, 8.2, 12.6]:
		b.place_cc0(g, "int_table", Vector3(bx, ly, 2.34), 0.78, 0.0, Color("#6e5440"), 0.35)
		b.place_cc0(g, "int_chair", Vector3(bx - 0.55, ly, 1.62), 0.86, 0.0)
		b.place_cc0(g, "int_chair", Vector3(bx + 0.55, ly, 1.62), 0.86, 0.0)
		b.place_cc0(g, "int_bowl_soup", Vector3(bx - 0.28, ly + 0.78, 2.26), 0.18, 0.0)
		b.place_cc0(g, "int_bread", Vector3(bx + 0.34, ly + 0.78, 2.38), 0.16, 0.35)

	# Kitchen line on -Z: stove, kettle pickup counter, bespoke ration cauldron, cozy lounge
	b.place_cc0(g, "int_stove", Vector3(3.6, ly, -2.62), 1.05, 0.0)
	if b.is_ladder_clear(6.2, -2.64, ci):
		b.place_cc0(g, "int_counter", Vector3(6.2, ly, -2.64), 0.96, 0.0)
		b.place_cc0(g, "int_pot_stew", Vector3(6.2, ly + 0.96, -2.56), 0.38, 0.0)
	if b.is_ladder_clear(8.8, -2.32, ci):
		b.place_bespoke(g, "bespoke_ration_cauldron", Vector3(8.8, ly, -2.32), 1.18, 0.0)
		for k in range(4):
			var sp: Dictionary = _mk_puff_mesh(g, Vector3(8.8 + (float(k) - 1.5) * 0.12, ly + 1.24, -2.32), 0.11, Color(0.92, 0.92, 0.90, 0.34))
			sp["phase"] = float(k) * 0.25
			sp["fx_key"] = "res_cauldron_ladle"
			_cauldron_puffs.append(sp)
	if b.is_ladder_clear(11.8, -2.46, ci):
		b.place_cc0(g, "int_sofa", Vector3(11.8, ly, -2.46), 0.88, 0.0, Color("#5c4438"), 0.45)
	if b.is_ladder_clear(13.2, -2.58, ci):
		b.place_cc0(g, "int_lamp_floor", Vector3(13.2, ly, -2.58), 1.54, 0.0)
		var lmat: StandardMaterial3D = _mk_emissive(Color(1.0, 0.78, 0.44), 1.05)
		b.add_cyl(g, 0.16, 0.22, 0.20, Vector3(13.2, ly + 1.44, -2.58), lmat, Vector3.ZERO, 10)
		_lamp_glows.append({"mat": lmat, "base_e": 1.05, "fx_key": "res_lounge_lamp", "phase": 1.8})

	# Warm rug strictly on +Z side under dining tables (central aisle stays clear!)
	b.place_cc0(g, "int_rug_rect", Vector3(8.2, ly + 0.025, 1.88), 0.025, 0.0, Color("#684e3c"), 0.55)

	# --- UPPER DECK ---
	# Family bunk & linen cabinet (+Z, keeping radiator bay x in [5.4, 7.0] clear!)
	b.place_cc0(g, "int_bed_bunk", Vector3(3.2, uy, 2.46), 1.85, 0.0, Color("#5a4a3c"), 0.35)
	b.add_box(g, Vector3(0.68, 0.06, 0.60), Vector3(3.2, uy + 1.32, 2.40), _mat_blanket_b)
	b.place_cc0(g, "int_cabinet", Vector3(4.9, uy, 2.56), 0.94, PI, Color("#5c4838"), 0.35)

	# Ana's schoolroom desks (+Z)
	for bx in [8.6, 11.4, 14.2]:
		b.place_cc0(g, "int_desk", Vector3(bx, uy, 2.32), 0.76, PI)
		b.place_cc0(g, "int_chair", Vector3(bx, uy, 1.60), 0.84, 0.0)
	b.place_cc0(g, "int_plant_small", Vector3(15.5, uy, 2.62), 0.62, 0.0)

	# Bookcase, bespoke tilted school globe & Ana's "THE WORLD" chalkboard (-Z, clear of ladder 15.12!)
	if b.is_ladder_clear(4.6, -2.72, ci):
		b.place_cc0(g, "int_bookcase_open", Vector3(4.6, uy, -2.72), 1.82, 0.0, Color("#5a4434"), 0.35)
	if b.is_ladder_clear(9.2, -2.28, ci):
		_school_globe = b.place_bespoke(g, "bespoke_school_globe", Vector3(9.2, uy, -2.28), 1.26, 0.35)
	if b.is_ladder_clear(11.8, -3.20, ci):
		b.add_box(g, Vector3(2.86, 1.38, 0.06), Vector3(11.8, uy + 1.48, -3.34), _mat_chalk_frame)
		b.add_box(g, Vector3(2.68, 1.22, 0.08), Vector3(11.8, uy + 1.48, -3.30), _mat_chalkboard)
		var lbl: Label3D = b.add_label3d(g, "THE WORLD", Vector3(11.8, uy + 1.56, -3.22), 34, Color(0.84, 0.94, 0.86))
		lbl.rotation = Vector3.ZERO
		var sub: Label3D = b.add_label3d(g, "BEFORE THE FREEZE · 7 CONTINENTS", Vector3(11.8, uy + 1.24, -3.22), 16, Color(0.72, 0.86, 0.74))
		sub.rotation = Vector3.ZERO


# ==============================================================================
# CAR 3: ENGINEERING — WORKSHOPS
# Ladder bay on -Z at x = 2.88 (clear x > 4.23).
# Log screen at (9.0, -3.22) floor 0 kept clear! Radiator at x = 6.2, z = +3.25.
# ==============================================================================
func _build_engineering(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var steel_dark: Material = b.get_mat("steel_dark")
	var brass: Material = b.get_mat("brass")
	var copper: Material = b.get_mat("copper")

	# --- LOWER DECK ---
	# Guild workshops (+Z, keeping radiator bay x in [5.4, 7.0] clear!)
	b.place_cc0(g, "int_workbench", Vector3(2.8, ly, 2.52), 1.02, -PI * 0.5)
	b.place_bespoke(g, "bespoke_turret_lathe", Vector3(4.6, ly, 2.36), 1.20, 0.0)
	_eng_lathe_glow = _mk_emissive(Color(0.95, 0.68, 0.24), 0.75)
	b.add_box(g, Vector3(0.14, 0.05, 0.04), Vector3(4.6, ly + 1.06, 2.02), _eng_lathe_glow)

	b.place_cc0(g, "int_anvil_bench", Vector3(7.8, ly, 2.52), 1.02, -PI * 0.5)
	b.place_cc0(g, "int_machine", Vector3(10.2, ly, 2.50), 1.54, PI)
	b.place_bespoke(g, "bespoke_welding_rig", Vector3(12.6, ly, 2.32), 1.28, -PI * 0.35)
	_eng_weld_glow = _mk_emissive(Color(0.42, 0.88, 1.0), 0.0)
	_eng_weld_flash = b.add_cyl(g, 0.08, 0.08, 0.16, Vector3(12.45, ly + 0.92, 2.02), _eng_weld_glow, Vector3.ZERO, 8)
	_eng_weld_flash.visible = false
	b.place_cc0(g, "int_barrel", Vector3(14.6, ly, 2.60), 0.88, 0.0, Color("#4a5258"), 0.35)

	# Spare crate on -Z (clear of ladder 2.88 and log screen 9.0!)
	if b.is_ladder_clear(6.2, -2.56, ci):
		b.place_cc0(g, "int_crate_large", Vector3(6.2, ly, -2.56), 0.78, 0.14)

	# Spinning brass bogie-actuator flywheel test rig at x = 12.6, z = -2.42 (leaves log screen 9.0 open!)
	var fw_x: float = 12.6
	if b.is_ladder_clear(fw_x, -2.42, ci):
		b.add_box(g, Vector3(1.80, 0.62, 1.30), Vector3(fw_x, ly + 0.31, -2.42), steel_dark)
		b.add_contact_shadow(g, Vector3(fw_x, ly, -2.42), 1.02, 0.76)
		_eng_flywheel = Node3D.new()
		_eng_flywheel.position = Vector3(fw_x, ly + 1.18, -2.38)
		g.add_child(_eng_flywheel)
		var fw_t := MeshInstance3D.new()
		var tm := TorusMesh.new()
		tm.inner_radius = 0.44
		tm.outer_radius = 0.58
		fw_t.mesh = tm
		fw_t.material_override = brass
		fw_t.rotation.x = PI * 0.5
		fw_t.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_eng_flywheel.add_child(fw_t)
		b.add_box(_eng_flywheel, Vector3(0.96, 0.10, 0.10), Vector3.ZERO, copper)
		b.add_box(_eng_flywheel, Vector3(0.10, 0.96, 0.10), Vector3.ZERO, copper)

	if b.is_ladder_clear(15.0, -2.58, ci):
		b.place_cc0(g, "int_crate_large", Vector3(15.0, ly, -2.58), 0.80, -0.15)

	# Overhead copper steam pipes running along -Z upper eaves (above log screen!)
	for py in [ly + 2.52, uy + 2.52]:
		b.add_cyl(g, 0.085, 0.085, 13.8, Vector3(9.4, py, -3.24), copper, Vector3(0.0, 0.0, PI * 0.5), 10)

	# --- UPPER DECK ---
	b.place_cc0(g, "int_desk_console", Vector3(4.4, uy, 2.56), 1.12, -PI * 0.5)
	b.place_cc0(g, "int_desk_screen", Vector3(8.6, uy, 2.56), 1.24, -PI * 0.5)
	b.place_cc0(g, "int_chair_desk", Vector3(8.6, uy, 1.58), 0.94, 0.0)
	b.place_cc0(g, "int_bookcase_wide", Vector3(13.2, uy, 2.70), 1.82, PI, Color("#4a5258"), 0.50)

	# Upper -Z: parts chest, comms rig, barrel (clear of ladder 2.88)
	if b.is_ladder_clear(5.8, -2.58, ci):
		b.place_cc0(g, "int_chest", Vector3(5.8, uy, -2.58), 0.62, 0.0)
	if b.is_ladder_clear(12.4, -2.58, ci):
		b.place_cc0(g, "int_comms_rig", Vector3(12.4, uy, -2.58), 1.55, PI * 0.5)
	if b.is_ladder_clear(14.6, -2.60, ci):
		b.place_cc0(g, "int_barrel", Vector3(14.6, uy, -2.60), 0.84, 0.0, Color("#4a5056"), 0.35)


# ==============================================================================
# CAR 4: INDUSTRIAL — RECYCLING & ROXY'S BAZAAR
# Ladder bay on -Z at x = 15.12 (clear x < 13.77).
# Log screen at (9.0, -3.22) floor 0 kept clear! Radiator at x = 6.2, z = +3.25.
# ==============================================================================
func _build_industrial(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var steel_dark: Material = b.get_mat("steel_dark")
	var steel_mid: Material = b.get_mat("steel_mid")
	var brass: Material = b.get_mat("brass")

	# --- LOWER DECK ---
	# Conveyor sorting line (+Z, keeping radiator bay x in [5.4, 7.0] clear!)
	b.place_cc0(g, "int_conveyor", Vector3(4.4, ly, 2.38), 0.85, 0.0)
	_ind_conveyor_beacon = _mk_emissive(Color(1.0, 0.66, 0.20), 0.90)
	b.add_cyl(g, 0.075, 0.075, 0.14, Vector3(4.4, ly + 1.02, 2.02), _ind_conveyor_beacon, Vector3.ZERO, 8)
	b.place_cc0(g, "int_hopper", Vector3(10.6, ly, 2.46), 1.88, 0.0)
	b.place_cc0(g, "int_machine_win", Vector3(13.8, ly, 2.50), 1.66, PI)

	# Glowing smelting furnace moved to x = 5.4, z = -2.42 so log screen (9.0, -3.22) is wide open!
	if b.is_ladder_clear(2.8, -2.58, ci):
		b.place_cc0(g, "int_barrel", Vector3(2.8, ly, -2.58), 0.86, 0.0)
	if b.is_ladder_clear(5.4, -2.42, ci):
		b.add_box(g, Vector3(2.25, 2.10, 1.56), Vector3(5.4, ly + 1.05, -2.44), steel_dark)
		b.add_contact_shadow(g, Vector3(5.4, ly, -2.44), 1.28, 0.92)
		_ind_furnace_mat = _mk_emissive(Color(1.0, 0.44, 0.12), 1.45)
		b.add_box(g, Vector3(1.42, 0.92, 0.08), Vector3(5.4, ly + 0.92, -1.62), _ind_furnace_mat)
		b.add_cyl(g, 0.24, 0.34, 0.82, Vector3(5.4, ly + 2.38, -2.44), steel_mid)

	# Bespoke slag crucible foundry rig at x = 12.0, z = -2.36 (clear of log screen 9.0 & ladder 15.12!)
	if b.is_ladder_clear(12.0, -2.36, ci):
		b.place_bespoke(g, "bespoke_slag_crucible", Vector3(12.0, ly, -2.36), 1.32, 0.0)
		_ind_crucible_mat = _mk_emissive(Color(1.0, 0.50, 0.14), 1.55)
		b.add_cyl(g, 0.24, 0.22, 0.05, Vector3(12.0, ly + 0.94, -2.36), _ind_crucible_mat, Vector3.ZERO, 12)
		for k in range(3):
			var em: Dictionary = _mk_ember_puff(g, Vector3(12.0 + (float(k) - 1.0) * 0.09, ly + 1.06, -2.36), 0.036)
			em["phase"] = 1.2 + float(k) * 0.33
			_ind_crucible_puffs.append(em)

	# --- UPPER DECK: ROXY'S INDEPENDENT MARKET BAZAAR ---
	for bx in [4.2, 13.2]:
		b.place_cc0(g, "int_table", Vector3(bx, uy, 2.34), 0.78, 0.0, Color("#6b4a3a"), 0.45)
		b.place_cc0(g, "int_chest", Vector3(bx - 0.62, uy + 0.78, 2.34), 0.36, 0.20)
		b.place_cc0(g, "int_wine_red", Vector3(bx + 0.44, uy + 0.78, 2.26), 0.34, 0.0)

	# Hero bespoke bazaar stall centered on +Z (native 1.84x2.04x1.08)
	b.place_bespoke(g, "bespoke_bazaar_stall", Vector3(8.8, uy, 2.30), 2.04, PI)
	# Swaying amber lantern just below front canopy eaves
	_bazaar_lantern_pivot = Node3D.new()
	_bazaar_lantern_pivot.position = Vector3(8.8, uy + 1.98, 1.72)
	g.add_child(_bazaar_lantern_pivot)
	b.add_cyl(_bazaar_lantern_pivot, 0.012, 0.012, 0.24, Vector3(0.0, -0.12, 0.0), brass, Vector3.ZERO, 6)
	_bazaar_lantern_mat = _mk_emissive(Color(1.0, 0.74, 0.30), 1.35)
	b.add_cyl(_bazaar_lantern_pivot, 0.075, 0.085, 0.18, Vector3(0.0, -0.28, 0.0), _bazaar_lantern_mat, Vector3.ZERO, 8)
	b.add_cyl(_bazaar_lantern_pivot, 0.11, 0.04, 0.05, Vector3(0.0, -0.18, 0.0), steel_dark, Vector3.ZERO, 8)

	# Side runner under bazaar stalls (stays outside central aisle [-0.95, 0.95]!)
	b.place_cc0(g, "int_rug_rect", Vector3(8.8, uy + 0.025, 1.88), 0.025, 0.0, Color("#76303e"), 0.75)

	# Crimson lounge sofa & smuggling crates on -Z (clear of ladder 15.12)
	if b.is_ladder_clear(5.2, -2.48, ci):
		b.place_cc0(g, "int_sofa", Vector3(5.2, uy, -2.48), 0.88, 0.0, Color("#6a2c3a"), 0.60)
	if b.is_ladder_clear(10.6, -2.58, ci):
		b.place_cc0(g, "int_cardboard_box", Vector3(10.6, uy, -2.58), 0.56, 0.30)
	if b.is_ladder_clear(12.4, -2.62, ci):
		b.place_cc0(g, "int_lamp_floor", Vector3(12.4, uy, -2.62), 1.48, 0.0)


# ==============================================================================
# PER-FRAME ANIMATIONS & FX BURSTS
# ==============================================================================
func update_car_animations(gs, dt: float, t: float) -> void:
	# Tick down active FX burst timers
	if not _fx_timers.is_empty():
		var expired: Array[String] = []
		for k in _fx_timers.keys():
			var left: float = float(_fx_timers[k]) - dt
			if left <= 0.0:
				expired.append(String(k))
			else:
				_fx_timers[k] = left
		for k in expired:
			_fx_timers.erase(k)

	var throttle_v: float = 1.0
	if gs != null and ("throttle_cur" in gs):
		throttle_v = float(gs.throttle_cur)

	# 1. Rear flickering coal braziers + rising embers
	for br in _brazier_glows:
		var fk: String = String(br["fx_key"])
		var boost: float = clampf(float(_fx_timers.get(fk, 0.0)) / 2.2, 0.0, 1.0)
		var ph: float = float(br["phase"])
		var flicker: float = sin(t * 7.5 + ph) * 0.14 + sin(t * 13.2 + ph * 1.9) * 0.09
		(br["mat"] as StandardMaterial3D).emission_energy_multiplier = float(br["base_e"]) + flicker + boost * 1.25
		for em in br["embers"]:
			var node: MeshInstance3D = em["node"]
			var eph: float = fposmod(t * (0.65 + boost * 0.85) + float(em["phase"]), 1.0)
			var bp: Vector3 = em["base_pos"]
			node.position = Vector3(bp.x + sin(t * 3.1 + float(em["phase"]) * 6.0) * 0.07, bp.y + eph * (0.48 + boost * 0.35), bp.z)
			node.scale = Vector3.ONE * (1.0 - eph * 0.72) * (1.0 + boost * 0.5)
			(em["mat"] as StandardMaterial3D).albedo_color.a = (1.0 - eph) * (0.72 + boost * 0.25)

	# 2. Rear tea samovar steam puffs
	_animate_steam_list(_samovar_puffs, t, 0.52, 0.38)

	# 3. Residential soup cauldron steam puffs
	_animate_steam_list(_cauldron_puffs, t, 0.44, 0.56)

	# 4. Warm floor lamps
	for lg in _lamp_glows:
		var boost_l: float = clampf(float(_fx_timers.get(String(lg["fx_key"]), 0.0)) / 2.0, 0.0, 1.0)
		var pulse_l: float = sin(t * 2.2 + float(lg["phase"])) * 0.08
		(lg["mat"] as StandardMaterial3D).emission_energy_multiplier = float(lg["base_e"]) + pulse_l + boost_l * 0.85

	# 5. Security monitors / terminals scanner flash
	for sm in _sec_monitors:
		var boost_s: float = clampf(float(_fx_timers.get(String(sm["fx_key"]), 0.0)) / 1.8, 0.0, 1.0)
		var pulse_s: float = sin(t * 3.4 + float(sm["phase"])) * 0.12
		var mat_s: StandardMaterial3D = sm["mat"]
		mat_s.emission_energy_multiplier = float(sm["base_e"]) + pulse_s + boost_s * 1.4
		if boost_s > 0.05:
			mat_s.emission = (sm["base_col"] as Color).lerp(Color(0.92, 0.98, 1.0), boost_s * 0.55)
		else:
			mat_s.emission = sm["base_col"]

	# 6. Residential school globe gentle sway + inspect spin
	if _school_globe != null:
		var g_boost: float = float(_fx_timers.get("res_school_globe", 0.0))
		if g_boost > 0.0:
			_school_globe.rotation.y += dt * (1.2 + g_boost * 2.2)
		else:
			_school_globe.rotation.y = 0.35 + sin(t * 0.45) * 0.06

	# 7. Engineering bogie flywheel scaled by throttle_cur (+ surge burst)
	if _eng_flywheel != null:
		var fw_boost: float = float(_fx_timers.get("eng_flywheel_dynamo", 0.0))
		_eng_flywheel.rotation.z -= dt * (1.2 + throttle_v * 4.5 + fw_boost * 3.8)

	# 8. Engineering turret lathe indicator surge
	if _eng_lathe_glow != null:
		var l_boost: float = clampf(float(_fx_timers.get("eng_turret_lathe", 0.0)) / 2.2, 0.0, 1.0)
		_eng_lathe_glow.emission_energy_multiplier = 0.72 + sin(t * (2.6 + l_boost * 12.0)) * 0.14 + l_boost * 1.25

	# 9. Engineering welding rig arc flash
	if _eng_weld_glow != null and _eng_weld_flash != null:
		var w_boost: float = float(_fx_timers.get("eng_welding_rig", 0.0))
		if w_boost > 0.0:
			var strobe: float = 0.5 + 0.5 * sin(t * 38.0)
			_eng_weld_flash.visible = strobe > 0.35
			_eng_weld_glow.emission_energy_multiplier = 2.0 + strobe * 1.6
		else:
			_eng_weld_flash.visible = false
			_eng_weld_glow.emission_energy_multiplier = 0.0

	# 10. Industrial smelting furnace pulse
	if _ind_furnace_mat != null:
		var f_boost: float = clampf(float(_fx_timers.get("ind_smelting_furnace", 0.0)) / 2.4, 0.0, 1.0)
		_ind_furnace_mat.emission_energy_multiplier = 1.40 + sin(t * 3.8) * 0.22 + f_boost * 1.15

	# 11. Industrial slag crucible molten glow & sparks
	if _ind_crucible_mat != null:
		var c_boost: float = clampf(float(_fx_timers.get("ind_crucible_pickup", 0.0)) / 2.0, 0.0, 1.0)
		_ind_crucible_mat.emission_energy_multiplier = 1.50 + sin(t * 4.5 + 0.6) * 0.25 + c_boost * 1.0
		for em in _ind_crucible_puffs:
			var node_c: MeshInstance3D = em["node"]
			var cph: float = fposmod(t * (0.58 + c_boost * 0.8) + float(em["phase"]), 1.0)
			var bpc: Vector3 = em["base_pos"]
			node_c.position = Vector3(bpc.x + sin(t * 2.8 + float(em["phase"]) * 5.0) * 0.09, bpc.y + cph * 0.56, bpc.z)
			node_c.scale = Vector3.ONE * (1.0 - cph * 0.65)
			(em["mat"] as StandardMaterial3D).albedo_color.a = (1.0 - cph) * (0.76 + c_boost * 0.2)

	# 12. Industrial conveyor beacon
	if _ind_conveyor_beacon != null:
		var cv_boost: float = clampf(float(_fx_timers.get("ind_conveyor_sort", 0.0)) / 2.0, 0.0, 1.0)
		_ind_conveyor_beacon.emission_energy_multiplier = 0.85 + sin(t * (3.0 + cv_boost * 10.0)) * 0.25 + cv_boost * 1.2

	# 13. Roxy's bazaar lantern sway
	if _bazaar_lantern_pivot != null:
		var b_boost: float = clampf(float(_fx_timers.get("ind_bazaar_stall", 0.0)) / 2.0, 0.0, 1.0) + clampf(float(_fx_timers.get("ind_bazaar_barter", 0.0)) / 2.0, 0.0, 1.0)
		_bazaar_lantern_pivot.rotation.z = sin(t * (1.45 + b_boost * 1.4)) * (0.06 + b_boost * 0.07)
		_bazaar_lantern_pivot.rotation.x = cos(t * 1.1) * 0.03
		if _bazaar_lantern_mat != null:
			_bazaar_lantern_mat.emission_energy_multiplier = 1.32 + sin(t * 2.6) * 0.12 + minf(b_boost, 1.0) * 0.9


func _animate_steam_list(list: Array[Dictionary], t: float, speed: float, rise_h: float) -> void:
	for sp in list:
		var fk: String = String(sp["fx_key"])
		var boost: float = clampf(float(_fx_timers.get(fk, 0.0)) / 2.2, 0.0, 1.0)
		var ph: float = fposmod(t * (speed + boost * 0.55) + float(sp["phase"]), 1.0)
		var bp: Vector3 = sp["base_pos"]
		var node: MeshInstance3D = sp["node"]
		node.position = Vector3(bp.x + sin(t * 1.9 + float(sp["phase"]) * 6.2) * 0.06, bp.y + ph * (rise_h + boost * 0.34), bp.z)
		node.scale = Vector3.ONE * (0.72 + ph * (0.95 + boost * 0.65))
		(sp["mat"] as StandardMaterial3D).albedo_color.a = sin(ph * PI) * (0.30 + boost * 0.28)


func trigger_prop_fx(prop_id: String, _gs) -> void:
	match prop_id:
		"rear_coal_brazier_lo", "rear_brazier_up", "rear_kettle_drop":
			_fx_timers[prop_id] = 2.6
		"rear_tea_samovar":
			_fx_timers["rear_tea_samovar"] = 2.4
		"rear_work_lamp":
			_fx_timers["rear_work_lamp"] = 2.0
		"sec_cell_terminal", "sec_checkpoint_console", "sec_armory_rack", "sec_comms_rig":
			_fx_timers[prop_id] = 2.0
		"res_cauldron_ladle", "res_kettle_pickup":
			_fx_timers["res_cauldron_ladle"] = 2.6
		"res_lounge_lamp":
			_fx_timers["res_lounge_lamp"] = 2.0
		"res_school_globe":
			_fx_timers["res_school_globe"] = 2.8
		"eng_turret_lathe":
			_fx_timers["eng_turret_lathe"] = 2.6
		"eng_welding_rig":
			_fx_timers["eng_welding_rig"] = 2.4
		"eng_flywheel_dynamo":
			_fx_timers["eng_flywheel_dynamo"] = 2.5
		"ind_conveyor_sort":
			_fx_timers["ind_conveyor_sort"] = 2.4
		"ind_smelting_furnace":
			_fx_timers["ind_smelting_furnace"] = 2.6
		"ind_crucible_pickup":
			_fx_timers["ind_crucible_pickup"] = 2.2
		"ind_bazaar_stall", "ind_bazaar_barter":
			_fx_timers[prop_id] = 2.2


# ==============================================================================
# SPATIAL INTERACTABLES (36 total across Cars 0-4, Lower & Upper Decks)
# Shared schema:
#   id, car, floor, local_x, local_z, stand_x, stand_z, prompt_y_off, radius,
#   prompt, mode, hold_sec, cooldown, sfx, carry_item, carry_label,
#   cost, gain, car_temp_boost, cond_gain, faction, flag, loco_delegate,
#   title, kicker, body, say
# ==============================================================================
static func get_interactables() -> Array[Dictionary]:
	return [
		# ---------------- REAR (Car 0: 7 interactables, 4 lower / 3 upper) ----------------
		{
			"id": "rear_coal_brazier_lo", "car": "rear", "floor": 0,
			"local_x": 4.9, "local_z": 2.02, "stand_x": 4.9, "stand_z": 1.32,
			"prompt_y_off": 1.35, "radius": 1.55,
			"prompt": "[E] Stoke Warming Brazier", "mode": "instant", "hold_sec": 0.0, "cooldown": 18.0,
			"sfx": "brazier", "carry_item": "", "carry_label": "",
			"cost": {"parts": 2}, "gain": {"morale": 3, "heat": 2}, "car_temp_boost": 3.5, "cond_gain": 0.0,
			"faction": {"rear": 2}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Embers roar to life in the perforated drum; cold fingers crowd around the heat.",
		},
		{
			"id": "rear_tea_samovar", "car": "rear", "floor": 0,
			"local_x": 9.4, "local_z": 2.34, "stand_x": 9.4, "stand_z": 1.42,
			"prompt_y_off": 1.72, "radius": 1.60,
			"prompt": "[E] Brew Samovar Tea", "mode": "instant", "hold_sec": 0.0, "cooldown": 20.0,
			"sfx": "bubble", "carry_item": "", "carry_label": "",
			"cost": {"water": 2}, "gain": {"morale": 4}, "car_temp_boost": 1.5, "cond_gain": 0.0,
			"faction": {"rear": 2}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Steam curls from the patched copper urn. Even watered birch-bark tea warms a crowd.",
		},
		{
			"id": "rear_kettle_drop", "car": "rear", "floor": 0,
			"local_x": 12.9, "local_z": 2.02, "stand_x": 12.9, "stand_z": 1.32,
			"prompt_y_off": 1.35, "radius": 1.65,
			"prompt": "[E] Deliver Hot Ration Kettle (+6 MOR, +3°C)", "mode": "deliver", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "bubble", "carry_item": "hot_ration_kettle", "carry_label": "Hot Ration Kettle",
			"cost": {}, "gain": {"morale": 6}, "car_temp_boost": 3.0, "cond_gain": 0.0,
			"faction": {"rear": 3, "commons": 2}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "The Rearborn gather shoulder-to-shoulder as steaming broth ladles out into tin mugs.",
		},
		{
			"id": "rear_mural_inspect", "car": "rear", "floor": 0,
			"local_x": 0.22, "local_z": 2.32, "stand_x": 1.65, "stand_z": 1.85,
			"prompt_y_off": 1.95, "radius": 1.85,
			"prompt": "[E] Inspect Green-Valley Mural", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "chalk", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 2}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"rear": 1}, "flag": "saw_rear_mural", "loco_delegate": "",
			"title": "The Valley Nobody Remembers",
			"kicker": "REAR BULKHEAD · COMMUNITY MURAL",
			"body": "Layer upon layer of chipped ration-tin pigment and soot wash cover the aft steel bulkhead. Sef insists the grass was brighter than this, though the children who keep repainting the hills have never stepped outside the snow-blind glass.",
			"say": "You trace the painted treeline. Someone has carefully freshened the sun with melted wax.",
		},
		{
			"id": "rear_bunk_footlocker", "car": "rear", "floor": 1,
			"local_x": 5.0, "local_z": 2.55, "stand_x": 5.0, "stand_z": 1.60,
			"prompt_y_off": 1.15, "radius": 1.60,
			"prompt": "[E] Inspect Bunk Footlocker", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "saw_rear_locker", "loco_delegate": "",
			"title": "Tin Token & Folded Chart",
			"kicker": "REAR UPPER · FAMILY FOOTLOCKER",
			"body": "Beneath folded wool rags sits a tarnished brass boarding token stamped 'CLASS 3 — PLATFORM B' alongside a graphite rubbing of the carriage coupling number. Whoever carved this memorized every rivet between here and the Engine.",
			"say": "You tuck the folded rubbing neatly back beneath the wool.",
		},
		{
			"id": "rear_work_lamp", "car": "rear", "floor": 1,
			"local_x": 8.6, "local_z": 2.62, "stand_x": 8.6, "stand_z": 1.60,
			"prompt_y_off": 1.85, "radius": 1.60,
			"prompt": "[E] Trim Warm Floor Lamp", "mode": "instant", "hold_sec": 0.0, "cooldown": 24.0,
			"sfx": "brazier", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 2}, "car_temp_boost": 1.0, "cond_gain": 0.0,
			"faction": {"rear": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "The filament steadies into a soft amber pool over the bunks.",
		},
		{
			"id": "rear_brazier_up", "car": "rear", "floor": 1,
			"local_x": 11.4, "local_z": -2.02, "stand_x": 11.4, "stand_z": -1.32,
			"prompt_y_off": 1.35, "radius": 1.55,
			"prompt": "[E] Stoke Upper Deck Brazier", "mode": "instant", "hold_sec": 0.0, "cooldown": 20.0,
			"sfx": "brazier", "carry_item": "", "carry_label": "",
			"cost": {"parts": 2}, "gain": {"morale": 2, "heat": 2}, "car_temp_boost": 2.5, "cond_gain": 0.0,
			"faction": {"rear": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Dry scrap catches quickly, pushing back the frost along the upper bunks.",
		},

		# ---------------- SECURITY (Car 1: 7 interactables, 4 lower / 3 upper) ----------------
		{
			"id": "sec_cell_terminal", "car": "security", "floor": 0,
			"local_x": 5.4, "local_z": -2.10, "stand_x": 5.4, "stand_z": -1.32,
			"prompt_y_off": 1.85, "radius": 1.60,
			"prompt": "[E] Inspect Biometric Dossier Terminal", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "scanner", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "saw_cell_dossier", "loco_delegate": "",
			"title": "Detention Roster — Override 04",
			"kicker": "SECURITY · BIOMETRIC PEDESTAL",
			"body": "Three Rearborn prisoners remain under administrative hold for 'corridor pass violations.' Buried at the bottom of the encrypted log is Captain Dara Okonkwo's personal override downgrading two sentences to kitchen work detail instead of cold-box isolation.",
			"say": "The terminal chimes softly and locks back to amber standby.",
		},
		{
			"id": "sec_cell_bars", "car": "security", "floor": 0,
			"local_x": 9.0, "local_z": -1.68, "stand_x": 9.0, "stand_z": -1.15,
			"prompt_y_off": 2.15, "radius": 1.65,
			"prompt": "[E] Inspect Cell 01 Bars", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "valve", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "saw_cell_bars", "loco_delegate": "",
			"title": "Revolutions Scratched in Steel",
			"kicker": "SECURITY · CELL BLOCK 01",
			"body": "Hundreds of fine vertical tallies are scored into the cold paint behind the inner bar. Every seventh stroke is crossed neatly — someone inside was counting continents passing beyond the sealed outer shutters.",
			"say": "The steel hums faintly with the vibration of the bogies below.",
		},
		{
			"id": "sec_checkpoint_console", "car": "security", "floor": 0,
			"local_x": 4.5, "local_z": 2.52, "stand_x": 4.5, "stand_z": 1.38,
			"prompt_y_off": 1.65, "radius": 1.65,
			"prompt": "[E] Cycle Checkpoint Monitors", "mode": "instant", "hold_sec": 0.0, "cooldown": 22.0,
			"sfx": "scanner", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 3}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"directorate": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Coupling cameras snap cleanly through green checkpoints down the forward spine.",
		},
		{
			"id": "sec_armory_rack", "car": "security", "floor": 0,
			"local_x": 13.8, "local_z": 2.42, "stand_x": 13.8, "stand_z": 1.42,
			"prompt_y_off": 2.22, "radius": 1.60,
			"prompt": "[E] Inspect Armory Riot Rack", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "valve", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"directorate": 1}, "flag": "saw_armory_rack", "loco_delegate": "",
			"title": "Missing Stun-Baton Cells",
			"kicker": "SECURITY · CAGED ARMORY",
			"body": "Half the riot shields still bear frost-blistered dents from the Year 14 uprising. The numbered chalk ledger clipped to the cage lists four high-capacity battery packs signed out to 'Maintenance' three nights ago — with no Guild countersignature.",
			"say": "You lock the steel mesh carefully back on its brass hasp.",
		},
		{
			"id": "sec_briefing_table", "car": "security", "floor": 1,
			"local_x": 4.6, "local_z": 2.28, "stand_x": 4.6, "stand_z": 1.28,
			"prompt_y_off": 1.35, "radius": 1.65,
			"prompt": "[E] Review Patrol Roster", "mode": "instant", "hold_sec": 0.0, "cooldown": 24.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 2, "morale": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"directorate": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "You trim redundant checkpoints from the night rota; guards nod quietly.",
		},
		{
			"id": "sec_archive_bookcase", "car": "security", "floor": 1,
			"local_x": 9.2, "local_z": -2.72, "stand_x": 9.2, "stand_z": -1.48,
			"prompt_y_off": 2.15, "radius": 1.70,
			"prompt": "[E] Inspect Security Archive", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "saw_sec_archive", "loco_delegate": "",
			"title": "Executive Seal Incident — Redacted",
			"kicker": "SECURITY UPPER · INCIDENT BINDERS",
			"body": "Two inches of carbon-copied corridor reports sit bound in black wire. The night the Executive council died, every camera between carriages 08 and 10 dropped offline for eleven minutes — right after a manual pressure-purge alarm was cleared from the inside.",
			"say": "You slide the cracked binder back behind the metal shelf stop.",
		},
		{
			"id": "sec_comms_rig", "car": "security", "floor": 1,
			"local_x": 9.4, "local_z": 2.56, "stand_x": 9.4, "stand_z": 1.48,
			"prompt_y_off": 1.92, "radius": 1.65,
			"prompt": "[E] Ping Bulkhead Relay Comms", "mode": "instant", "hold_sec": 0.0, "cooldown": 20.0,
			"sfx": "scanner", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 2}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "All nine coupling relays echo back crisp green carrier tones.",
		},

		# ---------------- RESIDENTIAL (Car 2: 7 interactables, 4 lower / 3 upper) ----------------
		{
			"id": "res_cauldron_ladle", "car": "residential", "floor": 0,
			"local_x": 8.8, "local_z": -2.32, "stand_x": 8.8, "stand_z": -1.35,
			"prompt_y_off": 1.62, "radius": 1.65,
			"prompt": "Hold [E] Stir & Ladle Ration Cauldron", "mode": "hold", "hold_sec": 2.2, "cooldown": 24.0,
			"sfx": "bubble", "carry_item": "", "carry_label": "",
			"cost": {"food": 2}, "gain": {"morale": 6}, "car_temp_boost": 2.0, "cond_gain": 0.0,
			"faction": {"commons": 3, "rear": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "You dish thick hot barley broth into tin bowls until the queue loosens into laughter.",
		},
		{
			"id": "res_kettle_pickup", "car": "residential", "floor": 0,
			"local_x": 6.2, "local_z": -2.56, "stand_x": 6.2, "stand_z": -1.38,
			"prompt_y_off": 1.60, "radius": 1.65,
			"prompt": "[E] Pick Up Hot Ration Kettle", "mode": "pickup", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "bubble", "carry_item": "hot_ration_kettle", "carry_label": "Hot Ration Kettle",
			"cost": {}, "gain": {}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "You lift the insulated stew kettle. Deliver it to Rear's hearth or Engineering's crew.",
		},
		{
			"id": "res_soup_table", "car": "residential", "floor": 0,
			"local_x": 8.2, "local_z": 2.34, "stand_x": 8.2, "stand_z": 1.32,
			"prompt_y_off": 1.35, "radius": 1.60,
			"prompt": "[E] Share Bowl at Commons Table", "mode": "instant", "hold_sec": 0.0, "cooldown": 20.0,
			"sfx": "bubble", "carry_item": "", "carry_label": "",
			"cost": {"food": 1}, "gain": {"morale": 3}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"commons": 2}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Five minutes sitting with the families steadies the whole room.",
		},
		{
			"id": "res_lounge_lamp", "car": "residential", "floor": 0,
			"local_x": 13.2, "local_z": -2.58, "stand_x": 13.2, "stand_z": -1.38,
			"prompt_y_off": 1.90, "radius": 1.60,
			"prompt": "[E] Warm Lounge Reading Lamp", "mode": "instant", "hold_sec": 0.0, "cooldown": 22.0,
			"sfx": "brazier", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 2}, "car_temp_boost": 1.5, "cond_gain": 0.0,
			"faction": {}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Golden light spreads across the worn sofa and a stack of dog-eared paperbacks.",
		},
		{
			"id": "res_family_cabinet", "car": "residential", "floor": 1,
			"local_x": 4.9, "local_z": 2.56, "stand_x": 4.9, "stand_z": 1.48,
			"prompt_y_off": 1.42, "radius": 1.60,
			"prompt": "[E] Tidy Community Linen Chest", "mode": "instant", "hold_sec": 0.0, "cooldown": 25.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 2, "order": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"commons": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Freshly mended blankets are stacked by bunk number.",
		},
		{
			"id": "res_school_globe", "car": "residential", "floor": 1,
			"local_x": 9.2, "local_z": -2.28, "stand_x": 9.2, "stand_z": -1.35,
			"prompt_y_off": 1.75, "radius": 1.60,
			"prompt": "[E] Spin & Inspect School Globe", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 2}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"commons": 1}, "flag": "saw_school_globe", "loco_delegate": "",
			"title": "A Blue Planet in Brass Rings",
			"kicker": "RESIDENTIAL UPPER · ANA'S SCHOOLROOM",
			"body": "The meridian band is rubbed bright where tiny fingers trace the red wax line of the 4,100 km transcontinental loop. Beneath the faded varnish, oceans are still deep sapphire and forests still green.",
			"say": "The globe spins softly on its brass pivot, whispering across the quiet room.",
		},
		{
			"id": "res_chalkboard", "car": "residential", "floor": 1,
			"local_x": 11.8, "local_z": -3.22, "stand_x": 11.8, "stand_z": -1.55,
			"prompt_y_off": 2.05, "radius": 1.95,
			"prompt": "[E] Read \"THE WORLD\" Chalkboard", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "chalk", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 2}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"commons": 1}, "flag": "saw_world_chalkboard", "loco_delegate": "",
			"title": "Ana's Geography Lesson",
			"kicker": "RESIDENTIAL UPPER · CHALKBOARD",
			"body": "Chalk dust spells out the seven continents in careful block script, with tiny arrows pointing toward 'RAIN', 'SUMMER', and 'GRASS'. Beneath the ledge, children have drawn our train crossing the equator under a bright yellow sun.",
			"say": "You wipe a stray smudge below the chalk ledge and smile.",
		},

		# ---------------- ENGINEERING (Car 3: 8 interactables, 5 lower / 3 upper) ----------------
		{
			"id": "eng_kettle_delivery", "car": "engineering", "floor": 0,
			"local_x": 2.8, "local_z": 2.52, "stand_x": 2.8, "stand_z": 1.45,
			"prompt_y_off": 1.50, "radius": 1.65,
			"prompt": "[E] Deliver Hot Ration Kettle (+4 HEAT, +3 PARTS)", "mode": "deliver", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "bubble", "carry_item": "hot_ration_kettle", "carry_label": "Hot Ration Kettle",
			"cost": {}, "gain": {"heat": 4, "parts": 3, "morale": 2}, "car_temp_boost": 2.0, "cond_gain": 0.0,
			"faction": {"guild": 3, "commons": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Mara's shift pauses for steaming bowls and returns twice as fast to the bench.",
		},
		{
			"id": "eng_turret_lathe", "car": "engineering", "floor": 0,
			"local_x": 4.6, "local_z": 2.36, "stand_x": 4.6, "stand_z": 1.40,
			"prompt_y_off": 1.72, "radius": 1.60,
			"prompt": "Hold [E] Machine Replacement Bearings", "mode": "hold", "hold_sec": 2.5, "cooldown": 26.0,
			"sfx": "forge", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"parts": 5}, "car_temp_boost": 0.0, "cond_gain": 4.0,
			"faction": {"guild": 2}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Bright brass shavings spiral off the chuck — fresh bogie bearings ready for duty.",
		},
		{
			"id": "eng_parts_pickup", "car": "engineering", "floor": 0,
			"local_x": 7.8, "local_z": 2.52, "stand_x": 7.8, "stand_z": 1.42,
			"prompt_y_off": 1.50, "radius": 1.65,
			"prompt": "[E] Pick Up Forged Parts Kit", "mode": "pickup", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "forge", "carry_item": "forged_parts_kit", "carry_label": "Forged Parts Kit",
			"cost": {}, "gain": {}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "You hoist the oiled canvas kit of gaskets, bolts, and brass valves.",
		},
		{
			"id": "eng_welding_rig", "car": "engineering", "floor": 0,
			"local_x": 12.6, "local_z": 2.32, "stand_x": 12.6, "stand_z": 1.38,
			"prompt_y_off": 1.68, "radius": 1.65,
			"prompt": "Hold [E] Patch Hull Seam with Arc Welder", "mode": "hold", "hold_sec": 2.4, "cooldown": 24.0,
			"sfx": "forge", "carry_item": "", "carry_label": "",
			"cost": {"parts": 2}, "gain": {}, "car_temp_boost": 3.0, "cond_gain": 8.0,
			"faction": {"guild": 2}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Cyan arc light showers the deck plates as the split armor seam welds shut.",
		},
		{
			"id": "eng_flywheel_dynamo", "car": "engineering", "floor": 0,
			"local_x": 12.6, "local_z": -2.38, "stand_x": 12.6, "stand_z": -1.35,
			"prompt_y_off": 1.95, "radius": 1.65,
			"prompt": "[E] Test Bogie Flywheel Dynamo", "mode": "instant", "hold_sec": 0.0, "cooldown": 20.0,
			"sfx": "valve", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"heat": 3}, "car_temp_boost": 0.0, "cond_gain": 1.5,
			"faction": {"guild": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "The brass flywheel surges up to resonance, pushing fresh voltage into floor coils.",
		},
		{
			"id": "eng_parts_delivery", "car": "engineering", "floor": 1,
			"local_x": 4.4, "local_z": 2.56, "stand_x": 4.4, "stand_z": 1.45,
			"prompt_y_off": 1.55, "radius": 1.65,
			"prompt": "[E] Deliver Forged Parts Kit (+4 HEAT, +8% COND)", "mode": "deliver", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "forge", "carry_item": "forged_parts_kit", "carry_label": "Forged Parts Kit",
			"cost": {}, "gain": {"heat": 4}, "car_temp_boost": 0.0, "cond_gain": 8.0,
			"faction": {"guild": 3}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "New seals seat smoothly into the upper-deck steam relay housing.",
		},
		{
			"id": "eng_blueprints", "car": "engineering", "floor": 1,
			"local_x": 8.6, "local_z": 2.56, "stand_x": 8.6, "stand_z": 1.45,
			"prompt_y_off": 1.65, "radius": 1.65,
			"prompt": "[E] Inspect Bogie Actuator Blueprints", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"guild": 1}, "flag": "saw_eng_blueprints", "loco_delegate": "",
			"title": "Kinetic Heating Schematic — Rev 9",
			"kicker": "ENGINEERING UPPER · GUILD DRAFTING",
			"body": "Red grease-pencil notes cover the cross-section of a hydraulic bogie damper: 'No power cables across couplings — mechanical drawbar pull only. Maintain rolling speed above 40 km/h or Rear floor temperature collapses inside three hours.'",
			"say": "You weight the curling blueprint corners back down with a brass nut.",
		},
		{
			"id": "eng_guild_comms", "car": "engineering", "floor": 1,
			"local_x": 12.4, "local_z": -2.58, "stand_x": 12.4, "stand_z": -1.48,
			"prompt_y_off": 1.92, "radius": 1.65,
			"prompt": "[E] Sync Workshop Telemetry", "mode": "instant", "hold_sec": 0.0, "cooldown": 22.0,
			"sfx": "scanner", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"order": 2, "heat": 2}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"guild": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Bearing temperatures across all ten cars line up neatly on the copper gauge strip.",
		},

		# ---------------- INDUSTRIAL (Car 4: 7 interactables, 4 lower / 3 upper) ----------------
		{
			"id": "ind_conveyor_sort", "car": "industrial", "floor": 0,
			"local_x": 4.4, "local_z": 2.38, "stand_x": 4.4, "stand_z": 1.38,
			"prompt_y_off": 1.35, "radius": 1.65,
			"prompt": "Hold [E] Sort Salvage on Conveyor", "mode": "hold", "hold_sec": 2.4, "cooldown": 24.0,
			"sfx": "forge", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"parts": 5}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"commons": 1, "guild": 1}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "Copper wire, steel bolts, and usable valve cores clatter cleanly into the salvage bins.",
		},
		{
			"id": "ind_smelting_furnace", "car": "industrial", "floor": 0,
			"local_x": 5.4, "local_z": -2.42, "stand_x": 5.4, "stand_z": -1.32,
			"prompt_y_off": 1.85, "radius": 1.65,
			"prompt": "[E] Stoke Smelting Furnace", "mode": "instant", "hold_sec": 0.0, "cooldown": 20.0,
			"sfx": "brazier", "carry_item": "", "carry_label": "",
			"cost": {"parts": 1}, "gain": {"heat": 4, "parts": 3}, "car_temp_boost": 3.5, "cond_gain": 0.0,
			"faction": {}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "White-orange glare spills across the deck as scrap iron softens into billet stock.",
		},
		{
			"id": "ind_hopper_inspect", "car": "industrial", "floor": 0,
			"local_x": 10.6, "local_z": 2.46, "stand_x": 10.6, "stand_z": 1.42,
			"prompt_y_off": 2.18, "radius": 1.65,
			"prompt": "[E] Inspect Salvage Hopper", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "forge", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"parts": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "saw_ind_hopper", "loco_delegate": "",
			"title": "Pre-Freeze Alloy Stamps",
			"kicker": "INDUSTRIAL LOWER · SORTING HOPPER",
			"body": "Mixed beneath broken piston rings are stamped copper casings marked with pre-Freeze rail-yard emblems from three continents. Nothing that enters this hopper ever leaves without becoming something else.",
			"say": "You knock a shard of frosted slag loose before stepping back from the chute.",
		},
		{
			"id": "ind_crucible_pickup", "car": "industrial", "floor": 0,
			"local_x": 12.0, "local_z": -2.36, "stand_x": 12.0, "stand_z": -1.35,
			"prompt_y_off": 1.75, "radius": 1.65,
			"prompt": "[E] Collect Cast Parts Kit from Crucible", "mode": "pickup", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "forge", "carry_item": "forged_parts_kit", "carry_label": "Forged Parts Kit",
			"cost": {}, "gain": {}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "You lift a cooled tray of freshly cast valve fittings. Deliver to Water or Engineering.",
		},
		{
			"id": "ind_bazaar_barter", "car": "industrial", "floor": 1,
			"local_x": 4.2, "local_z": 2.34, "stand_x": 4.2, "stand_z": 1.35,
			"prompt_y_off": 1.35, "radius": 1.65,
			"prompt": "[E] Trade Scrap for Bazaar Tonics", "mode": "instant", "hold_sec": 0.0, "cooldown": 26.0,
			"sfx": "bubble", "carry_item": "", "carry_label": "",
			"cost": {"parts": 2}, "gain": {"morale": 4, "medicine": 2}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"independents": 3}, "flag": "", "loco_delegate": "",
			"title": "", "kicker": "", "body": "",
			"say": "No receipts, no stamps — just two brass washers across the counter and warm cloves.",
		},
		{
			"id": "ind_bazaar_stall", "car": "industrial", "floor": 1,
			"local_x": 8.8, "local_z": 2.30, "stand_x": 8.8, "stand_z": 1.35,
			"prompt_y_off": 2.40, "radius": 1.70,
			"prompt": "[E] Inspect Roxy's Bazaar Stall", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {"morale": 1}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"independents": 1}, "flag": "saw_bazaar_stall", "loco_delegate": "",
			"title": "Everything Has a Price",
			"kicker": "INDUSTRIAL UPPER · INDEPENDENT MARKET",
			"body": "Under swaying amber glass lanterns, balanced brass apothecary scales share felt cloth with salvaged compasses, stitched spice pouches, and unlabeled Executive wine bottles. Every bolt here passes between classes after curfew.",
			"say": "The hanging lantern swings gently with the rhythm of the rails.",
		},
		{
			"id": "ind_smuggler_ledger", "car": "industrial", "floor": 1,
			"local_x": 13.2, "local_z": 2.34, "stand_x": 13.2, "stand_z": 1.35,
			"prompt_y_off": 1.35, "radius": 1.65,
			"prompt": "[E] Read Smuggler's Ledger", "mode": "inspect", "hold_sec": 0.0, "cooldown": 0.0,
			"sfx": "page", "carry_item": "", "carry_label": "",
			"cost": {}, "gain": {}, "car_temp_boost": 0.0, "cond_gain": 0.0,
			"faction": {"independents": 1}, "flag": "saw_smuggler_ledger", "loco_delegate": "",
			"title": "Tallies Beneath the Floorboards",
			"kicker": "INDUSTRIAL UPPER · GREY MANIFEST",
			"body": "Columns of cramped ink track medicinal ampoules diverted south from Carriage 08, copper coils quietly traded up from Engineering, and a cryptic recurring note beside every stop: 'CHECK WATER MANIFOLD BEFORE ANTARCTICA.'",
			"say": "You close the stained notebook before anyone along the rail glances over.",
		},
	]
