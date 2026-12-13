import type { SkaterDrive } from "../sim/skater/Skater";
import type { SkaterStateName } from "../sim/skater/states/types";
import type { AnimationTuning } from "./animationTuning";

/** Le azioni esportate da scripts/blender/build_avatar.py (ADR 0011). */
export const CLIPS = ["stance", "push", "push_fakie", "brake", "brake_fakie"] as const;
export type ClipName = (typeof CLIPS)[number];

/** Pesi voluti (la somma è 1) e velocità di riproduzione delle azioni. */
export interface ClipTargets {
  weights: Partial<Record<ClipName, number>>;
  speeds: Partial<Record<ClipName, number>>;
}

/** Quello che serve allo skater per scegliere l'animazione: letto dalla simulazione. */
export interface SkaterSnapshot {
  state: SkaterStateName;
  fakie: boolean;
  speed: number;
  maxPushSpeed: number;
  drive: SkaterDrive;
}

/**
 * Sceglie le animazioni dallo stato dello skater. A terra: spinta (in avanti o all'indietro),
 * frenata a T (secondo il verso di marcia, fusa con la posa di base secondo quanto è premuto il
 * comando) o posa di base. Gli altri stati usano per ora la posa di base.
 */
export function chooseClips(s: SkaterSnapshot, tuning: AnimationTuning["blend"]): ClipTargets {
  if (s.state !== "rolling" || s.drive.kind === "none") return { weights: { stance: 1 }, speeds: {} };
  if (s.drive.kind === "brake") {
    const clip: ClipName = s.fakie ? "brake_fakie" : "brake";
    const amount = Math.min(1, Math.max(0, s.drive.amount));
    return { weights: { [clip]: amount, stance: 1 - amount }, speeds: {} };
  }
  const clip: ClipName = s.fakie ? "push_fakie" : "push";
  const ratio = s.maxPushSpeed > 0 ? Math.min(1, s.speed / s.maxPushSpeed) : 1;
  return { weights: { [clip]: 1 }, speeds: { [clip]: tuning.pushSlow + (tuning.pushFast - tuning.pushSlow) * ratio } };
}

/**
 * Porta i pesi delle azioni verso quelli voluti in un tempo di sfumatura, così ogni passaggio è
 * morbido. I pesi restano sempre con somma 1.
 */
export class AnimationMixer {
  readonly weights: Record<ClipName, number>;

  constructor(initial: ClipName = "stance") {
    this.weights = Object.fromEntries(CLIPS.map((c) => [c, c === initial ? 1 : 0])) as Record<ClipName, number>;
  }

  update(dt: number, targets: ClipTargets, fade: number): void {
    const step = fade > 0 ? Math.min(1, dt / fade) : 1;
    let total = 0;
    for (const clip of CLIPS) {
      const target = targets.weights[clip] ?? 0;
      const w = this.weights[clip];
      this.weights[clip] = w + (target - w) * step;
      total += this.weights[clip];
    }
    if (total > 0) for (const clip of CLIPS) this.weights[clip] /= total;
  }

  /** L'azione con il peso più alto (per il pannello di debug). */
  get dominant(): ClipName {
    return CLIPS.reduce((best, c) => (this.weights[c] > this.weights[best] ? c : best), CLIPS[0]);
  }
}
