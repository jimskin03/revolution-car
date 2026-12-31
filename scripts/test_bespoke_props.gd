extends SceneTree

# Headless verification for all 20 bespoke Snowpiercer-style interior carriage props.
# Verifies existence, .import files, PackedScene loading, grounding at y=0,
# X/Z centering, < 2500 triangles, 0 degenerate triangles, PBR roughness in [0.30, 0.85],
# and restrained emission strength <= 1.8.

const BESPOKE_IDS: Array[String] = [
	# 01 Rear
	"bespoke_coal_brazier",
	"bespoke_tea_samovar",
	# 02 Security
	"bespoke_armory_rack",
	"bespoke_cell_terminal",
	# 03 Residential
	"bespoke_ration_cauldron",
	"bespoke_school_globe",
	# 04 Engineering
	"bespoke_turret_lathe",
	"bespoke_welding_rig",
	# 05 Industrial
	"bespoke_slag_crucible",
	"bespoke_bazaar_stall",
	# 06 Water
	"bespoke_pressure_manifold",
	"bespoke_water_analyzer",
	# 07 Agriculture
	"bespoke_seed_vault_pod",
	"bespoke_pollinator_hive",
	# 08 Medical
	"bespoke_pharmacy_still",
	"bespoke_vitals_cart",
	# 09 Executive
	"bespoke_brass_gramophone",
	"bespoke_council_dossier",
	# 10 Locomotive
	"bespoke_holo_route_table",
	"bespoke_tannoy_stand",
]

var _passed: int = 0
var _failed: int = 0
var _ran: bool = false


func _check(cond: bool, msg: String) -> void:
	if cond:
		_passed += 1
		print("  [PASS] %s" % msg)
	else:
		_failed += 1
		print("  [FAIL] %s" % msg)


func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_run_all()
	return true


func _collect(n: Node, xf: Transform3D, out: Array) -> void:
	var here: Transform3D = xf
	if n is Node3D:
		here = xf * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
		out.append({"mi": n, "xf": here})
	for ch in n.get_children():
		_collect(ch, here, out)


func _vertex_bounds(parts: Array) -> AABB:
	var first: bool = true
	var mn := Vector3.ZERO
	var mx := Vector3.ZERO
	for p in parts:
		var mi: MeshInstance3D = p["mi"]
		var xf: Transform3D = p["xf"]
		for s in range(mi.mesh.get_surface_count()):
			var arr: Array = mi.mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			for v in verts:
				var w: Vector3 = xf * v
				if first:
					mn = w
					mx = w
					first = false
				else:
					mn.x = minf(mn.x, w.x)
					mn.y = minf(mn.y, w.y)
					mn.z = minf(mn.z, w.z)
					mx.x = maxf(mx.x, w.x)
					mx.y = maxf(mx.y, w.y)
					mx.z = maxf(mx.z, w.z)
	return AABB(mn, mx - mn)


func _count_tris_and_mats(parts: Array) -> Dictionary:
	var tris: int = 0
	var degen: int = 0
	var rough_ok: bool = true
	var rough_bad: String = ""
	var emit_ok: bool = true
	var emit_bad: String = ""
	var mat_count: int = 0
	for p in parts:
		var mi: MeshInstance3D = p["mi"]
		var xf: Transform3D = p["xf"]
		for s in range(mi.mesh.get_surface_count()):
			var arr: Array = mi.mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
			if idx.is_empty():
				for i in range(0, verts.size() - 2, 3):
					tris += 1
					var v0: Vector3 = xf * verts[i]
					var v1: Vector3 = xf * verts[i + 1]
					var v2: Vector3 = xf * verts[i + 2]
					if (v1 - v0).cross(v2 - v0).length() < 1e-9:
						degen += 1
			else:
				for i in range(0, idx.size() - 2, 3):
					tris += 1
					var v0: Vector3 = xf * verts[idx[i]]
					var v1: Vector3 = xf * verts[idx[i + 1]]
					var v2: Vector3 = xf * verts[idx[i + 2]]
					if (v1 - v0).cross(v2 - v0).length() < 1e-9:
						degen += 1
			var mat: Material = mi.get_active_material(s)
			if mat == null:
				mat = mi.mesh.surface_get_material(s)
			if mat is BaseMaterial3D:
				mat_count += 1
				var bm: BaseMaterial3D = mat as BaseMaterial3D
				if bm.roughness < 0.299 or bm.roughness > 0.851:
					rough_ok = false
					rough_bad = "%s(%.3f)" % [bm.resource_name, bm.roughness]
				if bm.emission_enabled and bm.emission_energy_multiplier > 1.81:
					emit_ok = false
					emit_bad = "%s(%.3f)" % [bm.resource_name, bm.emission_energy_multiplier]
	return {
		"tris": tris,
		"degen": degen,
		"mat_count": mat_count,
		"rough_ok": rough_ok,
		"rough_bad": rough_bad,
		"emit_ok": emit_ok,
		"emit_bad": emit_bad,
	}


