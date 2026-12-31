class_name TrainManager
extends Node3D

# Loads all 10 Cycles-baked Snowpiercer carriage GLBs (rear -> loco),
# articulates them onto TrackSpline, manages Smart Cutaway walls/roofs/windows,
# ladders, sliding gangway doors, reactor core, headlights, steam plumes,
# pneumatic coupling mist, undercarriage brake sparks, and pooled interior lights.

var rigs: Array[Dictionary] = []
var _bogie_wheels: Array[Node3D] = []
var _wheel_prev_scroll: float = 0.0
var _wheel_has_prev: bool = false
var wheel_spin_angle: float = 0.0
const BOGIE_WHEEL_RADIUS: float = 0.46
var _doors: Array[Dictionary] = []
var _rear_doors: Array[Dictionary] = []
var _interior_lights: Array[OmniLight3D] = []
var _lantern_light: OmniLight3D

var _headlight_center: MeshInstance3D
var _headlight_l: MeshInstance3D
var _headlight_r: MeshInstance3D
var _headlight_mat_c: ShaderMaterial
var _headlight_mat_s: ShaderMaterial
var _prow_spot: SpotLight3D
var _steel_tex: Dictionary = {}
var _concrete_tex: Dictionary = {}
var _clinical_tex: Dictionary = {}
var _rust_tex: Dictionary = {}
var _wood_tex: Dictionary = {}
var _grate_tex: Dictionary = {}
var _steam_tex: ImageTexture
var _ao_tex_cache: Dictionary = {}
var _uv2_mesh_cache: Dictionary = {}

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

# Interactive survival props
var _cranks: Array[Dictionary] = []
var _radiators: Array[Dictionary] = []
var _cold_mist: Array[Dictionary] = []
var _haz_nodes: Dictionary = {}
var _od_lever: Node3D
var _od_lever_mat: StandardMaterial3D
var _vent_wheel: Node3D
var _vent_wheel_spin: float = 0.0
var _stress_segs: Array[MeshInstance3D] = []
var _stress_seg_mats: Array[StandardMaterial3D] = []
var _strobes: Array[Dictionary] = []
var _loco_steam: Array[Dictionary] = []
var _vent_cloud: Array[Dictionary] = []
var _surv_root_built: bool = false
var _interact_ring: Node3D
var _interact_ring_mat: StandardMaterial3D
var _interact_chevron: MeshInstance3D


func _ready() -> void:
	_interior_glass_mat = StandardMaterial3D.new()
	_interior_glass_mat.albedo_color = Color(0.62, 0.76, 0.88, 0.13)
	_interior_glass_mat.albedo_texture = MeridianProceduralTextures.get_window_frost_texture()
	_interior_glass_mat.emission_enabled = false
	_interior_glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_interior_glass_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_interior_glass_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_interior_glass_mat.roughness = 0.18
	_interior_glass_mat.metallic = 0.10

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
	if ResourceLoader.exists("res://textures/pbr/concrete_albedo.jpg") and ResourceLoader.exists("res://textures/pbr/concrete_normal.jpg") and ResourceLoader.exists("res://textures/pbr/concrete_rough.jpg"):
		_concrete_tex = {
			"albedo": load("res://textures/pbr/concrete_albedo.jpg"),
			"normal": load("res://textures/pbr/concrete_normal.jpg"),
			"rough": load("res://textures/pbr/concrete_rough.jpg"),
		}
	else:
		_concrete_tex = MeridianProceduralTextures.get_concrete_textures()
	if ResourceLoader.exists("res://textures/pbr/rust_albedo.jpg") and ResourceLoader.exists("res://textures/pbr/rust_normal.jpg") and ResourceLoader.exists("res://textures/pbr/rust_rough.jpg"):
		_rust_tex = {
			"albedo": load("res://textures/pbr/rust_albedo.jpg"),
			"normal": load("res://textures/pbr/rust_normal.jpg"),
			"rough": load("res://textures/pbr/rust_rough.jpg"),
		}
	else:
		_rust_tex = _steel_tex
	_wood_tex = MeridianProceduralTextures.get_wood_planks_textures()
	_grate_tex = MeridianProceduralTextures.get_deck_grate_textures()
	_clinical_tex = MeridianProceduralTextures.get_clinical_tile_textures()
	_steam_tex = MeridianProceduralTextures.get_steam_cloud_texture()

	_steel_dark_mat = StandardMaterial3D.new()
	_steel_dark_mat.albedo_color = Color(0.42, 0.48, 0.55)
	_steel_dark_mat.albedo_texture = _steel_tex["albedo"]
	_steel_dark_mat.roughness_texture = _steel_tex["rough"]
	_steel_dark_mat.uv1_triplanar = true
	_steel_dark_mat.uv1_scale = Vector3(0.55, 0.55, 0.55)
	_steel_dark_mat.uv1_triplanar_sharpness = 4.0
	_steel_dark_mat.metallic = 0.35
	_steel_dark_mat.roughness = 0.52

	_interiors = CarriageInteriors.new(_steel_dark_mat, _brass_mat, _interior_glass_mat)
	# Avoid Godot 4.8 gl_compatibility + Mesa Intel Iris Xe sky-blue comb banding on
	# untangented BoxMesh runners/posts/trim with normal_enabled = true.
	for _mk in ["steel_mid", "wood_dark", "wood_floor", "deck_grate", "clinical_runner"]:
		if _interiors.has_method("get_mat"):
			var _sm := _interiors.call("get_mat", _mk) as StandardMaterial3D
			if _sm != null:
				_sm.normal_enabled = false

	# Lean WebGL 2 light pool: 6 interior OmniLight3D (Layer 2 only) + 1 Commander lantern + 1 Prow SpotLight3D
	for i in range(6):
		var pl := OmniLight3D.new()
		pl.name = "InteriorLight_%d" % i
		pl.light_color = Color(1.0, 0.80, 0.52)
		pl.light_energy = 0.66
		pl.omni_range = 9.2
		pl.omni_attenuation = 1.48
		pl.light_cull_mask = 2
		pl.shadow_enabled = false
		add_child(pl)
		_interior_lights.append(pl)

	_lantern_light = OmniLight3D.new()
	_lantern_light.name = "LanternLight"
	_lantern_light.light_color = Color(1.0, 0.74, 0.38)
	_lantern_light.light_energy = 0.38
	_lantern_light.omni_range = 4.6
	_lantern_light.omni_attenuation = 1.65
	_lantern_light.light_cull_mask = 3
	_lantern_light.shadow_enabled = false
	add_child(_lantern_light)

	var init_cars: Array = GameData.initial_carriages()
	for i in range(init_cars.size()):
		_build_carriage_rig(init_cars[i], i, init_cars.size())

	_build_headlights()
	_build_steam_and_mist()
	_build_brake_sparks()
	_build_survival_props()
	_build_medical_props()
	_build_interact_ring()
	_finalize_cutaway_fixtures()


func _get_carriage_ao_tex(cid: String) -> Texture2D:
	if _ao_tex_cache.has(cid):
		return _ao_tex_cache[cid]
	var ao_path: String = "res://models/carriages/%s_%s_ao.png" % [cid, cid]
	var tex: Texture2D = null
	if ResourceLoader.exists(ao_path):
		tex = load(ao_path) as Texture2D
	_ao_tex_cache[cid] = tex
	return tex


func _ensure_mesh_uv2_for_ao(mi: MeshInstance3D) -> void:
	if not (mi.mesh is ArrayMesh):
		return
	var src := mi.mesh as ArrayMesh
	var sc: int = src.get_surface_count()
	if sc == 0:
		return
	var needs_copy: bool = false
	for si in range(sc):
		var fmt: int = src.surface_get_format(si)
		if (fmt & Mesh.ARRAY_FORMAT_TEX_UV) != 0 and (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) == 0:
			needs_copy = true
			break
	if not needs_copy:
		return
	var key := src.get_rid()
	if _uv2_mesh_cache.has(key):
		mi.mesh = _uv2_mesh_cache[key]
		return
	var dst := ArrayMesh.new()
	for si in range(sc):
		var prim: Mesh.PrimitiveType = src.surface_get_primitive_type(si)
		var arr: Array = src.surface_get_arrays(si)
		if arr[Mesh.ARRAY_TEX_UV] != null and (arr[Mesh.ARRAY_TEX_UV2] == null or (arr[Mesh.ARRAY_TEX_UV2] as PackedVector2Array).is_empty()):
			arr[Mesh.ARRAY_TEX_UV2] = arr[Mesh.ARRAY_TEX_UV]
		dst.add_surface_from_arrays(prim, arr)
		dst.surface_set_name(si, src.surface_get_name(si))
		var smat: Material = src.surface_get_material(si)
		if smat != null:
			dst.surface_set_material(si, smat)
	_uv2_mesh_cache[key] = dst
	mi.mesh = dst


func _preserve_ao_and_bind_normal(target_mat: StandardMaterial3D, src_mat: StandardMaterial3D, fallback_ao: Texture2D, norm_tex: Texture2D, norm_scale: float, has_uv1: bool, has_uv2: bool) -> void:
	var ao_t: Texture2D = null
	if src_mat.ao_enabled and src_mat.ao_texture != null:
		ao_t = src_mat.ao_texture
	elif fallback_ao != null and (has_uv1 or has_uv2):
		ao_t = fallback_ao
	if ao_t != null:
		target_mat.ao_enabled = true
		target_mat.ao_texture = ao_t
		if target_mat.uv1_triplanar and has_uv2:
			target_mat.ao_on_uv2 = true
			target_mat.uv2_triplanar = false
		else:
			target_mat.ao_on_uv2 = src_mat.ao_on_uv2 and has_uv2
		# Keep authored ao_light_affect (0.0 on these Cycles-baked atlases whose mean luminance is ~0.04-0.26)
		# so baked AO softly grounds ambient corners without crushing direct interior lighting to black.
		target_mat.ao_light_affect = src_mat.ao_light_affect
	if norm_tex != null:
		target_mat.normal_texture = norm_tex
		target_mat.normal_scale = norm_scale
		# Godot 4.8 gl_compatibility on Mesa Intel Iris Xe produces sky-blue comb-banding
		# artifacts when normal_enabled = true on GLB carriage meshes without clean tangents
		# (verified 12.0% blue pixels -> 0.0% when disabled). Baked bevels in albedo +
		# roughness maps provide crisp, moire-free micro-relief on WebGL 2 / OpenGL3.
		target_mat.normal_enabled = false


