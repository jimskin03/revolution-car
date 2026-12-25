import { useEffect, useRef, useState, useCallback, type ReactNode } from "react";
import {
  Wheat, Droplets, Zap, Thermometer, HeartPulse, Shield, Wrench, Users,
  Play, Pause, ChevronLeft, ChevronRight, Hand, Gauge, TrainFront,
  Snowflake, Flame, Package, RotateCcw, Radio, Landmark, Cog,
  MessageCircle, ArrowUp, ArrowDown, Check, Lock, ScrollText, Wind, CloudSnow, Sun,
  Volume2, VolumeX, PanelRight, Infinity as InfinityIcon, Camera, Search, MapPin, ZoomIn, ZoomOut,
} from "lucide-react";
// @ts-ignore
import trainImg from "./assets/train-ref.png";
import { sound } from "./sound";
import { cycleBiome, getBiomeHud } from "./biomes";
import { CONTINENTS, type WeatherId } from "./game3d/continents";
import { cycleTrackSegment, getTrackHud } from "./game3d/trackSpline";
import {
  generateDynamicEvent,
  rollDynamicWeather,
  rollTurbulenceEvent,
  type DynamicWeatherState,
} from "./dynamicEvents";
import { MeridianScene3D } from "./game3d/MeridianScene3D";
import { getColabStatus } from "./game3d/colabRegistry";
import { LOCO_INTERACTABLES } from "./game3d/locoInterior3d";
import {
  CAR_LEN,
  DOOR_HALF_Z,
  LADDER_Z,
  WALK_HALF_Z,
  ladderWorldX,
  simToWorldX,
  worldToSimX,
  type CameraMode,
  type ClickTarget3D,
  type LocoObjectId,
  type PromptAnchor3D,
  type SceneSnapshot,
  type TurbulenceCauseId,
  type TurbulenceSeverity,
} from "./game3d/types3d";

/* ================= types ================= */
type ResKey = "food"|"water"|"heat"|"medicine"|"parts"|"morale"|"order";
type FactionKey = "directorate"|"guild"|"commons"|"rear"|"independents";
type Weather = WeatherId;
interface Upgrade { name:string; desc:string; cost:number; bought:boolean }
interface Carriage {
  id:string; name:string; short:string; pop:number; desc:string;
  condition:number; power:number; color:string; glow:string;
  action:{label:string; detail:string; cost:Partial<Record<ResKey,number>>; gain:Partial<Record<ResKey,number>>; faction?:Partial<Record<FactionKey,number>>; cond?:number};
  upgrades:Upgrade[];
}
interface Choice {
  label:string; detail:string;
  res?:Partial<Record<ResKey,number>>; faction?:Partial<Record<FactionKey,number>>;
  pop?:number; condAll?:number; flag?:string; ending?:string;
  lockedFlag?:string; lockNote?:string;
}
interface GameEvent { kicker?:string; title:string; body:string|((s:GState)=>string); choices:Choice[]; final?:boolean }
interface Objective { id:string; label:string; check:(s:GState)=>boolean }
interface ChapterDef { title:string; cap:number; intro:GameEvent; climax:GameEvent; objectives:Objective[] }
interface NpcDef {
  id:string; name:string; role:string; car:string; floor:0|1; fx:number;
  faction:FactionKey; coat:string; skin:string; hair:string; hairStyle:number; leader?:boolean;
  voice:string; lore:string;
  helpLabel:string; helpCost:Partial<Record<ResKey,number>>; helpGain:Partial<Record<ResKey,number>>; helpText:string;
}
interface Npc extends NpcDef { x:number; z:number; dir:number; pauseT:number; listenedCh:number; helpedCh:number; phase:number; roleId?:string }

const FACTIONS:{key:FactionKey;name:string;leader:string;note:string;color:string}[]=[
  {key:"directorate",name:"The Directorate",leader:"Director Helena Voss",note:"Hierarchy kept us alive. Order first, always.",color:"#c9a86a"},
  {key:"guild",name:"Engineers' Guild",leader:"Chief Mara Kade",note:"They know exactly how fragile this train is.",color:"#e09a2e"},
  {key:"commons",name:"The Commons",leader:"Nia Okafor",note:"Equal food, heat and medicine — or no labour.",color:"#7fb069"},
  {key:"rear",name:"The Rearborn",leader:"Juno Park",note:"Born in the rear. Many have never seen the front.",color:"#d95f43"},
  {key:"independents",name:"Independents",leader:"Roxy Vale",note:"Traders and smugglers. Everything has a price.",color:"#a8c8d8"},
];
const factionName=(k:FactionKey)=>FACTIONS.find(f=>f.key===k)!.name;

/* ================= carriages ================= */
function initialCarriages():Carriage[]{
  const up=(a:[string,string,number],b:[string,string,number]):Upgrade[]=>[
    {name:a[0],desc:a[1],cost:a[2],bought:false},{name:b[0],desc:b[1],cost:b[2],bought:false}];
  return [
    {id:"rear",name:"Rear Compartments",short:"REAR",pop:1120,condition:44,power:0,color:"#322c30",glow:"#c98a7a",
     desc:"Overcrowded bunks near the tail. Many here have never seen the front of their own train.",
     action:{label:"Open the heating vents",detail:"Send executive heat to the rear",cost:{heat:8},gain:{morale:8},faction:{rear:10,directorate:-6,commons:4}},
     upgrades:up(["Insulation & sealed seams","The rear stops bleeding heat",16],["Rear clinic & schoolroom","Care and lessons at the tail",24])},
    {id:"security",name:"Security — Detention",short:"SEC",pop:650,condition:76,power:1,color:"#2c3138",glow:"#b8c4cc",
     desc:"Policing, checkpoints between classes, and cells that are never quite empty.",
     action:{label:"Patrol the corridors",detail:"Order rises. So does resentment",cost:{},gain:{order:8,morale:-4},faction:{directorate:5,rear:-6,commons:-3}},
     upgrades:up(["Civilian liaison officers","Order with less fear",16],["Restorative justice wing","Fewer cells, more mediation",22])},
    {id:"residential",name:"Residential — The Commons",short:"HOMES",pop:1640,condition:72,power:1,color:"#3a322c",glow:"#f0c98a",
     desc:"Family compartments, a ration kitchen, a schoolroom with a map of a world that no longer exists.",
     action:{label:"Communal hot meal",detail:"Real food, served to everyone in the carriage",cost:{food:8},gain:{morale:9,order:2},faction:{commons:7,rear:3}},
     upgrades:up(["Communal hall & stage","Songs, weddings, arguments — together",16],["Family compartment refit","Doors that close. Privacy, at last",24])},
    {id:"engineering",name:"Engineering — Workshops",short:"ENG",pop:860,condition:66,power:2,color:"#33363a",glow:"#ffd28a",
     desc:"Machinery, spare parts, maintenance crews who sleep beside the machines they keep alive.",
     action:{label:"All-hands maintenance",detail:"Every carriage gets a crew tonight",cost:{parts:6,food:3},gain:{},faction:{guild:6}},
     upgrades:up(["Preventive maintenance rota","Every carriage wears slower",18],["Apprentice school","The next generation learns the train",22])},
    {id:"industrial",name:"Industrial — Recycling",short:"IND",pop:980,condition:68,power:1,color:"#38302a",glow:"#e8b07a",
     desc:"Manufacturing and recycling. Nothing aboard is ever truly thrown away — including people.",
     action:{label:"Forge replacement parts",detail:"Melt down salvage and re-cast it",cost:{food:4},gain:{parts:12},faction:{guild:3,independents:-2}},
     upgrades:up(["Precision lathes","Parts made to Guild tolerance",18],["Salvage sorting line","Nothing wasted, ever",22])},
    {id:"water",name:"Water Processing",short:"WATER",pop:540,condition:58,power:2,color:"#26363e",glow:"#9fd4e8",
     desc:"Filtration and reserves. A failure here becomes illness, then hunger, then unrest.",
     action:{label:"Melt trackside snow",detail:"Slow the intake scoops and boil it clean",cost:{heat:7},gain:{water:15},faction:{guild:2}},
     upgrades:up(["Membrane filters","Cleaner water, less waste",16],["Greywater loop","Every drop used three times",22])},
    {id:"agri",name:"Agriculture — Hydroponics",short:"AGRI",pop:890,condition:74,power:2,color:"#2c3a28",glow:"#a8d88a",
     desc:"Crops under lamps, protein vats, the smell of green things in a frozen world.",
     action:{label:"Emergency harvest",detail:"Strip the racks early",cost:{water:6},gain:{food:14},cond:-3,faction:{commons:3}},
     upgrades:up(["Full-spectrum lamp banks","Crops grow a third faster",18],["Seed vault & nursery","Real variety returns to the soup",24])},
    {id:"medical",name:"Medical — Infirmary",short:"MED",pop:720,condition:70,power:2,color:"#2e3a36",glow:"#bfe3cf",
     desc:"Treatment, medicine, disease control. The queue outside never shortens.",
     action:{label:"Open the wards to all classes",detail:"Treat whoever is sickest first",cost:{medicine:8},gain:{morale:6},faction:{commons:6,rear:7,directorate:-5}},
     upgrades:up(["Pharmacy still","Medicine brewed aboard, slowly",18],["Isolation ward","Outbreaks contained before they spread",24])},
    {id:"exec",name:"Executive — Command",short:"EXEC",pop:420,condition:88,power:2,color:"#33302a",glow:"#e8d9a8",
     desc:"Heated salons, administration, political influence. The council died here. Nobody will say how.",
     action:{label:"Address the train",detail:"Broadcast to every carriage",cost:{food:3},gain:{morale:7,order:3},faction:{commons:3,rear:2,directorate:-2}},
     upgrades:up(["Open council chamber","Glass walls. Decisions seen to be made",16],["Train-wide tannoy relays","Your voice, clearer in the rear",20])},
    {id:"loco",name:"Locomotive — Reactor",short:"LOCO",pop:180,condition:62,power:3,color:"#3a3428",glow:"#ffb84d",
     desc:"Propulsion, navigation and the failing reactor. If this carriage dies, the Meridian stops — and the cold arrives.",
     action:{label:"Overdrive the reactor",detail:"+Speed for a while, reactor takes damage",cost:{},gain:{heat:6},cond:-7,faction:{guild:-4}},
     upgrades:up(["Insulated coolant lines","More heat reaches every carriage",18],["Reactor baffles","Faster, and the core wears slower",26])},
  ];
}

/* ================= people ================= */
const NPC_DEFS:NpcDef[]=[
  {id:"ilya",name:"Ilya Sorin",role:"Navigator",car:"loco",floor:1,fx:0.3,faction:"guild",coat:"#4a5a6a",skin:"#d8b596",hair:"#3a3a3a",hairStyle:0,
   voice:"The loop is 4,100 kilometres of track and habit. I chart both.",
   lore:"Ilya keeps two charts: the official loop, and one he draws from memory of his grandfather's stories — with a spur line that officially does not exist.",
   helpLabel:"Fund new charting instruments",helpCost:{parts:5},helpGain:{order:3},helpText:"Ilya recalibrates the dead-reckoning rig. The train knows where it is again."},
  {id:"priya",name:"Priya Nair",role:"Reactor technician",car:"loco",floor:0,fx:0.48,faction:"guild",coat:"#8a5a2a",skin:"#a06844",hair:"#1c1410",hairStyle:1,
   voice:"She hums at 50 hertz when she's happy. Today she is not happy.",
   lore:"Priya talks to the reactor like a grandmother. The Guild pretends not to notice that it works.",
   helpLabel:"Give her crew a hot meal break",helpCost:{food:4},helpGain:{heat:4},helpText:"Fed technicians, steadier hands. Heat output climbs."},
  {id:"voss",name:"Helena Voss",role:"Director of the Directorate",car:"exec",floor:1,fx:0.5,faction:"directorate",coat:"#5c4a6a",skin:"#e8c8a8",hair:"#c8c8c8",hairStyle:1,leader:true,
   voice:"Commander. The train survives on structure. Do not mistake noise for a mandate.",
   lore:"Voss served the council for twenty years and keeps their portraits polished. She has never once said how she found the bodies.",
   helpLabel:"Attend the Directorate dinner",helpCost:{food:5},helpGain:{order:5},helpText:"You eat well and listen longer. The Directorate notes both."},
  {id:"tomas",name:"Tomas Rey",role:"Archivist",car:"exec",floor:0,fx:0.3,faction:"directorate",coat:"#4a4238",skin:"#c89878",hair:"#6a5a4a",hairStyle:3,
   voice:"Every decree since Year One is in my ledgers. Even the ones they burned. Especially those.",
   lore:"Tomas has read the original mission charter. He will only say that the last page is missing, and that the tear is old.",
   helpLabel:"Grant him archive access at night",helpCost:{},helpGain:{morale:2},helpText:"Tomas works through the night. Something in the ledgers has his full attention."},
  {id:"dara",name:"Dara Okonkwo",role:"Captain of Security",car:"security",floor:0,fx:0.4,faction:"directorate",coat:"#2e3a44",skin:"#6a4430",hair:"#14100c",hairStyle:3,leader:true,
   voice:"I keep the couplings peaceful, Commander. Tell me what peace you want, precisely.",
   lore:"Dara was Rearborn. She does not say it, and the Directorate does not ask, and everyone knows.",
   helpLabel:"Approve new corridor lighting",helpCost:{parts:5},helpGain:{order:4},helpText:"Lit corridors, fewer incidents. Dara's patrols walk easier."},
  {id:"amara",name:"Dr Amara Chen",role:"Chief physician",car:"medical",floor:0,fx:0.45,faction:"commons",coat:"#d8d8d0",skin:"#e0b898",hair:"#241a14",hairStyle:1,leader:true,
   voice:"Classification is not a diagnosis. I treat the sickest first, whatever the queue says.",
   lore:"Amara keeps a private ledger of everyone turned away under the old rules. It has 1,140 names. She knows them all.",
   helpLabel:"Release reserve medicine to her",helpCost:{medicine:5},helpGain:{morale:5},helpText:"The wards breathe again. Word travels the whole train by dinner."},
  {id:"yusuf",name:"Yusuf Ali",role:"Ward nurse",car:"medical",floor:1,fx:0.65,faction:"rear",coat:"#7a9a8a",skin:"#8a5c3c",hair:"#1c1410",hairStyle:0,
   voice:"I was born three carriages back. Now I hold the hands of directors. Funny train.",
   lore:"Yusuf sings to fever patients in a language his grandmother carried aboard. The ward goes quiet for it.",
   helpLabel:"Cover his shift so he can rest",helpCost:{},helpGain:{morale:3},helpText:"You change dressings for an hour. The ward will tell this story for years."},
  {id:"lucia",name:"Lucia Mendez",role:"Master grower",car:"agri",floor:0,fx:0.5,faction:"commons",coat:"#4a6a3a",skin:"#b87c52",hair:"#2c1c12",hairStyle:1,
   voice:"People think food comes from rations. Food comes from here, and from hands.",
   lore:"Lucia keeps one tomato plant that is not on any inventory. Its fruit goes to whoever is grieving that week.",
   helpLabel:"Send extra hands for the harvest",helpCost:{food:3},helpGain:{food:7},helpText:"Volunteers flood the racks. Lucia feeds them first, then the train."},
  {id:"kenji",name:"Kenji Sato",role:"Filtration engineer",car:"water",floor:0,fx:0.5,faction:"guild",coat:"#3a5a6a",skin:"#e8c39a",hair:"#202020",hairStyle:3,
   voice:"Water remembers everything we do to it. So do I.",
   lore:"Kenji can taste which carriage a sample came from. He has won bets on it for a decade.",
   helpLabel:"Approve membrane replacements",helpCost:{parts:6},helpGain:{water:8},helpText:"New membranes sigh into place. The taps run clear by morning."},
  {id:"roxy",name:"Roxy Vale",role:"Fixer, Independents",car:"industrial",floor:1,fx:0.35,faction:"independents",coat:"#7a3a4a",skin:"#d8a888",hair:"#a83a28",hairStyle:2,leader:true,
   voice:"Commander. Everything aboard is for sale except the things that matter. Those, I rent.",
   lore:"Roxy knows every smuggling route between carriages because she built half of them. The other half, she taxes.",
   helpLabel:"Trade parts for her 'found' medicine",helpCost:{parts:6},helpGain:{medicine:9},helpText:"Crates appear in Medical with no paperwork. Amara asks no questions."},
  {id:"boris",name:"Boris Petrov",role:"Industrial foreman",car:"industrial",floor:0,fx:0.65,faction:"commons",coat:"#5c4a38",skin:"#e0bfa0",hair:"#8a8a8a",hairStyle:0,
   voice:"We melt the old world down and cast the new one. Mind the sparks.",
   lore:"Boris lost two fingers to the press in Year 19 and named the machine after his wife. Both still run.",
   helpLabel:"Shorten the furnace shifts",helpCost:{food:4},helpGain:{parts:6,morale:3},helpText:"Rested crews, fewer accidents, better castings. Boris almost smiles."},
  {id:"mara",name:"Mara Kade",role:"Chief Engineer, Guild",car:"engineering",floor:0,fx:0.45,faction:"guild",coat:"#8a4a22",skin:"#c88a5e",hair:"#3c2418",hairStyle:2,leader:true,
   voice:"Commander. I'll keep her alive. You keep her worth living on. Deal?",
   lore:"Mara apprenticed at nine, rebuilt a bogie at fourteen, and has not slept through a night since. The Guild would follow her off the train. She has never asked.",
   helpLabel:"Give Engineering first call on parts",helpCost:{parts:5},helpGain:{order:3},helpText:"Mara's crews swarm the worst carriages. The whole train sounds healthier."},
  {id:"nia",name:"Nia Okafor",role:"Commons organiser",car:"residential",floor:0,fx:0.4,faction:"commons",coat:"#3f6a4a",skin:"#5c3a28",hair:"#120e0a",hairStyle:1,leader:true,
   voice:"We are not asking for the Executive's chairs. Just their soup, their heat, their doctor.",
   lore:"Nia runs the ration kitchen, the night school and, quietly, the most trusted information network aboard.",
   helpLabel:"Eat in the ration kitchen, publicly",helpCost:{food:4},helpGain:{morale:6},helpText:"Same bowl, same bench. The Commons sees it. So does everyone else."},
  {id:"ana",name:"Ana Ruiz",role:"Schoolteacher",car:"residential",floor:1,fx:0.6,faction:"commons",coat:"#6a5a8a",skin:"#c89068",hair:"#4a2c1c",hairStyle:1,
   voice:"My students draw the sun from descriptions. I correct the colour. I think.",
   lore:"Ana's classroom map shows a green world. She refuses to take it down. 'They should know what was stolen,' she says.",
   helpLabel:"Fund paper and pencils for the school",helpCost:{parts:3},helpGain:{morale:4},helpText:"Thirty children draw the train. Every drawing has more windows than the real one."},
  {id:"sef",name:"Sef Arslan",role:"Rear elder",car:"rear",floor:0,fx:0.35,faction:"rear",coat:"#6a4a3a",skin:"#b8845c",hair:"#d8d8d8",hairStyle:3,
   voice:"Sit, Commander. The bench is cold but the tea is real. Mostly.",
   lore:"Sef boarded the Meridian as a boy in the last evacuation. He remembers grass. People visit him just to hear about it.",
   helpLabel:"Bring executive tea to the rear",helpCost:{food:3},helpGain:{morale:5},helpText:"Real tea, shared slowly. Sef tells the grass story to a full bench."},
  {id:"juno",name:"Juno Park",role:"Rearborn leader",car:"rear",floor:1,fx:0.6,faction:"rear",coat:"#a83a28",skin:"#e8c8a0",hair:"#181818",hairStyle:2,leader:true,
   voice:"I've lived my whole life within sight of the tail lamp. Show me the front of my own home.",
   lore:"Juno organises the rear's work rotas, childcare and — Security believes — something else. She smiles when asked.",
   helpLabel:"Grant rear families corridor passes",helpCost:{},helpGain:{morale:4,order:-2},helpText:"Rearborn children see the hydroponics for the first time. Lucia cries, then feeds them."},
];

interface RoleDef {
  id:string;
  title:string;
  car:string;
  floor:0|1;
  effect:string;
}
const ROLE_CATALOG:RoleDef[]=[
  {id:"reactor_tech",title:"Reactor technician",car:"loco",floor:0,effect:"LOCO +8% heat & speed"},
  {id:"navigator",title:"Navigator",car:"loco",floor:1,effect:"LOCO +8% navigation & speed"},
  {id:"exec_steward",title:"Executive steward",car:"exec",floor:1,effect:"EXEC +8% order & morale"},
  {id:"archivist",title:"Archivist",car:"exec",floor:0,effect:"EXEC +8% administration"},
  {id:"physician",title:"Infirmary medic",car:"medical",floor:0,effect:"MED +8% medicine output"},
  {id:"ward_nurse",title:"Ward nurse",car:"medical",floor:1,effect:"MED +8% ward care"},
  {id:"grower",title:"Hydroponics grower",car:"agri",floor:0,effect:"AGRI +8% food output"},
  {id:"water_tech",title:"Filtration engineer",car:"water",floor:0,effect:"WATER +8% water output"},
  {id:"machinist",title:"Industrial machinist",car:"industrial",floor:0,effect:"IND +8% parts output"},
  {id:"engineer",title:"Maintenance engineer",car:"engineering",floor:0,effect:"ENG +8% heat & slower wear"},
  {id:"commons_coord",title:"Commons organiser",car:"residential",floor:0,effect:"HOMES +8% morale"},
  {id:"rear_liaison",title:"Rear liaison",car:"rear",floor:0,effect:"REAR +8% rear stability"},
  {id:"security_off",title:"Security officer",car:"security",floor:0,effect:"SEC +8% order"},
];
const BASE_CREW_BY_CAR:Record<string,number>={};
for(const d of NPC_DEFS) BASE_CREW_BY_CAR[d.car]=(BASE_CREW_BY_CAR[d.car]||0)+1;
const DEFAULT_NPC_BY_ID:Record<string,NpcDef>=Object.fromEntries(NPC_DEFS.map(d=>[d.id,d]));
function getCarCrewStats(npcs:Npc[],carId:string){
  const assigned=npcs.filter(n=>n.car===carId).length;
  const base=BASE_CREW_BY_CAR[carId]||1;
  const delta=assigned-base;
  const mult=clamp(1+delta*0.08,0.72,1.48);
  return {assigned,base,delta,mult,pct:Math.round((mult-1)*100)};
}
function isNpcReassigned(n:Npc):boolean{
  const def=DEFAULT_NPC_BY_ID[n.id];
  return !!def&&(n.role!==def.role||n.car!==def.car||n.floor!==def.floor);
}
function wrapAngle(a:number):number{
  while(a>Math.PI) a-=Math.PI*2;
  while(a<-Math.PI) a+=Math.PI*2;
  return a;
}

