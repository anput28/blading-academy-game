/**
 * PROTOTIPO: immagini dalla camera di gioco e fps delle varianti, con Chrome senza finestra.
 *   node scripts/prototipo-stile.mjs foto  <cartella> [A,B,C]
 *   node scripts/prototipo-stile.mjs fps   <cartella> [0,A,B,C]         come su uno schermo a 60 Hz
 *   node scripts/prototipo-stile.mjs fps-libero <cartella> [0,A,B,C]   senza limite: quanto margine c'è
 * Serve `npm run dev` acceso sulla porta 5173. Chrome è avviato (e chiuso) da qui, con un profilo suo.
 */
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

const [mode, out, list] = process.argv.slice(2);
const variants = (list ?? (mode === "fps-libero" ? "0,A,B,C" : "A,B,C")).split(",");
mkdirSync(out, { recursive: true });
const port = 9400 + Math.floor(Math.random() * 400);
const chrome = spawn("C:/Program Files/Google/Chrome/Application/chrome.exe", [
  "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(path.join(tmpdir(), "stile-"))}`,
  "--window-size=1920,1080", "--use-angle=d3d11", "--force_low_power_gpu", "--no-first-run", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
  ...(mode === "fps-libero" ? ["--disable-gpu-vsync", "--disable-frame-rate-limit"] : []), "about:blank",
], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function open(url) {
  let target;
  for (let i = 0; !target; i++) {
    target = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" }).then((r) => r.json()).catch(() => null);
    if (!target) await sleep(200);
    if (i > 60) throw new Error("Chrome non risponde");
  }
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0;
  let broken = null;
  const waiting = new Map();
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.id) waiting.get(d.id)?.(d);
    if (d.method === "Runtime.exceptionThrown") console.log("ERRORE", d.params.exceptionDetails.exception?.description);
    if (d.method === "Runtime.consoleAPICalled" && d.params.type === "error") broken = "errore in console";
    if (d.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(d.params.type)) console.log(d.params.type, d.params.args.map((a) => a.value ?? a.description).join(" ").slice(0, 600));
  };
  const send = (method, params = {}) => new Promise((r) => (waiting.set(++id, r), ws.send(JSON.stringify({ id, method, params }))));
  const js = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description);
    return r.result.result.value;
  };
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  await send("Emulation.setFocusEmulationEnabled", { enabled: true });
  await send("Page.navigate", { url });
  for (let i = 0; !(await js("!!window.game && window.game.scene.isReady()").catch(() => false)); i++) {
    if (broken || i > 100) throw new Error(`${url}: il gioco non parte`);
    await sleep(200);
  }
  await js(`document.querySelectorAll("#hud,#prototipo-barra").forEach((e) => (e.style.display = "none")); game.skater.random = () => 0.5; true`);
  return { js, send, close: () => send("Page.close") };
}

const key = (type, code) => `window.dispatchEvent(new KeyboardEvent("${type}", { code: "${code}", bubbles: true }));`;
/** Mette lo skater in un punto (coordinate Babylon, metri), con direzione e velocità. */
const place = (x, y, z, dx, dz, speed) => `{ const s = game.skater; s.respawn(); const V = s.position.constructor; const l = Math.hypot(${dx}, ${dz});
  s.position = new V(${x}, ${y} + 0.13, ${z}); s.heading = new V(${dx} / l, 0, ${dz} / l); s.velocity = s.heading.scale(${speed}); s.markSafe(); }`;
const START = "game.scene.getEngine().stopRenderLoop();";

// Le inquadrature: posizione di partenza, tasti tenuti premuti, attesa (s), eventuale scatto quando `when` è vero
const SHOTS = [
  { name: "1-ingresso", at: place(0, 0, -19, 0, -1, 3), hold: ["KeyW"], wait: 1.1 },
  { name: "2-funbox", at: place(6.6, 0, -20, 0.0, -1, 5), hold: [], wait: 0.9 },
  { name: "4-ritorno", at: place(-1.5, 0, -45, 0.12, 1, 4), hold: ["KeyW"], wait: 1.3 },
  { name: "3-soul", at: place(11.95, 1.25, -30, 0, -1, 6), hold: [], soul: true, wait: 0.5 },
];

