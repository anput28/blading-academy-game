import json from "../../../content/tricks/grinds.json";
import type { Vec2 } from "../../core/actions";

export const GRIND_FAMILIES = ["soul", "groove"] as const;
export type GrindFamily = (typeof GRIND_FAMILIES)[number];

/** Neutro + 8 direzioni dello stick (docs/input-system.md). */
export const DIRECTIONS = ["neutral", "up", "up-right", "right", "down-right", "down", "down-left", "left", "up-left"] as const;
export type Direction = (typeof DIRECTIONS)[number];

export interface GrindDefinition {
  readonly id: string;
  /** Nome del grind base (Book of Grinds). */
  readonly name: string;
  readonly family: GrindFamily;
  readonly direction: Direction;
  /** 1, o 2 se si tiene premuto il tasto pagina 2. */
  readonly page: 1 | 2;
}

/** Sotto questa intensità lo stick conta come neutro. */
const DIRECTION_DEADZONE = 0.5;

/** Direzione dello stick in 8 settori (più il neutro). */
export function directionOf(move: Vec2): Direction {
  if (Math.hypot(move.x, move.y) < DIRECTION_DEADZONE) return "neutral";
  const sector = Math.round(Math.atan2(move.x, move.y) / (Math.PI / 4));
  return DIRECTIONS[((sector % 8) + 8) % 8 + 1];
}

/** Controlla i record del catalogo: campi, valori ammessi, combinazioni duplicate. */
export function validateGrindCatalog(value: unknown): string[] {
  const grinds = (value as { grinds?: unknown })?.grinds;
  if (!Array.isArray(grinds)) return ["grinds: attesa una lista"];
  const errors: string[] = [];
  const seen = new Set<string>();
  grinds.forEach((g: Partial<Record<keyof GrindDefinition, unknown>>, i) => {
    const path = `grinds[${i}]`;
    if (typeof g.id !== "string" || !g.id) errors.push(`${path}.id: atteso un testo`);
    if (typeof g.name !== "string" || !g.name) errors.push(`${path}.name: atteso un testo`);
    if (!GRIND_FAMILIES.includes(g.family as GrindFamily)) errors.push(`${path}.family: atteso ${GRIND_FAMILIES.join(" | ")}`);
    if (!DIRECTIONS.includes(g.direction as Direction)) errors.push(`${path}.direction: atteso ${DIRECTIONS.join(" | ")}`);
    if (g.page !== 1 && g.page !== 2) errors.push(`${path}.page: atteso 1 o 2`);
    const slot = `${String(g.family)}/${String(g.direction)}/${String(g.page)}`;
    if (seen.has(slot)) errors.push(`${path}: combinazione ${slot} già usata`);
    seen.add(slot);
  });
  return errors;
}

/** Catalogo dei grind (ADR 0007): il gesto famiglia + direzione (+ pagina) sceglie il grind base. */
export class GrindCatalog {
  private readonly bySlot = new Map<string, GrindDefinition>();

  constructor(readonly grinds: readonly GrindDefinition[]) {
    for (const g of grinds) this.bySlot.set(slot(g.family, g.direction, g.page), g);
  }

  /** Grind per il gesto; se non esiste ancora, il grind neutro della famiglia. */
  find(family: GrindFamily, direction: Direction, page: 1 | 2): GrindDefinition | null {
    return this.bySlot.get(slot(family, direction, page)) ?? this.bySlot.get(slot(family, "neutral", 1)) ?? null;
  }
}

function slot(family: GrindFamily, direction: Direction, page: number): string {
  return `${family}/${direction}/${page}`;
}

/** Catalogo letto e validato da content/tricks/grinds.json. */
export function loadGrindCatalog(): GrindCatalog {
  const errors = validateGrindCatalog(json);
  if (errors.length > 0) throw new Error(`content/tricks/grinds.json non valido:\n${errors.join("\n")}`);
  return new GrindCatalog(json.grinds as GrindDefinition[]);
}
