class_name GameData
extends RefCounted

# Shared metric constants matching the redesigned Snowpiercer GLB carriages
const CAR_COUNT: int = 10
const CAR_LEN: float = 18.0
const TRAIN_TOTAL_LEN: float = CAR_LEN * CAR_COUNT # 180.0m
const CAR_HALF_W: float = 3.55
const LOWER_Y: float = 0.45
const UPPER_Y: float = 4.05
const ROOF_Y: float = 7.65
const DECK_HEIGHT: float = UPPER_Y - LOWER_Y
const WALK_HALF_Z: float = 2.60
const DOOR_HALF_Z: float = 1.15
const LADDER_Z: float = -2.65

const GOAL_KM: float = 880.0
const STOP_AUTO_RESUME: float = 300.0
const STOP_HEALTH_DRAIN_PER_SEC: float = 10.0 / 60.0

const SANDBOX_KEY: String = "meridian-sandbox"
const CATASTROPHE_KEY: String = "meridian-catastrophe"
const VOL_KEY: String = "meridian.volume"
const MUTE_KEY: String = "meridian.muted"
const SANDBOX_RES_FLOOR: float = 90.0
const SANDBOX_COND_FLOOR: float = 92.0
const SANDBOX_POP_FLOOR: float = 7800.0
const SANDBOX_FACTION_FLOOR: float = 45.0

const CARRIAGE_ORDER: Array[String] = [
	"rear", "security", "residential", "engineering", "industrial",
	"water", "agri", "medical", "exec", "loco",
]

const CONTINENT_ORDER: Array[String] = [
	"europe", "asia", "africa", "north_america",
	"south_america", "oceania", "antarctica",
]

const RES_KEYS: Array[String] = [
	"food", "water", "heat", "medicine", "parts", "morale", "order",
]

const RES_LABELS: Dictionary = {
	"food": "food stores",
	"water": "water reserves",
	"heat": "heating pressure",
	"medicine": "medical stocks",
	"parts": "spare parts",
	"morale": "passenger morale",
	"order": "corridor order",
}

const THROTTLES: Array = [
	{"v": 0.0, "label": "STOP", "name": "Stop the train"},
	{"v": 0.45, "label": "SLOW", "name": "Slow"},
	{"v": 1.0, "label": "1×", "name": "Normal cruise"},
	{"v": 1.65, "label": "FAST", "name": "Fast"},
]

const FACTIONS: Array = [
	{"key": "directorate", "name": "The Directorate", "leader": "Director Helena Voss", "note": "Hierarchy kept us alive. Order first, always.", "color": "#c9a86a"},
	{"key": "guild", "name": "Engineers' Guild", "leader": "Chief Mara Kade", "note": "They know exactly how fragile this train is.", "color": "#e09a2e"},
	{"key": "commons", "name": "The Commons", "leader": "Nia Okafor", "note": "Equal food, heat and medicine — or no labour.", "color": "#7fb069"},
	{"key": "rear", "name": "The Rearborn", "leader": "Juno Park", "note": "Born in the rear. Many have never seen the front.", "color": "#d95f43"},
	{"key": "independents", "name": "Independents", "leader": "Roxy Vale", "note": "Traders and smugglers. Everything has a price.", "color": "#a8c8d8"},
]

const POLICIES: Array = [
	{
		"key": "ration", "name": "Rationing",
		"options": [
			{"id": "equal", "label": "Equal portions", "desc": "One queue, one bowl. Commons & Rear approve; Directorate seethes. Food drains faster."},
			{"id": "standard", "label": "By classification", "desc": "The old way. Stable, and quietly hated at the rear."},
			{"id": "austerity", "label": "Austerity", "desc": "Smaller bowls for all. Food lasts; tempers don't."},
		],
	},
	{
		"key": "movement", "name": "Movement",
		"options": [
			{"id": "open", "label": "Open corridors", "desc": "Anyone may walk the train. Morale up, order down."},
			{"id": "passes", "label": "Pass system", "desc": "Checkpoints between classes. The compromise nobody loves."},
			{"id": "curfew", "label": "Curfew & seals", "desc": "Couplings guarded at night. Order up, resentment up."},
		],
	},
	{
		"key": "labour", "name": "Labour",
		"options": [
			{"id": "rest", "label": "Rest day & shorter shifts", "desc": "Happier crews, slower production."},
			{"id": "standard", "label": "Standard shifts", "desc": "The rota as it has always been."},
			{"id": "conscription", "label": "Labour conscription", "desc": "Everyone works. Production surges; the Commons remembers."},
		],
	},
]

const NPC_DEFS: Array = [
	{"id": "ilya", "name": "Ilya Sorin", "role": "Navigator", "car": "loco", "floor": 1, "fx": 0.30, "faction": "guild", "coat": "#4a5a6a", "leader": false,
	 "voice": "The loop is 4,100 kilometres of track and habit. I chart both.",
	 "lore": "Ilya keeps two charts: the official loop, and one he draws from memory of his grandfather's stories — with a spur line that officially does not exist.",
	 "tech_log_id": "meridian_chase",
	 "tech_btn": "Ask why we loop all 7 continents",
	 "tech_reply": "Park a hull in a katabatic gale and wind-packed snow turns to concrete ice inside an hour — it buries the roof hatches and chokes the oxygen intakes. By looping all seven continents without stopping, we outrun storm cells and chase the warmest solar meridian around the globe.",
	 "help_label": "Fund new charting instruments", "help_cost": {"parts": 5}, "help_gain": {"order": 3}, "help_text": "Ilya recalibrates the dead-reckoning rig. The train knows where it is again."},
	{"id": "priya", "name": "Priya Nair", "role": "Reactor technician", "car": "loco", "floor": 0, "fx": 0.42, "faction": "guild", "coat": "#8a5a2a", "leader": false,
	 "voice": "She hums at 50 hertz when she's happy. Today she is not happy.",
	 "lore": "Priya talks to the reactor like a grandmother. The Guild pretends not to notice that it works.",
	 "tech_log_id": "ram_condensers",
	 "tech_btn": "Ask about the ram-air condensers",
	 "tech_reply": "A reactor can't make power from heat alone — it needs a cold sink. Exposed fans freeze solid with spindrift at -100°C, so we run flush ram-air cryo-radiators down the nose hull: 80 to 120 km/h forces clean razor air across liquid-sodium loops. Stop moving, airflow dies, and the core has to throttle down or SCRAM.",
	 "help_label": "Give her crew a hot meal break", "help_cost": {"food": 4}, "help_gain": {"heat": 4}, "help_text": "Fed technicians, steadier hands. Heat output climbs."},
	{"id": "voss", "name": "Helena Voss", "role": "Director of the Directorate", "car": "exec", "floor": 1, "fx": 0.50, "faction": "directorate", "coat": "#5c4a6a", "leader": true,
	 "voice": "Commander. The train survives on structure. Do not mistake noise for a mandate.",
	 "lore": "Voss served the council for twenty years and keeps their portraits polished. She has never once said how she found the bodies.",
	 "help_label": "Attend the Directorate dinner", "help_cost": {"food": 5}, "help_gain": {"order": 5}, "help_text": "You eat well and listen longer. The Directorate notes both."},
	{"id": "tomas", "name": "Tomas Rey", "role": "Archivist", "car": "exec", "floor": 0, "fx": 0.30, "faction": "directorate", "coat": "#4a4238", "leader": false,
	 "voice": "Every decree since Year One is in my ledgers. Even the ones they burned. Especially those.",
	 "lore": "Tomas has read the original mission charter. He will only say that the last page is missing, and that the tear is old.",
	 "help_label": "Grant him archive access at night", "help_cost": {}, "help_gain": {"morale": 2}, "help_text": "Tomas works through the night. Something in the ledgers has his full attention."},
	{"id": "dara", "name": "Dara Okonkwo", "role": "Captain of Security", "car": "security", "floor": 0, "fx": 0.40, "faction": "directorate", "coat": "#2e3a44", "leader": true,
	 "voice": "I keep the couplings peaceful, Commander. Tell me what peace you want, precisely.",
	 "lore": "Dara was Rearborn. She does not say it, and the Directorate does not ask, and everyone knows.",
	 "help_label": "Approve new corridor lighting", "help_cost": {"parts": 5}, "help_gain": {"order": 4}, "help_text": "Lit corridors, fewer incidents. Dara's patrols walk easier."},
	{"id": "amara", "name": "Dr Amara Chen", "role": "Chief physician", "car": "medical", "floor": 0, "fx": 0.45, "faction": "commons", "coat": "#d8d8d0", "leader": true,
	 "voice": "Classification is not a diagnosis. I treat the sickest first, whatever the queue says.",
	 "lore": "Amara keeps a private ledger of everyone turned away under the old rules. It has 1,140 names. She knows them all.",
	 "help_label": "Release reserve medicine to her", "help_cost": {"medicine": 5}, "help_gain": {"morale": 5}, "help_text": "The wards breathe again. Word travels the whole train by dinner."},
	{"id": "yusuf", "name": "Yusuf Ali", "role": "Ward nurse", "car": "medical", "floor": 1, "fx": 0.65, "faction": "rear", "coat": "#7a9a8a", "leader": false,
	 "voice": "I was born three carriages back. Now I hold the hands of directors. Funny train.",
	 "lore": "Yusuf sings to fever patients in a language his grandmother carried aboard. The ward goes quiet for it.",
	 "help_label": "Cover his shift so he can rest", "help_cost": {}, "help_gain": {"morale": 3}, "help_text": "You change dressings for an hour. The ward will tell this story for years."},
	{"id": "lucia", "name": "Lucia Mendez", "role": "Master grower", "car": "agri", "floor": 0, "fx": 0.50, "faction": "commons", "coat": "#4a6a3a", "leader": false,
	 "voice": "People think food comes from rations. Food comes from here, and from hands.",
	 "lore": "Lucia keeps one tomato plant that is not on any inventory. Its fruit goes to whoever is grieving that week.",
	 "help_label": "Send extra hands for the harvest", "help_cost": {"food": 3}, "help_gain": {"food": 7}, "help_text": "Volunteers flood the racks. Lucia feeds them first, then the train."},
	{"id": "kenji", "name": "Kenji Sato", "role": "Filtration engineer", "car": "water", "floor": 0, "fx": 0.50, "faction": "guild", "coat": "#3a5a6a", "leader": false,
	 "voice": "Water remembers everything we do to it. So do I.",
	 "lore": "Kenji can taste which carriage a sample came from. He has won bets on it for a decade.",
	 "tech_log_id": "snow_ram_water",
	 "tech_btn": "Ask about the snow-ram plows",
	 "tech_reply": "No closed-loop recycler stays lossless over decades — airlock steam, leaks, and hydroponics bleed us dry. Heated ram-intake plows under the nose shave dry snow at speed into melt-tanks wrapped around the secondary coolant loop. Stop on the rails and we melt a dry ice trench in minutes, zero fresh water coming in.",
	 "help_label": "Approve membrane replacements", "help_cost": {"parts": 6}, "help_gain": {"water": 8}, "help_text": "New membranes sigh into place. The taps run clear by morning."},
	{"id": "roxy", "name": "Roxy Vale", "role": "Fixer, Independents", "car": "industrial", "floor": 1, "fx": 0.35, "faction": "independents", "coat": "#7a3a4a", "leader": true,
	 "voice": "Commander. Everything aboard is for sale except the things that matter. Those, I rent.",
	 "lore": "Roxy knows every smuggling route between carriages because she built half of them. The other half, she taxes.",
	 "help_label": "Trade parts for her 'found' medicine", "help_cost": {"parts": 6}, "help_gain": {"medicine": 9}, "help_text": "Crates appear in Medical with no paperwork. Amara asks no questions."},
	{"id": "boris", "name": "Boris Petrov", "role": "Industrial foreman", "car": "industrial", "floor": 0, "fx": 0.65, "faction": "commons", "coat": "#5c4a38", "leader": false,
	 "voice": "We melt the old world down and cast the new one. Mind the sparks.",
	 "lore": "Boris lost two fingers to the press in Year 19 and named the machine after his wife. Both still run.",
	 "tech_log_id": "cryo_seize",
	 "tech_btn": "Ask about the 5-minute stop limit",
	 "tech_reply": "At -100°C, ordinary steel turns brittle and bearing grease hardens into glass. While we roll, wheel-rail friction and inductive eddy-current warmers keep the axles alive. Halt on bare rail steel and moisture flash-freezes the brakes and wheels solid — past five minutes, full nuclear torque shears the axles before they break free.",
	 "help_label": "Shorten the furnace shifts", "help_cost": {"food": 4}, "help_gain": {"parts": 6, "morale": 3}, "help_text": "Rested crews, fewer accidents, better castings. Boris almost smiles."},
	{"id": "mara", "name": "Mara Kade", "role": "Chief Engineer, Guild", "car": "engineering", "floor": 0, "fx": 0.45, "faction": "guild", "coat": "#8a4a22", "leader": true,
	 "voice": "Commander. I'll keep her alive. You keep her worth living on. Deal?",
	 "lore": "Mara apprenticed at nine, rebuilt a bogie at fourteen, and has not slept through a night since. The Guild would follow her off the train. She has never asked.",
	 "tech_log_id": "bogie_actuators",
	 "tech_btn": "Ask about bogie heat actuators",
	 "tech_reply": "High-voltage heating cables across ten violently flexing couplings at -100°C would snap in a storm and kill everyone behind the break. So the Loco only sends mechanical drawbar pull down the steel. Every carriage heats itself with regenerative bogie generators and hydraulic suspension actuators turned by rolling rail vibration — stop the wheels and the Rear freezes first.",
	 "help_label": "Give Engineering first call on parts", "help_cost": {"parts": 5}, "help_gain": {"order": 3}, "help_text": "Mara's crews swarm the worst carriages. The whole train sounds healthier."},
	{"id": "nia", "name": "Nia Okafor", "role": "Commons organiser", "car": "residential", "floor": 0, "fx": 0.40, "faction": "commons", "coat": "#3f6a4a", "leader": true,
	 "voice": "We are not asking for the Executive's chairs. Just their soup, their heat, their doctor.",
	 "lore": "Nia runs the ration kitchen, the night school and, quietly, the most trusted information network aboard.",
	 "help_label": "Eat in the ration kitchen, publicly", "help_cost": {"food": 4}, "help_gain": {"morale": 6}, "help_text": "Same bowl, same bench. The Commons sees it. So does everyone else."},
	{"id": "ana", "name": "Ana Ruiz", "role": "Schoolteacher", "car": "residential", "floor": 1, "fx": 0.60, "faction": "commons", "coat": "#6a5a8a", "leader": false,
	 "voice": "My students draw the sun from descriptions. I correct the colour. I think.",
	 "lore": "Ana's classroom map shows a green world. She refuses to take it down. 'They should know what was stolen,' she says.",
	 "help_label": "Fund paper and pencils for the school", "help_cost": {"parts": 3}, "help_gain": {"morale": 4}, "help_text": "Thirty children draw the train. Every drawing has more windows than the real one."},
	{"id": "sef", "name": "Sef Arslan", "role": "Rear elder", "car": "rear", "floor": 0, "fx": 0.35, "faction": "rear", "coat": "#6a4a3a", "leader": false,
	 "voice": "Sit, Commander. The bench is cold but the tea is real. Mostly.",
	 "lore": "Sef boarded the Meridian as a boy in the last evacuation. He remembers grass. People visit him just to hear about it.",
	 "help_label": "Bring executive tea to the rear", "help_cost": {"food": 3}, "help_gain": {"morale": 5}, "help_text": "Real tea, shared slowly. Sef tells the grass story to a full bench."},
	{"id": "juno", "name": "Juno Park", "role": "Rearborn leader", "car": "rear", "floor": 1, "fx": 0.60, "faction": "rear", "coat": "#a83a28", "leader": true,
	 "voice": "I've lived my whole life within sight of the tail lamp. Show me the front of my own home.",
	 "lore": "Juno organises the rear's work rotas, childcare and — Security believes — something else. She smiles when asked.",
	 "tech_log_id": "bogie_actuators",
	 "tech_btn": "Ask why the Rear freezes first",
	 "tech_reply": "Up front, the Loco and Executive salons sit on direct reactor coolant pipes. Back here we only get heat when the bogie actuators roll and grind against the steel — pull that STOP lever and the front keeps its tea hot while our kids wake up with frost inside the blankets.",
	 "help_label": "Grant rear families corridor passes", "help_cost": {}, "help_gain": {"morale": 4, "order": -2}, "help_text": "Rearborn children see the hydroponics for the first time. Lucia cries, then feeds them."},
]

