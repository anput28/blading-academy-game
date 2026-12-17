import type { Scene } from "@babylonjs/core/scene";
import { Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import type { EventBus } from "../core/events";
import type { GameModule } from "../core/module";
import type { SkaterEvents } from "../sim/skater/events";
import type { Skater } from "../sim/skater/Skater";
import { type GrindContact, travelRight } from "../sim/skater/states/grinding";
import type { Avatar } from "./avatar";
import { Ragdoll } from "./ragdoll";
import { ANIMATION_TUNING, chooseClips, ClipMixer, CLIPS, type ClipName, ONE_SHOT } from "./characterAnimation";

const GRIND_LEAN = 0.35; // inclinazione sul grind con equilibrio al limite (rad)
const RAGDOLL_SPEED_KEPT = 0.8; // velocità conservata dal corpo che cade
const RAGDOLL_TUMBLE = 0.5; // rotazione in avanti del corpo che cade, per m/s di velocità (rad/s)
const RAGDOLL_TUMBLE_MAX = 4; // rotazione massima (rad/s)

/**
 * Lo skater con il personaggio di prova (scripts/blender/crea_nico.py): orientato come il
 * controller, con le animazioni scelte dallo stato della simulazione e fuse con i pesi.
 * In curva il corpo resta dritto; sul grind pende secondo l'equilibrio; cadendo diventa inerte.
 */
export class CharacterView implements GameModule {
  readonly name = "character-view";
  private readonly root: TransformNode;
  private readonly body: TransformNode;
  readonly mixer = new ClipMixer("idle");
  private readonly times = Object.fromEntries(CLIPS.map((c) => [c, 0])) as Record<ClipName, number>;
  private sinceLanding = Number.POSITIVE_INFINITY;
  private lastState = "rolling";
  private ragdoll: Ragdoll | null = null;
  /** Velocità dello skater all'ultimo fotogramma prima della caduta. */
  private readonly lastVelocity = Vector3.Zero();

  constructor(
    private readonly scene: Scene,
    private readonly skater: Skater,
    private readonly avatar: Avatar,
    events: EventBus<SkaterEvents>,
  ) {
    this.root = new TransformNode("skater", scene);
    this.root.rotationQuaternion = Quaternion.Identity();
    this.body = new TransformNode("skater-body", scene);
    this.body.parent = this.root;
    avatar.root.parent = this.body;
    events.on("skater:land", () => {
      this.sinceLanding = 0;
      this.times.land = 0;
    });
  }

  get position(): Vector3 {
    return this.root.position;
  }

  /** Dove guardare mentre il corpo è inerte (null negli altri momenti). */
  get focus(): Vector3 | null {
    return this.ragdoll?.focus ?? null;
  }

  render(dt: number): void {
    const s = this.skater;
    if (s.state === "bailing") {
      this.ragdoll ??= this.startRagdoll();
      this.ragdoll.sync();
      this.lastState = s.state;
      return;
    }
    if (this.ragdoll) {
      this.ragdoll.dispose();
      this.ragdoll = null;
    }
    this.lastVelocity.copyFrom(s.velocity);
    this.root.position.copyFrom(s.feet);
    const grind = s.state === "grinding" ? s.grind : null;
    const ahead = grind ? grind.facing : s.heading;
    const right = Vector3.Cross(s.up, ahead).normalize();
    const forward = Vector3.Cross(right, s.up).normalize();
    Quaternion.RotationQuaternionFromAxisToRef(right, s.up, forward, this.root.rotationQuaternion!);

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

  /** Il corpo diventa inerte nella posa attuale, con lo slancio della corsa e un giro in avanti. */
  private startRagdoll(): Ragdoll {
    const velocity = this.lastVelocity.scale(RAGDOLL_SPEED_KEPT);
    const flat = new Vector3(velocity.x, 0, velocity.z);
    const speed = flat.length();
    // si cade in avanti rispetto alla marcia: il corpo ruota attorno all'asse orizzontale perpendicolare
    const spin = speed > 0.1
      ? Vector3.Cross(Vector3.Up(), flat.scale(1 / speed)).scale(Math.min(RAGDOLL_TUMBLE_MAX, speed * RAGDOLL_TUMBLE))
      : Vector3.Zero();
    return new Ragdoll(this.scene, this.avatar.bones, velocity, spin);
  }

  /** Equilibrio positivo = si pende a destra della marcia: davanti (+1) o dietro (-1) del corpo. */
  private leanSign(grind: GrindContact): number {
    return Vector3.Dot(travelRight(this.skater, grind), grind.facing) >= 0 ? 1 : -1;
  }
}
