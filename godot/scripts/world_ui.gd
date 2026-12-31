class_name MeridianWorldUI
extends CanvasLayer

# Complete Meridian HUD, Title Screen, Bottom 10-Carriage Bar, 5-Tab Command Drawer,
# NPC Dialogue Modal, Timed Event Card, Ending/Game Over Modal, and Status Vignettes.

signal start_requested
signal restart_requested
signal sandbox_toggled
signal catastrophe_toggled
signal throttle_selected(v: float)
signal camera_cycle_requested
signal zoom_requested(dir: float)
signal biome_cycle_requested
signal track_cycle_requested
signal carriage_clicked(idx: int)
signal interact_clicked
signal interact_hold_changed(pressed: bool)
signal repair_strike_requested
signal repair_cancel_requested
signal climb_clicked
signal pause_toggled
signal mute_toggled
signal volume_changed(v: float)

const C_INK := Color("#0b0f13")
const C_PANEL := Color("#0d1218")
const C_LINE := Color("#2c3944")
const C_PAPER := Color("#e8e2d4")
const C_MUTED := Color("#9aa7b0")
const C_AMBER := Color("#e09a2e")
const C_AMBER2 := Color("#ffb84d")
const C_RED := Color("#d95f43")
const C_GREEN := Color("#7fb069")
const C_EMERALD := Color("#6ee7b7")

var _gs: GameState
var _player: MeridianPlayerController
var _track: TrackSpline
var _sound: SoundEngine

var _root: Control
var _title_overlay: Control
var _title_sandbox_btn: Button
var _title_cat_btn: Button
var _hud_layer: Control
var _turb_vignette: ColorRect
var _frost_vignette: ColorRect
var _speed_lines: ColorRect
var _speed_lines_mat: ShaderMaterial
var speed_lines_alpha: float = 0.0

# Top HUD widgets
var _hud_ch_lbl: Label
var _hud_stats_lbl: Label
var _pause_btn: Button
var _mute_btn: Button
var _vol_slider: HSlider
var _sandbox_btn: Button
var _cat_btn: Button
var _throttle_btns: Dictionary = {}
var _continent_btn: Button
var _track_btn: Button
var _camera_btn: Button
var _res_lbls: Dictionary = {}
var _res_panels: Dictionary = {}
var _health_lbl: Label
var _health_panel: PanelContainer
var _cmd_btn: Button

# Dynamic banners
var _turb_banner: PanelContainer
var _turb_lbl: Label
var _landmark_banner: PanelContainer
var _landmark_kicker: Label
var _landmark_title: Label
var _landmark_sub: Label
var _landmark_timer: float = 0.0
var _stop_badge: PanelContainer
var _stop_lbl: Label
var _obj_btn: Button
var _flash_panel: PanelContainer
var _flash_lbl: Label
var _flash_timer: float = 0.0

# Floating prompt
var _prompt_btn: Button
var _car_bar_btns: Array[Button] = []
var _car_bar_bars: Array[ColorRect] = []
var _car_bar_thermal: Array[ColorRect] = []

# Phase 1 survival HUD
var _thermal_panel: PanelContainer
var _thermal_lbl: Label
var _overdrive_btn: Button
var _stress_panel: PanelContainer
var _stress_lbl: Label
var _stress_bar: ColorRect
var _cold_badge: PanelContainer
var _cold_lbl: Label
var _bulk_hint: PanelContainer
var _bulk_hint_lbl: Label

# Interactive survival UI
var _hold_bar_bg: ColorRect
var _hold_bar_fill: ColorRect
var _hold_bar_lbl: Label
var _frost_cur: float = 0.2
var _car_bar_hazard: Array[Label] = []
var _repair_panel: PanelContainer
var _repair_title: Label
var _repair_info: Label
var _repair_track: Control
var _repair_zone: ColorRect
var _repair_needle: ColorRect
var _repair_hits_lbl: Label
var _repair_btn: Button
var _repair_cancel_btn: Button
var _hazard_banner: PanelContainer
var _hazard_banner_lbl: Label

# Right Command Drawer
var _drawer_open: bool = false
var _drawer_tab: String = "car"
var _drawer_panel: PanelContainer
var _drawer_body: VBoxContainer
var _tab_btns: Dictionary = {}
var _passenger_filter: String = ""

# Event Card
var _event_card: PanelContainer
var _event_bar: ColorRect
var _event_kicker: Label
var _event_title: Label
var _event_timer_lbl: Label
var _event_body: Label
var _event_choices_box: VBoxContainer
var _event_min: bool = false

# Dialogue Modal
var _dlg_overlay: ColorRect
var _dlg_name: Label
var _dlg_role: Label
var _dlg_text: Label
var _dlg_listen_btn: Button
var _dlg_help_btn: Button
var _dlg_tech_btn: Button
var _dlg_triage_btn: Button
var _sick_panel: PanelContainer
var _sick_lbl: Label
var _carry_panel: PanelContainer
var _carry_lbl: Label
var _carry_drop_btn: Button
var _dlg_open_log_btn: Button
var _dlg_role_opt: OptionButton

# Engineering Log Reader Modal
var _log_overlay: ColorRect
var _log_kicker: Label
var _log_title: Label
var _log_author: Label
var _log_body: Label
var _log_impact: Label
var _log_telemetry: Label

# Diegetic Inspection Card Modal
var _inspection_overlay: ColorRect
var _insp_kicker: Label
var _insp_title: Label
var _insp_body: Label
var _insp_telemetry: Label
var _insp_shown_id: String = ""

# Game Over / Ending Modal
var _over_overlay: ColorRect
var _over_kicker: Label
var _over_title: Label
var _over_body: Label
var _over_stats: Label

var _dirty_drawer: bool = true
var _ui_acc: float = 0.0


func setup(gs: GameState, player: MeridianPlayerController, track: TrackSpline, snd: SoundEngine) -> void:
	_gs = gs
	_player = player
	_track = track
	_sound = snd

	_build_ui()
	_build_interactive_ui()
	_gs.state_changed.connect(func(): _dirty_drawer = true; refresh_hud())
	_gs.log_message.connect(func(msg: String): _show_flash(msg))
	_gs.event_raised.connect(func(ev: Dictionary, _k: String): _render_event_card(ev))
	_gs.event_closed.connect(func(): if _event_card != null: _event_card.visible = false)
	_gs.landmark_entered.connect(_show_landmark_banner)
	refresh_hud()


func _style(bg: Color, border: Color = C_LINE, bw: int = 1, radius: int = 6, pad_h: int = 8, pad_v: int = 4) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad_h
	sb.content_margin_right = pad_h
	sb.content_margin_top = pad_v
	sb.content_margin_bottom = pad_v
	return sb


func _mk_btn(txt: String, border: Color = Color(1, 1, 1, 0.16), bg: Color = Color(0, 0, 0, 0.60), fsize: int = 11) -> Button:
	var b := Button.new()
	b.text = txt
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_stylebox_override("normal", _style(bg, border, 1, 6, 8, 4))
	b.add_theme_stylebox_override("hover", _style(bg.lightened(0.12), C_AMBER, 1, 6, 8, 4))
	b.add_theme_stylebox_override("pressed", _style(C_AMBER, C_AMBER, 1, 6, 8, 4))
	b.add_theme_color_override("font_color", C_PAPER)
	b.add_theme_color_override("font_pressed_color", C_INK)
	b.add_theme_font_size_override("font_size", fsize)
	return b


func _mk_lbl(txt: String, fsize: int = 12, col: Color = C_PAPER) -> Label:
	var l := Label.new()
	l.text = txt
	l.add_theme_font_size_override("font_size", fsize)
	l.add_theme_color_override("font_color", col)
	return l


func _build_ui() -> void:
	layer = 20
	_root = Control.new()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	# Dynamic crystalline frost-rime & cinema corner vignette shader
	_frost_vignette = ColorRect.new()
	_frost_vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_frost_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var f_shader := Shader.new()
	f_shader.code = """
shader_type canvas_item;
uniform float u_frost = 0.35;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void fragment() {
	vec2 uv = UV * 2.0 - 1.0;
	float r = length(uv * vec2(0.86, 0.96));
	float vig = smoothstep(0.68, 1.38, r);
	float n = vnoise(UV * 16.0) * 0.65 + vnoise(UV * 38.0) * 0.35;
	float frost_edge = smoothstep(0.76 - u_frost * 0.14, 1.30, r + (n - 0.5) * 0.28) * u_frost;
	vec3 dark_vig = vec3(0.02, 0.04, 0.06);
	vec3 ice_col = vec3(0.68, 0.84, 0.96);
	vec3 col = mix(dark_vig, ice_col, clamp(frost_edge * 1.4, 0.0, 1.0));
	float alpha = clamp(vig * 0.42 + frost_edge * 0.26, 0.0, 0.58);
	COLOR = vec4(col, alpha);
}
"""
	var f_mat := ShaderMaterial.new()
	f_mat.shader = f_shader
	f_mat.set_shader_parameter("u_frost", 0.35)
	_frost_vignette.material = f_mat
	_root.add_child(_frost_vignette)

	# High-speed slipstream speed-lines vignette (fades in above ~750 km/h, FAST only)
	_speed_lines = ColorRect.new()
	_speed_lines.name = "SpeedLinesVignette"
	_speed_lines.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_speed_lines.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var s_shader := Shader.new()
	s_shader.code = """
shader_type canvas_item;
uniform float u_alpha = 0.0;
uniform float u_time = 0.0;

float hash11(float p) {
	p = fract(p * 0.1031);
	p *= p + 33.33;
	p *= p + p;
	return fract(p);
}

void fragment() {
	if (u_alpha <= 0.001) {
		COLOR = vec4(0.0);
	} else {
		vec2 p = UV - vec2(0.5);
		p.x *= 1.6;
		float r = length(p);
		float ang = atan(p.y, p.x);
		float a01 = ang / 6.2831853 + 0.5;
		float lines = 0.0;
		for (int k = 0; k < 3; k++) {
			float bands = 70.0 + float(k) * 53.0;
			float id = floor(a01 * bands);
			float f = fract(a01 * bands);
			float h = hash11(id + float(k) * 17.0);
			float w = 0.10 + h * 0.12;
			float lane = smoothstep(0.5 - w, 0.5, f) * (1.0 - smoothstep(0.5, 0.5 + w, f));
			float flow = fract(r * (1.6 + h * 1.2) - u_time * (1.4 + h * 1.6) + h);
			float dash = smoothstep(0.0, 0.35, flow) * (1.0 - smoothstep(0.55, 1.0, flow));
			lines += lane * dash * step(0.35, h);
		}
		float edge = smoothstep(0.30, 0.62, r);
		float a = clamp(lines, 0.0, 1.0) * edge * u_alpha;
		COLOR = vec4(0.90, 0.96, 1.0, a);
	}
}
"""
	_speed_lines_mat = ShaderMaterial.new()
	_speed_lines_mat.shader = s_shader
	_speed_lines_mat.set_shader_parameter("u_alpha", 0.0)
	_speed_lines.material = _speed_lines_mat
	_root.add_child(_speed_lines)

	# Severe turbulence pulsing red overlay
	_turb_vignette = ColorRect.new()
	_turb_vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_turb_vignette.color = Color(0.85, 0.22, 0.16, 0.0)
	_turb_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_turb_vignette.visible = false
	_root.add_child(_turb_vignette)

	_build_hud()
	_build_drawer()
	_build_event_card()
	_build_dialogue_modal()
	_build_log_modal()
	_build_inspection_modal()
	_build_over_modal()
	_build_title_overlay()