# Density gradient matching src/App.tsx CAR_CROWD
const CAR_CROWD: Dictionary = {
	"security": [
		{"sprite": "guard_1", "floor": 0, "min_fx": 0.08, "max_fx": 0.36, "speed": 0.22, "phase": 0.4, "coat": "#2c3844", "scale": 1.0},
		{"sprite": "guard_2", "floor": 1, "min_fx": 0.14, "max_fx": 0.54, "speed": 0.19, "phase": 2.1, "coat": "#32404e", "scale": 1.0},
		{"sprite": "guard_1", "floor": 1, "min_fx": 0.58, "max_fx": 0.90, "speed": 0.17, "phase": 4.3, "coat": "#2c3844", "scale": 1.0},
		{"sprite": "prisoner_1", "floor": 0, "min_fx": 0.50, "max_fx": 0.64, "speed": 0.14, "phase": 1.0, "coat": "#504642", "scale": 0.98},
		{"sprite": "prisoner_2", "floor": 0, "min_fx": 0.66, "max_fx": 0.80, "speed": 0.12, "phase": 2.8, "coat": "#484240", "scale": 0.98},
		{"sprite": "prisoner_3", "floor": 0, "min_fx": 0.80, "max_fx": 0.92, "speed": 0.15, "phase": 4.9, "coat": "#544844", "scale": 0.96},
		{"sprite": "prisoner_1", "floor": 1, "min_fx": 0.34, "max_fx": 0.52, "speed": 0.13, "phase": 3.6, "coat": "#4c433f", "scale": 0.97},
	],
	"rear": [
		{"sprite": "tail_1", "floor": 0, "min_fx": 0.06, "max_fx": 0.28, "speed": 0.15, "phase": 0.2, "coat": "#564844", "scale": 0.98},
		{"sprite": "tail_2", "floor": 0, "min_fx": 0.20, "max_fx": 0.46, "speed": 0.18, "phase": 1.7, "coat": "#483f3e", "scale": 0.98},
		{"sprite": "child_1", "floor": 0, "min_fx": 0.36, "max_fx": 0.62, "speed": 0.28, "phase": 2.9, "coat": "#6a5448", "scale": 0.72},
		{"sprite": "tail_3", "floor": 0, "min_fx": 0.54, "max_fx": 0.78, "speed": 0.14, "phase": 4.1, "coat": "#4f4642", "scale": 1.0},
		{"sprite": "tail_2", "floor": 0, "min_fx": 0.72, "max_fx": 0.94, "speed": 0.16, "phase": 5.4, "coat": "#5a4942", "scale": 0.97},
		{"sprite": "tail_1", "floor": 1, "min_fx": 0.08, "max_fx": 0.30, "speed": 0.16, "phase": 0.9, "coat": "#4a4345", "scale": 0.98},
		{"sprite": "child_2", "floor": 1, "min_fx": 0.22, "max_fx": 0.48, "speed": 0.26, "phase": 2.3, "coat": "#624e42", "scale": 0.70},
		{"sprite": "tail_3", "floor": 1, "min_fx": 0.42, "max_fx": 0.66, "speed": 0.15, "phase": 3.5, "coat": "#524440", "scale": 0.99},
		{"sprite": "tail_1", "floor": 1, "min_fx": 0.62, "max_fx": 0.84, "speed": 0.17, "phase": 4.8, "coat": "#4b413e", "scale": 0.98},
		{"sprite": "child_1", "floor": 1, "min_fx": 0.76, "max_fx": 0.94, "speed": 0.24, "phase": 6.0, "coat": "#6e5646", "scale": 0.72},
	],
	"residential": [
		{"sprite": "worker_1", "floor": 0, "min_fx": 0.10, "max_fx": 0.40, "speed": 0.18, "phase": 0.6, "coat": "#4f5a4a", "scale": 1.0},
		{"sprite": "worker_2", "floor": 0, "min_fx": 0.58, "max_fx": 0.90, "speed": 0.16, "phase": 2.7, "coat": "#5e5042", "scale": 0.98},
		{"sprite": "worker_3", "floor": 1, "min_fx": 0.12, "max_fx": 0.46, "speed": 0.17, "phase": 1.8, "coat": "#4b5262", "scale": 0.99},
		{"sprite": "worker_1", "floor": 1, "min_fx": 0.64, "max_fx": 0.92, "speed": 0.15, "phase": 4.4, "coat": "#5a5448", "scale": 1.0},
	],
	"engineering": [
		{"sprite": "engineer_1", "floor": 1, "min_fx": 0.24, "max_fx": 0.76, "speed": 0.16, "phase": 1.4, "coat": "#7c4a26", "scale": 1.0},
	],
	"industrial": [
		{"sprite": "engineer_1", "floor": 0, "min_fx": 0.12, "max_fx": 0.46, "speed": 0.17, "phase": 0.9, "coat": "#744b2c", "scale": 1.0},
		{"sprite": "technician_1", "floor": 1, "min_fx": 0.52, "max_fx": 0.88, "speed": 0.18, "phase": 3.1, "coat": "#565a5e", "scale": 0.98},
	],
	"water": [
		{"sprite": "water_tech_1", "floor": 1, "min_fx": 0.22, "max_fx": 0.78, "speed": 0.16, "phase": 2.2, "coat": "#3c5e6e", "scale": 1.0},
	],
	"agri": [
		{"sprite": "grower_1", "floor": 0, "min_fx": 0.12, "max_fx": 0.46, "speed": 0.15, "phase": 1.1, "coat": "#46683e", "scale": 0.98},
		{"sprite": "grower_2", "floor": 1, "min_fx": 0.36, "max_fx": 0.84, "speed": 0.16, "phase": 3.7, "coat": "#527248", "scale": 0.98},
	],
	"medical": [
		{"sprite": "patient_1", "floor": 0, "min_fx": 0.10, "max_fx": 0.34, "speed": 0.11, "phase": 0.5, "coat": "#8ea29c", "scale": 0.96},
		{"sprite": "patient_2", "floor": 1, "min_fx": 0.16, "max_fx": 0.48, "speed": 0.10, "phase": 2.5, "coat": "#98aca6", "scale": 0.96},
		{"sprite": "patient_3", "floor": 0, "min_fx": 0.64, "max_fx": 0.90, "speed": 0.12, "phase": 4.2, "coat": "#869a94", "scale": 0.96},
	],
	"exec": [
		{"sprite": "steward_1", "floor": 0, "min_fx": 0.58, "max_fx": 0.88, "speed": 0.14, "phase": 1.9, "coat": "#3c363e", "scale": 1.0},
	],
	"loco": [],
}

const ROLE_CATALOG: Array = [
	{"id": "reactor_tech", "title": "Reactor technician", "car": "loco", "floor": 0, "effect": "LOCO +8% heat & speed"},
	{"id": "navigator", "title": "Navigator", "car": "loco", "floor": 1, "effect": "LOCO +8% navigation & speed"},
	{"id": "exec_steward", "title": "Executive steward", "car": "exec", "floor": 1, "effect": "EXEC +8% order & morale"},
	{"id": "archivist", "title": "Archivist", "car": "exec", "floor": 0, "effect": "EXEC +8% administration"},
	{"id": "physician", "title": "Infirmary medic", "car": "medical", "floor": 0, "effect": "MED +8% medicine output"},
	{"id": "ward_nurse", "title": "Ward nurse", "car": "medical", "floor": 1, "effect": "MED +8% ward care"},
	{"id": "grower", "title": "Hydroponics grower", "car": "agri", "floor": 0, "effect": "AGRI +8% food output"},
	{"id": "water_tech", "title": "Filtration engineer", "car": "water", "floor": 0, "effect": "WATER +8% water output"},
	{"id": "machinist", "title": "Industrial machinist", "car": "industrial", "floor": 0, "effect": "IND +8% parts output"},
	{"id": "engineer", "title": "Maintenance engineer", "car": "engineering", "floor": 0, "effect": "ENG +8% heat & slower wear"},
	{"id": "commons_coord", "title": "Commons organiser", "car": "residential", "floor": 0, "effect": "HOMES +8% morale"},
	{"id": "rear_liaison", "title": "Rear liaison", "car": "rear", "floor": 0, "effect": "REAR +8% rear stability"},
	{"id": "security_off", "title": "Security officer", "car": "security", "floor": 0, "effect": "SEC +8% order"},
]

