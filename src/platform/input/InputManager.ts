import { type InputFrame, type RawInput, emptyRawInput } from "../../core/actions";
import { GamepadSource } from "./gamepad";
import { KeyboardSource } from "./keyboard";
import { mergeRawInputs, toInputFrame } from "./merge";

/**
 * Punto unico di accesso all'input. Va chiamato `poll()` una volta per passo
 * di simulazione: così pressed/released valgono esattamente per un passo.
 */
export class InputManager {
  readonly keyboard = new KeyboardSource();
  readonly gamepad = new GamepadSource();
  private previous: RawInput = emptyRawInput();
  private frame: InputFrame = toInputFrame(emptyRawInput(), emptyRawInput());

  poll(): InputFrame {
    const current = mergeRawInputs([this.keyboard.sample(), this.gamepad.sample()]);
    this.frame = toInputFrame(current, this.previous);
    this.previous = current;
    return this.frame;
  }

  /** Ultimo frame calcolato (per HUD e debug, senza avanzare lo stato). */
  get current(): InputFrame {
    return this.frame;
  }
}
