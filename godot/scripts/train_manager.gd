class_name TrainManager
extends Node3D

# Loads all 10 Cycles-baked Snowpiercer carriage GLBs (rear -> loco),
# articulates them onto TrackSpline, manages Smart Cutaway walls/roofs/windows,
# ladders, sliding gangway doors, reactor core, headlights, steam plumes,
# pneumatic coupling mist, undercarriage brake sparks, and pooled interior lights.

var rigs: Array[Dictionary] = []
var _doors: Array[Dictionary] = []
var _interior_lights: Array[OmniLight3D] = []
var _lantern_light: OmniLight3D

var _headlight_center: MeshInstance3D
var _headlight_l: MeshInstance3D
var _headlight_r: MeshInstance3D
var _headlight_mat_c: StandardMaterial3D
var _headlight_mat_s: StandardMaterial3D

var _steam_puffs: Array[Dictionary] = []
var _mist_puffs: Array[Dictionary] = []
var _spark_mm: MultiMeshInstance3D
var _spark_mat: StandardMaterial3D
var _spark_seeds: Array[Vector4] = []

var _reactor_ring_a: MeshInstance3D
var _reactor_ring_b: MeshInstance3D
var _reactor_core_mat: StandardMaterial3D

var _interior_glass_mat: StandardMaterial3D
var _bellows_mat: StandardMaterial3D
var _brass_mat: StandardMaterial3D
var _steel_dark_mat: StandardMaterial3D
var _obsidian_hull_mat: StandardMaterial3D
var _steel_brushed_mat: StandardMaterial3D
var _inner_floor_mat: StandardMaterial3D
var _snow_roof_mat: StandardMaterial3D
var _log_screens: Array[Dictionary] = []
var _interiors: CarriageInteriors
var _last_t: float = -1.0


func _ready() -> void:
	_interior_glass_mat = StandardMaterial3D.new()
	_interior_glass_mat.albedo_color = Color(0.76, 0.90, 0.98, 0.14)
	_interior_glass_mat.emission_enabled = true
	_interior_glass_mat.emission = Color(0.14, 0.22, 0.30)
	_interior_glass_mat.emission_energy_multiplier = 0.08
	_interior_glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_interior_glass_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_interior_glass_mat.roughness = 0.10

	_bellows_mat = StandardMaterial3D.new()
	_bellows_mat.albedo_color = Color8(14, 18, 24)
	_bellows_mat.roughness = 0.84
	_bellows_mat.metallic = 0.35

	_brass_mat = StandardMaterial3D.new()
	_brass_mat.albedo_color = Color8(214, 168, 86)
	_brass_mat.metallic = 0.88
	_brass_mat.roughness = 0.28

	_steel_dark_mat = StandardMaterial3D.new()
	_steel_dark_mat.albedo_color = Color8(18, 23, 30)
	_steel_dark_mat.metallic = 0.78
	_steel_dark_mat.roughness = 0.44

	_obsidian_hull_mat = StandardMaterial3D.new()
	_obsidian_hull_mat.albedo_color = Color8(19, 24, 32)
	_obsidian_hull_mat.metallic = 0.78
	_obsidian_hull_mat.roughness = 0.34

	_steel_brushed_mat = StandardMaterial3D.new()
	_steel_brushed_mat.albedo_color = Color8(138, 152, 166)
	_steel_brushed_mat.metallic = 0.86
	_steel_brushed_mat.roughness = 0.28

	_inner_floor_mat = StandardMaterial3D.new()
	_inner_floor_mat.albedo_color = Color8(36, 40, 48)
	_inner_floor_mat.roughness = 0.78

	_snow_roof_mat = StandardMaterial3D.new()
	_snow_roof_mat.albedo_color = Color8(208, 222, 236)
	_snow_roof_mat.roughness = 0.88

	_interiors = CarriageInteriors.new(_steel_dark_mat, _brass_mat, _interior_glass_mat)

	# Fixed WebGL 2 light pool: 5 interior OmniLight3D + 1 Commander lantern (+ 2 global directional = 8 total)
	for i in range(5):
		var pl := OmniLight3D.new()
		pl.name = "InteriorLight_%d" % i
		pl.light_color = Color(1.0, 0.80, 0.52)
		pl.light_energy = 2.6
		pl.omni_range = 24.0
		pl.omni_attenuation = 1.25
		pl.shadow_enabled = false
		add_child(pl)
		_interior_lights.append(pl)

	_lantern_light = OmniLight3D.new()
	_lantern_light.name = "LanternLight"
	_lantern_light.light_color = Color(1.0, 0.74, 0.38)
	_lantern_light.light_energy = 2.8
	_lantern_light.omni_range = 12.0
	_lantern_light.omni_attenuation = 1.45
	_lantern_light.shadow_enabled = false
	add_child(_lantern_light)

	var init_cars: Array = GameData.initial_carriages()
	for i in range(init_cars.size()):
		_build_carriage_rig(init_cars[i], i, init_cars.size())

	_build_headlights()
	_build_steam_and_mist()
	_build_brake_sparks()


func _load_glb(path: String) -> Node3D:
	if not ResourceLoader.exists(path):
		return Node3D.new()
	var packed: PackedScene = load(path) as PackedScene
	if packed == null:
		return Node3D.new()
	var inst: Node = packed.instantiate()
	if inst is Node3D:
		return inst as Node3D
	var w := Node3D.new()
	w.add_child(inst)
	return w


func _collect_by_prefix(root: Node, prefix: String, out: Array[Node3D]) -> void:
	for ch in root.get_children():
		if ch.name.begins_with(prefix) and ch is Node3D:
			out.append(ch as Node3D)
		else:
			_collect_by_prefix(ch, prefix, out)


