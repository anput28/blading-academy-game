import json from "../../content/tuning/camera.json";
import { createTuningSet, type TuningSchema, type TuningSet, type TuningValues } from "../core/tuning";

/** Parametri della camera in terza persona (ADR 0005). Valori in content/tuning/camera.json. */
export const CAMERA_SCHEMA = {
  follow: {
    title: "Camera",
    params: {
      distance: { label: "Distanza", unit: "m", min: 1, max: 15, step: 0.1 },
      height: { label: "Altezza", unit: "m", min: 0, max: 6, step: 0.1 },
      lookHeight: { label: "Punto guardato", unit: "m", min: 0, max: 3, step: 0.1, help: "Altezza dai piedi del punto inquadrato." },
      lag: { label: "Reattività", unit: "1/s", min: 0.5, max: 20, step: 0.5, help: "Più alta, meno ritardo." },
    },
  },
} as const satisfies TuningSchema;

export type CameraTuning = TuningValues<typeof CAMERA_SCHEMA>;

export function createCameraTuningSet(): TuningSet<typeof CAMERA_SCHEMA> {
  return createTuningSet("Camera", "content/tuning/camera.json", CAMERA_SCHEMA, json);
}
