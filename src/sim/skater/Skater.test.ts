import { describe, expect, it } from "vitest";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { EventBus } from "../../core/events";
import type { SkaterEvents } from "./events";
import { Skater } from "./Skater";
import { createDefaultTuning } from "./tuning";
import { DT, frame, run, SlopeWorld, spawn, TestWorld } from "./testSupport";

describe("Skater", () => {
  it("spingendo accelera fino alla velocità massima di spinta e resta a terra", () => {
    const tuning = createDefaultTuning();
    const skater = new Skater(new TestWorld(), tuning, spawn);
    run(skater, 6, frame({ y: 1 }));
    expect(skater.state).toBe("rolling");
    expect(skater.speed).toBeGreaterThan(tuning.movement.maxPushSpeed * 0.9);
    expect(skater.speed).toBeLessThan(tuning.movement.maxPushSpeed * 1.05);
    expect(skater.feet.y).toBeCloseTo(0, 3);
  });

  it("con il comando opposto frena fino a fermarsi, poi riparte in fakie", () => {
    const tuning = createDefaultTuning();
    const skater = new Skater(new TestWorld(), tuning, spawn);
    run(skater, 2, frame({ y: 1 }));
    const speed = skater.speed;
    // Frenata: la velocità cala ma si va ancora in avanti
    run(skater, 0.2, frame({ y: -1 }));
    expect(skater.speed).toBeLessThan(speed);
    expect(skater.velocity.z).toBeGreaterThan(0);
    expect(skater.fakie).toBe(false);
    // Fermo e ripartito all'indietro, con i pattini sempre rivolti verso +z
    run(skater, speed / tuning.movement.brakeDeceleration + 1.5, frame({ y: -1 }));
    expect(skater.velocity.z).toBeLessThan(-1);
    expect(skater.heading.z).toBeCloseTo(1, 3);
    expect(skater.fakie).toBe(true);
  });

  it("dice se il giocatore spinge o frena (per le animazioni)", () => {
    const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn);
    run(skater, 1, frame({ y: 1 }));
    expect(skater.drive).toEqual({ kind: "push", amount: 1 });
    run(skater, 0.1, frame({ y: -0.5 }));
    expect(skater.drive).toEqual({ kind: "brake", amount: 0.5 });
    run(skater, 0.1, frame({}));
    expect(skater.drive.kind).toBe("none");
  });

  it("da fermo spinge in fakie e torna in avanti con il comando opposto", () => {
    const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn);
    run(skater, 1, frame({ y: -1 }));
    expect(skater.fakie).toBe(true);
    expect(skater.velocity.z).toBeLessThan(-1);
    run(skater, 3, frame({ y: 1 }));
    expect(skater.fakie).toBe(false);
    expect(skater.velocity.z).toBeGreaterThan(1);
  });

  it("in fakie curvando a destra la marcia va a destra", () => {
    const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn);
    run(skater, 1, frame({ y: -1 })); // marcia verso -z: la destra è -x
    run(skater, 0.3, frame({ x: 1 }));
    expect(skater.fakie).toBe(true);
    expect(skater.velocity.x).toBeLessThan(-0.5);
  });

  it("in fakie la spinta si ferma alla velocità massima di spinta", () => {
    const tuning = createDefaultTuning();
    const skater = new Skater(new TestWorld(), tuning, spawn);
    run(skater, 6, frame({ y: -1 }));
    expect(skater.speed).toBeGreaterThan(tuning.movement.maxPushSpeed * 0.9);
    expect(skater.speed).toBeLessThan(tuning.movement.maxPushSpeed * 1.05);
  });

  it("dopo una piccola spinta in piano l'attrito lo ferma", () => {
    const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn);
    run(skater, 0.3, frame({ y: 1 }));
    expect(skater.speed).toBeGreaterThan(0.5);
    run(skater, 10);
    expect(skater.speed).toBe(0);
    const stopped = skater.position.clone();
    run(skater, 1);
    expect(skater.position.equals(stopped)).toBe(true);
  });

  it("in aria contro un muro preso piano scivola giù fino a terra senza restare incastrato", () => {
    const skater = new Skater(new TestWorld(2), createDefaultTuning(), spawn);
    skater.state = "airborne";
    skater.position = new Vector3(0, 1, 1.5);
    skater.velocity = new Vector3(0, 0, 2);
    run(skater, 1.5);
    expect(skater.state).toBe("rolling");
    expect(skater.feet.y).toBeCloseTo(0, 2);
    expect(skater.position.z).toBeLessThan(2 - 0.12);
  });

  it("uscito dal livello si rialza nell'ultimo punto sicuro", () => {
    const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn);
    skater.state = "airborne";
    skater.position = new Vector3(0, -9, 0);
    skater.velocity = new Vector3(0, -5, 0);
    run(skater, 0.5);
    expect(skater.position.y).toBeGreaterThan(-1);
  });

  it("curvando a destra la marcia va verso +x", () => {
    const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn);
    run(skater, 1, frame({ y: 1 }));
    run(skater, 0.3, frame({ y: 1, x: 1 }));
    expect(skater.velocity.x).toBeGreaterThan(0.5);
  });

  it("il salto caricato arriva all'altezza massima e atterra in avanti", () => {
    const tuning = createDefaultTuning();
    const skater = new Skater(new TestWorld(), tuning, spawn);
    run(skater, 1, frame({ y: 1 }));
    run(skater, tuning.jump.chargeTime + 0.1, frame({ y: 1 }, { jump: "down" }));
    skater.step(DT, frame({}, { jump: "released" }));
    expect(skater.state).toBe("airborne");

    let peak = 0;
    for (let i = 0; i < 240 && skater.state === "airborne"; i++) {
      skater.step(DT, frame());
      peak = Math.max(peak, skater.feet.y);
    }
    expect(peak).toBeGreaterThan(tuning.jump.maxHeight * 0.9);
    expect(peak).toBeLessThan(tuning.jump.maxHeight * 1.1);
    expect(skater.state).toBe("rolling");
    expect(skater.fakie).toBe(false);
  });

  it("girando di 180° in aria atterra in fakie", () => {
    const tuning = createDefaultTuning();
    tuning.air.spinSpeed = 360;
    const skater = new Skater(new TestWorld(), tuning, spawn);
    run(skater, 1, frame({ y: 1 }));
    run(skater, tuning.jump.chargeTime, frame({}, { jump: "down" }));
    skater.step(DT, frame({}, { jump: "released" }));
    run(skater, 0.5, frame({ x: 1 })); // mezzo giro
    run(skater, 1, frame());
    expect(skater.state).toBe("rolling");
    expect(skater.fakie).toBe(true);
  });

  function landRotated(pushSeconds: number): { skater: Skater; speed: number; bailed: boolean } {
    const tuning = createDefaultTuning();
    tuning.air.spinSpeed = 360;
    const skater = new Skater(new TestWorld(), tuning, spawn);
    run(skater, pushSeconds, frame({ y: 1 }));
    const speed = skater.speed;
    run(skater, tuning.jump.chargeTime, frame({}, { jump: "down" }));
    skater.step(DT, frame({}, { jump: "released" }));
    run(skater, 1 / 6, frame({ x: 1 })); // 60°
    let bailed = false;
    for (let i = 0; i < 120; i++) {
      skater.step(DT, frame());
      bailed ||= skater.state === "bailing";
    }
    return { skater, speed, bailed };
  }

  it("piano, con i pattini ruotati di 60°: non cade e perde la velocità di traverso", () => {
    const { skater, speed, bailed } = landRotated(0.5);
    expect(bailed).toBe(false);
    expect(skater.fakie).toBe(false);
    expect(skater.speed).toBeLessThan(speed * 0.6);
    expect(skater.speed).toBeGreaterThan(0.2);
  });

  it("veloce, con i pattini ruotati di 60°: cade", () => {
    expect(landRotated(1.5).bailed).toBe(true);
  });

  it("atterrando troppo inclinato cade e poi si rialza", () => {
    const tuning = createDefaultTuning();
    tuning.air.levelingRate = 0;
    tuning.air.landingAssist = false;
    const skater = new Skater(new TestWorld(), tuning, spawn);
    skater.state = "airborne";
    skater.up = new Vector3(0, Math.cos(1), Math.sin(1)); // ~57°
    skater.heading = new Vector3(1, 0, 0);
    skater.position = new Vector3(0, 0.6, 0);
    skater.velocity = new Vector3(2, 0, 0);
    run(skater, 0.5);
    expect(skater.state).toBe("bailing");
    run(skater, tuning.bail.duration + 0.1);
    expect(skater.state).toBe("rolling");
  });

  it("contro un muro piano scivola, forte cade", () => {
    const slow = createDefaultTuning();
    const skater = new Skater(new TestWorld(3), slow, spawn);
    run(skater, 3, frame({ y: 0.4 }));
    expect(skater.state).toBe("rolling");
    expect(skater.position.z).toBeLessThan(3);

    const fast = createDefaultTuning();
    fast.bail.wallBailSpeed = 2;
    const crasher = new Skater(new TestWorld(6), fast, spawn);
    let bailed = false;
    for (let i = 0; i < 300; i++) {
      crasher.step(DT, frame({ y: 1 }));
      bailed ||= crasher.state === "bailing";
    }
    expect(bailed).toBe(true);
  });
  describe("aiuto all'atterraggio", () => {
    // Skater inclinato di 75° (come uscendo dalla parte alta di un quarter) che cade sul piano
    function tiltedFall(landingAssist: boolean): Skater {
      const tuning = createDefaultTuning();
      tuning.air.levelingRate = 0;
      tuning.air.landingAssist = landingAssist;
      const skater = new Skater(new TestWorld(), tuning, spawn);
      const tilt = 75 * (Math.PI / 180);
      skater.state = "airborne";
      skater.up = new Vector3(0, Math.cos(tilt), Math.sin(tilt));
      skater.heading = new Vector3(1, 0, 0);
      skater.position = new Vector3(0, 0.6, 0);
      skater.velocity = new Vector3(2, 0, 0);
      run(skater, 1);
      return skater;
    }

    it("si inclina come il piano su cui sta per arrivare e atterra", () => {
      const skater = tiltedFall(true);
      expect(skater.state).toBe("rolling");
      expect(skater.fakie).toBe(false);
      expect(skater.up.y).toBeCloseTo(1, 3);
    });

    it("disattivato, arriva inclinato e cade", () => {
      expect(tiltedFall(false).state).toBe("bailing");
    });
  });
  describe("eventi", () => {
    function recorder() {
      const bus = new EventBus<SkaterEvents>();
      const log: string[] = [];
      bus.on("skater:state", (e) => log.push(`state ${e.from}→${e.to}`));
      bus.on("skater:jump", () => log.push("jump"));
      bus.on("skater:land", (e) => log.push(`land ${e.stance} ${e.clean ? "clean" : "sloppy"}`));
      bus.on("skater:bail", (e) => log.push(`bail ${e.cause}`));
      bus.on("skater:respawn", () => log.push("respawn"));
      return { bus, log };
    }

    it("salto e atterraggio pulito", () => {
      const { bus, log } = recorder();
      const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn, bus);
      run(skater, 1, frame({ y: 1 }));
      skater.step(DT, frame({}, { jump: "down" }));
      skater.step(DT, frame({}, { jump: "released" }));
      run(skater, 1.5);
      expect(log).toEqual(["state rolling→airborne", "jump", "state airborne→rolling", "land forward clean"]);
    });

    it("caduta contro un muro e ripartenza", () => {
      const { bus, log } = recorder();
      const tuning = createDefaultTuning();
      const skater = new Skater(new TestWorld(2), tuning, spawn, bus);
      skater.velocity = new Vector3(0, 0, tuning.bail.wallBailSpeed + 2);
      run(skater, 0.5);
      run(skater, tuning.bail.duration);
      expect(log).toEqual(["state rolling→bailing", "bail wall", "state bailing→rolling", "respawn"]);
    });

    it("in volo, forte contro una parete quasi verticale, è un urto e non un atterraggio sbagliato", () => {
      const { bus, log } = recorder();
      const tuning = createDefaultTuning();
      const skater = new Skater(new TestWorld(2), tuning, spawn, bus);
      skater.state = "airborne";
      skater.position = new Vector3(0, 1.5, 1);
      skater.velocity = new Vector3(0, 0, tuning.bail.wallBailSpeed + 2);
      run(skater, 0.3);
      expect(log.filter((entry) => entry.startsWith("bail"))).toEqual(["bail wall"]);
      expect(skater.fall).toEqual({ cause: "wall" });
    });

    it.each([
      { heading: 60, fakie: false },
      { heading: 120, fakie: true },
    ])("con i pattini a $heading gradi dalla marcia l'atterraggio sbagliato ha il verso più vicino (fakie: $fakie)", ({ heading, fakie }) => {
      const { bus, log } = recorder();
      const skater = new Skater(new TestWorld(), createDefaultTuning(), spawn, bus);
      skater.state = "airborne";
      skater.fakie = !fakie; // com'era allo stacco: conta come si tocca terra
      const angle = heading * (Math.PI / 180);
      skater.heading = new Vector3(Math.sin(angle), 0, Math.cos(angle));
      skater.position = new Vector3(0, 0.3, 0);
      skater.velocity = new Vector3(0, -1, 7);
      run(skater, 0.3);
      expect(log).toContain("bail landing");
      expect(skater.fakie).toBe(fakie);
    });

    it.each([
      { surface: "una rampa", normal: new Vector3(-0.8, 0.6, 0), velocity: new Vector3(0, -7, 0) },
      { surface: "un quarter quasi verticale", normal: new Vector3(-0.9, 0.43, 0).normalize(), velocity: new Vector3(3, -7, 0) },
    ])("ricadendo di traverso su $surface, già inclinati, è un atterraggio sbagliato e si scivola in discesa", ({ normal, velocity }) => {
      const { bus, log } = recorder();
      const skater = new Skater(new SlopeWorld(normal), createDefaultTuning(), spawn, bus);
      skater.state = "airborne";
      skater.up = normal.clone();
      skater.heading = new Vector3(0, 0, 1);
      skater.position = normal.scale(0.3);
      skater.velocity = velocity;
      for (let i = 0; i < 30 && skater.state === "airborne"; i++) run(skater, DT);
      expect(log).toContain("bail landing");
      expect(Vector3.Dot(skater.velocity, normal)).toBeCloseTo(0, 5);
      expect(skater.velocity.x).toBeLessThan(-0.2);
    });
  });
});
