import { describe, expect, it } from "vitest";
import { BranchingPolylineError, buildPolylines } from "./polylines";

describe("buildPolylines", () => {
  it("ricostruisce una catena aperta anche con spigoli in disordine", () => {
    const lines = buildPolylines([2, 3, 0, 1, 1, 2]);
    expect(lines).toHaveLength(1);
    expect(lines[0].closed).toBe(false);
    const v = lines[0].vertices;
    expect(v[0] === 0 ? v : [...v].reverse()).toEqual([0, 1, 2, 3]);
  });

  it("separa più catene nello stesso oggetto", () => {
    const lines = buildPolylines([0, 1, 1, 2, 10, 11]);
    expect(lines.map((l) => l.vertices.length).sort()).toEqual([2, 3]);
  });

  it("riconosce un anello chiuso", () => {
    const lines = buildPolylines([0, 1, 1, 2, 2, 3, 3, 0]);
    expect(lines).toEqual([{ vertices: [0, 1, 2, 3], closed: true }]);
  });

  it("rifiuta le biforcazioni", () => {
    expect(() => buildPolylines([0, 1, 0, 2, 0, 3])).toThrow(BranchingPolylineError);
  });

  it("ignora gli spigoli degeneri", () => {
    expect(buildPolylines([0, 0, 0, 1])).toEqual([{ vertices: [0, 1], closed: false }]);
  });
});
