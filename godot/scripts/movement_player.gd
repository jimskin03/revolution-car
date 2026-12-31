class_name MeridianPlayerController
extends Node3D

# Adapted from SummerEngine/template-3d-procedural-road-world/scripts/movement_player.gd
# Handles Commander train-local locomotion, deck ladder climbing, bottom-bar carriage jumps,
# 4 camera modes (follow / exterior / cutaway / fulltrain), mouse/touch orbit & zoom,
# and smooth non-disruptive turbulence camera sway.

signal camera_mode_changed(mode: String)
signal world_click_requested(screen_pos: Vector2)
signal auto_walk_arrived(pending_kind: String, pending_id: String)

var camera: Camera3D
var camera_mode: String = "follow" # "follow" | "exterior" | "cutaway" | "fulltrain"

var _cam_yaw: float = PI
var _cam_pitch: float = 0.16
var _cam_dist: float = 3.6
var _target_dist: float = 3.6
var _cam_init: bool = false
var _manual_orbit_cd: float = 0.0
var _smooth_target: Vector3 = Vector3.ZERO
var _smooth_pos: Vector3 = Vector3.ZERO
var _prev_target_loc: Vector3 = Vector3.ZERO

const DRAG_THRESHOLD_PX: float = 6.0
var _pointer_down: bool = false
var _pointer_down_pos: Vector2 = Vector2.ZERO
var _drag_exceeded: bool = false
var _dragging: bool = false
var _last_drag_pos: Vector2 = Vector2.ZERO
var _touch_keys: Dictionary = {}

# Auto-walk target for bottom-bar carriage jumps & 3D click/tap-to-walk
var _auto_walk_active: bool = false
var _auto_walk_target_x: float = 0.0
var _auto_walk_target_z: float = 0.0
var _auto_walk_car_idx: int = -1
var _auto_walk_pending_kind: String = ""
var _auto_walk_pending_id: String = ""

# Speed feel: dynamic FOV widening + subtle high-frequency rail rumble
const BASE_FOV: float = 58.0
var _speed_fov_add: float = 0.0
var speed_rumble_amp: float = 0.0


func _ready() -> void:
	camera = Camera3D.new()
	camera.name = "MainCamera"
	camera.fov = 58.0
	camera.near = 0.24
	camera.far = 4800.0
	camera.current = true
	add_child(camera)


func set_touch_key(key_name: String, pressed: bool) -> void:
	_touch_keys[key_name] = pressed


func set_camera_mode(mode: String) -> void:
	camera_mode = mode
	if mode == "follow":
		_cam_dist = 3.6
		_target_dist = 3.6
		_cam_pitch = 0.16
		_manual_orbit_cd = 0.0
	elif mode == "exterior":
		# Sweeping high-3/4 exterior hero shot along the armored train, viaduct & suspension cables
		_cam_yaw = 0.62
		_cam_dist = 27.0
		_target_dist = 27.0
		_cam_pitch = 0.34
	elif mode == "cutaway":
		_cam_yaw = -PI * 0.5
		_cam_dist = 15.8
		_target_dist = 15.8
		_cam_pitch = 0.12
	else:
		# Elevated hero rear-3/4 chase angle from left quarter looking forward along viaduct, aurora & dusk horizon
		_cam_yaw = 0.28
		_cam_dist = 66.0
		_target_dist = 66.0
		_cam_pitch = 0.175
		_cam_init = false
	camera_mode_changed.emit(mode)


func cycle_camera_mode() -> String:
	var order: Array[String] = ["follow", "exterior", "cutaway", "fulltrain"]
	var idx: int = order.find(camera_mode)
	var next: String = order[(idx + 1) % order.size()]
	set_camera_mode(next)
	return next


func zoom_by(dir: float) -> void:
	if camera_mode == "fulltrain":
		_target_dist = clampf(_target_dist + dir * maxf(10.0, _target_dist * 0.22), 24.0, 380.0)
	elif camera_mode == "cutaway":
		_target_dist = clampf(_target_dist + dir * 2.6, 7.0, 32.0)
	else:
		var step: float = 0.85 if _target_dist <= 5.5 else 2.2
		_target_dist = clampf(_target_dist + dir * step, 2.0, 44.0)
		if _target_dist > 5.0 and camera_mode == "follow":
			camera_mode = "exterior"
			camera_mode_changed.emit("exterior")
		elif _target_dist <= 4.4 and camera_mode == "exterior":
			camera_mode = "follow"
			_manual_orbit_cd = 0.0
			camera_mode_changed.emit("follow")