const WEATHER_META: Dictionary = {
	"clear": {
		"label": "Clear skies", "temp_shift": [2, 8], "wind_range": [12, 34],
		"heat_drain": -0.02, "speed_mult": 1.06, "wear_mult": 0.94, "morale_delta": 0.022,
		"forecasts": [
			"Sharp visibility across the line — passengers crowd the windows.",
			"Pale sunlight fractures across the frost; rails hum clean.",
			"Still air and high horizons. The Meridian runs smooth.",
		],
	},
	"snow": {
		"label": "Snowfall", "temp_shift": [-4, 2], "wind_range": [28, 62],
		"heat_drain": 0.02, "speed_mult": 0.95, "wear_mult": 1.0, "morale_delta": 0.0,
		"forecasts": [
			"Steady flakes drift sideways past the observation panes.",
			"Snow pillows along the couplings as the plow throws bright plumes.",
			"Soft winter squalls sweep across the embankment.",
		],
	},
	"whiteout": {
		"label": "Whiteout", "temp_shift": [-12, -5], "wind_range": [88, 138],
		"heat_drain": 0.08, "speed_mult": 0.58, "wear_mult": 1.18, "morale_delta": -0.025,
		"forecasts": [
			"Visibility collapses to zero beyond the prow searchlights.",
			"Blizzard gusts slam the hull; bogies shudder against hard drifts.",
			"The world vanishes into roaring white.",
		],
	},
	"coldsnap": {
		"label": "Cold snap", "temp_shift": [-18, -9], "wind_range": [35, 76],
		"heat_drain": 0.16, "speed_mult": 0.84, "wear_mult": 1.14, "morale_delta": -0.02,
		"forecasts": [
			"Frost creeps inward from every seal as temperatures plummet.",
			"Metal groans and ticks along the spine. Heat is bleeding out fast.",
			"Brittle polar air cracks the ice along the track bed.",
		],
	},
	"duststorm": {
		"label": "Frozen duststorm", "temp_shift": [-3, 6], "wind_range": [74, 128],
		"heat_drain": 0.04, "speed_mult": 0.72, "wear_mult": 1.28, "morale_delta": -0.018,
		"forecasts": [
			"Amber grit and ice crystals scour the armored windows.",
			"Intake filters choke with frosted ochre dust — wear spikes.",
			"Screaming desert gusts paint the horizon bruised gold.",
		],
	},
	"icestorm": {
		"label": "Icestorm", "temp_shift": [-11, -4], "wind_range": [70, 122],
		"heat_drain": 0.11, "speed_mult": 0.68, "wear_mult": 1.32, "morale_delta": -0.022,
		"forecasts": [
			"Freezing sleet hammers the vaulted roof like buckshot.",
			"Glaze ice locks down the catwalks and stiffens the couplings.",
			"Jagged ice needles lash across the track bed.",
		],
	},
	"aurora_storm": {
		"label": "Aurora storm", "temp_shift": [-14, -6], "wind_range": [44, 86],
		"heat_drain": 0.09, "speed_mult": 0.90, "wear_mult": 1.06, "morale_delta": 0.032,
		"forecasts": [
			"Emerald geomagnetic curtains roar overhead, sparking the aerials.",
			"Static dances along the handrails while the sky burns neon teal.",
			"Radios crackle with singing polar interference — awe grips the train.",
		],
	},
}

const TURBULENCE_CAUSES: Array = [
	{"id": "avalanche", "label": "Avalanche", "mild_line": "A loose snow slide hammers the outer armor plates.", "severe_line": "Avalanche! A wall of snow and ice slams the hull — emergency stop engaged.", "base_weight": 1.35},
	{"id": "broken_track", "label": "Broken track", "mild_line": "The bogies jolt sharply over a frost-heaved rail joint.", "severe_line": "Broken track ahead! Buckled steel jars every carriage — emergency brakes dumped.", "base_weight": 1.30},
	{"id": "seismic", "label": "Seismic shift", "mild_line": "A permafrost tremor ripples up through the embankment.", "severe_line": "Seismic shift! Tectonic cracks jar the viaduct — full emergency halt.", "base_weight": 1.00},
	{"id": "storm_gust", "label": "Extreme storm gust", "mild_line": "Katabatic crosswinds shove the carriages laterally.", "severe_line": "Extreme storm gust! Violent wind shear rocks the train — halting to hold the rails.", "base_weight": 1.25},
	{"id": "icefall", "label": "Glacier icefall", "mild_line": "Shattered ice chunks glance off the upper window sills.", "severe_line": "Glacier icefall! Heavy ice boulders crash beside the hull — emergency stop.", "base_weight": 0.90},
	{"id": "debris_strike", "label": "Frozen debris strike", "mild_line": "Wind-borne wreckage scrapes loud across the lower skirts.", "severe_line": "Frozen debris strike! Torn steel slams the plow — braking to a complete stop.", "base_weight": 0.80},
	{"id": "rail_snap", "label": "Thermal rail snap", "mild_line": "Sub-zero steel cracks sharp under the axles.", "severe_line": "Thermal rail snap! Brittle rail split sparks under the bogies — halting immediately.", "base_weight": 0.85},
	{"id": "bridge_resonance", "label": "Viaduct harmonic sway", "mild_line": "Crosswinds set the steel girders humming underfoot.", "severe_line": "Viaduct harmonic sway! Dangerous oscillation across the span — stopping to damp sway.", "base_weight": 0.75},
]

const LOCO_INTERACTABLES: Array = [
	{"id": "reactor_overdrive", "label": "Overdrive Reactor", "floor": 0, "local_x": 9.0, "local_z": 1.55, "stand_x": 9.0, "stand_z": 1.05, "prompt_y": LOWER_Y + 1.8},
	{"id": "coolant_valve", "label": "Flush Cryo-Coolant", "floor": 0, "local_x": 12.2, "local_z": -1.55, "stand_x": 12.2, "stand_z": -1.05, "prompt_y": LOWER_Y + 1.8},
	{"id": "breaker_panel", "label": "Grid Master Breakers", "floor": 0, "local_x": 5.4, "local_z": 1.65, "stand_x": 5.4, "stand_z": 1.15, "prompt_y": LOWER_Y + 1.9},
	{"id": "diagnostic_bench", "label": "50 Hz Core Diagnostics", "floor": 0, "local_x": 6.6, "local_z": -1.65, "stand_x": 6.6, "stand_z": -1.15, "prompt_y": LOWER_Y + 1.75},
	{"id": "work_bench", "label": "Emergency Repair Bench", "floor": 0, "local_x": 2.6, "local_z": 1.65, "stand_x": 2.6, "stand_z": 1.15, "prompt_y": LOWER_Y + 1.75},
	{"id": "throttle_quadrant", "label": "Master Throttle Lever", "floor": 1, "local_x": 14.4, "local_z": -0.95, "stand_x": 13.7, "stand_z": -0.8, "prompt_y": UPPER_Y + 1.75},
	{"id": "foghorn_pull", "label": "Blast Foghorn", "floor": 1, "local_x": 14.4, "local_z": 0.95, "stand_x": 13.7, "stand_z": 0.8, "prompt_y": UPPER_Y + 2.0},
	{"id": "headlight_switch", "label": "Prow Searchlight Mode", "floor": 1, "local_x": 13.8, "local_z": 1.65, "stand_x": 13.3, "stand_z": 1.15, "prompt_y": UPPER_Y + 1.75},
	{"id": "tannoy_mic", "label": "Train-Wide PA Broadcast", "floor": 1, "local_x": 11.4, "local_z": 1.65, "stand_x": 11.4, "stand_z": 1.15, "prompt_y": UPPER_Y + 1.75},
	{"id": "nav_map", "label": "4,100 km Loop Chart", "floor": 1, "local_x": 8.8, "local_z": -1.65, "stand_x": 8.8, "stand_z": -1.15, "prompt_y": UPPER_Y + 1.65},
]