func _enhance_carriage_steel_materials(root: Node, cid: String) -> void:
	var fallback_ao: Texture2D = _get_carriage_ao_tex(cid)
	if root is MeshInstance3D:
		var mi := root as MeshInstance3D
		if mi.mesh != null:
			_ensure_mesh_uv2_for_ao(mi)
			for si in range(mi.mesh.get_surface_count()):
				var mat: Material = mi.get_active_material(si)
				if mat is StandardMaterial3D:
					var src_mat := mat as StandardMaterial3D
					var mname: String = src_mat.resource_name.to_lower()
					var fmt: int = mi.mesh.surface_get_format(si)
					var has_uv1: bool = (fmt & Mesh.ARRAY_FORMAT_TEX_UV) != 0
					var has_uv2: bool = (fmt & Mesh.ARRAY_FORMAT_TEX_UV2) != 0
					# Warm sunlit golden-emerald botanical glow inside the Agri greenhouse dome
					if cid == "agri" and ("greenhouse" in mname or "glazing" in mname or "glass" in mname):
						var gdup := src_mat.duplicate() as StandardMaterial3D
						gdup.albedo_color = Color(0.86, 0.82, 0.54, 0.68)
						gdup.emission_enabled = true
						gdup.emission = Color(0.92, 0.80, 0.42)
						gdup.emission_energy_multiplier = 0.95
						gdup.roughness = 0.16
						gdup.metallic = 0.12
						gdup.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
						gdup.cull_mode = BaseMaterial3D.CULL_DISABLED
						mi.set_surface_override_material(si, gdup)
						continue
					if ("glass" in mname) or ("glazing" in mname) or ("sightgauge" in mname) or ("glow" in mname) or ("snow" in mname) or ("foliage" in mname):
						continue
					if ("hull" in mname) or ("steel" in mname) or ("rib" in mname):
						var dup := src_mat.duplicate() as StandardMaterial3D
						if dup.albedo_texture == null:
							dup.albedo_texture = _steel_tex["albedo"]
						dup.albedo_color = Color(0.46, 0.51, 0.58)
						dup.roughness_texture = _steel_tex["rough"]
						dup.uv1_triplanar = true
						dup.uv1_scale = Vector3(0.42, 0.42, 0.42)
						dup.uv1_triplanar_sharpness = 4.0
						dup.roughness = clampf(dup.roughness, 0.46, 0.64)
						dup.metallic = 0.50
						_preserve_ao_and_bind_normal(dup, src_mat, fallback_ao, _steel_tex.get("normal") as Texture2D, 0.45, has_uv1, has_uv2)
						mi.set_surface_override_material(si, dup)
					elif ("trim" in mname) or ("stripe" in mname) or ("brass" in mname):
						var tdup := src_mat.duplicate() as StandardMaterial3D
						if tdup.albedo_texture == null:
							tdup.albedo_texture = _steel_tex["albedo"]
						var tc: Color = tdup.albedo_color.lightened(0.06)
						if tc.get_luminance() > 0.60:
							var tk: float = 0.60 / tc.get_luminance()
							tc = Color(tc.r * tk, tc.g * tk, tc.b * tk, tc.a)
						tdup.albedo_color = tc
						tdup.roughness_texture = _steel_tex["rough"]
						tdup.uv1_triplanar = true
						tdup.uv1_scale = Vector3(0.42, 0.42, 0.42)
						tdup.uv1_triplanar_sharpness = 4.0
						tdup.roughness = 0.36
						tdup.metallic = 0.68
						_preserve_ao_and_bind_normal(tdup, src_mat, fallback_ao, _steel_tex.get("normal") as Texture2D, 0.38, has_uv1, has_uv2)
						mi.set_surface_override_material(si, tdup)
					elif "inner" in mname:
						var idup := src_mat.duplicate() as StandardMaterial3D
						var itex: Dictionary = _concrete_tex
						if cid in ["exec", "residential"]:
							itex = _wood_tex
							idup.albedo_color = Color(0.58, 0.45, 0.35)
							idup.roughness = 0.58
							idup.metallic = 0.05
						elif cid in ["medical", "agri", "water"]:
							itex = _clinical_tex
							idup.albedo_color = Color(0.52, 0.58, 0.60)
							idup.roughness = 0.54
							idup.metallic = 0.08
						else:
							itex = _concrete_tex
							idup.albedo_color = Color(0.48, 0.52, 0.56)
							idup.roughness = 0.64
							idup.metallic = 0.12
						idup.albedo_texture = itex["albedo"]
						idup.roughness_texture = itex["rough"]
						idup.uv1_triplanar = true
						idup.uv1_scale = Vector3(0.42, 0.42, 0.42)
						idup.uv1_triplanar_sharpness = 4.0
						_preserve_ao_and_bind_normal(idup, src_mat, fallback_ao, itex.get("normal") as Texture2D, 0.45, has_uv1, has_uv2)
						mi.set_surface_override_material(si, idup)
					elif ("rawiron" in mname) or ("darkiron" in mname) or ("patchplate" in mname) or ("rust" in mname) or ("grime" in mname):
						var rdup := src_mat.duplicate() as StandardMaterial3D
						rdup.albedo_texture = _rust_tex["albedo"]
						rdup.roughness_texture = _rust_tex["rough"]
						rdup.albedo_color = Color(0.54, 0.47, 0.42)
						rdup.uv1_triplanar = true
						rdup.uv1_scale = Vector3(0.45, 0.45, 0.45)
						rdup.uv1_triplanar_sharpness = 4.0
						rdup.roughness = 0.74
						rdup.metallic = 0.20
						_preserve_ao_and_bind_normal(rdup, src_mat, fallback_ao, _rust_tex.get("normal") as Texture2D, 0.45, has_uv1, has_uv2)
						mi.set_surface_override_material(si, rdup)
					elif not src_mat.emission_enabled and src_mat.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED and ("ice" not in mname):
						# Preserve & activate Cycles AO light-affect + clamp overly bright painted trim bands
						if (src_mat.ao_enabled and src_mat.ao_light_affect < 0.50) or src_mat.albedo_color.get_luminance() > 0.62:
							var odup := src_mat.duplicate() as StandardMaterial3D
							if odup.albedo_color.get_luminance() > 0.62:
								var ok: float = 0.62 / odup.albedo_color.get_luminance()
								odup.albedo_color = Color(odup.albedo_color.r * ok, odup.albedo_color.g * ok, odup.albedo_color.b * ok, odup.albedo_color.a)
							_preserve_ao_and_bind_normal(odup, src_mat, fallback_ao, null, 0.0, has_uv1, has_uv2)
							mi.set_surface_override_material(si, odup)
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
		elif not hide_it and cid == "rear":
			hide_it = (nm == "Lower_Runner" or nm == "Upper_Runner")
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
	_collect_bogie_wheels(glb)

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
	ext_win_mat.emission_energy_multiplier = 1.22 if int(c["power"]) > 0 else 0.08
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
			# Bulkhead lock indicator lamps (one each side of the gangway) — glow red/amber when sealed
			var lock_mat := StandardMaterial3D.new()
			lock_mat.albedo_color = Color(0.12, 0.10, 0.08)
			lock_mat.emission_enabled = true
			lock_mat.emission = Color("#ff3b2a")
			lock_mat.emission_energy_multiplier = 0.0
			var lock_lamps: Array[MeshInstance3D] = []
			for lside in [-1.0, 1.0]:
				var lamp := MeshInstance3D.new()
				var lm := BoxMesh.new()
				lm.size = Vector3(0.10, 0.16, 0.34)
				lamp.mesh = lm
				lamp.material_override = lock_mat
				lamp.position = Vector3(GameData.CAR_LEN + lside * 0.10, dy + 1.62, 0.0)
				lamp.layers = door_l.layers
				interior_grp.add_child(lamp)
				lock_lamps.append(lamp)
			_doors.append({
				"world_x": float(idx + 1) * GameData.CAR_LEN,
				"junction": idx,
				"floor": fl,
				"left": door_l,
				"right": door_r,
				"open": 0.0,
				"lock_mat": lock_mat,
				"lock_lamps": lock_lamps,
				"sealed_vis": false,
			})

	# Permanent Armored Openable Rear Door + Open-Air Observation Walkway on REAR (idx == 0)
	if idx == 0:
		_build_rear_observation_deck(holder)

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

	# Architectural recessed ceiling luminaires (3 bays per deck with dark steel housings & cross-louvers)
	var lamp_mat := StandardMaterial3D.new()
	lamp_mat.albedo_color = Color(String(c["glow"]))
	lamp_mat.emission_enabled = true
	lamp_mat.emission = Color(String(c["glow"]))
	lamp_mat.emission_energy_multiplier = 0.92
	lamp_mat.roughness = 0.30
	var house_bm := BoxMesh.new()
	house_bm.size = Vector3(2.50, 0.10, 0.46)
	var louver_bm := BoxMesh.new()
	louver_bm.size = Vector3(0.06, 0.09, 0.44)
	var diff_bm := BoxMesh.new()
	diff_bm.size = Vector3(2.26, 0.05, 0.24)
	for fl in [0, 1]:
		var ly: float = GameData.UPPER_Y - 0.14 if fl == 0 else GameData.ROOF_Y - 0.24
		for bx in [3.8, 9.0, 14.2]:
			var housing := MeshInstance3D.new()
			housing.mesh = house_bm
			housing.material_override = _steel_dark_mat
			housing.position = Vector3(bx, ly + 0.03, 0.0)
			housing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			interior_grp.add_child(housing)
			var bar := MeshInstance3D.new()
			bar.mesh = diff_bm
			bar.material_override = lamp_mat
			bar.position = Vector3(bx, ly - 0.01, 0.0)
			bar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			interior_grp.add_child(bar)
			for lo in [-0.72, 0.0, 0.72]:
				var lv := MeshInstance3D.new()
				lv.mesh = louver_bm
				lv.material_override = _brass_mat if lo == 0.0 else _steel_dark_mat
				lv.position = Vector3(bx + lo, ly - 0.015, 0.0)
				lv.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				interior_grp.add_child(lv)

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

	# Put enclosed carriage meshes on visual layer 2 (keeps RearObservationDeck on layer 1)
	_set_mesh_layers(holder, 2)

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


