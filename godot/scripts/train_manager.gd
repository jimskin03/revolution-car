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
var _headlight_mat_c: ShaderMaterial
var _headlight_mat_s: ShaderMaterial
var _prow_spot: SpotLight3D
var _steel_tex: Dictionary = {}
var _steam_tex: ImageTexture

var _steam_puffs: Array[Dictionary] = []
var _mist_puffs: Array[Dictionary] = []
var _spark_mm: MultiMeshInstance3D
var _spark_mat: StandardMaterial3D
var _spark_seeds: Array[Vector4] = []

var _reactor_ring_a: MeshInstance3D
var _reactor_ring_b: MeshInstance3D
var _reactor_core_mat: StandardMaterial3D
var _pantograph_arc: MeshInstance3D
var _pantograph_arc_mat: StandardMaterial3D
var _pantograph_sparks: Array[Dictionary] = []

var _interior_glass_mat: StandardMaterial3D
var _bellows_mat: StandardMaterial3D
var _brass_mat: StandardMaterial3D
var _steel_dark_mat: StandardMaterial3D
var _log_screens: Array[Dictionary] = []
var _interiors: CarriageInteriors
var _last_t: float = -1.0
var _last_headlight_mode: int = -1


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

	if ResourceLoader.exists("res://textures/pbr/steel_albedo.jpg") and ResourceLoader.exists("res://textures/pbr/steel_normal.jpg") and ResourceLoader.exists("res://textures/pbr/steel_rough.jpg"):
		_steel_tex = {
			"albedo": load("res://textures/pbr/steel_albedo.jpg"),
			"normal": load("res://textures/pbr/steel_normal.jpg"),
			"rough": load("res://textures/pbr/steel_rough.jpg"),
		}
	elif ResourceLoader.exists("res://assets/textures/frosted_steel_albedo.png") and ResourceLoader.exists("res://assets/textures/frosted_steel_normal.png") and ResourceLoader.exists("res://assets/textures/frosted_steel_rough.png"):
		_steel_tex = {
			"albedo": load("res://assets/textures/frosted_steel_albedo.png"),
			"normal": load("res://assets/textures/frosted_steel_normal.png"),
			"rough": load("res://assets/textures/frosted_steel_rough.png"),
		}
	else:
		_steel_tex = MeridianProceduralTextures.get_brushed_steel_textures()
	_steam_tex = MeridianProceduralTextures.get_steam_cloud_texture()

	_steel_dark_mat = StandardMaterial3D.new()
	_steel_dark_mat.albedo_color = Color8(48, 58, 70)
	_steel_dark_mat.albedo_texture = _steel_tex["albedo"]
	_steel_dark_mat.roughness_texture = _steel_tex["rough"]
	if _steel_tex.has("normal"):
		_steel_dark_mat.normal_enabled = true
		_steel_dark_mat.normal_texture = _steel_tex["normal"]
		_steel_dark_mat.normal_scale = 0.85
	_steel_dark_mat.metallic = 0.84
	_steel_dark_mat.roughness = 0.42

	_interiors = CarriageInteriors.new(_steel_dark_mat, _brass_mat, _interior_glass_mat)

	# Lean WebGL 2 light pool: 4 interior OmniLight3D + 1 Commander lantern + 1 Prow SpotLight3D
	for i in range(4):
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