const CONTINENTS: Dictionary = {
	"europe": {
		"id": "europe", "name": "Europe", "region": "Paris Basin · Alpine Corridor", "icon": "EU",
		"landmark_name": "Eiffel Tower", "landmark_tagline": "The frosted iron lattice rises above the frozen Seine",
		"landmark_asset_id": "landmark_europe", "landmark_scale": 56.0, "landmark_z": -52.0,
		"has_viaduct_bridge": false, "aurora_base": 0.12, "stars_visible": true,
		"sky_top": Color8(13, 23, 34), "sky_mid": Color8(44, 62, 80), "sky_horizon": Color8(108, 128, 148), "haze": Color8(72, 92, 112),
		"ground": [Color8(148, 168, 188), Color8(96, 116, 136), Color8(42, 54, 68)],
		"base_temp_c": [-44, -26],
		"weather_weights": {"snow": 0.34, "coldsnap": 0.24, "clear": 0.18, "whiteout": 0.14, "icestorm": 0.10},
		"event_seeds": [
			{"id": "eu_eiffel_beacon", "kicker": "PARIS BASIN · CHAMP DE MARS", "title": "The Iron Spire Beacon",
			 "body": "An amber aviation lamp still pulses atop the frost-locked Eiffel Tower, driven by a wind-turned dynamo humming in the upper lattice. Its rhythm repeats an old maintenance salvage code.",
			 "choices": [
				{"label": "Send a Guild climb team to the cupola", "detail": "Strip copper coils and brass relay gear from the summit lantern room.", "res": {"parts": 14, "heat": -6, "morale": 4}, "faction": {"guild": 8, "directorate": -2}},
				{"label": "Answer the signal with deck lamps", "detail": "Sound the horn beneath the arches and let the whole train witness the tower alive.", "res": {"morale": 12, "order": 4, "heat": -4}, "faction": {"commons": 7, "independents": 5}},
				{"label": "Clear the ice-shedding corridor at speed", "detail": "Refuse to linger under sixty-ton sheets of hanging frost.", "res": {"order": 7, "parts": -3, "morale": -4}, "faction": {"directorate": 7, "guild": -4}},
			]},
			{"id": "eu_seine_cisterns", "kicker": "FROZEN SEINE · SUB-LEVELS", "title": "The Limestone Cisterns",
			 "body": "Below the cracked arches of the Seine embankment, steam vents curl up from flooded nineteenth-century stone vaults. Thermometers show liquid water and sealed apothecary crates.",
			 "choices": [
				{"label": "Pump the cisterns and salvage crates", "detail": "Top up boiler feedwater and recover intact glass ampoules.", "res": {"water": 16, "medicine": 10, "parts": -5}, "faction": {"guild": 4, "commons": 5}},
				{"label": "Issue clean meltwater to the Rear", "detail": "Quiet simmering unrest with unrationed hot broth cups.", "res": {"water": 8, "morale": 10, "order": 3}, "faction": {"rear": 10, "directorate": -5}},
				{"label": "Seal and inventory for the Directorate", "detail": "Guard the haul under lock and key for the crossing ahead.", "res": {"medicine": 12, "water": 6, "morale": -6, "order": 6}, "faction": {"directorate": 9, "rear": -6}},
			]},
			{"id": "eu_alpine_viaduct", "kicker": "ALPINE CORRIDOR · LYON APPROACH", "title": "Rime on the Viaduct",
			 "body": "Freezing katabatic winds spill off the Alps, glazing the stone viaduct parapets and coating our outer brake shoes in blue-white rime.",
			 "choices": [
				{"label": "Divert furnace steam to de-ice the bogies", "detail": "Spare the steelwork at a heavy cost to cabin warmth.", "res": {"heat": -10, "parts": 8, "order": 4}, "faction": {"guild": 6, "commons": -4}},
				{"label": "Chip the rime by hand with volunteer crews", "detail": "Hold cabin heat steady while crews rotate out on tethered shifts.", "res": {"heat": 4, "medicine": -6, "morale": -5, "parts": 4}, "faction": {"independents": 6, "rear": 4}},
				{"label": "Crawl across on sand and grit", "detail": "Keep margins razor tight until the gorge widens.", "res": {"parts": -6, "order": 5, "morale": -3}, "faction": {"directorate": 5, "guild": -3}},
			]},
			{"id": "eu_haussmann_conservatory", "kicker": "LEFT BANK · RUINED QUARTER", "title": "The Mansard Conservatory",
			 "body": "Wedged between collapsed Haussmann facades, a bowed iron-and-glass wintergarden shields dry cedar beams, dormant heirloom seed tins, and bundled caretakers' letters.",
			 "choices": [
				{"label": "Harvest seed tins and dry timber", "detail": "Feed the ag-cars and stock the firebox with seasoned wood.", "res": {"food": 14, "heat": 8, "parts": -4}, "faction": {"commons": 8, "guild": 3}},
				{"label": "Recover apothecary roots and tinctures", "detail": "Preserve fragile remedies from frost-shattered planter beds.", "res": {"medicine": 13, "food": 4, "heat": -4}, "faction": {"independents": 7, "rear": 3}},
				{"label": "Gather the caretakers' letters", "detail": "Read old Parisian dispatches aloud in the lounge cars tonight.", "res": {"morale": 14, "food": -2, "order": 2}, "faction": {"rear": 7, "commons": 5, "directorate": -3}},
			]},
		],
	},
	"asia": {
		"id": "asia", "name": "Asia", "region": "Honshu Pass · Mount Fuji Rim", "icon": "AS",
		"landmark_name": "Mount Fuji & Torii Pagoda", "landmark_tagline": "The sacred snow cone watches over a frozen vermilion shrine",
		"landmark_asset_id": "landmark_asia", "landmark_scale": 58.0, "landmark_z": -56.0,
		"has_viaduct_bridge": false, "aurora_base": 0.08, "stars_visible": true,
		"sky_top": Color8(12, 22, 34), "sky_mid": Color8(42, 58, 78), "sky_horizon": Color8(104, 124, 144), "haze": Color8(68, 86, 108),
		"ground": [Color8(144, 164, 184), Color8(88, 108, 128), Color8(38, 50, 64)],
		"base_temp_c": [-46, -24],
		"weather_weights": {"snow": 0.32, "clear": 0.24, "coldsnap": 0.18, "icestorm": 0.14, "whiteout": 0.12},
		"event_seeds": [
			{"id": "asia_fuji_fumarole", "kicker": "Subashiri Ridge · Geothermal Vent", "title": "Sulfur Steam Beneath the Snow Cone",
			 "body": "Thermal vents punch through thirty-foot snowdrifts on Fuji's basalt apron. Guild scouts spot crystalline melt pools beneath yellow frost crusts.",
			 "choices": [
				{"label": "Syphon the meltwater & vent heat", "detail": "Run insulated hoses into the cistern cars despite sulfur corrosion.", "res": {"water": 16, "heat": 14, "parts": -6, "medicine": -4}, "faction": {"guild": 6, "commons": 4}},
				{"label": "Harvest volcanic sulfur for repairs", "detail": "Collect mineral crusts to patch seals and fuel emergency flares.", "res": {"parts": 12, "heat": 4, "morale": -4}, "faction": {"directorate": 4, "guild": 5, "rear": -3}},
				{"label": "Hold course & protect the intakes", "detail": "Seal the louvers and keep the boiler clean through the ridge.", "res": {"order": 6, "heat": -5, "morale": 2}, "faction": {"directorate": 5, "independents": 2}},
			]},
			{"id": "asia_torii_offerings", "kicker": "Frozen Precinct · Vermilion Gate", "title": "Casks Beneath the Great Torii",
			 "body": "Half-buried beneath the snow-capped lintels of a cliffside shrine lie lacquered cedar chests left by pre-freeze caretakers for travelers who pass this way.",
			 "choices": [
				{"label": "Distribute the rice & miso stores fairly", "detail": "Crack the frozen clay jars across every carriage.", "res": {"food": 18, "morale": 10, "order": 4}, "faction": {"commons": 8, "rear": 7, "directorate": -2}},
				{"label": "Preserve the cedar relics & shrine plaques", "detail": "Take only sealed rations and hang fresh votive slats.", "res": {"food": 8, "morale": 14, "order": 6}, "faction": {"independents": 9, "commons": 4}},
				{"label": "Requisition chest timber & lacquerware", "detail": "Strip the chests for carriage bracing and stove kindling.", "res": {"parts": 10, "heat": 10, "morale": -8}, "faction": {"guild": 6, "directorate": 4, "independents": -7}},
			]},
			{"id": "asia_pagoda_lanterns", "kicker": "Five-Tier Spire · Amber Beacon", "title": "The Unextinguished Pagoda",
			 "body": "Warm amber shoji windows still glow inside a five-tier wooden pagoda. A hand-built micro-hydro dynamo keeps its bronze spire singing through the gale.",
			 "choices": [
				{"label": "Invite the caretakers aboard", "detail": "Offer bunk space in exchange for herbal remedies.", "res": {"medicine": 14, "morale": 8, "food": -8, "water": -4}, "pop": 6, "faction": {"commons": 6, "rear": 5, "directorate": -4}},
				{"label": "Trade parts for the dynamo's copper coils", "detail": "Bolster the engine's electrical buses.", "res": {"parts": 16, "heat": 8, "morale": -4}, "faction": {"guild": 9, "independents": -3}, "cond_all": 4},
				{"label": "Leave lantern oil & march under its light", "detail": "Use the spire as a bearing marker without slowing.", "res": {"morale": 10, "order": 6, "heat": -3}, "faction": {"independents": 7, "directorate": 4}},
			]},
			{"id": "asia_honshu_whiteout", "kicker": "Honshu Pass · Ash Squall", "title": "Volcanic Tephra on the Icebound Rails",
			 "body": "Katabatic winds off Fuji scour dark basalt ash into a horizontal blizzard, coating switches and freezing hard against undercarriage pistons.",
			 "choices": [
				{"label": "Send rear-car crews out with ice picks", "detail": "Clear switchblades manually and reward volunteers.", "res": {"order": 6, "food": -6, "morale": -4}, "cond_all": 6, "faction": {"rear": -6, "directorate": 6, "guild": 3}},
				{"label": "Bleed boiler steam to melt the grit", "detail": "Burn thermal pressure to scour the rails from the prow.", "res": {"heat": -14, "water": -6, "parts": 4}, "cond_all": 4, "faction": {"guild": 5, "commons": 4, "rear": 4}},
				{"label": "Creep blind behind the snow-plow horn", "detail": "Conserve steam and wait out the worst of the gust.", "res": {"heat": -6, "morale": -5, "parts": -6, "order": 3}, "faction": {"independents": 4, "commons": -2}},
			]},
		],
	},
	"africa": {
		"id": "africa", "name": "Africa", "region": "Giza Plateau · Frozen Sahara", "icon": "AF",
		"landmark_name": "Great Pyramids & Sphinx", "landmark_tagline": "Ancient limestone enduring under drifting frost and dust",
		"landmark_asset_id": "landmark_africa", "landmark_scale": 52.0, "landmark_z": -56.0,
		"has_viaduct_bridge": false, "aurora_base": 0.0, "stars_visible": true,
		"sky_top": Color8(16, 26, 36), "sky_mid": Color8(54, 68, 82), "sky_horizon": Color8(124, 136, 146), "haze": Color8(88, 100, 112),
		"ground": [Color8(134, 144, 152), Color8(96, 106, 116), Color8(52, 60, 70)],
		"base_temp_c": [-28, -12],
		"weather_weights": {"duststorm": 0.36, "clear": 0.34, "coldsnap": 0.16, "snow": 0.10, "whiteout": 0.04},
		"event_seeds": [
			{"id": "af_giza_sarcophagus", "kicker": "GIZA PLATEAU · SUB-TEMPLE VAULT", "title": "The Sealed Khufu Gallery",
			 "body": "Radar reveals an airtight granite vault beneath the causeway stacked with seed tins, brass survey optics, and coiled copper cable.",
			 "choices": [
				{"label": "Send Guild sappers for the copper & optics", "detail": "+12 parts · +4 medicine · -6 heat · Guild +8", "res": {"parts": 12, "medicine": 4, "heat": -6}, "faction": {"guild": 8, "commons": -2}},
				{"label": "Open the seed vault for the Commons", "detail": "+14 food · +6 morale · -4 parts · Commons +9", "res": {"food": 14, "morale": 6, "parts": -4}, "faction": {"commons": 9, "directorate": -2}},
				{"label": "Seal the gallery and log its coordinates", "detail": "+5 order · +3 heat · Directorate +5", "res": {"order": 5, "heat": 3}, "faction": {"directorate": 5, "rear": -3}},
			]},
			{"id": "af_khamsin_squall", "kicker": "FROZEN SAHARA · HABOOB ALERT", "title": "The White Khamsin",
			 "body": "A wall of pulverized quartz sand and needle-sharp ice crystals roars across the dunes, threatening to pack the radiator louvers solid.",
			 "choices": [
				{"label": "Blast steam purge vents through the intakes", "detail": "+6 order · +3 morale · -9 heat · -5 water", "res": {"order": 6, "morale": 3, "heat": -9, "water": -5}, "faction": {"guild": 4, "rear": 2}},
				{"label": "Crawl slow in the lee of the escarpment", "detail": "-5 food · -4 morale · +6 parts · Independents +6", "res": {"food": -5, "morale": -4, "parts": 6}, "faction": {"independents": 6, "directorate": -3}},
				{"label": "Trap frost-dust in condensate baffles", "detail": "+11 water · -6 parts · -3 medicine", "res": {"water": 11, "parts": -6, "medicine": -3}, "faction": {"commons": 4, "guild": -3}},
			]},
			{"id": "af_sphinx_beacon", "kicker": "GREAT SPHINX · SOLAR RELAY", "title": "Amber Light Between the Paws",
			 "body": "Pre-Freeze heliostat beacons beneath the Sphinx's forepaws wake in sequence, flashing a clear-text meridian relay cipher into the haze.",
			 "choices": [
				{"label": "Salvage the mirror array", "detail": "+10 parts · +6 heat · -5 morale", "res": {"parts": 10, "heat": 6, "morale": -5}, "faction": {"guild": 6, "rear": -2}},
				{"label": "Echo the beacon down the rail", "detail": "+10 morale · +3 order", "res": {"morale": 10, "order": 3}, "faction": {"independents": 7, "commons": 5}},
				{"label": "Jam the frequency & enforce blackout", "detail": "+8 order · -6 morale", "res": {"order": 8, "morale": -6}, "faction": {"directorate": 7, "independents": -5}},
			]},
			{"id": "af_oasis_qanat", "kicker": "WESTERN DEPRESSION · AQUIFER", "title": "Salt-Crusted Qanat Shaft",
			 "body": "Tilted granite obelisks mark a sunken stone cistern where deep geothermal brine resists the global freeze.",
			 "choices": [
				{"label": "Thaw and filter potable water", "detail": "+16 water · -7 heat · -4 parts", "res": {"water": 16, "heat": -7, "parts": -4}, "faction": {"commons": 6, "rear": 4}},
				{"label": "Distill brine minerals for the medbay", "detail": "+11 medicine · +4 water · -5 order", "res": {"medicine": 11, "water": 4, "order": -5}, "faction": {"rear": 7, "directorate": -3}},
				{"label": "Bypass shaft & double hot-tea rations", "detail": "+7 morale · -5 water · -3 food", "res": {"morale": 7, "water": -5, "food": -3}, "faction": {"guild": 3, "commons": 3}},
			]},
		],
	},
	"north_america": {
		"id": "north_america", "name": "North America", "region": "Hudson Strait · Liberty Viaduct", "icon": "NA",
		"landmark_name": "Statue of Liberty", "landmark_tagline": "Her amber torch still burns across the frozen harbor span",
		"landmark_asset_id": "landmark_north_america", "landmark_scale": 54.0, "landmark_z": -52.0,
		"has_viaduct_bridge": true, "aurora_base": 0.22, "stars_visible": true,
		"sky_top": Color8(11, 21, 32), "sky_mid": Color8(40, 58, 76), "sky_horizon": Color8(102, 122, 142), "haze": Color8(62, 82, 102),
		"ground": [Color8(138, 158, 178), Color8(84, 104, 124), Color8(34, 46, 60)],
		"base_temp_c": [-48, -28],
		"weather_weights": {"snow": 0.34, "icestorm": 0.24, "whiteout": 0.16, "coldsnap": 0.16, "clear": 0.10},
		"event_seeds": [
			{"id": "na_torch_relay", "kicker": "HUDSON BEACON", "title": "The Torch Still Burns",
			 "body": "An automated diesel siphon beneath Fort Wood keeps Lady Liberty's amber beacon pulsing through the gale. Strip its fuel cells, or keep the light burning?",
			 "choices": [
				{"label": "Siphon the reserve cells", "detail": "Boost heat and spare parts at a cost to morale.", "res": {"heat": 16, "parts": 8, "morale": -7}, "faction": {"guild": 6, "rear": 5, "commons": -5}},
				{"label": "Top up the beacon & salute", "detail": "Morale and civic order climb across the train.", "res": {"heat": -6, "morale": 14, "order": 7}, "faction": {"commons": 8, "directorate": 4, "guild": -3}},
				{"label": "Harvest copper relay coils", "detail": "Keep the low pilot flame lit while salvaging hardware.", "res": {"parts": 11, "morale": 3, "water": -3}, "faction": {"independents": 5, "guild": 4}},
			]},
			{"id": "na_viaduct_cables", "kicker": "LIBERTY VIADUCT", "title": "Singing Suspension Cables",
			 "body": "Crosswinds howling down the Hudson Strait turn the viaduct's steel suspension cables into deafening harp strings glazed with black rime.",
			 "choices": [
				{"label": "Halt & brace the dampers", "detail": "Salvage braided cable steel and ease strain.", "res": {"parts": 14, "heat": -5, "order": 4}, "faction": {"guild": 8, "directorate": -3}, "cond_all": 4},
				{"label": "Throttle through the resonance", "detail": "Conserve heat, risking carriage wear.", "res": {"heat": 8, "order": -4, "morale": 3}, "faction": {"directorate": 6, "rear": -4}, "cond_all": -5},
				{"label": "Send ice-chippers along the span", "detail": "Shatter rime casings for clean meltwater.", "res": {"water": 15, "medicine": -4, "morale": -2}, "faction": {"commons": 5, "rear": 3, "guild": -2}},
			]},
			{"id": "na_manhattan_vault", "kicker": "LOWER MANHATTAN", "title": "The Frozen Depository",
			 "body": "Where the viaduct skims past a shattered Art-Deco tower, brass vault doors jut above the snowpack holding emergency rations and antibiotics.",
			 "choices": [
				{"label": "Breach with thermite torches", "detail": "Recover medicine and tinned rations for parts.", "res": {"medicine": 15, "food": 12, "parts": -9}, "faction": {"commons": 6, "rear": 6, "guild": -4}},
				{"label": "Seal & log for Directorate charter", "detail": "Strict quotas, modest ration share, high order.", "res": {"order": 10, "food": 5, "morale": -5}, "faction": {"directorate": 9, "rear": -7}},
				{"label": "Let independents barter the floor", "detail": "Reclaimed brass parts and morale lift.", "res": {"parts": 10, "medicine": 6, "order": -4, "morale": 6}, "faction": {"independents": 10, "directorate": -5}},
			]},
			{"id": "na_harbor_refugees", "kicker": "STAR BASTION", "title": "Flares Inside Fort Wood",
			 "body": "Three amber flares crack skyward from Fort Wood's snow-banked casemates. Dock families wave sled lamps begging for boarding or supplies.",
			 "choices": [
				{"label": "Open the airlock & bring them aboard", "detail": "Gain skilled hands and hope; strains food & heat.", "res": {"food": -10, "heat": -6, "morale": 12, "parts": 6}, "faction": {"commons": 9, "rear": 5, "directorate": -5}, "pop": 8},
				{"label": "Winch down a supply sled", "detail": "Drop rations and medicine without slowing.", "res": {"food": -7, "medicine": -5, "order": 6, "morale": 5}, "faction": {"independents": 6, "commons": 3}},
				{"label": "Sound the horn & hold schedule", "detail": "Preserve food and order at steep human cost.", "res": {"order": 5, "food": 4, "morale": -12}, "faction": {"directorate": 5, "rear": -8, "commons": -7}},
			]},
		],
	},
	"south_america": {
		"id": "south_america", "name": "South America", "region": "Corcovado Crest · Andean Spine", "icon": "SA",
		"landmark_name": "Christ the Redeemer & Machu Picchu", "landmark_tagline": "Outstretched soapstone arms stand sentinel above frosted Inca terraces",
		"landmark_asset_id": "landmark_south_america", "landmark_scale": 56.0, "landmark_z": -56.0,
		"has_viaduct_bridge": false, "aurora_base": 0.05, "stars_visible": true,
		"sky_top": Color8(12, 22, 32), "sky_mid": Color8(42, 60, 74), "sky_horizon": Color8(106, 126, 138), "haze": Color8(68, 88, 102),
		"ground": [Color8(140, 158, 174), Color8(86, 104, 120), Color8(38, 52, 64)],
		"base_temp_c": [-38, -18],
		"weather_weights": {"clear": 0.28, "snow": 0.28, "icestorm": 0.18, "whiteout": 0.14, "coldsnap": 0.12},
		"event_seeds": [
			{"id": "sa_corcovado_beacon", "kicker": "CORCOVADO RIDGE · SIGNAL", "title": "The Uplights Still Burn",
			 "body": "Someone wired a wind-turbine relay to Christ the Redeemer's floodlights. Below the soapstone arms, amber lamps pulse a maritime distress code.",
			 "choices": [
				{"label": "Stop at the saddle & haul aboard survivors", "detail": "Risk the cold stop for mountaineers in the chapel base", "pop": 6, "res": {"food": -8, "medicine": -5, "morale": 10}, "faction": {"commons": 7, "rear": 5, "directorate": -4}},
				{"label": "Salvage the wind-relay copper & batteries", "detail": "Leave the ridge dark, harvest high-grade electrical parts", "res": {"parts": 14, "heat": 5, "morale": -7}, "faction": {"guild": 6, "independents": 4, "commons": -5}},
			]},
			{"id": "sa_inca_seed_vault", "kicker": "SACRED VALLEY · TERRACES", "title": "Frosted Andenes of Machu Picchu",
			 "body": "Beneath the snow-draped ashlar terraces, scouts uncover sealed ceramic amphorae packed with quinoa, freeze-hardy tubers, and dry alpaca wool.",
			 "choices": [
				{"label": "Share the harvest across every carriage", "detail": "Boost rations and warmth for the whole consist", "res": {"food": 16, "heat": 4, "morale": 6}, "faction": {"commons": 8, "rear": 6, "directorate": -3}},
				{"label": "Reserve seeds strictly for the Agri racks", "detail": "Long-term cultivar yield & disciplined rationing", "res": {"food": 9, "medicine": 6, "order": 5}, "faction": {"directorate": 5, "guild": 5, "rear": -5}},
			]},
			{"id": "sa_condor_pass_ice", "kicker": "ANDEAN SPINE · VIADUCT", "title": "Condor Pass Shear Ice",
			 "body": "Downdrafts off the cordillera coat the overhead catenaries and bogie linkages in blue Andean rime.",
			 "choices": [
				{"label": "Bleed reactor steam to de-ice the rails", "detail": "Burn heat now to preserve hull & running gear", "res": {"heat": -10, "water": -4, "order": 4}, "cond_all": 4, "faction": {"guild": 6, "directorate": 3}},
				{"label": "Push hard through the ice curtain", "detail": "Save precious heat; absorb heavy suspension strain", "res": {"parts": -9, "morale": -4, "heat": 6}, "cond_all": -5, "faction": {"independents": 5, "guild": -6}},
			]},
			{"id": "sa_araucaria_hermits", "kicker": "HIGHLAND GROVE · ENCOUNTER", "title": "Keepers of the Monkey Puzzle",
			 "body": "In a sheltered bowl ringed by frost-rimed araucaria trees, an Andean radio guild trades resin pitch and altitude tinctures for bearings and clean water.",
			 "choices": [
				{"label": "Trade spare bearings for medicine & pitch", "detail": "Fair exchange strengthens goodwill and infirmary stock", "res": {"parts": -8, "water": -6, "medicine": 13, "food": 6}, "faction": {"independents": 7, "commons": 4}},
				{"label": "Levy a transit toll under Directorate guard", "detail": "Requisition supplies while keeping our parts intact", "res": {"medicine": 9, "order": 6, "morale": -8}, "faction": {"directorate": 6, "rear": -5, "independents": -8}},
			]},
		],
	},
	"oceania": {
		"id": "oceania", "name": "Oceania", "region": "Sydney Harbour · Red Centre", "icon": "OC",
		"landmark_name": "Sydney Opera House & Uluru", "landmark_tagline": "Ceramic sails frozen on harbour ice below the rust-red monolith",
		"landmark_asset_id": "landmark_oceania", "landmark_scale": 50.0, "landmark_z": -56.0,
		"has_viaduct_bridge": false, "aurora_base": 0.14, "stars_visible": true,
		"sky_top": Color8(13, 24, 36), "sky_mid": Color8(44, 62, 80), "sky_horizon": Color8(108, 128, 146), "haze": Color8(70, 90, 110),
		"ground": [Color8(142, 162, 178), Color8(94, 112, 128), Color8(44, 56, 68)],
		"base_temp_c": [-34, -14],
		"weather_weights": {"clear": 0.30, "duststorm": 0.24, "snow": 0.22, "coldsnap": 0.14, "whiteout": 0.10},
		"event_seeds": [
			{"id": "oc_opera_acoustics", "kicker": "BENNELONG POINT · CONCERT HALL", "title": "Echoes Under the Frozen Sails",
			 "body": "Amber foyer lamps flicker inside the vaulted shells of the Opera House. Inside, survivors kept instruments and medical supplies dry behind bronze glass.",
			 "choices": [
				{"label": "Hold a brief concert & share supplies", "detail": "Boost train-wide morale while recovering medicine.", "res": {"morale": 14, "medicine": 8, "heat": -5}, "faction": {"commons": 7, "rear": 6, "directorate": -2}},
				{"label": "Salvage bronze fittings & acoustic copper", "detail": "Strip fittings for structural repairs.", "res": {"parts": 14, "order": 3, "morale": -5}, "faction": {"guild": 8, "commons": -4}},
			]},
			{"id": "oc_uluru_shelter", "kicker": "RED CENTRE · MONOLITH", "title": "Lee of the Great Rock",
			 "body": "Deep thermal mass inside Uluru's sandstone caves keeps an old ranger cache just above freezing amidst the frozen outback wind.",
			 "choices": [
				{"label": "Salvage diesel tanks & water drums", "detail": "Replenish heat and water reserves.", "res": {"heat": 12, "water": 12, "parts": -4}, "faction": {"guild": 5, "independents": 4}},
				{"label": "Leave half cached & post a marker", "detail": "Earn goodwill across independent outriders.", "res": {"morale": 8, "water": 6, "order": 4}, "faction": {"independents": 9, "commons": 4}},
			]},
			{"id": "oc_harbour_floes", "kicker": "SYDNEY HARBOUR · SEA ICE", "title": "Cracking Harbour Flank",
			 "body": "Tidal pressure groans beneath the frozen harbour slab as pack ice shifts against the coastal embankment.",
			 "choices": [
				{"label": "Throttle cleanly past the pressure ridge", "detail": "Minor hull stress, avoid freezing stop.", "res": {"order": 5, "heat": 4}, "cond_all": -4, "faction": {"directorate": 6, "guild": -3}},
				{"label": "Brace & creep across the viaduct", "detail": "Protect carriages while bleeding cabin heat.", "res": {"heat": -8, "parts": 4}, "cond_all": 3, "faction": {"guild": 6}},
			]},
			{"id": "oc_gum_conservatory", "kicker": "OUTBACK SPUR · BOTANICALS", "title": "Frost-Locked Eucalyptus Seeds",
			 "body": "A shattered conservatory car parked on a siding holds eucalyptus oil flasks and hearty cold-tolerant seedlings.",
			 "choices": [
				{"label": "Brew decongestants for Medical", "detail": "Stock the infirmary against winter lung fever.", "res": {"medicine": 15, "morale": 5, "parts": -3}, "faction": {"commons": 6, "rear": 5}},
				{"label": "Plant seedlings in Agriculture", "detail": "Supplement food racks and air freshness.", "res": {"food": 13, "morale": 6, "water": -4}, "faction": {"commons": 5, "guild": 3}},
			]},
		],
	},
	"antarctica": {
		"id": "antarctica", "name": "Antarctica", "region": "90° South · Amundsen Plateau", "icon": "AQ",
		"landmark_name": "South Pole Dome & Ceremonial Pole", "landmark_tagline": "Humanity's last outpost beneath roaring emerald auroras",
		"landmark_asset_id": "landmark_antarctica", "landmark_scale": 48.0, "landmark_z": -50.0,
		"has_viaduct_bridge": false, "aurora_base": 0.92, "stars_visible": true,
		"sky_top": Color8(8, 18, 28), "sky_mid": Color8(24, 58, 72), "sky_horizon": Color8(78, 132, 136), "haze": Color8(42, 74, 86),
		"ground": [Color8(152, 178, 198), Color8(96, 126, 150), Color8(44, 66, 86)],
		"base_temp_c": [-72, -48],
		"weather_weights": {"aurora_storm": 0.34, "coldsnap": 0.24, "whiteout": 0.18, "icestorm": 0.14, "snow": 0.10},
		"event_seeds": [
			{"id": "ant_dome_vault", "kicker": "90° South · Geodesic Airlock", "title": "The South Pole Dome Vault",
			 "body": "Searchlights catch a warm amber glow spilling from the snow-tunnel beneath the aluminum dome holding cryo-sealed antibiotics and heater relays.",
			 "choices": [
				{"label": "Extract the cryo-medical lockers", "detail": "Secure antibiotics and plasma before shutters ice shut.", "res": {"medicine": 16, "heat": -4, "morale": 4}, "faction": {"commons": 6, "rear": 4}},
				{"label": "Strip aluminum trusses & heater relays", "detail": "Feed the workshops with polar-grade alloys.", "res": {"parts": 18, "heat": 5, "order": -2}, "faction": {"guild": 8, "directorate": 3}},
				{"label": "Open the amber atrium for passenger respite", "detail": "Let weary cars stand beneath warm glass.", "res": {"morale": 14, "heat": -6, "food": -4}, "faction": {"commons": 8, "rear": 7, "directorate": -3}},
			]},
			{"id": "ant_aurora_surge", "kicker": "Amundsen Plateau · Geomagnetic Alert", "title": "Roaring Emerald Aurora Storm",
			 "body": "Induced DC currents hum along the wide-gauge steel rails while the locomotive's traction coils spike dangerously hot beneath roaring emerald curtains.",
			 "choices": [
				{"label": "Ground the bogies with scrap copper shunts", "detail": "Protect vital cabin heat exchangers and instruments.", "res": {"parts": -8, "heat": 8, "order": 5}, "faction": {"guild": 7, "directorate": 4}, "cond_all": 3},
				{"label": "Divert induction surge into boiler banks", "detail": "Free thermal charge, risking frayed nerves.", "res": {"heat": 15, "medicine": -6, "morale": -4}, "faction": {"directorate": 6, "guild": -4}},
				{"label": "Black out the carriages and watch the sky", "detail": "Steer purely by amber trail beacons.", "res": {"heat": -4, "morale": 10, "order": -3}, "faction": {"independents": 7, "commons": 5, "directorate": -4}},
			]},
			{"id": "ant_ice_core", "kicker": "Polar Borehole · Deep Archive", "title": "Brine-Conduit & Ice-Core Station",
			 "body": "Twin spherical radomes tick softly beside a drilled polar borehole circulating heated brine water alongside glass vials of pre-Freeze records.",
			 "choices": [
				{"label": "Tap the insulated brine meltwater line", "detail": "Top off cisterns with crystal glacial water.", "res": {"water": 18, "medicine": -5, "heat": -3}, "faction": {"commons": 6, "guild": 4}},
				{"label": "Recover climate logs & radome transponders", "detail": "Preserve precision sensors for the next crossing.", "res": {"parts": 10, "order": 8, "morale": 4}, "faction": {"directorate": 7, "independents": 5}},
				{"label": "Seal the wing before katabatic gusts hit", "detail": "Prioritize hull integrity and warm berths.", "res": {"heat": 4, "medicine": 5, "morale": -3}, "faction": {"rear": 5, "guild": 3, "independents": -4}},
			]},
			{"id": "ant_barber_pole", "kicker": "Ceremonial South Pole · Meridian Crossing", "title": "Twelve Flags at the End of the Earth",
			 "body": "Every direction ahead points north. The red-and-white striped pole blazes faintly in the headlamp, ringed by torn expedition flags snapping horizontally.",
			 "choices": [
				{"label": "Hold a lantern vigil at the meridian marker", "detail": "Mark passage across the final latitude.", "res": {"morale": 15, "water": -3, "heat": -5}, "faction": {"commons": 7, "rear": 8, "independents": 6}},
				{"label": "Clear rime ice from the undercarriage", "detail": "Tighten couplers while keeping strict order.", "res": {"parts": 8, "order": 9, "morale": -5}, "faction": {"directorate": 8, "guild": 5, "rear": -6}, "cond_all": 4},
				{"label": "Issue hot broth rations beneath the aurora", "detail": "Celebrate reaching 90° South.", "res": {"food": -8, "morale": 12, "order": 4}, "faction": {"rear": 9, "commons": 5, "directorate": -2}},
			]},
		],
	},
}