func _build_rear_observation_deck(holder: Node3D) -> void:
	var deck_root := Node3D.new()
	deck_root.name = "RearObservationDeck"
	holder.add_child(deck_root)

	var grate_mat := StandardMaterial3D.new()
	grate_mat.albedo_color = Color(0.58, 0.64, 0.72)
	grate_mat.albedo_texture = _grate_tex["albedo"]
	grate_mat.roughness_texture = _grate_tex["rough"]
	if _grate_tex.has("normal") and _grate_tex["normal"] != null:
		grate_mat.normal_enabled = true
		grate_mat.normal_texture = _grate_tex["normal"]
		grate_mat.normal_scale = 0.45
	grate_mat.uv1_triplanar = true
	grate_mat.uv1_scale = Vector3(0.75, 0.75, 0.75)
	grate_mat.uv1_triplanar_sharpness = 4.0
	grate_mat.metallic = 0.34
	grate_mat.roughness = 0.50

	var hazard_mat := StandardMaterial3D.new()
	hazard_mat.albedo_color = Color8(188, 134, 48)
	hazard_mat.metallic = 0.45
	hazard_mat.roughness = 0.52

	var snow_lip_mat := StandardMaterial3D.new()
	snow_lip_mat.albedo_color = Color(0.84, 0.90, 0.95)
	snow_lip_mat.roughness = 0.88
	snow_lip_mat.metallic = 0.04

	var tail_red_mat := StandardMaterial3D.new()
	tail_red_mat.albedo_color = Color(0.95, 0.18, 0.14)
	tail_red_mat.emission_enabled = true
	tail_red_mat.emission = Color(0.95, 0.18, 0.14)
	tail_red_mat.emission_energy_multiplier = 1.35
	tail_red_mat.roughness = 0.20

	var porch_lamp_mat := StandardMaterial3D.new()
	porch_lamp_mat.albedo_color = Color(1.0, 0.76, 0.42)
	porch_lamp_mat.emission_enabled = true
	porch_lamp_mat.emission = Color(1.0, 0.68, 0.30)
	porch_lamp_mat.emission_energy_multiplier = 1.25
	porch_lamp_mat.roughness = 0.25

	for fl in [0, 1]:
		var fl_y: float = GameData.deck_base_y(fl)

		# 1. Armored Bulkhead Doorway Portal Frame (x = 0.0)
		for sz in [-1.14, 1.14]:
			_add_rbox(deck_root, Vector3(0.22, 2.82, 0.14), Vector3(0.0, fl_y + 1.41, sz), _steel_dark_mat)
		_add_rbox(deck_root, Vector3(0.26, 0.16, 2.44), Vector3(0.0, fl_y + 2.80, 0.0), _steel_dark_mat)
		_add_rbox(deck_root, Vector3(0.24, 0.03, 2.24), Vector3(0.0, fl_y + 0.015, 0.0), _brass_mat)

		# Exterior caged warm-amber bulkhead porch lamp
		_add_rbox(deck_root, Vector3(0.14, 0.14, 0.44), Vector3(-0.18, fl_y + 2.88, 0.0), _steel_dark_mat)
		_add_rbox(deck_root, Vector3(0.10, 0.07, 0.32), Vector3(-0.22, fl_y + 2.84, 0.0), porch_lamp_mat)

		# Interior door status lamp bar (amber sealed / emerald-cyan unlatched)
		var status_mat := StandardMaterial3D.new()
		status_mat.albedo_color = Color("#e88a38")
		status_mat.emission_enabled = true
		status_mat.emission = Color("#e88a38")
		status_mat.emission_energy_multiplier = 1.15
		status_mat.roughness = 0.25
		_add_rbox(deck_root, Vector3(0.08, 0.09, 0.66), Vector3(0.15, fl_y + 2.86, 0.0), _steel_dark_mat)
		_add_rbox(deck_root, Vector3(0.05, 0.045, 0.54), Vector3(0.18, fl_y + 2.86, 0.0), status_mat)

		# 2. Double Sliding Armored Weather Doors with portholes & rotating brass airlock wheel-latches
		var leaf_l := Node3D.new()
		leaf_l.position = Vector3(-0.01, fl_y + 1.38, -GameData.DOOR_HALF_Z * 0.5)
		deck_root.add_child(leaf_l)
		var leaf_r := Node3D.new()
		leaf_r.position = Vector3(-0.01, fl_y + 1.38, GameData.DOOR_HALF_Z * 0.5)
		deck_root.add_child(leaf_r)

		for lf_idx in [0, 1]:
			var lf: Node3D = leaf_l if lf_idx == 0 else leaf_r
			# 4 perimeter steel panels framing a real hollow porthole cutout (y in [0.19, 0.65], z in [-0.18, 0.18])
			_add_rbox(lf, Vector3(0.14, 1.56, GameData.DOOR_HALF_Z), Vector3(0.0, -0.59, 0.0), _steel_dark_mat)
			_add_rbox(lf, Vector3(0.14, 0.72, GameData.DOOR_HALF_Z), Vector3(0.0, 1.01, 0.0), _steel_dark_mat)
			_add_rbox(lf, Vector3(0.14, 0.46, 0.395), Vector3(0.0, 0.42, -0.3775), _steel_dark_mat)
			_add_rbox(lf, Vector3(0.14, 0.46, 0.395), Vector3(0.0, 0.42, 0.3775), _steel_dark_mat)
			# Hollow brass porthole bezel frame + clear/frosted see-through glass pane
			_add_rbox(lf, Vector3(0.17, 0.04, 0.44), Vector3(0.0, 0.67, 0.0), _brass_mat)
			_add_rbox(lf, Vector3(0.17, 0.04, 0.44), Vector3(0.0, 0.17, 0.0), _brass_mat)
			_add_rbox(lf, Vector3(0.17, 0.46, 0.04), Vector3(0.0, 0.42, -0.20), _brass_mat)
			_add_rbox(lf, Vector3(0.17, 0.46, 0.04), Vector3(0.0, 0.42, 0.20), _brass_mat)
			_add_rbox(lf, Vector3(0.03, 0.46, 0.36), Vector3(0.0, 0.42, 0.0), _interior_glass_mat)
			# Horizontal riveted reinforcement ribs
			for ry in [-0.95, -0.25, 0.92]:
				_add_rbox(lf, Vector3(0.18, 0.07, GameData.DOOR_HALF_Z - 0.08), Vector3(0.0, ry, 0.0), _brass_mat if ry == -0.25 else grate_mat)
			# Inner seam rubber seal edge
			var seam_z: float = (GameData.DOOR_HALF_Z * 0.5 - 0.025) if lf_idx == 0 else -(GameData.DOOR_HALF_Z * 0.5 - 0.025)
			_add_rbox(lf, Vector3(0.16, 2.74, 0.05), Vector3(0.0, 0.0, seam_z), _bellows_mat)

		# Spoked brass airlock wheel-latches mounted on the right door leaf (inside & outside)
		var wheel_in := _make_hatch_wheel(Vector3(0.09, -0.10, -0.16))
		leaf_r.add_child(wheel_in)
		var wheel_out := _make_hatch_wheel(Vector3(-0.09, -0.10, -0.16))
		leaf_r.add_child(wheel_out)
		# Door leaves light from both inside (layer 2) and outside (layer 1)
		_set_mesh_layers(leaf_l, 3)
		_set_mesh_layers(leaf_r, 3)

		_rear_doors.append({
			"floor": fl,
			"left": leaf_l,
			"right": leaf_r,
			"wheel_in": wheel_in,
			"wheel_out": wheel_out,
			"status_mat": status_mat,
			"open": 0.0,
		})

		# 3. Open-Air Exterior Rear Observation Walkway (x in [-2.55, 0.0], z in [-2.44, 2.44])
		_add_rbox(deck_root, Vector3(2.56, 0.12, 4.88), Vector3(-1.28, fl_y - 0.06, 0.0), grate_mat)
		# Heavy dark-steel perimeter C-channel fascia beams + hazard safety nose trim
		_add_rbox(deck_root, Vector3(0.12, 0.20, 4.96), Vector3(-2.56, fl_y - 0.06, 0.0), _steel_dark_mat)
		_add_rbox(deck_root, Vector3(0.06, 0.06, 4.86), Vector3(-2.60, fl_y + 0.01, 0.0), hazard_mat)
		for sz in [-2.44, 2.44]:
			_add_rbox(deck_root, Vector3(2.60, 0.20, 0.12), Vector3(-1.28, fl_y - 0.06, sz), _steel_dark_mat)
			_add_rbox(deck_root, Vector3(2.52, 0.06, 0.06), Vector3(-1.28, fl_y + 0.01, sz + (0.04 if sz > 0.0 else -0.04)), hazard_mat)
			# Subtle snow/frost rime lip along outer edge
			_add_rbox(deck_root, Vector3(2.44, 0.05, 0.14), Vector3(-1.26, fl_y + 0.045, sz), snow_lip_mat)
		_add_rbox(deck_root, Vector3(0.14, 0.05, 4.76), Vector3(-2.56, fl_y + 0.045, 0.0), snow_lip_mat)

		# 4 diagonal steel support gusset struts underneath deck
		for gz in [-2.20, -0.85, 0.85, 2.20]:
			var p0 := Vector3(-2.42, fl_y - 0.10, gz)
			var p1 := Vector3(0.04, fl_y - 0.95, gz)
			var dir: Vector3 = p1 - p0
			var strut := MeshInstance3D.new()
			var sbm := BoxMesh.new()
			sbm.size = Vector3(0.10, dir.length(), 0.12)
			strut.mesh = sbm
			strut.material_override = _steel_dark_mat
			strut.position = (p0 + p1) * 0.5
			var up_s: Vector3 = dir.normalized()
			var fwd_s: Vector3 = Vector3.BACK
			var rgt_s: Vector3 = up_s.cross(fwd_s).normalized()
			strut.basis = Basis(rgt_s, up_s, fwd_s)
			strut.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			deck_root.add_child(strut)

		# 4. Open-Air Wrought-Iron & Brass Safety Railings (height = 1.08m above fl_y)
		# Aft edge stanchions (x = -2.50)
		for pz in [-2.42, -1.61, -0.81, 0.0, 0.81, 1.61, 2.42]:
			_add_rbox(deck_root, Vector3(0.06, 1.10, 0.06), Vector3(-2.50, fl_y + 0.55, pz), _steel_dark_mat)
		# Side edge stanchions (z = +-2.42)
		for px in [-1.68, -0.86, -0.06]:
			for sz in [-2.42, 2.42]:
				_add_rbox(deck_root, Vector3(0.06, 1.10, 0.06), Vector3(px, fl_y + 0.55, sz), _steel_dark_mat)

		# Top brass handrail (aft + sides)
		_add_rbox(deck_root, Vector3(0.075, 0.055, 4.92), Vector3(-2.50, fl_y + 1.08, 0.0), _brass_mat)
		for sz in [-2.42, 2.42]:
			_add_rbox(deck_root, Vector3(2.48, 0.055, 0.075), Vector3(-1.26, fl_y + 1.08, sz), _brass_mat)
		# Twin mid-height horizontal steel guard bars + toe-kick plate
		for ry in [0.68, 0.36]:
			_add_rbox(deck_root, Vector3(0.035, 0.035, 4.88), Vector3(-2.50, fl_y + ry, 0.0), _steel_dark_mat)
			for sz in [-2.42, 2.42]:
				_add_rbox(deck_root, Vector3(2.46, 0.035, 0.035), Vector3(-1.26, fl_y + ry, sz), _steel_dark_mat)
		_add_rbox(deck_root, Vector3(0.035, 0.14, 4.88), Vector3(-2.50, fl_y + 0.07, 0.0), _steel_dark_mat)
		for sz in [-2.42, 2.42]:
			_add_rbox(deck_root, Vector3(2.46, 0.14, 0.035), Vector3(-1.26, fl_y + 0.07, sz), _steel_dark_mat)

		# 5. Twin 360-degree caged Red Railway Tail-Marker Lanterns on aft corner posts
		var tl_base_m := CylinderMesh.new()
		tl_base_m.top_radius = 0.075; tl_base_m.bottom_radius = 0.075; tl_base_m.height = 0.03; tl_base_m.radial_segments = 12
		var tl_lens_m := CylinderMesh.new()
		tl_lens_m.top_radius = 0.055; tl_lens_m.bottom_radius = 0.055; tl_lens_m.height = 0.14; tl_lens_m.radial_segments = 12
		var tl_hood_m := CylinderMesh.new()
		tl_hood_m.top_radius = 0.02; tl_hood_m.bottom_radius = 0.085; tl_hood_m.height = 0.045; tl_hood_m.radial_segments = 12
		for sz in [-2.42, 2.42]:
			var tb := MeshInstance3D.new()
			tb.mesh = tl_base_m; tb.material_override = _steel_dark_mat
			tb.position = Vector3(-2.54, fl_y + 1.10, sz)
			tb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			deck_root.add_child(tb)
			var tl := MeshInstance3D.new()
			tl.mesh = tl_lens_m; tl.material_override = tail_red_mat
			tl.position = Vector3(-2.54, fl_y + 1.185, sz)
			tl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			deck_root.add_child(tl)
			var th := MeshInstance3D.new()
			th.mesh = tl_hood_m; th.material_override = _steel_dark_mat
			th.position = Vector3(-2.54, fl_y + 1.275, sz)
			th.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			deck_root.add_child(th)


func _set_mesh_layers(root: Node, mask: int) -> void:
	if root is VisualInstance3D and not (root is Light3D):
		(root as VisualInstance3D).layers = mask
	for ch in root.get_children():
		if ch.name == "RearObservationDeck":
			continue
		_set_mesh_layers(ch, mask)


