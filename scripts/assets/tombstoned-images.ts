/**
 * Disegna le immagini del Tombstoned, separate dalla geometria: i graffiti e la rete della recinzione.
 *
 *   npm run graffiti
 *
 * Tutto è originale, lettere comprese: sono tracciati disegnati qui, non un carattere. Lo script
 * sovrascrive graffiti.png: se i graffiti sono stati sostituiti con un'altra immagine, non va rieseguito.
 * I riquadri dell'immagine sono in tombstoned.style.json, letto anche da build_tombstoned.py.
 */
import { mkdir } from "node:fs/promises";
import path from "node:path";
import sharp from "sharp";
import style from "./tombstoned.style.json" with { type: "json" };

const FOLDER = path.resolve(import.meta.dirname, "../../public/assets/locations/tombstoned");
const [PETROL, MINT, YELLOW, RED, WHITE] = ["#2B6C79", "#B9E3D4", "#FFD23F", "#FF5B3A", "#FFFFFF"];
/** Il fondo di ogni riquadro sborda un poco, così da lontano i riquadri vicini non si mescolano. */
const BLEED = 4;

type RegionName = keyof typeof style.graffiti.regions;
type Random = () => number;

/** Numeri casuali ripetibili: lo stesso seme dà sempre lo stesso disegno. */
function seeded(seed: number): Random {
  let a = seed;
  return () => {
    a = (a * 16807) % 2147483647;
    return a / 2147483647;
  };
}

const n = (value: number) => value.toFixed(3);

/** Macchia tonda e irregolare. */
function blob(r: Random, x: number, y: number, size: number, color: string, squash: number): string {
  const corners = 7;
  const points = Array.from({ length: corners }, (_, i) => {
    const angle = (i / corners) * Math.PI * 2;
    const k = size * (0.7 + r() * 0.5);
    return [x + Math.cos(angle) * k, y + Math.sin(angle) * k * squash];
  });
  const middle = (i: number) => {
    const [a, b] = [points[i % corners], points[(i + 1) % corners]];
    return `${n((a[0] + b[0]) / 2)} ${n((a[1] + b[1]) / 2)}`;
  };
  const curves = points.map((p, i) => `Q${n(p[0])} ${n(p[1])} ${middle(i)}`).join("");
  return `<path d="M${middle(corners - 1)}${curves}Z" fill="${color}"/>`;
}

/**
 * Lettere disegnate da zero: lo scheletro del tratto, alto 1 circa e centrato nell'origine.
 * Il pennello largo e tondo le rende gonfie.
 */
const LETTERS: Readonly<Record<string, { width: number; stroke: string; shine: [number, number] }>> = {
  B: { width: 0.78, stroke: "M-.22-.33V.33M-.22-.33H.02A.16.16 0 0 1 .02-.01H-.22M.02-.01H.06A.17.17 0 0 1 .06.33H-.22", shine: [-0.24, -0.35] },
  A: { width: 0.8, stroke: "M-.29.33L0-.33L.29.33M-.2.21H.2", shine: [-0.05, -0.33] },
  R: { width: 0.8, stroke: "M-.22.33V-.33H.04A.18.18 0 0 1 .04.03H-.22M.02.03L.23.33", shine: [-0.24, -0.35] },
  I: { width: 0.5, stroke: "M0-.33V.33", shine: [-0.03, -0.35] },
  S: { width: 0.76, stroke: "M.2-.23C.12-.37-.21-.38-.21-.17C-.21.03.22-.04.22.17C.22.38-.14.38-.23.21", shine: [-0.12, -0.32] },
  K: { width: 0.8, stroke: "M-.22-.33V.33M.22-.33L-.18.05M-.03-.08L.25.33", shine: [-0.24, -0.35] },
  8: { width: 0.8, stroke: "M0-.34A.17.16 0 0 1 0-.02A.17.16 0 0 1 0-.34ZM0-.02A.22.18 0 0 1 0 .34A.22.18 0 0 1 0-.02Z", shine: [-0.12, -0.31] },
};

