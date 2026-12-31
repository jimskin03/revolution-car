class_name CarriageInteriors
extends RefCounted

# Modular CC0-1.0 + bespoke hero interior designer for all 10 two-deck carriages
# of The Last Meridian. Prioritizes the Locomotive panoramic front glass windshield
# and live Bridge Dashboard HUD, while keeping central aisles (z in [-0.95, 0.95]),
# gangway doors (x < 1.55, x > 16.45), and ladder bays completely unobstructed.
# Delegates aft carriage furnishings (cars 0-4) to res://scripts/carriage_props_aft.gd
# and forward carriage furnishings (cars 5-9, incl. loco interior) to
# res://scripts/carriage_props_fwd.gd dynamically without hardcoded class_name deps.

const AFT_PROPS_PATH: String = "res://scripts/carriage_props_aft.gd"
const FWD_PROPS_PATH: String = "res://scripts/carriage_props_fwd.gd"
const BESPOKE_PATH_FMT: String = "res://models/interiors/bespoke/%s.glb"

var _scene_cache: Dictionary = {}
var _bespoke_cache: Dictionary = {}
var _shadow_tex: ImageTexture
var _shadow_mat: StandardMaterial3D
var _mats: Dictionary = {}

var _aft_mod: RefCounted = null
var _fwd_mod: RefCounted = null

var _mat_steel_dark: StandardMaterial3D
var _mat_steel_mid: StandardMaterial3D
var _mat_brass: StandardMaterial3D
var _mat_copper: StandardMaterial3D
var _mat_wood_dark: StandardMaterial3D
var _mat_wood_floor: StandardMaterial3D
var _mat_deck_grate: StandardMaterial3D
var _mat_clinical_runner: StandardMaterial3D
var _mat_velvet: StandardMaterial3D
var _wood_tex: Dictionary = {}
var _grate_tex: Dictionary = {}
var _steel_tex: Dictionary = {}
var _mat_glass_clear: StandardMaterial3D
var _mat_cyan_glow: StandardMaterial3D
var _mat_green_glow: StandardMaterial3D
var _mat_amber_glow: StandardMaterial3D
var _mat_orange_glow: StandardMaterial3D
var _mat_grow_light: StandardMaterial3D
var _mat_red_glow: StandardMaterial3D

# Animated hero handles
var _reactor_ring_a: MeshInstance3D
var _reactor_ring_b: MeshInstance3D
var _reactor_core_mat: StandardMaterial3D
var _eng_flywheel: Node3D
var _throttle_pivot: Node3D
var _foghorn_pull: MeshInstance3D
var _hud_acc: float = 0.0
var _hud_hdr_lbl: Label3D
var _hud_spd_lbl: Label3D
var _hud_dist_lbl: Label3D
var _hud_loc_lbl: Label3D
var _hud_wx_lbl: Label3D
var _hud_core_lbl: Label3D


func _init(steel_dark: StandardMaterial3D, brass: StandardMaterial3D, interior_glass: StandardMaterial3D) -> void:
	_mat_steel_dark = steel_dark
	_mat_brass = brass
	_mat_glass_clear = interior_glass

	_wood_tex = MeridianProceduralTextures.get_wood_planks_textures()
	_grate_tex = MeridianProceduralTextures.get_deck_grate_textures()
	if ResourceLoader.exists("res://textures/pbr/steel_albedo.jpg") and ResourceLoader.exists("res://textures/pbr/steel_normal.jpg") and ResourceLoader.exists("res://textures/pbr/steel_rough.jpg"):
		_steel_tex = {
			"albedo": load("res://textures/pbr/steel_albedo.jpg"),
			"normal": load("res://textures/pbr/steel_normal.jpg"),
			"rough": load("res://textures/pbr/steel_rough.jpg"),
		}
	else:
		_steel_tex = MeridianProceduralTextures.get_brushed_steel_textures()

	_mat_steel_mid = _mk_mat(Color(0.46, 0.52, 0.60), 0.36, 0.52)
	_mat_steel_mid.albedo_texture = _steel_tex["albedo"]
	_mat_steel_mid.roughness_texture = _steel_tex["rough"]
	if _steel_tex.has("normal") and _steel_tex["normal"] != null:
		_mat_steel_mid.normal_enabled = true
		_mat_steel_mid.normal_texture = _steel_tex["normal"]
		_mat_steel_mid.normal_scale = 0.42
	_mat_steel_mid.uv1_triplanar = true
	_mat_steel_mid.uv1_scale = Vector3(0.65, 0.65, 0.65)
	_mat_steel_mid.uv1_triplanar_sharpness = 4.0

	_mat_copper = _mk_mat(Color8(168, 92, 48), 0.84, 0.34)

	_mat_wood_dark = _mk_mat(Color(0.46, 0.34, 0.25), 0.06, 0.62)
	_mat_wood_dark.albedo_texture = _wood_tex["albedo"]
	_mat_wood_dark.roughness_texture = _wood_tex["rough"]
	if _wood_tex.has("normal") and _wood_tex["normal"] != null:
		_mat_wood_dark.normal_enabled = true
		_mat_wood_dark.normal_texture = _wood_tex["normal"]
		_mat_wood_dark.normal_scale = 0.42
	_mat_wood_dark.uv1_triplanar = true
	_mat_wood_dark.uv1_scale = Vector3(0.65, 0.65, 0.65)
	_mat_wood_dark.uv1_triplanar_sharpness = 4.0

	_mat_wood_floor = _mk_mat(Color(0.58, 0.46, 0.36), 0.05, 0.54)
	_mat_wood_floor.albedo_texture = _wood_tex["albedo"]
	_mat_wood_floor.roughness_texture = _wood_tex["rough"]
	if _wood_tex.has("normal") and _wood_tex["normal"] != null:
		_mat_wood_floor.normal_enabled = true
		_mat_wood_floor.normal_texture = _wood_tex["normal"]
		_mat_wood_floor.normal_scale = 0.42
	_mat_wood_floor.uv1_triplanar = true
	_mat_wood_floor.uv1_scale = Vector3(0.65, 0.65, 0.65)
	_mat_wood_floor.uv1_triplanar_sharpness = 4.0

	_mat_deck_grate = _mk_mat(Color(0.56, 0.62, 0.70), 0.34, 0.52)
	_mat_deck_grate.albedo_texture = _grate_tex["albedo"]
	_mat_deck_grate.roughness_texture = _grate_tex["rough"]
	if _grate_tex.has("normal") and _grate_tex["normal"] != null:
		_mat_deck_grate.normal_enabled = true
		_mat_deck_grate.normal_texture = _grate_tex["normal"]
		_mat_deck_grate.normal_scale = 0.42
	_mat_deck_grate.uv1_triplanar = true
	_mat_deck_grate.uv1_scale = Vector3(0.65, 0.65, 0.65)
	_mat_deck_grate.uv1_triplanar_sharpness = 4.0

	_mat_clinical_runner = _mk_mat(Color8(46, 62, 66), 0.22, 0.54)
	_mat_clinical_runner.roughness_texture = _grate_tex["rough"]
	if _grate_tex.has("normal") and _grate_tex["normal"] != null:
		_mat_clinical_runner.normal_enabled = true
		_mat_clinical_runner.normal_texture = _grate_tex["normal"]
		_mat_clinical_runner.normal_scale = 0.42
	_mat_clinical_runner.uv1_triplanar = true
	_mat_clinical_runner.uv1_scale = Vector3(0.65, 0.65, 0.65)
	_mat_clinical_runner.uv1_triplanar_sharpness = 4.0

	_mat_velvet = _mk_mat(Color8(98, 24, 30), 0.04, 0.86)

	_mat_cyan_glow = _mk_emissive(Color8(82, 210, 240), 1.05)
	_mat_green_glow = _mk_emissive(Color8(92, 224, 146), 1.0)
	_mat_amber_glow = _mk_emissive(Color8(255, 192, 92), 1.10)
	_mat_orange_glow = _mk_emissive(Color8(255, 108, 36), 1.40)
	_mat_grow_light = _mk_emissive(Color8(186, 238, 178), 1.0)
	_mat_red_glow = _mk_emissive(Color8(230, 74, 56), 1.15)

	_mats = {
		"steel_dark": _mat_steel_dark,
		"steel_mid": _mat_steel_mid,
		"brass": _mat_brass,
		"copper": _mat_copper,
		"wood_dark": _mat_wood_dark,
		"wood_floor": _mat_wood_floor,
		"deck_grate": _mat_deck_grate,
		"clinical_runner": _mat_clinical_runner,
		"velvet": _mat_velvet,
		"glass_clear": _mat_glass_clear,
		"cyan_glow": _mat_cyan_glow,
		"green_glow": _mat_green_glow,
		"amber_glow": _mat_amber_glow,
		"orange_glow": _mat_orange_glow,
		"grow_light": _mat_grow_light,
		"red_glow": _mat_red_glow,
	}

	_init_contact_shadow_mat()
	_ensure_prop_modules()


