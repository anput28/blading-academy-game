import { BUTTON_ACTIONS, type RawInput, emptyRawInput } from "../../core/actions";
import { KEYBOARD_BUTTONS, KEYBOARD_MOVE } from "./bindings";

/** Sorgente di input da tastiera: tiene traccia dei tasti premuti tramite gli eventi del browser. */
export class KeyboardSource {
  private readonly pressed = new Set<string>();
  private readonly gameCodes = new Set<string>([
    ...Object.values(KEYBOARD_BUTTONS).flat(),
    ...Object.values(KEYBOARD_MOVE).flat(),
  ]);

  constructor(target: Window = window) {
    target.addEventListener("keydown", (e) => {
      if (this.gameCodes.has(e.code)) e.preventDefault(); // evita lo scroll della pagina con spazio/frecce
      this.pressed.add(e.code);
    });
    target.addEventListener("keyup", (e) => this.pressed.delete(e.code));
    // Se la finestra perde il focus i keyup non arrivano: si azzera tutto.
    target.addEventListener("blur", () => this.pressed.clear());
  }

  private any(codes: readonly string[]): boolean {
    return codes.some((c) => this.pressed.has(c));
  }

  sample(): RawInput {
    const input = emptyRawInput();
    input.move.x = Number(this.any(KEYBOARD_MOVE.right)) - Number(this.any(KEYBOARD_MOVE.left));
    input.move.y = Number(this.any(KEYBOARD_MOVE.up)) - Number(this.any(KEYBOARD_MOVE.down));
    for (const action of BUTTON_ACTIONS) {
      input.buttons[action] = this.any(KEYBOARD_BUTTONS[action]);
    }
    return input;
  }
}
