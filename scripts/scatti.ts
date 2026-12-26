/**
 * Immagini dalla camera di gioco e misura degli fps, con Chrome senza finestra in 1920×1080.
 *
 *   npm run scatti -- foto <cartella>        le inquadrature fisse del luogo, sempre uguali
 *   npm run scatti -- personaggio <cartella> il personaggio da vicino: mezzo busto e pose, al sole e in ombra; le 6 pose estreme anche in un foglio
 *   npm run scatti -- animazioni <cartella>  ogni animazione in una sequenza di immagini, un foglio per animazione, passaggi compresi;
 *                                            per le cadute anche quanto il corpo affonda o galleggia
 *   npm run scatti -- grind <cartella>       un foglio per grind: la posa da più lati, i pattini da vicino e l'inclinazione, su ledge e rail
 *   npm run scatti -- fps <cartella>         come su uno schermo a 60 Hz: è la misura da riportare nei ticket
 *   npm run scatti -- fps-libero <cartella>  senza limite di fotogrammi: quanto margine resta
 *
 * Opzioni:
 *   --luogo test-park        un altro luogo (di base il Tombstoned); con `animazioni` solo la caduta dal rail; `grind` usa sempre il park di prova
 *   --personaggio capsula    la capsula di prova al posto del personaggio
 *   --solo sole              con `personaggio`, `animazioni` e `grind`, solo quelli il cui nome comincia così
 *   --indirizzo <url>        di base http://localhost:5173
 *
 * Serve `npm run dev` acceso. Chrome è avviato e chiuso da qui, con un profilo suo; se non è nella
 * cartella solita, il percorso si indica nella variabile d'ambiente CHROME.
 */
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { parseArgs } from "node:util";
import sharp from "sharp";

interface Shot {
  name: string;
  /** Codice che mette lo skater al punto di partenza. */
  at: string;
  /** Tasti tenuti premuti fino allo scatto. */
  hold: string[];
  /** Tasto premuto per un attimo all'inizio. */
  tap?: string;
  /** Tempo di gioco prima dello scatto (s). */
  wait: number;
  /** Ossa piegate a mano sopra l'animazione, per le pose che il gioco non ha: gradi attorno agli assi destra, alto e avanti dello skater. */
  bend?: Record<string, [number, number, number]>;
}

/** Un'inquadratura del personaggio da vicino: angolo dal davanti (gradi), distanza e altezze (m). */
interface View {
  name: string;
  angle: number;
  distance: number;
  height: number;
  target: number;
}

/** Un'animazione da vedere in movimento: i comandi, uno dopo l'altro, e gli istanti da fotografare. */
interface Sequence {
  name: string;
  at: string;
  /** Tasti tenuti premuti e per quanto (s). */
  phases: { hold: string[]; seconds: number }[];
  /** Primo scatto e distanza tra uno scatto e l'altro (s). */
  from: number;
  every: number;
  /** Va all'indietro: la camera di gioco lo vede da davanti. */
  fakie?: boolean;
  /** Una caduta: la prima riga è la camera di gioco vera, e si misura quanto il corpo affonda o galleggia. */
  fall?: boolean;
  /** Da quale angolo guardarla, rispetto ai pattini (gradi). */
  turn?: number;
  /** Il luogo in cui si vede, se non è il Tombstoned. */
  location?: string;
}

interface Place {
  shots: Shot[];
  /** Partenze delle corse su cui si misurano gli fps. */
  runs: string[];
}

interface Crop {
  left: number;
  top: number;
  width: number;
  height: number;
}

interface Page {
  js(expression: string): Promise<unknown>;
  /** L'intera finestra in PNG, oppure solo un riquadro: molto più veloce. */
  screenshot(crop?: Crop): Promise<Buffer>;
  close(): Promise<void>;
}

const MODES = ["foto", "personaggio", "animazioni", "grind", "fps", "fps-libero"];
const RUN_SECONDS = 4;
const LOST_MS = 25;

/** Mette lo skater in un punto (coordinate Babylon, metri), con direzione e velocità. */
function place(x: number, y: number, z: number, dx: number, dz: number, speed: number): string {
  return `{ const s = game.skater; s.respawn(); const V = s.position.constructor; const l = Math.hypot(${dx}, ${dz});
    s.position = new V(${x}, ${y} + 0.13, ${z}); s.heading = new V(${dx} / l, 0, ${dz} / l); s.velocity = s.heading.scale(${speed}); s.markSafe(); }`;
}

