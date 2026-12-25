import type { Scene } from "@babylonjs/core/scene";
import { Constants } from "@babylonjs/core/Engines/constants";
import { DynamicTexture } from "@babylonjs/core/Materials/Textures/dynamicTexture";
import { Texture } from "@babylonjs/core/Materials/Textures/texture";
import { GOLDEN_HOUR } from "./goldenHour";

const WIDTH = 4096; // tutto il giro dell'orizzonte
const HEIGHT = 512;
const PIXELS_PER_RADIAN = WIDTH / (2 * Math.PI);
/** Altezza sull'orizzonte coperta dall'immagine (rad). */
export const CLOUDS_TOP = HEIGHT / PIXELS_PER_RADIAN;

/** Fasce di nuvole, in radianti: lontane e piccole in basso, più grandi in alto. `share` è la quota di spicchi con una nuvola. */
const BANDS = [
  { cells: 13, low: 0.1, spread: 0.1, size: 0.07, share: 0.8 },
  { cells: 9, low: 0.24, spread: 0.2, size: 0.12, share: 0.8 },
];

/** Numero 0..1 sempre uguale per lo stesso `n`. */
function hash(n: number): number {
  const s = Math.sin(n * 127.1 + 11.7) * 43758.5453;
  return s - Math.floor(s);
}

/**
 * Le nuvole, disegnate una volta all'avvio su una striscia che fa il giro dell'orizzonte: calcolarle nello
 * shader del cielo costava 5 ms a fotogramma. Ognuna è l'unione di cinque cerchi con la base piatta.
 */
export function drawClouds(scene: Scene): DynamicTexture {
  const texture = new DynamicTexture("clouds", { width: WIDTH, height: HEIGHT }, scene, false, Texture.BILINEAR_SAMPLINGMODE, Constants.TEXTUREFORMAT_RGBA);
  const c = texture.getContext() as unknown as CanvasRenderingContext2D;
  c.clearRect(0, 0, WIDTH, HEIGHT);
  for (const { cells, low, spread, size, share } of BANDS) {
    for (let cell = 0; cell < cells; cell++) {
      const id = cell + cells * 3;
      if (hash(id) > share) continue;
      const scale = size * (0.65 + 0.7 * hash(id + 0.31)) * PIXELS_PER_RADIAN;
      const x = ((cell + 0.5) / cells) * WIDTH;
      const y = HEIGHT - (low + spread * hash(id + 0.57)) * PIXELS_PER_RADIAN;
      drawCloud(c, id, x, y, scale);
    }
  }
  // alfa premoltiplicato: i bordi sfumano nel cielo senza orlo scuro
  texture.update(true, true);
  texture.wrapU = Texture.WRAP_ADDRESSMODE;
  texture.wrapV = Texture.CLAMP_ADDRESSMODE;
  return texture;
}

/** Una nuvola con il centro della base in (x, y), `scale` pixel per unità: larga circa 3,4 e alta 1,2. */
function drawCloud(c: CanvasRenderingContext2D, id: number, x: number, y: number, scale: number): void {
  const puffs = [-2, -1, 0, 1, 2].map((k) => {
    const radius = (0.82 - 0.2 * Math.abs(k)) * (0.8 + 0.4 * hash(id * 7.3 + k));
    return { x: k * 0.58, y: -radius * 0.35, radius };
  });
  const outline = (dx: number, dy: number) => {
    const path = new Path2D();
    for (const p of puffs) {
      path.moveTo(p.x + dx + p.radius, p.y + dy);
      path.arc(p.x + dx, p.y + dy, p.radius, 0, 2 * Math.PI);
    }
    return path;
  };
  c.save();
  c.translate(x, y);
  c.scale(scale, scale);
  c.beginPath();
  c.rect(-3, -3, 6, 3); // base piatta
  c.clip();
  c.fillStyle = GOLDEN_HOUR.clouds.light;
  c.fill(outline(0, 0));
  c.clip(outline(0, 0));
  c.filter = `blur(${(scale * 0.05).toFixed(1)}px)`; // dove il browser non lo prevede, il bordo dell'ombra resta netto
  c.fillStyle = GOLDEN_HOUR.clouds.shade;
  c.fill(outline(-0.12, 0.42));
  c.restore();
}
