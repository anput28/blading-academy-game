/**
 * PROTOTIPO, da buttare dopo la scelta (ADR 0015, passo 1 dell'ordine di lavoro).
 * Domanda: quale colore e quale luce per il Tombstoned?
 * Tre varianti sulla pagina del gioco, con `?variant=A|B|C` (`?variant=0` = gioco com'è oggi).
 * Differiscono per DOVE sta il colore, non solo per la tavolozza:
 *   A nella luce, B nella foschia (sagome), C dipinto sulle superfici.
 */

export type Vec3 = readonly [number, number, number];
export type Piece = "ingresso" | "mini" | "funbox" | "vasca" | "parete1" | "parete2" | "parete3" | "parete4" | "parete5";

export interface Variant {
  key: string;
  name: string;
  /** Direzione in cui viaggia la luce del sole. Babylon: +X cimitero, -X città, -Z verso il fondo del park. */
  sunDirection: Vec3;
  sun: { color: string; intensity: number };
  /** Luce del cielo (dall'alto) e rimbalzo (dal basso): sono il colore delle ombre. */
  sky: { up: string; down: string; intensity: number };
  dome: { top: string; middle: string; horizon: string; glow: string; disc: number };
  /** Foschia: densità, e colore verso il sole (glow) o altrove (horizon). `max` lascia leggibile il fondo. */
  fog: { density: number; start: number; max: number };
  /** Colori dei materiali della scena, per nome (build_tombstoned.py). */
  world: Record<string, string>;
  coping: string;
  ledgeTop: string;
  /** Solo C: ogni pezzo ha il suo colore (rampa, piano). */
  pieces?: Partial<Record<Piece, readonly [slope: string, top: string]>>;
  murals: { style: "onde" | "segno" | "festa"; colors: readonly string[]; letters: string };
  fence: { color: string; alpha: number };
  character: Record<string, string>;
  rim: { color: string; strength: number };
  /** Fasci di luce tra i cipressi (solo B): colore e forza. */
  shafts?: { color: string; strength: number };
  /** Apre varchi nella fila dei cipressi. */
  cypressGaps: boolean;
  vignette: number;
  /** Quanto i colori vivaci restano accesi anche in ombra (0..1). */
  glow: number;
  /** Quanto il piano dei ledge resta chiaro in ombra (0..1): si devono leggere in velocità. */
  ledgeGlow?: number;
}

const CARS = (a: string, b: string, c: string) => ({ car_white: a, car_grey: b, car_dark: c, car_blue: b, car_red: a });

