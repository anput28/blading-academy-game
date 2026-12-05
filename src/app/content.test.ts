import { describe, expect, it } from "vitest";
import { SURFACE_SCHEMA } from "../sim/grind/surfaces";
import { SURFACES } from "../world/conventions";

describe("contenuti condivisi tra simulazione e luoghi", () => {
  it("le superfici di surfaces.json sono quelle della convenzione degli asset", () => {
    expect(Object.keys(SURFACE_SCHEMA).sort()).toEqual([...SURFACES].sort());
  });
});
