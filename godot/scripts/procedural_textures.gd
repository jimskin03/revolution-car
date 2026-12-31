class_name MeridianProceduralTextures
extends RefCounted

# Fast deterministic procedural PBR & particle textures for Godot 4.8 WebGL 2.
# Keeps index.pck small while adding crisp surface micro-detail across terrain,
# scrolling ballast, weathered concrete viaducts, brushed rivet-steel hulls,
# mahogany/walnut wood planks, clinical diamond-tile, woven deck grating,
# armored polar window frost, snowflakes, and steam.

static var _cache: Dictionary = {}


static func _h2(ix: int, iy: int, seed_v: int) -> float:
	var n: int = (ix * 374761393 + iy * 668265263 + seed_v * 1442695041) & 0x7fffffff
	n = ((n ^ (n >> 13)) * 1274126177) & 0x7fffffff
	return float((n ^ (n >> 16)) & 0x7fffffff) / 2147483647.0


static func _vnoise(x: float, y: float, px: int, py: int, seed_v: int) -> float:
	var x0: int = int(floor(x))
	var y0: int = int(floor(y))
	var fx: float = x - float(x0)
	var fy: float = y - float(y0)
	var ux: float = fx * fx * (3.0 - 2.0 * fx)
	var uy: float = fy * fy * (3.0 - 2.0 * fy)
	var wx0: int = ((x0 % px) + px) % px
	var wx1: int = (wx0 + 1) % px
	var wy0: int = ((y0 % py) + py) % py
	var wy1: int = (wy0 + 1) % py
	var a: float = _h2(wx0, wy0, seed_v)
	var b: float = _h2(wx1, wy0, seed_v)
	var c: float = _h2(wx0, wy1, seed_v)
	var d: float = _h2(wx1, wy1, seed_v)
	return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy


static func _fbm(u: float, v: float, bx: int, by: int, octaves: int, seed_v: int) -> float:
	var total: float = 0.0
	var amp: float = 0.5
	var norm: float = 0.0
	var fx: int = bx
	var fy: int = by
	for i in range(octaves):
		total += amp * _vnoise(u * float(fx), v * float(fy), fx, fy, seed_v + i * 37)
		norm += amp
		amp *= 0.5
		fx *= 2
		fy *= 2
	return total / maxf(norm, 0.0001)


static func _normal_from_height(heights: PackedFloat32Array, sz: int, strength: float) -> ImageTexture:
	var img_n := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	for y in range(sz):
		var ym: int = (y - 1 + sz) % sz
		var yp: int = (y + 1) % sz
		for x in range(sz):
			var xm: int = (x - 1 + sz) % sz
			var xp: int = (x + 1) % sz
			var dx: float = (heights[y * sz + xp] - heights[y * sz + xm]) * strength
			var dy: float = (heights[yp * sz + x] - heights[ym * sz + x]) * strength
			var n := Vector3(-dx, -dy, 1.0).normalized()
			img_n.set_pixel(x, y, Color(n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5, 1.0))
	img_n.generate_mipmaps()
	return ImageTexture.create_from_image(img_n)


static func _apply_height_bevel(img_c: Image, heights: PackedFloat32Array, sz: int, amount: float) -> void:
	for y in range(sz):
		var ym: int = (y - 1 + sz) % sz
		var yp: int = (y + 1) % sz
		for x in range(sz):
			var xm: int = (x - 1 + sz) % sz
			var xp: int = (x + 1) % sz
			var bevel: float = (heights[y * sz + xp] - heights[y * sz + xm]) + (heights[yp * sz + x] - heights[ym * sz + x])
			var bm: float = clampf(1.0 - bevel * amount, 0.70, 1.26)
			var c: Color = img_c.get_pixel(x, y)
			img_c.set_pixel(x, y, Color(clampf(c.r * bm, 0.0, 1.0), clampf(c.g * bm, 0.0, 1.0), clampf(c.b * bm, 0.0, 1.0), c.a))