func _collect_window_meshes(root: Node, out: Array[MeshInstance3D]) -> void:
	if root is MeshInstance3D:
		var mi := root as MeshInstance3D
		var nm: String = mi.name.to_lower()
		var is_win: bool = ("win_" in nm) or ("glass" in nm) or ("window" in nm)
		if not is_win and mi.mesh != null and mi.mesh.get_surface_count() > 0:
			var smat: Material = mi.get_active_material(0)
			if smat != null and ("glass" in smat.resource_name.to_lower()):
				is_win = true
		if is_win:
			out.append(mi)
	for ch in root.get_children():
		_collect_window_meshes(ch, out)


func _v3_box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material, rot: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	mi.position = pos
	mi.rotation = rot
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func _build_v3_side_wall(side: float, node_name: String, is_loco: bool, hull_mat: Material, win_meshes: Array[MeshInstance3D]) -> Node3D:
	var wg := Node3D.new()
	wg.name = node_name
	var wall_len: float = GameData.CAR_LEN - 0.8 if is_loco else GameData.CAR_LEN
	var cx: float = wall_len * 0.5
	var z_pos: float = side * GameData.CAR_HALF_W
	var eave_h: float = 0.56
	var eave_tilt: float = side * -0.44
	var rib_h: float = GameData.ROOF_Y - GameData.LOWER_Y - 0.62

	if is_loco:
		# Solid obsidian armored flank + 2 compact aft engineering windows + 4 louver vents
		_v3_box(wg, Vector3(wall_len, 3.60, 0.30), Vector3(cx, GameData.LOWER_Y + 1.80, z_pos), hull_mat)
		_v3_box(wg, Vector3(2.10, 3.00, 0.30), Vector3(1.05, GameData.UPPER_Y + 1.50, z_pos), hull_mat)
		_v3_box(wg, Vector3(3.10, 1.00, 0.30), Vector3(3.65, GameData.UPPER_Y + 0.50, z_pos), hull_mat)
		_v3_box(wg, Vector3(3.10, 0.90, 0.30), Vector3(3.65, GameData.ROOF_Y - 0.80, z_pos), hull_mat)
		_v3_box(wg, Vector3(12.00, 3.00, 0.32), Vector3(11.20, GameData.UPPER_Y + 1.50, z_pos), hull_mat)

		var awin := _v3_box(wg, Vector3(3.08, 1.44, 0.08), Vector3(3.65, GameData.UPPER_Y + 1.72, z_pos), _interior_glass_mat)
		win_meshes.append(awin)
		_v3_box(wg, Vector3(0.18, 1.48, 0.30), Vector3(3.65, GameData.UPPER_Y + 1.72, z_pos), _steel_dark_mat)

		for lx_pos in [6.8, 9.6, 12.6, 15.2]:
			_v3_box(wg, Vector3(1.95, 2.55, 0.10), Vector3(lx_pos, GameData.UPPER_Y + 0.65, z_pos + side * 0.14), _steel_dark_mat)
			for sl in range(7):
				_v3_box(wg, Vector3(1.76, 0.11, 0.08), Vector3(lx_pos, GameData.UPPER_Y - 0.35 + float(sl) * 0.32, z_pos + side * 0.17), _steel_brushed_mat)

		for rx in [0.18, 5.3, 8.2, 11.1, 14.0, 17.0]:
			_v3_box(wg, Vector3(0.34, rib_h, 0.38), Vector3(rx, GameData.LOWER_Y + rib_h * 0.5, z_pos + side * 0.08), _steel_dark_mat)
	else:
		# Double-deck obsidian passenger flank with 9 framed panoramic window bays per deck
		var bay_count: int = 9
		_v3_box(wg, Vector3(wall_len, 1.20, 0.26), Vector3(cx, GameData.LOWER_Y + 0.60, z_pos), hull_mat)
		_v3_box(wg, Vector3(wall_len, 1.72, 0.28), Vector3(cx, GameData.UPPER_Y + 0.04, z_pos), hull_mat)
		_v3_box(wg, Vector3(wall_len, 0.58, 0.26), Vector3(cx, GameData.ROOF_Y - 0.88, z_pos), hull_mat)

		for ex in [0.14, wall_len - 0.14]:
			_v3_box(wg, Vector3(0.30, rib_h, 0.36), Vector3(ex, GameData.LOWER_Y + rib_h * 0.5, z_pos + side * 0.05), _steel_dark_mat)

		for b in range(1, bay_count):
			var mx: float = (float(b) / float(bay_count)) * wall_len
			var is_major: bool = (b % 3 == 0)
			var m_w: float = 0.26 if is_major else 0.14
			var m_d: float = 0.34 if is_major else 0.24
			_v3_box(wg, Vector3(m_w, rib_h, m_d), Vector3(mx, GameData.LOWER_Y + rib_h * 0.5, z_pos + side * (0.04 if is_major else 0.01)), _steel_dark_mat)
			if is_major:
				_v3_box(wg, Vector3(m_w + 0.02, eave_h, 0.36), Vector3(mx, GameData.ROOF_Y - 0.34, z_pos - side * 0.21), _steel_dark_mat, Vector3(eave_tilt, 0.0, 0.0))

		for wy in [GameData.LOWER_Y + 2.02, GameData.UPPER_Y + 1.66]:
			var win := _v3_box(wg, Vector3(wall_len - 0.32, 1.54, 0.07), Vector3(cx, wy, z_pos), _interior_glass_mat)
			win_meshes.append(win)
			_v3_box(wg, Vector3(wall_len - 0.10, 0.08, 0.32), Vector3(cx, wy - 0.79, z_pos + side * 0.03), _steel_brushed_mat)
			_v3_box(wg, Vector3(wall_len - 0.10, 0.08, 0.30), Vector3(cx, wy + 0.79, z_pos + side * 0.02), _steel_dark_mat)

	# Shared brushed-steel beltline, Art-Deco gold mid/brow pinstripes & tumblehome eave
	_v3_box(wg, Vector3(wall_len + 0.04, 0.14, 0.09), Vector3(cx, GameData.UPPER_Y - 0.04, z_pos + side * 0.15), _steel_brushed_mat)
	_v3_box(wg, Vector3(wall_len + 0.04, 0.04, 0.06), Vector3(cx, GameData.UPPER_Y - 0.16, z_pos + side * 0.16), _brass_mat)
	_v3_box(wg, Vector3(wall_len + 0.06, 0.06, 0.08), Vector3(cx, GameData.ROOF_Y - 0.62, z_pos + side * 0.13), _brass_mat)
	_v3_box(wg, Vector3(wall_len + 0.02, eave_h, 0.28), Vector3(cx, GameData.ROOF_Y - 0.34, z_pos - side * 0.23), _steel_dark_mat, Vector3(eave_tilt, 0.0, 0.0))
	return wg


