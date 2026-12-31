class_name NpcManager
extends Node3D

# Loads commander.glb + all 16 named NPC GLBs + background crowd (bespoke GLB per CAR_CROWD sprite id) matching CAR_CROWD
# density gradient across all 10 carriages, animated along the curved rail spline.

var _hero_node: Node3D
var _hero_crate: Node3D
var _hero_limbs: Dictionary = {}
var _hero_lantern_pos: Vector3 = Vector3.ZERO
var _hero_bob: float = 0.0

var _npc_nodes: Dictionary = {} # npc_id -> {root, limbs, label}
var _crowd_items: Array[Dictionary] = []
var _hero_outside: bool = false
var _contact_shadow_tex: ImageTexture
var _contact_shadow_mat: StandardMaterial3D

const MAX_CHAR_LUMINANCE: float = 0.58
const CONTACT_SHADOW_COLOR: Color = Color(0.02, 0.03, 0.04, 0.42)


func _ready() -> void:
	_init_contact_shadow_mat()
	_build_hero()
	_build_named_npcs()
	_build_crowd()
	_set_mesh_layers(self, 2)


func _init_contact_shadow_mat() -> void:
	var sz: int = 64
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var half: float = float(sz) * 0.5
	for y in range(sz):
		for x in range(sz):
			var dx: float = (float(x) + 0.5 - half) / half
			var dy: float = (float(y) + 0.5 - half) / half
			var d: float = sqrt(dx * dx + dy * dy)
			if d >= 1.0:
				img.set_pixel(x, y, Color(1.0, 1.0, 1.0, 0.0))
			else:
				var falloff: float = pow(clampf(1.0 - smoothstep(0.06, 1.0, d), 0.0, 1.0), 1.65)
				img.set_pixel(x, y, Color(1.0, 1.0, 1.0, falloff))
	img.generate_mipmaps()
	_contact_shadow_tex = ImageTexture.create_from_image(img)
	_contact_shadow_mat = StandardMaterial3D.new()
	_contact_shadow_mat.albedo_color = CONTACT_SHADOW_COLOR
	_contact_shadow_mat.albedo_texture = _contact_shadow_tex
	_contact_shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_contact_shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_contact_shadow_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	_contact_shadow_mat.cull_mode = BaseMaterial3D.CULL_DISABLED


func _attach_contact_shadow(char_root: Node3D, diameter: float = 0.78) -> MeshInstance3D:
	var disc := MeshInstance3D.new()
	disc.name = "ContactShadow"
	var pm := PlaneMesh.new()
	pm.size = Vector2(diameter, diameter)
	disc.mesh = pm
	disc.material_override = _contact_shadow_mat
	disc.position = Vector3(0.0, 0.018, 0.0)
	disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	char_root.add_child(disc)
	return disc


static func _clamp_color_luminance(col: Color, max_lum: float = MAX_CHAR_LUMINANCE) -> Color:
	var lum: float = col.get_luminance()
	if lum > max_lum and lum > 0.0001:
		var k: float = max_lum / lum
		return Color(col.r * k, col.g * k, col.b * k, col.a)
	return col


func _set_mesh_layers(root: Node, mask: int) -> void:
	if root is VisualInstance3D and not (root is Light3D):
		(root as VisualInstance3D).layers = mask
	for ch in root.get_children():
		_set_mesh_layers(ch, mask)


# Security role uses the Asimov-1 robot model (scaled to human height, facing +X like the cast).
# guard_1 / guard_2 are the Security carriage patrols; "dara" is Dara Okonkwo, Captain of Security.
const ASIMOV_SECURITY_MODEL: String = "res://models/characters/asimov_1_security.glb"
const SECURITY_ROLE_IDS: Array[String] = ["guard_1", "guard_2", "dara"]


func character_model_path(id: String) -> String:
	if id in SECURITY_ROLE_IDS and ResourceLoader.exists(ASIMOV_SECURITY_MODEL):
		return ASIMOV_SECURITY_MODEL
	return "res://models/characters/%s.glb" % id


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