func _build_title_overlay() -> void:
	_title_overlay = ColorRect.new()
	_title_overlay.name = "TitleOverlay"
	_title_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_title_overlay.color = Color(0.03, 0.05, 0.07, 0.42)
	_root.add_child(_title_overlay)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_title_overlay.add_child(center)

	var card := PanelContainer.new()
	card.custom_minimum_size = Vector2(590, 0)
	card.add_theme_stylebox_override("panel", _style(Color(0.05, 0.07, 0.09, 0.94), C_LINE, 1, 10, 0, 0))
	center.add_child(card)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 0)
	card.add_child(vb)

	var tex_path: String = "res://assets/ui/train-ref.png"
	if ResourceLoader.exists(tex_path):
		var hero := TextureRect.new()
		hero.texture = load(tex_path)
		hero.custom_minimum_size = Vector2(590, 178)
		hero.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		hero.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		vb.add_child(hero)

	var pad := MarginContainer.new()
	for side in ["left", "right", "top", "bottom"]:
		pad.add_theme_constant_override("margin_%s" % side, 18)
	vb.add_child(pad)

	var inner := VBoxContainer.new()
	inner.add_theme_constant_override("separation", 9)
	pad.add_child(inner)

	inner.add_child(_mk_lbl("3D THIRD-PERSON · A CIVILISATION ON RAILS", 10, C_AMBER))
	inner.add_child(_mk_lbl("The council is dead. The train is yours.", 26, C_PAPER))
	var desc := _mk_lbl("Walk both decks of all ten 3D carriages, climb the ladders, and govern face to face with sixteen crew members across five chapters and seven frozen continents.", 12, Color("#c8cfd4"))
	desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	inner.add_child(desc)

	var hints := HBoxContainer.new()
	hints.add_theme_constant_override("separation", 6)
	for htxt in ["WASD · walk", "P / TAB · cmd", "SPACE · climb", "E · talk/act", "V · camera"]:
		var hp := PanelContainer.new()
		hp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		hp.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.35), C_LINE, 1, 5, 4, 5))
		var hl := _mk_lbl(htxt, 10, C_MUTED)
		hl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		hp.add_child(hl)
		hints.add_child(hp)
	inner.add_child(hints)

	var play_btn := _mk_btn("TAKE COMMAND", C_AMBER, C_AMBER, 18)
	play_btn.name = "TakeCommandBtn"
	play_btn.custom_minimum_size = Vector2(0, 48)
	play_btn.add_theme_color_override("font_color", C_INK)
	play_btn.add_theme_stylebox_override("normal", _style(C_AMBER, C_AMBER, 1, 6, 12, 8))
	play_btn.add_theme_stylebox_override("hover", _style(C_AMBER2, C_AMBER2, 1, 6, 12, 8))
	play_btn.pressed.connect(func(): start_requested.emit())
	inner.add_child(play_btn)

	_title_sandbox_btn = _mk_btn("SANDBOX MODE: OFF", C_LINE, Color(0, 0, 0, 0.35), 13)
	_title_sandbox_btn.name = "TitleSandboxBtn"
	_title_sandbox_btn.custom_minimum_size = Vector2(0, 38)
	_title_sandbox_btn.pressed.connect(func(): sandbox_toggled.emit())
	inner.add_child(_title_sandbox_btn)

	_title_cat_btn = _mk_btn("CATASTROPHE EVENTS: ON", C_AMBER, Color(0.22, 0.14, 0.05, 0.55), 13)
	_title_cat_btn.name = "TitleCatastropheBtn"
	_title_cat_btn.custom_minimum_size = Vector2(0, 38)
	_title_cat_btn.pressed.connect(func(): catastrophe_toggled.emit())
	inner.add_child(_title_cat_btn)


func _build_hud() -> void:
	_hud_layer = Control.new()
	_hud_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_hud_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_hud_layer)

	var top_vb := VBoxContainer.new()
	top_vb.anchor_right = 1.0
	top_vb.offset_left = 8.0
	top_vb.offset_top = 8.0
	top_vb.offset_right = -8.0
	top_vb.add_theme_constant_override("separation", 5)
	top_vb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud_layer.add_child(top_vb)

	# Row 1: Main status + throttle + continent/track/camera + resources
	var row1 := HFlowContainer.new()
	row1.add_theme_constant_override("h_separation", 6)
	row1.add_theme_constant_override("v_separation", 4)
	row1.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_vb.add_child(row1)

	# Left cluster pill
	var left_p := PanelContainer.new()
	left_p.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.65), Color(1, 1, 1, 0.16), 1, 14, 8, 4))
	row1.add_child(left_p)
	var lhb := HBoxContainer.new()
	lhb.add_theme_constant_override("separation", 6)
	left_p.add_child(lhb)

	var info_vb := VBoxContainer.new()
	info_vb.add_theme_constant_override("separation", 0)
	_hud_ch_lbl = _mk_lbl("CH 1 · DAY 1", 12, C_PAPER)
	_hud_stats_lbl = _mk_lbl("0.0 km · 0 km/h", 10, C_MUTED)
	info_vb.add_child(_hud_ch_lbl)
	info_vb.add_child(_hud_stats_lbl)
	lhb.add_child(info_vb)

	_pause_btn = _mk_btn("II", Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.4), 10)
	_pause_btn.pressed.connect(func(): pause_toggled.emit())
	lhb.add_child(_pause_btn)

	var rst := _mk_btn("RST", Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.4), 10)
	rst.pressed.connect(func(): restart_requested.emit())
	lhb.add_child(rst)

	_mute_btn = _mk_btn("SND", Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.4), 10)
	_mute_btn.pressed.connect(func(): mute_toggled.emit())
	lhb.add_child(_mute_btn)

	_vol_slider = HSlider.new()
	_vol_slider.min_value = 0.0
	_vol_slider.max_value = 1.0
	_vol_slider.step = 0.02
	_vol_slider.value = _sound.volume
	_vol_slider.custom_minimum_size = Vector2(54, 18)
	_vol_slider.value_changed.connect(func(val: float): volume_changed.emit(val))
	lhb.add_child(_vol_slider)

	_sandbox_btn = _mk_btn("SBX OFF", Color(1, 1, 1, 0.18), Color(0, 0, 0, 0.4), 10)
	_sandbox_btn.pressed.connect(func(): sandbox_toggled.emit())
	lhb.add_child(_sandbox_btn)

	_cat_btn = _mk_btn("CAT ON", C_AMBER, Color(0.26, 0.14, 0.04, 0.72), 10)
	_cat_btn.name = "HudCatastropheBtn"
	_cat_btn.tooltip_text = "Toggle optional catastrophe / turbulence events"
	_cat_btn.pressed.connect(func(): catastrophe_toggled.emit())
	lhb.add_child(_cat_btn)

	for th in GameData.THROTTLES:
		var tv: float = float(th["v"])
		var tb := _mk_btn(String(th["label"]), Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.45), 10)
		tb.pressed.connect(func(): throttle_selected.emit(tv))
		lhb.add_child(tb)
		_throttle_btns[String(th["label"])] = tb

	# Center cluster: Continent / Track / Camera / Zoom
	_continent_btn = _mk_btn("EU Europe", Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.62), 10)
	_continent_btn.pressed.connect(func(): biome_cycle_requested.emit())
	row1.add_child(_continent_btn)

	_track_btn = _mk_btn("^ Mountain Ledge", Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.62), 10)
	_track_btn.pressed.connect(func(): track_cycle_requested.emit())
	row1.add_child(_track_btn)

	_camera_btn = _mk_btn("CAM: 3RD PERSON", C_AMBER, Color(0, 0, 0, 0.62), 10)
	_camera_btn.pressed.connect(func(): camera_cycle_requested.emit())
	row1.add_child(_camera_btn)

	var zo := _mk_btn("-", Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.62), 12)
	zo.pressed.connect(func(): zoom_requested.emit(1.0))
	row1.add_child(zo)
	var zi := _mk_btn("+", Color(1, 1, 1, 0.16), Color(0, 0, 0, 0.62), 12)
	zi.pressed.connect(func(): zoom_requested.emit(-1.0))
	row1.add_child(zi)

	# Row 2: Resources + Health + Passengers + CMD
	var row2 := HFlowContainer.new()
	row2.add_theme_constant_override("h_separation", 4)
	row2.add_theme_constant_override("v_separation", 3)
	row2.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_vb.add_child(row2)

	var short_res := {"food": "FOD", "water": "WTR", "heat": "HT", "medicine": "MED", "parts": "PRT", "morale": "MOR", "order": "ORD"}
	for rk in GameData.RES_KEYS:
		var rp := PanelContainer.new()
		rp.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), Color(1, 1, 1, 0.15), 1, 10, 6, 2))
		var rl := _mk_lbl("%s 50" % short_res[rk], 10, C_PAPER)
		rp.add_child(rl)
		row2.add_child(rp)
		_res_lbls[rk] = rl
		_res_panels[rk] = rp

	_health_panel = PanelContainer.new()
	_health_panel.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), Color(1, 1, 1, 0.15), 1, 10, 6, 2))
	_health_lbl = _mk_lbl("HP 100", 10, C_PAPER)
	_health_panel.add_child(_health_lbl)
	row2.add_child(_health_panel)

	var p_btn := _mk_btn("CREW (P)", Color(1, 1, 1, 0.2), Color(0, 0, 0, 0.62), 10)
	p_btn.pressed.connect(func(): toggle_drawer("passengers"))
	row2.add_child(p_btn)

	_cmd_btn = _mk_btn("CMD (Tab)", Color(1, 1, 1, 0.2), Color(0, 0, 0, 0.62), 10)
	_cmd_btn.pressed.connect(func(): toggle_drawer("car"))
	row2.add_child(_cmd_btn)

	# Current carriage temperature + tier
	_thermal_panel = PanelContainer.new()
	_thermal_panel.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), Color(1, 1, 1, 0.15), 1, 10, 6, 2))
	_thermal_lbl = _mk_lbl("14°C · Livable", 10, C_PAPER)
	_thermal_panel.add_child(_thermal_lbl)
	_thermal_panel.tooltip_text = "Temperature of the carriage you are in"
	row2.add_child(_thermal_panel)

	# Reactor Overdrive toggle + core stress bar
	_overdrive_btn = _mk_btn("OVERDRIVE", Color(1, 1, 1, 0.18), Color(0, 0, 0, 0.5), 10)
	_overdrive_btn.name = "HudOverdriveBtn"
	_overdrive_btn.tooltip_text = "Reactor Overdrive: +4 grid capacity, +14°C train-wide, builds core stress"
	_overdrive_btn.disabled = true
	_overdrive_btn.focus_mode = Control.FOCUS_NONE
	_overdrive_btn.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overdrive_btn.tooltip_text = "Reactor Overdrive status — pull the 3D lever in 10 · LOCO to toggle"
	row2.add_child(_overdrive_btn)

	_stress_panel = PanelContainer.new()
	_stress_panel.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), Color(1, 1, 1, 0.15), 1, 10, 6, 2))
	_stress_panel.custom_minimum_size = Vector2(86, 0)
	var stv := VBoxContainer.new()
	stv.add_theme_constant_override("separation", 1)
	_stress_lbl = _mk_lbl("CORE 0%", 9, C_MUTED)
	stv.add_child(_stress_lbl)
	var st_track := Control.new()
	st_track.custom_minimum_size = Vector2(74, 4)
	var st_bg := ColorRect.new()
	st_bg.color = Color(1, 1, 1, 0.12)
	st_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	st_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	st_track.add_child(st_bg)
	_stress_bar = ColorRect.new()
	_stress_bar.color = C_GREEN
	_stress_bar.anchor_top = 0.0
	_stress_bar.anchor_bottom = 1.0
	_stress_bar.anchor_left = 0.0
	_stress_bar.anchor_right = 0.0
	_stress_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	st_track.add_child(_stress_bar)
	stv.add_child(st_track)
	_stress_panel.add_child(stv)
	_stress_panel.tooltip_text = "Reactor core stress — 100% triggers an emergency SCRAM"
	row2.add_child(_stress_panel)

	# Sickness readout (shown beside MED when anyone is sick)
	_sick_panel = PanelContainer.new()
	_sick_panel.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), Color(1, 1, 1, 0.15), 1, 10, 6, 2))
	_sick_lbl = _mk_lbl("SICK 0", 10, C_PAPER)
	_sick_panel.add_child(_sick_lbl)
	_sick_panel.tooltip_text = "Sick + gravely ill patients vs beds in 08 · MED"
	_sick_panel.visible = false
	row2.add_child(_sick_panel)

	# Carrying badge + [Q] Drop button
	_carry_panel = PanelContainer.new()
	_carry_panel.add_theme_stylebox_override("panel", _style(Color(0.03, 0.20, 0.14, 0.88), C_EMERALD, 1, 10, 8, 2))
	var carry_hb := HBoxContainer.new()
	carry_hb.add_theme_constant_override("separation", 6)
	_carry_lbl = _mk_lbl("CARRYING: HERB CRATE", 10, C_EMERALD)
	carry_hb.add_child(_carry_lbl)
	_carry_drop_btn = _mk_btn("[Q] Drop", C_AMBER, Color(0.14, 0.10, 0.04, 0.82), 9)
	_carry_drop_btn.add_theme_stylebox_override("normal", _style(Color(0.14, 0.10, 0.04, 0.82), C_AMBER, 1, 6, 6, 1))
	_carry_drop_btn.add_theme_stylebox_override("hover", _style(Color(0.24, 0.16, 0.06, 0.92), C_AMBER2, 1, 6, 6, 1))
	_carry_drop_btn.pressed.connect(func(): _sound.unlock(); _gs.drop_carried_item())
	carry_hb.add_child(_carry_drop_btn)
	_carry_panel.add_child(carry_hb)
	_carry_panel.visible = false
	row2.add_child(_carry_panel)

	# Objective chip
	_obj_btn = _mk_btn("0/4 · Objective", Color(0.88, 0.60, 0.18, 0.45), Color(0, 0, 0, 0.56), 10)
	_obj_btn.pressed.connect(func(): toggle_drawer("story"))
	top_vb.add_child(_obj_btn)

	# Center banners
	_turb_banner = PanelContainer.new()
	_turb_banner.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_turb_banner.add_theme_stylebox_override("panel", _style(Color(0.16, 0.05, 0.04, 0.90), C_RED, 1, 6, 14, 6))
	_turb_lbl = _mk_lbl("", 11, C_PAPER)
	_turb_banner.add_child(_turb_lbl)
	_turb_banner.visible = false
	top_vb.add_child(_turb_banner)

	_landmark_banner = PanelContainer.new()
	_landmark_banner.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_landmark_banner.add_theme_stylebox_override("panel", _style(Color(0.05, 0.07, 0.09, 0.88), C_AMBER, 1, 8, 16, 7))
	var lmvb := VBoxContainer.new()
	lmvb.add_theme_constant_override("separation", 1)
	_landmark_kicker = _mk_lbl("", 9, C_AMBER)
	_landmark_kicker.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_landmark_title = _mk_lbl("", 18, C_PAPER)
	_landmark_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_landmark_sub = _mk_lbl("", 10, C_MUTED)
	_landmark_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lmvb.add_child(_landmark_kicker)
	lmvb.add_child(_landmark_title)
	lmvb.add_child(_landmark_sub)
	_landmark_banner.add_child(lmvb)
	_landmark_banner.visible = false
	top_vb.add_child(_landmark_banner)

	_stop_badge = PanelContainer.new()
	_stop_badge.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_stop_badge.add_theme_stylebox_override("panel", _style(Color(0.18, 0.05, 0.05, 0.85), C_RED, 1, 5, 10, 4))
	_stop_lbl = _mk_lbl("", 10, Color("#ffb3a8"))
	_stop_badge.add_child(_stop_lbl)
	_stop_badge.visible = false
	top_vb.add_child(_stop_badge)

	_cold_badge = PanelContainer.new()
	_cold_badge.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_cold_badge.add_theme_stylebox_override("panel", _style(Color(0.03, 0.08, 0.18, 0.88), Color("#4f86d9"), 1, 5, 10, 4))
	_cold_lbl = _mk_lbl("", 10, Color("#bfe6ff"))
	_cold_badge.add_child(_cold_lbl)
	_cold_badge.visible = false
	top_vb.add_child(_cold_badge)

	_bulk_hint = PanelContainer.new()
	_bulk_hint.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_bulk_hint.add_theme_stylebox_override("panel", _style(Color(0.18, 0.05, 0.04, 0.88), C_RED, 1, 5, 10, 4))
	_bulk_hint_lbl = _mk_lbl("Bulkhead sealed — press [E] to unseal", 10, Color("#ffb3a8"))
	_bulk_hint.add_child(_bulk_hint_lbl)
	_bulk_hint.visible = false
	top_vb.add_child(_bulk_hint)

	_flash_panel = PanelContainer.new()
	_flash_panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_flash_panel.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.72), Color(0.88, 0.60, 0.18, 0.42), 1, 5, 12, 4))
	_flash_lbl = _mk_lbl("", 11, Color("#ffd9a0"))
	_flash_panel.add_child(_flash_lbl)
	_flash_panel.visible = false
	top_vb.add_child(_flash_panel)

	# Floating world interaction prompt
	_prompt_btn = _mk_btn("[E] Interact", C_AMBER, Color(0, 0, 0, 0.78), 11)
	_prompt_btn.pressed.connect(func(): interact_clicked.emit())
	_prompt_btn.button_down.connect(func(): interact_hold_changed.emit(true))
	_prompt_btn.button_up.connect(func(): interact_hold_changed.emit(false))

	# Hold-to-crank progress bar shown above the prompt
	_hold_bar_bg = ColorRect.new()
	_hold_bar_bg.color = Color(0, 0, 0, 0.72)
	_hold_bar_bg.size = Vector2(180, 12)
	_hold_bar_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hold_bar_bg.visible = false
	_hud_layer.add_child(_hold_bar_bg)
	_hold_bar_fill = ColorRect.new()
	_hold_bar_fill.color = Color("#ffb84d")
	_hold_bar_fill.position = Vector2(2, 2)
	_hold_bar_fill.size = Vector2(0, 8)
	_hold_bar_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hold_bar_bg.add_child(_hold_bar_fill)
	_hold_bar_lbl = _mk_lbl("", 10, C_AMBER2)
	_hold_bar_lbl.position = Vector2(-20, -17)
	_hold_bar_lbl.size = Vector2(220, 16)
	_hold_bar_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hold_bar_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hold_bar_bg.add_child(_hold_bar_lbl)
	_prompt_btn.visible = false
	_hud_layer.add_child(_prompt_btn)

	# Bottom 10-Carriage Bar (REAR -> LOCO)
	var car_bar_wrap := CenterContainer.new()
	car_bar_wrap.anchor_left = 0.0
	car_bar_wrap.anchor_right = 1.0
	car_bar_wrap.anchor_top = 1.0
	car_bar_wrap.anchor_bottom = 1.0
	car_bar_wrap.offset_top = -44.0
	car_bar_wrap.offset_bottom = -6.0
	car_bar_wrap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud_layer.add_child(car_bar_wrap)

	var cbh := HBoxContainer.new()
	cbh.add_theme_constant_override("separation", 3)
	car_bar_wrap.add_child(cbh)
	cbh.add_child(_mk_lbl("REAR", 9, C_MUTED))

	for i in range(GameData.CAR_COUNT):
		var cid_idx: int = i
		var cb := _mk_btn(_gs.carriages[i]["short"], Color(1, 1, 1, 0.14), Color(0, 0, 0, 0.62), 9)
		cb.custom_minimum_size = Vector2(54, 30)
		cb.pressed.connect(func(): carriage_clicked.emit(cid_idx))
		var bar := ColorRect.new()
		bar.anchor_left = 0.08
		bar.anchor_right = 0.92
		bar.anchor_top = 0.84
		bar.anchor_bottom = 0.94
		bar.color = C_GREEN
		bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		cb.add_child(bar)
		var tbar := ColorRect.new()
		tbar.anchor_left = 0.08
		tbar.anchor_right = 0.92
		tbar.anchor_top = 0.06
		tbar.anchor_bottom = 0.14
		tbar.color = Color("#f2c14e")
		tbar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		cb.add_child(tbar)
		_car_bar_thermal.append(tbar)
		var hz := _mk_lbl("[!]", 11, Color("#ff5a2a"))
		hz.position = Vector2(38, -9)
		hz.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hz.visible = false
		cb.add_child(hz)
		_car_bar_hazard.append(hz)
		cbh.add_child(cb)
		_car_bar_btns.append(cb)
		_car_bar_bars.append(bar)

	cbh.add_child(_mk_lbl("LOCO", 9, C_MUTED))