const PLACES: Record<string, Place> = {
  tombstoned: {
    shots: [
      { name: "1-ingresso", at: place(0, 0, -19, 0, -1, 3), hold: ["KeyW"], wait: 1.1 },
      { name: "2-funbox", at: place(6.6, 0, -20, 0, -1, 5), hold: [], wait: 0.9 },
      { name: "3-ritorno", at: place(-1.5, 0, -45, 0.12, 1, 4), hold: ["KeyW"], wait: 1.3 },
      { name: "4-soul", at: place(11.95, 1.25, -30, 0, -1, 6), hold: [], tap: "KeyV", wait: 0.5 },
    ],
    runs: [place(0, 0, -19, 0, -1, 4), place(-1.5, 0, -45, 0.05, 1, 4)],
  },
  "test-park": {
    shots: [
      { name: "1-quarter", at: place(0, 0, 9, 0, -1, 3), hold: ["KeyW"], wait: 0.8 },
      { name: "2-rail", at: place(-3.5, 0, 9, 0, -1, 3), hold: ["KeyW"], wait: 0.8 },
      { name: "3-ledge", at: place(3.5, 0, 9, 0, -1, 3), hold: ["KeyW"], wait: 0.8 },
      { name: "4-ritorno", at: place(0, 0, -5, 0, 1, 3), hold: ["KeyW"], wait: 0.8 },
    ],
    runs: [place(0, 0, 9, 0, -1, 3), place(0, 0, -5, 0, 1, 3)],
  },
};

const SUN = [-1.5, 0, -40] as const;
const SHADE = [6.6, 0, -20] as const;

/** Mezzo busto, pattini e pose del personaggio, sempre nel Tombstoned: ogni scatto con le sue inquadrature. */
const PORTRAITS: { shot: Shot; views: View[] }[] = (() => {
  const bust: View[] = [0, 40, 90, 180].map((angle) => ({ name: `busto-${angle}`, angle, distance: 1.15, height: 1.6, target: 1.42 }));
  const full: View[] = [
    { name: "gioco", angle: 180, distance: 5, height: 2, target: 0.85 },
    ...[35, 145].map((angle) => ({ name: `${angle}`, angle, distance: 3.1, height: 1.5, target: 0.85 })),
  ];
  const skates: View[] = [0, 45, 90, 180, 225].map((angle) => ({ name: `pattini-${angle}`, angle, distance: 0.95, height: 0.42, target: 0.13 }));
  const hands: View[] = [-60, 60, 120].map((angle) => ({ name: `polsiere-${angle}`, angle, distance: 1.1, height: 1.05, target: 0.88 }));
  const pose = (name: string, speed: number, hold: string[], wait: number, tap?: string) => ({
    shot: { name, at: place(...SUN, 0.12, 1, speed), hold, tap, wait },
    views: full,
  });
  const fall = (name: string, wait: number) => ({
    shot: { name, at: `${place(...SUN, 0.12, 1, 6)} advance(20); game.skater.bail({ cause: "wall" });`, hold: [], wait },
    views: full,
  });
  const portraits: { shot: Shot; views: View[] }[] = [
    { shot: { name: "sole", at: place(...SUN, -0.8, -0.6, 0), hold: [], wait: 0.7 }, views: [...bust, ...hands, ...skates, ...full] },
    { shot: { name: "ombra", at: place(...SHADE, 0, -1, 0), hold: [], wait: 0.7 }, views: [...bust, ...skates, ...full] },
    pose("spinta-1", 4, ["KeyW"], 0.75),
    pose("spinta-2", 4, ["KeyW"], 1.05),
    pose("veloce", 7, [], 0.6),
    pose("frenata", 7, ["KeyS"], 0.4),
    pose("fakie", 0, ["KeyS"], 1.6),
    pose("carica", 3, ["Space"], 0.8),
    pose("volo", 4, [], 0.3, "Space"),
    pose("atterraggio", 4, [], 0.72, "Space"),
    { shot: { name: "soul", at: place(11.95, 1.25, -30, 0, -1, 6), hold: [], tap: "KeyV", wait: 0.6 }, views: full },
    {
      shot: { name: "braccia-in-alto", at: place(...SUN, 0.12, 1, 0), hold: [], wait: 0.7, bend: { upperarm_l: [0, 0, -115], upperarm_r: [0, 0, 115] } },
      views: full,
    },
    { shot: { name: "gamba-alta", at: place(...SUN, 0.12, 1, 4), hold: [], tap: "Space", wait: 0.3, bend: { thigh_l: [-40, 0, 0], calf_l: [55, 0, 0] } }, views: full },
    fall("caduta-1", 0.4),
    fall("caduta-2", 1.1),
  ];
  return portraits;
})();

/** Le 6 pose del foglio (glossario), una per colonna; nelle righe la camera di gioco e le due viste a figura intera. */
const SHEET = ["spinta-2", "carica", "soul", "braccia-in-alto", "gamba-alta", "caduta-1"];
const SHEET_ROWS = [
  { view: "gioco", crop: { left: 729, top: 300, width: 462, height: 600 } },
  { view: "35", crop: { left: 575, top: 40, width: 770, height: 1000 } },
  { view: "145", crop: { left: 575, top: 40, width: 770, height: 1000 } },
];