func _build_v3_obsidian_shell(c: Dictionary, is_loco: bool, is_rear: bool, holder: Node3D, walls_pos: Array[Node3D], walls_neg: Array[Node3D], roofs: Array[Node3D], win_meshes: Array[MeshInstance3D]) -> void:
	var hull_mat := _obsidian_hull_mat.duplicate() as StandardMaterial3D
	hull_mat.albedo_color = Color8(19, 24, 32).lerp(Color(String(c["color"])), 0.18)

	# Chassis underframe + twin heavy bogies + steel wheelsets
	_v3_box(holder, Vector3(GameData.CAR_LEN - 0.10, 0.46, GameData.CAR_HALF_W * 1.92), Vector3(GameData.CAR_LEN * 0.5, 0.14, 0.0), _steel_dark_mat)
	for bx in [3.6, 14.4]:
		_v3_box(holder, Vector3(3.4, 0.42, 4.4), Vector3(bx, -0.26, 0.0), _steel_dark_mat)
		for ax in [-1.05, 1.05]:
			var w := MeshInstance3D.new()
			var cm := CylinderMesh.new()
			cm.top_radius = 0.44
			cm.bottom_radius = 0.44
			cm.height = 4.65
			cm.radial_segments = 12
			w.mesh = cm
			w.material_override = _steel_brushed_mat
			w.rotation.x = PI * 0.5
			w.position = Vector3(bx + ax, -0.44, 0.0)
			holder.add_child(w)

	# Lower floor & upper mezzanine deck
	var floor_mat := _inner_floor_mat.duplicate() as StandardMaterial3D
	floor_mat.albedo_color = _inner_floor_mat.albedo_color.lerp(Color(String(c["color"])), 0.30)
	_v3_box(holder, Vector3(GameData.CAR_LEN - 0.08, 0.14, GameData.CAR_HALF_W * 1.95), Vector3(GameData.CAR_LEN * 0.5, GameData.LOWER_Y - 0.07, 0.0), floor_mat)
	var u_len: float = GameData.CAR_LEN - 0.8 if is_loco else GameData.CAR_LEN - 0.08
	_v3_box(holder, Vector3(u_len, 0.14, GameData.CAR_HALF_W * 1.94), Vector3(u_len * 0.5, GameData.UPPER_Y - 0.07, 0.0), floor_mat)

	# End bulkheads with open 2.30m centered gangway portals on both decks
	var ends: Array[float] = []
	if is_loco:
		ends = [0.0]
	elif is_rear:
		ends = [GameData.CAR_LEN]
	else:
		ends = [0.0, GameData.CAR_LEN]
	for ex in ends:
		for fl in [0, 1]:
			var fy: float = GameData.deck_base_y(fl)
			var panel_w: float = GameData.CAR_HALF_W - GameData.DOOR_HALF_Z
			for side in [-1.0, 1.0]:
				_v3_box(holder, Vector3(0.22, GameData.DECK_HEIGHT, panel_w), Vector3(ex, fy + GameData.DECK_HEIGHT * 0.5, side * (GameData.DOOR_HALF_Z + panel_w * 0.5)), _steel_dark_mat)
			_v3_box(holder, Vector3(0.24, 0.45, GameData.DOOR_HALF_Z * 2.04), Vector3(ex, fy + GameData.DECK_HEIGHT - 0.22, 0.0), _steel_dark_mat)
			for side in [-1.0, 1.0]:
				_v3_box(holder, Vector3(0.28, GameData.DECK_HEIGHT - 0.45, 0.12), Vector3(ex, fy + (GameData.DECK_HEIGHT - 0.45) * 0.5, side * (GameData.DOOR_HALF_Z + 0.06)), _brass_mat)
	if is_rear:
		_v3_box(holder, Vector3(0.28, GameData.ROOF_Y - GameData.LOWER_Y, GameData.CAR_HALF_W * 2.0), Vector3(0.0, (GameData.ROOF_Y + GameData.LOWER_Y) * 0.5, 0.0), hull_mat)

	# Side walls (Smart Cutaway controllable)
	var wall_pos := _build_v3_side_wall(1.0, "Wall_PosZ", is_loco, hull_mat, win_meshes)
	var wall_neg := _build_v3_side_wall(-1.0, "Wall_NegZ", is_loco, hull_mat, win_meshes)
	holder.add_child(wall_pos)
	holder.add_child(wall_neg)
	walls_pos.append(wall_pos)
	walls_neg.append(wall_neg)

	# Aerodynamic vaulted roof shell + snowdrifts hugging shoulders
	var roof_grp := Node3D.new()
	roof_grp.name = "Roof_Shell"
	var roof_len: float = GameData.CAR_LEN - 0.8 if is_loco else GameData.CAR_LEN + 0.16
	var crown_w: float = (GameData.CAR_HALF_W - 0.36) * 2.0
	_v3_box(roof_grp, Vector3(roof_len, 0.24, crown_w), Vector3(roof_len * 0.5, GameData.ROOF_Y + 0.10, 0.0), _steel_dark_mat)
	_v3_box(roof_grp, Vector3(roof_len + 0.04, 0.26, crown_w - 1.35), Vector3(roof_len * 0.5, GameData.ROOF_Y + 0.30, 0.0), hull_mat)
	for vx in [4.5, 13.0]:
		if is_loco and vx > 11.5:
			continue
		_v3_box(roof_grp, Vector3(2.4, 0.20, 1.8), Vector3(vx, GameData.ROOF_Y + 0.48, 0.0), _steel_brushed_mat)
	for side in [-1.0, 1.0]:
		_v3_box(roof_grp, Vector3(roof_len - 0.6, 0.14, 0.85), Vector3(roof_len * 0.5, GameData.ROOF_Y + 0.28, side * (crown_w * 0.5 - 0.45)), _snow_roof_mat)
	holder.add_child(roof_grp)
	roofs.append(roof_grp)