static func get_ballast_textures() -> Dictionary:
	if _cache.has("ballast"):
		return _cache["ballast"]
	var sz: int = 128
	var img_c := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var img_r := Image.create(sz, sz, false, Image.FORMAT_L8)
	for y in range(sz):
		var v: float = float(y) / float(sz)
		var oil: float = exp(-pow((v - 0.5) / 0.14, 2.0)) * 0.42
		var shoulder: float = pow(absf(v - 0.5) * 2.0, 2.1)
		for x in range(sz):
			var u: float = float(x) / float(sz)
			var peb: float = _fbm(u, v, 14, 14, 3, 307)
			var peb_hi: float = _h2(x, y, 311)
			var n_snow: float = _fbm(u, v, 6, 6, 2, 419)
			var snow: float = clampf((n_snow - 0.58) * 2.8 + shoulder * 0.52 - oil * 0.65, 0.0, 1.0)
			var g: float = (0.14 + peb * 0.30 + peb_hi * 0.10) * (1.0 - oil * 0.5)
			var r: float = lerpf(g * 0.94, 0.78, snow)
			var gr: float = lerpf(g, 0.84, snow)
			var bl: float = lerpf(g * 1.12, 0.90, snow)
			img_c.set_pixel(x, y, Color(r, gr, bl, 1.0))
			var rv: float = lerpf(0.84 + (1.0 - peb) * 0.14, 0.92, snow)
			img_r.set_pixel(x, y, Color(rv, rv, rv, 1.0))
	img_c.generate_mipmaps()
	img_r.generate_mipmaps()
	var res := {
		"albedo": ImageTexture.create_from_image(img_c),
		"rough": ImageTexture.create_from_image(img_r),
	}
	_cache["ballast"] = res
	return res


static func get_concrete_textures() -> Dictionary:
	if _cache.has("concrete"):
		return _cache["concrete"]
	var sz: int = 128
	var img_c := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var img_r := Image.create(sz, sz, false, Image.FORMAT_L8)
	var heights := PackedFloat32Array()
	heights.resize(sz * sz)
	for y in range(sz):
		var v: float = float(y) / float(sz)
		var py: int = y % 32
		var h_seam: float = 1.0 if (py == 0 or py == 31) else (0.45 if (py == 1 or py == 30) else 0.0)
		for x in range(sz):
			var u: float = float(x) / float(sz)
			var row_idx: int = y / 32
			var px: int = (x + (row_idx % 2) * 32) % 64
			var v_seam: float = 0.90 if (px == 0 or px == 63) else (0.40 if (px == 1 or px == 62) else 0.0)
			var seam: float = maxf(h_seam, v_seam)
			var base_n: float = _fbm(u, v, 6, 6, 3, 521)
			var micro: float = _fbm(u, v, 20, 20, 2, 577)
			var streak: float = _fbm(u, v, 16, 2, 3, 613)
			var rime: float = clampf((_fbm(u, v, 6, 4, 2, 709) - 0.62) * 2.3, 0.0, 1.0)
			var rust: float = clampf((streak - 0.57) * 2.1, 0.0, 1.0) * (1.0 - rime * 0.6)
			var spall: float = 0.76 if base_n < 0.34 else 1.0
			var r: float = (0.30 + base_n * 0.20 + (micro - 0.5) * 0.06) * spall
			var g: float = (0.34 + base_n * 0.21 + (micro - 0.5) * 0.06) * spall
			var b: float = (0.39 + base_n * 0.22 + (micro - 0.5) * 0.06) * spall
			r = lerpf(r, 0.32, rust * 0.42)
			g = lerpf(g, 0.22, rust * 0.48)
			b = lerpf(b, 0.18, rust * 0.52)
			r = lerpf(r, 0.72, rime * 0.44)
			g = lerpf(g, 0.78, rime * 0.44)
			b = lerpf(b, 0.85, rime * 0.44)
			var s_mul: float = 1.0 - seam * 0.48
			img_c.set_pixel(x, y, Color(r * s_mul, g * s_mul, b * s_mul, 1.0))
			var rv: float = clampf(0.80 + (1.0 - micro) * 0.08 + seam * 0.12 - rime * 0.06, 0.48, 0.98)
			img_r.set_pixel(x, y, Color(rv, rv, rv, 1.0))
			heights[y * sz + x] = clampf(0.62 + (base_n - 0.5) * 0.20 + (micro - 0.5) * 0.12 - (0.14 if spall < 1.0 else 0.0) - seam * 0.46, 0.0, 1.0)
	_apply_height_bevel(img_c, heights, sz, 0.22)
	img_c.generate_mipmaps()
	img_r.generate_mipmaps()
	var res := {
		"albedo": ImageTexture.create_from_image(img_c),
		"normal": _normal_from_height(heights, sz, 0.65),
		"rough": ImageTexture.create_from_image(img_r),
	}
	_cache["concrete"] = res
	return res