const FRAMES = 9; // immagini per sequenza
const SEQUENCES: Sequence[] = (() => {
  const start = (speed: number) => place(...SUN, 0.12, 1, speed);
  const startFakie = (speed: number) => place(...SUN, -0.12, -1, -speed); // stesso percorso, girato di spalle
  const [push, back, free, jump] = [["KeyW"], ["KeyS"], [], ["Space"]];
  // un salto caricato al massimo: stacca a 0,8 s e tocca terra a circa 1,65 s
  const high = [{ hold: free, seconds: 0.3 }, { hold: jump, seconds: 0.5 }, { hold: free, seconds: 1.7 }];
  const short = [{ hold: jump, seconds: 0.1 }, { hold: free, seconds: 0.5 }];
  // sul ledge squadrato: aggancio subito, uscita con salto dopo circa un secondo; "sinistra" è l'altro spigolo
  const onLedge = (x: number, side: 1 | -1) => `${place(x, 1.95, -32, 0, -side, side * 5)} game.skater.state = "airborne";`;
  const onCoping = `${place(9, 2.85, -11, 0, 1, 4)} game.skater.state = "airborne";`;
  const soul = [{ hold: ["KeyV"], seconds: 0.1 }, { hold: free, seconds: 0.75 }, { hold: jump, seconds: 0.25 }, { hold: free, seconds: 0.9 }];
  // un salto con una rotazione (540 gradi al secondo) che finisce di traverso; la camera si mette alle spalle prima di partire
  const spin = (degrees: number) => [{ hold: ["KeyW"], seconds: 0.8 }, { hold: ["KeyW", "Space"], seconds: 0.5 }, { hold: ["KeyD"], seconds: degrees / 540 }, { hold: free, seconds: 3 }];
  const behind = (dx: number, dz: number) => `${place(...SUN, dx, dz, 3)} advance(8);`;
  // nel grind si tiene premuto un lato finché si perde l'equilibrio
  const lean = (side: string) => [{ hold: ["KeyV"], seconds: 0.1 }, { hold: free, seconds: 0.4 }, { hold: [side], seconds: 2.2 }];
  const fall = { from: 2.0, every: 0.12, fall: true };
  const slip = { from: 1.25, every: 0.12, fall: true };
  const hops = [{ hold: free, seconds: 0.3 }, ...short, ...short, ...short];
  return [
    { name: "fermo", at: start(0), phases: [{ hold: free, seconds: 9 }], from: 1, every: 7 / 8 },
    { name: "spinta", at: start(4), phases: [{ hold: push, seconds: 2.5 }], from: 0.7, every: 0.15 },
    { name: "spinta-fakie", at: startFakie(4), phases: [{ hold: back, seconds: 2.5 }], from: 0.7, every: 0.17, fakie: true },
    { name: "frenata", at: start(6), phases: [{ hold: free, seconds: 0.5 }, { hold: back, seconds: 0.85 }], from: 0.45, every: 0.1 },
    { name: "frenata-fakie", at: startFakie(6), phases: [{ hold: free, seconds: 0.5 }, { hold: push, seconds: 0.85 }], from: 0.45, every: 0.1, fakie: true },
    { name: "passaggi", at: start(0), phases: [{ hold: free, seconds: 0.5 }, { hold: push, seconds: 1.6 }, { hold: free, seconds: 0.6 }, { hold: back, seconds: 0.8 }, { hold: free, seconds: 1 }], from: 0.45, every: 0.4 },
    { name: "passaggi-fakie", at: startFakie(0), phases: [{ hold: free, seconds: 0.5 }, { hold: back, seconds: 1.6 }, { hold: free, seconds: 0.6 }, { hold: push, seconds: 0.8 }, { hold: free, seconds: 1 }], from: 0.45, every: 0.4, fakie: true },
    { name: "salto", at: start(4), phases: high, from: 0.35, every: 0.1 },
    { name: "salto-fakie", at: startFakie(4), phases: high, from: 0.35, every: 0.1, fakie: true },
    { name: "atterraggio", at: start(4), phases: high, from: 1.6, every: 0.085 },
    { name: "atterraggio-fakie", at: startFakie(4), phases: high, from: 1.6, every: 0.085, fakie: true },
    { name: "ravvicinati", at: start(4), phases: hops, from: 0.35, every: 0.15 },
    { name: "soul", at: onLedge(14.95, 1), phases: soul, from: 0.08, every: 0.06 },
    { name: "soul-fakie", at: onLedge(14.95, -1), phases: soul, from: 0.08, every: 0.06, fakie: true },
    { name: "soul-fakie-sinistra", at: onLedge(14.15, -1), phases: soul, from: 0.08, every: 0.06, fakie: true },
    { name: "soul-sinistra", at: onLedge(14.15, 1), phases: soul, from: 0.08, every: 0.06 },
    { name: "soul-coping", at: onCoping, phases: soul, from: 0.08, every: 0.09 },
    { name: "soul-uscita", at: onLedge(14.95, 1), phases: soul, from: 1.0, every: 0.06 },
    { name: "soul-uscita-fakie", at: onLedge(14.95, -1), phases: soul, from: 1.0, every: 0.06, fakie: true },
    { name: "ravvicinati-fakie", at: startFakie(4), phases: hops, from: 0.35, every: 0.15, fakie: true },
    { name: "caduta-avanti", at: start(6), phases: spin(54), ...fall, turn: -54 },
    { name: "caduta-fakie", at: start(6), phases: spin(130), ...fall, turn: 50, fakie: true },
    ...[{ name: "caduta-rampa", x: 0, z: -39 }, { name: "caduta-quarter", x: 6.6, z: -39.5 }].flatMap(({ name, x, z }) => [
      { name, at: place(x, 0, z, 0, -1, 6), phases: spin(80), ...fall, turn: -80 },
      { name: `${name}-fakie`, at: place(x, 0, z, 0, -1, 6), phases: spin(110), ...fall, turn: 70, fakie: true },
    ]),
    { name: "caduta-grind-fuori", at: `${behind(0, -1)} ${onLedge(14.95, 1)}`, phases: lean("KeyA"), ...slip },
    { name: "caduta-grind-dentro", at: `${behind(0, -1)} ${onLedge(14.95, 1)}`, phases: lean("KeyD"), ...slip, from: 0.85 },
    { name: "caduta-grind-fakie", at: `${behind(0, 1)} ${onLedge(14.95, -1)}`, phases: lean("KeyA"), ...slip, fakie: true },
    { name: "caduta-coping", at: `${behind(0, 1)} ${onCoping}`, phases: lean("KeyA"), ...slip },
    { name: "caduta-coping-destra", at: `${behind(0, 1)} ${onCoping}`, phases: lean("KeyD"), ...slip, from: 0.85 },
    { name: "caduta-rail", at: "onRail();", phases: lean("KeyA"), ...slip, location: "test-park" },
    { name: "caduta-rail-destra", at: "onRail();", phases: lean("KeyD"), ...slip, from: 0.75, location: "test-park" },
    { name: "urto-in-volo", at: `${behind(0, 1)} ${place(0, 1.2, -3, 0, 1, 7)} game.skater.state = "airborne";`, phases: [{ hold: free, seconds: 2 }], ...fall, from: 0.2 },
  ];
})();