func _build_drawer() -> void:
	_drawer_panel = PanelContainer.new()
	_drawer_panel.anchor_left = 1.0
	_drawer_panel.anchor_right = 1.0
	_drawer_panel.anchor_top = 0.0
	_drawer_panel.anchor_bottom = 1.0
	_drawer_panel.offset_left = -360.0
	_drawer_panel.offset_right = 0.0
	_drawer_panel.add_theme_stylebox_override("panel", _style(Color(0.05, 0.07, 0.09, 0.94), C_LINE, 1, 0, 10, 10))
	_drawer_panel.visible = false
	_hud_layer.add_child(_drawer_panel)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 6)
	_drawer_panel.add_child(vb)

	var hdr := HBoxContainer.new()
	var title := _mk_lbl("COMMAND DRAWER", 14, C_AMBER)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hdr.add_child(title)
	var close_b := _mk_btn("CLOSE", C_LINE, Color(0, 0, 0, 0.5), 10)
	close_b.pressed.connect(func(): _drawer_open = false; _drawer_panel.visible = false)
	hdr.add_child(close_b)
	vb.add_child(hdr)

	var tabs := HBoxContainer.new()
	tabs.add_theme_constant_override("separation", 3)
	for pair in [["car", "Car"], ["passengers", "Crew"], ["story", "Story"], ["decrees", "Decrees"], ["factions", "Factions"]]:
		var tid: String = pair[0]
		var tb := _mk_btn(pair[1], C_LINE, Color(0, 0, 0, 0.35), 10)
		tb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tb.pressed.connect(func(): _drawer_tab = tid; _dirty_drawer = true; _rebuild_drawer_content())
		tabs.add_child(tb)
		_tab_btns[tid] = tb
	vb.add_child(tabs)

	var sc := ScrollContainer.new()
	sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	vb.add_child(sc)
	_drawer_body = VBoxContainer.new()
	_drawer_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_drawer_body.add_theme_constant_override("separation", 7)
	sc.add_child(_drawer_body)


func toggle_drawer(tab_id: String = "") -> void:
	if tab_id != "" and _drawer_open and _drawer_tab == tab_id:
		_drawer_open = false
	elif tab_id != "":
		_drawer_open = true
		_drawer_tab = tab_id
	else:
		_drawer_open = not _drawer_open
	_drawer_panel.visible = _drawer_open
	_sound.play("drawer")
	if _drawer_open:
		_dirty_drawer = true
		_rebuild_drawer_content()


func _rebuild_drawer_content() -> void:
	if not _drawer_open or not _dirty_drawer:
		return
	_dirty_drawer = false
	for ch in _drawer_body.get_children():
		ch.queue_free()
	for tid in _tab_btns.keys():
		var b: Button = _tab_btns[tid]
		var act: bool = (tid == _drawer_tab)
		b.add_theme_stylebox_override("normal", _style(Color("#241b0e") if act else Color(0, 0, 0, 0.35), C_AMBER if act else C_LINE, 1, 5, 6, 4))

	match _drawer_tab:
		"car": _populate_car_tab()
		"passengers": _populate_passengers_tab()
		"story": _populate_story_tab()
		"decrees": _populate_decrees_tab()
		"factions": _populate_factions_tab()