/* ================= decrees ================= */
type PolicyKey="ration"|"movement"|"labour";
const POLICIES:{key:PolicyKey;name:string;options:{id:string;label:string;desc:string}[]}[]=[
  {key:"ration",name:"Rationing",options:[
    {id:"equal",label:"Equal portions",desc:"One queue, one bowl. Commons & Rear approve; Directorate seethes. Food drains faster."},
    {id:"standard",label:"By classification",desc:"The old way. Stable, and quietly hated at the rear."},
    {id:"austerity",label:"Austerity",desc:"Smaller bowls for all. Food lasts; tempers don't."}]},
  {key:"movement",name:"Movement",options:[
    {id:"open",label:"Open corridors",desc:"Anyone may walk the train. Morale up, order down."},
    {id:"passes",label:"Pass system",desc:"Checkpoints between classes. The compromise nobody loves."},
    {id:"curfew",label:"Curfew & seals",desc:"Couplings guarded at night. Order up, resentment up."}]},
  {key:"labour",name:"Labour",options:[
    {id:"rest",label:"Rest day & shorter shifts",desc:"Happier crews, slower production."},
    {id:"standard",label:"Standard shifts",desc:"The rota as it has always been."},
    {id:"conscription",label:"Labour conscription",desc:"Everyone works. Production surges; the Commons remembers."}]},
];

/* ================= state ================= */
const GOAL_KM=60, CAR_W=380;
const CARRIAGE_ORDER = ["rear","security","residential","engineering","industrial","water","agri","medical","exec","loco"] as const;
const PROP_BY_CAR:Record<string,string> = {
  loco:"reactor-core", exec:"council-table", security:"security-console", medical:"med-bed",
  agri:"hydro-rack", water:"water-tank", industrial:"cargo-crate", engineering:"workshop-gear",
  residential:"bunk-bed", rear:"bunk-bed",
};
interface CrowdMember {
  sprite: string;
  floor: 0 | 1;
  minFx: number;
  maxFx: number;
  speed: number;
  phase: number;
}
const CAR_CROWD: Record<string, CrowdMember[]> = {
  security: [
    { sprite: "guard_1", floor: 0, minFx: 0.08, maxFx: 0.36, speed: 0.22, phase: 0.4 },
    { sprite: "guard_2", floor: 1, minFx: 0.14, maxFx: 0.54, speed: 0.19, phase: 2.1 },
    { sprite: "guard_1", floor: 1, minFx: 0.58, maxFx: 0.90, speed: 0.17, phase: 4.3 },
    { sprite: "prisoner_1", floor: 0, minFx: 0.50, maxFx: 0.64, speed: 0.14, phase: 1.0 },
    { sprite: "prisoner_2", floor: 0, minFx: 0.66, maxFx: 0.80, speed: 0.12, phase: 2.8 },
    { sprite: "prisoner_3", floor: 0, minFx: 0.80, maxFx: 0.92, speed: 0.15, phase: 4.9 },
    { sprite: "prisoner_1", floor: 1, minFx: 0.34, maxFx: 0.52, speed: 0.13, phase: 3.6 },
  ],
  rear: [
    { sprite: "tail_1", floor: 0, minFx: 0.06, maxFx: 0.28, speed: 0.15, phase: 0.2 },
    { sprite: "tail_2", floor: 0, minFx: 0.20, maxFx: 0.46, speed: 0.18, phase: 1.7 },
    { sprite: "child_1", floor: 0, minFx: 0.36, maxFx: 0.62, speed: 0.28, phase: 2.9 },
    { sprite: "tail_3", floor: 0, minFx: 0.54, maxFx: 0.78, speed: 0.14, phase: 4.1 },
    { sprite: "tail_2", floor: 0, minFx: 0.72, maxFx: 0.94, speed: 0.16, phase: 5.4 },
    { sprite: "tail_1", floor: 1, minFx: 0.08, maxFx: 0.30, speed: 0.16, phase: 0.9 },
    { sprite: "child_2", floor: 1, minFx: 0.22, maxFx: 0.48, speed: 0.26, phase: 2.3 },
    { sprite: "tail_3", floor: 1, minFx: 0.42, maxFx: 0.66, speed: 0.15, phase: 3.5 },
    { sprite: "tail_1", floor: 1, minFx: 0.62, maxFx: 0.84, speed: 0.17, phase: 4.8 },
    { sprite: "child_1", floor: 1, minFx: 0.76, maxFx: 0.94, speed: 0.24, phase: 6.0 },
  ],
  residential: [
    { sprite: "worker_1", floor: 0, minFx: 0.10, maxFx: 0.40, speed: 0.18, phase: 0.6 },
    { sprite: "worker_2", floor: 0, minFx: 0.58, maxFx: 0.90, speed: 0.16, phase: 2.7 },
    { sprite: "worker_3", floor: 1, minFx: 0.12, maxFx: 0.46, speed: 0.17, phase: 1.8 },
    { sprite: "worker_1", floor: 1, minFx: 0.64, maxFx: 0.92, speed: 0.15, phase: 4.4 },
  ],
  engineering: [
    { sprite: "engineer_1", floor: 1, minFx: 0.24, maxFx: 0.76, speed: 0.16, phase: 1.4 },
  ],
  industrial: [
    { sprite: "engineer_1", floor: 0, minFx: 0.12, maxFx: 0.46, speed: 0.17, phase: 0.9 },
    { sprite: "technician_1", floor: 1, minFx: 0.52, maxFx: 0.88, speed: 0.18, phase: 3.1 },
  ],
  water: [
    { sprite: "water_tech_1", floor: 1, minFx: 0.22, maxFx: 0.78, speed: 0.16, phase: 2.2 },
  ],
  agri: [
    { sprite: "grower_1", floor: 0, minFx: 0.12, maxFx: 0.46, speed: 0.15, phase: 1.1 },
    { sprite: "grower_2", floor: 1, minFx: 0.36, maxFx: 0.84, speed: 0.16, phase: 3.7 },
  ],
  medical: [
    { sprite: "patient_1", floor: 0, minFx: 0.10, maxFx: 0.34, speed: 0.11, phase: 0.5 },
    { sprite: "patient_2", floor: 1, minFx: 0.16, maxFx: 0.48, speed: 0.10, phase: 2.5 },
    { sprite: "patient_3", floor: 0, minFx: 0.64, maxFx: 0.90, speed: 0.12, phase: 4.2 },
  ],
  exec: [
    { sprite: "steward_1", floor: 0, minFx: 0.58, maxFx: 0.88, speed: 0.14, phase: 1.9 },
  ],
  loco: [],
};

interface GState{
  started:boolean; paused:boolean; over:string|null; ending:string|null;
  distance:number; day:number; pop:number; speedBoost:number; pace:number;
  res:Record<ResKey,number>; factions:Record<FactionKey,number>;
  carriages:Carriage[]; npcs:Npc[];
  playerX:number; playerZ:number; playerYaw:number; facing:number; walking:boolean; sprinting:boolean; turning:boolean; floor:0|1;
  climb:{from:0|1;to:0|1;t:number;x:number}|null;
  targetX:number|null; targetZ:number|null; targetFloor:(0|1)|null;
  pendingClimb:(0|1)|null; pendingNpcId:string|null;
  chapterIdx:number; phase:"intro"|"objectives"|"climax"|"done";
  flags:Record<string,boolean>; policies:Record<PolicyKey,string>; policyCd:number;
  weather:Weather; weatherState:DynamicWeatherState; weatherT:number; nextEventIn:number; seenEventSeeds:Set<string>; log:string[]; time:number;
  throttle:number; throttleCur:number; resumeThrottle:number; stopLeft:number; steamT:number;
  health:number; // crew & passenger health, 0-100 (drains while stopped in normal mode)
  headlightMode:0|1|2;
  locoValveSpinT:number; locoValveCd:number;
  locoHornPullT:number; locoHornDay:number;
  locoTannoyT:number; locoTannoyCd:number;
  locoScanT:number; locoSparkT:number;
  pendingLocoObjId:LocoObjectId|null;
  turbulence:{
    severity:TurbulenceSeverity;
    causeId:TurbulenceCauseId|null;
    causeLabel:string;
    intensity:number;
    timeLeft:number;
    duration:number;
    nextIn:number;
    emergencyLock:boolean;
  };
  counters:{actions:number;repairs:number;upgrades:number;talks:number};
}
function freshState():GState{
  const cars=initialCarriages();
  const carIdx=(id:string)=>cars.findIndex(c=>c.id===id);
  const initWeather=rollDynamicWeather(CONTINENTS.europe.config);
  return {
    started:false,paused:false,over:null,ending:null,
    distance:0,day:1,pop:8000,speedBoost:0,pace:0,
    res:{food:62,water:58,heat:55,medicine:48,parts:42,morale:52,order:58},
    factions:{directorate:55,guild:52,commons:46,rear:34,independents:50},
    carriages:cars,
    npcs:NPC_DEFS.map((d,i)=>({...d,x:carIdx(d.car)*CAR_W+d.fx*CAR_W,z:(i%2===0?1:-1)*(0.85+(i%3)*0.28),dir:i%2?1:-1,pauseT:i*0.7,listenedCh:-1,helpedCh:-1,phase:i*1.7})),
    playerX:CAR_W*8.5,playerZ:0,playerYaw:Math.PI,facing:-1,walking:false,sprinting:false,turning:false,floor:0,climb:null,
    targetX:null,targetZ:null,targetFloor:null,pendingClimb:null,pendingNpcId:null,
    chapterIdx:0,phase:"intro",flags:{},
    policies:{ration:"standard",movement:"passes",labour:"standard"},policyCd:0,
    weather:initWeather.id,weatherState:initWeather,weatherT:34+Math.random()*20,nextEventIn:48,seenEventSeeds:new Set<string>(),
    log:["Day 1 — You take command of the Meridian."],time:0,
    throttle:1,throttleCur:1,resumeThrottle:1,stopLeft:0,steamT:0,
    health:100,
    headlightMode:0,
    locoValveSpinT:0,locoValveCd:0,
    locoHornPullT:0,locoHornDay:-1,
    locoTannoyT:0,locoTannoyCd:0,
    locoScanT:0,locoSparkT:0,
    pendingLocoObjId:null,
    turbulence:{
      severity:"none",
      causeId:null,
      causeLabel:"",
      intensity:0,
      timeLeft:0,
      duration:0,
      nextIn:18+Math.random()*18,
      emergencyLock:false,
    },
    counters:{actions:0,repairs:0,upgrades:0,talks:0},
  };
}
const clamp=(v:number,a=0,b=100)=>Math.max(a,Math.min(b,v));

/* ================= sandbox mode =================
   Sandbox keeps the journey continuous: resources and carriage condition are eased
   toward healthy levels, random crises / faction demands are skipped, and no
   failure or ending screen can stop the train. Normal play is untouched when off. */
const SANDBOX_KEY="meridian-sandbox";
const SANDBOX_RES_FLOOR=90, SANDBOX_COND_FLOOR=92, SANDBOX_POP_FLOOR=7800, SANDBOX_FACTION_FLOOR=45;
function readSandboxPref():boolean{
  try{ return localStorage.getItem(SANDBOX_KEY)==="1"; }catch{ return false; }
}
function writeSandboxPref(on:boolean){
  try{ localStorage.setItem(SANDBOX_KEY,on?"1":"0"); }catch{ /* storage unavailable */ }
}
/* ================= train throttle ================= */
const THROTTLES:{v:number;label:string;name:string}[]=[
  {v:0,label:"STOP",name:"Stop the train"},
  {v:0.45,label:"SLOW",name:"Slow"},
  {v:1,label:"1×",name:"Normal cruise"},
  {v:1.65,label:"FAST",name:"Fast"},
];
const STOP_AUTO_RESUME=300; // seconds
const STOP_HEALTH_DRAIN_PER_SEC=10/60; // normal mode: -10% health per minute while stopped
const fmtClock=(sec:number)=>{ const t=Math.max(0,Math.ceil(sec)); return `${Math.floor(t/60)}:${String(t%60).padStart(2,"0")}`; };

function applySandboxSustain(s:GState,dt:number,snap=false){
  const k=snap?1:Math.min(1,dt*1.4);
  for(const key in s.res){
    const kk=key as ResKey;
    if(s.res[kk]<SANDBOX_RES_FLOOR) s.res[kk]=clamp(s.res[kk]+(SANDBOX_RES_FLOOR-s.res[kk])*k+dt*2);
    if(s.res[kk]<SANDBOX_RES_FLOOR-8) s.res[kk]=SANDBOX_RES_FLOOR-8; // hard floor, never a red warning
  }
  for(const c of s.carriages){
    if(c.condition<SANDBOX_COND_FLOOR) c.condition=clamp(c.condition+(SANDBOX_COND_FLOOR-c.condition)*k+dt*2);
  }
  for(const key in s.factions){
    const kk=key as FactionKey;
    if(s.factions[kk]<SANDBOX_FACTION_FLOOR) s.factions[kk]=clamp(s.factions[kk]+(SANDBOX_FACTION_FLOOR-s.factions[kk])*k);
  }
  if(s.pop<SANDBOX_POP_FLOOR) s.pop=SANDBOX_POP_FLOOR;
  if(s.health<100) s.health=snap?100:Math.min(100,s.health+(100-s.health)*k+dt*2);
}
const ladderFx=(i:number)=>i%2===0?0.84:0.16;

/* ================= story: five chapters ================= */
const CHAPTERS:ChapterDef[]=[
{ title:"Chapter I — The Empty Throne", cap:13,
  intro:{kicker:"Chapter I — The Empty Throne",title:"The council is dead",
   body:"Seven chairs, seven bodies, no wounds anyone will name. The train is approaching a major engineering failure and 8,000 people are waiting to hear who commands them now. Walk the train. Learn it. Then decide what it becomes.",
   choices:[
     {label:"Claim command openly",detail:"Speak from the Executive balcony",res:{order:5,morale:3},faction:{directorate:4,commons:-2},flag:"claimed"},
     {label:"Promise an inquiry",detail:"The truth, whatever it costs",res:{morale:6,order:-4},faction:{commons:5,rear:5,directorate:-6},flag:"inquiry"},
     {label:"Blame the cold, say nothing",detail:"Let rumour do the work",res:{order:2,morale:-5},faction:{independents:4},flag:"silence"},
   ]},
  objectives:[
    {id:"mara",label:"Meet Chief Engineer Mara Kade in Engineering",check:s=>!!s.flags.talk_mara},
    {id:"rear",label:"Walk to the Rear Compartments and see how they live",check:s=>!!s.flags.visit_rear},
    {id:"loco",label:"Inspect the reactor — act in the Locomotive or repair it",check:s=>!!s.flags.action_loco||!!s.flags.repair_loco},
    {id:"decree",label:"Issue your first decree (Decrees tab)",check:s=>!!s.flags.policy_changed},
  ],
  climax:{kicker:"Chapter I — The Empty Throne",title:"Coolant failure",
   body:"Alarms in three languages. A coolant loop has split above the Executive carriage and superheated steam is hunting for a way out. Mara needs a decision in the next ninety seconds.",
   choices:[
     {label:"Vent it through the Executive salons",detail:"Save the reactor, ruin the palace",res:{heat:-8,morale:4},faction:{directorate:-9,commons:6,rear:5},condAll:-2},
     {label:"Seal the loop and run hot",detail:"Guild heroics, reactor damage",res:{parts:-10},faction:{guild:6},condAll:-5},
     {label:"Evacuate forward, vent aft",detail:"Rear carriages take the steam",res:{morale:-7},pop:-60,faction:{rear:-11,directorate:5}},
   ]}},
{ title:"Chapter II — The Weight of Survival", cap:26,
  intro:{kicker:"Chapter II — The Weight of Survival",title:"The ration queue turns",
   body:"Commons workers have stopped the soup line in protest. Rearborn families were turned away again while the Executive restaurant served a second course. The whole train is watching what you do about hunger.",
   choices:[
     {label:"Equal rations, starting tonight",detail:"One queue, one portion",res:{food:-6,morale:9,order:-3},faction:{commons:10,rear:10,directorate:-10},flag:"equal_rations"},
     {label:"Arrest the organisers",detail:"Security clears the corridor",res:{order:9,morale:-8},faction:{directorate:8,commons:-10,rear:-6},flag:"arrests"},
     {label:"Quietly double the rear ration",detail:"No announcement. Just fuller bowls",res:{food:-8,morale:5},faction:{rear:8,independents:3},flag:"quiet_double"},
   ]},
  objectives:[
    {id:"nia",label:"Talk to Nia Okafor in Residential",check:s=>!!s.flags.talk_nia},
    {id:"sef",label:"Talk to Elder Sef Arslan in the Rear",check:s=>!!s.flags.talk_sef},
    {id:"food",label:"Harvest in Agriculture, or hold Food at 58+",check:s=>!!s.flags.action_agri||s.res.food>=58},
    {id:"med",label:"Visit Medical and see the queue",check:s=>!!s.flags.visit_medical},
  ],
  climax:{kicker:"Chapter II — The Weight of Survival",title:"The strike",
   body:"At shift change, the Commons down tools. Hydroponics, water, furnaces — silent. Nia's demand is written on a ration card and pinned to the coupling door: 'Equal bowls, equal heat, equal doctor. Or no hands.'",
   choices:[
     {label:"Accept the demand in full",detail:"A new social contract, tonight",res:{food:-5,morale:11,order:-4},faction:{commons:12,rear:10,directorate:-12},flag:"contract"},
     {label:"Negotiate: heat and medicine, not food",detail:"Half a loaf, literally",res:{heat:-5,medicine:-5,morale:5},faction:{commons:5,rear:5,directorate:-4}},
     {label:"Conscription and arrests",detail:"The train does not negotiate with hunger",res:{order:8,morale:-10},faction:{directorate:9,commons:-13,rear:-8},flag:"crushed_strike"},
   ]}},
{ title:"Chapter III — The Forbidden Station", cap:39,
  intro:{kicker:"Chapter III — The Forbidden Station",title:"A signal in the white",
   body:"Scouts report a station that is not on any chart — lights burning, a garden under glass, and a signal repeating the Meridian's original mission code. Ilya swears the spur line does not exist. His hands are shaking.",
   choices:[
     {label:"Chart a course toward it",detail:"Prepare the train to slow and look",res:{morale:5,order:-3},faction:{guild:3,independents:5},flag:"toward_station"},
     {label:"Log it and say nothing",detail:"Some doors stay shut",res:{order:4,morale:-4},faction:{directorate:5}},
     {label:"Ask Roxy what she knows",detail:"The Independents always know",res:{parts:-4},faction:{independents:7},flag:"roxy_knows"},
   ]},
  objectives:[
    {id:"roxy",label:"Talk to Roxy Vale in Industrial",check:s=>!!s.flags.talk_roxy},
    {id:"ilya",label:"Talk to Navigator Ilya Sorin in the Locomotive",check:s=>!!s.flags.talk_ilya},
    {id:"parts",label:"Stockpile 35+ parts for whatever waits",check:s=>s.res.parts>=35},
    {id:"tomas",label:"Talk to Archivist Tomas Rey in Executive",check:s=>!!s.flags.talk_tomas},
  ],
  climax:{kicker:"Chapter III — The Forbidden Station",title:"Lights under glass",
   body:s=>s.flags.inquiry
     ?"The station is real, warm, and empty — evacuated in a hurry decades ago. In the signal room, a logbook lies open. The last entry is in the first council's handwriting. Your inquiry has led you here."
     :"The station is real, warm, and empty — evacuated in a hurry decades ago. A garden grows under glass. A signal repeats. Whatever happened here, the council knew.",
   choices:[
     {label:"Send a team inside",detail:"Risk trained people for supplies and answers",res:{food:12,medicine:10,parts:10,morale:5},pop:-14,faction:{guild:4,independents:5},flag:"evidence"},
     {label:"Trade from the platform only",detail:"No one goes inside",res:{food:7,parts:5},faction:{independents:7,directorate:2}},
     {label:"Do not stop. Do not look",detail:"The train has never stopped",res:{order:6,morale:-8},faction:{directorate:7,commons:-6},flag:"looked_away"},
   ]}},
{ title:"Chapter IV — The Great Divide", cap:51,
  intro:{kicker:"Chapter IV — The Great Divide",title:"The train argues with itself",
   body:"Faction leaders openly challenge your authority in the coupling between carriages. Someone has painted a line across the corridor floor. People are choosing sides of it — and watching which side you stand on.",
   choices:[
     {label:"Step over the line, both ways",detail:"Walk the whole train, slowly",res:{morale:6,order:-2},faction:{commons:5,rear:5,directorate:-3}},
     {label:"Have the line scrubbed away",detail:"No symbols. No sides",res:{order:5,morale:-4},faction:{directorate:5,rear:-5}},
     {label:"Paint a second line: a doorway",detail:"Turn the divide into a threshold",res:{morale:8},faction:{independents:4,commons:4,rear:4,directorate:-4},flag:"doorway"},
   ]},
  objectives:[
    {id:"voss",label:"Face Director Helena Voss in Executive",check:s=>!!s.flags.talk_voss},
    {id:"juno",label:"Face Juno Park in the Rear",check:s=>!!s.flags.talk_juno},
    {id:"ally",label:"Win one faction to 65+, or hold every faction at 38+",check:s=>Object.values(s.factions).some(v=>v>=65)||Object.values(s.factions).every(v=>v>=38)},
    {id:"move",label:"Set the Movement decree deliberately",check:s=>!!s.flags.policy_movement},
  ],
  climax:{kicker:"Chapter IV — The Great Divide",title:"Couplings at midnight",
   body:"Security reports tools missing from Engineering. Juno's people are rumoured to be preparing to cut the rear carriages free at the next slow bend — a train of their own, or death in the white. Voss demands arrests before midnight.",
   choices:[
     {label:"Convene a train-wide council",detail:"Every faction gets a seat and a vote",res:{morale:9,order:-5},faction:{commons:10,rear:10,guild:4,directorate:-10},flag:"council"},
     {label:"Seal the couplings, arrest the ringleaders",detail:"One train, by force if needed",res:{order:11,morale:-10},faction:{directorate:10,rear:-13,commons:-8},flag:"sealed"},
     {label:"Give the rear its own power share",detail:"Autonomy inside the train",res:{heat:-6,morale:7},faction:{rear:13,guild:-4,directorate:-7},flag:"autonomy"},
   ]}},
{ title:"Chapter V — The Last Meridian", cap:60,
  intro:{kicker:"Chapter V — The Last Meridian",title:"The terminus that isn't",
   body:s=>s.flags.evidence
     ?"The logbook tells the truth: the loop was never a destination. The Meridian was built to carry a seed vault and a choice — keep circling until the world healed, or stop and plant. The council buried the choice. You dug it up."
     :"The loop ends ahead — or begins again. The original destination was never a place. It was a decision the first council was too afraid to make. Now it is yours.",
   choices:[
     {label:"Tell the whole train the truth",detail:"Whatever it is, it belongs to everyone",res:{morale:7,order:-5},faction:{commons:7,rear:7,directorate:-8},flag:"truth_told"},
     {label:"Tell only the faction leaders",detail:"Prepare them, then the people",res:{order:4,morale:2},faction:{directorate:3,guild:3}},
     {label:"Keep it in the Executive carriage",detail:"Some truths are ballast",res:{order:6,morale:-6},faction:{directorate:7,commons:-5}},
   ]},
  objectives:[
    {id:"leaders",label:"Speak with at least three faction leaders",check:s=>["talk_voss","talk_mara","talk_nia","talk_juno","talk_roxy"].filter(f=>s.flags[f]).length>=3},
    {id:"reactor",label:"Bring the reactor to 55% condition or better",check:s=>s.carriages.find(c=>c.id==="loco")!.condition>=55},
    {id:"spirit",label:"Hold Morale or Order at 55+",check:s=>s.res.morale>=55||s.res.order>=55},
    {id:"exec",label:"Stand in the Executive carriage where the council died",check:s=>!!s.flags.visit_exec},
  ],
  climax:{kicker:"Chapter V — The Last Meridian",title:"The decision",
   body:"Ahead, the loop closes. Behind, thirty years of circling. Every faction waits in the couplings, watching your face. The Meridian will become whatever you say it is — once.",
   final:true,
   choices:[
     {label:"Keep moving — the Eternal Journey",detail:"Survival is purpose enough",res:{order:6},faction:{directorate:6,guild:4},ending:"The Eternal Journey"},
     {label:"Stop and build — the Great Exodus",detail:"Found a settlement in the sheltered valley",res:{morale:10,heat:-8},faction:{commons:8,rear:8},ending:"The Great Exodus"},
     {label:"Hand the train to its people",detail:"The People's Train, governed by all",res:{morale:12,order:-4},faction:{commons:12,rear:12,directorate:-12},ending:"The People's Train"},
     {label:"Open the seed vault — the Hidden Truth",detail:"Plant what the Meridian was built to carry",res:{morale:10},faction:{commons:8,rear:8,guild:6},ending:"The Hidden Truth",lockedFlag:"evidence",lockNote:"Locked — you never learned what the Meridian carries."},
   ]}},
];