/** I grind di cui fare il foglio: per aggiungerne uno bastano il nome e i tasti che lo chiedono. */
const GRINDS: { name: string; keys: string[] }[] = [{ name: "soul", keys: ["KeyV"] }];

/** Le viste del foglio di un grind: angolo dalla marcia (gradi, 90 = da destra, dalla parte dell'ostacolo). */
const GRIND_VIEWS: View[] = [
  { name: "davanti", angle: 0, distance: 3.1, height: 1.3, target: 0.7 },
  { name: "tre quarti", angle: -40, distance: 3.1, height: 1.4, target: 0.7 },
  { name: "da fuori", angle: -90, distance: 3.1, height: 1.0, target: 0.7 },
  { name: "dalla parte dell'ostacolo", angle: 90, distance: 3.1, height: 1.2, target: 0.7 },
  { name: "dietro", angle: 180, distance: 3.1, height: 1.4, target: 0.7 },
  { name: "dall'alto", angle: 180, distance: 0.4, height: 3.6, target: 0 },
  { name: "pattini da fuori", angle: -50, distance: 1.75, height: 0.4, target: 0.1 },
  { name: "pattini da davanti", angle: 12, distance: 2.0, height: 0.45, target: 0.1 },
];
const LEAN_VIEW = GRIND_VIEWS.find((view) => view.name === "dietro")!;
const GRIND_LEANS = [-0.9, -0.45, 0, 0.45, 0.9]; // equilibrio: negativo pende a sinistra della marcia