const BULKHEAD_GAP: float = 0.62


static func _max_forward_x(floor_i: int) -> float:
	return GameData.TRAIN_TOTAL_LEN - (2.6 if floor_i == 1 else 3.6)


func _sealed_block(gs: GameState, prev_x: float, new_x: float) -> float:
	# Clamp movement just short of any sealed inter-carriage bulkhead
	var x: float = new_x
	for j in range(gs.sealed_bulkheads.size()):
		if not gs.sealed_bulkheads[j]:
			continue
		var jx: float = float(j + 1) * GameData.CAR_LEN
		if prev_x <= jx - BULKHEAD_GAP * 0.5 and x > jx - BULKHEAD_GAP:
			x = jx - BULKHEAD_GAP
			gs.bulkhead_hint_t = 1.6
		elif prev_x >= jx + BULKHEAD_GAP * 0.5 and x < jx + BULKHEAD_GAP:
			x = jx + BULKHEAD_GAP
			gs.bulkhead_hint_t = 1.6
	return x


func jump_to_carriage(gs: GameState, car_idx: int) -> void:
	var ci: int = clampi(car_idx, 0, gs.carriages.size() - 1)
	gs.unseal_path_to(ci)
	var target_x: float = (float(ci) + 0.5) * GameData.CAR_LEN
	if absf(gs.player_x - target_x) < 1.2:
		_auto_walk_active = false
		_auto_walk_pending_kind = ""
		_auto_walk_pending_id = ""
		gs.say("Already in %s." % gs.carriages[ci]["name"])
		gs.state_changed.emit()
		return
	_auto_walk_active = true
	_auto_walk_target_x = target_x
	_auto_walk_target_z = 0.0
	_auto_walk_car_idx = ci
	_auto_walk_pending_kind = ""
	_auto_walk_pending_id = ""
	_manual_orbit_cd = 0.0
	gs.sfx_requested.emit("confirm")
	gs.say("Walking to %s..." % gs.carriages[ci]["name"])
	gs.state_changed.emit()


func walk_to_local_target(gs: GameState, target_x: float, target_z: float, pending_kind: String = "", pending_id: String = "") -> void:
	if not gs.started or gs.over_reason != "" or gs.climb_active:
		return
	var door_open: bool = gs.is_rear_door_open(gs.floor_idx)
	var min_x: float = -2.05 if door_open else 0.70
	var tx: float = clampf(target_x, min_x, _max_forward_x(gs.floor_idx))
	var tz: float = clampf(target_z, -GameData.WALK_HALF_Z + 0.05, GameData.WALK_HALF_Z - 0.05)
	if tx < -0.52:
		tz = clampf(tz, -2.05, 2.05)
	elif tx < 0.72:
		tz = clampf(tz, -(GameData.DOOR_HALF_Z - 0.16), GameData.DOOR_HALF_Z - 0.16)

	var dist_now: float = Vector2(tx - gs.player_x, tz - gs.player_z).length()
	if dist_now <= 0.26:
		_auto_walk_active = false
		_auto_walk_car_idx = -1
		_auto_walk_pending_kind = ""
		_auto_walk_pending_id = ""
		gs.player_x = _sealed_block(gs, gs.player_x, tx)
		gs.player_z = tz
		gs.walking = false
		gs.sprinting = false
		gs.turning = false
		auto_walk_arrived.emit(pending_kind, pending_id)
		return

	_auto_walk_active = true
	_auto_walk_target_x = tx
	_auto_walk_target_z = tz
	_auto_walk_car_idx = -1
	_auto_walk_pending_kind = pending_kind
	_auto_walk_pending_id = pending_id
	_manual_orbit_cd = 0.0


