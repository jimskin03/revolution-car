class_name MeridianWeatherSystem
extends Node3D

# Snowpiercer polar sky shader (backlit storm clouds, 22-degree lunar halo, twinkling stars),
# flowing emerald-cyan-violet aurora curtains, biome-reactive tri-point lighting with soft shadows,
# exponential depth fog, tunnel darkness plunge, and soft crystalline snowflake blizzard.

const FAR_SNOW_COUNT: int = 180
const STREAK_COUNT: int = 100
const BOGIE_SNOW_COUNT: int = 260
const PROW_PLUME_COUNT: int = 220

const DUSK_LOW_MAP: Dictionary = {
	"europe": Color(0.80, 0.76, 0.74),
	"asia": Color(0.94, 0.66, 0.54),
	"africa": Color(0.98, 0.68, 0.40),
	"north_america": Color(0.86, 0.72, 0.60),
	"south_america": Color(0.95, 0.68, 0.50),
	"oceania": Color(0.98, 0.60, 0.42),
	"antarctica": Color(0.76, 0.72, 0.80),
}
const DUSK_HIGH_MAP: Dictionary = {
	"europe": Color(0.56, 0.60, 0.66),
	"asia": Color(0.72, 0.54, 0.56),
	"africa": Color(0.84, 0.58, 0.42),
	"north_america": Color(0.62, 0.58, 0.62),
	"south_america": Color(0.72, 0.56, 0.56),
	"oceania": Color(0.82, 0.48, 0.44),
	"antarctica": Color(0.46, 0.68, 0.78),
}
const AUR_LOW_MAP: Dictionary = {
	"europe": Color(0.16, 0.94, 0.68),
	"asia": Color(0.18, 0.88, 0.76),
	"africa": Color(0.48, 0.82, 0.64),
	"north_america": Color(0.14, 0.94, 0.66),
	"south_america": Color(0.20, 0.92, 0.72),
	"oceania": Color(0.26, 0.86, 0.70),
	"antarctica": Color(0.12, 0.98, 0.70),
}
const AUR_HIGH_MAP: Dictionary = {
	"europe": Color(0.36, 0.34, 0.78),
	"asia": Color(0.42, 0.32, 0.74),
	"africa": Color(0.56, 0.42, 0.58),
	"north_america": Color(0.36, 0.30, 0.82),
	"south_america": Color(0.28, 0.48, 0.80),
	"oceania": Color(0.48, 0.30, 0.70),
	"antarctica": Color(0.38, 0.28, 0.86),
}
const AUR_FLOOR_MAP: Dictionary = {
	"europe": 0.24, "asia": 0.42, "africa": 0.24,
	"north_america": 0.54, "south_america": 0.40,
	"oceania": 0.36, "antarctica": 0.78,
}

var _env: Environment
var _sky_shader_mat: ShaderMaterial
var _sun: DirectionalLight3D
var _sky_fill: DirectionalLight3D
var _rim_light: DirectionalLight3D
var _tunnel_dim: float = 0.0
var _interior_blend: float = 0.0
var _interior_blend_init: bool = false
var _current_fog_color: Color = Color8(72, 92, 112)
var _moon_base_dir: Vector3 = Vector3(0.596, 0.401, -0.697).normalized()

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
var _prow_mm: MultiMeshInstance3D
var _prow_mat: StandardMaterial3D
var _prow_seeds: Array[Vector3] = []
var slipstream_intensity: float = 0.0 # 0 at STOP .. 1 at FAST (read by tests / HUD)
var _bogie_mat: StandardMaterial3D


func _ready() -> void:
	var we: WorldEnvironment = get_node_or_null("../WorldEnvironment") as WorldEnvironment
	if we != null:
		_env = we.environment
		if _env != null and _env.sky != null:
			_install_polar_sky_shader()
	_sun = get_node_or_null("../Sun") as DirectionalLight3D
	_sky_fill = get_node_or_null("../SkyFill") as DirectionalLight3D
	_rim_light = get_node_or_null("../RimLight") as DirectionalLight3D
	_aim_side_sun()

	if _env != null:
		_env.fog_enabled = true
		_env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
		_env.fog_density = 0.0020
		_env.fog_light_color = _current_fog_color
		_env.fog_light_energy = 0.88

	_build_aurora()
	_build_blizzard()