const { positionals, values } = parseArgs({
  allowPositionals: true,
  options: {
    luogo: { type: "string", default: "tombstoned" },
    personaggio: { type: "string" },
    solo: { type: "string", default: "" },
    indirizzo: { type: "string", default: "http://localhost:5173" },
  },
});
const [mode, out] = positionals;
if (!MODES.includes(mode) || !out || !Object.hasOwn(PLACES, values.luogo) || (mode === "personaggio" && values.luogo !== "tombstoned")) {
  console.error(`Uso: npm run scatti -- <${MODES.join("|")}> <cartella> [--luogo ${Object.keys(PLACES).join("|")}] [--personaggio capsula] [--solo <nome>] [--indirizzo <url>]`);
  process.exit(1);
}
const chosen = ({ name }: { name: string }) => name.startsWith(values.solo);
const selectable = mode === "grind" ? GRINDS : mode === "animazioni" ? SEQUENCES : mode === "personaggio" ? PORTRAITS.map((p) => p.shot) : [];
if (values.solo && !selectable.some(chosen)) {
  console.error(`--solo vale con "personaggio", "animazioni" e "grind" e uno dei loro nomi: ${selectable.map((s) => s.name).join(", ")}`);
  process.exit(1);
}
const location = mode === "grind" ? "test-park" : values.luogo; // il park di prova ha sia il rail sia il ledge, dritti e in piano
const url = new URL(values.indirizzo);
url.searchParams.set("luogo", location);
if (values.personaggio) url.searchParams.set("personaggio", values.personaggio);
if (!(await fetch(url).then((r) => r.ok, () => false))) {
  console.error(`${url.origin} non risponde: avvia prima \`npm run dev\`.`);
  process.exit(1);
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const key = (type: "keydown" | "keyup", code: string) => `window.dispatchEvent(new KeyboardEvent("${type}", { code: "${code}", bubbles: true }));`;

/**
 * Per le immagini il tempo lo diamo noi, un sessantesimo per volta: il gioco si ferma appena nasce
 * (`window.game`), prima del primo fotogramma, così ogni esecuzione dà le stesse inquadrature.
 */
const MANUAL_TIME = `{ let game; Object.defineProperty(window, "game", { get: () => game, set: (g) => {
  game = g; const engine = g.scene.getEngine(); engine.stopRenderLoop(); engine.getDeltaTime = () => 1000 / 60;
  window.advance = (n) => { for (let i = 0; i < n; i++) g.scene.render(); }; } }); }`;

/** Apre il gioco in Chrome (protocollo DevTools) e aspetta che la scena sia pronta. */
async function openGame(port: number, manualTime: boolean): Promise<Page> {
  let target: { webSocketDebuggerUrl: string } | null = null;
  for (let i = 0; !target; i++) {
    if (i > 60) throw new Error("Chrome non risponde");
    target = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" }).then((r) => r.json(), () => null);
    if (!target) await sleep(200);
  }
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve) => (socket.onopen = resolve));
  const waiting = new Map<number, (message: any) => void>();
  let lastId = 0;
  let broken = false;
  socket.onmessage = (event) => {
    const message = JSON.parse(String(event.data));
    if (message.id) waiting.get(message.id)?.(message);
    if (message.method === "Runtime.exceptionThrown") {
      broken = true;
      console.error("errore:", message.params.exceptionDetails.exception?.description);
    }
    if (message.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(message.params.type)) {
      if (message.params.type === "error") broken = true;
      console.error(`${message.params.type}:`, message.params.args.map((a: any) => a.value ?? a.description).join(" ").slice(0, 600));
    }
  };
  const send = (method: string, params: object = {}) =>
    new Promise<any>((resolve) => {
      waiting.set(++lastId, resolve);
      socket.send(JSON.stringify({ id: lastId, method, params }));
    });
  const js = async (expression: string): Promise<unknown> => {
    const { result } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description);
    return result.result.value;
  };
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  await send("Emulation.setFocusEmulationEnabled", { enabled: true });
  if (manualTime) await send("Page.addScriptToEvaluateOnNewDocument", { source: MANUAL_TIME });
  await send("Page.navigate", { url: url.href });
  for (let i = 0; !(await js("!!window.game && window.game.scene.isReady()").catch(() => false)); i++) {
    if (broken || i > 150) throw new Error(`${url}: il gioco non parte`);
    await sleep(200);
  }
  // niente HUD di debug, ed equilibrio nel grind sempre uguale
  await js(`document.querySelector("#hud").style.display = "none"; game.skater.random = () => 0.5; true`);
  await sleep(1500); // compilazione degli shader
  return {
    js,
    async screenshot(crop) {
      const clip = crop && { x: crop.left, y: crop.top, width: crop.width, height: crop.height, scale: 1 };
      const shot = await send("Page.captureScreenshot", { format: "png", clip, optimizeForSpeed: crop !== undefined });
      return Buffer.from(shot.result.data, "base64");
    },
    async close() {
      await send("Page.close");
    },
  };
}

/** Porta lo skater nella situazione dello scatto, lo descrive, esegue `capture` e lascia i tasti. */
async function stage(page: Page, s: Shot, capture: () => Promise<void>): Promise<void> {
  const tap = s.tap ? `${key("keydown", s.tap)} advance(4); ${key("keyup", s.tap)}` : "";
  await page.js(`{ ${s.at} ${s.hold.map((k) => key("keydown", k)).join("")} advance(2); ${tap} advance(${Math.round(s.wait * 60)}); } true`);
  const state = await page.js(`game.skater.state + " @ " + game.skater.feet.asArray().map((n) => n.toFixed(1)).join(" ")`);
  await capture();
  console.log(s.name, state);
  await page.js(`${s.hold.map((k) => key("keyup", k)).join("")} true`);
}

async function photos(page: Page, shots: readonly Shot[]): Promise<void> {
  await page.js("advance(30); true");
  for (const s of shots) {
    await stage(page, s, async () => {
      await page.js(`new Promise((r) => requestAnimationFrame(() => { advance(1); requestAnimationFrame(() => r(true)); }))`);
      writeFileSync(path.join(out, `${s.name}.png`), await page.screenshot());
    });
  }
}

/** Una camera a parte per guardare il personaggio da vicino. */
async function addPortraitCamera(page: Page): Promise<void> {
  await page.js(`document.querySelector(".trick-hud").style.display = "none"; advance(30); { const follow = game.scene.activeCamera; window.portrait = new follow.constructor("ritratto", follow.position.clone(), game.scene);
    portrait.minZ = 0.05; window.follow = follow; } true`);
}

/** Un'immagine da un'inquadratura attorno al personaggio, con il tempo fermo. */
async function portrait(page: Page, v: Omit<View, "name">, crop?: Crop): Promise<Buffer> {
  await page.js(`new Promise((r) => requestAnimationFrame(() => { const s = game.skater, V = s.position.constructor;
    const engine = game.scene.getEngine(), time = engine.getDeltaTime; engine.getDeltaTime = () => 0;
    const a = Math.atan2(s.heading.x, s.heading.z) + ${v.angle} * Math.PI / 180;
    const body = game.scene.getTransformNodeByName("ragdoll-pelvis")?.position, at = body ? new V(body.x, body.y - 0.5, body.z) : s.feet;
    portrait.position = at.add(new V(Math.sin(a) * ${v.distance}, ${v.height}, Math.cos(a) * ${v.distance}));
    portrait.setTarget(at.add(new V(0, ${v.target}, 0)));
    game.scene.activeCamera = portrait; advance(1); game.scene.activeCamera = follow; engine.getDeltaTime = time;
    requestAnimationFrame(() => r(true)); }))`);
  return page.screenshot(crop);
}