const RANDOM_EVENTS: Array = [
	{"title": "Filtration fault", "body": "Brown water in the Commons taps. Kenji says two days to fix properly — or one hour with a bypass that might make people sick.",
	 "choices": [
		{"label": "Fix it properly", "detail": "Ration water meanwhile", "res": {"water": -9, "parts": -4}, "faction": {"guild": 4}},
		{"label": "Run the bypass", "detail": "Fast, and probably fine", "res": {"medicine": -6, "morale": -5}, "pop": -22, "faction": {"commons": -5}},
	 ]},
	{"title": "A child is born in the rear", "body": "The first birth in the Rear Compartments this winter. Her family asks for a heating credit they cannot afford.",
	 "choices": [
		{"label": "Grant it from Executive stores", "detail": "Warmth, moved rearward", "res": {"heat": -5, "morale": 6}, "faction": {"rear": 8, "directorate": -3}},
		{"label": "The rules are the rules", "detail": "Classification determines allocation", "res": {"order": 3, "morale": -6}, "faction": {"directorate": 4, "rear": -8}},
	 ]},
	{"title": "Smuggler's offer", "body": "An Independent fixer can get medicine — real medicine — for parts the Guild will definitely miss.",
	 "choices": [
		{"label": "Make the trade", "detail": "No paperwork, no questions", "res": {"parts": -8, "medicine": 12}, "faction": {"independents": 7, "guild": -4}},
		{"label": "Report her to Security", "detail": "Order over mercy", "res": {"order": 5, "morale": -3}, "faction": {"directorate": 4, "independents": -8}},
	 ]},
	{"title": "Whiteout", "body": "The storm swallows the track ahead. Sensors are blind. The Guild wants to slow; the Directorate wants the schedule kept.",
	 "choices": [
		{"label": "Slow to a crawl", "detail": "Safe, cold, late", "res": {"heat": -6}, "faction": {"guild": 6, "directorate": -3}},
		{"label": "Push through at speed", "detail": "Trust the rails", "cond_all": -6, "faction": {"directorate": 5, "guild": -6}},
	 ]},
	{"title": "The restaurant protests", "body": "Executive diners refuse to eat while 'their' heat is diverted. A steward has been struck. Cameras caught all of it.",
	 "choices": [
		{"label": "Publish the footage", "detail": "Let the train judge", "res": {"morale": 4, "order": -4}, "faction": {"commons": 6, "directorate": -7}},
		{"label": "Suppress it, compensate quietly", "detail": "Stability first", "res": {"food": -5, "order": 4}, "faction": {"directorate": 5, "rear": -4}},
	 ]},
	{"title": "Abandoned freight siding", "body": "Rusted wagons beside the line, tarpaulins still tied. Something heavy is under them. The cold out there kills in minutes.",
	 "choices": [
		{"label": "Send a salvage crew", "detail": "Parts, if they come back", "res": {"parts": 14, "medicine": -3}, "pop": -8, "faction": {"guild": 3}},
		{"label": "Leave it for the snow", "detail": "No one else dies for cargo", "res": {"morale": 3}, "faction": {"commons": 3, "independents": -4}},
	 ]},
	{"title": "Fever in the dormitories", "body": "Amara wants a quarantine carriage. The only space is Residential — displacing four hundred people into the corridors.",
	 "choices": [
		{"label": "Quarantine properly", "detail": "Displace, but contain it", "res": {"morale": -5, "medicine": -5, "order": 3}, "faction": {"commons": -4}},
		{"label": "Treat in place", "detail": "No displacement, more risk", "res": {"medicine": -9}, "pop": -35, "faction": {"rear": 3}},
	 ]},
	{"title": "Old songs in the coupling", "body": "Rearborn teenagers have started singing pre-freeze songs where the classes cross. Security wants them moved on.",
	 "choices": [
		{"label": "Let them sing", "detail": "Costs nothing but control", "res": {"morale": 8, "order": -3}, "faction": {"rear": 7, "commons": 5, "directorate": -4}},
		{"label": "Move them on", "detail": "Corridors are for transit", "res": {"order": 4, "morale": -5}, "faction": {"directorate": 4, "rear": -7}},
	 ]},
	{"title": "The school play", "body": "Ana's students wrote a play about founding the Meridian. In their version, the council shares its soup.",
	 "choices": [
		{"label": "Attend, front row", "detail": "Let the train see you watch", "res": {"morale": 7}, "faction": {"commons": 6, "rear": 5, "directorate": -5}},
		{"label": "Quietly cancel it", "detail": "For the children's own good", "res": {"order": 3, "morale": -6}, "faction": {"directorate": 4, "commons": -6}},
	 ]},
	{"title": "A wedding across the line", "body": "A Guild apprentice and a Rearborn porter want to marry in the coupling between carriages. Both families object.",
	 "choices": [
		{"label": "Officiate it yourself", "detail": "Commander as witness", "res": {"morale": 8}, "faction": {"rear": 6, "guild": 4, "directorate": -4}},
		{"label": "Require classification review", "detail": "Procedure exists for a reason", "res": {"order": 3, "morale": -5}, "faction": {"directorate": 3, "rear": -6}},
	 ]},
	{"title": "Market day", "body": "Roxy declared a market in Industrial: coffee, photos of trees, a violin with three strings. Security wants it shut down.",
	 "choices": [
		{"label": "License the market", "detail": "Tax it lightly, enjoy it openly", "res": {"morale": 6, "parts": 4}, "faction": {"independents": 8, "directorate": -3}},
		{"label": "Shut it down", "detail": "Unlicensed trade is theft", "res": {"order": 5, "morale": -5}, "faction": {"directorate": 4, "independents": -8}},
	 ]},
	{"title": "The mural", "body": "Overnight someone painted the Rear wall: a green valley, a river, and the Meridian stopped beside it, doors open.",
	 "choices": [
		{"label": "Protect the mural", "detail": "Post a guard — for the art", "res": {"morale": 7}, "faction": {"rear": 8, "commons": 4, "directorate": -4}, "flag": "mural"},
		{"label": "Paint over it", "detail": "Hope is not a maintenance schedule", "res": {"order": 3, "morale": -7}, "faction": {"directorate": 4, "rear": -8}},
	 ]},
]

