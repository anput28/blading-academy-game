import json from "../../../content/surfaces/surfaces.json";
import { createTuningSet, type TuningSchema, type TuningSet, type TuningValues } from "../../core/tuning";

const surface = (title: string) =>
  ({
    title,
    params: {
      grindFriction: { label: "Attrito sul grind", unit: "m/s²", min: 0, max: 6, step: 0.05, help: "Decelerazione costante durante il grind." },
    },
  }) as const;

/**
 * Proprietà delle superfici (ADR 0007), regolabili da F4. Le chiavi sono i valori di
 * `surface` delle convenzioni degli asset (ADR 0004); un test controlla che coincidano.
 */
export const SURFACE_SCHEMA = {
  metal: surface("Metallo"),
  concrete: surface("Cemento"),
  wood: surface("Legno"),
} as const satisfies TuningSchema;

export type Surfaces = TuningValues<typeof SURFACE_SCHEMA>;
export type SurfaceName = keyof Surfaces;

export function createSurfaceTuningSet(): TuningSet<typeof SURFACE_SCHEMA> {
  return createTuningSet("Superfici", "content/surfaces/surfaces.json", SURFACE_SCHEMA, json);
}

export function createDefaultSurfaces(): Surfaces {
  return createSurfaceTuningSet().values;
}