func _install_polar_sky_shader() -> void:
	var sky_shader := Shader.new()
	sky_shader.code = """
shader_type sky;

uniform vec3 u_top : source_color = vec3(0.05, 0.09, 0.14);
uniform vec3 u_mid : source_color = vec3(0.17, 0.24, 0.31);
uniform vec3 u_horizon : source_color = vec3(0.42, 0.50, 0.58);
uniform vec3 u_dusk_low : source_color = vec3(0.94, 0.70, 0.50);
uniform vec3 u_dusk_high : source_color = vec3(0.76, 0.56, 0.48);
uniform vec3 u_aur_sky : source_color = vec3(0.14, 0.76, 0.58);
uniform vec3 u_moon_dir = vec3(0.596, 0.401, -0.697);
uniform float u_cloud_cover = 0.72;
uniform float u_aurora = 0.12;
uniform float u_star_vis = 0.65;
uniform float u_time = 0.0;
uniform sampler2D u_sky_pano : source_color, filter_linear_mipmap, repeat_enable;
uniform float u_has_pano = 0.0;

float hash21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		v += a * vnoise(p);
		p *= 2.05;
		a *= 0.5;
	}
	return v;
}

float fbm3(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 3; i++) {
		v += a * vnoise(p);
		p *= 2.05;
		a *= 0.5;
	}
	return v;
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float h = clamp(dir.y, -0.25, 1.0);
	float hc = max(0.0, h);
	vec3 col = hc < 0.28
		? mix(u_horizon, u_mid, hc / 0.28)
		: mix(u_mid, u_top, (hc - 0.28) / 0.72);
	if (h < 0.0) {
		col = mix(u_horizon * 0.78, u_top * 0.42, clamp(-h / 0.35, 0.0, 1.0));
	}

	// Procedural twinkling stars with spectral tints (ice-blue, white, faint warm gold)
	if (hc > 0.05 && u_star_vis > 0.02) {
		vec2 suv = vec2(atan(dir.z, dir.x) * 28.0, hc * 56.0);
		vec2 cell = floor(suv);
		vec2 f = fract(suv) - vec2(0.5);
		float s_rnd = hash21(cell);
		if (s_rnd > 0.942) {
			vec2 off = (vec2(hash21(cell + 3.1), hash21(cell + 7.7)) - 0.5) * 0.52;
			float d = length(f - off);
			float freq = 1.6 + hash21(cell + 13.3) * 3.2;
			float ph = hash21(cell + 19.7) * 6.28318;
			float tw = 0.52 + 0.32 * sin(u_time * freq + ph) + 0.16 * sin(u_time * freq * 2.1 + ph);
			float spot = smoothstep(0.11, 0.0, d);
			float tint = hash21(cell + 29.1);
			vec3 s_col = tint < 0.35 ? vec3(0.76, 0.89, 1.0) : (tint < 0.82 ? vec3(0.96, 0.98, 1.0) : vec3(1.0, 0.92, 0.78));
			col += s_col * spot * tw * u_star_vis * smoothstep(0.05, 0.22, hc) * 1.15;
		}
	}

	// Multi-layer scrolling backlit storm clouds
	vec2 uv1 = vec2(atan(dir.z, dir.x) * 1.6 + u_time * 0.012, hc * 5.2 - u_time * 0.004);
	vec2 uv2 = vec2(atan(dir.z, dir.x) * 2.9 - u_time * 0.008, hc * 7.8 + u_time * 0.003);
	float c1 = fbm(uv1 * 1.85);
	float c2 = fbm3(uv2 * 2.5 + vec2(2.4, -u_time * 0.007));
	float cloud = smoothstep(0.56 - u_cloud_cover * 0.30, 0.84, c1 * 0.62 + c2 * 0.38);
	float cloud_band = smoothstep(0.0, 0.12, hc) * (1.0 - smoothstep(0.78, 1.0, hc));

	vec3 mdir = normalize(u_moon_dir);
	float cos_t = clamp(dot(dir, mdir), -1.0, 1.0);
	float fwd = pow(max(0.0, cos_t), 6.0);
	float tight = pow(max(0.0, cos_t), 24.0);
	float c_edge = cloud * (1.0 - cloud * 0.65);
	vec3 dark_cloud = u_top * 0.72;
	vec3 cloud_col = mix(dark_cloud, u_horizon * 0.84, 0.42 - hc * 0.22);
	col = mix(col, cloud_col, cloud * cloud_band * 0.76);
	col += vec3(0.84, 0.92, 1.0) * c_edge * (0.28 * fwd + 0.68 * tight) * cloud_band;

	// Polar moon disc + corona + 22-degree ice-crystal halo + parselene moon-dog brightening
	float ang_deg = degrees(acos(cos_t));
	float halo_vis = smoothstep(-0.02, 0.10, hc) * mix(1.0, 0.30, clamp((u_cloud_cover - 0.75) * 3.0, 0.0, 1.0));
	float moon_disc = smoothstep(2.2, 1.45, ang_deg) * 1.65;
	float corona = exp(-ang_deg * 0.26) * 0.42;
	float ring22 = exp(-pow((ang_deg - 22.0) / 1.55, 2.0));
	float warm_in = exp(-pow((ang_deg - 21.1) / 0.85, 2.0));
	float cyan_out = exp(-pow((ang_deg - 22.9) / 0.95, 2.0));
	vec3 halo_col = vec3(0.76, 0.88, 1.0) * ring22 * 0.30
		+ vec3(1.0, 0.82, 0.62) * warm_in * 0.11
		+ vec3(0.56, 0.86, 1.0) * cyan_out * 0.12;
	float alt_match = exp(-pow((dir.y - mdir.y) * 9.0, 2.0));
	float moon_dog = exp(-pow((ang_deg - 22.0) / 2.2, 2.0)) * alt_match * 0.24;
	col += (vec3(0.92, 0.96, 1.0) * (moon_disc + corona) + halo_col + vec3(0.92, 0.96, 1.0) * moon_dog) * halo_vis;

	// Eerie polar aurora sky glow band (biome-tinted, softly present at dusk)
	float aur_band = smoothstep(0.08, 0.38, hc) * (1.0 - smoothstep(0.46, 0.80, hc));
	float aur_wave = 0.5 + 0.5 * sin(atan(dir.z, dir.x) * 4.5 + u_time * 0.25);
	col += u_aur_sky * aur_band * max(u_aurora, 0.38) * (0.30 + 0.24 * aur_wave) * (0.45 + 0.55 * c1);

	// Dusk scatter sits on the low side sun. Kept dim so the horizon stays under the snow.
	vec3 dusk_dir = normalize(vec3(-0.80, 0.28, 0.53));
	float dusk_az = pow(max(0.0, dot(normalize(vec3(dir.x, 0.0, dir.z)), normalize(vec3(dusk_dir.x, 0.0, dusk_dir.z)))), 1.9);
	float dusk_band = exp(-abs(h - 0.04) * 6.8);
	vec3 dusk_col = mix(u_dusk_low, u_dusk_high, clamp(hc * 2.8, 0.0, 1.0));
	col += dusk_col * dusk_az * dusk_band * 0.36;

	// Horizon mist blend. u_horizon stays under the snow without dropping into a void.
	vec3 hor_final = mix(u_horizon, mix(u_dusk_low, u_dusk_high, 0.45) * 0.62, dusk_az * 0.30);
	col = mix(col, hor_final, exp(-abs(h) * 9.0) * 0.48);

	// Real CC0 Poly Haven overcast snow HDRI panorama for natural sky & IBL reflections
	if (u_has_pano > 0.5) {
		vec2 pano_uv = vec2(atan(dir.z, dir.x) * 0.15915494 + 0.5, acos(clamp(dir.y, -1.0, 1.0)) * 0.31830988);
		vec3 pano_col = texture(u_sky_pano, pano_uv).rgb;
		vec3 pano_tinted = mix(pano_col, mix(u_horizon, u_mid, clamp(hc * 1.4, 0.0, 1.0)), 0.24);
		float pano_hor = exp(-max(h, 0.0) * 7.5);
		pano_tinted = mix(pano_tinted, pano_tinted * vec3(0.62, 0.70, 0.78), pano_hor * 0.38);
		col = mix(col, pano_tinted, 0.68);
	}

	COLOR = max(col, vec3(0.0));
}
"""
	_sky_shader_mat = ShaderMaterial.new()
	_sky_shader_mat.shader = sky_shader
	var pano_path: String = "res://textures/pbr/overcast_snow_sky.jpg"
	if ResourceLoader.exists(pano_path):
		_sky_shader_mat.set_shader_parameter("u_sky_pano", load(pano_path))
		_sky_shader_mat.set_shader_parameter("u_has_pano", 1.0)
	_env.sky.sky_material = _sky_shader_mat