func _populate_car_tab() -> void:
	var ci: int = _gs.get_player_car_idx()
	var c: Dictionary = _gs.carriages[ci]
	var cs: Dictionary = _gs.get_crew_stats(c["id"])
	_drawer_body.add_child(_mk_lbl(String(c["name"]), 18, C_PAPER))
	_drawer_body.add_child(_mk_lbl("%d pop · cond %d%% · %d crew · power %d/3" % [int(c["pop"]), int(round(c["condition"])), int(cs["assigned"]), int(c["power"])], 11, C_MUTED))
	var ctemp: float = _gs.get_carriage_temp(ci)
	var ctier: Dictionary = _gs.get_thermal_tier(ctemp)
	_drawer_body.add_child(_mk_lbl("Temperature: %s" % _gs.format_temp(ctemp), 12, Color(String(ctier["color"]))))
	var d := _mk_lbl(String(c["desc"]), 11, Color("#c8cfd4"))
	d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_drawer_body.add_child(d)

	# Bulkhead controls for the gangways at either end of this carriage
	_drawer_body.add_child(_mk_lbl("BULKHEAD DOORS", 10, C_MUTED))
	for bj in [ci - 1, ci]:
		if bj < 0 or bj >= _gs.sealed_bulkheads.size():
			continue
		var sealed_b: bool = _gs.is_bulkhead_sealed(bj)
		var j_idx: int = bj
		var badge := PanelContainer.new()
		badge.add_theme_stylebox_override("panel", _style(Color(0.18, 0.05, 0.04, 0.6) if sealed_b else Color(0, 0, 0, 0.4), C_RED if sealed_b else C_LINE, 1, 6, 8, 4))
		var bl := _mk_lbl("%s ↔ %s · %s" % [_gs.carriages[bj]["short"], _gs.carriages[bj + 1]["short"], "Bulkhead: SEALED — walk to gangway to open" if sealed_b else "Bulkhead: OPEN — walk to gangway crank to seal"], 10, Color("#ff9a86") if sealed_b else C_PAPER)
		bl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		badge.add_child(bl)
		_drawer_body.add_child(badge)

	# Reactor overdrive controls
	var od_badge := PanelContainer.new()
	od_badge.add_theme_stylebox_override("panel", _style(Color(0.22, 0.05, 0.04, 0.7) if _gs.overdrive_on else Color(0, 0, 0, 0.45), C_RED if _gs.overdrive_on else C_AMBER, 1, 6, 8, 4))
	od_badge.add_child(_mk_lbl("OVERDRIVE: %s%s · lever in 10 · LOCO" % ["ON" if _gs.overdrive_on else "OFF", (" · SCRAM %ds" % int(ceil(_gs.scram_cd))) if _gs.scram_cd > 0.0 else ""], 10, C_PAPER))
	_drawer_body.add_child(od_badge)
	_drawer_body.add_child(_mk_lbl("Core stress %d%%%s · Grid %d/%d" % [int(round(_gs.core_stress)), " (sandbox cap 85%)" if _gs.sandbox else "", _gs.total_power(), _gs.grid_capacity()], 10, C_RED if _gs.core_stress >= 80.0 else C_MUTED))
	if c["id"] == "loco":
		_drawer_body.add_child(_mk_lbl("Steam vent wheel: hold [E] at the brass wheel in LOCO%s" % ((" · recharging %ds" % int(ceil(_gs.vent_cd))) if _gs.vent_cd > 0.0 else ""), 10, C_MUTED))

	var a: Dictionary = c["action"]
	var ab := _mk_btn("ACTION: %s" % a["label"], C_AMBER, Color("#1f160a"), 11)
	ab.pressed.connect(func(): _gs.run_carriage_action(ci))
	_drawer_body.add_child(ab)

	var rb := _mk_btn("REPAIR (+20% · 8 parts)", C_LINE, Color(0, 0, 0, 0.45), 11)
	rb.pressed.connect(func(): _gs.repair_carriage(ci))
	_drawer_body.add_child(rb)

	var p_row := HBoxContainer.new()
	p_row.add_child(_mk_lbl("Grid Power (%d/%d total):" % [_gs.total_power(), _gs.grid_capacity()], 11, C_AMBER if _gs.is_brownout() else C_PAPER))
	var pm := _mk_btn("−", C_LINE, Color(0, 0, 0, 0.5), 11)
	pm.pressed.connect(func(): _gs.set_power(ci, -1))
	var pp := _mk_btn("+", C_LINE, Color(0, 0, 0, 0.5), 11)
	pp.pressed.connect(func(): _gs.set_power(ci, 1))
	p_row.add_child(pm)
	p_row.add_child(pp)
	_drawer_body.add_child(p_row)

	_drawer_body.add_child(_mk_lbl("UPGRADES", 10, C_MUTED))
	for ui in range(c["upgrades"].size()):
		var u: Dictionary = c["upgrades"][ui]
		var ub := _mk_btn("%s (%s)" % [u["name"], "BUILT" if bool(u["bought"]) else ("%d parts" % int(u["cost"]))], C_GREEN if bool(u["bought"]) else C_LINE, Color(0, 0, 0, 0.4), 10)
		ub.disabled = bool(u["bought"])
		var idx_u: int = ui
		ub.pressed.connect(func(): _gs.buy_upgrade(ci, idx_u))
		_drawer_body.add_child(ub)

	_drawer_body.add_child(_mk_lbl("PEOPLE HERE", 10, C_MUTED))
	for n in _gs.npcs:
		if n["car"] == c["id"]:
			var nid: String = String(n["id"])
			var nb := _mk_btn("%s · %s (%s deck)" % [n["name"], n["role"], "upper" if int(n["floor"]) == 1 else "lower"], C_LINE, Color(0, 0, 0, 0.35), 10)
			nb.pressed.connect(func(): open_dialogue(nid))
			_drawer_body.add_child(nb)

	var car_logs: Array = GameData.get_car_engineering_logs(String(c["id"]))
	if not car_logs.is_empty():
		_drawer_body.add_child(_mk_lbl("ENGINEERING LOGS", 10, C_AMBER))
		for entry in car_logs:
			var lid: String = String(entry["id"])
			var read_it: bool = bool(_gs.unlocked_logs.get(lid, false))
			var lb := _mk_btn("%s %s (%s deck)" % ["[LOG]" if read_it else "[NEW]", entry["short_title"], "upper" if int(entry["floor"]) == 1 else "lower"], C_EMERALD if read_it else C_AMBER, Color(0, 0, 0, 0.42), 10)
			lb.pressed.connect(func(): open_engineering_log(lid))
			_drawer_body.add_child(lb)


func _populate_passengers_tab() -> void:
	var search := LineEdit.new()
	search.placeholder_text = "Filter crew by name, role, car..."
	search.text = _passenger_filter
	search.text_changed.connect(func(nt: String): _passenger_filter = nt; _dirty_drawer = true; _rebuild_drawer_content())
	_drawer_body.add_child(search)

	var rst := _mk_btn("Restore Default Posts", C_LINE, Color(0, 0, 0, 0.45), 10)
	rst.pressed.connect(func(): _gs.reset_all_roles())
	_drawer_body.add_child(rst)

	var q: String = _passenger_filter.strip_edges().to_lower()
	for n in _gs.npcs:
		var hay: String = ("%s %s %s" % [n["name"], n["role"], n["car"]]).to_lower()
		if q != "" and not (q in hay):
			continue
		var nid: String = String(n["id"])
		var ci: int = _gs.find_car_idx(n["car"])
		var hb := HBoxContainer.new()
		var go := _mk_btn("%s\n%s · %s" % [n["name"], n["role"], _gs.carriages[ci]["short"]], C_LINE, Color(0, 0, 0, 0.38), 10)
		go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		go.alignment = HORIZONTAL_ALIGNMENT_LEFT
		go.pressed.connect(func():
			carriage_clicked.emit(ci)
			_gs.floor_idx = int(n["floor"])
			open_dialogue(nid)
		)
		hb.add_child(go)
		_drawer_body.add_child(hb)


func _populate_story_tab() -> void:
	var ci: int = mini(_gs.chapter_idx, GameData.CHAPTERS.size() - 1)
	var ch: Dictionary = GameData.CHAPTERS[ci]
	_drawer_body.add_child(_mk_lbl(String(ch["title"]), 16, C_AMBER))
	_drawer_body.add_child(_mk_lbl("Distance goal: %.1f / %.0f km" % [_gs.distance, float(ch["cap"])], 11, C_MUTED))
	for o in ch["objectives"]:
		var done: bool = _gs.check_objective(String(o["id"]))
		var lbl := _mk_lbl("%s %s" % ["[X]" if done else "[ ]", o["label"]], 11, C_GREEN if done else C_PAPER)
		lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_drawer_body.add_child(lbl)

	var unlocked_cnt: int = 0
	for entry in GameData.ENGINEERING_LOGS:
		if bool(_gs.unlocked_logs.get(String(entry["id"]), false)):
			unlocked_cnt += 1
	_drawer_body.add_child(_mk_lbl("ENGINEERING LOGS (%d/%d)" % [unlocked_cnt, GameData.ENGINEERING_LOGS.size()], 11, C_AMBER))
	for entry in GameData.ENGINEERING_LOGS:
		var lid: String = String(entry["id"])
		var is_open: bool = bool(_gs.unlocked_logs.get(lid, false))
		if is_open:
			var lb := _mk_btn("[READ] %s — %s" % [entry["code"], entry["short_title"]], C_EMERALD, Color(0.06, 0.14, 0.12, 0.65), 10)
			lb.alignment = HORIZONTAL_ALIGNMENT_LEFT
			lb.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			lb.pressed.connect(func(): open_engineering_log(lid))
			_drawer_body.add_child(lb)
		else:
			var car_label: String = String(entry["car"]).to_upper()
			var hint := _mk_lbl("[LOCKED] %s — Speak with %s or inspect %s terminal." % [entry["code"], entry["author"], car_label], 10, C_MUTED)
			hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			_drawer_body.add_child(hint)


func _populate_decrees_tab() -> void:
	if _gs.policy_cd > 0.0:
		_drawer_body.add_child(_mk_lbl("Decree cooldown: %ds" % int(ceil(_gs.policy_cd)), 11, C_AMBER))
	for p in GameData.POLICIES:
		var pk: String = String(p["key"])
		_drawer_body.add_child(_mk_lbl(String(p["name"]).to_upper(), 11, C_AMBER))
		for o in p["options"]:
			var oid: String = String(o["id"])
			var active: bool = (_gs.policies[pk] == oid)
			var ob := _mk_btn("%s — %s" % [o["label"], o["desc"]], C_AMBER if active else C_LINE, Color("#241b0e") if active else Color(0, 0, 0, 0.38), 10)
			ob.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			ob.disabled = (active or _gs.policy_cd > 0.0)
			ob.pressed.connect(func(): _gs.set_policy(pk, oid))
			_drawer_body.add_child(ob)


func _populate_factions_tab() -> void:
	for f in GameData.FACTIONS:
		var fk: String = String(f["key"])
		var val: float = float(_gs.factions[fk])
		var status: String = " · HOSTILE" if val < 30.0 else (" · LOYAL" if val >= 65.0 else "")
		_drawer_body.add_child(_mk_lbl("%s — %d%s" % [f["name"], int(round(val)), status], 12, C_RED if val < 30.0 else Color(String(f["color"]))))
		var pb := ProgressBar.new()
		pb.min_value = 0.0
		pb.max_value = 100.0
		pb.value = val
		pb.show_percentage = false
		pb.custom_minimum_size = Vector2(0, 8)
		_drawer_body.add_child(pb)
		var note := _mk_lbl("%s — %s" % [f["leader"], f["note"]], 10, C_MUTED)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_drawer_body.add_child(note)