func _enhance_carriage_steel_materials(root: Node, cid: String) -> void:
	if root is MeshInstance3D:
		var mi := root as MeshInstance3D
		if mi.mesh != null:
			for si in range(mi.mesh.get_surface_count()):
				var mat: Material = mi.get_active_material(si)
				if mat is StandardMaterial3D:
					var mname: String = mat.resource_name.to_lower()
					# Warm sunlit golden-emerald botanical glow inside the Agri greenhouse dome
					if cid == "agri" and ("greenhouse" in mname or "glazing" in mname or "glass" in mname):
						var gdup := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
						gdup.albedo_color = Color(0.92, 0.88, 0.58, 0.72)
						gdup.emission_enabled = true
						gdup.emission = Color(0.96, 0.84, 0.44)
						gdup.emission_energy_multiplier = 1.75
						gdup.roughness = 0.16
						gdup.metallic = 0.12
						gdup.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
						gdup.cull_mode = BaseMaterial3D.CULL_DISABLED
						mi.set_surface_override_material(si, gdup)
						continue
					if ("glass" in mname) or ("glazing" in mname) or ("sightgauge" in mname) or ("glow" in mname) or ("snow" in mname) or ("foliage" in mname):
						continue
					if ("hull" in mname) or ("steel" in mname) or ("rib" in mname):
						var dup := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
						if dup.albedo_texture == null:
							dup.albedo_texture = _steel_tex["albedo"]
						dup.albedo_color = dup.albedo_color.lerp(Color(0.18, 0.22, 0.27), 0.56)
						dup.roughness_texture = _steel_tex["rough"]
						if _steel_tex.has("normal"):
							dup.normal_enabled = true
							dup.normal_texture = _steel_tex["normal"]
							dup.normal_scale = 0.75
						dup.roughness = clampf(dup.roughness, 0.44, 0.62)
						dup.metallic = maxf(dup.metallic, 0.80)
						mi.set_surface_override_material(si, dup)
					elif ("trim" in mname) or ("stripe" in mname) or ("brass" in mname):
						var tdup := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
						if tdup.albedo_texture == null:
							tdup.albedo_texture = _steel_tex["albedo"]
						tdup.roughness_texture = _steel_tex["rough"]
						if _steel_tex.has("normal"):
							tdup.normal_enabled = true
							tdup.normal_texture = _steel_tex["normal"]
							tdup.normal_scale = 0.55
						tdup.roughness = minf(tdup.roughness, 0.34)
						tdup.metallic = maxf(tdup.metallic, 0.88)
						mi.set_surface_override_material(si, tdup)
	for ch in root.get_children():
		_enhance_carriage_steel_materials(ch, cid)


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
		# Keep bespoke tinted glazing (Agri emerald greenhouse dome, water gauges/ports) on its own material
		var keep_own: bool = ("greenhouse_glass" in nm) or ("gaugeglass" in nm) or ("portglass" in nm)
		var is_win: bool = (not keep_own) and (("win_" in nm) or ("glass" in nm) or ("window" in nm))
		if not is_win and mi.mesh != null and mi.mesh.get_surface_count() > 0:
			var smat: Material = mi.get_active_material(0)
			if smat != null and ("glass" in smat.resource_name.to_lower()):
				is_win = not keep_own
		if is_win:
			out.append(mi)
	for ch in root.get_children():
		_collect_window_meshes(ch, out)


func _hide_glb_nodes(root: Node, cid: String) -> void:
	for ch in root.get_children():
		var nm: String = String(ch.name)
		var hide_it: bool = nm.begins_with("Lamp_")
		if not hide_it and cid == "loco":
			hide_it = (
				nm.begins_with("Loco_WedgeCrown")
				or nm.begins_with("Loco_CrownPlate_")
				or nm.begins_with("Loco_Cockpit_")
			)
		elif not hide_it and cid == "water":
			hide_it = (
				nm.begins_with("Tank_")
				or nm.begins_with("Valve_")
				or nm.begins_with("Catwalk_")
				or nm.begins_with("Ladder_")
			)
		if hide_it and ch is Node3D:
			(ch as Node3D).visible = false
		else:
			_hide_glb_nodes(ch, cid)