/** Scritta a lettere gonfie: ombra piena sotto, faccia sopra, un riflesso. */
function bubble(r: Random, text: string, x: number, y: number, size: number, face: string, shadow: string): string {
  const letters = [...text].map((character) => LETTERS[character]);
  let left = -letters.reduce((sum, letter) => sum + letter.width, 0) / 2;
  return letters
    .map(({ width, stroke, shine }) => {
      const center = left + width / 2;
      left += width;
      const shift = (r() - 0.5) * 0.16;
      const turn = ((r() - 0.5) * 0.22 * 180) / Math.PI;
      return `<g transform="translate(${n(x + center * size)} ${n(y + shift * size)}) rotate(${n(turn)}) scale(${size})" fill="none" stroke-linecap="round" stroke-linejoin="round">
        <path d="${stroke}" transform="translate(.07 .08)" stroke="${shadow}" stroke-width=".4"/>
        <path d="${stroke}" stroke="${face}" stroke-width=".25"/>
        <ellipse cx="${shine[0]}" cy="${shine[1]}" rx=".06" ry=".035" transform="rotate(-28 ${shine[0]} ${shine[1]})" fill="${WHITE}"/>
      </g>`;
    })
    .join("");
}

/** Il disegno di un riquadro: poche sagome grandi con un accento acceso. */
function drawing(name: RegionName, index: number, w: number, h: number): string {
  const r = seeded(97 + index * 1013);
  const wide = name === "spalla" || name === "parete";
  return [
    blob(r, w * 0.22, h * 0.6, h * 0.5, PETROL, 0.9),
    wide ? blob(r, w * 0.8, h * 0.65, h * 0.55, PETROL, 0.8) : "",
    blob(r, w * 0.27, h * 0.5, h * 0.24, index % 2 ? YELLOW : RED, 1),
    name === "spalla" ? bubble(r, "BARI", w * 0.55, h * 0.5, h * 0.52, MINT, PETROL) : "",
    name === "parete" ? bubble(r, "SK8", w * 0.52, h * 0.47, h * 0.68, YELLOW, PETROL) : "",
  ].join("");
}

function graffiti(): string {
  const { size, regions } = style.graffiti;
  const boxes = (Object.keys(regions) as RegionName[]).map((name, index) => {
    const { rect, background } = regions[name];
    const [x, y, w, h] = rect;
    const area = `x="${-BLEED}" y="${-BLEED}" width="${w + 2 * BLEED}" height="${h + 2 * BLEED}"`;
    return `<clipPath id="${name}"><rect ${area}/></clipPath>
      <g transform="translate(${x} ${y})" clip-path="url(#${name})"><rect ${area} fill="${style.colors[background as keyof typeof style.colors]}"/>${drawing(name, index, w, h)}</g>`;
  });
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}"><rect width="100%" height="100%" fill="${WHITE}"/>${boxes.join("")}</svg>`;
}

/** Rete a rombi, una sola maglia che si ripete: bianca, il colore lo dà il file 3D. */
const NET_SIZE = 128;
function net(): string {
  const lines = [-1, 0, 1, 2].flatMap((k) => [`M${k * 64 - 64}-64L${k * 64 + 192} 192`, `M${k * 64 - 64} 192L${k * 64 + 192}-64`]);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${NET_SIZE}" height="${NET_SIZE}"><path d="${lines.join("")}" stroke="${WHITE}" stroke-width="7"/></svg>`;
}

await mkdir(FOLDER, { recursive: true });
const png = { compressionLevel: 9 } as const;
const graffitiFile = path.join(FOLDER, style.graffiti.image);
await sharp(Buffer.from(graffiti())).removeAlpha().png(png).toFile(graffitiFile);

// Bianco anche dove è trasparente: altrimenti da lontano i fili si sporcano di nero.
const wires = await sharp(Buffer.from(net())).extractChannel("alpha").toBuffer();
const netFile = path.join(FOLDER, style.fence.image);
await sharp({ create: { width: NET_SIZE, height: NET_SIZE, channels: 3, background: WHITE } }).joinChannel(wires).png(png).toFile(netFile);
console.log(`✓ ${graffitiFile}\n✓ ${netFile}`);
