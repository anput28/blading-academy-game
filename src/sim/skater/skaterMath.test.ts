import { describe, expect, it } from "vitest";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { applyGrip, checkLanding, chargedJumpHeight, jumpSpeedForHeight, rotateAround, tiltToward, turnRate } from "./skaterMath";
import { createDefaultTuning } from "./tuning";

const DEFAULT_TUNING = createDefaultTuning();

const UP = new Vector3(0, 1, 0);
const FORWARD = new Vector3(0, 0, 1);
const landing = { maxTilt: 40, maxYawError: 35, maxSideSpeed: 3.5 };

describe("salto", () => {
  it("la velocità iniziale porta all'altezza richiesta", () => {
    const v = jumpSpeedForHeight(0.9, 9.81);
    expect((v * v) / (2 * 9.81)).toBeCloseTo(0.9);
  });

  it("l'altezza cresce con la carica fino al massimo", () => {
    const jump = { ...DEFAULT_TUNING.jump, minHeight: 0.3, maxHeight: 0.9, chargeTime: 0.5 };
    expect(chargedJumpHeight(0, jump)).toBeCloseTo(0.3);
    expect(chargedJumpHeight(0.25, jump)).toBeCloseTo(0.6);
    expect(chargedJumpHeight(2, jump)).toBeCloseTo(0.9);
  });
});

describe("curve", () => {
  it("si curva meno in velocità", () => {
    const m = DEFAULT_TUNING.movement;
    expect(turnRate(0, m)).toBeGreaterThan(turnRate(m.turnSpeedReference, m));
  });

  it("un angolo positivo gira a destra (+x guardando verso +z)", () => {
    const h = rotateAround(FORWARD, UP, Math.PI / 2);
    expect(h.x).toBeCloseTo(1);
    expect(h.z).toBeCloseTo(0);
  });
});

describe("tenuta delle ruote", () => {
  it("riallinea la velocità ai pattini conservando il modulo", () => {
    const v = applyGrip(new Vector3(3, 0, 4), FORWARD, 1000, 1 / 60);
    expect(v.length()).toBeCloseTo(5);
    expect(v.z).toBeCloseTo(5);
  });

  it("andando all'indietro si allinea al verso opposto (fakie)", () => {
    const v = applyGrip(new Vector3(0.5, 0, -4), FORWARD, 1000, 1 / 60);
    expect(v.z).toBeLessThan(0);
  });
});

describe("atterraggio", () => {
  it("dritto e allineato: in avanti e pulito", () => {
    const check = checkLanding(UP, UP, FORWARD, new Vector3(0, -3, 5), landing);
    expect(check.outcome).toBe("forward");
    expect(check.clean).toBe(true);
  });

  it("girato di 180°: fakie", () => {
    expect(checkLanding(UP, UP, FORWARD.negate(), new Vector3(0, -3, 5), landing).outcome).toBe("fakie");
  });

  it("pattini ruotati oltre la tolleranza, piano: non cade, ma l'atterraggio non è pulito", () => {
    const rotated = new Vector3(Math.sin(1), 0, Math.cos(1)); // ~57°: traverso 1,7 m/s
    const check = checkLanding(UP, UP, rotated, new Vector3(0, -3, 2), landing);
    expect(check.outcome).toBe("forward");
    expect(check.clean).toBe(false);
  });

  it("pattini ruotati di più di 90°, piano: fakie non pulito", () => {
    const rotated = new Vector3(Math.sin(2), 0, Math.cos(2)); // ~115°: traverso 1,8 m/s
    const check = checkLanding(UP, UP, rotated, new Vector3(0, -3, 2), landing);
    expect(check.outcome).toBe("fakie");
    expect(check.clean).toBe(false);
  });

  it("pattini ruotati oltre la tolleranza, veloce: troppa velocità di traverso, caduta", () => {
    const rotated = new Vector3(Math.sin(1), 0, Math.cos(1)); // ~57°: traverso 4,2 m/s
    expect(checkLanding(UP, UP, rotated, new Vector3(0, -3, 5), landing).outcome).toBe("bail");
  });

  it("veloce ma entro la tolleranza: pulito", () => {
    const rotated = new Vector3(Math.sin(0.5), 0, Math.cos(0.5)); // ~29°
    expect(checkLanding(UP, UP, rotated, new Vector3(0, -3, 8), landing).clean).toBe(true);
  });

  it("troppo inclinato rispetto alla superficie: caduta", () => {
    const tilted = new Vector3(0, 1, 1).normalize(); // 45°
    expect(checkLanding(tilted, UP, FORWARD, new Vector3(0, -3, 5), landing).outcome).toBe("bail");
  });

  it("quasi fermo: la direzione non conta", () => {
    expect(checkLanding(UP, UP, new Vector3(1, 0, 0), new Vector3(0, -3, 0.1), landing).outcome).toBe("forward");
  });
});

describe("inclinazione in aria", () => {
  const up = new Vector3(0, 0, 1); // inclinato come la parete verticale di un quarter
  const heading = new Vector3(0, 1, 0); // pattini verso l'alto

  it("con alpha 1 arriva alla normale e ruota i pattini insieme al corpo", () => {
    const r = tiltToward(up, heading, Vector3.Up(), 1);
    expect(r.up.y).toBeCloseTo(1, 5);
    expect(r.heading.z).toBeCloseTo(-1, 5);
    expect(Vector3.Dot(r.up, r.heading)).toBeCloseTo(0, 5);
  });

  it("con alpha 0.5 fa metà della rotazione", () => {
    const r = tiltToward(up, heading, Vector3.Up(), 0.5);
    expect(r.up.y).toBeCloseTo(Math.SQRT1_2, 5);
    expect(r.up.z).toBeCloseTo(Math.SQRT1_2, 5);
  });
});