func _run_all() -> void:
	print("=== SUITE: Bespoke Carriage Interior Props (20 GLBs) ===")
	for pid in BESPOKE_IDS:
		var path: String = "res://models/interiors/bespoke/%s.glb" % pid
		var import_path: String = path + ".import"
		_check(FileAccess.file_exists(path), "%s.glb exists" % pid)
		_check(FileAccess.file_exists(import_path), "%s.glb.import exists" % pid)
		_check(ResourceLoader.exists(path), "%s imported in ResourceLoader" % pid)
		var packed: PackedScene = load(path) as PackedScene
		_check(packed != null, "%s loads as PackedScene" % pid)
		if packed == null:
			continue
		var inst: Node3D = packed.instantiate() as Node3D
		root.add_child(inst)
		var parts: Array = []
		_collect(inst, Transform3D.IDENTITY, parts)
		var aabb: AABB = _vertex_bounds(parts)
		var stats: Dictionary = _count_tris_and_mats(parts)
		var cx: float = aabb.position.x + aabb.size.x * 0.5
		var cz: float = aabb.position.z + aabb.size.z * 0.5
		var f: FileAccess = FileAccess.open(path, FileAccess.READ)
		var bytes: int = f.get_length() if f != null else -1
		print("  [INFO] %s: meshes=%d tris=%d degen=%d min_y=%.4f center=(%.4f,%.4f) size=(%.2fx%.2fx%.2f) bytes=%d" % [
			pid, parts.size(), int(stats["tris"]), int(stats["degen"]),
			aabb.position.y, cx, cz, aabb.size.x, aabb.size.y, aabb.size.z, bytes
		])
		_check(parts.size() >= 3, "%s has >= 3 material groups (%d)" % [pid, parts.size()])
		_check(int(stats["tris"]) >= 120 and int(stats["tris"]) < 2500, "%s tri count in [120, 2500) (%d)" % [pid, int(stats["tris"])])
		_check(int(stats["degen"]) == 0, "%s has 0 degenerate triangles" % pid)
		_check(absf(aabb.position.y) < 0.01, "%s grounded at y=0 (min_y=%.4f)" % [pid, aabb.position.y])
		_check(absf(cx) < 0.01 and absf(cz) < 0.01, "%s centered in X/Z (%.4f, %.4f)" % [pid, cx, cz])
		_check(bool(stats["rough_ok"]), "%s PBR roughness in [0.30, 0.85] %s" % [pid, str(stats["rough_bad"])])
		_check(bool(stats["emit_ok"]), "%s emission <= 1.8 %s" % [pid, str(stats["emit_bad"])])
		_check(bytes > 4096 and bytes < 512 * 1024, "%s lightweight GLB (%d B)" % [pid, bytes])
		inst.queue_free()

	print("SUMMARY: passed=%d failed=%d total=%d" % [_passed, _failed, _passed + _failed])
	quit(0 if _failed == 0 else 1)