func _find_limbs(root: Node, out: Dictionary) -> void:
	for ch in root.get_children():
		if ch.name in ["Pelvis", "Spine", "Head", "ArmL", "ArmR", "LegL", "LegR"] and ch is Node3D:
			out[ch.name] = ch
		_find_limbs(ch, out)


const SKIN_PALETTE: Array[String] = ["#e4be9c", "#d2a27c", "#b8825e", "#ebd0b4", "#9a6646", "#d8aa88"]
const HAIR_PALETTE: Array[String] = ["#1f1c1b", "#3a281c", "#523a26", "#2c282a", "#6e5238", "#322420"]


func _apply_character_palette(root: Node, palette: Dictionary) -> void:
	var stack: Array[Node] = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			if mi.mesh != null:
				for si in range(mi.mesh.get_surface_count()):
					var orig: Material = mi.get_active_material(si)
					if orig == null:
						continue
					var mname: String = orig.resource_name.to_lower()
					var target_col := Color(-1, -1, -1)
					if "coat" in mname and palette.has("coat"):
						target_col = Color(String(palette["coat"]))
					elif "scarf" in mname and palette.has("scarf"):
						target_col = Color(String(palette["scarf"]))
					elif ("skin" in mname or "head" in mname) and palette.has("skin"):
						target_col = Color(String(palette["skin"]))
					elif ("boot" in mname or "pant" in mname) and palette.has("boot"):
						target_col = Color(String(palette["boot"]))
					elif ("hair" in mname or "hat" in mname) and palette.has("hair"):
						target_col = Color(String(palette["hair"]))
					if target_col.r >= 0.0:
						target_col = _clamp_color_luminance(target_col, MAX_CHAR_LUMINANCE)
						if orig is BaseMaterial3D:
							var dup := (orig as BaseMaterial3D).duplicate() as BaseMaterial3D
							dup.albedo_color = target_col
							dup.roughness = 0.78
							dup.metallic = 0.04
							mi.set_surface_override_material(si, dup)
						else:
							var fallback := StandardMaterial3D.new()
							fallback.albedo_color = target_col
							fallback.roughness = 0.78
							fallback.metallic = 0.04
							mi.set_surface_override_material(si, fallback)
					elif orig is BaseMaterial3D and not (orig as BaseMaterial3D).emission_enabled:
						var bm := orig as BaseMaterial3D
						if bm.albedo_color.get_luminance() > MAX_CHAR_LUMINANCE:
							var cdup := bm.duplicate() as BaseMaterial3D
							cdup.albedo_color = _clamp_color_luminance(bm.albedo_color, MAX_CHAR_LUMINANCE)
							cdup.roughness = maxf(cdup.roughness, 0.52)
							mi.set_surface_override_material(si, cdup)
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for ch in n.get_children():
			stack.append(ch)


func _clamp_model_luminance(root: Node) -> void:
	var stack: Array[Node] = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if mi.mesh != null:
				for si in range(mi.mesh.get_surface_count()):
					var orig: Material = mi.get_active_material(si)
					if orig is BaseMaterial3D and not (orig as BaseMaterial3D).emission_enabled:
						var bm := orig as BaseMaterial3D
						if bm.albedo_color.get_luminance() > MAX_CHAR_LUMINANCE:
							var dup := bm.duplicate() as BaseMaterial3D
							dup.albedo_color = _clamp_color_luminance(bm.albedo_color, MAX_CHAR_LUMINANCE)
							dup.roughness = maxf(dup.roughness, 0.52)
							mi.set_surface_override_material(si, dup)
		for ch in n.get_children():
			stack.append(ch)


func _tint_character(root: Node, coat_hex: String, seed_idx: int = 0) -> void:
	_apply_character_palette(root, {
		"coat": coat_hex,
		"skin": SKIN_PALETTE[seed_idx % SKIN_PALETTE.size()],
		"boot": "#22272f",
		"hair": HAIR_PALETTE[(seed_idx * 3 + 1) % HAIR_PALETTE.size()],
	})