func try_climb(gs: GameState, to_floor: int) -> void:
	if not gs.started or gs.over_reason != "" or gs.dialogue_npc_id != "" or not gs.active_inspection.is_empty() or gs.climb_active or gs.floor_idx == to_floor:
		return
	if gs.player_x < 0.2:
		return
	var ci: int = gs.get_player_car_idx()
	var lx: float = GameData.ladder_world_x(ci)
	gs.climb_active = true
	gs.climb_from = gs.floor_idx
	gs.climb_to = to_floor
	gs.climb_t = 0.0
	gs.climb_x = lx if absf(gs.player_x - lx) < 2.4 else gs.player_x
	gs.sfx_requested.emit("power")


func apply_look_drag(rel: Vector2) -> void:
	if camera_mode == "cutaway" and absf(rel.x) > 10.0:
		camera_mode = "exterior"
		_cam_dist = 12.5
		_target_dist = 12.5
		_cam_pitch = 0.24
		camera_mode_changed.emit("exterior")
	_cam_yaw = wrapf(_cam_yaw + rel.x * 0.0052, -PI, PI)
	if camera_mode == "follow":
		_manual_orbit_cd = 1.8
	var p_min: float = 0.14 if camera_mode == "fulltrain" else -0.18
	var p_max: float = 0.92 if camera_mode == "fulltrain" else 0.70
	_cam_pitch = clampf(_cam_pitch + rel.y * 0.0040, p_min, p_max)


func handle_unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_pointer_down = true
				_pointer_down_pos = mb.position
				_last_drag_pos = mb.position
				_drag_exceeded = false
				_dragging = false
			else:
				var is_click: bool = _pointer_down and not _drag_exceeded and (mb.position - _pointer_down_pos).length() < DRAG_THRESHOLD_PX
				_pointer_down = false
				_dragging = false
				_drag_exceeded = false
				if is_click:
					world_click_requested.emit(mb.position)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			zoom_by(-1.0)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			zoom_by(1.0)
	elif event is InputEventMouseMotion and _pointer_down:
		var mm := event as InputEventMouseMotion
		if not _drag_exceeded:
			if (mm.position - _pointer_down_pos).length() >= DRAG_THRESHOLD_PX:
				_drag_exceeded = true
				_dragging = true
				var init_rel: Vector2 = mm.position - _last_drag_pos
				_last_drag_pos = mm.position
				apply_look_drag(init_rel)
		elif _dragging:
			var rel: Vector2 = mm.position - _last_drag_pos
			_last_drag_pos = mm.position
			apply_look_drag(rel)