/** Il personaggio da vicino, da più lati, in ogni posa. */
async function portraits(page: Page): Promise<void> {
  await addPortraitCamera(page);
  for (const { shot, views } of PORTRAITS.filter(({ shot }) => chosen(shot))) {
    await stage(page, shot, async () => {
      await page.js(`{ const s = game.skater, V = s.position.constructor, up = new V(0, 1, 0), axes = [V.Cross(up, s.heading), up, s.heading];
        window.bending = game.scene.onBeforeActiveMeshesEvaluationObservable.add(() => { for (const [bone, angles] of Object.entries(${JSON.stringify(shot.bend ?? {})})) {
          const node = game.scene.getTransformNodeByName(bone); angles.forEach((a, i) => a && node.rotate(axes[i], a * Math.PI / 180, 1)); } }); } true`);
      for (const v of views) {
        writeFileSync(path.join(out, `${shot.name}-${v.name}.png`), await portrait(page, v));
      }
      await page.js("game.scene.onBeforeActiveMeshesEvaluationObservable.remove(bending); true");
    });
  }
}

/** Un'immagine dalla camera di gioco, dov'è in questo momento, con il tempo fermo. */
async function gameView(page: Page, crop: Crop): Promise<Buffer> {
  await page.js(`new Promise((r) => requestAnimationFrame(() => { const engine = game.scene.getEngine(), time = engine.getDeltaTime;
    engine.getDeltaTime = () => 0; advance(1); engine.getDeltaTime = time; requestAnimationFrame(() => r(true)); }))`);
  return page.screenshot(crop);
}

/** Distanza tra il corpo in posa e la superficie sotto di lui, nel punto più vicino (m): negativa se affonda. Prova un vertice ogni dodici. */
async function groundGap(page: Page): Promise<number> {
  return (await page.js(`{ const V = game.skater.position.constructor, up = new V(0, 0.4, 0), down = new V(0, 3, 0), radius = 0.005; let gap = Infinity;
    for (const mesh of game.scene.meshes.filter((m) => m.skeleton)) { mesh.skeleton.prepare(true); const p = mesh.getPositionData(true), world = mesh.computeWorldMatrix(true);
      for (let i = 0; i < p.length; i += 36) { const v = V.TransformCoordinates(new V(p[i], p[i + 1], p[i + 2]), world), hit = game.skater.world.castSphere(v.add(up), v.subtract(down), radius);
        if (hit && hit.fraction > 0) gap = Math.min(gap, (v.y - hit.point.y) * hit.normal.y); } } gap; }`)) as number;
}

/** Un foglio per sequenza: una colonna per istante; nelle righe la camera di gioco, il lato e il tre quarti da davanti. */
async function sequences(page: Page): Promise<void> {
  const [width, height] = [300, 390];
  await addPortraitCamera(page);
  await page.js(`window.onRail = () => { const s = game.skater, V = s.position.constructor, [a, b] = game.level.grindLines.find((l) => l.kind === "rail").points, along = b.subtract(a).normalize();
    s.respawn(); s.position = a.add(along.scale(0.3)).add(new V(0, 0.25, 0)); s.heading = along; s.velocity = along.scale(4); s.state = "airborne"; }; true`);
  for (const q of SEQUENCES.filter((q) => chosen(q) && (q.location ?? "tombstoned") === location)) {
    const turn = q.turn ?? 0;
    const rows = [
      { ...SHEET_ROWS[0], angle: q.fakie ? 0 : 180, distance: 5, height: 2 },
      { ...SHEET_ROWS[1], angle: 90 + turn, distance: 3.1, height: 1.1 },
      { ...SHEET_ROWS[2], angle: 35 + turn, distance: 3.1, height: 1.5 },
    ];
    const gaps: number[] = [];
    const tiles: { input: Buffer; left: number; top: number }[] = [];
    const shots = Array.from({ length: FRAMES }, (_, i) => Math.round((q.from + i * q.every) * 60));
    let frame = 0;
    let end = 0;
    await page.js(`{ ${q.at} } true`);
    for (const { hold, seconds } of q.phases) {
      end += Math.round(seconds * 60);
      await page.js(`${hold.map((k) => key("keydown", k)).join("")} true`);
      for (const at of [...shots.filter((n) => n >= frame && n < end), end]) {
        await page.js(`advance(${at - frame}); true`);
        frame = at;
        if (at === end) break;
        for (const [row, { crop, angle, distance, height: eye }] of rows.entries()) {
          const image = q.fall && row === 0 ? await gameView(page, SHEET_ROWS[1].crop) : await portrait(page, { angle, distance, height: eye, target: 0.85 }, crop);
          const input = await sharp(image).resize(width, height).toBuffer();
          tiles.push({ input, left: shots.indexOf(at) * width, top: row * height });
        }
        if (q.fall && (await page.js(`game.skater.state === "bailing" && game.skater.fall.cause !== "wall"`))) gaps.push(await groundGap(page));
      }
      await page.js(`${hold.map((k) => key("keyup", k)).join("")} true`);
    }
    await sharp({ create: { width: FRAMES * width, height: rows.length * height, channels: 3, background: "#000" } })
      .composite(tiles)
      .jpeg({ quality: 90 })
      .toFile(path.join(out, `${q.name}.jpg`));
    console.log(q.name, `${tiles.length / rows.length} istanti, uno ogni ${q.every.toFixed(2)} s`);
    if (q.fall) console.log("  distanza da terra (cm, negativa se affonda):", gaps.map((gap) => (gap * 100).toFixed(1)).join("  ") || "nessuna caduta animata");
  }
}

