/** Varianti dedotte dal modo in cui lo skater arriva sull'ostacolo (docs/input-system.md). */
export interface GrindVariants {
  /** Arrivato all'indietro. */
  fakie: boolean;
  /** Ruotato dal lato opposto all'ostacolo. */
  alleyOop: boolean;
}

/** Nome a schermo: varianti + grind base, es. "Fakie Alley-oop Soul". */
export function grindName(base: string, variants: GrindVariants): string {
  return [variants.fakie ? "Fakie" : null, variants.alleyOop ? "Alley-oop" : null, base].filter(Boolean).join(" ");
}