func _build_carriage_rig(c: Dictionary, idx: int, total: int) -> void:
	var cid: String = String(c["id"])
	var is_loco: bool = (cid == "loco")
	var pivot := Node3D.new()
	pivot.name = "Car_%02d_%s" % [idx, cid]
	pivot.position.x = (float(idx) + 0.5) * GameData.CAR_LEN
	add_child(pivot)

	var holder := Node3D.new()
	holder.position.x = -GameData.CAR_LEN * 0.5
	pivot.add_child(holder)

	# Colab-GPU Cycles-baked Snowpiercer GLB carriage shell (PR #28)
	var glb := _load_glb("res://models/carriages/%s.glb" % cid)
	_hide_glb_nodes(glb, cid)
	_enhance_carriage_steel_materials(glb, cid)
	holder.add_child(glb)

	var walls_pos: Array[Node3D] = []
	var walls_neg: Array[Node3D] = []
	var roofs: Array[Node3D] = []
	var win_meshes: Array[MeshInstance3D] = []
	_collect_by_prefix(glb, "Wall_PosZ", walls_pos)
	_collect_by_prefix(glb, "Wall_NegZ", walls_neg)
	_collect_by_prefix(glb, "Roof_", roofs)
	_collect_window_meshes(glb, win_meshes)

	# Ensure opaque armored back-side readability on interior walls
	var interior_grp := Node3D.new()
	interior_grp.name = "InteriorExtras"
	holder.add_child(interior_grp)

	# Opaque inter-carriage seal shown only in fulltrain exterior view
	var ext_seal := Node3D.new()
	ext_seal.name = "ExtSeal"
	ext_seal.visible = false
	holder.add_child(ext_seal)

	# Exterior window glow material (cinematic warm golden amber interior glow across the train)
	var is_cool: bool = cid in ["medical", "water", "security"]
	var ext_win_mat := StandardMaterial3D.new()
	ext_win_mat.albedo_color = Color8(68, 80, 92) if is_cool else Color8(92, 68, 30)
	ext_win_mat.emission_enabled = true
	ext_win_mat.emission = Color8(245, 224, 178) if is_cool else Color8(255, 198, 102)
	ext_win_mat.emission_energy_multiplier = 2.35 if int(c["power"]) > 0 else 0.08
	ext_win_mat.roughness = 0.20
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
			var dy: float = GameData.deck_base_y(fl) + 1.38
			var door_l := MeshInstance3D.new()
			var db := BoxMesh.new()
			db.size = Vector3(0.12, 2.74, GameData.DOOR_HALF_Z)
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

	# Glowing heated orange-amber exhaust radiator vents on loco / engineering / industrial roofs
	if cid in ["loco", "engineering", "industrial"]:
		var vent_glow := StandardMaterial3D.new()
		vent_glow.albedo_color = Color(1.0, 0.48, 0.16)
		vent_glow.emission_enabled = true
		vent_glow.emission = Color(1.0, 0.42, 0.14)
		vent_glow.emission_energy_multiplier = 3.2
		vent_glow.roughness = 0.35
		var v_xs: Array = [3.6, 8.2] if cid == "loco" else [5.2, 11.4]
		for vx in v_xs:
			for vz in [-1.15, 1.15]:
				var frame := MeshInstance3D.new()
				var fb := BoxMesh.new()
				fb.size = Vector3(3.1, 0.32, 1.45)
				frame.mesh = fb
				frame.material_override = _steel_dark_mat
				frame.position = Vector3(float(vx), GameData.ROOF_Y + 0.42, float(vz))
				frame.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				ext_seal.add_child(frame)
				var grate := MeshInstance3D.new()
				var gb := BoxMesh.new()
				gb.size = Vector3(2.65, 0.16, 1.08)
				grate.mesh = gb
				grate.material_override = vent_glow
				grate.position = Vector3(float(vx), GameData.ROOF_Y + 0.56, float(vz))
				grate.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				ext_seal.add_child(grate)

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
		"last_solid_ext": -1,
		"last_hide_pos_z": -1,
		"last_hide_neg_z": -1,
		"last_hide_roof": -1,
	})


func _make_volumetric_beam_mat(col: Color, intensity: float) -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;

uniform vec3 u_color : source_color = vec3(1.0, 0.94, 0.78);
uniform float u_intensity = 0.28;
uniform float u_time = 0.0;

float h21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(h21(i), h21(i + vec2(1.0, 0.0)), u.x),
		mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

void fragment() {
	float axial = smoothstep(0.0, 0.85, 1.0 - UV.y) * (1.0 - smoothstep(0.94, 1.0, 1.0 - UV.y));
	float edge = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 1.7);
	float scatter = 0.74 + 0.26 * vnoise(vec2(UV.x * 10.0 + u_time * 0.9, UV.y * 6.0 + u_time * 2.1));
	float alpha = axial * edge * scatter * u_intensity;
	ALBEDO = u_color * (0.92 + 0.32 * (1.0 - UV.y));
	ALPHA = clamp(alpha, 0.0, 0.65);
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("u_color", col)
	mat.set_shader_parameter("u_intensity", intensity)
	return mat


