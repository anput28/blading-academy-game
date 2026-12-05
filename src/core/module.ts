import type { InputFrame } from "./actions";

/**
 * Modulo di gioco (ADR 0006): una funzionalità (skater, camera, HUD, suoni…) che `Game`
 * registra e chiama nell'ordine di registrazione.
 */
export interface GameModule {
  /** Nome leggibile, per il debug. */
  readonly name: string;
  /** Logica a passo fisso (60 Hz), prima della fisica. */
  step?(dt: number, input: InputFrame): void;
  /** Aggiornamento grafico a ogni frame visualizzato (dt reale in secondi). */
  render?(dt: number): void;
}
