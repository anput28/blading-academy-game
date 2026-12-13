import json from "../../content/tuning/animation.json";
import { createTuningSet, type TuningSchema, type TuningSet, type TuningValues } from "../core/tuning";

/** Parametri delle animazioni dello skater (ADR 0011). Valori in content/tuning/animation.json. */
export const ANIMATION_SCHEMA = {
  blend: {
    title: "Animazioni",
    params: {
      fade: { label: "Sfumatura", unit: "s", min: 0.02, max: 1, step: 0.01, help: "Durata del passaggio da un'animazione all'altra." },
      pushSlow: { label: "Spinta da fermo", unit: "×", min: 0.3, max: 2, step: 0.05, help: "Velocità del ciclo di spinta da fermo." },
      pushFast: { label: "Spinta veloce", unit: "×", min: 0.3, max: 3, step: 0.05, help: "Velocità del ciclo di spinta alla velocità massima di spinta." },
    },
  },
} as const satisfies TuningSchema;

export type AnimationTuning = TuningValues<typeof ANIMATION_SCHEMA>;

export function createAnimationTuningSet(): TuningSet<typeof ANIMATION_SCHEMA> {
  return createTuningSet("Animazioni", "content/tuning/animation.json", ANIMATION_SCHEMA, json);
}
