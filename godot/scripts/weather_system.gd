class_name MeridianWeatherSystem
extends Node3D

# Adapted from SummerEngine/template-3d-procedural-road-world/scripts/weather_system.gd
# Snowpiercer sub-zero overcast sky, exponential depth fog, polar aurora ribbons,
# avalanche-tunnel darkness plunge, and curve-safe multi-layer blizzard particles.

const FAR_SNOW_COUNT: int = 520
const STREAK_COUNT: int = 420
const BOGIE_SNOW_COUNT: int = 260

var _env: Environment
var _sky_mat: ProceduralSkyMaterial
var _sun: DirectionalLight3D
var _sky_fill: DirectionalLight3D
var _tunnel_dim: float = 0.0
var _current_fog_color: Color = Color8(72, 92, 112)

var _aurora_group: Node3D
var _aurora_mats: Array[ShaderMaterial] = []
var _aurora_meshes: Array[MeshInstance3D] = []

var _far_snow_mm: MultiMeshInstance3D
var _far_snow_pos: Array[Vector3] = []
var _far_snow_mat: StandardMaterial3D

var _streak_mm: MultiMeshInstance3D
var _streak_pos: Array[Vector3] = []
var _streak_spd: Array[float] = []
var _streak_mat: StandardMaterial3D

var _bogie_mm: MultiMeshInstance3D
var _bogie_seeds: Array[Vector3] = []
var _bogie_mat: StandardMaterial3D


func _ready() -> void:
	var we: WorldEnvironment = get_node_or_null("../WorldEnvironment") as WorldEnvironment
	if we != null:
		_env = we.environment
		if _env != null and _env.sky != null:
			_sky_mat = _env.sky.sky_material as ProceduralSkyMaterial
	_sun = get_node_or_null("../Sun") as DirectionalLight3D
	_sky_fill = get_node_or_null("../SkyFill") as DirectionalLight3D

	if _env != null:
		_env.fog_enabled = true
		_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
		_env.fog_density = 0.0020
		_env.fog_light_color = _current_fog_color
		_env.fog_light_energy = 0.85

	_build_aurora()
	_build_blizzard()


func _build_aurora() -> void:
	_aurora_group = Node3D.new()
	_aurora_group.name = "PolarAurora"
	_aurora_group.position = Vector3(GameData.TRAIN_TOTAL_LEN * 0.5, 0.0, 0.0)
	add_child(_aurora_group)

	var aurora_shader := Shader.new()
	aurora_shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, fog_disabled;

uniform vec3 u_color_a : source_color = vec3(0.14, 0.88, 0.62);
uniform vec3 u_color_b : source_color = vec3(0.20, 0.56, 0.86);
uniform float u_time = 0.0;
uniform float u_strength = 0.35;
uniform float u_phase = 0.0;

void vertex() {
	float sway = sin(UV.x * 7.5 + u_time * 0.45 + u_phase) * 14.0 + cos(UV.x * 13.0 - u_time * 0.30 + u_phase) * 6.0;
	VERTEX.z += sway * (0.25 + UV.y * 0.75);
}