func _build_carriage_rig(c: Dictionary, idx: int, total: int) -> void:
	var cid: String = String(c["id"])
	var is_loco: bool = (cid == "loco")
	var is_rear: bool = (idx == 0)
	var pivot := Node3D.new()
	pivot.name = "Car_%02d_%s" % [idx, cid]
	pivot.position.x = (float(idx) + 0.5) * GameData.CAR_LEN
	add_child(pivot)

	var holder := Node3D.new()
	holder.position.x = -GameData.CAR_LEN * 0.5
	pivot.add_child(holder)

	var walls_pos: Array[Node3D] = []
	var walls_neg: Array[Node3D] = []
	var roofs: Array[Node3D] = []
	var win_meshes: Array[MeshInstance3D] = []
	_build_v3_obsidian_shell(c, is_loco, is_rear, holder, walls_pos, walls_neg, roofs, win_meshes)

	# Ensure opaque armored back-side readability on interior walls
	var interior_grp := Node3D.new()
	interior_grp.name = "InteriorExtras"
	holder.add_child(interior_grp)

	# Opaque inter-carriage seal shown only in fulltrain exterior view
	var ext_seal := Node3D.new()
	ext_seal.name = "ExtSeal"
	ext_seal.visible = false
	holder.add_child(ext_seal)

	# Exterior window glow material (warm amber vs cool ice-blue contrast)
	var is_cool: bool = cid in ["medical", "water", "security"]
	var ext_win_mat := StandardMaterial3D.new()
	ext_win_mat.albedo_color = Color8(53, 80, 100) if is_cool else Color8(75, 56, 24)
	ext_win_mat.emission_enabled = true
	ext_win_mat.emission = Color8(204, 236, 255) if is_cool else Color8(255, 206, 112)
	ext_win_mat.emission_energy_multiplier = 1.65 if int(c["power"]) > 0 else 0.08
	ext_win_mat.roughness = 0.22
	ext_win_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	# Inter-carriage bellows + sliding double-leaf gangway doors
	if idx < total - 1:
		var b_h: float = GameData.ROOF_Y - GameData.LOWER_Y - 0.1
		var b_mid_y: float = GameData.LOWER_Y + b_h * 0.5
		var seal := MeshInstance3D.new()
		var sb := BoxMesh.new()
		sb.size = Vector3(0.95, b_h, GameData.CAR_HALF_W * 1.88)
		seal.mesh = sb
		seal.material_override = _bellows_mat
		seal.position = Vector3(GameData.CAR_LEN, b_mid_y, 0.0)
		ext_seal.add_child(seal)

		for rx in [-0.34, 0.0, 0.34]:
			for side in [-1.0, 1.0]:
				var rib := MeshInstance3D.new()
				var rb := BoxMesh.new()
				rb.size = Vector3(0.18, b_h, 0.36)
				rib.mesh = rb
				rib.material_override = _bellows_mat
				rib.position = Vector3(GameData.CAR_LEN + rx, b_mid_y, side * (GameData.CAR_HALF_W * 0.88))
				holder.add_child(rib)

		for fl in [0, 1]:
			var dy: float = GameData.deck_base_y(fl) + 1.58
			var door_l := MeshInstance3D.new()
			var db := BoxMesh.new()
			db.size = Vector3(0.12, 3.12, GameData.DOOR_HALF_Z)
			door_l.mesh = db
			door_l.material_override = _steel_dark_mat
			door_l.position = Vector3(GameData.CAR_LEN, dy, -GameData.DOOR_HALF_Z * 0.5)
			var door_r := door_l.duplicate() as MeshInstance3D
			door_r.position.z = GameData.DOOR_HALF_Z * 0.5
			interior_grp.add_child(door_l)
			interior_grp.add_child(door_r)
			_doors.append({
				"world_x": float(idx + 1) * GameData.CAR_LEN,
				"floor": fl,
				"left": door_l,
				"right": door_r,
				"open": 0.0,
			})

	# Rear solid seal backup on rear car
	if idx == 0:
		var rseal := MeshInstance3D.new()
		var rsb := BoxMesh.new()
		rsb.size = Vector3(0.28, GameData.ROOF_Y - GameData.LOWER_Y, GameData.CAR_HALF_W * 1.96)
		rseal.mesh = rsb
		rseal.material_override = _steel_dark_mat
		rseal.position = Vector3(-0.08, (GameData.ROOF_Y + GameData.LOWER_Y) * 0.5, 0.0)
		ext_seal.add_child(rseal)

	# 13-rung Brass/Steel Ladder connecting lower & upper decks
	var lx: float = GameData.ladder_local_x(idx)
	var lad_h: float = GameData.DECK_HEIGHT + 0.72
	for s_off in [-0.34, 0.34]:
		var rail := MeshInstance3D.new()
		var cy := CylinderMesh.new()
		cy.top_radius = 0.04
		cy.bottom_radius = 0.04
		cy.height = lad_h
		rail.mesh = cy
		rail.material_override = _brass_mat
		rail.position = Vector3(lx + s_off, GameData.LOWER_Y + lad_h * 0.5, GameData.LADDER_Z)
		interior_grp.add_child(rail)
	for r in range(13):
		var rung := MeshInstance3D.new()
		var rbox := BoxMesh.new()
		rbox.size = Vector3(0.68, 0.05, 0.05)
		rung.mesh = rbox
		rung.material_override = _steel_dark_mat
		rung.position = Vector3(lx, GameData.LOWER_Y + 0.30 + float(r) * 0.28, GameData.LADDER_Z)
		interior_grp.add_child(rung)
	# Glowing amber ladder floor marker
	var marker := MeshInstance3D.new()
	var mm := TorusMesh.new()
	mm.inner_radius = 0.32
	mm.outer_radius = 0.44
	var mmat := StandardMaterial3D.new()
	mmat.albedo_color = Color(1.0, 0.72, 0.30, 0.68)
	mmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	marker.mesh = mm
	marker.material_override = mmat
	marker.position = Vector3(lx, GameData.LOWER_Y + 0.04, GameData.LADDER_Z + 0.42)
	interior_grp.add_child(marker)

	# Locomotive priority redesign: v3 obsidian armored prow + panoramic glass windshield + live HUD bridge
	if is_loco:
		_interiors.build_loco_interior(holder, interior_grp, ext_seal, win_meshes)

	# Wall-mounted Engineering Log Terminals for this carriage
	for entry in GameData.get_car_engineering_logs(cid):
		var term_y: float = GameData.deck_base_y(int(entry["floor"])) + 1.38
		var term_pos := Vector3(float(entry["local_x"]), term_y, float(entry["local_z"]))
		var casing := MeshInstance3D.new()
		var cb := BoxMesh.new()
		cb.size = Vector3(0.92, 0.72, 0.16)
		casing.mesh = cb
		casing.material_override = _steel_dark_mat
		casing.position = term_pos
		interior_grp.add_child(casing)

		var bezel := MeshInstance3D.new()
		var bzb := BoxMesh.new()
		bzb.size = Vector3(0.98, 0.08, 0.22)
		bezel.mesh = bzb
		bezel.material_override = _brass_mat
		bezel.position = term_pos + Vector3(0.0, -0.37, 0.04)
		interior_grp.add_child(bezel)

		var screen := MeshInstance3D.new()
		var sb := BoxMesh.new()
		sb.size = Vector3(0.76, 0.50, 0.04)
		screen.mesh = sb
		var smat := StandardMaterial3D.new()
		smat.albedo_color = Color("#1e2a2c")
		smat.emission_enabled = true
		smat.emission = Color("#e8a234")
		smat.emission_energy_multiplier = 1.35
		smat.roughness = 0.2
		screen.material_override = smat
		screen.position = term_pos + Vector3(0.0, 0.02, 0.08)
		interior_grp.add_child(screen)
		_log_screens.append({"id": String(entry["id"]), "mat": smat, "phase": float(idx) * 1.1 + float(entry["floor"]) * 2.0})

	# Carriage ceiling lamp strip (emissive glow bar inside each deck)
	var lamp_mat := StandardMaterial3D.new()
	lamp_mat.albedo_color = Color(String(c["glow"]))
	lamp_mat.emission_enabled = true
	lamp_mat.emission = Color(String(c["glow"]))
	lamp_mat.emission_energy_multiplier = 1.6
	for fl in [0, 1]:
		var ly: float = GameData.UPPER_Y - 0.14 if fl == 0 else GameData.ROOF_Y - 0.24
		var bar := MeshInstance3D.new()
		var bb := BoxMesh.new()
		bb.size = Vector3(GameData.CAR_LEN * 0.65, 0.08, 0.22)
		bar.mesh = bb
		bar.material_override = lamp_mat
		bar.position = Vector3(GameData.CAR_LEN * 0.5, ly, 0.0)
		interior_grp.add_child(bar)

	# Bespoke two-deck interior layouts + curated CC0-1.0 assets for all other 9 carriages
	if not is_loco:
		_interiors.build_carriage_interior(cid, idx, interior_grp)

	rigs.append({
		"index": idx,
		"id": cid,
		"pivot": pivot,
		"holder": holder,
		"interior": interior_grp,
		"ext_seal": ext_seal,
		"walls_pos": walls_pos,
		"walls_neg": walls_neg,
		"roofs": roofs,
		"win_meshes": win_meshes,
		"ext_win_mat": ext_win_mat,
		"lamp_mat": lamp_mat,
	})


