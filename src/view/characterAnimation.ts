import type { SkaterDrive } from "../sim/skater/Skater";
import type { SkaterStateName } from "../sim/skater/states/types";

/**
 * Le animazioni del personaggio che il gioco usa già. Il catalogo intero è nell'ADR 0012 e la prima
 * stesura in scripts/blender/nico_pose.py; le altre voci aspettano i comportamenti nuovi della
 * simulazione. `npm run assets` rifiuta un personaggio a cui ne manca una.
 * Tutte sul posto: lo spostamento lo dà la simulazione. Nelle cadute il corpo è un ragdoll
 * (ragdoll.ts), senza animazione.
 */
export const CLIPS = [
  "idle",
  "glide_slow",
  "glide_fast",
  "glide_fakie",
  "push",
  "push_fakie",
  "brake",
  "brake_fakie",
  "jump_charge",
  "jump_charge_fakie",
  "jump_takeoff",
  "jump_takeoff_fakie",
  "air",
  "air_fakie",
  "land_impact",
  "land_impact_fakie",
  "land_recover",
  "land_recover_fakie",
  "soul",
] as const;
export type ClipName = (typeof CLIPS)[number];

/** Si eseguono una volta dall'inizio, e restano ferme sull'ultimo fotogramma. */
export const ONE_SHOT: ReadonlySet<ClipName> = new Set([
  "jump_takeoff",
  "jump_takeoff_fakie",
  "land_impact",
  "land_impact_fakie",
  "land_recover",
  "land_recover_fakie",
]);

/** Sotto questo peso un'animazione non si vede. */
export const MIN_WEIGHT = 1e-3;

/**
 * Quando entrano ripartono dalla prima posa, con i pattini sotto il corpo. Se la spinta si riprende
 * subito, mentre si vede ancora (sopra RESTART_WEIGHT), continua da dov'era: ripartire darebbe uno scatto.
 */
export const RESTART_WEIGHT = 0.02;
export const FROM_START: ReadonlySet<ClipName> = new Set(["push", "push_fakie"]);

/** Quello che serve per scegliere le animazioni: letto dalla simulazione. */
export interface SkaterSnapshot {
  state: SkaterStateName;
  fakie: boolean;
  speed: number;
  maxPushSpeed: number;
  drive: SkaterDrive;
  /** Carica del salto da 0 a 1. */
  jumpCharge: number;
  /** Secondi dall'ultimo salto, infinito se è in aria senza aver saltato. */
  sinceJump: number;
  /** Secondi dall'ultimo atterraggio riuscito. */
  sinceLanding: number;
}

export const ANIMATION_TUNING = {
  /** Tempo di sfumatura tra un'animazione e l'altra (s). */
  fade: 0.18,
  /** Lo stesso allo stacco: le gambe si distendono in un attimo (s). */
  takeoffFade: 0.1,
  /** Lo stesso all'atterraggio: l'impatto si deve vedere subito (s). */
  landFade: 0.08,
  /** Sotto questa velocità sta fermo (m/s). */
  idleSpeed: 0.5,
  /** Velocità della spinta a bassa e ad alta velocità. */
  pushSlow: 0.8,
  pushFast: 1.35,
  /** Quanto dura lo stacco prima di sfumare nel volo (s): meno del salto più basso, che dura mezzo secondo. */
  takeoff: 0.28,
  /** Durata dell'impatto all'atterraggio, poi il ritorno alla posa (s). */
  landImpact: 0.15,
  /** Quanto dura l'atterraggio in tutto prima di sfumare (s). */
  landHold: 0.5,
};

export interface ClipTargets {
  weights: Partial<Record<ClipName, number>>;
  speeds: Partial<Record<ClipName, number>>;
}

