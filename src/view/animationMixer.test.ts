import { describe, expect, it } from "vitest";
import { AnimationMixer, chooseClips, type SkaterSnapshot } from "./animationMixer";

const tuning = { fade: 0.15, pushSlow: 0.75, pushFast: 1.3 };
const base: SkaterSnapshot = { state: "rolling", fakie: false, speed: 0, maxPushSpeed: 7, drive: { kind: "none", amount: 0 } };

describe("chooseClips", () => {
  it("senza comandi usa la posa di base", () => {
    expect(chooseClips(base, tuning).weights).toEqual({ stance: 1 });
  });

  it("spinge in avanti o all'indietro secondo il verso, più veloce con la velocità", () => {
    const slow = chooseClips({ ...base, drive: { kind: "push", amount: 1 } }, tuning);
    expect(slow.weights).toEqual({ push: 1 });
    expect(slow.speeds.push).toBeCloseTo(0.75);
    const fast = chooseClips({ ...base, speed: 7, drive: { kind: "push", amount: 1 } }, tuning);
    expect(fast.speeds.push).toBeCloseTo(1.3);
    expect(chooseClips({ ...base, fakie: true, drive: { kind: "push", amount: 1 } }, tuning).weights).toEqual({ push_fakie: 1 });
  });

  it("frena a T secondo il verso, fusa con la posa di base secondo il comando", () => {
    expect(chooseClips({ ...base, drive: { kind: "brake", amount: 0.4 } }, tuning).weights).toEqual({ brake: 0.4, stance: 0.6 });
    expect(chooseClips({ ...base, fakie: true, drive: { kind: "brake", amount: 1 } }, tuning).weights).toEqual({ brake_fakie: 1, stance: 0 });
  });

  it("fuori da terra usa per ora la posa di base", () => {
    expect(chooseClips({ ...base, state: "airborne", drive: { kind: "push", amount: 1 } }, tuning).weights).toEqual({ stance: 1 });
  });
});

describe("AnimationMixer", () => {
  it("sfuma verso i pesi voluti tenendo la somma a 1", () => {
    const mixer = new AnimationMixer();
    mixer.update(0.05, { weights: { push: 1 }, speeds: {} }, 0.15);
    expect(mixer.weights.push).toBeGreaterThan(0.2);
    expect(mixer.weights.push).toBeLessThan(0.5);
    const sum = Object.values(mixer.weights).reduce((a, b) => a + b, 0);
    expect(sum).toBeCloseTo(1);
    for (let i = 0; i < 60; i++) mixer.update(1 / 60, { weights: { push: 1 }, speeds: {} }, 0.15);
    expect(mixer.weights.push).toBeGreaterThan(0.99);
    expect(mixer.dominant).toBe("push");
  });
});