const CHAPTERS: Array = [
	{
		"title": "Chapter I — The Empty Throne", "cap": 190.0,
		"intro": {
			"kicker": "Chapter I — The Empty Throne", "title": "The council is dead",
			"body": "Seven chairs, seven bodies, no wounds anyone will name. The train is approaching a major engineering failure and 8,000 people are waiting to hear who commands them now. Walk the train. Learn it. Then decide what it becomes.",
			"choices": [
				{"label": "Claim command openly", "detail": "Speak from the Executive balcony", "res": {"order": 5, "morale": 3}, "faction": {"directorate": 4, "commons": -2}, "flag": "claimed"},
				{"label": "Promise an inquiry", "detail": "The truth, whatever it costs", "res": {"morale": 6, "order": -4}, "faction": {"commons": 5, "rear": 5, "directorate": -6}, "flag": "inquiry"},
				{"label": "Blame the cold, say nothing", "detail": "Let rumour do the work", "res": {"order": 2, "morale": -5}, "faction": {"independents": 4}, "flag": "silence"},
			],
		},
		"objectives": [
			{"id": "mara", "label": "Meet Chief Engineer Mara Kade in Engineering"},
			{"id": "rear", "label": "Walk to the Rear Compartments and see how they live"},
			{"id": "loco", "label": "Inspect the reactor — act in the Locomotive or repair it"},
			{"id": "decree", "label": "Issue your first decree (Decrees tab)"},
		],
		"climax": {
			"kicker": "Chapter I — The Empty Throne", "title": "Coolant failure",
			"body": "Alarms in three languages. A coolant loop has split above the Executive carriage and superheated steam is hunting for a way out. Mara needs a decision in ninety seconds.",
			"choices": [
				{"label": "Vent it through the Executive salons", "detail": "Save the reactor, ruin the palace", "res": {"heat": -8, "morale": 4}, "faction": {"directorate": -9, "commons": 6, "rear": 5}, "cond_all": -2},
				{"label": "Seal the loop and run hot", "detail": "Guild heroics, reactor damage", "res": {"parts": -10}, "faction": {"guild": 6}, "cond_all": -5},
				{"label": "Evacuate forward, vent aft", "detail": "Rear carriages take the steam", "res": {"morale": -7}, "pop": -60, "faction": {"rear": -11, "directorate": 5}},
			],
		},
	},
	{
		"title": "Chapter II — The Weight of Survival", "cap": 380.0,
		"intro": {
			"kicker": "Chapter II — The Weight of Survival", "title": "The ration queue turns",
			"body": "Commons workers have stopped the soup line in protest. Rearborn families were turned away again while the Executive restaurant served a second course. The whole train is watching.",
			"choices": [
				{"label": "Equal rations, starting tonight", "detail": "One queue, one portion", "res": {"food": -6, "morale": 9, "order": -3}, "faction": {"commons": 10, "rear": 10, "directorate": -10}, "flag": "equal_rations"},
				{"label": "Arrest the organisers", "detail": "Security clears the corridor", "res": {"order": 9, "morale": -8}, "faction": {"directorate": 8, "commons": -10, "rear": -6}, "flag": "arrests"},
				{"label": "Quietly double the rear ration", "detail": "No announcement. Just fuller bowls", "res": {"food": -8, "morale": 5}, "faction": {"rear": 8, "independents": 3}, "flag": "quiet_double"},
			],
		},
		"objectives": [
			{"id": "nia", "label": "Talk to Nia Okafor in Residential"},
			{"id": "sef", "label": "Talk to Elder Sef Arslan in the Rear"},
			{"id": "food", "label": "Harvest in Agriculture, or hold Food at 58+"},
			{"id": "med", "label": "Visit Medical and see the queue"},
		],
		"climax": {
			"kicker": "Chapter II — The Weight of Survival", "title": "The strike",
			"body": "At shift change, the Commons down tools. Nia's demand is pinned to the coupling door: 'Equal bowls, equal heat, equal doctor. Or no hands.'",
			"choices": [
				{"label": "Accept the demand in full", "detail": "A new social contract, tonight", "res": {"food": -5, "morale": 11, "order": -4}, "faction": {"commons": 12, "rear": 10, "directorate": -12}, "flag": "contract"},
				{"label": "Negotiate: heat and medicine, not food", "detail": "Half a loaf, literally", "res": {"heat": -5, "medicine": -5, "morale": 5}, "faction": {"commons": 5, "rear": 5, "directorate": -4}},
				{"label": "Conscription and arrests", "detail": "The train does not negotiate with hunger", "res": {"order": 8, "morale": -10}, "faction": {"directorate": 9, "commons": -13, "rear": -8}, "flag": "crushed_strike"},
			],
		},
	},
	{
		"title": "Chapter III — The Forbidden Station", "cap": 570.0,
		"intro": {
			"kicker": "Chapter III — The Forbidden Station", "title": "A signal in the white",
			"body": "Scouts report a station not on any chart — lights burning, a garden under glass, and a signal repeating the Meridian's mission code. Ilya's hands are shaking.",
			"choices": [
				{"label": "Chart a course toward it", "detail": "Prepare the train to slow and look", "res": {"morale": 5, "order": -3}, "faction": {"guild": 3, "independents": 5}, "flag": "toward_station"},
				{"label": "Log it and say nothing", "detail": "Some doors stay shut", "res": {"order": 4, "morale": -4}, "faction": {"directorate": 5}},
				{"label": "Ask Roxy what she knows", "detail": "The Independents always know", "res": {"parts": -4}, "faction": {"independents": 7}, "flag": "roxy_knows"},
			],
		},
		"objectives": [
			{"id": "roxy", "label": "Talk to Roxy Vale in Industrial"},
			{"id": "ilya", "label": "Talk to Navigator Ilya Sorin in the Locomotive"},
			{"id": "parts", "label": "Stockpile 35+ parts for whatever waits"},
			{"id": "tomas", "label": "Talk to Archivist Tomas Rey in Executive"},
		],
		"climax": {
			"kicker": "Chapter III — The Forbidden Station", "title": "Lights under glass",
			"body": "The station is real, warm, and empty — evacuated decades ago. A garden grows under glass. A signal repeats. Whatever happened here, the council knew.",
			"body_inquiry": "The station is real, warm, and empty — evacuated decades ago. In the signal room, a logbook lies open in the first council's handwriting. Your inquiry led you here.",
			"choices": [
				{"label": "Send a team inside", "detail": "Risk trained people for supplies and answers", "res": {"food": 12, "medicine": 10, "parts": 10, "morale": 5}, "pop": -14, "faction": {"guild": 4, "independents": 5}, "flag": "evidence"},
				{"label": "Trade from the platform only", "detail": "No one goes inside", "res": {"food": 7, "parts": 5}, "faction": {"independents": 7, "directorate": 2}},
				{"label": "Do not stop. Do not look", "detail": "The train has never stopped", "res": {"order": 6, "morale": -8}, "faction": {"directorate": 7, "commons": -6}, "flag": "looked_away"},
			],
		},
	},
	{
		"title": "Chapter IV — The Great Divide", "cap": 750.0,
		"intro": {
			"kicker": "Chapter IV — The Great Divide", "title": "The train argues with itself",
			"body": "Faction leaders openly challenge your authority in the coupling. Someone painted a line across the corridor floor. People are choosing sides.",
			"choices": [
				{"label": "Step over the line, both ways", "detail": "Walk the whole train, slowly", "res": {"morale": 6, "order": -2}, "faction": {"commons": 5, "rear": 5, "directorate": -3}},
				{"label": "Have the line scrubbed away", "detail": "No symbols. No sides", "res": {"order": 5, "morale": -4}, "faction": {"directorate": 5, "rear": -5}},
				{"label": "Paint a second line: a doorway", "detail": "Turn the divide into a threshold", "res": {"morale": 8}, "faction": {"independents": 4, "commons": 4, "rear": 4, "directorate": -4}, "flag": "doorway"},
			],
		},
		"objectives": [
			{"id": "voss", "label": "Face Director Helena Voss in Executive"},
			{"id": "juno", "label": "Face Juno Park in the Rear"},
			{"id": "ally", "label": "Win one faction to 65+, or hold every faction at 38+"},
			{"id": "move", "label": "Set the Movement decree deliberately"},
		],
		"climax": {
			"kicker": "Chapter IV — The Great Divide", "title": "Couplings at midnight",
			"body": "Juno's people are rumoured to be preparing to cut the rear carriages free at the next slow bend. Voss demands arrests before midnight.",
			"choices": [
				{"label": "Convene a train-wide council", "detail": "Every faction gets a seat and a vote", "res": {"morale": 9, "order": -5}, "faction": {"commons": 10, "rear": 10, "guild": 4, "directorate": -10}, "flag": "council"},
				{"label": "Seal the couplings, arrest the ringleaders", "detail": "One train, by force if needed", "res": {"order": 11, "morale": -10}, "faction": {"directorate": 10, "rear": -13, "commons": -8}, "flag": "sealed"},
				{"label": "Give the rear its own power share", "detail": "Autonomy inside the train", "res": {"heat": -6, "morale": 7}, "faction": {"rear": 13, "guild": -4, "directorate": -7}, "flag": "autonomy"},
			],
		},
	},
	{
		"title": "Chapter V — The Last Meridian", "cap": 880.0,
		"intro": {
			"kicker": "Chapter V — The Last Meridian", "title": "The terminus that isn't",
			"body": "The loop ends ahead — or begins again. The original destination was a decision the first council was too afraid to make. Now it is yours.",
			"body_evidence": "The logbook tells the truth: the Meridian carries a seed vault and a choice — keep circling until the world heals, or stop and plant.",
			"choices": [
				{"label": "Tell the whole train the truth", "detail": "Whatever it is, it belongs to everyone", "res": {"morale": 7, "order": -5}, "faction": {"commons": 7, "rear": 7, "directorate": -8}, "flag": "truth_told"},
				{"label": "Tell only the faction leaders", "detail": "Prepare them, then the people", "res": {"order": 4, "morale": 2}, "faction": {"directorate": 3, "guild": 3}},
				{"label": "Keep it in the Executive carriage", "detail": "Some truths are ballast", "res": {"order": 6, "morale": -6}, "faction": {"directorate": 7, "commons": -5}},
			],
		},
		"objectives": [
			{"id": "leaders", "label": "Speak with at least three faction leaders"},
			{"id": "reactor", "label": "Bring the reactor to 55% condition or better"},
			{"id": "spirit", "label": "Hold Morale or Order at 55+"},
			{"id": "exec", "label": "Stand in the Executive carriage where the council died"},
		],
		"climax": {
			"kicker": "Chapter V — The Last Meridian", "title": "The decision",
			"body": "Ahead, the loop closes. Behind, thirty years of circling. The Meridian will become whatever you say it is — once.",
			"final": true,
			"choices": [
				{"label": "Keep moving — the Eternal Journey", "detail": "Survival is purpose enough", "res": {"order": 6}, "faction": {"directorate": 6, "guild": 4}, "ending": "The Eternal Journey"},
				{"label": "Stop and build — the Great Exodus", "detail": "Found a settlement in the sheltered valley", "res": {"morale": 10, "heat": -8}, "faction": {"commons": 8, "rear": 8}, "ending": "The Great Exodus"},
				{"label": "Hand the train to its people", "detail": "The People's Train, governed by all", "res": {"morale": 12, "order": -4}, "faction": {"commons": 12, "rear": 12, "directorate": -12}, "ending": "The People's Train"},
				{"label": "Open the seed vault — the Hidden Truth", "detail": "Plant what the Meridian was built to carry", "res": {"morale": 10}, "faction": {"commons": 8, "rear": 8, "guild": 6}, "ending": "The Hidden Truth", "locked_flag": "evidence", "lock_note": "Locked — you never learned what the Meridian carries."},
			],
		},
	},
]