func _init_contact_shadow_mat() -> void:
	var sz: int = 64
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var half: float = float(sz) * 0.5
	for y in range(sz):
		for x in range(sz):
			var dx: float = (float(x) + 0.5 - half) / half
			var dy: float = (float(y) + 0.5 - half) / half
			var d: float = sqrt(dx * dx + dy * dy)
			var a: float = 0.0
			if d < 1.0:
				a = pow(1.0 - d, 1.85) * 0.40
			img.set_pixel(x, y, Color(0.02, 0.03, 0.05, a))
	_shadow_tex = ImageTexture.create_from_image(img)
	_shadow_mat = StandardMaterial3D.new()
	_shadow_mat.albedo_texture = _shadow_tex
	_shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_shadow_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_shadow_mat.cull_mode = BaseMaterial3D.CULL_DISABLED


func _ensure_prop_modules() -> void:
	if _aft_mod == null and ResourceLoader.exists(AFT_PROPS_PATH):
		var aft_s: Script = load(AFT_PROPS_PATH) as Script
		if aft_s != null and aft_s.can_instantiate():
			_aft_mod = aft_s.new()
	if _fwd_mod == null and ResourceLoader.exists(FWD_PROPS_PATH):
		var fwd_s: Script = load(FWD_PROPS_PATH) as Script
		if fwd_s != null and fwd_s.can_instantiate():
			_fwd_mod = fwd_s.new()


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
	m.roughness = 0.25
	return m


# ==============================================================================
# PUBLIC SHARED BUILDER API (used by carriage_props_aft.gd & carriage_props_fwd.gd)
# ==============================================================================
func get_mat(mat_name: String) -> Material:
	if _mats.has(mat_name):
		return _mats[mat_name]
	return _mat_steel_mid


func add_contact_shadow(parent: Node3D, pos: Vector3, rx: float, rz: float) -> MeshInstance3D:
	if _shadow_mat == null:
		_init_contact_shadow_mat()
	var mi := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(maxf(rx * 2.0, 0.24), maxf(rz * 2.0, 0.24))
	mi.mesh = qm
	mi.material_override = _shadow_mat
	mi.position = Vector3(pos.x, pos.y + 0.016, pos.z)
	mi.rotation = Vector3(-PI * 0.5, 0.0, 0.0)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.name = "ContactShadow"
	parent.add_child(mi)
	return mi


func place_cc0(parent: Node3D, prop_id: String, pos: Vector3, target_h: float, rot_y: float = 0.0, tint: Color = Color.WHITE, strength: float = 0.0) -> Node3D:
	var ps: PackedScene = _load_cc0(prop_id)
	if ps == null:
		return null
	var inst: Node = ps.instantiate()
	var n: Node3D = inst as Node3D if inst is Node3D else Node3D.new()
	if not (inst is Node3D):
		n.add_child(inst)
	var holder := Node3D.new()
	holder.name = prop_id
	var bb: AABB = _local_aabb(n)
	var s: float = target_h / maxf(bb.size.y, 0.04)
	var ctr: Vector3 = bb.get_center()
	n.scale = Vector3.ONE * s
	n.position = Vector3(-ctr.x * s, -bb.position.y * s, -ctr.z * s)
	_tint_meshes(n, tint, strength)
	holder.position = pos
	holder.rotation.y = rot_y
	holder.add_child(n)
	parent.add_child(holder)
	if _is_deck_floor(pos.y) and target_h >= 0.30 and prop_id != "int_rug_rect":
		var sx: float = clampf(bb.size.x * s * 0.58, 0.20, 1.85)
		var sz: float = clampf(bb.size.z * s * 0.58, 0.20, 1.85)
		var sh: MeshInstance3D = add_contact_shadow(holder, Vector3.ZERO, sx, sz)
		sh.position = Vector3(0.0, 0.016, 0.0)
	return holder


func place_bespoke(parent: Node3D, prop_id: String, pos: Vector3, target_h: float, rot_y: float = 0.0) -> Node3D:
	var ps: PackedScene = _load_bespoke(prop_id)
	var holder := Node3D.new()
	holder.name = prop_id
	holder.position = pos
	holder.rotation.y = rot_y
	if ps != null:
		var inst: Node = ps.instantiate()
		var n: Node3D = inst as Node3D if inst is Node3D else Node3D.new()
		if not (inst is Node3D):
			n.add_child(inst)
		var bb: AABB = _local_aabb(n)
		var s: float = target_h / maxf(bb.size.y, 0.04)
		var ctr: Vector3 = bb.get_center()
		n.scale = Vector3.ONE * s
		n.position = Vector3(-ctr.x * s, -bb.position.y * s, -ctr.z * s)
		_prepare_bespoke_meshes(n)
		holder.add_child(n)
		parent.add_child(holder)
		if _is_deck_floor(pos.y) and target_h >= 0.28:
			var sx: float = clampf(bb.size.x * s * 0.62, 0.24, 1.65)
			var sz: float = clampf(bb.size.z * s * 0.62, 0.24, 1.65)
			var sh: MeshInstance3D = add_contact_shadow(holder, Vector3.ZERO, sx, sz)
			sh.position = Vector3(0.0, 0.016, 0.0)
	else:
		_build_bespoke_placeholder(holder, prop_id, target_h)
		parent.add_child(holder)
		if _is_deck_floor(pos.y) and target_h >= 0.28:
			var r_p: float = clampf(target_h * 0.34, 0.24, 0.72)
			var sh2: MeshInstance3D = add_contact_shadow(holder, Vector3.ZERO, r_p, r_p)
			sh2.position = Vector3(0.0, 0.016, 0.0)
	return holder


func add_box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material, rot: Vector3 = Vector3.ZERO) -> MeshInstance3D:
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


func add_cyl(parent: Node3D, r_top: float, r_bot: float, h: float, pos: Vector3, mat: Material, rot: Vector3 = Vector3.ZERO, segs: int = 12) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = r_top
	cm.bottom_radius = r_bot
	cm.height = h
	cm.radial_segments = segs
	mi.mesh = cm
	mi.material_override = mat
	mi.position = pos
	mi.rotation = rot
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func add_label3d(parent: Node3D, txt: String, pos: Vector3, fsize: int, col: Color, width: float = 0.0) -> Label3D:
	var l := Label3D.new()
	l.text = txt
	l.font_size = fsize
	l.pixel_size = 0.0022
	l.modulate = col
	l.outline_size = 0
	l.position = pos
	l.rotation = Vector3(0.0, -PI * 0.5, 0.0) # strictly straight, faces -X toward driver
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.shaded = false
	l.no_depth_test = false
	l.double_sided = true
	if width > 0.0:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.width = width
	parent.add_child(l)
	return l


func is_ladder_clear(x: float, z: float, car_idx: int) -> bool:
	if z >= -1.65:
		return true
	return absf(x - GameData.ladder_local_x(car_idx)) > 1.35


func trigger_prop_fx(prop_id: String, gs) -> void:
	_ensure_prop_modules()
	if _aft_mod != null and _aft_mod.has_method("trigger_prop_fx"):
		_aft_mod.trigger_prop_fx(prop_id, gs)
	if _fwd_mod != null and _fwd_mod.has_method("trigger_prop_fx"):
		_fwd_mod.trigger_prop_fx(prop_id, gs)


func _is_deck_floor(y: float) -> bool:
	return absf(y - GameData.LOWER_Y) < 0.08 or absf(y - GameData.UPPER_Y) < 0.08


func _load_cc0(prop_id: String) -> PackedScene:
	if _scene_cache.has(prop_id):
		return _scene_cache[prop_id]
	var path: String = "res://models/interiors/cc0/%s.glb" % prop_id
	if not ResourceLoader.exists(path):
		return null
	var ps: PackedScene = load(path) as PackedScene
	_scene_cache[prop_id] = ps
	return ps


func _load_bespoke(prop_id: String) -> PackedScene:
	if _bespoke_cache.has(prop_id):
		return _bespoke_cache[prop_id]
	var path: String = BESPOKE_PATH_FMT % prop_id
	if not ResourceLoader.exists(path):
		return null
	var ps: PackedScene = load(path) as PackedScene
	_bespoke_cache[prop_id] = ps
	return ps