func _build_headlights() -> void:
	if rigs.is_empty():
		return
	var loco_holder: Node3D = rigs[rigs.size() - 1]["holder"]
	_headlight_mat_c = StandardMaterial3D.new()
	_headlight_mat_c.albedo_color = Color(1.0, 0.94, 0.78, 0.22)
	_headlight_mat_c.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_headlight_mat_c.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_headlight_mat_c.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_headlight_mat_c.cull_mode = BaseMaterial3D.CULL_DISABLED

	_headlight_mat_s = _headlight_mat_c.duplicate() as StandardMaterial3D
	_headlight_mat_s.albedo_color = Color(1.0, 0.89, 0.66, 0.16)

	var c_cone := CylinderMesh.new()
	c_cone.top_radius = 0.22
	c_cone.bottom_radius = 3.8
	c_cone.height = 46.0
	c_cone.radial_segments = 16
	c_cone.cap_top = false
	c_cone.cap_bottom = false
	_headlight_center = MeshInstance3D.new()
	_headlight_center.mesh = c_cone
	_headlight_center.material_override = _headlight_mat_c
	_headlight_center.rotation.z = PI * 0.5 - 0.06
	_headlight_center.position = Vector3(42.2, GameData.ROOF_Y + 0.28, 0.0)
	loco_holder.add_child(_headlight_center)

	var s_cone := CylinderMesh.new()
	s_cone.top_radius = 0.18
	s_cone.bottom_radius = 3.1
	s_cone.height = 36.0
	s_cone.radial_segments = 14
	s_cone.cap_top = false
	s_cone.cap_bottom = false
	_headlight_l = MeshInstance3D.new()
	_headlight_l.mesh = s_cone
	_headlight_l.material_override = _headlight_mat_s
	_headlight_l.rotation.z = PI * 0.5
	_headlight_l.position = Vector3(40.0, 2.95, -2.15)
	_headlight_r = _headlight_l.duplicate() as MeshInstance3D
	_headlight_r.position.z = 2.15
	loco_holder.add_child(_headlight_l)
	loco_holder.add_child(_headlight_r)