static func get_brushed_steel_textures() -> Dictionary:
	if _cache.has("steel"):
		return _cache["steel"]
	var sz: int = 128
	var img_c := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var img_r := Image.create(sz, sz, false, Image.FORMAT_L8)
	var heights := PackedFloat32Array()
	heights.resize(sz * sz)
	for y in range(sz):
		var v: float = float(y) / float(sz)
		var panel_row: int = y / 32
		var py: int = y % 32
		var row_s: float = (_h2(0, y, 1103) - 0.5) * 0.08
		var panel_tint: float = (_h2(panel_row, 3, 1151) - 0.5) * 0.07
		var h_seam: float = 1.0 if (py == 0 or py == 31) else (0.42 if (py == 1 or py == 30) else 0.0)
		for x in range(sz):
			var u: float = float(x) / float(sz)
			var stag_x: int = (x + (panel_row % 2) * 32) % 64
			var v_seam: float = 1.0 if (stag_x == 0 or stag_x == 63) else (0.42 if (stag_x == 1 or stag_x == 62) else 0.0)
			var seam: float = maxf(h_seam, v_seam)
			# Anisotropic horizontal + fine micro-brushed steel grain
			var brush_h: float = _fbm(u, v, 3, 32, 3, 1201)
			var brush_v: float = _fbm(u, v, 18, 6, 2, 1277)
			var frost: float = clampf((_fbm(u, v, 5, 5, 2, 1409) - 0.68) * 2.1, 0.0, 1.0)
			# Dome-headed rivets inset 4 px from staggered armor plate seams every 8 px
			var near_h_rivet_row: bool = (py >= 2 and py <= 6) or (py >= 25 and py <= 29)
			var near_v_rivet_col: bool = (stag_x >= 2 and stag_x <= 6) or (stag_x >= 57 and stag_x <= 61)
			var rivet_dome: float = 0.0
			if near_h_rivet_row:
				var rcx: float = float((stag_x / 8) * 8 + 4)
				var rcy: float = 4.0 if py <= 6 else 27.0
				if stag_x >= 4 and stag_x <= 59:
					var rd: float = Vector2(float(stag_x) - rcx, float(py) - rcy).length() / 2.1
					if rd < 1.0:
						rivet_dome = sqrt(maxf(0.0, 1.0 - rd * rd))
			if rivet_dome <= 0.0 and near_v_rivet_col:
				var vcx: float = 4.0 if stag_x <= 6 else 59.0
				var vcy: float = float((py / 8) * 8 + 4)
				if py >= 6 and py <= 25:
					var vd: float = Vector2(float(stag_x) - vcx, float(py) - vcy).length() / 2.1
					if vd < 1.0:
						rivet_dome = sqrt(maxf(0.0, 1.0 - vd * vd))
			var rivet_collar: float = 1.0 if (rivet_dome > 0.01 and rivet_dome < 0.36) else 0.0
			var base: float = clampf(0.68 + panel_tint + row_s + (brush_h - 0.5) * 0.16 + (brush_v - 0.5) * 0.06 + rivet_dome * 0.14 - rivet_collar * 0.12, 0.24, 0.92)
			base *= (1.0 - seam * 0.48)
			var r: float = lerpf(base * 0.95, 0.80, frost * 0.22)
			var g: float = lerpf(base, 0.85, frost * 0.22)
			var b: float = lerpf(minf(1.0, base * 1.06), 0.90, frost * 0.22)
			img_c.set_pixel(x, y, Color(r, g, b, 1.0))
			var rv: float = clampf(0.32 + (1.0 - brush_h) * 0.20 - rivet_dome * 0.10 + frost * 0.34 + seam * 0.26, 0.18, 0.92)
			img_r.set_pixel(x, y, Color(rv, rv, rv, 1.0))
			heights[y * sz + x] = clampf(0.58 + (brush_h - 0.5) * 0.10 + rivet_dome * 0.36 - rivet_collar * 0.08 - seam * 0.48, 0.0, 1.0)
	_apply_height_bevel(img_c, heights, sz, 0.26)
	img_c.generate_mipmaps()
	img_r.generate_mipmaps()
	var res := {
		"albedo": ImageTexture.create_from_image(img_c),
		"normal": _normal_from_height(heights, sz, 0.72),
		"rough": ImageTexture.create_from_image(img_r),
	}
	_cache["steel"] = res
	return res


