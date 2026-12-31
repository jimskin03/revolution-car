extends RefCounted

# Forward Carriages (Cars 5-9: water, agri, medical, exec, loco) interior designer,
# bespoke prop placement, subtle per-frame animations, FX bursts, and spatial
# interactable registry. Loaded dynamically by carriage_interiors.gd &
# carriage_interactions.gd — NO class_name to avoid compile-order races.

# Animated prop handles
var _water_bubbles: Array[Dictionary] = []
var _water_pipe_mat: StandardMaterial3D
var _holo_ring: Node3D
var _holo_mat: StandardMaterial3D
var _gramophone_platter: Node3D
var _gramophone_on: bool = true
var _seed_core_mat: StandardMaterial3D
var _hive_glow_mat: StandardMaterial3D
var _still_drip: MeshInstance3D
var _still_drip_base_y: float = 0.0
var _still_flask_mat: StandardMaterial3D
var _ecg_mat: StandardMaterial3D
var _grow_lamp_mat: StandardMaterial3D
var _grow_boost_t: float = 0.0
var _fx_timers: Dictionary = {}


func build_car(cid: String, car_idx: int, g: Node3D, ly: float, uy: float, builder) -> void:
	match cid:
		"water": _build_water(car_idx, g, ly, uy, builder)
		"agri": _build_agri(car_idx, g, ly, uy, builder)
		"medical": _build_medical(car_idx, g, ly, uy, builder)
		"exec": _build_exec(car_idx, g, ly, uy, builder)
		"loco": _build_loco_furnishings(car_idx, g, ly, uy, builder)


