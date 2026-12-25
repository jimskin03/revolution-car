class_name MeridianWorldGenerator
extends Node3D

# Adapted from SummerEngine/template-3d-procedural-road-world/scripts/world_generator.gd
# Endless Snowpiercer glacial rail corridor with dynamic sculpted canyon terrain,
# viaducts, avalanche tunnels, buried frozen ruins, 7 continent landmarks,
# fog-swallowed panorama cylinders, and window-visible turbulence VFX.

const RIBBON_SEGS: int = 240
const RIBBON_U_MIN: float = -860.0
const RIBBON_U_MAX: float = 1540.0
const TERRAIN_SEGS_U: int = 112
const TERRAIN_SEGS_Z: int = 16
const TERRAIN_HALF_W: float = 1800.0

const SLEEPER_COUNT: int = 540
const PIER_COUNT: int = 72
const CATENARY_COUNT: int = 84
const RETAINING_COUNT: int = 88
const PYLON_COUNT: int = 16
const TUNNEL_ARCH_COUNT: int = 34
const GANTRY_COUNT: int = 18
const PROP_SPAN_X: float = 2200.0
const PROPS_PER_CONTINENT: int = 240

const CONTINENT_PROP_POOLS: Dictionary = {
	"europe": [
		"cc0_building_a", "cc0_building_b", "cc0_building_c", "cc0_gothic_tower",
		"cc0_castle_base", "cc0_stone_arch_bridge", "cc0_bridge_stone", "cc0_snow_pine_a",
		"cc0_snow_pine_b", "cc0_ruined_column", "cc0_pylon_light", "cc0_snow_bunker",
		"cc0_abandoned_carriage",
	],
	"asia": [
		"cc0_skyscraper_a", "cc0_skyscraper_b", "cc0_skyscraper_c", "cc0_crane",
		"cc0_gothic_tower", "cc0_mesa_tall", "cc0_cliff_large", "cc0_cargo_ship_a",
		"cc0_container_a", "cc0_container_b", "cc0_pine_tall", "cc0_snow_pine_a",
		"cc0_pylon_light",
	],
	"africa": [
		"cc0_obelisk", "cc0_ruined_column", "cc0_silo_large", "cc0_silo_small",
		"cc0_water_tower", "cc0_acacia_dead", "cc0_mesa_tall", "cc0_red_rock",
		"cc0_cliff_large", "cc0_factory_a", "cc0_crane",
	],
	"north_america": [
		"cc0_house_a", "cc0_house_b", "cc0_house_c", "cc0_road_bridge",
		"cc0_bridge_pillar", "cc0_highway_sign", "cc0_pylon_light", "cc0_pine_tall",
		"cc0_snow_pine_b", "cc0_skyscraper_a", "cc0_skyscraper_b", "cc0_silo_large",
		"cc0_water_tower", "cc0_factory_a", "cc0_abandoned_carriage",
	],
	"south_america": [
		"cc0_mesa_tall", "cc0_cliff_large", "cc0_terrace_steps", "cc0_tree_skeleton",
		"cc0_palm_tall", "cc0_bridge_stone", "cc0_stone_arch_bridge", "cc0_road_bridge",
		"cc0_ruined_column", "cc0_snow_pine_a",
	],
	"oceania": [
		"cc0_cargo_ship_a", "cc0_cargo_ship_b", "cc0_shipwreck", "cc0_harbour_dock",
		"cc0_container_a", "cc0_container_b", "cc0_mesa_tall", "cc0_red_rock",
		"cc0_palm_tall", "cc0_crane", "cc0_ice_crystal", "cc0_silo_small",
		"cc0_water_tower", "cc0_cliff_large",
	],
	"antarctica": [
		"cc0_ice_crystal", "cc0_snow_pile", "cc0_research_dome", "cc0_satellite_dish",
		"cc0_snow_bunker", "cc0_shipwreck", "cc0_cliff_large", "cc0_crane",
	],
}

const PROP_HEIGHT_RANGE: Dictionary = {
	"cc0_building_a": [22.0, 36.0], "cc0_building_b": [22.0, 36.0], "cc0_building_c": [18.0, 30.0],
	"cc0_skyscraper_a": [42.0, 68.0], "cc0_skyscraper_b": [50.0, 82.0], "cc0_skyscraper_c": [46.0, 74.0],
	"cc0_factory_a": [16.0, 26.0], "cc0_silo_large": [16.0, 24.0], "cc0_silo_small": [10.0, 16.0],
	"cc0_water_tower": [18.0, 26.0], "cc0_container_a": [5.0, 7.5], "cc0_container_b": [5.0, 7.5],
	"cc0_crane": [24.0, 36.0],
	"cc0_house_a": [9.0, 13.0], "cc0_house_b": [10.0, 15.0], "cc0_house_c": [9.5, 14.0],
	"cc0_road_bridge": [11.0, 16.0], "cc0_bridge_pillar": [16.0, 24.0], "cc0_highway_sign": [9.0, 12.0],
	"cc0_pylon_light": [11.0, 15.0],
	"cc0_gothic_tower": [28.0, 46.0], "cc0_castle_base": [18.0, 28.0], "cc0_stone_arch_bridge": [14.0, 22.0],
	"cc0_ruin_column_tall": [16.0, 26.0], "cc0_abandoned_carriage": [4.8, 6.2], "cc0_broken_track": [1.8, 2.6],
	"cc0_snow_pine_a": [11.0, 20.0], "cc0_snow_pine_b": [12.0, 21.0], "cc0_snow_bunker": [7.0, 11.0],
	"cc0_snow_pile": [4.0, 8.5],
	"cc0_pine_tall": [13.0, 23.0], "cc0_acacia_dead": [11.0, 18.0], "cc0_palm_tall": [12.0, 20.0],
	"cc0_tree_skeleton": [9.0, 15.0], "cc0_obelisk": [22.0, 34.0], "cc0_ruined_column": [10.0, 18.0],
	"cc0_bridge_stone": [10.0, 16.0], "cc0_cliff_large": [24.0, 48.0], "cc0_terrace_steps": [16.0, 30.0],
	"cc0_mesa_tall": [28.0, 56.0], "cc0_red_rock": [18.0, 34.0],
	"cc0_cargo_ship_a": [16.0, 24.0], "cc0_cargo_ship_b": [16.0, 24.0], "cc0_shipwreck": [22.0, 32.0],
	"cc0_harbour_dock": [9.0, 14.0],
	"cc0_ice_crystal": [16.0, 34.0], "cc0_research_dome": [16.0, 24.0], "cc0_satellite_dish": [14.0, 22.0],
}

const TURB_BOULDER_COUNT: int = 30
const TURB_PLUME_COUNT: int = 16

var _sky_pivot: Node3D
var _far_cyl: MeshInstance3D
var _far_mat: ShaderMaterial
var _mid_cyl: MeshInstance3D
var _mid_mat: ShaderMaterial
var _far_tex_cache: Dictionary = {}
var _last_far_biome: String = ""

