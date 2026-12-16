import type { SkaterDrive } from "../sim/skater/Skater";
import type { SkaterStateName } from "../sim/skater/states/types";

/**
 * Le animazioni del personaggio di prova (scripts/blender/crea_nico.py). Tutte sul posto:
 * lo spostamento lo dà la simulazione.
 */
export const CLIPS = [
  "idle",
  "glide",
  "glide_fakie",
  "push",
  "push_fakie",
  "brake",
  "brake_fakie",
  "crouch",
  "air",
  "land",
  "soul",
  "bail",
] as const;
export type ClipName = (typeof CLIPS)[number];

/** Si eseguono una volta dall'inizio, e restano ferme sull'ultimo fotogramma. */
export const ONE_SHOT: ReadonlySet<ClipName> = new Set(["land", "bail"]);

/** Quello che serve per scegliere le animazioni: letto dalla simulazione. */
export interface SkaterSnapshot {
  state: SkaterStateName;
  fakie: boolean;
  speed: number;
  maxPushSpeed: number;
  drive: SkaterDrive;
  /** Carica del salto da 0 a 1. */
  jumpCharge: number;
  /** Secondi dall'ultimo atterraggio riuscito. */
  sinceLanding: number;
}

export const ANIMATION_TUNING = {
  /** Tempo di sfumatura tra un'animazione e l'altra (s). */
  fade: 0.18,
  /** Sotto questa velocità sta fermo (m/s). */
  idleSpeed: 0.5,
  /** Velocità della spinta a bassa e ad alta velocità. */
  pushSlow: 0.8,
  pushFast: 1.35,
  /** Quanto dura l'ammortizzata dopo l'atterraggio prima di sfumare (s). */
  landHold: 0.35,
};

export interface ClipTargets {
  weights: Partial<Record<ClipName, number>>;
  speeds: Partial<Record<ClipName, number>>;
}

/** Sceglie le animazioni e i loro pesi (somma 1) dallo stato dello skater. */
export function chooseClips(s: SkaterSnapshot, t = ANIMATION_TUNING): ClipTargets {
  if (s.state === "bailing") return { weights: { bail: 1 }, speeds: {} };
  if (s.state === "airborne") return { weights: { air: 1 }, speeds: {} };
  if (s.state === "grinding") return { weights: { soul: 1 }, speeds: {} };

  const weights: Partial<Record<ClipName, number>> = {};
  const speeds: Partial<Record<ClipName, number>> = {};
  if (s.sinceLanding < t.landHold) {
    weights.land = 1;
  } else if (s.drive.kind === "push") {
    const clip: ClipName = s.fakie ? "push_fakie" : "push";
    const ratio = s.maxPushSpeed > 0 ? Math.min(1, s.speed / s.maxPushSpeed) : 1;
    weights[clip] = 1;
    speeds[clip] = t.pushSlow + (t.pushFast - t.pushSlow) * ratio;
  } else {
    const rest: ClipName = s.speed < t.idleSpeed ? "idle" : s.fakie ? "glide_fakie" : "glide";
    if (s.drive.kind === "brake") {
      const amount = clamp01(s.drive.amount);
      weights[s.fakie ? "brake_fakie" : "brake"] = amount;
      weights[rest] = 1 - amount;
    } else {
      weights[rest] = 1;
    }
  }
  // La carica del salto accovaccia sopra qualunque animazione a terra
  const crouch = clamp01(s.jumpCharge);
  if (crouch > 0) {
    for (const k of Object.keys(weights) as ClipName[]) weights[k]! *= 1 - crouch;
    weights.crouch = crouch;
  }
  return { weights, speeds };
}

/** Porta i pesi verso quelli voluti in un tempo di sfumatura; restano con somma 1. */
export class ClipMixer {
  readonly weights: Record<ClipName, number>;

  constructor(initial: ClipName = "idle") {
    this.weights = Object.fromEntries(CLIPS.map((c) => [c, c === initial ? 1 : 0])) as Record<ClipName, number>;
  }

  update(dt: number, targets: ClipTargets, fade: number): void {
    const step = fade > 0 ? Math.min(1, dt / fade) : 1;
    let total = 0;
    for (const clip of CLIPS) {
      const w = this.weights[clip];
      this.weights[clip] = w + ((targets.weights[clip] ?? 0) - w) * step;
      total += this.weights[clip];
    }
    if (total > 0) for (const clip of CLIPS) this.weights[clip] /= total;
  }

  get dominant(): ClipName {
    return CLIPS.reduce((best, c) => (this.weights[c] > this.weights[best] ? c : best), CLIPS[0]);
  }
}

function clamp01(x: number): number {
  return Math.min(1, Math.max(0, x));
}
