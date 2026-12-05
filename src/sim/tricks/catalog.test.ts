import { describe, expect, it } from "vitest";
import { directionOf, GrindCatalog, loadGrindCatalog, validateGrindCatalog } from "./catalog";
import { grindName } from "./naming";

describe("catalogo dei grind", () => {
  it("riconosce le 8 direzioni dello stick e il neutro", () => {
    expect(directionOf({ x: 0, y: 0 })).toBe("neutral");
    expect(directionOf({ x: 0.2, y: 0.2 })).toBe("neutral");
    expect(directionOf({ x: 0, y: 1 })).toBe("up");
    expect(directionOf({ x: 0.7, y: 0.7 })).toBe("up-right");
    expect(directionOf({ x: 1, y: 0 })).toBe("right");
    expect(directionOf({ x: 0, y: -1 })).toBe("down");
    expect(directionOf({ x: -1, y: 0 })).toBe("left");
    expect(directionOf({ x: -0.7, y: 0.7 })).toBe("up-left");
  });

  it("content/tricks/grinds.json è valido e contiene il Soul", () => {
    expect(loadGrindCatalog().find("soul", "neutral", 1)?.name).toBe("Soul");
  });

  it("un gesto senza grind definito usa il grind neutro della famiglia", () => {
    const catalog = loadGrindCatalog();
    expect(catalog.find("soul", "down-left", 2)?.id).toBe("soul");
    expect(new GrindCatalog([]).find("soul", "neutral", 1)).toBeNull();
  });

  it("segnala record sbagliati e combinazioni duplicate", () => {
    const soul = { id: "soul", name: "Soul", family: "soul", direction: "neutral", page: 1 };
    expect(validateGrindCatalog({ grinds: [soul, { ...soul, id: "copia" }] })).toHaveLength(1);
    expect(validateGrindCatalog({ grinds: [{ ...soul, family: "boh", page: 3 }] })).toHaveLength(2);
    expect(validateGrindCatalog({})).toHaveLength(1);
  });

  it("compone il nome con le varianti", () => {
    expect(grindName("Soul", { fakie: false, alleyOop: false })).toBe("Soul");
    expect(grindName("Soul", { fakie: true, alleyOop: true })).toBe("Fakie Alley-oop Soul");
  });
});