func _build_hero() -> void:
	_hero_node = Node3D.new()
	_hero_node.name = "Commander"
	var model := _load_glb("res://models/characters/commander.glb")
	_apply_character_palette(model, {
		"coat": "#8f5b28",
		"scarf": "#9e2a22",
		"skin": "#dfb896",
		"boot": "#20262e",
		"hair": "#2c221b",
	})
	_hero_node.add_child(model)
	_attach_contact_shadow(_hero_node, 0.80)
	_find_limbs(model, _hero_limbs)

	# Compact brass-and-iron handheld storm lantern prop
	var lantern := Node3D.new()
	lantern.name = "StormLantern"
	lantern.position = Vector3(0.30, 0.88, 0.28)
	var iron_mat := StandardMaterial3D.new()
	iron_mat.albedo_color = Color8(34, 38, 44)
	iron_mat.metallic = 0.82
	iron_mat.roughness = 0.44
	var brass_mat := StandardMaterial3D.new()
	brass_mat.albedo_color = Color8(180, 140, 70)
	brass_mat.metallic = 0.88
	brass_mat.roughness = 0.30
	var glass_mat := StandardMaterial3D.new()
	glass_mat.albedo_color = Color(1.0, 0.78, 0.42)
	glass_mat.emission_enabled = true
	glass_mat.emission = Color(1.0, 0.68, 0.26)
	glass_mat.emission_energy_multiplier = 0.85
	glass_mat.roughness = 0.18

	var base_m := CylinderMesh.new()
	base_m.top_radius = 0.052; base_m.bottom_radius = 0.052; base_m.height = 0.025; base_m.radial_segments = 12
	var base_mi := MeshInstance3D.new()
	base_mi.mesh = base_m; base_mi.material_override = iron_mat; base_mi.position = Vector3(0.0, -0.068, 0.0)
	lantern.add_child(base_mi)

	var hood_mi := MeshInstance3D.new()
	hood_mi.mesh = base_m; hood_mi.material_override = iron_mat; hood_mi.position = Vector3(0.0, 0.068, 0.0)
	lantern.add_child(hood_mi)

	var vent_m := CylinderMesh.new()
	vent_m.top_radius = 0.024; vent_m.bottom_radius = 0.048; vent_m.height = 0.03; vent_m.radial_segments = 12
	var vent_mi := MeshInstance3D.new()
	vent_mi.mesh = vent_m; vent_mi.material_override = iron_mat; vent_mi.position = Vector3(0.0, 0.095, 0.0)
	lantern.add_child(vent_mi)

	var bail_m := TorusMesh.new()
	bail_m.inner_radius = 0.024; bail_m.outer_radius = 0.032; bail_m.rings = 10; bail_m.ring_segments = 6
	var bail_mi := MeshInstance3D.new()
	bail_mi.mesh = bail_m; bail_mi.material_override = brass_mat; bail_mi.position = Vector3(0.0, 0.125, 0.0); bail_mi.rotation.x = PI * 0.5
	lantern.add_child(bail_mi)

	var core_m := CylinderMesh.new()
	core_m.top_radius = 0.034; core_m.bottom_radius = 0.034; core_m.height = 0.10; core_m.radial_segments = 12
	var core_mi := MeshInstance3D.new()
	core_mi.mesh = core_m; core_mi.material_override = glass_mat
	lantern.add_child(core_mi)

	var guard_ring_m := TorusMesh.new()
	guard_ring_m.inner_radius = 0.042; guard_ring_m.outer_radius = 0.048; guard_ring_m.rings = 12; guard_ring_m.ring_segments = 6
	for ry in [-0.032, 0.032]:
		var gr := MeshInstance3D.new()
		gr.mesh = guard_ring_m; gr.material_override = brass_mat; gr.position = Vector3(0.0, ry, 0.0)
		lantern.add_child(gr)

	var bar_m := CylinderMesh.new()
	bar_m.top_radius = 0.006; bar_m.bottom_radius = 0.006; bar_m.height = 0.12; bar_m.radial_segments = 6
	for bi in range(3):
		var ang: float = float(bi) * TAU / 3.0
		var bar := MeshInstance3D.new()
		bar.mesh = bar_m; bar.material_override = brass_mat
		bar.position = Vector3(cos(ang) * 0.046, 0.0, sin(ang) * 0.046)
		lantern.add_child(bar)

	_hero_node.add_child(lantern)

	# HerbCrateProp: carried in front of the Commander's chest while carrying_crate == "herb_crate"
	_hero_crate = Node3D.new()
	_hero_crate.name = "HerbCrateProp"
	_hero_crate.position = Vector3(0.0, 0.92, 0.46)
	var cb_mat := StandardMaterial3D.new()
	cb_mat.albedo_color = Color(0.10, 0.52, 0.30)
	cb_mat.roughness = 0.55
	var cw_mat := StandardMaterial3D.new()
	cw_mat.albedo_color = Color(0.54, 0.58, 0.56)
	cw_mat.roughness = 0.58
	var cc_mat := StandardMaterial3D.new()
	cc_mat.albedo_color = Color(0.55, 1.0, 0.70)
	cc_mat.emission_enabled = true
	cc_mat.emission = Color(0.45, 1.0, 0.62)
	cc_mat.emission_energy_multiplier = 1.6
	var cbox := MeshInstance3D.new()
	var cbm := BoxMesh.new()
	cbm.size = Vector3(0.56, 0.34, 0.40)
	cbox.mesh = cbm
	cbox.material_override = cb_mat
	_hero_crate.add_child(cbox)
	var clid := MeshInstance3D.new()
	var clm := BoxMesh.new()
	clm.size = Vector3(0.60, 0.05, 0.44)
	clid.mesh = clm
	clid.material_override = cw_mat
	clid.position = Vector3(0.0, 0.18, 0.0)
	_hero_crate.add_child(clid)
	for sx in [-0.21, 0.21]:
		var band := MeshInstance3D.new()
		var bdm := BoxMesh.new()
		bdm.size = Vector3(0.045, 0.34, 0.41)
		band.mesh = bdm
		band.material_override = cw_mat
		band.position = Vector3(sx, 0.0, 0.0)
		_hero_crate.add_child(band)
	for sz in [-0.205, 0.205]:
		var ch := MeshInstance3D.new()
		var chm := BoxMesh.new()
		chm.size = Vector3(0.18, 0.05, 0.015)
		ch.mesh = chm
		ch.material_override = cc_mat
		ch.position = Vector3(0.0, 0.0, sz)
		_hero_crate.add_child(ch)
		var cv := MeshInstance3D.new()
		var cvm := BoxMesh.new()
		cvm.size = Vector3(0.05, 0.18, 0.015)
		cv.mesh = cvm
		cv.material_override = cc_mat
		cv.position = Vector3(0.0, 0.0, sz)
		_hero_crate.add_child(cv)
	var leaf_mat := StandardMaterial3D.new()
	leaf_mat.albedo_color = Color(0.35, 0.95, 0.45)
	leaf_mat.emission_enabled = true
	leaf_mat.emission = Color(0.35, 0.95, 0.45)
	leaf_mat.emission_energy_multiplier = 0.8
	for k in range(3):
		var lf := MeshInstance3D.new()
		var lfm := BoxMesh.new()
		lfm.size = Vector3(0.05, 0.16, 0.025)
		lf.mesh = lfm
		lf.material_override = leaf_mat
		lf.position = Vector3(-0.1 + float(k) * 0.1, 0.27, 0.0)
		lf.rotation.z = -0.3 + float(k) * 0.3
		_hero_crate.add_child(lf)
	_hero_crate.visible = false
	_hero_node.add_child(_hero_crate)
	add_child(_hero_node)