func update_movement_and_camera(gs: GameState, track: TrackSpline, dt: float, t: float) -> void:
	if not gs.started:
		_auto_walk_active = false
		# Title screen sweeping elevated rear-3/4 hero chase angle down the viaduct toward dusk horizon
		var focus_x: float = 152.0 + sin(t * 0.14) * 10.0
		var target_w: Vector3 = track.local_to_world(focus_x, 4.4, 0.0)
		var cpos: Vector3 = track.local_to_world(94.0 + sin(t * 0.16) * 4.0, 17.5 + sin(t * 0.18) * 1.4, -18.0 + cos(t * 0.13) * 2.5)
		camera.global_position = cpos
		camera.look_at(target_w, Vector3.UP)
		return

	# Train-local locomotion when not paused/dialogue/log/inspection modal
	if gs.over_reason != "":
		_auto_walk_active = false
	if not gs.paused and gs.over_reason == "" and gs.dialogue_npc_id == "" and gs.active_log_id == "" and gs.active_inspection.is_empty():
		var fwd_in: float = (1.0 if (Input.is_action_pressed("move_forward") or bool(_touch_keys.get("fwd", false))) else 0.0) - (1.0 if (Input.is_action_pressed("move_back") or bool(_touch_keys.get("back", false))) else 0.0)
		var right_in: float = (1.0 if (Input.is_action_pressed("move_right") or bool(_touch_keys.get("right", false))) else 0.0) - (1.0 if (Input.is_action_pressed("move_left") or bool(_touch_keys.get("left", false))) else 0.0)
		var sprinting: bool = Input.is_action_pressed("sprint")

		if absf(fwd_in) > 0.01 or absf(right_in) > 0.01 or gs.climb_active:
			_auto_walk_active = false
			_auto_walk_pending_kind = ""
			_auto_walk_pending_id = ""

		if gs.climb_active:
			gs.climb_t += dt / 0.52
			gs.player_x = lerpf(gs.player_x, gs.climb_x, minf(1.0, dt * 10.0))
			gs.player_z = lerpf(gs.player_z, GameData.LADDER_Z + 0.34, minf(1.0, dt * 10.0))
			if gs.climb_t >= 1.0:
				gs.climb_active = false
				gs.floor_idx = gs.climb_to
				gs.player_x = minf(gs.player_x, _max_forward_x(gs.floor_idx))
				gs.player_z = clampf(gs.player_z + 0.38, -GameData.WALK_HALF_Z, GameData.WALK_HALF_Z)
		elif _auto_walk_active:
			if gs.player_x < 0.25 and _auto_walk_target_x > 0.5 and not gs.is_rear_door_open(gs.floor_idx):
				gs.rear_door_open[clampi(gs.floor_idx, 0, 1)] = true
			var dx: float = _auto_walk_target_x - gs.player_x
			var dz_final: float = _auto_walk_target_z - gs.player_z
			var dist_2d: float = Vector2(dx, dz_final).length()
			var arrive_eps: float = 0.42 if (_auto_walk_car_idx >= 0 and _auto_walk_pending_kind == "") else 0.24
			if dist_2d <= arrive_eps:
				_auto_walk_active = false
				gs.player_x = _sealed_block(gs, gs.player_x, _auto_walk_target_x)
				gs.player_z = _auto_walk_target_z
				gs.walking = false
				gs.sprinting = false
				gs.turning = false
				if _auto_walk_car_idx >= 0 and _auto_walk_car_idx < gs.carriages.size():
					gs.say("Arrived at %s." % gs.carriages[_auto_walk_car_idx]["name"])
					gs.state_changed.emit()
				var done_kind: String = _auto_walk_pending_kind
				var done_id: String = _auto_walk_pending_id
				_auto_walk_car_idx = -1
				_auto_walk_pending_kind = ""
				_auto_walk_pending_id = ""
				auto_walk_arrived.emit(done_kind, done_id)
			else:
				# Route through the clear central aisle (z = 0) while crossing gangways or covering long X spans,
				# then steer directly in 2D toward (_auto_walk_target_x, _auto_walk_target_z).
				var same_car: bool = int(floor(maxf(0.0, gs.player_x) / GameData.CAR_LEN)) == int(floor(maxf(0.0, _auto_walk_target_x) / GameData.CAR_LEN))
				var aim_z: float = _auto_walk_target_z if (same_car and absf(dx) <= 2.4) else 0.0
				var steer_vec := Vector2(dx, aim_z - gs.player_z)
				var steer_len: float = steer_vec.length()
				var step_max: float = 8.4 * dt
				var move_vec: Vector2 = steer_vec if steer_len <= step_max else (steer_vec / maxf(steer_len, 0.0001)) * step_max
				if steer_len > 0.005:
					var tyaw_aw: float = atan2(move_vec.y, move_vec.x)
					gs.player_yaw = wrapf(gs.player_yaw + wrapf(tyaw_aw - gs.player_yaw, -PI, PI) * minf(1.0, dt * 11.0), -PI, PI)
				var door_open_aw: bool = gs.is_rear_door_open(gs.floor_idx)
				var min_aw_x: float = -2.12 if (door_open_aw or gs.player_x < 0.35) else 0.68
				var prev_aw_x: float = gs.player_x
				var next_aw_x: float = _sealed_block(gs, prev_aw_x, clampf(gs.player_x + move_vec.x, min_aw_x, _max_forward_x(gs.floor_idx)))
				var next_aw_z: float = clampf(gs.player_z + move_vec.y, -GameData.WALK_HALF_Z, GameData.WALK_HALF_Z)
				if next_aw_x < -0.52:
					next_aw_z = clampf(next_aw_z, -2.05, 2.05)
				elif next_aw_x < 0.72:
					next_aw_z = clampf(next_aw_z, -(GameData.DOOR_HALF_Z - 0.16), GameData.DOOR_HALF_Z - 0.16)
				else:
					var loc_aw_x: float = fposmod(next_aw_x, GameData.CAR_LEN)
					if next_aw_x > 3.0 and (loc_aw_x < 0.75 or loc_aw_x > GameData.CAR_LEN - 0.75):
						next_aw_z = clampf(next_aw_z, -(GameData.DOOR_HALF_Z - 0.14), GameData.DOOR_HALF_Z - 0.14)
				var moved_dist: float = Vector2(next_aw_x - prev_aw_x, next_aw_z - gs.player_z).length()
				gs.player_x = next_aw_x
				gs.player_z = next_aw_z
				if moved_dist < 0.0001 and absf(dx) > 0.30:
					_auto_walk_active = false
					_auto_walk_car_idx = -1
					_auto_walk_pending_kind = ""
					_auto_walk_pending_id = ""
					gs.walking = false
					gs.sprinting = false
				else:
					gs.walking = true
					gs.sprinting = true
				gs.turning = false
		else:
			var vx: float = 0.0
			var vz: float = 0.0
			var turning: bool = false
			if camera_mode == "follow":
				if absf(right_in) > 0.01:
					var turn_rate: float = 2.15 if absf(fwd_in) > 0.01 else 2.55
					gs.player_yaw = wrapf(gs.player_yaw + right_in * turn_rate * dt, -PI, PI)
					turning = true
					_manual_orbit_cd = 0.0
				if fwd_in > 0.01:
					vx = cos(gs.player_yaw)
					vz = sin(gs.player_yaw)
				elif fwd_in < -0.01:
					vx = -cos(gs.player_yaw) * 0.72
					vz = -sin(gs.player_yaw) * 0.72
			else:
				vx = cos(_cam_yaw) * fwd_in - sin(_cam_yaw) * right_in
				vz = sin(_cam_yaw) * fwd_in + cos(_cam_yaw) * right_in
				var l: float = Vector2(vx, vz).length()
				if l > 0.01:
					vx /= l
					vz /= l
					var tyaw: float = atan2(vz, vx)
					gs.player_yaw = wrapf(gs.player_yaw + wrapf(tyaw - gs.player_yaw, -PI, PI) * minf(1.0, dt * 12.0), -PI, PI)

			var moving: bool = Vector2(vx, vz).length() > 0.01
			gs.walking = moving
			gs.sprinting = moving and sprinting
			gs.turning = turning
			if moving:
				var spd: float = 8.4 if sprinting else 5.4
				var door_open_cur: bool = gs.is_rear_door_open(gs.floor_idx)
				var min_px: float = -2.12 if (door_open_cur or gs.player_x < 0.35) else 0.68
				var max_px_here: float = -0.42 if (not door_open_cur and gs.player_x < 0.0) else _max_forward_x(gs.floor_idx)
				var wx: float = clampf(gs.player_x + vx * spd * dt, min_px, max_px_here)
				var wz: float = clampf(gs.player_z + vz * spd * dt, -GameData.WALK_HALF_Z, GameData.WALK_HALF_Z)
				if wx < -0.52:
					wz = clampf(wz, -2.05, 2.05)
				elif wx < 0.72:
					wz = clampf(wz, -(GameData.DOOR_HALF_Z - 0.16), GameData.DOOR_HALF_Z - 0.16)
				else:
					var loc_x: float = fposmod(wx, GameData.CAR_LEN)
					if wx > 3.0 and (loc_x < 0.75 or loc_x > GameData.CAR_LEN - 0.75):
						wz = clampf(wz, -(GameData.DOOR_HALF_Z - 0.14), GameData.DOOR_HALF_Z - 0.14)
				gs.player_x = _sealed_block(gs, gs.player_x, wx)
				gs.player_z = wz

	# Update Camera
	_cam_dist += (_target_dist - _cam_dist) * (1.0 - exp(-dt * 12.0))
	if camera_mode == "fulltrain":
		var follow_w: float = clampf(1.0 - (_cam_dist - 40.0) / 260.0, 0.30, 1.0)
		var focus_x: float = lerpf(GameData.TRAIN_TOTAL_LEN * 0.72, clampf(gs.player_x + 28.0, 60.0, GameData.TRAIN_TOTAL_LEN), follow_w)
		var focus_y: float = lerpf(GameData.ROOF_Y * 0.72, GameData.deck_base_y(gs.floor_idx) + 3.2, follow_w * 0.35)
		var focus_z: float = gs.player_z * follow_w * 0.25
		var t_w: Vector3 = track.local_to_world(focus_x, focus_y, focus_z)
		var fx: float = cos(_cam_yaw)
		var fz: float = sin(_cam_yaw)
		var hd: float = cos(_cam_pitch) * _cam_dist
		var des_pos := Vector3(t_w.x - fx * hd, t_w.y + sin(_cam_pitch) * _cam_dist + 3.2, t_w.z - fz * hd)
		if not _cam_init:
			_smooth_target = t_w
			_smooth_pos = des_pos
			_cam_init = true
		else:
			_smooth_target = _smooth_target.lerp(t_w, minf(1.0, dt * 7.0))
			_smooth_pos = _smooth_pos.lerp(des_pos, minf(1.0, dt * 7.0))
		camera.global_position = _smooth_pos
		camera.look_at(_smooth_target, Vector3.UP)
		_apply_turb_shake(gs, t)
		_apply_speed_feel(gs, dt, t)
		return

	if _manual_orbit_cd > 0.0:
		_manual_orbit_cd = maxf(0.0, _manual_orbit_cd - dt * (1.5 if gs.walking else 1.0))
	if camera_mode == "follow" and not _dragging and not gs.climb_active and _manual_orbit_cd <= 0.0:
		var yd: float = wrapf(gs.player_yaw - _cam_yaw, -PI, PI)
		if gs.turning:
			_cam_yaw = wrapf(_cam_yaw + yd * (1.0 - exp(-dt * 11.0)), -PI, PI)
		elif gs.walking:
			_cam_yaw = wrapf(_cam_yaw + yd * (1.0 - exp(-dt * 6.0)), -PI, PI)

	if camera_mode == "cutaway":
		_cam_yaw = -PI * 0.5

	var dy: float = GameData.deck_base_y(gs.floor_idx)
	if gs.climb_active:
		dy = lerpf(GameData.deck_base_y(gs.climb_from), GameData.deck_base_y(gs.climb_to), smoothstep(0.0, 1.0, gs.climb_t))
	var target_loc := Vector3(gs.player_x, dy + (1.42 if camera_mode == "follow" else 2.2), gs.player_z)
	var fwd_x: float = cos(_cam_yaw)
	var fwd_z: float = sin(_cam_yaw)
	var rgt_x: float = -fwd_z
	var rgt_z: float = fwd_x
	var sh: float = 0.28 if camera_mode == "follow" else 0.0
	var hor_d: float = cos(_cam_pitch) * _cam_dist
	var cam_loc := Vector3(
		target_loc.x - fwd_x * hor_d + rgt_x * sh,
		target_loc.y + sin(_cam_pitch) * _cam_dist + (0.28 if camera_mode == "follow" else 1.2),
		target_loc.z - fwd_z * hor_d + rgt_z * sh
	)
	if camera_mode == "follow":
		var rear_open: bool = gs.is_rear_door_open(gs.floor_idx)
		if (gs.player_x < -0.10 or cam_loc.x < -0.15) and (rear_open or gs.player_x < 0.0):
			cam_loc.x = clampf(cam_loc.x, -7.2, GameData.TRAIN_TOTAL_LEN - 2.6)
			if cam_loc.x < -0.15:
				cam_loc.y = clampf(cam_loc.y, dy + 0.45, dy + 8.5)
				cam_loc.z = clampf(cam_loc.z, -6.2, 6.2)
			else:
				cam_loc.y = clampf(cam_loc.y, dy + 0.52, dy + GameData.DECK_HEIGHT - 0.35)
				cam_loc.z = clampf(cam_loc.z, -GameData.CAR_HALF_W + 0.36, GameData.CAR_HALF_W - 0.36)
		else:
			var min_cam_x: float = -6.5 if rear_open else 0.26
			cam_loc.x = clampf(cam_loc.x, min_cam_x, GameData.TRAIN_TOTAL_LEN - 2.6)
			if cam_loc.x >= -0.15:
				cam_loc.y = clampf(cam_loc.y, dy + 0.52, dy + GameData.DECK_HEIGHT - 0.35)
				cam_loc.z = clampf(cam_loc.z, -GameData.CAR_HALF_W + 0.36, GameData.CAR_HALF_W - 0.36)

	var wt: Vector3 = track.local_to_world(target_loc.x, target_loc.y, target_loc.z)
	var wp: Vector3 = track.local_to_world(cam_loc.x, cam_loc.y, cam_loc.z)
	var teleported: bool = _cam_init and _prev_target_loc.distance_to(target_loc) > 1.5
	_prev_target_loc = target_loc
	if not _cam_init or teleported:
		_smooth_target = wt
		_smooth_pos = wp
		_cam_init = true
	else:
		var k: float = 1.0 - exp(-dt * 10.0)
		_smooth_target = _smooth_target.lerp(wt, k)
		_smooth_pos = _smooth_pos.lerp(wp, k)
	camera.global_position = _smooth_pos
	camera.look_at(_smooth_target, Vector3.UP)
	_apply_turb_shake(gs, t)
	_apply_camera_thud(gs)
	_apply_speed_feel(gs, dt, t)


