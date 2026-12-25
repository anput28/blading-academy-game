/**
 * Graffiti originali a grandi macchie di colore, disegnati all'avvio su un'unica immagine.
 * Provvisorio: con il Tombstoned definitivo l'immagine arriva già pronta da uno script.
 */

export const ATLAS = 2048;
/** Riquadri dell'immagine [x, y, larghezza, altezza] in pixel, y dall'alto. */
export const REGIONS = {
  spalla: [0, 0, 2048, 568],
  parete: [0, 576, 2048, 300],
  funboxFronte: [0, 884, 900, 380],
  funboxLato: [908, 884, 1140, 320],
  mini: [0, 1272, 900, 280],
  ingresso: [908, 1272, 800, 420],
  pila: [0, 1700, 800, 340],
  bianco: [1800, 1800, 200, 200],
} as const satisfies Record<string, readonly [number, number, number, number]>;
export type Region = keyof typeof REGIONS;

function seeded(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a * 16807) % 2147483647;
    return a / 2147483647;
  };
}

type Ctx = CanvasRenderingContext2D;

function blob(c: Ctx, r: () => number, x: number, y: number, size: number, color: string, squash: number): void {
  const n = 7;
  const pts = Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2;
    const k = size * (0.7 + r() * 0.5);
    return [x + Math.cos(a) * k, y + Math.sin(a) * k * squash] as const;
  });
  c.fillStyle = color;
  c.beginPath();
  for (let i = 0; i < n; i++) {
    const [ax, ay] = pts[i];
    const [bx, by] = pts[(i + 1) % n];
    if (i === 0) c.moveTo((ax + pts[n - 1][0]) / 2, (ay + pts[n - 1][1]) / 2);
    c.quadraticCurveTo(ax, ay, (ax + bx) / 2, (ay + by) / 2);
  }
  c.fill();
}

/** Lettere gonfie: stesso testo ingrossato due volte (ombra piena e faccia). */
function bubble(c: Ctx, r: () => number, text: string, x: number, y: number, size: number, face: string, shadow: string, light: string): void {
  c.font = `900 ${size}px "Arial Black", Impact, sans-serif`;
  c.lineJoin = "round";
  c.textBaseline = "middle";
  c.textAlign = "center";
  const step = size * 0.78;
  [...text].forEach((ch, i) => {
    c.save();
    c.translate(x + (i - (text.length - 1) / 2) * step, y + (r() - 0.5) * size * 0.16);
    c.rotate((r() - 0.5) * 0.22);
    c.strokeStyle = c.fillStyle = shadow;
    c.lineWidth = size * 0.3;
    c.strokeText(ch, size * 0.07, size * 0.08);
    c.strokeStyle = c.fillStyle = face;
    c.lineWidth = size * 0.15;
    c.strokeText(ch, 0, 0);
    c.fillText(ch, 0, 0);
    c.fillStyle = light;
    c.beginPath();
    c.ellipse(-size * 0.2, -size * 0.3, size * 0.07, size * 0.045, -0.5, 0, Math.PI * 2);
    c.fill();
    c.restore();
  });
}

const [PETROL, MINT, YELLOW, RED] = ["#2B6C79", "#B9E3D4", "#FFD23F", "#FF5B3A"];

/** Disegna tutti i graffiti: poche sagome grandi con un accento acceso. `background` è il colore del muro o della rampa sotto. */
export function paintMurals(c: Ctx, background: (region: Region) => string): void {
  c.fillStyle = "#fff";
  c.fillRect(0, 0, ATLAS, ATLAS);
  (Object.keys(REGIONS) as Region[]).forEach((name, index) => {
    if (name === "bianco") return;
    const [x, y, w, h] = REGIONS[name];
    const r = seeded(97 + index * 1013);
    c.save();
    c.beginPath();
    c.rect(x - 4, y - 4, w + 8, h + 8);
    c.clip();
    c.translate(x, y);
    c.fillStyle = background(name);
    c.fillRect(-4, -4, w + 8, h + 8);
    blob(c, r, w * 0.22, h * 0.6, h * 0.5, PETROL, 0.9);
    if (name === "spalla" || name === "parete") blob(c, r, w * 0.8, h * 0.65, h * 0.55, PETROL, 0.8);
    blob(c, r, w * 0.27, h * 0.5, h * 0.24, index % 2 ? YELLOW : RED, 1);
    if (name === "spalla") bubble(c, r, "BARI", w * 0.55, h * 0.52, h * 0.46, MINT, PETROL, "#fff");
    if (name === "parete") bubble(c, r, "28", w * 0.52, h * 0.5, h * 0.6, YELLOW, PETROL, "#fff");
    c.restore();
  });
}