func _build_headlights() -> void:
	if rigs.is_empty():
		return
	var loco_holder: Node3D = rigs[rigs.size() - 1]["holder"]
	_headlight_mat_c = _make_volumetric_beam_mat(Color(1.0, 0.94, 0.78), 0.30)
	_headlight_mat_s = _make_volumetric_beam_mat(Color(1.0, 0.89, 0.66), 0.22)

	var c_cone := CylinderMesh.new()
	c_cone.top_radius = 0.24
	c_cone.bottom_radius = 4.2
	c_cone.height = 50.0
	c_cone.radial_segments = 18
	c_cone.cap_top = false
	c_cone.cap_bottom = false
	_headlight_center = MeshInstance3D.new()
	_headlight_center.mesh = c_cone
	_headlight_center.material_override = _headlight_mat_c
	_headlight_center.rotation.z = PI * 0.5 - 0.07
	_headlight_center.position = Vector3(44.0, GameData.ROOF_Y + 0.22, 0.0)
	_headlight_center.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	loco_holder.add_child(_headlight_center)

	var s_cone := CylinderMesh.new()
	s_cone.top_radius = 0.18
	s_cone.bottom_radius = 3.4
	s_cone.height = 40.0
	s_cone.radial_segments = 16
	s_cone.cap_top = false
	s_cone.cap_bottom = false
	_headlight_l = MeshInstance3D.new()
	_headlight_l.mesh = s_cone
	_headlight_l.material_override = _headlight_mat_s
	_headlight_l.rotation.z = PI * 0.5 - 0.03
	_headlight_l.position = Vector3(42.5, 1.98, -0.95)
	_headlight_l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_headlight_r = _headlight_l.duplicate() as MeshInstance3D
	_headlight_r.position.z = 0.95
	loco_holder.add_child(_headlight_l)
	loco_holder.add_child(_headlight_r)

	# Real SpotLight3D illuminating rails, sleepers, ballast & tunnel walls ahead
	_prow_spot = SpotLight3D.new()
	_prow_spot.name = "ProwFloodlight"
	_prow_spot.light_color = Color(1.0, 0.94, 0.80)
	_prow_spot.light_energy = 18.0
	_prow_spot.spot_range = 125.0
	_prow_spot.spot_angle = 32.0
	_prow_spot.spot_angle_attenuation = 0.65
	_prow_spot.spot_attenuation = 1.25
	_prow_spot.shadow_enabled = false
	add_child(_prow_spot)

	# Intermittent electric overhead catenary arc flash above EXEC/LOCO pantograph
	var arc_q := QuadMesh.new()
	arc_q.size = Vector2(5.2, 2.8)
	_pantograph_arc_mat = StandardMaterial3D.new()
	_pantograph_arc_mat.albedo_texture = _steam_tex
	_pantograph_arc_mat.albedo_color = Color(1.0, 0.90, 0.58, 0.0)
	_pantograph_arc_mat.emission_enabled = true
	_pantograph_arc_mat.emission = Color(1.0, 0.86, 0.48)
	_pantograph_arc_mat.emission_energy_multiplier = 4.6
	_pantograph_arc_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_pantograph_arc_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_pantograph_arc_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_pantograph_arc_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_pantograph_arc_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_pantograph_arc = MeshInstance3D.new()
	_pantograph_arc.mesh = arc_q
	_pantograph_arc.material_override = _pantograph_arc_mat
	_pantograph_arc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_pantograph_arc)

	# 12 crackling orange-white electrical spark streaks radiating from the pantograph arc
	var spk_box := BoxMesh.new()
	spk_box.size = Vector3(0.08, 0.08, 1.35)
	var spk_mat := StandardMaterial3D.new()
	spk_mat.albedo_color = Color(1.0, 0.88, 0.56, 0.95)
	spk_mat.emission_enabled = true
	spk_mat.emission = Color(1.0, 0.78, 0.36)
	spk_mat.emission_energy_multiplier = 4.2
	spk_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	spk_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	spk_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	for si in range(12):
		var sm := MeshInstance3D.new()
		sm.mesh = spk_box
		sm.material_override = spk_mat
		sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		sm.visible = false
		add_child(sm)
		var ang: float = (float(si) / 12.0) * TAU + 0.3
		_pantograph_sparks.append({
			"node": sm,
			"dir": Vector3(cos(ang), 0.25 + fmod(float(si) * 0.37, 0.9), sin(ang)).normalized(),
			"speed": 0.9 + fmod(float(si) * 0.53, 1.1),
		})