async function photos(v) {
  const page = await open(`http://localhost:5173/?variant=${v}`);
  await sleep(1200); // compilazione degli shader
  // da qui il tempo lo diamo noi, un sessantesimo per volta: stesse inquadrature in tutte le varianti
  await page.js(`${START} game.scene.getEngine().getDeltaTime = () => 1000 / 60; window.avanti = (n) => { for (let i = 0; i < n; i++) game.scene.render(); }; avanti(30); true`);
  for (const s of SHOTS) {
    await page.js(`{ ${s.at} ${s.hold.map((k) => key("keydown", k)).join("")} avanti(2);
      ${s.soul ? `${key("keydown", "KeyV")} avanti(4); ${key("keyup", "KeyV")}` : ""} avanti(${Math.round(s.wait * 60)}); } true`);
    const state = await page.js(`[game.skater.state, game.skater.feet.asArray().map((n) => +n.toFixed(1)).join(" ")].join(" @ ")`);
    await page.js(`new Promise((r) => requestAnimationFrame(() => { avanti(1); requestAnimationFrame(() => r(true)); }))`);
    const shot = await page.send("Page.captureScreenshot", { format: "png" });
    writeFileSync(path.join(out, `${v}-${s.name}.png`), Buffer.from(shot.result.data, "base64"));
    console.log(v, s.name, state);
    await page.js(`${s.hold.map((k) => key("keyup", k)).join("")} true`);
  }
  await page.close();
}

/** Corsa vera con la spinta premuta: andata e ritorno nel park. Il primo secondo (riscaldamento) non conta. */
async function fps(v) {
  const page = await open(`http://localhost:5173/?variant=${v}`);
  await sleep(1500);
  const r = await page.js(`(async () => {
    const engine = game.scene.getEngine(); const gl = engine._gl; const info = gl.getExtension("WEBGL_debug_renderer_info");
    const frame = () => new Promise((r) => game.scene.onAfterRenderObservable.addOnce(r));
    const run = async (put, seconds) => { put(); ${key("keydown", "KeyW")} const t = []; let last = performance.now(); const start = last;
      while (last < start + seconds * 1000) { await frame(); const n = performance.now(); t.push([n - start, n - last]); last = n; }
      ${key("keyup", "KeyW")} return t; };
    const go = [() => ${place(0, 0, -19, 0, -1, 4)}, () => ${place(-1.5, 0, -45, 0.05, 1, 4)}];
    await run(go[0], 1);
    const stats = (all) => { const t = all.map((x) => x[1]).sort((a, b) => a - b); const sum = t.reduce((a, b) => a + b, 0); const worst = t.slice(Math.floor(t.length * 0.99));
      return { fps: +(1000 * t.length / sum).toFixed(1), mediana_ms: +t[t.length >> 1].toFixed(2), p95_ms: +t[Math.floor(t.length * 0.95)].toFixed(2),
        fps_1pct: +(1000 * worst.length / worst.reduce((a, b) => a + b, 0)).toFixed(1), persi_pct: +(100 * t.filter((x) => x > 25).length / t.length).toFixed(1), oltre_50ms: t.filter((x) => x > 50).length }; };
    const out = { gpu: info && gl.getParameter(info.UNMASKED_RENDERER_WEBGL), size: gl.drawingBufferWidth + "x" + gl.drawingBufferHeight, ...stats([...await run(go[0], 4), ...await run(go[1], 4)]) };
    return out;
  })()`);
  await page.close();
  return r;
}

try {
  if (mode === "foto") await Promise.all(variants.map(photos));
  else {
    const all = {};
    for (const v of variants) {
      all[v] = await fps(v); // una per volta: insieme si ruberebbero la scheda grafica
      console.log(v, JSON.stringify(all[v]));
    }
    writeFileSync(path.join(out, `${mode}.json`), JSON.stringify(all, null, 1));
  }
} finally {
  chrome.kill();
}