func _apply_speed_feel(gs: GameState, dt: float, t: float) -> void:
	var feel: float = GameState.speed_feel(gs.visual_speed_mps) if gs.started else 0.0
	var exterior: bool = camera_mode == "fulltrain" or camera_mode == "exterior"
	# Exterior / chase / full-train: up to +12 deg at FAST; interior follow / cutaway: subtle +4 deg
	var max_add: float = 12.0 if exterior else 4.0
	# Ease in so 1x stays near base and FAST opens up noticeably
	var want_add: float = max_add * pow(feel, 3.0)
	_speed_fov_add = lerpf(_speed_fov_add, want_add, 1.0 - exp(-dt * 2.2))
	if absf(_speed_fov_add - want_add) < 0.01:
		_speed_fov_add = want_add
	camera.fov = BASE_FOV + _speed_fov_add

	# Subtle high-frequency rail vibration, zero at STOP
	var amp: float = (0.010 + 0.030 * feel) * feel * (1.6 if exterior else 1.0)
	speed_rumble_amp = amp
	if amp <= 0.00005:
		return
	var vx: float = sin(t * 47.0) * 0.6 + sin(t * 71.0 + 1.7) * 0.4
	var vy: float = sin(t * 53.0 + 0.9) * 0.6 + cos(t * 83.0) * 0.4
	camera.global_position += camera.global_transform.basis.x * vx * amp + camera.global_transform.basis.y * vy * amp
	camera.rotate_object_local(Vector3.FORWARD, sin(t * 61.0) * amp * 0.05)