func _build_event_card() -> void:
	_event_card = PanelContainer.new()
	_event_card.anchor_left = 1.0
	_event_card.anchor_right = 1.0
	_event_card.offset_left = -310.0
	_event_card.offset_right = -12.0
	_event_card.offset_top = 86.0
	_event_card.add_theme_stylebox_override("panel", _style(Color(0.05, 0.07, 0.09, 0.88), C_AMBER, 1, 7, 10, 8))
	_event_card.visible = false
	_hud_layer.add_child(_event_card)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 5)
	_event_card.add_child(vb)

	_event_bar = ColorRect.new()
	_event_bar.custom_minimum_size = Vector2(0, 3)
	_event_bar.color = C_AMBER
	vb.add_child(_event_bar)

	var hdr := HBoxContainer.new()
	var tvb := VBoxContainer.new()
	tvb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_event_kicker = _mk_lbl("", 9, C_AMBER)
	_event_title = _mk_lbl("", 13, C_PAPER)
	tvb.add_child(_event_kicker)
	tvb.add_child(_event_title)
	hdr.add_child(tvb)
	_event_timer_lbl = _mk_lbl("20s", 10, C_AMBER)
	hdr.add_child(_event_timer_lbl)
	var min_b := _mk_btn("-", C_LINE, Color(0, 0, 0, 0.4), 10)
	min_b.pressed.connect(func():
		_event_min = not _event_min
		_event_body.visible = not _event_min
		_event_choices_box.visible = not _event_min
		min_b.text = "+" if _event_min else "-"
	)
	hdr.add_child(min_b)
	vb.add_child(hdr)

	_event_body = _mk_lbl("", 11, Color("#d8dde0"))
	_event_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vb.add_child(_event_body)

	_event_choices_box = VBoxContainer.new()
	_event_choices_box.add_theme_constant_override("separation", 4)
	vb.add_child(_event_choices_box)


func _render_event_card(ev: Dictionary) -> void:
	_event_min = false
	_event_body.visible = true
	_event_choices_box.visible = true
	_event_kicker.text = String(ev.get("kicker", "EVENT")).to_upper()
	_event_title.text = String(ev.get("title", "Decision"))
	_event_body.text = String(ev.get("body", ""))
	for ch in _event_choices_box.get_children():
		ch.queue_free()
	var choices: Array = ev.get("choices", [])
	for i in range(choices.size()):
		var c: Dictionary = choices[i]
		var locked: bool = c.has("locked_flag") and not bool(_gs.flags.get(String(c["locked_flag"]), false))
		var cb := _mk_btn("[%d] %s" % [i + 1, c["label"]], C_LINE, Color(0, 0, 0, 0.55), 10)
		cb.alignment = HORIZONTAL_ALIGNMENT_LEFT
		cb.disabled = locked
		cb.tooltip_text = String(c.get("lock_note", c.get("detail", ""))) if locked else String(c.get("detail", ""))
		var idx_c: int = i
		cb.pressed.connect(func(): _gs.apply_event_choice(idx_c))
		_event_choices_box.add_child(cb)
	_event_card.visible = true


func _build_dialogue_modal() -> void:
	_dlg_overlay = ColorRect.new()
	_dlg_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_dlg_overlay.color = Color(0, 0, 0, 0.62)
	_dlg_overlay.visible = false
	_hud_layer.add_child(_dlg_overlay)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_dlg_overlay.add_child(center)

	var card := PanelContainer.new()
	card.custom_minimum_size = Vector2(520, 0)
	card.add_theme_stylebox_override("panel", _style(Color("#10161d"), C_AMBER, 1, 8, 18, 16))
	center.add_child(card)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 10)
	card.add_child(vb)

	_dlg_name = _mk_lbl("", 22, C_PAPER)
	_dlg_role = _mk_lbl("", 11, C_MUTED)
	_dlg_text = _mk_lbl("", 13, Color("#e2ddd0"))
	_dlg_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vb.add_child(_dlg_name)
	vb.add_child(_dlg_role)
	vb.add_child(_dlg_text)

	_dlg_listen_btn = _mk_btn("Listen properly", C_LINE, Color(0, 0, 0, 0.45), 12)
	_dlg_listen_btn.pressed.connect(_on_dlg_listen)
	vb.add_child(_dlg_listen_btn)

	_dlg_tech_btn = _mk_btn("Ask about ship systems", C_AMBER, Color(0.14, 0.10, 0.04, 0.72), 12)
	_dlg_tech_btn.pressed.connect(_on_dlg_tech)
	_dlg_tech_btn.visible = false
	vb.add_child(_dlg_tech_btn)

	_dlg_open_log_btn = _mk_btn("OPEN ENGINEERING LOG", C_EMERALD, Color(0.06, 0.18, 0.14, 0.75), 11)
	_dlg_open_log_btn.pressed.connect(_on_dlg_open_log)
	_dlg_open_log_btn.visible = false
	vb.add_child(_dlg_open_log_btn)

	_dlg_triage_btn = _mk_btn("Cycle triage policy", C_EMERALD, Color(0.04, 0.16, 0.12, 0.72), 12)
	_dlg_triage_btn.pressed.connect(func():
		_gs.cycle_triage_policy()
		_dlg_triage_btn.text = "Triage: %s (Cycle)" % _gs.triage_label()
	)
	_dlg_triage_btn.visible = false
	vb.add_child(_dlg_triage_btn)

	_dlg_help_btn = _mk_btn("Help", C_LINE, Color(0, 0, 0, 0.45), 12)
	_dlg_help_btn.pressed.connect(_on_dlg_help)
	vb.add_child(_dlg_help_btn)

	var rrow := HBoxContainer.new()
	rrow.add_child(_mk_lbl("RE-ASSIGN ROLE:", 10, C_MUTED))
	_dlg_role_opt = OptionButton.new()
	_dlg_role_opt.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_dlg_role_opt.item_selected.connect(func(sel_i: int):
		if _gs.dialogue_npc_id != "":
			var key: String = String(_dlg_role_opt.get_item_metadata(sel_i))
			_gs.reassign_npc_role(_gs.dialogue_npc_id, key)
	)
	rrow.add_child(_dlg_role_opt)
	vb.add_child(rrow)

	var close_b := _mk_btn("BACK TO THE TRAIN", C_AMBER, C_AMBER, 14)
	close_b.add_theme_color_override("font_color", C_INK)
	close_b.add_theme_stylebox_override("normal", _style(C_AMBER, C_AMBER, 1, 6, 10, 8))
	close_b.pressed.connect(func(): _gs.dialogue_npc_id = ""; _dlg_overlay.visible = false)
	vb.add_child(close_b)


func open_dialogue(npc_id: String) -> void:
	var n: Dictionary = {}
	for cand in _gs.npcs:
		if cand["id"] == npc_id:
			n = cand
			break
	if n.is_empty():
		return
	_gs.dialogue_npc_id = npc_id
	_gs.active_log_id = ""
	_gs.active_inspection = {}
	if _log_overlay != null:
		_log_overlay.visible = false
	if _inspection_overlay != null:
		_inspection_overlay.visible = false
	_gs.flags["talk_%s" % npc_id] = true
	_gs.counters["talks"] = int(_gs.counters["talks"]) + 1
	_gs.sfx_requested.emit("talk")
	_dlg_name.text = "%s%s" % ["[*] " if bool(n["leader"]) else "", n["name"]]
	_dlg_role.text = "%s · %s (%d)" % [n["role"], GameData.faction_name(n["faction"]), int(round(_gs.factions[n["faction"]]))]
	_dlg_text.text = "\"%s\"" % n["voice"]
	_dlg_listen_btn.disabled = (int(n["listened_ch"]) == _gs.chapter_idx)
	_dlg_help_btn.text = String(n["help_label"])
	if _dlg_triage_btn != null:
		_dlg_triage_btn.visible = npc_id == "amara"
		_dlg_triage_btn.text = "Triage: %s (Cycle)" % _gs.triage_label()
	_dlg_help_btn.disabled = (int(n["helped_ch"]) == _gs.chapter_idx or not _gs.can_afford(n["help_cost"]))

	var has_tech: bool = n.has("tech_log_id") and n.has("tech_btn")
	_dlg_tech_btn.visible = has_tech
	if has_tech:
		_dlg_tech_btn.text = String(n["tech_btn"])
		var already_unlocked: bool = bool(_gs.unlocked_logs.get(String(n["tech_log_id"]), false))
		_dlg_open_log_btn.visible = already_unlocked
	else:
		_dlg_open_log_btn.visible = false

	_dlg_role_opt.clear()
	_dlg_role_opt.add_item("Default Post")
	_dlg_role_opt.set_item_metadata(0, "__default__")
	var sel_idx: int = 0
	for ri in range(GameData.ROLE_CATALOG.size()):
		var r: Dictionary = GameData.ROLE_CATALOG[ri]
		_dlg_role_opt.add_item("%s (%s)" % [r["title"], String(r["car"]).to_upper()])
		_dlg_role_opt.set_item_metadata(ri + 1, r["id"])
		if String(n["role_id"]) == String(r["id"]):
			sel_idx = ri + 1
	_dlg_role_opt.select(sel_idx)
	_dlg_overlay.visible = true


func _on_dlg_listen() -> void:
	for n in _gs.npcs:
		if n["id"] == _gs.dialogue_npc_id:
			n["listened_ch"] = _gs.chapter_idx
			_gs.factions[n["faction"]] = clampf(float(_gs.factions[n["faction"]]) + 3.0, 0.0, 100.0)
			_gs.res["morale"] = clampf(float(_gs.res["morale"]) + 1.0, 0.0, 100.0)
			_dlg_text.text = "\"%s\"" % n["lore"]
			_dlg_listen_btn.disabled = true
			_gs.sfx_requested.emit("confirm")
			break


func _on_dlg_tech() -> void:
	for n in _gs.npcs:
		if n["id"] == _gs.dialogue_npc_id and n.has("tech_log_id"):
			_dlg_text.text = "\"%s\"" % String(n["tech_reply"])
			_gs.unlock_engineering_log(String(n["tech_log_id"]))
			_dlg_open_log_btn.visible = true
			_gs.sfx_requested.emit("confirm")
			break


func _on_dlg_open_log() -> void:
	for n in _gs.npcs:
		if n["id"] == _gs.dialogue_npc_id and n.has("tech_log_id"):
			open_engineering_log(String(n["tech_log_id"]))
			break


func _build_log_modal() -> void:
	_log_overlay = ColorRect.new()
	_log_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_log_overlay.color = Color(0, 0, 0, 0.68)
	_log_overlay.visible = false
	_hud_layer.add_child(_log_overlay)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_log_overlay.add_child(center)

	var card := PanelContainer.new()
	card.custom_minimum_size = Vector2(560, 0)
	card.add_theme_stylebox_override("panel", _style(Color("#0c1319"), C_AMBER, 1, 8, 20, 18))
	center.add_child(card)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 10)
	card.add_child(vb)

	_log_kicker = _mk_lbl("", 10, C_AMBER)
	_log_title = _mk_lbl("", 21, C_PAPER)
	_log_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_log_author = _mk_lbl("", 11, C_MUTED)
	_log_body = _mk_lbl("", 13, Color("#e2ddd0"))
	_log_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART

	var impact_box := PanelContainer.new()
	impact_box.add_theme_stylebox_override("panel", _style(Color(0.16, 0.11, 0.04, 0.55), C_AMBER, 1, 5, 10, 6))
	_log_impact = _mk_lbl("", 11, Color("#ffd9a0"))
	_log_impact.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	impact_box.add_child(_log_impact)

	var tel_box := PanelContainer.new()
	tel_box.add_theme_stylebox_override("panel", _style(Color(0.05, 0.12, 0.12, 0.78), C_EMERALD, 1, 5, 10, 6))
	_log_telemetry = _mk_lbl("", 10, C_EMERALD)
	_log_telemetry.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tel_box.add_child(_log_telemetry)

	var close_b := _mk_btn("BACK TO THE TRAIN", C_AMBER, C_AMBER, 14)
	close_b.add_theme_color_override("font_color", C_INK)
	close_b.add_theme_stylebox_override("normal", _style(C_AMBER, C_AMBER, 1, 6, 10, 8))
	close_b.pressed.connect(func(): close_modals())

	vb.add_child(_log_kicker)
	vb.add_child(_log_title)
	vb.add_child(_log_author)
	vb.add_child(_log_body)
	vb.add_child(impact_box)
	vb.add_child(tel_box)
	vb.add_child(close_b)