void fragment() {
	float edge_x = smoothstep(0.0, 0.16, UV.x) * (1.0 - smoothstep(0.84, 1.0, UV.x));
	float edge_y = smoothstep(0.0, 0.24, UV.y) * (1.0 - smoothstep(0.42, 1.0, UV.y));
	float curtain = 0.5 + 0.5 * sin(UV.x * 22.0 + u_time * 0.75 + u_phase + sin(UV.x * 6.0 - u_time * 0.35) * 2.1);
	float ray = pow(0.5 + 0.5 * sin(UV.x * 64.0 - u_time * 1.1 + u_phase * 2.3), 2.2);
	float alpha = edge_x * edge_y * (0.45 + 0.55 * curtain) * (0.55 + 0.45 * ray) * u_strength;
	ALBEDO = mix(u_color_a, u_color_b, clamp(UV.y * 1.25, 0.0, 1.0));
	ALPHA = clamp(alpha, 0.0, 0.72);
}
"""
	var palettes: Array = [
		[Color8(36, 224, 162), Color8(48, 152, 214)],
		[Color8(28, 186, 154), Color8(72, 134, 218)],
		[Color8(68, 214, 188), Color8(40, 128, 198)],
	]
	for i in range(3):
		var qm := PlaneMesh.new()
		qm.size = Vector2(1800.0, 360.0)
		qm.orientation = PlaneMesh.FACE_Z
		qm.subdivide_width = 28
		qm.subdivide_depth = 2
		var mat := ShaderMaterial.new()
		mat.shader = aurora_shader
		mat.set_shader_parameter("u_color_a", palettes[i][0])
		mat.set_shader_parameter("u_color_b", palettes[i][1])
		mat.set_shader_parameter("u_phase", float(i) * 2.1)
		mat.set_shader_parameter("u_strength", 0.35)
		var mi := MeshInstance3D.new()
		mi.mesh = qm
		mi.material_override = mat
		mi.position = Vector3((i - 1) * 320.0, 320.0 + i * 52.0, -980.0 - i * 160.0)
		mi.rotation.y = (i - 1) * 0.22
		mi.extra_cull_margin = 2000.0
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_aurora_group.add_child(mi)
		_aurora_meshes.append(mi)
		_aurora_mats.append(mat)


func _build_blizzard() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 4219

	# Layer 1: Fine distant snow veil
	var fm := MultiMesh.new()
	fm.transform_format = MultiMesh.TRANSFORM_3D
	fm.instance_count = FAR_SNOW_COUNT
	var f_quad := BoxMesh.new()
	f_quad.size = Vector3(0.18, 0.18, 0.18)
	fm.mesh = f_quad
	_far_snow_mat = StandardMaterial3D.new()
	_far_snow_mat.albedo_color = Color(0.86, 0.92, 0.96, 0.62)
	_far_snow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_far_snow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_far_snow_mm = MultiMeshInstance3D.new()
	_far_snow_mm.multimesh = fm
	_far_snow_mm.material_override = _far_snow_mat
	_far_snow_mm.extra_cull_margin = 400.0
	add_child(_far_snow_mm)
	for _i in range(FAR_SNOW_COUNT):
		_far_snow_pos.append(Vector3(rng.randf_range(-20.0, 200.0), rng.randf_range(-4.0, 32.0), rng.randf_range(-56.0, 56.0)))

	# Layer 2: Fast horizontal wind-whipped snow streaks aligned to track tangent
	var sm := MultiMesh.new()
	sm.transform_format = MultiMesh.TRANSFORM_3D
	sm.instance_count = STREAK_COUNT
	var s_box := BoxMesh.new()
	s_box.size = Vector3(2.8, 0.055, 0.055)
	sm.mesh = s_box
	_streak_mat = StandardMaterial3D.new()
	_streak_mat.albedo_color = Color(0.90, 0.95, 0.99, 0.45)
	_streak_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_streak_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_streak_mm = MultiMeshInstance3D.new()
	_streak_mm.multimesh = sm
	_streak_mm.material_override = _streak_mat
	_streak_mm.extra_cull_margin = 400.0
	add_child(_streak_mm)
	for _i in range(STREAK_COUNT):
		_streak_pos.append(Vector3(rng.randf_range(-10.0, 195.0), rng.randf_range(-1.0, 24.0), rng.randf_range(-44.0, 44.0)))
		_streak_spd.append(rng.randf_range(0.75, 1.35))

	# Layer 3: Low swirling undercarriage & bogie spindrift
	var bm := MultiMesh.new()
	bm.transform_format = MultiMesh.TRANSFORM_3D
	bm.instance_count = BOGIE_SNOW_COUNT
	var b_box := BoxMesh.new()
	b_box.size = Vector3(0.45, 0.35, 0.45)
	bm.mesh = b_box
	_bogie_mat = StandardMaterial3D.new()
	_bogie_mat.albedo_color = Color(0.90, 0.94, 0.97, 0.40)
	_bogie_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_bogie_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_bogie_mm = MultiMeshInstance3D.new()
	_bogie_mm.multimesh = bm
	_bogie_mm.material_override = _bogie_mat
	_bogie_mm.extra_cull_margin = 400.0
	add_child(_bogie_mm)
	for _i in range(BOGIE_SNOW_COUNT):
		_bogie_seeds.append(Vector3(rng.randf(), rng.randf(), rng.randf()))


func get_fog_color() -> Color:
	return _current_fog_color


func update_weather(gs: GameState, track: TrackSpline, dt: float, t: float, cam_pos: Vector3, cam_mode: String) -> void:
	var blend: Dictionary = gs.get_biome_blend()
	var top_c: Color = blend["sky_top"]
	var mid_c: Color = blend["sky_mid"]
	var hor_c: Color = blend["sky_horizon"]
	var haze_c: Color = blend["haze"]

	match gs.weather_id:
		"whiteout":
			haze_c = haze_c.lerp(Color8(156, 176, 194), 0.72)
			hor_c = hor_c.lerp(Color8(174, 192, 210), 0.65)
		"coldsnap":
			haze_c = haze_c.lerp(Color8(58, 88, 116), 0.48)
		"duststorm":
			haze_c = haze_c.lerp(Color8(108, 122, 134), 0.58)
			hor_c = hor_c.lerp(Color8(136, 150, 162), 0.52)
		"icestorm":
			haze_c = haze_c.lerp(Color8(79, 104, 128), 0.62)
			hor_c = hor_c.lerp(Color8(120, 146, 170), 0.56)
		"aurora_storm":
			mid_c = mid_c.lerp(Color8(20, 80, 88), 0.52)
			hor_c = hor_c.lerp(Color8(56, 156, 148), 0.36)

	var sample_u: float = gs.player_x if gs.started else GameData.TRAIN_TOTAL_LEN * 0.5
	var t_sample: Dictionary = track.sample(clampf(sample_u, 0.0, GameData.TRAIN_TOTAL_LEN))
	var tw: float = float(t_sample["tunnel_w"])
	var target_dim: float = clampf((tw - 0.15) / 0.55, 0.0, 1.0) if tw > 0.2 else 0.0
	_tunnel_dim += (target_dim - _tunnel_dim) * minf(1.0, dt * 3.5)
	var light_scale: float = 1.0 - _tunnel_dim * 0.84

	_current_fog_color = haze_c.lerp(Color8(12, 19, 28), _tunnel_dim * 0.65)
	if _env != null:
		_env.fog_light_color = _current_fog_color
		var base_dens: float = 0.0020
		match gs.weather_id:
			"whiteout": base_dens = 0.0052
			"icestorm": base_dens = 0.0038
			"duststorm": base_dens = 0.0032
			"coldsnap": base_dens = 0.0026
			"clear": base_dens = 0.0011
		var fog_scale: float = 0.62 if cam_mode == "fulltrain" else 0.96
		var target_dens: float = minf(0.0034 if cam_mode == "fulltrain" else 0.0068, base_dens * fog_scale + _tunnel_dim * 0.0024)
		_env.fog_density += (target_dens - _env.fog_density) * minf(1.0, dt * 2.2)
		_env.ambient_light_color = haze_c.lightened(0.14)
		_env.ambient_light_energy = 0.62 * light_scale
	if _sky_mat != null:
		_sky_mat.sky_top_color = top_c
		_sky_mat.sky_horizon_color = hor_c
		_sky_mat.ground_horizon_color = haze_c.darkened(0.18)
		_sky_mat.ground_bottom_color = top_c.darkened(0.35)
	if _sun != null:
		_sun.light_energy = 0.95 * light_scale
		var sun_tint := Color(0.78, 0.88, 0.96)
		var fill_tint := Color(0.46, 0.59, 0.72)
		var c_from: String = String(blend["from"])
		var c_to: String = String(blend["to"])
		var c_k: float = float(blend["k"])
		var sun_map: Dictionary = {
			"europe": Color(0.78, 0.86, 0.95),
			"asia": Color(0.76, 0.84, 0.92),
			"africa": Color(0.88, 0.84, 0.76),
			"north_america": Color(0.74, 0.85, 0.95),
			"south_america": Color(0.80, 0.88, 0.90),
			"oceania": Color(0.86, 0.82, 0.76),
			"antarctica": Color(0.62, 0.90, 0.88),
		}
		var fill_map: Dictionary = {
			"europe": Color(0.46, 0.58, 0.72),
			"asia": Color(0.44, 0.54, 0.66),
			"africa": Color(0.58, 0.56, 0.52),
			"north_america": Color(0.42, 0.56, 0.70),
			"south_america": Color(0.44, 0.58, 0.64),
			"oceania": Color(0.56, 0.54, 0.56),
			"antarctica": Color(0.32, 0.68, 0.68),
		}
		sun_tint = (sun_map.get(c_from, sun_tint) as Color).lerp(sun_map.get(c_to, sun_tint) as Color, c_k)
		fill_tint = (fill_map.get(c_from, fill_tint) as Color).lerp(fill_map.get(c_to, fill_tint) as Color, c_k)
		_sun.light_color = sun_tint
		if _sky_fill != null:
			_sky_fill.light_color = fill_tint
			_sky_fill.light_energy = 0.62 * light_scale
	elif _sky_fill != null:
		_sky_fill.light_energy = 0.62 * light_scale

	# Polar Aurora ribbons
	var aur_str: float = clampf(maxf(float(blend["aurora_base"]), 0.95 if gs.weather_id == "aurora_storm" else (0.25 if gs.weather_id == "clear" else 0.06)), 0.0, 1.0)
	_aurora_group.visible = aur_str > 0.14
	_aurora_group.rotation.y = -track.world_heading_rad
	if _aurora_group.visible:
		for i in range(_aurora_meshes.size()):
			var wave: float = (0.48 + 0.18 * sin(t * 1.1 + i * 1.9)) if gs.weather_id == "aurora_storm" else (0.28 + 0.10 * sin(t * 0.65 + i * 2.1))
			_aurora_mats[i].set_shader_parameter("u_time", t)
			_aurora_mats[i].set_shader_parameter("u_strength", clampf(aur_str * wave, 0.0, 0.72))
			_aurora_meshes[i].position.y = 320.0 + i * 52.0 + sin(t * 0.32 + i) * 14.0

	# Curve-safe Multi-Layer Blizzard
	var is_gust: bool = gs.turb_cause_id in ["storm_gust", "bridge_resonance"]
	var turb: float = gs.turb_intensity if gs.started else 0.0
	var intensity: float = clampf(
		(1.0 if gs.weather_id == "whiteout" else (0.90 if gs.weather_id == "icestorm" else (0.68 if gs.weather_id == "coldsnap" else (0.35 if gs.weather_id == "clear" else 0.76)))) + turb * (0.45 if is_gust else 0.20),
		0.25, 1.35
	)
	var wind_speed: float = 26.0 + intensity * 32.0 + gs.throttle_cur * 26.0 + turb * (62.0 if is_gust else 20.0)
	var is_wide: bool = (cam_mode == "fulltrain")
	var hx: float = 135.0 if is_wide else 56.0
	var hz: float = 82.0 if is_wide else 36.0
	var max_y: float = 40.0 if is_wide else 22.0
	var cx: float = GameData.TRAIN_TOTAL_LEN * 0.5 if is_wide else cam_pos.x
	var cy: float = 6.0 if is_wide else cam_pos.y
	var cz: float = 0.0 if is_wide else cam_pos.z

	var ac: Dictionary = track.sample(clampf(gs.player_x, 0.0, GameData.TRAIN_TOTAL_LEN))
	var ac_pos: Vector3 = ac["pos"]
	var ac_t: Vector3 = ac["tangent"]
	var ac_r: Vector3 = ac["right"]
	var ac_u: Vector3 = ac["up"]
	var ac_basis: Basis = ac["basis"]

	_far_snow_mat.albedo_color.a = clampf(0.32 + intensity * 0.36, 0.2, 0.85)
	for i in range(FAR_SNOW_COUNT):
		var p: Vector3 = _far_snow_pos[i]
		p.x -= wind_speed * 0.45 * dt
		p.y -= (3.2 + intensity * 3.8) * dt
		if p.x - cx < -hx: p.x += hx * 2.0
		elif p.x - cx > hx: p.x -= hx * 2.0
		if p.y - cy < -16.0: p.y += max_y + 16.0
		elif p.y - cy > max_y: p.y -= max_y + 16.0
		if p.z - cz < -hz: p.z += hz * 2.0
		elif p.z - cz > hz: p.z -= hz * 2.0
		_far_snow_pos[i] = p
		var d: Vector3 = p - ac_pos
		var lx: float = d.dot(ac_t)
		var ly: float = d.dot(ac_u)
		var lz: float = d.dot(ac_r)
		var out_p: Vector3 = p
		if absf(lx) < 28.0 and ly > -0.6 and ly < GameData.ROOF_Y + 1.5 and absf(lz) < GameData.CAR_HALF_W + 1.2:
			out_p += ac_r * ((1.0 if lz >= 0.0 else -1.0) * (GameData.CAR_HALF_W + 2.0 - absf(lz)))
		_far_snow_mm.multimesh.set_instance_transform(i, Transform3D(Basis.IDENTITY, out_p))

	_streak_mat.albedo_color.a = clampf(0.18 + intensity * 0.38, 0.12, 0.72)
	var s_len_scale: float = clampf(0.75 + intensity * 0.85, 0.6, 2.2)
	var streak_basis: Basis = ac_basis.scaled(Vector3(s_len_scale, 1.0, 1.0))
	for i in range(STREAK_COUNT):
		var p: Vector3 = _streak_pos[i]
		p.x -= wind_speed * _streak_spd[i] * dt
		p.y -= (2.2 + intensity * 2.4) * dt
		if p.x - cx < -hx: p.x += hx * 2.0
		elif p.x - cx > hx: p.x -= hx * 2.0
		if p.y - cy < -14.0: p.y += max_y + 14.0
		elif p.y - cy > max_y: p.y -= max_y + 14.0
		if p.z - cz < -hz: p.z += hz * 2.0
		elif p.z - cz > hz: p.z -= hz * 2.0
		_streak_pos[i] = p
		var d: Vector3 = p - ac_pos
		var lx: float = d.dot(ac_t)
		var ly: float = d.dot(ac_u)
		var lz: float = d.dot(ac_r)
		var out_p: Vector3 = p
		if absf(lx) < 30.0 and ly > -0.7 and ly < GameData.ROOF_Y + 1.6 and absf(lz) < GameData.CAR_HALF_W + 1.4:
			out_p += ac_r * ((1.0 if lz >= 0.0 else -1.0) * (GameData.CAR_HALF_W + 2.2 - absf(lz)))
		_streak_mm.multimesh.set_instance_transform(i, Transform3D(streak_basis, out_p))

	_bogie_mat.albedo_color.a = clampf(0.22 + intensity * 0.24, 0.14, 0.62)
	for i in range(BOGIE_SNOW_COUNT):
		var sd: Vector3 = _bogie_seeds[i]
		var ph: float = fposmod(t * (1.1 + gs.throttle_cur * 1.4) + sd.x * 10.0, 1.0)
		var u: float = sd.y * (GameData.TRAIN_TOTAL_LEN + 16.0) - 4.0
		var side: float = 1.0 if i % 2 == 0 else -1.0
		var s: Dictionary = track.sample(u - ph * 14.0)
		var oz: float = side * (GameData.CAR_HALF_W + 0.55 + ph * 2.5 + sd.z * 0.8)
		var oy: float = -0.35 + ph * 2.1 + sin(t * 7.0 + float(i)) * 0.22
		var pos: Vector3 = (s["pos"] as Vector3) + (s["right"] as Vector3) * oz + (s["up"] as Vector3) * oy
		_bogie_mm.multimesh.set_instance_transform(i, Transform3D(Basis.IDENTITY, pos))
