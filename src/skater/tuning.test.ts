import { describe, expect, it } from "vitest";
import { DEFAULT_TUNING, createDefaultTuning, validateTuningShape } from "./tuning";

describe("parametri della pattinata", () => {
  it("il file JSON ha tutti i parametri con il tipo giusto", () => {
    expect(validateTuningShape(createDefaultTuning(), DEFAULT_TUNING)).toEqual([]);
  });

  it("segnala parametri mancanti, sconosciuti o del tipo sbagliato", () => {
    const broken = createDefaultTuning() as unknown as Record<string, Record<string, unknown>>;
    delete broken.jump.minHeight;
    broken.jump.extra = 1;
    broken.air.vertAssist = "sì";
    const errors = validateTuningShape(broken, DEFAULT_TUNING).join("\n");
    expect(errors).toMatch(/tuning\.jump\.minHeight/);
    expect(errors).toMatch(/tuning\.jump\.extra: parametro sconosciuto/);
    expect(errors).toMatch(/tuning\.air\.vertAssist/);
  });

  it("le copie sono indipendenti dai valori predefiniti", () => {
    const copy = createDefaultTuning();
    copy.movement.maxSpeed = 999;
    expect(DEFAULT_TUNING.movement.maxSpeed).not.toBe(999);
  });
});