static func get_clinical_tile_textures() -> Dictionary:
	if _cache.has("clinical_tile"):
		return _cache["clinical_tile"]
	var sz: int = 128
	var img_c := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var img_r := Image.create(sz, sz, false, Image.FORMAT_L8)
	var heights := PackedFloat32Array()
	heights.resize(sz * sz)
	var tile_sz: int = 16 # 8x8 precision composite diamond-tiles per repeat
	for y in range(sz):
		var v: float = float(y) / float(sz)
		var ty: int = y / tile_sz
		var ly: int = y % tile_sz
		var grout_y: float = 1.0 if (ly == 0 or ly == tile_sz - 1) else (0.35 if (ly == 1 or ly == tile_sz - 2) else 0.0)
		for x in range(sz):
			var u: float = float(x) / float(sz)
			var tx: int = x / tile_sz
			var lx: int = x % tile_sz
			var grout_x: float = 1.0 if (lx == 0 or lx == tile_sz - 1) else (0.35 if (lx == 1 or lx == tile_sz - 2) else 0.0)
			var grout: float = maxf(grout_x, grout_y)
			var tile_var: float = (_h2(tx, ty, 4111) - 0.5) * 0.06
			var sheen_n: float = _fbm(u, v, 10, 10, 2, 4219)
			# Embossed clinical micro-diamond tread inside each tile
			var cu: float = (float(lx) + 0.5) / float(tile_sz) - 0.5
			var cv: float = (float(ly) + 0.5) / float(tile_sz) - 0.5
			var manhattan: float = absf(cu) + absf(cv)
			var inner_diamond: float = 1.0 - smoothstep(0.20, 0.27, absf(manhattan - 0.24))
			var center_pip: float = 1.0 - smoothstep(0.0, 0.13, manhattan)
			var emboss: float = maxf(inner_diamond * 0.55, center_pip * 0.75) * (1.0 - grout)
			var tone: float = clampf(0.68 + tile_var + (sheen_n - 0.5) * 0.07 + emboss * 0.06, 0.42, 0.82)
			var gm: float = 1.0 - grout * 0.46
			var r: float = tone * 0.92 * gm
			var g: float = tone * 0.98 * gm
			var b: float = minf(1.0, tone * 1.01) * gm
			img_c.set_pixel(x, y, Color(r, g, b, 1.0))
			var rv: float = clampf(0.40 + (1.0 - sheen_n) * 0.12 - emboss * 0.06 + grout * 0.36, 0.32, 0.84)
			img_r.set_pixel(x, y, Color(rv, rv, rv, 1.0))
			heights[y * sz + x] = clampf(0.64 + emboss * 0.24 + (sheen_n - 0.5) * 0.05 - grout * 0.50, 0.0, 1.0)
	_apply_height_bevel(img_c, heights, sz, 0.22)
	img_c.generate_mipmaps()
	img_r.generate_mipmaps()
	var res := {
		"albedo": ImageTexture.create_from_image(img_c),
		"normal": _normal_from_height(heights, sz, 0.68),
		"rough": ImageTexture.create_from_image(img_r),
	}
	_cache["clinical_tile"] = res
	return res