const RANDOM_EVENTS:GameEvent[]=[
  {title:"Filtration fault",body:"Brown water in the Commons taps. Kenji says two days to fix properly — or one hour with a bypass that might make people sick.",
   choices:[{label:"Fix it properly",detail:"Ration water meanwhile",res:{water:-9,parts:-4},faction:{guild:4}},
            {label:"Run the bypass",detail:"Fast, and probably fine",res:{medicine:-6,morale:-5},pop:-22,faction:{commons:-5}}]},
  {title:"A child is born in the rear",body:"The first birth in the Rear Compartments this winter. Her family asks for a heating credit they cannot afford.",
   choices:[{label:"Grant it from Executive stores",detail:"Warmth, moved rearward",res:{heat:-5,morale:6},faction:{rear:8,directorate:-3}},
            {label:"The rules are the rules",detail:"Classification determines allocation",res:{order:3,morale:-6},faction:{directorate:4,rear:-8}}]},
  {title:"Smuggler's offer",body:"An Independent fixer can get medicine — real medicine — for parts the Guild will definitely miss.",
   choices:[{label:"Make the trade",detail:"No paperwork, no questions",res:{parts:-8,medicine:12},faction:{independents:7,guild:-4}},
            {label:"Report her to Security",detail:"Order over mercy",res:{order:5,morale:-3},faction:{directorate:4,independents:-8}}]},
  {title:"Whiteout",body:"The storm swallows the track ahead. Sensors are blind. The Guild wants to slow; the Directorate wants the schedule kept.",
   choices:[{label:"Slow to a crawl",detail:"Safe, cold, late",res:{heat:-6},faction:{guild:6,directorate:-3}},
            {label:"Push through at speed",detail:"Trust the rails",condAll:-6,faction:{directorate:5,guild:-6}}]},
  {title:"The restaurant protests",body:"Executive diners refuse to eat while 'their' heat is diverted. A steward has been struck. Cameras caught all of it.",
   choices:[{label:"Publish the footage",detail:"Let the train judge",res:{morale:4,order:-4},faction:{commons:6,directorate:-7}},
            {label:"Suppress it, compensate quietly",detail:"Stability first",res:{food:-5,order:4},faction:{directorate:5,rear:-4}}]},
  {title:"Abandoned freight siding",body:"Rusted wagons beside the line, tarpaulins still tied. Something heavy is under them. The cold out there kills in minutes.",
   choices:[{label:"Send a salvage crew",detail:"Parts, if they come back",res:{parts:14,medicine:-3},pop:-8,faction:{guild:3}},
            {label:"Leave it for the snow",detail:"No one else dies for cargo",res:{morale:3},faction:{commons:3,independents:-4}}]},
  {title:"Fever in the dormitories",body:"Amara wants a quarantine carriage. The only space is Residential — which means displacing four hundred people into the corridors.",
   choices:[{label:"Quarantine properly",detail:"Displace, but contain it",res:{morale:-5,medicine:-5,order:3},faction:{commons:-4}},
            {label:"Treat in place",detail:"No displacement, more risk",res:{medicine:-9},pop:-35,faction:{rear:3}}]},
  {title:"Old songs in the coupling",body:"Rearborn teenagers have started singing the pre-freeze songs where the classes cross. Crowds gather. Security wants them moved on.",
   choices:[{label:"Let them sing",detail:"It costs nothing but control",res:{morale:8,order:-3},faction:{rear:7,commons:5,directorate:-4}},
            {label:"Move them on",detail:"Corridors are for transit",res:{order:4,morale:-5},faction:{directorate:4,rear:-7}}]},
  {title:"The school play",body:"Ana's students have written a play about the founding of the Meridian. In their version, the council shares its soup. The Directorate calls it sedition. The children call it Act Two.",
   choices:[{label:"Attend, front row",detail:"Let the train see you watch",res:{morale:7},faction:{commons:6,rear:5,directorate:-5}},
            {label:"Quietly cancel it",detail:"For the children's own good",res:{order:3,morale:-6},faction:{directorate:4,commons:-6}}]},
  {title:"A wedding across the line",body:"A Guild apprentice and a Rearborn porter want to marry in the coupling between carriages — the one place that belongs to neither class. Both families object. Loudly.",
   choices:[{label:"Officiate it yourself",detail:"Commander as witness",res:{morale:8},faction:{rear:6,guild:4,directorate:-4}},
            {label:"Require classification review",detail:"Procedure exists for a reason",res:{order:3,morale:-5},faction:{directorate:3,rear:-6}}]},
  {title:"Market day",body:"Roxy has declared a market in Industrial: real coffee, printed photographs of trees, a violin with three strings. Security wants it shut down; half the train is already there.",
   choices:[{label:"License the market",detail:"Tax it lightly, enjoy it openly",res:{morale:6,parts:4},faction:{independents:8,directorate:-3}},
            {label:"Shut it down",detail:"Unlicensed trade is theft from the train",res:{order:5,morale:-5},faction:{directorate:4,independents:-8}}]},
  {title:"The mural",body:"Overnight, someone painted the whole side of the Rear carriage interior: a green valley, a river, and the Meridian stopped beside it, doors open. It is beautiful. It is unauthorised.",
   choices:[{label:"Protect the mural",detail:"Post a guard — for the art",res:{morale:7},faction:{rear:8,commons:4,directorate:-4},flag:"mural"},
            {label:"Paint over it",detail:"Hope is not a maintenance schedule",res:{order:3,morale:-7},faction:{directorate:4,rear:-8}}]},
];

