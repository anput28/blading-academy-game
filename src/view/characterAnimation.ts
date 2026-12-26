import type { Fall } from "../sim/skater/events";
import type { SkaterDrive } from "../sim/skater/Skater";
import type { SkaterStateName } from "../sim/skater/states/types";

/**
 * Le animazioni del personaggio che il gioco usa già. Il catalogo intero è nell'ADR 0012 e la prima
 * stesura in scripts/blender/nico_pose.py; le altre voci aspettano i comportamenti nuovi della
 * simulazione. `npm run assets` rifiuta un personaggio a cui ne manca una.
 * Tutte sul posto: lo spostamento lo dà la simulazione. Dopo un urto contro un ostacolo il corpo è
 * un ragdoll (ragdoll.ts), senza animazione; le altre cadute sono animate.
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
  "soul_fakie",
  "soul_mirror",
  "soul_mirror_fakie",
  "bail_knees",
  "bail_back",
  "bail_grind",
  "bail_grind_mirror",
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
  "bail_knees",
  "bail_back",
  "bail_grind",
  "bail_grind_mirror",
]);

/** Sotto questo peso un'animazione non si vede. */
export const MIN_WEIGHT = 1e-3;

/**
 * Quando entrano ripartono dalla prima posa, con i pattini sotto il corpo. Se la spinta si riprende
 * subito, mentre si vede ancora (sopra RESTART_WEIGHT), continua da dov'era: ripartire darebbe uno scatto.
 */
export const RESTART_WEIGHT = 0.02;
export const FROM_START: ReadonlySet<ClipName> = new Set(["push", "push_fakie", "bail_knees", "bail_back", "bail_grind", "bail_grind_mirror"]);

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
  /** Nel grind: da che parte del corpo sta l'ostacolo. */
  obstacle: ObstacleSide;
  /** Com'è cominciata l'ultima caduta: conta solo mentre cade. */
  fall: Fall | null;
}

/** Da che parte del corpo sta l'ostacolo (in fakie è il contrario che dalla marcia); un rail stretto non ha un lato e vale come a destra. */
export type ObstacleSide = "left" | "right";

export const ANIMATION_TUNING = {
  /** Tempo di sfumatura tra un'animazione e l'altra (s). */
  fade: 0.18,
  /** Lo stesso allo stacco: le gambe si distendono in un attimo (s). */
  takeoffFade: 0.1,
  /** Lo stesso all'atterraggio: l'impatto si deve vedere subito (s). */
  landFade: 0.08,
  /** Lo stesso cominciando una caduta (s). */
  fallFade: 0.14,
  /** Sotto questa velocità sta fermo (m/s). */
  idleSpeed: 0.5,
  /** Velocità della spinta a bassa e ad alta velocità. */
  pushSlow: 0.8,
  pushFast: 1.35,
  /** Quanto dura lo stacco prima di sfumare nel volo (s): meno del salto più basso, che dura mezzo secondo. */
  takeoff: 0.28,
  /** Durata dell'impatto all'atterraggio, poi il ritorno alla posa (s). */
  landImpact: 0.15,
  /** Cadendo dal grind, il momento dell'animazione in cui tocca terra: finché è in aria si ferma lì (s). */
  fallContact: 0.3,
  /** Quanto dura l'atterraggio in tutto prima di sfumare (s). */
  landHold: 0.5,
};

export interface ClipTargets {
  weights: Partial<Record<ClipName, number>>;
  speeds: Partial<Record<ClipName, number>>;
  /** Tempo di sfumatura con cui arrivarci (s). */
  fade: number;
  /** Il corpo è inerte e nessuna animazione lo muove: solo dopo un urto contro un ostacolo. */
  inert: boolean;
}

/** Le animazioni che hanno anche la versione in fakie. */
type StanceClip = { [C in ClipName]: `${C}_fakie` extends ClipName ? C : never }[ClipName];

function inStance(clip: StanceClip, fakie: boolean): ClipName {
  return fakie ? `${clip}_fakie` : clip;
}

/** La caduta animata: nel grind dal lato in cui pendeva, altrimenti secondo il verso di marcia. */
function fallClip(fall: Fall | null, fakie: boolean): ClipName {
  if (fall?.cause !== "balance") return fakie ? "bail_back" : "bail_knees";
  // `bail_grind` cade alla sinistra del corpo, che in fakie è la destra della marcia
  return (fall.side === "left") !== fakie ? "bail_grind" : "bail_grind_mirror";
}