static func get_snowflake_texture() -> ImageTexture:
	if _cache.has("snowflake"):
		return _cache["snowflake"]
	var sz: int = 64
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var half: float = float(sz) * 0.5
	for y in range(sz):
		for x in range(sz):
			var dx: float = (float(x) + 0.5 - half) / half
			var dy: float = (float(y) + 0.5 - half) / half
			var dist: float = sqrt(dx * dx + dy * dy)
			if dist >= 1.0:
				img.set_pixel(x, y, Color(1.0, 1.0, 1.0, 0.0))
				continue
			var alpha: float = pow(clampf(1.0 - dist, 0.0, 1.0), 2.15)
			img.set_pixel(x, y, Color(0.92, 0.97, 1.0, alpha))
	var tex := ImageTexture.create_from_image(img)
	_cache["snowflake"] = tex
	return tex


static func get_window_frost_texture() -> ImageTexture:
	if _cache.has("window_frost"):
		return _cache["window_frost"]
	var sz: int = 64
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	for y in range(sz):
		var v: float = (float(y) + 0.5) / float(sz)
		var ey: float = minf(v, 1.0 - v) * 2.0
		for x in range(sz):
			var u: float = (float(x) + 0.5) / float(sz)
			var ex: float = minf(u, 1.0 - u) * 2.0
			var edge_d: float = minf(ex, ey)
			var crystals: float = _fbm(u, v, 8, 8, 3, 5501)
			var rime: float = clampf((1.0 - smoothstep(0.0, 0.28, edge_d)) * (0.65 + crystals * 0.55), 0.0, 1.0)
			var rgb_lift: float = lerpf(0.94, 1.15, rime)
			var alpha_mul: float = lerpf(0.86, 1.45, rime)
			img.set_pixel(x, y, Color(
				clampf(rgb_lift * 0.96, 0.0, 1.0),
				clampf(rgb_lift * 0.99, 0.0, 1.0),
				clampf(rgb_lift * 1.03, 0.0, 1.0),
				clampf(alpha_mul, 0.0, 1.0)
			))
	img.generate_mipmaps()
	var tex := ImageTexture.create_from_image(img)
	_cache["window_frost"] = tex
	return tex


static func get_steam_cloud_texture() -> ImageTexture:
	if _cache.has("steam"):
		return _cache["steam"]
	var sz: int = 128
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var lobes: Array = [
		[0.50, 0.50, 0.34, 0.42],
		[0.36, 0.46, 0.25, 0.34],
		[0.64, 0.46, 0.24, 0.34],
		[0.49, 0.36, 0.23, 0.38],
		[0.32, 0.57, 0.20, 0.25],
		[0.68, 0.58, 0.21, 0.25],
		[0.50, 0.62, 0.26, 0.29],
	]
	for y in range(sz):
		var vy: float = (float(y) + 0.5) / float(sz)
		for x in range(sz):
			var vx: float = (float(x) + 0.5) / float(sz)
			var a_sum: float = 0.0
			var bright_sum: float = 0.0
			for lb in lobes:
				var d: float = Vector2(vx - float(lb[0]), vy - float(lb[1])).length() / float(lb[2])
				if d < 1.0:
					var w: float = (1.0 - d)
					w = w * w * float(lb[3])
					a_sum = 1.0 - (1.0 - a_sum) * (1.0 - w)
					var shade: float = 0.98 if float(lb[1]) < 0.49 else 0.80
					bright_sum += w * shade
			if a_sum <= 0.004:
				img.set_pixel(x, y, Color(1.0, 1.0, 1.0, 0.0))
			else:
				var b: float = clampf(bright_sum / maxf(a_sum, 0.05), 0.72, 1.0)
				img.set_pixel(x, y, Color(b * 0.96, b * 0.98, minf(1.0, b * 1.03), clampf(a_sum * 1.25, 0.0, 1.0)))
	var tex := ImageTexture.create_from_image(img)
	_cache["steam"] = tex
	return tex