func _build_steam_and_mist() -> void:
	var puff_q := QuadMesh.new()
	puff_q.size = Vector2(2.6, 2.6)
	# 26 Locomotive stack puffs + 16 Industrial (car 4) & Water (car 5) roof vent puffs = 42 total
	for i in range(42):
		var mat := StandardMaterial3D.new()
		mat.albedo_texture = _steam_tex
		mat.albedo_color = Color(0.94, 0.96, 0.99, 0.44)
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		mat.billboard_keep_scale = true
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		var mi := MeshInstance3D.new()
		mi.mesh = puff_q
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)
		var is_loco_plume: bool = (i < 26)
		var src_u: float = GameData.TRAIN_TOTAL_LEN - 4.4
		if not is_loco_plume:
			# Car 4 (Industrial) or Car 5 (Water) roof vents
			var car_idx: int = 4 if (i % 2 == 0) else 5
			src_u = (float(car_idx) + 0.52) * GameData.CAR_LEN
		_steam_puffs.append({
			"node": mi, "mat": mat,
			"phase": float(i % (13 if is_loco_plume else 8)) / float(13 if is_loco_plume else 8),
			"side": (-1.15 if i < 13 else 1.15) if is_loco_plume else (-0.6 if (i % 4 < 2) else 0.6),
			"src_u": src_u,
			"is_loco": is_loco_plume,
		})

	var mist_q := QuadMesh.new()
	mist_q.size = Vector2(1.7, 1.7)
	for i in range(20):
		var mat := StandardMaterial3D.new()
		mat.albedo_texture = _steam_tex
		mat.albedo_color = Color(0.84, 0.91, 0.96, 0.28)
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		mat.billboard_keep_scale = true
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		var mi := MeshInstance3D.new()
		mi.mesh = mist_q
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
	_spark_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_spark_mm.visible = false
	add_child(_spark_mm)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9001
	for i in range(count):
		_spark_seeds.append(Vector4(rng.randf(), rng.randf(), 1.0 if i % 2 == 0 else -1.0, rng.randf_range(0.5, 1.4)))


