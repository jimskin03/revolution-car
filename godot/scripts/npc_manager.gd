class_name NpcManager
extends Node3D

# Loads commander.glb + all 16 named NPC GLBs + background crowd matching CAR_CROWD
# density gradient across all 10 carriages, animated along the curved rail spline.

var _hero_node: Node3D
var _hero_limbs: Dictionary = {}
var _hero_lantern_pos: Vector3 = Vector3.ZERO
var _hero_bob: float = 0.0

var _npc_nodes: Dictionary = {} # npc_id -> {root, limbs, label}
var _crowd_items: Array[Dictionary] = []


func _ready() -> void:
	_build_hero()
	_build_named_npcs()
	_build_crowd()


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


func _tint_character(root: Node, coat_hex: String) -> void:
	var c := Color(coat_hex)
	var stack: Array[Node] = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			var mat: Material = mi.get_active_material(0)
			if mat != null and "coat" in mat.resource_name.to_lower():
				var dup := StandardMaterial3D.new()
				dup.albedo_color = c
				dup.roughness = 0.78
				mi.material_override = dup
		for ch in n.get_children():
			stack.append(ch)


func _build_hero() -> void:
	_hero_node = Node3D.new()
	_hero_node.name = "Commander"
	var model := _load_glb("res://models/characters/commander.glb")
	_hero_node.add_child(model)
	_find_limbs(model, _hero_limbs)

	# Handheld glowing brass lantern prop
	var lantern := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.16, 0.28, 0.16)
	var lmat := StandardMaterial3D.new()
	lmat.albedo_color = Color(1.0, 0.85, 0.55)
	lmat.emission_enabled = true
	lmat.emission = Color(1.0, 0.70, 0.28)
	lmat.emission_energy_multiplier = 2.6
	lantern.mesh = bm
	lantern.material_override = lmat
	lantern.position = Vector3(0.32, 0.92, 0.34)
	_hero_node.add_child(lantern)
	add_child(_hero_node)


func _build_named_npcs() -> void:
	for d in GameData.NPC_DEFS:
		var nid: String = String(d["id"])
		var root := Node3D.new()
		root.name = "NPC_%s" % nid
		var model := _load_glb("res://models/characters/%s.glb" % nid)
		root.add_child(model)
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
			var model := _load_glb("res://models/characters/sef.glb")
			_tint_character(model, String(sp["coat"]))
			model.scale = Vector3.ONE * float(sp["scale"])
			root.add_child(model)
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
		(limbs["Pelvis"] as Node3D).position.y = 0.68 + absf(sin(phase)) * walk_amp * 0.06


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