static func get_wood_planks_textures() -> Dictionary:
	if _cache.has("wood_planks"):
		return _cache["wood_planks"]
	var sz: int = 128
	var img_c := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var img_r := Image.create(sz, sz, false, Image.FORMAT_L8)
	var heights := PackedFloat32Array()
	heights.resize(sz * sz)
	var plank_h: int = 16 # 8 precision tongue-and-groove mahogany/walnut planks across v
	for y in range(sz):
		var row: int = y / plank_h
		var ry: int = y % plank_h
		var v: float = float(y) / float(sz)
		var row_tint: float = (_h2(row, 17, 2003) - 0.5) * 0.16
		var joint_a: int = (row * 47 + 19) % sz
		var joint_b: int = (joint_a + sz / 2 + (row % 3) * 7) % sz
		var h_seam: float = 1.0 if (ry == 0 or ry == plank_h - 1) else (0.58 if (ry == 1 or ry == plank_h - 2) else 0.0)
		for x in range(sz):
			var u: float = float(x) / float(sz)
			var dx_a: int = absi(x - joint_a)
			if dx_a > sz / 2:
				dx_a = sz - dx_a
			var dx_b: int = absi(x - joint_b)
			if dx_b > sz / 2:
				dx_b = sz - dx_b
			var dx_j: int = mini(dx_a, dx_b)
			var v_seam: float = 1.0 if dx_j == 0 else (0.65 if dx_j == 1 else (0.25 if dx_j == 2 else 0.0))
			var seam: float = maxf(h_seam, v_seam)
			# Subtle brass/hardwood dowel pins flanking each butt joint
			var dowel: float = 0.0
			if (dx_j >= 3 and dx_j <= 5) and (ry == 4 or ry == plank_h - 5):
				var dd: float = Vector2(float(dx_j - 4), 0.0).length()
				dowel = clampf(1.0 - dd * 0.65, 0.0, 1.0)
			# Multi-scale longitudinal fiber grain, cathedral growth rings & fine vessel pores
			var seg_id: int = 1 if (x > joint_a and x <= joint_b) else 0
			var grain: float = _fbm(u, v + float(row) * 0.31 + float(seg_id) * 0.17, 2, 22, 3, 2111 + row * 19 + seg_id * 7)
			var pores: float = _fbm(u, v, 4, 48, 2, 2333 + row * 11)
			var ring: float = 0.5 + 0.5 * sin((v * 34.0 + grain * 5.2) * PI)
			var pore_dip: float = clampf((0.40 - pores) * 2.0, 0.0, 0.22)
			var tone: float = clampf(0.45 + row_tint + (grain - 0.5) * 0.22 + (ring - 0.5) * 0.11 - pore_dip * 0.35 + dowel * 0.08, 0.18, 0.74)
			var r: float = clampf(tone * 1.16, 0.0, 1.0)
			var g: float = clampf(tone * 0.78, 0.0, 1.0)
			var b: float = clampf(tone * 0.50, 0.0, 1.0)
			var sm: float = 1.0 - seam * 0.66
			img_c.set_pixel(x, y, Color(r * sm, g * sm, b * sm, 1.0))
			var rv: float = clampf(0.40 + (1.0 - grain) * 0.16 + ring * 0.07 + pore_dip * 0.28 + seam * 0.28, 0.38, 0.76)
			img_r.set_pixel(x, y, Color(rv, rv, rv, 1.0))
			heights[y * sz + x] = clampf(0.76 + (grain - 0.5) * 0.15 + (ring - 0.5) * 0.06 - pore_dip * 0.25 + dowel * 0.06 - seam * 0.68, 0.0, 1.0)
	_apply_height_bevel(img_c, heights, sz, 0.28)
	img_c.generate_mipmaps()
	img_r.generate_mipmaps()
	var res := {
		"albedo": ImageTexture.create_from_image(img_c),
		"normal": _normal_from_height(heights, sz, 0.70),
		"rough": ImageTexture.create_from_image(img_r),
	}
	_cache["wood_planks"] = res
	return res


