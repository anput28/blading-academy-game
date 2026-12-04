/**
 * Azioni astratte del gioco (vedi docs/input-system.md).
 * Il gioco ragiona solo in termini di azioni, mai di tasti o pulsanti fisici:
 * tastiera, gamepad e (in futuro) touch sono solo sorgenti diverse delle stesse azioni.
 */
export const BUTTON_ACTIONS = ["jump", "soul", "groove", "grab", "page2", "style"] as const;
export type ButtonAction = (typeof BUTTON_ACTIONS)[number];

/** Direzione: x = destra (+) / sinistra (-), y = avanti (+) / indietro (-). Lunghezza ≤ 1. */
export interface Vec2 {
  x: number;
  y: number;
}

/** Lettura grezza di una singola sorgente in un istante. */
export interface RawInput {
  move: Vec2;
  buttons: Record<ButtonAction, boolean>;
}

/** Stato di un pulsante in un passo di simulazione. */
export interface ButtonState {
  /** Tenuto premuto. */
  down: boolean;
  /** Premuto in questo passo (fronte di salita). */
  pressed: boolean;
  /** Rilasciato in questo passo (fronte di discesa). */
  released: boolean;
}

/** Ciò che la logica di gioco legge a ogni passo. */
export interface InputFrame {
  move: Vec2;
  buttons: Record<ButtonAction, ButtonState>;
}

export function emptyRawInput(): RawInput {
  return {
    move: { x: 0, y: 0 },
    buttons: Object.fromEntries(BUTTON_ACTIONS.map((a) => [a, false])) as Record<ButtonAction, boolean>,
  };
}
