import { useEffect, useRef, useState, useCallback, type ReactNode } from "react";
import {
  Wheat, Droplets, Zap, Thermometer, HeartPulse, Shield, Wrench, Users,
  Play, Pause, ChevronLeft, ChevronRight, Hand, Gauge, TrainFront,
  Snowflake, Flame, Package, RotateCcw, Radio, Landmark, Cog,
  MessageCircle, ArrowUp, ArrowDown, Check, Lock, ScrollText, Wind, CloudSnow, Sun,
  Volume2, VolumeX, PanelRight, Infinity as InfinityIcon,
} from "lucide-react";
// @ts-ignore
import trainImg from "./assets/train-ref.png";
import { sound } from "./sound";
import { drawBiomeBackground, drawBiomeForeground, cycleBiome, getBiomeHud } from "./biomes";

/* ================= types ================= */
type ResKey = "food"|"water"|"heat"|"medicine"|"parts"|"morale"|"order";
type FactionKey = "directorate"|"guild"|"commons"|"rear"|"independents";
type Weather = "clear"|"snow"|"whiteout"|"coldsnap";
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
interface Npc extends NpcDef { x:number; dir:number; pauseT:number; listenedCh:number; helpedCh:number; phase:number }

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
    {id:"security",name:"Security — Detention",short:"SEC",pop:650,condition:76,power:1,color:"#2c3138",glow:"#b8c4cc",
     desc:"Policing, checkpoints between classes, and cells that are never quite empty.",
     action:{label:"Patrol the corridors",detail:"Order rises. So does resentment",cost:{},gain:{order:8,morale:-4},faction:{directorate:5,rear:-6,commons:-3}},
     upgrades:up(["Civilian liaison officers","Order with less fear",16],["Restorative justice wing","Fewer cells, more mediation",22])},
    {id:"rear",name:"Rear Compartments",short:"REAR",pop:1120,condition:44,power:0,color:"#322c30",glow:"#c98a7a",
     desc:"Overcrowded bunks near the tail. Many here have never seen the front of their own train.",
     action:{label:"Open the heating vents",detail:"Send executive heat to the rear",cost:{heat:8},gain:{morale:8},faction:{rear:10,directorate:-6,commons:4}},
     upgrades:up(["Insulation & sealed seams","The rear stops bleeding heat",16],["Rear clinic & schoolroom","Care and lessons at the tail",24])},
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
/* Carriage cutaways are drawn into the interior box (x+2, y+2, w-4, carH-4).
   Edge-to-edge renders (GB-17): lower floor at the bottom edge (1.0), upper mezzanine at 0.52 of the image.
   Legacy renders carry transparent margins, baked wheels and (loco) a smokestack, so their hull is
   measured at load and cropped to fill the same box; their deck rows are mapped through that crop. */
const DECK_ROWS:Record<string,{upper:number;lower:number}>={
  rear:{upper:189,lower:276}, residential:{upper:189,lower:274}, engineering:{upper:200,lower:276},
  industrial:{upper:198,lower:285}, water:{upper:189,lower:287}, agri:{upper:188,lower:282},
  medical:{upper:194,lower:295}, security:{upper:196,lower:274}, exec:{upper:192,lower:284},
  loco:{upper:222,lower:283},
};
const deckRows=(id:string)=>DECK_ROWS[id]||{upper:190,lower:282};
interface SpriteCrop { sx:number; sy:number; sw:number; sh:number; edge:boolean; top:number }
const carriageCrops:Record<string,SpriteCrop> = {};
function measureCrop(img:HTMLImageElement):SpriteCrop{
  const W=img.naturalWidth,H=img.naturalHeight;
  const full:SpriteCrop={sx:0,sy:0,sw:W,sh:H,edge:true,top:0};
  try{
    const c=document.createElement("canvas");c.width=W;c.height=H;
    const cx=c.getContext("2d"); if(!cx) return full;
    cx.drawImage(img,0,0);
    const d=cx.getImageData(0,0,W,H).data;
    const rowCount=new Array(H).fill(0);
    let minX=W,minY=H,maxX=-1,maxY=-1;
    for(let y=0;y<H;y++)for(let x=0;x<W;x++){
      if(d[(y*W+x)*4+3]>40){ rowCount[y]++; if(x<minX)minX=x; if(x>maxX)maxX=x; if(y<minY)minY=y; if(y>maxY)maxY=y; }
    }
    if(maxX<0) return full;
    const edge=minX<=W*0.02 && minY<=H*0.02 && maxX>=W*0.98-1 && maxY>=H*0.98-1;
    if(edge) return full;
    let top=minY, bot=maxY;
    for(let y=0;y<H;y++) if(rowCount[y]>W*0.45){ top=y; break; }
    for(let y=H-1;y>=0;y--) if(rowCount[y]>W*0.45){ bot=y; break; }
    let left=W,right=-1;
    for(let y=top;y<=bot;y++)for(let x=0;x<W;x++){
      if(d[(y*W+x)*4+3]>40){ if(x<left)left=x; if(x>right)right=x; }
    }
    if(right<left||bot<=top) return full;
    return {sx:left,sy:top,sw:right-left+1,sh:bot-top+1,edge:false,top:minY};
  }catch{ return full; }
}
/* Concept-art cutaways (GB-31) fill the whole car box (x, y, w, carH); feet stand on the painted
   mezzanine (≈0.52) and the painted lower floor (≈0.945), just above the bottom hull rim. */
const deckScreenY=(id:string,floor:number,y:number,carH:number)=>{
  const destTop=y, destH=carH;
  const crop=carriageCrops[id];
  if(!crop||crop.edge) return floor===1 ? destTop+0.52*destH : destTop+0.945*destH;
  const rows=deckRows(id);
  const row=floor===1?rows.upper:rows.lower;
  return destTop+((row-crop.sy)/crop.sh)*destH;
};


const CARRIAGE_ORDER = ["security","rear","residential","engineering","industrial","water","agri","medical","exec","loco"] as const;
const PROP_BY_CAR:Record<string,string> = {
  loco:"reactor-core", exec:"council-table", security:"security-console", medical:"med-bed",
  agri:"hydro-rack", water:"water-tank", industrial:"cargo-crate", engineering:"workshop-gear",
  residential:"bunk-bed", rear:"bunk-bed",
};
const carriageSprites:Record<string,HTMLImageElement> = {};
for(const id of CARRIAGE_ORDER){
  const img = new Image();
  img.decoding = "async";
  img.onload = ()=>{ carriageCrops[id] = measureCrop(img); carriageSprites[id] = img; };
  img.src = `./assets/carriages/${id}.png?v=9`;
}