static func get_deck_grate_textures() -> Dictionary:
	if _cache.has("deck_grate"):
		return _cache["deck_grate"]
	var sz: int = 128
	var img_c := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var img_r := Image.create(sz, sz, false, Image.FORMAT_L8)
	var heights := PackedFloat32Array()
	heights.resize(sz * sz)
	for y in range(sz):
		var v: float = float(y) / float(sz)
		var py: int = y % 32
		var h_seam: float = 1.0 if (py == 0 or py == 31) else 0.0
		var h_border: bool = (py >= 1 and py <= 3) or (py >= 28 and py <= 30)
		for x in range(sz):
			var u: float = float(x) / float(sz)
			var px: int = x % 32
			var v_seam: float = 1.0 if (px == 0 or px == 31) else 0.0
			var v_border: bool = (px >= 1 and px <= 3) or (px >= 28 and px <= 30)
			var seam: float = maxf(h_seam, v_seam)
			var frame_band: bool = (h_border or v_border) and seam < 0.5
			var wear: float = _fbm(u, v, 8, 8, 3, 3001)
			# Woven orthogonal bearing/cross bars + alternating diamond anti-slip lugs
			var gx: int = x % 8
			var gy: int = y % 8
			var cx: int = x / 8
			var cy: int = y / 8
			var bar_u: bool = (gx >= 2 and gx <= 5)
			var bar_v: bool = (gy >= 2 and gy <= 5)
			var weave_top_u: bool = ((cx + cy) % 2) == 0
			var bar_h: float = 0.0
			var aperture: float = 0.0
			if frame_band:
				bar_h = 0.78
				# Corner hex bolts on each 32x32 deck plate
				if (px == 2 or px == 29) and (py == 2 or py == 29):
					bar_h = 0.94
			elif bar_u and bar_v:
				# Woven intersection crest with embossed diamond tread lug
				var fx: float = (float(gx) - 3.5) / 2.2
				var fy: float = (float(gy) - 3.5) / 2.2
				var lug: float = clampf(1.0 - (absf(fx) + absf(fy)) * 0.75, 0.0, 1.0)
				bar_h = (0.76 if weave_top_u else 0.68) + lug * 0.18
			elif bar_u:
				var prof_u: float = 1.0 - absf(float(gx) - 3.5) / 2.4
				bar_h = (0.68 if weave_top_u else 0.54) + prof_u * 0.10
			elif bar_v:
				var prof_v: float = 1.0 - absf(float(gy) - 3.5) / 2.4
				bar_h = (0.54 if weave_top_u else 0.68) + prof_v * 0.10
			else:
				# Deep occluded woven-grate drainage slot
				bar_h = 0.14
				aperture = 1.0
			var base: float = clampf(0.18 + bar_h * 0.36 + (wear - 0.5) * 0.12 - aperture * 0.10, 0.08, 0.62)
			var sm: float = 1.0 - seam * 0.60
			img_c.set_pixel(x, y, Color(base * 0.91 * sm, base * 0.98 * sm, minf(1.0, base * 1.08) * sm, 1.0))
			var rv: float = clampf(0.64 - bar_h * 0.30 + aperture * 0.22 + (1.0 - wear) * 0.08 + seam * 0.18, 0.30, 0.86)
			img_r.set_pixel(x, y, Color(rv, rv, rv, 1.0))
			heights[y * sz + x] = clampf(bar_h + (wear - 0.5) * 0.06 - seam * 0.42, 0.0, 1.0)
	_apply_height_bevel(img_c, heights, sz, 0.28)
	img_c.generate_mipmaps()
	img_r.generate_mipmaps()
	var res := {
		"albedo": ImageTexture.create_from_image(img_c),
		"normal": _normal_from_height(heights, sz, 0.75),
		"rough": ImageTexture.create_from_image(img_r),
	}
	_cache["deck_grate"] = res
	return res
