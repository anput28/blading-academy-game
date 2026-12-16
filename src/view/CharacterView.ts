import type { Scene } from "@babylonjs/core/scene";
import { Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import type { EventBus } from "../core/events";
import type { GameModule } from "../core/module";
import type { SkaterEvents } from "../sim/skater/events";
import type { Skater } from "../sim/skater/Skater";
import { type GrindContact, travelRight } from "../sim/skater/states/grinding";
import type { Avatar } from "./avatar";
import { ANIMATION_TUNING, chooseClips, ClipMixer, CLIPS, type ClipName, ONE_SHOT } from "./characterAnimation";

const GRIND_LEAN = 0.35; // inclinazione sul grind con equilibrio al limite (rad)
const CARVE_LEAN = 0.09; // inclinazione in curva per (rad/s di sterzata × m/s)
const CARVE_MAX = 0.45; // inclinazione massima in curva (rad)
const CARVE_SMOOTH = 8; // reattività dell'inclinazione (1/s)

/**
 * Lo skater con il personaggio di prova (scripts/blender/crea_nico.py): orientato come il
 * controller, con le animazioni scelte dallo stato della simulazione e fuse con i pesi.
 * In curva il corpo si inclina verso l'interno; sul grind pende secondo l'equilibrio.
 */
export class CharacterView implements GameModule {
  readonly name = "character-view";
  private readonly root: TransformNode;
  private readonly body: TransformNode;
  readonly mixer = new ClipMixer("idle");
  private readonly times = Object.fromEntries(CLIPS.map((c) => [c, 0])) as Record<ClipName, number>;
  private sinceLanding = Number.POSITIVE_INFINITY;
  private lastState = "rolling";
  private readonly lastHeading: Vector3;
  private lean = 0;

  constructor(
    scene: Scene,
    private readonly skater: Skater,
    private readonly avatar: Avatar,
    events: EventBus<SkaterEvents>,
  ) {
    this.root = new TransformNode("skater", scene);
    this.root.rotationQuaternion = Quaternion.Identity();
    this.body = new TransformNode("skater-body", scene);
    this.body.parent = this.root;
    avatar.root.parent = this.body;
    this.lastHeading = skater.heading.clone();
    events.on("skater:land", () => {
      this.sinceLanding = 0;
      this.times.land = 0;
    });
  }

  get position(): Vector3 {
    return this.root.position;
  }

  render(dt: number): void {
    const s = this.skater;
    this.root.position.copyFrom(s.feet);
    const grind = s.state === "grinding" ? s.grind : null;
    const ahead = grind ? grind.facing : s.heading;
    const right = Vector3.Cross(s.up, ahead).normalize();
    const forward = Vector3.Cross(right, s.up).normalize();
    Quaternion.RotationQuaternionFromAxisToRef(right, s.up, forward, this.root.rotationQuaternion!);

    // In curva: la sterzata verso destra è lo spostamento dei pattini verso "right"
    let carve = 0;
    if (s.state === "rolling" && dt > 0) {
      const turnRate = Vector3.Dot(s.heading.subtract(this.lastHeading), right) / dt;
      carve = Math.max(-CARVE_MAX, Math.min(CARVE_MAX, turnRate * s.speed * CARVE_LEAN));
    }
    this.lastHeading.copyFrom(s.heading);
    this.lean += (carve - this.lean) * Math.min(1, dt * CARVE_SMOOTH);
    this.body.rotation.z = -this.lean;
    this.body.rotation.x = grind ? grind.balance.value * GRIND_LEAN * this.leanSign(grind) : 0;

    this.animate(dt);
  }

  private animate(dt: number): void {
    const s = this.skater;
    if (s.state === "bailing" && this.lastState !== "bailing") this.times.bail = 0;
    this.lastState = s.state;
    this.sinceLanding += dt;
    const targets = chooseClips({
      state: s.state,
      fakie: s.fakie,
      speed: s.speed,
      maxPushSpeed: s.tuning.movement.maxPushSpeed,
      drive: s.drive,
      jumpCharge: s.jumpChargeRatio,
      sinceLanding: this.sinceLanding,
    });
    this.mixer.update(dt, targets, ANIMATION_TUNING.fade);
    const entries = [];
    for (const clip of CLIPS) {
      const weight = this.mixer.weights[clip];
      const duration = this.avatar.duration(clip);
      if (duration <= 0) continue;
      const t = this.times[clip] + dt * (targets.speeds[clip] ?? 1);
      this.times[clip] = ONE_SHOT.has(clip) ? Math.min(t, duration) : t % duration;
      if (weight > 1e-3) entries.push({ name: clip, weight, time: this.times[clip] });
    }
    this.avatar.pose(entries);
  }

  /** Equilibrio positivo = si pende a destra della marcia: davanti (+1) o dietro (-1) del corpo. */
  private leanSign(grind: GrindContact): number {
    return Vector3.Dot(travelRight(this.skater, grind), grind.facing) >= 0 ? 1 : -1;
  }
}
