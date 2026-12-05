import type { SkatingTuning } from "../skater/tuning";

/** Ogni quanto cambia la direzione della spinta casuale (s). */
const GUST_PERIOD = 0.6;

/**
 * Equilibrio sul grind (ADR 0007): un valore da −1 a +1, oltre il quale si cade.
 * È instabile (uno sbilanciamento cresce da solo), disturbato da spinte casuali che
 * crescono con il tempo e la velocità, e corretto dal giocatore con sinistra/destra.
 */
export class Balance {
  /** −1 … +1: negativo pende a sinistra, positivo a destra (della marcia). */
  value = 0;
  private velocity = 0;
  private time = 0;
  private gustFrom = 0;
  private gustTo: number;
  private gustTime = 0;

  /**
   * @param entryKick velocità iniziale dello sbilanciamento (1/s): all'aggancio si parte già
   *   pendendo da un lato a caso, con un'intensità tra metà e tutto il valore
   */
  constructor(
    private readonly random: () => number,
    entryKick = 0,
  ) {
    this.velocity = (this.random() < 0.5 ? -1 : 1) * entryKick * (0.5 + 0.5 * this.random());
    this.gustTo = this.nextGust();
  }

  get fallen(): boolean {
    return Math.abs(this.value) >= 1;
  }

  /**
   * @param control comando del giocatore da −1 (sinistra) a +1 (destra): si preme dal
   *   lato opposto a quello in cui si pende
   * @param speed velocità sul grind (m/s)
   */
  step(dt: number, control: number, speed: number, tuning: SkatingTuning["balance"]): void {
    this.time += dt;
    this.gustTime += dt;
    if (this.gustTime >= GUST_PERIOD) {
      this.gustTime -= GUST_PERIOD;
      this.gustFrom = this.gustTo;
      this.gustTo = this.nextGust();
    }
    const gust = this.gustFrom + (this.gustTo - this.gustFrom) * (this.gustTime / GUST_PERIOD);
    const growth = (1 + tuning.timeGrowth * this.time) * (1 + Math.abs(speed) / tuning.speedReference);

    const acceleration =
      tuning.instability * this.value + tuning.disturbance * growth * gust + tuning.control * control - tuning.damping * this.velocity;
    this.velocity += acceleration * dt;
    this.value += this.velocity * dt;
  }

  private nextGust(): number {
    return this.random() * 2 - 1;
  }
}