func open_engineering_log(log_id: String) -> void:
	var entry: Dictionary = GameData.get_engineering_log(log_id)
	if entry.is_empty():
		return
	_gs.unlock_engineering_log(log_id)
	_gs.dialogue_npc_id = ""
	_gs.active_log_id = log_id
	_gs.active_inspection = {}
	_dlg_overlay.visible = false
	if _inspection_overlay != null:
		_inspection_overlay.visible = false
	_log_kicker.text = "%s · %s" % [entry["code"], String(entry["car"]).to_upper()]
	_log_title.text = String(entry["title"])
	_log_author.text = "Recorded by %s · %s" % [entry["author"], entry["role"]]
	_log_body.text = String(entry["entry"])
	_log_impact.text = String(entry["impact"])
	_log_telemetry.text = _gs.get_log_live_telemetry(log_id)
	_log_overlay.visible = true
	_gs.sfx_requested.emit("confirm")


func _build_inspection_modal() -> void:
	_inspection_overlay = ColorRect.new()
	_inspection_overlay.name = "InspectionOverlay"
	_inspection_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_inspection_overlay.color = Color(0.02, 0.04, 0.06, 0.66)
	_inspection_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	_inspection_overlay.visible = false
	_inspection_overlay.gui_input.connect(func(ev: InputEvent):
		if ev is InputEventMouseButton and (ev as InputEventMouseButton).pressed and (ev as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
			close_modals()
	)
	_hud_layer.add_child(_inspection_overlay)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_inspection_overlay.add_child(center)

	var card := PanelContainer.new()
	card.name = "InspectionCard"
	card.custom_minimum_size = Vector2(560, 0)
	card.mouse_filter = Control.MOUSE_FILTER_STOP
	card.add_theme_stylebox_override("panel", _style(Color("#0c131a"), C_AMBER, 2, 8, 22, 18))
	card.gui_input.connect(func(ev: InputEvent):
		if ev is InputEventMouseButton and (ev as InputEventMouseButton).pressed and (ev as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
			close_modals()
	)
	center.add_child(card)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 10)
	card.add_child(vb)

	var top_rule := ColorRect.new()
	top_rule.custom_minimum_size = Vector2(0, 3)
	top_rule.color = C_AMBER
	top_rule.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(top_rule)

	var hdr := HBoxContainer.new()
	_insp_kicker = _mk_lbl("SHIPBOARD INSPECTION", 10, C_AMBER)
	_insp_kicker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hdr.add_child(_insp_kicker)
	var tag_lbl := _mk_lbl("MERIDIAN ARCHIVE", 9, C_MUTED)
	hdr.add_child(tag_lbl)
	vb.add_child(hdr)

	_insp_title = _mk_lbl("", 22, C_PAPER)
	_insp_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vb.add_child(_insp_title)

	var sep := ColorRect.new()
	sep.custom_minimum_size = Vector2(0, 1)
	sep.color = C_LINE
	sep.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(sep)

	_insp_body = _mk_lbl("", 13, Color("#e4dfd2"))
	_insp_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vb.add_child(_insp_body)

	var tel_box := PanelContainer.new()
	tel_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tel_box.add_theme_stylebox_override("panel", _style(Color(0.04, 0.11, 0.12, 0.84), C_EMERALD, 1, 5, 10, 6))
	_insp_telemetry = _mk_lbl("", 10, C_EMERALD)
	_insp_telemetry.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tel_box.add_child(_insp_telemetry)
	vb.add_child(tel_box)

	var close_b := _mk_btn("RETURN TO DECK · [E] / [ESC]", C_AMBER, C_AMBER, 13)
	close_b.add_theme_color_override("font_color", C_INK)
	close_b.add_theme_stylebox_override("normal", _style(C_AMBER, C_AMBER, 1, 6, 10, 8))
	close_b.add_theme_stylebox_override("hover", _style(C_AMBER2, C_AMBER2, 1, 6, 10, 8))
	close_b.pressed.connect(func(): close_modals())
	vb.add_child(close_b)


func _sync_inspection_modal() -> void:
	if _inspection_overlay == null or _gs == null:
		return
	var info: Dictionary = _gs.active_inspection
	if info.is_empty():
		_inspection_overlay.visible = false
		_insp_shown_id = ""
		return
	var pid: String = String(info.get("id", ""))
	if pid != _insp_shown_id or not _inspection_overlay.visible:
		_insp_shown_id = pid
		_insp_kicker.text = String(info.get("kicker", "SHIPBOARD INSPECTION")).to_upper()
		_insp_title.text = String(info.get("title", "Inspection"))
		_insp_body.text = String(info.get("body", ""))
		_dlg_overlay.visible = false
		if _log_overlay != null:
			_log_overlay.visible = false
	_insp_telemetry.text = _gs.get_inspection_live_telemetry(String(info.get("car", "")), int(info.get("floor", -1)))
	_inspection_overlay.visible = true


func open_inspection_card(info: Dictionary) -> void:
	_gs.dialogue_npc_id = ""
	_gs.active_log_id = ""
	_gs.active_inspection = info
	_sync_inspection_modal()


func close_modals() -> void:
	_gs.dialogue_npc_id = ""
	_gs.active_log_id = ""
	if not _gs.active_inspection.is_empty():
		_gs.close_inspection()
	if _dlg_overlay != null:
		_dlg_overlay.visible = false
	if _log_overlay != null:
		_log_overlay.visible = false
	if _inspection_overlay != null:
		_inspection_overlay.visible = false
	_insp_shown_id = ""


func _on_dlg_help() -> void:
	for n in _gs.npcs:
		if n["id"] == _gs.dialogue_npc_id:
			var cost: Dictionary = n["help_cost"]
			if not _gs.can_afford(cost):
				return
			if not _gs.sandbox:
				for k in cost.keys():
					_gs.res[k] = clampf(float(_gs.res[k]) - float(cost[k]), 0.0, 100.0)
			_gs.apply_res(n["help_gain"])
			_gs.factions[n["faction"]] = clampf(float(_gs.factions[n["faction"]]) + 4.0, 0.0, 100.0)
			n["helped_ch"] = _gs.chapter_idx
			_dlg_text.text = "\"%s\"" % n["help_text"]
			_dlg_help_btn.disabled = true
			_gs.say(String(n["help_text"]))
			_gs.sfx_requested.emit("confirm")
			break


func _build_over_modal() -> void:
	_over_overlay = ColorRect.new()
	_over_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_over_overlay.color = Color(0, 0, 0, 0.72)
	_over_overlay.visible = false
	_hud_layer.add_child(_over_overlay)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_over_overlay.add_child(center)

	var card := PanelContainer.new()
	card.custom_minimum_size = Vector2(520, 0)
	card.add_theme_stylebox_override("panel", _style(Color("#0d1218"), C_AMBER, 1, 8, 22, 20))
	center.add_child(card)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 10)
	card.add_child(vb)

	_over_kicker = _mk_lbl("THE MERIDIAN FALLS SILENT", 11, C_AMBER)
	_over_kicker.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_over_title = _mk_lbl("The Broken Meridian", 30, C_PAPER)
	_over_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_over_body = _mk_lbl("", 13, Color("#c8cfd4"))
	_over_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_over_stats = _mk_lbl("", 12, C_MUTED)
	_over_stats.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var rb := _mk_btn("COMMAND AGAIN", C_AMBER, C_AMBER, 16)
	rb.add_theme_color_override("font_color", C_INK)
	rb.add_theme_stylebox_override("normal", _style(C_AMBER, C_AMBER, 1, 6, 12, 10))
	rb.pressed.connect(func(): restart_requested.emit())
	vb.add_child(_over_kicker)
	vb.add_child(_over_title)
	vb.add_child(_over_body)
	vb.add_child(_over_stats)
	vb.add_child(rb)


func _show_flash(msg: String) -> void:
	if _flash_lbl == null:
		return
	_flash_lbl.text = msg
	_flash_panel.visible = (msg != "")
	_flash_timer = 5.0


func _show_landmark_banner(info: Dictionary) -> void:
	if _landmark_banner == null:
		return
	_landmark_kicker.text = "NOW ENTERING · %s — %s" % [String(info["name"]).to_upper(), String(info["region"]).to_upper()]
	_landmark_title.text = "%s · %s" % [info["icon"], info["landmark"]]
	_landmark_sub.text = String(info["tagline"])
	_landmark_banner.visible = true
	_landmark_timer = 6.2


func _fmt_clock(sec: float) -> String:
	var s: int = maxi(0, int(ceil(sec)))
	return "%d:%02d" % [s / 60, s % 60]


func update_ui(dt: float, t: float, near_npc: Dictionary, near_log: Dictionary, prompt_screen_pos: Vector2, prompt_visible: bool, near_rear_door: bool = false, prompt_kind: String = "", prompt_override: String = "") -> void:
	if _flash_timer > 0.0:
		_flash_timer -= dt
		if _flash_timer <= 0.0:
			_flash_panel.visible = false
	if _landmark_timer > 0.0:
		_landmark_timer -= dt
		if _landmark_timer <= 0.0:
			_landmark_banner.visible = false

	# Smooth pulsing red vignette during severe turbulence
	var sev: bool = (_gs.started and _gs.over_reason == "" and _gs.turb_severity == "severe" and not _gs.sandbox)
	_turb_vignette.visible = sev
	if sev:
		_turb_vignette.color.a = 0.08 + 0.14 * (0.5 + 0.5 * sin(t * 5.8))

	# Dynamic crystalline frost-rime intensity based on storm severity & STOP state
	if _frost_vignette != null and _frost_vignette.material is ShaderMaterial:
		var frost_want: float = 0.22
		if _gs.started:
			match _gs.weather_id:
				"whiteout": frost_want = 0.68
				"icestorm": frost_want = 0.58
				"coldsnap": frost_want = 0.62
				"aurora_storm": frost_want = 0.44
				"clear": frost_want = 0.14
				_: frost_want = 0.34
			if _gs.throttle == 0.0:
				frost_want = minf(0.88, frost_want + 0.28)
			if _gs.player_x < -0.20:
				frost_want = minf(0.88, frost_want + 0.20)
		if _gs.started and _gs.player_x >= -0.2 and _player.camera_mode != "fulltrain":
			var ctemp_f: float = _gs.get_carriage_temp(_gs.get_player_car_idx())
			if ctemp_f < 5.0:
				var cold_f: float = clampf((5.0 - ctemp_f) / 10.0, 0.0, 1.0)
				if ctemp_f < -5.0:
					cold_f = minf(1.0, cold_f + clampf((-5.0 - ctemp_f) / 15.0, 0.0, 1.0) * 0.35)
				frost_want = maxf(frost_want, 0.30 + 0.66 * cold_f)
		_frost_cur = lerpf(_frost_cur, frost_want, minf(1.0, dt * 1.6))
		(_frost_vignette.material as ShaderMaterial).set_shader_parameter("u_frost", _frost_cur)

	# Slipstream speed-lines: fade in above ~750 km/h, full at FAST; zero at STOP
	if _speed_lines_mat != null:
		var kmh_now: float = _gs.pace * 3600.0 if _gs.started else 0.0
		var fast_gate: float = smoothstep(1.15, 1.55, _gs.throttle_cur)
		var want_sl: float = fast_gate * smoothstep(0.45, 0.85, GameState.speed_feel(_gs.visual_speed_mps)) * 0.42
		speed_lines_alpha = lerpf(speed_lines_alpha, want_sl, minf(1.0, dt * 2.5))
		if _gs.started and _gs.throttle_cur < 0.02:
			speed_lines_alpha = lerpf(speed_lines_alpha, 0.0, minf(1.0, dt * 4.0))
		_speed_lines_mat.set_shader_parameter("u_alpha", speed_lines_alpha)
		_speed_lines_mat.set_shader_parameter("u_time", t)

	# Event countdown bar
	if _event_card.visible and not _gs.active_event.is_empty():
		_event_timer_lbl.text = "%ds" % int(ceil(_gs.event_left))
		_event_bar.size.x = maxf(0.0, 290.0 * clampf(_gs.event_left / 20.0, 0.0, 1.0))

	_sync_inspection_modal()

	# Floating prompt button
	if prompt_visible and _gs.started and _gs.over_reason == "" and _gs.dialogue_npc_id == "" and _gs.active_log_id == "" and _gs.active_inspection.is_empty() and _player.camera_mode != "fulltrain":
		_prompt_btn.visible = true
		if prompt_override != "":
			_prompt_btn.text = prompt_override
		elif prompt_kind == "bulkhead_seal":
			_prompt_btn.text = "Hold [E] Crank Bulkhead Shut"
		elif prompt_kind == "bulkhead_open":
			_prompt_btn.text = "Hold [E] Crank Bulkhead Open"
		elif prompt_kind == "radiator":
			_prompt_btn.text = "Hold [E] Purge Radiator (+8°C)"
		elif prompt_kind == "hazard":
			_prompt_btn.text = "[E] Repair Hazard"
		elif prompt_kind == "overdrive_on":
			_prompt_btn.text = "[E] Engage Reactor Overdrive"
		elif prompt_kind == "overdrive_off":
			_prompt_btn.text = "[E] Disengage Reactor Overdrive"
		elif prompt_kind == "vent":
			_prompt_btn.text = "Hold [E] Spin Steam Vent (-25% stress)"
		elif prompt_kind == "med_herb":
			if _gs.carrying_crate != "":
				_prompt_btn.text = "[E] Already Carrying %s" % _gs.get_carrying_display_label()
			elif _gs.herb_crate_ready:
				_prompt_btn.text = "[E] Pick Up Herb Crate"
			elif int(_gs.get_car("agri")["power"]) <= 0:
				_prompt_btn.text = "Herbs regrowing... (AGRI unpowered)"
			else:
				_prompt_btn.text = "Herbs regrowing... %ds" % int(ceil(_gs.herb_crate_cd))
		elif prompt_kind == "med_locker":
			if _gs.carrying_crate == "herb_crate":
				_prompt_btn.text = "[E] Deliver Herb Crate (+12 MED, Treat Ward)"
			else:
				_prompt_btn.text = "[E] Supply Locker · Bring a Herb Crate from 07 · AGRI"
		elif prompt_kind == "med_triage":
			_prompt_btn.text = "[E] Triage: %s (Cycle)" % _gs.triage_label()
		elif near_rear_door:
			_prompt_btn.text = "[E] Close Rear Door" if _gs.is_rear_door_open(_gs.floor_idx) else "[E] Open Rear Door"
		elif not near_npc.is_empty():
			_prompt_btn.text = "[E] Talk · %s" % String(near_npc["name"]).split(" ")[0]
		elif not near_log.is_empty():
			_prompt_btn.text = "[E] Log · %s" % String(near_log["short_title"])
		else:
			_prompt_btn.text = "[E] %s" % _gs.carriages[_gs.get_player_car_idx()]["action"]["label"]
		var btn_w: float = maxf(130.0, _prompt_btn.get_combined_minimum_size().x)
		_prompt_btn.position = Vector2(clampf(prompt_screen_pos.x - btn_w * 0.5, 40.0, maxf(40.0, 1240.0 - btn_w)), clampf(prompt_screen_pos.y - 36.0, 72.0, 620.0))
	else:
		_prompt_btn.visible = false

	_update_interactive_ui(t)

	_ui_acc += dt
	if _ui_acc >= 0.15:
		_ui_acc = 0.0
		if _log_overlay != null and _log_overlay.visible and _gs.active_log_id != "":
			_log_telemetry.text = _gs.get_log_live_telemetry(_gs.active_log_id)
		if _inspection_overlay != null and _inspection_overlay.visible and not _gs.active_inspection.is_empty():
			_sync_inspection_modal()
		refresh_hud()