func update_train(gs: GameState, track: TrackSpline, t: float, cam_pos: Vector3, lantern_pos: Vector3, cam_mode: String) -> void:
	var solid_ext: bool = (cam_mode == "fulltrain" or not gs.started)
	var allow_cutaway: bool = (cam_mode == "cutaway") # wall/roof cutaway only in 3D Cutaway; Exterior 3D keeps the intact armored hull
	var is_follow: bool = (cam_mode == "follow")
	var active_car: int = gs.get_player_car_idx() if gs.started else 8
	var brownout: bool = gs.is_brownout()
	var turb: float = gs.turb_intensity if gs.started else 0.0
	var is_sev: bool = (gs.turb_severity == "severe")
	var spark_cause: bool = gs.turb_cause_id in ["broken_track", "rail_snap", "debris_strike"]

	# Articulate every carriage along TrackSpline with subtle phase-offset turbulence rocking
	for i in range(rigs.size()):
		var rig: Dictionary = rigs[i]
		track.eval_pose((float(i) + 0.5) * GameData.CAR_LEN)
		var pos: Vector3 = track.ev_pos
		var basis := Basis(track.ev_tan, track.ev_up, track.ev_right)
		if turb > 0.005:
			var ph: float = float(i) * 0.92
			var dy: float = (sin(t * 14.5 + ph) * 0.65 + sin(t * 23.0 + ph * 1.3) * 0.35) * turb * (0.12 if is_sev else 0.042)
			var dz: float = (sin(t * 11.2 + ph * 1.7) * 0.7 + cos(t * 19.3 + ph) * 0.3) * turb * (0.09 if is_sev else 0.03)
			var roll: float = sin(t * 8.6 + ph * 1.1) * turb * (0.022 if is_sev else 0.007)
			pos += track.ev_up * dy + track.ev_right * dz
			basis = basis * Basis(Vector3.RIGHT, roll)
		(rig["pivot"] as Node3D).transform = Transform3D(basis, pos)

	# Commander lantern light
	_lantern_light.global_position = lantern_pos
	_lantern_light.light_energy = (2.8 + sin(t * 9.0) * 0.22) if (not solid_ext and gs.started) else 0.0

	# Pooled 4 interior OmniLight3D lights centered on active carriage
	var offsets: Array[Vector3] = [
		Vector3(0.0, GameData.LOWER_Y + 2.2, 0.0),
		Vector3(0.0, GameData.UPPER_Y + 2.2, 0.0),
		Vector3(-GameData.CAR_LEN, GameData.LOWER_Y + 2.2, 0.0),
		Vector3(GameData.CAR_LEN, GameData.LOWER_Y + 2.2, 0.0),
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
		pl.light_energy = ((0.95 + float(car["power"]) * 0.32) * flick * tf) if int(car["power"]) > 0 else 0.18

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

		var solid_i: int = 1 if solid_ext else 0
		if int(rig["last_solid_ext"]) != solid_i:
			rig["last_solid_ext"] = solid_i
			(rig["interior"] as Node3D).visible = not solid_ext
			(rig["ext_seal"] as Node3D).visible = solid_ext
			var target_win_mat: Material = rig["ext_win_mat"] if solid_ext else _interior_glass_mat
			for wm in rig["win_meshes"]:
				(wm as MeshInstance3D).material_override = target_win_mat

		var hp_i: int = 1 if (not solid_ext and hide_pos_z) else 0
		if int(rig["last_hide_pos_z"]) != hp_i:
			rig["last_hide_pos_z"] = hp_i
			var show_pos: bool = (hp_i == 0)
			for w in rig["walls_pos"]:
				(w as Node3D).visible = show_pos
		var hn_i: int = 1 if (not solid_ext and hide_neg_z) else 0
		if int(rig["last_hide_neg_z"]) != hn_i:
			rig["last_hide_neg_z"] = hn_i
			var show_neg: bool = (hn_i == 0)
			for w in rig["walls_neg"]:
				(w as Node3D).visible = show_neg
		var hr_i: int = 1 if (not solid_ext and hide_roof) else 0
		if int(rig["last_hide_roof"]) != hr_i:
			rig["last_hide_roof"] = hr_i
			var show_rf: bool = (hr_i == 0)
			for rf in rig["roofs"]:
				(rf as Node3D).visible = show_rf

		if solid_ext:
			var is_cool: bool = String(c["id"]) in ["medical", "water", "security"]
			var emat: StandardMaterial3D = rig["ext_win_mat"]
			emat.emission = Color("#ff5c42") if float(c["condition"]) < 38.0 else (Color("#e8d4a6") if is_cool else Color("#ffb852"))
			emat.emission_energy_multiplier = ((1.68 + float(c["power"]) * 0.30) * flick * tf) if lit else 0.05

		var lmat: StandardMaterial3D = rig["lamp_mat"]
		lmat.emission = Color("#ff5c42") if float(c["condition"]) < 38.0 else Color(String(c["glow"]))
		lmat.emission_energy_multiplier = ((0.85 + float(c["power"]) * 0.30) * flick * tf) if lit else 0.08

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
		var prev_op: float = float(d["open"])
		if absf(want - prev_op) > 0.002:
			var op: float = lerpf(prev_op, want, 0.14)
			d["open"] = op
			(d["left"] as MeshInstance3D).position.z = -GameData.DOOR_HALF_Z * 0.5 - op * 1.05
			(d["right"] as MeshInstance3D).position.z = GameData.DOOR_HALF_Z * 0.5 + op * 1.05

	# Volumetric headlight cones + dynamic SpotLight3D illuminating rails ahead
	var loco_lit: bool = int(gs.carriages.back()["power"]) > 0
	_headlight_center.visible = loco_lit
	_headlight_l.visible = loco_lit
	_headlight_r.visible = loco_lit
	_prow_spot.visible = loco_lit
	if loco_lit:
		var hm: int = gs.headlight_mode
		if hm != _last_headlight_mode:
			_last_headlight_mode = hm
			var cc: Color = Color(1.0, 0.68, 0.22) if hm == 2 else (Color(0.91, 0.96, 1.0) if hm == 1 else Color(1.0, 0.94, 0.80))
			var ci_c: float = 0.36 if hm == 2 else (0.44 if hm == 1 else 0.30)
			_headlight_mat_c.set_shader_parameter("u_color", cc)
			_headlight_mat_c.set_shader_parameter("u_intensity", ci_c)
			_headlight_mat_s.set_shader_parameter("u_color", cc)
			_headlight_mat_s.set_shader_parameter("u_intensity", ci_c * 0.72)
			_prow_spot.light_color = cc
			_prow_spot.light_energy = 26.0 if hm == 1 else (19.0 if hm == 2 else 17.0)
			_prow_spot.spot_range = 160.0 if hm == 1 else (105.0 if hm == 2 else 125.0)
			_prow_spot.spot_angle = 36.0 if hm == 2 else (33.0 if hm == 1 else 30.0)
		_headlight_mat_c.set_shader_parameter("u_time", t)
		_headlight_mat_s.set_shader_parameter("u_time", t)

		var prow_pos: Vector3 = track.local_to_world(GameData.TRAIN_TOTAL_LEN + 3.6, 4.4, 0.0)
		var aim_pos: Vector3 = track.local_to_world(GameData.TRAIN_TOTAL_LEN + 38.0, -0.5, 0.0)
		_prow_spot.global_position = prow_pos
		_prow_spot.look_at(aim_pos, Vector3.UP)

	# Intermittent electric catenary pantograph arc + crackling spark burst near EXEC/LOCO roof
	if _pantograph_arc != null:
		var arc_sig: float = sin(t * 23.0) * sin(t * 7.3) * sin(t * 2.1)
		var arc_on: bool = loco_lit and arc_sig > 0.62
		_pantograph_arc.visible = arc_on
		if arc_on:
			var arc_u: float = GameData.TRAIN_TOTAL_LEN - 27.5 + sin(t * 17.0) * 8.0
			var arc_origin: Vector3 = track.local_to_world(arc_u, GameData.ROOF_Y + 2.05, sin(t * 31.0) * 0.45)
			_pantograph_arc.global_position = arc_origin
			_pantograph_arc_mat.albedo_color.a = clampf((arc_sig - 0.62) * 2.6, 0.0, 0.95)
			_pantograph_arc.scale = Vector3.ONE * (0.75 + (arc_sig - 0.62) * 2.2)
			for sp_info in _pantograph_sparks:
				var snode: MeshInstance3D = sp_info["node"]
				var sdir: Vector3 = sp_info["dir"]
				var sp_ph: float = fposmod(t * float(sp_info["speed"]) * 5.2, 1.0)
				snode.visible = true
				snode.global_position = arc_origin + sdir * (0.4 + sp_ph * 3.8)
				snode.look_at(arc_origin + sdir * 8.0, Vector3.UP)
				snode.scale = Vector3(1.0, 1.0, 0.5 + (1.0 - sp_ph) * 1.1)
		else:
			for sp_info in _pantograph_sparks:
				(sp_info["node"] as MeshInstance3D).visible = false

	# Billowing cumulus exhaust steam plumes (Loco + Industrial + Water vents, scaled by throttle speed)
	var horn_boost: float = 1.48 if gs.loco_horn_pull_t > 0.0 else 1.0
	var thr_scale: float = 0.55 + gs.throttle_cur * 0.85
	var s_drv: float = gs.steam_t if gs.started else t
	for sp in _steam_puffs:
		var is_loco_p: bool = bool(sp["is_loco"])
		var trail_len: float = (34.0 if is_loco_p else 20.0) * thr_scale
		var ph: float = fposmod(s_drv * (0.34 if is_loco_p else 0.42) + float(sp["phase"]), 1.0)
		track.eval_pose(float(sp["src_u"]) - ph * trail_len)
		var node: MeshInstance3D = sp["node"]
		var rise_h: float = (8.0 if is_loco_p else 5.2) * (horn_boost if is_loco_p else 1.0)
		node.position = track.ev_pos + track.ev_up * (GameData.ROOF_Y + 0.85 + ph * rise_h) + track.ev_right * (float(sp["side"]) + sin(t * 1.3 + float(sp["phase"]) * 12.0) * (0.55 + ph * 1.2))
		var p_scl: float = (0.85 + ph * (4.5 if is_loco_p else 2.8)) * (horn_boost if is_loco_p else 0.92) * clampf(0.75 + gs.throttle_cur * 0.35, 0.72, 1.35)
		node.scale = Vector3.ONE * p_scl
		var smat: StandardMaterial3D = sp["mat"]
		var sc: Color = (Color(0.96, 0.94, 0.90) if is_loco_p else Color(0.90, 0.95, 1.0)).lerp(Color(0.76, 0.84, 0.92), minf(1.0, ph * 1.35))
		sc.a = minf(0.60, (0.44 if is_loco_p else 0.32) * (horn_boost if is_loco_p else 1.0)) * sin(ph * PI)
		smat.albedo_color = sc

	# Pneumatic coupling & brake-line mist billboards (intensified during severe turbulence)
	var mist_boost: float = 1.0 + turb * (2.2 if is_sev else 0.7)
	for cm in _mist_puffs:
		var is_br: bool = bool(cm["is_brake"])
		var rate: float = (0.95 + turb * (1.6 if is_sev else 0.5)) if is_br else (0.58 + turb * 0.8)
		var ph: float = fposmod(t * rate + float(cm["phase"]), 1.0)
		var ju: float = float(cm["junc"]) * GameData.CAR_LEN - (3.5 if is_br else 0.0)
		track.eval_pose(ju - ph * 5.2)
		var node: MeshInstance3D = cm["node"]
		node.position = track.ev_pos + track.ev_right * (float(cm["side"]) * (2.3 + ph * 2.4)) + track.ev_up * ((0.18 if is_br else 1.25) + ph * 1.1)
		node.scale = Vector3.ONE * (0.65 + ph * 2.2) * (1.0 + turb * (0.8 if is_sev else 0.25))
		(cm["mat"] as StandardMaterial3D).albedo_color.a = minf(0.68, (0.24 if is_br else 0.30) * mist_boost * sin(ph * PI))

	# Undercarriage emergency brake & rail-snap sparks
	var show_sparks: bool = turb > 0.05 and (is_sev or spark_cause)
	_spark_mm.visible = show_sparks
	if show_sparks:
		_spark_mat.albedo_color.a = minf(0.95, 0.35 + turb * 0.65)
		var is_wide: bool = (cam_mode == "fulltrain")
		var sp_mm: MultiMesh = _spark_mm.multimesh
		for i in range(_spark_seeds.size()):
			var sd: Vector4 = _spark_seeds[i]
			var ph: float = fposmod(t * (1.8 + sd.w * 1.1) + sd.x, 1.0)
			var u_base: float = clampf(gs.player_x + (sd.y - 0.5) * 24.0, 2.0, GameData.TRAIN_TOTAL_LEN - 2.0) if (not is_wide and (i & 1) == 0) else (4.0 + sd.y * (GameData.TRAIN_TOTAL_LEN - 8.0))
			track.eval_pose(u_base - ph * 10.0)
			var arc_z: float = sd.z * (GameData.CAR_HALF_W + 0.35 + ph * 1.8)
			var arc_y: float = -0.2 + sin(ph * PI) * (2.5 * sd.w + (0.9 if is_sev else 0.3))
			var pos: Vector3 = track.ev_pos + track.ev_right * arc_z + track.ev_up * arc_y
			sp_mm.set_instance_transform(i, Transform3D(Basis(track.ev_tan, track.ev_up, track.ev_right), pos))
