import type { Engine } from "@babylonjs/core/Engines/engine";
import { BUTTON_ACTIONS } from "../input/actions";
import type { InputManager } from "../input/InputManager";

/** HUD testuale di sviluppo: FPS e stato dell'input, aggiornato 10 volte al secondo. */
export class DebugHud {
  private elapsed = 0;

  constructor(
    private readonly element: HTMLElement,
    private readonly engine: Engine,
    private readonly input: InputManager,
  ) {}

  update(dt: number): void {
    this.elapsed += dt;
    if (this.elapsed < 0.1) return;
    this.elapsed = 0;

    const frame = this.input.current;
    const held = BUTTON_ACTIONS.filter((a) => frame.buttons[a].down);
    this.element.textContent = [
      `FPS ${this.engine.getFps().toFixed(0)}`,
      `Gamepad: ${this.input.gamepad.activeId ?? "nessuno"}`,
      `Direzione: x ${frame.move.x.toFixed(2)}  y ${frame.move.y.toFixed(2)}`,
      `Pulsanti: ${held.length ? held.join(", ") : "-"}`,
      import.meta.env.DEV ? "F2: Inspector   F3: debug livello" : "F3: debug livello",
    ].join("\n");
  }
}