func refresh_hud() -> void:
	if _gs == null or _title_overlay == null:
		return
	_title_overlay.visible = not _gs.started
	_hud_layer.visible = _gs.started
	_title_sandbox_btn.text = "SANDBOX MODE: %s" % ("ON (Stress-Free)" if _gs.sandbox else "OFF")
	_title_sandbox_btn.add_theme_stylebox_override("normal", _style(Color(0.08, 0.25, 0.18, 0.55) if _gs.sandbox else Color(0, 0, 0, 0.35), C_EMERALD if _gs.sandbox else C_LINE, 1, 6, 10, 6))
	_title_cat_btn.text = "CATASTROPHE EVENTS: %s" % ("ON" if _gs.catastrophe_events else "OFF (Smooth Ride)")
	_title_cat_btn.add_theme_stylebox_override("normal", _style(Color(0.22, 0.14, 0.05, 0.55) if _gs.catastrophe_events else Color(0, 0, 0, 0.35), C_AMBER if _gs.catastrophe_events else C_LINE, 1, 6, 10, 6))

	if not _gs.started:
		return

	_hud_ch_lbl.text = "CH %d · DAY %d" % [mini(_gs.chapter_idx, 4) + 1, _gs.day]
	var kmh: int = int(round(_gs.pace * 3600.0))
	var brown: String = " · BROWNOUT" if _gs.is_brownout() else ""
	_hud_stats_lbl.text = "Rev %d · %.1f km · %d km/h · %s %d°C · %d km/h%s" % [_gs.get_revolution(), _gs.distance, kmh, _gs.weather_state.get("label", "Snow"), int(_gs.weather_state.get("temp_c", -30)), int(_gs.weather_state.get("wind_kmh", 40)), brown]
	_pause_btn.text = ">" if _gs.paused else "II"
	_mute_btn.text = "MUTE" if _sound.muted else "SND"
	_sandbox_btn.text = "SBX ON" if _gs.sandbox else "SBX OFF"
	_sandbox_btn.add_theme_stylebox_override("normal", _style(Color(0.08, 0.30, 0.20, 0.72) if _gs.sandbox else Color(0, 0, 0, 0.4), C_EMERALD if _gs.sandbox else Color(1, 1, 1, 0.18), 1, 6, 8, 4))
	_cat_btn.text = "CAT ON" if _gs.catastrophe_events else "CAT OFF"
	_cat_btn.add_theme_stylebox_override("normal", _style(Color(0.26, 0.14, 0.04, 0.72) if _gs.catastrophe_events else Color(0, 0, 0, 0.4), C_AMBER if _gs.catastrophe_events else Color(1, 1, 1, 0.18), 1, 6, 8, 4))

	for th in GameData.THROTTLES:
		var lbl: String = String(th["label"])
		var tv: float = float(th["v"])
		var b: Button = _throttle_btns[lbl]
		var active: bool = absf(_gs.throttle - tv) < 0.05
		b.text = ("STOP · %s" % _fmt_clock(_gs.stop_left)) if (tv == 0.0 and active) else lbl
		var bg: Color = (C_RED if tv == 0.0 else C_AMBER) if active else Color(0, 0, 0, 0.45)
		b.add_theme_stylebox_override("normal", _style(bg, bg if active else Color(1, 1, 1, 0.15), 1, 6, 7, 3))
		b.add_theme_color_override("font_color", Color.WHITE if (active and tv == 0.0) else (C_INK if active else C_MUTED))

	var bh: Dictionary = _gs.get_biome_hud()
	_continent_btn.text = "%s %s" % [bh["icon"], bh["label"]]
	var thd: Dictionary = _track.get_track_hud()
	_track_btn.text = "%s %s" % [thd["icon"], thd["label"]]

	var cm_map := {"follow": "3RD PERSON", "exterior": "EXTERIOR 3D", "cutaway": "3D CUTAWAY", "fulltrain": "FULL TRAIN"}
	_camera_btn.text = "CAM: %s" % cm_map.get(_player.camera_mode, "3RD PERSON")

	var short_res := {"food": "FOD", "water": "WTR", "heat": "HT", "medicine": "MED", "parts": "PRT", "morale": "MOR", "order": "ORD"}
	for rk in GameData.RES_KEYS:
		var v: float = float(_gs.res[rk])
		var danger: bool = v < 25.0
		(_res_lbls[rk] as Label).text = "%s %d" % [short_res[rk], int(round(v))]
		(_res_lbls[rk] as Label).add_theme_color_override("font_color", C_RED if danger else C_PAPER)
		(_res_panels[rk] as PanelContainer).add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), C_RED if danger else Color(1, 1, 1, 0.15), 1, 10, 6, 2))

	_health_lbl.text = "HP %d" % int(round(_gs.health))
	if _sick_panel != null:
		var pts: int = _gs.sick + _gs.gravely_ill
		_sick_panel.visible = pts > 0 and not _gs.sandbox
		if pts > 0:
			var beds_h: int = _gs.get_med_beds()
			var full: bool = pts > beds_h
			if full:
				_sick_lbl.text = "WARD FULL! %d/%d" % [pts, beds_h]
			elif _gs.gravely_ill > 0:
				_sick_lbl.text = "SICK %d · GRAVE %d" % [_gs.sick, _gs.gravely_ill]
			else:
				_sick_lbl.text = "SICK %d" % _gs.sick
			_sick_lbl.add_theme_color_override("font_color", C_RED if (full or _gs.gravely_ill > 0) else C_AMBER)
			_sick_panel.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), C_RED if full else C_AMBER, 1, 10, 6, 2))
	if _carry_panel != null:
		_carry_panel.visible = _gs.carrying_crate != ""
		if _carry_panel.visible:
			var carry_disp: String = _gs.carrying_label.to_upper() if _gs.carrying_label != "" else ("HERB CRATE" if _gs.carrying_crate == "herb_crate" else _gs.get_carrying_display_label().to_upper())
			_carry_lbl.text = "CARRYING: %s" % carry_disp
	_sync_inspection_modal()
	_health_lbl.add_theme_color_override("font_color", C_RED if _gs.health < 25.0 else (C_AMBER if _gs.health < 60.0 else C_PAPER))

	var ci_ch: int = mini(_gs.chapter_idx, GameData.CHAPTERS.size() - 1)
	var objs: Array = GameData.CHAPTERS[ci_ch]["objectives"]
	var done_cnt: int = 0
	var next_lbl: String = ""
	for o in objs:
		if _gs.check_objective(String(o["id"])):
			done_cnt += 1
		elif next_lbl == "":
			next_lbl = String(o["label"])
	_cmd_btn.text = "CMD %d/%d" % [done_cnt, objs.size()]
	_obj_btn.visible = (_gs.phase == "objectives" and next_lbl != "")
	if _obj_btn.visible:
		_obj_btn.text = "%d/%d · %s" % [done_cnt, objs.size(), next_lbl]

	_turb_banner.visible = (_gs.turb_severity != "none") and not _gs.sandbox
	if _turb_banner.visible:
		var sev_t: bool = (_gs.turb_severity == "severe")
		_turb_banner.add_theme_stylebox_override("panel", _style(Color(0.22, 0.04, 0.04, 0.92) if sev_t else Color(0.14, 0.09, 0.03, 0.88), C_RED if sev_t else C_AMBER, 1, 6, 14, 6))
		_turb_lbl.text = "%s · %s · %ds" % ["[!] SEVERE TURBULENCE — EMERGENCY STOP" if sev_t else "[!] MILD TURBULENCE", _gs.turb_cause_label, int(ceil(_gs.turb_time_left))]

	_stop_badge.visible = (_gs.throttle == 0.0 and _gs.over_reason == "")
	if _stop_badge.visible:
		_stop_lbl.text = ("STOPPED · SAFE · AUTO %s" % _fmt_clock(_gs.stop_left)) if _gs.sandbox else ("FREEZING -10%%/m · HP %d · AUTO %s" % [int(round(_gs.health)), _fmt_clock(_gs.stop_left)])

	_refresh_survival_hud(float(Time.get_ticks_msec()) / 1000.0)

	var cur_car: int = _gs.get_player_car_idx()
	for i in range(_car_bar_btns.size()):
		var c: Dictionary = _gs.carriages[i]
		var b: Button = _car_bar_btns[i]
		var sel: bool = (i == cur_car)
		b.add_theme_stylebox_override("normal", _style(Color("#241b0e") if sel else Color(0, 0, 0, 0.62), C_AMBER if sel else Color(1, 1, 1, 0.14), 1, 5, 4, 2))
		var cond: float = float(c["condition"])
		_car_bar_bars[i].color = C_GREEN if cond > 55.0 else (C_AMBER if cond > 30.0 else C_RED)
		if i < _car_bar_thermal.size():
			var tier_i: Dictionary = _gs.get_thermal_tier(_gs.get_carriage_temp(i))
			var tcol := Color(String(tier_i["color"]))
			if int(tier_i["level"]) == 4:
				tcol = Color("#7ff3ff").lerp(C_RED, 0.5 + 0.5 * sin(float(Time.get_ticks_msec()) / 1000.0 * 6.0))
			_car_bar_thermal[i].color = tcol
			b.tooltip_text = "%s · %s" % [c["name"], _gs.format_temp(_gs.get_carriage_temp(i))]
		_car_bar_bars[i].anchor_right = 0.08 + 0.84 * clampf(cond / 100.0, 0.0, 1.0)

	if _drawer_open and _dirty_drawer:
		_rebuild_drawer_content()

	# Game Over / Ending Modal
	_over_overlay.visible = (_gs.over_reason != "")
	if _over_overlay.visible:
		_over_kicker.text = "ENDING" if _gs.ending_title != "" else "THE MERIDIAN FALLS SILENT"
		_over_title.text = _gs.ending_title if _gs.ending_title != "" else "The Broken Meridian"
		_over_body.text = ("After %d days and %.0f km, %d people arrive at a future you chose." % [_gs.day, _gs.distance, int(round(_gs.pop))]) if _gs.ending_title != "" else _gs.over_reason
		_over_stats.text = "%.1f km · %d survivors · Day %d" % [_gs.distance, int(round(_gs.pop)), _gs.day]