func _build_named_npcs() -> void:
	for ni in range(GameData.NPC_DEFS.size()):
		var d: Dictionary = GameData.NPC_DEFS[ni]
		var nid: String = String(d["id"])
		var root := Node3D.new()
		root.name = "NPC_%s" % nid
		var model := _load_glb(character_model_path(nid))
		_tint_character(model, String(d["coat"]), ni)
		root.add_child(model)
		_attach_contact_shadow(root, 0.78)
		var limbs: Dictionary = {}
		_find_limbs(model, limbs)

		var lbl := Label3D.new()
		lbl.text = String(d["name"]).split(" ")[0]
		lbl.position = Vector3(0.0, 2.08, 0.0)
		lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		lbl.font_size = 38
		lbl.outline_size = 8
		lbl.modulate = Color(1.0, 0.88, 0.62)
		lbl.outline_modulate = Color(0.05, 0.07, 0.09)
		lbl.pixel_size = 0.0042
		root.add_child(lbl)

		add_child(root)
		_npc_nodes[nid] = {"root": root, "limbs": limbs, "label": lbl}


func _build_crowd() -> void:
	var base_car_order: Array[String] = GameData.CARRIAGE_ORDER
	var rng := RandomNumberGenerator.new()
	rng.seed = 2077
	for ci in range(base_car_order.size()):
		var cid: String = base_car_order[ci]
		var specs: Array = GameData.CAR_CROWD.get(cid, [])
		for si in range(specs.size()):
			var sp: Dictionary = specs[si]
			var root := Node3D.new()
			# Load this crowd member's own bespoke GLB by sprite id (guard_1, child_1, ...);
			# fall back to the tinted sef.glb only if that GLB has not been baked yet.
			var sprite_id: String = String(sp.get("sprite", "sef"))
			var sprite_path: String = character_model_path(sprite_id)
			var bespoke: bool = sprite_id != "" and ResourceLoader.exists(sprite_path)
			var model := _load_glb(sprite_path if bespoke else "res://models/characters/sef.glb")
			var crowd_scale: float = float(sp["scale"])
			if bespoke:
				# Bespoke GLBs carry their own palette (and children are already ~0.68x),
				# so skip the legacy coat tint and the extra child shrink, while clamping max luminance.
				_clamp_model_luminance(model)
				if sprite_id.begins_with("child_"):
					crowd_scale = 1.0
			else:
				_tint_character(model, String(sp["coat"]), ci * 7 + si)
			model.scale = Vector3.ONE * crowd_scale
			root.add_child(model)
			var shadow_d: float = 0.58 if sprite_id.begins_with("child_") else (0.76 * clampf(crowd_scale, 0.75, 1.15))
			_attach_contact_shadow(root, shadow_d)
			var limbs: Dictionary = {}
			_find_limbs(model, limbs)
			add_child(root)
			_crowd_items.append({
				"root": root,
				"limbs": limbs,
				"car_idx": ci,
				"floor": int(sp["floor"]),
				"min_fx": float(sp["min_fx"]),
				"max_fx": float(sp["max_fx"]),
				"speed": float(sp["speed"]),
				"phase": float(sp["phase"]),
				"z": rng.randf_range(-1.35, 1.35),
			})


