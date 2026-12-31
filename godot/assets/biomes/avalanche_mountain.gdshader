shader_type spatial;
render_mode cull_disabled, specular_disabled;

// Procedural snow/rock for the Avalanche Tunnel flanking mountain walls.
// The Colab GLBs carry only a baked AO (their procedural Blender colour did not export),
// so the approved v3 look is rebuilt here from slope + altitude in the segment's own space.
uniform sampler2D u_ao : hint_default_white;
uniform float u_use_ao = 1.0;
uniform float u_ao_strength = 0.0; // fragmented smart-UV AO bleeds dark rectangles; keep off
uniform float u_flip_normals = 0.0;
uniform vec3 u_rock_dark = vec3(0.118, 0.155, 0.216);
uniform vec3 u_rock_light = vec3(0.250, 0.318, 0.412);
uniform vec3 u_snow = vec3(0.790, 0.840, 0.895);
uniform vec3 u_snow_shade = vec3(0.580, 0.680, 0.795);

varying vec3 v_local;
varying vec3 v_lnormal;

float hash3(vec3 p) {
	p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float vnoise(vec3 x) {
	vec3 i = floor(x);
	vec3 f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y),
		f.z);
}

float fbm(vec3 p) {
	float a = 0.5;
	float s = 0.0;
	for (int i = 0; i < 4; i++) {
		s += a * vnoise(p);
		p = p * 2.07 + vec3(1.7, 9.2, 3.1);
		a *= 0.5;
	}
	return s / 0.9375;
}

void vertex() {
	v_local = VERTEX;
	float flip = u_flip_normals > 0.5 ? -1.0 : 1.0;
	v_lnormal = NORMAL * flip;
	NORMAL = NORMAL * flip;
}

void fragment() {
	vec3 n = normalize(v_lnormal);
	float up = n.y;
	float rock_n = fbm(v_local * 0.035) * 0.6 + fbm(v_local * 0.16) * 0.4;
	float strata = sin(v_local.y * 0.45 + rock_n * 3.8) * 0.5 + 0.5;
	float crevice_ao = mix(0.66, 1.0, smoothstep(0.16, 0.64, rock_n * 0.65 + strata * 0.35));
	vec3 rock = mix(u_rock_dark, u_rock_light, smoothstep(0.26, 0.76, rock_n * 0.7 + strata * 0.3)) * crevice_ao;
	float slope_n = fbm(v_local * 0.05);
	float up_j = up + (slope_n - 0.5) * 0.16;
	float snow_slope = smoothstep(0.27, 0.41, up_j);
	float alt = mix(0.78, 1.0, smoothstep(0.0, 120.0, v_local.y));
	float snow = snow_slope * alt;
	float summit = smoothstep(120.0, 230.0, v_local.y) * smoothstep(0.22, 0.48, up_j);
	snow = max(snow, summit * 0.85);
	// vertical snow streaks / avalanche chutes down the cliff faces
	float streak_n = fbm(vec3(v_local.x * 0.075, v_local.y * 0.012, v_local.z * 0.075));
	float streak = smoothstep(0.56, 0.70, streak_n) * smoothstep(0.02, 0.20, up_j) * smoothstep(-4.0, 14.0, v_local.y);
	snow = max(snow, streak * 0.80);
	float patch = smoothstep(0.25, 0.6, fbm(v_local * 0.03)) * 0.35 + 0.65;
	snow = clamp(snow * patch, 0.0, 1.0);
	float sastrugi = fbm(vec3(v_local.x * 0.09, v_local.y * 0.04, v_local.z * 0.22));
	vec3 snow_col = mix(u_snow_shade, u_snow, smoothstep(0.28, 0.76, sastrugi));
	vec3 col = mix(rock, snow_col, snow);
	float ao = mix(1.0, texture(u_ao, UV).r, u_use_ao * u_ao_strength);
	ALBEDO = clamp(col * ao, vec3(0.0), vec3(0.88));
	ROUGHNESS = mix(0.90, 0.74, snow);
	SPECULAR = 0.16;
}
