import { BUTTON_ACTIONS, type ButtonAction, type ButtonState, type InputFrame, type RawInput, type Vec2, emptyRawInput } from "../../core/actions";

/** Riporta un vettore a lunghezza massima 1 (es. W+D in diagonale non va più veloce). */
export function clampLength(v: Vec2): Vec2 {
  const len = Math.hypot(v.x, v.y);
  return len > 1 ? { x: v.x / len, y: v.y / len } : v;
}

/**
 * Unisce più sorgenti: i pulsanti sono in OR, per la direzione vince
 * la sorgente con l'inclinazione maggiore (così stick e tastiera non si sommano).
 */
export function mergeRawInputs(inputs: readonly RawInput[]): RawInput {
  const result = emptyRawInput();
  let best = 0;
  for (const input of inputs) {
    const magnitude = Math.hypot(input.move.x, input.move.y);
    if (magnitude > best) {
      best = magnitude;
      result.move = clampLength(input.move);
    }
    for (const action of BUTTON_ACTIONS) {
      result.buttons[action] ||= input.buttons[action];
    }
  }
  return result;
}

/** Calcola pressed/released confrontando la lettura corrente con quella del passo precedente. */
export function toInputFrame(current: RawInput, previous: RawInput): InputFrame {
  const buttons = {} as Record<ButtonAction, ButtonState>;
  for (const action of BUTTON_ACTIONS) {
    const now = current.buttons[action];
    const before = previous.buttons[action];
    buttons[action] = { down: now, pressed: now && !before, released: !now && before };
  }
  return { move: { ...current.move }, buttons };
}
