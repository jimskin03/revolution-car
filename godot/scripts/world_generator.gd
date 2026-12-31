class_name MeridianWorldGenerator
extends Node3D

# Endless Snowpiercer glacial rail corridor across 7 continents with dynamic sculpted
# canyon terrain, viaducts, avalanche tunnels, Cycles-baked & procedural collapsed ruins,
# post-apocalyptic weathering shaders, rubble debris fields, valley mist, and turbulence VFX.

const RIBBON_SEGS: int = 160
const RIBBON_U_MIN: float = -860.0
const RIBBON_U_MAX: float = 1540.0
const TERRAIN_SEGS_U: int = 144
const TERRAIN_SEGS_Z: int = 28
const TERRAIN_HALF_W: float = 1800.0

const SLEEPER_COUNT: int = 540
const PIER_COUNT: int = 72
const ICICLE_COUNT: int = 160
const CATENARY_COUNT: int = 84
const RETAINING_COUNT: int = 88
const PYLON_COUNT: int = 16
const TUNNEL_ARCH_COUNT: int = 34
const GANTRY_COUNT: int = 18
const PROP_SPAN_X: float = 2300.0
# Eight ruin groups along the span (~288 m apart), alternating sides, plus near-track roadside wrecks.
const CLUSTER_COUNT: int = 8
const CLUSTER_DEBRIS: int = 11
const ROADSIDE_CLUSTER_COUNT: int = 10
const MILEPOST_COUNT: int = 24
const GROUND_DRIFT_COUNT: int = 44
const VALLEY_MIST_COUNT: int = 36
const MAX_RUBBLE_PER_CONTINENT: int = 120

const CONTINENT_PROP_POOLS: Dictionary = {
	"europe": [
		"proc_collapsed_tower", "proc_gutted_shell", "ruined_tower",
		"apoc_ruined_apartment", "apoc_ruined_factory", "apoc_highway_pileup",
		"apoc_frozen_billboard", "apoc_derailed_tanker",
		"cc0_building_a", "cc0_building_b", "cc0_building_c",
		"cc0_gothic_tower", "cc0_castle_base", "apoc_broken_overpass",
		"cc0_stone_arch_bridge", "cc0_bridge_stone", "cc0_ruined_column",
		"cc0_snow_bunker", "cc0_abandoned_carriage", "alpine_peak",
		"pine_cluster", "cc0_snow_pine_a", "cc0_snow_pine_b", "cc0_pylon_light",
		"hq_power_tower",
		"llscenes_frozen_pipe_gantry", "llscenes_frozen_containers",
	],
	"asia": [
		"apoc_ruined_skyscraper", "proc_fallen_skyscraper", "proc_collapsed_tower",
		"apoc_ruined_apartment", "apoc_ruined_factory", "apoc_highway_pileup",
		"apoc_frozen_billboard",
		"proc_gutted_shell", "cc0_skyscraper_a", "cc0_skyscraper_b", "cc0_skyscraper_c",
		"apoc_broken_overpass", "cc0_crane", "apoc_wrecked_ship", "cc0_cargo_ship_a",
		"cc0_container_a", "cc0_container_b", "cc0_gothic_tower", "apoc_volcanic_crag",
		"alpine_peak", "pine_cluster", "cc0_snow_pine_a", "cc0_pylon_light",
		"hq_power_tower",
		"llscenes_frozen_containers", "llscenes_frozen_storage_tanks",
		"llscenes_frozen_pipe_gantry",
	],
	"africa": [
		"proc_ruined_temple_terrace", "cc0_obelisk", "cc0_ruin_column_tall",
		"apoc_ruined_factory", "apoc_highway_pileup",
		"cc0_ruined_column", "proc_collapsed_tower", "proc_gutted_shell",
		"cc0_factory_a", "cc0_silo_large", "cc0_silo_small", "cc0_water_tower",
		"cc0_crane", "apoc_broken_overpass", "cc0_mesa_tall", "cc0_red_rock",
		"cc0_cliff_large", "cc0_acacia_dead", "cc0_tree_skeleton",
		"llscenes_frozen_silo_conveyor", "llscenes_frozen_storage_tanks",
	],
	"north_america": [
		"apoc_ruined_skyscraper", "proc_fallen_skyscraper", "proc_collapsed_tower",
		"apoc_ruined_apartment", "apoc_ruined_factory", "apoc_highway_pileup",
		"apoc_frozen_billboard", "apoc_derailed_tanker",
		"proc_gutted_shell", "cc0_skyscraper_a", "cc0_skyscraper_b",
		"apoc_broken_overpass", "cc0_road_bridge", "cc0_bridge_pillar",
		"cc0_highway_sign", "cc0_house_a", "cc0_house_b", "cc0_house_c",
		"cc0_factory_a", "cc0_silo_large", "cc0_water_tower", "cc0_abandoned_carriage",
		"pine_cluster", "cc0_snow_pine_b", "cc0_pylon_light",
		"hq_power_tower",
		"llscenes_frozen_containers", "llscenes_frozen_silo_conveyor",
		"llscenes_frozen_storage_tanks", "llscenes_frozen_pipe_gantry",
	],
	"south_america": [
		"proc_ruined_temple_terrace", "proc_collapsed_tower", "proc_gutted_shell",
		"apoc_ruined_apartment", "apoc_highway_pileup",
		"ruined_tower", "cc0_building_c", "cc0_house_b", "cc0_terrace_steps",
		"cc0_ruined_column", "cc0_stone_arch_bridge", "cc0_bridge_stone",
		"apoc_broken_overpass", "alpine_peak", "apoc_volcanic_crag", "cc0_mesa_tall",
		"cc0_cliff_large", "cc0_tree_skeleton", "pine_cluster", "cc0_palm_tall",
		"hq_power_tower",
		"llscenes_frozen_silo_conveyor", "llscenes_frozen_pipe_gantry",
	],
	"oceania": [
		"apoc_wrecked_ship", "cc0_shipwreck", "cc0_cargo_ship_a", "cc0_cargo_ship_b",
		"apoc_ruined_apartment", "apoc_ruined_factory", "apoc_highway_pileup",
		"cc0_harbour_dock", "apoc_ruined_skyscraper", "proc_fallen_skyscraper",
		"proc_collapsed_tower", "proc_collapsed_dome_hab", "cc0_skyscraper_c",
		"cc0_building_b", "cc0_crane", "cc0_container_a", "cc0_container_b",
		"apoc_broken_overpass", "cc0_water_tower", "cc0_silo_small",
		"cc0_red_rock", "cc0_mesa_tall", "cc0_cliff_large", "ice_spire",
		"hq_power_tower",
		"llscenes_frozen_containers", "llscenes_frozen_storage_tanks",
	],
	"antarctica": [
		"proc_collapsed_dome_hab", "cc0_research_dome", "cc0_satellite_dish",
		"apoc_ruined_factory", "apoc_derailed_tanker",
		"cc0_snow_bunker", "ruined_tower", "proc_gutted_shell", "apoc_wrecked_ship",
		"cc0_shipwreck", "cc0_crane", "cc0_container_a", "ice_spire",
		"cc0_ice_crystal", "apoc_volcanic_crag", "alpine_peak",
		"cc0_cliff_large", "cc0_snow_pile",
		"llscenes_frozen_containers", "llscenes_frozen_silo_conveyor",
	],
}

# Near-track roadside convoy & evacuation wreck pools (30-88 m from rails)
const CONTINENT_ROADSIDE_POOLS: Dictionary = {
	"europe": [
		"apoc_abandoned_car", "apoc_abandoned_suv", "apoc_abandoned_bus",
		"apoc_abandoned_truck", "apoc_evac_checkpoint", "apoc_frozen_billboard",
	],
	"asia": [
		"apoc_abandoned_car", "apoc_abandoned_bus", "apoc_abandoned_truck",
		"apoc_abandoned_suv", "apoc_frozen_billboard", "apoc_derailed_tanker",
	],
	"africa": [
		"apoc_abandoned_suv", "apoc_abandoned_truck", "apoc_abandoned_car",
		"apoc_evac_checkpoint",
	],
	"north_america": [
		"apoc_abandoned_car", "apoc_abandoned_suv", "apoc_abandoned_truck",
		"apoc_abandoned_bus", "apoc_frozen_billboard", "apoc_evac_checkpoint",
		"apoc_derailed_tanker",
	],
	"south_america": [
		"apoc_abandoned_suv", "apoc_abandoned_bus", "apoc_abandoned_car",
		"apoc_abandoned_truck", "apoc_evac_checkpoint",
	],
	"oceania": [
		"apoc_abandoned_suv", "apoc_abandoned_car", "apoc_abandoned_truck",
		"apoc_frozen_billboard",
	],
	"antarctica": [
		"apoc_abandoned_suv", "apoc_abandoned_truck", "apoc_derailed_tanker",
		"apoc_evac_checkpoint",
	],
}

