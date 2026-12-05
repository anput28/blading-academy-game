import { describe, expect, it } from "vitest";
import { validateTuning } from "../../core/tuning";
import { createDefaultTuning, createSkatingTuningSet, SKATING_SCHEMA } from "./tuning";

describe("parametri della pattinata", () => {
  it("il file JSON rispetta lo schema", () => {
    expect(validateTuning(SKATING_SCHEMA, createDefaultTuning())).toEqual([]);
  });

  it("ogni parametro numerico del file sta nell'intervallo del pannello", () => {
    const values = createDefaultTuning() as unknown as Record<string, Record<string, unknown>>;
    for (const [group, spec] of Object.entries(SKATING_SCHEMA)) {
      for (const [param, p] of Object.entries(spec.params)) {
        if (!("min" in p)) continue;
        const v = values[group][param] as number;
        expect(v, `${group}.${param}`).toBeGreaterThanOrEqual(p.min);
        expect(v, `${group}.${param}`).toBeLessThanOrEqual(p.max);
      }
    }
  });

  it("i valori attuali sono indipendenti da quelli del file", () => {
    const set = createSkatingTuningSet();
    set.values.movement.maxSpeed = 999;
    expect(set.defaults.movement.maxSpeed).not.toBe(999);
  });
});