type CharPose = "idle" | "walk1" | "walk2";
const CHAR_IDS = [
  "dara","guard_1","guard_2","prisoner_1","prisoner_2","prisoner_3",
  "juno","sef","tail_1","tail_2","tail_3","child_1","child_2",
  "nia","ana","worker_1","worker_2","worker_3",
  "mara","roxy","boris","engineer_1","technician_1",
  "kenji","water_tech_1","lucia","grower_1","grower_2",
  "amara","yusuf","patient_1","patient_2","patient_3",
  "voss","tomas","steward_1","pilot_1","stoker_1",
] as const;
const CHAR_SPRITE_VER = 11;
const charSprites: Record<string, Partial<Record<CharPose, HTMLImageElement>>> = {};
for (const id of CHAR_IDS) {
  charSprites[id] = {};
  for (const pose of ["idle", "walk1", "walk2"] as const) {
    const img = new Image();
    img.decoding = "async";
    img.onload = () => { charSprites[id][pose] = img; };
    img.src = `./assets/characters/${id}_${pose}.png?v=${CHAR_SPRITE_VER}`;
  }
}
const NPC_SPRITE_MAP: Record<string, string> = {
  ilya: "pilot_1",
  priya: "stoker_1",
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
  playerX:number; facing:number; walking:boolean; floor:0|1;
  climb:{from:0|1;to:0|1;t:number;x:number}|null; targetX:number|null;
  chapterIdx:number; phase:"intro"|"objectives"|"climax"|"done";
  flags:Record<string,boolean>; policies:Record<PolicyKey,string>; policyCd:number;
  weather:Weather; weatherT:number; nextEventIn:number; log:string[]; time:number;
  throttle:number; throttleCur:number; resumeThrottle:number; stopLeft:number; steamT:number;
  health:number; // crew & passenger health, 0-100 (drains while stopped in normal mode)
  counters:{actions:number;repairs:number;upgrades:number;talks:number};
}
function freshState():GState{
  const cars=initialCarriages();
  const carIdx=(id:string)=>cars.findIndex(c=>c.id===id);
  return {
    started:false,paused:false,over:null,ending:null,
    distance:0,day:1,pop:8000,speedBoost:0,pace:0,
    res:{food:62,water:58,heat:55,medicine:48,parts:42,morale:52,order:58},
    factions:{directorate:55,guild:52,commons:46,rear:34,independents:50},
    carriages:cars,
    npcs:NPC_DEFS.map((d,i)=>({...d,x:carIdx(d.car)*CAR_W+d.fx*CAR_W,dir:i%2?1:-1,pauseT:i*0.7,listenedCh:-1,helpedCh:-1,phase:i*1.7})),
    playerX:CAR_W*8.5,facing:-1,walking:false,floor:0,climb:null,targetX:null,
    chapterIdx:0,phase:"intro",flags:{},
    policies:{ration:"standard",movement:"passes",labour:"standard"},policyCd:0,
    weather:"snow",weatherT:40,nextEventIn:55,
    log:["Day 1 — You take command of the Meridian."],time:0,
    throttle:1,throttleCur:1,resumeThrottle:1,stopLeft:0,steamT:0,
    health:100,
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
  const canvasRef=useRef<HTMLCanvasElement|null>(null);
  const [,setTick]=useState(0);
  const [event,setEvent]=useState<{ev:GameEvent;kind:EventKind}|null>(null);
  const [dialogue,setDialogue]=useState<{npcId:string;message:string|null}|null>(null);
  const [tab,setTab]=useState<"car"|"story"|"decrees"|"factions">("car");
  const [flash,setFlash]=useState("");
  const [drawer,setDrawer]=useState(false);
  const [eventMin,setEventMin]=useState(false);
  const [eventBodyOpen,setEventBodyOpen]=useState(false);
  const [autoToast,setAutoToast]=useState("");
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
  const toastTimerRef=useRef(0);
  const stageRef=useRef<HTMLDivElement|null>(null);
  drawerToggleRef.current=()=>setDrawer(d=>!d);

  const say=(msg:string)=>{ g.current.log=[msg,...g.current.log].slice(0,7); setFlash(msg); };
  const applyRes=(s:GState,r?:Partial<Record<ResKey,number>>)=>{ if(r) for(const k in r) s.res[k as ResKey]=clamp(s.res[k as ResKey]+(r[k as ResKey]||0)); };
  const applyFaction=(s:GState,r?:Partial<Record<FactionKey,number>>)=>{ if(r) for(const k in r) s.factions[k as FactionKey]=clamp(s.factions[k as FactionKey]+(r[k as FactionKey]||0)); };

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
      if(s.chapterIdx<5) setTimeout(()=>openChapterEvent(s.chapterIdx,"intro"),60);
    } else setEvent(null);
    setTick(t=>t+1);
  },[openChapterEvent]);
  applyChoiceRef.current=applyChoice;

  /* ---------- simulation + render loop ---------- */
  useEffect(()=>{
    let raf=0,last=performance.now(),uiAcc=0,lastCar=-1;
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
        /* movement */
        const left=keys.current["arrowleft"]||keys.current["a"]||keys.current["left"];
        const right=keys.current["arrowright"]||keys.current["d"]||keys.current["right"];
        if(left||right) s.targetX=null;
        let move=0;
        if(left) move=-1; else if(right) move=1;
        else if(s.targetX!==null){
          const d=s.targetX-s.playerX;
          if(Math.abs(d)<8) s.targetX=null; else move=Math.sign(d);
        }
        s.walking=move!==0 && !s.climb;
        if(s.walking){ s.playerX+=move*225*dt; s.facing=move; }
        s.playerX=clamp(s.playerX,36,CAR_W*s.carriages.length-36);
        if(s.climb){ s.climb.t+=dt/0.45; s.playerX+=(s.climb.x-s.playerX)*Math.min(1,dt*10);
          if(s.climb.t>=1){ s.floor=s.climb.to; s.climb=null; } }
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
        /* weather */
        s.weatherT-=dt;
        if(s.weatherT<=0){
          const roll=Math.random();
          s.weather=roll<0.3?"clear":roll<0.62?"snow":roll<0.82?"whiteout":"coldsnap";
          s.weatherT=38+Math.random()*30;
          say(s.weather==="whiteout"?"Whiteout. The world ends at the windows."
            :s.weather==="coldsnap"?"Cold snap: −58°C. Heat is bleeding from every seam."
            :s.weather==="clear"?"The sky clears. Aurora over the white."
            :"Snowfall settles over the line.");
        }
        if(s.policyCd>0) s.policyCd-=dt;
        /* systems */
        const car=(id:string)=>s.carriages.find(c=>c.id===id)!;
        const totalPower=s.carriages.reduce((a,c)=>a+c.power,0);
        const brownout=totalPower>16 && !sandboxRef.current;
        const labourMult=s.policies.labour==="conscription"?1.16:s.policies.labour==="rest"?0.88:1;
        const eff=(c:Carriage)=>(c.power===0?0.15:c.power===1?0.6:c.power===2?1:1.35)*(0.35+c.condition/130)*(brownout?0.65:1)*labourMult;
        const up=(id:string,i:number)=>car(id).upgrades[i].bought&&car(id).power>0?1:0;
        const loco=car("loco");
        const weatherSpeed=s.weather==="whiteout"?0.55:s.weather==="coldsnap"?0.85:1;
        /* throttle: smooth ease toward the target multiplier */
        if(s.throttle===0 && s.stopLeft>0){
          s.stopLeft-=dt;
          if(s.stopLeft<=0){
            s.stopLeft=0; s.throttle=s.resumeThrottle>0?s.resumeThrottle:1;
            say(`Auto-resume — the Meridian rolls again at ${s.throttle===1?"cruise":s.throttle<1?"slow":"fast"}.`);
          }
        }
        const gap=s.throttle-s.throttleCur;
        s.throttleCur+=gap*(1-Math.exp(-dt*0.9));
        if(Math.abs(s.throttle-s.throttleCur)<0.004) s.throttleCur=s.throttle;
        s.steamT+=dt*s.throttleCur;
        /* stopped in normal mode: everyone loses 10% health per minute */
        if(s.throttle===0 && !sandboxRef.current){
          s.health=clamp(s.health-dt*STOP_HEALTH_DRAIN_PER_SEC);
        }
        const speed=(0.075+0.115*eff(loco))*(s.speedBoost>0?1.7:1)*weatherSpeed*(1+0.12*up("loco",1))*s.throttleCur;
        s.pace=speed; paceNow=speed;
        s.distance+=speed*dt;
        s.day=1+Math.floor(s.distance/6);
        if(s.speedBoost>0)s.speedBoost-=dt;
        const rationFood=s.policies.ration==="austerity"?0.07:s.policies.ration==="equal"?-0.05:0;
        s.res.food=clamp(s.res.food+(0.68*eff(car("agri"))*(1+0.3*up("agri",0)+0.2*up("agri",1))-0.62+rationFood)*dt);
        s.res.water=clamp(s.res.water+(0.66*eff(car("water"))*(1+0.3*up("water",0)+0.2*up("water",1))-0.55)*dt);
        const coldDrain=s.weather==="coldsnap"?0.16:s.weather==="whiteout"?0.05:0;
        s.res.heat=clamp(s.res.heat+(0.50*eff(loco)+0.15*eff(car("engineering"))+0.10*up("loco",0)+0.06*up("rear",0)-0.68-coldDrain)*dt);
        s.res.medicine=clamp(s.res.medicine+(0.18*eff(car("medical"))*(1+0.6*up("medical",0))-0.16)*dt);
        s.res.parts=clamp(s.res.parts+(0.38*eff(car("industrial"))*(1+0.3*up("industrial",0)+0.2*up("industrial",1))-0.14)*dt);
        const avgFaction=Object.values(s.factions).reduce((a,b)=>a+b,0)/5;
        const shortage=(s.res.food<25?1:0)+(s.res.water<25?1:0)+(s.res.heat<25?1:0);
        const policyMorale=(s.policies.ration==="equal"?0.035:s.policies.ration==="austerity"?-0.045:0)
          +(s.policies.movement==="open"?0.03:s.policies.movement==="curfew"?-0.035:0)
          +(s.policies.labour==="rest"?0.035:s.policies.labour==="conscription"?-0.04:0)
          +0.02*up("residential",0)+0.015*up("rear",1)+0.015*up("agri",1);
        s.res.morale=clamp(s.res.morale+((avgFaction-50)*0.006-shortage*0.16+policyMorale)*dt);
        const policyOrder=(s.policies.movement==="curfew"?0.04:s.policies.movement==="open"?-0.03:0)
          +0.02*up("exec",0)+0.015*up("security",0)+0.015*up("exec",1);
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
        for(const k in drift) s.factions[k as FactionKey]=clamp(s.factions[k as FactionKey]+(drift[k as FactionKey]||0)*dt);
        /* wear */
        const wearMult=1-0.35*up("engineering",0);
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
        /* random / demand events */
        if(!s.over && !eventRef.current && s.phase==="objectives" && !sandboxRef.current){
          s.nextEventIn-=dt;
          if(s.nextEventIn<=0){
            s.nextEventIn=55+Math.random()*35;
            const hostile=FACTIONS.filter(f=>s.factions[f.key]<32);
            if(hostile.length && Math.random()<0.55){
              const f=hostile[Math.floor(Math.random()*hostile.length)];
              raiseEvent({
                kicker:"A demand arrives",title:`${f.name} demand an audience`,
                body:`${f.leader} waits in the coupling with a written list. ${f.note} Their patience is not on the list.`,
                choices:[
                  {label:"Meet the demand",detail:"Concessions, supplies, respect",res:{food:-5,heat:-4,morale:4},faction:{[f.key]:12} as Partial<Record<FactionKey,number>>},
                  {label:"Promise, vaguely",detail:"Words are cheaper than soup",res:{order:-2},faction:{[f.key]:3} as Partial<Record<FactionKey,number>>},
                  {label:"Refuse, publicly",detail:"No faction dictates to command",res:{order:5,morale:-4},faction:{[f.key]:-9,directorate:3} as Partial<Record<FactionKey,number>>},
                ]},"demand");
            } else {
              raiseEvent(RANDOM_EVENTS[Math.floor(Math.random()*RANDOM_EVENTS.length)],"random");
            }
          }
        }
        uiAcc+=dt;
        if(uiAcc>0.15){uiAcc=0;setTick(t=>t+1);}
      }
      sound.sync(dt,{
        running:s.started && !s.paused && !s.over && !dialogueBusy,
        pace:s.started && !s.paused && !s.over && !dialogueBusy ? paceNow : 0,
        walking:s.walking && s.started && !s.paused && !s.over && !dialogueBusy,
      });
      draw();
    };
    raf=requestAnimationFrame(loop);
    return ()=>cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[]);

  /* keyboard */
  useEffect(()=>{
    const arm=()=>sound.unlock();
    const down=(e:KeyboardEvent)=>{
      const k=e.key.toLowerCase();
      sound.unlock();
      const tag=(e.target as HTMLElement|null)?.tagName;
      if(tag==="INPUT"||tag==="TEXTAREA"){ keys.current[k]=true; return; }
      keys.current[k]=true;
      if(["arrowleft","arrowright","arrowup","arrowdown"," ","tab"].includes(k)) e.preventDefault();
      if(k==="tab"){ drawerToggleRef.current(); return; }
      if(k==="b"){ cycleBiome(); setTick(t=>t+1); return; }
      if(eventRef.current && ["1","2","3","4"].includes(k)){
        applyChoiceRef.current(Number(k)-1);
        return;
      }
      if(k==="e"||k===" ") doInteract();
      if(k==="w"||k==="arrowup") tryClimb(1);
      if(k==="s"||k==="arrowdown") tryClimb(0);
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
  const nearLadder=Math.abs(s.playerX-ladderX)<34 && !s.climb;
  const nearNpc=s.npcs
    .filter(n=>n.floor===s.floor && Math.abs(n.x-s.playerX)<52)
    .sort((a,b)=>Math.abs(a.x-s.playerX)-Math.abs(b.x-s.playerX))[0];
  const chapter=CHAPTERS[Math.min(s.chapterIdx,4)];
  const objectivesDone=chapter.objectives.filter(o=>o.check(s)).length;

  function canAfford(cost:Partial<Record<ResKey,number>>){
    if(sandboxRef.current) return true;
    return Object.entries(cost).every(([k,v])=>s.res[k as ResKey]>=(v||0));
  }
  function tryClimb(to:0|1){
    const st=g.current;
    if(!st.started||st.over||dialogueRef.current||st.climb||st.floor===to) return;
    const i=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
    const lx=i*CAR_W+ladderFx(i)*CAR_W;
    if(Math.abs(st.playerX-lx)<40){ st.climb={from:st.floor,to,t:0,x:lx}; st.targetX=null; setTick(t=>t+1); }
    else { st.targetX=lx; say("Heading for the ladder…"); setTick(t=>t+1); }
  }
  function doInteract(){
    const st=g.current;
    if(!st.started||st.over||dialogueRef.current) return;
    const npc=st.npcs.filter(n=>n.floor===st.floor&&Math.abs(n.x-st.playerX)<52)
      .sort((a,b)=>Math.abs(a.x-st.playerX)-Math.abs(b.x-st.playerX))[0];
    if(npc){ openDialogue(npc); return; }
    const i=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
    runAction(st.carriages[i]);
  }
  function openDialogue(npc:Npc){
    const st=g.current;
    st.flags[`talk_${npc.id}`]=true; st.counters.talks++;
    st.facing=npc.x>=st.playerX?1:-1;
    setDialogue({npcId:npc.id,message:null}); setTick(t=>t+1);
  }
  function runAction(c:Carriage){
    const st=g.current; const a=c.action;
    if(!canAfford(a.cost)){ say(`Not enough supplies for: ${a.label}.`); setTick(t=>t+1); return; }
    if(!sandboxRef.current) for(const k in a.cost) st.res[k as ResKey]=clamp(st.res[k as ResKey]-(a.cost[k as ResKey]||0));
    applyRes(st,a.gain); applyFaction(st,a.faction);
    if(a.cond) c.condition=clamp(c.condition+a.cond);
    if(c.id==="engineering") st.carriages.forEach(x=>x.condition=clamp(x.condition+4));
    if(c.id==="loco") st.speedBoost=18;
    if(c.id==="medical") st.pop=Math.min(8600,st.pop+26);
    st.flags[`action_${c.id}`]=true; st.counters.actions++;
    sound.play("confirm");
    say(`${c.short}: ${a.label}.`); setTick(t=>t+1);
  }
  function repair(c:Carriage){
    const st=g.current;
    if(st.res.parts<8 && !sandboxRef.current){ say("Repair needs 8 parts. Forge more in Industrial."); setTick(t=>t+1); return; }
    if(!sandboxRef.current) st.res.parts-=8; c.condition=clamp(c.condition+20);
    st.factions.guild=clamp(st.factions.guild+2);
    st.flags[`repair_${c.id}`]=true; st.counters.repairs++;
    sound.play("repair");
    say(`${c.short} repaired to ${Math.round(c.condition)}%.`); setTick(t=>t+1);
  }
  function buyUpgrade(c:Carriage,i:number){
    const st=g.current; const u=c.upgrades[i];
    if(u.bought) return;
    if(st.res.parts<u.cost && !sandboxRef.current){ say(`${u.name} needs ${u.cost} parts.`); setTick(t=>t+1); return; }
    if(!sandboxRef.current) st.res.parts-=u.cost; u.bought=true; st.counters.upgrades++;
    st.flags.upgrade_bought=true;
    if(c.id==="rear") st.factions.rear=clamp(st.factions.rear+6);
    if(c.id==="residential") st.factions.commons=clamp(st.factions.commons+5);
    if(c.id==="engineering") st.factions.guild=clamp(st.factions.guild+5);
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
    say("Day 1 — You take command of the Meridian.");
    openChapterEvent(0,"intro"); setTick(t=>t+1);
  }
  function restart(){
    g.current=freshState(); g.current.started=true;
    if(sandboxRef.current) applySandboxSustain(g.current,1,true);
    setDialogue(null); setFlash(""); setAutoToast(""); setTab("car"); setDrawer(false);
    openChapterEvent(0,"intro"); setTick(t=>t+1);
  }
  function setThrottle(v:number){
    const st=g.current;
    if(v===0){
      if(st.throttle!==0){ st.resumeThrottle=st.throttle>0?st.throttle:1; st.stopLeft=STOP_AUTO_RESUME; }
      st.throttle=0;
      say("Brakes applied — the Meridian glides to a halt. Auto-resume in 5:00.");
    } else {
      st.throttle=v; st.resumeThrottle=v; st.stopLeft=0;
    }
    sound.play("power"); setTick(t=>t+1);
  }
  function walkToCarriage(i:number){
    const st=g.current; st.targetX=i*CAR_W+CAR_W/2; setTick(t=>t+1);
  }

  /* ================= canvas: 2.5D cutaway ================= */
  function draw(){
    const cv=canvasRef.current; if(!cv) return;
    const parent=cv.parentElement; if(!parent) return;
    const W=parent.clientWidth,H=parent.clientHeight;
    const dpr=Math.min(2,window.devicePixelRatio||1);
    if(cv.width!==Math.round(W*dpr)||cv.height!==Math.round(H*dpr)){cv.width=W*dpr;cv.height=H*dpr;}
    const ctx=cv.getContext("2d"); if(!ctx) return;
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.globalAlpha=1;
    ctx.globalCompositeOperation="source-over";
    const st=g.current; const t=performance.now()/1000;
    const distPx=st.distance*900+(st.started?0:t*26);
    const whiteout=st.weather==="whiteout"&&st.started;
    /* dynamic biome scenery: sky, far panoramas, procedural parallax layers, ground / bridge deck */
    const biomeEnv={W,H,distPx,distanceKm:st.distance,t,groundY:H*0.80,weather:st.weather as string,
      running:st.started&&!st.paused&&!st.over};
    drawBiomeBackground(ctx,biomeEnv);
    ctx.globalAlpha=1;
    ctx.globalCompositeOperation="source-over";
    /* camera */
    const trainLen=CAR_W*st.carriages.length;
    const scale=Math.min(1.12,Math.max(0.60,W/1020));
    const camX=clamp(st.playerX*scale-W/2,-70,Math.max(-70,trainLen*scale-W+70));
    const baseY=H*0.80;
    const carH=Math.min(300,H*0.62)*scale+64;
    const carY=baseY-carH;
    const floorY=[baseY-16,carY+carH*0.54]; // lower, upper feet lines
    const deckFeet=(id:string,floor:number,bob=0)=>deckScreenY(id,floor,carY+bob,carH);
    /* track */
    ctx.fillStyle="#232a30";ctx.fillRect(0,baseY+18,W,8);
    ctx.fillStyle="#4a545e";ctx.fillRect(0,baseY+15,W,3);
    ctx.fillStyle="#2c2f2a";
    for(let x=-(distPx%44);x<W;x+=44)ctx.fillRect(x,baseY+26,27,6);
    ctx.fillStyle="rgba(20,24,28,0.35)";
    for(let x=-(distPx%17);x<W;x+=17)ctx.fillRect(x,baseY+34,5,3);

    const totalP=st.carriages.reduce((a,c)=>a+c.power,0);
    const brownout=totalP>16;
    const camNear=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
    const camLadderX=camNear*CAR_W+ladderFx(camNear)*CAR_W;
    const camNearLadder=Math.abs(st.playerX-camLadderX)<34 && !st.climb;
    const camNpc=st.npcs.filter(n=>n.floor===st.floor && Math.abs(n.x-st.playerX)<52)
      .sort((a,b)=>Math.abs(a.x-st.playerX)-Math.abs(b.x-st.playerX))[0];

    st.carriages.forEach((c,i)=>{
      const bob=Math.sin(t*6.5+i*1.3)*1.1;
      /* cars touch edge to edge: each cutaway fills its whole slot, no gaps between carriages */
      const x=i*CAR_W*scale-camX,w=CAR_W*scale,y=carY+bob;
      const isLoco=c.id==="loco";
      if(x+w<-60||x>W+60)return;
      const isNear=i===camNear&&st.started;
      const lit=c.power>0;
      const flick=brownout?0.72+0.28*Math.abs(Math.sin(t*23+i*7)):1;
      const ix=x+11,iy=y+26,iw=w-22,ih=carH-44;
      const midY=deckFeet(c.id,1,bob);
      const lowY=deckFeet(c.id,0,bob);
      const sprite=carriageSprites[c.id];
      const hasSprite=!!(sprite&&sprite.complete&&sprite.naturalWidth>0);
      /* shadow */
      ctx.fillStyle="rgba(0,0,0,0.38)";ctx.beginPath();
      ctx.ellipse(x+w/2,baseY+30,w*0.5,11,0,0,Math.PI*2);ctx.fill();
      if(hasSprite){
        ctx.save();
        ctx.beginPath();ctx.rect(x,y-70,w,carH+70);ctx.clip();
        /* 100% edge-to-edge: the whole sprite fills the whole car box, no inset, no auto-crop */
        ctx.drawImage(sprite,0,0,sprite.naturalWidth,sprite.naturalHeight,x,y,w,carH);
        ctx.restore();
        /* tint overlays on an offscreen copy, masked to the sprite alpha, so the loco's transparent sloped nose stays clear */
        const oc=document.createElement("canvas");
        oc.width=Math.max(1,Math.ceil(w)+2);oc.height=Math.max(1,Math.ceil(carH)+2);
        const octx=oc.getContext("2d");
        if(octx){
        octx.drawImage(sprite,0,0,sprite.naturalWidth,sprite.naturalHeight,0,0,w,carH);
        octx.globalCompositeOperation="source-atop";
        if(!lit){
          octx.fillStyle="rgba(5,8,12,0.62)";
          octx.fillRect(0,0,w,carH);
        }else{
          octx.fillStyle=`rgba(255,176,90,${(0.05+c.power*0.03)*flick})`;
          octx.fillRect(0,0,w,carH);
          if(brownout){
            octx.fillStyle=`rgba(0,0,0,${0.32*(1-flick)})`;
            octx.fillRect(0,0,w,carH);
          }
        }
        if(c.condition<42){
          octx.fillStyle=`rgba(150,42,24,${(42-c.condition)/160})`;
          octx.fillRect(0,0,w,carH);
        }
                octx.globalCompositeOperation="source-over";
        ctx.drawImage(oc,x,y);
        }
        ctx.fillStyle="rgba(236,244,248,0.72)";
        ctx.beginPath();ctx.moveTo(x+12,y-4);ctx.lineTo(x+w*0.4,y-4);ctx.lineTo(x+w*0.36,y+2);ctx.lineTo(x+8,y+2);ctx.closePath();ctx.fill();
        ctx.strokeStyle=isNear?"#ffb84d":"rgba(0,0,0,0.5)";ctx.lineWidth=isNear?3:1.5;
        if(isLoco){
          /* follow the loco silhouette: flat roof, sloped armoured nose, snowplow — no square box */
          const px=(u:number)=>x+u/960*w, py=(v:number)=>y+v/570*carH;
          ctx.beginPath();ctx.moveTo(x,y+carH);ctx.lineTo(x,y);ctx.lineTo(px(594),py(0));
          ctx.quadraticCurveTo(px(700),py(60),px(760),py(150));
          ctx.quadraticCurveTo(px(850),py(300),px(925),py(500));
          ctx.lineTo(px(959),py(569));ctx.lineTo(x,y+carH);ctx.stroke();
        }else ctx.strokeRect(x,y,w,carH);
      }else{
      /* roof (2.5D top face) + snow + gear */
      ctx.fillStyle="#151c23";
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+20,y-19);ctx.lineTo(x+w+10,y-19);ctx.lineTo(x+w,y);ctx.closePath();ctx.fill();
      ctx.fillStyle="rgba(232,240,244,0.75)";
      ctx.beginPath();ctx.moveTo(x+16,y-15);ctx.lineTo(x+w*0.45,y-15);ctx.lineTo(x+w*0.42,y-9);ctx.lineTo(x+12,y-9);ctx.closePath();ctx.fill();
      ctx.fillStyle="#1e272f";
      ctx.fillRect(x+w*0.10,y-30,w*0.18,13);ctx.fillRect(x+w*0.66,y-28,w*0.24,11);
      ctx.strokeStyle="#39434d";ctx.lineWidth=1.4;
      ctx.strokeRect(x+w*0.10,y-30,w*0.18,13);
      if(c.id==="agri"||c.id==="exec"){ /* solar panels like the reference */
        ctx.save();ctx.translate(x+w*0.52,y-26);ctx.transform(1,0,-0.32,0.55,0,0);
        ctx.fillStyle="#1d3550";ctx.fillRect(-w*0.20,-16,w*0.40,32);
        ctx.strokeStyle="#4a7aa8";ctx.lineWidth=1;
        for(let k=0;k<=4;k++){ctx.beginPath();ctx.moveTo(-w*0.20+k*w*0.10,-16);ctx.lineTo(-w*0.20+k*w*0.10,16);ctx.stroke();}
        ctx.beginPath();ctx.moveTo(-w*0.20,0);ctx.lineTo(w*0.20,0);ctx.stroke();
        ctx.restore();
      }
      if(c.id==="exec"){ /* dish */
        ctx.strokeStyle="#8a949e";ctx.lineWidth=2.4;
        ctx.beginPath();ctx.arc(x+w*0.84,y-34,13,Math.PI*0.9,Math.PI*1.9);ctx.stroke();
        ctx.beginPath();ctx.moveTo(x+w*0.84,y-34);ctx.lineTo(x+w*0.84,y-18);ctx.stroke();
      }
      /* hull */
      const hull=ctx.createLinearGradient(0,y,0,y+carH);
      hull.addColorStop(0,c.color);hull.addColorStop(1,"#171d23");
      ctx.fillStyle=hull;ctx.fillRect(x,y,w,carH);
      /* panel seams, rivets, rust */
      ctx.strokeStyle="rgba(0,0,0,0.45)";ctx.lineWidth=1.2;
      for(let k=1;k<6;k++){ctx.beginPath();ctx.moveTo(x+k*w/6,y+4);ctx.lineTo(x+k*w/6,y+carH-4);ctx.stroke();}
      ctx.fillStyle="rgba(210,220,226,0.35)";
      for(let k=0;k<12;k++){ctx.fillRect(x+6+k*(w-12)/11,y+carH-9,2.4,2.4);}
      ctx.fillStyle="rgba(150,84,44,0.28)";
      ctx.fillRect(x+w*0.22,y+carH*0.55,5,carH*0.4);ctx.fillRect(x+w*0.78,y+carH*0.4,4,carH*0.5);
      ctx.strokeStyle=isNear?"#ffb84d":"#0b0f14";ctx.lineWidth=isNear?3:2;
      ctx.strokeRect(x,y,w,carH);
      /* interior cutaway */
      const warm=ctx.createLinearGradient(0,iy,0,iy+ih);
      if(lit){warm.addColorStop(0,"#57432c");warm.addColorStop(0.55,"#42311f");warm.addColorStop(1,"#2e2115");}
      else{warm.addColorStop(0,"#20262d");warm.addColorStop(1,"#141a20");}
      ctx.fillStyle=warm;ctx.fillRect(ix,iy,iw,ih);
      /* wall panels + pipes */
      ctx.strokeStyle=lit?"rgba(0,0,0,0.30)":"rgba(255,255,255,0.05)";ctx.lineWidth=1;
      for(let k=1;k<5;k++){ctx.beginPath();ctx.moveTo(ix+k*iw/5,iy);ctx.lineTo(ix+k*iw/5,iy+ih);ctx.stroke();}
      ctx.strokeStyle=lit?"#6a5638":"#333c44";ctx.lineWidth=4;
      ctx.beginPath();ctx.moveTo(ix,iy+7);ctx.lineTo(ix+iw,iy+7);ctx.stroke();
      ctx.lineWidth=2.4;ctx.beginPath();ctx.moveTo(ix,iy+14);ctx.lineTo(ix+iw,iy+14);ctx.stroke();
      /* upper windows with frost + passing light */
      for(let k=0;k<4;k++){
        const wx=ix+iw*(0.10+k*0.24),wy=iy+16,ww=iw*0.13,wh=ih*0.17;
        const wg=ctx.createLinearGradient(0,wy,0,wy+wh);
        wg.addColorStop(0,whiteout?"#cfd8dc":"#7d97a8");wg.addColorStop(1,"#43565f");
        ctx.fillStyle=wg;ctx.fillRect(wx,wy,ww,wh);
        ctx.fillStyle="rgba(240,248,250,0.65)";
        ctx.fillRect(wx,wy,ww,3);ctx.fillRect(wx,wy+wh-4,ww,4);
        ctx.beginPath();ctx.moveTo(wx,wy+wh);ctx.lineTo(wx+ww*0.4,wy+wh*0.45);ctx.lineTo(wx+ww*0.55,wy+wh);ctx.closePath();ctx.fill();
        ctx.strokeStyle="#10161c";ctx.lineWidth=2;ctx.strokeRect(wx,wy,ww,wh);
        ctx.beginPath();ctx.moveTo(wx+ww/2,wy);ctx.lineTo(wx+ww/2,wy+wh);ctx.stroke();
      }
      /* floors */
      ctx.fillStyle=lit?"#241a10":"#10151a";ctx.fillRect(ix,midY,iw,7);
      ctx.fillStyle=lit?"#7a5f3a":"#2c353e";ctx.fillRect(ix,midY,iw,2.4);
      ctx.fillStyle=lit?"#1d140c":"#0d1218";ctx.fillRect(ix,iy+ih-6,iw,6);
      /* lamps + light cones */
      if(lit){
        for(let l=0;l<3;l++){
          const lx=ix+iw*(0.22+l*0.28);
          [iy+20,midY+16].forEach(ly=>{
            ctx.strokeStyle="rgba(0,0,0,0.6)";ctx.lineWidth=1.4;
            ctx.beginPath();ctx.moveTo(lx,ly-12);ctx.lineTo(lx,ly);ctx.stroke();
            const cone=ctx.createLinearGradient(0,ly,0,ly+ih*0.34);
            cone.addColorStop(0,`rgba(255,196,110,${0.20*flick})`);cone.addColorStop(1,"rgba(255,196,110,0)");
            ctx.fillStyle=cone;ctx.beginPath();
            ctx.moveTo(lx,ly);ctx.lineTo(lx-30,ly+ih*0.34);ctx.lineTo(lx+30,ly+ih*0.34);ctx.closePath();ctx.fill();
            ctx.fillStyle=c.glow;ctx.globalAlpha=(0.8+Math.sin(t*7+l+i)*0.15)*flick;
            ctx.beginPath();ctx.arc(lx,ly+2,3.6,0,Math.PI*2);ctx.fill();ctx.globalAlpha=1;
          });
        }
      }
      drawProps(ctx,c,ix,iy,iw,ih,midY,t,lit);
      }
      /* Nose is the right end: steam drifts back toward the rear, headlight throws forward. */
      if(c.id==="loco"&&!hasSprite){
        const stackX=x+w-30;
        ctx.fillStyle="#12181f";ctx.fillRect(stackX-12,y-50,24,34);
        ctx.fillStyle="#2c353e";ctx.fillRect(stackX-15,y-54,30,7);
        for(let p=0;p<8;p++){
          const ph=((st.started?st.steamT:t)*0.5+p/8)%1;
          ctx.fillStyle=`rgba(222,230,234,${0.34*(1-ph)})`;
          ctx.beginPath();ctx.arc(stackX-ph*130,y-58-ph*36,9+ph*28,0,Math.PI*2);ctx.fill();
        }
        const beam=ctx.createLinearGradient(x+w,y+carH*0.4,x+w+190,y+carH*0.55);
        beam.addColorStop(0,"rgba(255,214,140,0.35)");beam.addColorStop(1,"rgba(255,214,140,0)");
        ctx.fillStyle=beam;ctx.beginPath();
        ctx.moveTo(x+w,y+carH*0.36);ctx.lineTo(x+w+200,y+carH*0.30);ctx.lineTo(x+w+200,y+carH*0.72);ctx.lineTo(x+w,y+carH*0.48);ctx.closePath();ctx.fill();
        ctx.fillStyle="#ffd98c";ctx.beginPath();ctx.arc(x+w-3,y+carH*0.42,6,0,Math.PI*2);ctx.fill();
      }
      if(c.id==="rear"){ctx.fillStyle=`rgba(255,70,50,${0.6+0.4*Math.sin(t*3)})`;
        ctx.beginPath();ctx.arc(x+6,y+carH*0.4,5,0,Math.PI*2);ctx.fill();}
      if(c.condition<38&&c.id!=="loco"){
        for(let p=0;p<4;p++){const ph=(t*0.7+p/4)%1;
          ctx.fillStyle=`rgba(60,62,64,${0.30*(1-ph)})`;
          ctx.beginPath();ctx.arc(x+w*0.55-ph*70,y-30-ph*44,6+ph*16,0,Math.PI*2);ctx.fill();}
      }
      /* structural decks: solid upper-deck floor + lower floor beam, aligned to the Blender cutaway.
         Concept-art sprites already paint their own mezzanine slabs, floors and railings, so skip these there. */
      if(!hasSprite){
        const lxh=(i*CAR_W+ladderFx(i)*CAR_W)*scale-camX;
        const hatch=15;
        const dx0=x+5, dx1=x+w-5;
        const drawDeck=(fy:number,thick:number,upper:boolean)=>{
          const spans:[number,number][]=upper?[[dx0,Math.max(dx0,lxh-hatch)],[Math.min(dx1,lxh+hatch),dx1]]:[[dx0,dx1]];
          const sh=ctx.createLinearGradient(0,fy+thick,0,fy+thick+(upper?26:10));
          sh.addColorStop(0,upper?"rgba(0,0,0,0.55)":"rgba(0,0,0,0.45)");sh.addColorStop(1,"rgba(0,0,0,0)");
          ctx.fillStyle=sh;
          spans.forEach(([a,b2])=>{ if(b2>a) ctx.fillRect(a,fy+thick,b2-a,upper?26:10); });
          spans.forEach(([a,b2])=>{
            if(b2<=a) return;
            ctx.fillStyle=lit?"#1c1712":"#0d1115";ctx.fillRect(a,fy,b2-a,thick);
            ctx.fillStyle=lit?(upper?"#8a6a42":"#6e5536"):"#2c353e";ctx.fillRect(a,fy,b2-a,2.6);
            ctx.fillStyle="rgba(255,226,170,0.28)";ctx.fillRect(a,fy,b2-a,0.9);
            ctx.strokeStyle="rgba(0,0,0,0.45)";ctx.lineWidth=1;
            for(let sx=a+14;sx<b2-4;sx+=18){ctx.beginPath();ctx.moveTo(sx,fy+0.4);ctx.lineTo(sx,fy+2.6);ctx.stroke();}
            ctx.fillStyle=lit?"#b08a55":"#46525c";
            for(let sx=a+7;sx<b2-3;sx+=22){ctx.beginPath();ctx.arc(sx,fy+thick*0.62,1.3,0,Math.PI*2);ctx.fill();}
            ctx.fillStyle=c.color;ctx.globalAlpha=lit?0.55:0.35;ctx.fillRect(a,fy+thick-1.6,b2-a,1.6);ctx.globalAlpha=1;
          });
          if(upper){
            ctx.fillStyle=lit?"#c9a86a":"#5a6670";
            [lxh-hatch,lxh+hatch].forEach(hx=>{ if(hx>dx0&&hx<dx1) ctx.fillRect(hx-1.5,fy-1,3,thick+2); });
          }
        };
        drawDeck(lowY,7,false);
        drawDeck(midY,9,true);
        const railY=midY-17;
        ctx.strokeStyle=lit?"rgba(201,168,106,0.75)":"rgba(110,124,134,0.6)";ctx.lineWidth=1.4;
        [[dx0+4,lxh-hatch-3],[lxh+hatch+3,dx1-4]].forEach(([a,b2])=>{
          if(b2-a<8) return;
          ctx.beginPath();ctx.moveTo(a,railY);ctx.lineTo(b2,railY);ctx.stroke();
          ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(a,railY+8);ctx.lineTo(b2,railY+8);ctx.stroke();ctx.lineWidth=1.4;
          for(let sx=a;sx<=b2+0.1;sx+=26){ctx.beginPath();ctx.moveTo(sx,railY);ctx.lineTo(sx,midY);ctx.stroke();}
          ctx.beginPath();ctx.moveTo(b2,railY);ctx.lineTo(b2,midY);ctx.stroke();
        });
      }
      /* ladder (painted into the concept-art sprites) */
      const lxw=i*CAR_W+ladderFx(i)*CAR_W;
      const lx=lxw*scale-camX;
      if(!hasSprite){
      ctx.strokeStyle=lit?"#a8845a":"#46525c";ctx.lineWidth=3;
      ctx.beginPath();ctx.moveTo(lx-8,midY);ctx.lineTo(lx-8,lowY);ctx.stroke();
      ctx.beginPath();ctx.moveTo(lx+8,midY);ctx.lineTo(lx+8,lowY);ctx.stroke();
      ctx.lineWidth=2.2;
      for(let rY=midY+9;rY<lowY-3;rY+=11){
        ctx.beginPath();ctx.moveTo(lx-8,rY);ctx.lineTo(lx+8,rY);ctx.stroke();
      }
      }
      if(isNear&&camNearLadder&&st.started){
        ctx.fillStyle="#ffb84d";ctx.font="600 11px 'IBM Plex Mono',monospace";ctx.textAlign="center";
        ctx.fillText(st.floor===0?"W ↑ CLIMB":"S ↓ CLIMB",lx,midY-8);
      }
      /* inhabitants: background crowd + named npcs (3D Blender sprites) */
      const crowdList=CAR_CROWD[c.id]||[];
      const crowdDrawH=82*scale+12;
      const npcDrawH=90*scale+14;
      for(let p=0;p<crowdList.length;p++){
        const cm=crowdList[p];
        const fy=(cm.floor===1?midY:lowY)-1;
        const osc=Math.sin(t*cm.speed+cm.phase);
        const vel=Math.cos(t*cm.speed+cm.phase);
        const fx=cm.minFx+(osc*0.5+0.5)*(cm.maxFx-cm.minFx);
        const px=ix+12+fx*(iw-24);
        const moving=Math.abs(vel)>0.22;
        const dir=vel>=0?1:-1;
        ctx.fillStyle="rgba(0,0,0,0.42)";ctx.beginPath();ctx.ellipse(px,fy+2,12*scale,3.4,0,0,Math.PI*2);ctx.fill();
        if(!drawCharSprite(ctx,cm.sprite,px,fy,crowdDrawH,dir,moving?t*5.5+cm.phase:0,lit)){
          drawPerson(ctx,px,fy,0.78*scale+0.22,{
            coat:["#6a5a48","#4a5a66","#7a5040","#55664c","#8a8074","#5c4a5e"][p%6],
            skin:["#d8b596","#8a5c3c","#e8c8a8","#a06844"][p%4],
            hair:["#2c1c12","#14100c","#6a5a4a","#c8c8c8"][p%4],hairStyle:p%4,
          },dir,moving?t*8+cm.phase:0,false,lit);
        }
      }
      for(const n of st.npcs.filter(n=>n.car===c.id)){
        const nx=n.x*scale-camX;
        const fy=(n.floor===1?midY:lowY)-1;
        const isTalkTarget=camNpc?.id===n.id&&st.started;
        if(isTalkTarget){
          ctx.fillStyle="rgba(255,184,77,0.22)";
          ctx.beginPath();ctx.ellipse(nx,fy+3,22*scale,6.5,0,0,Math.PI*2);ctx.fill();
        }
        ctx.fillStyle="rgba(0,0,0,0.46)";ctx.beginPath();ctx.ellipse(nx,fy+2,14*scale,3.8,0,0,Math.PI*2);ctx.fill();
        const spriteId=NPC_SPRITE_MAP[n.id]||n.id;
        const drewSprite=drawCharSprite(ctx,spriteId,nx,fy,npcDrawH,n.dir,n.pauseT>0?0:n.phase*0.8,lit);
        if(!drewSprite){
          drawPerson(ctx,nx,fy,0.92*scale+0.26,{coat:n.coat,skin:n.skin,hair:n.hair,hairStyle:n.hairStyle},
            n.dir,n.pauseT>0?0:n.phase,false,lit);
        }
        if(n.leader||isTalkTarget){
          ctx.fillStyle=isTalkTarget?"#ffb84d":"rgba(232,226,212,0.90)";
          ctx.font="600 10px 'IBM Plex Mono',monospace";ctx.textAlign="center";
          ctx.fillText(`${n.leader?"◆ ":""}${n.name.split(" ")[0]}`,nx,fy-(drewSprite?npcDrawH*0.88+4:52*scale+14));
        }
      }
      /* label plate + condition */
      ctx.fillStyle="#0b0f14";ctx.fillRect(x+9,y+4,Math.min(w-18,168),19);
      ctx.strokeStyle=isNear?"#ffb84d":"#2c3944";ctx.lineWidth=1;ctx.strokeRect(x+9,y+4,Math.min(w-18,168),19);
      ctx.fillStyle=isNear?"#ffb84d":"#cfd6da";
      ctx.font="600 12px 'IBM Plex Mono',monospace";ctx.textAlign="left";
      ctx.fillText(`${String(i+1).padStart(2,"0")} · ${c.short}${c.upgrades.some(u=>u.bought)?" ★":""}`,x+15,y+17);
      const cbx=isLoco?x+w*0.60-70:x+w-74;
      ctx.fillStyle="rgba(0,0,0,0.6)";ctx.fillRect(cbx,y+7,64,7);
      ctx.fillStyle=c.condition>55?"#7fb069":c.condition>30?"#e09a2e":"#d95f43";
      ctx.fillRect(cbx+1,y+8,62*c.condition/100,5);
      /* bogies + wheels + sparks */
      [x+40,x+w-40].forEach(wx=>{
        ctx.fillStyle="#141a20";ctx.fillRect(wx-30,baseY-16,60,14);
        [-16,16].forEach(off=>{
          ctx.fillStyle="#0e1319";ctx.beginPath();ctx.arc(wx+off,baseY+9,15,0,Math.PI*2);ctx.fill();
          ctx.strokeStyle="#525e68";ctx.lineWidth=3;ctx.stroke();
          ctx.strokeStyle="#7a868f";ctx.lineWidth=2;
          for(let sp=0;sp<3;sp++){const a=distPx/14+sp*Math.PI/3;
            ctx.beginPath();ctx.moveTo(wx+off,baseY+9);ctx.lineTo(wx+off+Math.cos(a)*12,baseY+9+Math.sin(a)*12);ctx.stroke();}
        });
        if(c.condition<30&&st.started&&Math.random()<0.5){
          ctx.strokeStyle="rgba(255,190,90,0.9)";ctx.lineWidth=1.6;
          for(let sp=0;sp<3;sp++){ctx.beginPath();ctx.moveTo(wx,baseY+20);
            ctx.lineTo(wx-14-Math.random()*26,baseY+24+Math.random()*8);ctx.stroke();}
        }
      });
      /* coupling + door frame (foreground depth) */
      if(i<st.carriages.length-1){
        ctx.fillStyle="rgba(10,14,18,0.92)";ctx.fillRect(x+w-4,y+22,8,carH-40);
        ctx.fillStyle="rgba(255,184,77,0.5)";ctx.fillRect(x+w-1,y+22,2,carH-40);
      }
    });

    /* player inside the train */
    if(st.started){
      const px=st.playerX*scale-camX;
      const pIdx=clamp(Math.floor(st.playerX/CAR_W),0,st.carriages.length-1);
      const pBob=Math.sin(t*6.5+pIdx*1.3)*1.1;
      const pDeck=(f:number)=>deckFeet(st.carriages[pIdx].id,f,pBob);
      let py=pDeck(st.floor)-1;
      if(st.climb){
        const e=st.climb.t<0.5?2*st.climb.t*st.climb.t:1-Math.pow(-2*st.climb.t+2,2)/2;
        py=pDeck(st.climb.from)+(pDeck(st.climb.to)-pDeck(st.climb.from))*e-1;
      }
      const glow=ctx.createRadialGradient(px,py-42,4,px,py-42,96);
      glow.addColorStop(0,"rgba(255,184,77,0.32)");glow.addColorStop(1,"rgba(255,184,77,0)");
      ctx.fillStyle=glow;ctx.beginPath();ctx.arc(px,py-42,96,0,Math.PI*2);ctx.fill();
      ctx.fillStyle="rgba(0,0,0,0.5)";ctx.beginPath();ctx.ellipse(px,py+2,19,4.6,0,0,Math.PI*2);ctx.fill();
      drawPerson(ctx,px,py,1.28*scale+0.42,{coat:"#c97a26",skin:"#d8a878",hair:"#2c1c12",hairStyle:0},
        st.facing,st.walking?t*11:st.climb?t*7:0,true,true);
      /* breath puffs */
      const bp=(t*0.7)%1;
      ctx.fillStyle=`rgba(230,238,242,${0.28*(1-bp)})`;
      ctx.beginPath();ctx.arc(px+st.facing*(14+bp*16),py-58*scale-16-bp*7,3+bp*6,0,Math.PI*2);ctx.fill();
      ctx.fillStyle="#ffb84d";ctx.font="600 11px 'IBM Plex Mono',monospace";ctx.textAlign="center";
      ctx.fillText("▼ COMMANDER",px,py-78*scale-26);
    }
    /* bridge foreground gantries + canyon wind */
    drawBiomeForeground(ctx,biomeEnv);
    /* weather + atmosphere */
    const snowN=whiteout?170:st.weather==="snow"?90:st.weather==="coldsnap"?36:14;
    ctx.strokeStyle=whiteout?"rgba(240,246,248,0.8)":"rgba(235,242,246,0.55)";ctx.lineWidth=1.4;
    for(let i=0;i<snowN;i++){
      const sp=150+(i%5)*44;
      const sx=(((i*137-distPx*0.55-t*sp)%(W+90))+(W+90))%(W+90)-45;
      const sy=(i*89+t*(42+(i%4)*20))%(H+20);
      ctx.beginPath();ctx.moveTo(sx,sy);ctx.lineTo(sx-(whiteout?20:10),sy+4);ctx.stroke();
    }
    if(whiteout){ctx.fillStyle="rgba(215,226,232,0.30)";ctx.fillRect(0,0,W,H);}
    if(st.weather==="coldsnap"&&st.started){
      const fg=ctx.createLinearGradient(0,0,0,H);
      fg.addColorStop(0,"rgba(140,190,225,0.14)");fg.addColorStop(1,"rgba(140,190,225,0.02)");
      ctx.fillStyle=fg;ctx.fillRect(0,0,W,H);
    }
    const vg=ctx.createRadialGradient(W/2,H/2,H*0.42,W/2,H/2,H*0.98);
    vg.addColorStop(0,"rgba(0,0,0,0)");vg.addColorStop(1,"rgba(3,6,9,0.52)");
    ctx.fillStyle=vg;ctx.fillRect(0,0,W,H);
  }
  function drawCharSprite(ctx:CanvasRenderingContext2D,spriteId:string,x:number,y:number,
    drawH:number,facing:number,walkPhase:number,lit:boolean):boolean{
    const set=charSprites[spriteId];
    if(!set) return false;
    let pose:CharPose="idle";
    if(walkPhase>0){
      const beat=Math.floor(walkPhase*1.1)%4;
      pose=beat===1?"walk1":beat===3?"walk2":"idle";
    }
    const img=set[pose]||set.idle;
    if(!img||!img.complete||img.naturalWidth===0) return false;
    const drawW=drawH*(img.naturalWidth/img.naturalHeight);
    ctx.save();
    if(!lit) ctx.globalAlpha=0.62;
    ctx.translate(x,y);
    ctx.scale(facing<0?-1:1,1);
    ctx.imageSmoothingEnabled=true;
    ctx.imageSmoothingQuality="high";
    ctx.drawImage(img,-drawW/2,-drawH*0.968,drawW,drawH);
    ctx.restore();
    return true;
  }
  function drawPerson(ctx:CanvasRenderingContext2D,x:number,y:number,sc:number,
    look:{coat:string;skin:string;hair:string;hairStyle:number},facing:number,walkPhase:number,hero:boolean,lit:boolean){
    ctx.save();ctx.translate(x,y);ctx.scale(facing*sc,sc);
    if(!lit)ctx.globalAlpha=0.72;
    const swing=walkPhase?Math.sin(walkPhase)*7:0;
    const bob=walkPhase?Math.abs(Math.sin(walkPhase))*2.2:0;
    ctx.translate(0,-bob);
    /* legs + boots */
    ctx.strokeStyle="#20242a";ctx.lineWidth=4.6;ctx.lineCap="round";
    ctx.beginPath();ctx.moveTo(-1.5,-15);ctx.lineTo(-1.5+swing,-1);ctx.stroke();
    ctx.beginPath();ctx.moveTo(2.5,-15);ctx.lineTo(2.5-swing,-1);ctx.stroke();
    ctx.fillStyle="#14181d";
    ctx.fillRect(-4+swing,-2.6,6,2.8);ctx.fillRect(0-swing,-2.6,6,2.8);
    /* coat */
    ctx.fillStyle=look.coat;ctx.beginPath();
    ctx.moveTo(-7,-13);ctx.lineTo(-5.4,-32);ctx.quadraticCurveTo(0,-35,5.4,-32);
    ctx.lineTo(7.4,-13);ctx.quadraticCurveTo(0,-10.4,-7,-13);ctx.closePath();ctx.fill();
    ctx.fillStyle="rgba(0,0,0,0.30)";ctx.fillRect(-6.2,-20,13,2.6); /* belt */
    ctx.fillStyle="rgba(255,255,255,0.14)";ctx.fillRect(-1,-32,2,17); /* placket */
    /* arms */
    ctx.strokeStyle=look.coat;ctx.lineWidth=4.2;
    ctx.beginPath();ctx.moveTo(-4.6,-29);ctx.lineTo(-6.4-swing*0.55,-16);ctx.stroke();
    if(hero){
      ctx.beginPath();ctx.moveTo(4.6,-29);ctx.lineTo(10.5,-19);ctx.stroke();
      ctx.strokeStyle="#e8c98a";ctx.lineWidth=1.6;
      ctx.beginPath();ctx.moveTo(10.5,-19);ctx.lineTo(12.5,-14.5);ctx.stroke();
      const lg=ctx.createRadialGradient(12.5,-10,1,12.5,-10,13);
      lg.addColorStop(0,"rgba(255,210,130,0.95)");lg.addColorStop(1,"rgba(255,160,60,0)");
      ctx.fillStyle=lg;ctx.beginPath();ctx.arc(12.5,-10,13,0,Math.PI*2);ctx.fill();
      ctx.fillStyle="#ffcf7a";ctx.fillRect(9.8,-14.5,5.4,7.4);
      ctx.strokeStyle="#3a2c1c";ctx.lineWidth=1.2;ctx.strokeRect(9.8,-14.5,5.4,7.4);
    }else{
      ctx.beginPath();ctx.moveTo(4.6,-29);ctx.lineTo(6.4+swing*0.55,-16);ctx.stroke();
    }
    /* head + hair/hat */
    ctx.fillStyle=look.skin;ctx.beginPath();ctx.arc(0.6,-38,5.4,0,Math.PI*2);ctx.fill();
    ctx.fillStyle=look.hair;
    if(look.hairStyle===0){ctx.fillRect(-5.2,-44.4,11.4,4.6);ctx.fillRect(3.4,-41,4.6,2);} /* cap */
    else if(look.hairStyle===1){ctx.beginPath();ctx.arc(0.4,-40.5,5.6,Math.PI,Math.PI*2);ctx.fill();
      ctx.beginPath();ctx.arc(-4.6,-42,2.8,0,Math.PI*2);ctx.fill();} /* bun */
    else if(look.hairStyle===2){ctx.beginPath();ctx.arc(0,-38.5,7,Math.PI*0.85,Math.PI*2.05);ctx.lineTo(6,-33);ctx.lineTo(-6.4,-33);ctx.closePath();ctx.fill();
      ctx.fillStyle=look.skin;ctx.beginPath();ctx.arc(1.6,-38,4.4,0,Math.PI*2);ctx.fill();} /* hood */
    else{ctx.beginPath();ctx.arc(0.2,-40,5.8,Math.PI*0.95,Math.PI*2.02);ctx.fill();} /* hair */
    if(hero){ctx.fillStyle="#8a2f22";ctx.fillRect(-5.4,-34,11,3.8);
      ctx.beginPath();ctx.moveTo(-5,-31);ctx.lineTo(-9-swing*0.4,-22);ctx.lineTo(-5.6,-21);ctx.closePath();ctx.fill();}
    ctx.restore();
  }
  function drawProps(ctx:CanvasRenderingContext2D,c:Carriage,x:number,y:number,w:number,h:number,midY:number,t:number,lit:boolean){
    const f1=midY,f2=y+h-5;
    ctx.save();
    const box=(bx:number,by:number,bw:number,bh:number,col:string)=>{ctx.fillStyle=col;ctx.fillRect(bx,by,bw,bh);};
    if(c.id==="loco"){
      const cx=x+w*0.5,cy=y+h*0.5,r=Math.min(w,h)*0.30;
      const pulse=0.75+Math.sin(t*3.2)*0.25;
      const rg=ctx.createRadialGradient(cx,cy,2,cx,cy,r*1.9);
      rg.addColorStop(0,`rgba(255,190,90,${0.9*pulse})`);rg.addColorStop(0.5,"rgba(255,130,50,0.30)");rg.addColorStop(1,"rgba(255,110,40,0)");
      ctx.fillStyle=rg;ctx.beginPath();ctx.arc(cx,cy,r*1.9,0,Math.PI*2);ctx.fill();
      ctx.strokeStyle="#98a4ae";ctx.lineWidth=6;ctx.beginPath();ctx.arc(cx,cy,r,0,Math.PI*2);ctx.stroke();
      ctx.strokeStyle="#5c686f";ctx.lineWidth=3;ctx.beginPath();ctx.arc(cx,cy,r*0.72,0,Math.PI*2);ctx.stroke();
      for(let sp=0;sp<6;sp++){const a=t*0.4+sp*Math.PI/3;
        ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*r*0.45,cy+Math.sin(a)*r*0.45);
        ctx.lineTo(cx+Math.cos(a)*r,cy+Math.sin(a)*r);ctx.stroke();}
      ctx.fillStyle="#ffe0a0";ctx.beginPath();ctx.arc(cx,cy,r*0.40*pulse+3,0,Math.PI*2);ctx.fill();
      box(x+8,f2-40,46,40,"#39424a");box(x+w-54,f2-40,46,40,"#39424a");
      ctx.fillStyle="#7fb069";[0,1,2].forEach(k=>ctx.fillRect(x+15+k*12,f2-33,7,4));
      ctx.fillStyle="#d95f43";ctx.fillRect(x+w-47,f2-33,7,4);
      /* gauges upper */
      [0.2,0.8].forEach(p=>{ctx.fillStyle="#d8d2c2";ctx.beginPath();ctx.arc(x+w*p,y+h*0.20,10,0,Math.PI*2);ctx.fill();
        ctx.strokeStyle="#8a2f22";ctx.lineWidth=2;ctx.beginPath();
        ctx.moveTo(x+w*p,y+h*0.20);ctx.lineTo(x+w*p+Math.sin(t*2+p*9)*7,y+h*0.20-6);ctx.stroke();});
    }else if(c.id==="agri"){
      for(let rI=0;rI<2;rI++){
        const fy=rI?f2:f1;
        box(x+8,fy-9,w-16,5,"#3c4c34");
        for(let k=0;k<10;k++){
          const px=x+16+k*(w-32)/9;
          ctx.strokeStyle="#5a7a44";ctx.lineWidth=2;
          ctx.beginPath();ctx.moveTo(px,fy-9);ctx.lineTo(px+Math.sin(t*1.6+k)*1.6,fy-24);ctx.stroke();
          ctx.fillStyle=lit?"#8fce62":"#46583e";
          ctx.beginPath();ctx.ellipse(px-5.5,fy-26,6.4,3.6,-0.6,0,Math.PI*2);ctx.fill();
          ctx.beginPath();ctx.ellipse(px+5.5,fy-29,6.4,3.6,0.6,0,Math.PI*2);ctx.fill();
          if(k%3===0){ctx.fillStyle="#d95f43";ctx.beginPath();ctx.arc(px+3,fy-20,2.6,0,Math.PI*2);ctx.fill();}
        }
      }
      ctx.fillStyle="rgba(130,210,130,0.13)";ctx.fillRect(x,y,w,h);
      if(c.upgrades[1].bought){ctx.fillStyle="#e8d9a8";ctx.font="600 10px 'IBM Plex Mono',monospace";ctx.textAlign="left";
        ctx.fillText("SEED VAULT",x+10,y+34);}
    }else if(c.id==="medical"){
      [f1,f2].forEach(fy=>{for(let k=0;k<3;k++){const bx=x+12+k*(w-24)/3,bw=(w-24)/3-16;
        box(bx,fy-14,bw,7,"#aebbb4");box(bx+3,fy-18,16,5,"#eef0e8");
        box(bx+18,fy-16,bw-22,5,k%2?"#7a9a8a":"#a87a6a");
        ctx.strokeStyle="#c8d2cc";ctx.lineWidth=1.6;
        ctx.beginPath();ctx.moveTo(bx+bw-4,fy-34);ctx.lineTo(bx+bw-4,fy-14);ctx.stroke();
        box(bx+bw-8,fy-38,8,10,"rgba(180,220,230,0.8)");}});
      ctx.fillStyle="#c94f3d";const cx=x+w/2,cy=y+30;
      ctx.fillRect(cx-3.4,cy-11,6.8,22);ctx.fillRect(cx-11,cy-3.4,22,6.8);
    }else if(c.id==="exec"){
      box(x+w*0.26,f2-17,w*0.48,6,"#5c4630");
      box(x+w*0.30,f2-11,6,11,"#46341f");box(x+w*0.68,f2-11,6,11,"#46341f");
      [0.36,0.5,0.64].forEach(p=>{box(x+w*p,f2-23,3,6,"#e8d9a8");
        ctx.fillStyle=`rgba(255,200,110,${0.7+0.3*Math.sin(t*9+p*20)})`;
        ctx.beginPath();ctx.arc(x+w*p+1.5,f2-25,2.2,0,Math.PI*2);ctx.fill();});
      for(let k=0;k<4;k++){box(x+12+k*17,f1-34,12,34,"#6a5638");
        box(x+14+k*17,f1-30,8,4,["#8a3a2c","#3a5a6a","#c9a86a","#4a6a4a"][k]);}
      box(x+w-52,y+22,36,24,"#c9a86a");box(x+w-49,y+25,30,18,"#3a3428");
      ctx.fillStyle="#e8d9a8";ctx.font="600 9px 'IBM Plex Mono',monospace";ctx.textAlign="center";
      ctx.fillText("COUNCIL",x+w-34,y+37);
      if(c.upgrades[0].bought){ctx.strokeStyle="rgba(180,220,235,0.55)";ctx.lineWidth=2;
        ctx.strokeRect(x+w*0.3,f1+8,w*0.4,f2-f1-14);}
    }else if(c.id==="security"){
      ctx.strokeStyle="#85919a";ctx.lineWidth=2.6;
      for(let k=0;k<7;k++){const bx=x+w*0.56+k*((w*0.4)/6);
        ctx.beginPath();ctx.moveTo(bx,y+10);ctx.lineTo(bx,f2-2);ctx.stroke();}
      ctx.beginPath();ctx.moveTo(x+w*0.56,y+h*0.5);ctx.lineTo(x+w*0.96,y+h*0.5);ctx.stroke();
      box(x+w*0.62,f2-13,w*0.26,6,"#4c423e");box(x+w*0.62,f1-13,w*0.26,6,"#4c423e");
      box(x+12,f2-28,54,28,"#39424a");
      ctx.fillStyle="#a8c8d8";for(let k=0;k<3;k++)ctx.fillRect(x+18+k*16,f2-22,11,8);
      ctx.fillStyle=Math.sin(t*4)>0?"#ff5040":"#7a2018";
      ctx.beginPath();ctx.arc(x+22,y+22,4.4,0,Math.PI*2);ctx.fill();
    }else if(c.id==="water"){
      [0.22,0.5,0.78].forEach((p,k)=>{
        const tx=x+w*p,ty=y+h*0.52,r=27-k*3;
        ctx.fillStyle="#3d5a68";ctx.beginPath();ctx.arc(tx,ty,r,0,Math.PI*2);ctx.fill();
        ctx.strokeStyle="#7fb6c9";ctx.lineWidth=2.6;ctx.stroke();
        ctx.save();ctx.beginPath();ctx.arc(tx,ty,r-3,0,Math.PI*2);ctx.clip();
        ctx.fillStyle="rgba(140,210,235,0.75)";
        ctx.beginPath();ctx.moveTo(tx-r,ty+4+Math.sin(t*2.4+k)*2);
        ctx.lineTo(tx+r,ty+4+Math.cos(t*2.1+k)*2);ctx.lineTo(tx+r,ty+r);ctx.lineTo(tx-r,ty+r);ctx.closePath();ctx.fill();
        ctx.fillStyle="rgba(255,255,255,0.7)";
        for(let b=0;b<4;b++){const by=ty+r-((t*14+b*13+k*7)%(r*1.1));
          ctx.beginPath();ctx.arc(tx-12+b*8,by,1.8,0,Math.PI*2);ctx.fill();}
        ctx.restore();
      });
      ctx.strokeStyle="#5c7a88";ctx.lineWidth=4;
      ctx.beginPath();ctx.moveTo(x+8,f2-6);ctx.lineTo(x+w-8,f2-6);ctx.stroke();
    }else if(c.id==="industrial"||c.id==="engineering"){
      for(let k=0;k<4;k++){const bh=24+(k%2)*17;
        box(x+12+k*36,f2-bh,29,bh,k%2?"#55463a":"#463a30");
        ctx.strokeStyle="rgba(0,0,0,0.5)";ctx.lineWidth=1.4;ctx.strokeRect(x+12+k*36,f2-bh,29,bh);}
      const gx=x+w*0.76,gy=y+h*0.30;
      ctx.strokeStyle="#c9a86a";ctx.lineWidth=3.4;
      ctx.beginPath();ctx.arc(gx,gy,17,0,Math.PI*2);ctx.stroke();
      for(let sp=0;sp<6;sp++){const a=t*0.9+sp*Math.PI/3;
        ctx.beginPath();ctx.moveTo(gx,gy);ctx.lineTo(gx+Math.cos(a)*22,gy+Math.sin(a)*22);ctx.stroke();}
      ctx.fillStyle="#8a6a3a";ctx.beginPath();ctx.arc(gx,gy,5,0,Math.PI*2);ctx.fill();
      if(lit){const fg2=ctx.createRadialGradient(x+w*0.42,f1-6,2,x+w*0.42,f1-6,34);
        fg2.addColorStop(0,`rgba(255,170,80,${0.75+0.25*Math.sin(t*11)})`);fg2.addColorStop(1,"rgba(255,120,40,0)");
        ctx.fillStyle=fg2;ctx.beginPath();ctx.arc(x+w*0.42,f1-6,34,0,Math.PI*2);ctx.fill();
        box(x+w*0.42-15,f1-9,30,6,"#ffb84d");}
      box(x+w*0.14,f1-26,58,4,"#6a5638");
      [0,1,2,3].forEach(k=>box(x+w*0.14+6+k*14,f1-36,5,10,"#98a4ae"));
    }else{ /* residential / rear bunks */
      const cols=c.id==="rear"?3:2;
      [f1,f2].forEach(fy=>{for(let k=0;k<cols;k++){
        const bx=x+10+k*(w-20)/cols,bw=(w-20)/cols-13;
        ctx.strokeStyle="#2c241c";ctx.lineWidth=2.4;
        ctx.beginPath();ctx.moveTo(bx,fy);ctx.lineTo(bx,fy-38);ctx.stroke();
        ctx.beginPath();ctx.moveTo(bx+bw,fy);ctx.lineTo(bx+bw,fy-38);ctx.stroke();
        box(bx,fy-13,bw,6,c.id==="rear"?"#4c423e":"#5c4c3a");
        box(bx,fy-34,bw,6,c.id==="rear"?"#443a38":"#544434");
        box(bx+3,fy-16,14,4,"#c8b89c");box(bx+3,fy-37,14,4,"#c8b89c");
        box(bx+18,fy-15,bw-22,4,["#7a4a3a","#3f5a6a","#6a6a44"][k%3]);
        box(bx+18,fy-36,bw-22,4,["#5c4a6a","#7a5c34","#4a6a5a"][(k+1)%3]);
      }});
      if(c.id==="residential"){
        box(x+w*0.40,f2-15,w*0.22,5,"#7a5c3a");
        box(x+w*0.44,f1-30,w*0.16,20,"#2e4a3a");
        ctx.strokeStyle="#c8d8c8";ctx.lineWidth=1.2;
        ctx.beginPath();ctx.moveTo(x+w*0.46,f1-22);ctx.lineTo(x+w*0.57,f1-26);ctx.stroke();
        ctx.fillStyle="#e8e2d4";ctx.font="600 8px 'IBM Plex Mono',monospace";ctx.textAlign="left";
        ctx.fillText("THE WORLD",x+w*0.445,f1-14);
      }
      if(c.id==="rear"&&g.current.flags.mural){
        const mg=ctx.createLinearGradient(x,y+h*0.12,x,y+h*0.42);
        mg.addColorStop(0,"#7fb6c9");mg.addColorStop(0.6,"#7fb069");mg.addColorStop(1,"#4a7a44");
        ctx.fillStyle=mg;ctx.fillRect(x+w*0.3,y+h*0.12,w*0.4,h*0.28);
        ctx.fillStyle="#f0e0a8";ctx.beginPath();ctx.arc(x+w*0.62,y+h*0.18,7,0,Math.PI*2);ctx.fill();
      }
    }
    ctx.restore();
  }

  const onCanvasClick=(e:React.MouseEvent<HTMLCanvasElement>)=>{
    const st=g.current; if(!st.started||st.over) return;
    const rect=e.currentTarget.getBoundingClientRect();
    const scale=Math.min(1.12,Math.max(0.60,rect.width/1020));
    const trainLen=CAR_W*st.carriages.length;
    const camX=clamp(st.playerX*scale-rect.width/2,-70,Math.max(-70,trainLen*scale-rect.width+70));
    st.targetX=clamp((e.clientX-rect.left+camX)/scale,36,trainLen-36);
    setTick(t=>t+1);
  };

  /* ================= UI helpers ================= */
  const resItems:{k:ResKey;label:string;icon:any}[]=[
    {k:"food",label:"Food",icon:Wheat},{k:"water",label:"Water",icon:Droplets},
    {k:"heat",label:"Heat",icon:Thermometer},{k:"medicine",label:"Medicine",icon:HeartPulse},
    {k:"parts",label:"Parts",icon:Package},{k:"morale",label:"Morale",icon:Users},
    {k:"order",label:"Order",icon:Shield},
  ];
  const costText=(c:Partial<Record<ResKey,number>>)=>Object.entries(c).map(([k,v])=>`${v} ${k}`).join(" · ")||"No supplies";
  const weatherInfo={clear:{label:"Clear · aurora",icon:Sun,temp:"-38°C"},
    snow:{label:"Snowfall",icon:CloudSnow,temp:"-41°C"},
    whiteout:{label:"Whiteout",icon:Wind,temp:"-46°C"},
    coldsnap:{label:"Cold snap",icon:Snowflake,temp:"-58°C"}}[s.weather];
  const WeatherIcon=weatherInfo.icon;
  const dlgNpc=dialogue?s.npcs.find(n=>n.id===dialogue.npcId):undefined;
  const peopleHere=s.npcs.filter(n=>n.car===near.id);
  const nextObjective=chapter.objectives.find(o=>!o.check(s));

  function npcLine(n:Npc):string{
    const low=(Object.entries(s.res) as [ResKey,number][]).filter(([k])=>["food","water","heat","medicine"].includes(k)).sort((a,b)=>a[1]-b[1])[0];
    if(s.factions[n.faction]<32) return `${n.voice} …And Commander? ${factionName(n.faction)} are done being patient.`;
    if(low&&low[1]<28) return `${n.voice} But hear me — ${low[0]} is running out, and everyone can feel it.`;
    if(s.weather==="coldsnap") return `${n.voice} Mind the cold tonight. It gets into the bones of the train.`;
    return n.voice;
  }

  const locoCar=s.carriages.find(c=>c.id==="loco")!;
  const CarIcon=CAR_ICON[near.id]||Package;
  const stageW=stageRef.current?.clientWidth|| (typeof window!=="undefined"?window.innerWidth:1280);
  const stageH=stageRef.current?.clientHeight|| (typeof window!=="undefined"?window.innerHeight:800);
  const vScale=Math.min(1.12,Math.max(0.60,stageW/1020));
  const trainLenPx=CAR_W*s.carriages.length;
  const viewCam=clamp(s.playerX*vScale-stageW/2,-70,Math.max(-70,trainLenPx*vScale-stageW+70));
  const promptX=clamp(s.playerX*vScale-viewCam,88,Math.max(88,stageW-88));
  const baseYv=stageH*0.80;
  const carHv=Math.min(300,stageH*0.62)*vScale+64;
  const promptIdx=clamp(Math.floor(s.playerX/CAR_W),0,s.carriages.length-1);
  const feetY=deckScreenY(s.carriages[promptIdx].id,s.floor===1?1:0,baseYv-carHv,carHv);
  const promptY=clamp(feetY-78,96,Math.max(96,stageH-120));
  const defaultChoice=event?event.ev.choices.findIndex(c=>!(c.lockedFlag&&!s.flags[c.lockedFlag])):-1;
  const countdown=event?eventLeftRef.current:20;
  const paceKmh=Math.round((s.pace||0)*3600);

  return (
    <div ref={stageRef} data-safe-area-inset-root className="relative h-screen w-screen overflow-hidden bg-[var(--ink)]">

      <main className="absolute inset-0">
        <section className="absolute inset-0">
          <div className="absolute inset-0 overflow-hidden bg-[#141d26]">
            <canvas ref={canvasRef} onClick={onCanvasClick} className="absolute inset-0 w-full h-full block cursor-pointer"
              aria-label="Walkable 2.5D cutaway of the Meridian. A walks toward the rear on the left. D walks toward the locomotive on the right. Climb with W and S. Talk and act with E."/>
            {s.started&&!s.over&&(
              <div className="absolute bottom-16 left-2 z-20 flex gap-1.5 pointer-events-none">
                <div className="flex gap-1.5 pointer-events-auto">
                  {(["left","right"] as const).map(dir=>(
                    <button key={dir} aria-label={dir==="left"?"Walk toward the rear":"Walk toward the locomotive"}
                      className="w-9 h-9 rounded-full bg-black/55 border border-white/20 flex items-center justify-center active:bg-[var(--amber)] active:text-black select-none touch-none"
                      onPointerDown={e=>{e.preventDefault();keys.current[dir]=true;}}
                      onPointerUp={()=>keys.current[dir]=false}
                      onPointerLeave={()=>keys.current[dir]=false}
                      onPointerCancel={()=>keys.current[dir]=false}>
                      {dir==="left"?<ChevronLeft size={16}/>:<ChevronRight size={16}/>}
                    </button>
                  ))}
                  <button aria-label={s.floor===0?"Climb to upper deck":"Climb to lower deck"}
                    onClick={()=>tryClimb(s.floor===0?1:0)}
                    className={`w-9 h-9 rounded-full border flex items-center justify-center select-none ${nearLadder?"bg-[var(--amber)] text-black border-[var(--amber)]":"bg-black/55 border-white/20"}`}>
                    {s.floor===0?<ArrowUp size={16}/>:<ArrowDown size={16}/>}
                  </button>
                </div>
              </div>
            )}

            {!s.started&&(
              <div className="absolute inset-0 bg-black/45 flex items-center justify-center p-3 overflow-y-auto">
                <div className="fade-up max-w-[640px] w-full bg-[#0d1218]/95 backdrop-blur border border-[var(--line)] rounded-lg overflow-hidden my-auto">
                  <img src={trainImg} alt="Cutaway of an armoured Meridian carriage — beds, hydroponics, ladders and storage inside a weathered locomotive"
                    className="w-full h-36 sm:h-48 object-cover object-center"/>
                  <div className="p-4 sm:p-5">
                    <p className="font-mono2 text-[11px] tracking-[0.2em] text-[var(--amber)]">A CIVILISATION ON RAILS · A REVOLUTION IN MOTION</p>
                    <h2 className="font-cond text-3xl sm:text-4xl font-bold tracking-wide mt-1">The council is dead. The train is yours.</h2>
                    <p className="text-sm text-[#c8cfd4] mt-2 leading-relaxed">
                      Walk both decks of all ten carriages, climb the ladders, and govern face to face with the
                      sixteen people who run this civilisation — through five chapters, from the Empty Throne
                      to the final decision. Every solution creates a new dependency.
                    </p>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-3 font-mono2 text-[11px] text-center">
                      <div className="border border-[var(--line)] rounded py-2 px-1">A / ← rear<br/><span className="text-[var(--muted)]">D / → locomotive</span></div>
                      <div className="border border-[var(--line)] rounded py-2 px-1">W / S<br/><span className="text-[var(--muted)]">climb ladders</span></div>
                      <div className="border border-[var(--line)] rounded py-2 px-1">E<br/><span className="text-[var(--muted)]">talk · act here</span></div>
                      <div className="border border-[var(--line)] rounded py-2 px-1">CLICK<br/><span className="text-[var(--muted)]">walk to a spot</span></div>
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
            {([["car","Carriage"],["story","Story"],["decrees","Decrees"],["factions","Factions"]] as const).map(([id,label])=>(
              <button key={id} role="tab" aria-selected={tab===id} onClick={()=>setTab(id)}
                className={`flex-1 px-2 py-2.5 font-cond font-bold tracking-wider text-base relative ${tab===id?"text-[var(--amber)] bg-[#1d1710]":"text-[var(--muted)] hover:text-[var(--paper)]"}`}>
                {label}
                {id==="story"&&s.started&&s.phase==="objectives"&&(
                  <span className="ml-1 font-mono2 text-[10px] bg-[var(--amber)] text-black rounded-full px-1.5 py-0.5">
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
                  <p className="font-mono2 text-[11px] text-[var(--muted)] mt-1">{near.pop.toLocaleString()} people · condition {Math.round(near.condition)}%</p>
                </div>
                <span className={`font-mono2 text-[10px] px-2 py-1 rounded border shrink-0 ${near.power===0?"border-[var(--red)] text-[var(--red)]":"border-[var(--line)] text-[var(--amber)]"}`}>
                  {near.power===0?"NO POWER":`POWER ${near.power}/3`}
                </span>
              </div>
              <div className="h-1.5 bg-black/50 rounded mt-2 overflow-hidden">
                <div className="h-full" style={{width:`${near.condition}%`,background:near.condition>55?"var(--green)":near.condition>30?"var(--amber)":"var(--red)"}}/>
              </div>
              <p className="text-sm text-[#c8cfd4] leading-relaxed mt-2">{near.desc}</p>

              {peopleHere.length>0&&(
                <div className="mt-3">
                  <p className="font-mono2 text-[10px] tracking-widest text-[var(--muted)]">PEOPLE HERE</p>
                  <div className="mt-1.5 space-y-1.5">
                    {peopleHere.map(n=>(
                      <button key={n.id}
                        onClick={()=>{ if(Math.abs(n.x-s.playerX)<52&&n.floor===s.floor) openDialogue(n);
                          else { s.targetX=n.x; say(`Walking to ${n.name} (${n.floor===1?"upper":"lower"} deck)…`); setTick(t=>t+1);} }}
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
                </div>
              )}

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

      <div className="pointer-events-none absolute inset-x-2 top-2 z-20 flex flex-wrap items-start justify-between gap-2" style={{paddingTop:"var(--safe-area-inset-top)"}}>
        <div className="pointer-events-auto flex max-w-full flex-wrap items-center gap-1.5 rounded-2xl border border-white/15 bg-black/60 px-2 py-1 shadow-lg backdrop-blur">
          <TrainFront size={14} className="shrink-0 text-[var(--amber)]"/>
          <div className="min-w-0 leading-none">
            <div className="truncate font-cond text-[13px] font-bold tracking-wide">CH {Math.min(s.chapterIdx,4)+1} · DAY {s.day}</div>
            <div className="truncate font-mono2 text-[10px] text-[var(--muted)]">
              {s.distance.toFixed(1)} km · {s.started?(s.pace>0||s.throttle===0?`${paceKmh} km/h`:"pace —"):"pace —"} · <WeatherIcon size={10} className="inline"/> {weatherInfo.temp}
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
        {(()=>{const bh=getBiomeHud();return (
          <button onClick={()=>{cycleBiome();setTick(t=>t+1);}} title="Current biome — transitions automatically as the train travels (click or press B to skip)"
            className="pointer-events-auto flex items-center gap-1 rounded-full border border-white/15 bg-black/50 px-2 py-0.5 font-mono2 text-[10px] text-[#dbe6ee] backdrop-blur hover:border-[var(--amber)]">
            <span aria-hidden>{bh.icon}</span><span className="whitespace-nowrap">{bh.label}</span>
          </button>
        );})()}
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
          <button aria-label={drawer?"Close command drawer":"Open command drawer"} title="Command drawer (Tab)"
            onClick={()=>setDrawer(d=>!d)}
            className={`flex items-center gap-1 rounded-full border px-2 py-1 text-[11px] font-mono2 backdrop-blur ${drawer?"border-[var(--amber)] bg-[#241b0e] text-[var(--amber)]":"border-white/15 bg-black/60 hover:border-[var(--amber)]"}`}>
            <PanelRight size={13}/>
            {s.started&&s.phase==="objectives"?`${objectivesDone}/${chapter.objectives.length}`:"CMD"}
          </button>
        </div>
      </div>

      {s.started&&!s.over&&s.phase==="objectives"&&nextObjective&&(
        <button onClick={()=>{setTab("story");setDrawer(true);}}
          className="absolute left-2 z-20 max-w-[min(420px,70vw)] truncate rounded border border-[var(--amber)]/40 bg-black/55 px-2 py-1 text-left font-mono2 text-[10px] text-[#ffd9a0] backdrop-blur hover:border-[var(--amber)]"
          style={{top:"calc(3.4rem + var(--safe-area-inset-top))"}}>
          <ScrollText size={11} className="mr-1 inline"/>{objectivesDone}/{chapter.objectives.length} · {nextObjective.label}
        </button>
      )}

      {s.started&&!s.over&&s.throttle===0&&(
        <div data-testid="stop-badge"
          className={`pointer-events-none absolute left-1/2 z-20 -translate-x-1/2 whitespace-nowrap rounded border px-2 py-1 font-mono2 text-[10px] tracking-wider backdrop-blur ${sandbox?"border-emerald-300/60 bg-black/65 text-emerald-200":"danger-pulse border-[var(--red)] bg-[#2a0d0d]/80 text-[#ffb3a8]"}`}
          style={{top:"calc(5.6rem + var(--safe-area-inset-top))"}}>
          {sandbox?`STOPPED · SAFE · AUTO ${fmtClock(s.stopLeft)}`:`FREEZING -10%/m · HP ${Math.round(s.health)} · AUTO ${fmtClock(s.stopLeft)}`}
        </div>
      )}

      {flash&&s.started&&!dialogue&&(
        <div className="pointer-events-none absolute left-1/2 top-16 z-20 max-w-[min(520px,92vw)] -translate-x-1/2 rounded border border-[var(--amber)]/40 bg-black/70 px-3 py-1 text-center font-mono2 text-[11px] text-[#ffd9a0] [overflow-wrap:anywhere]">{flash}</div>
      )}
      {autoToast&&(
        <div className="toast-in pointer-events-none absolute left-1/2 top-24 z-40 max-w-[min(480px,92vw)] -translate-x-1/2 rounded border border-[var(--green)]/60 bg-[#12210f]/90 px-3 py-1.5 text-center font-mono2 text-[11px] text-[#d5ecc8]">{autoToast}</div>
      )}

      {s.started&&!s.over&&(
        <button onClick={doInteract}
          className="absolute z-20 max-w-[220px] -translate-x-1/2 truncate rounded-full border border-[var(--amber)]/70 bg-black/75 px-2.5 py-1 text-[12px] text-[#ffd9a0] shadow-lg backdrop-blur"
          style={{left:promptX, top:promptY}}>
          <span className="mr-1 font-mono2 text-[10px] text-[var(--amber)]">[E]</span>
          {nearNpc?`Talk · ${nearNpc.name.split(" ")[0]}`:near.action.label}
        </button>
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
