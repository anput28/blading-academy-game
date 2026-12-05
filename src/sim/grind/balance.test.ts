import { describe, expect, it } from "vitest";
import { createDefaultTuning } from "../skater/tuning";
import { Balance } from "./balance";
import { seededRandom } from "./random";

const DT = 1 / 60;
const tuning = createDefaultTuning().balance;

/** Secondi prima di cadere (o `limit` se non cade), con un comando calcolato a ogni passo. */
function timeToFall(control: (b: Balance) => number, seed = 7, limit = 20): number {
  const balance = new Balance(seededRandom(seed), tuning.entryKick);
  for (let t = 0; t < limit; t += DT) {
    balance.step(DT, control(balance), 6, tuning);
    if (balance.fallen) return t;
  }
  return limit;
}

describe("equilibrio sul grind", () => {
  it("senza correzioni si cade in fretta", () => {
    expect(timeToFall(() => 0)).toBeLessThan(2.5);
  });

  it("correggendo dal lato opposto a quello in cui si pende si resta su a lungo", () => {
    const corrected = timeToFall((b) => -Math.sign(b.value));
    expect(corrected).toBeGreaterThan(8);
  });

  it("premendo dal lato sbagliato si cade prima che senza fare nulla", () => {
    expect(timeToFall((b) => Math.sign(b.value))).toBeLessThan(timeToFall(() => 0));
  });

  it("con lo sbilanciamento all'aggancio si pende subito da un lato", () => {
    const balance = new Balance(seededRandom(5), tuning.entryKick);
    for (let i = 0; i < 12; i++) balance.step(DT, 0, 6, tuning);
    expect(Math.abs(balance.value)).toBeGreaterThan(0.1);
  });

  it("con lo stesso seme si ripete identico", () => {
    expect(timeToFall(() => 0, 3)).toBe(timeToFall(() => 0, 3));
  });
});