/** Sceglie le animazioni e i loro pesi dallo stato dello skater: somma 1, o nessuna se il corpo è inerte. */
export function chooseClips(s: SkaterSnapshot, t = ANIMATION_TUNING): ClipTargets {
  if (s.state === "bailing") {
    if (s.fall?.cause === "wall") return { weights: {}, speeds: {}, fade: t.fade, inert: true };
    return { weights: { [fallClip(s.fall, s.fakie)]: 1 }, speeds: {}, fade: t.fallFade, inert: false };
  }
  if (s.state === "airborne") {
    const takingOff = s.sinceJump < t.takeoff;
    const clip = inStance(takingOff ? "jump_takeoff" : "air", s.fakie);
    return { weights: { [clip]: 1 }, speeds: {}, fade: takingOff ? t.takeoffFade : t.fade, inert: false };
  }
  // la soul plate è sul lato esterno del pattino: si appoggia il piede dalla parte dell'ostacolo. Chi arriva in fakie ci resta
  if (s.state === "grinding") return { weights: { [inStance(s.obstacle === "left" ? "soul_mirror" : "soul", s.fakie)]: 1 }, speeds: {}, fade: t.fade, inert: false };

  const weights: Partial<Record<ClipName, number>> = {};
  const speeds: Partial<Record<ClipName, number>> = {};
  if (s.sinceLanding < t.landImpact) {
    weights[inStance("land_impact", s.fakie)] = 1;
  } else if (s.sinceLanding < t.landHold) {
    weights[inStance("land_recover", s.fakie)] = 1;
  } else if (s.drive.kind === "push") {
    const clip = inStance("push", s.fakie);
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
    if (brake > 0) weights[inStance("brake", s.fakie)] = brake;
    for (const k of Object.keys(rest) as ClipName[]) {
      if (1 - brake > 0) weights[k] = rest[k]! * (1 - brake);
    }
  }
  // La carica del salto accovaccia sopra qualunque animazione a terra
  const crouch = clamp01(s.jumpCharge);
  if (crouch > 0) {
    for (const k of Object.keys(weights) as ClipName[]) weights[k]! *= 1 - crouch;
    weights[inStance("jump_charge", s.fakie)] = crouch;
  }
  return { weights, speeds, fade: s.sinceLanding < t.landHold ? t.landFade : t.fade, inert: false };
}

/** Una posa che si sta lasciando: l'animazione è già ripartita, ma quella vecchia resta ferma qui e sfuma. */
interface LeavingPose {
  clip: ClipName;
  time: number;
  weight: number;
  average: number;
}

/**
 * Porta i pesi verso quelli voluti in un tempo di sfumatura; restano con somma 1. I pesi inseguono una
 * media che a sua volta insegue quelli voluti: così un passaggio parte e finisce piano, senza strappi.
 */
export class ClipMixer {
  readonly weights: Record<ClipName, number>;
  leaving: LeavingPose[] = [];
  private readonly average: Record<ClipName, number>;

  constructor(initial: ClipName = "idle") {
    this.weights = Object.fromEntries(CLIPS.map((c) => [c, c === initial ? 1 : 0])) as Record<ClipName, number>;
    this.average = { ...this.weights };
  }

  update(dt: number, targets: Pick<ClipTargets, "weights">, fade: number): void {
    const step = fade > 0 ? 1 - Math.exp((-2 * dt) / fade) : 1;
    let total = 0;
    for (const clip of CLIPS) {
      this.average[clip] += ((targets.weights[clip] ?? 0) - this.average[clip]) * step;
      this.weights[clip] += (this.average[clip] - this.weights[clip]) * step;
      total += this.weights[clip];
    }
    for (const pose of this.leaving) {
      pose.average -= pose.average * step;
      pose.weight += (pose.average - pose.weight) * step;
      total += pose.weight;
    }
    if (total > 0) {
      for (const pose of this.leaving) pose.weight /= total;
      for (const clip of CLIPS) this.weights[clip] /= total;
    }
    this.leaving = this.leaving.filter((pose) => pose.weight > MIN_WEIGHT);
  }

  /** L'animazione ricomincia da peso zero; se si vedeva ancora, la posa in cui era (al tempo `time`) resta e sfuma, senza scatti. */
  restart(clip: ClipName, time: number): void {
    if (this.weights[clip] > MIN_WEIGHT) this.leaving.push({ clip, time, weight: this.weights[clip], average: this.average[clip] });
    this.weights[clip] = this.average[clip] = 0;
  }

  /** Tutto il peso a un'animazione, senza sfumare: il personaggio ricomincia da un altro punto. */
  reset(clip: ClipName): void {
    this.leaving = [];
    for (const c of CLIPS) this.weights[c] = this.average[c] = c === clip ? 1 : 0;
  }

  get dominant(): ClipName {
    return CLIPS.reduce((best, c) => (this.weights[c] > this.weights[best] ? c : best), CLIPS[0]);
  }
}

function clamp01(x: number): number {
  return Math.min(1, Math.max(0, x));
}
