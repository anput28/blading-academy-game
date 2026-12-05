import type { InputFrame } from "../../../core/actions";
import type { Skater } from "../Skater";

export type SkaterStateName = "rolling" | "airborne" | "bailing" | "grinding";

/**
 * Uno stato della macchina a stati dello skater (ADR 0006): un file per stato.
 * Gli stati modificano il corpo dello skater e chiedono le transizioni allo skater
 * (`skater.setState`, `skater.jump`, `skater.bail`…), che emette gli eventi.
 */
export interface SkaterStateBehavior {
  readonly name: SkaterStateName;
  /** All'ingresso nello stato. */
  enter?(skater: Skater): void;
  /** Un passo di simulazione. */
  step(skater: Skater, dt: number, input: InputFrame): void;
}