func _mk_emissive(col: Color, energy: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.emission_enabled = true
	m.emission = col
	m.emission_energy_multiplier = energy
	m.roughness = 0.25
	return m


func _mk_tint_mat(col: Color, metal: float, rough: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.metallic = metal
	m.roughness = rough
	return m


# ==============================================================================
# CAR 5: WATER PROCESSING (ladder at x = 2.88; log screen at f0 9.0, -3.22)
# ==============================================================================
func _build_water(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var steel_dark: Material = b.get_mat("steel_dark")
	var brass: Material = b.get_mat("brass")

	_water_pipe_mat = _mk_emissive(Color8(78, 206, 236), 0.95)
	var tank_mat := StandardMaterial3D.new()
	tank_mat.albedo_color = Color(0.18, 0.56, 0.74, 0.42)
	tank_mat.emission_enabled = true
	tank_mat.emission = Color(0.16, 0.54, 0.74)
	tank_mat.emission_energy_multiplier = 0.72
	tank_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	tank_mat.roughness = 0.14

	var bubble_mat := _mk_emissive(Color8(170, 238, 255), 1.15)
	bubble_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bubble_mat.albedo_color = Color(0.68, 0.94, 1.0, 0.72)

	# Lower deck: twin glowing cyan meltwater cisterns with rising animated bubble rings
	for cx in [4.6, 13.4]:
		b.add_cyl(g, 0.74, 0.74, 2.34, Vector3(cx, ly + 1.24, 2.38), tank_mat, Vector3.ZERO, 16)
		b.add_cyl(g, 0.80, 0.80, 0.14, Vector3(cx, ly + 0.08, 2.38), steel_dark, Vector3.ZERO, 16)
		b.add_cyl(g, 0.80, 0.80, 0.14, Vector3(cx, ly + 2.42, 2.38), brass, Vector3.ZERO, 16)
		b.add_contact_shadow(g, Vector3(cx, ly, 2.38), 0.88, 0.88)
		for bi in range(3):
			var ring := MeshInstance3D.new()
			var tm := TorusMesh.new()
			tm.inner_radius = 0.18 + float(bi) * 0.12
			tm.outer_radius = 0.23 + float(bi) * 0.12
			ring.mesh = tm
			ring.material_override = bubble_mat
			ring.position = Vector3(cx, ly + 0.45 + float(bi) * 0.62, 2.38)
			ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			g.add_child(ring)
			_water_bubbles.append({
				"node": ring,
				"cx": cx,
				"cz": 2.38,
				"base_y": ly + 0.30,
				"phase": float(bi) * 0.33 + (0.17 if cx > 9.0 else 0.0),
			})

	# Bespoke brass pressure manifold between cisterns (native 1.28x1.60x0.54m; clear of radiator at x=6.2, z=3.25)
	b.place_bespoke(g, "bespoke_pressure_manifold", Vector3(9.0, ly, 2.36), 1.60, PI)
	b.place_cc0(g, "int_tank_large", Vector3(11.3, ly, 2.54), 1.98, 0.0, Color("#4a8aa8"), 0.48)
	# Overhead glowing meltwater transfer pipe
	b.add_cyl(g, 0.08, 0.08, 13.8, Vector3(9.0, ly + 2.50, 3.12), _water_pipe_mat, Vector3(0.0, 0.0, PI * 0.5), 10)

	# -Z side: keep x=2.88 ladder clear and x=9.0, z=-3.22 log screen readable
	b.place_cc0(g, "int_desk_console", Vector3(6.0, ly, -2.56), 1.12, PI * 0.5)
	if b.is_ladder_clear(12.2, -2.58, ci):
		b.place_cc0(g, "int_barrel", Vector3(12.1, ly, -2.58), 0.90, 0.0, Color("#3a7a98"), 0.55)
		b.place_cc0(g, "int_barrel", Vector3(13.2, ly, -2.58), 0.90, 0.0, Color("#3a7a98"), 0.55)
	b.place_cc0(g, "int_crate_large", Vector3(14.8, ly, -2.54), 0.78, -0.18, Color("#4c6472"), 0.45)

	# Upper deck: membrane filter banks & titration lab
	for bx in [3.8, 7.6, 11.4, 14.4]:
		b.place_cc0(g, "int_tank_small", Vector3(bx, uy, 2.56), 1.48, 0.0, Color("#4e8ea8"), 0.45)
	# Bespoke water purity titration analyzer on -Z lab bench
	b.add_box(g, Vector3(1.85, 0.88, 0.78), Vector3(9.2, uy + 0.44, -2.56), steel_dark)
	b.add_box(g, Vector3(1.92, 0.05, 0.84), Vector3(9.2, uy + 0.90, -2.56), brass)
	b.add_contact_shadow(g, Vector3(9.2, uy, -2.56), 1.05, 0.54)
	b.place_bespoke(g, "bespoke_water_analyzer", Vector3(9.2, uy + 0.92, -2.52), 0.72, 0.0)
	b.place_cc0(g, "int_desk_screen", Vector3(11.4, uy, -2.62), 1.20, PI * 0.5)
	b.place_cc0(g, "int_chair_desk", Vector3(9.2, uy, -1.60), 0.94, PI)
	if b.is_ladder_clear(13.6, -2.62, ci):
		b.place_cc0(g, "int_counter", Vector3(13.6, uy, -2.64), 0.95, 0.0, Color("#60747c"), 0.42)
	if b.is_ladder_clear(5.4, -2.56, ci):
		b.place_cc0(g, "int_crate_large", Vector3(5.4, uy, -2.54), 0.72, 0.14, Color("#4c6472"), 0.45)


# ==============================================================================
# CAR 6: AGRICULTURE (ladder at x = 15.12; HerbHarvestTable at f0 10.0, -2.60)
# ==============================================================================
func _build_agri(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var steel_dark: Material = b.get_mat("steel_dark")
	var steel_mid: Material = b.get_mat("steel_mid")
	var brass: Material = b.get_mat("brass")

	_grow_lamp_mat = _mk_emissive(Color8(184, 236, 176), 1.0)
	_seed_core_mat = _mk_emissive(Color8(86, 224, 152), 1.1)
	_hive_glow_mat = _mk_emissive(Color8(248, 196, 86), 1.0)

	# Lower deck planter racks (+Z clear of tomato at 9.8; -Z clear of HerbHarvestTable at 10.0 and ladder 15.12)
	var lower_pos_xs: Array[float] = [3.8, 7.6, 12.6, 15.2]
	for bx in lower_pos_xs:
		_build_planter_rack(g, bx, ly, 2.58, 1.0, steel_dark, steel_mid, _grow_lamp_mat, b, "int_crop_leafs" if int(bx) % 2 == 0 else "int_crop_wheat")
	for bx in [3.8, 7.0]:
		_build_planter_rack(g, bx, ly, -2.58, -1.0, steel_dark, steel_mid, _grow_lamp_mat, b, "int_crop_corn" if bx > 5.0 else "int_crop_wheat")

	# Lucia's secret spotlighted heirloom tomato planter on +Z
	b.place_cc0(g, "int_potted_plant", Vector3(9.8, ly, 2.48), 0.94, 0.0)
	b.place_cc0(g, "int_tomato", Vector3(9.8, ly + 0.66, 2.34), 0.24, 0.0)
	b.add_cyl(g, 0.34, 0.38, 0.06, Vector3(9.8, ly + 2.24, 2.48), _grow_lamp_mat, Vector3.ZERO, 12)
	# Bespoke bumblebee pollinator terrarium on -Z (native 0.67x1.54x0.76m; clear of HerbHarvestTable & ladder 15.12)
	b.place_bespoke(g, "bespoke_pollinator_hive", Vector3(12.6, ly, -2.42), 1.54, 0.0)
	b.add_cyl(g, 0.14, 0.14, 0.035, Vector3(12.6, ly + 1.56, -2.42), _hive_glow_mat, Vector3.ZERO, 6)
	b.place_cc0(g, "int_crate_large", Vector3(5.6, ly, 2.56), 0.64, 0.12)

	# Upper deck planter racks + Cryogenic Seed Vault Pod
	for bx in [3.8, 7.8, 12.2, 15.2]:
		_build_planter_rack(g, bx, uy, 2.58, 1.0, steel_dark, steel_mid, _grow_lamp_mat, b, "int_crop_wheat" if int(bx) % 2 == 0 else "int_crop_leafs")
	for bx in [3.8, 7.4]:
		if b.is_ladder_clear(bx, -2.58, ci):
			_build_planter_rack(g, bx, uy, -2.58, -1.0, steel_dark, steel_mid, _grow_lamp_mat, b, "int_crop_corn")
	# Bespoke Cryogenic Seed Vault Pod on -Z (clear of ladder 15.12!)
	b.place_bespoke(g, "bespoke_seed_vault_pod", Vector3(10.8, uy, -2.44), 1.88, 0.0)
	b.add_cyl(g, 0.36, 0.42, 0.08, Vector3(10.8, uy + 0.04, -2.44), brass, Vector3.ZERO, 12)
	var sc_ring := MeshInstance3D.new()
	var sct := TorusMesh.new()
	sct.inner_radius = 0.28
	sct.outer_radius = 0.33
	sc_ring.mesh = sct
	sc_ring.material_override = _seed_core_mat
	sc_ring.position = Vector3(10.8, uy + 0.92, -2.44)
	sc_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	g.add_child(sc_ring)
	if b.is_ladder_clear(12.6, -2.58, ci):
		b.place_cc0(g, "int_crate_large", Vector3(12.6, uy, -2.58), 0.72, -0.22)


func _build_planter_rack(g: Node3D, bx: float, fl_y: float, rz: float, side: float, steel_dark: Material, steel_mid: Material, lamp_mat: Material, b, crop_id: String) -> void:
	b.add_box(g, Vector3(2.35, 0.12, 1.16), Vector3(bx, fl_y + 0.55, rz), steel_dark)
	b.add_box(g, Vector3(2.35, 0.12, 1.16), Vector3(bx, fl_y + 1.38, rz), steel_dark)
	b.add_box(g, Vector3(2.25, 0.06, 0.30), Vector3(bx, fl_y + 2.24, rz), lamp_mat)
	for px in [-0.90, 0.90]:
		b.add_box(g, Vector3(0.08, 2.26, 0.08), Vector3(bx + px, fl_y + 1.13, rz - side * 0.34), steel_mid)
	b.add_contact_shadow(g, Vector3(bx, fl_y, rz), 1.25, 0.65)
	b.place_cc0(g, crop_id, Vector3(bx - 0.52, fl_y + 0.61, rz), 0.54, 0.0)
	b.place_cc0(g, crop_id, Vector3(bx + 0.52, fl_y + 0.61, rz), 0.54, PI)
	b.place_cc0(g, "int_crop_leafs", Vector3(bx, fl_y + 1.44, rz), 0.50, 0.5)


# ==============================================================================
# CAR 7: MEDICAL (ladder at x = 2.88; Triage f0 2.3,-2.8; Locker f0 15.3,-2.7)
# ==============================================================================
func _build_medical(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var steel_dark: Material = b.get_mat("steel_dark")
	var brass: Material = b.get_mat("brass")

	_ecg_mat = _mk_emissive(Color8(86, 232, 148), 1.15)
	_still_flask_mat = _mk_emissive(Color8(68, 212, 134), 0.95)

	# Lower deck: clinical hospital ward (shifted away from radiator at x=6.2 & Triage/Locker)
	for bx in [3.6, 8.0, 11.4, 14.4]:
		b.place_cc0(g, "int_bed_single", Vector3(bx, ly, 2.28), 0.72, PI, Color("#6e807a"), 0.55)
		b.place_cc0(g, "int_cabinet", Vector3(bx + 0.85, ly, 2.66), 0.76, PI, Color("#6c7e78"), 0.55)
		b.add_box(g, Vector3(0.40, 0.28, 0.05), Vector3(bx + 0.85, ly + 1.24, 2.90), _ecg_mat)

	# Bespoke rolling Vitals Crash Cart between beds (native 0.86x1.25x0.51m; clear of radiator at z=3.25)
	b.place_bespoke(g, "bespoke_vitals_cart", Vector3(5.6, ly, 2.22), 1.25, PI)
	var ecg_bar: MeshInstance3D = b.add_box(g, Vector3(0.30, 0.045, 0.02), Vector3(5.6, ly + 1.06, 2.00), _ecg_mat)
	ecg_bar.name = "VitalsECGStrip"

	# -Z side: beds clear of ladder/TriageBoard (1.45..4.23) and MedicalSupplyLocker (14.4..16.2)
	for bx in [5.8, 12.2]:
		if b.is_ladder_clear(bx, -2.28, ci):
			b.place_cc0(g, "int_bed_single", Vector3(bx, ly, -2.28), 0.72, 0.0, Color("#6e807a"), 0.55)
	# Dr. Amara's Diagnostic Terminal
	b.place_cc0(g, "int_desk", Vector3(8.6, ly, -2.55), 0.78, 0.0, Color("#687874"), 0.48)
	b.place_cc0(g, "int_computer_screen", Vector3(8.6, ly + 0.78, -2.55), 0.42, 0.0)
	b.place_cc0(g, "int_chair_desk", Vector3(8.6, ly, -1.65), 0.92, PI)

	# Upper deck: apothecary counters + Copper Pharmacy Still + consultation table
	for bx in [3.8, 7.6, 11.6, 14.6]:
		b.place_cc0(g, "int_counter", Vector3(bx, uy, 2.58), 0.94, PI, Color("#687a74"), 0.55)
		b.place_cc0(g, "int_bookcase_open", Vector3(bx, uy + 0.96, 2.74), 1.28, PI, Color("#667872"), 0.55)

	# Bespoke Copper Pharmacy Still on compounding bench on -Z (clear of ladder 2.88)
	b.add_box(g, Vector3(1.55, 0.88, 0.76), Vector3(6.4, uy + 0.44, -2.48), steel_dark)
	b.add_box(g, Vector3(1.62, 0.05, 0.82), Vector3(6.4, uy + 0.90, -2.48), brass)
	b.add_contact_shadow(g, Vector3(6.4, uy, -2.48), 0.92, 0.52)
	b.place_bespoke(g, "bespoke_pharmacy_still", Vector3(6.4, uy + 0.92, -2.45), 0.88, 0.0)
	_still_drip_base_y = uy + 1.44
	_still_drip = b.add_cyl(g, 0.018, 0.028, 0.07, Vector3(6.55, _still_drip_base_y, -2.35), _still_flask_mat, Vector3.ZERO, 8)
	b.add_cyl(g, 0.09, 0.11, 0.18, Vector3(6.55, uy + 1.02, -2.35), _still_flask_mat, Vector3.ZERO, 10)

	if b.is_ladder_clear(10.4, -2.50, ci):
		b.place_cc0(g, "int_table", Vector3(10.4, uy, -2.50), 0.78, 0.0, Color("#6c7c78"), 0.50)
		b.place_cc0(g, "int_chair_modern", Vector3(9.6, uy, -1.78), 0.86, 0.0)
		b.place_cc0(g, "int_chair_modern", Vector3(11.2, uy, -1.78), 0.86, 0.0)
	b.place_cc0(g, "int_plant_small", Vector3(14.8, uy, -2.66), 0.66, 0.0)


# ==============================================================================
# CAR 8: EXECUTIVE (ladder at x = 15.12)
# ==============================================================================
func _build_exec(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var wood_dark: Material = b.get_mat("wood_dark")
	var brass: Material = b.get_mat("brass")
	var velvet: Material = b.get_mat("velvet")

	# Lower deck: Art-Deco salon, mahogany bar, Tomas's archive & Brass Gramophone
	b.place_cc0(g, "int_rug_rect", Vector3(9.0, ly + 0.045, 0.0), 0.04, 0.0, Color("#6e1f28"), 0.78)
	b.place_cc0(g, "int_sofa", Vector3(4.2, ly, 2.44), 0.88, PI, Color("#6e2228"), 0.62)
	b.place_cc0(g, "int_lounge_chair", Vector3(6.2, ly, 2.24), 0.84, -PI * 0.75, Color("#6e2228"), 0.62)

	# Bespoke Art-Deco cabinet + Brass Gramophone (native 0.71x1.52x0.59m — sits directly on deck floor!)
	b.place_bespoke(g, "bespoke_brass_gramophone", Vector3(8.1, ly, 2.46), 1.52, -PI * 0.75)
	_gramophone_platter = Node3D.new()
	_gramophone_platter.position = Vector3(8.1, ly + 0.90, 2.46)
	g.add_child(_gramophone_platter)
	var vinyl_mat := _mk_tint_mat(Color8(24, 24, 28), 0.25, 0.30)
	b.add_cyl(_gramophone_platter, 0.14, 0.14, 0.012, Vector3.ZERO, vinyl_mat, Vector3.ZERO, 14)
	b.add_box(_gramophone_platter, Vector3(0.05, 0.016, 0.016), Vector3(0.07, 0.008, 0.0), brass)

	for bx in [10.6, 14.2]:
		b.place_cc0(g, "int_table_cloth", Vector3(bx, ly, 2.30), 0.78, 0.0, Color("#a89a88"), 0.55)
		b.place_cc0(g, "int_chair_modern", Vector3(bx - 0.55, ly, 1.59), 0.88, 0.0)
		b.place_cc0(g, "int_chair_modern", Vector3(bx + 0.55, ly, 1.59), 0.88, 0.0)
		b.place_cc0(g, "int_wine_red", Vector3(bx, ly + 0.78, 2.30), 0.36, 0.0)

	# Mahogany cocktail bar + Tomas's archive bookcases (clear of ladder 15.12!)
	b.place_cc0(g, "int_bar", Vector3(9.0, ly, -2.62), 1.05, 0.0, Color("#4c2e1c"), 0.50)
	if b.is_ladder_clear(4.8, -2.74, ci):
		b.place_cc0(g, "int_bookcase_wide", Vector3(4.8, ly, -2.74), 1.98, 0.0, Color("#4c301c"), 0.45)
	if b.is_ladder_clear(12.6, -2.74, ci):
		b.place_cc0(g, "int_bookcase_open", Vector3(12.6, ly, -2.74), 1.98, 0.0, Color("#4c301c"), 0.45)
	b.place_cc0(g, "int_lamp_floor", Vector3(2.8, ly, 2.74), 1.60, 0.0)
	b.place_cc0(g, "int_lamp_floor", Vector3(15.4, ly, 2.74), 1.60, 0.0)

	# Upper deck: Grand Council Chamber — polished long table + 7 empty chairs + Murder Dossier
	b.add_box(g, Vector3(6.4, 0.14, 1.96), Vector3(9.0, uy + 0.78, 2.24), wood_dark)
	b.add_box(g, Vector3(5.6, 0.02, 0.52), Vector3(9.0, uy + 0.855, 2.24), velvet)
	for lx in [6.3, 11.7]:
		b.add_box(g, Vector3(0.24, 0.74, 1.31), Vector3(lx, uy + 0.37, 2.24), brass)
	b.add_contact_shadow(g, Vector3(9.0, uy, 2.24), 3.3, 1.15)
	# Bespoke forensic Council Dossier centerpiece on the table (native 1.36x0.25x0.54m)
	b.place_bespoke(g, "bespoke_council_dossier", Vector3(9.0, uy + 0.86, 2.24), 0.26, 0.0)

	for idx_c in range(5):
		b.place_cc0(g, "int_chair_modern", Vector3(6.6 + float(idx_c) * 1.2, uy, 1.31), 1.06, 0.0, Color("#521e24"), 0.55)
	b.place_cc0(g, "int_chair_captain", Vector3(5.35, uy, 2.24), 1.18, PI * 0.5, Color("#521e24"), 0.45)
	b.place_cc0(g, "int_chair_captain", Vector3(12.65, uy, 2.24), 1.18, -PI * 0.5, Color("#521e24"), 0.45)
	b.place_cc0(g, "int_potted_plant", Vector3(3.4, uy, 2.70), 1.48, 0.0)
	b.place_cc0(g, "int_potted_plant", Vector3(14.6, uy, 2.70), 1.48, 0.0)
	# Credenza on -Z wall (clear of ladder 15.12!)
	if b.is_ladder_clear(8.8, -2.62, ci):
		b.add_box(g, Vector3(2.8, 0.86, 0.68), Vector3(8.8, uy + 0.43, -2.62), wood_dark)
		b.add_box(g, Vector3(2.88, 0.05, 0.74), Vector3(8.8, uy + 0.88, -2.62), brass)
		b.add_contact_shadow(g, Vector3(8.8, uy, -2.62), 1.5, 0.48)
		b.place_cc0(g, "int_wine_red", Vector3(8.3, uy + 0.90, -2.60), 0.34, 0.0)
	b.place_cc0(g, "int_lamp_floor", Vector3(3.4, uy, -2.70), 1.60, 0.0)
	if b.is_ladder_clear(12.6, -2.70, ci):
		b.place_cc0(g, "int_lamp_floor", Vector3(12.6, uy, -2.70), 1.60, 0.0)
	b.place_cc0(g, "int_rug_rect", Vector3(9.0, uy + 0.045, 0.0), 0.04, 0.0, Color("#6e1f28"), 0.78)


# ==============================================================================
# CAR 9: LOCOMOTIVE FURNISHINGS (ladder x=2.88; Overdrive f0 9.0,1.62; Vent f0 12.2,-3.05;
#                                 Log screens f0 5.4,-3.22 & f1 6.2,-3.22)
# ==============================================================================
func _build_loco_furnishings(ci: int, g: Node3D, ly: float, uy: float, b) -> void:
	var cyan_glow: Material = b.get_mat("cyan_glow")
	var brass: Material = b.get_mat("brass")

	_holo_mat = _mk_emissive(Color8(74, 224, 255), 1.2)
	_holo_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_holo_mat.albedo_color = Color(0.28, 0.88, 1.0, 0.72)

	# Upper Bridge furnishings (aisle z in [-0.95, 0.95] 100% clear!)
	b.place_cc0(g, "int_chair_captain", Vector3(14.2, uy, -1.65), 1.22, PI * 0.5)
	b.place_cc0(g, "int_desk_console", Vector3(13.2, uy, 2.50), 1.16, -PI * 0.5)
	b.place_cc0(g, "int_desk_console", Vector3(13.2, uy, -2.50), 1.16, PI * 0.5)
	b.place_cc0(g, "int_desk_screen", Vector3(15.0, uy, 2.42), 1.28, -PI * 0.72)
	b.place_cc0(g, "int_comms_rig", Vector3(4.6, uy, 2.58), 1.82, -PI * 0.5)
	b.place_cc0(g, "int_chair_desk", Vector3(8.6, uy, 2.48), 1.06, -PI * 0.5)
	b.place_cc0(g, "int_potted_plant", Vector3(2.4, uy, 2.68), 1.32, 0.0)

	# Bespoke Holographic 7-Continent Route Table on -Z (native 1.57x1.14x1.57m; clear of log screen 6.2 & ladder 2.88!)
	b.place_bespoke(g, "bespoke_holo_route_table", Vector3(9.2, uy, -2.18), 1.14, 0.0)
	_holo_ring = Node3D.new()
	_holo_ring.position = Vector3(9.2, uy + 1.42, -2.18)
	g.add_child(_holo_ring)
	var htm := TorusMesh.new()
	htm.inner_radius = 0.42
	htm.outer_radius = 0.46
	var h_mi := MeshInstance3D.new()
	h_mi.mesh = htm
	h_mi.material_override = _holo_mat
	h_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_holo_ring.add_child(h_mi)
	var htm2 := TorusMesh.new()
	htm2.inner_radius = 0.24
	htm2.outer_radius = 0.265
	var h_mi2 := MeshInstance3D.new()
	h_mi2.mesh = htm2
	h_mi2.material_override = brass
	h_mi2.rotation = Vector3(0.45, 0.0, 0.35)
	h_mi2.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_holo_ring.add_child(h_mi2)

	# Bespoke Train-Wide PA Tannoy Microphone Stand on +Z
	b.place_bespoke(g, "bespoke_tannoy_stand", Vector3(11.8, uy, 1.98), 1.56, -PI * 0.5)

	# Lower Reactor Deck machinery (clear of overdrive 9.0,1.62; vent 12.2,-3.05; ladder 2.88; log 5.4,-3.22)
	b.place_cc0(g, "int_generator", Vector3(13.6, ly, 2.54), 1.62, -PI * 0.5)
	b.place_cc0(g, "int_server_barrel", Vector3(14.6, ly, -2.48), 1.72, PI * 0.5)
	b.place_cc0(g, "int_tank_small", Vector3(13.4, ly, -2.52), 1.52, 0.0, Color("#4a7ea0"), 0.45)
	b.place_cc0(g, "int_desk_console", Vector3(6.0, ly, 2.48), 1.15, -PI * 0.5)
	b.place_cc0(g, "int_workbench", Vector3(2.6, ly, 2.46), 1.05, -PI * 0.5)
	if b.is_ladder_clear(4.6, -2.52, ci):
		b.place_cc0(g, "int_crate_large", Vector3(4.6, ly, -2.52), 0.76, 0.25)
	b.place_cc0(g, "int_barrel", Vector3(4.2, ly, 2.48), 0.85, 0.0, Color("#3a6e88"), 0.50)

	# Ram-air cryo-condenser glowing radiator fins along forward lower walls (x <= 15.6)
	for sz in [-3.28, 3.28]:
		b.add_box(g, Vector3(3.4, 0.22, 0.10), Vector3(13.8, ly + 1.55, sz), cyan_glow)
		b.add_box(g, Vector3(3.4, 0.22, 0.10), Vector3(13.8, ly + 0.95, sz), cyan_glow)


# ==============================================================================
# PER-FRAME ANIMATIONS & FX BURSTS
# ==============================================================================
func update_car_animations(gs, dt: float, t: float) -> void:
	for k in _fx_timers.keys():
		var left: float = float(_fx_timers[k]) - dt
		if left <= 0.0:
			_fx_timers.erase(k)
		else:
			_fx_timers[k] = left
	if _grow_boost_t > 0.0:
		_grow_boost_t = maxf(0.0, _grow_boost_t - dt)

	# Bubbling cyan meltwater cisterns
	var flush_boost: float = 1.0 + (2.4 if _fx_timers.has("water_manifold_flush") or _fx_timers.has("water_manifold_deliver") else 0.0)
	for wb in _water_bubbles:
		var ph: float = fposmod(t * 0.42 * flush_boost + float(wb["phase"]), 1.0)
		var ring: MeshInstance3D = wb["node"]
		ring.position.y = float(wb["base_y"]) + ph * 1.95
		var s: float = 0.85 + 0.28 * sin(ph * PI)
		ring.scale = Vector3(s, 1.0, s)
	if _water_pipe_mat != null:
		_water_pipe_mat.emission_energy_multiplier = 0.92 + 0.20 * sin(t * 2.4) + (0.65 if flush_boost > 1.5 else 0.0)

	# Rotating Bridge holographic 7-continent rail ring
	if _holo_ring != null:
		var spd: float = 0.55 + (1.8 if _fx_timers.has("loco_nav_map") else 0.0)
		_holo_ring.rotation.y += dt * spd
		if _holo_mat != null:
			_holo_mat.emission_energy_multiplier = 1.15 + 0.25 * sin(t * 3.1) + (0.55 if _fx_timers.has("loco_nav_map") else 0.0)

	# Spinning Executive brass gramophone record
	if _gramophone_platter != null:
		var spin_on: bool = _gramophone_on or _fx_timers.has("exec_brass_gramophone")
		if spin_on:
			_gramophone_platter.rotation.y -= dt * (3.2 if _fx_timers.has("exec_brass_gramophone") else 1.85)

	# Pulsing Agri cryogenic seed vault & bumblebee pollinator hive
	if _seed_core_mat != null:
		var sb: float = 0.55 if _fx_timers.has("agri_seed_vault_pod") else 0.0
		_seed_core_mat.emission_energy_multiplier = 0.95 + 0.28 * sin(t * 2.1) + sb
	if _hive_glow_mat != null:
		var hb: float = 0.55 if _fx_timers.has("agri_pollinator_hive") else 0.0
		_hive_glow_mat.emission_energy_multiplier = 0.90 + 0.25 * sin(t * 4.2) + hb
	if _grow_lamp_mat != null:
		_grow_lamp_mat.emission_energy_multiplier = 1.0 + (0.55 if _grow_boost_t > 0.0 else 0.0)

	# Dripping Medical copper pharmacy still & pulsing ECG monitor
	if _still_drip != null:
		var rate: float = 1.45 if _fx_timers.has("med_pharmacy_still") else 0.55
		var dph: float = fposmod(t * rate, 1.0)
		_still_drip.position.y = _still_drip_base_y - dph * 0.36
		_still_drip.visible = dph < 0.88
	if _still_flask_mat != null:
		_still_flask_mat.emission_energy_multiplier = 0.85 + (0.65 if _fx_timers.has("med_pharmacy_still") else 0.18 * sin(t * 2.0))
	if _ecg_mat != null:
		var beat: float = pow(maxf(0.0, sin(t * 5.2)), 6.0)
		_ecg_mat.emission_energy_multiplier = 0.78 + beat * 0.78 + (0.4 if _fx_timers.has("med_vitals_cart") else 0.0)

	# Keep gs reference used cleanly in case throttle affects animations later
	if gs != null and _holo_ring != null:
		_holo_ring.position.y = GameData.UPPER_Y + 1.42 + sin(t * 2.2) * 0.025


func trigger_prop_fx(prop_id: String, _gs) -> void:
	_fx_timers[prop_id] = 2.6
	if prop_id == "exec_brass_gramophone":
		_gramophone_on = not _gramophone_on
	elif prop_id == "agri_grow_lamp_switch" or prop_id == "agri_lamp_bank_upper":
		_grow_boost_t = 4.0


# ==============================================================================
# SPATIAL INTERACTABLES REGISTRY (42 across water, agri, medical, exec, loco)
# ==============================================================================
static func _mk(d: Dictionary) -> Dictionary:
	return {
		"id": String(d.get("id", "")),
		"car": String(d.get("car", "")),
		"floor": int(d.get("floor", 0)),
		"local_x": float(d.get("local_x", 9.0)),
		"local_z": float(d.get("local_z", 1.8)),
		"stand_x": float(d.get("stand_x", d.get("local_x", 9.0))),
		"stand_z": float(d.get("stand_z", 1.2)),
		"prompt_y_off": float(d.get("prompt_y_off", 1.65)),
		"radius": float(d.get("radius", 1.85)),
		"prompt": String(d.get("prompt", "Interact")),
		"mode": String(d.get("mode", "instant")),
		"hold_sec": float(d.get("hold_sec", 0.0)),
		"cooldown": float(d.get("cooldown", 12.0)),
		"sfx": String(d.get("sfx", "confirm")),
		"carry_item": String(d.get("carry_item", "")),
		"carry_label": String(d.get("carry_label", "")),
		"cost": d.get("cost", {}),
		"gain": d.get("gain", {}),
		"car_temp_boost": float(d.get("car_temp_boost", 0.0)),
		"cond_gain": float(d.get("cond_gain", 0.0)),
		"faction": d.get("faction", {}),
		"flag": String(d.get("flag", "")),
		"loco_delegate": String(d.get("loco_delegate", "")),
		"title": String(d.get("title", "")),
		"kicker": String(d.get("kicker", "")),
		"body": String(d.get("body", "")),
		"say": String(d.get("say", "")),
	}


static func get_interactables() -> Array[Dictionary]:
	var out: Array[Dictionary] = []

	# ---- CAR 5: WATER (8) ----
	out.append(_mk({
		"id": "water_manifold_flush", "car": "water", "floor": 0,
		"local_x": 9.0, "local_z": 2.36, "stand_x": 9.0, "stand_z": 1.44,
		"prompt_y_off": 1.95, "radius": 1.95,
		"prompt": "Backflush Intake Filters", "mode": "hold", "hold_sec": 1.6, "cooldown": 22.0, "sfx": "valve",
		"cost": {"heat": 2}, "gain": {"water": 8}, "cond_gain": 4.0,
		"say": "Brass manifold roars clear — snow-ram meltwater surges (+8 water, +4% Water).",
	}))
	out.append(_mk({
		"id": "water_manifold_deliver", "car": "water", "floor": 0,
		"local_x": 9.0, "local_z": 2.15, "stand_x": 9.45, "stand_z": 1.38,
		"prompt_y_off": 2.15, "radius": 2.15,
		"prompt": "Install Forged Parts Kit (+10 water, +8% cond)", "mode": "deliver", "cooldown": 4.0, "sfx": "valve",
		"carry_item": "forged_parts_kit", "carry_label": "Forged Parts Kit",
		"gain": {"water": 10}, "cond_gain": 8.0, "faction": {"guild": 3},
		"say": "Forged valves bolted into the cryo-manifold (+10 water, +8% Water cond, +3 Guild).",
	}))
	out.append(_mk({
		"id": "water_cistern_west", "car": "water", "floor": 0,
		"local_x": 4.6, "local_z": 2.38, "stand_x": 4.6, "stand_z": 1.32,
		"prompt_y_off": 2.10, "radius": 1.90,
		"prompt": "Bleed Meltwater Cistern", "mode": "instant", "cooldown": 16.0, "sfx": "bubble",
		"cost": {"heat": 2}, "gain": {"water": 5},
		"say": "Pressurized glacial meltwater tops up the main header (+5 water).",
	}))
	out.append(_mk({
		"id": "water_cistern_east", "car": "water", "floor": 0,
		"local_x": 13.4, "local_z": 2.38, "stand_x": 13.4, "stand_z": 1.32,
		"prompt_y_off": 2.10, "radius": 1.90,
		"prompt": "Inspect Glacial Cistern", "mode": "inspect", "cooldown": 1.0, "sfx": "bubble",
		"kicker": "WATER PROCESSING · MELTWATER CISTERN",
		"title": "Snow-Ram Reserve Tank B",
		"body": "Suspended silt settles slowly behind riveted sight glass while heated snow-ram melt lines bubble upward from the locomotive undercarriage. Chalked along the collar is Kenji's daily salinity mark — clean down to 40 parts per million when the plows keep moving.",
		"say": "You check the bubbling sight glass on Reserve Cistern B.",
	}))
	out.append(_mk({
		"id": "water_log_console", "car": "water", "floor": 0,
		"local_x": 6.0, "local_z": -2.56, "stand_x": 6.0, "stand_z": -1.56,
		"prompt_y_off": 1.55, "radius": 1.80,
		"prompt": "Purge Brine Telemetry", "mode": "instant", "cooldown": 16.0, "sfx": "scanner",
		"gain": {"water": 3},
		"say": "Intake salinity valves recalibrated (+3 water).",
	}))
	out.append(_mk({
		"id": "water_analyzer_titrate", "car": "water", "floor": 1,
		"local_x": 9.2, "local_z": -2.52, "stand_x": 9.2, "stand_z": -1.42,
		"prompt_y_off": 1.85, "radius": 1.90,
		"prompt": "Run Water-Purity Titration", "mode": "hold", "hold_sec": 1.4, "cooldown": 20.0, "sfx": "bubble",
		"gain": {"water": 6, "medicine": 2},
		"say": "Clean reagent test clears a fresh distillate batch (+6 water, +2 medicine).",
	}))
	out.append(_mk({
		"id": "water_membrane_bank", "car": "water", "floor": 1,
		"local_x": 7.6, "local_z": 2.56, "stand_x": 7.6, "stand_z": 1.48,
		"prompt_y_off": 1.78, "radius": 1.85,
		"prompt": "Swap Membrane Cartridge", "mode": "instant", "cooldown": 20.0, "sfx": "valve",
		"cost": {"parts": 2}, "gain": {"water": 7}, "cond_gain": 4.0,
		"say": "Reverse-osmosis cartridge snapped home (+7 water, +4% Water cond).",
	}))
	out.append(_mk({
		"id": "water_filter_ledger", "car": "water", "floor": 1,
		"local_x": 13.6, "local_z": -2.64, "stand_x": 13.6, "stand_z": -1.56,
		"prompt_y_off": 1.50, "radius": 1.80,
		"prompt": "Inspect Purity Logbook", "mode": "inspect", "cooldown": 1.0, "sfx": "page",
		"kicker": "WATER PROCESSING · ARCHIVE BENCH",
		"title": "Kenji's Carriage-Taste Ledger",
		"body": "Margin notes track every copper elbow and tin patch between Car 1 and Car 10. Rear taps carry faint iron tang from the bogie-heated return pipe; Executive decanters run triple-charcoaled through silver mesh. Kenji has won nineteen bets identifying blind samples.",
		"say": "You read Kenji's hand-inked salinity and taste logbook.",
	}))

	# ---- CAR 6: AGRICULTURE (8) ----
	out.append(_mk({
		"id": "agri_pollinator_hive", "car": "agri", "floor": 0,
		"local_x": 12.6, "local_z": -2.42, "stand_x": 12.6, "stand_z": -1.42,
		"prompt_y_off": 1.78, "radius": 1.90,
		"prompt": "Check Pollinator Hive", "mode": "instant", "cooldown": 18.0, "sfx": "bubble",
		"gain": {"food": 4, "morale": 2}, "faction": {"commons": 2},
		"say": "Amber terrarium hums with bumblebees — blossoms set cleanly (+4 food, +2 morale).",
	}))
	out.append(_mk({
		"id": "agri_heirloom_tomato", "car": "agri", "floor": 0,
		"local_x": 9.8, "local_z": 2.48, "stand_x": 9.8, "stand_z": 1.44,
		"prompt_y_off": 1.48, "radius": 1.85,
		"prompt": "Inspect Heirloom Tomato Plant", "mode": "inspect", "cooldown": 1.0, "sfx": "page",
		"flag": "saw_lucia_tomato",
		"kicker": "AGRICULTURE · UNLISTED SPECIMEN",
		"title": "Lucia's Off-Ledger Tomato Vine",
		"body": "Warm overhead spectrum lamps coddle a single knotted vine bearing four glossy crimson tomatoes. It appears on no Directorate inventory sheet; a faded ribbon ties a note to the stake: 'For whichever carriage lost someone this week.'",
		"say": "You pause beside Lucia's unlisted tomato vine.",
	}))
	out.append(_mk({
		"id": "agri_planter_lower_harvest", "car": "agri", "floor": 0,
		"local_x": 3.8, "local_z": 2.58, "stand_x": 3.8, "stand_z": 1.48,
		"prompt_y_off": 1.72, "radius": 1.90,
		"prompt": "Tend Hydroponic Leaf Racks", "mode": "hold", "hold_sec": 1.5, "cooldown": 22.0, "sfx": "chalk",
		"cost": {"water": 2}, "gain": {"food": 8},
		"say": "Trays trimmed and misted — crisp greens go straight to the kitchen (+8 food).",
	}))
	out.append(_mk({
		"id": "agri_grow_lamp_switch", "car": "agri", "floor": 0,
		"local_x": 7.6, "local_z": 2.58, "stand_x": 7.6, "stand_z": 1.48,
		"prompt_y_off": 1.80, "radius": 1.85,
		"prompt": "Boost Grow-Lamp Spectrum", "mode": "instant", "cooldown": 16.0, "sfx": "valve",
		"cost": {"heat": 1}, "gain": {"food": 3, "morale": 1},
		"say": "Full-spectrum canopy lamps brighten across the lower racks (+3 food, +1 morale).",
	}))
	out.append(_mk({
		"id": "agri_seed_vault_pod", "car": "agri", "floor": 1,
		"local_x": 10.8, "local_z": -2.44, "stand_x": 10.8, "stand_z": -1.42,
		"prompt_y_off": 2.05, "radius": 1.95,
		"prompt": "Inspect Cryogenic Seed Vault", "mode": "inspect", "cooldown": 1.0, "sfx": "scanner",
		"flag": "clue_seed_vault",
		"kicker": "AGRICULTURE · UPPER VAULT",
		"title": "Project Meridian Seed Pod 04",
		"body": "Frost beads the brass-and-emerald cryogenic cylinder humming quietly behind armored glass. Inside float vacuum ampoules marked wheat, millet, pine, and clover — stamped 'DO NOT BREAK UNTIL SOIL EXCEEDS +2°C'. It matches the secret manifest Tomas hinted at.",
		"say": "Emerald light reflects off sealed seed ampoules meant for a thawed world.",
	}))
	out.append(_mk({
		"id": "agri_planter_upper_wheat", "car": "agri", "floor": 1,
		"local_x": 7.8, "local_z": 2.58, "stand_x": 7.8, "stand_z": 1.48,
		"prompt_y_off": 1.72, "radius": 1.90,
		"prompt": "Harvest Upper Wheat Tier", "mode": "hold", "hold_sec": 1.5, "cooldown": 22.0, "sfx": "chalk",
		"cost": {"water": 2}, "gain": {"food": 7},
		"say": "Golden heads clipped from the upper nutrient trough (+7 food).",
	}))
	out.append(_mk({
		"id": "agri_corn_rack", "car": "agri", "floor": 1,
		"local_x": 3.8, "local_z": -2.58, "stand_x": 3.8, "stand_z": -1.48,
		"prompt_y_off": 1.72, "radius": 1.85,
		"prompt": "Mist Heritage Corn Stalks", "mode": "instant", "cooldown": 18.0, "sfx": "bubble",
		"gain": {"food": 4}, "car_temp_boost": 1.0,
		"say": "Warm mist settles across the corn canopy (+4 food, +1°C Agri).",
	}))
	out.append(_mk({
		"id": "agri_lamp_bank_upper", "car": "agri", "floor": 1,
		"local_x": 12.2, "local_z": 2.58, "stand_x": 12.2, "stand_z": 1.48,
		"prompt_y_off": 1.80, "radius": 1.85,
		"prompt": "Align Upper Canopy Mirrors", "mode": "instant", "cooldown": 18.0, "sfx": "valve",
		"gain": {"morale": 2}, "cond_gain": 3.0,
		"say": "Reflector hoods balanced across the greenhouse arch (+2 morale, +3% Agri cond).",
	}))

	# ---- CAR 7: MEDICAL (8) ----
	out.append(_mk({
		"id": "med_vitals_cart", "car": "medical", "floor": 0,
		"local_x": 5.6, "local_z": 2.22, "stand_x": 5.6, "stand_z": 1.32,
		"prompt_y_off": 1.65, "radius": 1.85,
		"prompt": "Check Vitals Crash Cart ECG", "mode": "instant", "cooldown": 18.0, "sfx": "scanner",
		"gain": {"morale": 3, "medicine": 2},
		"say": "ECG trace steadies across the ward beds (+3 morale, +2 medicine).",
	}))
	out.append(_mk({
		"id": "med_patient_bed_east", "car": "medical", "floor": 0,
		"local_x": 11.4, "local_z": 2.28, "stand_x": 11.4, "stand_z": 1.32,
		"prompt_y_off": 1.42, "radius": 1.85,
		"prompt": "Comfort Ward Patients", "mode": "instant", "cooldown": 20.0, "sfx": "page",
		"gain": {"morale": 3}, "faction": {"commons": 2, "rear": 2},
		"say": "You spend a quiet minute checking blankets and listening (+3 morale, +2 Commons, +2 Rear).",
	}))
	out.append(_mk({
		"id": "med_amara_terminal", "car": "medical", "floor": 0,
		"local_x": 8.6, "local_z": -2.55, "stand_x": 8.6, "stand_z": -1.46,
		"prompt_y_off": 1.58, "radius": 1.85,
		"prompt": "Inspect Dr. Amara's Ledger", "mode": "inspect", "cooldown": 1.0, "sfx": "scanner",
		"flag": "saw_amara_ledger",
		"kicker": "MEDICAL · DIAGNOSTIC TERMINAL",
		"title": "The 1,140 Turned Away",
		"body": "Beneath the triage spreadsheet sits an encrypted local file Dr. Chen refuses to delete: one thousand one hundred forty names denied antibiotics under the old classification rules. Nearly all lived aft of Carriage 3.",
		"say": "Dr. Amara's private ledger glows softly on the diagnostic screen.",
	}))
	out.append(_mk({
		"id": "med_amara_deliver_kettle", "car": "medical", "floor": 0,
		"local_x": 8.2, "local_z": -2.30, "stand_x": 7.9, "stand_z": -1.42,
		"prompt_y_off": 1.85, "radius": 2.15,
		"prompt": "Deliver Hot Ration Kettle (+7 mor, +4 med)", "mode": "deliver", "cooldown": 4.0, "sfx": "bubble",
		"carry_item": "hot_ration_kettle", "carry_label": "Hot Ration Kettle",
		"gain": {"morale": 7, "medicine": 4}, "car_temp_boost": 2.0, "faction": {"commons": 4, "rear": 3},
		"say": "Hot broth ladled down the infirmary aisle (+7 morale, +4 medicine, +2°C Medical).",
	}))
	out.append(_mk({
		"id": "med_pharmacy_still", "car": "medical", "floor": 1,
		"local_x": 6.4, "local_z": -2.45, "stand_x": 6.4, "stand_z": -1.40,
		"prompt_y_off": 1.88, "radius": 1.95,
		"prompt": "Distill Antiseptic Batch", "mode": "hold", "hold_sec": 1.8, "cooldown": 24.0, "sfx": "bubble",
		"cost": {"water": 3}, "gain": {"medicine": 7},
		"say": "Emerald tincture drips steadily into sterile borosilicate flasks (+7 medicine).",
	}))
	out.append(_mk({
		"id": "med_apothecary_shelves", "car": "medical", "floor": 1,
		"local_x": 7.6, "local_z": 2.58, "stand_x": 7.6, "stand_z": 1.48,
		"prompt_y_off": 1.85, "radius": 1.85,
		"prompt": "Sort Apothecary Tinctures", "mode": "instant", "cooldown": 18.0, "sfx": "page",
		"gain": {"medicine": 3},
		"say": "Unlabeled amber vials sorted and inventoried (+3 medicine).",
	}))
	out.append(_mk({
		"id": "med_consultation_table", "car": "medical", "floor": 1,
		"local_x": 10.4, "local_z": -2.50, "stand_x": 10.4, "stand_z": -1.38,
		"prompt_y_off": 1.45, "radius": 1.85,
		"prompt": "Inspect Triage Case Notes", "mode": "inspect", "cooldown": 1.0, "sfx": "page",
		"kicker": "MEDICAL · UPPER WARD",
		"title": "Yusuf's Fever Charts",
		"body": "Stacked beside tin tea cups sit hand-drawn temperature curves for recovering children from the Rear and directors from Car 9 alike. In the margins Yusuf jotted phonetic lyrics to old lullabies that calm panic during storm blackouts.",
		"say": "You scan Yusuf's neatly ruled fever charts.",
	}))
	out.append(_mk({
		"id": "med_ward_cabinet_upper", "car": "medical", "floor": 1,
		"local_x": 14.6, "local_z": 2.58, "stand_x": 14.6, "stand_z": 1.48,
		"prompt_y_off": 1.85, "radius": 1.85,
		"prompt": "Calibrate Sterilizer Valve", "mode": "instant", "cooldown": 20.0, "sfx": "valve",
		"cost": {"parts": 2}, "gain": {"medicine": 4}, "cond_gain": 4.0,
		"say": "Autoclave seals tightened — clean bandages ready (+4 medicine, +4% Medical cond).",
	}))

	# ---- CAR 8: EXECUTIVE (8) ----
	out.append(_mk({
		"id": "exec_council_dossier", "car": "exec", "floor": 1,
		"local_x": 9.0, "local_z": 2.24, "stand_x": 9.0, "stand_z": 0.92,
		"prompt_y_off": 1.55, "radius": 2.05,
		"prompt": "Inspect Council Dossier", "mode": "inspect", "cooldown": 1.0, "sfx": "page",
		"flag": "clue_council_goblets", "gain": {"morale": 2},
		"kicker": "EXECUTIVE · GRAND COUNCIL CHAMBER",
		"title": "Seven Chairs, Poisoned Goblets",
		"body": "Two crystal goblets lie overturned on crimson velvet beside a cracked wax seal. Beneath the brass magnifying glass, bitter-almond residue rims the glass stems — and the final page of the original Mission Charter has been cleanly torn from its spine. Someone inside Executive wanted the council silent before the storm hit.",
		"say": "Forensic inspection logged — poisoned goblets and a missing charter page.",
	}))
	out.append(_mk({
		"id": "exec_brass_gramophone", "car": "exec", "floor": 0,
		"local_x": 8.1, "local_z": 2.46, "stand_x": 8.1, "stand_z": 1.44,
		"prompt_y_off": 1.72, "radius": 1.85,
		"prompt": "Toggle Chamber Gramophone", "mode": "instant", "cooldown": 10.0, "sfx": "gramophone",
		"gain": {"morale": 4}, "faction": {"directorate": 2, "commons": 1},
		"say": "Warm brass notes echo down the mahogany salon (+4 morale).",
	}))
	out.append(_mk({
		"id": "exec_cocktail_bar", "car": "exec", "floor": 0,
		"local_x": 9.0, "local_z": -2.62, "stand_x": 9.0, "stand_z": -1.52,
		"prompt_y_off": 1.62, "radius": 1.85,
		"prompt": "Pour Director's Reserve", "mode": "instant", "cooldown": 20.0, "sfx": "bubble",
		"cost": {"food": 2}, "gain": {"morale": 5, "order": 2}, "faction": {"directorate": 2},
		"say": "A quiet toast steadies frayed nerves in Executive (+5 morale, +2 order).",
	}))
	out.append(_mk({
		"id": "exec_archive_pickup", "car": "exec", "floor": 0,
		"local_x": 4.8, "local_z": -2.74, "stand_x": 4.8, "stand_z": -1.56,
		"prompt_y_off": 2.05, "radius": 1.95,
		"prompt": "Pick Up Archive Dossier", "mode": "pickup", "cooldown": 2.0, "sfx": "page",
		"carry_item": "archive_dossier", "carry_label": "Archive Dossier", "flag": "picked_archive_dossier",
		"say": "You take the sealed Archive Dossier — deliver it to the Locomotive Bridge chart table.",
	}))
	out.append(_mk({
		"id": "exec_archive_burned", "car": "exec", "floor": 0,
		"local_x": 12.6, "local_z": -2.74, "stand_x": 12.6, "stand_z": -1.56,
		"prompt_y_off": 2.05, "radius": 1.90,
		"prompt": "Inspect Burned Decrees", "mode": "inspect", "cooldown": 1.0, "sfx": "page",
		"flag": "saw_burned_decrees",
		"kicker": "EXECUTIVE · TOMAS'S ARCHIVE",
		"title": "Ash-Edged Year One Decrees",
		"body": "Half-charred directives sit bound in linen ribbon — orders to weld shut the rear bulkhead during the First Winter, signed by three council members who later disavowed them. Tomas saved every scorched margin.",
		"say": "You leaf cautiously through the scorched Year One decrees.",
	}))
	out.append(_mk({
		"id": "exec_dining_table", "car": "exec", "floor": 0,
		"local_x": 10.6, "local_z": 2.30, "stand_x": 10.6, "stand_z": 1.28,
		"prompt_y_off": 1.48, "radius": 1.80,
		"prompt": "Inspect Salon Dining Settings", "mode": "inspect", "cooldown": 1.0, "sfx": "page",
		"kicker": "EXECUTIVE · DINING SALON",
		"title": "Crisp Linen Over Frozen Rails",
		"body": "Heavy silver stays clamped by magnetic table rails so no wine goblet spills across the Alps. Yet two fewer places are laid each month as supply austerity tightens even behind the brass doors.",
		"say": "You inspect the weighted silverware clamped to the mahogany table.",
	}))
	out.append(_mk({
		"id": "exec_salon_lounge", "car": "exec", "floor": 0,
		"local_x": 4.2, "local_z": 2.44, "stand_x": 4.2, "stand_z": 1.38,
		"prompt_y_off": 1.48, "radius": 1.85,
		"prompt": "Warm by Salon Lounge", "mode": "instant", "cooldown": 18.0, "sfx": "gramophone",
		"gain": {"morale": 3}, "car_temp_boost": 1.5,
		"say": "Brass radiators purr gently beside the velvet sofa (+3 morale, +1.5°C Exec).",
	}))
	out.append(_mk({
		"id": "exec_council_credenza", "car": "exec", "floor": 1,
		"local_x": 8.8, "local_z": -2.62, "stand_x": 8.8, "stand_z": -1.56,
		"prompt_y_off": 1.52, "radius": 1.85,
		"prompt": "Review Seal Registry", "mode": "instant", "cooldown": 20.0, "sfx": "page",
		"gain": {"order": 3}, "faction": {"directorate": 2},
		"say": "Council wax-seal ledger audited and stamped (+3 order, +2 Directorate).",
	}))

	# ---- CAR 9: LOCOMOTIVE (10 — all 8 previously disabled Bridge/Reactor stations + 2) ----
	out.append(_mk({
		"id": "loco_breaker_panel", "car": "loco", "floor": 0,
		"local_x": 13.6, "local_z": 2.54, "stand_x": 13.6, "stand_z": 1.46,
		"prompt_y_off": 1.92, "radius": 1.95,
		"prompt": "Grid Master Breakers", "mode": "instant", "cooldown": 4.0, "sfx": "power",
		"loco_delegate": "breaker_panel",
	}))
	out.append(_mk({
		"id": "loco_diagnostic_bench", "car": "loco", "floor": 0,
		"local_x": 6.0, "local_z": 2.48, "stand_x": 6.0, "stand_z": 1.42,
		"prompt_y_off": 1.72, "radius": 1.95,
		"prompt": "50 Hz Core Diagnostics", "mode": "instant", "cooldown": 6.0, "sfx": "scanner",
		"loco_delegate": "diagnostic_bench",
	}))
	out.append(_mk({
		"id": "loco_work_bench", "car": "loco", "floor": 0,
		"local_x": 2.6, "local_z": 2.46, "stand_x": 2.6, "stand_z": 1.42,
		"prompt_y_off": 1.68, "radius": 1.95,
		"prompt": "Emergency Repair Bench", "mode": "instant", "cooldown": 4.0, "sfx": "forge",
		"loco_delegate": "work_bench",
	}))
	out.append(_mk({
		"id": "loco_throttle_quadrant", "car": "loco", "floor": 1,
		"local_x": 15.8, "local_z": -1.85, "stand_x": 15.1, "stand_z": -1.25,
		"prompt_y_off": 1.75, "radius": 1.95,
		"prompt": "Master Throttle Lever", "mode": "instant", "cooldown": 1.0, "sfx": "valve",
		"loco_delegate": "throttle_quadrant",
	}))
	out.append(_mk({
		"id": "loco_foghorn_pull", "car": "loco", "floor": 1,
		"local_x": 15.8, "local_z": 1.15, "stand_x": 15.1, "stand_z": 1.05,
		"prompt_y_off": 2.02, "radius": 1.90,
		"prompt": "Blast Foghorn", "mode": "instant", "cooldown": 3.0, "sfx": "horn",
		"loco_delegate": "foghorn_pull",
	}))
	out.append(_mk({
		"id": "loco_headlight_switch", "car": "loco", "floor": 1,
		"local_x": 15.8, "local_z": 1.85, "stand_x": 15.1, "stand_z": 1.38,
		"prompt_y_off": 1.75, "radius": 1.90,
		"prompt": "Prow Searchlight Mode", "mode": "instant", "cooldown": 1.0, "sfx": "power",
		"loco_delegate": "headlight_switch",
	}))
	out.append(_mk({
		"id": "loco_tannoy_mic", "car": "loco", "floor": 1,
		"local_x": 11.8, "local_z": 1.98, "stand_x": 11.8, "stand_z": 1.25,
		"prompt_y_off": 1.85, "radius": 1.90,
		"prompt": "Train-Wide PA Broadcast", "mode": "instant", "cooldown": 4.0, "sfx": "alert",
		"loco_delegate": "tannoy_mic",
	}))
	out.append(_mk({
		"id": "loco_nav_map", "car": "loco", "floor": 1,
		"local_x": 9.2, "local_z": -2.18, "stand_x": 9.2, "stand_z": -1.28,
		"prompt_y_off": 1.78, "radius": 1.95,
		"prompt": "4,100 km Loop Chart", "mode": "instant", "cooldown": 3.0, "sfx": "scanner",
		"loco_delegate": "nav_map",
	}))
	out.append(_mk({
		"id": "loco_nav_deliver_dossier", "car": "loco", "floor": 1,
		"local_x": 9.6, "local_z": -2.18, "stand_x": 9.75, "stand_z": -1.28,
		"prompt_y_off": 2.05, "radius": 2.15,
		"prompt": "Cross-Reference Archive Dossier (+6 ord, +5 mor)", "mode": "deliver", "cooldown": 4.0, "sfx": "page",
		"carry_item": "archive_dossier", "carry_label": "Archive Dossier",
		"gain": {"order": 6, "morale": 5}, "faction": {"guild": 4, "directorate": -2},
		"flag": "delivered_archive_dossier",
		"say": "Archive coordinates overlaid on the holographic 4,100 km chart (+6 order, +5 morale, +4 Guild).",
	}))
	out.append(_mk({
		"id": "loco_comms_relay", "car": "loco", "floor": 1,
		"local_x": 4.6, "local_z": 2.58, "stand_x": 4.6, "stand_z": 1.46,
		"prompt_y_off": 1.95, "radius": 1.85,
		"prompt": "Inspect Comms Relay Rig", "mode": "inspect", "cooldown": 1.0, "sfx": "scanner",
		"kicker": "LOCOMOTIVE · BRIDGE COMMS",
		"title": "Shortwave Beacon Receiver",
		"body": "Amber phosphor flickers across static from seven continents. Once every loop, a repeating carrier tone pulses from a latitude crossed out in red grease pencil on Ilya's secondary chart.",
		"say": "You listen briefly to the repeating static pulse on the relay deck.",
	}))

	return out
