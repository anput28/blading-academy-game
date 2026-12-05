import { describe, expect, it } from "vitest";
import { createTuningSet, type TuningSchema, validateTuning } from "./tuning";

const SCHEMA = {
  jump: {
    title: "Salto",
    params: {
      height: { label: "Altezza", unit: "m", min: 0, max: 2, step: 0.1 },
      assist: { label: "Aiuto", type: "boolean" },
    },
  },
} as const satisfies TuningSchema;

describe("schemi dei parametri", () => {
  it("accetta un JSON conforme", () => {
    expect(validateTuning(SCHEMA, { jump: { height: 1, assist: true } })).toEqual([]);
  });

  it("segnala parametri mancanti, sconosciuti o del tipo sbagliato", () => {
    const errors = validateTuning(SCHEMA, { jump: { assist: "sì", extra: 1 }, other: {} }).join("\n");
    expect(errors).toMatch(/tuning\.jump\.height: atteso un numero/);
    expect(errors).toMatch(/tuning\.jump\.assist: atteso un booleano/);
    expect(errors).toMatch(/tuning\.jump\.extra: parametro sconosciuto/);
    expect(errors).toMatch(/tuning\.other: gruppo sconosciuto/);
  });

  it("un file non valido ferma l'avvio con un messaggio chiaro", () => {
    expect(() => createTuningSet("Test", "test.json", SCHEMA, { jump: { height: "alto", assist: true } })).toThrow(
      /test\.json\.jump\.height/,
    );
  });
});