func _animate_limbs(limbs: Dictionary, walk_amp: float, phase: float) -> void:
	var swing: float = sin(phase) * walk_amp
	if limbs.has("LegL"): (limbs["LegL"] as Node3D).rotation.z = swing
	if limbs.has("LegR"): (limbs["LegR"] as Node3D).rotation.z = -swing
	if limbs.has("ArmL"): (limbs["ArmL"] as Node3D).rotation.z = -swing * 0.72
	if limbs.has("ArmR"): (limbs["ArmR"] as Node3D).rotation.z = swing * 0.72
	if limbs.has("Pelvis"):
		var pelvis := limbs["Pelvis"] as Node3D
		# Bob around each model's own rest height (adults 0.68, kids ~0.46) instead of
		# forcing 0.68, which would lift the shorter child GLBs off the floor.
		if not pelvis.has_meta("rest_y"):
			pelvis.set_meta("rest_y", pelvis.position.y)
		pelvis.position.y = float(pelvis.get_meta("rest_y")) + absf(sin(phase)) * walk_amp * 0.06


func get_hero_lantern_world_pos() -> Vector3:
	return _hero_lantern_pos


func get_npc_world_pos(npc_id: String) -> Vector3:
	if _npc_nodes.has(npc_id):
		return (_npc_nodes[npc_id]["root"] as Node3D).global_position
	return Vector3.ZERO


