/**
 * Convenzioni degli asset (ADR 0004). Usate sia dal gioco sia dallo script
 * di controllo degli asset (scripts/assets): sono l'unica fonte di verità.
 */

export const SURFACES = ["concrete", "metal", "wood"] as const;
export type Surface = (typeof SURFACES)[number];

export const GRIND_KINDS = ["rail", "ledge", "coping"] as const;
export type GrindKind = (typeof GRIND_KINDS)[number];

export const PREFIXES = {
  collision: "COL_",
  grind: "GRIND_",
  spawn: "SPAWN_",
} as const;

export type NodeRole = keyof typeof PREFIXES | "visual";

/** Ruolo di un nodo in base al prefisso del nome. */
export function roleOf(name: string): NodeRole {
  for (const [role, prefix] of Object.entries(PREFIXES) as [keyof typeof PREFIXES, string][]) {
    if (name.startsWith(prefix)) return role;
  }
  return "visual";
}

/**
 * Restituisce il prefisso se il nome "sembra" una convenzione ma non è tra quelle note
 * (es. `GRND_rail` per errore di battitura), altrimenti null.
 */
export function unknownPrefix(name: string): string | null {
  const match = /^([A-Z][A-Z0-9]*_)/.exec(name);
  if (!match) return null;
  return (Object.values(PREFIXES) as string[]).includes(match[1]) ? null : match[1];
}

export function isSurface(value: unknown): value is Surface {
  return typeof value === "string" && (SURFACES as readonly string[]).includes(value);
}

export function isGrindKind(value: unknown): value is GrindKind {
  return typeof value === "string" && (GRIND_KINDS as readonly string[]).includes(value);
}