/** Sceglie le animazioni e i loro pesi (somma 1) dallo stato dello skater. */
export function chooseClips(s: SkaterSnapshot, t = ANIMATION_TUNING): ClipTargets {
  if (s.state === "bailing") return { weights: {}, speeds: {} };
  if (s.state === "airborne") {
    const clip: ClipName = s.sinceJump < t.takeoff ? (s.fakie ? "jump_takeoff_fakie" : "jump_takeoff") : s.fakie ? "air_fakie" : "air";
    return { weights: { [clip]: 1 }, speeds: {} };
  }
  if (s.state === "grinding") return { weights: { soul: 1 }, speeds: {} };

  const weights: Partial<Record<ClipName, number>> = {};
  const speeds: Partial<Record<ClipName, number>> = {};
  if (s.sinceLanding < t.landImpact) {
    weights[s.fakie ? "land_impact_fakie" : "land_impact"] = 1;
  } else if (s.sinceLanding < t.landHold) {
    weights[s.fakie ? "land_recover_fakie" : "land_recover"] = 1;
  } else if (s.drive.kind === "push") {
    const clip: ClipName = s.fakie ? "push_fakie" : "push";
    const ratio = s.maxPushSpeed > 0 ? Math.min(1, s.speed / s.maxPushSpeed) : 1;
    weights[clip] = 1;
    speeds[clip] = t.pushSlow + (t.pushFast - t.pushSlow) * ratio;
  } else {
    // a terra senza spingere: fermo, oppure scorre (rilassato piano, raccolto veloce)
    const rest: Partial<Record<ClipName, number>> = {};
    if (s.speed < t.idleSpeed) rest.idle = 1;
    else if (s.fakie) rest.glide_fakie = 1;
    else {
      const fast = s.maxPushSpeed > 0 ? clamp01(s.speed / s.maxPushSpeed) : 0;
      if (fast < 1) rest.glide_slow = 1 - fast;
      if (fast > 0) rest.glide_fast = fast;
    }
    const brake = s.drive.kind === "brake" ? clamp01(s.drive.amount) : 0;
    if (brake > 0) weights[s.fakie ? "brake_fakie" : "brake"] = brake;
    for (const k of Object.keys(rest) as ClipName[]) {
      if (1 - brake > 0) weights[k] = rest[k]! * (1 - brake);
    }
  }
  // La carica del salto accovaccia sopra qualunque animazione a terra
  const crouch = clamp01(s.jumpCharge);
  if (crouch > 0) {
    for (const k of Object.keys(weights) as ClipName[]) weights[k]! *= 1 - crouch;
    weights[s.fakie ? "jump_charge_fakie" : "jump_charge"] = crouch;
  }
  return { weights, speeds };
}

/**
 * Porta i pesi verso quelli voluti in un tempo di sfumatura; restano con somma 1. I pesi inseguono una
 * media che a sua volta insegue quelli voluti: così un passaggio parte e finisce piano, senza strappi.
 */
export class ClipMixer {
  readonly weights: Record<ClipName, number>;
  private readonly average: Record<ClipName, number>;

  constructor(initial: ClipName = "idle") {
    this.weights = Object.fromEntries(CLIPS.map((c) => [c, c === initial ? 1 : 0])) as Record<ClipName, number>;
    this.average = { ...this.weights };
  }

  update(dt: number, targets: ClipTargets, fade: number): void {
    const step = fade > 0 ? 1 - Math.exp((-2 * dt) / fade) : 1;
    let total = 0;
    for (const clip of CLIPS) {
      this.average[clip] += ((targets.weights[clip] ?? 0) - this.average[clip]) * step;
      this.weights[clip] += (this.average[clip] - this.weights[clip]) * step;
      total += this.weights[clip];
    }
    if (total > 0) for (const clip of CLIPS) this.weights[clip] /= total;
  }

  /** Passa tutto il peso di un'animazione a un'altra che in quel momento ha la stessa posa. */
  move(from: ClipName, to: ClipName): void {
    for (const values of [this.weights, this.average]) {
      values[to] += values[from];
      values[from] = 0;
    }
  }

  get dominant(): ClipName {
    return CLIPS.reduce((best, c) => (this.weights[c] > this.weights[best] ? c : best), CLIPS[0]);
  }
}

function clamp01(x: number): number {
  return Math.min(1, Math.max(0, x));
}