const BASE: readonly Variant[] = [
  {
    key: "A",
    name: "Ora d'oro — il colore è nella luce",
    sunDirection: [0.8, -0.37, 0.46],
    sun: { color: "#FFB04F", intensity: 1.75 },
    sky: { up: "#8A84C8", down: "#B87A80", intensity: 0.66 },
    dome: { top: "#7C8FD0", middle: "#F2B59A", horizon: "#FFCF94", glow: "#FFE3A6", disc: 1 },
    fog: { density: 0.0085, start: 10, max: 0.86 },
    world: {
      slab: "#DCC3A2", ramp: "#F0DBBB", ledge: "#E2C6A8", metal: "#6A5A78", fence_post: "#6E5872", bin: "#5B4660", tire: "#3B2E44",
      court: "#C98468", hoop: "#6A5A78", asphalt: "#A98A94", gravel: "#D6B79C", bricks: "#C98F78", sidewalk: "#D2B3A2", dirt: "#C79A74",
      wall: "#EBCDB0", tomb: "#E9CFBA", cypress: "#4F6156", trunk: "#5A4150", building_white: "#EBCBB4", building_pink: "#E2A48E",
      building_beige: "#E0B78F", bridge: "#B99DAE", bridge_steel: "#9C82A0", barrier: "#E0714F", pier: "#D9B9AA", glass: "#5F5678",
      ...CARS("#EAD8C8", "#A98BA0", "#5A4A68"),
    },
    coping: "#FF5A2C",
    ledgeTop: "#FFF0D2",
    murals: { style: "onde", colors: ["#F0673F", "#FFC24A", "#2E9C9A", "#7A4E8C", "#FFF0D2"], letters: "SOUL" },
    fence: { color: "#7A6078", alpha: 0.5 },
    character: { pelle: "#D09A74", felpa: "#12A5A0", jeans: "#2C2838", nero: "#201C28", barba: "#35231F", occhi: "#17100F", bocca: "#9A5A4B", ruote: "#FFF0D2", telaio: "#4A4358" },
    rim: { color: "#FFC67A", strength: 0.55 },
    cypressGaps: false,
    vignette: 0.28,
    glow: 0.55,
  },
  {
    key: "B",
    name: "Foschia — sagome e fasci di luce",
    sunDirection: [-0.8, -0.47, 0.37],
    sun: { color: "#FFE9A8", intensity: 1.3 },
    sky: { up: "#4E9AA3", down: "#2F6F7C", intensity: 0.85 },
    dome: { top: "#4C98A4", middle: "#8CC9C2", horizon: "#A5D8CB", glow: "#F4F2C0", disc: 0.35 },
    fog: { density: 0.019, start: 5, max: 0.95 },
    world: {
      slab: "#6FA3A5", ramp: "#8DBDB8", ledge: "#7FB2AF", metal: "#23505E", fence_post: "#23505E", bin: "#1E4552", tire: "#17353F",
      court: "#4C8288", hoop: "#23505E", asphalt: "#4C7F88", gravel: "#6A9C9C", bricks: "#5C8E92", sidewalk: "#6A9C9E", dirt: "#5F9090",
      wall: "#86B8B2", tomb: "#7FB0AC", cypress: "#1F5058", trunk: "#1B4049", building_white: "#7FB3B0", building_pink: "#76A9A9",
      building_beige: "#7AADA9", bridge: "#3F7884", bridge_steel: "#336875", barrier: "#3A7180", pier: "#4F8A92", glass: "#23505E",
      ...CARS("#6FA5A8", "#4B828B", "#24505D"),
    },
    coping: "#FFD23F",
    ledgeTop: "#D5EFDB",
    murals: { style: "segno", colors: ["#2B6C79", "#B9E3D4", "#FFD23F", "#FF5B3A"], letters: "BARI" },
    fence: { color: "#2B5F6C", alpha: 0.55 },
    character: { pelle: "#C08B6C", felpa: "#FF4B2B", jeans: "#16303A", nero: "#10242C", barba: "#1D1C1E", occhi: "#0B1114", bocca: "#7F4B40", ruote: "#E8F3DE", telaio: "#2B4C57" },
    rim: { color: "#E6F7CF", strength: 0.6 },
    shafts: { color: "#FFE9A0", strength: 0.1 },
    cypressGaps: true,
    vignette: 0.4,
    glow: 0.95,
  },
  {
    key: "C",
    name: "Murales — il colore è dipinto sul park",
    sunDirection: [0.8, -0.46, -0.38],
    sun: { color: "#FFE2B4", intensity: 1.05 },
    sky: { up: "#BCC2EE", down: "#C49AB4", intensity: 0.78 },
    dome: { top: "#3FA9DC", middle: "#9BD8E6", horizon: "#FFD9C2", glow: "#FFF0CF", disc: 0.6 },
    fog: { density: 0.0048, start: 25, max: 0.75 },
    world: {
      slab: "#C9C3DC", ramp: "#E4DDEA", ledge: "#F4EAD8", metal: "#4A4A7A", fence_post: "#5A5F96", bin: "#4A4A7A", tire: "#33335A",
      court: "#4FB7B2", hoop: "#F2684A", asphalt: "#8F92BE", gravel: "#E7D6C8", bricks: "#E8A08C", sidewalk: "#D6CDDF", dirt: "#E3BE8E",
      wall: "#F3E0D2", tomb: "#F5E8DE", cypress: "#2F8F7A", trunk: "#7A5670", building_white: "#F6E6DA", building_pink: "#F5A9A0",
      building_beige: "#F7CD8E", bridge: "#A9A6D4", bridge_steel: "#8D8AC4", barrier: "#FF7A50", pier: "#C7BFE2", glass: "#5B6CB0",
      ...CARS("#FFF3E6", "#7FC4D8", "#5B5C9C"),
    },
    coping: "#FFFFFF",
    ledgeTop: "#FFFFFF",
    pieces: {
      ingresso: ["#FF8FA0", "#FFC0C0"],
      mini: ["#35BDB4", "#9BE3D4"],
      funbox: ["#FFB23E", "#FFD88A"],
      vasca: ["#7F78DC", "#B4AEF0"],
      parete1: ["#7F78DC", "#B4AEF0"], parete2: ["#FF7A66", "#FFB8A8"], parete3: ["#FFB23E", "#FFD88A"],
      parete4: ["#35BDB4", "#9BE3D4"], parete5: ["#FF8FA0", "#FFC0C0"],
    },
    murals: { style: "festa", colors: ["#FF5E57", "#FFC93C", "#22B8B0", "#5B5FD6", "#FF8FB1", "#FFFFFF"], letters: "TOMBSTONED" },
    fence: { color: "#6A6FA8", alpha: 0.4 },
    character: { pelle: "#D9A17C", felpa: "#FF2461", jeans: "#2B2A48", nero: "#1C1B30", barba: "#3A2622", occhi: "#17100F", bocca: "#A5604F", ruote: "#FFFFFF", telaio: "#46457A" },
    rim: { color: "#FFFFFF", strength: 0.3 },
    cypressGaps: false,
    vignette: 0.1,
    glow: 0.6,
  },
];

/** Scelta di Angelo: la luce di A con i graffiti di B (provvisori, per la demo). */
const CHOSEN: Variant = {
  ...BASE[0],
  key: "D",
  name: "Scelta — luce di A, graffiti di B",
  murals: BASE[1].murals,
  ledgeGlow: 0.5,
};

export const VARIANTS: readonly Variant[] = [...BASE, CHOSEN];