func _build_aurora() -> void:
	_aurora_group = Node3D.new()
	_aurora_group.name = "PolarAurora"
	_aurora_group.position = Vector3(GameData.TRAIN_TOTAL_LEN * 0.5, 0.0, 0.0)
	add_child(_aurora_group)

	var aurora_shader := Shader.new()
	aurora_shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, fog_disabled;

uniform vec3 u_color_low : source_color = vec3(0.15, 0.94, 0.66);
uniform vec3 u_color_mid : source_color = vec3(0.14, 0.78, 0.76);
uniform vec3 u_color_high : source_color = vec3(0.36, 0.32, 0.78);
uniform float u_time = 0.0;
uniform float u_strength = 0.35;
uniform float u_phase = 0.0;

void vertex() {
	float sway = sin(UV.x * 7.5 + u_time * 0.52 + u_phase) * 18.0 + cos(UV.x * 13.0 - u_time * 0.34 + u_phase * 1.4) * 8.5;
	VERTEX.z += sway * (0.25 + UV.y * 0.75);
}

void fragment() {
	float edge_x = smoothstep(0.0, 0.16, UV.x) * (1.0 - smoothstep(0.84, 1.0, UV.x));
	float edge_y = smoothstep(0.0, 0.18, UV.y) * (1.0 - smoothstep(0.55, 1.0, UV.y));
	float curtain = 0.5 + 0.5 * sin(UV.x * 20.0 + u_time * 0.68 + u_phase + sin(UV.x * 6.0 - u_time * 0.32) * 2.1);
	float ray = pow(0.5 + 0.5 * sin(UV.x * 68.0 - u_time * 1.15 + u_phase * 2.7), 2.0);
	float alpha = edge_x * edge_y * (0.38 + 0.62 * curtain) * (0.42 + 0.58 * ray) * u_strength;
	vec3 col = UV.y < 0.45
		? mix(u_color_low, u_color_mid, UV.y / 0.45)
		: mix(u_color_mid, u_color_high, (UV.y - 0.45) / 0.55);
	ALBEDO = col;
	ALPHA = clamp(alpha, 0.0, 0.74);
}
"""
	var palettes: Array = [
		[Color8(38, 240, 170), Color8(34, 200, 194), Color8(92, 82, 200)],
		[Color8(24, 224, 158), Color8(48, 180, 216), Color8(72, 98, 208)],
		[Color8(58, 232, 182), Color8(34, 188, 206), Color8(88, 86, 198)],
	]
	for i in range(3):
		var qm := PlaneMesh.new()
		qm.size = Vector2(2000.0, 420.0)
		qm.orientation = PlaneMesh.FACE_Z
		qm.subdivide_width = 40
		qm.subdivide_depth = 3
		var mat := ShaderMaterial.new()
		mat.shader = aurora_shader
		mat.set_shader_parameter("u_color_low", palettes[i][0])
		mat.set_shader_parameter("u_color_mid", palettes[i][1])
		mat.set_shader_parameter("u_color_high", palettes[i][2])
		mat.set_shader_parameter("u_phase", float(i) * 2.1)
		mat.set_shader_parameter("u_strength", 0.35)
		var mi := MeshInstance3D.new()
		mi.mesh = qm
		mi.material_override = mat
		mi.position = Vector3((i - 1) * 340.0, 340.0 + i * 56.0, -980.0 - i * 165.0)
		mi.rotation.y = (i - 1) * 0.24
		mi.extra_cull_margin = 2000.0
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_aurora_group.add_child(mi)
		_aurora_meshes.append(mi)
		_aurora_mats.append(mat)


func _build_blizzard() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 4219
	var flake_tex: ImageTexture = MeridianProceduralTextures.get_snowflake_texture()

	# Layer 1: Soft crystalline snowflakes (billboarded quads)
	var fm := MultiMesh.new()
	fm.transform_format = MultiMesh.TRANSFORM_3D
	fm.instance_count = FAR_SNOW_COUNT
	var f_quad := QuadMesh.new()
	f_quad.size = Vector2(0.24, 0.24)
	fm.mesh = f_quad
	_far_snow_mat = StandardMaterial3D.new()
	_far_snow_mat.albedo_texture = flake_tex
	_far_snow_mat.albedo_color = Color(0.90, 0.95, 1.0, 0.72)
	_far_snow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_far_snow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_far_snow_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_far_snow_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_far_snow_mm = MultiMeshInstance3D.new()
	_far_snow_mm.multimesh = fm
	_far_snow_mm.material_override = _far_snow_mat
	_far_snow_mm.extra_cull_margin = 400.0
	_far_snow_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_far_snow_mm)
	for _i in range(FAR_SNOW_COUNT):
		_far_snow_pos.append(Vector3(rng.randf_range(-20.0, 200.0), rng.randf_range(-4.0, 32.0), rng.randf_range(-56.0, 56.0)))

	# Layer 2: Fast horizontal wind-whipped snow streaks aligned to track tangent
	var sm := MultiMesh.new()
	sm.transform_format = MultiMesh.TRANSFORM_3D
	sm.instance_count = STREAK_COUNT
	var s_box := BoxMesh.new()
	s_box.size = Vector3(1.15, 0.03, 0.03)
	sm.mesh = s_box
	_streak_mat = StandardMaterial3D.new()
	_streak_mat.albedo_color = Color(0.90, 0.95, 0.99, 0.45)
	_streak_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_streak_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_streak_mm = MultiMeshInstance3D.new()
	_streak_mm.multimesh = sm
	_streak_mm.material_override = _streak_mat
	_streak_mm.extra_cull_margin = 400.0
	_streak_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_streak_mm)
	for _i in range(STREAK_COUNT):
		var sz: float = rng.randf_range(16.0, 46.0)
		if rng.randf() < 0.5:
			sz = -sz
		_streak_pos.append(Vector3(rng.randf_range(-10.0, 195.0), rng.randf_range(-1.0, 24.0), sz))
		_streak_spd.append(rng.randf_range(0.75, 1.35))

	# Layer 3: Soft billowing undercarriage & bogie snowflake spray
	var bm := MultiMesh.new()
	bm.transform_format = MultiMesh.TRANSFORM_3D
	bm.instance_count = BOGIE_SNOW_COUNT
	var b_quad := QuadMesh.new()
	b_quad.size = Vector2(0.78, 0.78)
	bm.mesh = b_quad
	_bogie_mat = StandardMaterial3D.new()
	_bogie_mat.albedo_texture = flake_tex
	_bogie_mat.albedo_color = Color(0.92, 0.96, 1.0, 0.48)
	_bogie_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_bogie_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_bogie_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_bogie_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_bogie_mm = MultiMeshInstance3D.new()
	_bogie_mm.multimesh = bm
	_bogie_mm.material_override = _bogie_mat
	_bogie_mm.extra_cull_margin = 400.0
	_bogie_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_bogie_mm)
	for _i in range(BOGIE_SNOW_COUNT):
		_bogie_seeds.append(Vector3(rng.randf(), rng.randf(), rng.randf()))

	# Layer 4: Locomotive prow snow-plow plume (spray thrown up & backward off the nose wedge)
	var pm := MultiMesh.new()
	pm.transform_format = MultiMesh.TRANSFORM_3D
	pm.instance_count = PROW_PLUME_COUNT
	var p_quad := QuadMesh.new()
	p_quad.size = Vector2(0.9, 0.9)
	pm.mesh = p_quad
	_prow_mat = StandardMaterial3D.new()
	_prow_mat.albedo_texture = flake_tex
	_prow_mat.albedo_color = Color(0.93, 0.97, 1.0, 0.5)
	_prow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_prow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_prow_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_prow_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_prow_mm = MultiMeshInstance3D.new()
	_prow_mm.multimesh = pm
	_prow_mm.material_override = _prow_mat
	_prow_mm.extra_cull_margin = 400.0
	_prow_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_prow_mm)
	for _i in range(PROW_PLUME_COUNT):
		_prow_seeds.append(Vector3(rng.randf(), rng.randf(), rng.randf()))


# Low side sun over the chase camera's shoulder: 16 degrees up, behind the train (-X)
# and to the right (+Z), so the faces aimed at the camera are lit and the far side is in shade.
# world_generator reads Sun.basis.z, which points back along the ray.
func _side_sun_to() -> Vector3:
	var elev := deg_to_rad(16.0)
	var horiz := Vector2(-0.75, 0.50).normalized()
	return Vector3(horiz.x * cos(elev), sin(elev), horiz.y * cos(elev))


func _aim_side_sun() -> void:
	if _sun == null:
		return
	var to_sun := _side_sun_to()
	_sun.look_at(_sun.global_position - to_sun, Vector3.UP)


func get_fog_color() -> Color:
	return _current_fog_color


func get_fog_density() -> float:
	return _env.fog_density if _env != null else 0.0020


func update_weather(gs: GameState, track: TrackSpline, dt: float, t: float, cam_pos: Vector3, cam_mode: String) -> void:
	var blend: Dictionary = gs.get_biome_blend()
	var top_c: Color = blend["sky_top"]
	var mid_c: Color = blend["sky_mid"]
	var hor_c: Color = blend["sky_horizon"]
	var haze_c: Color = blend["haze"]

	match gs.weather_id:
		"whiteout":
			haze_c = haze_c.lerp(Color8(185, 204, 222), 0.78)
			hor_c = hor_c.lerp(Color8(198, 214, 229), 0.72)
		"coldsnap":
			haze_c = haze_c.lerp(Color8(148, 174, 198), 0.58)
		"duststorm":
			haze_c = haze_c.lerp(Color8(152, 166, 178), 0.58)
			hor_c = hor_c.lerp(Color8(172, 184, 196), 0.52)
		"icestorm":
			haze_c = haze_c.lerp(Color8(156, 178, 200), 0.65)
			hor_c = hor_c.lerp(Color8(182, 200, 218), 0.60)
		"aurora_storm":
			mid_c = mid_c.lerp(Color8(26, 86, 98), 0.46)
			hor_c = hor_c.lerp(Color8(84, 164, 162), 0.34)
		_:
			# Cold haze. The horizon is steel, darker than the snow, and still a sky rather than a void.
			haze_c = haze_c.lerp(Color8(176, 194, 210), 0.58)
			hor_c = hor_c.lerp(Color8(118, 140, 160), 0.48)

	var sample_u: float = gs.player_x if gs.started else GameData.TRAIN_TOTAL_LEN * 0.5
	track.eval_frame(clampf(sample_u, 0.0, GameData.TRAIN_TOTAL_LEN))
	var tw: float = track.ev_tunnel_w
	var target_dim: float = clampf((tw - 0.15) / 0.55, 0.0, 1.0) if tw > 0.2 else 0.0
	# Avalanche Tunnel is an open snowshed between twin mountain walls: keep daylight so the
	# snow-draped cliffs and alpine backdrop stay bright (Sub-Glacial Bore keeps its tunnel dim).
	target_dim *= 1.0 - _avalanche_sector_w(track.scroll_s + TrackSpline.U_REF)
	_tunnel_dim += (target_dim - _tunnel_dim) * minf(1.0, dt * 3.5)
	var light_scale: float = 1.0 - _tunnel_dim * 0.84

	# Camera- and position-aware interior vs. open-air exposure blending
	var target_int: float = 0.0
	if gs.started:
		if cam_mode == "follow":
			target_int = 0.0 if gs.player_x < -0.15 else 1.0
		elif cam_mode == "cutaway":
			target_int = 0.58
	if not _interior_blend_init or dt <= 0.0:
		_interior_blend = target_int
		_interior_blend_init = true
	else:
		_interior_blend = lerpf(_interior_blend, target_int, minf(1.0, dt * 4.5))
	var ib: float = _interior_blend

	_current_fog_color = haze_c.lerp(Color8(12, 19, 28), _tunnel_dim * 0.65)
	var enclosed_follow: bool = (gs.started and cam_mode == "follow" and gs.player_x >= -0.15)
	var ext_mask: int = 1 if enclosed_follow else 3
	var cut_dim: float = 0.72 if cam_mode == "cutaway" else 1.0
	var amb_scale: float = lerpf(light_scale, 0.96, ib)
	if _env != null:
		_env.fog_light_color = _current_fog_color
		var base_dens: float = 0.00145
		match gs.weather_id:
			"whiteout": base_dens = 0.0024
			"icestorm": base_dens = 0.0019
			"duststorm": base_dens = 0.0019
			"coldsnap": base_dens = 0.00145
			"clear": base_dens = 0.00095
		var fog_scale: float = 0.62 if cam_mode == "fulltrain" else 0.90
		var target_dens: float = minf(0.0021 if cam_mode == "fulltrain" else 0.0046, base_dens * fog_scale + _tunnel_dim * 0.0018)
		_env.fog_density += (target_dens - _env.fog_density) * minf(1.0, dt * 2.2)
		_env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED if ib > 0.65 else Environment.REFLECTION_SOURCE_SKY
		_env.ambient_light_color = haze_c.lightened(0.05).lerp(Color(0.50, 0.49, 0.48), ib * 0.96)
		# Exterior only is darker, so the snow keeps grey detail. The carriage interior stays at the old exposure.
		_env.ambient_light_energy = lerpf(0.38, 0.50, ib) * amb_scale
		_env.tonemap_exposure = lerpf(0.80, 0.90, ib)
		_env.glow_intensity = lerpf(0.36, 0.24, ib)
		_env.glow_hdr_threshold = lerpf(1.06, 1.12, ib)

	var c_from: String = String(blend["from"])
	var c_to: String = String(blend["to"])
	var c_k: float = float(blend["k"])

	var dl: Color = (DUSK_LOW_MAP.get(c_from, Color(0.94, 0.70, 0.50)) as Color).lerp(DUSK_LOW_MAP.get(c_to, Color(0.94, 0.70, 0.50)) as Color, c_k)
	var dh: Color = (DUSK_HIGH_MAP.get(c_from, Color(0.76, 0.56, 0.48)) as Color).lerp(DUSK_HIGH_MAP.get(c_to, Color(0.76, 0.56, 0.48)) as Color, c_k)
	var al: Color = (AUR_LOW_MAP.get(c_from, Color(0.16, 0.94, 0.68)) as Color).lerp(AUR_LOW_MAP.get(c_to, Color(0.16, 0.94, 0.68)) as Color, c_k)
	var ah: Color = (AUR_HIGH_MAP.get(c_from, Color(0.36, 0.34, 0.78)) as Color).lerp(AUR_HIGH_MAP.get(c_to, Color(0.36, 0.34, 0.78)) as Color, c_k)
	var am: Color = al.lerp(ah, 0.48)
	var af: float = lerpf(float(AUR_FLOOR_MAP.get(c_from, 0.42)), float(AUR_FLOOR_MAP.get(c_to, 0.42)), c_k)

	var aur_str: float = clampf(maxf(float(blend["aurora_base"]), 0.95 if gs.weather_id == "aurora_storm" else (af + 0.10 if gs.weather_id == "clear" else af)), 0.0, 1.0)
	var cloud_cov: float = 0.82 if gs.weather_id == "whiteout" else (0.70 if gs.weather_id in ["icestorm", "snow"] else (0.40 if gs.weather_id == "clear" else 0.56))
	var star_vis: float = 0.24 if gs.weather_id == "whiteout" else (0.95 if gs.weather_id == "clear" else (0.88 if gs.weather_id == "aurora_storm" else 0.62))
	if _sky_shader_mat != null:
		var moon_rot := Basis(Vector3.UP, -track.world_heading_rad) * _moon_base_dir
		_sky_shader_mat.set_shader_parameter("u_top", top_c.lerp(Color(0.09, 0.16, 0.25), 0.32))
		_sky_shader_mat.set_shader_parameter("u_mid", mid_c.lerp(Color(0.22, 0.32, 0.42), 0.32))
		_sky_shader_mat.set_shader_parameter("u_horizon", hor_c.lerp(Color(0.42, 0.50, 0.58), 0.22))
		_sky_shader_mat.set_shader_parameter("u_dusk_low", dl)
		_sky_shader_mat.set_shader_parameter("u_dusk_high", dh)
		_sky_shader_mat.set_shader_parameter("u_aur_sky", al * 0.82)
		_sky_shader_mat.set_shader_parameter("u_moon_dir", moon_rot.normalized())
		_sky_shader_mat.set_shader_parameter("u_cloud_cover", cloud_cov)
		_sky_shader_mat.set_shader_parameter("u_aurora", aur_str)
		_sky_shader_mat.set_shader_parameter("u_star_vis", star_vis)
		_sky_shader_mat.set_shader_parameter("u_time", t)

	# Biome-reactive polar sunlight tri-point lighting (crisp #f2f7ff Sun + pale ice SkyFill + RimLight)
	var sun_map: Dictionary = {
		"europe": Color(0.949, 0.969, 1.0),
		"asia": Color(0.94, 0.96, 1.0),
		"africa": Color(1.0, 0.92, 0.84),
		"north_america": Color(0.949, 0.969, 1.0),
		"south_america": Color(0.96, 0.97, 0.99),
		"oceania": Color(1.0, 0.91, 0.84),
		"antarctica": Color(0.90, 0.97, 1.0),
	}
	var fill_map: Dictionary = {
		"europe": Color(0.60, 0.75, 0.90),
		"asia": Color(0.58, 0.72, 0.88),
		"africa": Color(0.66, 0.72, 0.80),
		"north_america": Color(0.58, 0.74, 0.90),
		"south_america": Color(0.58, 0.74, 0.86),
		"oceania": Color(0.66, 0.70, 0.80),
		"antarctica": Color(0.50, 0.78, 0.88),
	}
	var rim_map: Dictionary = {
		"europe": Color(0.76, 0.88, 1.0),
		"asia": Color(0.72, 0.85, 0.98),
		"africa": Color(0.90, 0.82, 0.74),
		"north_america": Color(0.74, 0.88, 1.0),
		"south_america": Color(0.70, 0.86, 0.94),
		"oceania": Color(0.88, 0.80, 0.74),
		"antarctica": Color(0.52, 0.94, 0.90),
	}
	if _sun != null:
		var sun_tint: Color = (sun_map.get(c_from, Color(0.949, 0.969, 1.0)) as Color).lerp(sun_map.get(c_to, Color(0.949, 0.969, 1.0)) as Color, c_k)
		var sun_energy: float = 1.32 if gs.weather_id == "clear" else (0.96 if gs.weather_id == "whiteout" else 1.22)
		_sun.light_cull_mask = ext_mask
		_sun.light_color = sun_tint
		_sun.light_energy = sun_energy * light_scale * cut_dim
		_sun.shadow_opacity = lerpf(0.65, 0.82, 0.5 if cam_mode == "cutaway" else 0.0)
	if _sky_fill != null:
		var fill_tint: Color = (fill_map.get(c_from, Color(0.60, 0.75, 0.90)) as Color).lerp(fill_map.get(c_to, Color(0.60, 0.75, 0.90)) as Color, c_k)
		var base_fill: float = 0.40 if gs.weather_id == "whiteout" else 0.28
		_sky_fill.light_cull_mask = ext_mask
		_sky_fill.light_color = fill_tint
		_sky_fill.light_energy = base_fill * light_scale * cut_dim
	if _rim_light != null:
		var rim_tint: Color = (rim_map.get(c_from, Color(0.72, 0.86, 0.98)) as Color).lerp(rim_map.get(c_to, Color(0.72, 0.86, 0.98)) as Color, c_k)
		if gs.weather_id == "aurora_storm":
			rim_tint = rim_tint.lerp(Color(0.36, 0.92, 0.74), 0.55)
		var base_rim: float = 0.52 if gs.weather_id == "aurora_storm" else 0.24
		_rim_light.light_cull_mask = ext_mask
		_rim_light.light_color = rim_tint
		_rim_light.light_energy = base_rim * light_scale * cut_dim

	# Polar Aurora ribbons (always softly drifting overhead along forward dusk horizon)
	_aurora_group.visible = aur_str > 0.14
	_aurora_group.rotation.y = -track.world_heading_rad - 1.15
	if _aurora_group.visible:
		for i in range(_aurora_meshes.size()):
			var wave: float = (0.68 + 0.18 * sin(t * 1.1 + i * 1.9)) if gs.weather_id == "aurora_storm" else (0.58 + 0.14 * sin(t * 0.55 + i * 2.1))
			_aurora_mats[i].set_shader_parameter("u_color_low", al)
			_aurora_mats[i].set_shader_parameter("u_color_mid", am)
			_aurora_mats[i].set_shader_parameter("u_color_high", ah)
			_aurora_mats[i].set_shader_parameter("u_time", t)
			_aurora_mats[i].set_shader_parameter("u_strength", clampf(aur_str * wave, 0.0, 0.80))
			_aurora_meshes[i].position.y = 205.0 + i * 48.0 + sin(t * 0.32 + i) * 12.0

	# Curve-safe Multi-Layer Blizzard
	var is_gust: bool = gs.turb_cause_id in ["storm_gust", "bridge_resonance"]
	var turb: float = gs.turb_intensity if gs.started else 0.0
	var intensity: float = clampf(
		(1.0 if gs.weather_id == "whiteout" else (0.90 if gs.weather_id == "icestorm" else (0.68 if gs.weather_id == "coldsnap" else (0.35 if gs.weather_id == "clear" else 0.76)))) + turb * (0.45 if is_gust else 0.20),
		0.25, 1.35
	)
	var wind_speed: float = 26.0 + intensity * 32.0 + gs.throttle_cur * 26.0 + turb * (62.0 if is_gust else 20.0)
	# Speed feel: 0 at STOP, ~0.25 at 1x, 1.0 at FAST (normalized to the 10.0 / 22.8 / 68.1 m/s visual speeds)
	var feel: float = GameState.speed_feel(gs.visual_speed_mps) if gs.started else 0.0
	slipstream_intensity = feel
	var moving_k: float = clampf(gs.throttle_cur / 0.45, 0.0, 1.0) if gs.started else 0.0
	wind_speed += feel * feel * 150.0
	var is_wide: bool = (cam_mode == "fulltrain")
	var hx: float = 135.0 if is_wide else 56.0
	var hz: float = 82.0 if is_wide else 36.0
	var max_y: float = 40.0 if is_wide else 22.0
	var cx: float = GameData.TRAIN_TOTAL_LEN * 0.5 if is_wide else cam_pos.x
	var cy: float = 6.0 if is_wide else cam_pos.y
	var cz: float = 0.0 if is_wide else cam_pos.z

	track.eval_pose(clampf(gs.player_x, 0.0, GameData.TRAIN_TOTAL_LEN))
	var ac_pos: Vector3 = track.ev_pos
	var ac_t: Vector3 = track.ev_tan
	var ac_r: Vector3 = track.ev_right
	var ac_u: Vector3 = track.ev_up
	var ac_basis := Basis(ac_t, ac_u, ac_r)
	var avoid_z_pad: float = GameData.CAR_HALF_W + 2.6
	var far_mm: MultiMesh = _far_snow_mm.multimesh

	_far_snow_mat.albedo_color.a = clampf(0.22 + intensity * 0.24, 0.14, 0.50)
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
		var out_p: Vector3 = p
		var d: Vector3 = p - ac_pos
		var lx: float = d.dot(ac_t)
		if absf(lx) < 72.0:
			var ly: float = d.dot(ac_u)
			if ly > -1.5 and ly < GameData.ROOF_Y + 2.5:
				var lz: float = d.dot(ac_r)
				if absf(lz) < avoid_z_pad:
					out_p += ac_r * ((1.0 if lz >= 0.0 else -1.0) * (GameData.CAR_HALF_W + 3.2 - absf(lz)))
		far_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, out_p))

	_streak_mat.albedo_color.a = clampf(0.08 + intensity * 0.16 + feel * 0.30, 0.05, 0.92)
	var s_len_scale: float = clampf(0.45 + intensity * 0.35, 0.35, 0.90)
	# High-speed slipstream: stretch flakes into long horizontal wind ribbons along the track
	s_len_scale *= 1.0 + feel * feel * 5.5 + feel * 1.2
	var s_thick: float = 1.0 + feel * 0.6
	var streak_basis: Basis = ac_basis.scaled(Vector3(s_len_scale, s_thick, s_thick))
	var streak_mm: MultiMesh = _streak_mm.multimesh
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
		if absf(p.z - cz) < 14.0:
			p.z = cz + (14.0 if p.z >= cz else -14.0)
		_streak_pos[i] = p
		var out_p: Vector3 = p
		var d: Vector3 = p - ac_pos
		var lx: float = d.dot(ac_t)
		if absf(lx) < 72.0:
			var ly: float = d.dot(ac_u)
			if ly > -1.5 and ly < GameData.ROOF_Y + 2.5:
				var lz: float = d.dot(ac_r)
				if absf(lz) < avoid_z_pad:
					out_p += ac_r * ((1.0 if lz >= 0.0 else -1.0) * (GameData.CAR_HALF_W + 3.2 - absf(lz)))
		streak_mm.set_instance_transform(i, Transform3D(streak_basis, out_p))

	_bogie_mm.visible = not enclosed_follow
	if _bogie_mm.visible:
		_bogie_mat.albedo_color.a = clampf(0.24 + intensity * 0.24 + feel * 0.25, 0.16, 0.85)
		var bogie_mm: MultiMesh = _bogie_mm.multimesh
		var bogie_rate: float = 1.1 + gs.throttle_cur * 1.4 + feel * 2.2
		var bogie_back: float = 14.0 + feel * 30.0
		var bogie_out: float = 2.5 + feel * 2.2
		var bogie_scl: float = 1.0 + feel * 0.9
		for i in range(BOGIE_SNOW_COUNT):
			var sd: Vector3 = _bogie_seeds[i]
			var ph: float = fposmod(t * bogie_rate + sd.x * 10.0, 1.0)
			var u: float = sd.y * (GameData.TRAIN_TOTAL_LEN + 16.0) - 4.0
			var side: float = 1.0 if (i & 1) == 0 else -1.0
			track.eval_pose(u - ph * bogie_back)
			var oz: float = side * (GameData.CAR_HALF_W + 0.55 + ph * bogie_out + sd.z * 0.8)
			var oy: float = -0.35 + ph * (2.1 + feel * 1.6) + sin(t * 7.0 + float(i)) * 0.22
			var pos: Vector3 = track.ev_pos + track.ev_right * oz + track.ev_up * oy
			bogie_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * bogie_scl * (0.6 + ph * 0.8)), pos))

	# Loco prow snow-plow plume: grows with speed, blasted backward along the hull at FAST
	if _prow_mm != null:
		_prow_mm.visible = not enclosed_follow and moving_k > 0.02
		if _prow_mm.visible:
			_prow_mat.albedo_color.a = clampf(0.22 + moving_k * 0.18 + feel * 0.45, 0.0, 0.85)
			var prow_mm: MultiMesh = _prow_mm.multimesh
			var prow_rate: float = 0.55 + gs.throttle_cur * 0.5 + feel * 1.4
			var nose_u: float = GameData.TRAIN_TOTAL_LEN + 3.2
			for i in range(PROW_PLUME_COUNT):
				var sd: Vector3 = _prow_seeds[i]
				var ph: float = fposmod(t * prow_rate + sd.x, 1.0)
				var side: float = sd.y * 2.0 - 1.0
				# plume fans out sideways and upward from the prow, then streams back
				var back: float = ph * (10.0 + feel * 55.0)
				var lat: float = side * (0.6 + ph * (3.0 + feel * 5.0)) + (sd.z - 0.5) * 0.8
				var up_h: float = -0.6 + sin(ph * PI) * (2.2 + feel * 4.5) * (0.5 + sd.z * 0.5) - ph * ph * 1.2
				track.eval_pose(nose_u - back * 0.35 + ph * 2.0)
				var fwd_off: float = (1.0 - ph) * (2.5 + feel * 3.0)
				var pos: Vector3 = track.ev_pos + track.ev_tan * fwd_off + track.ev_right * lat + track.ev_up * up_h
				var scl: float = (0.35 + ph * 1.5) * (0.7 + moving_k * 0.3 + feel * 1.1)
				prow_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * scl), pos))


func _avalanche_sector_w(ws: float) -> float:
	var s: float = fposmod(ws, TrackSpline.TRACK_CYCLE_LEN)
	if s >= 4560.0 and s <= 5340.0:
		return 1.0
	if s > 4380.0 and s < 4560.0:
		return smoothstep(4380.0, 4560.0, s)
	if s > 5340.0 and s < 5520.0:
		return 1.0 - smoothstep(5340.0, 5520.0, s)
	return 0.0