var _terrain_left_mi: MeshInstance3D
var _terrain_right_mi: MeshInstance3D
var _terrain_left_mesh: ArrayMesh
var _terrain_right_mesh: ArrayMesh
var _ballast_mi: MeshInstance3D
var _ballast_mesh: ArrayMesh
var _rails_mi: MeshInstance3D
var _rails_mesh: ArrayMesh
var _girders_mi: MeshInstance3D
var _girders_mesh: ArrayMesh

var _sleepers_mm: MultiMeshInstance3D
var _piers_mm: MultiMeshInstance3D
var _catenary_mm: MultiMeshInstance3D
var _retaining_mm: MultiMeshInstance3D

var _bridge_pylons: Array[Node3D] = []
var _tunnel_arches: Array[Node3D] = []
var _gantries: Array[Node3D] = []
var _prop_root: Node3D
var _continent_prop_groups: Dictionary = {} # continent_id -> Node3D
var _continent_mm_data: Dictionary = {} # continent_id -> Array[Dictionary] {parts, slots}
var _last_prop_biome: String = ""
var _landmarks: Dictionary = {}
var _ground_base_color: Color = Color8(136, 156, 176)

# Window-visible turbulence VFX pool (zero extra lights)
var _turb_group: Node3D
var _turb_boulders: Array[Dictionary] = []
var _turb_boulder_mat: StandardMaterial3D
var _turb_plumes: Array[Dictionary] = []
var _turb_plume_mat: StandardMaterial3D

var _spindrift_tex: Texture2D
var _terrain_mat: StandardMaterial3D


func _seeded(n: float) -> float:
	var x: float = sin(n * 127.1 + 311.7) * 43758.5453123
	return x - floor(x)


func _ready() -> void:
	_spindrift_tex = _make_soft_disc_tex()
	_build_sky_cylinders()
	_build_abyss_floor()
	_build_ribbons_and_terrain()
	_build_multimesh_props()
	_build_portals_and_gantries()
	_build_mid_ruins()
	_build_landmarks()
	_build_turbulence_vfx()


func _make_soft_disc_tex() -> ImageTexture:
	var size: int = 64
	var img := Image.create(size, size, false, Image.FORMAT_RGBA8)
	var half: float = float(size) * 0.5
	for y in range(size):
		for x in range(size):
			var d: float = Vector2(x + 0.5 - half, y + 0.5 - half).length() / half
			var a: float = clampf(1.0 - d, 0.0, 1.0)
			a = a * a * 0.62
			img.set_pixel(x, y, Color(0.86, 0.92, 0.98, a))
	return ImageTexture.create_from_image(img)


