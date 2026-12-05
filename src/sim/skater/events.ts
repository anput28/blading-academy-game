import type { SkaterStateName } from "./states/types";

/** Eventi emessi dallo skater (ADR 0006): li ascoltano HUD, suoni, punteggio, animazioni. */
export interface SkaterEvents {
  /** Cambio di stato della macchina a stati. */
  "skater:state": { from: SkaterStateName; to: SkaterStateName };
  /** Salto da terra (o con il coyote time). */
  "skater:jump": { height: number };
  /** Atterraggio riuscito: verso, pulizia (pattini allineati) e velocità dopo il contatto. */
  "skater:land": { stance: "forward" | "fakie"; clean: boolean; speed: number };
  /** Caduta, con la causa. */
  "skater:bail": { cause: "landing" | "wall" };
  /** Lo skater si è rialzato nell'ultimo punto sicuro. */
  "skater:respawn": Record<string, never>;
}
