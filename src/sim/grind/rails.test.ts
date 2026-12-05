import { describe, expect, it } from "vitest";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { PreparedRail, RailNetwork } from "./rails";

const straight = { name: "rail", surface: "metal", kind: "rail", points: [new Vector3(0, 0.5, 0), new Vector3(0, 0.5, 4)], closed: false };
const square = {
  name: "box",
  surface: "concrete",
  kind: "ledge",
  points: [new Vector3(0, 0, 0), new Vector3(1, 0, 0), new Vector3(1, 0, 1), new Vector3(0, 0, 1)],
  closed: true,
};

describe("curve di grind", () => {
  it("misura la lunghezza e trova i punti lungo la curva", () => {
    const rail = new PreparedRail(straight);
    expect(rail.length).toBeCloseTo(4);
    const at = rail.at(1.5);
    expect(at.point.z).toBeCloseTo(1.5);
    expect(at.tangent.z).toBeCloseTo(1);
    expect(rail.at(9).point.z).toBeCloseTo(4); // limitato all'estremo
    expect(rail.isPastEnd(4.1)).toBe(true);
    expect(rail.isPastEnd(-0.1)).toBe(true);
    expect(rail.isPastEnd(2)).toBe(false);
  });

  it("una curva chiusa ricomincia dopo l'ultimo lato e non finisce mai", () => {
    const rail = new PreparedRail(square);
    expect(rail.length).toBeCloseTo(4);
    expect(rail.at(4.5).point.x).toBeCloseTo(0.5);
    expect(rail.at(3.5).tangent.z).toBeCloseTo(-1); // ultimo lato: dal quarto punto al primo
    expect(rail.isPastEnd(10)).toBe(false);
  });

  it("trova il punto più vicino entro la distanza massima", () => {
    const network = new RailNetwork([straight, square]);
    const q = network.nearest(new Vector3(0.2, 0.7, 2), 0.35);
    expect(q?.rail.surface).toBe("metal");
    expect(q?.s).toBeCloseTo(2);
    expect(q?.distance).toBeCloseTo(Math.hypot(0.2, 0.2));
    expect(network.nearest(new Vector3(3, 3, 3), 0.35)).toBeNull();
  });
});
