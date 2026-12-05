import { BUTTON_ACTIONS, type RawInput, type Vec2, emptyRawInput } from "../../core/actions";
import { GAMEPAD_BUTTONS, GAMEPAD_DEADZONE, GAMEPAD_DPAD, GAMEPAD_STICK_AXES } from "./bindings";

/** Zona morta radiale: sotto la soglia lo stick vale zero, sopra viene riscalato da 0 a 1. */
export function applyRadialDeadzone(v: Vec2, deadzone: number): Vec2 {
  const len = Math.hypot(v.x, v.y);
  if (len <= deadzone) return { x: 0, y: 0 };
  const scaled = Math.min(1, (len - deadzone) / (1 - deadzone));
  return { x: (v.x / len) * scaled, y: (v.y / len) * scaled };
}

/** Sorgente di input da gamepad tramite la Gamepad API (letta a ogni passo, non a eventi). */
export class GamepadSource {
  /** Nome del gamepad attivo, utile per l'HUD di debug. */
  activeId: string | null = null;

  sample(): RawInput {
    const input = emptyRawInput();
    const pad = navigator.getGamepads?.().find((p) => p?.connected && p.mapping === "standard") ?? null;
    this.activeId = pad?.id ?? null;
    if (!pad) return input;

    const pressed = (i: number) => pad.buttons[i]?.pressed ?? false;
    // Sull'asse Y del gamepad "su" è negativo: lo invertiamo (avanti = +y).
    const stick = applyRadialDeadzone(
      { x: pad.axes[GAMEPAD_STICK_AXES.x] ?? 0, y: -(pad.axes[GAMEPAD_STICK_AXES.y] ?? 0) },
      GAMEPAD_DEADZONE,
    );
    const dpad = {
      x: Number(pressed(GAMEPAD_DPAD.right)) - Number(pressed(GAMEPAD_DPAD.left)),
      y: Number(pressed(GAMEPAD_DPAD.up)) - Number(pressed(GAMEPAD_DPAD.down)),
    };
    input.move = Math.hypot(dpad.x, dpad.y) > Math.hypot(stick.x, stick.y) ? dpad : stick;

    for (const action of BUTTON_ACTIONS) {
      input.buttons[action] = GAMEPAD_BUTTONS[action].some(pressed);
    }
    return input;
  }
}