const PROP_HEIGHT_RANGE: Dictionary = {
	# LLScenes (LLLab) industrial props, extracted from DL3DV scenes and snow-weathered.
	# Heights are kept near native scale so the wide footprints (10-27 m) stay modest.
	"llscenes_frozen_containers": [4.0, 5.6],
	"llscenes_frozen_silo_conveyor": [15.0, 19.0],
	"llscenes_frozen_storage_tanks": [8.5, 11.0],
	"llscenes_frozen_pipe_gantry": [8.0, 10.5],
	# Google Colab HQ assets
	"hq_power_tower": [34.0, 56.0],
	# Google Colab-generated Malaysian post-apocalyptic landmarks (Asia only)
	"my_petronas_twins": [58.0, 86.0],
	"my_kl_tower": [52.0, 78.0],
	"my_merdeka_118": [68.0, 102.0],
	"my_menara_warisan": [18.0, 28.0], # Already toppled horizontally across snowdrifts
	# Procedural collapsed & fallen ruin archetypes
	"proc_collapsed_tower": [28.0, 48.0],
	"proc_fallen_skyscraper": [14.0, 22.0], # Already toppled ~78 deg; spans ~38-58m wide
	"proc_gutted_shell": [20.0, 36.0],
	"proc_collapsed_dome_hab": [14.0, 24.0],
	"proc_ruined_temple_terrace": [16.0, 28.0],
	# Cycles-AO-baked & Blender 5.3.1 apocalypse GLBs
	"apoc_abandoned_car": [1.55, 1.85],
	"apoc_abandoned_suv": [2.25, 2.65],
	"apoc_abandoned_truck": [3.85, 4.45],
	"apoc_abandoned_bus": [3.15, 3.65],
	"apoc_ruined_apartment": [24.0, 34.0],
	"apoc_ruined_factory": [15.5, 21.5],
	"apoc_highway_pileup": [12.5, 17.5],
	"apoc_derailed_tanker": [3.75, 4.35],
	"apoc_evac_checkpoint": [4.2, 5.2],
	"apoc_frozen_billboard": [10.5, 13.5],
	"apoc_ruined_skyscraper": [42.0, 74.0],
	"apoc_broken_overpass": [12.0, 20.0],
	"apoc_wrecked_ship": [14.0, 24.0],
	"apoc_volcanic_crag": [28.0, 62.0],
	"ruined_tower": [24.0, 42.0],
	"ice_spire": [22.0, 50.0],
	"alpine_peak": [42.0, 86.0],
	"pine_cluster": [13.0, 25.0],
	# CC0 props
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

# LLScenes industrial props: kept upright and seated with only a shallow sink.
const LLSCENES_INDUSTRIAL_PROPS: Array[String] = [
	"llscenes_frozen_containers", "llscenes_frozen_silo_conveyor",
	"llscenes_frozen_storage_tanks", "llscenes_frozen_pipe_gantry",
]

# Abandoned vehicles & rail wrecks seated to conform to snowbanks
const VEHICLE_PROPS: Array[String] = [
	"apoc_abandoned_car", "apoc_abandoned_suv",
	"apoc_abandoned_truck", "apoc_abandoned_bus",
	"apoc_derailed_tanker",
]

# Props excluded from procedural building window grid cutouts
const NO_PROC_WINDOW_PROPS: Array[String] = [
	"apoc_highway_pileup", "apoc_abandoned_car", "apoc_abandoned_suv",
	"apoc_abandoned_truck", "apoc_abandoned_bus", "apoc_derailed_tanker",
	"apoc_evac_checkpoint", "apoc_frozen_billboard",
]

const BUILDING_PROPS: Array[String] = [
	"my_petronas_twins", "my_kl_tower", "my_merdeka_118", "my_menara_warisan",
	"proc_collapsed_tower", "proc_fallen_skyscraper", "proc_gutted_shell",
	"proc_collapsed_dome_hab", "proc_ruined_temple_terrace",
	"apoc_ruined_skyscraper", "apoc_ruined_apartment", "apoc_ruined_factory",
	"ruined_tower",
	"cc0_building_a", "cc0_building_b", "cc0_building_c",
	"cc0_skyscraper_a", "cc0_skyscraper_b", "cc0_skyscraper_c",
	"cc0_house_a", "cc0_house_b", "cc0_house_c",
	"cc0_factory_a", "cc0_gothic_tower", "cc0_castle_base",
	"cc0_silo_large", "cc0_silo_small", "cc0_research_dome",
	"cc0_snow_bunker", "cc0_obelisk", "cc0_ruin_column_tall",
	"cc0_ruined_column", "cc0_terrace_steps",
]

const CC0_DECAY_BUILDINGS: Array[String] = [
	"cc0_building_a", "cc0_building_b", "cc0_building_c",
	"cc0_skyscraper_a", "cc0_skyscraper_b", "cc0_skyscraper_c",
	"cc0_house_a", "cc0_house_b", "cc0_house_c",
	"cc0_factory_a", "cc0_gothic_tower", "cc0_castle_base",
	"cc0_silo_large", "cc0_silo_small", "cc0_water_tower",
	"cc0_research_dome", "cc0_snow_bunker",
]

const INFRA_PROPS: Array[String] = [
	"hq_power_tower",
	"llscenes_frozen_containers", "llscenes_frozen_silo_conveyor",
	"llscenes_frozen_storage_tanks", "llscenes_frozen_pipe_gantry",
	"apoc_broken_overpass", "apoc_highway_pileup", "apoc_wrecked_ship",
	"apoc_evac_checkpoint", "apoc_frozen_billboard",
	"cc0_water_tower", "cc0_crane", "cc0_pylon_light",
	"cc0_highway_sign", "cc0_road_bridge", "cc0_bridge_pillar",
	"cc0_stone_arch_bridge", "cc0_bridge_stone", "cc0_abandoned_carriage",
	"cc0_broken_track", "cc0_cargo_ship_a", "cc0_cargo_ship_b",
	"cc0_shipwreck", "cc0_harbour_dock", "cc0_container_a", "cc0_container_b",
	"cc0_satellite_dish",
]

const CONTINENT_TINTS: Dictionary = {
	"europe": Color(0.50, 0.56, 0.64),
	"asia": Color(0.46, 0.52, 0.58),
	"africa": Color(0.60, 0.54, 0.46),
	"north_america": Color(0.48, 0.55, 0.62),
	"south_america": Color(0.49, 0.56, 0.58),
	"oceania": Color(0.58, 0.51, 0.47),
	"antarctica": Color(0.52, 0.64, 0.72),
}

const CONTINENT_TERRAIN_PALETTES: Dictionary = {
	"europe": [Color(0.84, 0.89, 0.95), Color(0.56, 0.66, 0.76), Color(0.28, 0.34, 0.41), Color(0.48, 0.54, 0.62), Color(0.26, 0.40, 0.52), Color(0.42, 0.56, 0.68)],
	"asia": [Color(0.82, 0.86, 0.92), Color(0.50, 0.60, 0.72), Color(0.22, 0.25, 0.30), Color(0.40, 0.44, 0.52), Color(0.24, 0.36, 0.48), Color(0.38, 0.52, 0.64)],
	"africa": [Color(0.84, 0.79, 0.72), Color(0.62, 0.56, 0.50), Color(0.36, 0.30, 0.25), Color(0.58, 0.50, 0.42), Color(0.38, 0.46, 0.52), Color(0.58, 0.64, 0.68)],
	"north_america": [Color(0.82, 0.88, 0.94), Color(0.50, 0.62, 0.74), Color(0.24, 0.30, 0.38), Color(0.42, 0.49, 0.58), Color(0.22, 0.36, 0.48), Color(0.36, 0.52, 0.66)],
	"south_america": [Color(0.84, 0.88, 0.90), Color(0.52, 0.64, 0.68), Color(0.26, 0.32, 0.34), Color(0.46, 0.52, 0.54), Color(0.22, 0.44, 0.50), Color(0.38, 0.60, 0.66)],
	"oceania": [Color(0.82, 0.74, 0.68), Color(0.60, 0.50, 0.46), Color(0.36, 0.24, 0.22), Color(0.58, 0.40, 0.34), Color(0.36, 0.44, 0.52), Color(0.56, 0.60, 0.66)],
	"antarctica": [Color(0.88, 0.93, 0.98), Color(0.54, 0.70, 0.82), Color(0.22, 0.36, 0.48), Color(0.44, 0.62, 0.76), Color(0.18, 0.44, 0.58), Color(0.36, 0.68, 0.80)],
}

const TURB_BOULDER_COUNT: int = 30
const TURB_PLUME_COUNT: int = 16

var _sky_pivot: Node3D
var _far_cyl: MeshInstance3D
var _far_mat: ShaderMaterial
var _ridge_mat: ShaderMaterial
var _ridge_spins: Array[Node3D] = []
var _ridge_rates: Array[float] = []
var _far_tex_cache: Dictionary = {}
var _last_far_biome: String = ""

# Avalanche Tunnel (route sector "trestle_gorge") twin flanking mountain walls + alpine backdrop
const AVALANCHE_SEG_LEN: float = 96.0
const AVALANCHE_SLOTS_PER_SIDE: int = 28
const AVALANCHE_SINK_M: float = 420.0
var _avalanche_mtns: Array[Node3D] = [] # each slot holds "a" and "b" variant children
var _avalanche_far_tex: Texture2D = null
var _avalanche_backdrop_on: bool = false
var _avalanche_applied_far: String = ""

# Spiral Descent (route sector "spiral_descent") alpine massif + stone-arched viaduct
const SPIRAL_PIER_STEP: float = 19.0
const SPIRAL_PIER_START_S: float = 3520.0
const SPIRAL_PIER_END_S: float = 4560.0
const SPIRAL_PORTAL_MIN_S: float = 3630.0
const SPIRAL_PORTAL_MAX_S: float = 3740.0
const SPIRAL_PIER_MAX: int = 64
const SPIRAL_PORTAL_MAX: int = 12
var _spiral_massif_root: Node3D = null
var _spiral_piers_mm: MultiMeshInstance3D = null
var _spiral_portals_mm: MultiMeshInstance3D = null
var _spiral_active_piers: int = 0
var _spiral_active_portals: int = 0

var _terrain_left_mi: MeshInstance3D
var _terrain_right_mi: MeshInstance3D
var _terrain_left_mesh: ArrayMesh
var _terrain_right_mesh: ArrayMesh
var _terrain_mat: ShaderMaterial
var _ballast_mi: MeshInstance3D
var _ballast_mesh: ArrayMesh
var _rails_mi: MeshInstance3D
var _rails_mesh: ArrayMesh
var _girders_mi: MeshInstance3D
var _girders_mesh: ArrayMesh
var _catenary_cables_mi: MeshInstance3D
var _catenary_cables_mesh: ArrayMesh
var _susp_cables_mi: MeshInstance3D
var _susp_cables_mesh: ArrayMesh
var _chasm_mat: ShaderMaterial

var _sleepers_mm: MultiMeshInstance3D
var _piers_mm: MultiMeshInstance3D
var _icicles_mm: MultiMeshInstance3D
var _catenary_mm: MultiMeshInstance3D
var _catenary_seeds: Array[Dictionary] = []
var _retaining_mm: MultiMeshInstance3D
var _retaining_seeds: Array[float] = []
var _mileposts_mm: MultiMeshInstance3D
var _milepost_seeds: Array[float] = []
var _ground_drift_mm: MultiMeshInstance3D
var _ground_drift_mat: StandardMaterial3D
var _ground_drift_slots: Array[Dictionary] = []

var _bridge_pylons: Array[Node3D] = []
var _truss_spans: Array[Node3D] = []
var _tunnel_arches: Array[Node3D] = []
var _gantries: Array[Node3D] = []
var _gantry_meta: Array[Dictionary] = []

var _prop_root: Node3D
var _continent_prop_groups: Dictionary = {} # continent_id -> Node3D
var _continent_mm_data: Dictionary = {} # continent_id -> Array[Dictionary] {parts, slots}
var _continent_rubble_mm: Dictionary = {} # continent_id -> MultiMesh
var _continent_rubble_slots: Dictionary = {} # continent_id -> Array[Dictionary]
var _continent_prop_mats: Dictionary = {} # continent_id -> Array[ShaderMaterial]
var _apoc_prop_shader: Shader
var _rubble_cluster_mesh: ArrayMesh
var _last_prop_biome: String = ""
var _landmarks: Dictionary = {}
var _asia_malaysia_landmark: Node3D
# Wide sparsely scattered far-horizon continent cities (~1.1-1.2 km wide, opposite monuments on +Z)
const WIDE_CITY_DIST_Z: float = 420.0
const WIDE_CITY_MIN_CLEARANCE: float = 90.0
var _wide_cities: Dictionary = {} # continent_id -> Node3D
var _wide_city_meta: Dictionary = {} # continent_id -> {half_x, half_z, height}
var _wide_city_mats: Dictionary = {} # continent_id -> Array[Dictionary] {mat, base_col}

var _ground_base_color: Color = Color8(136, 156, 176)
var _ground_mid_color: Color = Color8(88, 108, 128)
var _ground_dark_color: Color = Color8(38, 50, 64)
var _active_relief_from: String = "europe"
var _active_relief_to: String = "europe"
var _active_relief_k: float = 0.0

# Low drifting valley mist across ruined city valleys
var _valley_mist_mm: MultiMeshInstance3D
var _valley_mist_mat: StandardMaterial3D
var _valley_mist_slots: Array[Dictionary] = []

# Window-visible turbulence VFX pool (zero extra lights)
var _turb_group: Node3D
var _turb_boulders: Array[Dictionary] = []
var _turb_boulder_mat: StandardMaterial3D
var _turb_plumes: Array[Dictionary] = []
var _turb_plume_mat: StandardMaterial3D

var _spindrift_tex: Texture2D
var _shared_apoc_mats: Dictionary = {}
var _active_cat_collapse: bool = false
var _active_cat_rate: float = 0.0
var _active_cat_time: float = 0.0
var _active_cat_focus_x: float = 90.0
var _active_cat_radius: float = 260.0
var _last_prop_t: float = -1.0
var _cat_dt: float = 0.016
var _collapses_dirty: bool = false

# Pre-allocated mesh rebuild buffers (eliminates per-frame heap/append churn)
var _last_mesh_scroll_s: float = -1e9
var _last_mesh_from: String = ""
var _last_mesh_to: String = ""
var _last_mesh_k: float = -1.0
var _bal_verts := PackedVector3Array()
var _bal_norms := PackedVector3Array()
var _bal_uvs := PackedVector2Array()
var _bal_idxs := PackedInt32Array()
var _bal_arrays: Array = []
var _cab_verts := PackedVector3Array()
var _cab_norms := PackedVector3Array()
var _cab_uvs := PackedVector2Array()
var _cab_idxs := PackedInt32Array()
var _cab_arrays: Array = []
var _susp_verts := PackedVector3Array()
var _susp_norms := PackedVector3Array()
var _susp_uvs := PackedVector2Array()
var _susp_idxs := PackedInt32Array()
var _susp_arrays: Array = []
var _rail_verts := PackedVector3Array()
var _rail_norms := PackedVector3Array()
var _rail_uvs := PackedVector2Array()
var _rail_idxs := PackedInt32Array()
var _rail_arrays: Array = []
var _gird_verts := PackedVector3Array()
var _gird_norms := PackedVector3Array()
var _gird_uvs := PackedVector2Array()
var _gird_arrays: Array = []
var _terr_l_verts := PackedVector3Array()
var _terr_l_norms := PackedVector3Array()
var _terr_l_cols := PackedColorArray()
var _terr_l_uvs := PackedVector2Array()
var _terr_r_verts := PackedVector3Array()
var _terr_r_norms := PackedVector3Array()
var _terr_r_cols := PackedColorArray()
var _terr_r_uvs := PackedVector2Array()
var _terr_idxs := PackedInt32Array()
var _terr_arrays: Array = []
var _terr_h_grid := PackedFloat32Array()
var _terr_px := PackedFloat32Array()
var _terr_py := PackedFloat32Array()
var _terr_pz := PackedFloat32Array()
var _terr_rx := PackedFloat32Array()
var _terr_rz := PackedFloat32Array()
var _terr_max_z := PackedFloat32Array()
var _terr_tz_pow := PackedFloat32Array()


func _seeded(n: float) -> float:
	var x: float = sin(n * 127.1 + 311.7) * 43758.5453123
	return x - floor(x)


func _prop_category(prop_id: String) -> String:
	if prop_id in VEHICLE_PROPS:
		return "vehicle"
	if prop_id in BUILDING_PROPS:
		return "building"
	if prop_id in INFRA_PROPS:
		return "infra"
	return "nature"


# bury fraction of the leaned height, and the maximum slope tilt in radians.
func _prop_seat(prop_id: String, cat: String, collapse_state: int) -> Vector2:
	if cat == "vehicle":
		return Vector2(0.18, 0.78)
	if prop_id in LLSCENES_INDUSTRIAL_PROPS:
		return Vector2(0.06, 0.10)
	if prop_id in ["apoc_highway_pileup", "apoc_evac_checkpoint", "apoc_frozen_billboard"]:
		return Vector2(0.14, 0.36)
	if prop_id in ["apoc_ruined_apartment", "apoc_ruined_factory"]:
		return Vector2(0.12, 0.18)
	if prop_id == "pine_cluster" or prop_id.begins_with("cc0_snow_pine") or prop_id in ["cc0_pine_tall", "cc0_acacia_dead", "cc0_palm_tall", "cc0_tree_skeleton"]:
		return Vector2(0.12, 0.18)
	if prop_id in ["alpine_peak", "apoc_volcanic_crag", "cc0_mesa_tall", "cc0_cliff_large", "cc0_red_rock", "ice_spire", "cc0_ice_crystal", "cc0_snow_pile"]:
		return Vector2(0.38, 0.60)
	if collapse_state >= 1:
		return Vector2(0.50, 1.10)
	if cat == "infra":
		return Vector2(0.42, 0.70)
	if cat == "building":
		return Vector2(0.16, 0.22)
	return Vector2(0.22, 0.35)


func _limit_up(n: Vector3, max_tilt_rad: float) -> Vector3:
	if n.length_squared() < 1e-8:
		return Vector3.UP
	var up: Vector3 = n.normalized()
	if up.y < 0.0:
		up = -up
	var max_cos: float = cos(max_tilt_rad)
	if up.y >= max_cos:
		return up
	var horiz := Vector3(up.x, 0.0, up.z)
	var hlen: float = horiz.length()
	if hlen < 1e-6:
		return Vector3.UP
	var s: float = sin(max_tilt_rad) / hlen
	return Vector3(horiz.x * s, max_cos, horiz.z * s)


# Tilt a posed basis by the rotation that takes world up onto the slope.
# On flat ground this is the identity, so the built-in lean is unchanged.
func _reup(basis: Basis, new_up: Vector3) -> Basis:
	if new_up.length_squared() < 1e-8:
		return basis
	var target: Vector3 = new_up.normalized()
	var c: float = clampf(Vector3.UP.dot(target), -1.0, 1.0)
	if c > 0.9999:
		return basis
	var axis: Vector3
	var ang: float
	if c < -0.9999:
		axis = Vector3.RIGHT
		ang = PI
	else:
		axis = Vector3.UP.cross(target).normalized()
		ang = acos(c)
	return Basis(axis, ang) * basis


func _ground_normal(side: float, rx: float, rz: float, h_in: float, h_out: float, probe: float) -> Vector3:
	var dh: float = (h_out - h_in) / maxf(probe * 2.0, 0.001)
	return Vector3(-rx * side * dh, 1.0, -rz * side * dh).normalized()


func _slope_frame(track: TrackSpline, side: float, rx: float, rz: float, dz: float, wr: float, max_tilt: float) -> Dictionary:
	var probe: float = clampf(wr, 12.0, 26.0)
	var h_c: float = _terrain_height_ev(track, side, dz)
	var h_in: float = _terrain_height_ev(track, side, maxf(8.0, dz - probe))
	var h_out: float = _terrain_height_ev(track, side, dz + probe)
	var up: Vector3 = _limit_up(_ground_normal(side, rx, rz, h_in, h_out, probe), max_tilt)
	var surf := Vector3(track.ev_pos.x + rx * side * dz, track.ev_pos.y + h_c, track.ev_pos.z + rz * side * dz)
	return {"up": up, "surf": surf}


func _ready() -> void:
	_spindrift_tex = make_soft_disc_tex()
	_apoc_prop_shader = _make_apoc_prop_shader()
	_build_shared_proc_mats()
	_init_mesh_buffers()
	_rubble_cluster_mesh = _build_rubble_cluster_mesh()
	_build_sky_cylinders()
	_build_abyss_floor()
	_build_ribbons_and_terrain()
	_build_multimesh_props()
	_build_portals_and_gantries()
	_build_mid_ruins()
	_build_valley_mist()
	_build_landmarks()
	_build_wide_cities()
	_build_turbulence_vfx()
	_build_avalanche_mountains()
	_build_spiral_descent()


func make_soft_disc_tex() -> ImageTexture:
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


func _build_shared_proc_mats() -> void:
	var defs: Dictionary = {
		"proc_conc": {"col": Color(0.32, 0.35, 0.39), "rough": 0.90, "metal": 0.08},
		"proc_conc_dark": {"col": Color(0.11, 0.12, 0.14), "rough": 0.95, "metal": 0.06},
		"proc_steel": {"col": Color(0.24, 0.19, 0.17), "rough": 0.68, "metal": 0.62},
		"proc_stone": {"col": Color(0.38, 0.37, 0.35), "rough": 0.92, "metal": 0.04},
		"proc_snow": {"col": Color(0.76, 0.83, 0.90), "rough": 0.90, "metal": 0.02},
		"proc_ice": {"col": Color(0.46, 0.68, 0.84), "rough": 0.28, "metal": 0.12},
	}
	for k in defs.keys():
		var m := StandardMaterial3D.new()
		m.resource_name = String(k)
		m.albedo_color = defs[k]["col"]
		m.roughness = float(defs[k]["rough"])
		m.metallic = float(defs[k]["metal"])
		_shared_apoc_mats[k] = m


func _make_apoc_prop_shader() -> Shader:
	# Strictly gl_compatibility (WebGL 2) safe: INSTANCE_CUSTOM read only in vertex().
	var shader := Shader.new()
	shader.code = """
shader_type spatial;
render_mode cull_back;

uniform sampler2D u_albedo_tex : source_color, filter_linear_mipmap;
uniform float u_has_tex = 0.0;
uniform vec4 u_base_col : source_color = vec4(0.45, 0.50, 0.56, 1.0);
uniform float u_is_building = 1.0;
uniform float u_allow_proc_win = 1.0;
uniform float u_mat_kind = 0.0; // 0=normal, 1=snow, 2=ice, 3=dark_void, 4=rusted_steel, 5=vehicle_paint, 6=rubber_asphalt
uniform vec3 u_snow_col : source_color = vec3(0.76, 0.83, 0.90);
uniform vec3 u_continent_tint : source_color = vec3(0.50, 0.56, 0.64);
uniform float u_base_rough = 0.82;
uniform float u_base_metal = 0.14;

varying vec4 v_custom;
varying vec3 v_world_pos;
varying vec3 v_world_nrm;
varying vec3 v_local_pos;

float h21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(h21(i), h21(i + vec2(1.0, 0.0)), u.x),
		mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

void vertex() {
	v_custom = INSTANCE_CUSTOM;
	v_local_pos = VERTEX;
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 src = u_base_col.rgb;
	if (u_has_tex > 0.5) {
		src *= texture(u_albedo_tex, UV).rgb;
	}

	float grime = mix(0.45, 0.92, clamp(v_custom.r, 0.0, 1.0));
	float frost = mix(0.35, 1.0, clamp(v_custom.g, 0.0, 1.0));
	float seed_v = v_custom.b * 17.3;

	vec3 wind_dir = normalize(vec3(-0.62, 0.44, 0.65));
	float top_snow = smoothstep(0.32, 0.78, v_world_nrm.y);
	float rime = smoothstep(0.16, 0.76, dot(v_world_nrm, wind_dir)) * 0.44 * frost;
	float streak = vnoise2(vec2((v_world_pos.x + v_world_pos.z) * 0.38 + seed_v, v_world_pos.y * 0.09));
	float patch_n = vnoise2(vec2(v_world_pos.x * 0.16 - seed_v, v_world_pos.z * 0.16 + v_world_pos.y * 0.14));

	vec3 albedo = src;
	float rough = max(u_base_rough, 0.74);
	float metal = u_base_metal;
	vec3 emit_col = vec3(0.0);

	if (u_mat_kind > 0.5 && u_mat_kind < 1.5) {
		// Snow drift cap (kept under HDR bloom threshold so sunlit caps don't clip solid white)
		albedo = mix(u_snow_col * 0.76, u_snow_col * 0.90, patch_n);
		rough = 0.92;
		metal = 0.02;
	} else if (u_mat_kind > 1.5 && u_mat_kind < 2.5) {
		// Glacial icicle / pressure slab
		albedo = mix(vec3(0.34, 0.54, 0.70), u_snow_col, top_snow * 0.45 + rime * 0.3);
		rough = 0.28;
		metal = 0.14;
	} else if (u_mat_kind > 2.5 && u_mat_kind < 3.5) {
		// Dark charred interior void
		albedo = vec3(0.045, 0.052, 0.062) * (0.75 + 0.45 * patch_n);
		rough = 0.96;
		metal = 0.06;
		float ember_cell = h21(floor(v_world_pos.xz * 0.35 + v_world_pos.y * 0.22 + seed_v));
		if (ember_cell > 0.992 && v_world_nrm.y < 0.35) {
			emit_col = vec3(0.85, 0.48, 0.16) * 0.55;
		}
	} else if (u_mat_kind > 3.5 && u_mat_kind < 4.5) {
		// Oxidized rusted steel rebar & girders
		vec3 rust = mix(vec3(0.22, 0.14, 0.11), vec3(0.14, 0.16, 0.18), streak);
		albedo = mix(rust, u_snow_col, clamp(top_snow * 0.65 + rime * 0.42, 0.0, 0.82));
		rough = mix(0.62, 0.90, top_snow);
		metal = mix(0.60, 0.08, top_snow);
	} else if (u_mat_kind > 4.5 && u_mat_kind < 5.5) {
		// Faded 5-color vehicle paint palette driven per instance with rust patches, metallic sheen, and windward snow
		float pal_idx = floor(fract(v_custom.b * 5.0) * 5.0);
		vec3 paint_col = vec3(0.42, 0.17, 0.15); // 0: faded oxidized crimson
		if (pal_idx > 0.5 && pal_idx < 1.5) {
			paint_col = vec3(0.50, 0.40, 0.22); // 1: weathered evacuation ochre/amber
		} else if (pal_idx > 1.5 && pal_idx < 2.5) {
			paint_col = vec3(0.20, 0.31, 0.38); // 2: sun-bleached slate-blue
		} else if (pal_idx > 2.5 && pal_idx < 3.5) {
			paint_col = vec3(0.27, 0.34, 0.26); // 3: cold olive-drab utility
		} else if (pal_idx >= 3.5) {
			paint_col = vec3(0.46, 0.50, 0.54); // 4: frosted commuter silver-grey
		}
		paint_col = mix(paint_col, u_continent_tint * 0.72, 0.22);
		float rust_mask = smoothstep(0.46, 0.82, patch_n * 0.65 + streak * 0.45) * grime;
		vec3 rust_col = vec3(0.25, 0.14, 0.10);
		vec3 body = mix(paint_col, rust_col, rust_mask * 0.78);
		float snow_cov = clamp(top_snow * (0.62 + 0.30 * patch_n) + rime * (0.50 + 0.40 * patch_n), 0.0, 0.86);
		albedo = mix(body, u_snow_col * 0.92, snow_cov);
		rough = mix(mix(0.44, 0.82, rust_mask), 0.90, snow_cov);
		metal = mix(mix(0.46, 0.18, rust_mask), 0.04, snow_cov);
	} else if (u_mat_kind > 5.5) {
		// Weathered rubber tires & cracked road asphalt with top snow dusting
		vec3 dark_mat = mix(vec3(0.075, 0.082, 0.092), vec3(0.14, 0.15, 0.17), patch_n * 0.7 + streak * 0.3);
		float snow_dust = clamp(top_snow * (0.58 + 0.32 * patch_n) + rime * 0.32, 0.0, 0.82);
		albedo = mix(dark_mat, u_snow_col * 0.88, snow_dust);
		rough = mix(0.92, 0.90, snow_dust);
		metal = 0.03;
	} else if (u_is_building > 0.5) {
		// Aged, abandoned post-apocalyptic concrete / masonry / skyscraper facade
		float lum = dot(src, vec3(0.299, 0.587, 0.114));
		float max_c = max(src.r, max(src.g, src.b));
		float min_c = min(src.r, min(src.g, src.b));
		float sat = max_c - min_c;

		// Desaturate bright candy/pastel CC0 colors heavily into cold aged slate/concrete
		vec3 aged = mix(src, vec3(lum) * vec3(0.82, 0.88, 0.94), 0.84);
		aged = mix(aged, u_continent_tint * (0.45 + 0.55 * lum), 0.24);
		// Slight darkening of overly bright concrete/white facades
		aged *= mix(0.76, 0.52, clamp(lum, 0.0, 1.0));

		// Vertical soot, rain-water grime & oxidation rust streaks
		float vert_stain = smoothstep(0.28, 0.82, streak);
		vec3 rust_col = vec3(0.24, 0.15, 0.11);
		vec3 soot_col = vec3(0.06, 0.07, 0.085);
		aged = mix(aged, rust_col, vert_stain * grime * 0.38 * smoothstep(0.35, 0.72, patch_n));
		aged = mix(aged, soot_col, smoothstep(0.36, 0.92, streak * 0.72 + patch_n * 0.36) * grime * 0.54);

		// Foundation char & drifted grime near lower local wall
		float lower_char = 1.0 - smoothstep(0.0, 0.28, clamp(v_local_pos.y * 0.09, 0.0, 1.0));
		aged = mix(aged, soot_col * 0.85, lower_char * grime * 0.42);

		// Detect bright blue/cyan/yellow CC0 window panes and hollow them out dark
		bool is_win_tex = (u_has_tex > 0.5) && (
			(src.b > src.r * 1.18 && src.b > 0.36 && sat > 0.10) ||
			(src.r > 0.62 && src.g > 0.56 && src.b < 0.44 && sat > 0.18)
		);
		// Procedural dark broken facade window grid when untextured
		vec2 w_uv = vec2(v_local_pos.x + v_local_pos.z, v_local_pos.y);
		vec2 w_cell = fract(w_uv * vec2(0.42, 0.34));
		float win_box = step(0.20, w_cell.x) * step(w_cell.x, 0.80) * step(0.22, w_cell.y) * step(w_cell.y, 0.78);
		float is_wall = 1.0 - step(0.55, abs(v_world_nrm.y));
		float win_mask = is_win_tex ? 1.0 : ((u_has_tex < 0.5 && u_allow_proc_win > 0.5) ? win_box * is_wall * step(0.36, h21(floor(w_uv * vec2(0.42, 0.34)))) : 0.0);

		if (win_mask > 0.5) {
			vec3 hollow_dark = vec3(0.032, 0.042, 0.056);
			float ember_rng = h21(floor(v_world_pos.xz * 0.28 + v_world_pos.y * 0.31 + seed_v));
			aged = hollow_dark;
			rough = 0.48;
			metal = 0.32;
			if (ember_rng > 0.989) {
				emit_col = vec3(0.95, 0.60, 0.22) * 0.65;
			}
		} else {
			rough = mix(0.78, 0.94, vert_stain);
			metal = clamp(u_base_metal * 0.7 + 0.12, 0.12, 0.36);
		}

		// World-space snow & windward rime crust (toppled buildings get snow on their side wall!)
		float snow_cov = clamp(top_snow * (0.68 + 0.30 * patch_n) + rime * (0.55 + 0.45 * patch_n), 0.0, 0.90);
		albedo = mix(aged, u_snow_col, snow_cov);
		rough = mix(rough, 0.89, snow_cov);
		metal = mix(metal, 0.05, snow_cov);
		emit_col *= (1.0 - snow_cov);
	} else {
		// Frozen natural / flora props: shift greens & warm reds into cold sub-zero slate/bark/rime
		float lum = dot(src, vec3(0.299, 0.587, 0.114));
		bool warm_or_green = (src.g > src.b * 1.12) || (src.r > src.b * 1.25);
		vec3 frozen = mix(src, vec3(lum) * vec3(0.76, 0.86, 0.96), warm_or_green ? 0.72 : 0.48);
		frozen = mix(frozen, u_continent_tint * (0.45 + 0.6 * lum), 0.28);
		float snow_cov = clamp(top_snow * (0.62 + 0.35 * patch_n) + rime * 0.42, 0.0, 0.88);
		albedo = mix(frozen, u_snow_col, snow_cov);
		rough = mix(0.84, 0.92, snow_cov);
		metal = 0.04;
	}

	ALBEDO = albedo;
	ROUGHNESS = rough;
	METALLIC = metal;
	EMISSION = emit_col;
}
"""
	return shader


func _make_terrain_shader() -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = """
shader_type spatial;
render_mode cull_disabled;

uniform vec3 u_snow_lit : source_color = vec3(0.84, 0.89, 0.95);
uniform vec3 u_snow_shade : source_color = vec3(0.56, 0.66, 0.76);
uniform vec3 u_cliff_dark : source_color = vec3(0.28, 0.34, 0.41);
uniform vec3 u_cliff_light : source_color = vec3(0.48, 0.54, 0.62);
uniform vec3 u_pool_dark : source_color = vec3(0.26, 0.40, 0.52);
uniform vec3 u_pool_light : source_color = vec3(0.42, 0.56, 0.68);

uniform sampler2D u_snow_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_snow_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_snow_rgh : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_ice_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_ice_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_ice_rgh : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_cliff_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_cliff_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D u_cliff_rgh : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float u_has_pbr = 0.0;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;
varying vec3 v_col;

float h21(vec2 p) {
	p = fract(p * vec2(234.34, 435.345));
	p += dot(p, p + 34.23);
	return fract(p.x * p.y);
}

float vnoise2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(h21(i), h21(i + vec2(1.0, 0.0)), u.x),
		mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

vec3 tri_sample(sampler2D tex, vec3 wp, vec3 tw, float sc) {
	vec3 cx = texture(tex, wp.zy * sc).rgb;
	vec3 cy = texture(tex, wp.xz * sc).rgb;
	vec3 cz = texture(tex, wp.xy * sc).rgb;
	return cx * tw.x + cy * tw.y + cz * tw.z;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	v_col = COLOR.rgb;
}

void fragment() {
	float slope = clamp(1.0 - abs(v_world_nrm.y), 0.0, 1.0);
	float strata = vnoise2(vec2(v_world_pos.x * 0.025 + v_world_pos.z * 0.025, v_world_pos.y * 0.24));
	float strata_band = smoothstep(0.26, 0.74, sin(v_world_pos.y * 0.68 + strata * 4.4) * 0.5 + 0.5);
	float v_streak = vnoise2(vec2((v_world_pos.x + v_world_pos.z) * 0.19, v_world_pos.y * 0.04));
	float v_rib = smoothstep(0.34, 0.78, sin((v_world_pos.x + v_world_pos.z) * 0.44 + v_streak * 2.6) * 0.5 + 0.5);
	float sastrugi_macro = vnoise2(vec2(v_world_pos.x * 0.048, v_world_pos.z * 0.17 + sin(v_world_pos.x * 0.025) * 1.7));
	float sastrugi_fine = vnoise2(vec2(v_world_pos.x * 0.17 + sastrugi_macro * 1.2, v_world_pos.z * 0.48));
	float sastrugi = sastrugi_macro * 0.65 + sastrugi_fine * 0.35;
	// Self-shadowed micro-relief gradient across wind-carved sastrugi ridges & rock crevices
	float sastrugi_dx = vnoise2(vec2((v_world_pos.x + 0.85) * 0.048, (v_world_pos.z + 0.50) * 0.17 + sin((v_world_pos.x + 0.85) * 0.025) * 1.7)) - sastrugi_macro;
	float micro_shade = clamp(0.5 + sastrugi_dx * 2.5, 0.0, 1.0);
	float snow_trough_ao = mix(0.75, 1.0, smoothstep(0.16, 0.68, sastrugi) * (0.62 + 0.38 * micro_shade));
	float rock_crevice = smoothstep(0.48, 0.12, strata_band) * smoothstep(0.46, 0.14, v_rib);
	float cliff_ao = 1.0 - rock_crevice * 0.42;

	// Confine ice_pool strictly to flat valley basins (slope < 0.06 and v_world_pos.y < 1.5)
	float basin_mask = (1.0 - smoothstep(-0.5, 1.5, v_world_pos.y)) * (1.0 - smoothstep(0.025, 0.06, slope));
	float ice_pool = smoothstep(0.46, 0.68, vnoise2(v_world_pos.xz * 0.018 + vec2(4.2, -1.8))) * basin_mask;
	float deep_mask = 1.0 - smoothstep(-48.0, -14.0, v_world_pos.y);
	float crevasse = smoothstep(0.58, 0.84, vnoise2(v_world_pos.xz * 0.075));
	// Per-pixel geological rock-outcrop & snow-chute breakup prevents mesh-quad boundary faceting on steep walls
	float rock_break = vnoise2(v_world_pos.xz * 0.036 + vec2(v_world_pos.y * 0.026)) * 0.60
		+ vnoise2(v_world_pos.xz * 0.105 - vec2(v_world_pos.y * 0.055)) * 0.40;
	float snow_chute = vnoise2(vec2((v_world_pos.x + v_world_pos.z) * 0.082, v_world_pos.y * 0.014));
	float slope_detail = slope + (rock_break - 0.48) * 0.19 - smoothstep(0.54, 0.78, snow_chute) * 0.14;
	float cliff_w = smoothstep(0.24, 0.54, slope_detail) * smoothstep(0.10, 0.24, slope);

	vec3 snow_shadow_tint = u_snow_shade * vec3(0.88, 0.94, 1.02);
	vec3 snow_col = mix(snow_shadow_tint, u_snow_lit * 0.92, smoothstep(0.24, 0.78, sastrugi * 0.72 + micro_shade * 0.28));
	vec3 cliff_col = mix(u_cliff_dark, u_cliff_light, v_rib * 0.52 + strata_band * 0.48);
	vec3 pool_col = mix(u_pool_dark, u_pool_light, 0.52);
	float rough = 0.88;
	vec3 nrm_map = vec3(0.5, 0.5, 1.0);

	if (u_has_pbr > 0.5) {
		// True triplanar CC0 PBR sampling eliminates stretching on steep cliffs & buttresses
		vec3 tw = pow(abs(v_world_nrm), vec3(4.0));
		tw /= (tw.x + tw.y + tw.z + 0.0001);

		vec3 s_alb = mix(tri_sample(u_snow_alb, v_world_pos, tw, 0.016), tri_sample(u_snow_alb, v_world_pos, tw, 0.041), 0.35) * mix(snow_shadow_tint, u_snow_lit, 0.68) * 0.88;
		vec3 s_nrm = mix(tri_sample(u_snow_nrm, v_world_pos, tw, 0.016), tri_sample(u_snow_nrm, v_world_pos, tw, 0.041), 0.40);
		float s_rgh = tri_sample(u_snow_rgh, v_world_pos, tw, 0.024).r;

		vec3 i_alb = mix(tri_sample(u_ice_alb, v_world_pos, tw, 0.014), tri_sample(u_ice_alb, v_world_pos, tw, 0.033), 0.38) * mix(u_pool_dark, u_pool_light, 0.62) * 0.96;
		vec3 i_nrm = mix(tri_sample(u_ice_nrm, v_world_pos, tw, 0.014), tri_sample(u_ice_nrm, v_world_pos, tw, 0.033), 0.42);
		float i_rgh = tri_sample(u_ice_rgh, v_world_pos, tw, 0.022).r;

		vec3 c_alb = mix(tri_sample(u_cliff_alb, v_world_pos, tw, 0.022), tri_sample(u_cliff_alb, v_world_pos, tw, 0.052), 0.42) * mix(u_cliff_dark, u_cliff_light, 0.58) * 0.92;
		vec3 c_nrm = mix(tri_sample(u_cliff_nrm, v_world_pos, tw, 0.022), tri_sample(u_cliff_nrm, v_world_pos, tw, 0.052), 0.42);
		float c_rgh = tri_sample(u_cliff_rgh, v_world_pos, tw, 0.030).r;

		snow_col = mix(snow_col, s_alb, 0.62);
		pool_col = mix(pool_col, i_alb, 0.76);
		cliff_col = mix(cliff_col, c_alb, 0.78);

		float i_w = ice_pool * 0.80;
		nrm_map = mix(s_nrm, i_nrm, i_w);
		nrm_map = mix(nrm_map, c_nrm, cliff_w);
		rough = mix(s_rgh, i_rgh, i_w);
		rough = mix(rough, c_rgh, cliff_w);
	}

	vec3 col = mix(v_col, snow_col, 0.88);
	col = mix(col, pool_col, ice_pool * 0.68);
	col = mix(col, cliff_col, cliff_w * 0.90);
	col = mix(col, col * vec3(0.56, 0.62, 0.72), smoothstep(0.28, 0.62, slope) * smoothstep(0.40, 0.82, v_streak) * 0.42);
	col = mix(col, mix(u_pool_dark, vec3(0.18, 0.38, 0.56), 0.55), deep_mask * crevasse * 0.58);
	col *= mix(snow_trough_ao, cliff_ao, cliff_w);

	// Subtle sub-zero wind-packed frost rim & crystalline snow micro-glint clamped strictly below 0.90
	vec3 view_dir = normalize(CAMERA_POSITION_WORLD - v_world_pos);
	float ndv = clamp(dot(normalize(v_world_nrm), view_dir), 0.0, 1.0);
	float snow_flat = (1.0 - cliff_w) * (1.0 - ice_pool * 0.6);
	float frost_rim = pow(1.0 - ndv, 3.2) * snow_flat * 0.04;
	float sparkle_cell = h21(floor(v_world_pos.xz * 1.45) + floor(view_dir.xz * 7.0));
	float sparkle = smoothstep(0.989, 0.999, sparkle_cell) * snow_flat * 0.06;
	col += u_snow_lit * (frost_rim + sparkle);

	ALBEDO = clamp(col, vec3(0.0), vec3(0.84));
	ROUGHNESS = clamp(mix(rough, 0.38, deep_mask * crevasse * 0.72) - sparkle * 0.20, 0.22, 0.96);
	METALLIC = mix(mix(0.03, 0.14, ice_pool * 0.70), 0.16, deep_mask * crevasse * 0.55);
	if (u_has_pbr > 0.5) {
		NORMAL_MAP = nrm_map;
		NORMAL_MAP_DEPTH = 0.78;
	}
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	var pbr_paths: Dictionary = {
		"u_snow_alb": ["res://textures/pbr/snow_albedo.jpg", "res://assets/textures/polar_snow_albedo.png"],
		"u_snow_nrm": ["res://textures/pbr/snow_normal.jpg", "res://assets/textures/polar_snow_normal.png"],
		"u_snow_rgh": ["res://textures/pbr/snow_rough.jpg", "res://assets/textures/polar_snow_rough.png"],
		"u_ice_alb": ["res://textures/pbr/ice_rock_albedo.jpg", "res://assets/textures/frozen_river_albedo.png"],
		"u_ice_nrm": ["res://textures/pbr/ice_rock_normal.jpg", "res://assets/textures/frozen_river_normal.png"],
		"u_ice_rgh": ["res://textures/pbr/ice_rock_rough.jpg", "res://assets/textures/frozen_river_rough.png"],
		"u_cliff_alb": ["res://textures/pbr/concrete_albedo.jpg", "res://assets/textures/glacier_cliff_albedo.png"],
		"u_cliff_nrm": ["res://textures/pbr/concrete_normal.jpg", "res://assets/textures/glacier_cliff_normal.png"],
		"u_cliff_rgh": ["res://textures/pbr/concrete_rough.jpg", "res://assets/textures/glacier_cliff_rough.png"],
	}
	var loaded_all: bool = true
	for u_name in pbr_paths.keys():
		var opts: Array = pbr_paths[u_name]
		var picked: String = ""
		for opt_p in opts:
			if ResourceLoader.exists(String(opt_p)):
				picked = String(opt_p)
				break
		if picked != "":
			mat.set_shader_parameter(String(u_name), load(picked))
		else:
			loaded_all = false
	mat.set_shader_parameter("u_has_pbr", 1.0 if loaded_all else 0.0)
	return mat


# --- Low-level SurfaceTool Box/Cylinder/Cone helpers for crisp procedural ruins ---
func _st_add_box(st: SurfaceTool, xf: Transform3D, size: Vector3) -> void:
	var hx: float = size.x * 0.5
	var hy: float = size.y * 0.5
	var hz: float = size.z * 0.5
	var c: Array[Vector3] = [
		xf * Vector3(-hx, -hy, -hz), xf * Vector3(hx, -hy, -hz),
		xf * Vector3(hx, hy, -hz), xf * Vector3(-hx, hy, -hz),
		xf * Vector3(-hx, -hy, hz), xf * Vector3(hx, -hy, hz),
		xf * Vector3(hx, hy, hz), xf * Vector3(-hx, hy, hz),
	]
	var quads: Array = [
		[4, 5, 6, 7], # +Z
		[1, 0, 3, 2], # -Z
		[5, 1, 2, 6], # +X
		[0, 4, 7, 3], # -X
		[7, 6, 2, 3], # +Y
		[0, 1, 5, 4], # -Y
	]
	for q in quads:
		var v0: Vector3 = c[q[0]]
		var v1: Vector3 = c[q[1]]
		var v2: Vector3 = c[q[2]]
		var v3: Vector3 = c[q[3]]
		var n: Vector3 = (v1 - v0).cross(v3 - v0).normalized()
		st.set_normal(n); st.add_vertex(v0)
		st.set_normal(n); st.add_vertex(v1)
		st.set_normal(n); st.add_vertex(v2)
		st.set_normal(n); st.add_vertex(v0)
		st.set_normal(n); st.add_vertex(v2)
		st.set_normal(n); st.add_vertex(v3)


func _st_add_beam(st: SurfaceTool, p0: Vector3, p1: Vector3, thickness: float) -> void:
	var d: Vector3 = p1 - p0
	var length: float = d.length()
	if length < 0.01:
		return
	var z_ax: Vector3 = d / length
	var ref: Vector3 = Vector3.UP if absf(z_ax.y) < 0.94 else Vector3.RIGHT
	var x_ax: Vector3 = ref.cross(z_ax).normalized()
	var y_ax: Vector3 = z_ax.cross(x_ax).normalized()
	var xf := Transform3D(Basis(x_ax, y_ax, z_ax), (p0 + p1) * 0.5)
	_st_add_box(st, xf, Vector3(thickness, thickness, length))


func _st_add_prism(st: SurfaceTool, xf: Transform3D, r_bot: float, r_top: float, height: float, segs: int) -> void:
	var hh: float = height * 0.5
	for i in range(segs):
		var a0: float = (float(i) / float(segs)) * TAU
		var a1: float = (float(i + 1) / float(segs)) * TAU
		var b0: Vector3 = xf * Vector3(cos(a0) * r_bot, -hh, sin(a0) * r_bot)
		var b1: Vector3 = xf * Vector3(cos(a1) * r_bot, -hh, sin(a1) * r_bot)
		var t0: Vector3 = xf * Vector3(cos(a0) * r_top, hh, sin(a0) * r_top)
		var t1: Vector3 = xf * Vector3(cos(a1) * r_top, hh, sin(a1) * r_top)
		var n: Vector3 = (b1 - b0).cross(t0 - b0).normalized()
		st.set_normal(n); st.add_vertex(b0)
		st.set_normal(n); st.add_vertex(b1)
		st.set_normal(n); st.add_vertex(t1)
		st.set_normal(n); st.add_vertex(b0)
		st.set_normal(n); st.add_vertex(t1)
		st.set_normal(n); st.add_vertex(t0)
		# Top cap
		if r_top > 0.02:
			var tc: Vector3 = xf * Vector3(0.0, hh, 0.0)
			var tn: Vector3 = (xf.basis.y).normalized()
			st.set_normal(tn); st.add_vertex(tc)
			st.set_normal(tn); st.add_vertex(t0)
			st.set_normal(tn); st.add_vertex(t1)
		# Bottom cap
		if r_bot > 0.02:
			var bc: Vector3 = xf * Vector3(0.0, -hh, 0.0)
			var bn: Vector3 = -(xf.basis.y).normalized()
			st.set_normal(bn); st.add_vertex(bc)
			st.set_normal(bn); st.add_vertex(b1)
			st.set_normal(bn); st.add_vertex(b0)


func _commit_st_mesh(root: Node3D, st: SurfaceTool, mat_key: String, mesh_name: String) -> void:
	var am: ArrayMesh = st.commit()
	if am == null or am.get_surface_count() == 0:
		return
	var mi := MeshInstance3D.new()
	mi.name = mesh_name
	mi.mesh = am
	mi.material_override = _shared_apoc_mats[mat_key]
	root.add_child(mi)


func _make_st() -> SurfaceTool:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	return st


func _build_rubble_cluster_mesh() -> ArrayMesh:
	var st_c := _make_st()
	# Jagged tilted concrete slabs & rubble blocks
	var slabs: Array = [
		[Vector3(0.0, 0.55, 0.0), Vector3(3.4, 1.0, 2.2), Vector3(0.28, 0.4, -0.22)],
		[Vector3(-2.1, 0.42, 1.2), Vector3(2.2, 0.9, 1.9), Vector3(-0.34, 1.1, 0.18)],
		[Vector3(2.0, 0.50, -0.9), Vector3(2.5, 1.1, 1.6), Vector3(0.16, 2.1, 0.36)],
		[Vector3(0.6, 0.35, 2.1), Vector3(1.8, 0.8, 1.4), Vector3(-0.22, 0.7, -0.35)],
		[Vector3(-1.3, 0.72, -1.6), Vector3(1.9, 1.3, 1.5), Vector3(0.42, 1.6, 0.12)],
	]
	for sl in slabs:
		var xf := Transform3D(Basis.from_euler(sl[2]), sl[0])
		_st_add_box(st_c, xf, sl[1])
	# Protruding buckled steel beams
	_st_add_beam(st_c, Vector3(-1.6, 0.2, 0.6), Vector3(1.8, 2.6, -0.8), 0.22)
	_st_add_beam(st_c, Vector3(1.2, 0.1, 1.4), Vector3(-0.8, 2.0, 0.2), 0.18)
	_st_add_beam(st_c, Vector3(0.4, 0.2, -1.4), Vector3(2.4, 1.8, 0.5), 0.16)
	# Snow mound skirt hugging the debris
	_st_add_prism(st_c, Transform3D(Basis.IDENTITY, Vector3(0.0, 0.35, 0.0)), 4.6, 1.4, 1.3, 7)
	return st_c.commit()


func _build_craggy_mountain_node(is_ice: bool) -> Node3D:
	# Multi-ridged jagged rock peak / glacial spire replacing smooth white pyramid cones
	var root := Node3D.new()
	root.name = "craggy_ice" if is_ice else "craggy_peak"
	var st_rock := _make_st()
	var st_snow := _make_st()
	var seed_off: float = 13.7 if is_ice else 3.1
	# Cluster of 5 interlocking angular asymmetric ridge crags
	var peaks: Array = [
		[Vector3(0.0, 18.0, 0.0), 14.5, 1.4, 38.0, Vector3(0.08, 0.2, -0.11)],
		[Vector3(-8.2, 13.0, 3.8), 10.5, 1.2, 27.0, Vector3(-0.14, 0.9, 0.12)],
		[Vector3(7.6, 11.5, -4.2), 9.8, 1.0, 24.0, Vector3(0.16, 1.7, -0.09)],
		[Vector3(-3.5, 8.5, -7.8), 8.5, 0.9, 18.5, Vector3(-0.12, 2.4, 0.18)],
		[Vector3(5.2, 7.2, 6.8), 7.8, 1.1, 16.0, Vector3(0.19, 3.1, 0.10)],
	]
	for pi in range(peaks.size()):
		var pk: Array = peaks[pi]
		var xf := Transform3D(Basis.from_euler(pk[4]), pk[0])
		var rb: float = float(pk[1])
		var rt: float = float(pk[2])
		var h: float = float(pk[3])
		_st_add_prism(st_rock, xf, rb, rt, h, 5 + (pi % 3))
		# Offset rocky ridge shoulder + partial snow cap (keeps dark vertical faces exposed)
		var cap_xf := Transform3D(Basis.from_euler((pk[4] as Vector3) + Vector3(0.05, seed_off + float(pi) * 0.4, -0.04)), (pk[0] as Vector3) + Vector3(0.6, h * 0.26, -0.5))
		_st_add_prism(st_snow, cap_xf, rb * 0.56, rt * 0.65, h * 0.48, 5)
	_commit_st_mesh(root, st_rock, "proc_ice" if is_ice else "proc_stone", "CragBody")
	_commit_st_mesh(root, st_snow, "proc_snow", "CragSnow")
	return root


func _build_procedural_ruin_node(prop_id: String) -> Node3D:
	var root := Node3D.new()
	root.name = prop_id
	var st_conc := _make_st()
	var st_dark := _make_st()
	var st_steel := _make_st()
	var st_snow := _make_st()
	var st_ice := _make_st()

	match prop_id:
		"proc_collapsed_tower":
			# Standing jagged lower 4-story concrete shell (height ~16m)
			var w: float = 11.0
			var d: float = 10.0
			_st_add_box(st_dark, Transform3D(Basis.IDENTITY, Vector3(0.0, 7.2, 0.0)), Vector3(w * 0.72, 14.0, d * 0.72))
			for fl in range(4):
				var fy: float = 1.2 + float(fl) * 3.6
				var sx_s: float = w * (1.0 - float(fl) * 0.06)
				_st_add_box(st_conc, Transform3D(Basis.from_euler(Vector3(0.02 * fl, 0.0, -0.03 * fl)), Vector3(0.0, fy, 0.0)), Vector3(sx_s, 0.6, d))
				_st_add_box(st_snow, Transform3D(Basis.IDENTITY, Vector3(0.0, fy + 0.4, 0.0)), Vector3(sx_s * 0.88, 0.28, d * 0.86))
				# Corner piers with upper corners blown out
				for sx in [-1.0, 1.0]:
					for sz in [-1.0, 1.0]:
						if fl >= 3 and sx > 0.0 and sz > 0.0:
							continue
						_st_add_box(st_conc, Transform3D(Basis.IDENTITY, Vector3(sx * sx_s * 0.44, fy + 1.8, sz * d * 0.44)), Vector3(1.5, 3.6, 1.5))
			# Protruding rusted steel rebar from shattered top
			for i in range(9):
				var a: float = float(i) * 0.72
				var bx: float = cos(a) * 4.2
				var bz: float = sin(a) * 3.8
				_st_add_beam(st_steel, Vector3(bx, 13.6, bz), Vector3(bx + cos(a) * 1.8, 17.6 + fmod(float(i) * 1.7, 4.2), bz + sin(a) * 1.6), 0.22)
			# Hanging icicles along floor slabs
			for i in range(6):
				_st_add_prism(st_ice, Transform3D(Basis.IDENTITY, Vector3(-4.0 + float(i) * 1.6, 10.6, -4.6)), 0.05, 0.28, 2.2 + fmod(float(i) * 0.9, 1.4), 5)
			# Snapped upper 5-story section fallen onto the ground beside it at ~68° crash angle
			var fall_basis := Basis.from_euler(Vector3(0.18, 0.35, -1.18))
			var fall_pos := Vector3(12.2, 4.8, 2.2)
			var fall_xf := Transform3D(fall_basis, fall_pos)
			_st_add_box(st_dark, fall_xf, Vector3(7.4, 15.6, 7.0))
			for fl in range(5):
				var ly: float = -7.0 + float(fl) * 3.4
				_st_add_box(st_conc, fall_xf * Transform3D(Basis.IDENTITY, Vector3(0.0, ly, 0.0)), Vector3(9.6, 0.75, 8.8))
			_st_add_box(st_conc, fall_xf * Transform3D(Basis.IDENTITY, Vector3(-4.4, 0.0, 0.0)), Vector3(1.1, 16.2, 8.8))
			_st_add_box(st_conc, fall_xf * Transform3D(Basis.IDENTITY, Vector3(4.4, 0.0, 0.0)), Vector3(1.1, 16.2, 8.8))
			_st_add_box(st_snow, Transform3D(Basis.from_euler(Vector3(0.06, 0.35, -0.14)), Vector3(11.8, 9.5, 2.2)), Vector3(14.8, 0.75, 8.6))
			# Impact rubble & windward snowdrift collar
			_st_add_prism(st_snow, Transform3D(Basis.IDENTITY, Vector3(6.2, 1.4, 1.0)), 14.5, 6.2, 3.2, 8)
			for i in range(6):
				var ang: float = float(i) * 1.05
				_st_add_box(st_conc, Transform3D(Basis.from_euler(Vector3(0.3, ang, -0.25)), Vector3(4.8 + cos(ang) * 4.5, 1.1, sin(ang) * 4.2)), Vector3(2.8, 1.6, 2.2))

		"proc_fallen_skyscraper":
			# Already toppled nearly horizontal across permafrost (~78 deg pitch)
			var seg_a := Transform3D(Basis.from_euler(Vector3(0.06, 0.14, 1.38)), Vector3(-10.5, 5.2, 0.4))
			var seg_b := Transform3D(Basis.from_euler(Vector3(-0.08, -0.12, 1.50)), Vector3(10.8, 4.1, -0.8))
			for seg in [[seg_a, 18.0, 10.6, 9.6], [seg_b, 17.0, 9.8, 8.8]]:
				var xf: Transform3D = seg[0]
				var h_len: float = float(seg[1])
				var bw: float = float(seg[2])
				var bd: float = float(seg[3])
				_st_add_box(st_dark, xf, Vector3(bw * 0.80, h_len * 0.96, bd * 0.80))
				for k in range(6):
					var oy: float = -h_len * 0.44 + float(k) * (h_len * 0.175)
					_st_add_box(st_conc, xf * Transform3D(Basis.IDENTITY, Vector3(0.0, oy, 0.0)), Vector3(bw, 0.85, bd))
				# Side structural corner piers
				for sx in [-1.0, 1.0]:
					for sz in [-1.0, 1.0]:
						_st_add_box(st_conc, xf * Transform3D(Basis.IDENTITY, Vector3(sx * bw * 0.45, 0.0, sz * bd * 0.45)), Vector3(1.2, h_len, 1.2))
			# Buckled steel I-beam skeleton bridging the fracture joint
			for i in range(8):
				var z_o: float = -3.6 + float(i) * 1.02
				var y_o: float = 2.0 + sin(float(i) * 1.9) * 2.6
				_st_add_beam(st_steel, Vector3(-3.0, y_o, z_o), Vector3(3.6, y_o - 0.8 + cos(float(i)) * 1.1, z_o + 0.5), 0.34)
			# Snow blanket along upward-facing flank walls
			_st_add_box(st_snow, Transform3D(Basis.from_euler(Vector3(0.0, 0.14, -0.18)), Vector3(-10.2, 10.6, 0.4)), Vector3(17.5, 0.95, 9.2))
			_st_add_box(st_snow, Transform3D(Basis.from_euler(Vector3(0.0, -0.12, -0.06)), Vector3(10.6, 9.2, -0.8)), Vector3(16.2, 0.85, 8.6))
			# Impact rubble & snowdrift mounds
			_st_add_prism(st_snow, Transform3D(Basis.IDENTITY, Vector3(-1.0, 1.2, 0.0)), 18.0, 8.5, 2.8, 9)
			for i in range(7):
				var rx: float = -16.0 + float(i) * 5.2
				_st_add_box(st_conc, Transform3D(Basis.from_euler(Vector3(0.28, float(i) * 0.9, -0.22)), Vector3(rx, 0.9, (1.0 if i % 2 == 0 else -1.0) * 5.6)), Vector3(3.2, 1.6, 2.4))

		"proc_gutted_shell":
			# Hollowed-out mid-rise apartment/industrial ruin with collapsed upper corner
			var gw: float = 13.0
			var gd: float = 10.5
			var floors: int = 6
			_st_add_box(st_dark, Transform3D(Basis.IDENTITY, Vector3(-0.6, 8.5, 0.2)), Vector3(gw * 0.68, 16.5, gd * 0.66))
			for fl in range(floors):
				var fy: float = 1.0 + float(fl) * 3.4
				var w_cur: float = gw * (0.76 if fl >= 4 else 1.0)
				var x_off: float = -gw * 0.12 if fl >= 4 else 0.0
				_st_add_box(st_conc, Transform3D(Basis.from_euler(Vector3(0.0, 0.0, -0.03 * fl if fl >= 3 else 0.0)), Vector3(x_off, fy, 0.0)), Vector3(w_cur, 0.65, gd))
				if fl < 5:
					for sx in [-1.0, 1.0]:
						if fl >= 4 and sx > 0.0:
							continue
						_st_add_box(st_conc, Transform3D(Basis.IDENTITY, Vector3(x_off + sx * w_cur * 0.44, fy + 1.7, -gd * 0.45)), Vector3(1.4, 3.4, 1.1))
						_st_add_box(st_conc, Transform3D(Basis.IDENTITY, Vector3(x_off + sx * w_cur * 0.44, fy + 1.7, gd * 0.45)), Vector3(1.4, 3.4, 1.1))
			# Exposed roof girders & snapped rebar
			for i in range(6):
				var ox: float = -5.2 + float(i) * 1.9
				_st_add_beam(st_steel, Vector3(ox, 17.8, -4.6), Vector3(ox + 0.9, 17.2 - (1.8 if i >= 4 else 0.0), 4.6), 0.26)
			for i in range(5):
				_st_add_beam(st_steel, Vector3(2.8 + float(i) * 0.7, 13.8, -2.5 + float(i) * 1.2), Vector3(5.6, 17.2 + float(i) * 0.4, -2.2 + float(i) * 1.1), 0.18)
			# Snowdrift spilling inside ground floor & roof snow cap
			_st_add_prism(st_snow, Transform3D(Basis.IDENTITY, Vector3(3.2, 1.3, -2.0)), 8.0, 2.5, 2.8, 7)
			_st_add_box(st_snow, Transform3D(Basis.IDENTITY, Vector3(-1.8, 18.2, 0.0)), Vector3(8.8, 0.55, 9.6))
			for i in range(5):
				_st_add_prism(st_ice, Transform3D(Basis.IDENTITY, Vector3(-4.5 + float(i) * 2.1, 14.0, -4.9)), 0.04, 0.25, 2.6, 5)

		"proc_collapsed_dome_hab":
			# Caved-in polar geodesic dome habitat with snapped comm mast & buried crates
			_st_add_prism(st_conc, Transform3D(Basis.IDENTITY, Vector3(0.0, 1.4, 0.0)), 11.5, 10.6, 3.0, 10)
			_st_add_prism(st_dark, Transform3D(Basis.IDENTITY, Vector3(0.0, 3.6, 0.0)), 8.8, 5.2, 5.4, 10)
			# Fractured surviving rib arches around perimeter
			for i in range(8):
				if i == 2 or i == 3:
					continue # Missing caved-in panels!
				var a: float = (float(i) / 8.0) * TAU
				var p0 := Vector3(cos(a) * 9.8, 2.4, sin(a) * 9.8)
				var p1 := Vector3(cos(a) * 5.2, 7.6, sin(a) * 5.2)
				var p2 := Vector3(cos(a) * 1.6, 9.4, sin(a) * 1.6)
				_st_add_beam(st_steel, p0, p1, 0.52)
				if i != 5:
					_st_add_beam(st_conc, p1, p2, 0.95)
			# Partial snow-capped shell plates
			_st_add_box(st_snow, Transform3D(Basis.from_euler(Vector3(0.42, 0.2, 0.0)), Vector3(0.0, 7.0, -4.8)), Vector3(8.5, 0.55, 5.5))
			# Snapped communications lattice mast fallen across snowbank
			_st_add_beam(st_steel, Vector3(-7.0, 2.8, 3.5), Vector3(-16.5, 0.6, -4.2), 0.52)
			_st_add_beam(st_steel, Vector3(-12.5, 1.4, -0.8), Vector3(-14.2, 4.2, 1.4), 0.22)
			# Half-buried cryo-containers & drifts
			_st_add_box(st_conc, Transform3D(Basis.from_euler(Vector3(0.18, 0.5, -0.24)), Vector3(8.5, 1.2, 6.2)), Vector3(5.6, 2.4, 2.6))
			_st_add_prism(st_snow, Transform3D(Basis.IDENTITY, Vector3(-4.0, 1.2, -1.5)), 14.0, 5.5, 2.6, 8)
			_st_add_prism(st_ice, Transform3D(Basis.from_euler(Vector3(0.15, 0.0, -0.2)), Vector3(6.2, 3.8, -5.8)), 1.8, 0.3, 6.8, 5)

		"proc_ruined_temple_terrace":
			# Stepped cracked stone ashlar terrace with broken lintel & two fallen column drums
			for step_i in range(3):
				var sy: float = 1.4 + float(step_i) * 2.4
				var sw: float = 19.0 - float(step_i) * 4.2
				var sd: float = 14.0 - float(step_i) * 2.8
				_st_add_box(st_conc, Transform3D(Basis.from_euler(Vector3(0.02, 0.0, -0.02 * step_i)), Vector3(0.0, sy, 0.0)), Vector3(sw, 2.6, sd))
				_st_add_box(st_snow, Transform3D(Basis.IDENTITY, Vector3(0.0, sy + 1.38, 0.0)), Vector3(sw * 0.96, 0.34, sd * 0.94))
			# Standing weathered stone columns on top terrace
			var col_xs: Array = [-4.2, -1.4, 1.4, 4.2]
			var col_hs: Array = [8.6, 8.6, 5.2, 3.4]
			for ci in range(col_xs.size()):
				var ch: float = float(col_hs[ci])
				var cx: float = float(col_xs[ci])
				_st_add_prism(st_conc, Transform3D(Basis.IDENTITY, Vector3(cx, 7.6 + ch * 0.5, -1.8)), 0.88, 0.78, ch, 8)
			# Fractured stone lintel spanning the two intact left columns
			_st_add_box(st_conc, Transform3D(Basis.from_euler(Vector3(0.0, 0.0, -0.08)), Vector3(-2.8, 16.6, -1.8)), Vector3(5.6, 1.25, 2.2))
			_st_add_box(st_snow, Transform3D(Basis.from_euler(Vector3(0.0, 0.0, -0.08)), Vector3(-2.8, 17.4, -1.8)), Vector3(5.4, 0.42, 2.3))
			# Two toppled broken column drums lying fallen in the snow
			_st_add_prism(st_conc, Transform3D(Basis.from_euler(Vector3(1.42, 0.45, 0.12)), Vector3(4.2, 1.3, 6.8)), 0.92, 0.84, 5.8, 8)
			_st_add_prism(st_conc, Transform3D(Basis.from_euler(Vector3(0.14, -0.6, 1.46)), Vector3(-4.8, 1.2, 7.4)), 0.90, 0.80, 4.8, 8)
			_st_add_prism(st_ice, Transform3D(Basis.from_euler(Vector3(0.18, 0.3, -0.18)), Vector3(8.5, 4.2, -3.5)), 2.2, 0.35, 8.2, 5)
			_st_add_prism(st_snow, Transform3D(Basis.IDENTITY, Vector3(0.0, 1.2, 2.0)), 14.2, 7.2, 2.5, 8)

	_commit_st_mesh(root, st_conc, "proc_conc", "Conc")
	_commit_st_mesh(root, st_dark, "proc_conc_dark", "DarkVoid")
	_commit_st_mesh(root, st_steel, "proc_steel", "Steel")
	_commit_st_mesh(root, st_snow, "proc_snow", "Snow")
	_commit_st_mesh(root, st_ice, "proc_ice", "Ice")
	return root


func _build_cc0_decay_attachment(centered_aabb: AABB, prop_id: String) -> Array[Dictionary]:
	var seed_val: float = float(prop_id.hash() & 0xffff)
	var st_steel := _make_st()
	var st_conc := _make_st()
	var st_snow := _make_st()

	var min_y: float = centered_aabb.position.y
	var max_y: float = centered_aabb.end.y
	var sx: float = maxf(0.4, centered_aabb.size.x)
	var sy: float = maxf(0.4, centered_aabb.size.y)
	var sz: float = maxf(0.4, centered_aabb.size.z)
	var thick: float = clampf(minf(sx, sz) * 0.04, 0.03, 0.32)

	# 5-7 crooked rusted steel rebar rods / broken roof beams jutting from upper roof edge
	var rod_count: int = 5 + int(floor(_seeded(seed_val + 1.0) * 3.0))
	for i in range(rod_count):
		var a: float = _seeded(seed_val + float(i) * 3.1) * TAU
		var rx: float = cos(a) * sx * 0.38
		var rz: float = sin(a) * sz * 0.38
		var r_len: float = sy * (0.10 + _seeded(seed_val + float(i) * 7.3) * 0.16)
		var tilt_x: float = (_seeded(seed_val + float(i) * 11.7) - 0.5) * sx * 0.25
		var tilt_z: float = (_seeded(seed_val + float(i) * 13.9) - 0.5) * sz * 0.25
		_st_add_beam(st_steel, Vector3(rx, max_y - sy * 0.08, rz), Vector3(rx + tilt_x, max_y + r_len, rz + tilt_z), thick)

	# 3-5 tilted concrete rubble chunks & windward snowdrift collar at base
	var rub_count: int = 3 + int(floor(_seeded(seed_val + 2.0) * 3.0))
	for i in range(rub_count):
		var a: float = (float(i) / float(rub_count)) * TAU + _seeded(seed_val + float(i) * 5.1) * 0.6
		var dist: float = 0.52 * maxf(sx, sz) * (0.85 + _seeded(seed_val + float(i) * 9.3) * 0.25)
		var rsz := Vector3(sx * 0.18, sy * 0.09, sz * 0.16)
		var rxf := Transform3D(Basis.from_euler(Vector3(0.26, a, -0.22)), Vector3(cos(a) * dist, min_y + rsz.y * 0.38, sin(a) * dist))
		_st_add_box(st_conc, rxf, rsz)

	var collar_r: float = 0.55 * Vector2(sx, sz).length()
	_st_add_prism(st_snow, Transform3D(Basis.IDENTITY, Vector3(0.0, min_y + sy * 0.02, 0.0)), collar_r * 1.06, collar_r * 0.72, sy * 0.10, 7)

	var out: Array[Dictionary] = []
	for pair in [[st_steel, "proc_steel", 4.0], [st_conc, "proc_conc", 0.0], [st_snow, "proc_snow", 1.0]]:
		var am: ArrayMesh = (pair[0] as SurfaceTool).commit()
		if am == null or am.get_surface_count() == 0:
			continue
		var mat := ShaderMaterial.new()
		mat.shader = _apoc_prop_shader
		mat.set_shader_parameter("u_has_tex", 0.0)
		mat.set_shader_parameter("u_base_col", (_shared_apoc_mats[pair[1]] as StandardMaterial3D).albedo_color)
		mat.set_shader_parameter("u_is_building", 1.0)
		mat.set_shader_parameter("u_mat_kind", float(pair[2]))
		mat.set_shader_parameter("u_base_rough", 0.85)
		mat.set_shader_parameter("u_base_metal", 0.55 if float(pair[2]) > 3.5 else 0.12)
		am.surface_set_material(0, mat)
		out.append({"mesh": am, "local_xf": Transform3D.IDENTITY, "mat": mat})
	return out


func _deform_cc0_building_mesh(dup_mesh: ArrayMesh, min_y: float, height: float, prop_seed: float) -> void:
	# Apply deterministic upper-story corner sag/collapse to low-poly CC0 buildings
	var safe_h: float = maxf(height, 0.05)
	var sign_x: float = 1.0 if _seeded(prop_seed + 1.0) >= 0.5 else -1.0
	var sign_z: float = 1.0 if _seeded(prop_seed + 2.0) >= 0.5 else -1.0
	var sag_amt: float = 0.16 + _seeded(prop_seed + 3.0) * 0.14
	var src_surfaces: Array = []
	for si in range(dup_mesh.get_surface_count()):
		var mat: Material = dup_mesh.surface_get_material(si)
		var arr: Array = dup_mesh.surface_get_arrays(si)
		var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var norms: PackedVector3Array = arr[Mesh.ARRAY_NORMAL] if arr[Mesh.ARRAY_NORMAL] != null else PackedVector3Array()
		for vi in range(verts.size()):
			var v: Vector3 = verts[vi]
			var h_frac: float = clampf((v.y - min_y) / safe_h, 0.0, 1.0)
			if h_frac > 0.50:
				var excess: float = (h_frac - 0.50) / 0.50
				var corner_m: float = clampf(0.45 + 0.55 * (sign_x * signf(v.x) * 0.5 + sign_z * signf(v.z) * 0.5), 0.15, 1.0)
				v.y -= corner_m * excess * safe_h * sag_amt
				v.x *= (1.0 - excess * 0.07 * corner_m)
				v.z *= (1.0 - excess * 0.07 * corner_m)
				verts[vi] = v
				if vi < norms.size():
					norms[vi] = (norms[vi] + Vector3(sign_x * 0.18, 0.12, sign_z * 0.18) * excess).normalized()
		arr[Mesh.ARRAY_VERTEX] = verts
		if norms.size() == verts.size():
			arr[Mesh.ARRAY_NORMAL] = norms
		src_surfaces.append({"arr": arr, "mat": mat})
	dup_mesh.clear_surfaces()
	for s_info in src_surfaces:
		dup_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s_info["arr"])
		if s_info["mat"] != null:
			dup_mesh.surface_set_material(dup_mesh.get_surface_count() - 1, s_info["mat"])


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
	float bottom_fade = smoothstep(0.04, 0.36, UV.y);
	float top_fade = 1.0 - smoothstep(0.56, 0.94, UV.y);
	float mask = u_is_mid > 0.5 ? tex.a : 1.0;
	float alpha = mask * bottom_fade * top_fade * u_opacity;
	if (alpha < 0.02) {
		discard;
	}
	float lum = dot(tex.rgb, vec3(0.299, 0.587, 0.114));
	vec3 cold = mix(tex.rgb, vec3(lum) * vec3(0.82, 0.90, 0.98), 0.42);
	vec3 col = mix(cold, u_fog_color, clamp(u_fog_mix + (1.0 - UV.y) * 0.30, 0.0, 0.96));
	ALBEDO = clamp(col, vec3(0.0), vec3(0.86));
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


func _ridge_noise(ang: float, salt: float) -> float:
	var r1: float = 1.0 - absf(sin(ang * 4.0 + salt))
	var r2: float = 1.0 - absf(sin(ang * 9.0 - salt * 1.6))
	var r3: float = 1.0 - absf(sin(ang * 19.0 + salt * 2.3))
	var r4: float = 0.5 + 0.5 * sin(ang * 33.0 - salt * 0.9)
	var crest: float = pow(r1, 1.45) * 0.50 + pow(r2, 1.65) * 0.28 + r3 * 0.15 + r4 * 0.07
	return clampf(crest, 0.0, 1.0)


func _add_facing_tri(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, ca: Color, cb: Color, cc: Color, toward: Vector3) -> void:
	var nrm: Vector3 = (b - a).cross(c - a)
	if nrm.length_squared() < 1e-6:
		return
	if nrm.dot(toward) < 0.0:
		var swap_v: Vector3 = b
		b = c
		c = swap_v
		var swap_c: Color = cb
		cb = cc
		cc = swap_c
		nrm = -nrm
	nrm = nrm.normalized()
	st.set_normal(nrm)
	st.set_color(ca)
	st.add_vertex(a)
	st.set_normal(nrm)
	st.set_color(cb)
	st.add_vertex(b)
	st.set_normal(nrm)
	st.set_color(cc)
	st.add_vertex(c)


# Atmospheric alpine horizon ridge ring with deep grounded chasm skirts and smooth normals.
func _build_ridge_ring(radius: float, foot_in: float, back_out: float, h_lo: float, h_hi: float, haze: float, segs: int, salt: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var fog := Color(0.70, 0.77, 0.84)
	var snow := Color(0.82, 0.87, 0.92).lerp(fog, haze)
	var rock := Color(0.32, 0.38, 0.46).lerp(fog, haze * 0.85)
	for i in range(segs):
		var a0: float = TAU * float(i) / float(segs)
		var a1: float = TAU * float(i + 1) / float(segs)
		var k0: float = _ridge_noise(a0, salt)
		var k1: float = _ridge_noise(a1, salt)
		var h0: float = lerpf(h_lo, h_hi, k0)
		var h1: float = lerpf(h_lo, h_hi, k1)
		var foot0: float = -132.0 + _ridge_noise(a0, salt + 9.0) * 18.0
		var foot1: float = -132.0 + _ridge_noise(a1, salt + 9.0) * 18.0
		var c0: float = cos(a0)
		var s0: float = sin(a0)
		var c1: float = cos(a1)
		var s1: float = sin(a1)
		var r_foot: float = radius - foot_in
		var r_spur: float = radius - foot_in * 0.42
		var r_back: float = radius + back_out
		var spur_h0: float = lerpf(foot0, h0, 0.54) + (_ridge_noise(a0 * 1.5, salt + 4.4) - 0.5) * 26.0
		var spur_h1: float = lerpf(foot1, h1, 0.54) + (_ridge_noise(a1 * 1.5, salt + 4.4) - 0.5) * 26.0
		var p0f := Vector3(c0 * r_foot, foot0, s0 * r_foot)
		var p1f := Vector3(c1 * r_foot, foot1, s1 * r_foot)
		var p0s := Vector3(c0 * r_spur, spur_h0, s0 * r_spur)
		var p1s := Vector3(c1 * r_spur, spur_h1, s1 * r_spur)
		var p0c := Vector3(c0 * radius, h0, s0 * radius)
		var p1c := Vector3(c1 * radius, h1, s1 * radius)
		var p0b := Vector3(c0 * r_back, h0 * 0.36 - 42.0, s0 * r_back)
		var p1b := Vector3(c1 * r_back, h1 * 0.36 - 42.0, s1 * r_back)
		var run: float = maxf(foot_in, 1.0)
		var steep0: float = clampf((h0 - foot0) / run / 2.2, 0.0, 1.0)
		var steep1: float = clampf((h1 - foot1) / run / 2.2, 0.0, 1.0)
		var f0: Color = rock.lerp(snow, 0.16)
		var f1: Color = rock.lerp(snow, 0.16)
		var m0: Color = snow.lerp(rock, steep0 * 0.58)
		var m1: Color = snow.lerp(rock, steep1 * 0.58)
		var mid0 := Vector3(c0, 0.0, s0)
		var inward0: Vector3 = -mid0
		_add_facing_tri(st, p0f, p1f, p1s, f0, f1, m1, inward0)
		_add_facing_tri(st, p0f, p1s, p0s, f0, m1, m0, inward0)
		_add_facing_tri(st, p0s, p1s, p1c, m0, m1, snow, inward0)
		_add_facing_tri(st, p0s, p1c, p0c, m0, snow, snow, inward0)
		var cap_toward := Vector3.UP * 1.6 + inward0 * 0.35
		_add_facing_tri(st, p0c, p1c, p1b, snow, snow, rock, cap_toward)
		_add_facing_tri(st, p0c, p1b, p0b, snow, rock, rock, cap_toward)
	return st.commit()


func _build_sky_cylinders() -> void:
	_sky_pivot = Node3D.new()
	_sky_pivot.name = "HorizonCylinders"
	_sky_pivot.position = Vector3(GameData.TRAIN_TOTAL_LEN * 0.5, 0.0, 0.0)
	add_child(_sky_pivot)

	# Painted biome art stays on the far cylinder only, behind the solid ridges, as sky and haze.
	var far_mesh := CylinderMesh.new()
	far_mesh.top_radius = 3600.0
	far_mesh.bottom_radius = 3600.0
	far_mesh.height = 1330.0
	far_mesh.radial_segments = 48
	far_mesh.cap_top = false
	far_mesh.cap_bottom = false
	_far_mat = _make_fog_cyl_shader(0.76, 3.0, false)
	_far_mat.set_shader_parameter("u_fog_mix", 0.68)
	_far_cyl = MeshInstance3D.new()
	_far_cyl.mesh = far_mesh
	_far_cyl.material_override = _far_mat
	_far_cyl.position.y = 260.0
	_far_cyl.extra_cull_margin = 5000.0
	_far_cyl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_sky_pivot.add_child(_far_cyl)

	var ridge_shader := Shader.new()
	ridge_shader.code = """
shader_type spatial;
render_mode cull_disabled, specular_disabled;

uniform vec3 u_ridge_snow : source_color = vec3(0.80, 0.86, 0.92);
uniform vec3 u_ridge_rock : source_color = vec3(0.28, 0.34, 0.42);
uniform vec3 u_fog_color : source_color = vec3(0.42, 0.50, 0.58);
uniform float u_fog_density = 0.0016;
uniform vec3 u_sun_dir = vec3(0.54, 0.50, -0.68);

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

float rh21(vec2 p) {
	p = fract(p * vec2(127.1, 311.7));
	p += dot(p, p + 34.23);
	return fract(p.x * p.y);
}

float rvnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(rh21(i), rh21(i + vec2(1.0, 0.0)), u.x),
		mix(rh21(i + vec2(0.0, 1.0)), rh21(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 n = normalize(v_world_nrm);
	float crag_n = rvnoise(v_world_pos.xz * 0.0045 + vec2(v_world_pos.y * 0.008)) * 0.65
		+ rvnoise(v_world_pos.xz * 0.014 - vec2(v_world_pos.y * 0.018)) * 0.35;
	float strata_n = sin(v_world_pos.y * 0.095 + crag_n * 4.2) * 0.5 + 0.5;
	float upness = clamp(abs(n.y) + (crag_n - 0.5) * 0.34, 0.0, 1.0);

	// Elevation snowline transition with wind-swept avalanche chutes & rock strata
	float snowline = smoothstep(26.0, 148.0, v_world_pos.y + (crag_n - 0.45) * 52.0);
	float slope_snow = smoothstep(0.18, 0.56, upness);
	float snow_mask = clamp(snowline * (0.42 + 0.58 * slope_snow) + smoothstep(155.0, 240.0, v_world_pos.y) * 0.45, 0.0, 1.0);

	vec3 rock_col = mix(u_ridge_rock * 0.64, u_ridge_rock * 1.05, strata_n * 0.55 + crag_n * 0.45);
	vec3 snow_col = mix(u_ridge_snow * 0.74, u_ridge_snow * 0.94, crag_n);
	vec3 surf_col = mix(rock_col, snow_col, snow_mask);
	surf_col = mix(surf_col, COLOR.rgb * 0.92, 0.22);

	// Atmospheric directional sun/sky shading relief & ridge-crest rim scatter
	vec3 sdir = normalize(u_sun_dir);
	float sun_wrap = clamp(dot(n, sdir) * 0.5 + 0.5, 0.0, 1.0);
	float sky_hemi = clamp(n.y * 0.5 + 0.5, 0.0, 1.0);
	vec3 shade_tint = mix(u_fog_color * 0.68, vec3(0.96, 0.98, 1.0), sun_wrap * 0.68 + sky_hemi * 0.32);
	surf_col *= shade_tint;

	// Smooth exponential distance + low-horizon mist blend into _current_fog_color & _far_cyl
	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float dist_haze = 1.0 - exp(-dist * max(u_fog_density, 0.0010) * 0.62);
	float low_mist = 1.0 - smoothstep(-35.0, 68.0, v_world_pos.y);
	float haze_f = clamp(dist_haze * 0.72 + low_mist * 0.52, 0.0, 0.94);

	ALBEDO = clamp(mix(surf_col, u_fog_color * 0.92, haze_f), vec3(0.0), vec3(0.85));
	ROUGHNESS = mix(0.92, 0.82, snow_mask);
	METALLIC = 0.02;
}
"""
	_ridge_mat = ShaderMaterial.new()
	_ridge_mat.shader = ridge_shader
	# radius, foot run, back run, crest low, crest high, haze, segments, salt, parallax
	var layers: Array = [
		[1360.0, 185.0, 240.0, 78.0, 248.0, 0.14, 128, 1.3, 0.00024],
		[1820.0, 210.0, 280.0, 62.0, 198.0, 0.42, 108, 4.1, 0.00013],
		[2340.0, 240.0, 320.0, 46.0, 154.0, 0.68, 88, 8.7, 0.00007],
	]
	for layer in layers:
		var spin := Node3D.new()
		spin.name = "RidgeSpin"
		_sky_pivot.add_child(spin)
		var mi := MeshInstance3D.new()
		mi.mesh = _build_ridge_ring(layer[0], layer[1], layer[2], layer[3], layer[4], layer[5], int(layer[6]), layer[7])
		mi.material_override = _ridge_mat
		mi.extra_cull_margin = 5000.0
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		spin.add_child(mi)
		_ridge_spins.append(spin)
		_ridge_rates.append(float(layer[8]))

	for cid in GameData.CONTINENT_ORDER:
		var path: String = "res://assets/biomes/%s-far.png" % cid
		if ResourceLoader.exists(path):
			_far_tex_cache[cid] = load(path)
	if _far_tex_cache.has("europe"):
		_far_mat.set_shader_parameter("u_map", _far_tex_cache["europe"])
		_far_mat.set_shader_parameter("u_has_map", 1.0)
		_last_far_biome = "europe"
	var av_far_path: String = "res://assets/biomes/avalanche-tunnel-far.png"
	if ResourceLoader.exists(av_far_path):
		_avalanche_far_tex = load(av_far_path) as Texture2D


# Sector weight for the Avalanche Tunnel (trestle_gorge, loop s 4500..5400): 1.0 across
# 4560..5340, smooth fade to 0 at 4380 / 5520. Sub-Glacial Bore (9900..10800) stays untouched.
func _avalanche_w(ws: float) -> float:
	var s: float = fposmod(ws, TrackSpline.TRACK_CYCLE_LEN)
	if s >= 4620.0 and s <= 5340.0:
		return 1.0
	if s > 4480.0 and s < 4620.0:
		return smoothstep(4480.0, 4620.0, s)
	if s > 5340.0 and s < 5520.0:
		return 1.0 - smoothstep(5340.0, 5520.0, s)
	return 0.0


func _avalanche_mountain_material(ao_path: String) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://assets/biomes/avalanche_mountain.gdshader") as Shader
	if ResourceLoader.exists(ao_path):
		m.set_shader_parameter("u_ao", load(ao_path))
		m.set_shader_parameter("u_use_ao", 1.0)
	else:
		m.set_shader_parameter("u_use_ao", 0.0)
	# The right-side (+Z) GLBs were exported with inverted normals; flip them so the
	# cliff faces toward the track catch the sun instead of rendering black.
	m.set_shader_parameter("u_flip_normals", 1.0 if "_right_" in ao_path else 0.0)
	return m


func _apply_avalanche_material(n: Node, mat: ShaderMaterial) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if mi.mesh != null:
			for si in range(mi.mesh.get_surface_count()):
				mi.set_surface_override_material(si, mat)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.extra_cull_margin = 64.0
	for ch in n.get_children():
		_apply_avalanche_material(ch, mat)


func _build_avalanche_mountains() -> void:
	var root := Node3D.new()
	root.name = "AvalancheTunnelMountains"
	add_child(root)
	var mats: Dictionary = {}
	for key in ["left_a", "left_b", "right_a", "right_b"]:
		mats[key] = _avalanche_mountain_material("res://models/biomes/avalanche_mtn_%s_ao.png" % key)
	for side_name in ["left", "right"]:
		for i in range(AVALANCHE_SLOTS_PER_SIDE):
			var slot := Node3D.new()
			slot.name = "AvalancheMtn_%s_%d" % [side_name, i]
			slot.visible = false
			for variant in ["a", "b"]:
				var key: String = "%s_%s" % [side_name, variant]
				var path: String = "res://models/biomes/avalanche_mtn_%s.glb" % key
				if not ResourceLoader.exists(path):
					push_warning("Avalanche mountain missing: " + path)
					continue
				var inst := _load_glb(path)
				inst.name = variant
				_apply_avalanche_material(inst, mats[key] as ShaderMaterial)
				slot.add_child(inst)
			root.add_child(slot)
			_avalanche_mtns.append(slot)


func _update_avalanche_mountains(track: TrackSpline) -> void:
	if _avalanche_mtns.is_empty():
		return
	var step: float = AVALANCHE_SEG_LEN
	var off: float = fposmod(track.scroll_s, step)
	for i in range(_avalanche_mtns.size()):
		var slot: Node3D = _avalanche_mtns[i]
		var k: int = i % AVALANCHE_SLOTS_PER_SIDE
		var u: float = -960.0 + float(k) * step - off
		track.eval_frame(u)
		var w: float = _avalanche_w(track.ev_world_s)
		if w <= 0.002 or u < -1060.0 or u > 1740.0:
			slot.visible = false
			continue
		slot.visible = true
		# Rise / sink smoothly at the sector ends so the walls never pop in or out
		var sink: float = (1.0 - w) * AVALANCHE_SINK_M
		slot.transform = Transform3D(Basis(track.ev_tan, track.ev_up, track.ev_right), track.ev_pos - track.ev_up * (0.8 + sink))
		# Keep a/b alternation locked to world position so recycled slots never swap variant visibly
		var seg_idx: int = int(floor(track.ev_world_s / step + 0.5))
		var want_b: bool = (seg_idx & 1) == 1
		for ch in slot.get_children():
			(ch as Node3D).visible = (String(ch.name) == "b") == want_b


func _update_avalanche_backdrop(track: TrackSpline, bid: String) -> void:
	var want: bool = _avalanche_far_tex != null and _avalanche_w(track.scroll_s + TrackSpline.U_REF) > 0.5
	if want:
		if not _avalanche_backdrop_on or _avalanche_applied_far != "avalanche":
			_far_mat.set_shader_parameter("u_map", _avalanche_far_tex)
			_far_mat.set_shader_parameter("u_has_map", 1.0)
			_avalanche_applied_far = "avalanche"
		_avalanche_backdrop_on = true
	elif _avalanche_backdrop_on:
		_avalanche_backdrop_on = false
		var restore: String = bid if _far_tex_cache.has(bid) else _last_far_biome
		if _far_tex_cache.has(restore):
			_far_mat.set_shader_parameter("u_map", _far_tex_cache[restore])
			_far_mat.set_shader_parameter("u_has_map", 1.0)
		_avalanche_applied_far = restore




func _spiral_terrain_suppress_w(ws: float) -> float:
	var s: float = fposmod(ws, TrackSpline.TRACK_CYCLE_LEN)
	if s >= 3520.0 and s <= 4580.0:
		return 1.0
	if s > 3400.0 and s < 3520.0:
		return smoothstep(3400.0, 3520.0, s)
	if s > 4580.0 and s < 4700.0:
		return 1.0 - smoothstep(4580.0, 4700.0, s)
	return 0.0


func _spiral_massif_material() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://assets/biomes/avalanche_mountain.gdshader") as Shader
	m.set_shader_parameter("u_use_ao", 0.0)
	m.set_shader_parameter("u_flip_normals", 0.0)
	m.set_shader_parameter("u_rock_dark", Vector3(0.18, 0.21, 0.26))
	m.set_shader_parameter("u_rock_light", Vector3(0.38, 0.43, 0.50))
	m.set_shader_parameter("u_snow", Vector3(0.80, 0.85, 0.90))
	m.set_shader_parameter("u_snow_shade", Vector3(0.58, 0.68, 0.80))
	return m


func _apply_spiral_cull_margin(n: Node, margin: float) -> void:
	if n is MeshInstance3D:
		(n as MeshInstance3D).extra_cull_margin = margin
	for ch in n.get_children():
		_apply_spiral_cull_margin(ch, margin)


func _build_spiral_arch_pier_mesh() -> ArrayMesh:
	var st := _make_st()
	# Grounded tapered stone pier column extending deep into rock/chasm (y = -182..-2)
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -92.0, 0.0)), Vector3(3.1, 180.0, 9.2))
	# Stepped lower batter plinth
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -122.0, 0.0)), Vector3(4.4, 120.0, 11.4))
	# Upper pier capital corbel supporting the deck
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -2.4, 0.0)), Vector3(4.2, 2.0, 10.2))
	# Curved stone arch ring spanning 19.0 m forward to the next pier
	var span: float = SPIRAL_PIER_STEP
	var half_span: float = span * 0.5
	var arch_r: float = half_span - 1.2
	var segs: int = 8
	for k in range(segs):
		var a0: float = PI * float(k) / float(segs)
		var a1: float = PI * float(k + 1) / float(segs)
		var am: float = 0.5 * (a0 + a1)
		var x0: float = half_span - cos(a0) * arch_r
		var y0: float = -1.6 - arch_r * (1.0 - sin(a0))
		var x1: float = half_span - cos(a1) * arch_r
		var y1: float = -1.6 - arch_r * (1.0 - sin(a1))
		var xm: float = 0.5 * (x0 + x1)
		var ym: float = 0.5 * (y0 + y1)
		var dx: float = x1 - x0
		var dy: float = y1 - y0
		var seg_len: float = maxf(0.5, sqrt(dx * dx + dy * dy)) + 0.35
		var ang: float = atan2(dy, dx)
		_st_add_box(st, Transform3D(Basis(Vector3.BACK, ang), Vector3(xm, ym - 0.55, 0.0)), Vector3(seg_len, 1.35, 8.8))
		# Spandrel infill between arch ring and deck underside
		var sp_top: float = -1.4
		var sp_bot: float = ym
		var sp_h: float = sp_top - sp_bot
		if sp_h > 0.35:
			_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(xm, 0.5 * (sp_top + sp_bot), 0.0)), Vector3(absf(dx) + 0.25, sp_h, 8.4))
	# Stone parapet guardrails along both sides of the bay
	for side in [-1.0, 1.0]:
		var zs: float = float(side)
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(half_span, 0.15, zs * 4.65)), Vector3(span + 0.3, 1.1, 0.62))
	return st.commit()


func _build_spiral_portal_pier_mesh() -> ArrayMesh:
	var st := _make_st()
	# Extra-wide twin flanking stone portal columns (z = +/-30.0 m, inner clear span ~55 m) so the
	# curving lower exit track passes cleanly beneath the upper deck with >= 6 m lateral clearance
	# from every column across the entire tangential crossing (s = 3630..3740).
	for side in [-1.0, 1.0]:
		var zs: float = float(side)
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -92.0, zs * 30.0)), Vector3(3.6, 180.0, 4.0))
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -122.0, zs * 30.6)), Vector3(4.8, 120.0, 5.2))
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -4.6, zs * 28.6)), Vector3(4.4, 6.0, 5.4))
		# Diagonal haunch struts bracing the overhead portal girder onto the flanking towers
		_st_add_beam(st, Vector3(0.0, -16.0, zs * 28.0), Vector3(0.0, -3.2, zs * 14.5), 2.4)
	# Heavy overhead stone portal beam & parapet deck directly under the upper rails (~48+ m above lower train)
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -2.6, 0.0)), Vector3(3.8, 2.8, 63.6))
	# Longitudinal deck spandrel & parapets bridging the 19 m portal bay continuously with adjacent arches
	var span: float = SPIRAL_PIER_STEP
	var half_span: float = span * 0.5
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(half_span, -2.0, 0.0)), Vector3(span + 0.4, 1.8, 9.2))
	for side in [-1.0, 1.0]:
		var zs: float = float(side)
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(half_span, 0.15, zs * 4.65)), Vector3(span + 0.3, 1.1, 0.62))
	return st.commit()


func _build_spiral_descent() -> void:
	_spiral_massif_root = Node3D.new()
	_spiral_massif_root.name = "SpiralDescentMassif"
	_spiral_massif_root.visible = false
	add_child(_spiral_massif_root)

	var glb_path: String = "res://models/biomes/spiral_descent_massif.glb"
	if ResourceLoader.exists(glb_path):
		var inst := _load_glb(glb_path)
		inst.name = "MassifMesh"
		var mat := _spiral_massif_material()
		_apply_avalanche_material(inst, mat)
		_apply_spiral_cull_margin(inst, 512.0)
		_spiral_massif_root.add_child(inst)
	else:
		push_warning("Spiral Descent massif missing: " + glb_path)

	var stone_mat := StandardMaterial3D.new()
	stone_mat.albedo_color = Color8(148, 154, 162)
	stone_mat.roughness = 0.86
	if ResourceLoader.exists("res://textures/pbr/concrete_albedo.jpg"):
		stone_mat.albedo_texture = load("res://textures/pbr/concrete_albedo.jpg")
		stone_mat.roughness_texture = load("res://textures/pbr/concrete_rough.jpg")
		stone_mat.uv1_triplanar = true
		stone_mat.uv1_scale = Vector3(0.10, 0.10, 0.10)

	_spiral_piers_mm = _make_mm(_build_spiral_arch_pier_mesh(), SPIRAL_PIER_MAX, stone_mat, "SpiralArchPiers")
	_spiral_piers_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_spiral_piers_mm.extra_cull_margin = 128.0

	_spiral_portals_mm = _make_mm(_build_spiral_portal_pier_mesh(), SPIRAL_PORTAL_MAX, stone_mat, "SpiralPortalPiers")
	_spiral_portals_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_spiral_portals_mm.extra_cull_margin = 128.0


func _update_spiral_descent(track: TrackSpline) -> void:
	if _spiral_massif_root == null or _spiral_piers_mm == null or _spiral_portals_mm == null:
		return
	var zero_xf := Transform3D(Basis.from_scale(Vector3.ZERO), Vector3(0.0, -300.0, 0.0))
	var cycle: float = TrackSpline.TRACK_CYCLE_LEN
	var s_mod: float = fposmod(track.scroll_s, cycle)
	var u_mid: float = TrackSpline.SPIRAL_CENTER_S - s_mod
	if u_mid > cycle * 0.5:
		u_mid -= cycle
	elif u_mid < -cycle * 0.5:
		u_mid += cycle

	var pier_mm: MultiMesh = _spiral_piers_mm.multimesh
	var portal_mm: MultiMesh = _spiral_portals_mm.multimesh

	if u_mid < TrackSpline.U_MIN + 16.0 or u_mid > TrackSpline.U_MAX - 16.0:
		_spiral_massif_root.visible = false
		_spiral_active_piers = 0
		_spiral_active_portals = 0
		for i in range(SPIRAL_PIER_MAX):
			pier_mm.set_instance_transform(i, zero_xf)
		for i in range(SPIRAL_PORTAL_MAX):
			portal_mm.set_instance_transform(i, zero_xf)
		return

	track.eval_frame(u_mid)
	var yaw0: float = track.ev_yaw + PI
	var b0 := Basis(Vector3.UP, -yaw0)
	var origin: Vector3 = track.ev_pos - b0 * Vector3(0.0, TrackSpline.SPIRAL_DROP_M * 0.5, -TrackSpline.SPIRAL_RADIUS_M)
	# Smooth horizon rise/sink at the far spline edges so the distant massif never pops in abruptly.
	var fade_in: float = 1.0 - smoothstep(1340.0, TrackSpline.U_MAX - 24.0, u_mid)
	var fade_out: float = smoothstep(TrackSpline.U_MIN + 24.0, -720.0, u_mid)
	var massif_w: float = clampf(minf(fade_in, fade_out), 0.0, 1.0)
	var massif_sink: float = (1.0 - massif_w) * 320.0
	_spiral_massif_root.visible = massif_w > 0.002
	_spiral_massif_root.transform = Transform3D(b0, origin - Vector3(0.0, massif_sink, 0.0))

	var p_idx: int = 0
	var pt_idx: int = 0
	var ws: float = SPIRAL_PIER_START_S
	while ws <= SPIRAL_PIER_END_S + 0.01:
		var u: float = u_mid + (ws - TrackSpline.SPIRAL_CENTER_S)
		if u >= -860.0 and u <= 1530.0:
			track.eval_frame(u)
			var xf := Transform3D(Basis(Vector3.UP, -track.ev_yaw), track.ev_pos - Vector3(0.0, 0.8, 0.0))
			if ws >= SPIRAL_PORTAL_MIN_S and ws <= SPIRAL_PORTAL_MAX_S:
				if pt_idx < SPIRAL_PORTAL_MAX:
					portal_mm.set_instance_transform(pt_idx, xf)
					pt_idx += 1
			else:
				if p_idx < SPIRAL_PIER_MAX:
					pier_mm.set_instance_transform(p_idx, xf)
					p_idx += 1
		ws += SPIRAL_PIER_STEP

	_spiral_active_piers = p_idx
	_spiral_active_portals = pt_idx
	for i in range(p_idx, SPIRAL_PIER_MAX):
		pier_mm.set_instance_transform(i, zero_xf)
	for i in range(pt_idx, SPIRAL_PORTAL_MAX):
		portal_mm.set_instance_transform(i, zero_xf)


func _build_abyss_floor() -> void:
	var abyss := MeshInstance3D.new()
	abyss.name = "PolarAbyss"
	var p := PlaneMesh.new()
	p.size = Vector2(7600.0, 6400.0)
	var chasm_shader := Shader.new()
	chasm_shader.code = """
shader_type spatial;
render_mode unshaded, cull_disabled;

uniform float u_scroll_s = 0.0;
uniform float u_time = 0.0;
uniform vec3 u_fog_color : source_color = vec3(0.28, 0.36, 0.44);
uniform vec3 u_pool_tint : source_color = vec3(0.36, 0.50, 0.62);
uniform float u_fog_density = 0.0020;

varying vec3 v_world_pos;

vec2 hash2(vec2 p) {
	p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
	return fract(sin(p) * 43758.5453123);
}

vec2 voronoi_edge(vec2 x) {
	vec2 n = floor(x);
	vec2 f = fract(x);
	float md1 = 8.0;
	float md2 = 8.0;
	float id = 0.0;
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 g = vec2(float(i), float(j));
			vec2 o = hash2(n + g);
			vec2 r = g + o - f;
			float d = dot(r, r);
			if (d < md1) {
				md2 = md1;
				md1 = d;
				id = o.x;
			} else if (d < md2) {
				md2 = d;
			}
		}
	}
	return vec2(sqrt(md2) - sqrt(md1), id);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = vec2((v_world_pos.x + u_scroll_s) * 0.012, v_world_pos.z * 0.012);
	vec2 v1 = voronoi_edge(p);
	vec2 v2 = voronoi_edge(p * 2.35 + vec2(3.7, 1.9));
	float fissure1 = 1.0 - smoothstep(0.03, 0.16, v1.x);
	float fissure2 = 1.0 - smoothstep(0.02, 0.11, v2.x);
	float fissure = clamp(fissure1 * 0.95 + fissure2 * 0.55, 0.0, 1.0);

	vec3 floe_col = mix(mix(vec3(0.40, 0.56, 0.70), u_pool_tint, 0.35), vec3(0.72, 0.84, 0.94), v1.y * 0.7 + 0.15);
	vec3 abyss_col = mix(vec3(0.024, 0.078, 0.133), vec3(0.094, 0.314, 0.447), 0.5 + 0.5 * sin(u_time * 0.4 + v1.y * 10.0));
	float ridge_glint = smoothstep(0.14, 0.24, v1.x) * (1.0 - smoothstep(0.24, 0.38, v1.x));
	vec3 col = mix(floe_col, abyss_col, fissure) + vec3(0.32, 0.48, 0.62) * ridge_glint * 0.38;

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float fd = dist * u_fog_density;
	float fog_f = 1.0 - exp(-(fd * fd));
	ALBEDO = mix(col, u_fog_color, clamp(fog_f, 0.0, 1.0));
}
"""
	_chasm_mat = ShaderMaterial.new()
	_chasm_mat.shader = chasm_shader
	abyss.mesh = p
	abyss.material_override = _chasm_mat
	abyss.position = Vector3(GameData.TRAIN_TOTAL_LEN * 0.5, -110.0, 0.0)
	abyss.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(abyss)


func _build_ribbons_and_terrain() -> void:
	_terrain_mat = _make_terrain_shader()

	_terrain_left_mesh = ArrayMesh.new()
	_terrain_right_mesh = ArrayMesh.new()
	_terrain_left_mi = MeshInstance3D.new()
	_terrain_left_mi.mesh = _terrain_left_mesh
	_terrain_left_mi.material_override = _terrain_mat
	_terrain_left_mi.extra_cull_margin = 4000.0
	_terrain_left_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_terrain_right_mi = MeshInstance3D.new()
	_terrain_right_mi.mesh = _terrain_right_mesh
	_terrain_right_mi.material_override = _terrain_mat
	_terrain_right_mi.extra_cull_margin = 4000.0
	_terrain_right_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_terrain_left_mi)
	add_child(_terrain_right_mi)

	var ballast_tex: Dictionary = MeridianProceduralTextures.get_ballast_textures()
	var ballast_mat := StandardMaterial3D.new()
	ballast_mat.albedo_color = Color8(164, 176, 190)
	ballast_mat.albedo_texture = ballast_tex["albedo"]
	ballast_mat.roughness_texture = ballast_tex["rough"]
	ballast_mat.roughness = 0.95
	ballast_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	ballast_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_ballast_mesh = ArrayMesh.new()
	_ballast_mi = MeshInstance3D.new()
	_ballast_mi.mesh = _ballast_mesh
	_ballast_mi.material_override = ballast_mat
	_ballast_mi.extra_cull_margin = 4000.0
	_ballast_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_ballast_mi)

	var steel_tex: Dictionary = MeridianProceduralTextures.get_brushed_steel_textures()
	var rail_mat := StandardMaterial3D.new()
	rail_mat.albedo_color = Color8(152, 168, 184)
	rail_mat.albedo_texture = steel_tex["albedo"]
	rail_mat.roughness_texture = steel_tex["rough"]
	rail_mat.metallic = 0.90
	rail_mat.roughness = 0.28
	rail_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_rails_mesh = ArrayMesh.new()
	_rails_mi = MeshInstance3D.new()
	_rails_mi.mesh = _rails_mesh
	_rails_mi.material_override = rail_mat
	_rails_mi.extra_cull_margin = 4000.0
	_rails_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_rails_mi)

	var girder_mat := StandardMaterial3D.new()
	girder_mat.albedo_color = Color8(168, 180, 194)
	if ResourceLoader.exists("res://textures/pbr/concrete_albedo.jpg"):
		girder_mat.albedo_texture = load("res://textures/pbr/concrete_albedo.jpg")
		girder_mat.roughness_texture = load("res://textures/pbr/concrete_rough.jpg")
		girder_mat.uv1_triplanar = true
		girder_mat.uv1_world_triplanar = true
		girder_mat.uv1_scale = Vector3(0.08, 0.08, 0.08)
	else:
		var conc_tex: Dictionary = MeridianProceduralTextures.get_concrete_textures()
		girder_mat.albedo_texture = conc_tex["albedo"]
		girder_mat.roughness_texture = conc_tex["rough"]
	girder_mat.metallic = 0.14
	girder_mat.roughness = 0.88
	girder_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_girders_mesh = ArrayMesh.new()
	_girders_mi = MeshInstance3D.new()
	_girders_mi.mesh = _girders_mesh
	_girders_mi.material_override = girder_mat
	_girders_mi.extra_cull_margin = 4000.0
	_girders_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_girders_mi)

	# Continuous overhead catenary power lines (contact + sagging messenger + twin feeders)
	var cable_mat := StandardMaterial3D.new()
	cable_mat.albedo_color = Color8(28, 36, 44)
	cable_mat.metallic = 0.72
	cable_mat.roughness = 0.46
	cable_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_catenary_cables_mesh = ArrayMesh.new()
	_catenary_cables_mi = MeshInstance3D.new()
	_catenary_cables_mi.name = "OverheadCatenaryCables"
	_catenary_cables_mi.mesh = _catenary_cables_mesh
	_catenary_cables_mi.material_override = cable_mat
	_catenary_cables_mi.extra_cull_margin = 4000.0
	_catenary_cables_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_catenary_cables_mi)

	# Swooping parabolic steel suspension bridge cables draping tower-to-tower along viaducts
	_susp_cables_mesh = ArrayMesh.new()
	_susp_cables_mi = MeshInstance3D.new()
	_susp_cables_mi.name = "SuspensionCables"
	_susp_cables_mi.mesh = _susp_cables_mesh
	_susp_cables_mi.material_override = cable_mat
	_susp_cables_mi.extra_cull_margin = 4000.0
	_susp_cables_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_susp_cables_mi)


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


func _build_composite_catenary_mesh() -> ArrayMesh:
	var st := _make_st()
	# Vertical H-mast
	_st_add_box(st, Transform3D.IDENTITY, Vector3(0.32, 11.4, 0.34))
	# Cantilevered cross-arm
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, 5.2, -1.6)), Vector3(0.20, 0.24, 3.2))
	# Diagonal brace strut
	_st_add_beam(st, Vector3(0.0, 3.8, 0.0), Vector3(0.0, 5.2, -2.1), 0.14)
	# Insulator drop
	_st_add_prism(st, Transform3D(Basis.IDENTITY, Vector3(0.0, 4.75, -2.85)), 0.12, 0.16, 0.65, 6)
	# Snow cap
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, 5.42, -1.6)), Vector3(0.28, 0.14, 3.3))
	return st.commit()


func _build_viaduct_buttress_mesh() -> ArrayMesh:
	# Open monumental arched concrete railway viaduct: deep tapered piers, voussoir arch ring,
	# recessed spandrel relief pilasters, and deck parapets with full open-air sightlines into the chasm!
	var st := _make_st()
	var span: float = 32.0
	var arch_r: float = 12.2 # 24.4 m wide clear open arch window per 32 m bay!
	var crown_y: float = -3.0

	# Continuous upper viaduct deck slab, cornice ledges, and snow-capped parapet guardrails
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -1.55, 0.0)), Vector3(span + 0.4, 1.75, 8.8))
	for side in [-1.0, 1.0]:
		var zs: float = float(side)
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, -0.75, zs * 4.52)), Vector3(span + 0.4, 0.42, 0.54))
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, 0.05, zs * 4.55)), Vector3(span + 0.4, 1.15, 0.64))

	# Semicircular concrete arch ring (12 voussoir segments) + recessed spandrel wall & relief ribs
	var arch_segs: int = 12
	for k in range(arch_segs):
		var a0: float = PI * float(k) / float(arch_segs)
		var a1: float = PI * float(k + 1) / float(arch_segs)
		var x0: float = -cos(a0) * arch_r
		var y0: float = crown_y - arch_r * (1.0 - sin(a0))
		var x1: float = -cos(a1) * arch_r
		var y1: float = crown_y - arch_r * (1.0 - sin(a1))
		var xm: float = 0.5 * (x0 + x1)
		var ym: float = 0.5 * (y0 + y1)
		var dx: float = x1 - x0
		var dy: float = y1 - y0
		var seg_len: float = maxf(0.6, sqrt(dx * dx + dy * dy)) + 0.42
		var ang: float = atan2(dy, dx)
		# Molded arch ring projecting proud of spandrel faces
		_st_add_box(st, Transform3D(Basis(Vector3.BACK, ang), Vector3(xm, ym + 0.65, 0.0)), Vector3(seg_len, 1.65, 8.6))
		# Spandrel infill between top of arch ring and underside of upper deck (-2.3)
		var sp_top: float = -2.25
		var sp_bot: float = ym + 1.15
		var sp_h: float = sp_top - sp_bot
		if sp_h > 0.32:
			_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(xm, 0.5 * (sp_top + sp_bot), 0.0)), Vector3(absf(dx) + 0.30, sp_h, 7.8))
			if k == 1 or k == 2 or k == 9 or k == 10:
				# Vertical architectural spandrel pilaster ribs in the arch haunches
				_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(xm, 0.5 * (sp_top + sp_bot), 0.0)), Vector3(0.85, sp_h + 0.25, 8.4))
	# Central arch keystone corbel at crown
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, crown_y + 0.55, 0.0)), Vector3(1.75, 2.1, 9.0))

	# Deep tapered monumental concrete pier columns at x = +/- 14.25 m (join across bays into 7.5 m piers)
	for end_s in [-1.0, 1.0]:
		var px: float = float(end_s) * 14.25
		# Pier capital corbel & upper pier shaft (tucked within |z| <= 4.7 m near deck to clear cliffside snowbanks)
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(px, -2.4, 0.0)), Vector3(4.0, 1.9, 9.4))
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(px, -13.5, 0.0)), Vector3(3.8, 21.0, 9.0))
		# Springing-line impost molding at y = -15.2 m
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(px, -15.2, 0.0)), Vector3(4.3, 1.5, 9.8))
		# Mid-level tapered batter pier column (y = -23 .. -66)
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(px, -44.5, 0.0)), Vector3(4.4, 43.0, 11.2))
		# Deep chasm foundation plinth anchoring to y = -114 m
		_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(px, -89.0, 0.0)), Vector3(5.2, 50.0, 14.2))
		# Sloped exterior trapezoidal pilaster buttresses below y = -18 m
		for side in [-1.0, 1.0]:
			var zs: float = float(side)
			_st_add_box(st, Transform3D(Basis.from_euler(Vector3(zs * 0.055, 0.0, 0.0)), Vector3(px, -64.0, zs * 6.4)), Vector3(2.9, 92.0, 3.4))
	return st.commit()


func _build_icicle_cluster_mesh() -> ArrayMesh:
	var st := _make_st()
	var offs: Array = [-2.2, -1.35, -0.55, 0.25, 1.05, 1.95]
	var lens: Array = [1.8, 2.9, 1.4, 3.4, 2.2, 1.6]
	for k in range(offs.size()):
		var h: float = float(lens[k])
		_st_add_prism(st, Transform3D(Basis.IDENTITY, Vector3(float(offs[k]), -h * 0.5, 0.0)), 0.03, 0.16 + fmod(float(k) * 0.05, 0.12), h, 5)
	return st.commit()


func _build_milepost_mesh() -> ArrayMesh:
	var st := _make_st()
	# Frosted concrete/steel trackside kilometer marker post + angled signplate + snow cap
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, 1.35, 0.0)), Vector3(0.22, 2.70, 0.22))
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, 0.16, 0.0)), Vector3(0.56, 0.32, 0.56))
	_st_add_box(st, Transform3D(Basis.from_euler(Vector3(0.0, 0.24, 0.0)), Vector3(0.0, 2.28, -0.14)), Vector3(0.86, 0.64, 0.10))
	_st_add_box(st, Transform3D(Basis.IDENTITY, Vector3(0.0, 2.72, -0.08)), Vector3(0.92, 0.14, 0.34))
	return st.commit()


func _build_multimesh_props() -> void:
	var sl_box := BoxMesh.new()
	sl_box.size = Vector3(0.36, 0.14, 4.4)
	var sl_mat := StandardMaterial3D.new()
	sl_mat.albedo_color = Color8(32, 38, 46)
	sl_mat.roughness = 0.92
	_sleepers_mm = _make_mm(sl_box, SLEEPER_COUNT, sl_mat, "Sleepers")
	_sleepers_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var pier_mesh: ArrayMesh = _build_viaduct_buttress_mesh()
	var pier_mat := StandardMaterial3D.new()
	pier_mat.albedo_color = Color8(150, 160, 174)
	if ResourceLoader.exists("res://textures/pbr/concrete_albedo.jpg"):
		pier_mat.albedo_texture = load("res://textures/pbr/concrete_albedo.jpg")
		pier_mat.roughness_texture = load("res://textures/pbr/concrete_rough.jpg")
		pier_mat.uv1_triplanar = true
		pier_mat.uv1_world_triplanar = true
		pier_mat.uv1_scale = Vector3(0.08, 0.08, 0.08)
	else:
		var conc_tex_p: Dictionary = MeridianProceduralTextures.get_concrete_textures()
		pier_mat.albedo_texture = conc_tex_p["albedo"]
		pier_mat.roughness_texture = conc_tex_p["rough"]
	pier_mat.roughness = 0.88
	pier_mat.metallic = 0.14
	_piers_mm = _make_mm(pier_mesh, PIER_COUNT, pier_mat, "ViaductPiers")

	# Translucent hanging icicle clusters lining viaduct parapets & bridge ledges
	var ic_mesh: ArrayMesh = _build_icicle_cluster_mesh()
	var ic_mat := StandardMaterial3D.new()
	ic_mat.albedo_color = Color(0.86, 0.94, 1.0, 0.78)
	ic_mat.roughness = 0.16
	ic_mat.metallic = 0.08
	ic_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ic_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_icicles_mm = _make_mm(ic_mesh, ICICLE_COUNT, ic_mat, "ViaductIcicles")
	_icicles_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var cat_mesh: ArrayMesh = _build_composite_catenary_mesh()
	var cat_mat := StandardMaterial3D.new()
	cat_mat.albedo_color = Color8(56, 64, 72)
	cat_mat.roughness = 0.66
	cat_mat.metallic = 0.64
	_catenary_mm = _make_mm(cat_mesh, CATENARY_COUNT, cat_mat, "CatenaryPylons")
	for i in range(CATENARY_COUNT):
		var s_val: float = float(i) * 19.3
		var snapped: bool = _seeded(s_val + 2.0) < 0.16
		var lean_dir: float = 1.0 if _seeded(s_val + 1.0) >= 0.5 else -1.0
		var lean_ang: float = lean_dir * (0.04 + _seeded(s_val + 3.0) * 0.24)
		_catenary_seeds.append({"snapped": snapped, "lean": lean_ang})

	var wall_box := BoxMesh.new()
	wall_box.size = Vector3(13.2, 3.4, 1.35)
	var wall_mat := StandardMaterial3D.new()
	wall_mat.albedo_color = Color(0.56, 0.62, 0.68)
	if ResourceLoader.exists("res://textures/pbr/concrete_albedo.jpg"):
		wall_mat.albedo_texture = load("res://textures/pbr/concrete_albedo.jpg")
		wall_mat.roughness_texture = load("res://textures/pbr/concrete_rough.jpg")
		wall_mat.uv1_triplanar = true
		wall_mat.uv1_world_triplanar = true
		wall_mat.uv1_scale = Vector3(0.08, 0.08, 0.08)
	wall_mat.roughness = 0.88
	wall_mat.metallic = 0.12
	_retaining_mm = _make_mm(wall_box, RETAINING_COUNT, wall_mat, "RetainingWalls")
	_retaining_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in range(RETAINING_COUNT):
		_retaining_seeds.append((_seeded(float(i) * 29.7 + 4.1) - 0.5) * 0.16)

	var mp_mesh: ArrayMesh = _build_milepost_mesh()
	var mp_mat := StandardMaterial3D.new()
	mp_mat.albedo_color = Color(0.66, 0.72, 0.78)
	mp_mat.roughness = 0.76
	mp_mat.metallic = 0.28
	_mileposts_mm = _make_mm(mp_mesh, MILEPOST_COUNT, mp_mat, "TrackMileposts")
	_mileposts_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in range(MILEPOST_COUNT):
		_milepost_seeds.append((_seeded(float(i) * 37.3 + 2.7) - 0.5) * 0.18)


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
	var beacon_mat := StandardMaterial3D.new()
	beacon_mat.albedo_color = Color(1.0, 0.36, 0.18)
	beacon_mat.emission_enabled = true
	beacon_mat.emission = Color(1.0, 0.32, 0.14)
	beacon_mat.emission_energy_multiplier = 4.2
	beacon_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var beacon_mesh := SphereMesh.new()
	beacon_mesh.radius = 0.44
	beacon_mesh.height = 0.88

	for i in range(PYLON_COUNT):
		var pylon := _load_glb("res://models/biomes/apoc_bridge_pylon.glb")
		pylon.visible = false
		# Weather bridge tower steel darker gunmetal-concrete so spires read cleanly against polar sky
		var p_stack: Array = [pylon]
		while not p_stack.is_empty():
			var pn: Node = p_stack.pop_back()
			if pn is MeshInstance3D:
				var pmi := pn as MeshInstance3D
				if pmi.mesh != null:
					for si in range(pmi.mesh.get_surface_count()):
						var pmat: Material = pmi.get_active_material(si)
						if pmat is StandardMaterial3D:
							var pd := (pmat as StandardMaterial3D).duplicate() as StandardMaterial3D
							pd.albedo_color = pd.albedo_color * Color(0.46, 0.50, 0.56)
							pd.roughness = 0.70
							pd.metallic = 0.56
							pmi.set_surface_override_material(si, pd)
			for pch in pn.get_children():
				p_stack.append(pch)
		# Twin glowing aviation warning beacons locked directly onto apoc_bridge_pylon spire peaks
		for sz_b in [-7.50, 7.50]:
			var bcn := MeshInstance3D.new()
			bcn.mesh = beacon_mesh
			bcn.material_override = beacon_mat
			bcn.position = Vector3(0.0, 39.96, sz_b)
			bcn.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			pylon.add_child(bcn)
		add_child(pylon)
		_bridge_pylons.append(pylon)

	# Steel Warren-truss railway bridge spans (Google Colab HQ asset)
	if ResourceLoader.exists("res://models/biomes/hq_truss_bridge.glb"):
		for ti in range(6):
			var span := _load_glb("res://models/biomes/hq_truss_bridge.glb")
			# Darken bridge steel & concrete piers to weathered gunmetal matching bridge pylons
			var s_stack: Array = [span]
			while not s_stack.is_empty():
				var sn: Node = s_stack.pop_back()
				if sn is MeshInstance3D:
					var smi := sn as MeshInstance3D
					if smi.mesh != null:
						for si in range(smi.mesh.get_surface_count()):
							var smat: Material = smi.get_active_material(si)
							if smat is StandardMaterial3D:
								var sd := (smat as StandardMaterial3D).duplicate() as StandardMaterial3D
								var mn: String = sd.resource_name.to_lower()
								if "snow" in mn:
									sd.albedo_color = Color(0.68, 0.74, 0.80)
								elif "conc" in mn:
									sd.albedo_color = Color(0.24, 0.29, 0.35)
									sd.roughness = 0.88
								else:
									sd.albedo_color = Color(0.20, 0.24, 0.29)
									sd.metallic = 0.72
									sd.roughness = 0.52
								smi.set_surface_override_material(si, sd)
				for sch in sn.get_children():
					s_stack.append(sch)
			span.visible = false
			add_child(span)
			_truss_spans.append(span)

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
	steel_mat.albedo_color = Color8(48, 54, 60)
	steel_mat.metallic = 0.68
	steel_mat.roughness = 0.66
	var frost_mat := StandardMaterial3D.new()
	frost_mat.albedo_color = Color8(186, 204, 222)
	frost_mat.roughness = 0.90
	var ice_mat := StandardMaterial3D.new()
	ice_mat.albedo_color = Color8(122, 172, 208)
	ice_mat.roughness = 0.30
	var lamp_dead := StandardMaterial3D.new()
	lamp_dead.albedo_color = Color8(34, 38, 42)
	lamp_dead.roughness = 0.72

	for i in range(GANTRY_COUNT):
		var g := Node3D.new()
		for sz in [-6.8, 6.8]:
			var post := MeshInstance3D.new()
			var pm := BoxMesh.new()
			pm.size = Vector3(0.42, 13.4, 0.42)
			post.mesh = pm
			post.material_override = steel_mat
			post.position = Vector3(0.0, 6.0, sz)
			g.add_child(post)
			# Diagonal truss gusset strut
			var gus := MeshInstance3D.new()
			var gm := BoxMesh.new()
			gm.size = Vector3(0.22, 2.2, 0.22)
			gus.mesh = gm
			gus.material_override = steel_mat
			gus.position = Vector3(0.0, 11.7, sz - signf(sz) * 0.75)
			gus.rotation.x = signf(sz) * 0.72
			g.add_child(gus)
		var beam := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.66, 0.76, 14.4)
		beam.mesh = bm
		beam.material_override = steel_mat
		beam.position = Vector3(0.0, 12.6, 0.0)
		g.add_child(beam)
		# Frost cap along gantry beam
		var cap := MeshInstance3D.new()
		var cm := BoxMesh.new()
		cm.size = Vector3(0.76, 0.22, 14.6)
		cap.mesh = cm
		cap.material_override = frost_mat
		cap.position = Vector3(0.0, 13.08, 0.0)
		g.add_child(cap)
		# Hanging icicles under beam
		for iz in [-4.2, -0.6, 3.1]:
			var ic := MeshInstance3D.new()
			var cone := CylinderMesh.new()
			cone.top_radius = 0.14
			cone.bottom_radius = 0.02
			cone.height = 0.9 + _seeded(float(i) * 7.3 + iz) * 0.8
			cone.radial_segments = 5
			ic.mesh = cone
			ic.material_override = ice_mat
			ic.position = Vector3(0.0, 12.2 - cone.height * 0.5, iz)
			g.add_child(ic)

		var lamps: Array[Dictionary] = []
		for li in range(2):
			var lz: float = -1.8 if li == 0 else 1.8
			var roll: float = _seeded(float(i) * 17.9 + float(li) * 4.3)
			var state: String = "dead" if roll < 0.35 else ("flicker" if roll < 0.55 else "lit")
			var lmat: StandardMaterial3D
			if state == "dead":
				lmat = lamp_dead
			else:
				lmat = StandardMaterial3D.new()
				lmat.albedo_color = Color(1.0, 0.78, 0.38) if li == 0 else Color(1.0, 0.88, 0.62)
				lmat.emission_enabled = true
				lmat.emission = lmat.albedo_color
				lmat.emission_energy_multiplier = 3.4
				lmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			var b := MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = 0.28
			b.mesh = sm
			b.material_override = lmat
			b.position = Vector3(-0.42, 12.0, lz)
			g.add_child(b)
			lamps.append({"mat": lmat, "state": state, "phase": float(i) * 2.7 + float(li) * 5.1, "base_col": lmat.albedo_color})

		var storm_lean: float = (_seeded(float(i) * 13.1 + 1.9) - 0.5) * 0.10
		g.visible = false
		add_child(g)
		_gantries.append(g)
		_gantry_meta.append({"lean": storm_lean, "lamps": lamps})


func _resolve_mat_kind(orig_mat: Material, prop_id: String) -> float:
	var mname: String = ""
	if orig_mat != null:
		mname = orig_mat.resource_name.to_lower()
	if mname.contains("snow") or mname.contains("frost"):
		return 1.0
	if mname.contains("ice") or mname.contains("icicle") or mname.contains("glacier") or mname.contains("crystal"):
		return 2.0
	if mname.contains("dark") and (prop_id.begins_with("proc_") or mname.contains("void")):
		return 3.0
	if mname.contains("paint") or mname.contains("vehicle"):
		return 5.0
	if mname.contains("rubber") or mname.contains("tire") or mname.contains("asphalt") or mname.contains("tarmac"):
		return 6.0
	if mname.contains("steel") or mname.contains("iron") or mname.contains("rebar") or mname.contains("rust"):
		return 4.0
	return 0.0


func _extract_frosted_mesh_parts(prop_id: String) -> Dictionary:
	var temp: Node3D
	var is_proc: bool = prop_id.begins_with("proc_")
	var is_cc0: bool = false
	if is_proc:
		temp = _build_procedural_ruin_node(prop_id)
	elif prop_id == "alpine_peak":
		temp = _build_craggy_mountain_node(false)
	elif prop_id == "ice_spire":
		temp = _build_craggy_mountain_node(true)
	elif prop_id in ["pine_cluster", "cc0_snow_pine_a", "cc0_snow_pine_b"] and ResourceLoader.exists("res://models/biomes/hq_snow_pine.glb"):
		temp = _load_glb("res://models/biomes/hq_snow_pine.glb")
	elif ResourceLoader.exists("res://models/biomes/%s.glb" % prop_id):
		temp = _load_glb("res://models/biomes/%s.glb" % prop_id)
	else:
		temp = _load_glb("res://models/biomes/cc0/%s.glb" % prop_id)
		is_cc0 = true

	var aabb: AABB = _compute_local_aabb(temp)
	var min_y: float = aabb.position.y
	var height: float = maxf(aabb.size.y, 0.05)
	var ctr: Vector3 = aabb.get_center()
	var centered_aabb := AABB(Vector3(-aabb.size.x * 0.5, aabb.position.y, -aabb.size.z * 0.5), aabb.size)
	var center_xf := Transform3D(Basis.IDENTITY, Vector3(-ctr.x, 0.0, -ctr.z))
	var is_building: bool = (prop_id in BUILDING_PROPS) or (prop_id in INFRA_PROPS)
	var allow_proc_win: bool = not (prop_id in NO_PROC_WINDOW_PROPS)
	var do_cc0_decay: bool = is_cc0 and (prop_id in CC0_DECAY_BUILDINGS)
	var prop_seed: float = float(prop_id.hash() & 0xffff)

	var parts: Array[Dictionary] = []
	var stack: Array = [[temp, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var n: Node = item[0]
		var xf: Transform3D = item[1]
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			if mi.mesh != null:
				var dup_mesh: Mesh = mi.mesh.duplicate() as Mesh
				if do_cc0_decay and dup_mesh is ArrayMesh:
					_deform_cc0_building_mesh(dup_mesh as ArrayMesh, min_y, height, prop_seed)
				var part_mats: Array[ShaderMaterial] = []
				for si in range(dup_mesh.get_surface_count()):
					var orig_mat: Material = mi.get_active_material(si)
					var mat := ShaderMaterial.new()
					mat.shader = _apoc_prop_shader
					var has_tex: bool = false
					var base_col := Color(0.54, 0.58, 0.64)
					var rough: float = 0.84
					var metal: float = 0.14
					if orig_mat is BaseMaterial3D:
						var bm := orig_mat as BaseMaterial3D
						if bm.albedo_texture != null:
							mat.set_shader_parameter("u_albedo_tex", bm.albedo_texture)
							has_tex = true
						base_col = bm.albedo_color
						rough = bm.roughness
						metal = bm.metallic
					mat.set_shader_parameter("u_has_tex", 1.0 if has_tex else 0.0)
					mat.set_shader_parameter("u_base_col", base_col)
					mat.set_shader_parameter("u_is_building", 1.0 if is_building else 0.0)
					mat.set_shader_parameter("u_allow_proc_win", 1.0 if allow_proc_win else 0.0)
					mat.set_shader_parameter("u_mat_kind", _resolve_mat_kind(orig_mat, prop_id))
					mat.set_shader_parameter("u_base_rough", rough)
					mat.set_shader_parameter("u_base_metal", metal)
					if dup_mesh is ArrayMesh:
						(dup_mesh as ArrayMesh).surface_set_material(si, mat)
					part_mats.append(mat)
				parts.append({"mesh": dup_mesh, "local_xf": center_xf * xf, "mats": part_mats})
		for ch in n.get_children():
			if ch is Node3D:
				stack.append([ch, xf * (ch as Node3D).transform])
	temp.free()

	if do_cc0_decay:
		var extra_parts: Array[Dictionary] = _build_cc0_decay_attachment(centered_aabb, prop_id)
		for ep in extra_parts:
			parts.append({"mesh": ep["mesh"], "local_xf": ep["local_xf"], "mats": [ep["mat"]]})

	return {"parts": parts, "min_y": min_y, "height": height, "centered_aabb": centered_aabb}


func _compute_rotated_aabb_stats(centered_aabb: AABB, rot_scaled_basis: Basis) -> Dictionary:
	var p0: Vector3 = centered_aabb.position
	var p1: Vector3 = centered_aabb.end
	var corners: Array[Vector3] = [
		Vector3(p0.x, p0.y, p0.z), Vector3(p1.x, p0.y, p0.z),
		Vector3(p0.x, p1.y, p0.z), Vector3(p1.x, p1.y, p0.z),
		Vector3(p0.x, p0.y, p1.z), Vector3(p1.x, p0.y, p1.z),
		Vector3(p0.x, p1.y, p1.z), Vector3(p1.x, p1.y, p1.z),
	]
	var world_r: float = 0.0
	var rot_min_y: float = 1e9
	var rot_max_y: float = -1e9
	for c in corners:
		var tc: Vector3 = rot_scaled_basis * c
		world_r = maxf(world_r, Vector2(tc.x, tc.z).length())
		rot_min_y = minf(rot_min_y, tc.y)
		rot_max_y = maxf(rot_max_y, tc.y)
	return {
		"world_r": world_r,
		"rot_min_y": rot_min_y,
		"rot_max_y": rot_max_y,
		"rot_h": maxf(1.0, rot_max_y - rot_min_y),
	}


func _build_mid_ruins() -> void:
	_prop_root = Node3D.new()
	_prop_root.name = "ContinentProps"
	add_child(_prop_root)

	# Cache extracted & weathered mesh parts per prop ID across all 7 continents
	var mesh_cache: Dictionary = {}
	for cid in GameData.CONTINENT_ORDER:
		for src_pool in [CONTINENT_PROP_POOLS.get(cid, []), CONTINENT_ROADSIDE_POOLS.get(cid, [])]:
			for pid_v in src_pool:
				var pid: String = String(pid_v)
				if not mesh_cache.has(pid):
					mesh_cache[pid] = _extract_frosted_mesh_parts(pid)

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

		var cont_tint: Color = CONTINENT_TINTS.get(cid, Color(0.50, 0.56, 0.64))
		var buckets: Dictionary = {}
		var rubble_slots: Array[Dictionary] = []
		var b_counter: int = 0
		var c_mats: Array[ShaderMaterial] = []

		# Eight ruin clusters along the span (~288 m apart), alternating sides.
		# Tightened mid-ground offsets: 265..390 left, 136..276 right.
		var placements: Array[Dictionary] = []
		var cluster_step: float = PROP_SPAN_X / float(CLUSTER_COUNT)
		for ci in range(CLUSTER_COUNT):
			var seed_c: float = float(c_idx) * 211.0 + float(ci) * 97.3
			var cside: float = -1.0 if (ci % 2 == 0) else 1.0
			var center_z: float = (265.0 + _seeded(seed_c + 3.0) * 125.0) if cside < 0.0 else (136.0 + _seeded(seed_c + 3.0) * 140.0)
			var center_x: float = -820.0 + (float(ci) + 0.5) * cluster_step + (_seeded(seed_c) - 0.5) * 36.0
			var n_core: int = 3 + int(_seeded(seed_c + 2.0) * 5.0)
			for j in range(n_core + CLUSTER_DEBRIS):
				var is_debris: bool = j >= n_core
				var seed_base: float = seed_c + 40.0 + float(j) * 31.7
				var span_x: float = 58.0 if not is_debris else 40.0
				var span_z: float = 36.0 if not is_debris else 28.0
				placements.append({
					"seed_base": seed_base,
					"side": cside,
					"base_x": center_x + (_seeded(seed_base + 4.0) - 0.5) * span_x,
					"dist_z": center_z + (_seeded(seed_base + 13.0) - 0.5) * span_z,
					"is_debris": is_debris,
					"is_roadside": false,
					"pool_i": placements.size(),
					"prop_id_override": "",
					"road_yaw": 0.0,
				})

		# Near-track roadside convoys: 10 pockets of 2-4 abandoned vehicles / evacuation props
		# sitting 30-88 m from the rails along frozen road angles with skid jitter and snowbank tilt.
		var road_pool: Array = CONTINENT_ROADSIDE_POOLS.get(cid, [])
		if not road_pool.is_empty():
			var road_step: float = PROP_SPAN_X / float(ROADSIDE_CLUSTER_COUNT)
			var road_pick_idx: int = 0
			for rci in range(ROADSIDE_CLUSTER_COUNT):
				var rseed: float = float(c_idx) * 317.0 + float(rci) * 61.7 + 19.3
				var rside: float = 1.0 if (rci % 2 == 0) else -1.0
				var rcenter_x: float = -820.0 + (float(rci) + 0.35 + _seeded(rseed + 1.0) * 0.30) * road_step
				var rcenter_z: float = 36.0 + _seeded(rseed + 2.0) * 44.0 # 36..80 m pocket center
				var road_angle: float = (_seeded(rseed + 3.0) - 0.5) * 0.72 # frozen road shoulder heading
				var n_veh: int = 2 + int(_seeded(rseed + 4.0) * 3.0) # 2..4 vehicles per pocket
				for vj in range(n_veh):
					var vseed: float = rseed + 100.0 + float(vj) * 23.9
					var v_along: float = (float(vj) - 0.5 * float(n_veh - 1)) * (11.5 + _seeded(vseed + 1.0) * 6.5)
					var v_lat: float = (_seeded(vseed + 2.0) - 0.5) * 14.0
					var v_bx: float = rcenter_x + cos(road_angle) * v_along - sin(road_angle) * v_lat
					var v_dz: float = clampf(rcenter_z + sin(road_angle) * v_along + cos(road_angle) * v_lat, 30.0, 88.0)
					var v_pid: String = String(road_pool[road_pick_idx % road_pool.size()])
					road_pick_idx += 1
					placements.append({
						"seed_base": vseed,
						"side": rside,
						"base_x": v_bx,
						"dist_z": v_dz,
						"is_debris": false,
						"is_roadside": true,
						"pool_i": road_pick_idx,
						"prop_id_override": v_pid,
						"road_yaw": road_angle + (_seeded(vseed + 5.0) - 0.5) * 0.84, # skid jitter
					})

		for pl in placements:
			var seed_base: float = float(pl["seed_base"])
			var is_roadside: bool = bool(pl.get("is_roadside", false))
			var pid_ov: String = String(pl.get("prop_id_override", ""))
			var pid: String = pid_ov if pid_ov != "" else String(pool[int(pl["pool_i"]) % pool.size()])
			var cat: String = _prop_category(pid)
			var is_debris: bool = bool(pl["is_debris"])
			var dist_z: float = float(pl["dist_z"])
			var band_scale: float = 1.0 if is_roadside else ((0.45 + _seeded(seed_base + 1.0) * 0.17) if is_debris else (1.12 if dist_z < 260.0 else 1.38))

			var hr: Array = PROP_HEIGHT_RANGE.get(pid, [14.0, 26.0])
			# Keep pine cones reasonably proportioned instead of oversized smooth pyramids
			if pid == "pine_cluster" or pid.begins_with("cc0_snow_pine"):
				band_scale = minf(band_scale, 1.15)
			# LLScenes industrial clusters & vehicles stay near true real-world scale.
			if pid in LLSCENES_INDUSTRIAL_PROPS or cat == "vehicle" or pid in ["apoc_evac_checkpoint", "apoc_frozen_billboard", "apoc_highway_pileup"]:
				band_scale = minf(band_scale, 1.05)
			var target_h: float = lerpf(float(hr[0]), float(hr[1]), _seeded(seed_base + 3.0)) * band_scale
			if is_debris:
				target_h = clampf(target_h, 3.4, 8.0)
			var meta: Dictionary = mesh_cache[pid]
			var norm_s: float = target_h / float(meta["height"])

			# Deterministic post-apocalyptic collapse / lean / aged-settled posture
			var yaw: float = float(pl["road_yaw"]) if is_roadside else (_seeded(seed_base + 5.0) * TAU)
			var pitch: float = 0.0
			var roll: float = 0.0
			var collapse_state: int = 0
			var grime_amt: float = 0.45 + _seeded(seed_base + 8.0) * 0.50
			var frost_amt: float = 0.42 + _seeded(seed_base + 9.0) * 0.55
			var noise_seed: float = _seeded(seed_base + 10.0)

			if cat == "vehicle":
				# Abandoned vehicles & derailed rail wrecks banked/canted into snowdrifts
				collapse_state = 0
				pitch = (_seeded(seed_base + 6.0) - 0.5) * 0.22
				roll = (_seeded(seed_base + 7.0) - 0.5) * 0.30
				grime_amt = clampf(grime_amt + 0.14, 0.50, 1.0)
			elif cat == "building":
				if pid == "proc_fallen_skyscraper" or pid.begins_with("my_") or pid in ["apoc_ruined_apartment", "apoc_ruined_factory"]:
					# Bespoke pre-damaged/toppled silhouette: keep upright orientation with subtle settling tilt
					collapse_state = 2 if (pid == "proc_fallen_skyscraper" or pid == "my_menara_warisan") else 1
					pitch = (_seeded(seed_base + 6.0) - 0.5) * 0.12
					roll = (_seeded(seed_base + 7.0) - 0.5) * 0.12
					grime_amt = clampf(grime_amt + 0.18, 0.55, 1.0)
				else:
					# Stratified mod-25 distribution guarantees ~24% fallen, ~36% severely leaning, ~40% aged settled
					var slot_mod: int = (b_counter * 7 + c_idx * 3) % 25
					b_counter += 1
					if slot_mod < 6:
						# Fallen Down / Toppled (24%)
						collapse_state = 2
						pitch = 1.18 + _seeded(seed_base + 6.0) * 0.28 # 68-84 deg on side
						roll = (_seeded(seed_base + 7.0) - 0.5) * 0.36
						grime_amt = clampf(grime_amt + 0.20, 0.55, 1.0)
					elif slot_mod < 17:
						# Severely Leaning / Half-Collapsed (44%)
						collapse_state = 1
						var sgn: float = 1.0 if _seeded(seed_base + 11.0) >= 0.5 else -1.0
						pitch = sgn * (0.18 + _seeded(seed_base + 6.0) * 0.24) # 10-24 deg
						roll = (_seeded(seed_base + 7.0) - 0.5) * 0.30
					else:
						# Aged, Abandoned & Settled (40% — never pristine 0.0)
						collapse_state = 0
						var sgn2: float = 1.0 if _seeded(seed_base + 11.0) >= 0.5 else -1.0
						pitch = sgn2 * (0.045 + _seeded(seed_base + 6.0) * 0.045)
						roll = (_seeded(seed_base + 7.0) - 0.5) * 0.14
			elif cat == "infra":
				if pid == "hq_power_tower" or pid in LLSCENES_INDUSTRIAL_PROPS or pid in ["apoc_highway_pileup", "apoc_evac_checkpoint", "apoc_frozen_billboard"]:
					# Keep bespoke towers, overpasses, and checkpoints upright (subtle weathering tilt only)
					collapse_state = 0
					pitch = (_seeded(seed_base + 6.0) - 0.5) * 0.08
					roll = (_seeded(seed_base + 7.0) - 0.5) * 0.08
				else:
					var ir: float = _seeded(seed_base + 12.0)
					if ir < 0.32:
						collapse_state = 2
						pitch = 0.85 + _seeded(seed_base + 6.0) * 0.58
						roll = (_seeded(seed_base + 7.0) - 0.5) * 0.40
					elif ir < 0.77:
						collapse_state = 1
						var sgn3: float = 1.0 if _seeded(seed_base + 11.0) >= 0.5 else -1.0
						pitch = sgn3 * (0.20 + _seeded(seed_base + 6.0) * 0.26)
						roll = (_seeded(seed_base + 7.0) - 0.5) * 0.28
					else:
						collapse_state = 0
						pitch = (_seeded(seed_base + 6.0) - 0.5) * 0.16
						roll = (_seeded(seed_base + 7.0) - 0.5) * 0.16
			else:
				pitch = (_seeded(seed_base + 6.0) - 0.5) * 0.10
				roll = (_seeded(seed_base + 7.0) - 0.5) * 0.10

			var lean_basis: Basis = Basis.from_euler(Vector3(pitch, 0.0, roll)) * Basis.from_scale(Vector3.ONE * norm_s)
			var bstats: Dictionary = _compute_rotated_aabb_stats(meta["centered_aabb"], lean_basis)
			var world_r: float = float(bstats["world_r"])
			var bottom: float = -float(bstats["rot_min_y"])
			var vert_h: float = float(bstats["rot_h"])
			var seat: Vector2 = _prop_seat(pid, cat, collapse_state)

			var min_safe_z: float = (22.0 + world_r * 1.18) if is_roadside else (28.0 + world_r * 1.24)
			dist_z = maxf(dist_z, min_safe_z)

			var base_x: float = float(pl["base_x"])
			var side: float = float(pl["side"])
			var slot := {
				"prop_id": pid,
				"category": cat,
				"is_roadside": is_roadside,
				"collapse_state": collapse_state,
				"pitch": pitch,
				"roll": roll,
				"yaw": yaw,
				"base_x": base_x,
				"side": side,
				"dist_z": dist_z,
				"min_safe_z": min_safe_z,
				"world_r": world_r,
				"scale": norm_s,
				"lean_basis": lean_basis,
				"bottom": bottom,
				"vert_h": vert_h,
				"bury_k": seat.x,
				"tilt_k": seat.y,
				"custom": Color(grime_amt, frost_amt, noise_seed, float(collapse_state) * 0.5),
				"fade_seed": _seeded(seed_base + 14.0),
				"hidden": false,
				"collapse_p": 0.0,
				"collapsing": false,
				"collapse_dir": (1.0 if _seeded(seed_base + 21.0) >= 0.5 else -1.0),
			}
			if not buckets.has(pid):
				buckets[pid] = []
			(buckets[pid] as Array).append(slot)

			# Anchor rubble debris cluster around near/mid fallen & collapsing buildings
			if not is_debris and (cat == "building" or cat == "infra") and collapse_state >= 1 and rubble_slots.size() < MAX_RUBBLE_PER_CONTINENT:
				var r_off_x: float = (_seeded(seed_base + 16.0) - 0.5) * minf(world_r * 0.9, 18.0)
				var r_dist: float = maxf(28.0, dist_z + (_seeded(seed_base + 17.0) - 0.45) * minf(world_r * 0.7, 14.0))
				var r_scale: float = clampf(world_r * 0.14, 1.35, 3.8)
				rubble_slots.append({
					"base_x": base_x + r_off_x,
					"side": side,
					"dist_z": r_dist,
					"min_safe_z": 26.0 + r_scale * 4.8,
					"basis": Basis(Vector3.UP, _seeded(seed_base + 18.0) * TAU).scaled(Vector3(r_scale, r_scale * 0.85, r_scale)),
					"custom": Color(0.82, 0.65, noise_seed, 1.0),
					"fade_seed": slot["fade_seed"],
					"hidden": false,
				})

		var entries: Array[Dictionary] = []
		for pid in buckets.keys():
			var slots: Array = buckets[pid]
			var meta: Dictionary = mesh_cache[pid]
			var mm_parts: Array[Dictionary] = []
			for part in meta["parts"]:
				# Clone material per continent so continent tint applies uniquely
				var src_mesh: Mesh = (part["mesh"] as Mesh).duplicate() as Mesh
				var src_mats: Array = part["mats"]
				for si in range(src_mats.size()):
					var cm: ShaderMaterial = (src_mats[si] as ShaderMaterial).duplicate() as ShaderMaterial
					cm.set_shader_parameter("u_continent_tint", cont_tint)
					if src_mesh is ArrayMesh:
						(src_mesh as ArrayMesh).surface_set_material(si, cm)
					c_mats.append(cm)
				var mm := MultiMesh.new()
				mm.transform_format = MultiMesh.TRANSFORM_3D
				mm.use_custom_data = true # MUST be set before instance_count
				mm.instance_count = slots.size()
				mm.mesh = src_mesh
				for si_inst in range(slots.size()):
					mm.set_instance_custom_data(si_inst, slots[si_inst]["custom"])
				var mmi := MultiMeshInstance3D.new()
				mmi.multimesh = mm
				mmi.extra_cull_margin = 4000.0
				mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				grp.add_child(mmi)
				mm_parts.append({"mm": mm, "local_xf": part["local_xf"]})
			entries.append({"parts": mm_parts, "slots": slots})
		_continent_mm_data[cid] = entries
		_continent_prop_mats[cid] = c_mats

		# Per-continent rubble debris MultiMesh layer
		if not rubble_slots.is_empty():
			var r_mesh: ArrayMesh = _rubble_cluster_mesh.duplicate() as ArrayMesh
			var r_mat := ShaderMaterial.new()
			r_mat.shader = _apoc_prop_shader
			r_mat.set_shader_parameter("u_has_tex", 0.0)
			r_mat.set_shader_parameter("u_base_col", Color(0.28, 0.30, 0.33))
			r_mat.set_shader_parameter("u_is_building", 1.0)
			r_mat.set_shader_parameter("u_mat_kind", 0.0)
			r_mat.set_shader_parameter("u_continent_tint", cont_tint)
			r_mesh.surface_set_material(0, r_mat)
			var r_mm := MultiMesh.new()
			r_mm.transform_format = MultiMesh.TRANSFORM_3D
			r_mm.use_custom_data = true
			r_mm.instance_count = rubble_slots.size()
			r_mm.mesh = r_mesh
			for ri in range(rubble_slots.size()):
				r_mm.set_instance_custom_data(ri, rubble_slots[ri]["custom"])
			var r_mmi := MultiMeshInstance3D.new()
			r_mmi.name = "Rubble_%s" % cid
			r_mmi.multimesh = r_mm
			r_mmi.extra_cull_margin = 4000.0
			r_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			grp.add_child(r_mmi)
			_continent_rubble_mm[cid] = r_mm
			_continent_rubble_slots[cid] = rubble_slots

	_last_prop_biome = "europe"


func _build_valley_mist() -> void:
	_valley_mist_mat = StandardMaterial3D.new()
	_valley_mist_mat.albedo_texture = _spindrift_tex
	_valley_mist_mat.albedo_color = Color(0.76, 0.84, 0.92, 0.22)
	_valley_mist_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_valley_mist_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_valley_mist_mat.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
	_valley_mist_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_valley_mist_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	var qm := QuadMesh.new()
	qm.size = Vector2(96.0, 26.0)
	_valley_mist_mm = _make_mm(qm, VALLEY_MIST_COUNT, _valley_mist_mat, "ValleyMist")
	_valley_mist_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in range(VALLEY_MIST_COUNT):
		var sd: float = float(i) * 43.1
		_valley_mist_slots.append({
			"base_x": (float(i) / float(VALLEY_MIST_COUNT)) * PROP_SPAN_X - 800.0,
			"side": -1.0 if i % 2 == 0 else 1.0,
			"dist_z": 104.0 + _seeded(sd + 1.0) * 160.0,
			"y_off": 4.0 + _seeded(sd + 2.0) * 7.0,
			"scale": 0.78 + _seeded(sd + 3.0) * 0.95,
			"drift_spd": 4.0 + _seeded(sd + 4.0) * 6.0,
		})

	# Low-lying wind-driven snow spindrift streaks skimming trackside snowbanks
	_ground_drift_mat = StandardMaterial3D.new()
	_ground_drift_mat.albedo_texture = _spindrift_tex
	_ground_drift_mat.albedo_color = Color(0.84, 0.90, 0.96, 0.24)
	_ground_drift_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ground_drift_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ground_drift_mat.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
	_ground_drift_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_ground_drift_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	var gqm := QuadMesh.new()
	gqm.size = Vector2(24.0, 3.2)
	_ground_drift_mm = _make_mm(gqm, GROUND_DRIFT_COUNT, _ground_drift_mat, "GroundSpindrift")
	_ground_drift_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in range(GROUND_DRIFT_COUNT):
		var gsd: float = float(i) * 53.7 + 9.1
		_ground_drift_slots.append({
			"base_x": (float(i) / float(GROUND_DRIFT_COUNT)) * 1260.0 - 420.0,
			"side": -1.0 if i % 2 == 0 else 1.0,
			"dist_z": 14.0 + _seeded(gsd + 1.0) * 38.0,
			"y_off": 1.4 + _seeded(gsd + 2.0) * 2.2,
			"scale": 0.65 + _seeded(gsd + 3.0) * 0.90,
			"drift_spd": 12.0 + _seeded(gsd + 4.0) * 14.0,
		})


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


func _build_sculpted_promontory(foot_rx: float = 42.0, foot_rz: float = 42.0) -> Node3D:
	var prom := Node3D.new()
	prom.name = "GlacialPromontory"

	# Footprint-adaptive snow-mantled alpine headland & drifted plinth collar embedded into slopes/chasms.
	# Uses _terrain_mat so snowdrifts, blue snow-shadows, and rock crags match the continent terrain seamlessly!
	var segs: int = 36
	var rx0: float = maxf(34.0, foot_rx)
	var rz0: float = maxf(34.0, foot_rz)
	# Concentric rings: broad snow-covered moraine shoulders on upper rings (gentle slope < 0.16 so snow
	# blankets the headland naturally) transitioning into craggy alpine bedrock roots deep in the chasm.
	# [scale_mul, extra_r, base_y, crag_amp_r, crag_amp_y, back_z_shift]
	var ring_defs: Array = [
		[0.45, 0.0, 2.2, 1.5, 0.4, 0.0],     # 0: Inner snowbank socket burying pedestal center
		[1.06, 6.0, 3.1, 5.5, 1.2, -2.0],    # 1: Drifted snowdrift collar rim burying GLB polygon corners!
		[1.45, 28.0, -2.2, 12.0, 2.4, -10.0], # 2: Gentle snow-mantled upper moraine shelf
		[1.95, 68.0, -11.5, 22.0, 4.5, -24.0], # 3: Broad snow-draped alpine spur shoulder
		[2.45, 124.0, -44.0, 32.0, 8.5, -42.0], # 4: Flared crag & talus slope embedding into canyon flanks
		[2.90, 185.0, -136.0, 38.0, 7.0, -58.0], # 5: Deep chasm bedrock root anchored below PolarAbyss (-110 m)
	]
	var n_rings: int = ring_defs.size()
	var grid_v: Array[Vector3] = []
	grid_v.resize(n_rings * segs)
	for ri in range(n_rings):
		var rd: Array = ring_defs[ri]
		var smul: float = float(rd[0])
		var extra_r: float = float(rd[1])
		var y_base: float = float(rd[2])
		var amp_r: float = float(rd[3])
		var amp_y: float = float(rd[4])
		var z_shift: float = float(rd[5])
		for si in range(segs):
			var ang: float = TAU * float(si) / float(segs)
			var crag1: float = 1.0 - absf(sin(ang * 3.0 + 1.1))
			var crag2: float = sin(ang * 5.0 - 0.7) * 0.6 + cos(ang * 7.0 + 2.1) * 0.4
			var dr: float = (crag1 - 0.42) * amp_r + crag2 * amp_r * 0.48
			var rx_cur: float = (rx0 * smul + extra_r * 1.28) + dr * 1.2
			var rz_cur: float = (rz0 * smul + extra_r) + dr
			var y_cur: float = y_base + (crag1 - 0.40) * amp_y + crag2 * amp_y * 0.35
			grid_v[ri * segs + si] = Vector3(cos(ang) * rx_cur, y_cur, sin(ang) * rz_cur + z_shift)

	var grid_n: Array[Vector3] = []
	var grid_c: Array[Color] = []
	grid_n.resize(n_rings * segs)
	grid_c.resize(n_rings * segs)
	var c_snow := Color(0.76, 0.83, 0.90)
	var c_rock := Color(0.24, 0.30, 0.38)
	for ri in range(n_rings):
		var ri_in: int = maxi(0, ri - 1)
		var ri_out: int = mini(n_rings - 1, ri + 1)
		for si in range(segs):
			var si_p: int = (si - 1 + segs) % segs
			var si_n: int = (si + 1) % segs
			var v_tan: Vector3 = grid_v[ri * segs + si_n] - grid_v[ri * segs + si_p]
			var v_rad: Vector3 = grid_v[ri_out * segs + si] - grid_v[ri_in * segs + si]
			var nrm: Vector3 = v_tan.cross(v_rad).normalized()
			if nrm.y < 0.0:
				nrm = -nrm
			grid_n[ri * segs + si] = nrm
			var slope: float = clampf(1.0 - nrm.y, 0.0, 1.0)
			grid_c[ri * segs + si] = c_snow.lerp(c_rock, clampf((slope - 0.20) / 0.38, 0.0, 1.0) * 0.85)

	var st_plinth := SurfaceTool.new()
	st_plinth.begin(Mesh.PRIMITIVE_TRIANGLES)
	var center_v := Vector3(0.0, 2.0, 0.0)
	for si in range(segs):
		var si_n: int = (si + 1) % segs
		st_plinth.set_normal(Vector3.UP); st_plinth.set_color(c_snow); st_plinth.add_vertex(center_v)
		st_plinth.set_normal(grid_n[si_n]); st_plinth.set_color(grid_c[si_n]); st_plinth.add_vertex(grid_v[si_n])
		st_plinth.set_normal(grid_n[si]); st_plinth.set_color(grid_c[si]); st_plinth.add_vertex(grid_v[si])
	for ri in range(n_rings - 1):
		for si in range(segs):
			var si_n: int = (si + 1) % segs
			var a: int = ri * segs + si
			var b: int = ri * segs + si_n
			var c: int = (ri + 1) * segs + si
			var d: int = (ri + 1) * segs + si_n
			st_plinth.set_normal(grid_n[a]); st_plinth.set_color(grid_c[a]); st_plinth.add_vertex(grid_v[a])
			st_plinth.set_normal(grid_n[b]); st_plinth.set_color(grid_c[b]); st_plinth.add_vertex(grid_v[b])
			st_plinth.set_normal(grid_n[d]); st_plinth.set_color(grid_c[d]); st_plinth.add_vertex(grid_v[d])
			st_plinth.set_normal(grid_n[a]); st_plinth.set_color(grid_c[a]); st_plinth.add_vertex(grid_v[a])
			st_plinth.set_normal(grid_n[d]); st_plinth.set_color(grid_c[d]); st_plinth.add_vertex(grid_v[d])
			st_plinth.set_normal(grid_n[c]); st_plinth.set_color(grid_c[c]); st_plinth.add_vertex(grid_v[c])
	var plinth_mesh: ArrayMesh = st_plinth.commit()
	var plinth_mi := MeshInstance3D.new()
	plinth_mi.name = "SculptedCollarPlinth"
	plinth_mi.mesh = plinth_mesh
	plinth_mi.material_override = _terrain_mat if _terrain_mat != null else _shared_apoc_mats["proc_snow"]
	plinth_mi.extra_cull_margin = 800.0
	plinth_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	prom.add_child(plinth_mi)

	var st_ice := _make_st()
	var st_rubble := _make_st()
	for i in range(10):
		var a: float = (float(i) / 10.0) * TAU + _seeded(float(i) * 5.7) * 0.25
		var rad_x: float = rx0 * 1.12 + 12.0 + _seeded(float(i) * 9.1) * 18.0
		var rad_z: float = rz0 * 1.12 + 10.0 + _seeded(float(i) * 9.1) * 16.0
		var h: float = 11.0 + _seeded(float(i) * 3.3) * 14.0
		var xf := Transform3D(Basis.from_euler(Vector3(0.28 * cos(a), a, -0.28 * sin(a))), Vector3(cos(a) * rad_x, -2.2 - h * 0.20, sin(a) * rad_z - 4.0))
		_st_add_prism(st_ice, xf, 8.5, 1.6, h, 5)
	for i in range(7):
		var a2: float = (float(i) / 7.0) * TAU + 0.3
		var r2x: float = rx0 * 1.05 + 8.0 + _seeded(float(i) * 11.3) * 14.0
		var r2z: float = rz0 * 1.05 + 8.0 + _seeded(float(i) * 11.3) * 12.0
		var xf2 := Transform3D(Basis.from_euler(Vector3(0.22, a2, -0.18)), Vector3(cos(a2) * r2x, 0.0, sin(a2) * r2z - 3.0))
		_st_add_box(st_rubble, xf2, Vector3(9.5, 5.0, 7.0))
	_commit_st_mesh(prom, st_ice, "proc_ice", "IceSlabs")
	_commit_st_mesh(prom, st_rubble, "proc_conc", "RuinBlocks")
	return prom


func _sample_landmark_plinth_y(track: TrackSpline, u_center: float, dist: float, span_u: float) -> float:
	# Multi-point footprint sampling across the sculpted plinth collar so monuments sit solidly
	# embedded on sloped mountain flanks (zero floating downhill corners) and rise naturally as
	# snow-mantled headlands on viaduct chasms.
	track.eval_frame(u_center)
	var h_c: float = track.ev_pos.y + _terrain_height_ev(track, -1.0, dist)
	var h_in: float = track.ev_pos.y + _terrain_height_ev(track, -1.0, maxf(28.0, dist - 36.0))
	var h_out: float = track.ev_pos.y + _terrain_height_ev(track, -1.0, dist + 36.0)
	track.eval_frame(clampf(u_center - span_u, RIBBON_U_MIN + 20.0, RIBBON_U_MAX - 20.0))
	var h_back: float = track.ev_pos.y + _terrain_height_ev(track, -1.0, dist)
	track.eval_frame(clampf(u_center + span_u, RIBBON_U_MIN + 20.0, RIBBON_U_MAX - 20.0))
	var h_fwd: float = track.ev_pos.y + _terrain_height_ev(track, -1.0, dist)
	track.eval_frame(u_center)
	if h_c < -32.0:
		return maxf(-24.0, h_c + 44.0)
	var h_low: float = minf(h_c, minf(minf(h_in, h_out), minf(h_back, h_fwd)))
	return lerpf(h_low, h_c, 0.42) - 2.0


func _damp_landmark_snow_materials(node: Node3D) -> void:
	# Prevent uncalibrated 1.0 white snow materials inside landmark GLBs from clipping to #FFFFFF,
	# while preserving emissive beacons/torches/pagoda lanterns intact.
	var remap: Dictionary = {}
	var stack: Array = [node]
	while not stack.is_empty():
		var cur: Node = stack.pop_back()
		if cur is MeshInstance3D:
			var mi := cur as MeshInstance3D
			if mi.mesh != null:
				for si in range(mi.mesh.get_surface_count()):
					var mat: Material = mi.get_active_material(si)
					if mat is BaseMaterial3D:
						var bm := mat as BaseMaterial3D
						if bm.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED:
							continue
						var dup_bm: BaseMaterial3D
						if remap.has(bm):
							dup_bm = remap[bm] as BaseMaterial3D
						else:
							dup_bm = bm.duplicate() as BaseMaterial3D
							var ac: Color = dup_bm.albedo_color
							var max_ch: float = maxf(ac.r, maxf(ac.g, ac.b))
							if max_ch > 0.78:
								var scl: float = 0.78 / max_ch
								dup_bm.albedo_color = Color(ac.r * scl, ac.g * scl, ac.b * scl, ac.a)
							dup_bm.roughness = maxf(dup_bm.roughness, 0.72)
							remap[bm] = dup_bm
						mi.set_surface_override_material(si, dup_bm)
		for ch in cur.get_children():
			stack.append(ch)


func _build_landmarks() -> void:
	for cid in GameData.CONTINENT_ORDER:
		var cfg: Dictionary = GameData.CONTINENTS[cid]
		var wrapper := Node3D.new()
		wrapper.name = "Landmark_%s" % cid
		var mesh := _load_glb("res://models/biomes/%s.glb" % cfg["landmark_asset_id"])
		_damp_landmark_snow_materials(mesh)
		var box: AABB = _compute_local_aabb(mesh)
		var ctr: Vector3 = box.get_center()
		var norm: float = (float(cfg["landmark_scale"]) * 1.45) / maxf(box.size.y, 0.01)
		mesh.scale = Vector3.ONE * norm
		# Center X/Z onto the sculpted snowdrift plinth collar and sink base 2.0 m into the snow socket
		mesh.position = Vector3(-ctr.x * norm, -box.position.y * norm - 2.0, -ctr.z * norm)
		var foot_rx: float = maxf(34.0, box.size.x * norm * 0.50)
		var foot_rz: float = maxf(34.0, box.size.z * norm * 0.50)
		var plinth: Node3D = _build_sculpted_promontory(foot_rx, foot_rz)
		wrapper.add_child(plinth)
		wrapper.add_child(mesh)
		wrapper.visible = false
		add_child(wrapper)
		_landmarks[cid] = wrapper

	# Dedicated Kuala Lumpur (Malaysia) skyline landmark zone, geographically separated from Mount Fuji inside Asia
	_asia_malaysia_landmark = Node3D.new()
	_asia_malaysia_landmark.name = "Landmark_asia_malaysia"
	var my_plinth: Node3D = _build_sculpted_promontory(158.0, 62.0)
	_asia_malaysia_landmark.add_child(my_plinth)
	var my_cluster: Array = [
		["my_petronas_twins", Vector3(-68.0, 0.0, -34.0), 94.0, 0.28],
		["my_kl_tower", Vector3(62.0, 0.0, -28.0), 82.0, -0.42],
		["my_merdeka_118", Vector3(-124.0, 0.0, -16.0), 108.0, 0.18],
		["my_menara_warisan", Vector3(118.0, 0.0, -8.0), 26.0, 0.65],
	]
	for mc in my_cluster:
		var m_node := _load_glb("res://models/biomes/%s.glb" % String(mc[0]))
		_damp_landmark_snow_materials(m_node)
		var m_box: AABB = _compute_local_aabb(m_node)
		var m_norm: float = float(mc[2]) / maxf(m_box.size.y, 0.01)
		m_node.scale = Vector3.ONE * m_norm
		m_node.position = (mc[1] as Vector3) + Vector3(0.0, -m_box.position.y * m_norm - 2.2, 0.0)
		m_node.rotation.y = float(mc[3])
		_asia_malaysia_landmark.add_child(m_node)
	_asia_malaysia_landmark.visible = false
	add_child(_asia_malaysia_landmark)


func _build_wide_cities() -> void:
	for cid in GameData.CONTINENT_ORDER:
		var path: String = "res://models/biomes/apoc_wide_city_%s.glb" % cid
		var wrapper := Node3D.new()
		wrapper.name = "WideCity_%s" % cid
		var mesh := _load_glb(path)
		var box: AABB = _compute_local_aabb(mesh)
		var ctr: Vector3 = box.get_center()
		# Center horizontally and ground cleanly at y = 0; preserve native Cycles AO PBR BaseMaterial3D
		mesh.position = Vector3(-ctr.x, -box.position.y, -ctr.z)
		var city_mats: Array[Dictionary] = []
		var mat_remap: Dictionary = {}
		var stack: Array = [mesh]
		while not stack.is_empty():
			var n: Node = stack.pop_back()
			if n is MeshInstance3D:
				var mi := n as MeshInstance3D
				mi.extra_cull_margin = 1600.0
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				if mi.mesh != null:
					for si in range(mi.mesh.get_surface_count()):
						var mat: Material = mi.get_active_material(si)
						if mat is BaseMaterial3D:
							var dup_bm: BaseMaterial3D
							if mat_remap.has(mat):
								dup_bm = mat_remap[mat] as BaseMaterial3D
							else:
								dup_bm = (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
								dup_bm.disable_fog = false
								dup_bm.roughness = maxf(dup_bm.roughness, 0.64)
								mat_remap[mat] = dup_bm
								city_mats.append({"mat": dup_bm, "base_col": dup_bm.albedo_color})
							mi.set_surface_override_material(si, dup_bm)
			for ch in n.get_children():
				stack.append(ch)
		wrapper.add_child(mesh)
		wrapper.visible = false
		add_child(wrapper)
		_wide_cities[cid] = wrapper
		_wide_city_mats[cid] = city_mats
		_wide_city_meta[cid] = {
			"half_x": box.size.x * 0.5,
			"half_z": box.size.z * 0.5,
			"height": box.size.y,
		}


func _update_wide_cities(track: TrackSpline, bid: String, lp: float, fog_color: Color = Color(0.45, 0.55, 0.65), fog_density: float = 0.0016) -> void:
	# Hide far-horizon cities inside enclosed tunnels, Avalanche Tunnel, or Spiral Descent helix
	track.eval_frame(90.0)
	var train_enclosed: bool = (
		_avalanche_w(track.ev_world_s) > 0.05
		or _spiral_terrain_suppress_w(track.ev_world_s) > 0.05
		or track.ev_spiral_w > 0.05
		or track.ev_tunnel_w > 0.35
	)
	var city_u: float = clampf(lerpf(460.0, -140.0, lp), -220.0, 560.0)
	for cid in GameData.CONTINENT_ORDER:
		var wc: Node3D = _wide_cities.get(cid, null)
		if wc == null:
			continue
		var show_city: bool = (cid == bid) and (not train_enclosed)
		if not show_city:
			wc.visible = false
			continue
		track.eval_frame(city_u)
		if _avalanche_w(track.ev_world_s) > 0.05 or _spiral_terrain_suppress_w(track.ev_world_s) > 0.05 or track.ev_spiral_w > 0.05 or track.ev_tunnel_w > 0.35:
			wc.visible = false
			continue
		var tang: Vector3 = track.ev_tan
		var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
		var rx: float = -tang.z / hlen
		var rz: float = tang.x / hlen
		var tx: float = tang.x / hlen
		var tz: float = tang.z / hlen
		var base_pos: Vector3 = track.ev_pos
		var base_yaw: float = track.ev_yaw

		var meta: Dictionary = _wide_city_meta.get(cid, {"half_x": 580.0, "half_z": 180.0, "height": 130.0})
		var half_x: float = float(meta["half_x"])
		var half_z: float = float(meta["half_z"])
		var dist_z: float = WIDE_CITY_DIST_Z

		# Curvature safety check: push city further out along +right if track curves toward +Z
		var max_push: float = 0.0
		var u_scan: float = -720.0
		while u_scan <= 1380.0:
			track.eval_pose(u_scan)
			var rel: Vector3 = track.ev_pos - base_pos
			var along: float = rel.x * tx + rel.z * tz
			if absf(along) <= half_x + 110.0:
				var lat: float = rel.x * rx + rel.z * rz
				var clearance: float = (dist_z - half_z) - lat
				if clearance < WIDE_CITY_MIN_CLEARANCE:
					max_push = maxf(max_push, WIDE_CITY_MIN_CLEARANCE - clearance)
			u_scan += 45.0
		dist_z += minf(max_push, 640.0)

		# Ground against 3 terrain samples along the city span so foundations sit embedded cleanly
		var gy: float = 1e9
		for du in [-360.0, 0.0, 360.0]:
			var su: float = clampf(city_u + du, RIBBON_U_MIN + 30.0, RIBBON_U_MAX - 30.0)
			track.eval_frame(su)
			var sy: float = track.ev_pos.y + _terrain_height_ev(track, 1.0, dist_z)
			gy = minf(gy, sy)
		gy = maxf(-106.0, gy - 6.0)

		wc.position = Vector3(base_pos.x + rx * dist_z, gy, base_pos.z + rz * dist_z)
		wc.rotation = Vector3(0.0, -base_yaw + PI, 0.0)
		wc.visible = true

		# Subtle distance aerial-perspective fog tinting on native BaseMaterial3D Cycles AO materials
		var aerial_k: float = clampf(1.0 - exp(-dist_z * maxf(fog_density, 0.0011) * 0.55), 0.16, 0.42)
		var haze_tint: Color = fog_color.lerp(Color(0.54, 0.64, 0.75), 0.30)
		if _wide_city_mats.has(cid):
			for m_entry in _wide_city_mats[cid]:
				var bm_city: BaseMaterial3D = m_entry["mat"] as BaseMaterial3D
				var orig_c: Color = m_entry["base_col"] as Color
				var damped_c := Color(minf(orig_c.r, 0.86), minf(orig_c.g, 0.88), minf(orig_c.b, 0.90), orig_c.a)
				var tinted_c: Color = (damped_c * 0.88).lerp(haze_tint * 0.84, aerial_k * 0.54)
				tinted_c.a = orig_c.a
				bm_city.albedo_color = tinted_c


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


func _continent_macro_relief(cid: String, ws: float, abs_z: float, side: float) -> float:
	if abs_z <= 24.0:
		return 0.0
	var mask: float = clampf((abs_z - 24.0) / 140.0, 0.0, 1.0)
	match cid:
		"africa", "oceania":
			# Stepped flat-topped mesas & wind-scoured dunes
			var raw: float = sin(ws * 0.011 + side * 0.9) * cos(abs_z * 0.009)
			return mask * floor(raw * 3.0 + 0.5) * 14.0
		"south_america", "europe":
			# High-relief sharp cordillera / alpine crags
			var crag: float = absf(sin(ws * 0.014 + abs_z * 0.012 + side * 1.4))
			return mask * pow(crag, 1.6) * 44.0
		"asia", "north_america":
			# Terraced sunken urban basins flanking the rail line
			var basin: float = -sin(clampf((abs_z - 24.0) / 420.0, 0.0, 1.0) * PI)
			return mask * (basin * 18.0 + floor(sin(ws * 0.02) * 2.0) * 6.0)
		"antarctica":
			# Fractured tabular ice shelves & pressure ridges
			var shelf: float = clampf(sin(ws * 0.015 + abs_z * 0.008) * 2.2, -1.0, 1.0)
			return mask * shelf * 22.0
	return 0.0


func _init_mesh_buffers() -> void:
	var rn: int = RIBBON_SEGS + 1
	_bal_verts.resize(rn * 2)
	_bal_norms.resize(rn * 2)
	_bal_uvs.resize(rn * 2)
	_bal_idxs.resize(RIBBON_SEGS * 6)
	for i in range(RIBBON_SEGS):
		var a: int = i * 2
		var o: int = i * 6
		_bal_idxs[o] = a; _bal_idxs[o + 1] = a + 2; _bal_idxs[o + 2] = a + 1
		_bal_idxs[o + 3] = a + 1; _bal_idxs[o + 4] = a + 2; _bal_idxs[o + 5] = a + 3
	_bal_arrays.resize(Mesh.ARRAY_MAX)
	_bal_arrays[Mesh.ARRAY_INDEX] = _bal_idxs

	_cab_verts.resize(rn * 8)
	_cab_norms.resize(rn * 8)
	_cab_uvs.resize(rn * 8)
	_cab_idxs.resize(RIBBON_SEGS * 24)
	var c_io: int = 0
	for c_idx in range(4):
		var v_base: int = c_idx * rn * 2
		for i in range(RIBBON_SEGS):
			var a_c: int = v_base + i * 2
			_cab_idxs[c_io] = a_c; _cab_idxs[c_io + 1] = a_c + 2; _cab_idxs[c_io + 2] = a_c + 1
			_cab_idxs[c_io + 3] = a_c + 1; _cab_idxs[c_io + 4] = a_c + 2; _cab_idxs[c_io + 5] = a_c + 3
			c_io += 6
	_cab_arrays.resize(Mesh.ARRAY_MAX)
	_cab_arrays[Mesh.ARRAY_INDEX] = _cab_idxs

	_susp_verts.resize(rn * 4)
	_susp_norms.resize(rn * 4)
	_susp_uvs.resize(rn * 4)
	_susp_idxs.resize(RIBBON_SEGS * 12)
	var s_io: int = 0
	for s_idx in range(2):
		var vb_s: int = s_idx * rn * 2
		for i in range(RIBBON_SEGS):
			var a_s: int = vb_s + i * 2
			_susp_idxs[s_io] = a_s; _susp_idxs[s_io + 1] = a_s + 2; _susp_idxs[s_io + 2] = a_s + 1
			_susp_idxs[s_io + 3] = a_s + 1; _susp_idxs[s_io + 4] = a_s + 2; _susp_idxs[s_io + 5] = a_s + 3
			s_io += 6
	_susp_arrays.resize(Mesh.ARRAY_MAX)
	_susp_arrays[Mesh.ARRAY_INDEX] = _susp_idxs

	_rail_verts.resize(rn * 8)
	_rail_norms.resize(rn * 8)
	_rail_uvs.resize(rn * 8)
	_gird_verts.resize(rn * 8)
	_gird_norms.resize(rn * 8)
	_gird_uvs.resize(rn * 8)
	_rail_idxs.resize(RIBBON_SEGS * 36)
	var r_io: int = 0
	for side_i in range(2):
		var v_off: int = side_i * rn * 4
		for i in range(RIBBON_SEGS):
			var o: int = v_off + i * 4
			var n: int = v_off + (i + 1) * 4
			_rail_idxs[r_io] = o; _rail_idxs[r_io + 1] = n; _rail_idxs[r_io + 2] = o + 1
			_rail_idxs[r_io + 3] = o + 1; _rail_idxs[r_io + 4] = n; _rail_idxs[r_io + 5] = n + 1
			_rail_idxs[r_io + 6] = o + 1; _rail_idxs[r_io + 7] = n + 1; _rail_idxs[r_io + 8] = o + 2
			_rail_idxs[r_io + 9] = o + 2; _rail_idxs[r_io + 10] = n + 1; _rail_idxs[r_io + 11] = n + 2
			_rail_idxs[r_io + 12] = o + 3; _rail_idxs[r_io + 13] = n + 3; _rail_idxs[r_io + 14] = o
			_rail_idxs[r_io + 15] = o; _rail_idxs[r_io + 16] = n + 3; _rail_idxs[r_io + 17] = n
			r_io += 18
	_rail_arrays.resize(Mesh.ARRAY_MAX)
	_rail_arrays[Mesh.ARRAY_INDEX] = _rail_idxs
	_gird_arrays.resize(Mesh.ARRAY_MAX)
	_gird_arrays[Mesh.ARRAY_INDEX] = _rail_idxs

	var tu: int = TERRAIN_SEGS_U + 1
	var tv: int = tu * TERRAIN_SEGS_Z
	_terr_l_verts.resize(tv)
	_terr_l_norms.resize(tv)
	_terr_l_cols.resize(tv)
	_terr_l_uvs.resize(tv)
	_terr_r_verts.resize(tv)
	_terr_r_norms.resize(tv)
	_terr_r_cols.resize(tv)
	_terr_r_uvs.resize(tv)
	_terr_h_grid.resize(tv)
	_terr_px.resize(tu)
	_terr_py.resize(tu)
	_terr_pz.resize(tu)
	_terr_rx.resize(tu)
	_terr_rz.resize(tu)
	_terr_max_z.resize(tu)
	_terr_tz_pow.resize(TERRAIN_SEGS_Z)
	for j in range(TERRAIN_SEGS_Z):
		var tz: float = float(j) / float(TERRAIN_SEGS_Z - 1)
		_terr_tz_pow[j] = pow(tz, 1.52)
	_terr_idxs.resize(TERRAIN_SEGS_U * (TERRAIN_SEGS_Z - 1) * 6)
	var t_io: int = 0
	for i in range(TERRAIN_SEGS_U):
		for j in range(TERRAIN_SEGS_Z - 1):
			var a: int = i * TERRAIN_SEGS_Z + j
			var b: int = a + 1
			var c: int = (i + 1) * TERRAIN_SEGS_Z + j
			var d: int = c + 1
			_terr_idxs[t_io] = a; _terr_idxs[t_io + 1] = c; _terr_idxs[t_io + 2] = b
			_terr_idxs[t_io + 3] = b; _terr_idxs[t_io + 4] = c; _terr_idxs[t_io + 5] = d
			t_io += 6
	_terr_arrays.resize(Mesh.ARRAY_MAX)
	_terr_arrays[Mesh.ARRAY_INDEX] = _terr_idxs


func _ridged_fbm_crag(ws: float, abs_z: float, side: float) -> Vector2:
	# Multi-octave band-limited ridged FBM crag relief + sweeping glacial cirque gullies
	# (all wavelengths >= 8..28 mesh vertices to eliminate single-quad Nyquist faceting)
	var p1a: float = ws * 0.014 + abs_z * 0.012 + side * 1.7
	var p1b: float = ws * -0.011 + abs_z * 0.017 - side * 0.9
	var n1: float = sin(p1a + cos(p1b) * 1.15) * 0.62 + cos(p1b - sin(p1a) * 0.85) * 0.38
	var r1: float = 1.0 - absf(n1)
	r1 *= r1

	var p2a: float = ws * 0.029 - abs_z * 0.023 + side * 2.9
	var p2b: float = ws * 0.022 + abs_z * 0.031 + n1 * 1.25
	var n2: float = sin(p2a + sin(p2b) * 0.85) * 0.58 + cos(p2b) * 0.42
	var r2: float = 1.0 - absf(n2)
	r2 = r2 * r2 * (0.45 + 0.55 * r1)

	var p3a: float = ws * 0.048 + abs_z * 0.041 - side * 1.3
	var p3b: float = ws * -0.039 + abs_z * 0.046
	var n3: float = sin(p3a) * 0.55 + cos(p3b + n2 * 0.9) * 0.45
	var r3: float = (1.0 - absf(n3)) * (0.40 + 0.60 * r2)

	var crag: float = r1 * 0.52 + r2 * 0.32 + r3 * 0.16
	var g_ph: float = ws * 0.024 + sin(abs_z * 0.013 + side * 1.1) * 1.25 + side * 2.3
	var gully: float = pow(1.0 - absf(sin(g_ph)), 2.2)
	return Vector2(crag, gully)


func _terrain_height_params(w_bridge: float, canyon_w: float, ws: float, cliff_side: float, cliff_height: float, valley_depth: float, side: float, abs_z: float) -> float:
	var tz: float = clampf((abs_z - 5.2) / (TERRAIN_HALF_W - 5.2), 0.0, 1.0)
	var ridge: float = sin(ws * 0.032 + side * 1.4 + abs_z * 0.036) * 9.0 \
		+ cos(ws * 0.052 - abs_z * 0.044) * 4.6 \
		+ sin(ws * 0.015 + side * 2.1) * 12.0
	var cg: Vector2 = _ridged_fbm_crag(ws, abs_z, side)
	var crag_fbm: float = cg.x
	var gully_cut: float = cg.y
	var near_safe: float = smoothstep(14.0, 46.0, abs_z)

	var dist_mtn: float = pow(tz, 1.35) * (
		sin(ws * 0.009 + abs_z * 0.011 + side * 1.7) * 52.0
		+ cos(ws * 0.019 - abs_z * 0.016) * 30.0
		+ crag_fbm * 48.0
		- gully_cut * 16.0
		+ 34.0
	)
	var macro: float = _continent_macro_relief(_active_relief_from, ws, abs_z, side)
	if _active_relief_k > 0.01 and _active_relief_from != _active_relief_to:
		macro = lerpf(macro, _continent_macro_relief(_active_relief_to, ws, abs_z, side), _active_relief_k)

	var chasm_h: float = -98.0 + (ridge * 0.55 + (crag_fbm - 0.35) * 18.0) * tz + dist_mtn * 0.45
	var sm: float = cliff_side * side
	var cliff_f: float = maxf(0.0, sm)
	var val_f: float = maxf(0.0, -sm)
	var cliff_h: float = pow(tz, 0.72) * cliff_height * (0.62 + 0.52 * (0.5 + 0.5 * sin(ws * 0.029)) + crag_fbm * 0.36 - gully_cut * 0.18)
	var val_h: float = -pow(tz, 0.65) * valley_depth
	var canyon_ramp: float = pow(clampf((abs_z - 11.5) / 138.0, 0.0, 1.0), 0.58)
	var canyon_crags: float = (crag_fbm * 32.0 - gully_cut * 14.5) * smoothstep(14.0, 56.0, abs_z)
	var canyon_wall: float = canyon_w * (canyon_ramp * (68.0 + absf(ridge) * 0.95) + canyon_crags)
	var flank_crags: float = near_safe * pow(tz, 0.65) * ((crag_fbm - 0.36) * 24.0 - gully_cut * 8.0)
	var normal_h: float = -1.05 + cliff_f * cliff_h + val_f * val_h + canyon_wall + pow(tz, 0.85) * ridge * 1.25 + flank_crags + dist_mtn + macro + (pow(tz, 1.25) * 16.0 if absf(sm) < 0.2 else 0.0)
	var skyline: float = smoothstep(10.0, 42.0, normal_h) * smoothstep(0.10, 0.52, tz)
	var jag: float = (crag_fbm - 0.32) * 28.0 - gully_cut * 11.0 + sin(ws * 0.045 + side * 3.4) * 9.0
	normal_h += jag * skyline
	var edge_drop: float = clampf((abs_z - 4.8) / 18.0, 0.0, 1.0)
	return lerpf(normal_h, chasm_h, w_bridge * pow(edge_drop, 0.55))



func _opening_viaduct_w(ws: float) -> float:
	# Monumental concrete viaduct + suspension bridge on the opening Europe stretch (around km 0),
	# including the stretch just behind the Rear at launch (world_s wraps at the loop end).
	var m: float = fposmod(ws, 10800.0)
	var d: float = minf(m, 10800.0 - m)
	if d <= 640.0:
		return 1.0
	if d >= 880.0:
		return 0.0
	return 1.0 - smoothstep(640.0, 880.0, d)


func _on_real_viaduct(bridge_w: float, trestle_w: float, opening_w: float, tunnel_w: float) -> bool:
	return (bridge_w > 0.22 or trestle_w > 0.22 or opening_w > 0.45) and tunnel_w < 0.25


# Hide the wires that cross the chase lens. They return ahead of the locomotive and behind the rear.
func _chase_cable_fade(u: float) -> float:
	var ahead: float = smoothstep(168.0, 248.0, u)
	var behind: float = 1.0 - smoothstep(-70.0, -8.0, u)
	return clampf(ahead + behind, 0.0, 1.0)

func _terrain_height_ev(track: TrackSpline, side: float, abs_z: float) -> float:
	return _terrain_height_params(
		maxf(maxf(track.ev_bridge_w, track.ev_trestle_w), _opening_viaduct_w(track.ev_world_s)),
		track.ev_canyon_w, track.ev_world_s,
		track.ev_cliff_side, track.ev_cliff_height, track.ev_valley_depth,
		side, abs_z
	)


func terrain_height_at(s: Dictionary, side: float, abs_z: float) -> float:
	return _terrain_height_params(
		maxf(float(s["bridge_w"]), float(s["trestle_w"])),
		float(s.get("canyon_w", 0.0)), float(s["world_s"]),
		float(s["cliff_side"]), float(s["cliff_height"]), float(s["valley_depth"]),
		side, abs_z
	)


func _rebuild_all_ribbons(track: TrackSpline) -> void:
	var rn: int = RIBBON_SEGS + 1
	var inv_segs: float = 1.0 / float(RIBBON_SEGS)
	var u_span: float = RIBBON_U_MAX - RIBBON_U_MIN
	var cab_stride: int = rn * 2
	var rg_stride: int = rn * 4

	for i in range(rn):
		var u: float = RIBBON_U_MIN + u_span * (float(i) * inv_segs)
		track.eval_frame(u)
		var p: Vector3 = track.ev_pos
		var r: Vector3 = track.ev_right
		var up: Vector3 = track.ev_up
		var ws: float = track.ev_world_s
		var w_brg: float = maxf(maxf(track.ev_bridge_w, track.ev_trestle_w), _opening_viaduct_w(ws))

		# Ballast ribbon
		var bi: int = i * 2
		var hw_b: float = lerpf(4.4, 3.6, w_brg)
		var p_bal: Vector3 = p - up * 0.88
		_bal_verts[bi] = p_bal - r * hw_b
		_bal_verts[bi + 1] = p_bal + r * hw_b
		_bal_norms[bi] = up
		_bal_norms[bi + 1] = up
		var ws_b: float = ws * 0.11
		_bal_uvs[bi] = Vector2(ws_b, 0.0)
		_bal_uvs[bi + 1] = Vector2(ws_b, 1.0)

		# Shared pass for all 4 catenary power lines
		var tc: float = smoothstep(0.15, 0.45, track.ev_tunnel_w)
		var sag: float = absf(cos((ws * PI) * (1.0 / 28.0)))
		var uv_c: float = float(i) * 0.1
		var c0y: float = lerpf(9.95, 9.52, tc)
		var c1y: float = lerpf(10.28 + 0.58 * sag, 9.72, tc)
		var c2y: float = lerpf(10.35 + 0.45 * sag, 9.65, tc)
		var ci0: int = i * 2
		var ci1: int = cab_stride + ci0
		var ci2: int = cab_stride * 2 + ci0
		var ci3: int = cab_stride * 3 + ci0
		var cable_fade: float = _chase_cable_fade(u)
		var hw0: float = 0.036 * cable_fade
		var hw1: float = 0.042 * cable_fade
		var hw2: float = 0.048 * cable_fade
		_cab_verts[ci0] = p + r * -hw0 + up * c0y
		_cab_verts[ci0 + 1] = p + r * hw0 + up * c0y
		_cab_verts[ci1] = p + r * -hw1 + up * c1y
		_cab_verts[ci1 + 1] = p + r * hw1 + up * c1y
		_cab_verts[ci2] = p + r * (-4.25 - hw2) + up * c2y
		_cab_verts[ci2 + 1] = p + r * (-4.25 + hw2) + up * c2y
		_cab_verts[ci3] = p + r * (4.25 - hw2) + up * c2y
		_cab_verts[ci3 + 1] = p + r * (4.25 + hw2) + up * c2y
		_cab_norms[ci0] = up; _cab_norms[ci0 + 1] = up
		_cab_norms[ci1] = up; _cab_norms[ci1 + 1] = up
		_cab_norms[ci2] = up; _cab_norms[ci2 + 1] = up
		_cab_norms[ci3] = up; _cab_norms[ci3 + 1] = up
		_cab_uvs[ci0] = Vector2(uv_c, 0.0); _cab_uvs[ci0 + 1] = Vector2(uv_c, 1.0)
		_cab_uvs[ci1] = Vector2(uv_c, 0.0); _cab_uvs[ci1 + 1] = Vector2(uv_c, 1.0)
		_cab_uvs[ci2] = Vector2(uv_c, 0.0); _cab_uvs[ci2 + 1] = Vector2(uv_c, 1.0)
		_cab_uvs[ci3] = Vector2(uv_c, 0.0); _cab_uvs[ci3 + 1] = Vector2(uv_c, 1.0)

		# Swooping twin parabolic suspension cables synced to pylon_step = 128.0 m
		var on_susp: bool = track.ev_spiral_w < 0.05 and _on_real_viaduct(track.ev_bridge_w, track.ev_trestle_w, _opening_viaduct_w(ws), track.ev_tunnel_w)
		var ph_s: float = fposmod(ws - 76.0, 128.0) / 128.0
		var arch_t: float = absf(ph_s * 2.0 - 1.0)
		var sy: float = 4.2 + 34.0 * arch_t * arch_t
		var shw: float = (0.16 if on_susp else 0.0) * cable_fade
		var si0: int = i * 2
		var si1: int = cab_stride + si0
		_susp_verts[si0] = p + r * (-7.45 - shw) + up * sy
		_susp_verts[si0 + 1] = p + r * (-7.45 + shw) + up * sy
		_susp_verts[si1] = p + r * (7.45 - shw) + up * sy
		_susp_verts[si1 + 1] = p + r * (7.45 + shw) + up * sy
		_susp_norms[si0] = up; _susp_norms[si0 + 1] = up
		_susp_norms[si1] = up; _susp_norms[si1 + 1] = up
		_susp_uvs[si0] = Vector2(uv_c, 0.0); _susp_uvs[si0 + 1] = Vector2(uv_c, 1.0)
		_susp_uvs[si1] = Vector2(uv_c, 0.0); _susp_uvs[si1 + 1] = Vector2(uv_c, 1.0)

		# Shared pass for left/right rails
		var ws_r: float = ws * 0.25
		var up_rt: Vector3 = up * -0.60
		var up_rb: Vector3 = up * -0.84
		var neg_r: Vector3 = -r
		for s_i in range(2):
			var zc_r: float = -1.62 if s_i == 0 else 1.62
			var oi: int = s_i * rg_stride + i * 4
			var rl: Vector3 = r * (zc_r - 0.14)
			var rr: Vector3 = r * (zc_r + 0.14)
			_rail_verts[oi] = p + rl + up_rt
			_rail_verts[oi + 1] = p + rr + up_rt
			_rail_verts[oi + 2] = p + rr + up_rb
			_rail_verts[oi + 3] = p + rl + up_rb
			_rail_norms[oi] = up; _rail_norms[oi + 1] = up; _rail_norms[oi + 2] = r; _rail_norms[oi + 3] = neg_r
			_rail_uvs[oi] = Vector2(ws_r, 0.0); _rail_uvs[oi + 1] = Vector2(ws_r, 0.5)
			_rail_uvs[oi + 2] = Vector2(ws_r, 1.0); _rail_uvs[oi + 3] = Vector2(ws_r, 0.5)

		# Shared pass for left/right viaduct girders
		var ws_g: float = ws * 0.08
		var up_gt: Vector3 = up * lerpf(-0.92, -0.14, w_brg)
		var up_gb: Vector3 = up * lerpf(-1.28, -2.15, w_brg)
		for s_i in range(2):
			var zc_g: float = -3.95 if s_i == 0 else 3.95
			var oi: int = s_i * rg_stride + i * 4
			var gl: Vector3 = r * (zc_g - 0.44)
			var gr: Vector3 = r * (zc_g + 0.44)
			_gird_verts[oi] = p + gl + up_gt
			_gird_verts[oi + 1] = p + gr + up_gt
			_gird_verts[oi + 2] = p + gr + up_gb
			_gird_verts[oi + 3] = p + gl + up_gb
			_gird_norms[oi] = up; _gird_norms[oi + 1] = up; _gird_norms[oi + 2] = r; _gird_norms[oi + 3] = neg_r
			_gird_uvs[oi] = Vector2(ws_g, 0.0); _gird_uvs[oi + 1] = Vector2(ws_g, 0.5)
			_gird_uvs[oi + 2] = Vector2(ws_g, 1.0); _gird_uvs[oi + 3] = Vector2(ws_g, 0.5)

	_ballast_mesh.clear_surfaces()
	_bal_arrays[Mesh.ARRAY_VERTEX] = _bal_verts
	_bal_arrays[Mesh.ARRAY_NORMAL] = _bal_norms
	_bal_arrays[Mesh.ARRAY_TEX_UV] = _bal_uvs
	_ballast_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _bal_arrays)

	_catenary_cables_mesh.clear_surfaces()
	_cab_arrays[Mesh.ARRAY_VERTEX] = _cab_verts
	_cab_arrays[Mesh.ARRAY_NORMAL] = _cab_norms
	_cab_arrays[Mesh.ARRAY_TEX_UV] = _cab_uvs
	_catenary_cables_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _cab_arrays)

	_susp_cables_mesh.clear_surfaces()
	_susp_arrays[Mesh.ARRAY_VERTEX] = _susp_verts
	_susp_arrays[Mesh.ARRAY_NORMAL] = _susp_norms
	_susp_arrays[Mesh.ARRAY_TEX_UV] = _susp_uvs
	_susp_cables_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _susp_arrays)

	_rails_mesh.clear_surfaces()
	_rail_arrays[Mesh.ARRAY_VERTEX] = _rail_verts
	_rail_arrays[Mesh.ARRAY_NORMAL] = _rail_norms
	_rail_arrays[Mesh.ARRAY_TEX_UV] = _rail_uvs
	_rails_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _rail_arrays)

	_girders_mesh.clear_surfaces()
	_gird_arrays[Mesh.ARRAY_VERTEX] = _gird_verts
	_gird_arrays[Mesh.ARRAY_NORMAL] = _gird_norms
	_gird_arrays[Mesh.ARRAY_TEX_UV] = _gird_uvs
	_girders_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _gird_arrays)


func _rebuild_terrain_side(mesh: ArrayMesh, verts: PackedVector3Array, norms: PackedVector3Array, cols: PackedColorArray, uvs: PackedVector2Array, track: TrackSpline, side: float) -> void:
	var c_rock: Color = _ground_dark_color
	var c_mid: Color = _ground_mid_color
	var c_snow: Color = _ground_base_color.lerp(Color8(212, 224, 236), 0.55)
	var c_ice := Color8(84, 134, 172)
	var tu: int = TERRAIN_SEGS_U + 1
	var inv_tu: float = 1.0 / float(TERRAIN_SEGS_U)
	var u_span: float = RIBBON_U_MAX - RIBBON_U_MIN

	# Pass 1: single TrackSpline sample & single height evaluation per vertex (3x fewer calls!)
	for i in range(tu):
		var u: float = RIBBON_U_MIN + u_span * (float(i) * inv_tu)
		track.eval_frame(u)
		var curv_mid: float = track.ev_curv
		var tang: Vector3 = track.ev_tan
		var p: Vector3 = track.ev_pos
		var w_brg: float = maxf(maxf(track.ev_bridge_w, track.ev_trestle_w), _opening_viaduct_w(track.ev_world_s))
		var cyn_w: float = track.ev_canyon_w
		var ws: float = track.ev_world_s
		var cs: float = track.ev_cliff_side
		var ch: float = track.ev_cliff_height
		var vd: float = track.ev_valley_depth

		var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
		var rx: float = -tang.z / hlen
		var rz: float = tang.x / hlen
		_terr_px[i] = p.x; _terr_py[i] = p.y; _terr_pz[i] = p.z
		_terr_rx[i] = rx; _terr_rz[i] = rz

		var max_z: float = TERRAIN_HALF_W
		var concave_k: float = maxf(0.0, curv_mid * side)
		if concave_k > 0.0004:
			max_z = clampf(0.72 / concave_k, 58.0, TERRAIN_HALF_W)
		_terr_max_z[i] = max_z
		var w_sp_terr: float = _spiral_terrain_suppress_w(ws)
		var z_span: float = max_z - 5.2
		var row_off: int = i * TERRAIN_SEGS_Z
		for j in range(TERRAIN_SEGS_Z):
			var abs_z: float = 5.2 + _terr_tz_pow[j] * z_span
			var h: float = _terrain_height_params(w_brg, cyn_w, ws, cs, ch, vd, side, abs_z)
			if w_sp_terr > 0.001:
				h = lerpf(h, -285.0, w_sp_terr)
			_terr_h_grid[row_off + j] = h
			verts[row_off + j] = Vector3(p.x + rx * side * abs_z, p.y + h, p.z + rz * side * abs_z)
			uvs[row_off + j] = Vector2(ws * 0.032, side * abs_z * 0.032)

	# Pass 2: normals & vertex colors derived directly from cached grid vertices
	for i in range(tu):
		var i_n: int = mini(TERRAIN_SEGS_U, i + 1)
		var i_p: int = maxi(0, i - 1)
		var row_off: int = i * TERRAIN_SEGS_Z
		var row_n: int = i_n * TERRAIN_SEGS_Z
		var row_p: int = i_p * TERRAIN_SEGS_Z
		for j in range(TERRAIN_SEGS_Z):
			var idx: int = row_off + j
			var j_n: int = mini(TERRAIN_SEGS_Z - 1, j + 1)
			var j_p: int = maxi(0, j - 1)
			var du_vec: Vector3 = verts[row_n + j] - verts[row_p + j]
			var dz_vec: Vector3 = verts[row_off + j_n] - verts[row_off + j_p]
			var nrm: Vector3 = (dz_vec.cross(du_vec) if side > 0.0 else du_vec.cross(dz_vec)).normalized()
			if nrm.y < 0.0:
				nrm = -nrm
			norms[idx] = nrm
			var h: float = _terr_h_grid[idx]
			var slope: float = clampf(1.0 - nrm.y, 0.0, 1.0)
			var col: Color = c_mid.lerp(c_snow, clampf((h + 6.0) / 36.0, 0.0, 1.0) * 0.72)
			if slope > 0.28:
				col = col.lerp(c_rock, clampf((slope - 0.28) / 0.42, 0.0, 1.0) * 0.35)
			if h < -16.0:
				col = col.lerp(c_ice, clampf((-h - 16.0) / 36.0, 0.0, 1.0) * 0.78)
			cols[idx] = col

	mesh.clear_surfaces()
	_terr_arrays[Mesh.ARRAY_VERTEX] = verts
	_terr_arrays[Mesh.ARRAY_COLOR] = cols
	_terr_arrays[Mesh.ARRAY_NORMAL] = norms
	_terr_arrays[Mesh.ARRAY_TEX_UV] = uvs
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _terr_arrays)


func _update_continent_props(cid: String, track: TrackSpline, scroll_m: float, zero_xf: Transform3D, hide_fn_mode: int, blend_k: float) -> void:
	# hide_fn_mode: 0=show all, 1=from side (hide fade_seed < k), 2=to side (hide fade_seed >= k)
	if not _continent_mm_data.has(cid):
		return
	var entries: Array = _continent_mm_data[cid]
	for entry in entries:
		var slots: Array = entry["slots"]
		var parts: Array = entry["parts"]
		for si in range(slots.size()):
			var sl: Dictionary = slots[si]
			var hide_slot: bool = false
			if hide_fn_mode == 1 and float(sl["fade_seed"]) < blend_k:
				hide_slot = true
			elif hide_fn_mode == 2 and float(sl["fade_seed"]) >= blend_k:
				hide_slot = true
			var is_roadside: bool = bool(sl.get("is_roadside", false))
			if not hide_slot:
				var av_dz: float = float(sl["dist_z"])
				if is_roadside or (av_dz >= 27.0 and av_dz <= 520.0):
					var av_wx: float = fposmod(float(sl["base_x"]) - scroll_m + 820.0, PROP_SPAN_X) - 820.0
					track.eval_frame(clampf(av_wx, RIBBON_U_MIN + 15.0, RIBBON_U_MAX - 15.0))
					if _avalanche_w(track.ev_world_s) > 0.05 or _spiral_terrain_suppress_w(track.ev_world_s) > 0.05:
						hide_slot = true
					elif is_roadside:
						var on_viaduct: bool = _on_real_viaduct(track.ev_bridge_w, track.ev_trestle_w, _opening_viaduct_w(track.ev_world_s), track.ev_tunnel_w)
						if on_viaduct or track.ev_bridge_w > 0.12 or track.ev_trestle_w > 0.12 or track.ev_tunnel_w > 0.18 or track.ev_canyon_w > 0.22:
							hide_slot = true
						else:
							var th_road: float = _terrain_height_ev(track, float(sl["side"]), av_dz)
							if th_road < -12.0:
								hide_slot = true
			if hide_slot:
				if not bool(sl["hidden"]):
					sl["hidden"] = true
					for part in parts:
						(part["mm"] as MultiMesh).set_instance_transform(si, zero_xf)
				continue
			sl["hidden"] = false
			var wx: float = fposmod(float(sl["base_x"]) - scroll_m + 820.0, PROP_SPAN_X) - 820.0
			var u: float = clampf(wx, RIBBON_U_MIN + 15.0, RIBBON_U_MAX - 15.0)
			track.eval_frame(u)
			var tang: Vector3 = track.ev_tan
			var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
			var rx: float = -tang.z / hlen
			var rz: float = tang.x / hlen
			var side: float = float(sl["side"])
			var dz: float = float(sl["dist_z"])
			var min_z: float = float(sl["min_safe_z"])
			var wr: float = float(sl["world_r"])
			var c_k: float = maxf(0.0, track.ev_curv * side)
			if c_k > 0.0004:
				dz = maxf(min_z, minf(dz, 0.68 / c_k))
			var seat: Dictionary = _slope_frame(track, side, rx, rz, dz, wr, float(sl["tilt_k"]))
			var ground_up: Vector3 = seat["up"]
			var surf: Vector3 = seat["surf"]
			var flat_basis: Basis = Basis(Vector3.UP, float(sl["yaw"])) * (sl["lean_basis"] as Basis)
			var extra_sink: float = 0.0
			var tremor_x: float = 0.0
			var tremor_z: float = 0.0

			# Dynamic catastrophe-triggered collapse for standing/leaning buildings & infrastructure near the event
			var can_collapse: bool = (not is_roadside) and (int(sl["collapse_state"]) < 2) and (String(sl["category"]) == "building" or String(sl["category"]) == "infra") and not (String(sl["prop_id"]) in LLSCENES_INDUSTRIAL_PROPS) and not (String(sl["prop_id"]) in ["apoc_highway_pileup", "apoc_evac_checkpoint", "apoc_frozen_billboard"])
			if can_collapse:
				var cp: float = float(sl["collapse_p"])
				var is_col: bool = bool(sl["collapsing"])
				if _active_cat_collapse and not is_col and cp < 1.0:
					if dz < 220.0 and absf(wx - _active_cat_focus_x) < _active_cat_radius:
						sl["collapsing"] = true
						_collapses_dirty = true
						is_col = true
				if is_col and cp < 1.0:
					cp = minf(1.0, cp + _cat_dt * _active_cat_rate)
					sl["collapse_p"] = cp
				if cp > 0.001:
					# Accelerating gravity topple outward/parallel away from the rails (never blocks train)
					var ease_p: float = cp * cp
					var fall_dir: float = float(sl["collapse_dir"])
					var topple_ang: float = ease_p * 1.18 * side # outward away from rails
					var twist_ang: float = ease_p * 0.28 * fall_dir
					flat_basis = Basis.from_euler(Vector3(twist_ang, 0.0, topple_ang)) * flat_basis
					extra_sink = ease_p * (4.2 + minf(wr * 0.16, 6.5))
					if cp < 0.88:
						var shake: float = (1.0 - cp) * 0.55
						tremor_x = sin(_active_cat_time * 38.0 + float(sl["fade_seed"]) * 25.0) * shake
						tremor_z = cos(_active_cat_time * 31.0 + float(sl["fade_seed"]) * 19.0) * shake

			var posed: Basis = _reup(flat_basis, ground_up)
			var bury: float = float(sl["bury_k"]) * float(sl["vert_h"])
			var pos := surf + ground_up * (float(sl["bottom"]) - bury - extra_sink) + Vector3(tremor_x, 0.0, tremor_z)
			var parent_xf := Transform3D(posed, pos)
			for part in parts:
				(part["mm"] as MultiMesh).set_instance_transform(si, parent_xf * (part["local_xf"] as Transform3D))

	if _continent_rubble_mm.has(cid):
		var r_mm: MultiMesh = _continent_rubble_mm[cid]
		var r_slots: Array = _continent_rubble_slots[cid]
		for ri in range(r_slots.size()):
			var rsl: Dictionary = r_slots[ri]
			var hide_r: bool = false
			if hide_fn_mode == 1 and float(rsl["fade_seed"]) < blend_k:
				hide_r = true
			elif hide_fn_mode == 2 and float(rsl["fade_seed"]) >= blend_k:
				hide_r = true
			if not hide_r:
				var av_rdz: float = float(rsl["dist_z"])
				if av_rdz >= 27.0 and av_rdz <= 520.0:
					var av_rwx: float = fposmod(float(rsl["base_x"]) - scroll_m + 820.0, PROP_SPAN_X) - 820.0
					track.eval_frame(clampf(av_rwx, RIBBON_U_MIN + 15.0, RIBBON_U_MAX - 15.0))
					if _avalanche_w(track.ev_world_s) > 0.05 or _spiral_terrain_suppress_w(track.ev_world_s) > 0.05:
						hide_r = true
			if hide_r:
				if not bool(rsl["hidden"]):
					rsl["hidden"] = true
					r_mm.set_instance_transform(ri, zero_xf)
				continue
			rsl["hidden"] = false
			var rwx: float = fposmod(float(rsl["base_x"]) - scroll_m + 820.0, PROP_SPAN_X) - 820.0
			var ru: float = clampf(rwx, RIBBON_U_MIN + 15.0, RIBBON_U_MAX - 15.0)
			track.eval_frame(ru)
			var rtang: Vector3 = track.ev_tan
			var rhlen: float = maxf(0.001, Vector2(rtang.x, rtang.z).length())
			var rrx: float = -rtang.z / rhlen
			var rrz: float = rtang.x / rhlen
			var rside: float = float(rsl["side"])
			var rdz: float = float(rsl["dist_z"])
			var rmin_z: float = float(rsl["min_safe_z"])
			var rck: float = maxf(0.0, track.ev_curv * rside)
			if rck > 0.0004:
				rdz = maxf(rmin_z, minf(rdz, 0.68 / rck))
			var rseat: Dictionary = _slope_frame(track, rside, rrx, rrz, rdz, 14.0, 0.85)
			var rup: Vector3 = rseat["up"]
			var rsurf: Vector3 = rseat["surf"]
			var rpos: Vector3 = rsurf + rup * -1.85
			r_mm.set_instance_transform(ri, Transform3D(_reup(rsl["basis"] as Basis, rup), rpos))


func update_world(gs: GameState, track: TrackSpline, t: float, cam_mode: String, fog_color: Color, fog_density: float = 0.0020) -> void:
	var blend: Dictionary = gs.get_biome_blend()
	var bid: String = String(blend["id"])
	var from_id: String = String(blend["from"])
	var to_id: String = String(blend["to"])
	var b_k: float = float(blend["k"])

	_ground_base_color = blend["ground0"]
	_ground_mid_color = blend.get("ground1", blend["ground0"])
	_ground_dark_color = blend.get("ground2", Color8(36, 48, 62))
	_active_relief_from = from_id
	_active_relief_to = to_id
	_active_relief_k = b_k

	_sky_pivot.rotation.y = -track.world_heading_rad
	if bid != _last_far_biome and _far_tex_cache.has(bid):
		_far_mat.set_shader_parameter("u_map", _far_tex_cache[bid])
		_far_mat.set_shader_parameter("u_has_map", 1.0)
		_last_far_biome = bid
		_avalanche_applied_far = bid
	_update_avalanche_backdrop(track, bid)
	var scroll_m: float = gs.visual_scroll_m + (0.0 if gs.started else t * 4.2)
	_far_mat.set_shader_parameter("u_offset_x", fmod(scroll_m * 0.00045, 1.0))
	_far_mat.set_shader_parameter("u_fog_color", Vector3(fog_color.r, fog_color.g, fog_color.b))
	for ri in range(_ridge_spins.size()):
		_ridge_spins[ri].rotation.y = scroll_m * _ridge_rates[ri]

	if absf(track.scroll_s - _last_mesh_scroll_s) > 0.005 or from_id != _last_mesh_from or to_id != _last_mesh_to or absf(b_k - _last_mesh_k) > 0.005:
		_last_mesh_scroll_s = track.scroll_s
		_last_mesh_from = from_id
		_last_mesh_to = to_id
		_last_mesh_k = b_k
		_rebuild_all_ribbons(track)
		_rebuild_terrain_side(_terrain_left_mesh, _terr_l_verts, _terr_l_norms, _terr_l_cols, _terr_l_uvs, track, -1.0)
		_rebuild_terrain_side(_terrain_right_mesh, _terr_r_verts, _terr_r_norms, _terr_r_cols, _terr_r_uvs, track, 1.0)
	if _chasm_mat != null:
		_chasm_mat.set_shader_parameter("u_scroll_s", track.scroll_s)
		_chasm_mat.set_shader_parameter("u_time", t)
		_chasm_mat.set_shader_parameter("u_fog_color", fog_color)
		_chasm_mat.set_shader_parameter("u_fog_density", fog_density)

	# Cross-blended signature dusk terrain palettes for all 7 continents
	var pa: Array = CONTINENT_TERRAIN_PALETTES.get(from_id, CONTINENT_TERRAIN_PALETTES["europe"])
	var pb: Array = CONTINENT_TERRAIN_PALETTES.get(to_id, CONTINENT_TERRAIN_PALETTES["europe"])
	var snow_lit_cur: Color = (pa[0] as Color).lerp(pb[0] as Color, b_k)
	var cliff_light_cur: Color = (pa[3] as Color).lerp(pb[3] as Color, b_k)
	var pool_light_cur: Color = (pa[5] as Color).lerp(pb[5] as Color, b_k)
	if _terrain_mat != null:
		_terrain_mat.set_shader_parameter("u_snow_lit", snow_lit_cur)
		_terrain_mat.set_shader_parameter("u_snow_shade", (pa[1] as Color).lerp(pb[1] as Color, b_k))
		_terrain_mat.set_shader_parameter("u_cliff_dark", (pa[2] as Color).lerp(pb[2] as Color, b_k))
		_terrain_mat.set_shader_parameter("u_cliff_light", cliff_light_cur)
		_terrain_mat.set_shader_parameter("u_pool_dark", (pa[4] as Color).lerp(pb[4] as Color, b_k))
		_terrain_mat.set_shader_parameter("u_pool_light", pool_light_cur)
	if _ridge_mat != null:
		_ridge_mat.set_shader_parameter("u_ridge_snow", snow_lit_cur)
		_ridge_mat.set_shader_parameter("u_ridge_rock", cliff_light_cur)
		_ridge_mat.set_shader_parameter("u_fog_color", Vector3(fog_color.r, fog_color.g, fog_color.b))
		_ridge_mat.set_shader_parameter("u_fog_density", fog_density)
	if _chasm_mat != null:
		_chasm_mat.set_shader_parameter("u_pool_tint", pool_light_cur)

	# MultiMesh sleepers
	var sl_step: float = 4.4
	var sl_off: float = fposmod(track.scroll_s, sl_step)
	var sl_mm: MultiMesh = _sleepers_mm.multimesh
	for i in range(SLEEPER_COUNT):
		var u: float = -855.0 + float(i) * sl_step - sl_off
		if u > 1535.0:
			continue
		track.eval_pose(u)
		sl_mm.set_instance_transform(i, Transform3D(Basis(track.ev_tan, track.ev_up, track.ev_right), track.ev_pos - track.ev_up * 0.80))

	# MultiMesh stepped concrete viaduct buttress walls & snow-capped parapets
	var pier_step: float = 32.0
	var pier_off: float = fposmod(track.scroll_s, pier_step)
	var zero_xf := Transform3D(Basis.from_scale(Vector3.ZERO), Vector3(0, -200, 0))
	var pi_mm: MultiMesh = _piers_mm.multimesh
	for i in range(PIER_COUNT):
		var u: float = -855.0 + float(i) * pier_step - pier_off
		if u > 1535.0:
			pi_mm.set_instance_transform(i, zero_xf)
			continue
		track.eval_frame(u)
		if track.ev_spiral_w < 0.05 and (track.ev_bridge_w > 0.18 or track.ev_trestle_w > 0.18 or _opening_viaduct_w(track.ev_world_s) > 0.35 or absf(track.ev_cliff_side) > 0.45):
			var p: Vector3 = track.ev_pos
			pi_mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, -track.ev_yaw), Vector3(p.x, p.y - 0.8, p.z)))
		else:
			pi_mm.set_instance_transform(i, zero_xf)

	# Hanging translucent icicle clusters along viaduct parapet undersides
	var ic_step: float = 14.0
	var ic_off: float = fposmod(track.scroll_s, ic_step)
	var ic_mm: MultiMesh = _icicles_mm.multimesh
	for i in range(ICICLE_COUNT):
		var u: float = -420.0 + float(i) * ic_step - ic_off
		if u > 760.0:
			ic_mm.set_instance_transform(i, zero_xf)
			continue
		track.eval_frame(u)
		if track.ev_spiral_w < 0.05 and (track.ev_bridge_w > 0.18 or track.ev_trestle_w > 0.18 or _opening_viaduct_w(track.ev_world_s) > 0.35 or absf(track.ev_cliff_side) > 0.45):
			var side_ic: float = 1.0 if (i & 1) == 0 else -1.0
			var pos_ic: Vector3 = track.ev_pos + track.ev_right * (side_ic * 4.55) - track.ev_up * 1.4
			ic_mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, -track.ev_yaw), pos_ic))
		else:
			ic_mm.set_instance_transform(i, zero_xf)

	# Aged & storm-damaged composite catenary pylons
	var cat_step: float = 28.0
	var cat_off: float = fposmod(track.scroll_s, cat_step)
	var cat_mm: MultiMesh = _catenary_mm.multimesh
	for i in range(CATENARY_COUNT):
		var u: float = -855.0 + float(i) * cat_step - cat_off
		track.eval_frame(u)
		if track.ev_tunnel_w > 0.3 or u > 1535.0:
			cat_mm.set_instance_transform(i, zero_xf)
		else:
			var side: float = 1.0 if (i & 1) == 0 else -1.0
			var cs: Dictionary = _catenary_seeds[i]
			var snapped: bool = bool(cs["snapped"])
			var lean: float = float(cs["lean"])
			if _active_cat_collapse and absf(u - _active_cat_focus_x) < _active_cat_radius:
				var prox: float = 1.0 - absf(u - _active_cat_focus_x) / _active_cat_radius
				lean += signf(lean if absf(lean) > 0.01 else 1.0) * prox * prox * (0.48 if gs.turb_severity == "severe" else 0.26)
			var y_scl: float = 0.56 if snapped else 1.0
			var pos: Vector3 = track.ev_pos + track.ev_right * (side * 5.4) + track.ev_up * (4.8 * y_scl)
			var c_yaw: float = -track.ev_yaw + (PI if side < 0.0 else 0.0)
			var c_basis: Basis = Basis(Vector3.UP, c_yaw) * Basis.from_euler(Vector3(0.0, 0.0, lean)) * Basis.from_scale(Vector3(1.0, y_scl, 1.0))
			cat_mm.set_instance_transform(i, Transform3D(c_basis, pos))

	# Weathered & frost-heaved retaining walls
	var w_step: float = 26.0
	var w_off: float = fposmod(track.scroll_s, w_step)
	var ret_mm: MultiMesh = _retaining_mm.multimesh
	for i in range(RETAINING_COUNT):
		var u: float = -850.0 + float(i) * w_step - w_off
		track.eval_frame(u)
		if track.ev_spiral_w > 0.05 or maxf(maxf(track.ev_bridge_w, track.ev_trestle_w), _opening_viaduct_w(track.ev_world_s)) > 0.32 or u > 1530.0:
			ret_mm.set_instance_transform(i, zero_xf)
		else:
			var side: float = -1.0 if (track.ev_cliff_side < -0.15 or (i & 1) == 0) else 1.0
			var pos: Vector3 = track.ev_pos + track.ev_right * (side * 6.0) + track.ev_up * 0.15
			var w_basis: Basis = Basis(Vector3.UP, -track.ev_yaw) * Basis.from_euler(Vector3(0.0, 0.0, _retaining_seeds[i]))
			ret_mm.set_instance_transform(i, Transform3D(w_basis, pos))

	# Frosted trackside railway kilometer marker posts (rhythmic speed cue outside catenary masts)
	if _mileposts_mm != null:
		var mp_step: float = 96.0
		var mp_off: float = fposmod(track.scroll_s, mp_step)
		var mp_mm: MultiMesh = _mileposts_mm.multimesh
		for i in range(MILEPOST_COUNT):
			var u: float = -760.0 + float(i) * mp_step - mp_off
			track.eval_frame(u)
			var on_v: bool = _on_real_viaduct(track.ev_bridge_w, track.ev_trestle_w, _opening_viaduct_w(track.ev_world_s), track.ev_tunnel_w)
			if track.ev_spiral_w > 0.05 or on_v or track.ev_tunnel_w > 0.22 or u > 1510.0:
				mp_mm.set_instance_transform(i, zero_xf)
			else:
				var mside: float = 1.0 if (i & 1) == 0 else -1.0
				var mpos: Vector3 = track.ev_pos + track.ev_right * (mside * 7.2) - track.ev_up * 0.92
				var m_yaw: float = -track.ev_yaw + (PI if mside < 0.0 else 0.0)
				var m_basis: Basis = Basis(Vector3.UP, m_yaw) * Basis.from_euler(Vector3(0.0, 0.0, _milepost_seeds[i]))
				mp_mm.set_instance_transform(i, Transform3D(m_basis, mpos))

	# Suspension bridge pylons only on real viaduct spans, so open plains stay open.
	var pylon_step: float = 128.0
	var pylon_off: float = fposmod(track.scroll_s, pylon_step)
	for i in range(_bridge_pylons.size()):
		var slot: Node3D = _bridge_pylons[i]
		var u: float = -820.0 + float(i) * pylon_step - pylon_off
		track.eval_frame(u)
		var is_viaduct: bool = track.ev_spiral_w < 0.05 and _on_real_viaduct(track.ev_bridge_w, track.ev_trestle_w, _opening_viaduct_w(track.ev_world_s), track.ev_tunnel_w)
		if is_viaduct and u > -855.0 and u < 1530.0:
			slot.visible = true
			var p: Vector3 = track.ev_pos
			slot.position = Vector3(p.x, p.y - 1.0, p.z)
			slot.rotation = Vector3(0.0, -track.ev_yaw, 0.0)
		else:
			slot.visible = false

	# Steel Warren-truss bridge spans framing major viaduct/bridge crossings
	if not _truss_spans.is_empty():
		var truss_step: float = 190.0
		var truss_off: float = fposmod(track.scroll_s, truss_step)
		for ti in range(_truss_spans.size()):
			var sp: Node3D = _truss_spans[ti]
			var u: float = 40.0 + float(ti) * truss_step - truss_off
			track.eval_frame(u)
			if track.ev_spiral_w < 0.05 and track.ev_bridge_w > 0.25 and track.ev_tunnel_w < 0.2 and u > -220.0 and u < 1100.0:
				sp.visible = true
				sp.transform = Transform3D(Basis(track.ev_tan, track.ev_up, track.ev_right), track.ev_pos - track.ev_up * 0.2)
			else:
				sp.visible = false

	# Continuous snow-crusted avalanche sheds / rock tunnel arches (Colab-baked GLB)
	var arch_step: float = 24.0
	var arch_off: float = fposmod(track.scroll_s, arch_step)
	for i in range(_tunnel_arches.size()):
		var slot: Node3D = _tunnel_arches[i]
		var u: float = -300.0 + float(i) * arch_step - arch_off
		track.eval_frame(u)
		if track.ev_tunnel_w > 0.22 and u > -840.0 and u < 1520.0:
			slot.visible = true
			slot.transform = Transform3D(Basis(track.ev_tan, track.ev_up, track.ev_right), track.ev_pos - track.ev_up * 0.8)
		else:
			slot.visible = false

	# Avalanche Tunnel twin flanking mountain walls (rise/sink at the sector ends)
	_update_avalanche_mountains(track)

	# Spiral Descent alpine massif + stone-arched viaduct & portal piers
	_update_spiral_descent(track)

	# Aged & storm-tilted overhead signal gantries with dead / flickering lamps
	var gan_step: float = 125.0
	var gan_off: float = fposmod(track.scroll_s, gan_step)
	for i in range(_gantries.size()):
		var g: Node3D = _gantries[i]
		var u: float = -810.0 + float(i) * gan_step - gan_off
		track.eval_frame(u)
		if track.ev_spiral_w > 0.05 or track.ev_tunnel_w > 0.25 or track.ev_bridge_w > 0.40 or u > 1520.0:
			g.visible = false
		else:
			g.visible = true
			var g_meta: Dictionary = _gantry_meta[i]
			var g_basis: Basis = Basis(track.ev_tan, track.ev_up, track.ev_right) * Basis.from_euler(Vector3(float(g_meta["lean"]), 0.0, 0.0))
			g.transform = Transform3D(g_basis, track.ev_pos)
			for linfo in g_meta["lamps"]:
				if String(linfo["state"]) == "flicker":
					var ph: float = float(linfo["phase"])
					var fl_sig: float = sin(t * 9.0 + ph) * cos(t * 4.3 + ph * 0.7) * 0.5 + 0.5
					var fl: float = 1.0 if fl_sig >= 0.32 else 0.15
					(linfo["mat"] as StandardMaterial3D).albedo_color = (linfo["base_col"] as Color) * fl

	# Smooth cross-continent blending for clustered ruins + rubble fields
	_cat_dt = clampf(t - _last_prop_t, 0.0, 0.05) if _last_prop_t >= 0.0 else 0.016
	_last_prop_t = t
	_active_cat_time = t
	if _collapses_dirty and gs.started and gs.time_elapsed < 0.35:
		_collapses_dirty = false
		for cid_r in _continent_mm_data.keys():
			for entry_r in _continent_mm_data[cid_r]:
				for sl_r in entry_r["slots"]:
					sl_r["collapse_p"] = 0.0
					sl_r["collapsing"] = false
	var cat_sev: bool = (gs.turb_severity == "severe")
	var cat_on: bool = gs.started and (gs.turb_intensity > 0.08 or (not gs.active_event.is_empty() and gs.catastrophe_events))
	_active_cat_collapse = cat_on
	_active_cat_rate = 0.52 if cat_sev else (0.34 if gs.turb_intensity > 0.08 else 0.24)
	_active_cat_focus_x = gs.player_x
	_active_cat_radius = 280.0 if cat_sev else 210.0

	var is_blending: bool = (b_k > 0.08 and b_k < 0.92 and from_id != to_id)
	for cid_k in _continent_prop_groups.keys():
		var show_grp: bool = (cid_k == from_id or cid_k == to_id) if is_blending else (cid_k == bid)
		(_continent_prop_groups[cid_k] as Node3D).visible = show_grp
	if is_blending:
		_update_continent_props(from_id, track, scroll_m, zero_xf, 1, b_k)
		_update_continent_props(to_id, track, scroll_m, zero_xf, 2, b_k)
	else:
		_update_continent_props(bid, track, scroll_m, zero_xf, 0, b_k)
	_last_prop_biome = bid

	# Low drifting valley mist across ruined city valleys
	_valley_mist_mm.visible = not (cam_mode == "follow" and gs.started and gs.player_x >= -0.15)
	if _valley_mist_mat != null:
		_valley_mist_mat.albedo_color = fog_color.lightened(0.28)
		_valley_mist_mat.albedo_color.a = 0.22
	var vm_mm: MultiMesh = _valley_mist_mm.multimesh
	for mi in range(_valley_mist_slots.size()):
		var ms: Dictionary = _valley_mist_slots[mi]
		var mwx: float = fposmod(float(ms["base_x"]) - scroll_m - t * float(ms["drift_spd"]) + 800.0, PROP_SPAN_X) - 800.0
		var mu: float = clampf(mwx, RIBBON_U_MIN + 20.0, RIBBON_U_MAX - 20.0)
		track.eval_frame(mu)
		var mtang: Vector3 = track.ev_tan
		var mhlen: float = maxf(0.001, Vector2(mtang.x, mtang.z).length())
		var mrx: float = -mtang.z / mhlen
		var mrz: float = mtang.x / mhlen
		var mside: float = float(ms["side"])
		var mdz: float = float(ms["dist_z"])
		var mgy: float = track.ev_pos.y + _terrain_height_ev(track, mside, mdz) + float(ms["y_off"])
		var mpos := Vector3(track.ev_pos.x + mrx * mside * mdz, mgy, track.ev_pos.z + mrz * mside * mdz)
		vm_mm.set_instance_transform(mi, Transform3D(Basis.from_scale(Vector3.ONE * float(ms["scale"])), mpos))

	# Low-lying wind-driven snow spindrift streaks skimming trackside embankments
	if _ground_drift_mm != null:
		_ground_drift_mm.visible = _valley_mist_mm.visible
		if _ground_drift_mat != null:
			_ground_drift_mat.albedo_color = fog_color.lightened(0.42)
			_ground_drift_mat.albedo_color.a = 0.22
		var gd_mm: MultiMesh = _ground_drift_mm.multimesh
		for gi in range(_ground_drift_slots.size()):
			var gs_d: Dictionary = _ground_drift_slots[gi]
			var gwx: float = fposmod(float(gs_d["base_x"]) - scroll_m - t * float(gs_d["drift_spd"]) + 420.0, 1260.0) - 420.0
			var gu: float = clampf(gwx, RIBBON_U_MIN + 20.0, RIBBON_U_MAX - 20.0)
			track.eval_frame(gu)
			var g_on_v: bool = _on_real_viaduct(track.ev_bridge_w, track.ev_trestle_w, _opening_viaduct_w(track.ev_world_s), track.ev_tunnel_w)
			if track.ev_spiral_w > 0.05 or g_on_v or track.ev_tunnel_w > 0.20:
				gd_mm.set_instance_transform(gi, zero_xf)
				continue
			var gtang: Vector3 = track.ev_tan
			var ghlen: float = maxf(0.001, Vector2(gtang.x, gtang.z).length())
			var grx: float = -gtang.z / ghlen
			var grz: float = gtang.x / ghlen
			var gside: float = float(gs_d["side"])
			var gdz: float = float(gs_d["dist_z"])
			var gth: float = _terrain_height_ev(track, gside, gdz)
			if gth < -12.0:
				gd_mm.set_instance_transform(gi, zero_xf)
				continue
			var gpos := Vector3(track.ev_pos.x + grx * gside * gdz, track.ev_pos.y + gth + float(gs_d["y_off"]), track.ev_pos.z + grz * gside * gdz)
			gd_mm.set_instance_transform(gi, Transform3D(Basis.from_scale(Vector3.ONE * float(gs_d["scale"])), gpos))

	# Monumental frozen continent landmarks grounded with sculpted snowdrift/rock plinth collars
	# Asia splits Japan (Mount Fuji: 0.00..0.44) and Malaysia (Kuala Lumpur skyline: 0.56..1.00) with a buffer zone between them.
	var lp: float = float(blend["local_progress"])
	var lm_u: float = clampf(1150.0 - lp * 1600.0, -450.0, 1180.0)
	var show_asia_jp: bool = (bid == "asia" and lp < 0.44)
	var show_asia_my: bool = (bid == "asia" and lp >= 0.56)
	for cid in GameData.CONTINENT_ORDER:
		var lm: Node3D = _landmarks[cid]
		var is_cur: bool = show_asia_jp if cid == "asia" else (cid == bid)
		lm.visible = is_cur
		if is_cur:
			var u_cur: float = clampf(1150.0 - (lp / 0.44) * 1600.0, -450.0, 1180.0) if cid == "asia" else lm_u
			track.eval_frame(u_cur)
			var base_pos_lm: Vector3 = track.ev_pos
			var base_yaw_lm: float = track.ev_yaw
			var tang: Vector3 = track.ev_tan
			var hlen: float = maxf(0.001, Vector2(tang.x, tang.z).length())
			var rx: float = -tang.z / hlen
			var rz: float = tang.x / hlen
			var dist: float = maxf(absf(float(GameData.CONTINENTS[cid]["landmark_z"])) + 60.0, 145.0)
			var gy: float = _sample_landmark_plinth_y(track, u_cur, dist, 42.0)
			lm.position = Vector3(base_pos_lm.x - rx * dist, gy, base_pos_lm.z - rz * dist)
			lm.rotation = Vector3(0.0, -base_yaw_lm, 0.0)
	if _asia_malaysia_landmark != null:
		_asia_malaysia_landmark.visible = show_asia_my
		if show_asia_my:
			var my_prog: float = (lp - 0.56) / 0.44
			var my_u: float = clampf(1150.0 - my_prog * 1600.0, -450.0, 1180.0)
			track.eval_frame(my_u)
			var m_pos_lm: Vector3 = track.ev_pos
			var m_yaw_lm: float = track.ev_yaw
			var mtang: Vector3 = track.ev_tan
			var mhlen: float = maxf(0.001, Vector2(mtang.x, mtang.z).length())
			var mrx: float = -mtang.z / mhlen
			var mrz: float = mtang.x / mhlen
			var mdist: float = 195.0
			var mgy: float = _sample_landmark_plinth_y(track, my_u, mdist, 110.0)
			_asia_malaysia_landmark.position = Vector3(m_pos_lm.x - mrx * mdist, mgy, m_pos_lm.z - mrz * mdist)
			_asia_malaysia_landmark.rotation = Vector3(0.0, -m_yaw_lm, 0.0)

	_update_wide_cities(track, bid, lp, fog_color, fog_density)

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
