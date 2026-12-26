class_name MobileTouchControls
extends Control

# Adapted from SummerEngine/template-3d-procedural-road-world/scripts/mobile_controls.gd
# Compact touch/on-screen D-pad + deck climb button matching the Meridian web UX.

signal move_key_changed(key_name: String, pressed: bool)
signal climb_requested
signal interact_requested
signal interact_hold_changed(pressed: bool)
signal look_dragged(rel: Vector2)

var _look_touch: int = -1


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build_pad()


func _make_btn(txt: String, sz: Vector2) -> Button:
	var b := Button.new()
	b.text = txt
	b.custom_minimum_size = sz
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.04, 0.06, 0.08, 0.65)
	sb.border_color = Color(1.0, 1.0, 1.0, 0.22)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(6)
	b.add_theme_stylebox_override("normal", sb)
	var sbp := sb.duplicate() as StyleBoxFlat
	sbp.bg_color = Color(0.88, 0.60, 0.18, 0.90)
	b.add_theme_stylebox_override("pressed", sbp)
	b.add_theme_color_override("font_color", Color(0.92, 0.90, 0.84))
	b.add_theme_font_size_override("font_size", 12)
	b.focus_mode = Control.FOCUS_NONE
	return b


func _bind_hold(btn: Button, key_name: String) -> void:
	btn.button_down.connect(func(): move_key_changed.emit(key_name, true))
	btn.button_up.connect(func(): move_key_changed.emit(key_name, false))
	btn.mouse_exited.connect(func(): move_key_changed.emit(key_name, false))


func _build_pad() -> void:
	var hbox := HBoxContainer.new()
	hbox.anchor_left = 0.0
	hbox.anchor_top = 1.0
	hbox.anchor_right = 0.0
	hbox.anchor_bottom = 1.0
	hbox.offset_left = 12.0
	hbox.offset_top = -126.0
	hbox.offset_right = 230.0
	hbox.offset_bottom = -52.0
	hbox.add_theme_constant_override("separation", 8)
	add_child(hbox)

	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 4)
	grid.add_theme_constant_override("v_separation", 4)
	hbox.add_child(grid)

	var sp1 := Control.new()
	sp1.custom_minimum_size = Vector2(32, 32)
	grid.add_child(sp1)
	var bw := _make_btn("W", Vector2(32, 32))
	_bind_hold(bw, "fwd")
	grid.add_child(bw)
	var sp2 := Control.new()
	sp2.custom_minimum_size = Vector2(32, 32)
	grid.add_child(sp2)

	var ba := _make_btn("A", Vector2(32, 32))
	_bind_hold(ba, "left")
	grid.add_child(ba)
	var bs := _make_btn("S", Vector2(32, 32))
	_bind_hold(bs, "back")
	grid.add_child(bs)
	var bd := _make_btn("D", Vector2(32, 32))
	_bind_hold(bd, "right")
	grid.add_child(bd)

	var right_col := VBoxContainer.new()
	right_col.alignment = BoxContainer.ALIGNMENT_END
	right_col.add_theme_constant_override("separation", 4)
	hbox.add_child(right_col)

	var be := _make_btn("E · ACT", Vector2(74, 30))
	be.button_down.connect(func(): interact_hold_changed.emit(true))
	be.button_up.connect(func(): interact_hold_changed.emit(false))
	right_col.add_child(be)

	var bdeck := _make_btn("DECK", Vector2(74, 30))
	bdeck.name = "DeckBtn"
	bdeck.pressed.connect(func(): climb_requested.emit())
	right_col.add_child(bdeck)


func _input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventScreenTouch:
		var st := event as InputEventScreenTouch
		if st.pressed and _look_touch < 0 and st.position.x > size.x * 0.35:
			_look_touch = st.index
		elif not st.pressed and st.index == _look_touch:
			_look_touch = -1
	elif event is InputEventScreenDrag:
		var sd := event as InputEventScreenDrag
		if sd.index == _look_touch:
			look_dragged.emit(sd.relative)
