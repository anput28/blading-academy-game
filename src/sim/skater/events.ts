import type { SkaterStateName } from "./states/types";

/** Come finisce un grind: salto, fine della curva, stop per velocità troppo bassa, equilibrio perso. */
export type GrindEndCause = "jump" | "end" | "stall" | "balance";

/** Perché si cade: atterraggio sbagliato, urto contro un ostacolo o equilibrio perso nel grind, da un lato della marcia. */
export type Fall = { cause: "landing" | "wall" } | { cause: "balance"; side: "left" | "right" };

/** Eventi emessi dallo skater (ADR 0006): li ascoltano HUD, suoni, punteggio, animazioni. */
export interface SkaterEvents {
  /** Cambio di stato della macchina a stati. */
  "skater:state": { from: SkaterStateName; to: SkaterStateName };
  /** Salto da terra (o con il coyote time). */
  "skater:jump": { height: number };
  /** Atterraggio riuscito: verso, pulizia (pattini allineati) e velocità dopo il contatto. */
  "skater:land": { stance: "forward" | "fakie"; clean: boolean; speed: number };
  /** Caduta, con la causa. */
  "skater:bail": Fall;
  /** Inizio di un grind: nome completo a schermo e varianti dedotte. */
  "skater:grind-start": { trick: string; base: string; surface: string; fakie: boolean; alleyOop: boolean };
  /** Fine di un grind: causa, durata (s) e distanza percorsa (m). */
  "skater:grind-end": { trick: string; cause: GrindEndCause; time: number; distance: number };
  /** Lo skater si è rialzato nell'ultimo punto sicuro. */
  "skater:respawn": Record<string, never>;
}