func _make_fog_cyl_shader(opacity: float, repeat_x: float, is_mid: bool) -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = """
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_front;

uniform sampler2D u_map : source_color, filter_linear;
uniform float u_has_map = 0.0;
uniform float u_offset_x = 0.0;
uniform float u_repeat_x = 3.0;
uniform vec3 u_fog_color = vec3(0.27, 0.35, 0.43);
uniform float u_fog_mix = 0.58;
uniform float u_opacity = 0.90;
uniform float u_is_mid = 0.0;

void fragment() {
	if (u_has_map < 0.5) {
		discard;
	}
	vec2 suv = vec2(fract(UV.x * u_repeat_x + u_offset_x), UV.y);
	vec4 tex = texture(u_map, suv);
	float bottom_fade = smoothstep(0.0, 0.22, UV.y);
	float top_fade = 1.0 - smoothstep(0.72, 1.0, UV.y);
	float mask = u_is_mid > 0.5 ? tex.a : 1.0;
	float alpha = mask * bottom_fade * top_fade * u_opacity;
	if (alpha < 0.02) {
		discard;
	}
	float lum = dot(tex.rgb, vec3(0.299, 0.587, 0.114));
	vec3 cold = mix(tex.rgb, vec3(lum) * vec3(0.84, 0.94, 1.05), 0.36);
	vec3 col = mix(cold, u_fog_color, clamp(u_fog_mix + (1.0 - UV.y) * 0.24, 0.0, 0.94));
	ALBEDO = col;
	ALPHA = alpha;
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("u_repeat_x", repeat_x)
	mat.set_shader_parameter("u_opacity", opacity)
	mat.set_shader_parameter("u_fog_mix", 0.50 if is_mid else 0.60)
	mat.set_shader_parameter("u_is_mid", 1.0 if is_mid else 0.0)
	return mat


func _build_sky_cylinders() -> void:
	_sky_pivot = Node3D.new()
	_sky_pivot.name = "HorizonCylinders"
	_sky_pivot.position = Vector3(GameData.TRAIN_TOTAL_LEN * 0.5, 0.0, 0.0)
	add_child(_sky_pivot)

	var far_mesh := CylinderMesh.new()
	far_mesh.top_radius = 2600.0
	far_mesh.bottom_radius = 2600.0
	far_mesh.height = 960.0
	far_mesh.radial_segments = 42
	far_mesh.cap_top = false
	far_mesh.cap_bottom = false
	_far_mat = _make_fog_cyl_shader(0.90, 3.0, false)
	_far_cyl = MeshInstance3D.new()
	_far_cyl.mesh = far_mesh
	_far_cyl.material_override = _far_mat
	_far_cyl.position.y = 210.0
	_far_cyl.extra_cull_margin = 4000.0
	_far_cyl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_sky_pivot.add_child(_far_cyl)

	var mid_mesh := CylinderMesh.new()
	mid_mesh.top_radius = 1550.0
	mid_mesh.bottom_radius = 1550.0
	mid_mesh.height = 540.0
	mid_mesh.radial_segments = 42
	mid_mesh.cap_top = false
	mid_mesh.cap_bottom = false
	_mid_mat = _make_fog_cyl_shader(0.80, 4.0, true)
	_mid_cyl = MeshInstance3D.new()
	_mid_cyl.mesh = mid_mesh
	_mid_cyl.material_override = _mid_mat
	_mid_cyl.position.y = 95.0
	_mid_cyl.extra_cull_margin = 4000.0
	_mid_cyl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_sky_pivot.add_child(_mid_cyl)

	for cid in GameData.CONTINENT_ORDER:
		var path: String = "res://assets/biomes/%s-far.png" % cid
		if ResourceLoader.exists(path):
			_far_tex_cache[cid] = load(path)
	if _far_tex_cache.has("europe"):
		_far_mat.set_shader_parameter("u_map", _far_tex_cache["europe"])
		_far_mat.set_shader_parameter("u_has_map", 1.0)
		_last_far_biome = "europe"
	var mid_path: String = "res://assets/biomes/apoc-midlayer.png"
	if ResourceLoader.exists(mid_path):
		_mid_mat.set_shader_parameter("u_map", load(mid_path))
		_mid_mat.set_shader_parameter("u_has_map", 1.0)


func _build_abyss_floor() -> void:
	var abyss := MeshInstance3D.new()
	abyss.name = "PolarAbyss"
	var p := PlaneMesh.new()
	p.size = Vector2(7600.0, 6400.0)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color8(22, 36, 51)
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	abyss.mesh = p
	abyss.material_override = m
	abyss.position = Vector3(GameData.TRAIN_TOTAL_LEN * 0.5, -110.0, 0.0)
	add_child(abyss)


func _build_ribbons_and_terrain() -> void:
	_terrain_mat = StandardMaterial3D.new()
	_terrain_mat.vertex_color_use_as_albedo = true
	_terrain_mat.roughness = 0.78
	_terrain_mat.metallic = 0.05
	_terrain_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	_terrain_left_mesh = ArrayMesh.new()
	_terrain_right_mesh = ArrayMesh.new()
	_terrain_left_mi = MeshInstance3D.new()
	_terrain_left_mi.mesh = _terrain_left_mesh
	_terrain_left_mi.material_override = _terrain_mat
	_terrain_left_mi.extra_cull_margin = 4000.0
	_terrain_right_mi = MeshInstance3D.new()
	_terrain_right_mi.mesh = _terrain_right_mesh
	_terrain_right_mi.material_override = _terrain_mat
	_terrain_right_mi.extra_cull_margin = 4000.0
	add_child(_terrain_left_mi)
	add_child(_terrain_right_mi)

	var ballast_mat := StandardMaterial3D.new()
	ballast_mat.albedo_color = Color8(38, 48, 59)
	ballast_mat.roughness = 0.95
	ballast_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_ballast_mesh = ArrayMesh.new()
	_ballast_mi = MeshInstance3D.new()
	_ballast_mi.mesh = _ballast_mesh
	_ballast_mi.material_override = ballast_mat
	_ballast_mi.extra_cull_margin = 4000.0
	add_child(_ballast_mi)

	var rail_mat := StandardMaterial3D.new()
	rail_mat.albedo_color = Color8(120, 138, 155)
	rail_mat.metallic = 0.85
	rail_mat.roughness = 0.30
	rail_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_rails_mesh = ArrayMesh.new()
	_rails_mi = MeshInstance3D.new()
	_rails_mi.mesh = _rails_mesh
	_rails_mi.material_override = rail_mat
	_rails_mi.extra_cull_margin = 4000.0
	add_child(_rails_mi)

	var girder_mat := StandardMaterial3D.new()
	girder_mat.albedo_color = Color8(46, 57, 69)
	girder_mat.metallic = 0.72
	girder_mat.roughness = 0.60
	girder_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_girders_mesh = ArrayMesh.new()
	_girders_mi = MeshInstance3D.new()
	_girders_mi.mesh = _girders_mesh
	_girders_mi.material_override = girder_mat
	_girders_mi.extra_cull_margin = 4000.0
	add_child(_girders_mi)


func _make_mm(mesh: Mesh, count: int, mat: Material, node_name: String) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.instance_count = count
	mm.mesh = mesh
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.material_override = mat
	mmi.extra_cull_margin = 4000.0
	add_child(mmi)
	return mmi


func _build_multimesh_props() -> void:
	var sl_box := BoxMesh.new()
	sl_box.size = Vector3(0.36, 0.14, 4.4)
	var sl_mat := StandardMaterial3D.new()
	sl_mat.albedo_color = Color8(32, 38, 46)
	sl_mat.roughness = 0.92
	_sleepers_mm = _make_mm(sl_box, SLEEPER_COUNT, sl_mat, "Sleepers")

	var pier_box := BoxMesh.new()
	pier_box.size = Vector3(2.8, 110.0, 8.2)
	var pier_mat := StandardMaterial3D.new()
	pier_mat.albedo_color = Color8(40, 50, 62)
	pier_mat.roughness = 0.78
	pier_mat.metallic = 0.42
	_piers_mm = _make_mm(pier_box, PIER_COUNT, pier_mat, "ViaductPiers")

	var cat_box := BoxMesh.new()
	cat_box.size = Vector3(0.32, 11.4, 0.34)
	var cat_mat := StandardMaterial3D.new()
	cat_mat.albedo_color = Color8(48, 60, 72)
	cat_mat.roughness = 0.58
	cat_mat.metallic = 0.74
	_catenary_mm = _make_mm(cat_box, CATENARY_COUNT, cat_mat, "CatenaryPylons")

	var wall_box := BoxMesh.new()
	wall_box.size = Vector3(11.5, 4.8, 1.8)
	var wall_mat := StandardMaterial3D.new()
	wall_mat.albedo_color = Color8(58, 72, 86)
	wall_mat.roughness = 0.90
	wall_mat.metallic = 0.14
	_retaining_mm = _make_mm(wall_box, RETAINING_COUNT, wall_mat, "RetainingWalls")


func _load_glb(path: String) -> Node3D:
	if not ResourceLoader.exists(path):
		return Node3D.new()
	var packed: PackedScene = load(path) as PackedScene
	if packed == null:
		return Node3D.new()
	var inst: Node = packed.instantiate()
	if inst is Node3D:
		return inst as Node3D
	var wrapper := Node3D.new()
	wrapper.add_child(inst)
	return wrapper


func _build_portals_and_gantries() -> void:
	for i in range(PYLON_COUNT):
		var pylon := _load_glb("res://models/biomes/apoc_bridge_pylon.glb")
		pylon.visible = false
		var foot := MeshInstance3D.new()
		var fb := BoxMesh.new()
		fb.size = Vector3(5.8, 66.0, 18.0)
		var fm := StandardMaterial3D.new()
		fm.albedo_color = Color8(32, 41, 51)
		foot.mesh = fb
		foot.material_override = fm
		foot.position.y = -34.2
		pylon.add_child(foot)
		add_child(pylon)
		_bridge_pylons.append(pylon)

	for i in range(TUNNEL_ARCH_COUNT):
		var arch := _load_glb("res://models/biomes/apoc_tunnel_arch.glb")
		arch.scale = Vector3(1.0, 1.32, 1.38)
		arch.visible = false
		var pier := MeshInstance3D.new()
		var pb := BoxMesh.new()
		pb.size = Vector3(13.2, 66.0, 17.5)
		var pm := StandardMaterial3D.new()
		pm.albedo_color = Color8(30, 40, 50)
		pier.mesh = pb
		pier.material_override = pm
		pier.position.y = -34.2
		arch.add_child(pier)
		add_child(arch)
		_tunnel_arches.append(arch)

	var steel_mat := StandardMaterial3D.new()
	steel_mat.albedo_color = Color8(42, 52, 64)
	steel_mat.metallic = 0.76
	steel_mat.roughness = 0.56
	var lamp_warm := StandardMaterial3D.new()
	lamp_warm.albedo_color = Color8(255, 190, 92)
	lamp_warm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var lamp_cool := StandardMaterial3D.new()
	lamp_cool.albedo_color = Color8(158, 212, 234)
	lamp_cool.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	for _i in range(GANTRY_COUNT):
		var g := Node3D.new()
		for sz in [-6.8, 6.8]:
			var post := MeshInstance3D.new()
			var pm := BoxMesh.new()
			pm.size = Vector3(0.42, 13.4, 0.42)
			post.mesh = pm
			post.material_override = steel_mat
			post.position = Vector3(0.0, 6.0, sz)
			g.add_child(post)
		var beam := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.66, 0.76, 14.4)
		beam.mesh = bm
		beam.material_override = steel_mat
		beam.position = Vector3(0.0, 12.6, 0.0)
		g.add_child(beam)
		for pair in [[-1.8, lamp_warm], [1.8, lamp_cool]]:
			var b := MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = 0.19
			b.mesh = sm
			b.material_override = pair[1]
			b.position = Vector3(-0.42, 12.0, float(pair[0]))
			g.add_child(b)
		g.visible = false
		add_child(g)
		_gantries.append(g)


func _extract_frosted_mesh_parts(prop_id: String) -> Dictionary:
	var path: String = "res://models/biomes/cc0/%s.glb" % prop_id
	var parts: Array[Dictionary] = []
	var temp := _load_glb(path)
	var aabb: AABB = _compute_local_aabb(temp)
	var min_y: float = aabb.position.y
	var height: float = maxf(aabb.size.y, 0.05)
	var ctr: Vector3 = aabb.get_center()
	var horiz_r: float = 0.5 * Vector2(aabb.size.x, aabb.size.z).length()
	var center_xf := Transform3D(Basis.IDENTITY, Vector3(-ctr.x, 0.0, -ctr.z))

	var stack: Array = [[temp, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var n: Node = item[0]
		var xf: Transform3D = item[1]
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			if mi.mesh != null:
				var src_mesh: Mesh = mi.mesh
				var dup_mesh: Mesh = src_mesh.duplicate() as Mesh
				for si in range(dup_mesh.get_surface_count()):
					var orig_mat: Material = mi.get_active_material(si)
					var new_mat := StandardMaterial3D.new()
					new_mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
					new_mat.roughness = 0.80
					new_mat.metallic = 0.12
					if orig_mat is BaseMaterial3D:
						var bm := orig_mat as BaseMaterial3D
						if bm.albedo_texture != null:
							new_mat.albedo_texture = bm.albedo_texture
						new_mat.albedo_color = bm.albedo_color.lerp(Color8(168, 188, 208), 0.42)
						new_mat.roughness = maxf(bm.roughness, 0.72)
						new_mat.metallic = minf(bm.metallic, 0.35)
					else:
						new_mat.albedo_color = Color8(138, 158, 178)
					if dup_mesh is ArrayMesh:
						(dup_mesh as ArrayMesh).surface_set_material(si, new_mat)
				parts.append({"mesh": dup_mesh, "local_xf": center_xf * xf})
		for ch in n.get_children():
			if ch is Node3D:
				stack.append([ch, xf * (ch as Node3D).transform])
	temp.free()
	return {"parts": parts, "min_y": min_y, "height": height, "horiz_r": horiz_r}


func _build_mid_ruins() -> void:
	_prop_root = Node3D.new()
	_prop_root.name = "ContinentProps"
	add_child(_prop_root)

	# Cache extracted & frosted mesh parts per CC0 prop ID
	var mesh_cache: Dictionary = {}
	for cid in GameData.CONTINENT_ORDER:
		var pool: Array = CONTINENT_PROP_POOLS.get(cid, [])
		for pid_v in pool:
			var pid: String = String(pid_v)
			if not mesh_cache.has(pid):
				mesh_cache[pid] = _extract_frosted_mesh_parts(pid)

	# Build per-continent MultiMeshInstance3D groups with 3-band deterministic slots
	for c_idx in range(GameData.CONTINENT_ORDER.size()):
		var cid: String = GameData.CONTINENT_ORDER[c_idx]
		var pool: Array = CONTINENT_PROP_POOLS.get(cid, [])
		if pool.is_empty():
			continue
		var grp := Node3D.new()
		grp.name = "Props_%s" % cid
		grp.visible = (cid == "europe")
		_prop_root.add_child(grp)
		_continent_prop_groups[cid] = grp

		var buckets: Dictionary = {}
		for i in range(PROPS_PER_CONTINENT):
			var seed_base: float = float(c_idx) * 211.0 + float(i) * 31.7
			var pid: String = String(pool[i % pool.size()])
			var band_roll: float = _seeded(seed_base + 1.0)
			var dist_z: float
			var band_scale: float = 1.0
			if band_roll < 0.25:
				# Band 1: Near trackside ruins (48-138m) — clear of wide buildings
				dist_z = 48.0 + _seeded(seed_base + 2.0) * 90.0
				band_scale = 0.90
			elif band_roll < 0.55:
				# Band 2: Mid valley ruins (110-320m)
				dist_z = 110.0 + _seeded(seed_base + 2.0) * 210.0
				band_scale = 1.25
			elif band_roll < 0.80:
				# Band 3: Far skyline / ridges (320-720m)
				dist_z = 320.0 + _seeded(seed_base + 2.0) * 400.0
				band_scale = 1.85
			else:
				# Band 4: Distant colossal vista (720-1350m)
				dist_z = 720.0 + _seeded(seed_base + 2.0) * 630.0
				band_scale = 2.65

			var hr: Array = PROP_HEIGHT_RANGE.get(pid, [14.0, 26.0])
			var target_h: float = lerpf(float(hr[0]), float(hr[1]), _seeded(seed_base + 3.0)) * band_scale
			var meta: Dictionary = mesh_cache[pid]
			var norm_s: float = target_h / float(meta["height"])
			var world_r: float = float(meta["horiz_r"]) * norm_s
			var min_safe_z: float = 24.0 + world_r * 1.15
			dist_z = maxf(dist_z, min_safe_z)
			var slot := {
				"base_x": (float(i) / float(PROPS_PER_CONTINENT)) * PROP_SPAN_X - 800.0 + (_seeded(seed_base + 4.0) - 0.5) * 32.0,
				"side": -1.0 if (i % 2 == 0) else 1.0,
				"dist_z": dist_z,
				"min_safe_z": min_safe_z,
				"world_r": world_r,
				"scale": norm_s,
				"min_y_off": -float(meta["min_y"]) * norm_s - 2.4,
				"yaw": _seeded(seed_base + 5.0) * TAU,
			}
			if not buckets.has(pid):
				buckets[pid] = []
			(buckets[pid] as Array).append(slot)

		var entries: Array[Dictionary] = []
		for pid in buckets.keys():
			var slots: Array = buckets[pid]
			var meta: Dictionary = mesh_cache[pid]
			var mm_parts: Array[Dictionary] = []
			for part in meta["parts"]:
				var mm := MultiMesh.new()
				mm.transform_format = MultiMesh.TRANSFORM_3D
				mm.instance_count = slots.size()
				mm.mesh = part["mesh"]
				var mmi := MultiMeshInstance3D.new()
				mmi.multimesh = mm
				mmi.extra_cull_margin = 4000.0
				mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				grp.add_child(mmi)
				mm_parts.append({"mm": mm, "local_xf": part["local_xf"]})
			entries.append({"parts": mm_parts, "slots": slots})
		_continent_mm_data[cid] = entries
	_last_prop_biome = "europe"


func _compute_local_aabb(node: Node3D) -> AABB:
	var has_box: bool = false
	var acc := AABB()
	var stack: Array = [[node, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var n: Node = item[0]
		var xf: Transform3D = item[1]
		if n is MeshInstance3D:
			var mi: MeshInstance3D = n as MeshInstance3D
			var b: AABB = mi.get_aabb()
			var wb: AABB = xf * b
			acc = wb if not has_box else acc.merge(wb)
			has_box = true
		for ch in n.get_children():
			if ch is Node3D:
				stack.append([ch, xf * (ch as Node3D).transform])
	return acc if has_box else AABB(Vector3(-1, 0, -1), Vector3(2, 2, 2))


func _build_landmarks() -> void:
	var plinth_mat := StandardMaterial3D.new()
	plinth_mat.albedo_color = Color8(58, 76, 94)
	plinth_mat.roughness = 0.94

	for cid in GameData.CONTINENT_ORDER:
		var cfg: Dictionary = GameData.CONTINENTS[cid]
		var wrapper := Node3D.new()
		wrapper.name = "Landmark_%s" % cid
		var mesh := _load_glb("res://models/biomes/%s.glb" % cfg["landmark_asset_id"])
		var box: AABB = _compute_local_aabb(mesh)
		var norm: float = (float(cfg["landmark_scale"]) * 1.45) / maxf(box.size.y, 0.01)
		mesh.scale = Vector3.ONE * norm
		mesh.position.y = -box.position.y * norm
		var plinth := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 42.0
		cyl.bottom_radius = 74.0
		cyl.height = 110.0
		cyl.radial_segments = 11
		plinth.mesh = cyl
		plinth.material_override = plinth_mat
		plinth.position.y = -55.0
		wrapper.add_child(plinth)
		wrapper.add_child(mesh)
		wrapper.visible = false
		add_child(wrapper)
		_landmarks[cid] = wrapper


func _build_turbulence_vfx() -> void:
	_turb_group = Node3D.new()
	_turb_group.name = "TurbulenceVFX"
	_turb_group.visible = false
	add_child(_turb_group)

	_turb_boulder_mat = StandardMaterial3D.new()
	_turb_boulder_mat.albedo_color = Color8(194, 213, 230)
	_turb_boulder_mat.roughness = 0.80
	var b_mesh := SphereMesh.new()
	b_mesh.radius = 0.62
	b_mesh.height = 1.15
	b_mesh.radial_segments = 5
	b_mesh.rings = 3

	for i in range(TURB_BOULDER_COUNT):
		var mi := MeshInstance3D.new()
		mi.mesh = b_mesh
		mi.material_override = _turb_boulder_mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_turb_group.add_child(mi)
		_turb_boulders.append({
			"node": mi,
			"phase": _seeded(i * 37.0 + 1.0),
			"ratio": _seeded(i * 37.0 + 5.0),
			"side": 1.0 if i % 2 == 0 else -1.0,
			"size": 0.45 + _seeded(i * 37.0 + 9.0) * 1.05,
			"speed": 0.65 + _seeded(i * 37.0 + 13.0) * 0.85,
			"spin": Vector3(1.2 + _seeded(i * 19.0 + 1.0) * 2.5, 1.0 + _seeded(i * 19.0 + 3.0) * 2.2, 0.9 + _seeded(i * 19.0 + 7.0) * 2.0),
		})

	_turb_plume_mat = StandardMaterial3D.new()
	_turb_plume_mat.albedo_texture = _spindrift_tex
	_turb_plume_mat.albedo_color = Color8(220, 232, 244)
	_turb_plume_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_turb_plume_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_turb_plume_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_turb_plume_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	var p_mesh := QuadMesh.new()
	p_mesh.size = Vector2(10.5, 5.2)

	for i in range(TURB_PLUME_COUNT):
		var mi := MeshInstance3D.new()
		mi.mesh = p_mesh
		mi.material_override = _turb_plume_mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_turb_group.add_child(mi)
		_turb_plumes.append({
			"node": mi,
			"phase": _seeded(i * 41.0 + 2.0),
			"ratio": _seeded(i * 41.0 + 6.0),
			"side": 1.0 if i % 2 == 0 else -1.0,
			"speed": 0.55 + _seeded(i * 41.0 + 11.0) * 0.72,
			"scale": 0.75 + _seeded(i * 41.0 + 17.0) * 0.85,
		})


func terrain_height_at(s: Dictionary, side: float, abs_z: float) -> float:
	var w_bridge: float = maxf(float(s["bridge_w"]), float(s["trestle_w"]))
	var canyon_w: float = float(s.get("canyon_w", 0.0))
	var tz: float = clampf((abs_z - 5.2) / (TERRAIN_HALF_W - 5.2), 0.0, 1.0)
	var ws: float = float(s["world_s"])
	var ridge: float = sin(ws * 0.038 + side * 1.4 + abs_z * 0.045) * 9.0 \
		+ cos(ws * 0.085 - abs_z * 0.072) * 4.6 \
		+ sin(ws * 0.017 + side * 2.1) * 12.0
	var dist_mtn: float = pow(tz, 1.35) * (
		sin(ws * 0.009 + abs_z * 0.011 + side * 1.7) * 58.0
		+ cos(ws * 0.019 - abs_z * 0.016) * 34.0
		+ 48.0
	)
	var chasm_h: float = -98.0 + ridge * 0.65 * tz + dist_mtn * 0.45
	var sm: float = float(s["cliff_side"]) * side
	var cliff_f: float = maxf(0.0, sm)
	var val_f: float = maxf(0.0, -sm)
	var cliff_h: float = pow(tz, 0.72) * float(s["cliff_height"]) * (0.65 + 0.55 * (0.5 + 0.5 * sin(ws * 0.029)))
	var val_h: float = -pow(tz, 0.65) * float(s["valley_depth"])
	var canyon_wall: float = canyon_w * pow(clampf((abs_z - 12.0) / 140.0, 0.0, 1.0), 0.58) * (78.0 + absf(ridge) * 1.2)
	var normal_h: float = -1.05 + cliff_f * cliff_h + val_f * val_h + canyon_wall + pow(tz, 0.85) * ridge * 1.4 + dist_mtn + (pow(tz, 1.25) * 16.0 if absf(sm) < 0.2 else 0.0)
	var edge_drop: float = clampf((abs_z - 4.8) / 18.0, 0.0, 1.0)
	return lerpf(normal_h, chasm_h, w_bridge * pow(edge_drop, 0.55))


func _rebuild_ribbon_mesh(mesh: ArrayMesh, track: TrackSpline, mode: String) -> void:
	mesh.clear_surfaces()
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var idxs := PackedInt32Array()

	if mode == "ballast":
		for i in range(RIBBON_SEGS + 1):
			var u: float = lerpf(RIBBON_U_MIN, RIBBON_U_MAX, float(i) / float(RIBBON_SEGS))
			var s: Dictionary = track.sample(u)
			var w_brg: float = maxf(float(s["bridge_w"]), float(s["trestle_w"]))
			var hw: float = lerpf(4.4, 3.6, w_brg)
			var p: Vector3 = s["pos"]
			var r: Vector3 = s["right"]
			var up: Vector3 = s["up"]
			verts.append(p - r * hw - up * 0.88)
			verts.append(p + r * hw - up * 0.88)
			norms.append(up)
			norms.append(up)
			if i < RIBBON_SEGS:
				var a: int = i * 2
				idxs.append(a); idxs.append(a + 2); idxs.append(a + 1)
				idxs.append(a + 1); idxs.append(a + 2); idxs.append(a + 3)
	else:
		var is_rail: bool = (mode == "rails")
		var zs: Array = [-1.62, 1.62] if is_rail else [-3.95, 3.95]
		var hw: float = 0.14 if is_rail else 0.44
		var v_off: int = 0
		for zc in zs:
			for i in range(RIBBON_SEGS + 1):
				var u: float = lerpf(RIBBON_U_MIN, RIBBON_U_MAX, float(i) / float(RIBBON_SEGS))
				var s: Dictionary = track.sample(u)
				var w_brg: float = maxf(float(s["bridge_w"]), float(s["trestle_w"]))
				var y_top: float = -0.60 if is_rail else lerpf(-0.92, -0.14, w_brg)
				var y_bot: float = -0.84 if is_rail else lerpf(-1.28, -2.15, w_brg)
				var p: Vector3 = s["pos"]
				var r: Vector3 = s["right"]
				var up: Vector3 = s["up"]
				var zl: float = float(zc) - hw
				var zr: float = float(zc) + hw
				verts.append(p + r * zl + up * y_top)
				verts.append(p + r * zr + up * y_top)
				verts.append(p + r * zr + up * y_bot)
				verts.append(p + r * zl + up * y_bot)
				norms.append(up); norms.append(up); norms.append(r); norms.append(-r)
				if i < RIBBON_SEGS:
					var o: int = v_off + i * 4
					var n: int = v_off + (i + 1) * 4
					idxs.append(o + 0); idxs.append(n + 0); idxs.append(o + 1)
					idxs.append(o + 1); idxs.append(n + 0); idxs.append(n + 1)
					idxs.append(o + 1); idxs.append(n + 1); idxs.append(o + 2)
					idxs.append(o + 2); idxs.append(n + 1); idxs.append(n + 2)
					idxs.append(o + 3); idxs.append(n + 3); idxs.append(o + 0)
					idxs.append(o + 0); idxs.append(n + 3); idxs.append(n + 0)
			v_off += (RIBBON_SEGS + 1) * 4

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_INDEX] = idxs
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)


func _rebuild_terrain_side(mesh: ArrayMesh, track: TrackSpline, side: float) -> void:
	mesh.clear_surfaces()
	var verts := PackedVector3Array()
	var cols := PackedColorArray()
	var norms := PackedVector3Array()
	var idxs := PackedInt32Array()

	var c_rock := Color8(30, 40, 52)
	var c_ice := Color8(84, 134, 172)
	var c_snow := Color8(204, 218, 232)

	for i in range(TERRAIN_SEGS_U + 1):
		var u: float = lerpf(RIBBON_U_MIN, RIBBON_U_MAX, float(i) / float(TERRAIN_SEGS_U))
		var s: Dictionary = track.sample(u)
		var s_fwd: Dictionary = track.sample(minf(u + 4.0, RIBBON_U_MAX))
		var s_a: Dictionary = track.sample(clampf(u - 40.0, RIBBON_U_MIN, RIBBON_U_MAX))
		var s_b: Dictionary = track.sample(clampf(u + 40.0, RIBBON_U_MIN, RIBBON_U_MAX))
		var avg_curv: float = (float(s["curvature"]) + float(s_a["curvature"]) + float(s_b["curvature"])) / 3.0
		var concave_k: float = maxf(0.0, avg_curv * side)
		var max_z: float = TERRAIN_HALF_W
		if concave_k > 0.0004:
			max_z = clampf(0.72 / concave_k, 58.0, TERRAIN_HALF_W)
		var tang: Vector3 = s["tangent"]
		var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
		var rx: float = -tang.z / hlen
		var rz: float = tang.x / hlen
		var p: Vector3 = s["pos"]
		for j in range(TERRAIN_SEGS_Z):
			var tz: float = float(j) / float(TERRAIN_SEGS_Z - 1)
			var abs_z: float = 5.2 + pow(tz, 1.85) * (max_z - 5.2)
			var h: float = terrain_height_at(s, side, abs_z)
			var h_u: float = terrain_height_at(s_fwd, side, abs_z)
			var h_z: float = terrain_height_at(s, side, minf(abs_z + 4.0, max_z))
			var du_vec: Vector3 = (s_fwd["pos"] as Vector3) - p
			du_vec.y += (h_u - h)
			var dz_vec := Vector3(rx * side * 4.0, h_z - h, rz * side * 4.0)
			var nrm: Vector3 = (dz_vec.cross(du_vec) if side > 0.0 else du_vec.cross(dz_vec)).normalized()
			if nrm.y < 0.0:
				nrm = -nrm
			verts.append(Vector3(p.x + rx * side * abs_z, p.y + h, p.z + rz * side * abs_z))
			norms.append(nrm)
			var slope: float = clampf(1.0 - nrm.y, 0.0, 1.0)
			var col: Color = _ground_base_color.lerp(c_snow, clampf((h + 4.0) / 36.0, 0.0, 1.0) * 0.65)
			if slope > 0.14:
				col = col.lerp(c_rock, clampf((slope - 0.14) / 0.36, 0.0, 1.0) * 0.85)
			if h < -16.0:
				col = col.lerp(c_ice, clampf((-h - 16.0) / 36.0, 0.0, 1.0) * 0.78)
			cols.append(col)

	for i in range(TERRAIN_SEGS_U):
		for j in range(TERRAIN_SEGS_Z - 1):
			var a: int = i * TERRAIN_SEGS_Z + j
			var b: int = a + 1
			var c: int = (i + 1) * TERRAIN_SEGS_Z + j
			var d: int = c + 1
			idxs.append(a); idxs.append(c); idxs.append(b)
			idxs.append(b); idxs.append(c); idxs.append(d)

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_INDEX] = idxs
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)


func update_world(gs: GameState, track: TrackSpline, t: float, cam_mode: String, fog_color: Color) -> void:
	var blend: Dictionary = gs.get_biome_blend()
	var bid: String = String(blend["id"])
	_ground_base_color = blend["ground0"]

	_sky_pivot.rotation.y = -track.world_heading_rad
	if bid != _last_far_biome and _far_tex_cache.has(bid):
		_far_mat.set_shader_parameter("u_map", _far_tex_cache[bid])
		_far_mat.set_shader_parameter("u_has_map", 1.0)
		_last_far_biome = bid
	var scroll_m: float = gs.distance * 48.0 + (0.0 if gs.started else t * 4.2)
	_far_mat.set_shader_parameter("u_offset_x", fmod(scroll_m * 0.00045, 1.0))
	_far_mat.set_shader_parameter("u_fog_color", Vector3(fog_color.r, fog_color.g, fog_color.b))
	_mid_mat.set_shader_parameter("u_offset_x", fmod(scroll_m * 0.0010, 1.0))
	_mid_mat.set_shader_parameter("u_fog_color", Vector3(fog_color.r, fog_color.g, fog_color.b))

	_rebuild_ribbon_mesh(_ballast_mesh, track, "ballast")
	_rebuild_ribbon_mesh(_rails_mesh, track, "rails")
	_rebuild_ribbon_mesh(_girders_mesh, track, "girders")
	_rebuild_terrain_side(_terrain_left_mesh, track, -1.0)
	_rebuild_terrain_side(_terrain_right_mesh, track, 1.0)

	# MultiMesh sleepers
	var sl_step: float = 4.4
	var sl_off: float = fposmod(track.scroll_s, sl_step)
	for i in range(SLEEPER_COUNT):
		var u: float = -855.0 + float(i) * sl_step - sl_off
		if u > 1535.0:
			continue
		var s: Dictionary = track.sample(u)
		var xf := Transform3D(s["basis"], (s["pos"] as Vector3) - (s["up"] as Vector3) * 0.80)
		_sleepers_mm.multimesh.set_instance_transform(i, xf)

	# MultiMesh viaduct piers
	var pier_step: float = 32.0
	var pier_off: float = fposmod(track.scroll_s, pier_step)
	var zero_xf := Transform3D(Basis.from_scale(Vector3.ZERO), Vector3(0, -200, 0))
	for i in range(PIER_COUNT):
		var u: float = -855.0 + float(i) * pier_step - pier_off
		if u > 1535.0:
			_piers_mm.multimesh.set_instance_transform(i, zero_xf)
			continue
		var s: Dictionary = track.sample(u)
		if maxf(float(s["bridge_w"]), float(s["trestle_w"])) > 0.22:
			var p: Vector3 = s["pos"]
			_piers_mm.multimesh.set_instance_transform(i, Transform3D(Basis(Vector3.UP, -float(s["yaw"])), Vector3(p.x, p.y - 56.0, p.z)))
		else:
			_piers_mm.multimesh.set_instance_transform(i, zero_xf)

	# MultiMesh catenary pylons
	var cat_step: float = 28.0
	var cat_off: float = fposmod(track.scroll_s, cat_step)
	for i in range(CATENARY_COUNT):
		var u: float = -855.0 + float(i) * cat_step - cat_off
		var s: Dictionary = track.sample(u)
		if float(s["tunnel_w"]) > 0.3 or u > 1535.0:
			_catenary_mm.multimesh.set_instance_transform(i, zero_xf)
		else:
			var side: float = 1.0 if i % 2 == 0 else -1.0
			var pos: Vector3 = (s["pos"] as Vector3) + (s["right"] as Vector3) * (side * 5.2) + (s["up"] as Vector3) * 4.8
			_catenary_mm.multimesh.set_instance_transform(i, Transform3D(Basis(Vector3.UP, -float(s["yaw"])), pos))

	# MultiMesh retaining walls
	var w_step: float = 26.0
	var w_off: float = fposmod(track.scroll_s, w_step)
	for i in range(RETAINING_COUNT):
		var u: float = -850.0 + float(i) * w_step - w_off
		var s: Dictionary = track.sample(u)
		if maxf(float(s["bridge_w"]), float(s["trestle_w"])) > 0.32 or u > 1530.0:
			_retaining_mm.multimesh.set_instance_transform(i, zero_xf)
		else:
			var side: float = -1.0 if (float(s["cliff_side"]) < -0.15 or i % 2 == 0) else 1.0
			var pos: Vector3 = (s["pos"] as Vector3) + (s["right"] as Vector3) * (side * 6.2) + (s["up"] as Vector3) * 1.3
			_retaining_mm.multimesh.set_instance_transform(i, Transform3D(Basis(Vector3.UP, -float(s["yaw"])), pos))

	# Suspension bridge pylons (Colab-baked GLB)
	var pylon_step: float = 135.0
	var pylon_off: float = fposmod(track.scroll_s, pylon_step)
	for i in range(_bridge_pylons.size()):
		var slot: Node3D = _bridge_pylons[i]
		var u: float = -820.0 + float(i) * pylon_step - pylon_off
		var s: Dictionary = track.sample(u)
		if float(s["bridge_w"]) > 0.30 and u > -855.0 and u < 1530.0:
			slot.visible = true
			var p: Vector3 = s["pos"]
			slot.position = Vector3(p.x, p.y - 1.0, p.z)
			slot.rotation = Vector3(0.0, -float(s["yaw"]), 0.0)
		else:
			slot.visible = false

	# Continuous snow-crusted avalanche sheds / rock tunnel arches (Colab-baked GLB)
	var arch_step: float = 24.0
	var arch_off: float = fposmod(track.scroll_s, arch_step)
	for i in range(_tunnel_arches.size()):
		var slot: Node3D = _tunnel_arches[i]
		var u: float = -300.0 + float(i) * arch_step - arch_off
		var s: Dictionary = track.sample(u)
		if float(s["tunnel_w"]) > 0.22 and u > -840.0 and u < 1520.0:
			slot.visible = true
			slot.transform = Transform3D(s["basis"], (s["pos"] as Vector3) - (s["up"] as Vector3) * 0.8)
		else:
			slot.visible = false

	# Overhead signal gantries
	var gan_step: float = 125.0
	var gan_off: float = fposmod(track.scroll_s, gan_step)
	for i in range(_gantries.size()):
		var g: Node3D = _gantries[i]
		var u: float = -810.0 + float(i) * gan_step - gan_off
		var s: Dictionary = track.sample(u)
		if float(s["tunnel_w"]) > 0.25 or float(s["bridge_w"]) > 0.40 or u > 1520.0:
			g.visible = false
		else:
			g.visible = true
			g.transform = Transform3D(s["basis"], s["pos"])

	# Per-continent 4-band instanced CC0 scenery (~240 active instances)
	if bid != _last_prop_biome:
		for cid_k in _continent_prop_groups.keys():
			(_continent_prop_groups[cid_k] as Node3D).visible = (cid_k == bid)
		_last_prop_biome = bid
	if _continent_mm_data.has(bid):
		var entries: Array = _continent_mm_data[bid]
		for entry in entries:
			var slots: Array = entry["slots"]
			var parts: Array = entry["parts"]
			for si in range(slots.size()):
				var sl: Dictionary = slots[si]
				var wx: float = fposmod(float(sl["base_x"]) - scroll_m + 800.0, PROP_SPAN_X) - 800.0
				var u: float = clampf(wx, RIBBON_U_MIN + 15.0, RIBBON_U_MAX - 15.0)
				var s: Dictionary = track.sample(u)
				var tang: Vector3 = s["tangent"]
				var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
				var rx: float = -tang.z / hlen
				var rz: float = tang.x / hlen
				var side: float = float(sl["side"])
				var dz: float = float(sl["dist_z"])
				var min_z: float = float(sl["min_safe_z"])
				var c_k: float = maxf(0.0, float(s["curvature"]) * side)
				if c_k > 0.0004:
					dz = maxf(min_z, minf(dz, 0.68 / c_k))
				var gy_mid: float = terrain_height_at(s, side, dz)
				var gy_in: float = terrain_height_at(s, side, maxf(18.0, dz - 8.0))
				var gy_out: float = terrain_height_at(s, side, dz + 8.0)
				var gy: float = (s["pos"] as Vector3).y + minf(gy_mid, minf(gy_in, gy_out))
				var pos := Vector3((s["pos"] as Vector3).x + rx * side * dz, gy + float(sl["min_y_off"]), (s["pos"] as Vector3).z + rz * side * dz)
				var parent_xf := Transform3D(Basis(Vector3.UP, float(sl["yaw"])).scaled(Vector3.ONE * float(sl["scale"])), pos)
				for part in parts:
					(part["mm"] as MultiMesh).set_instance_transform(si, parent_xf * (part["local_xf"] as Transform3D))

	# Monumental frozen continent landmarks
	var lm_u: float = clampf(1150.0 - float(blend["local_progress"]) * 1600.0, -450.0, 1180.0)
	for cid in GameData.CONTINENT_ORDER:
		var lm: Node3D = _landmarks[cid]
		var is_cur: bool = (cid == bid)
		lm.visible = is_cur
		if is_cur:
			var s: Dictionary = track.sample(lm_u)
			var tang: Vector3 = s["tangent"]
			var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
			var rx: float = -tang.z / hlen
			var rz: float = tang.x / hlen
			var dist: float = maxf(absf(float(GameData.CONTINENTS[cid]["landmark_z"])) + 55.0, 125.0)
			var gy: float = maxf(-28.0, (s["pos"] as Vector3).y + terrain_height_at(s, -1.0, dist))
			lm.position = Vector3((s["pos"] as Vector3).x - rx * dist, gy - 3.0, (s["pos"] as Vector3).z - rz * dist)
			lm.rotation = Vector3(0.0, -float(s["yaw"]), 0.0)

	# Window-visible exterior turbulence VFX (strictly outside CAR_HALF_W + 0.95)
	var turb: float = gs.turb_intensity if gs.started else 0.0
	var show_turb: bool = turb > 0.02 and gs.turb_cause_id != ""
	_turb_group.visible = show_turb
	if show_turb:
		var is_sev: bool = (gs.turb_severity == "severe")
		var cause: String = gs.turb_cause_id
		var is_av: bool = cause in ["avalanche", "icefall"]
		var is_seis: bool = (cause == "seismic")
		var is_gust: bool = cause in ["storm_gust", "bridge_resonance"]
		var focus_win: bool = (cam_mode != "fulltrain")

		if is_av:
			_turb_boulder_mat.albedo_color = Color8(168, 206, 232) if cause == "icefall" else Color8(214, 228, 240)
			_turb_plume_mat.albedo_color = Color8(226, 238, 248)
		elif is_seis:
			_turb_boulder_mat.albedo_color = Color8(78, 92, 106)
			_turb_plume_mat.albedo_color = Color8(164, 180, 194)
		elif is_gust:
			_turb_plume_mat.albedo_color = Color8(220, 234, 246)
		else:
			_turb_boulder_mat.albedo_color = Color8(68, 82, 96)
			_turb_plume_mat.albedo_color = Color8(194, 208, 220)

		var show_boulders: bool = not is_gust
		for i in range(_turb_boulders.size()):
			var b: Dictionary = _turb_boulders[i]
			var n: MeshInstance3D = b["node"]
			n.visible = show_boulders
			if not show_boulders:
				continue
			var ph: float = fposmod(t * float(b["speed"]) * (1.18 if is_sev else 0.85) + float(b["phase"]), 1.0)
			var u_base: float = clampf(gs.player_x + (float(b["ratio"]) - 0.5) * 24.0, 2.0, GameData.TRAIN_TOTAL_LEN - 2.0) if (focus_win and i % 3 != 0) else (4.0 + float(b["ratio"]) * (GameData.TRAIN_TOTAL_LEN - 8.0))
			var side: float = float(b["side"])
			var u: float = u_base
			var off_z: float = side * (GameData.CAR_HALF_W + 1.05)
			var off_y: float = 3.0
			if is_av:
				u = u_base - ph * 11.0
				off_z = side * (GameData.CAR_HALF_W + 0.95 + (1.0 - ph) * 1.6 + float(i % 4) * 0.65)
				off_y = 8.8 - ph * 9.8
			elif is_seis:
				u = u_base - ph * 6.5
				off_z = side * (GameData.CAR_HALF_W + 1.15 + ph * 2.4)
				off_y = -1.4 + sin(ph * PI) * 7.2
			else:
				u = u_base - ph * 14.0
				off_z = side * (GameData.CAR_HALF_W + 0.95 + ph * 1.5)
				off_y = -0.2 + sin(ph * PI) * 4.8
			var s: Dictionary = track.sample(u)
			n.position = (s["pos"] as Vector3) + (s["right"] as Vector3) * off_z + (s["up"] as Vector3) * off_y
			var sp: Vector3 = b["spin"]
			n.rotation = Vector3(t * sp.x, t * sp.y, t * sp.z)
			n.scale = Vector3.ONE * float(b["size"]) * (0.45 + turb * 0.65) * (1.2 if is_sev else 0.9)

		var p_alpha: float = clampf((0.46 if is_av else (0.42 if is_gust else 0.34)) * turb * (1.15 if is_sev else 0.8), 0.0, 0.62)
		_turb_plume_mat.albedo_color.a = p_alpha
		for i in range(_turb_plumes.size()):
			var pl: Dictionary = _turb_plumes[i]
			var n: MeshInstance3D = pl["node"]
			var ph: float = fposmod(t * float(pl["speed"]) * (1.4 if is_gust else 1.0) + float(pl["phase"]), 1.0)
			var u_base: float = clampf(gs.player_x + (float(pl["ratio"]) - 0.5) * 34.0, 2.0, GameData.TRAIN_TOTAL_LEN - 2.0) if (focus_win and i % 4 != 0) else (2.0 + float(pl["ratio"]) * (GameData.TRAIN_TOTAL_LEN - 4.0))
			var side: float = float(pl["side"])
			var u: float = u_base - ph * (32.0 if is_gust else 15.0)
			var off_z: float = side * (GameData.CAR_HALF_W + 1.15 + float(i % 3) * 1.4)
			var off_y: float = (8.8 - ph * 8.6) if is_av else ((-1.8 + ph * 8.5) if is_seis else (1.2 + float(i % 4) * 1.5))
			var s: Dictionary = track.sample(u)
			n.position = (s["pos"] as Vector3) + (s["right"] as Vector3) * off_z + (s["up"] as Vector3) * off_y
			n.scale = Vector3.ONE * float(pl["scale"]) * (0.75 + ph * 0.85)