func _add_rbox(parent: Node3D, size: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func _make_hatch_wheel(pos: Vector3) -> Node3D:
	var w := Node3D.new()
	w.position = pos
	var rim := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.16
	tm.outer_radius = 0.20
	tm.rings = 16
	tm.ring_segments = 8
	rim.mesh = tm
	rim.material_override = _brass_mat
	rim.rotation.z = PI * 0.5
	rim.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	w.add_child(rim)
	var sp1 := _add_rbox(w, Vector3(0.03, 0.36, 0.03), Vector3.ZERO, _brass_mat)
	var sp2 := _add_rbox(w, Vector3(0.03, 0.03, 0.36), Vector3.ZERO, _brass_mat)
	sp1.rotation.x = 0.0
	sp2.rotation.x = 0.0
	return w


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


func _collect_bogie_wheels(n: Node) -> void:
	if n is Node3D:
		var nm: String = String(n.name).to_lower()
		if nm.begins_with("bogie") and "wheel" in nm and "hub" not in nm:
			_bogie_wheels.append(n as Node3D)
	for ch in n.get_children():
		_collect_bogie_wheels(ch)


func _spin_bogie_wheels(track: TrackSpline) -> void:
	# Roll angle follows the visual scroll distance so wheel speed matches the scenery rushing past
	var ds: float = 0.0
	if _wheel_has_prev:
		ds = track.scroll_s - _wheel_prev_scroll
		if absf(ds) > 200.0:
			ds = 0.0
	_wheel_has_prev = true
	_wheel_prev_scroll = track.scroll_s
	if absf(ds) < 0.00001 or _bogie_wheels.is_empty():
		return
	wheel_spin_angle = fposmod(wheel_spin_angle + ds / BOGIE_WHEEL_RADIUS, TAU)
	for w in _bogie_wheels:
		# GLB wheel nodes carry a +90deg X rotation: their local Y is the lateral axle
		w.rotate_object_local(Vector3.UP, ds / BOGIE_WHEEL_RADIUS)


func update_train(gs: GameState, track: TrackSpline, t: float, cam_pos: Vector3, lantern_pos: Vector3, cam_mode: String) -> void:
	_spin_bogie_wheels(track)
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

	# Commander lantern light (subtle warm key light on nearby NPCs & props, Layer 1+2)
	_lantern_light.global_position = lantern_pos
	_lantern_light.light_cull_mask = 3
	_lantern_light.light_energy = 0.38 if (not solid_ext and gs.started) else 0.0

	# Pooled 6 interior OmniLight3D lights (Layer 2 only):
	# 3 evenly spaced along active deck, 2 along other deck (even cutaway lighting), 1 in adjacent car / rear porch
	var active_x: float = (float(active_car) + 0.5) * GameData.CAR_LEN
	var act_fl: int = gs.floor_idx if gs.started else 0
	var act_fl_y: float = GameData.deck_base_y(act_fl)
	var oth_fl_y: float = GameData.deck_base_y(1 - act_fl)
	var act_car_d: Dictionary = gs.carriages[active_car]
	var act_col: Color = Color("#ff6848") if float(act_car_d["condition"]) < 38.0 else Color(String(act_car_d["glow"]))
	var act_flick: float = (0.65 + 0.35 * absf(sin(t * 21.0 + float(active_car) * 5.0))) if brownout else 1.0
	var act_tf: float = (1.0 - turb * (0.40 if is_sev else 0.16) * (0.5 + 0.5 * sin(t * 31.0 + float(active_car) * 4.1))) if turb > 0.02 else 1.0
	var act_lit: bool = int(act_car_d["power"]) > 0
	var act_pwr: float = float(act_car_d["power"])
	var act_deck_e: float = ((0.52 + act_pwr * 0.14) * act_flick * act_tf) if act_lit else 0.16
	var oth_deck_e: float = ((0.50 + act_pwr * 0.13) * act_flick * act_tf) if act_lit else 0.16

	var l_positions: Array[Vector3] = [
		track.local_to_world(active_x - 5.4, act_fl_y + 2.48, 0.0),
		track.local_to_world(active_x, act_fl_y + 2.48, 0.0),
		track.local_to_world(active_x + 5.4, act_fl_y + 2.48, 0.0),
		track.local_to_world(active_x - 4.4, oth_fl_y + 2.45, 0.0),
		track.local_to_world(active_x + 4.4, oth_fl_y + 2.45, 0.0),
		Vector3.ZERO,
	]
	var l_ranges: Array[float] = [9.2, 9.2, 9.2, 9.2, 9.2, 9.2]
	var l_energies: Array[float] = [
		act_deck_e,
		act_deck_e,
		act_deck_e,
		oth_deck_e,
		oth_deck_e,
		0.0,
	]
	var l_colors: Array[Color] = [act_col, act_col, act_col, act_col, act_col, act_col]
	# Frost tint: interior lighting turns cool blue as a carriage drops below 0°C
	var frost_act: float = clampf(-gs.get_carriage_temp(active_car) / 15.0, 0.0, 1.0) * 0.72
	if frost_act > 0.0:
		var frost_col := Color(0.55, 0.74, 1.0)
		for fi in range(5):
			l_colors[fi] = act_col.lerp(frost_col, frost_act)
	# Interactive cold: below 5C the ceiling lights dim into a cold steel-blue with a subtle flicker
	var cold_act: float = clampf((5.0 - gs.get_carriage_temp(active_car)) / 12.0, 0.0, 1.0) if gs.started else 0.0
	if cold_act > 0.0:
		var steel_blue := Color(0.46, 0.64, 0.98)
		var flick_c: float = 1.0 - cold_act * 0.22 * (0.5 + 0.5 * sin(t * 17.0 + float(active_car))) * (0.6 + 0.4 * sin(t * 6.3))
		for fi in range(5):
			l_colors[fi] = (l_colors[fi] as Color).lerp(steel_blue, 0.35 + 0.5 * cold_act)
			l_energies[fi] = l_energies[fi] * lerpf(1.0, 0.62, cold_act) * flick_c
	# Overdrive surge: warm bright ceiling light
	if gs.started and gs.overdrive_on:
		for fi in range(5):
			l_energies[fi] = l_energies[fi] * 1.15
			l_colors[fi] = (l_colors[fi] as Color).lerp(Color(1.0, 0.86, 0.62), 0.25)

	if active_car == 0 and gs.started and gs.player_x < 5.5:
		l_positions[5] = track.local_to_world(-0.45, act_fl_y + 2.50, 0.0)
		l_ranges[5] = 8.2
		l_colors[5] = Color("#ff9850")
		l_energies[5] = (0.48 * act_flick * act_tf) if act_lit else 0.16
	else:
		var adj_x: float = clampf(active_x + (GameData.CAR_LEN if cos(gs.player_yaw) >= 0.0 else -GameData.CAR_LEN), 4.0, GameData.TRAIN_TOTAL_LEN - 4.0)
		var adj_ci: int = clampi(int(floor(adj_x / GameData.CAR_LEN)), 0, gs.carriages.size() - 1)
		var adj_c: Dictionary = gs.carriages[adj_ci]
		var adj_flick: float = (0.65 + 0.35 * absf(sin(t * 21.0 + float(adj_ci) * 5.0))) if brownout else 1.0
		var adj_tf: float = (1.0 - turb * (0.40 if is_sev else 0.16) * (0.5 + 0.5 * sin(t * 31.0 + float(adj_ci) * 4.1))) if turb > 0.02 else 1.0
		l_positions[5] = track.local_to_world(adj_x, act_fl_y + 2.42, 0.0)
		l_ranges[5] = 9.2
		l_colors[5] = Color("#ff6848") if float(adj_c["condition"]) < 38.0 else Color(String(adj_c["glow"]))
		var frost_adj: float = clampf(-gs.get_carriage_temp(adj_ci) / 15.0, 0.0, 1.0) * 0.72
		if frost_adj > 0.0:
			l_colors[5] = (l_colors[5] as Color).lerp(Color(0.55, 0.74, 1.0), frost_adj)
		l_energies[5] = ((0.44 + float(adj_c["power"]) * 0.12) * adj_flick * adj_tf) if int(adj_c["power"]) > 0 else 0.16

	for i in range(_interior_lights.size()):
		var pl: OmniLight3D = _interior_lights[i]
		pl.global_position = l_positions[i]
		pl.light_cull_mask = 2
		if solid_ext:
			pl.light_energy = 0.0
			continue
		pl.omni_range = l_ranges[i]
		pl.omni_attenuation = 1.48
		pl.light_color = l_colors[i]
		pl.light_energy = l_energies[i]

	# Smart Cutaway in active carriage local frame (zero diagonal artifacts on curves!)
	var cam_local: Vector3 = track.world_to_local_at(cam_pos, active_car)
	var hide_pos_z: bool = allow_cutaway and cam_local.z > 2.2
	var hide_neg_z: bool = allow_cutaway and cam_local.z < -2.2
	var hide_roof: bool = allow_cutaway and cam_local.y > GameData.ROOF_Y + 0.4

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
			emat.emission_energy_multiplier = ((1.02 + float(c["power"]) * 0.14) * flick * tf) if lit else 0.05

		var lmat: StandardMaterial3D = rig["lamp_mat"]
		lmat.emission = Color("#ff5c42") if float(c["condition"]) < 38.0 else Color(String(c["glow"]))
		lmat.emission_energy_multiplier = ((0.68 + float(c["power"]) * 0.22) * flick * tf) if lit else 0.08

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
		var sealed_d: bool = gs.started and gs.is_bulkhead_sealed(int(d.get("junction", -1)))
		var want: float = 1.0 if (gs.started and not sealed_d and int(d["floor"]) == gs.floor_idx and dist < 4.2) else 0.0
		var prev_op: float = float(d["open"])
		if d.has("lock_mat"):
			var lmat_d: StandardMaterial3D = d["lock_mat"]
			if sealed_d:
				lmat_d.emission = Color("#ff3b2a") if int(d["floor"]) == 0 else Color("#ff9a2e")
				lmat_d.emission_energy_multiplier = 2.2 + 0.9 * sin(t * 4.0)
				lmat_d.albedo_color = Color(0.55, 0.12, 0.08)
			else:
				# Open bulkhead: dim green status beacon
				lmat_d.emission = Color("#3fdc7a")
				lmat_d.emission_energy_multiplier = 0.55
				lmat_d.albedo_color = Color(0.08, 0.22, 0.12)
			d["sealed_vis"] = sealed_d
		var slam_j: int = int(d.get("junction", -1))
		var slamming: bool = slam_j >= 0 and slam_j < gs.bulkhead_slam_t.size() and gs.bulkhead_slam_t[slam_j] > 0.0
		if absf(want - prev_op) > 0.002:
			var op: float = lerpf(prev_op, want, (0.55 if slamming else 0.22) if sealed_d else (0.3 if slamming else 0.14))
			d["open"] = op
			(d["left"] as MeshInstance3D).position.z = -GameData.DOOR_HALF_Z * 0.5 - op * 1.05
			(d["right"] as MeshInstance3D).position.z = GameData.DOOR_HALF_Z * 0.5 + op * 1.05

	# Openable Armored Rear Bulkhead Doors leading to open-air observation walkway
	for rd in _rear_doors:
		var rfl: int = int(rd["floor"])
		var is_open_r: bool = gs.started and not solid_ext and gs.is_rear_door_open(rfl)
		var want_r: float = 1.0 if is_open_r else 0.0
		var prev_r: float = float(rd["open"])
		if absf(want_r - prev_r) > 0.002:
			var op_r: float = lerpf(prev_r, want_r, 0.14)
			rd["open"] = op_r
			(rd["left"] as Node3D).position.z = -GameData.DOOR_HALF_Z * 0.5 - op_r * 1.06
			(rd["right"] as Node3D).position.z = GameData.DOOR_HALF_Z * 0.5 + op_r * 1.06
			(rd["wheel_in"] as Node3D).rotation.x = op_r * PI * 0.75
			(rd["wheel_out"] as Node3D).rotation.x = -op_r * PI * 0.75
		var smat_r: StandardMaterial3D = rd["status_mat"]
		var col_r: Color = Color("#54d8a6") if is_open_r else Color("#e88a38")
		smat_r.albedo_color = col_r
		smat_r.emission = col_r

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
	var hide_ext_mist: bool = (is_follow and gs.started and gs.player_x >= -0.15)
	for cm in _mist_puffs:
		var node: MeshInstance3D = cm["node"]
		if hide_ext_mist:
			node.visible = false
			continue
		node.visible = true
		var is_br: bool = bool(cm["is_brake"])
		var rate: float = (0.95 + turb * (1.6 if is_sev else 0.5)) if is_br else (0.58 + turb * 0.8)
		var ph: float = fposmod(t * rate + float(cm["phase"]), 1.0)
		var ju: float = float(cm["junc"]) * GameData.CAR_LEN - (3.5 if is_br else 0.0)
		track.eval_pose(ju - ph * 5.2)
		node.position = track.ev_pos + track.ev_right * (float(cm["side"]) * (GameData.CAR_HALF_W + 0.85 + ph * 2.2)) + track.ev_up * ((0.08 if is_br else 0.45) + ph * 0.75)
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
	_update_survival_props(gs, track, t, dt, cam_mode)
	_update_interact_ring(gs, track, t, act_fl_y, solid_ext)


func _build_interact_ring() -> void:
	_interact_ring = Node3D.new()
	_interact_ring.name = "InteractFloorRing"
	_interact_ring.visible = false

	_interact_ring_mat = StandardMaterial3D.new()
	_interact_ring_mat.albedo_color = Color(0.94, 0.72, 0.28, 0.76)
	_interact_ring_mat.emission_enabled = true
	_interact_ring_mat.emission = Color(0.98, 0.72, 0.26)
	_interact_ring_mat.emission_energy_multiplier = 0.85
	_interact_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_interact_ring_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_interact_ring_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_interact_ring_mat.metallic = 0.65
	_interact_ring_mat.roughness = 0.28

	var outer_mi := MeshInstance3D.new()
	outer_mi.name = "OuterTorus"
	var tm := TorusMesh.new()
	tm.inner_radius = 0.36
	tm.outer_radius = 0.45
	tm.rings = 24
	tm.ring_segments = 10
	outer_mi.mesh = tm
	outer_mi.material_override = _interact_ring_mat
	outer_mi.position = Vector3(0.0, 0.030, 0.0)
	outer_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_interact_ring.add_child(outer_mi)

	var inner_mi := MeshInstance3D.new()
	inner_mi.name = "InnerTorus"
	var tm2 := TorusMesh.new()
	tm2.inner_radius = 0.21
	tm2.outer_radius = 0.245
	tm2.rings = 20
	tm2.ring_segments = 8
	inner_mi.mesh = tm2
	inner_mi.material_override = _interact_ring_mat
	inner_mi.position = Vector3(0.0, 0.028, 0.0)
	inner_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_interact_ring.add_child(inner_mi)

	_interact_chevron = MeshInstance3D.new()
	_interact_chevron.name = "TargetChevron"
	var pm := PrismMesh.new()
	pm.size = Vector3(0.22, 0.16, 0.045)
	_interact_chevron.mesh = pm
	_interact_chevron.material_override = _interact_ring_mat
	_interact_chevron.rotation.z = PI
	_interact_chevron.position = Vector3(0.0, 0.34, 0.0)
	_interact_chevron.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_interact_ring.add_child(_interact_chevron)

	_set_mesh_layers(_interact_ring, 2)
	add_child(_interact_ring)


func _update_interact_ring(gs: GameState, track: TrackSpline, t: float, act_fl_y: float, solid_ext: bool) -> void:
	if _interact_ring == null:
		return
	var raw_pos: Variant = gs.get("active_prop_world_pos")
	var has_tgt: bool = (not solid_ext) and gs.started and (raw_pos is Vector3) and bool(gs.get("active_prop_has_target"))
	_interact_ring.visible = has_tgt
	if not has_tgt:
		return
	var ppos: Vector3 = raw_pos as Vector3
	track.eval_pose(gs.player_x)
	var ploc_y: float = (ppos - track.ev_pos).dot(track.ev_up)
	if ploc_y > act_fl_y + 0.28 and ploc_y < act_fl_y + 3.45:
		ppos -= track.ev_up * (ploc_y - act_fl_y)
	var ring_basis := Basis(track.ev_tan, track.ev_up, track.ev_right)
	_interact_ring.global_transform = Transform3D(ring_basis, ppos)
	var pulse: float = 0.5 + 0.5 * sin(t * 4.2)
	var scl: float = 0.94 + 0.10 * pulse
	_interact_ring.scale = Vector3(scl, 1.0, scl)
	_interact_ring_mat.albedo_color.a = 0.56 + 0.26 * pulse
	_interact_ring_mat.emission_energy_multiplier = 0.65 + 0.45 * pulse
	if _interact_chevron != null:
		_interact_chevron.position.y = 0.30 + 0.07 * pulse
		_interact_chevron.rotation.y = t * 1.8


func _finalize_cutaway_fixtures() -> void:
	# 1. Reclassify any Wall_PosZ / Wall_NegZ node whose children actually live on the opposite Z side
	#    (e.g. rear.glb has Wall_NegZ slabs on +Z and Wall_PosZ slabs on -Z!).
	# 2. Collect camera-side foreground mullions, wall pilasters, pipes, sconces, bellows ribs,
	#    wall crank mounts, and radiators so cutaway view never has vertical grey pillars slicing across decks.
	for rig in rigs:
		var holder: Node3D = rig["holder"]
		var walls_pos: Array[Node3D] = rig["walls_pos"]
		var walls_neg: Array[Node3D] = rig["walls_neg"]
		var roofs: Array[Node3D] = rig["roofs"]

		var combined_walls: Array[Node3D] = []
		for n in walls_pos:
			combined_walls.append(n)
		for n in walls_neg:
			combined_walls.append(n)
		var fixed_pos: Array[Node3D] = []
		var fixed_neg: Array[Node3D] = []
		for wn in combined_walls:
			var wn_pos_count: int = 0
			var wn_neg_count: int = 0
			var sub_meshes: Array[MeshInstance3D] = []
			_collect_sub_meshes(wn, sub_meshes)
			for sm in sub_meshes:
				var cz: float = _holder_local_aabb(holder, sm).get_center().z
				if cz > 1.5:
					wn_pos_count += 1
				elif cz < -1.5:
					wn_neg_count += 1
			if wn_pos_count > 0 and wn_neg_count > 0:
				# Mixed-side parent node: classify each child mesh individually by actual Z!
				for sm in sub_meshes:
					var cz2: float = _holder_local_aabb(holder, sm).get_center().z
					if cz2 > 1.5:
						fixed_pos.append(sm)
					elif cz2 < -1.5:
						fixed_neg.append(sm)
			elif wn_pos_count > 0:
				fixed_pos.append(wn)
			elif wn_neg_count > 0:
				fixed_neg.append(wn)
			else:
				if wn in walls_pos:
					fixed_pos.append(wn)
				else:
					fixed_neg.append(wn)
		walls_pos.clear()
		walls_pos.append_array(fixed_pos)
		walls_neg.clear()
		walls_neg.append_array(fixed_neg)

		var already: Dictionary = {}
		for n in walls_pos:
			already[n.get_instance_id()] = true
		for n in walls_neg:
			already[n.get_instance_id()] = true
		for n in roofs:
			already[n.get_instance_id()] = true
		for ch in holder.get_children():
			if ch == rig["ext_seal"] or ch.name == "RearObservationDeck":
				continue
			if ch is MeshInstance3D:
				_classify_cutaway_mesh(ch as MeshInstance3D, Transform3D.IDENTITY, walls_pos, walls_neg, already)
			elif ch.name == "InteriorExtras" or ch.name == "Snowpiercer_Loco_Armor":
				var parent_xf: Transform3D = (ch as Node3D).transform
				for sub in ch.get_children():
					if already.has(sub.get_instance_id()):
						continue
					if sub is MeshInstance3D:
						_classify_cutaway_mesh(sub as MeshInstance3D, parent_xf, walls_pos, walls_neg, already)
					elif sub is Node3D:
						var sub_n := sub as Node3D
						var sz_val: float = (parent_xf * sub_n.transform).origin.z
						if sz_val > 3.04:
							walls_pos.append(sub_n)
							already[sub_n.get_instance_id()] = true
						elif sz_val < -3.04:
							walls_neg.append(sub_n)
							already[sub_n.get_instance_id()] = true


func _collect_sub_meshes(root: Node, out: Array[MeshInstance3D]) -> void:
	if root is MeshInstance3D:
		out.append(root as MeshInstance3D)
	for ch in root.get_children():
		_collect_sub_meshes(ch, out)


func _holder_local_aabb(holder: Node3D, mi: MeshInstance3D) -> AABB:
	var xf := Transform3D.IDENTITY
	var cur: Node = mi
	while cur != null and cur != holder:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf * mi.mesh.get_aabb() if mi.mesh != null else AABB(xf.origin, Vector3.ZERO)


func _classify_cutaway_mesh(mi: MeshInstance3D, parent_xf: Transform3D, walls_pos: Array[Node3D], walls_neg: Array[Node3D], already: Dictionary) -> void:
	if already.has(mi.get_instance_id()) or mi.mesh == null:
		return
	var xf: Transform3D = parent_xf * mi.transform
	var bb: AABB = xf * mi.mesh.get_aabb()
	var cz: float = bb.position.z + bb.size.z * 0.5
	var min_z: float = bb.position.z
	var max_z: float = bb.position.z + bb.size.z
	if cz > 3.04 and min_z > 2.85:
		walls_pos.append(mi)
		already[mi.get_instance_id()] = true
	elif cz < -3.04 and max_z < -2.85:
		walls_neg.append(mi)
		already[mi.get_instance_id()] = true


# ==============================================================================
# INTERACTIVE SURVIVAL PROPS: bulkhead cranks, radiators, cold mist, Loco reactor
# controls, strobes, steam jets and Phase 2 hazard rigs
# ==============================================================================

func _surv_mat(col: Color, metal: float = 0.6, rough: float = 0.45) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.metallic = metal
	m.roughness = rough
	return m


func _surv_glow(col: Color, energy: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.emission_enabled = true
	m.emission = col
	m.emission_energy_multiplier = energy
	return m


func _surv_puff(parent: Node3D, size: float, col: Color) -> Dictionary:
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = _steam_tex
	mat.albedo_color = col
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	mat.billboard_keep_scale = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(size, size)
	mi.mesh = q
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.layers = 2
	mi.visible = false
	parent.add_child(mi)
	return {"node": mi, "mat": mat}


func _surv_wheel(radius: float, mat: Material, spokes: int = 4) -> Node3D:
	var w := Node3D.new()
	var rim := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = radius * 0.78
	tm.outer_radius = radius
	tm.rings = 18
	tm.ring_segments = 8
	rim.mesh = tm
	rim.material_override = mat
	rim.rotation.z = PI * 0.5 # torus axis -> X so the wheel faces along the train... rotated below
	rim.rotation = Vector3(0.0, 0.0, PI * 0.5)
	rim.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	w.add_child(rim)
	for k in range(spokes):
		var sp := MeshInstance3D.new()
		var sb := BoxMesh.new()
		sb.size = Vector3(0.035, radius * 1.7, 0.035)
		sp.mesh = sb
		sp.material_override = mat
		sp.rotation.x = float(k) * PI / float(spokes)
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		w.add_child(sp)
	var hub := MeshInstance3D.new()
	var hc := CylinderMesh.new()
	hc.top_radius = radius * 0.22
	hc.bottom_radius = radius * 0.22
	hc.height = 0.09
	hub.mesh = hc
	hub.material_override = mat
	hub.rotation.z = PI * 0.5
	hub.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	w.add_child(hub)
	var grip := MeshInstance3D.new()
	var gc := CylinderMesh.new()
	gc.top_radius = 0.025
	gc.bottom_radius = 0.025
	gc.height = 0.12
	grip.mesh = gc
	grip.material_override = _steel_dark_mat
	grip.rotation.z = PI * 0.5
	grip.position = Vector3(-0.07, radius * 0.86, 0.0)
	w.add_child(grip)
	return w


func _build_survival_props() -> void:
	if _surv_root_built:
		return
	_surv_root_built = true
	var steel := _surv_mat(Color(0.42, 0.45, 0.48), 0.85, 0.35)
	var crank_brass := _surv_glow(Color(0.86, 0.66, 0.30), 0.35)
	crank_brass.metallic = 0.8
	crank_brass.roughness = 0.35
	var iron := _surv_mat(Color(0.16, 0.17, 0.19), 0.7, 0.5)
	for rig in rigs:
		var idx: int = int(rig["index"])
		var interior: Node3D = rig["interior"]
		var cid: String = String(rig["id"])
		# Bulkhead crank wheel + beacon on the forward gangway (junction idx), both decks
		if idx < 9:
			for fl in [0, 1]:
				var base_y: float = GameData.deck_base_y(fl)
				var mount := Node3D.new()
				# On the +Z side wall just before the gangway, facing into the aisle
				mount.position = Vector3(GameData.CAR_LEN - 1.15, base_y + 1.30, GameData.CAR_HALF_W - 0.16)
				interior.add_child(mount)
				_add_rbox(mount, Vector3(0.46, 0.62, 0.08), Vector3(0.0, 0.0, 0.02), iron)
				var axle := MeshInstance3D.new()
				var ac := CylinderMesh.new()
				ac.top_radius = 0.035
				ac.bottom_radius = 0.035
				ac.height = 0.16
				axle.mesh = ac
				axle.material_override = steel
				axle.rotation.x = PI * 0.5
				axle.position = Vector3(0.0, 0.0, -0.08)
				mount.add_child(axle)
				var wheel := _surv_wheel(0.32, crank_brass)
				wheel.rotation.y = PI * 0.5
				wheel.position = Vector3(0.0, 0.0, -0.20)
				wheel.name = "CrankWheel"
				mount.add_child(wheel)
				var beacon_mat := _surv_glow(Color("#3fdc7a"), 0.6)
				var beacon := MeshInstance3D.new()
				var bs := SphereMesh.new()
				bs.radius = 0.075
				bs.height = 0.15
				beacon.mesh = bs
				beacon.material_override = beacon_mat
				beacon.position = Vector3(0.0, 0.46, -0.08)
				beacon.name = "CrankBeacon"
				beacon.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				mount.add_child(beacon)
				var lbl := Label3D.new()
				lbl.text = "BULKHEAD"
				lbl.font_size = 40
				lbl.pixel_size = 0.0022
				lbl.modulate = Color(0.95, 0.85, 0.55)
				lbl.position = Vector3(0.0, -0.40, 0.08)
				lbl.rotation.y = PI
				lbl.position = Vector3(0.0, -0.44, -0.06)
				mount.add_child(lbl)
				_cranks.append({"junction": idx, "floor": fl, "wheel": wheel, "beacon": beacon_mat, "spin": 0.0})

				# Matching crank on the other side of the same gangway (rear end of the next carriage)
				if idx + 1 < rigs.size():
					var m2: Node3D = mount.duplicate() as Node3D
					m2.position = Vector3(1.15, base_y + 1.30, GameData.CAR_HALF_W - 0.16)
					(rigs[idx + 1]["interior"] as Node3D).add_child(m2)
					var w2 := m2.get_node_or_null("CrankWheel") as Node3D
					var bcn := m2.get_node_or_null("CrankBeacon") as MeshInstance3D
					if w2 != null and bcn != null:
						_cranks.append({"junction": idx, "floor": fl, "wheel": w2, "beacon": bcn.material_override as StandardMaterial3D, "spin": 0.0})
		# Wall radiator on the +Z wall, both decks
		for fl in [0, 1]:
			var base_y2: float = GameData.deck_base_y(fl)
			var rad := Node3D.new()
			rad.position = Vector3(6.2, base_y2 + 0.62, GameData.CAR_HALF_W - 0.30)
			interior.add_child(rad)
			var body_mat := _surv_glow(Color(0.85, 0.42, 0.16), 0.9)
			body_mat.metallic = 0.5
			for k in range(7):
				var fin := MeshInstance3D.new()
				var fb := BoxMesh.new()
				fb.size = Vector3(0.10, 0.78, 0.20)
				fin.mesh = fb
				fin.material_override = body_mat
				fin.position = Vector3(-0.54 + float(k) * 0.18, 0.0, 0.0)
				fin.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				rad.add_child(fin)
			_add_rbox(rad, Vector3(1.36, 0.07, 0.22), Vector3(0.0, 0.42, 0.0), iron)
			_add_rbox(rad, Vector3(1.36, 0.07, 0.22), Vector3(0.0, -0.42, 0.0), iron)
			var frost := MeshInstance3D.new()
			var frb := BoxMesh.new()
			frb.size = Vector3(1.40, 0.86, 0.24)
			frost.mesh = frb
			var frost_mat := StandardMaterial3D.new()
			frost_mat.albedo_color = Color(0.72, 0.88, 1.0, 0.0)
			frost_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			frost_mat.roughness = 0.2
			frost.material_override = frost_mat
			frost.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			rad.add_child(frost)
			var steam: Array[Dictionary] = []
			for k in range(4):
				steam.append(_surv_puff(rad, 0.55, Color(1.0, 0.86, 0.66, 0.0)))
			_radiators.append({"car": idx, "floor": fl, "mat": body_mat, "frost": frost_mat, "steam": steam})
		# Interior cold mist puffs (both decks)
		for fl in [0, 1]:
			for k in range(5):
				var pf: Dictionary = _surv_puff(interior, 1.5, Color(0.80, 0.90, 1.0, 0.0))
				_cold_mist.append({"car": idx, "floor": fl, "node": pf["node"], "mat": pf["mat"], "phase": float(k) / 5.0 + float(idx) * 0.13, "x": 2.5 + float(k) * 3.0, "z": -1.4 + float((k * 7 + idx) % 5) * 0.7})
		if cid == "loco":
			_build_loco_reactor_controls(interior, steel, iron)
	for d in _cranks:
		_set_mesh_layers(d["wheel"] as Node3D, 2)


func _build_loco_reactor_controls(interior: Node3D, steel: StandardMaterial3D, iron: StandardMaterial3D) -> void:
	var ly: float = GameData.LOWER_Y
	# Overdrive lever pedestal beside the reactor (interactable stand at local 9.0, 1.05)
	var ped := Node3D.new()
	ped.position = Vector3(9.0, ly, 1.62)
	interior.add_child(ped)
	_add_rbox(ped, Vector3(0.62, 0.92, 0.46), Vector3(0.0, 0.46, 0.0), iron)
	_add_rbox(ped, Vector3(0.70, 0.06, 0.52), Vector3(0.0, 0.94, 0.0), steel)
	_od_lever = Node3D.new()
	_od_lever.position = Vector3(0.0, 0.96, 0.0)
	ped.add_child(_od_lever)
	_od_lever_mat = _surv_glow(Color(0.75, 0.16, 0.10), 0.4)
	var shaft := MeshInstance3D.new()
	var shb := BoxMesh.new()
	shb.size = Vector3(0.07, 0.72, 0.07)
	shaft.mesh = shb
	shaft.material_override = steel
	shaft.position = Vector3(0.0, 0.36, 0.0)
	_od_lever.add_child(shaft)
	var knob := MeshInstance3D.new()
	var ks := SphereMesh.new()
	ks.radius = 0.11
	ks.height = 0.22
	knob.mesh = ks
	knob.material_override = _od_lever_mat
	knob.position = Vector3(0.0, 0.76, 0.0)
	_od_lever.add_child(knob)
	_od_lever.rotation.x = -0.62 # back = OFF
	var lv_lbl := Label3D.new()
	lv_lbl.text = "OVERDRIVE"
	lv_lbl.font_size = 44
	lv_lbl.pixel_size = 0.0022
	lv_lbl.modulate = Color(1.0, 0.62, 0.36)
	lv_lbl.position = Vector3(0.0, 0.62, -0.24)
	lv_lbl.rotation.y = PI
	ped.add_child(lv_lbl)

	# Brass steam vent handwheel (interactable stand at local 12.2, -1.05)
	var vm := Node3D.new()
	vm.position = Vector3(12.2, ly + 1.25, -3.05)
	interior.add_child(vm)
	var pipe := MeshInstance3D.new()
	var pc := CylinderMesh.new()
	pc.top_radius = 0.11
	pc.bottom_radius = 0.11
	pc.height = 2.4
	pipe.mesh = pc
	pipe.material_override = _brass_mat
	pipe.position = Vector3(0.0, 0.0, -0.12)
	vm.add_child(pipe)
	var stem := MeshInstance3D.new()
	var sc := CylinderMesh.new()
	sc.top_radius = 0.04
	sc.bottom_radius = 0.04
	sc.height = 0.34
	stem.mesh = sc
	stem.material_override = _brass_mat
	stem.rotation.x = PI * 0.5
	stem.position = Vector3(0.0, 0.0, 0.05)
	vm.add_child(stem)
	_vent_wheel = _surv_wheel(0.30, _brass_mat, 3)
	# wheel faces -Z wall -> rotate so its axis is Z
	_vent_wheel.rotation.y = PI * 0.5
	_vent_wheel.position = Vector3(0.0, 0.0, 0.24)
	vm.add_child(_vent_wheel)
	var vw_lbl := Label3D.new()
	vw_lbl.text = "STEAM VENT"
	vw_lbl.font_size = 44
	vw_lbl.pixel_size = 0.0022
	vw_lbl.modulate = Color(1.0, 0.84, 0.5)
	vw_lbl.position = Vector3(0.0, 0.56, 0.1)
	vw_lbl.rotation.y = PI
	vm.add_child(vw_lbl)

	# Diegetic core stress gauge on the reactor housing side (+Z)
	var gauge := Node3D.new()
	gauge.position = Vector3(9.0, ly + 2.35, 1.22)
	interior.add_child(gauge)
	_add_rbox(gauge, Vector3(2.1, 0.46, 0.08), Vector3.ZERO, iron)
	for k in range(10):
		var seg := MeshInstance3D.new()
		var sgb := BoxMesh.new()
		sgb.size = Vector3(0.16, 0.26, 0.04)
		seg.mesh = sgb
		var sm := _surv_glow(Color(0.95, 0.70, 0.25), 0.15)
		seg.material_override = sm
		seg.position = Vector3(-0.9 + float(k) * 0.2, -0.02, 0.06)
		seg.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		gauge.add_child(seg)
		_stress_segs.append(seg)
		_stress_seg_mats.append(sm)
	var g_lbl := Label3D.new()
	g_lbl.text = "CORE STRESS"
	g_lbl.font_size = 40
	g_lbl.pixel_size = 0.0022
	g_lbl.modulate = Color(1.0, 0.8, 0.5)
	g_lbl.position = Vector3(0.0, 0.36, 0.06)
	gauge.add_child(g_lbl)

	# Red warning strobes in Loco lower deck
	for sx in [6.4, 11.6]:
		for sz in [-3.1, 3.1]:
			var st := MeshInstance3D.new()
			var stb := BoxMesh.new()
			stb.size = Vector3(0.26, 0.18, 0.12)
			st.mesh = stb
			var stm := _surv_glow(Color("#ff2a1a"), 0.0)
			st.material_override = stm
			st.position = Vector3(sx, ly + 3.05, sz)
			st.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			interior.add_child(st)
			var sl := OmniLight3D.new()
			sl.light_color = Color("#ff3020")
			sl.omni_range = 6.0
			sl.light_energy = 0.0
			sl.light_cull_mask = 2
			sl.position = st.position
			interior.add_child(sl)
			_strobes.append({"mat": stm, "light": sl, "phase": float(_strobes.size()) * 0.5})

	# Escaping steam jets near the reactor + vent cloud
	for k in range(8):
		var jp: Dictionary = _surv_puff(interior, 0.9, Color(0.95, 0.97, 1.0, 0.0))
		_loco_steam.append({"node": jp["node"], "mat": jp["mat"], "phase": float(k) / 8.0, "side": -1.0 if k % 2 == 0 else 1.0, "x": 8.2 + float(k % 4) * 0.55})
	for k in range(10):
		var vp: Dictionary = _surv_puff(interior, 1.6, Color(0.97, 0.98, 1.0, 0.0))
		_vent_cloud.append({"node": vp["node"], "mat": vp["mat"], "phase": float(k) / 10.0, "side": -1.0 if k % 2 == 0 else 1.0})


func _build_hazard_rig(h: Dictionary) -> Node3D:
	var ci: int = int(h["car_idx"])
	var interior: Node3D = rigs[ci]["interior"]
	var root := Node3D.new()
	root.name = "Hazard_%d" % int(h["id"])
	root.position = Vector3(float(h["fx"]), GameData.deck_base_y(int(h["floor"])), float(h["fz"]))
	interior.add_child(root)
	var kind: String = String(h["kind"])
	var iron := _surv_mat(Color(0.18, 0.19, 0.21), 0.7, 0.5)
	var lamp_mat := _surv_glow(Color("#ff4a1e"), 2.0)
	var lamp := MeshInstance3D.new()
	var ls := SphereMesh.new()
	ls.radius = 0.11
	ls.height = 0.22
	lamp.mesh = ls
	lamp.material_override = lamp_mat
	lamp.position = Vector3(0.0, 2.55, 0.0)
	lamp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(lamp)
	var light := OmniLight3D.new()
	light.light_color = Color("#ff5a2a")
	light.omni_range = 5.0
	light.light_energy = 1.6
	light.light_cull_mask = 2
	light.position = Vector3(0.0, 2.2, 0.3)
	root.add_child(light)
	var lbl := Label3D.new()
	lbl.text = "[!] " + String(h["label"]).to_upper()
	lbl.font_size = 52
	lbl.pixel_size = 0.0026
	lbl.modulate = Color(1.0, 0.55, 0.3)
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.position = Vector3(0.0, 2.95, 0.0)
	lbl.outline_size = 10
	root.add_child(lbl)
	var parts: Array[Dictionary] = []
	if kind == "frost_breach" or kind == "frozen_pipe" or kind == "cracked_dome":
		var ice_mat := _surv_glow(Color(0.55, 0.86, 1.0), 1.3)
		ice_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		ice_mat.albedo_color.a = 0.85
		if kind == "frozen_pipe":
			var pipe := MeshInstance3D.new()
			var pc := CylinderMesh.new()
			pc.top_radius = 0.13
			pc.bottom_radius = 0.13
			pc.height = 2.2
			pipe.mesh = pc
			pipe.material_override = ice_mat
			pipe.position = Vector3(0.0, 1.2, -0.7)
			root.add_child(pipe)
		for k in range(6):
			var shard := MeshInstance3D.new()
			var pm := PrismMesh.new()
			pm.size = Vector3(0.22 + 0.05 * float(k % 3), 0.55 + 0.12 * float(k % 2), 0.22)
			shard.mesh = pm
			shard.material_override = ice_mat
			shard.position = Vector3(-0.6 + float(k) * 0.24, 0.35 + 0.25 * float(k % 3), -0.35 + 0.1 * float(k % 2))
			shard.rotation = Vector3(0.2 * float(k), 0.5 * float(k), 0.3 * float(k % 3) - 0.3)
			shard.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			root.add_child(shard)
		for k in range(5):
			var mp: Dictionary = _surv_puff(root, 1.0, Color(0.78, 0.92, 1.0, 0.0))
			parts.append({"node": mp["node"], "mat": mp["mat"], "phase": float(k) / 5.0, "type": "mist"})
	else:
		_add_rbox(root, Vector3(0.8, 1.0, 0.26), Vector3(0.0, 1.35, -0.72), iron)
		var panel := _add_rbox(root, Vector3(0.6, 0.7, 0.04), Vector3(0.0, 1.35, -0.57), _surv_glow(Color(0.9, 0.45, 0.12), 0.6))
		for k in range(9):
			var spark := MeshInstance3D.new()
			var sb := BoxMesh.new()
			sb.size = Vector3(0.035, 0.035, 0.16)
			spark.mesh = sb
			var smat := _surv_glow(Color("#ffb13b") if k % 2 == 0 else Color("#7fe8ff"), 3.0)
			spark.material_override = smat
			spark.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			root.add_child(spark)
			parts.append({"node": spark, "mat": smat, "phase": float(k) / 9.0, "type": "spark"})
		if kind == "steam_rupture" or kind == "condenser_fault":
			for k in range(6):
				var sp: Dictionary = _surv_puff(root, 1.1, Color(0.96, 0.97, 1.0, 0.0))
				parts.append({"node": sp["node"], "mat": sp["mat"], "phase": float(k) / 6.0, "type": "steam"})
	var burst: Array[Dictionary] = []
	for k in range(10):
		var bspark := MeshInstance3D.new()
		var bb := BoxMesh.new()
		bb.size = Vector3(0.04, 0.04, 0.2)
		bspark.mesh = bb
		bspark.material_override = _surv_glow(Color("#fff1b0"), 3.5)
		bspark.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		bspark.visible = false
		root.add_child(bspark)
		burst.append({"node": bspark, "phase": float(k) / 10.0})
	_set_mesh_layers(root, 2)
	root.set_meta("lamp", lamp_mat)
	root.set_meta("light", light)
	_haz_nodes[int(h["id"])] = {"root": root, "parts": parts, "lamp": lamp_mat, "light": light, "burst": burst, "done_t": -1.0}
	return root


func _update_survival_props(gs: GameState, track: TrackSpline, t: float, dt: float, cam_mode: String) -> void:
	_update_medical_props(gs, t, cam_mode != "fulltrain")
	var interior_view: bool = gs.started and cam_mode != "fulltrain"
	# Bulkhead cranks
	for c in _cranks:
		var j: int = int(c["junction"])
		var wheel: Node3D = c["wheel"]
		var holding: bool = gs.hold_kind == "bulkhead" and gs.hold_target == j
		var sealed: bool = gs.is_bulkhead_sealed(j)
		var slam: float = gs.bulkhead_slam_t[j] if j < gs.bulkhead_slam_t.size() else 0.0
		if holding:
			c["spin"] = float(c["spin"]) + dt * 9.0 * (1.0 if not sealed else -1.0)
		elif slam > 0.0:
			c["spin"] = float(c["spin"]) + dt * 5.0
		wheel.rotation.x = float(c["spin"]) + (PI * 0.5 if sealed else 0.0)
		var bm: StandardMaterial3D = c["beacon"]
		if sealed:
			bm.emission = Color("#ff2e22")
			bm.albedo_color = Color("#ff2e22")
			bm.emission_energy_multiplier = 2.0 + 1.4 * (0.5 + 0.5 * sin(t * 5.0))
		else:
			bm.emission = Color("#3fdc7a")
			bm.albedo_color = Color("#3fdc7a")
			bm.emission_energy_multiplier = 0.6 + (1.2 * gs.hold_progress if holding else 0.0)

	# Radiators
	for r in _radiators:
		var ci: int = int(r["car"])
		var temp: float = gs.get_carriage_temp(ci)
		var warm: bool = temp >= 6.0
		var fx: float = gs.radiator_fx_t[ci] if ci < gs.radiator_fx_t.size() else 0.0
		var mat: StandardMaterial3D = r["mat"]
		if warm or fx > 0.0:
			mat.albedo_color = Color(0.85, 0.40, 0.14)
			mat.emission = Color(1.0, 0.46, 0.14)
			mat.emission_energy_multiplier = 0.9 + 0.25 * sin(t * 2.2 + float(ci)) + (1.6 * fx / 4.0)
		else:
			var icy: float = clampf((6.0 - temp) / 14.0, 0.0, 1.0)
			mat.albedo_color = Color(0.42, 0.60, 0.82)
			mat.emission = Color(0.45, 0.70, 1.0)
			mat.emission_energy_multiplier = 0.25 + 0.35 * icy
		var fm: StandardMaterial3D = r["frost"]
		fm.albedo_color.a = 0.0 if (warm or fx > 0.0) else clampf((6.0 - temp) / 12.0, 0.15, 0.7)
		var steam: Array = r["steam"]
		for k in range(steam.size()):
			var sp: Dictionary = steam[k]
			var node: MeshInstance3D = sp["node"]
			node.visible = fx > 0.0 and interior_view
			if node.visible:
				var ph: float = fposmod(t * 0.8 + float(k) * 0.25, 1.0)
				node.position = Vector3(-0.45 + float(k) * 0.3, 0.45 + ph * 1.1, -0.2 - ph * 0.3)
				node.scale = Vector3.ONE * (0.6 + ph * 1.2)
				(sp["mat"] as StandardMaterial3D).albedo_color.a = 0.55 * sin(ph * PI) * clampf(fx / 1.5, 0.0, 1.0)

	# Interior cold mist
	for m in _cold_mist:
		var ci2: int = int(m["car"])
		var temp2: float = gs.get_carriage_temp(ci2)
		var node2: MeshInstance3D = m["node"]
		var cold: float = clampf((5.0 - temp2) / 12.0, 0.0, 1.0)
		node2.visible = cold > 0.01 and interior_view
		if node2.visible:
			var ph2: float = fposmod(t * 0.12 + float(m["phase"]), 1.0)
			node2.position = Vector3(float(m["x"]) + sin(t * 0.4 + float(m["phase"]) * 6.0) * 0.6, GameData.deck_base_y(int(m["floor"])) + 0.25 + ph2 * 0.9, float(m["z"]))
			node2.scale = Vector3(1.4, 0.7, 1.0) * (0.8 + ph2 * 0.6)
			(m["mat"] as StandardMaterial3D).albedo_color.a = 0.34 * cold * sin(ph2 * PI)

	# Loco reactor controls
	if _od_lever != null:
		var want_rot: float = 0.62 if gs.overdrive_on else -0.62
		_od_lever.rotation.x = lerpf(_od_lever.rotation.x, want_rot, minf(1.0, dt * 8.0))
		_od_lever_mat.emission = Color("#ff5a2a") if gs.overdrive_on else Color("#7a1a10")
		_od_lever_mat.emission_energy_multiplier = (2.2 + 0.6 * sin(t * 6.0)) if gs.overdrive_on else 0.35
	if _vent_wheel != null:
		if gs.hold_kind == "vent":
			_vent_wheel_spin += dt * 8.0
		elif gs.vent_burst_t > 0.0:
			_vent_wheel_spin += dt * 3.0
		_vent_wheel.rotation.x = _vent_wheel_spin
	var stress: float = clampf(gs.core_stress, 0.0, 100.0)
	for k in range(_stress_segs.size()):
		var lit: bool = stress > float(k) * 10.0 + 2.0
		var sm: StandardMaterial3D = _stress_seg_mats[k]
		var col: Color = Color(0.98, 0.72, 0.22) if k < 5 else (Color(1.0, 0.48, 0.12) if k < 8 else Color(1.0, 0.14, 0.08))
		sm.emission = col
		sm.albedo_color = col if lit else col * 0.25
		var pulse: float = (0.6 + 0.4 * sin(t * 8.0)) if (k >= 8 and stress > 80.0) else 1.0
		sm.emission_energy_multiplier = (2.4 * pulse) if lit else 0.08
	# Reactor core glow: overdrive -> blinding white-orange
	if _interiors != null and _interiors._reactor_core_mat != null:
		var cm: StandardMaterial3D = _interiors._reactor_core_mat
		if gs.overdrive_on:
			cm.emission = Color(1.0, 0.80, 0.52).lerp(Color(1.0, 0.35, 0.2), clampf(stress / 100.0, 0.0, 1.0))
			cm.albedo_color = Color(1.0, 0.92, 0.78)
			cm.emission_energy_multiplier = 3.4 + 0.5 * sin(t * 9.0) + stress * 0.012
		else:
			cm.emission = Color(1.0, 0.65, 0.22)
			cm.albedo_color = Color(1.0, 0.78, 0.36)
	var warn: bool = gs.started and stress > 75.0 and not gs.sandbox
	for s in _strobes:
		var on: float = (0.5 + 0.5 * sin(t * 9.0 + float(s["phase"]) * PI)) if warn else 0.0
		(s["mat"] as StandardMaterial3D).emission_energy_multiplier = 3.5 * on * on
		(s["light"] as OmniLight3D).light_energy = (2.6 * on * on) if interior_view else 0.0
	for j2 in _loco_steam:
		var n3: MeshInstance3D = j2["node"]
		n3.visible = warn and interior_view
		if n3.visible:
			var ph3: float = fposmod(t * 0.9 + float(j2["phase"]), 1.0)
			n3.position = Vector3(float(j2["x"]), GameData.LOWER_Y + 0.9 + ph3 * 2.0, float(j2["side"]) * (0.9 + ph3 * 0.8))
			n3.scale = Vector3.ONE * (0.5 + ph3 * 1.3)
			(j2["mat"] as StandardMaterial3D).albedo_color.a = 0.6 * sin(ph3 * PI) * clampf((stress - 75.0) / 15.0, 0.2, 1.0)
	for v in _vent_cloud:
		var n4: MeshInstance3D = v["node"]
		n4.visible = gs.vent_burst_t > 0.0 and interior_view
		if n4.visible:
			var ph4: float = fposmod(t * 0.55 + float(v["phase"]), 1.0)
			n4.position = Vector3(12.2 - ph4 * 2.4 + float(v["phase"]) * 1.2, GameData.LOWER_Y + 0.5 + ph4 * 1.6, -2.4 + float(v["side"]) * ph4 * 1.6 + ph4 * 1.2)
			n4.scale = Vector3.ONE * (0.6 + ph4 * 1.8)
			(v["mat"] as StandardMaterial3D).albedo_color.a = 0.72 * sin(ph4 * PI) * clampf(gs.vent_burst_t / 1.2, 0.0, 1.0)

	# Hazards
	var live: Dictionary = {}
	for h in gs.active_hazards:
		var hid: int = int(h["id"])
		live[hid] = true
		if not _haz_nodes.has(hid):
			_build_hazard_rig(h)
		var hn: Dictionary = _haz_nodes[hid]
		var root: Node3D = hn["root"]
		root.visible = interior_view or cam_mode == "cutaway"
		var repairing: bool = gs.repair_active and gs.repair_hazard_id == hid
		var flash: bool = repairing and gs.repair_flash_t > 0.0
		(hn["lamp"] as StandardMaterial3D).emission_energy_multiplier = 1.2 + 2.2 * (0.5 + 0.5 * sin(t * 7.0))
		(hn["light"] as OmniLight3D).light_energy = 1.0 + 1.4 * (0.5 + 0.5 * sin(t * 7.0))
		for p in hn["parts"]:
			var pn: MeshInstance3D = p["node"]
			var typ: String = String(p["type"])
			var ph5: float = fposmod(t * (2.4 if typ == "spark" else 0.7) + float(p["phase"]), 1.0)
			if typ == "spark":
				var ang: float = float(p["phase"]) * TAU + ph5 * 2.0
				pn.position = Vector3(cos(ang) * ph5 * 0.7, 1.35 + sin(ang) * ph5 * 0.6 - ph5 * ph5 * 0.5, -0.5 + ph5 * 0.5)
				pn.rotation = Vector3(ang, ph5 * 4.0, 0.0)
				pn.visible = ph5 < 0.85
			else:
				pn.visible = true
				pn.position = Vector3(sin(float(p["phase"]) * 9.0) * 0.4, 0.6 + ph5 * 1.8, -0.4 + ph5 * 0.3)
				pn.scale = Vector3.ONE * (0.5 + ph5 * 1.2)
				(p["mat"] as StandardMaterial3D).albedo_color.a = (0.55 if typ == "steam" else 0.38) * sin(ph5 * PI)
		for b in hn["burst"]:
			var bn: MeshInstance3D = b["node"]
			bn.visible = flash and gs.repair_flash_ok
			if bn.visible:
				var bp: float = 1.0 - gs.repair_flash_t / 0.45
				var ba: float = float(b["phase"]) * TAU
				bn.position = Vector3(cos(ba) * bp * 1.1, 1.3 + sin(ba) * bp * 0.9, -0.4 + bp * 0.6)
	for hid2 in _haz_nodes.keys():
		if not live.has(hid2):
			var hn2: Dictionary = _haz_nodes[hid2]
			(hn2["root"] as Node3D).queue_free()
			_haz_nodes.erase(hid2)


# --- Medical Sickness & Triage props: Agri herb harvest table, Medical triage board + supply locker ---
var _herb_crate_node: Node3D
var _herb_crate_glow: StandardMaterial3D
var _triage_segs: Array[StandardMaterial3D] = []
var _triage_lbl: Label3D
var _triage_policy_lbl: Label3D
var _ward_beacon: StandardMaterial3D
var _ward_light: OmniLight3D
var _locker_mat: StandardMaterial3D
var _locker_lbl: Label3D
var _locker_light: OmniLight3D
var _med_props_built: bool = false
const TRIAGE_SEG_COUNT: int = 12


func _med_crate_mesh(parent: Node3D, glow: StandardMaterial3D) -> void:
	# Emerald-and-white medical herb crate with a white cross on the front
	var body := _surv_mat(Color(0.10, 0.52, 0.30), 0.15, 0.55)
	var white := _surv_mat(Color(0.54, 0.58, 0.56), 0.05, 0.58)
	_add_rbox(parent, Vector3(0.78, 0.46, 0.54), Vector3(0.0, 0.23, 0.0), body)
	_add_rbox(parent, Vector3(0.84, 0.07, 0.60), Vector3(0.0, 0.47, 0.0), white)
	for sx in [-0.30, 0.30]:
		_add_rbox(parent, Vector3(0.06, 0.46, 0.56), Vector3(sx, 0.23, 0.0), white)
	# White cross on both long faces
	for sz in [-0.275, 0.275]:
		_add_rbox(parent, Vector3(0.24, 0.07, 0.02), Vector3(0.0, 0.24, sz), glow)
		_add_rbox(parent, Vector3(0.07, 0.24, 0.02), Vector3(0.0, 0.24, sz), glow)
	# Herb sprigs poking out of the top
	var leaf := _surv_glow(Color(0.35, 0.95, 0.45), 0.9)
	for k in range(4):
		var lf := MeshInstance3D.new()
		var lb := BoxMesh.new()
		lb.size = Vector3(0.06, 0.22, 0.03)
		lf.mesh = lb
		lf.material_override = leaf
		lf.position = Vector3(-0.18 + float(k) * 0.12, 0.58, 0.04 * float(k % 2))
		lf.rotation.z = -0.3 + float(k) * 0.2
		lf.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(lf)


func _build_medical_props() -> void:
	if _med_props_built:
		return
	_med_props_built = true
	var iron := _surv_mat(Color(0.16, 0.17, 0.19), 0.7, 0.5)
	var steel := _surv_mat(Color(0.55, 0.58, 0.60), 0.8, 0.35)
	var wood := _surv_mat(Color(0.42, 0.30, 0.18), 0.05, 0.7)
	var ly: float = GameData.LOWER_Y

	# 07 · AGRI harvest table (lower deck, -Z side) holding the glowing herb crate
	for rig in rigs:
		var cid: String = String(rig["id"])
		var interior: Node3D = rig["interior"]
		if cid == "agri":
			var table := Node3D.new()
			table.name = "HerbHarvestTable"
			table.position = Vector3(GameState.HERB_TABLE_LX, ly, GameState.HERB_TABLE_LZ - 0.25)
			interior.add_child(table)
			_add_rbox(table, Vector3(1.70, 0.08, 0.86), Vector3(0.0, 0.86, 0.0), wood)
			for lx in [-0.75, 0.75]:
				for lz in [-0.34, 0.34]:
					_add_rbox(table, Vector3(0.08, 0.86, 0.08), Vector3(lx, 0.43, lz), iron)
			_add_rbox(table, Vector3(1.50, 0.05, 0.70), Vector3(0.0, 0.30, 0.0), iron)
			# Bundles of dried herbs on the shelf
			var herb := _surv_mat(Color(0.30, 0.55, 0.24), 0.0, 0.8)
			for k in range(3):
				_add_rbox(table, Vector3(0.26, 0.12, 0.18), Vector3(-0.5 + float(k) * 0.5, 0.38, 0.0), herb)
			_herb_crate_glow = _surv_glow(Color(0.55, 1.0, 0.70), 1.6)
			_herb_crate_node = Node3D.new()
			_herb_crate_node.name = "HerbCrateReady"
			_herb_crate_node.position = Vector3(0.0, 0.90, 0.0)
			table.add_child(_herb_crate_node)
			_med_crate_mesh(_herb_crate_node, _herb_crate_glow)
			var tl := Label3D.new()
			tl.text = "HERB HARVEST"
			tl.font_size = 44
			tl.pixel_size = 0.0024
			tl.modulate = Color(0.65, 1.0, 0.75)
			tl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
			tl.position = Vector3(0.0, 1.95, 0.1)
			table.add_child(tl)
			_set_mesh_layers(table, 2)
		elif cid == "medical":
			# 3D Triage Console / Bed Occupancy Board
			var board := Node3D.new()
			board.name = "MedicalTriageBoard"
			board.position = Vector3(GameState.MED_TRIAGE_LX, ly, GameState.MED_TRIAGE_LZ - 0.35)
			interior.add_child(board)
			_add_rbox(board, Vector3(1.55, 0.95, 0.42), Vector3(0.0, 0.475, 0.0), iron)
			_add_rbox(board, Vector3(1.70, 1.25, 0.10), Vector3(0.0, 1.55, 0.10), steel)
			var screen := _surv_mat(Color(0.03, 0.07, 0.06), 0.2, 0.4)
			_add_rbox(board, Vector3(1.56, 1.12, 0.03), Vector3(0.0, 1.55, 0.16), screen)
			# Occupancy bar: 12 segments
			for k in range(TRIAGE_SEG_COUNT):
				var seg := MeshInstance3D.new()
				var sb := BoxMesh.new()
				sb.size = Vector3(0.10, 0.22, 0.03)
				seg.mesh = sb
				var sm := _surv_glow(Color(0.25, 0.9, 0.45), 1.2)
				seg.material_override = sm
				seg.position = Vector3(-0.66 + float(k) * 0.12, 1.50, 0.19)
				seg.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				board.add_child(seg)
				_triage_segs.append(sm)
			_triage_lbl = Label3D.new()
			_triage_lbl.text = "WARD 0/12"
			_triage_lbl.font_size = 52
			_triage_lbl.pixel_size = 0.0024
			_triage_lbl.modulate = Color(0.8, 1.0, 0.85)
			_triage_lbl.position = Vector3(0.0, 1.86, 0.19)
			board.add_child(_triage_lbl)
			_triage_policy_lbl = Label3D.new()
			_triage_policy_lbl.text = "TRIAGE: TREAT ALL"
			_triage_policy_lbl.font_size = 40
			_triage_policy_lbl.pixel_size = 0.0022
			_triage_policy_lbl.modulate = Color(0.95, 0.9, 0.7)
			_triage_policy_lbl.position = Vector3(0.0, 1.20, 0.19)
			board.add_child(_triage_policy_lbl)
			var hdr := Label3D.new()
			hdr.text = "TRIAGE CONSOLE"
			hdr.font_size = 40
			hdr.pixel_size = 0.0022
			hdr.modulate = Color(0.7, 0.95, 1.0)
			hdr.billboard = BaseMaterial3D.BILLBOARD_ENABLED
			hdr.position = Vector3(0.0, 2.75, 0.0)
			board.add_child(hdr)
			# Overhead ward status beacon
			_add_rbox(board, Vector3(0.05, 0.55, 0.05), Vector3(0.0, 2.40, -0.10), iron)
			var bcn := MeshInstance3D.new()
			var bsph := SphereMesh.new()
			bsph.radius = 0.11
			bsph.height = 0.22
			bcn.mesh = bsph
			_ward_beacon = _surv_glow(Color("#3fdc7a"), 1.2)
			bcn.material_override = _ward_beacon
			bcn.position = Vector3(0.0, 2.12, -0.10)
			bcn.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			board.add_child(bcn)
			_ward_light = OmniLight3D.new()
			_ward_light.light_color = Color("#3fdc7a")
			_ward_light.light_energy = 0.6
			_ward_light.omni_range = 3.5
			_ward_light.light_cull_mask = 2
			_ward_light.position = Vector3(0.0, 2.12, 0.2)
			board.add_child(_ward_light)
			_set_mesh_layers(board, 2)

			# 3D Medical Supply Drop-Off Locker
			var locker := Node3D.new()
			locker.name = "MedicalSupplyLocker"
			locker.position = Vector3(GameState.MED_LOCKER_LX, ly, GameState.MED_LOCKER_LZ - 0.30)
			interior.add_child(locker)
			_locker_mat = _surv_glow(Color(0.78, 0.84, 0.82), 0.15)
			_locker_mat.metallic = 0.35
			_add_rbox(locker, Vector3(1.20, 1.85, 0.62), Vector3(0.0, 0.925, 0.0), _locker_mat)
			var seam := _surv_mat(Color(0.25, 0.30, 0.30), 0.6, 0.5)
			_add_rbox(locker, Vector3(0.03, 1.75, 0.02), Vector3(0.0, 0.925, 0.32), seam)
			for hx in [-0.08, 0.08]:
				_add_rbox(locker, Vector3(0.03, 0.22, 0.04), Vector3(hx, 0.95, 0.33), steel)
			var cross_g := _surv_glow(Color(0.20, 0.95, 0.55), 1.4)
			_add_rbox(locker, Vector3(0.36, 0.10, 0.02), Vector3(0.0, 1.50, 0.32), cross_g)
			_add_rbox(locker, Vector3(0.10, 0.36, 0.02), Vector3(0.0, 1.50, 0.32), cross_g)
			_locker_lbl = Label3D.new()
			_locker_lbl.text = "MED SUPPLY"
			_locker_lbl.font_size = 44
			_locker_lbl.pixel_size = 0.0024
			_locker_lbl.modulate = Color(0.8, 1.0, 0.9)
			_locker_lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
			_locker_lbl.position = Vector3(0.0, 2.25, 0.2)
			locker.add_child(_locker_lbl)
			_locker_light = OmniLight3D.new()
			_locker_light.light_color = Color(0.3, 1.0, 0.8)
			_locker_light.light_energy = 0.0
			_locker_light.omni_range = 4.0
			_locker_light.light_cull_mask = 2
			_locker_light.position = Vector3(0.0, 1.6, 0.8)
			locker.add_child(_locker_light)
			_set_mesh_layers(locker, 2)


func _update_medical_props(gs: GameState, t: float, interior_view: bool) -> void:
	if not _med_props_built:
		return
	if _herb_crate_node != null:
		_herb_crate_node.visible = gs.herb_crate_ready
		if _herb_crate_glow != null:
			_herb_crate_glow.emission_energy_multiplier = 1.4 + 0.6 * sin(t * 2.6)
	var beds: int = gs.get_med_beds()
	var patients: int = gs.sick + gs.gravely_ill
	var frac: float = float(patients) / float(maxi(1, beds))
	var overflow: bool = patients > beds
	var pulse_relief: float = clampf(gs.med_ward_pulse_t / 1.6, 0.0, 1.0)
	var lit_n: int = int(ceil(clampf(frac, 0.0, 1.0) * float(TRIAGE_SEG_COUNT)))
	if patients > 0:
		lit_n = maxi(1, lit_n)
	var base_col: Color = Color(0.25, 0.9, 0.45)
	if overflow:
		base_col = Color(1.0, 0.16, 0.10)
	elif frac > 0.66:
		base_col = Color(1.0, 0.66, 0.16)
	for k in range(_triage_segs.size()):
		var sm: StandardMaterial3D = _triage_segs[k]
		var lit: bool = k < lit_n
		var e: float = 1.4
		if overflow:
			e = 1.2 + 2.0 * (0.5 + 0.5 * sin(t * 7.0))
		if pulse_relief > 0.0:
			e += 2.0 * pulse_relief
		sm.albedo_color = base_col if lit else Color(0.10, 0.14, 0.12)
		sm.emission = Color(0.45, 1.0, 0.75) if pulse_relief > 0.3 else base_col
		sm.emission_energy_multiplier = e if lit else 0.05
	if _triage_lbl != null:
		var txt: String = "WARD %d/%d" % [patients, beds]
		if gs.gravely_ill > 0:
			txt += "  GRAVE %d" % gs.gravely_ill
		if overflow:
			txt = "WARD FULL! %d/%d" % [patients, beds]
		_triage_lbl.text = txt
		_triage_lbl.modulate = Color(1.0, 0.4, 0.35) if overflow else (Color(1.0, 0.8, 0.4) if frac > 0.66 else Color(0.8, 1.0, 0.85))
	if _triage_policy_lbl != null:
		_triage_policy_lbl.text = "TRIAGE: %s" % gs.triage_label().to_upper()
	if _ward_beacon != null:
		var bc: Color = Color(1.0, 0.16, 0.10) if overflow else (Color(1.0, 0.66, 0.16) if frac > 0.66 else Color("#3fdc7a"))
		if pulse_relief > 0.0:
			bc = bc.lerp(Color(0.5, 1.0, 0.85), pulse_relief)
		_ward_beacon.albedo_color = bc
		_ward_beacon.emission = bc
		_ward_beacon.emission_energy_multiplier = (1.0 + 2.2 * (0.5 + 0.5 * sin(t * 7.0))) if overflow else (1.2 + 2.5 * pulse_relief)
		if _ward_light != null:
			_ward_light.light_color = bc
			_ward_light.light_energy = ((1.4 if overflow else 0.6) + 2.0 * pulse_relief) if interior_view else 0.0
	if _locker_mat != null:
		var carrying: bool = gs.carrying_crate == "herb_crate"
		if carrying:
			var pc: Color = Color(0.25, 1.0, 0.75).lerp(Color(0.35, 0.85, 1.0), 0.5 + 0.5 * sin(t * 4.0))
			_locker_mat.emission = pc
			_locker_mat.emission_energy_multiplier = 0.6 + 1.1 * (0.5 + 0.5 * sin(t * 5.0)) + 1.5 * pulse_relief
			if _locker_lbl != null:
				_locker_lbl.text = "DELIVER HERB CRATE"
				_locker_lbl.modulate = Color(0.5, 1.0, 0.85)
		else:
			_locker_mat.emission = Color(0.78, 0.84, 0.82)
			_locker_mat.emission_energy_multiplier = 0.15 + 1.8 * pulse_relief
			if _locker_lbl != null:
				_locker_lbl.text = "MED SUPPLY"
				_locker_lbl.modulate = Color(0.8, 1.0, 0.9)
		if _locker_light != null:
			_locker_light.light_energy = ((1.2 + 0.8 * sin(t * 5.0)) if carrying else 1.6 * pulse_relief) if interior_view else 0.0
