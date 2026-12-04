import type { Engine } from "@babylonjs/core/Engines/engine";
import { BUTTON_ACTIONS } from "../input/actions";
import type { InputManager } from "../input/InputManager";

const HELP = [
  "F3: debug livello   F4: parametri   R: ricomincia",
  ...(import.meta.env.DEV ? ["F2: Inspector"] : []),
];

/** HUD testuale di sviluppo: FPS, stato dell'input e righe extra, aggiornato 10 volte al secondo. */
export class DebugHud {
  private elapsed = 0;

  constructor(
    private readonly element: HTMLElement,
    private readonly engine: Engine,
    private readonly input: InputManager,
    private readonly extraLines: () => string[] = () => [],
  ) {}

  update(dt: number): void {
    this.elapsed += dt;
    if (this.elapsed < 0.1) return;
    this.elapsed = 0;

    const frame = this.input.current;
    const held = BUTTON_ACTIONS.filter((a) => frame.buttons[a].down);
    this.element.textContent = [
      `FPS ${this.engine.getFps().toFixed(0)}`,
      ...this.extraLines(),
      `Gamepad: ${this.input.gamepad.activeId ?? "nessuno"}`,
      `Direzione: x ${frame.move.x.toFixed(2)}  y ${frame.move.y.toFixed(2)}`,
      `Pulsanti: ${held.length ? held.join(", ") : "-"}`,
      ...HELP,
    ].join("\n");
  }
}
