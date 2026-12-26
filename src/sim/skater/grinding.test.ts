import { describe, expect, it } from "vitest";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { EventBus } from "../../core/events";
import { RailNetwork } from "../grind/rails";
import type { SkaterEvents } from "./events";
import { Skater } from "./Skater";
import { createDefaultTuning, type SkatingTuning } from "./tuning";
import { DT, frame, run, spawn, TestWorld } from "./testSupport";

const RAIL_Y = 0.5;
const metalRail = { name: "rail", surface: "metal", kind: "rail", points: [new Vector3(0, RAIL_Y, -3), new Vector3(0, RAIL_Y, 3)], closed: false };

/** Equilibrio senza disturbi: per provare scorrimento e uscite senza dipendere dal caso. */
function steadyTuning(): SkatingTuning {
  const tuning = createDefaultTuning();
  tuning.balance.disturbance = 0;
  tuning.balance.instability = 0;
  return tuning;
}

function setup(options: { tuning?: SkatingTuning; rail?: typeof metalRail } = {}) {
  const tuning = options.tuning ?? steadyTuning();
  const events = new EventBus<SkaterEvents>();
  const log: { type: string; payload: unknown }[] = [];
  events.on("skater:grind-start", (e) => log.push({ type: "start", payload: e }));
  events.on("skater:grind-end", (e) => log.push({ type: "end", payload: e }));
  events.on("skater:land", (e) => log.push({ type: "land", payload: e }));
  const skater = new Skater(new TestWorld(), tuning, spawn, events, { rails: new RailNetwork([options.rail ?? metalRail]) });
  return { skater, tuning, log };
}

/** Lo skater in aria poco sopra il rail, in arrivo lungo +z. */
function approach(skater: Skater, velocity: Vector3, heading = new Vector3(0, 0, 1)): void {
  skater.state = "airborne";
  skater.heading = heading.normalize();
  skater.velocity = velocity;
  skater.position = new Vector3(0, RAIL_Y + 0.2 + skater.tuning.collision.wheelRadius, -2.5);
}

const start = (log: { type: string; payload: unknown }[]) => log.find((e) => e.type === "start")?.payload as SkaterEvents["skater:grind-start"];
const end = (log: { type: string; payload: unknown }[]) => log.find((e) => e.type === "end")?.payload as SkaterEvents["skater:grind-end"];