func _build_steam_and_mist() -> void:
	var puff_m := SphereMesh.new()
	puff_m.radius = 0.72
	puff_m.height = 1.25
	puff_m.radial_segments = 7
	puff_m.rings = 4
	for i in range(16):
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.86, 0.90, 0.94, 0.34)
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		var mi := MeshInstance3D.new()
		mi.mesh = puff_m
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)
		_steam_puffs.append({"node": mi, "mat": mat, "phase": float(i % 8) / 8.0, "side": -1.1 if i < 8 else 1.1})

	var mist_m := SphereMesh.new()
	mist_m.radius = 0.52
	mist_m.height = 0.95
	mist_m.radial_segments = 6
	mist_m.rings = 3
	for i in range(20):
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.84, 0.91, 0.96, 0.26)
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		var mi := MeshInstance3D.new()
		mi.mesh = mist_m
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)
		_mist_puffs.append({
			"node": mi, "mat": mat,
			"junc": 1 + (i % (GameData.CAR_COUNT - 1)),
			"side": 1.0 if i % 2 == 0 else -1.0,
			"phase": fmod(float(i) * 0.37, 1.0),
			"is_brake": (i % 3 == 0),
		})


func _build_brake_sparks() -> void:
	var count: int = 120
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.instance_count = count
	var sp_box := BoxMesh.new()
	sp_box.size = Vector3(0.42, 0.10, 0.10)
	mm.mesh = sp_box
	_spark_mat = StandardMaterial3D.new()
	_spark_mat.albedo_color = Color(1.0, 0.65, 0.26, 0.92)
	_spark_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_spark_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_spark_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_spark_mm = MultiMeshInstance3D.new()
	_spark_mm.multimesh = mm
	_spark_mm.material_override = _spark_mat
	_spark_mm.extra_cull_margin = 300.0
	_spark_mm.visible = false
	add_child(_spark_mm)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9001
	for i in range(count):
		_spark_seeds.append(Vector4(rng.randf(), rng.randf(), 1.0 if i % 2 == 0 else -1.0, rng.randf_range(0.5, 1.4)))