func _apply_turb_shake(gs: GameState, t: float) -> void:
	var turb: float = gs.turb_intensity if gs.started else 0.0
	if turb <= 0.004:
		return
	var is_sev: bool = (gs.turb_severity == "severe")
	var amp_p: float = (0.072 if is_sev else 0.026) if camera_mode == "follow" else ((0.44 if is_sev else 0.16) if camera_mode == "fulltrain" else (0.18 if is_sev else 0.068))
	var amp_r: float = (0.012 if is_sev else 0.005) if camera_mode == "follow" else ((0.016 if is_sev else 0.006) if camera_mode == "fulltrain" else (0.020 if is_sev else 0.008))
	var sx: float = (sin(t * 11.4) * 0.65 + sin(t * 21.8 + 1.2) * 0.35) * amp_p * turb
	var sy: float = (sin(t * 14.2 + 0.7) * 0.60 + cos(t * 24.5) * 0.40) * amp_p * turb
	var sr: float = sin(t * 8.1 + 0.4) * amp_r * turb
	camera.global_position += camera.global_transform.basis.x * sx + camera.global_transform.basis.y * sy
	camera.rotate_object_local(Vector3.FORWARD, sr)


func _apply_camera_thud(gs: GameState) -> void:
	# Crisp micro-thud when a bulkhead slams or the steam vent blasts
	if gs.camera_thud_t <= 0.0:
		return
	var k: float = gs.camera_thud_t / 0.42
	var ph: float = (0.42 - gs.camera_thud_t) * 48.0
	camera.global_position += camera.global_transform.basis.y * sin(ph) * 0.085 * k
	camera.rotate_object_local(Vector3.RIGHT, sin(ph * 0.8) * 0.012 * k)