const ENGINEERING_LOGS: Array = [
	{
		"id": "bogie_actuators",
		"code": "LOG 01 · KINETIC HEATING",
		"title": "Mechanical Drawbar Pull & Bogie Heat Actuators",
		"short_title": "Bogie Actuators",
		"car": "engineering",
		"floor": 0,
		"local_x": 9.0,
		"local_z": -3.22,
		"author": "Mara Kade",
		"role": "Chief Engineer, Guild",
		"summary": "Why each carriage generates its own floor heat from rolling kinetic energy instead of power cables.",
		"entry": "People ask why we don't just string high-voltage heating cables back from the reactor. Try running live copper across ten couplings flexing violently through mountain curves at -100°C: one snapped cable in a storm kills every car behind the break.\n\nInstead, the Locomotive sends pure mechanical drawbar pull down the steel couplings. Each carriage heats and lights itself through regenerative bogie generators and hydraulic suspension actuators that convert rolling kinetic energy and rail vibration straight into local floor warmth. Halt the wheels and Loco plus Executive coast on direct coolant pipes — while the Rear freezes first.",
		"impact": "Gameplay tie-in: Throttle STOP cuts kinetic heat generation across trailing carriages, turning speed control into a real political weapon.",
	},
	{
		"id": "cryo_seize",
		"code": "LOG 02 · CRYO-SEIZE",
		"title": "Cryo-Seize & Flash-Welding (5-Min Limit)",
		"short_title": "Cryo-Seize Limit",
		"car": "industrial",
		"floor": 0,
		"local_x": 9.0,
		"local_z": -3.22,
		"author": "Boris Petrov",
		"role": "Industrial Foreman",
		"summary": "Why standing on sub-zero rails past five minutes flash-welds the wheels and risks shearing every axle.",
		"entry": "Below -100°C, ordinary steel drops past its ductile-to-brittle transition, bearing grease turns into solid glass, and stray condensation locks metal like cement. While the Meridian rolls, wheel-rail friction and inductive eddy-current warmers in every bogie keep axles and suspension joints safely above the brittle threshold.\n\nStop moving and the -100°C rail steel wicks that warmth straight out of the treads. Brake shoes and bearings flash-freeze, effectively ice-welding steel wheels to the track. Past five minutes, even full nuclear drawbar torque shears the axles before they break free.",
		"impact": "Gameplay tie-in: Normal-mode STOP drains 10% train health per minute (50% over 5 minutes) before emergency auto-resume.",
	},
	{
		"id": "ram_condensers",
		"code": "LOG 03 · RAM-AIR CONDENSERS",
		"title": "Flush Ram-Air Cryo-Condensers",
		"short_title": "Ram-Air Condensers",
		"car": "loco",
		"floor": 0,
		"local_x": 5.4,
		"local_z": -3.22,
		"author": "Priya Nair",
		"role": "Reactor Technician",
		"summary": "Why the nuclear core itself requires high-speed airflow across its hull radiators to avoid SCRAM.",
		"entry": "A nuclear reactor can't turn heat into electricity on its own — thermodynamics demands a cold sink to reject waste heat and spin the turbines. Exposed cooling fans choke with frost and shatter in sub-zero spindrift, so the Locomotive carries flush-mounted ram-air cryo-radiators along its streamlined nose.\n\nCruising at 80-120 km/h forces razor-thin -100°C air across closed-loop liquid-sodium heat exchangers, scouring the intakes frost-free and supercharging turbine efficiency. Halt the train and airflow collapses: condensers overheat, forcing an automatic throttle-down or SCRAM and immediate brownouts down the line.",
		"impact": "Gameplay tie-in: Forward speed sustains reactor efficiency; stalling pushes heat sinks toward thermal cutoff and power brownouts.",
	},
	{
		"id": "snow_ram_water",
		"code": "LOG 04 · SNOW-RAM PLOWS",
		"title": "Dynamic Snow-Ram Water Harvesting",
		"short_title": "Snow-Ram Plows",
		"car": "water",
		"floor": 0,
		"local_x": 9.0,
		"local_z": -3.22,
		"author": "Kenji Sato",
		"role": "Filtration Engineer",
		"summary": "Why fresh water replenishment for Water and Agriculture depends on shaving trackbed snow at speed.",
		"entry": "No closed-loop water recycler stays 100% lossless across decades of airlock cycles, steam purges, and hydroponic transpiration. Beneath the Locomotive's prow sit heated ram-intake plows that shave dry snow directly off the trackbed at speed and force it into melt-tanks wrapped around the reactor's secondary coolant loop.\n\nThat continuous trickle feeds Water Processing and every hydroponic rack in Agriculture. Park on the line and those intake scoops melt out the snow directly underneath in minutes, leaving the hull sitting in a dry ice trench with zero fresh intake.",
		"impact": "Gameplay tie-in: Continuous motion keeps snow-ram meltwater feeding Water reserves and Agriculture harvests.",
	},
	{
		"id": "meridian_chase",
		"code": "LOG 05 · MERIDIAN LOOP",
		"title": "Katabatic Burial & Chasing the Meridian",
		"short_title": "Meridian Loop",
		"car": "loco",
		"floor": 1,
		"local_x": 6.2,
		"local_z": -3.22,
		"author": "Ilya Sorin",
		"role": "Navigator",
		"summary": "Why looping continuously across all seven continents outruns katabatic burial and follows peak warmth.",
		"entry": "At -100°C, polar katabatic gales treat any stationary hull as a windbreak. Driven snow packs against the flank walls and sinters into concrete-hard ice inside an hour — sealing oxygen intakes, bending bogie shrouds, and crushing roof hatches flat.\n\nOur 4,100 km transcontinental loop never lingers in one storm cell long enough to be buried. Better still, the timetable is plotted across all seven continents to chase the slightly less lethal solar and thermal meridian around the globe — the thin band of daylight that gave the Last Meridian its name.",
		"impact": "Gameplay tie-in: Pressing onward through changing continents outruns localized blizzards while chasing survivable weather.",
	},
]