describe("grind Soul (ADR 0007)", () => {
  it("con il tasto in aria vicino al rail si aggancia: piedi sul rail, pattini lungo il rail", () => {
    const { skater, log } = setup();
    approach(skater, new Vector3(0, -1, 5));
    skater.step(DT, frame({}, { soul: "pressed" }));
    expect(skater.state).toBe("grinding");
    expect(skater.feet.y).toBeCloseTo(RAIL_Y, 3);
    expect(skater.feet.x).toBeCloseTo(0, 3);
    expect(Math.abs(skater.heading.z)).toBeCloseTo(1, 3);
    expect(start(log)).toMatchObject({ trick: "Soul", base: "Soul", surface: "metal", fakie: false, alleyOop: false });
  });

  it("senza il tasto ci passa sopra senza agganciarsi", () => {
    const { skater } = setup();
    approach(skater, new Vector3(0, -1, 5));
    run(skater, 0.3);
    expect(skater.state).not.toBe("grinding");
  });

  it("scorre fino alla fine del rail, ne esce in aria e atterra", () => {
    const { skater, log } = setup();
    approach(skater, new Vector3(0, 0, 5));
    skater.step(DT, frame({}, { soul: "pressed" }));
    run(skater, 1.5);
    expect(skater.state).not.toBe("grinding");
    expect(end(log)).toMatchObject({ trick: "Soul", cause: "end" });
    expect(end(log).distance).toBeGreaterThan(4);
    run(skater, 1);
    expect(skater.state).toBe("rolling");
    expect(skater.position.z).toBeGreaterThan(3);
  });

  it("saltando esce dal grind e atterra pulito", () => {
    const { skater, log } = setup();
    approach(skater, new Vector3(0, 0, 5));
    skater.step(DT, frame({}, { soul: "pressed" }));
    run(skater, 0.2);
    skater.step(DT, frame({}, { jump: "released" }));
    expect(skater.state).toBe("airborne");
    expect(skater.velocity.y).toBeGreaterThan(0);
    expect(end(log).cause).toBe("jump");
    run(skater, 1.5);
    expect(skater.state).toBe("rolling");
    expect(log.find((e) => e.type === "land")?.payload).toMatchObject({ clean: true });
  });

  it("il cemento frena più del metallo", () => {
    const loss = (surface: string) => {
      const { skater } = setup({ rail: { ...metalRail, surface } });
      approach(skater, new Vector3(0, 0, 5));
      skater.step(DT, frame({}, { soul: "pressed" }));
      run(skater, 0.5);
      return 5 - (skater.grind?.speed ?? 0);
    };
    expect(loss("concrete")).toBeGreaterThan(loss("metal") * 1.5);
  });

  it("troppo lento si ferma e scende dal rail", () => {
    const { skater, log } = setup();
    approach(skater, new Vector3(0, 0, 1.2));
    skater.step(DT, frame({}, { soul: "pressed" }));
    expect(skater.state).toBe("grinding");
    run(skater, 3);
    expect(end(log).cause).toBe("stall");
    expect(skater.state).toBe("rolling");
    expect(Math.abs(skater.position.x)).toBeGreaterThan(0.1); // sceso di lato, non sul rail
  });

  it("senza correggere l'equilibrio cade; correggendo arriva in fondo", () => {
    const fall = setup({ tuning: createDefaultTuning(), rail: { ...metalRail, points: [new Vector3(0, RAIL_Y, -3), new Vector3(0, RAIL_Y, 60)] } });
    approach(fall.skater, new Vector3(0, 0, 6));
    fall.skater.step(DT, frame({}, { soul: "pressed" }));
    run(fall.skater, 8);
    expect(end(fall.log).cause).toBe("balance");

    const held = setup({ tuning: createDefaultTuning() });
    approach(held.skater, new Vector3(0, 0, 6));
    held.skater.step(DT, frame({}, { soul: "pressed" }));
    for (let i = 0; i < 60 && held.skater.grind; i++) {
      held.skater.step(DT, frame({ x: -Math.sign(held.skater.grind.balance.value) }));
    }
    expect(end(held.log).cause).toBe("end");
  });

  it.each([
    { side: "right", push: 1, fakie: false },
    { side: "left", push: -1, fakie: false },
    { side: "right", push: 1, fakie: true },
    { side: "left", push: -1, fakie: true },
  ] as const)("perdendo l'equilibrio cade dal lato in cui pende, rispetto alla marcia ($side, fakie: $fakie)", ({ side, push, fakie }) => {
    const { skater } = setup({ tuning: createDefaultTuning() });
    approach(skater, new Vector3(0, 0, 5), new Vector3(0, 0, fakie ? -1 : 1));
    skater.step(DT, frame({}, { soul: "pressed" }));
    for (let i = 0; i < 120 && skater.grind; i++) skater.step(DT, frame({ x: push }));
    expect(skater.state).toBe("bailing");
    expect(skater.fall).toEqual({ cause: "balance", side });
    expect(skater.fakie).toBe(fakie);
    run(skater, 0.3);
    expect(Math.sign(skater.position.x)).toBe(push); // marcia verso +z: la destra è +x
  });

  it("arrivando all'indietro è Fakie", () => {
    const { skater, log } = setup();
    approach(skater, new Vector3(0, 0, 5), new Vector3(0, 0, -1));
    skater.step(DT, frame({}, { soul: "pressed" }));
    expect(start(log).trick).toBe("Fakie Soul");
    expect(skater.fakie).toBe(true);
  });

  it("ruotando dal lato opposto all'ostacolo è Alley-oop", () => {
    // In arrivo da sinistra (verso +x): girando a destra verso il rail è Soul,
    // girando a sinistra (dal lato opposto) è Alley-oop Soul.
    const frontside = setup();
    approach(frontside.skater, new Vector3(1.5, 0, 5), new Vector3(0.5, 0, 0.87));
    frontside.skater.step(DT, frame({}, { soul: "pressed" }));
    expect(start(frontside.log).trick).toBe("Soul");

    const alleyOop = setup();
    approach(alleyOop.skater, new Vector3(1.5, 0, 5), new Vector3(-0.5, 0, 0.87));
    alleyOop.skater.step(DT, frame({}, { soul: "pressed" }));
    expect(start(alleyOop.log).trick).toBe("Alley-oop Soul");
  });

  it("il tasto premuto appena prima di toccare terra vale ancora per il buffer", () => {
    const curb = { ...metalRail, points: [new Vector3(0, 0.05, -3), new Vector3(0, 0.05, 3)] };
    const late = setup({ rail: curb });
    late.skater.state = "airborne";
    late.skater.position = new Vector3(0.6, 0.15 + late.skater.tuning.collision.wheelRadius, -2);
    late.skater.velocity = new Vector3(-1.5, -1, 4);
    late.skater.step(DT, frame({}, { soul: "pressed" })); // troppo lontano: resta la richiesta
    expect(late.skater.state).toBe("airborne");
    run(late.skater, 0.3);
    expect(late.skater.state).toBe("grinding");

    const tooLate = setup({ rail: curb });
    tooLate.skater.grindRequest = { family: "soul", direction: "neutral", page: 1 };
    tooLate.skater.sinceLanding = 1;
    tooLate.skater.position = new Vector3(0.1, tooLate.skater.tuning.collision.wheelRadius, -2);
    tooLate.skater.velocity = new Vector3(0, 0, 4);
    tooLate.skater.step(DT, frame());
    expect(tooLate.skater.state).toBe("rolling");
    expect(tooLate.skater.grindRequest).toBeNull();
  });
});