func update_train(gs: GameState, track: TrackSpline, t: float, cam_pos: Vector3, lantern_pos: Vector3, cam_mode: String) -> void:
	var solid_ext: bool = (cam_mode == "fulltrain" or not gs.started)
	var allow_cutaway: bool = (cam_mode == "exterior" or cam_mode == "cutaway")
	var is_follow: bool = (cam_mode == "follow")
	var active_car: int = gs.get_player_car_idx() if gs.started else 8
	var brownout: bool = gs.is_brownout()
	var turb: float = gs.turb_intensity if gs.started else 0.0
	var is_sev: bool = (gs.turb_severity == "severe")
	var spark_cause: bool = gs.turb_cause_id in ["broken_track", "rail_snap", "debris_strike"]

	# Articulate every carriage along TrackSpline with subtle phase-offset turbulence rocking
	for i in range(rigs.size()):
		var rig: Dictionary = rigs[i]
		var s: Dictionary = track.sample((float(i) + 0.5) * GameData.CAR_LEN)
		var pos: Vector3 = s["pos"]
		var basis: Basis = s["basis"]
		if turb > 0.005:
			var ph: float = float(i) * 0.92
			var dy: float = (sin(t * 14.5 + ph) * 0.65 + sin(t * 23.0 + ph * 1.3) * 0.35) * turb * (0.12 if is_sev else 0.042)
			var dz: float = (sin(t * 11.2 + ph * 1.7) * 0.7 + cos(t * 19.3 + ph) * 0.3) * turb * (0.09 if is_sev else 0.03)
			var roll: float = sin(t * 8.6 + ph * 1.1) * turb * (0.022 if is_sev else 0.007)
			pos += (s["up"] as Vector3) * dy + (s["right"] as Vector3) * dz
			basis = basis * Basis(Vector3.RIGHT, roll)
		(rig["pivot"] as Node3D).transform = Transform3D(basis, pos)

	# Commander lantern light
	_lantern_light.global_position = lantern_pos
	_lantern_light.light_energy = (2.8 + sin(t * 9.0) * 0.22) if (not solid_ext and gs.started) else 0.0

	# Pooled 5 interior OmniLight3D lights centered on active carriage
	var offsets: Array[Vector3] = [
		Vector3(0.0, GameData.LOWER_Y + 2.2, 0.0),
		Vector3(0.0, GameData.UPPER_Y + 2.2, 0.0),
		Vector3(-GameData.CAR_LEN, GameData.LOWER_Y + 2.2, 0.0),
		Vector3(GameData.CAR_LEN, GameData.LOWER_Y + 2.2, 0.0),
		Vector3(GameData.CAR_LEN * 0.5, GameData.UPPER_Y + 2.2, 0.0),
	]
	var active_x: float = (float(active_car) + 0.5) * GameData.CAR_LEN
	for i in range(_interior_lights.size()):
		var off: Vector3 = offsets[i]
		var lx: float = clampf(active_x + off.x, 4.0, GameData.TRAIN_TOTAL_LEN - 4.0)
		var ci: int = clampi(int(floor(lx / GameData.CAR_LEN)), 0, gs.carriages.size() - 1)
		var car: Dictionary = gs.carriages[ci]
		var pl: OmniLight3D = _interior_lights[i]
		pl.global_position = track.local_to_world(lx, off.y, off.z)
		if solid_ext:
			pl.light_energy = 0.0
			continue
		var flick: float = (0.65 + 0.35 * absf(sin(t * 21.0 + float(ci) * 5.0))) if brownout else 1.0
		var tf: float = (1.0 - turb * (0.40 if is_sev else 0.16) * (0.5 + 0.5 * sin(t * 31.0 + float(ci) * 4.1))) if turb > 0.02 else 1.0
		pl.light_color = Color("#ff6848") if float(car["condition"]) < 38.0 else Color(String(car["glow"]))
		pl.light_energy = ((1.85 + float(car["power"]) * 0.65) * flick * tf) if int(car["power"]) > 0 else 0.28

	# Smart Cutaway in active carriage local frame (zero diagonal artifacts on curves!)
	var cam_local: Vector3 = track.world_to_local_at(cam_pos, active_car)
	var hide_pos_z: bool = allow_cutaway and cam_local.z > GameData.CAR_HALF_W + 0.1
	var hide_neg_z: bool = allow_cutaway and cam_local.z < -(GameData.CAR_HALF_W + 0.1)
	var hide_roof: bool = allow_cutaway and cam_local.y > GameData.ROOF_Y + 0.6

	for i in range(rigs.size()):
		var rig: Dictionary = rigs[i]
		var c: Dictionary = gs.carriages[i]
		var vis: bool = (not gs.started) or (not is_follow) or abs(i - active_car) <= 2
		(rig["pivot"] as Node3D).visible = vis
		if not vis:
			continue

		var lit: bool = int(c["power"]) > 0
		var flick: float = (0.65 + 0.35 * absf(sin(t * 23.0 + float(i) * 7.0))) if brownout else 1.0
		var tf: float = (1.0 - turb * (0.42 if is_sev else 0.18) * (0.5 + 0.5 * sin(t * 29.0 + float(i) * 3.7))) if turb > 0.02 else 1.0

		(rig["interior"] as Node3D).visible = not solid_ext
		(rig["ext_seal"] as Node3D).visible = solid_ext
		for w in rig["walls_pos"]:
			(w as Node3D).visible = true if solid_ext else (not hide_pos_z)
		for w in rig["walls_neg"]:
			(w as Node3D).visible = true if solid_ext else (not hide_neg_z)
		for rf in rig["roofs"]:
			(rf as Node3D).visible = true if solid_ext else (not hide_roof)

		var target_win_mat: Material = rig["ext_win_mat"] if solid_ext else _interior_glass_mat
		if solid_ext:
			var is_cool: bool = String(c["id"]) in ["medical", "water", "security"]
			var emat: StandardMaterial3D = rig["ext_win_mat"]
			emat.emission = Color("#ff5c42") if float(c["condition"]) < 38.0 else (Color("#c8ecff") if is_cool else Color("#ffc868"))
			emat.emission_energy_multiplier = ((1.55 + float(c["power"]) * 0.35) * flick * tf) if lit else 0.05
		for wm in rig["win_meshes"]:
			(wm as MeshInstance3D).material_override = target_win_mat

		var lmat: StandardMaterial3D = rig["lamp_mat"]
		lmat.emission = Color("#ff5c42") if float(c["condition"]) < 38.0 else Color(String(c["glow"]))
		lmat.emission_energy_multiplier = ((1.2 + float(c["power"]) * 0.45) * flick * tf) if lit else 0.08

	var dt: float = clampf(t - _last_t, 0.0, 0.05) if _last_t >= 0.0 else 0.016
	_last_t = t
	if _interiors != null:
		_interiors.update_animated_interiors(gs, track, dt, t)

	# Pulse diegetic Engineering Log terminals (amber unread -> emerald-teal recorded)
	for ls in _log_screens:
		var lmat_s: StandardMaterial3D = ls["mat"]
		var unlocked: bool = bool(gs.unlocked_logs.get(String(ls["id"]), false))
		var pulse: float = 0.5 + 0.5 * sin(t * (1.8 if unlocked else 3.2) + float(ls["phase"]))
		lmat_s.emission = Color("#54d8a6") if unlocked else Color("#f0a438")
		lmat_s.emission_energy_multiplier = (0.85 + pulse * 0.45) if unlocked else (1.15 + pulse * 0.95)

	# Sliding gangway doors
	for d in _doors:
		var dist: float = absf(gs.player_x - float(d["world_x"]))
		var want: float = 1.0 if (gs.started and int(d["floor"]) == gs.floor_idx and dist < 4.2) else 0.0
		d["open"] = lerpf(float(d["open"]), want, minf(1.0, 0.14))
		var op: float = float(d["open"])
		(d["left"] as MeshInstance3D).position.z = -GameData.DOOR_HALF_Z * 0.5 - op * 1.05
		(d["right"] as MeshInstance3D).position.z = GameData.DOOR_HALF_Z * 0.5 + op * 1.05

	# Headlight beams
	var loco_lit: bool = int(gs.carriages.back()["power"]) > 0
	_headlight_center.visible = loco_lit
	_headlight_l.visible = loco_lit
	_headlight_r.visible = loco_lit
	if loco_lit:
		var hm: int = gs.headlight_mode
		var cc: Color = Color(1.0, 0.68, 0.22, 0.28) if hm == 2 else (Color(0.95, 0.98, 1.0, 0.32) if hm == 1 else Color(1.0, 0.94, 0.78, 0.22))
		_headlight_mat_c.albedo_color = cc
		_headlight_mat_s.albedo_color = Color(cc.r, cc.g, cc.b, cc.a * 0.72)

	# Exhaust steam plumes
	var horn_boost: float = 1.55 if gs.loco_horn_pull_t > 0.0 else 1.0
	var s_drv: float = gs.steam_t if gs.started else t
	var base_u: float = GameData.TRAIN_TOTAL_LEN - 4.4
	for sp in _steam_puffs:
		var ph: float = fposmod(s_drv * 0.38 + float(sp["phase"]), 1.0)
		var s: Dictionary = track.sample(base_u - ph * 26.0)
		var node: MeshInstance3D = sp["node"]
		node.position = (s["pos"] as Vector3) + (s["up"] as Vector3) * (GameData.ROOF_Y + 0.75 + ph * 6.0 * horn_boost) + (s["right"] as Vector3) * (float(sp["side"]) + sin(t * 1.4 + float(sp["phase"]) * 12.0) * 0.8)
		node.scale = Vector3.ONE * (0.85 + ph * 3.6) * horn_boost
		(sp["mat"] as StandardMaterial3D).albedo_color.a = minf(0.58, 0.32 * horn_boost) * (1.0 - ph)

	# Pneumatic coupling & brake-line mist (intensified during severe turbulence)
	var mist_boost: float = 1.0 + turb * (2.2 if is_sev else 0.7)
	for cm in _mist_puffs:
		var is_br: bool = bool(cm["is_brake"])
		var rate: float = (0.95 + turb * (1.6 if is_sev else 0.5)) if is_br else (0.58 + turb * 0.8)
		var ph: float = fposmod(t * rate + float(cm["phase"]), 1.0)
		var ju: float = float(cm["junc"]) * GameData.CAR_LEN - (3.5 if is_br else 0.0)
		var s: Dictionary = track.sample(ju - ph * 5.2)
		var node: MeshInstance3D = cm["node"]
		node.position = (s["pos"] as Vector3) + (s["right"] as Vector3) * (float(cm["side"]) * (2.3 + ph * 2.4)) + (s["up"] as Vector3) * ((0.18 if is_br else 1.25) + ph * 1.1)
		node.scale = Vector3.ONE * (0.6 + ph * 2.0) * (1.0 + turb * (0.8 if is_sev else 0.25))
		(cm["mat"] as StandardMaterial3D).albedo_color.a = minf(0.68, (0.22 if is_br else 0.28) * mist_boost * (1.0 - ph))

	# Undercarriage emergency brake & rail-snap sparks
	var show_sparks: bool = turb > 0.05 and (is_sev or spark_cause)
	_spark_mm.visible = show_sparks
	if show_sparks:
		_spark_mat.albedo_color.a = minf(0.95, 0.35 + turb * 0.65)
		var is_wide: bool = (cam_mode == "fulltrain")
		for i in range(_spark_seeds.size()):
			var sd: Vector4 = _spark_seeds[i]
			var ph: float = fposmod(t * (1.8 + sd.w * 1.1) + sd.x, 1.0)
			var u_base: float = clampf(gs.player_x + (sd.y - 0.5) * 24.0, 2.0, GameData.TRAIN_TOTAL_LEN - 2.0) if (not is_wide and i % 2 == 0) else (4.0 + sd.y * (GameData.TRAIN_TOTAL_LEN - 8.0))
			var s: Dictionary = track.sample(u_base - ph * 10.0)
			var arc_z: float = sd.z * (GameData.CAR_HALF_W + 0.35 + ph * 1.8)
			var arc_y: float = -0.2 + sin(ph * PI) * (2.5 * sd.w + (0.9 if is_sev else 0.3))
			var pos: Vector3 = (s["pos"] as Vector3) + (s["right"] as Vector3) * arc_z + (s["up"] as Vector3) * arc_y
			_spark_mm.multimesh.set_instance_transform(i, Transform3D(s["basis"], pos))