/** Mette lo skater nel grind su una curva del luogo, da un po' il corpo fermo nella posa, con un certo equilibrio. */
async function startGrind(page: Page, keys: readonly string[], kind: "ledge" | "rail", fakie: boolean, balance: number, obstacle: "right" | "left" = "right"): Promise<void> {
  const state = await page.js(`{ const s = game.skater, V = s.position.constructor; s.respawn(); advance(30);
    // tra le curve di quel tipo e i due versi, quello con l'ostacolo dalla parte voluta
    const lines = game.level.grindLines.filter((l) => l.kind === "${kind}"), middle = lines.reduce((sum, l) => sum + l.points[0].x, 0) / lines.length;
    const [a, b] = lines[0].points, [from, to] = (middle - a.x) * (b.z - a.z) >= 0 === ${obstacle === "right"} ? [a, b] : [b, a], along = to.subtract(from).normalize();
    s.position = from.add(along.scale(0.8)).add(new V(0, 0.2, 0)); s.heading = along.scale(${fakie ? -1 : 1}); s.velocity = along.scale(3); s.fakie = ${fakie};
    s.state = "airborne"; ${keys.map((k) => key("keydown", k)).join("")} advance(4); ${keys.map((k) => key("keyup", k)).join("")}
    for (let i = 0; i < 36 && s.grind; i++) { Object.assign(s.grind.balance, { value: ${balance}, velocity: 0 }); advance(1); } }
    game.skater.state + " " + game.skater.grind?.trick`);
  if (!String(state).startsWith("grinding")) throw new Error(`grind non agganciato su ${kind}: ${state}`);
}

/** Caviglie e punte dei pattini rispetto allo skater (m). */
async function skatePoints(page: Page): Promise<number[][]> {
  return (await page.js(`["foot_l", "ball_l", "foot_r", "ball_r"].map((bone) => {
    const node = game.scene.getTransformNodeByName(bone); node.computeWorldMatrix(true); return node.getAbsolutePosition().subtract(game.skater.feet).asArray(); })`)) as number[][];
}

/** Un foglio per grind: la posa da più lati su ledge e rail (prime quattro righe), la posa allo specchio, le due in fakie, poi l'inclinazione arrivando in avanti e in fakie. */
async function grindSheets(page: Page): Promise<void> {
  const [width, height, columns] = [480, 520, GRIND_VIEWS.length / 2];
  const crop = { left: 490, top: 30, width: 942, height: 1020 };
  await addPortraitCamera(page);
  for (const { name, keys } of GRINDS.filter(chosen)) {
    const tiles: { input: Buffer; left: number; top: number }[] = [];
    const add = async (view: Omit<View, "name">, fakie: boolean, left: number, top: number, size = width) => {
      const image = await portrait(page, { ...view, angle: view.angle + (fakie ? 180 : 0) }, crop);
      tiles.push({ input: await sharp(image).resize(size, Math.round((size * height) / width)).toBuffer(), left: Math.round(left), top });
    };
    for (const [row, kind] of (["ledge", "rail"] as const).entries()) {
      await startGrind(page, keys, kind, false, 0);
      for (const [i, view] of GRIND_VIEWS.entries()) {
        await add(view, false, (i % columns) * width, (row * 2 + Math.floor(i / columns)) * height);
      }
    }
    const others = [{ fakie: false, obstacle: "left" }, { fakie: true, obstacle: "right" }, { fakie: true, obstacle: "left" }] as const;
    for (const [row, { fakie, obstacle }] of others.entries()) {
      await startGrind(page, keys, "ledge", fakie, 0, obstacle);
      for (const [i, view] of GRIND_VIEWS.slice(0, columns).entries()) {
        await add({ ...view, angle: obstacle === "left" ? -view.angle : view.angle }, fakie, i * width, (4 + row) * height);
      }
    }
    const leansTop = (4 + others.length) * height;
    let moved = 0;
    const small = (columns * width) / GRIND_LEANS.length;
    const smallHeight = Math.round((small * height) / width);
    for (const [row, { kind, fakie }] of ([{ kind: "ledge", fakie: false }, { kind: "rail", fakie: true }] as const).entries()) {
      await startGrind(page, keys, kind, fakie, 0);
      const planted = await skatePoints(page);
      for (const [i, balance] of GRIND_LEANS.entries()) {
        await startGrind(page, keys, kind, fakie, balance);
        for (const [k, p] of (await skatePoints(page)).entries()) moved = Math.max(moved, Math.hypot(...p.map((x, axis) => x - planted[k][axis])));
        await add(LEAN_VIEW, fakie, i * small, leansTop + row * smallHeight, Math.round(small));
      }
    }
    await sharp({ create: { width: columns * width, height: leansTop + 2 * smallHeight, channels: 3, background: "#000" } })
      .composite(tiles)
      .jpeg({ quality: 90 })
      .toFile(path.join(out, `foglio-${name}.jpg`));
    console.log(`foglio-${name}.jpg`, `inclinandosi i pattini si spostano al massimo di ${(moved * 1000).toFixed(1)} mm`);
  }
}