func update_characters(gs: GameState, track: TrackSpline, dt: float, t: float, cam_mode: String) -> void:
	var hide_all: bool = (cam_mode == "fulltrain" or not gs.started)
	visible = not hide_all
	if hide_all:
		return

	var active_car: int = gs.get_player_car_idx()
	var is_follow: bool = (cam_mode == "follow")

	# Update Hero (Commander)
	var deck_y: float = GameData.deck_base_y(gs.floor_idx)
	if gs.climb_active:
		var e: float = smoothstep(0.0, 1.0, gs.climb_t)
		deck_y = lerpf(GameData.deck_base_y(gs.climb_from), GameData.deck_base_y(gs.climb_to), e)
	var hs: Dictionary = track.sample(gs.player_x)
	var hpos: Vector3 = (hs["pos"] as Vector3) + (hs["up"] as Vector3) * deck_y + (hs["right"] as Vector3) * gs.player_z
	var hbasis: Basis = (hs["basis"] as Basis) * Basis(Vector3.UP, -gs.player_yaw)
	_hero_node.transform = Transform3D(hbasis, hpos)
	_hero_lantern_pos = hpos + (hs["up"] as Vector3) * 1.15 + hbasis.x * 0.35 + hbasis.z * 0.25

	var is_out: bool = (gs.started and gs.player_x < -0.15)
	if is_out != _hero_outside:
		_hero_outside = is_out
		_set_mesh_layers(_hero_node, 3 if is_out else 2)

	if _hero_crate != null:
		_hero_crate.visible = gs.carrying_crate == "herb_crate"
	if gs.walking and not gs.climb_active:
		_hero_bob += dt * (13.0 if gs.sprinting else 9.0)
		_animate_limbs(_hero_limbs, 0.55 if gs.sprinting else 0.40, _hero_bob)
	else:
		_animate_limbs(_hero_limbs, 0.0, t)

	# Update all 16 named NPCs
	for n in gs.npcs:
		var nid: String = String(n["id"])
		if not _npc_nodes.has(nid):
			continue
		var entry: Dictionary = _npc_nodes[nid]
		var root: Node3D = entry["root"]
		var ci: int = gs.find_car_idx(n["car"])
		var vis: bool = (not is_follow) or abs(ci - active_car) <= 1
		root.visible = vis
		if not vis:
			continue
		var s: Dictionary = track.sample(float(n["x"]))
		var ny: float = GameData.deck_base_y(int(n["floor"]))
		var yaw: float = 0.0 if float(n["dir"]) >= 0.0 else PI
		root.transform = Transform3D((s["basis"] as Basis) * Basis(Vector3.UP, -yaw), (s["pos"] as Vector3) + (s["up"] as Vector3) * ny + (s["right"] as Vector3) * float(n["z"]))
		var paused_n: bool = float(n["pause_t"]) > 0.0
		_animate_limbs(entry["limbs"], 0.0 if paused_n else 0.34, float(n["phase"]))
		var dist_to_player: float = absf(float(n["x"]) - gs.player_x)
		(entry["label"] as Label3D).visible = (dist_to_player < 16.0 and int(n["floor"]) == gs.floor_idx)

	# Update crowd members
	for item in _crowd_items:
		var ci: int = int(item["car_idx"])
		var root: Node3D = item["root"]
		var vis: bool = (not is_follow) or abs(ci - active_car) <= 1
		root.visible = vis
		if not vis:
			continue
		var ph: float = t * float(item["speed"]) + float(item["phase"])
		var u_wave: float = 0.5 + 0.5 * sin(ph)
		var dir_sgn: float = 1.0 if cos(ph) >= 0.0 else -1.0
		var fx: float = lerpf(float(item["min_fx"]), float(item["max_fx"]), u_wave)
		var wx: float = float(ci) * GameData.CAR_LEN + fx * GameData.CAR_LEN
		var s: Dictionary = track.sample(wx)
		var cy: float = GameData.deck_base_y(int(item["floor"]))
		var yaw: float = 0.0 if dir_sgn >= 0.0 else PI
		root.transform = Transform3D((s["basis"] as Basis) * Basis(Vector3.UP, -yaw), (s["pos"] as Vector3) + (s["up"] as Vector3) * cy + (s["right"] as Vector3) * float(item["z"]))
		_animate_limbs(item["limbs"], 0.28, ph * 10.0)