func _local_aabb(node: Node3D) -> AABB:
	var has_b: bool = false
	var acc := AABB()
	var stack: Array = [[node, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var n: Node = item[0]
		var xf: Transform3D = item[1]
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			var wb: AABB = xf * mi.get_aabb()
			acc = wb if not has_b else acc.merge(wb)
			has_b = true
		for ch in n.get_children():
			if ch is Node3D:
				stack.append([ch, xf * (ch as Node3D).transform])
	return acc if has_b else AABB(Vector3(-0.2, 0.0, -0.2), Vector3(0.4, 0.5, 0.4))


func _prepare_bespoke_meshes(root: Node) -> void:
	if root is MeshInstance3D:
		var mi := root as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for ch in root.get_children():
		_prepare_bespoke_meshes(ch)


func _build_bespoke_placeholder(holder: Node3D, prop_id: String, target_h: float) -> void:
	var h: float = maxf(target_h, 0.25)
	var base_w: float = clampf(h * 0.48, 0.26, 0.90)
	var accent: Material = _mat_amber_glow
	if "water" in prop_id or "manifold" in prop_id or "holo" in prop_id:
		accent = _mat_cyan_glow
	elif "seed" in prop_id or "pharmacy" in prop_id or "vitals" in prop_id:
		accent = _mat_green_glow
	elif "brazier" in prop_id or "crucible" in prop_id or "cauldron" in prop_id:
		accent = _mat_orange_glow
	add_box(holder, Vector3(base_w, h * 0.14, base_w), Vector3(0.0, h * 0.07, 0.0), _mat_steel_dark)
	add_cyl(holder, base_w * 0.32, base_w * 0.38, h * 0.72, Vector3(0.0, h * 0.50, 0.0), _mat_brass, Vector3.ZERO, 10)
	add_cyl(holder, base_w * 0.26, base_w * 0.26, h * 0.14, Vector3(0.0, h * 0.93, 0.0), accent, Vector3.ZERO, 10)


func _tint_meshes(root: Node, tint: Color, strength: float) -> void:
	if root is MeshInstance3D:
		var mi := root as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if mi.mesh != null:
			for si in range(mi.mesh.get_surface_count()):
				var orig: Material = mi.get_active_material(si)
				if orig is BaseMaterial3D and not (orig as BaseMaterial3D).emission_enabled:
					var nm := (orig as BaseMaterial3D).duplicate() as BaseMaterial3D
					if strength > 0.0:
						nm.albedo_color = nm.albedo_color.lerp(tint, strength)
					var lum: float = nm.albedo_color.get_luminance()
					if lum > 0.56:
						var scale_k: float = 0.56 / lum
						nm.albedo_color = Color(nm.albedo_color.r * scale_k, nm.albedo_color.g * scale_k, nm.albedo_color.b * scale_k, nm.albedo_color.a)
					nm.roughness = clampf(nm.roughness, 0.52, 0.88)
					if nm.albedo_texture == null and nm.metallic < 0.35 and _wood_tex.has("rough"):
						nm.roughness_texture = _wood_tex["rough"]
						if _wood_tex.has("normal") and _wood_tex["normal"] != null:
							nm.normal_enabled = true
							nm.normal_texture = _wood_tex["normal"]
							nm.normal_scale = 0.42
						nm.uv1_triplanar = true
						nm.uv1_scale = Vector3(1.2, 1.2, 1.2)
						nm.uv1_triplanar_sharpness = 4.0
					mi.set_surface_override_material(si, nm)
	for ch in root.get_children():
		_tint_meshes(ch, tint, strength)


# Backward-compatible private wrappers
func _prop(parent: Node3D, prop_id: String, pos: Vector3, target_h: float, rot_y: float = 0.0, tint: Color = Color.WHITE, strength: float = 0.0) -> Node3D:
	return place_cc0(parent, prop_id, pos, target_h, rot_y, tint, strength)


func _box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material, rot: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	return add_box(parent, size, pos, mat, rot)


func _cyl(parent: Node3D, r_top: float, r_bot: float, h: float, pos: Vector3, mat: Material, rot: Vector3 = Vector3.ZERO, segs: int = 12) -> MeshInstance3D:
	return add_cyl(parent, r_top, r_bot, h, pos, mat, rot, segs)


func _mk_lbl3d(parent: Node3D, txt: String, pos: Vector3, fsize: int, col: Color, width: float = 0.0) -> Label3D:
	return add_label3d(parent, txt, pos, fsize, col, width)


func _ladder_clear(x: float, z: float, car_idx: int) -> bool:
	return is_ladder_clear(x, z, car_idx)


func _extrude_profile(parent: Node3D, pts: Array[Vector2], depth: float, mat: Material) -> MeshInstance3D:
	var poly := PackedVector2Array(pts)
	var tri_idx: PackedInt32Array = Geometry2D.triangulate_polygon(poly)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hz: float = depth * 0.5
	for i in range(0, tri_idx.size(), 3):
		var a: Vector2 = poly[tri_idx[i]]
		var b: Vector2 = poly[tri_idx[i + 1]]
		var c: Vector2 = poly[tri_idx[i + 2]]
		st.set_normal(Vector3(0, 0, 1))
		st.add_vertex(Vector3(a.x, a.y, hz))
		st.add_vertex(Vector3(b.x, b.y, hz))
		st.add_vertex(Vector3(c.x, c.y, hz))
		st.set_normal(Vector3(0, 0, -1))
		st.add_vertex(Vector3(c.x, c.y, -hz))
		st.add_vertex(Vector3(b.x, b.y, -hz))
		st.add_vertex(Vector3(a.x, a.y, -hz))
	for i in range(poly.size()):
		var p0: Vector2 = poly[i]
		var p1: Vector2 = poly[(i + 1) % poly.size()]
		var e: Vector2 = (p1 - p0).normalized()
		var nrm := Vector3(e.y, -e.x, 0.0)
		var v0 := Vector3(p0.x, p0.y, -hz)
		var v1 := Vector3(p1.x, p1.y, -hz)
		var v2 := Vector3(p1.x, p1.y, hz)
		var v3 := Vector3(p0.x, p0.y, hz)
		st.set_normal(nrm)
		st.add_vertex(v0); st.add_vertex(v1); st.add_vertex(v2)
		st.add_vertex(v0); st.add_vertex(v2); st.add_vertex(v3)
	var mesh := st.commit()
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func _beam_between(parent: Node3D, p0: Vector3, p1: Vector3, thickness: float, mat: Material) -> MeshInstance3D:
	var dir: Vector3 = p1 - p0
	var len_b: float = dir.length()
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(thickness, len_b, thickness)
	mi.mesh = bm
	mi.material_override = mat
	mi.position = (p0 + p1) * 0.5
	var up := dir.normalized()
	var right := up.cross(Vector3.FORWARD)
	if right.length_squared() < 0.001:
		right = up.cross(Vector3.RIGHT)
	right = right.normalized()
	var fwd := right.cross(up).normalized()
	mi.basis = Basis(right, up, fwd)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


# ==============================================================================
# LOCOMOTIVE PRIORITY REDESIGN (v3 Obsidian Prow + Glass Windshield + Live HUD)
# ==============================================================================
func build_loco_interior(holder: Node3D, interior: Node3D, ext_seal: Node3D, win_meshes: Array[MeshInstance3D]) -> void:
	_ensure_prop_modules()
	var uy: float = GameData.UPPER_Y
	var ly: float = GameData.LOWER_Y
	var ry: float = GameData.ROOF_Y
	var hw: float = GameData.CAR_HALF_W
	_build_deck_architecture("loco", 9, interior, ly, uy, 16.20)

	var hull_mat := _mk_mat(Color8(19, 24, 32), 0.78, 0.34)
	var steel_brushed := _mk_mat(Color8(138, 152, 166), 0.86, 0.28)
	var lens_mat := _mk_emissive(Color8(255, 236, 194), 2.8)

	var prow := Node3D.new()
	prow.name = "Snowpiercer_Loco_Armor"
	holder.add_child(prow)

	var hood_start: float = 16.55 # joins loco.glb Roof_Shell/Wall front cleanly (16.6)
	# 1. Bridge upper deck slab extension (loco.glb Upper_Deck stops at 16.4m)
	_box(prow, Vector3(0.95, 0.16, hw * 1.92), Vector3(16.80, uy - 0.08, 0.0), _mat_steel_dark)

	# Compact sloped upper cowl collar bridging loco.glb lower prow (y<=4.70) up to windshield sill (y=4.98)
	var hood_pts: Array[Vector2] = [
		Vector2(hood_start, 4.35),
		Vector2(20.60, 3.65),
		Vector2(20.55, 4.98),
		Vector2(hood_start, 4.98),
	]
	_extrude_profile(prow, hood_pts, hw * 1.90, hull_mat)

	# Flush Circular Gold Meridian Crest Medallion on sloped upper cowl front face
	var emblem := Node3D.new()
	emblem.position = Vector3(20.62, 4.32, 0.0)
	emblem.rotation = Vector3(0.0, 0.0, 0.04)
	prow.add_child(emblem)
	_cyl(emblem, 0.56, 0.56, 0.10, Vector3.ZERO, _mat_steel_dark, Vector3(0.0, 0.0, PI * 0.5), 20)
	var rim := MeshInstance3D.new()
	var rtm := TorusMesh.new()
	rtm.inner_radius = 0.48
	rtm.outer_radius = 0.58
	rim.mesh = rtm
	rim.material_override = _mat_brass
	rim.position = Vector3(0.055, 0.0, 0.0)
	rim.rotation = Vector3(0.0, 0.0, PI * 0.5)
	emblem.add_child(rim)
	_cyl(emblem, 0.38, 0.38, 0.06, Vector3(0.06, 0.0, 0.0), _mat_amber_glow, Vector3(0.0, 0.0, PI * 0.5), 18)

	# 2. Sloped Panoramic Front Windshield Cab (y = 4.98..7.18, clear glass from inside!)
	var sill_x: float = 20.55
	var sill_y: float = 4.98
	var brow_x: float = 18.95
	var brow_y: float = 7.18
	var glass_mid_x: float = (sill_x + brow_x) * 0.5
	var glass_mid_y: float = (sill_y + brow_y) * 0.5
	var glass_len: float = Vector2(sill_x - brow_x, brow_y - sill_y).length()
	var glass_angle: float = atan2(sill_x - brow_x, brow_y - sill_y)

	# Roof brow / visor header spanning loco.glb Roof_Shell front (16.6) to brow_x (18.95)
	_box(prow, Vector3(2.45, 0.48, hw * 1.96), Vector3(17.78, 7.42, 0.0), hull_mat)
	_box(prow, Vector3(0.42, 0.16, hw * 1.96), Vector3(brow_x + 0.12, brow_y + 0.04, 0.0), _mat_steel_dark, Vector3(0.0, 0.0, -0.24))
	_box(prow, Vector3(0.48, 0.20, hw * 1.94), Vector3(sill_x, sill_y + 0.02, 0.0), _mat_steel_dark)

	# Main sloped panoramic front glass screen (registered in win_meshes!)
	var front_glass := _box(prow, Vector3(0.08, glass_len - 0.08, 6.44), Vector3(glass_mid_x - 0.02, glass_mid_y, 0.0), _mat_glass_clear, Vector3(0.0, 0.0, glass_angle))
	win_meshes.append(front_glass)

	for side in [-1.0, 1.0]:
		# Heavy sloped corner A-pillars
		_box(prow, Vector3(0.32, glass_len + 0.16, 0.34), Vector3(glass_mid_x, glass_mid_y, side * 3.34), _mat_steel_dark, Vector3(0.0, 0.0, glass_angle))
		# Side-cheek cab panoramic glass (spans 16.55..20.55)
		var side_g := _box(prow, Vector3(3.15, brow_y - sill_y - 0.08, 0.07), Vector3((hood_start + sill_x) * 0.5, glass_mid_y, side * 3.44), _mat_glass_clear)
		win_meshes.append(side_g)
		# Rear vertical post
		_box(prow, Vector3(0.24, brow_y - sill_y + 0.12, 0.24), Vector3(hood_start + 0.08, glass_mid_y, side * 3.42), _mat_steel_dark)

	# Two slim vertical brushed-steel windshield mullions
	for mz in [-1.45, 1.45]:
		_box(prow, Vector3(0.18, glass_len + 0.06, 0.12), Vector3(glass_mid_x + 0.02, glass_mid_y, mz), steel_brushed, Vector3(0.0, 0.0, glass_angle))
	# Three armored windshield wipers along lower sill
	for wz in [-2.35, 0.0, 2.35]:
		_box(prow, Vector3(0.06, 1.05, 0.05), Vector3(sill_x - 0.18, sill_y + 0.42, wz + 0.14), _mat_steel_dark, Vector3(0.28, 0.0, glass_angle))

	# 3. Roof-Crown Cyclops Searchlight Pod
	_box(prow, Vector3(2.45, 0.92, 2.25), Vector3(17.85, ry + 0.32, 0.0), _mat_steel_dark)
	_box(prow, Vector3(0.68, 0.22, 1.95), Vector3(18.95, ry + 0.56, 0.0), steel_brushed, Vector3(0.0, 0.0, -0.26))
	var cyc_bez := MeshInstance3D.new()
	var ctm := TorusMesh.new()
	ctm.inner_radius = 0.31
	ctm.outer_radius = 0.40
	cyc_bez.mesh = ctm
	cyc_bez.material_override = _mat_brass
	cyc_bez.position = Vector3(19.12, ry + 0.28, 0.0)
	cyc_bez.rotation = Vector3(0.0, 0.0, PI * 0.5)
	prow.add_child(cyc_bez)
	_cyl(prow, 0.34, 0.34, 0.18, Vector3(19.06, ry + 0.28, 0.0), lens_mat, Vector3(0.0, 0.0, PI * 0.5), 18)

	# Keep exterior fulltrain seal solid only below the glass cab
	_box(ext_seal, Vector3(0.32, 4.45, hw * 1.92), Vector3(16.65, 2.70, 0.0), _mat_steel_dark)

	# 5. Upper Deck Panoramic Command Bridge & Functional Live Dashboard HUD
	_box(interior, Vector3(1.25, 0.80, 5.45), Vector3(16.85, uy + 0.40, 0.0), _mat_steel_dark)
	_box(interior, Vector3(1.32, 0.06, 5.52), Vector3(16.85, uy + 0.80, 0.0), _mat_brass)
	_box(interior, Vector3(1.05, 0.74, 1.35), Vector3(16.15, uy + 0.37, -2.55), _mat_steel_mid, Vector3(0.0, 0.42, 0.0))
	_box(interior, Vector3(1.05, 0.74, 1.35), Vector3(16.15, uy + 0.37, 2.55), _mat_steel_mid, Vector3(0.0, -0.42, 0.0))
	_box(interior, Vector3(0.28, 0.03, 1.45), Vector3(16.62, uy + 0.84, -1.25), _mat_cyan_glow)
	_box(interior, Vector3(0.28, 0.03, 1.45), Vector3(16.62, uy + 0.84, 1.25), _mat_amber_glow)

	# Animated Master Throttle Lever (offset left clear of Bridge HUD sightline)
	_box(interior, Vector3(0.45, 0.14, 0.22), Vector3(16.45, uy + 0.88, -1.85), _mat_steel_mid)
	_throttle_pivot = Node3D.new()
	_throttle_pivot.position = Vector3(16.45, uy + 0.90, -1.85)
	interior.add_child(_throttle_pivot)
	_cyl(_throttle_pivot, 0.035, 0.035, 0.52, Vector3(0.0, 0.26, 0.0), _mat_brass)
	_cyl(_throttle_pivot, 0.06, 0.06, 0.26, Vector3(0.0, 0.52, 0.0), _mat_red_glow, Vector3(PI * 0.5, 0.0, 0.0))

	# Prow Searchlight Switch & Overhead Foghorn Pull
	_box(interior, Vector3(0.22, 0.12, 0.22), Vector3(16.45, uy + 0.88, 1.85), _mat_steel_mid)
	_box(interior, Vector3(0.10, 0.08, 0.10), Vector3(16.45, uy + 0.96, 1.85), _mat_cyan_glow)
	_foghorn_pull = _cyl(interior, 0.03, 0.03, 0.65, Vector3(16.75, uy + 2.65, 1.15), _mat_brass)
	_cyl(_foghorn_pull, 0.075, 0.075, 0.16, Vector3(0.0, -0.32, 0.0), _mat_red_glow)

	# Straight Holographic Glass Bridge HUD Hood (faces -X toward Commander, ZERO tilt!)
	var hud_root := Node3D.new()
	hud_root.name = "BridgeLiveHUD"
	hud_root.position = Vector3(17.15, uy + 1.48, 0.0)
	interior.add_child(hud_root)

	var hud_glass := _box(hud_root, Vector3(0.03, 0.98, 3.35), Vector3.ZERO, null)
	var hmat := StandardMaterial3D.new()
	hmat.albedo_color = Color(0.02, 0.09, 0.15, 0.72)
	hmat.emission_enabled = true
	hmat.emission = Color(0.05, 0.24, 0.34)
	hmat.emission_energy_multiplier = 0.42
	hmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	hmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	hmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	hud_glass.material_override = hmat
	_box(hud_root, Vector3(0.05, 0.035, 3.42), Vector3(0.0, 0.50, 0.0), _mat_cyan_glow)
	_box(hud_root, Vector3(0.05, 0.035, 3.42), Vector3(0.0, -0.50, 0.0), _mat_brass)
	for sz in [-1.69, 1.69]:
		_box(hud_root, Vector3(0.05, 1.02, 0.035), Vector3(0.0, 0.0, sz), _mat_brass)

	var crosshair_mat := StandardMaterial3D.new()
	crosshair_mat.albedo_color = Color(0.32, 0.82, 0.94, 0.30)
	crosshair_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	crosshair_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_box(hud_root, Vector3(0.012, 0.008, 0.54), Vector3(-0.02, 0.04, 0.0), crosshair_mat)
	_box(hud_root, Vector3(0.012, 0.12, 0.008), Vector3(-0.02, 0.04, 0.0), crosshair_mat)

	_hud_hdr_lbl = _mk_lbl3d(hud_root, "MERIDIAN BRIDGE  |  REV 1  ·  DAY 1", Vector3(-0.03, 0.38, 0.0), 34, Color("#8ce8ff"))
	_hud_spd_lbl = _mk_lbl3d(hud_root, "0 KM/H  [1x]", Vector3(-0.03, 0.20, -0.98), 46, Color("#ffd98a"))
	_hud_dist_lbl = _mk_lbl3d(hud_root, "DIST: 0.0 / 176.0 KM", Vector3(-0.03, 0.20, 0.94), 32, Color("#a8f0d4"))
	_hud_loc_lbl = _mk_lbl3d(hud_root, "LOC: EU EUROPE · EIFFEL TOWER\nTRACK: = ABYSSAL VIADUCT", Vector3(-0.03, -0.15, 0.0), 28, Color("#e8f4fa"))
	_hud_wx_lbl = _mk_lbl3d(hud_root, "SNOWFALL -40°C · 40 KM/H", Vector3(-0.03, -0.37, -0.88), 24, Color("#9fd8f0"))
	_hud_core_lbl = _mk_lbl3d(hud_root, "CORE 62% · GRID 14/16", Vector3(-0.03, -0.37, 0.94), 24, Color("#ffbe78"))

	# 6. Lower Deck — Eternal Engine Reactor Cathedral (scaled to 3.60m ceiling!)
	_reactor_core_mat = StandardMaterial3D.new()
	_reactor_core_mat.albedo_color = Color(1.0, 0.78, 0.36)
	_reactor_core_mat.emission_enabled = true
	_reactor_core_mat.emission = Color(1.0, 0.65, 0.22)
	_reactor_core_mat.emission_energy_multiplier = 1.5
	var core := MeshInstance3D.new()
	var cs := SphereMesh.new()
	cs.radius = 0.72
	cs.height = 1.44
	core.mesh = cs
	core.material_override = _reactor_core_mat
	core.position = Vector3(9.0, ly + 1.35, 0.0)
	interior.add_child(core)

	var ring_m := TorusMesh.new()
	ring_m.inner_radius = 0.98
	ring_m.outer_radius = 1.12
	_reactor_ring_a = MeshInstance3D.new()
	_reactor_ring_a.mesh = ring_m
	_reactor_ring_a.material_override = _mat_brass
	_reactor_ring_a.position = core.position
	_reactor_ring_b = MeshInstance3D.new()
	_reactor_ring_b.mesh = ring_m
	_reactor_ring_b.material_override = _mat_brass
	_reactor_ring_b.position = core.position
	interior.add_child(_reactor_ring_a)
	interior.add_child(_reactor_ring_b)

	# 4 monumental copper coolant columns framing the reactor
	for cx in [7.2, 10.8]:
		for cz in [-2.88, 2.88]:
			_cyl(interior, 0.20, 0.20, 3.55, Vector3(cx, ly + 1.78, cz), _mat_copper)
			_cyl(interior, 0.23, 0.23, 0.16, Vector3(cx, ly + 0.85, cz), _mat_brass)
			_cyl(interior, 0.23, 0.23, 0.16, Vector3(cx, ly + 1.95, cz), _mat_brass)

	# Delegate Bridge & Reactor furnishings + bespoke props to carriage_props_fwd.gd
	_build_loco_furnishings(interior, ly, uy)


func _build_loco_furnishings(interior: Node3D, ly: float, uy: float) -> void:
	_ensure_prop_modules()
	if _fwd_mod != null and _fwd_mod.has_method("build_car"):
		_fwd_mod.build_car("loco", 9, interior, ly, uy, self)
		return
	# Fallback furnishings if carriage_props_fwd.gd is not yet present
	_prop(interior, "int_chair_captain", Vector3(14.5, uy, -0.78), 1.24, PI * 0.5)
	_prop(interior, "int_desk_console", Vector3(12.2, uy, 2.55), 1.18, -PI * 0.5)
	_prop(interior, "int_desk_console", Vector3(12.2, uy, -2.55), 1.18, PI * 0.5)
	_prop(interior, "int_desk_screen", Vector3(14.6, uy, 2.52), 1.32, -PI * 0.72)
	_prop(interior, "int_comms_rig", Vector3(4.2, uy, 2.62), 1.85, -PI * 0.5)
	_box(interior, Vector3(3.0, 0.92, 1.24), Vector3(8.8, uy + 0.46, -2.42), _mat_steel_dark)
	_box(interior, Vector3(2.8, 0.05, 1.06), Vector3(8.8, uy + 0.94, -2.42), _mat_cyan_glow)
	_prop(interior, "int_chair_desk", Vector3(8.8, uy, 2.55), 1.06, -PI * 0.5)
	_prop(interior, "int_potted_plant", Vector3(2.2, uy, 2.75), 1.35, 0.0)
	_prop(interior, "int_generator", Vector3(13.6, ly, 2.58), 1.65, -PI * 0.5)
	_prop(interior, "int_server_barrel", Vector3(13.6, ly, -2.58), 1.75, PI * 0.5)
	_prop(interior, "int_tank_small", Vector3(12.0, ly, -2.63), 1.55, 0.0, Color("#4a7ea0"), 0.45)
	_prop(interior, "int_desk_console", Vector3(6.0, ly, 2.58), 1.15, -PI * 0.5)
	_prop(interior, "int_workbench", Vector3(2.8, ly, 2.56), 1.05, -PI * 0.5)
	_prop(interior, "int_crate_large", Vector3(2.2, ly, -2.56), 0.78, 0.3)
	_prop(interior, "int_barrel", Vector3(3.4, ly, -2.62), 0.85, 0.0, Color("#3a6e88"), 0.5)
	for sz in [-3.28, 3.28]:
		_box(interior, Vector3(3.6, 0.24, 0.10), Vector3(13.4, ly + 1.55, sz), _mat_cyan_glow)
		_box(interior, Vector3(3.6, 0.24, 0.10), Vector3(13.4, ly + 0.95, sz), _mat_cyan_glow)


# ==============================================================================
# ALL 9 OTHER CARRIAGE INTERIORS (Two Distinct Decks Each)
# ==============================================================================
func _build_deck_architecture(cid: String, ci: int, g: Node3D, ly: float, uy: float, x_max: float = 17.65) -> void:
	var x_min: float = 0.35
	var x_span: float = x_max - x_min
	var x_mid: float = (x_min + x_max) * 0.5
	var is_warm_car: bool = cid in ["exec", "residential"]
	var is_clin_car: bool = cid in ["medical", "agri"]
	var runner_mat: Material = _mat_wood_floor if is_warm_car else (_mat_clinical_runner if is_clin_car else _mat_deck_grate)
	var trim_mat: Material = _mat_steel_mid if is_clin_car else _mat_brass
	var sconce_mat: Material = _mat_cyan_glow if cid in ["medical", "water", "security", "loco"] else _mat_amber_glow

	for fl_y in [ly, uy]:
		# Central PBR aisle runner + metallic border inlay strips
		_box(g, Vector3(x_span, 0.036, 2.08), Vector3(x_mid, fl_y + 0.020, 0.0), runner_mat)
		for sz in [-1.06, 1.06]:
			_box(g, Vector3(x_span, 0.042, 0.06), Vector3(x_mid, fl_y + 0.022, sz), trim_mat)

		# Baseboard steel kickplate + twin horizontal heating pipes along outer walls
		for side in [-1.0, 1.0]:
			var wz: float = side * 3.38
			var pz: float = side * 3.35
			_box(g, Vector3(x_span, 0.18, 0.08), Vector3(x_mid, fl_y + 0.09, wz), _mat_steel_dark)
			_cyl(g, 0.032, 0.032, x_span, Vector3(x_mid, fl_y + 0.24, pz), _mat_copper if is_warm_car else _mat_steel_mid, Vector3(0.0, 0.0, PI * 0.5), 8)
			_cyl(g, 0.024, 0.024, x_span, Vector3(x_mid, fl_y + 0.34, pz), _mat_steel_mid, Vector3(0.0, 0.0, PI * 0.5), 8)

			# Vertical structural steel pilasters + low-glare wall sconces
			for bx in [3.2, 6.1, 9.0, 11.9, 14.8]:
				if bx > x_max - 0.8:
					continue
				if not _ladder_clear(bx, side * 2.7, ci):
					continue
				_box(g, Vector3(0.16, 3.10, 0.14), Vector3(bx, fl_y + 1.58, pz), _mat_steel_dark)
				if bx == 6.1 or bx == 11.9:
					_box(g, Vector3(0.05, 0.48, 0.05), Vector3(bx, fl_y + 2.05, side * 3.27), sconce_mat)


func build_carriage_interior(cid: String, car_idx: int, interior: Node3D) -> void:
	_ensure_prop_modules()
	var ly: float = GameData.LOWER_Y
	var uy: float = GameData.UPPER_Y
	_build_deck_architecture(cid, car_idx, interior, ly, uy, 17.65)
	if cid in ["rear", "security", "residential", "engineering", "industrial"]:
		if _aft_mod != null and _aft_mod.has_method("build_car"):
			_aft_mod.build_car(cid, car_idx, interior, ly, uy, self)
			return
	elif cid in ["water", "agri", "medical", "exec"]:
		if _fwd_mod != null and _fwd_mod.has_method("build_car"):
			_fwd_mod.build_car(cid, car_idx, interior, ly, uy, self)
			return
	# Fallback built-in layouts if modular prop scripts are absent
	match cid:
		"rear": _build_rear_fallback(car_idx, interior, ly, uy)
		"security": _build_security_fallback(car_idx, interior, ly, uy)
		"residential": _build_residential_fallback(car_idx, interior, ly, uy)
		"engineering": _build_engineering_fallback(car_idx, interior, ly, uy)
		"industrial": _build_industrial_fallback(car_idx, interior, ly, uy)
		"water": _build_water_fallback(car_idx, interior, ly, uy)
		"agri": _build_agri_fallback(car_idx, interior, ly, uy)
		"medical": _build_medical_fallback(car_idx, interior, ly, uy)
		"exec": _build_exec_fallback(car_idx, interior, ly, uy)


func _build_rear_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	for bx in [3.4, 7.2, 11.4, 14.8]:
		_prop(g, "int_bed_bunk", Vector3(bx, ly, 2.44), 1.85, 0.0, Color("#5a524c"), 0.5)
		if _ladder_clear(bx, -2.5, ci):
			_prop(g, "int_bed_bunk", Vector3(bx, ly, -2.44), 1.85, PI, Color("#5a524c"), 0.5)
	for bx in [5.3, 13.1]:
		_cyl(g, 0.28, 0.28, 0.78, Vector3(bx, ly + 0.39, 2.10), _mat_steel_dark)
		_cyl(g, 0.23, 0.23, 0.14, Vector3(bx, ly + 0.80, 2.10), _mat_orange_glow)
	_prop(g, "int_crate_large", Vector3(9.3, ly, 2.58), 0.72, 0.22)
	_prop(g, "int_barrel", Vector3(10.1, ly, 2.73), 0.82, 0.0)
	_prop(g, "int_rug_rect", Vector3(9.0, ly + 0.045, 0.0), 0.04, 0.0, Color("#5c3a32"), 0.7)
	_box(g, Vector3(0.05, 1.55, 2.15), Vector3(0.15, ly + 1.62, 2.32), _mat_wood_dark)
	_box(g, Vector3(0.06, 1.42, 2.05), Vector3(0.18, ly + 1.62, 2.32), _mk_mat(Color("#4f7d52"), 0.05, 0.85))
	_box(g, Vector3(0.07, 0.44, 2.05), Vector3(0.18, ly + 2.10, 2.32), _mk_mat(Color("#6998aa"), 0.05, 0.85))
	for bx in [3.2, 6.8, 10.6, 14.4]:
		_prop(g, "int_bed_bunk", Vector3(bx, uy, 2.44), 1.85, 0.0, Color("#564c4a"), 0.5)
	for bx in [4.5, 9.0, 12.6]:
		if _ladder_clear(bx, -2.5, ci):
			_prop(g, "int_bench", Vector3(bx, uy, -2.48), 0.58, PI)
	_prop(g, "int_chest", Vector3(5.2, uy, 2.73), 0.58, 0.15)
	_prop(g, "int_cardboard_box", Vector3(12.5, uy, 2.73), 0.52, -0.3)
	_prop(g, "int_lamp_floor", Vector3(8.8, uy, 2.81), 1.45, 0.0)


func _build_security_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	for bx in [4.2, 8.8, 13.4]:
		if _ladder_clear(bx, -2.6, ci):
			_prop(g, "int_bed_single", Vector3(bx, ly, -2.58), 0.68, PI * 0.5, Color("#606a72"), 0.55)
			for bar_i in range(5):
				var lx: float = bx - 1.1 + float(bar_i) * 0.55
				_cyl(g, 0.03, 0.03, 2.55, Vector3(lx, ly + 1.28, -1.68), _mat_steel_mid, Vector3.ZERO, 6)
			_box(g, Vector3(2.4, 0.08, 0.10), Vector3(bx, ly + 2.52, -1.68), _mat_steel_dark)
	_prop(g, "int_desk_console", Vector3(5.2, ly, 2.67), 1.15, -PI * 0.5, Color("#3a4856"), 0.4)
	_prop(g, "int_chair_desk", Vector3(5.2, ly, 1.63), 0.95, 0.0)
	_prop(g, "int_desk_screen", Vector3(9.4, ly, 2.67), 1.22, -PI * 0.5)
	_prop(g, "int_cabinet", Vector3(13.2, ly, 2.73), 1.18, PI, Color("#36424c"), 0.55)
	_prop(g, "int_crate_large", Vector3(14.8, ly, 2.67), 0.78, 0.0, Color("#38444e"), 0.55)
	_box(g, Vector3(1.6, 0.14, 0.08), Vector3(9.4, ly + 2.25, 3.32), _mat_cyan_glow)
	for bx in [4.8, 12.6]:
		_prop(g, "int_table", Vector3(bx, uy, 2.34), 0.80, 0.0, Color("#3e4852"), 0.5)
		_prop(g, "int_chair_desk", Vector3(bx - 0.7, uy, 1.63), 0.95, 0.25)
		_prop(g, "int_chair_desk", Vector3(bx + 0.7, uy, 1.63), 0.95, -0.25)
	_prop(g, "int_comms_rig", Vector3(9.0, uy, 2.73), 1.55, -PI * 0.5)
	if _ladder_clear(8.8, -2.62, ci):
		_prop(g, "int_bookcase_wide", Vector3(8.8, uy, -2.81), 1.85, 0.0, Color("#3e464e"), 0.5)
	_box(g, Vector3(1.4, 0.12, 0.08), Vector3(4.8, uy + 2.2, 3.32), _mat_amber_glow)


func _build_residential_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	for bx in [3.8, 8.2, 12.6]:
		_prop(g, "int_table", Vector3(bx, ly, 2.39), 0.78, 0.0)
		_prop(g, "int_chair", Vector3(bx - 0.55, ly, 1.68), 0.86, 0.0)
		_prop(g, "int_chair", Vector3(bx + 0.55, ly, 1.68), 0.86, 0.0)
		_prop(g, "int_bowl_soup", Vector3(bx - 0.3, ly + 0.78, 2.30), 0.18, 0.0)
		_prop(g, "int_bread", Vector3(bx + 0.35, ly + 0.78, 2.44), 0.16, 0.4)
	_prop(g, "int_stove", Vector3(6.2, ly, -2.73), 1.05, 0.0)
	if _ladder_clear(8.4, -2.72, ci):
		_prop(g, "int_counter", Vector3(8.4, ly, -2.73), 0.96, 0.0)
		_prop(g, "int_pot_stew", Vector3(8.4, ly + 0.96, -2.63), 0.36, 0.0)
	_prop(g, "int_sofa", Vector3(12.2, ly, -2.53), 0.88, 0.0)
	_prop(g, "int_lamp_floor", Vector3(14.2, ly, -2.67), 1.55, 0.0)
	_prop(g, "int_rug_rect", Vector3(8.5, ly + 0.045, 0.0), 0.04, 0.0, Color("#6e5642"), 0.5)
	for bx in [3.2, 6.2]:
		_prop(g, "int_bed_bunk", Vector3(bx, uy, 2.44), 1.85, 0.0)
	_prop(g, "int_cabinet", Vector3(4.7, uy, 2.73), 0.92, PI)
	for bx in [9.6, 12.2, 14.8]:
		_prop(g, "int_desk", Vector3(bx, uy, 2.34), 0.76, PI)
		_prop(g, "int_chair", Vector3(bx, uy, 1.63), 0.84, 0.0)
	if _ladder_clear(11.4, -2.76, ci):
		_prop(g, "int_bookcase_open", Vector3(11.4, uy, -2.74), 1.82, 0.0)
	_box(g, Vector3(2.8, 1.32, 0.08), Vector3(14.0, uy + 1.48, -3.32), _mk_mat(Color("#243e30"), 0.05, 0.9))
	_mk_lbl3d(g, "THE WORLD", Vector3(14.0, uy + 1.48, -3.24), 32, Color("#d8f0dc")).rotation = Vector3.ZERO
	_prop(g, "int_plant_small", Vector3(15.2, uy, 2.73), 0.62, 0.0)


func _build_engineering_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	_prop(g, "int_workbench", Vector3(3.6, ly, 2.63), 1.02, -PI * 0.5)
	_prop(g, "int_anvil_bench", Vector3(6.4, ly, 2.63), 1.02, -PI * 0.5)
	_prop(g, "int_machine", Vector3(12.2, ly, 2.58), 1.55, PI)
	_prop(g, "int_barrel", Vector3(14.2, ly, 2.67), 0.88, 0.0)
	_prop(g, "int_crate_large", Vector3(15.0, ly, -2.63), 0.82, 0.15)
	var fw_base_x: float = 9.0
	if not _ladder_clear(fw_base_x, -2.6, ci):
		fw_base_x = 12.2
	_box(g, Vector3(1.8, 0.62, 1.35), Vector3(fw_base_x, ly + 0.31, -2.58), _mat_steel_dark)
	_eng_flywheel = Node3D.new()
	_eng_flywheel.position = Vector3(fw_base_x, ly + 1.18, -2.53)
	g.add_child(_eng_flywheel)
	var fw_t := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.44
	tm.outer_radius = 0.58
	fw_t.mesh = tm
	fw_t.material_override = _mat_brass
	fw_t.rotation.x = PI * 0.5
	_eng_flywheel.add_child(fw_t)
	_box(_eng_flywheel, Vector3(0.95, 0.10, 0.10), Vector3.ZERO, _mat_copper)
	_box(_eng_flywheel, Vector3(0.10, 0.95, 0.10), Vector3.ZERO, _mat_copper)
	for py in [ly + 2.48, uy + 2.48]:
		_cyl(g, 0.09, 0.09, 14.5, Vector3(9.0, py, -3.24), _mat_copper, Vector3(0.0, 0.0, PI * 0.5), 10)
	_prop(g, "int_desk_console", Vector3(4.6, uy, 2.67), 1.12, -PI * 0.5)
	_prop(g, "int_desk_screen", Vector3(8.6, uy, 2.67), 1.25, -PI * 0.5)
	_prop(g, "int_chair_desk", Vector3(8.6, uy, 1.63), 0.95, 0.0)
	_prop(g, "int_bookcase_wide", Vector3(13.2, uy, 2.81), 1.82, PI, Color("#4a5258"), 0.5)
	_prop(g, "int_comms_rig", Vector3(12.2, uy, -2.67), 1.55, PI * 0.5)
	_prop(g, "int_chest", Vector3(4.2, uy, -2.67), 0.62, 0.0)


func _build_industrial_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	_prop(g, "int_conveyor", Vector3(5.6, ly, 2.44), 0.85, 0.0)
	_prop(g, "int_hopper", Vector3(10.6, ly, 2.53), 1.88, 0.0)
	_prop(g, "int_machine_win", Vector3(13.8, ly, 2.58), 1.68, PI)
	_box(g, Vector3(2.4, 2.15, 1.73), Vector3(9.2, ly + 1.08, -2.58), _mat_steel_dark)
	_box(g, Vector3(1.5, 0.95, 0.08), Vector3(9.2, ly + 0.92, -1.68), _mat_orange_glow)
	_cyl(g, 0.24, 0.34, 0.85, Vector3(9.2, ly + 2.38, -2.58), _mat_steel_mid)
	for bx in [3.2, 4.2, 13.8]:
		if _ladder_clear(bx, -2.68, ci):
			_prop(g, "int_barrel", Vector3(bx, ly, -2.67), 0.86, 0.0)
	_prop(g, "int_crate_large", Vector3(14.8, ly, -2.67), 0.82, 0.28)
	for bx in [4.2, 8.8, 13.2]:
		_prop(g, "int_table", Vector3(bx, uy, 2.39), 0.78, 0.0, Color("#6b4a3a"), 0.45)
		_prop(g, "int_chest", Vector3(bx - 0.65, uy + 0.78, 2.39), 0.36, 0.2)
		_prop(g, "int_wine_red", Vector3(bx + 0.45, uy + 0.78, 2.30), 0.34, 0.0)
	_prop(g, "int_rug_rect", Vector3(8.8, uy + 0.045, 0.0), 0.04, 0.0, Color("#7c3442"), 0.75)
	_prop(g, "int_sofa", Vector3(5.6, uy, -2.56), 0.88, 0.0, Color("#6a2c3a"), 0.6)
	if _ladder_clear(11.6, -2.62, ci):
		_prop(g, "int_cardboard_box", Vector3(11.6, uy, -2.63), 0.58, 0.3)
		_prop(g, "int_lamp_floor", Vector3(13.0, uy, -2.73), 1.48, 0.0)


func _build_water_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	for cx in [5.4, 12.6]:
		var tank_mat := StandardMaterial3D.new()
		tank_mat.albedo_color = Color(0.24, 0.68, 0.86, 0.45)
		tank_mat.emission_enabled = true
		tank_mat.emission = Color(0.18, 0.62, 0.82)
		tank_mat.emission_energy_multiplier = 0.85
		tank_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_cyl(g, 0.76, 0.76, 2.38, Vector3(cx, ly + 1.24, 2.36), tank_mat, Vector3.ZERO, 16)
		_cyl(g, 0.82, 0.82, 0.14, Vector3(cx, ly + 0.08, 2.36), _mat_steel_dark, Vector3.ZERO, 16)
		_cyl(g, 0.82, 0.82, 0.14, Vector3(cx, ly + 2.42, 2.36), _mat_brass, Vector3.ZERO, 16)
	_prop(g, "int_tank_large", Vector3(9.0, ly, 2.56), 2.05, 0.0, Color("#4a8aa8"), 0.48)
	_prop(g, "int_desk_console", Vector3(6.2, ly, -2.67), 1.12, PI * 0.5)
	if _ladder_clear(12.2, -2.62, ci):
		_prop(g, "int_barrel", Vector3(12.0, ly, -2.64), 0.90, 0.0, Color("#3a7a98"), 0.55)
		_prop(g, "int_barrel", Vector3(13.1, ly, -2.64), 0.90, 0.0, Color("#3a7a98"), 0.55)
	_cyl(g, 0.09, 0.09, 14.2, Vector3(9.0, ly + 2.48, 3.19), _mat_cyan_glow, Vector3(0.0, 0.0, PI * 0.5), 10)
	for bx in [3.8, 7.6, 11.4, 14.4]:
		_prop(g, "int_tank_small", Vector3(bx, uy, 2.61), 1.48, 0.0, Color("#4e8ea8"), 0.45)
	_prop(g, "int_desk_screen", Vector3(9.0, uy, -2.67), 1.24, PI * 0.5)
	_prop(g, "int_chair_desk", Vector3(9.0, uy, -1.65), 0.94, PI)
	if _ladder_clear(12.8, -2.65, ci):
		_prop(g, "int_counter", Vector3(12.8, uy, -2.73), 0.95, 0.0)


func _build_agri_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	for fl_y in [ly, uy]:
		for bx in [3.8, 7.8, 12.2, 15.0]:
			for side in [-1.0, 1.0]:
				if fl_y == uy and side < 0.0 and not _ladder_clear(bx, -2.6, ci):
					continue
				var rz: float = side * 2.65
				_box(g, Vector3(2.55, 0.12, 1.25), Vector3(bx, fl_y + 0.55, rz), _mat_steel_dark)
				_box(g, Vector3(2.55, 0.12, 1.25), Vector3(bx, fl_y + 1.38, rz), _mat_steel_dark)
				_box(g, Vector3(2.45, 0.06, 0.31), Vector3(bx, fl_y + 2.24, rz), _mat_grow_light)
				for px in [-0.95, 0.95]:
					_box(g, Vector3(0.08, 2.26, 0.08), Vector3(bx + px, fl_y + 1.13, rz - side * 0.36), _mat_steel_mid)
				var crop_id: String = "int_crop_leafs" if (int(bx) % 2 == 0) else "int_crop_wheat"
				if side < 0.0 and bx > 10.0:
					crop_id = "int_crop_corn"
				_prop(g, crop_id, Vector3(bx - 0.58, fl_y + 0.61, rz), 0.56, 0.0)
				_prop(g, crop_id, Vector3(bx + 0.58, fl_y + 0.61, rz), 0.56, PI)
				_prop(g, "int_crop_leafs", Vector3(bx, fl_y + 1.44, rz), 0.52, 0.5)
	_prop(g, "int_potted_plant", Vector3(9.8, ly, 2.58), 0.95, 0.0)
	_prop(g, "int_tomato", Vector3(9.8, ly + 0.68, 2.44), 0.24, 0.0)
	_prop(g, "int_crate_large", Vector3(5.8, ly, 2.64), 0.68, 0.12)


func _build_medical_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	for bx in [3.6, 6.8, 10.4, 13.8]:
		_prop(g, "int_bed_single", Vector3(bx, ly, 2.28), 0.72, PI, Color("#dce8e2"), 0.55)
		_prop(g, "int_cabinet", Vector3(bx + 0.85, ly, 2.70), 0.76, PI, Color("#dce8e2"), 0.55)
		_box(g, Vector3(0.42, 0.30, 0.05), Vector3(bx + 0.85, ly + 1.25, 2.95), _mat_green_glow)
	for bx in [5.2, 12.6]:
		if _ladder_clear(bx, -2.55, ci):
			_prop(g, "int_bed_single", Vector3(bx, ly, -2.28), 0.72, 0.0, Color("#dce8e2"), 0.55)
	_prop(g, "int_desk", Vector3(9.0, ly, -2.58), 0.78, 0.0, Color("#d4e0dc"), 0.45)
	_prop(g, "int_computer_screen", Vector3(9.0, ly + 0.78, -2.58), 0.42, 0.0)
	_prop(g, "int_chair_desk", Vector3(9.0, ly, -1.68), 0.92, PI)
	for bx in [3.8, 7.2, 11.2, 14.4]:
		_prop(g, "int_counter", Vector3(bx, uy, 2.58), 0.94, PI, Color("#d4e2dc"), 0.55)
		_prop(g, "int_bookcase_open", Vector3(bx, uy + 0.96, 2.78), 1.32, PI, Color("#d4e2dc"), 0.55)
	if _ladder_clear(9.0, -2.68, ci):
		_prop(g, "int_table", Vector3(9.0, uy, -2.53), 0.78, 0.0, Color("#dce6e2"), 0.5)
		_prop(g, "int_chair_modern", Vector3(8.3, uy, -1.77), 0.86, 0.0)
		_prop(g, "int_chair_modern", Vector3(9.7, uy, -1.77), 0.86, 0.0)
	_prop(g, "int_plant_small", Vector3(15.2, uy, -2.73), 0.68, 0.0)


func _build_exec_fallback(ci: int, g: Node3D, ly: float, uy: float) -> void:
	_prop(g, "int_rug_rect", Vector3(9.0, ly + 0.045, 0.0), 0.04, 0.0, Color("#6e1f28"), 0.78)
	_prop(g, "int_sofa", Vector3(4.2, ly, 2.44), 0.88, PI, Color("#6e2228"), 0.62)
	_prop(g, "int_lounge_chair", Vector3(6.2, ly, 2.30), 0.84, -PI * 0.75, Color("#6e2228"), 0.62)
	for bx in [10.4, 14.0]:
		_prop(g, "int_table_cloth", Vector3(bx, ly, 2.30), 0.78, 0.0)
		_prop(g, "int_chair_modern", Vector3(bx - 0.55, ly, 1.59), 0.88, 0.0)
		_prop(g, "int_chair_modern", Vector3(bx + 0.55, ly, 1.59), 0.88, 0.0)
		_prop(g, "int_wine_red", Vector3(bx, ly + 0.78, 2.30), 0.36, 0.0)
	_prop(g, "int_bar", Vector3(8.8, ly, -2.64), 1.05, 0.0, Color("#4c2e1c"), 0.5)
	if _ladder_clear(5.0, -2.74, ci):
		_prop(g, "int_bookcase_wide", Vector3(5.0, ly, -2.74), 1.98, 0.0, Color("#4c301c"), 0.45)
	if _ladder_clear(13.2, -2.74, ci):
		_prop(g, "int_bookcase_open", Vector3(13.2, ly, -2.74), 1.98, 0.0, Color("#4c301c"), 0.45)
	_prop(g, "int_lamp_floor", Vector3(2.8, ly, 2.78), 1.62, 0.0)
	_prop(g, "int_lamp_floor", Vector3(15.2, ly, 2.78), 1.62, 0.0)
	_box(g, Vector3(6.4, 0.14, 1.96), Vector3(9.0, uy + 0.78, 2.24), _mat_wood_dark)
	for lx in [6.3, 11.7]:
		_box(g, Vector3(0.24, 0.74, 1.31), Vector3(lx, uy + 0.37, 2.24), _mat_brass)
	for idx_c in range(5):
		_prop(g, "int_chair_modern", Vector3(6.6 + float(idx_c) * 1.2, uy, 1.31), 1.06, 0.0, Color("#521e24"), 0.55)
	_prop(g, "int_chair_captain", Vector3(5.35, uy, 2.24), 1.18, PI * 0.5, Color("#521e24"), 0.45)
	_prop(g, "int_chair_captain", Vector3(12.65, uy, 2.24), 1.18, -PI * 0.5, Color("#521e24"), 0.45)
	_prop(g, "int_potted_plant", Vector3(3.4, uy, 2.73), 1.48, 0.0)
	_prop(g, "int_potted_plant", Vector3(14.6, uy, 2.73), 1.48, 0.0)
	_prop(g, "int_lamp_floor", Vector3(3.4, uy, -2.73), 1.62, 0.0)
	_prop(g, "int_lamp_floor", Vector3(14.6, uy, -2.73), 1.62, 0.0)
	_prop(g, "int_rug_rect", Vector3(9.0, uy + 0.045, 0.0), 0.04, 0.0, Color("#6e1f28"), 0.78)


# ==============================================================================
# PER-FRAME LIVE UPDATES (Reactor, Flywheel, Throttle Lever, Bridge HUD, Modular Props)
# ==============================================================================
func update_animated_interiors(gs: GameState, track: TrackSpline, dt: float, t: float) -> void:
	if _reactor_ring_a != null:
		_reactor_ring_a.rotation = Vector3(t * 1.1, t * 0.6, 0.0)
		_reactor_ring_b.rotation = Vector3(0.0, -t * 1.4, t * 0.8)
	if _reactor_core_mat != null:
		_reactor_core_mat.emission_energy_multiplier = 1.45 + sin(t * 3.5) * 0.35
	if _eng_flywheel != null:
		_eng_flywheel.rotation.z -= dt * (1.2 + gs.throttle_cur * 4.5)
	if _throttle_pivot != null:
		var want_z: float = lerpf(0.45, -0.58, clampf(gs.throttle_cur / 1.65, 0.0, 1.0))
		_throttle_pivot.rotation.z = lerpf(_throttle_pivot.rotation.z, want_z, 0.14)
	if _foghorn_pull != null:
		_foghorn_pull.position.y = GameData.UPPER_Y + (2.42 if gs.loco_horn_pull_t > 0.0 else 2.65)

	if _aft_mod != null and _aft_mod.has_method("update_car_animations"):
		_aft_mod.update_car_animations(gs, dt, t)
	if _fwd_mod != null and _fwd_mod.has_method("update_car_animations"):
		_fwd_mod.update_car_animations(gs, dt, t)

	_hud_acc += dt
	if _hud_acc >= 0.2 and _hud_hdr_lbl != null:
		_hud_acc = 0.0
		var bh: Dictionary = gs.get_biome_hud()
		var thd: Dictionary = track.get_track_hud()
		var kmh: int = int(round(gs.pace * 3600.0))
		var th_txt: String = "STOP" if gs.throttle < 0.1 else ("SLOW" if gs.throttle < 0.7 else ("1x" if gs.throttle < 1.3 else "FAST"))
		var wx_lbl: String = String(gs.weather_state.get("label", "Snow")).to_upper()
		var tmp_c: int = int(gs.weather_state.get("temp_c", -30))
		var wind: int = int(gs.weather_state.get("wind_kmh", 40))
		var loco_cond: int = int(round(gs.get_car("loco")["condition"]))
		var brown: String = " [BROWNOUT]" if gs.is_brownout() else ""

		_hud_hdr_lbl.text = "MERIDIAN BRIDGE  |  REV %d  ·  DAY %d" % [gs.get_revolution(), gs.day]
		_hud_spd_lbl.text = "%d KM/H  [%s]" % [kmh, th_txt]
		_hud_dist_lbl.text = "DIST: %.1f / %.0f KM" % [gs.distance, GameData.GOAL_KM]
		_hud_loc_lbl.text = "LOC: %s %s  ·  %s\nTRACK: %s %s" % [bh["icon"], String(bh["label"]).to_upper(), String(bh["landmark_name"]).to_upper(), thd["icon"], String(thd["label"]).to_upper()]
		_hud_wx_lbl.text = "%s %d°C · %d KM/H" % [wx_lbl, tmp_c, wind]
		_hud_core_lbl.text = "CORE %d%% · GRID %d/16%s" % [loco_cond, gs.total_power(), brown]
