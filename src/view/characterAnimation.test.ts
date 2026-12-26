import { describe, expect, it } from "vitest";
import { chooseClips, ClipMixer, type SkaterSnapshot } from "./characterAnimation";

const base: SkaterSnapshot = {
  state: "rolling",
  fakie: false,
  speed: 0,
  maxPushSpeed: 8,
  drive: { kind: "none", amount: 0 },
  jumpCharge: 0,
  sinceJump: Number.POSITIVE_INFINITY,
  sinceLanding: Number.POSITIVE_INFINITY,
  obstacle: "right",
  fall: null,
};

describe("animazioni del personaggio", () => {
  it("fermo sta in idle, in movimento scorre", () => {
    expect(chooseClips(base).weights).toEqual({ idle: 1 });
    expect(chooseClips({ ...base, speed: 2 }).weights).toEqual({ glide_slow: 0.75, glide_fast: 0.25 });
    expect(chooseClips({ ...base, speed: 8 }).weights).toEqual({ glide_fast: 1 });
    expect(chooseClips({ ...base, speed: 3, fakie: true }).weights).toEqual({ glide_fakie: 1 });
  });

  it("la spinta accelera con la velocità", () => {
    const slow = chooseClips({ ...base, speed: 0, drive: { kind: "push", amount: 1 } });
    const fast = chooseClips({ ...base, speed: 8, drive: { kind: "push", amount: 1 } });
    expect(slow.weights).toEqual({ push: 1 });
    expect(fast.speeds.push!).toBeGreaterThan(slow.speeds.push!);
    const fakie = [0, 4, 8].map((speed) => chooseClips({ ...base, speed, fakie: true, drive: { kind: "push", amount: 1 } }).speeds.push_fakie!);
    expect(fakie[1]).toBeGreaterThan(fakie[0]);
    expect(fakie[2]).toBeGreaterThan(fakie[1]);
  });

  it("la frenata si fonde secondo il comando, la carica accovaccia", () => {
    const brake = chooseClips({ ...base, speed: 4, drive: { kind: "brake", amount: 0.25 } });
    expect(brake.weights).toEqual({ brake: 0.25, glide_slow: 0.375, glide_fast: 0.375 });
    const crouch = chooseClips({ ...base, speed: 4, jumpCharge: 0.5 });
    expect(crouch.weights).toEqual({ glide_slow: 0.25, glide_fast: 0.25, jump_charge: 0.5 });
    const crouchFakie = chooseClips({ ...base, speed: 4, fakie: true, jumpCharge: 1 });
    expect(crouchFakie.weights).toEqual({ glide_fakie: 0, jump_charge_fakie: 1 });
  });

  it("gli altri stati hanno la loro animazione; l'atterraggio ammortizza", () => {
    expect(chooseClips({ ...base, state: "airborne" }).weights).toEqual({ air: 1 });
    expect(chooseClips({ ...base, state: "airborne", fakie: true }).weights).toEqual({ air_fakie: 1 });
    expect(chooseClips({ ...base, state: "grinding" }).weights).toEqual({ soul: 1 });
    expect(chooseClips({ ...base, state: "grinding", obstacle: "left" }).weights).toEqual({ soul_mirror: 1 });
    expect(chooseClips({ ...base, state: "grinding", fakie: true }).weights).toEqual({ soul_fakie: 1 });
    expect(chooseClips({ ...base, state: "grinding", fakie: true, obstacle: "left" }).weights).toEqual({ soul_mirror_fakie: 1 });
    expect(chooseClips({ ...base, speed: 4, sinceLanding: 0.1 }).weights).toEqual({ land_impact: 1 });
    expect(chooseClips({ ...base, speed: 4, sinceLanding: 0.3 }).weights).toEqual({ land_recover: 1 });
  });

  it.each([
    { fakie: false, takeoff: "jump_takeoff", air: "air" },
    { fakie: true, takeoff: "jump_takeoff_fakie", air: "air_fakie" },
  ])("subito dopo un salto stacca, poi vola (fakie: $fakie)", ({ fakie, takeoff, air }) => {
    const airborne = { ...base, state: "airborne", fakie } as const;
    expect(chooseClips({ ...airborne, sinceJump: 0 }).weights).toEqual({ [takeoff]: 1 });
    expect(chooseClips({ ...airborne, sinceJump: 0.1 }).weights).toEqual({ [takeoff]: 1 });
    expect(chooseClips({ ...airborne, sinceJump: 0.5 }).weights).toEqual({ [air]: 1 });
  });

  it("chi lascia un bordo senza saltare va subito in volo", () => {
    expect(chooseClips({ ...base, state: "airborne", sinceJump: Number.POSITIVE_INFINITY }).weights).toEqual({ air: 1 });
    expect(chooseClips({ ...base, state: "airborne", fakie: true, sinceJump: Number.POSITIVE_INFINITY }).weights).toEqual({ air_fakie: 1 });
  });

  it("in fakie l'atterraggio ha le sue animazioni", () => {
    const landed = { ...base, speed: 4, fakie: true };
    expect(chooseClips({ ...landed, sinceLanding: 0.1 }).weights).toEqual({ land_impact_fakie: 1 });
    expect(chooseClips({ ...landed, sinceLanding: 0.3 }).weights).toEqual({ land_recover_fakie: 1 });
  });

  it("il corpo diventa inerte solo dopo un urto contro un ostacolo", () => {
    for (const fakie of [false, true]) {
      const falling = { ...base, state: "bailing", fakie } as const;
      expect(chooseClips({ ...falling, fall: { cause: "wall" } })).toMatchObject({ inert: true, weights: {} });
      for (const fall of [{ cause: "landing" }, { cause: "balance", side: "left" }, { cause: "balance", side: "right" }] as const) {
        const { inert, weights } = chooseClips({ ...falling, fall });
        expect(inert).toBe(false);
        expect(Object.values(weights)).toEqual([1]);
      }
      for (const state of ["rolling", "airborne", "grinding"] as const) {
        expect(chooseClips({ ...base, state, fakie, fall: { cause: "wall" } }).inert).toBe(false); // l'urto di prima è passato
      }
    }
  });

  it("dopo un atterraggio sbagliato scivola sulle ginocchia, o in fakie cade sul sedere", () => {
    const missed = { ...base, state: "bailing", fall: { cause: "landing" } } as const;
    expect(chooseClips(missed).weights).toEqual({ bail_knees: 1 });
    expect(chooseClips({ ...missed, fakie: true }).weights).toEqual({ bail_back: 1 });
  });

  // il lato è rispetto alla marcia: in fakie la destra della marcia è la sinistra del corpo
  it.each([
    { side: "left", fakie: false, clip: "bail_grind" },
    { side: "right", fakie: false, clip: "bail_grind_mirror" },
    { side: "right", fakie: true, clip: "bail_grind" },
    { side: "left", fakie: true, clip: "bail_grind_mirror" },
  ] as const)("perso l'equilibrio a $side (fakie: $fakie) scivola giù dal rail da quel lato", ({ side, fakie, clip }) => {
    expect(chooseClips({ ...base, state: "bailing", fakie, fall: { cause: "balance", side } }).weights).toEqual({ [clip]: 1 });
  });

  it("caricando un altro salto appena atterrato, i pesi hanno sempre somma 1", () => {
    for (const fakie of [false, true]) {
      for (const sinceLanding of [0, 0.1, 0.3, 1]) {
        for (const jumpCharge of [0, 0.3, 1]) {
          const { weights } = chooseClips({ ...base, speed: 4, fakie, sinceLanding, jumpCharge });
          expect(Object.values(weights).reduce((a, b) => a + b, 0)).toBeCloseTo(1);
        }
      }
    }
  });

  it("il mixer sfuma e tiene la somma a 1", () => {
    const mixer = new ClipMixer("idle");
    mixer.update(0.05, { weights: { push: 1 } }, 0.2);
    const sum = Object.values(mixer.weights).reduce((a, b) => a + b, 0);
    expect(sum).toBeCloseTo(1);
    expect(mixer.weights.push).toBeGreaterThan(0);
    expect(mixer.dominant).toBe("idle");
    for (let i = 0; i < 40; i++) mixer.update(0.05, { weights: { push: 1 } }, 0.2);
    expect(mixer.dominant).toBe("push");
  });

  it("un'animazione che riparte mentre si vede ancora lascia sfumare la posa in cui era", () => {
    const mixer = new ClipMixer("jump_takeoff");
    mixer.restart("jump_takeoff", 0.2);
    expect(mixer.weights.jump_takeoff).toBe(0);
    expect(mixer.leaving).toMatchObject([{ clip: "jump_takeoff", time: 0.2, weight: 1 }]);
    const sum = () => [...Object.values(mixer.weights), ...mixer.leaving.map((l) => l.weight)].reduce((a, b) => a + b, 0);
    mixer.update(1 / 60, { weights: { jump_takeoff: 1 } }, 0.2);
    expect(mixer.leaving[0].weight).toBeGreaterThan(0.95);
    expect(sum()).toBeCloseTo(1);
    for (let i = 0; i < 60; i++) mixer.update(1 / 60, { weights: { jump_takeoff: 1 } }, 0.2);
    expect(mixer.leaving).toEqual([]);
    expect(sum()).toBeCloseTo(1);
  });

  it("stacco e atterraggio sfumano più in fretta degli altri passaggi", () => {
    const usual = chooseClips(base).fade;
    expect(chooseClips({ ...base, state: "airborne", sinceJump: 0.1 }).fade).toBeLessThan(usual);
    expect(chooseClips({ ...base, sinceLanding: 0.1 }).fade).toBeLessThan(usual);
    expect(chooseClips({ ...base, state: "airborne" }).fade).toBe(usual);
  });

  it("un passaggio parte piano invece che di colpo, e dura uguale a 30 e a 120 fps", () => {
    const after = (seconds: number, fps: number) => {
      const mixer = new ClipMixer("idle");
      for (let i = 0; i < Math.round(seconds * fps); i++) mixer.update(1 / fps, { weights: { push: 1 } }, 0.2);
      return mixer.weights.push;
    };
    expect(after(1 / 60, 60)).toBeLessThan(after(2 / 60, 60) - after(1 / 60, 60));
    expect(after(0.2, 30)).toBeCloseTo(after(0.2, 120), 1);
    expect(after(1, 60)).toBeGreaterThan(0.99);
  });
});