/** Il foglio delle pose, dagli scatti appena fatti. */
async function poseSheet(): Promise<void> {
  const [width, height] = [500, 650];
  const tiles = SHEET_ROWS.flatMap(({ view, crop }, row) =>
    SHEET.map(async (name, column) => ({
      input: await sharp(path.join(out, `${name}-${view}.png`)).extract(crop).resize(width, height).toBuffer(),
      left: column * width,
      top: row * height,
    })),
  );
  await sharp({ create: { width: SHEET.length * width, height: SHEET_ROWS.length * height, channels: 3, background: "#000" } })
    .composite(await Promise.all(tiles))
    .jpeg({ quality: 90 })
    .toFile(path.join(out, "foglio-pose.jpg"));
}

/** Corse vere con la spinta premuta. Una prima corsa di riscaldamento non conta. */
async function fps(page: Page, runs: readonly string[]): Promise<unknown> {
  const gpu = await page.js(`(() => { const gl = document.createElement("canvas").getContext("webgl2"); const info = gl.getExtension("WEBGL_debug_renderer_info");
    return gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER); })()`);
  const size = await page.js(`(() => { const e = game.scene.getEngine(); return e.getRenderWidth() + "x" + e.getRenderHeight(); })()`);
  const run = (at: string, seconds: number) =>
    page.js(`(async () => { ${at} ${key("keydown", "KeyW")} const times = []; const start = performance.now(); let last = start;
      while (last < start + ${seconds * 1000}) { await new Promise((r) => game.scene.onAfterRenderObservable.addOnce(r)); const now = performance.now(); times.push(now - last); last = now; }
      ${key("keyup", "KeyW")} return times; })()`) as Promise<number[]>;
  await run(runs[0], 1);
  const times: number[] = [];
  const lost: string[] = [];
  for (const [i, at] of runs.entries()) {
    let elapsed = 0;
    for (const t of await run(at, RUN_SECONDS)) {
      elapsed += t;
      times.push(t);
      // un fotogramma perso a 60 Hz dura almeno due intervalli (33 ms): 25 è la soglia a metà
      if (t > LOST_MS) lost.push(`corsa ${i + 1}, ${(elapsed / 1000).toFixed(2)} s: ${t.toFixed(0)} ms`);
    }
  }

  times.sort((a, b) => a - b);
  const mean = (t: readonly number[]) => t.reduce((a, b) => a + b, 0) / t.length;
  const at = (share: number) => times[Math.floor(times.length * share)];
  return {
    gpu,
    size,
    fps: +(1000 / mean(times)).toFixed(1),
    mediana_ms: +at(0.5).toFixed(2),
    p95_ms: +at(0.95).toFixed(2),
    fps_1pct: +(1000 / mean(times.slice(Math.floor(times.length * 0.99)))).toFixed(1),
    persi: lost.length,
    primi_persi: lost.slice(0, 5),
    fotogrammi: times.length,
  };
}

mkdirSync(out, { recursive: true });
const port = 9400 + Math.floor(Math.random() * 400);
const profile = mkdtempSync(path.join(tmpdir(), "scatti-"));
const chrome = spawn(
  process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
  [
    "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "--window-size=1920,1080",
    "--use-angle=d3d11", "--force_low_power_gpu", "--no-first-run", "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
    ...(mode === "fps-libero" ? ["--disable-gpu-vsync", "--disable-frame-rate-limit"] : []), "about:blank",
  ],
  { stdio: "ignore" },
);
const closed = new Promise((resolve) => chrome.once("close", resolve));
chrome.once("error", (error) => {
  console.error(`Chrome non parte (${error.message}): indica il percorso nella variabile CHROME.`);
  process.exit(1);
});
try {
  const page = await openGame(port, !mode.startsWith("fps"));
  const { shots, runs } = PLACES[location];
  if (mode === "foto") await photos(page, shots);
  else if (mode === "personaggio") {
    await portraits(page);
    if (!values.solo) await poseSheet();
  } else if (mode === "animazioni") await sequences(page);
  else if (mode === "grind") await grindSheets(page);
  else {
    const result = await fps(page, runs);
    console.log(result);
    writeFileSync(path.join(out, `${mode}.json`), JSON.stringify(result, null, 1));
  }
  await page.close();
} finally {
  chrome.kill();
  await closed;
  try {
    rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  } catch {
    // Windows può tenere bloccato qualche file per un momento: resta nella cartella temporanea
  }
}