func _refresh_survival_hud(t: float) -> void:
	if _thermal_lbl == null:
		return
	var ci: int = _gs.get_player_car_idx()
	var tv: float = _gs.get_carriage_temp(ci)
	var tier: Dictionary = _gs.get_thermal_tier(tv)
	var tcol := Color(String(tier["color"]))
	if int(tier["level"]) == 4:
		tcol = Color("#7ff3ff").lerp(C_RED, 0.5 + 0.5 * sin(t * 6.0))
	_thermal_lbl.text = "%s · %s" % [_gs.carriages[ci]["short"], _gs.format_temp(tv)]
	_thermal_lbl.add_theme_color_override("font_color", tcol)
	_thermal_panel.add_theme_stylebox_override("panel", _style(Color(0, 0, 0, 0.62), tcol if int(tier["level"]) >= 3 else Color(1, 1, 1, 0.15), 1, 10, 6, 2))

	var od_on: bool = _gs.overdrive_on
	var lock: bool = _gs.scram_cd > 0.0 and not od_on
	_overdrive_btn.text = ("OVERDRIVE ON" if od_on else ("SCRAM %ds" % int(ceil(_gs.scram_cd)))) if (od_on or lock) else "OVERDRIVE"
	_overdrive_btn.add_theme_stylebox_override("normal", _style(Color(0.42, 0.08, 0.05, 0.85) if od_on else Color(0, 0, 0, 0.5), C_RED if od_on else (C_AMBER if not lock else C_LINE), 1, 6, 8, 4))
	_overdrive_btn.add_theme_color_override("font_color", Color.WHITE if od_on else C_AMBER2)

	var st: float = clampf(_gs.core_stress, 0.0, 100.0)
	_stress_lbl.text = "CORE %d%%" % int(round(st))
	_stress_bar.anchor_right = st / 100.0
	var scol: Color = C_GREEN if st < 55.0 else (C_AMBER if st < 80.0 else C_RED)
	_stress_bar.color = scol
	_stress_lbl.add_theme_color_override("font_color", scol if st >= 55.0 else C_MUTED)

	var cold_names: Array[String] = []
	var any_frz: bool = false
	for i in range(_gs.carriages.size()):
		var ctv: float = _gs.get_carriage_temp(i)
		if ctv < -4.0:
			cold_names.append("%s %d°C" % [_gs.carriages[i]["short"], int(round(ctv))])
			if ctv < -15.0:
				any_frz = true
	_cold_badge.visible = (not cold_names.is_empty()) and _gs.over_reason == "" and not _gs.sandbox
	if _cold_badge.visible:
		_cold_lbl.text = "%s %s" % ["[!] FREEZING:" if any_frz else "[!] COLD:", " · ".join(cold_names)]
		_cold_badge.add_theme_stylebox_override("panel", _style(Color(0.03, 0.08, 0.18, 0.88), C_RED if any_frz else Color("#4f86d9"), 1, 5, 10, 4))

	_bulk_hint.visible = _gs.bulkhead_hint_t > 0.0 and _gs.over_reason == ""
	for i in range(_car_bar_hazard.size()):
		_car_bar_hazard[i].visible = _gs.carriage_has_hazard(i) and not _gs.sandbox and (0.5 + 0.5 * sin(t * 7.0)) > 0.25
	if _hazard_banner != null:
		var show_hb: bool = (not _gs.active_hazards.is_empty()) and _gs.started and _gs.over_reason == "" and not _gs.repair_active and not _gs.sandbox
		_hazard_banner.visible = show_hb
		if show_hb:
			var parts_txt: Array[String] = []
			for h in _gs.active_hazards:
				parts_txt.append("%s · %s (%s)" % [h["label"], _gs.carriages[int(h["car_idx"])]["short"], "upper" if int(h["floor"]) == 1 else "lower"])
			_hazard_banner_lbl.text = "[!] HAZARD: " + "  |  ".join(parts_txt)


func _build_interactive_ui() -> void:
	# Hazard banner (top centre)
	_hazard_banner = PanelContainer.new()
	_hazard_banner.anchor_left = 0.5
	_hazard_banner.anchor_right = 0.5
	_hazard_banner.anchor_top = 0.0
	_hazard_banner.offset_left = -260.0
	_hazard_banner.offset_right = 260.0
	_hazard_banner.offset_top = 118.0
	_hazard_banner.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_hazard_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hazard_banner.add_theme_stylebox_override("panel", _style(Color(0.20, 0.05, 0.02, 0.86), Color("#ff5a2a"), 1, 6, 12, 4))
	_hazard_banner_lbl = _mk_lbl("", 11, Color("#ffb08a"))
	_hazard_banner_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hazard_banner.add_child(_hazard_banner_lbl)
	_hazard_banner.visible = false
	_hud_layer.add_child(_hazard_banner)

	# Timing-bar repair minigame overlay
	_repair_panel = PanelContainer.new()
	_repair_panel.anchor_left = 0.5
	_repair_panel.anchor_right = 0.5
	_repair_panel.anchor_top = 1.0
	_repair_panel.anchor_bottom = 1.0
	_repair_panel.offset_left = -210.0
	_repair_panel.offset_right = 210.0
	_repair_panel.offset_top = -250.0
	_repair_panel.offset_bottom = -118.0
	_repair_panel.add_theme_stylebox_override("panel", _style(Color(0.03, 0.05, 0.07, 0.92), C_AMBER, 2, 8, 12, 8))
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 6)
	_repair_panel.add_child(vb)
	_repair_title = _mk_lbl("REPAIR", 13, C_AMBER2)
	_repair_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vb.add_child(_repair_title)
	_repair_track = Control.new()
	_repair_track.custom_minimum_size = Vector2(396, 26)
	_repair_track.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(_repair_track)
	var trk_bg := ColorRect.new()
	trk_bg.color = Color(1, 1, 1, 0.10)
	trk_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	trk_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_repair_track.add_child(trk_bg)
	_repair_zone = ColorRect.new()
	_repair_zone.color = Color(0.35, 0.95, 0.45, 0.55)
	_repair_zone.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_repair_track.add_child(_repair_zone)
	_repair_needle = ColorRect.new()
	_repair_needle.color = Color(1.0, 0.98, 0.9, 1.0)
	_repair_needle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_repair_track.add_child(_repair_needle)
	_repair_hits_lbl = _mk_lbl("", 11, C_PAPER)
	_repair_hits_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vb.add_child(_repair_hits_lbl)
	_repair_info = _mk_lbl("Press SPACE / E or tap WELD when the needle is in the green zone", 10, C_MUTED)
	_repair_info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vb.add_child(_repair_info)
	var rb_row := HBoxContainer.new()
	rb_row.alignment = BoxContainer.ALIGNMENT_CENTER
	rb_row.add_theme_constant_override("separation", 10)
	vb.add_child(rb_row)
	_repair_btn = _mk_btn("WELD / FIX", C_GREEN, Color(0.08, 0.22, 0.10, 0.95), 13)
	_repair_btn.custom_minimum_size = Vector2(150, 34)
	_repair_btn.focus_mode = Control.FOCUS_NONE
	_repair_btn.pressed.connect(func(): repair_strike_requested.emit())
	rb_row.add_child(_repair_btn)
	_repair_cancel_btn = _mk_btn("Step away", C_LINE, Color(0, 0, 0, 0.6), 11)
	_repair_cancel_btn.focus_mode = Control.FOCUS_NONE
	_repair_cancel_btn.pressed.connect(func(): repair_cancel_requested.emit())
	rb_row.add_child(_repair_cancel_btn)
	_repair_panel.visible = false
	_hud_layer.add_child(_repair_panel)


func _update_interactive_ui(t: float) -> void:
	if _hold_bar_bg == null:
		return
	var holding: bool = _gs.hold_kind != "" and _prompt_btn.visible
	_hold_bar_bg.visible = holding
	if holding:
		_hold_bar_bg.position = _prompt_btn.position + Vector2(_prompt_btn.size.x * 0.5 - 90.0, -24.0)
		_hold_bar_fill.size.x = 176.0 * clampf(_gs.hold_progress, 0.0, 1.0)
		match _gs.hold_kind:
			"bulkhead": _hold_bar_lbl.text = "Cranking bulkhead... %d%%" % int(round(_gs.hold_progress * 100.0))
			"vent": _hold_bar_lbl.text = "Spinning vent wheel... %d%%" % int(round(_gs.hold_progress * 100.0))
			"radiator": _hold_bar_lbl.text = "Purging radiator... %d%%" % int(round(_gs.hold_progress * 100.0))
			"prop":
				var htxt: String = _gs.hold_label if _gs.hold_label != "" else "Working"
				_hold_bar_lbl.text = "%s... %d%%" % [htxt, int(round(_gs.hold_progress * 100.0))]
	if _repair_panel == null:
		return
	_repair_panel.visible = _gs.repair_active and _gs.started and _gs.over_reason == "" and not _gs.sandbox
	if _repair_panel.visible:
		var h: Dictionary = _gs.find_hazard(_gs.repair_hazard_id)
		if not h.is_empty():
			_repair_title.text = "REPAIR · %s" % String(h["label"]).to_upper()
		var w: float = maxf(10.0, _repair_track.size.x)
		var hgt: float = maxf(10.0, _repair_track.size.y)
		_repair_zone.position = Vector2((_gs.repair_zone_c - _gs.repair_zone_half) * w, 0.0)
		_repair_zone.size = Vector2(_gs.repair_zone_half * 2.0 * w, hgt)
		_repair_needle.position = Vector2(_gs.repair_needle * w - 2.0, -3.0)
		_repair_needle.size = Vector2(4.0, hgt + 6.0)
		var dots: String = ""
		for k in range(_gs.repair_needed):
			dots += "●" if k < _gs.repair_hits else "○"
		_repair_hits_lbl.text = "Welds %s  %d/%d%s" % [dots, _gs.repair_hits, _gs.repair_needed, "  · crew assisting (wider zone)" if _gs.repair_helper else ""]
		if _gs.repair_flash_t > 0.0:
			_repair_needle.color = Color("#7dff8a") if _gs.repair_flash_ok else Color("#ff5a4a")
			_repair_info.text = "Good weld!" if _gs.repair_flash_ok else "Missed — try the swing again"
		else:
			_repair_needle.color = Color(1.0, 0.98, 0.9, 1.0)
			_repair_info.text = "Press SPACE / E or tap WELD when the needle is in the green zone"