/* ================= component ================= */
type EventKind="intro"|"climax"|"random"|"demand";
const CAR_ICON:Record<string,typeof Flame>={
  loco:Flame, exec:Landmark, security:Shield, medical:HeartPulse,
  agri:Wheat, water:Droplets, industrial:Package, engineering:Cog,
  residential:Users, rear:Users,
};
function AssetImg({src,alt,className,fallback}:{src:string;alt:string;className?:string;fallback:ReactNode}){
  const [err,setErr]=useState(false);
  if(err) return <>{fallback}</>;
  return <img src={src} alt={alt} className={className} draggable={false} onError={()=>setErr(true)}/>;
}
export default function App(){
  const g=useRef<GState>(freshState());
  const keys=useRef<Record<string,boolean>>({});
  const sceneHostRef=useRef<HTMLDivElement|null>(null);
  const scene3dRef=useRef<MeridianScene3D|null>(null);
  const promptAnchorRef=useRef<PromptAnchor3D>({x:0,y:0,visible:false,ladderX:0,ladderY:0,ladderVisible:false});
  const [camMode,setCamMode]=useState<CameraMode>("follow");
  const promptBtnRef=useRef<HTMLButtonElement|null>(null);
  const ladderBtnRef=useRef<HTMLButtonElement|null>(null);
  const [,setTick]=useState(0);
  const [event,setEvent]=useState<{ev:GameEvent;kind:EventKind}|null>(null);
  const [dialogue,setDialogue]=useState<{npcId:string;message:string|null}|null>(null);
  const [tab,setTab]=useState<"car"|"passengers"|"story"|"decrees"|"factions">("car");
  const [passengerQuery,setPassengerQuery]=useState("");
  const [passengerCarFilter,setPassengerCarFilter]=useState<string>("all");
  const [flash,setFlash]=useState("");
  const [drawer,setDrawer]=useState(false);
  const [eventMin,setEventMin]=useState(false);
  const [eventBodyOpen,setEventBodyOpen]=useState(false);
  const [autoToast,setAutoToast]=useState("");
  const [landmarkBanner,setLandmarkBanner]=useState<{icon:string;name:string;region:string;landmark:string;tagline:string}|null>(null);
  const [vol,setVol]=useState(sound.volume);
  const [muted,setMuted]=useState(sound.muted);
  const [sandbox,setSandbox]=useState<boolean>(()=>readSandboxPref());
  const sandboxRef=useRef(sandbox); sandboxRef.current=sandbox;
  const eventRef=useRef(event); eventRef.current=event;
  const dialogueRef=useRef(dialogue); dialogueRef.current=dialogue;
  const eventDeadlineRef=useRef<number|null>(null);
  const autoFiredRef=useRef(false);
  const eventLeftRef=useRef(20);
  const applyChoiceRef=useRef<(i:number)=>void>(()=>{});
  const drawerToggleRef=useRef(()=>{});
  const openPassengersRef=useRef(()=>{});
  const toastTimerRef=useRef(0);
  const bannerTimerRef=useRef(0);
  const zoomHoldRef=useRef<number|null>(null);
  const stopZoomHold=useCallback(()=>{
    if(zoomHoldRef.current!==null){
      window.clearInterval(zoomHoldRef.current);
      zoomHoldRef.current=null;
    }
  },[]);
  const startZoomHold=useCallback((dir:-1|1)=>{
    stopZoomHold();
    sound.unlock();
    sound.play("camera");
    scene3dRef.current?.zoomBy(dir);
    zoomHoldRef.current=window.setInterval(()=>{
      scene3dRef.current?.zoomBy(dir);
    },140);
  },[stopZoomHold]);
  useEffect(()=>stopZoomHold,[stopZoomHold]);
  const stageRef=useRef<HTMLDivElement|null>(null);
  drawerToggleRef.current=()=>setDrawer(d=>!d);
  openPassengersRef.current=()=>{
    if(drawer&&tab==="passengers"){ setDrawer(false); }
    else { setTab("passengers"); setDrawer(true); }
  };
  const onSceneClickRef=useRef<(target:ClickTarget3D)=>void>(()=>{});
  const interactLocoObjRef=useRef<(objId:LocoObjectId)=>void>(()=>{});
  const findNearLocoObj=(st:GState)=>{
    const nearCarIdx=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
    if(nearCarIdx!==9) return null;
    const pwx=simToWorldX(st.playerX);
    const baseX=9*CAR_LEN;
    let best:typeof LOCO_INTERACTABLES[number]|null=null;
    let bestD=2.8;
    for(const item of LOCO_INTERACTABLES){
      if(item.floor!==st.floor) continue;
      const d=Math.hypot(baseX+item.localX-pwx,item.localZ-st.playerZ);
      if(d<bestD){ bestD=d; best=item; }
    }
    return best;
  };
  const makeSnapshot=(st:GState):SceneSnapshot=>{
    const nearCarIdx=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
    const nearNpc=st.npcs
      .filter(n=>n.floor===st.floor && Math.hypot(simToWorldX(n.x-st.playerX),n.z-st.playerZ)<2.6)
      .sort((a,b)=>Math.hypot(simToWorldX(a.x-st.playerX),a.z-st.playerZ)-Math.hypot(simToWorldX(b.x-st.playerX),b.z-st.playerZ))[0];
    const nearLoco=findNearLocoObj(st);
    return {
      started:st.started,paused:st.paused,over:st.over,time:st.time,distance:st.distance,weather:st.weather,
      playerX:st.playerX,playerZ:st.playerZ,playerYaw:st.playerYaw,floor:st.floor,walking:st.walking,sprinting:st.sprinting,turning:st.turning,
      climb:st.climb,throttleCur:st.throttleCur,throttleTarget:st.throttle,speedBoost:st.speedBoost,
      headlightMode:st.headlightMode,locoValveSpinT:st.locoValveSpinT,locoHornPullT:st.locoHornPullT,
      locoTannoyT:st.locoTannoyT,locoScanT:st.locoScanT,locoSparkT:st.locoSparkT,
      steamT:st.steamT,muralFlag:!!st.flags.mural,
      nearCarIdx,nearNpcId:nearNpc?.id??null,nearLocoObjId:nearLoco?.id??null,
      turbulenceSeverity:st.turbulence.severity,
      turbulenceIntensity:st.turbulence.intensity,
      turbulenceCause:st.turbulence.causeId,
      totalPower:st.carriages.reduce((a,c)=>a+c.power,0),
      carriages:st.carriages.map(c=>({id:c.id,short:c.short,condition:c.condition,power:c.power,color:c.color,glow:c.glow,upgradesBought:c.upgrades.map(u=>u.bought)})),
      npcs:st.npcs.map(n=>({id:n.id,name:n.name,role:n.role,car:n.car,floor:n.floor,x:n.x,z:n.z,dir:n.dir,pauseT:n.pauseT,phase:n.phase,coat:n.coat,skin:n.skin,hair:n.hair,hairStyle:n.hairStyle,leader:n.leader})),
    };
  };

  const say=(msg:string)=>{ g.current.log=[msg,...g.current.log].slice(0,7); setFlash(msg); };
  const applyRes=(s:GState,r?:Partial<Record<ResKey,number>>)=>{ if(r) for(const k in r) s.res[k as ResKey]=clamp(s.res[k as ResKey]+(r[k as ResKey]||0)); };
  const applyFaction=(s:GState,r?:Partial<Record<FactionKey,number>>)=>{ if(r) for(const k in r) s.factions[k as FactionKey]=clamp(s.factions[k as FactionKey]+(r[k as FactionKey]||0)); };

  const triggerTurbulence=(
    st:GState,
    forcedSeverity?:"mild"|"severe",
    forcedCause?:TurbulenceCauseId
  )=>{
    const roll=rollTurbulenceEvent(st.weather,getTrackHud().label,forcedSeverity,forcedCause);
    st.turbulence.severity=roll.severity;
    st.turbulence.causeId=roll.causeId;
    st.turbulence.causeLabel=roll.causeLabel;
    st.turbulence.duration=roll.duration;
    st.turbulence.timeLeft=roll.duration;
    st.turbulence.intensity=0.25;
    st.turbulence.emergencyLock=roll.severity==="severe";
    if(!sandboxRef.current){
      st.carriages.forEach(c=>{ c.condition=clamp(c.condition-roll.wearHit); });
      st.res.morale=clamp(st.res.morale-roll.moraleHit);
    }
    if(roll.severity==="severe"){
      if(st.throttle>0) st.resumeThrottle=st.throttle;
      st.throttle=0;
      st.stopLeft=Math.max(st.stopLeft,22);
      sound.play("turbulenceSevere");
    } else {
      sound.play("turbulenceMild");
    }
    say(roll.headline);
    setTick(t=>t+1);
  };

  const raiseEvent=useCallback((ev:GameEvent, kind:EventKind)=>{
    autoFiredRef.current=false;
    eventDeadlineRef.current=performance.now()+20000;
    eventLeftRef.current=20;
    setEvent({ev, kind});
    setEventBodyOpen(false);
    sound.unlock();
    sound.play("alert");
  },[]);

  const openChapterEvent=useCallback((idx:number,kind:EventKind)=>{
    const s=g.current; s.phase=kind==="intro"?"intro":"climax";
    if(kind==="climax") sound.play("chapter");
    raiseEvent(kind==="intro"?CHAPTERS[idx].intro:CHAPTERS[idx].climax, kind);
  },[raiseEvent]);

  const applyChoice=useCallback((idx:number)=>{
    const cur=eventRef.current; if(!cur) return;
    const s=g.current; const c=cur.ev.choices[idx];
    if(!c || (c.lockedFlag && !s.flags[c.lockedFlag])) return;
    eventDeadlineRef.current=null;
    autoFiredRef.current=true;
    applyRes(s,c.res); applyFaction(s,c.faction);
    sound.play("confirm");
    if(c.pop) s.pop=Math.max(0,s.pop+c.pop);
    if(c.condAll) s.carriages.forEach(car=>car.condition=clamp(car.condition+(c.condAll||0)));
    if(c.flag) s.flags[c.flag]=true;
    say(`“${c.label}” — the train feels it.`);
    if(cur.ev.final){
      let ending=c.ending||"The Eternal Journey";
      if(ending==="The Eternal Journey" && s.res.order>=68 && s.factions.directorate>=62) ending="The Iron Order";
      if(ending==="The People's Train" && s.factions.rear<30) ending="The Broken Meridian";
      if(sandboxRef.current){
        s.phase="done"; setEvent(null);
        say("The decision is made — but in Sandbox the Meridian keeps rolling.");
      } else { s.ending=ending; s.over="ending"; s.phase="done"; setEvent(null); }
    } else if(cur.kind==="intro"){
      s.phase="objectives"; setEvent(null);
      say(`${CHAPTERS[s.chapterIdx].title} — objectives in the Story tab.`);
    } else if(cur.kind==="climax"){
      s.chapterIdx++; setEvent(null);
      sound.play("chapter");
      if(s.chapterIdx<5) setTimeout(()=>openChapterEvent(s.chapterIdx,"intro"),60);
    } else setEvent(null);
    setTick(t=>t+1);
  },[openChapterEvent]);
  applyChoiceRef.current=applyChoice;

  /* ---------- simulation + 3D render loop ---------- */
  useEffect(()=>{
    const host=sceneHostRef.current;
    if(!host) return;
    const engine=new MeridianScene3D(host,makeSnapshot(g.current),CARRIAGE_ORDER,CAR_CROWD,{
      onSceneClick:(target)=>onSceneClickRef.current(target),
      onCameraModeChange:(m)=>setCamMode(m),
      onDoorEvent:(open)=>sound.play(open?"doorOpen":"doorClose"),
    });
    scene3dRef.current=engine;
    let raf=0,last=performance.now(),lastRender=0,uiAcc=0,lastCar=-1;
    let prevBiomeId=getBiomeHud().id, prevBrownout=false;
    const loop=(now:number)=>{
      raf=requestAnimationFrame(loop);
      const dt=Math.min(0.05,(now-last)/1000); last=now;
      const s=g.current;
      let paceNow=0;
      if(s.started && !s.paused && !s.over && eventRef.current && eventDeadlineRef.current!=null){
        const left=Math.max(0,(eventDeadlineRef.current-now)/1000);
        eventLeftRef.current=left;
        if(left<=0 && !autoFiredRef.current){
          autoFiredRef.current=true;
          eventDeadlineRef.current=null;
          const ev=eventRef.current.ev;
          let idx=ev.choices.findIndex(c=>!(c.lockedFlag && !s.flags[c.lockedFlag]));
          if(idx<0) idx=0;
          const label=ev.choices[idx]?.label??"the default";
          applyChoiceRef.current(idx);
          setAutoToast(`Auto-resolved “${label}” — the default choice.`);
          window.clearTimeout(toastTimerRef.current);
          toastTimerRef.current=window.setTimeout(()=>setAutoToast(""),3400);
        }
      }
      const dialogueBusy=!!dialogueRef.current;
      if(s.started && !s.paused && !s.over && !dialogueBusy){
        s.time+=dt;
        if(s.locoValveSpinT>0) s.locoValveSpinT=Math.max(0,s.locoValveSpinT-dt);
        if(s.locoValveCd>0) s.locoValveCd=Math.max(0,s.locoValveCd-dt);
        if(s.locoHornPullT>0) s.locoHornPullT=Math.max(0,s.locoHornPullT-dt);
        if(s.locoTannoyT>0) s.locoTannoyT=Math.max(0,s.locoTannoyT-dt);
        if(s.locoTannoyCd>0) s.locoTannoyCd=Math.max(0,s.locoTannoyCd-dt);
        if(s.locoScanT>0) s.locoScanT=Math.max(0,s.locoScanT-dt);
        if(s.locoSparkT>0) s.locoSparkT=Math.max(0,s.locoSparkT-dt);
        /* 3D movement (follow mode steers + auto-follows; exterior/cutaway stay camera-relative) */
        const isFollow=engine.getCameraMode()==="follow";
        const fwdIn=(keys.current["w"]||keys.current["arrowup"]||keys.current["fwd"]?1:0)-(keys.current["s"]||keys.current["arrowdown"]||keys.current["back"]?1:0);
        const rightIn=(keys.current["d"]||keys.current["arrowright"]||keys.current["right"]?1:0)-(keys.current["a"]||keys.current["arrowleft"]||keys.current["left"]?1:0);
        const sprint=!!(keys.current["shift"]||keys.current["run"]);
        const hasManual=fwdIn!==0||rightIn!==0;
        if(hasManual){
          s.targetX=null; s.targetZ=null; s.targetFloor=null; s.pendingClimb=null; s.pendingNpcId=null; s.pendingLocoObjId=null;
        }
        let vx=0, vz=0, turning=false;
        if(!s.climb){
          if(hasManual && isFollow){
            if(rightIn!==0){
              const turnRate=fwdIn!==0?2.15:2.55;
              s.playerYaw=wrapAngle(s.playerYaw+rightIn*turnRate*dt);
              s.facing=Math.cos(s.playerYaw)>=0?1:-1;
              turning=true;
              engine.clearManualOrbit();
            }
            if(fwdIn>0){
              if(rightIn===0 && engine.isManualOrbitActive()){
                s.playerYaw=wrapAngle(s.playerYaw+wrapAngle(engine.getCameraYaw()-s.playerYaw)*Math.min(1,dt*10));
              }
              vx=Math.cos(s.playerYaw);
              vz=Math.sin(s.playerYaw);
            } else if(fwdIn<0){
              vx=-Math.cos(s.playerYaw)*0.72;
              vz=-Math.sin(s.playerYaw)*0.72;
            }
          } else if(hasManual){
            const yaw=engine.getCameraYaw();
            vx=Math.cos(yaw)*fwdIn - Math.sin(yaw)*rightIn;
            vz=Math.sin(yaw)*fwdIn + Math.cos(yaw)*rightIn;
            const len=Math.hypot(vx,vz)||1;
            vx/=len; vz/=len;
          } else if(s.pendingClimb!==null){
            const curCar=clamp(Math.floor(s.playerX/CAR_W),0,s.carriages.length-1);
            const lxW=ladderWorldX(curCar);
            const dx=lxW-simToWorldX(s.playerX);
            const dz=(LADDER_Z+0.28)-s.playerZ;
            const dist=Math.hypot(dx,dz);
            if(dist<0.65){
              const toFloor=s.pendingClimb;
              s.pendingClimb=null;
              if(s.floor!==toFloor){ s.climb={from:s.floor,to:toFloor,t:0,x:worldToSimX(lxW)}; }
            } else {
              vx=dx/dist; vz=dz/dist;
            }
          } else if(s.targetFloor!==null && s.targetFloor!==s.floor){
            s.pendingClimb=s.targetFloor;
          } else if(s.targetX!==null){
            if(s.pendingNpcId){
              const targetNpc=s.npcs.find(n=>n.id===s.pendingNpcId);
              if(targetNpc){
                s.targetX=targetNpc.x;
                s.targetZ=targetNpc.z;
                s.targetFloor=targetNpc.floor;
                if(targetNpc.floor!==s.floor){
                  s.pendingClimb=targetNpc.floor;
                }
              } else {
                s.pendingNpcId=null;
              }
            }
            const txW=simToWorldX(s.targetX);
            const tzW=s.targetZ!==null?s.targetZ:0;
            const dx=txW-simToWorldX(s.playerX);
            const dz=tzW-s.playerZ;
            const dist=Math.hypot(dx,dz);
            const stopDist=s.pendingNpcId?1.45:s.pendingLocoObjId?0.75:0.35;
            if(dist<stopDist){
              const pending=s.pendingNpcId;
              const pendingLoco=s.pendingLocoObjId;
              s.targetX=null; s.targetZ=null; s.targetFloor=null; s.pendingNpcId=null; s.pendingLocoObjId=null;
              if(pending){
                const npc=s.npcs.find(n=>n.id===pending && n.floor===s.floor);
                if(npc){ openDialogue(npc); }
              } else if(pendingLoco){
                interactLocoObjRef.current(pendingLoco);
              }
            } else {
              vx=dx/dist; vz=dz/dist;
            }
          }
        }
        const moving=(Math.abs(vx)>0.01||Math.abs(vz)>0.01) && !s.climb;
        s.walking=moving;
        s.sprinting=moving && sprint;
        s.turning=turning && !s.climb;
        if(moving){
          const speedMps=sprint?7.6:4.8;
          let wx=simToWorldX(s.playerX)+vx*speedMps*dt;
          let wz=s.playerZ+vz*speedMps*dt;
          const maxWorldX=CAR_LEN*s.carriages.length-3.7; // stop cleanly in front of locomotive cockpit helm
          wx=clamp(wx,0.85,maxWorldX);
          const localX=((wx%CAR_LEN)+CAR_LEN)%CAR_LEN;
          const nearDoor=localX<0.75 || localX>CAR_LEN-0.75;
          wz=clamp(wz,-WALK_HALF_Z,WALK_HALF_Z);
          if(nearDoor){ wz=clamp(wz,-(DOOR_HALF_Z-0.15),DOOR_HALF_Z-0.15); }
          s.playerX=worldToSimX(wx);
          s.playerZ=wz;
          if(!(isFollow && hasManual)){
            const targetYaw=Math.atan2(vz,vx);
            const diff=wrapAngle(targetYaw-s.playerYaw);
            s.playerYaw=wrapAngle(s.playerYaw+diff*Math.min(1,dt*12));
          }
          s.facing=Math.cos(s.playerYaw)>=0?1:-1;
        }
        if(s.climb){
          s.climb.t+=dt/0.52;
          s.playerX+=(s.climb.x-s.playerX)*Math.min(1,dt*10);
          s.playerZ+=((LADDER_Z+0.34)-s.playerZ)*Math.min(1,dt*10);
          if(s.climb.t>=1){
            s.floor=s.climb.to; s.climb=null;
            s.playerZ=Math.max(-WALK_HALF_Z,Math.min(WALK_HALF_Z,s.playerZ+0.38));
          }
        }
        const nearI=clamp(Math.floor(s.playerX/CAR_W),0,s.carriages.length-1);
        if(lastCar>=0 && lastCar!==nearI) sound.play("couple");
        lastCar=nearI;
        s.flags[`visit_${s.carriages[nearI].id}`]=true;
        /* npcs wander */
        for(const n of s.npcs){
          if(n.pauseT>0){ n.pauseT-=dt; continue; }
          const ci=s.carriages.findIndex(c=>c.id===n.car);
          const lo=ci*CAR_W+44, hi=n.car==="loco"?ci*CAR_W+CAR_W*0.60:(ci+1)*CAR_W-44;
          n.x+=n.dir*26*dt; n.phase+=dt*7;
          if(n.x<lo){n.x=lo;n.dir=1;n.pauseT=1+Math.random()*2.5;}
          if(n.x>hi){n.x=hi;n.dir=-1;n.pauseT=1+Math.random()*2.5;}
          if(Math.random()<dt*0.08) n.pauseT=1+Math.random()*3;
        }
        /* dynamic continent-aware weather */
        s.weatherT-=dt;
        if(s.weatherT<=0){
          const curCont=CONTINENTS[getBiomeHud().id].config;
          const nextW=rollDynamicWeather(curCont,s.weather);
          s.weather=nextW.id;
          s.weatherState=nextW;
          s.weatherT=32+Math.random()*26;
          sound.playWeather(nextW.id);
          say(nextW.forecast);
        }
        if(s.policyCd>0) s.policyCd-=dt;
        /* systems */
        const car=(id:string)=>s.carriages.find(c=>c.id===id)!;
        const totalPower=s.carriages.reduce((a,c)=>a+c.power,0);
        const brownout=totalPower>16 && !sandboxRef.current;
        const labourMult=s.policies.labour==="conscription"?1.16:s.policies.labour==="rest"?0.88:1;
        const eff=(c:Carriage)=>(c.power===0?0.15:c.power===1?0.6:c.power===2?1:1.35)*(0.35+c.condition/130)*(brownout?0.65:1)*labourMult*getCarCrewStats(s.npcs,c.id).mult;
        const execDelta=getCarCrewStats(s.npcs,"exec").delta;
        const homeDelta=getCarCrewStats(s.npcs,"residential").delta;
        const rearDelta=getCarCrewStats(s.npcs,"rear").delta;
        const engDelta=getCarCrewStats(s.npcs,"engineering").delta;
        const up=(id:string,i:number)=>car(id).upgrades[i].bought&&car(id).power>0?1:0;
        const loco=car("loco");
        const weatherSpeed=s.weatherState.speedMult;
        /* throttle: smooth ease toward the target multiplier (faster emergency brake dump on severe turbulence) */
        if(s.throttle===0 && s.stopLeft>0){
          s.stopLeft-=dt;
          if(s.stopLeft<=0){
            s.stopLeft=0; s.throttle=s.resumeThrottle>0?s.resumeThrottle:1;
            say(`Auto-resume — the Meridian rolls again at ${s.throttle===1?"cruise":s.throttle<1?"slow":"fast"}.`);
          }
        }
        const turb=s.turbulence;
        if(turb.severity!=="none"){
          turb.timeLeft=Math.max(0,turb.timeLeft-dt);
          const elapsed=turb.duration-turb.timeLeft;
          const attack=Math.min(1,elapsed/0.7);
          const release=Math.min(1,turb.timeLeft/1.4);
          turb.intensity=Math.max(0,Math.min(1,Math.min(attack,release)));
          if(turb.timeLeft<=0){
            const wasSevere=turb.severity==="severe";
            turb.severity="none";
            turb.causeId=null;
            turb.causeLabel="";
            turb.intensity=0;
            turb.emergencyLock=false;
            turb.nextIn=26+Math.random()*28;
            if(wasSevere) say("Turbulence cleared — brakes unlocked. You may resume throttle.");
          }
        } else if(s.throttleCur>0.08){
          turb.nextIn-=dt;
          if(turb.nextIn<=0){
            triggerTurbulence(s);
          }
        }
        const gap=s.throttle-s.throttleCur;
        const brakeRate=turb.severity==="severe"&&s.throttle===0?2.8:0.9;
        s.throttleCur+=gap*(1-Math.exp(-dt*brakeRate));
        if(Math.abs(s.throttle-s.throttleCur)<0.004) s.throttleCur=s.throttle;
        s.steamT+=dt*s.throttleCur;
        /* stopped in normal mode: everyone loses 10% health per minute */
        if(s.throttle===0 && !sandboxRef.current){
          s.health=clamp(s.health-dt*STOP_HEALTH_DRAIN_PER_SEC);
        }
        const mildTurbDrag=turb.severity==="mild"?1-0.14*turb.intensity:1;
        const speed=(0.075+0.115*eff(loco))*(s.speedBoost>0?1.7:1)*weatherSpeed*(1+0.12*up("loco",1))*s.throttleCur*mildTurbDrag;
        s.pace=speed; paceNow=speed;
        s.distance+=speed*dt;
        s.day=1+Math.floor(s.distance/6);
        if(s.speedBoost>0)s.speedBoost-=dt;
        const rationFood=s.policies.ration==="austerity"?0.07:s.policies.ration==="equal"?-0.05:0;
        s.res.food=clamp(s.res.food+(0.68*eff(car("agri"))*(1+0.3*up("agri",0)+0.2*up("agri",1))-0.62+rationFood)*dt);
        s.res.water=clamp(s.res.water+(0.66*eff(car("water"))*(1+0.3*up("water",0)+0.2*up("water",1))-0.55)*dt);
        const coldDrain=s.weatherState.heatDrain;
        s.res.heat=clamp(s.res.heat+(0.50*eff(loco)+0.15*eff(car("engineering"))+0.10*up("loco",0)+0.06*up("rear",0)-0.68-coldDrain)*dt);
        s.res.medicine=clamp(s.res.medicine+(0.18*eff(car("medical"))*(1+0.6*up("medical",0))-0.16)*dt);
        s.res.parts=clamp(s.res.parts+(0.38*eff(car("industrial"))*(1+0.3*up("industrial",0)+0.2*up("industrial",1))-0.14)*dt);
        const avgFaction=Object.values(s.factions).reduce((a,b)=>a+b,0)/5;
        const shortage=(s.res.food<25?1:0)+(s.res.water<25?1:0)+(s.res.heat<25?1:0);
        const policyMorale=(s.policies.ration==="equal"?0.035:s.policies.ration==="austerity"?-0.045:0)
          +(s.policies.movement==="open"?0.03:s.policies.movement==="curfew"?-0.035:0)
          +(s.policies.labour==="rest"?0.035:s.policies.labour==="conscription"?-0.04:0)
          +0.02*up("residential",0)+0.015*up("rear",1)+0.015*up("agri",1)
          +homeDelta*0.014+rearDelta*0.01+execDelta*0.005+s.weatherState.moraleDelta;
        s.res.morale=clamp(s.res.morale+((avgFaction-50)*0.006-shortage*0.16+policyMorale)*dt);
        const policyOrder=(s.policies.movement==="curfew"?0.04:s.policies.movement==="open"?-0.03:0)
          +0.02*up("exec",0)+0.015*up("security",0)+0.015*up("exec",1)
          +execDelta*0.014;
        s.res.order=clamp(s.res.order+((s.res.morale-48)*0.008+0.18*eff(car("security"))-0.16+policyOrder)*dt);
        /* faction drift from decrees */
        const drift:Partial<Record<FactionKey,number>>={};
        const add=(k:FactionKey,v:number)=>{drift[k]=(drift[k]||0)+v;};
        if(s.policies.ration==="equal"){add("commons",0.02);add("rear",0.02);add("directorate",-0.015);}
        if(s.policies.ration==="austerity"){add("commons",-0.015);add("rear",-0.015);}
        if(s.policies.movement==="open"){add("rear",0.015);add("directorate",-0.01);}
        if(s.policies.movement==="curfew"){add("directorate",0.015);add("rear",-0.02);}
        if(s.policies.labour==="conscription"){add("commons",-0.02);add("guild",0.01);}
        if(s.policies.labour==="rest"){add("commons",0.015);}
        if(rearDelta>0){add("rear",rearDelta*0.008);}
        for(const k in drift) s.factions[k as FactionKey]=clamp(s.factions[k as FactionKey]+(drift[k as FactionKey]||0)*dt);
        /* wear */
        const wearMult=clamp(1-0.35*up("engineering",0)-Math.max(0,engDelta)*0.06,0.45,1.2)*s.weatherState.wearMult;
        s.carriages.forEach(c=>{ c.condition=clamp(c.condition-dt*(0.025+c.power*0.013)*wearMult*(c.id==="loco"&&c.upgrades[1].bought?0.6:1)); });
        if(s.res.food<=1||s.res.water<=1||s.res.heat<=1) s.pop=Math.max(0,s.pop-dt*14);
        else if(s.res.morale>55&&s.res.food>40) s.pop=Math.min(8600,s.pop+dt*1.2);
        if(sandboxRef.current){ applySandboxSustain(s,dt); s.over=null; }
        else if(loco.condition<=1) s.over="The reactor failed. The Meridian slowed, shuddered, and stopped — and the cold came in through every seam.";
        else if(s.pop<5200) s.over="Too many bunks stand empty. There are no longer enough hands to run a civilisation, only enough to mourn one.";
        else if(s.res.order<=1) s.over="The couplings were cut in the night. By dawn the Meridian was three trains, then none.";
        else if(s.res.morale<=1) s.over="No one reported for their shift. Then no one reported for anything. A train of 8,000 people, silent.";
        else if(s.health<=0) s.over="The Meridian stood still too long. The cold came through the hull, and one by one the people aboard stopped waking.";
        /* story progression — hold a new card until the floating one clears */
        if(!s.over && !eventRef.current && s.phase==="objectives"){
          const ch=CHAPTERS[s.chapterIdx];
          if(ch.objectives.every(o=>o.check(s))){
            s.res.morale=clamp(s.res.morale+4);
            say("Objectives complete. The chapter turns.");
            openChapterEvent(s.chapterIdx,"climax");
          } else if(!sandboxRef.current && s.distance>=ch.cap){
            say("Time runs out. The chapter decides without you being ready.");
            openChapterEvent(s.chapterIdx,"climax");
          }
        }
        /* random / continent-driven / demand events */
        if(!s.over && !eventRef.current && s.phase==="objectives" && !sandboxRef.current){
          s.nextEventIn-=dt;
          if(s.nextEventIn<=0){
            s.nextEventIn=46+Math.random()*30;
            const hostile=FACTIONS.filter(f=>s.factions[f.key]<32);
            if(hostile.length && Math.random()<0.42){
              const f=hostile[Math.floor(Math.random()*hostile.length)];
              raiseEvent({
                kicker:"A demand arrives",title:`${f.name} demand an audience`,
                body:`${f.leader} waits in the coupling with a written list. ${f.note} Their patience is not on the list.`,
                choices:[
                  {label:"Meet the demand",detail:"Concessions, supplies, respect",res:{food:-5,heat:-4,morale:4},faction:{[f.key]:12} as Partial<Record<FactionKey,number>>},
                  {label:"Promise, vaguely",detail:"Words are cheaper than soup",res:{order:-2},faction:{[f.key]:3} as Partial<Record<FactionKey,number>>},
                  {label:"Refuse, publicly",detail:"No faction dictates to command",res:{order:5,morale:-4},faction:{[f.key]:-9,directorate:3} as Partial<Record<FactionKey,number>>},
                ]},"demand");
            } else if(Math.random()<0.72){
              const curCont=CONTINENTS[getBiomeHud().id].config;
              const lowEntry=(Object.entries(s.res) as [ResKey,number][]).sort((a,b)=>a[1]-b[1])[0];
              const worstCar=s.carriages.slice().sort((a,b)=>a.condition-b.condition)[0];
              const hFac=hostile[0];
              const dyn=generateDynamicEvent({
                continent:curCont,
                weather:s.weatherState,
                lowestRes:lowEntry?lowEntry[0]:"heat",
                worstCarName:worstCar?worstCar.name:"the hull",
                hostileFaction:hFac?{key:hFac.key,name:hFac.name,leader:hFac.leader}:undefined,
                seenSeedIds:s.seenEventSeeds,
              });
              raiseEvent(dyn.ev,"random");
            } else {
              raiseEvent(RANDOM_EVENTS[Math.floor(Math.random()*RANDOM_EVENTS.length)],"random");
            }
          }
        }
        uiAcc+=dt;
        if(uiAcc>0.15){uiAcc=0;setTick(t=>t+1);}
      }
      const runningNow=s.started && !s.paused && !s.over && !dialogueBusy;
      const biomeHudNow=getBiomeHud();
      const biomeIdNow=biomeHudNow.id;
      const brownoutNow=s.carriages.reduce((a,c)=>a+c.power,0)>16 && !sandboxRef.current;
      if(s.started && biomeIdNow!==prevBiomeId){
        sound.play("biome");
        const cfg=CONTINENTS[biomeIdNow].config;
        const contWeather=rollDynamicWeather(cfg,s.weather);
        s.weather=contWeather.id;
        s.weatherState=contWeather;
        s.weatherT=30+Math.random()*24;
        setLandmarkBanner({
          icon:cfg.icon,
          name:cfg.name,
          region:cfg.region,
          landmark:cfg.landmarkName,
          tagline:cfg.landmarkTagline,
        });
        window.clearTimeout(bannerTimerRef.current);
        bannerTimerRef.current=window.setTimeout(()=>setLandmarkBanner(null),6200);
        say(`Entering ${cfg.name} — Landmark: ${cfg.landmarkName} (${contWeather.label}, ${contWeather.tempC}°C).`);
        setTick(t=>t+1);
      }
      if(runningNow && brownoutNow && !prevBrownout) sound.play("brownout");
      prevBiomeId=biomeIdNow; prevBrownout=brownoutNow;
      const activeCarId=s.carriages[clamp(Math.floor(s.playerX/CAR_W),0,s.carriages.length-1)]?.id;
      sound.sync(dt,{
        running:runningNow,
        pace:runningNow ? paceNow : 0,
        walking:s.walking && runningNow,
        sprinting:s.sprinting,
        climbing:!!s.climb,
        carriageId:activeCarId,
        weather:s.weather,
        biomeId:biomeIdNow,
        cameraMode:engine.getCameraMode(),
        brownout:brownoutNow,
        turbulence:runningNow ? s.turbulence.intensity : 0,
      });
      if(s.paused && now-lastRender<160) return;
      lastRender=now;
      const anchor=engine.renderFrame(makeSnapshot(s),dt);
      promptAnchorRef.current=anchor;
      const pb=promptBtnRef.current;
      if(pb){
        if(anchor.visible&&s.started&&!s.over){
          const sw=stageRef.current?.clientWidth||window.innerWidth;
          const sh=stageRef.current?.clientHeight||window.innerHeight;
          pb.style.display="";
          pb.style.left=`${clamp(anchor.x,96,Math.max(96,sw-96))}px`;
          pb.style.top=`${clamp(anchor.y-18,74,Math.max(74,sh-96))}px`;
        } else {
          pb.style.display="none";
        }
      }
      const lb=ladderBtnRef.current;
      if(lb){
        if(anchor.ladderVisible&&s.started&&!s.over){
          const sw=stageRef.current?.clientWidth||window.innerWidth;
          const sh=stageRef.current?.clientHeight||window.innerHeight;
          lb.style.display="";
          lb.style.left=`${clamp(anchor.ladderX,90,Math.max(90,sw-90))}px`;
          lb.style.top=`${clamp(anchor.ladderY,74,Math.max(74,sh-96))}px`;
        } else {
          lb.style.display="none";
        }
      }
    };
    raf=requestAnimationFrame(loop);
    (window as unknown as {
      __meridianTriggerTurbulence?: (sev?:"mild"|"severe", cause?:TurbulenceCauseId)=>void;
    }).__meridianTriggerTurbulence=(sev,cause)=>{
      sound.unlock();
      triggerTurbulence(g.current,sev,cause);
    };
    return ()=>{
      cancelAnimationFrame(raf);
      delete (window as unknown as {__meridianTriggerTurbulence?:unknown}).__meridianTriggerTurbulence;
      engine.dispose();
      scene3dRef.current=null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[]);

  /* keyboard */
  useEffect(()=>{
    const arm=()=>sound.unlock();
    const down=(e:KeyboardEvent)=>{
      const k=e.key.toLowerCase();
      sound.unlock();
      const tag=(e.target as HTMLElement|null)?.tagName;
      if(tag==="INPUT"||tag==="TEXTAREA"||tag==="SELECT") return;
      keys.current[k]=true;
      if(["arrowleft","arrowright","arrowup","arrowdown"," ","tab"].includes(k)) e.preventDefault();
      if(k==="tab"){ sound.play("drawer"); drawerToggleRef.current(); return; }
      if(k==="p"){ sound.play("drawer"); openPassengersRef.current(); return; }
      if(k==="b"){ sound.play("biome"); cycleBiome(); setTick(t=>t+1); return; }
      if(k==="t"){
        sound.play("biome");
        const next=cycleTrackSegment();
        setFlash(`${next.icon} ${next.label} — ${next.tagline}`);
        setTick(t=>t+1);
        return;
      }
      if(k==="+"||k==="="){ sound.play("camera"); scene3dRef.current?.zoomIn(); return; }
      if(k==="-"||k==="_"){ sound.play("camera"); scene3dRef.current?.zoomOut(); return; }
      if(k==="v"){
        sound.play("camera");
        const next=scene3dRef.current?.cycleCameraMode();
        if(next){
          const label=next==="follow"?"3rd-Person View":next==="exterior"?"Exterior 3D View":next==="cutaway"?"3D Cutaway View":"Full Train Exterior";
          setFlash(`Camera: ${label}`);
        }
        return;
      }
      if(eventRef.current && ["1","2","3","4"].includes(k)){
        applyChoiceRef.current(Number(k)-1);
        return;
      }
      if(k==="e") doInteract();
      if(k===" ") tryClimb(g.current.floor===0?1:0);
    };
    const up=(e:KeyboardEvent)=>{ keys.current[e.key.toLowerCase()]=false; };
    window.addEventListener("keydown",down); window.addEventListener("keyup",up);
    window.addEventListener("pointerdown",arm);
    return ()=>{
      window.removeEventListener("keydown",down); window.removeEventListener("keyup",up);
      window.removeEventListener("pointerdown",arm);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[]);

  const s=g.current;
  const nearIdx=clamp(Math.floor(s.playerX/CAR_W),0,s.carriages.length-1);
  const near=s.carriages[nearIdx];
  const totalPower=s.carriages.reduce((a,c)=>a+c.power,0);
  const ladderX=nearIdx*CAR_W+ladderFx(nearIdx)*CAR_W;
  const nearLadder=Math.hypot(simToWorldX(s.playerX-ladderX),s.playerZ-LADDER_Z)<1.75 && !s.climb;
  const nearNpc=s.npcs
    .filter(n=>n.floor===s.floor && Math.hypot(simToWorldX(n.x-s.playerX),n.z-s.playerZ)<2.6)
    .sort((a,b)=>Math.hypot(simToWorldX(a.x-s.playerX),a.z-s.playerZ)-Math.hypot(simToWorldX(b.x-s.playerX),b.z-s.playerZ))[0];
  const nearLocoObj=findNearLocoObj(s);
  const dNearNpc=nearNpc?Math.hypot(simToWorldX(nearNpc.x-s.playerX),nearNpc.z-s.playerZ):Infinity;
  const dNearLoco=nearLocoObj?Math.hypot(9*CAR_LEN+nearLocoObj.localX-simToWorldX(s.playerX),nearLocoObj.localZ-s.playerZ):Infinity;
  const activePromptLocoObj=nearLocoObj&&dNearLoco<=dNearNpc?nearLocoObj:null;
  const chapter=CHAPTERS[Math.min(s.chapterIdx,4)];
  const objectivesDone=chapter.objectives.filter(o=>o.check(s)).length;

  function interactLocoObj(objId:LocoObjectId){
    const st=g.current;
    if(!st.started||st.over||dialogueRef.current) return;
    const loco=st.carriages.find(c=>c.id==="loco");
    if(!loco) return;
    switch(objId){
      case "reactor_overdrive":
        runAction(loco);
        if(st.speedBoost>0) sound.play("horn");
        return;
      case "coolant_valve": {
        if(st.locoValveCd>0){
          sound.play("deny");
          say(`Cryo-coolant manifold recharging (${Math.ceil(st.locoValveCd)}s).`);
          setTick(t=>t+1);
          return;
        }
        if(st.res.water<2 && !sandboxRef.current){
          sound.play("deny");
          say("Coolant flush requires 2 water.");
          setTick(t=>t+1);
          return;
        }
        if(!sandboxRef.current) st.res.water=clamp(st.res.water-2);
        st.locoValveSpinT=2.6;
        st.locoValveCd=12;
        loco.condition=clamp(loco.condition+6);
        st.res.heat=clamp(st.res.heat+4);
        st.flags.action_loco=true;
        st.counters.actions++;
        sound.play("steam");
        sound.play("repair");
        say("Cryo-coolant flushed — reactor stabilized (+6% core, +4 heat).");
        setTick(t=>t+1);
        return;
      }
      case "breaker_panel": {
        const tp=st.carriages.reduce((a,c)=>a+c.power,0);
        if(tp>16 && !sandboxRef.current){
          let excess=tp-16;
          for(let i=0;i<st.carriages.length && excess>0;i++){
            const c=st.carriages[i];
            if(c.id==="loco"||c.power<=0) continue;
            const take=Math.min(c.power,excess);
            c.power-=take; excess-=take;
          }
          sound.play("power");
          say("Master Breakers tripped — shed excess load down to 16/16.");
        } else {
          sound.play("power");
          sound.play("drawer");
          setTab("car");
          setDrawer(true);
          say("Grid Master Breakers — allocate power across the train.");
        }
        setTick(t=>t+1);
        return;
      }
      case "diagnostic_bench": {
        st.locoScanT=3.2;
        sound.play("confirm");
        if(loco.condition<95 && (st.res.parts>=4 || sandboxRef.current)){
          if(!sandboxRef.current) st.res.parts-=4;
          loco.condition=clamp(loco.condition+8);
          st.flags.repair_loco=true;
          st.counters.repairs++;
          say(`50 Hz Core tuned (+8% integrity) — now ${Math.round(loco.condition)}%.`);
        } else {
          const hz=loco.condition<50?"47.2–52.8 Hz (DRIFT)":"50.0 Hz (NOMINAL)";
          const tp=st.carriages.reduce((a,c)=>a+c.power,0);
          say(`Diagnostics: ${hz} · Core ${Math.round(loco.condition)}% · Load ${tp}/16 · ${Math.round((st.pace||0)*3600)} km/h.`);
        }
        setTick(t=>t+1);
        return;
      }
      case "work_bench": {
        const before=loco.condition;
        repair(loco);
        if(loco.condition>before) st.locoSparkT=1.8;
        return;
      }
      case "throttle_quadrant": {
        const seq=[0,0.45,1,1.65];
        const curIdx=seq.findIndex(v=>Math.abs(v-st.throttle)<0.05);
        const next=seq[(curIdx+1)%seq.length];
        setThrottle(next);
        if(next>0){
          const lbl=next<0.8?"SLOW":next>1.2?"FAST":"1× CRUISE";
          say(`Master Throttle set to ${lbl}.`);
        }
        return;
      }
      case "foghorn_pull": {
        st.locoHornPullT=1.6;
        sound.play("horn");
        if(st.locoHornDay!==st.day){
          st.locoHornDay=st.day;
          st.res.morale=clamp(st.res.morale+1);
          say("The Eternal Engine foghorn thunders across the frozen line (+1 morale).");
        } else {
          say("The Eternal Engine foghorn thunders across the frozen line.");
        }
        setTick(t=>t+1);
        return;
      }
      case "headlight_switch": {
        st.headlightMode=((st.headlightMode+1)%3) as 0|1|2;
        sound.play("power");
        const modeName=st.headlightMode===0?"STANDARD":st.headlightMode===1?"HIGH BEAM":"AMBER FOG";
        say(`Prow Searchlights: ${modeName}.`);
        setTick(t=>t+1);
        return;
      }
      case "tannoy_mic": {
        if(st.locoTannoyCd>0){
          sound.play("deny");
          say(`PA Broadcast cooling down (${Math.ceil(st.locoTannoyCd)}s).`);
          setTick(t=>t+1);
          return;
        }
        st.locoTannoyT=5.5;
        st.locoTannoyCd=20;
        st.res.morale=clamp(st.res.morale+3);
        st.res.order=clamp(st.res.order+2);
        sound.play("alert");
        sound.play("confirm");
        say("Bridge PA: “Hold steady, Meridian. The Engine endures.” (+3 morale, +2 order).");
        setTick(t=>t+1);
        return;
      }
      case "nav_map": {
        st.locoScanT=3.0;
        sound.play("biome");
        const bh=getBiomeHud();
        const spur=st.flags.talk_ilya?" Ilya's hidden spur flashes faint amber.":" Faint unmapped spur line visible near the pass.";
        say(`World Loop: ${st.distance.toFixed(1)}/${GOAL_KM} km · ${bh.label} (${bh.landmarkName}) · ${st.weatherState.label}, ${st.weatherState.tempC}°C, ${st.weatherState.windKmh} km/h.${spur}`);
        setTick(t=>t+1);
        return;
      }
    }
  }
  interactLocoObjRef.current=interactLocoObj;

  onSceneClickRef.current=(target:ClickTarget3D)=>{
    const st=g.current;
    if(!st.started||st.over||dialogueRef.current) return;
    if(target.kind==="npc"){
      const npc=st.npcs.find(n=>n.id===target.npcId);
      if(!npc) return;
      if(npc.floor===st.floor && Math.hypot(simToWorldX(npc.x-st.playerX),npc.z-st.playerZ)<2.6){
        openDialogue(npc);
      } else {
        scene3dRef.current?.clearManualOrbit();
        st.targetX=npc.x; st.targetZ=npc.z; st.targetFloor=npc.floor;
        st.pendingClimb=npc.floor!==st.floor?npc.floor:null;
        st.pendingNpcId=npc.id; st.pendingLocoObjId=null;
        say(`Walking to ${npc.name}…`); setTick(t=>t+1);
      }
      return;
    }
    if(target.kind==="locoObj"){
      const spec=LOCO_INTERACTABLES.find(o=>o.id===target.objId);
      if(!spec) return;
      const dist=Math.hypot(9*CAR_LEN+spec.localX-simToWorldX(st.playerX),spec.localZ-st.playerZ);
      if(spec.floor===st.floor && dist<2.8){
        interactLocoObj(spec.id);
      } else {
        scene3dRef.current?.clearManualOrbit();
        st.targetX=worldToSimX(9*CAR_LEN+spec.standX);
        st.targetZ=spec.standZ;
        st.targetFloor=spec.floor;
        st.pendingClimb=spec.floor!==st.floor?spec.floor:null;
        st.pendingNpcId=null;
        st.pendingLocoObjId=spec.id;
        say(`Walking to ${spec.label}…`); setTick(t=>t+1);
      }
      return;
    }
    if(target.kind==="ladder"){
      tryClimb(st.floor===0?1:0);
      return;
    }
    if(target.kind==="action"){
      const car=st.carriages[target.carIdx];
      if(car && target.carIdx===clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1)){
        runAction(car);
      } else if(car) {
        scene3dRef.current?.clearManualOrbit();
        st.targetX=(target.carIdx+0.5)*CAR_W; st.targetZ=-0.6; st.targetFloor=0; st.pendingNpcId=null; st.pendingLocoObjId=null;
        setTick(t=>t+1);
      }
      return;
    }
    scene3dRef.current?.clearManualOrbit();
    st.targetX=clamp(worldToSimX(target.worldX),36,CAR_W*st.carriages.length-36);
    st.targetZ=clamp(target.worldZ,-WALK_HALF_Z,WALK_HALF_Z);
    st.targetFloor=target.floor;
    st.pendingClimb=target.floor!==st.floor?target.floor:null;
    st.pendingNpcId=null; st.pendingLocoObjId=null;
    setTick(t=>t+1);
  };

  function canAfford(cost:Partial<Record<ResKey,number>>){
    if(sandboxRef.current) return true;
    return Object.entries(cost).every(([k,v])=>s.res[k as ResKey]>=(v||0));
  }
  function tryClimb(to:0|1){
    const st=g.current;
    if(!st.started||st.over||dialogueRef.current||st.climb||st.floor===to) return;
    const i=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
    const lxW=ladderWorldX(i);
    if(Math.hypot(simToWorldX(st.playerX)-lxW,st.playerZ-LADDER_Z)<1.75){
      st.climb={from:st.floor,to,t:0,x:worldToSimX(lxW)};
      st.targetX=null; st.targetZ=null; st.pendingClimb=null; st.pendingLocoObjId=null;
      setTick(t=>t+1);
    } else {
      st.pendingClimb=to; st.targetFloor=to; st.pendingNpcId=null; st.pendingLocoObjId=null;
      say("Heading for the ladder…"); setTick(t=>t+1);
    }
  }
  function doInteract(){
    const st=g.current;
    if(!st.started||st.over||dialogueRef.current) return;
    const npc=st.npcs.filter(n=>n.floor===st.floor&&Math.hypot(simToWorldX(n.x-st.playerX),n.z-st.playerZ)<2.6)
      .sort((a,b)=>Math.hypot(simToWorldX(a.x-st.playerX),a.z-st.playerZ)-Math.hypot(simToWorldX(b.x-st.playerX),b.z-st.playerZ))[0];
    const locoObj=findNearLocoObj(st);
    const dN=npc?Math.hypot(simToWorldX(npc.x-st.playerX),npc.z-st.playerZ):Infinity;
    const dL=locoObj?Math.hypot(9*CAR_LEN+locoObj.localX-simToWorldX(st.playerX),locoObj.localZ-st.playerZ):Infinity;
    if(locoObj && dL<=dN){ interactLocoObj(locoObj.id); return; }
    if(npc){ openDialogue(npc); return; }
    const i=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
    runAction(st.carriages[i]);
  }
  function openDialogue(npc:Npc){
    const st=g.current;
    st.flags[`talk_${npc.id}`]=true; st.counters.talks++;
    st.facing=npc.x>=st.playerX?1:-1;
    sound.playTalk(npc.id);
    setDialogue({npcId:npc.id,message:null}); setTick(t=>t+1);
  }
  function runAction(c:Carriage){
    const st=g.current; const a=c.action;
    if(!canAfford(a.cost)){ sound.play("deny"); say(`Not enough supplies for: ${a.label}.`); setTick(t=>t+1); return; }
    if(!sandboxRef.current) for(const k in a.cost) st.res[k as ResKey]=clamp(st.res[k as ResKey]-(a.cost[k as ResKey]||0));
    applyRes(st,a.gain); applyFaction(st,a.faction);
    if(a.cond) c.condition=clamp(c.condition+a.cond);
    if(c.id==="engineering") st.carriages.forEach(x=>x.condition=clamp(x.condition+4));
    if(c.id==="loco") st.speedBoost=18;
    if(c.id==="medical") st.pop=Math.min(8600,st.pop+26);
    st.flags[`action_${c.id}`]=true; st.counters.actions++;
    sound.play(c.id==="loco"?"steam":"confirm");
    say(`${c.short}: ${a.label}.`); setTick(t=>t+1);
  }
  function repair(c:Carriage){
    const st=g.current;
    if(st.res.parts<8 && !sandboxRef.current){ sound.play("deny"); say("Repair needs 8 parts. Forge more in Industrial."); setTick(t=>t+1); return; }
    if(!sandboxRef.current) st.res.parts-=8; c.condition=clamp(c.condition+20);
    st.factions.guild=clamp(st.factions.guild+2);
    st.flags[`repair_${c.id}`]=true; st.counters.repairs++;
    sound.play("repair");
    say(`${c.short} repaired to ${Math.round(c.condition)}%.`); setTick(t=>t+1);
  }
  function buyUpgrade(c:Carriage,i:number){
    const st=g.current; const u=c.upgrades[i];
    if(u.bought) return;
    if(st.res.parts<u.cost && !sandboxRef.current){ sound.play("deny"); say(`${u.name} needs ${u.cost} parts.`); setTick(t=>t+1); return; }
    if(!sandboxRef.current) st.res.parts-=u.cost; u.bought=true; st.counters.upgrades++;
    st.flags.upgrade_bought=true;
    if(c.id==="rear") st.factions.rear=clamp(st.factions.rear+6);
    if(c.id==="residential") st.factions.commons=clamp(st.factions.commons+5);
    if(c.id==="engineering") st.factions.guild=clamp(st.factions.guild+5);
    sound.play("upgrade");
    say(`Built: ${u.name} (${c.short}).`); setTick(t=>t+1);
  }
  function setPower(c:Carriage,d:number){ c.power=clamp(c.power+d,0,3); sound.play("power"); setTick(t=>t+1); }
  function setPolicy(key:PolicyKey,id:string){
    const st=g.current;
    if(st.policies[key]===id||st.policyCd>0) return;
    st.policies[key]=id; st.policyCd=15;
    st.flags.policy_changed=true; st.flags[`policy_${key}`]=true;
    st.res.order=clamp(st.res.order-1);
    const pol=POLICIES.find(p=>p.key===key)!;
    sound.play("decree");
    say(`Decree — ${pol.name}: ${pol.options.find(o=>o.id===id)!.label}.`);
    setTick(t=>t+1);
  }
  function toggleSandbox(on:boolean= !sandboxRef.current){
    sandboxRef.current=on; setSandbox(on); writeSandboxPref(on);
    const st=g.current;
    if(on){
      applySandboxSustain(st,1,true);
      if(st.over){ st.over=null; st.ending=null; if(st.phase==="done") st.phase="objectives"; }
      const ev=eventRef.current;
      if(ev && (ev.kind==="random"||ev.kind==="demand")){ setEvent(null); eventDeadlineRef.current=null; }
      st.nextEventIn=Math.max(st.nextEventIn,45);
    }
    sound.play("confirm");
    if(st.started) say(on?"Sandbox on — continuous journey, unlimited resources.":"Sandbox off — survival rules restored.");
    setTick(t=>t+1);
  }
  function startGame(){
    const st=g.current; st.started=true;
    if(sandboxRef.current) applySandboxSustain(st,1,true);
    scene3dRef.current?.snapBehindPlayer(st.playerYaw);
    sound.unlock();
    sound.play("horn");
    const bh=getBiomeHud();
    setLandmarkBanner({
      icon:bh.icon,
      name:bh.label,
      region:bh.region,
      landmark:bh.landmarkName,
      tagline:bh.landmarkTagline,
    });
    window.clearTimeout(bannerTimerRef.current);
    bannerTimerRef.current=window.setTimeout(()=>setLandmarkBanner(null),6200);
    say(`Day 1 — You take command of the Meridian in ${bh.label} (${bh.landmarkName}).`);
    openChapterEvent(0,"intro"); setTick(t=>t+1);
  }
  function restart(){
    g.current=freshState(); g.current.started=true;
    if(sandboxRef.current) applySandboxSustain(g.current,1,true);
    scene3dRef.current?.snapBehindPlayer(g.current.playerYaw);
    setDialogue(null); setFlash(""); setAutoToast(""); setLandmarkBanner(null); setTab("car"); setDrawer(false);
    setPassengerQuery(""); setPassengerCarFilter("all");
    openChapterEvent(0,"intro"); setTick(t=>t+1);
  }
  function setThrottle(v:number){
    const st=g.current;
    if(v>0 && st.turbulence.emergencyLock){
      sound.play("deny");
      say(`Emergency brake lock — ${st.turbulence.causeLabel||"turbulence"} active (${Math.ceil(st.turbulence.timeLeft)}s).`);
      setTick(t=>t+1);
      return;
    }
    const wasStopped=st.throttle===0;
    if(v===0){
      if(st.throttle!==0){ st.resumeThrottle=st.throttle>0?st.throttle:1; st.stopLeft=STOP_AUTO_RESUME; }
      st.throttle=0;
      sound.play("brake");
      say("Brakes applied — the Meridian glides to a halt. Auto-resume in 5:00.");
    } else {
      st.throttle=v; st.resumeThrottle=v; st.stopLeft=0;
      if(wasStopped){ sound.play("horn"); }
      sound.play("throttle");
    }
    setTick(t=>t+1);
  }
  function walkToCarriage(i:number){
    const st=g.current;
    scene3dRef.current?.clearManualOrbit();
    st.targetX=i*CAR_W+CAR_W/2; st.targetZ=0; st.targetFloor=st.floor; st.pendingNpcId=null; st.pendingLocoObjId=null;
    setTick(t=>t+1);
  }
  function reassignNpcRole(npcId:string,roleKey:string){
    const st=g.current;
    const npc=st.npcs.find(n=>n.id===npcId);
    const def=DEFAULT_NPC_BY_ID[npcId];
    if(!npc||!def) return;
    if(roleKey==="__default__"){
      npc.role=def.role;
      npc.car=def.car;
      npc.floor=def.floor;
      npc.roleId=undefined;
    } else {
      const roleDef=ROLE_CATALOG.find(r=>r.id===roleKey);
      if(!roleDef) return;
      npc.role=roleDef.title;
      npc.car=roleDef.car;
      npc.floor=roleDef.floor;
      npc.roleId=roleDef.id;
    }
    const ci=Math.max(0,st.carriages.findIndex(c=>c.id===npc.car));
    const maxFx=npc.car==="loco"?0.54:0.78;
    const safeFx=clamp(npc.fx,0.22,maxFx);
    npc.x=ci*CAR_W+safeFx*CAR_W;
    npc.pauseT=0.5;
    const car=st.carriages[ci];
    const deckLabel=npc.floor===1?"upper":"lower";
    sound.play("confirm");
    say(`Reassigned ${npc.name} → ${npc.role} (${car.short}, ${deckLabel} deck).`);
    if(dialogueRef.current?.npcId===npc.id){
      setDialogue({npcId:npc.id,message:`Understood, Commander. I'll report to ${car.name} (${deckLabel} deck) as ${npc.role}.`});
    }
    setTick(t=>t+1);
  }
  function resetAllRoles(){
    const st=g.current;
    let changed=0;
    for(const npc of st.npcs){
      if(!isNpcReassigned(npc)) continue;
      const def=DEFAULT_NPC_BY_ID[npc.id];
      if(!def) continue;
      npc.role=def.role;
      npc.car=def.car;
      npc.floor=def.floor;
      npc.roleId=undefined;
      const ci=Math.max(0,st.carriages.findIndex(c=>c.id===npc.car));
      npc.x=ci*CAR_W+def.fx*CAR_W;
      npc.pauseT=0.5;
      changed++;
    }
    if(changed>0){
      sound.play("confirm");
      say("Restored all passengers to their original posts.");
      setTick(t=>t+1);
    }
  }
  function goToNpc(npc:Npc){
    const st=g.current;
    if(scene3dRef.current?.getCameraMode()==="fulltrain"){
      scene3dRef.current.setCameraMode("follow");
    }
    scene3dRef.current?.clearManualOrbit();
    if(npc.floor===st.floor && Math.hypot(simToWorldX(npc.x-st.playerX),npc.z-st.playerZ)<2.6){
      openDialogue(npc);
    } else {
      st.targetX=npc.x;
      st.targetZ=npc.z;
      st.targetFloor=npc.floor;
      st.pendingClimb=npc.floor!==st.floor?npc.floor:null;
      st.pendingNpcId=npc.id;
      st.pendingLocoObjId=null;
      const car=st.carriages.find(c=>c.id===npc.car);
      say(`Walking to ${npc.name} (${car?.short??npc.car}, ${npc.floor===1?"upper":"lower"} deck)…`);
    }
    if(window.innerWidth<640) setDrawer(false);
    setTick(t=>t+1);
  }


  /* ================= UI helpers ================= */
  const resItems:{k:ResKey;label:string;icon:any}[]=[
    {k:"food",label:"Food",icon:Wheat},{k:"water",label:"Water",icon:Droplets},
    {k:"heat",label:"Heat",icon:Thermometer},{k:"medicine",label:"Medicine",icon:HeartPulse},
    {k:"parts",label:"Parts",icon:Package},{k:"morale",label:"Morale",icon:Users},
    {k:"order",label:"Order",icon:Shield},
  ];
  const costText=(c:Partial<Record<ResKey,number>>)=>Object.entries(c).map(([k,v])=>`${v} ${k}`).join(" · ")||"No supplies";
  const weatherIconMap:Record<WeatherId,typeof Sun>={
    clear:Sun,
    snow:CloudSnow,
    whiteout:Wind,
    coldsnap:Snowflake,
    duststorm:Wind,
    icestorm:Snowflake,
    aurora_storm:Sun,
  };
  const weatherInfo={
    label:s.weatherState.label,
    icon:weatherIconMap[s.weather],
    temp:`${s.weatherState.tempC}°C`,
    wind:`${s.weatherState.windKmh} km/h`,
  };
  const WeatherIcon=weatherInfo.icon;
  const dlgNpc=dialogue?s.npcs.find(n=>n.id===dialogue.npcId):undefined;
  const peopleHere=s.npcs.filter(n=>n.car===near.id);
  const carShortById=Object.fromEntries(s.carriages.map(c=>[c.id,c.short]));
  const nearCrewStats=getCarCrewStats(s.npcs,near.id);
  const reassignedCount=s.npcs.filter(n=>isNpcReassigned(n)).length;
  const qNorm=passengerQuery.trim().toLowerCase();
  const filteredNpcs=s.npcs.filter(n=>{
    if(passengerCarFilter==="here" && n.car!==near.id) return false;
    if(passengerCarFilter!=="all" && passengerCarFilter!=="here" && n.car!==passengerCarFilter) return false;
    if(!qNorm) return true;
    const carLabel=`${carShortById[n.car]??""} ${s.carriages.find(c=>c.id===n.car)?.name??""}`;
    return `${n.name} ${n.role} ${factionName(n.faction)} ${carLabel}`.toLowerCase().includes(qNorm);
  });
  const nextObjective=chapter.objectives.find(o=>!o.check(s));

  function npcLine(n:Npc):string{
    const low=(Object.entries(s.res) as [ResKey,number][]).filter(([k])=>["food","water","heat","medicine"].includes(k)).sort((a,b)=>a[1]-b[1])[0];
    if(s.factions[n.faction]<32) return `${n.voice} …And Commander? ${factionName(n.faction)} are done being patient.`;
    if(low&&low[1]<28) return `${n.voice} But hear me — ${low[0]} is running out, and everyone can feel it.`;
    if(s.weather==="coldsnap"||s.weather==="icestorm") return `${n.voice} Mind the cold tonight — ${s.weatherState.tempC}°C outside gets into the bones of the train.`;
    if(s.weather==="duststorm") return `${n.voice} Can you hear that dust scouring the hull? The filters won't love it.`;
    if(s.weather==="aurora_storm") return `${n.voice} Look out the glass — the whole sky is burning green.`;
    return n.voice;
  }

  const locoCar=s.carriages.find(c=>c.id==="loco")!;
  const CarIcon=CAR_ICON[near.id]||Package;
  const colabStatus=getColabStatus();
  const camModeLabel=camMode==="follow"?"3RD PERSON":camMode==="exterior"?"EXTERIOR 3D":camMode==="cutaway"?"3D CUTAWAY":"FULL TRAIN";
  const defaultChoice=event?event.ev.choices.findIndex(c=>!(c.lockedFlag&&!s.flags[c.lockedFlag])):-1;
  const countdown=event?eventLeftRef.current:20;
  const paceKmh=Math.round((s.pace||0)*3600);

  return (
    <div ref={stageRef} data-safe-area-inset-root className="relative h-screen w-screen overflow-hidden bg-[var(--ink)]">

      <main className="absolute inset-0">
        <section className="absolute inset-0">
          <div className="absolute inset-0 overflow-hidden bg-[#141d26]">
            <div ref={sceneHostRef} className="absolute inset-0 w-full h-full"
              aria-label="3D third-person view of the Meridian. WASD or Arrow keys walk and steer with an auto-following camera. Drag optionally to look around, wheel to zoom. Space climbs ladders. E talks or acts. P opens Passengers. V cycles camera views."/>
            {s.started&&!s.over&&(
              <div className="absolute bottom-14 left-2 z-20 flex items-end gap-2 pointer-events-none">
                <div className="grid grid-cols-3 gap-1 pointer-events-auto">
                  <div/>
                  <button aria-label="Walk forward"
                    className="w-8 h-8 rounded bg-black/55 border border-white/20 flex items-center justify-center font-mono2 text-xs active:bg-[var(--amber)] active:text-black select-none touch-none"
                    onPointerDown={e=>{e.preventDefault();keys.current["fwd"]=true;}}
                    onPointerUp={()=>keys.current["fwd"]=false}
                    onPointerLeave={()=>keys.current["fwd"]=false}
                    onPointerCancel={()=>keys.current["fwd"]=false}>W</button>
                  <div/>
                  <button aria-label="Turn left"
                    className="w-8 h-8 rounded bg-black/55 border border-white/20 flex items-center justify-center font-mono2 text-xs active:bg-[var(--amber)] active:text-black select-none touch-none"
                    onPointerDown={e=>{e.preventDefault();keys.current["left"]=true;}}
                    onPointerUp={()=>keys.current["left"]=false}
                    onPointerLeave={()=>keys.current["left"]=false}
                    onPointerCancel={()=>keys.current["left"]=false}>A</button>
                  <button aria-label="Walk back"
                    className="w-8 h-8 rounded bg-black/55 border border-white/20 flex items-center justify-center font-mono2 text-xs active:bg-[var(--amber)] active:text-black select-none touch-none"
                    onPointerDown={e=>{e.preventDefault();keys.current["back"]=true;}}
                    onPointerUp={()=>keys.current["back"]=false}
                    onPointerLeave={()=>keys.current["back"]=false}
                    onPointerCancel={()=>keys.current["back"]=false}>S</button>
                  <button aria-label="Turn right"
                    className="w-8 h-8 rounded bg-black/55 border border-white/20 flex items-center justify-center font-mono2 text-xs active:bg-[var(--amber)] active:text-black select-none touch-none"
                    onPointerDown={e=>{e.preventDefault();keys.current["right"]=true;}}
                    onPointerUp={()=>keys.current["right"]=false}
                    onPointerLeave={()=>keys.current["right"]=false}
                    onPointerCancel={()=>keys.current["right"]=false}>D</button>
                </div>
                <button aria-label={s.floor===0?"Climb to upper deck":"Climb to lower deck"}
                  onClick={()=>tryClimb(s.floor===0?1:0)}
                  className={`pointer-events-auto h-8 px-2.5 rounded-full border flex items-center gap-1 font-mono2 text-[10px] select-none ${nearLadder?"bg-[var(--amber)] text-black border-[var(--amber)]":"bg-black/55 border-white/20"}`}>
                  {s.floor===0?<ArrowUp size={13}/>:<ArrowDown size={13}/>}
                  <span>{s.floor===0?"UPPER":"LOWER"}</span>
                </button>
              </div>
            )}

            {!s.started&&(
              <div className="absolute inset-0 bg-black/45 flex items-center justify-center p-3 overflow-y-auto">
                <div className="fade-up max-w-[640px] w-full bg-[#0d1218]/95 backdrop-blur border border-[var(--line)] rounded-lg overflow-hidden my-auto">
                  <img src={trainImg} alt="Cutaway of an armoured Meridian carriage — beds, hydroponics, ladders and storage inside a weathered locomotive"
                    className="w-full h-36 sm:h-48 object-cover object-center"/>
                  <div className="p-4 sm:p-5">
                    <p className="font-mono2 text-[11px] tracking-[0.2em] text-[var(--amber)]">3D THIRD-PERSON · A CIVILISATION ON RAILS</p>
                    <h2 className="font-cond text-3xl sm:text-4xl font-bold tracking-wide mt-1">The council is dead. The train is yours.</h2>
                    <p className="text-sm text-[#c8cfd4] mt-2 leading-relaxed">
                      Walk both decks of all ten 3D carriages, climb the ladders, and govern face to face with the
                      sixteen people who run this civilisation — through five chapters, from the Empty Throne
                      to the final decision. Every solution creates a new dependency.
                    </p>
                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 mt-3 font-mono2 text-[10px] text-center">
                      <div className="border border-[var(--line)] rounded py-2 px-1">WASD / ARROWS<br/><span className="text-[var(--muted)]">walk &amp; turn · auto-cam</span></div>
                      <div className="border border-[var(--line)] rounded py-2 px-1">P / TAB<br/><span className="text-[var(--muted)]">passengers · cmd</span></div>
                      <div className="border border-[var(--line)] rounded py-2 px-1">SPACE<br/><span className="text-[var(--muted)]">climb decks</span></div>
                      <div className="border border-[var(--line)] rounded py-2 px-1">E<br/><span className="text-[var(--muted)]">talk · act</span></div>
                      <div className="border border-[var(--line)] rounded py-2 px-1 col-span-2 sm:col-span-1">V<br/><span className="text-[var(--muted)]">camera view</span></div>
                    </div>
                    <button onClick={startGame}
                      className="mt-4 w-full bg-[var(--amber)] hover:bg-[var(--amber2)] text-black font-cond font-bold tracking-[0.15em] text-xl rounded py-3 flex items-center justify-center gap-2">
                      <Play size={20}/> TAKE COMMAND
                    </button>
                    <button type="button" role="switch" aria-checked={sandbox} data-testid="title-sandbox"
                      onClick={()=>toggleSandbox()}
                      className={`mt-3 flex w-full items-center gap-3 rounded border px-3 py-2.5 text-left transition-colors ${sandbox?"border-emerald-300/80 bg-emerald-500/15 shadow-[0_0_14px_rgba(52,211,153,0.35)]":"border-[var(--line)] hover:border-emerald-300/60"}`}>
                      <InfinityIcon size={20} className={`shrink-0 ${sandbox?"text-emerald-300":"text-[var(--muted)]"}`}/>
                      <span className="min-w-0 flex-1">
                        <span className={`block font-cond text-lg font-bold tracking-[0.14em] ${sandbox?"text-emerald-200":""}`}>SANDBOX MODE</span>
                        <span className="block text-xs text-[var(--muted)] [overflow-wrap:anywhere]">Continuous journey · Unlimited resources · No game over</span>
                      </span>
                      <span aria-hidden="true" className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${sandbox?"bg-emerald-400":"bg-white/15"}`}>
                        <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-[left] ${sandbox?"left-[22px]":"left-0.5"}`}/>
                      </span>
                    </button>
                    {sandbox&&(
                      <p className="mt-1.5 text-center font-mono2 text-[10px] tracking-wider text-emerald-300">SANDBOX ON — TAKE COMMAND starts a stress-free journey</p>
                    )}
                  </div>
                </div>
              </div>
            )}

            {s.over&&(
              <div className="absolute inset-0 bg-black/70 flex items-center justify-center p-3 overflow-y-auto">
                <div className="fade-up max-w-[580px] w-full bg-[#0d1218]/95 border border-[var(--amber)]/60 rounded-lg p-5 my-auto text-center">
                  <p className="font-mono2 text-[11px] tracking-[0.25em] text-[var(--amber)]">{s.ending?"ENDING":"THE MERIDIAN FALLS SILENT"}</p>
                  <h2 className="font-cond text-4xl font-bold mt-1">{s.ending||"The Broken Meridian"}</h2>
                  <p className="text-sm text-[#c8cfd4] mt-3 leading-relaxed">
                    {s.ending
                      ?`After ${s.day} days and ${s.distance.toFixed(0)} km, ${Math.round(s.pop).toLocaleString()} people arrive at a future you chose for them. You spoke with the train ${s.counters.talks} times, built ${s.counters.upgrades} upgrades, and kept morale at ${Math.round(s.res.morale)} and order at ${Math.round(s.res.order)}. History will argue about whether you were right. The train, at last, does not have to.`
                      :s.over}
                  </p>
                  <div className="grid grid-cols-3 gap-2 mt-4 font-mono2 text-xs">
                    <div className="border border-[var(--line)] rounded py-2">{s.distance.toFixed(1)} km<br/><span className="text-[var(--muted)]">travelled</span></div>
                    <div className="border border-[var(--line)] rounded py-2">{Math.round(s.pop).toLocaleString()}<br/><span className="text-[var(--muted)]">survivors</span></div>
                    <div className="border border-[var(--line)] rounded py-2">Day {s.day}<br/><span className="text-[var(--muted)]">in command</span></div>
                  </div>
                  <button onClick={restart} className="mt-4 w-full bg-[var(--amber)] text-black font-cond font-bold tracking-[0.15em] text-xl rounded py-3 flex items-center justify-center gap-2">
                    <RotateCcw size={18}/> COMMAND AGAIN
                  </button>
                </div>
              </div>
            )}
          </div>

        </section>

        {drawer&&(
        <aside className="slide-in absolute top-0 right-0 z-30 flex h-full w-[min(400px,92vw)] flex-col overflow-hidden border-l border-white/10 bg-[#0d1218]/92 shadow-2xl backdrop-blur-md">
          <div className="flex items-center justify-between gap-2 border-b border-white/10 px-3 py-2">
            <span className="font-cond text-sm font-bold tracking-[0.18em] text-[var(--amber)]">COMMAND</span>
            <button onClick={()=>setDrawer(false)} className="font-mono2 text-[10px] rounded border border-white/15 px-2 py-1 hover:border-[var(--amber)]">CLOSE</button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
          <div className="flex border-b border-[var(--line)]" role="tablist" aria-label="Command panels">
            {([["car","Car"],["passengers","Passengers"],["story","Story"],["decrees","Decrees"],["factions","Factions"]] as const).map(([id,label])=>(
              <button key={id} role="tab" aria-selected={tab===id} onClick={()=>setTab(id)}
                className={`flex-1 px-1.5 py-2.5 font-cond font-bold tracking-wider text-sm whitespace-nowrap relative ${tab===id?"text-[var(--amber)] bg-[#1d1710]":"text-[var(--muted)] hover:text-[var(--paper)]"}`}>
                {label}
                {id==="passengers"&&reassignedCount>0&&(
                  <span className="ml-1 font-mono2 text-[9px] bg-[var(--amber)]/25 text-[#ffd9a0] border border-[var(--amber)]/50 rounded-full px-1 py-0.5 align-middle">
                    {reassignedCount}
                  </span>
                )}
                {id==="story"&&s.started&&s.phase==="objectives"&&(
                  <span className="ml-1 font-mono2 text-[9px] bg-[var(--amber)] text-black rounded-full px-1 py-0.5 align-middle">
                    {objectivesDone}/{chapter.objectives.length}
                  </span>
                )}
              </button>
            ))}
          </div>

          <div className="p-4">
          {tab==="car"&&(
            <div>
              <div className="flex items-start justify-between gap-2">
                <AssetImg src={`./assets/items/${PROP_BY_CAR[near.id]}.png`} alt=""
                  className="h-14 w-14 shrink-0 rounded border border-white/10 bg-black/40 object-contain p-1"
                  fallback={<span className="flex h-14 w-14 shrink-0 items-center justify-center rounded border border-white/10 bg-black/40"><CarIcon size={22} className="text-[var(--amber)]"/></span>}/>
                <div className="min-w-0 flex-1">
                  <h2 className="font-cond text-2xl font-bold leading-none [overflow-wrap:anywhere]">{near.name}</h2>
                  <p className="font-mono2 text-[11px] text-[var(--muted)] mt-1">
                    {near.pop.toLocaleString()} people · cond {Math.round(near.condition)}% · {nearCrewStats.assigned} crew
                    {nearCrewStats.pct!==0&&(
                      <span className={nearCrewStats.pct>0?"text-[var(--green)]":"text-[var(--red)]"}>
                        {` (${nearCrewStats.pct>0?"+":""}${nearCrewStats.pct}%)`}
                      </span>
                    )}
                  </p>
                </div>
                <span className={`font-mono2 text-[10px] px-2 py-1 rounded border shrink-0 ${near.power===0?"border-[var(--red)] text-[var(--red)]":"border-[var(--line)] text-[var(--amber)]"}`}>
                  {near.power===0?"NO POWER":`POWER ${near.power}/3`}
                </span>
              </div>
              <div className="h-1.5 bg-black/50 rounded mt-2 overflow-hidden">
                <div className="h-full" style={{width:`${near.condition}%`,background:near.condition>55?"var(--green)":near.condition>30?"var(--amber)":"var(--red)"}}/>
              </div>
              <p className="text-sm text-[#c8cfd4] leading-relaxed mt-2">{near.desc}</p>

              <div className="mt-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-mono2 text-[10px] tracking-widest text-[var(--muted)]">PEOPLE HERE ({peopleHere.length})</p>
                  <button type="button" onClick={()=>setTab("passengers")}
                    className="font-mono2 text-[10px] text-[var(--amber)] hover:underline">
                    All passengers →
                  </button>
                </div>
                {peopleHere.length>0?(
                  <div className="mt-1.5 space-y-1.5">
                    {peopleHere.map(n=>(
                      <button key={n.id}
                        onClick={()=>goToNpc(n)}
                        className="w-full flex items-center gap-2.5 border border-[var(--line)] hover:border-[var(--amber)] rounded px-2.5 py-2 text-left">
                        <span className="w-8 h-8 rounded-full flex items-center justify-center font-cond font-bold shrink-0 text-black"
                          style={{background:n.coat,color:"#f2ead8"}}>{n.name.split(" ").map(p=>p[0]).slice(0,2).join("")}</span>
                        <span className="min-w-0 flex-1">
                          <span className="block text-sm font-semibold truncate">{n.leader?"◆ ":""}{n.name}</span>
                          <span className="block text-[11px] text-[var(--muted)] truncate">{n.role} · {n.floor===1?"upper":"lower"} deck</span>
                        </span>
                        <MessageCircle size={15} className="text-[var(--amber)] shrink-0"/>
                      </button>
                    ))}
                  </div>
                ):(
                  <p className="mt-1 text-xs text-[var(--muted)]">No key personnel stationed in this carriage.</p>
                )}
              </div>

              <button onClick={()=>runAction(near)} disabled={!s.started||!!s.over}
                className="mt-3 w-full text-left bg-[var(--amber)] hover:bg-[var(--amber2)] text-black rounded p-3">
                <span className="font-semibold text-sm flex items-center gap-2"><Hand size={15}/>{near.action.label}</span>
                <span className="block text-xs mt-0.5 opacity-80">{near.action.detail} · Costs: {costText(near.action.cost)}</span>
              </button>
              <div className="grid grid-cols-2 gap-2 mt-2">
                <button onClick={()=>repair(near)} disabled={!s.started||!!s.over}
                  className="border border-[var(--line)] hover:border-[var(--amber)] rounded p-2.5 text-left">
                  <span className="text-sm font-semibold flex items-center gap-1.5"><Wrench size={14} className="text-[var(--amber)]"/>Repair +20%</span>
                  <span className="block text-[11px] text-[var(--muted)] mt-0.5">Costs 8 parts</span>
                </button>
                <div className="border border-[var(--line)] rounded p-2.5">
                  <span className="text-sm font-semibold flex items-center gap-1.5"><Zap size={14} className="text-[var(--amber)]"/>Power</span>
                  <span className="flex items-center gap-2 mt-1">
                    <button aria-label="Reduce power to this carriage" onClick={()=>setPower(near,-1)} className="w-7 h-7 border border-[var(--line)] rounded hover:border-[var(--amber)] font-bold">−</button>
                    <span className="flex gap-1">{[0,1,2].map(i=><span key={i} className={`w-3 h-3 rounded-sm ${i<near.power?"bg-[var(--amber)]":"bg-[#2c3944]"}`}/>)}</span>
                    <button aria-label="Increase power to this carriage" onClick={()=>setPower(near,1)} className="w-7 h-7 border border-[var(--line)] rounded hover:border-[var(--amber)] font-bold">+</button>
                  </span>
                </div>
              </div>
              <p className="font-mono2 text-[10px] text-[var(--muted)] mt-2">
                Reactor feeds 16 power — drawing {totalPower}.{totalPower>16?" Brownout: every carriage runs weak.":""}
              </p>

              <p className="font-mono2 text-[10px] tracking-widest text-[var(--muted)] mt-4">UPGRADES</p>
              <div className="mt-1.5 space-y-1.5">
                {near.upgrades.map((u,i)=>(
                  <button key={u.name} onClick={()=>buyUpgrade(near,i)} disabled={!s.started||!!s.over||u.bought}
                    className={`w-full text-left border rounded p-2.5 ${u.bought?"border-[var(--green)]/60 bg-[#16220f]":"border-[var(--line)] hover:border-[var(--amber)]"}`}>
                    <span className="text-sm font-semibold flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 min-w-0"><Cog size={14} className="text-[var(--amber)] shrink-0"/><span className="truncate">{u.name}</span></span>
                      <span className="font-mono2 text-[11px] shrink-0">{u.bought?<span className="text-[var(--green)] flex items-center gap-1"><Check size={12}/>BUILT</span>:`${u.cost} parts`}</span>
                    </span>
                    <span className="block text-[11px] text-[var(--muted)] mt-0.5">{u.desc}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {tab==="passengers"&&(
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h2 className="font-cond text-2xl font-bold leading-none flex items-center gap-2">
                    <Users size={18} className="text-[var(--amber)] shrink-0"/>Passenger Manifest
                  </h2>
                  <p className="font-mono2 text-[10px] text-[var(--muted)] mt-1">
                    {Math.round(s.pop).toLocaleString()} aboard · {s.npcs.length} key personnel
                    {reassignedCount>0?` · ${reassignedCount} reassigned`:""}
                  </p>
                </div>
                {reassignedCount>0&&(
                  <button type="button" onClick={resetAllRoles}
                    className="shrink-0 flex items-center gap-1 rounded border border-[var(--line)] hover:border-[var(--amber)] px-2 py-1 font-mono2 text-[10px] text-[#ffd9a0]">
                    <RotateCcw size={11}/>Reset all
                  </button>
                )}
              </div>

              <div className="mt-3 grid grid-cols-5 gap-1">
                {s.carriages.map(c=>{
                  const cs=getCarCrewStats(s.npcs,c.id);
                  const active=passengerCarFilter===c.id;
                  return (
                    <button key={c.id} type="button"
                      onClick={()=>setPassengerCarFilter(prev=>prev===c.id?"all":c.id)}
                      title={`${c.name}: ${cs.assigned} crew${cs.pct!==0?` (${cs.pct>0?"+":""}${cs.pct}% eff.)`:""}`}
                      className={`rounded border px-1 py-1 text-center transition-colors ${active?"border-[var(--amber)] bg-[#241b0e]":"border-[var(--line)] bg-black/30 hover:border-white/30"}`}>
                      <span className="block truncate font-mono2 text-[9px] font-semibold">{c.short}</span>
                      <span className="block font-mono2 text-[10px] text-[#e8e2d4]">{cs.assigned}</span>
                      <span className={`block font-mono2 text-[8px] leading-none ${cs.pct>0?"text-[var(--green)]":cs.pct<0?"text-[var(--red)]":"text-[var(--muted)]"}`}>
                        {cs.pct===0?"base":`${cs.pct>0?"+":""}${cs.pct}%`}
                      </span>
                    </button>
                  );
                })}
              </div>

              <div className="mt-3 flex gap-1.5">
                <label className="relative flex-1 min-w-0">
                  <Search size={13} className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-[var(--muted)]"/>
                  <input type="text" value={passengerQuery}
                    onChange={e=>setPassengerQuery(e.target.value)}
                    placeholder="Search name, role, faction…"
                    className="w-full rounded border border-[var(--line)] bg-black/45 pl-7 pr-2 py-1.5 text-xs text-[var(--paper)] placeholder:text-[var(--muted)] focus:border-[var(--amber)] focus:outline-none"/>
                </label>
                <select aria-label="Filter passengers by carriage" value={passengerCarFilter}
                  onChange={e=>setPassengerCarFilter(e.target.value)}
                  className="max-w-[138px] rounded border border-[var(--line)] bg-[#0f161e] px-2 py-1.5 font-mono2 text-[10px] text-[var(--paper)] focus:border-[var(--amber)] focus:outline-none">
                  <option value="all">All cars ({s.npcs.length})</option>
                  <option value="here">Here ({near.short} · {peopleHere.length})</option>
                  {s.carriages.map(c=>{
                    const cnt=s.npcs.filter(n=>n.car===c.id).length;
                    return <option key={c.id} value={c.id}>{c.short} ({cnt} · {c.pop.toLocaleString()})</option>;
                  })}
                </select>
              </div>

              <div className="mt-3 space-y-2">
                {filteredNpcs.length>0?filteredNpcs.map(n=>{
                  const def=DEFAULT_NPC_BY_ID[n.id];
                  const reassigned=isNpcReassigned(n);
                  const activeRole=n.roleId?ROLE_CATALOG.find(r=>r.id===n.roleId):undefined;
                  const fObj=FACTIONS.find(f=>f.key===n.faction)!;
                  const defCarShort=carShortById[def.car]??def.car.toUpperCase();
                  const curCarShort=carShortById[n.car]??n.car.toUpperCase();
                  return (
                    <div key={n.id} className={`rounded border p-2.5 ${reassigned?"border-[var(--amber)]/55 bg-[#19150d]":"border-[var(--line)] bg-black/25"}`}>
                      <div className="flex items-start gap-2.5">
                        <span className="w-8 h-8 rounded-full flex items-center justify-center font-cond font-bold shrink-0 text-sm"
                          style={{background:n.coat,color:"#f2ead8"}}>
                          {n.name.split(" ").map(p=>p[0]).slice(0,2).join("")}
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-1.5">
                            <span className="text-sm font-semibold truncate">{n.leader?"◆ ":""}{n.name}</span>
                            <button type="button" onClick={()=>goToNpc(n)}
                              className="shrink-0 flex items-center gap-1 rounded border border-[var(--line)] hover:border-[var(--amber)] px-1.5 py-0.5 font-mono2 text-[9px] text-[#ffd9a0]">
                              <MapPin size={11}/>Go to
                            </button>
                          </div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-1.5 font-mono2 text-[9px]">
                            <span className="rounded border border-white/10 bg-black/40 px-1.5 py-0.5 text-[#dbe6ee]">
                              {curCarShort} · {n.floor===1?"Upper":"Lower"}
                            </span>
                            <span className="rounded px-1.5 py-0.5 border border-white/10" style={{color:fObj.color}}>
                              {fObj.name}
                            </span>
                            {reassigned&&(
                              <span className="rounded border border-[var(--amber)]/60 bg-[var(--amber)]/15 px-1.5 py-0.5 text-[#ffd9a0]">
                                REASSIGNED
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                      <div className="mt-2">
                        <div className="flex items-center gap-1.5">
                          <label htmlFor={`role-${n.id}`} className="font-mono2 text-[9px] tracking-widest text-[var(--muted)] shrink-0">ROLE</label>
                          <select id={`role-${n.id}`} value={n.roleId??"__default__"}
                            onChange={e=>reassignNpcRole(n.id,e.target.value)}
                            className="min-w-0 flex-1 rounded border border-[var(--line)] bg-[#0f161e] px-2 py-1 text-[11px] text-[var(--paper)] focus:border-[var(--amber)] focus:outline-none">
                            <option value="__default__">{def.role} (Default · {defCarShort})</option>
                            {ROLE_CATALOG.map(r=>(
                              <option key={r.id} value={r.id}>
                                {r.title} · {carShortById[r.car]??r.car.toUpperCase()} ({r.floor===1?"Upper":"Lower"})
                              </option>
                            ))}
                          </select>
                          {reassigned&&(
                            <button type="button" title="Restore original role" onClick={()=>reassignNpcRole(n.id,"__default__")}
                              className="shrink-0 rounded border border-[var(--line)] hover:border-[var(--amber)] p-1 text-[var(--muted)] hover:text-[#ffd9a0]">
                              <RotateCcw size={11}/>
                            </button>
                          )}
                        </div>
                        <p className="mt-1 font-mono2 text-[9px] text-[var(--muted)]">
                          {activeRole?activeRole.effect:`Default post (${defCarShort}, ${def.floor===1?"upper":"lower"} deck)`}
                        </p>
                      </div>
                    </div>
                  );
                }):(
                  <div className="rounded border border-[var(--line)] p-4 text-center">
                    <p className="text-xs text-[var(--muted)]">No passengers match this filter.</p>
                    <button type="button" onClick={()=>{setPassengerQuery("");setPassengerCarFilter("all");}}
                      className="mt-2 rounded border border-[var(--amber)]/60 px-2.5 py-1 font-mono2 text-[10px] text-[#ffd9a0] hover:bg-[#241b0e]">
                      Clear filters
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}

          {tab==="story"&&(
            <div>
              <h2 className="font-cond text-2xl font-bold leading-tight">{chapter.title}</h2>
              <p className="text-xs text-[var(--muted)] mt-1">
                {s.phase==="objectives"
                  ?"Complete the objectives to turn the chapter — or the track will decide for you."
                  :s.phase==="done"?"The story is complete.":"The chapter is unfolding…"}
              </p>
              <ul className="mt-3 space-y-2">
                {chapter.objectives.map(o=>{
                  const done=o.check(s);
                  return (
                    <li key={o.id} className={`flex gap-2.5 border rounded p-2.5 text-sm ${done?"border-[var(--green)]/60 bg-[#16220f] text-[#cfe3c2]":"border-[var(--line)]"}`}>
                      <span className={`w-5 h-5 rounded-full border flex items-center justify-center shrink-0 mt-0.5 ${done?"bg-[var(--green)] border-[var(--green)] text-black":"border-[var(--muted)] text-transparent"}`}>
                        <Check size={12}/>
                      </span>
                      <span className="[overflow-wrap:anywhere]">{o.label}</span>
                    </li>
                  );
                })}
              </ul>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {s.flags.inquiry&&<span className="font-mono2 text-[10px] border border-[var(--amber)]/60 text-[#ffd9a0] rounded px-2 py-1">INQUIRY PROMISED</span>}
                {s.flags.evidence&&<span className="font-mono2 text-[10px] border border-[var(--green)]/60 text-[#cfe3c2] rounded px-2 py-1">STATION LOGBOOK FOUND</span>}
                {s.flags.council&&<span className="font-mono2 text-[10px] border border-[var(--line)] rounded px-2 py-1">TRAIN-WIDE COUNCIL</span>}
                {s.flags.sealed&&<span className="font-mono2 text-[10px] border border-[var(--red)]/60 text-[#f0b8a8] rounded px-2 py-1">COUPLINGS SEALED</span>}
                {s.flags.contract&&<span className="font-mono2 text-[10px] border border-[var(--green)]/60 text-[#cfe3c2] rounded px-2 py-1">EQUAL CONTRACT</span>}
              </div>
              <h3 className="font-cond text-xl font-bold flex items-center gap-2 mt-4"><Radio size={16} className="text-[var(--amber)]"/>Command log</h3>
              <ul className="mt-2 space-y-1.5">
                {s.log.map((l,i)=>(
                  <li key={i} className={`text-xs leading-relaxed [overflow-wrap:anywhere] ${i===0?"text-[#ffd9a0]":"text-[var(--muted)]"}`}>{l}</li>
                ))}
              </ul>
              <div className="mt-3 pt-3 border-t border-[var(--line)] grid grid-cols-2 gap-2 font-mono2 text-[11px] text-[var(--muted)]">
                <span className="flex items-center gap-1"><Flame size={12} className="text-[var(--amber)]"/>Reactor {Math.round(locoCar.condition)}%</span>
                <span className="flex items-center gap-1"><Cog size={12} className="text-[var(--amber)]"/>Avg carriage {Math.round(s.carriages.reduce((a,c)=>a+c.condition,0)/s.carriages.length)}%</span>
                <span>Conversations {s.counters.talks}</span>
                <span>Upgrades built {s.counters.upgrades}</span>
              </div>
            </div>
          )}

          {tab==="decrees"&&(
            <div>
              <h2 className="font-cond text-2xl font-bold leading-none">Decrees of the Meridian</h2>
              <p className="text-xs text-[var(--muted)] mt-1.5">
                Standing law for the whole train. Effects run constantly; changing a decree unsettles order
                {s.policyCd>0?` — next change in ${Math.ceil(s.policyCd)}s.` :"."}
              </p>
              {POLICIES.map(pol=>(
                <div key={pol.key} className="mt-4">
                  <p className="font-mono2 text-[10px] tracking-widest text-[var(--muted)]">{pol.name.toUpperCase()}</p>
                  <div className="mt-1.5 space-y-1.5">
                    {pol.options.map(o=>{
                      const active=s.policies[pol.key]===o.id;
                      return (
                        <button key={o.id} onClick={()=>setPolicy(pol.key,o.id)}
                          disabled={!s.started||!!s.over||active||s.policyCd>0}
                          className={`w-full text-left border rounded p-2.5 ${active?"border-[var(--amber)] bg-[#241b0e]":"border-[var(--line)] hover:border-[#4a5a68]"}`}>
                          <span className="text-sm font-semibold flex items-center justify-between gap-2">
                            {o.label}
                            {active&&<span className="font-mono2 text-[10px] text-[var(--amber)]">IN FORCE</span>}
                          </span>
                          <span className="block text-[11px] text-[var(--muted)] mt-0.5 leading-relaxed">{o.desc}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}

          {tab==="factions"&&(
            <div>
              <h2 className="font-cond text-2xl font-bold leading-none flex items-center gap-2">
                <Landmark size={19} className="text-[var(--amber)]"/>Five factions, one train
              </h2>
              <div className="mt-3 space-y-3.5">
                {FACTIONS.map(f=>{
                  const v=s.factions[f.key];
                  return (
                    <div key={f.key}>
                      <div className="flex justify-between gap-2 text-sm">
                        <span className="font-semibold truncate">{f.name}</span>
                        <span className="font-mono2 text-xs shrink-0" style={{color:v<30?"var(--red)":f.color}}>
                          {Math.round(v)}{v<30?" · HOSTILE":v>=65?" · LOYAL":""}
                        </span>
                      </div>
                      <div className="h-1.5 bg-black/50 rounded overflow-hidden mt-1">
                        <div className="h-full transition-all" style={{width:`${v}%`,background:f.color}}/>
                      </div>
                      <p className="text-[11px] text-[var(--muted)] mt-1">{f.leader} — {f.note}</p>
                    </div>
                  );
                })}
              </div>
              <p className="text-xs text-[var(--muted)] mt-4 leading-relaxed">
                A faction below 30 will send demands. A faction at 65 or above will stand with you
                when the train divides. Find their leaders aboard and talk to them.
              </p>
            </div>
          )}
          </div>
          </div>
        </aside>
        )}
      </main>

      <div
        aria-hidden
        className="frost-vignette pointer-events-none fixed inset-0 z-10 transition-opacity duration-700"
        style={{
          opacity:
            s.weather==="whiteout"?0.95
            :s.weather==="icestorm"?0.82
            :s.weather==="coldsnap"?0.72
            :s.weather==="clear"?0.30
            :0.55,
        }}
      />
      {s.started&&!s.over&&s.turbulence.severity==="severe"&&(
        <div aria-hidden className="turbulence-pulse pointer-events-none fixed inset-0 z-10"/>
      )}
      <div className="pointer-events-none absolute inset-x-2 top-2 z-20 flex flex-col gap-1.5" style={{paddingTop:"var(--safe-area-inset-top, 0px)"}}>
        <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="pointer-events-auto flex max-w-full flex-wrap items-center gap-1.5 rounded-2xl border border-white/15 bg-black/60 px-2 py-1 shadow-lg backdrop-blur">
          <TrainFront size={14} className="shrink-0 text-[var(--amber)]"/>
          <div className="min-w-0 leading-none">
            <div className="truncate font-cond text-[13px] font-bold tracking-wide">CH {Math.min(s.chapterIdx,4)+1} · DAY {s.day}</div>
            <div className="truncate font-mono2 text-[10px] text-[var(--muted)]">
              {s.distance.toFixed(1)} km · {s.started?(s.pace>0||s.throttle===0?`${paceKmh} km/h`:"pace —"):"pace —"} · <WeatherIcon size={10} className="inline"/> {weatherInfo.temp} · {weatherInfo.wind}
              {totalPower>16&&!sandbox?" · BROWNOUT":""}
            </div>
          </div>
          <button aria-label={s.paused?"Resume":"Pause"} onClick={()=>{s.paused=!s.paused;setTick(t=>t+1);}}
            className="rounded-full border border-white/15 p-1 hover:border-[var(--amber)]">
            {s.paused?<Play size={13}/>:<Pause size={13}/>}
          </button>
          <button aria-label="Restart" onClick={restart} className="rounded-full border border-white/15 p-1 hover:border-[var(--amber)]">
            <RotateCcw size={13}/>
          </button>
          <button aria-label={muted?"Unmute":"Mute"} onClick={()=>{const m=!muted; setMuted(m); sound.setMuted(m); sound.unlock();}}
            className="rounded-full border border-white/15 p-1 hover:border-[var(--amber)]">
            {muted?<VolumeX size={13}/>:<Volume2 size={13}/>}
          </button>
          <input className="hud-vol hidden w-14 min-[1400px]:block" type="range" min={0} max={1} step={0.01} aria-label="Volume"
            value={muted?0:vol}
            onChange={e=>{const v=Number(e.target.value); setVol(v); setMuted(false); sound.setMuted(false); sound.setVolume(v); sound.unlock();}}/>
          <button type="button" role="switch" aria-checked={sandbox} aria-label="Sandbox mode" data-testid="hud-sandbox"
            title={sandbox?"Sandbox mode ON — continuous journey, unlimited resources, no game over":"Turn on Sandbox mode"}
            onClick={()=>toggleSandbox()}
            className={`flex shrink-0 items-center gap-1 rounded-full border px-1.5 py-0.5 font-mono2 text-[10px] font-semibold tracking-wider transition-colors ${sandbox?"border-emerald-300/80 bg-emerald-500/25 text-emerald-200 shadow-[0_0_10px_rgba(52,211,153,0.55)]":"border-white/15 text-[var(--muted)] hover:border-emerald-300/60 hover:text-emerald-200"}`}>
            <InfinityIcon size={12}/>
            <span className="hidden sm:inline">SANDBOX</span>
            <span className={`rounded-full px-1 text-[9px] ${sandbox?"bg-emerald-400 text-black":"bg-white/10"}`}>{sandbox?"ON":"OFF"}</span>
          </button>
          <div className="flex shrink-0 items-center gap-px rounded-full border border-white/15 bg-black/30 p-px" role="group" aria-label="Train throttle" data-testid="hud-throttle">
            {THROTTLES.map(th=>{
              const active=s.throttle===th.v;
              const stopped=th.v===0&&active;
              return (
                <button key={th.label} type="button" aria-pressed={active} aria-label={th.name} title={th.name}
                  data-testid={`throttle-${th.label}`}
                  onClick={()=>setThrottle(th.v)}
                  className={`rounded-full px-1.5 py-0.5 font-mono2 text-[10px] font-semibold tracking-wide tabular-nums transition-colors ${active?(th.v===0?"bg-[var(--red)] text-white":"bg-[var(--amber)] text-black"):"text-[var(--muted)] hover:text-[var(--paper)]"}`}>
                  {stopped?(sandbox?`STOP · ${fmtClock(s.stopLeft)}`:`STOP · ${fmtClock(s.stopLeft)}`):th.label}
                </button>
              );
            })}
          </div>
        </div>
        <div className="pointer-events-auto flex items-center gap-1">
          {(()=>{const bh=getBiomeHud();return (
            <button data-testid="hud-continent"
              onClick={()=>{sound.play("biome");cycleBiome();setTick(t=>t+1);}}
              title={`${bh.label} (${bh.region}) — Landmark: ${bh.landmarkName}. Click or press B to jump to the next continent.`}
              className="flex items-center gap-1 rounded-full border border-white/15 bg-black/55 px-2 py-0.5 font-mono2 text-[10px] text-[#dbe6ee] backdrop-blur hover:border-[var(--amber)]">
              <span aria-hidden>{bh.icon}</span>
              <span className="whitespace-nowrap font-semibold text-[#ffd9a0]">{bh.label}</span>
              <span className="hidden md:inline whitespace-nowrap text-[var(--muted)]">· {bh.landmarkName}</span>
            </button>
          );})()}
          {(()=>{const th=getTrackHud();const gradeTxt=th.gradeDeg>=2?`+${th.gradeDeg}°`:th.gradeDeg<=-2?`${th.gradeDeg}°`:th.curveDeg!==0&&Math.abs(th.curveDeg)>=18?`${th.curveDeg>0?"↱":"↰"}${Math.abs(th.curveDeg)}°`:"";return (
            <button data-testid="hud-track"
              onClick={()=>{
                sound.play("biome");
                const next=cycleTrackSegment();
                setFlash(`${next.icon} ${next.label} — ${next.tagline}`);
                setTick(t=>t+1);
              }}
              title={`${th.label} — ${th.tagline}. Click or press T to jump to the next rail sector.`}
              className="flex items-center gap-1 rounded-full border border-white/15 bg-black/55 px-2 py-0.5 font-mono2 text-[10px] text-[#dbe6ee] backdrop-blur hover:border-[var(--amber)]">
              <span aria-hidden>{th.icon}</span>
              <span className="whitespace-nowrap font-semibold text-[#ff9f78]">{th.label}</span>
              {gradeTxt && <span className="whitespace-nowrap text-[var(--muted)] tabular-nums">{gradeTxt}</span>}
            </button>
          );})()}
          <button type="button" data-testid="hud-camera"
            onClick={()=>{
              sound.play("camera");
              const next=scene3dRef.current?.cycleCameraMode();
              if(next){
                setCamMode(next);
                setFlash(`Camera: ${next==="follow"?"3rd-Person View":next==="exterior"?"Exterior 3D View":next==="cutaway"?"3D Cutaway View":"Full Train Exterior"}`);
              }
            }}
            title="Cycle 3D camera view (V): 3rd-Person / Exterior 3D / 3D Cutaway / Full Train Exterior"
            className="flex items-center gap-1 rounded-full border border-[var(--amber)]/50 bg-black/55 px-2 py-0.5 font-mono2 text-[10px] text-[#ffd9a0] backdrop-blur hover:border-[var(--amber)]">
            <Camera size={11} className="text-[var(--amber)]"/>
            <span className="whitespace-nowrap">{camModeLabel}</span>
          </button>
          <div className="flex items-center overflow-hidden rounded-full border border-white/15 bg-black/55 backdrop-blur" role="group" aria-label="Camera zoom">
            <button type="button" data-testid="hud-zoom-out"
              aria-label="Zoom out"
              title="Zoom out (−)"
              onPointerDown={e=>{e.preventDefault();startZoomHold(1);}}
              onPointerUp={stopZoomHold}
              onPointerLeave={stopZoomHold}
              onPointerCancel={stopZoomHold}
              onKeyDown={e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();sound.play("camera");scene3dRef.current?.zoomOut();}}}
              className="flex h-6 w-6 items-center justify-center text-[#dbe6ee] transition-colors hover:bg-white/10 hover:text-[var(--amber)] active:bg-[var(--amber)] active:text-black select-none touch-none">
              <ZoomOut size={12}/>
            </button>
            <span aria-hidden className="h-3.5 w-px bg-white/15"/>
            <button type="button" data-testid="hud-zoom-in"
              aria-label="Zoom in"
              title="Zoom in (+)"
              onPointerDown={e=>{e.preventDefault();startZoomHold(-1);}}
              onPointerUp={stopZoomHold}
              onPointerLeave={stopZoomHold}
              onPointerCancel={stopZoomHold}
              onKeyDown={e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();sound.play("camera");scene3dRef.current?.zoomIn();}}}
              className="flex h-6 w-6 items-center justify-center text-[#dbe6ee] transition-colors hover:bg-white/10 hover:text-[var(--amber)] active:bg-[var(--amber)] active:text-black select-none touch-none">
              <ZoomIn size={12}/>
            </button>
          </div>
          {colabStatus.active&&(
            <span title={`Loaded ${colabStatus.count} Colab GPU assets (${colabStatus.generatedBy})`}
              className="rounded-full border border-emerald-300/60 bg-emerald-500/20 px-2 py-0.5 font-mono2 text-[9px] text-emerald-200">
              GPU · {colabStatus.count}
            </span>
          )}
        </div>
        <div className="pointer-events-auto flex max-w-full items-center justify-end gap-1">
          <div className="flex max-w-[70vw] items-center gap-1 overflow-x-auto">
            {resItems.map(({k,label,icon:Icon})=>{
              const v=s.res[k]; const danger=v<25;
              return (
                <div key={k} title={label} className={`flex items-center gap-1 rounded-full border bg-black/60 px-1.5 py-0.5 backdrop-blur ${danger?"danger-pulse border-[var(--red)]":"border-white/15"}`}>
                  <AssetImg src={`./assets/items/${k}.png`} alt={label} className="h-4 w-4 object-contain"
                    fallback={<Icon size={12} className={danger?"text-[var(--red)]":"text-[var(--muted)]"}/>}/>
                  <span className={`font-mono2 text-[11px] font-semibold ${danger?"text-[var(--red)]":""}`}>{Math.round(v)}</span>
                </div>
              );
            })}
          </div>
          <div title="Crew & passenger health" data-testid="hud-health"
            className={`flex items-center gap-1 rounded-full border bg-black/60 px-1.5 py-0.5 backdrop-blur ${s.health<25?"danger-pulse border-[var(--red)]":s.health<60?"border-[var(--amber)]/70":"border-white/15"}`}>
            <HeartPulse size={12} className={s.health<25?"text-[var(--red)]":s.health<60?"text-[var(--amber)]":"text-[var(--muted)]"}/>
            <span className={`font-mono2 text-[11px] font-semibold ${s.health<25?"text-[var(--red)]":s.health<60?"text-[var(--amber)]":""}`}>{Math.round(s.health)}</span>
          </div>
          <button type="button" data-testid="hud-passengers"
            aria-label="Open passenger manifest and role assignments"
            title="Passenger manifest & role assignments (P)"
            onClick={()=>{sound.play("drawer");openPassengersRef.current();}}
            className={`flex items-center gap-1 rounded-full border px-2 py-1 text-[11px] font-mono2 backdrop-blur ${drawer&&tab==="passengers"?"border-[var(--amber)] bg-[#241b0e] text-[var(--amber)]":"border-white/15 bg-black/60 hover:border-[var(--amber)]"}`}>
            <Users size={13}/>
            <span className="hidden sm:inline">PASSENGERS</span>
            <span className="sm:hidden">CREW</span>
          </button>
          <button aria-label={drawer?"Close command drawer":"Open command drawer"} title="Command drawer (Tab)"
            onClick={()=>{sound.play("drawer");setDrawer(d=>!d);}}
            className={`flex items-center gap-1 rounded-full border px-2 py-1 text-[11px] font-mono2 backdrop-blur ${drawer&&tab!=="passengers"?"border-[var(--amber)] bg-[#241b0e] text-[var(--amber)]":"border-white/15 bg-black/60 hover:border-[var(--amber)]"}`}>
            <PanelRight size={13}/>
            {s.started&&s.phase==="objectives"?`${objectivesDone}/${chapter.objectives.length}`:"CMD"}
          </button>
        </div>
        </div>

        {landmarkBanner&&s.started&&!s.over&&(
          <div data-testid="landmark-banner"
            className="toast-in self-center rounded-lg border border-[var(--amber)]/65 bg-[#0d1218]/85 px-4 py-2 text-center shadow-2xl backdrop-blur-md">
            <p className="font-mono2 text-[9px] tracking-[0.22em] text-[var(--amber)]">
              NOW ENTERING · {landmarkBanner.name.toUpperCase()} — {landmarkBanner.region.toUpperCase()}
            </p>
            <p className="font-cond text-xl font-bold tracking-wide text-[#f2ead8] leading-tight">
              <span className="mr-1.5" aria-hidden>{landmarkBanner.icon}</span>{landmarkBanner.landmark}
            </p>
            <p className="font-mono2 text-[10px] text-[#c8cfd4]">{landmarkBanner.tagline}</p>
          </div>
        )}

        {s.started&&!s.over&&s.phase==="objectives"&&nextObjective&&(
          <button onClick={()=>{setTab("story");setDrawer(true);}}
            title={nextObjective.label}
            className="pointer-events-auto self-start min-w-0 max-w-full truncate rounded border border-[var(--amber)]/40 bg-black/55 px-2 py-1 text-left font-mono2 text-[10px] text-[#ffd9a0] backdrop-blur hover:border-[var(--amber)]">
            <ScrollText size={11} className="mr-1 inline"/>{objectivesDone}/{chapter.objectives.length} · {nextObjective.label}
          </button>
        )}

        {s.started&&!s.over&&s.turbulence.severity!=="none"&&(
          <div data-testid="hud-turbulence"
            className={`toast-in self-center max-w-[min(520px,92vw)] rounded-md border px-3 py-1.5 text-center font-mono2 text-[11px] tracking-wider shadow-xl backdrop-blur-md ${
              s.turbulence.severity==="severe"
                ?"danger-pulse border-[var(--red)] bg-[#2a0c0b]/88 text-[#ffd0c8]"
                :"border-[var(--amber)]/80 bg-[#1e1508]/85 text-[#ffe1a8]"
            }`}>
            <span className="font-bold">
              {s.turbulence.severity==="severe"?"⚠ SEVERE TURBULENCE — EMERGENCY STOP":"⚠ MILD TURBULENCE"}
            </span>
            <span className="mx-1.5 opacity-60">·</span>
            <span>{s.turbulence.causeLabel}</span>
            <span className="ml-2 tabular-nums opacity-80">{Math.ceil(s.turbulence.timeLeft)}s</span>
          </div>
        )}

        {s.started&&!s.over&&s.throttle===0&&(
          <div data-testid="stop-badge"
            className={`self-center max-w-full truncate rounded border px-2 py-1 font-mono2 text-[10px] tracking-wider backdrop-blur ${sandbox?"border-emerald-300/60 bg-black/65 text-emerald-200":"danger-pulse border-[var(--red)] bg-[#2a0d0d]/80 text-[#ffb3a8]"}`}>
            {sandbox?`STOPPED · SAFE · AUTO ${fmtClock(s.stopLeft)}`:`FREEZING -10%/m · HP ${Math.round(s.health)} · AUTO ${fmtClock(s.stopLeft)}`}
          </div>
        )}

        {flash&&s.started&&!dialogue&&(
          <div className="self-center max-w-[min(520px,92vw)] rounded border border-[var(--amber)]/40 bg-black/70 px-3 py-1 text-center font-mono2 text-[11px] text-[#ffd9a0] [overflow-wrap:anywhere]">{flash}</div>
        )}
        {autoToast&&(
          <div className="toast-in self-center max-w-[min(480px,92vw)] rounded border border-[var(--green)]/60 bg-[#12210f]/90 px-3 py-1.5 text-center font-mono2 text-[11px] text-[#d5ecc8]">{autoToast}</div>
        )}
      </div>

      {s.started&&!s.over&&(
        <>
          <button ref={promptBtnRef} onClick={doInteract}
            style={{display:"none"}}
            className="absolute z-20 max-w-[230px] -translate-x-1/2 -translate-y-full truncate rounded-full border border-[var(--amber)]/75 bg-black/75 px-2.5 py-1 text-[12px] text-[#ffd9a0] shadow-lg backdrop-blur hover:bg-[#1f160a]">
            <span className="mr-1 font-mono2 text-[10px] text-[var(--amber)]">[E]</span>
            {activePromptLocoObj?activePromptLocoObj.label:nearNpc?`Talk · ${nearNpc.name.split(" ")[0]}`:near.action.label}
          </button>
          <button ref={ladderBtnRef} onClick={()=>tryClimb(s.floor===0?1:0)}
            style={{display:"none"}}
            className="absolute z-20 max-w-[200px] -translate-x-1/2 -translate-y-1/2 truncate rounded-full border border-white/35 bg-black/75 px-2.5 py-1 text-[11px] font-mono2 text-[#eef3f7] shadow-lg backdrop-blur hover:border-[var(--amber)]">
            <span className="mr-1 text-[var(--amber)]">[Space]</span>
            {s.floor===0?"↑ Upper Deck":"↓ Lower Deck"}
          </button>
        </>
      )}

      {s.started&&!s.over&&<div className="absolute bottom-2 left-1/2 z-20 flex max-w-[96vw] -translate-x-1/2 items-center gap-1" aria-label="Carriages, rear to locomotive">
        <span className="hidden font-mono2 text-[9px] tracking-widest text-[var(--muted)] sm:block">REAR</span>
        <div className="flex gap-0.5 overflow-x-auto">
          {s.carriages.map((c,i)=>(
            <button key={c.id} onClick={()=>walkToCarriage(i)}
              className={`w-11 shrink-0 rounded border px-1 py-1 text-left sm:w-14 ${i===nearIdx?"border-[var(--amber)] bg-[#241b0e]":"border-white/10 bg-black/55 hover:border-white/30"}`}>
              <span className="block truncate font-mono2 text-[9px] font-semibold">{c.short}</span>
              <span className="mt-0.5 block h-0.5 overflow-hidden rounded bg-black/50">
                <span className="block h-full" style={{width:`${c.condition}%`,background:c.condition>55?"var(--green)":c.condition>30?"var(--amber)":"var(--red)"}}/>
              </span>
            </button>
          ))}
        </div>
        <span className="hidden font-mono2 text-[9px] tracking-widest text-[var(--muted)] sm:block">LOCO</span>
      </div>}

      {/* dialogue */}
      {dialogue&&dlgNpc&&(
        <div className="fixed inset-0 z-50 overflow-y-auto bg-black/60 pt-[max(1rem,var(--safe-area-inset-top))] pb-4 px-3">
          <div className="min-h-full flex items-end sm:items-center justify-center">
            <div className="fade-up w-full max-w-[600px] bg-[#10161d] border border-[var(--amber)]/60 rounded-lg overflow-hidden">
              <div className="flex items-center gap-3 px-5 py-3.5 bg-[#1a1409] border-b border-[var(--amber)]/40">
                <span className="w-12 h-12 rounded-full flex items-center justify-center font-cond font-bold text-lg shrink-0"
                  style={{background:dlgNpc.coat,color:"#f2ead8"}}>
                  {dlgNpc.name.split(" ").map(p=>p[0]).slice(0,2).join("")}
                </span>
                <div className="min-w-0">
                  <h2 className="font-cond text-2xl font-bold leading-none truncate">{dlgNpc.leader?"◆ ":""}{dlgNpc.name}</h2>
                  <p className="font-mono2 text-[11px] text-[var(--muted)] truncate">
                    {dlgNpc.role} · {factionName(dlgNpc.faction)} {Math.round(s.factions[dlgNpc.faction])}
                  </p>
                </div>
              </div>
              <p className="px-5 py-4 text-sm sm:text-[15px] leading-relaxed text-[#e2ddd0] [overflow-wrap:anywhere]">
                “{dialogue.message||npcLine(dlgNpc)}”
              </p>
              <div className="px-5 pb-5 space-y-2">
                <button
                  disabled={dlgNpc.listenedCh===s.chapterIdx}
                  onClick={()=>{
                    dlgNpc.listenedCh=s.chapterIdx;
                    s.factions[dlgNpc.faction]=clamp(s.factions[dlgNpc.faction]+3);
                    s.res.morale=clamp(s.res.morale+1);
                    setDialogue({npcId:dlgNpc.id,message:dlgNpc.lore}); setTick(t=>t+1);
                  }}
                  className="w-full text-left border border-[var(--line)] hover:border-[var(--amber)] hover:bg-[#1d1710] rounded p-3">
                  <span className="font-semibold text-sm">Listen properly</span>
                  <span className="block text-xs text-[var(--muted)] mt-0.5">
                    {dlgNpc.listenedCh===s.chapterIdx?"You have heard them out this chapter.":`Hear what ${dlgNpc.name.split(" ")[0]} really thinks · ${factionName(dlgNpc.faction)} +3`}
                  </span>
                </button>
                <button
                  disabled={dlgNpc.helpedCh===s.chapterIdx||!canAfford(dlgNpc.helpCost)}
                  onClick={()=>{
                    if(!sandboxRef.current) for(const k in dlgNpc.helpCost) s.res[k as ResKey]=clamp(s.res[k as ResKey]-(dlgNpc.helpCost[k as ResKey]||0));
                    applyRes(s,dlgNpc.helpGain);
                    s.factions[dlgNpc.faction]=clamp(s.factions[dlgNpc.faction]+4);
                    dlgNpc.helpedCh=s.chapterIdx;
                    say(dlgNpc.helpText);
                    setDialogue({npcId:dlgNpc.id,message:dlgNpc.helpText}); setTick(t=>t+1);
                  }}
                  className="w-full text-left border border-[var(--line)] hover:border-[var(--amber)] hover:bg-[#1d1710] rounded p-3">
                  <span className="font-semibold text-sm">{dlgNpc.helpLabel}</span>
                  <span className="block text-xs text-[var(--muted)] mt-0.5">
                    {dlgNpc.helpedCh===s.chapterIdx?"Done, this chapter.":`Costs: ${costText(dlgNpc.helpCost)} · ${factionName(dlgNpc.faction)} +4`}
                  </span>
                </button>
                <div className="border border-[var(--line)] rounded p-3 bg-black/25">
                  <div className="flex items-center gap-2">
                    <label htmlFor="dlg-role-select" className="font-mono2 text-[10px] tracking-widest text-[var(--muted)] shrink-0">
                      RE-ASSIGN ROLE
                    </label>
                    <select id="dlg-role-select" value={dlgNpc.roleId??"__default__"}
                      onChange={e=>reassignNpcRole(dlgNpc.id,e.target.value)}
                      className="min-w-0 flex-1 rounded border border-[var(--line)] bg-[#0f161e] px-2 py-1 text-xs text-[var(--paper)] focus:border-[var(--amber)] focus:outline-none">
                      <option value="__default__">{DEFAULT_NPC_BY_ID[dlgNpc.id].role} (Default · {carShortById[DEFAULT_NPC_BY_ID[dlgNpc.id].car]??DEFAULT_NPC_BY_ID[dlgNpc.id].car.toUpperCase()})</option>
                      {ROLE_CATALOG.map(r=>(
                        <option key={r.id} value={r.id}>
                          {r.title} · {carShortById[r.car]??r.car.toUpperCase()} ({r.floor===1?"Upper":"Lower"})
                        </option>
                      ))}
                    </select>
                    {isNpcReassigned(dlgNpc)&&(
                      <button type="button" title="Restore original role" onClick={()=>reassignNpcRole(dlgNpc.id,"__default__")}
                        className="shrink-0 rounded border border-[var(--line)] hover:border-[var(--amber)] p-1.5 text-[var(--muted)] hover:text-[#ffd9a0]">
                        <RotateCcw size={12}/>
                      </button>
                    )}
                  </div>
                </div>
                <button onClick={()=>setDialogue(null)}
                  className="w-full bg-[var(--amber)] hover:bg-[var(--amber2)] text-black font-cond font-bold tracking-[0.12em] text-lg rounded py-2.5">
                  BACK TO THE TRAIN
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {event&&!s.over&&(
        <div className="fade-up absolute top-12 z-40 flex w-[min(290px,calc(100vw-1.5rem))] max-w-[290px] flex-col overflow-hidden rounded-md border border-[var(--amber)]/45 bg-[#0d1218]/75 shadow-lg backdrop-blur-sm"
          style={{right:drawer?"min(408px,94vw)":"0.75rem"}}>
          <div className="h-[2px] bg-black/50">
            <div className="h-full bg-[var(--amber)]" style={{width:Math.max(0,Math.min(100,(countdown/20)*100))+"%"}}/>
          </div>
          <div className="flex items-center gap-1.5 px-2.5 pt-1.5 pb-1">
            <div className="min-w-0 flex-1">
              {event.ev.kicker&&!eventMin&&<p className="truncate font-mono2 text-[8px] tracking-[0.16em] text-[var(--amber)]/90">{event.ev.kicker.toUpperCase()}</p>}
              <h2 className="truncate font-cond text-xs font-bold leading-tight">{event.ev.title}</h2>
            </div>
            <span className="shrink-0 font-mono2 text-[10px] text-[var(--amber)]">{Math.ceil(countdown)}s</span>
            <button aria-label={eventMin?"Expand event":"Minimize event"} title={eventMin?"Expand":"Minimize"}
              onClick={()=>setEventMin(m=>!m)}
              className="h-4 w-4 shrink-0 rounded border border-white/15 font-mono2 text-[10px] leading-none text-[var(--muted)] hover:border-[var(--amber)] hover:text-[var(--amber)]">
              {eventMin?"+":"−"}
            </button>
          </div>
          {!eventMin&&(
            <div className="px-2.5 pb-2">
              <p onClick={()=>setEventBodyOpen(o=>!o)} title={eventBodyOpen?"Collapse":"Read more"}
                className={"cursor-pointer text-[10px] leading-snug text-[#d8dde0] "+(eventBodyOpen?"":"line-clamp-2")}>
                {typeof event.ev.body==="function"?event.ev.body(s):event.ev.body}
              </p>
              <div className="mt-1.5 flex flex-col gap-1">
                {event.ev.choices.map((c,i)=>{
                  const locked=!!c.lockedFlag&&!s.flags[c.lockedFlag];
                  const isDefault=i===defaultChoice;
                  return (
                    <button key={i} onClick={()=>applyChoice(i)} disabled={locked} title={locked?c.lockNote:c.detail}
                      className={"flex w-full items-center gap-1.5 rounded-full border px-1.5 py-0.5 text-left "+(locked?"border-[var(--line)] opacity-55":"border-white/10 hover:border-[var(--amber)] hover:bg-[#1d1710]/80")}>
                      <span className="flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-sm border border-[var(--amber)]/50 font-mono2 text-[9px] text-[var(--amber)]">{locked?<Lock size={9}/>:i+1}</span>
                      <span className="truncate text-[10px] font-semibold">{c.label}</span>
                      {isDefault&&<span className="ml-auto shrink-0 font-mono2 text-[8px] tracking-wider text-[var(--amber)]/80">DEFAULT</span>}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