static func get_engineering_log(log_id: String) -> Dictionary:
	for entry in ENGINEERING_LOGS:
		if String(entry["id"]) == log_id:
			return entry
	return {}


static func get_car_engineering_logs(car_id: String) -> Array:
	var out: Array = []
	for entry in ENGINEERING_LOGS:
		if String(entry["car"]) == car_id:
			out.append(entry)
	return out


static func ladder_local_x(car_idx: int) -> float:
	return (0.84 if car_idx % 2 == 0 else 0.16) * CAR_LEN


static func ladder_world_x(car_idx: int) -> float:
	return car_idx * CAR_LEN + ladder_local_x(car_idx)


static func deck_base_y(floor_idx: int) -> float:
	return UPPER_Y if floor_idx == 1 else LOWER_Y


static func faction_name(key: String) -> String:
	for f in FACTIONS:
		if f["key"] == key:
			return f["name"]
	return key


static func get_default_npc(npc_id: String) -> Dictionary:
	for d in NPC_DEFS:
		if d["id"] == npc_id:
			return d
	return {}


static func initial_carriages() -> Array:
	return [
		{
			"id": "rear", "name": "Rear Compartments", "short": "REAR", "pop": 1120,
			"desc": "Overcrowded bunks near the tail. Furthest from the reactor pipes, these cars rely on rolling bogie actuators for heat and freeze first on any stop.",
			"condition": 44.0, "power": 0, "color": "#322c30", "glow": "#c98a7a",
			"action": {"label": "Open the heating vents", "detail": "Send executive heat to the rear", "cost": {"heat": 8}, "gain": {"morale": 8}, "faction": {"rear": 10, "directorate": -6, "commons": 4}},
			"upgrades": [
				{"name": "Insulation & sealed seams", "desc": "The rear stops bleeding heat", "cost": 16, "bought": false},
				{"name": "Rear clinic & schoolroom", "desc": "Care and lessons at the tail", "cost": 24, "bought": false},
			],
		},
		{
			"id": "security", "name": "Security — Detention", "short": "SEC", "pop": 650,
			"desc": "Policing, checkpoints between classes, and cells that are never quite empty.",
			"condition": 76.0, "power": 1, "color": "#2c3138", "glow": "#b8c4cc",
			"action": {"label": "Patrol the corridors", "detail": "Order rises. So does resentment", "cost": {}, "gain": {"order": 8, "morale": -4}, "faction": {"directorate": 5, "rear": -6, "commons": -3}},
			"upgrades": [
				{"name": "Civilian liaison officers", "desc": "Order with less fear", "cost": 16, "bought": false},
				{"name": "Restorative justice wing", "desc": "Fewer cells, more mediation", "cost": 22, "bought": false},
			],
		},
		{
			"id": "residential", "name": "Residential — The Commons", "short": "HOMES", "pop": 1640,
			"desc": "Family compartments, a ration kitchen, a schoolroom with a map of a world that no longer exists.",
			"condition": 72.0, "power": 1, "color": "#3a322c", "glow": "#f0c98a",
			"action": {"label": "Communal hot meal", "detail": "Real food, served to everyone in the carriage", "cost": {"food": 8}, "gain": {"morale": 9, "order": 2}, "faction": {"commons": 7, "rear": 3}},
			"upgrades": [
				{"name": "Communal hall & stage", "desc": "Songs, weddings, arguments — together", "cost": 16, "bought": false},
				{"name": "Family compartment refit", "desc": "Doors that close. Privacy, at last", "cost": 24, "bought": false},
			],
		},
		{
			"id": "engineering", "name": "Engineering — Workshops", "short": "ENG", "pop": 860,
			"desc": "Workshops and regenerative bogie-actuator rigs that turn drawbar pull and rail vibration into local heat and light.",
			"condition": 66.0, "power": 2, "color": "#33363a", "glow": "#ffd28a",
			"action": {"label": "All-hands maintenance", "detail": "Every carriage gets a crew tonight", "cost": {"parts": 6, "food": 3}, "gain": {}, "faction": {"guild": 6}},
			"upgrades": [
				{"name": "Preventive maintenance rota", "desc": "Every carriage wears slower", "cost": 18, "bought": false},
				{"name": "Apprentice school", "desc": "The next generation learns the train", "cost": 22, "bought": false},
			],
		},
		{
			"id": "industrial", "name": "Industrial — Recycling", "short": "IND", "pop": 980,
			"desc": "Manufacturing and recycling. Nothing aboard is ever truly thrown away — including people.",
			"condition": 68.0, "power": 1, "color": "#38302a", "glow": "#e8b07a",
			"action": {"label": "Forge replacement parts", "detail": "Melt down salvage and re-cast it", "cost": {"food": 4}, "gain": {"parts": 12}, "faction": {"guild": 3, "independents": -2}},
			"upgrades": [
				{"name": "Precision lathes", "desc": "Parts made to Guild tolerance", "cost": 18, "bought": false},
				{"name": "Salvage sorting line", "desc": "Nothing wasted, ever", "cost": 22, "bought": false},
			],
		},
		{
			"id": "water", "name": "Water Processing", "short": "WATER", "pop": 540,
			"desc": "Filtration and melt-tanks fed by heated nose snow-ram plows. Stop moving and the intake trench runs dry in minutes.",
			"condition": 58.0, "power": 2, "color": "#26363e", "glow": "#9fd4e8",
			"action": {"label": "Melt trackside snow", "detail": "Slow the intake scoops and boil it clean", "cost": {"heat": 7}, "gain": {"water": 15}, "faction": {"guild": 2}},
			"upgrades": [
				{"name": "Membrane filters", "desc": "Cleaner water, less waste", "cost": 16, "bought": false},
				{"name": "Greywater loop", "desc": "Every drop used three times", "cost": 22, "bought": false},
			],
		},
		{
			"id": "agri", "name": "Agriculture — Hydroponics", "short": "AGRI", "pop": 890,
			"desc": "Crops under lamps, protein vats, the smell of green things in a frozen world.",
			"condition": 74.0, "power": 2, "color": "#2c3a28", "glow": "#a8d88a",
			"action": {"label": "Emergency harvest", "detail": "Strip the racks early", "cost": {"water": 6}, "gain": {"food": 14}, "cond": -3, "faction": {"commons": 3}},
			"upgrades": [
				{"name": "Full-spectrum lamp banks", "desc": "Crops grow a third faster", "cost": 18, "bought": false},
				{"name": "Seed vault & nursery", "desc": "Real variety returns to the soup", "cost": 24, "bought": false},
			],
		},
		{
			"id": "medical", "name": "Medical — Infirmary", "short": "MED", "pop": 720,
			"desc": "Treatment, medicine, disease control. The queue outside never shortens.",
			"condition": 70.0, "power": 2, "color": "#2e3a36", "glow": "#bfe3cf",
			"action": {"label": "Open the wards to all classes", "detail": "Treat whoever is sickest first", "cost": {"medicine": 8}, "gain": {"morale": 6}, "faction": {"commons": 6, "rear": 7, "directorate": -5}},
			"upgrades": [
				{"name": "Pharmacy still", "desc": "Medicine brewed aboard, slowly", "cost": 18, "bought": false},
				{"name": "Isolation ward", "desc": "Outbreaks contained before they spread", "cost": 24, "bought": false},
			],
		},
		{
			"id": "exec", "name": "Executive — Command", "short": "EXEC", "pop": 420,
			"desc": "Heated salons, administration, political influence. The council died here. Nobody will say how.",
			"condition": 88.0, "power": 2, "color": "#33302a", "glow": "#e8d9a8",
			"action": {"label": "Address the train", "detail": "Broadcast to every carriage", "cost": {"food": 3}, "gain": {"morale": 7, "order": 3}, "faction": {"commons": 3, "rear": 2, "directorate": -2}},
			"upgrades": [
				{"name": "Open council chamber", "desc": "Glass walls. Decisions seen to be made", "cost": 16, "bought": false},
				{"name": "Train-wide tannoy relays", "desc": "Your voice, clearer in the rear", "cost": 20, "bought": false},
			],
		},
		{
			"id": "loco", "name": "Locomotive — Reactor", "short": "LOCO", "pop": 180,
			"desc": "Mechanical drawbar propulsion, ram-air cryo-condensers, and the failing core. Without forward airflow and motion, the Meridian SCRAMs and freezes.",
			"condition": 62.0, "power": 3, "color": "#3a3428", "glow": "#ffb84d",
			"action": {"label": "Overdrive the reactor", "detail": "+Speed for a while, reactor takes damage", "cost": {}, "gain": {"heat": 6}, "cond": -7, "faction": {"guild": -4}},
			"upgrades": [
				{"name": "Insulated coolant lines", "desc": "More heat reaches every carriage", "cost": 18, "bought": false},
				{"name": "Reactor baffles", "desc": "Faster, and the core wears slower", "cost": 26, "bought": false},
			],
		},
	]
