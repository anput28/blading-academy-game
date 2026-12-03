import { describe, expect, it } from "vitest";
import { isSurface, roleOf, unknownPrefix } from "./conventions";

describe("convenzioni dei nomi", () => {
  it("riconosce i ruoli dal prefisso", () => {
    expect(roleOf("COL_ledge")).toBe("collision");
    expect(roleOf("GRIND_rail.001")).toBe("grind");
    expect(roleOf("SPAWN_start")).toBe("spawn");
    expect(roleOf("quarter_visual")).toBe("visual");
  });

  it("segnala i prefissi sconosciuti", () => {
    expect(unknownPrefix("GRND_rail")).toBe("GRND_");
    expect(unknownPrefix("COL_ledge")).toBeNull();
    expect(unknownPrefix("quarter")).toBeNull();
  });

  it("valida le superfici", () => {
    expect(isSurface("metal")).toBe(true);
    expect(isSurface("plastic")).toBe(false);
    expect(isSurface(undefined)).toBe(false);
  });
});
