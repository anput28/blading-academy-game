import type { Scene } from "@babylonjs/core/scene";
import { Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import type { EventBus } from "../core/events";
import type { GameModule } from "../core/module";
import type { SkaterEvents } from "../sim/skater/events";
import type { Skater } from "../sim/skater/Skater";
import { travelRight } from "../sim/skater/states/grinding";
import type { Avatar } from "./avatar";
import { Ragdoll } from "./ragdoll";
import { ANIMATION_TUNING, chooseClips, ClipMixer, CLIPS, type ClipName, FROM_START, MIN_WEIGHT, ONE_SHOT, RESTART_WEIGHT } from "./characterAnimation";

const GRIND_LEAN = 0.35; // inclinazione sul grind con equilibrio al limite (rad)
const RAGDOLL_SPEED_KEPT = 0.8; // velocità conservata dal corpo che cade
const RAGDOLL_TUMBLE = 0.5; // rotazione in avanti del corpo che cade, per m/s di velocità (rad/s)
const RAGDOLL_TUMBLE_MAX = 4; // rotazione massima (rad/s)

/**
 * Lo skater con il suo personaggio (Angelo, scripts/blender/build_angelo.py): orientato come il
 * controller, con le animazioni scelte dallo stato della simulazione e fuse con i pesi.
 * In curva il corpo resta dritto; sul grind pende secondo l'equilibrio; cadendo diventa inerte.
 */
export class CharacterView implements GameModule {
  readonly name = "character-view";
  private readonly root: TransformNode;
  private readonly body: TransformNode;
  readonly mixer = new ClipMixer("idle");
  private readonly times = Object.fromEntries(CLIPS.map((c) => [c, 0])) as Record<ClipName, number>;
  private sinceJump = Number.POSITIVE_INFINITY;
  private sinceLanding = Number.POSITIVE_INFINITY;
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
    events.on("skater:jump", () => {
      this.sinceJump = 0;
      // con due salti ravvicinati lo stacco di prima si vede ancora, fermo nella posa del volo: ripartire darebbe uno scatto
      this.mixer.move("jump_takeoff", "air");
      this.mixer.move("jump_takeoff_fakie", "air_fakie");
      this.times.jump_takeoff = this.times.jump_takeoff_fakie = 0;
    });
    events.on("skater:land", () => {
      this.sinceLanding = 0;
      this.times.land_impact = this.times.land_impact_fakie = 0;
      // il ritorno aspetta la fine dell'impatto, così comincia dalla sua prima posa
      this.times.land_recover = this.times.land_recover_fakie = -ANIMATION_TUNING.landImpact;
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
      this.avatar.followJoints();
      return;
    }
    if (this.ragdoll) {
      this.ragdoll.dispose();
      this.ragdoll = null;
    }
    this.lastVelocity.copyFrom(s.velocity);
    this.root.position.copyFrom(s.feet);
    const grind = s.state === "grinding" ? s.grind : null;
    // sul grind la posa Soul scivola sempre verso la sinistra del personaggio (sinistro avanti):
    // il personaggio guarda a destra della marcia e l'animazione gira anche e busto verso dove si va
    const ahead = grind ? travelRight(s, grind) : s.heading;
    const right = Vector3.Cross(s.up, ahead).normalize();
    const forward = Vector3.Cross(right, s.up).normalize();
    Quaternion.RotationQuaternionFromAxisToRef(right, s.up, forward, this.root.rotationQuaternion!);

    // equilibrio positivo = pende a destra della marcia, cioè in avanti per il personaggio
    this.body.rotation.x = grind ? grind.balance.value * GRIND_LEAN : 0;

    this.animate(dt);
    this.keepSkatesAboveGround(dt);
  }

  /** Fondendo due pose, le gambe possono allungarsi più di tutte e due: il corpo si alza di quanto i pattini affonderebbero. */
  private keepSkatesAboveGround(dt: number): void {
    const s = this.skater;
    const lift = this.body.position.y;
    this.body.position.y = 0;
    if (s.state === "rolling") this.body.position.y = Math.max(0, -this.avatar.skateHeight(s.feet, s.up));
    else this.body.position.y = lift * Math.exp(-dt / ANIMATION_TUNING.fade); // staccandosi da terra torna a zero piano
  }

  private animate(dt: number): void {
    const s = this.skater;
    this.sinceLanding += dt;
    // toccata terra o un rail il salto è finito: chi poi lascia un bordo non stacca di nuovo
    this.sinceJump = s.state === "airborne" ? this.sinceJump + dt : Number.POSITIVE_INFINITY;
    const targets = chooseClips({
      state: s.state,
      fakie: s.fakie,
      speed: s.speed,
      maxPushSpeed: s.tuning.movement.maxPushSpeed,
      drive: s.drive,
      jumpCharge: s.jumpChargeRatio,
      sinceJump: this.sinceJump,
      sinceLanding: this.sinceLanding,
    });
    for (const clip of FROM_START) {
      if (targets.weights[clip] && this.mixer.weights[clip] < RESTART_WEIGHT) this.times[clip] = 0;
    }
    this.mixer.update(dt, targets, this.fade());
    const entries = [];
    for (const clip of CLIPS) {
      const weight = this.mixer.weights[clip];
      const duration = this.avatar.duration(clip);
      if (duration <= 0) continue;
      const t = this.times[clip] + dt * (targets.speeds[clip] ?? 1);
      this.times[clip] = ONE_SHOT.has(clip) ? Math.min(t, duration) : t % duration;
      if (weight > MIN_WEIGHT) entries.push({ name: clip, weight, time: Math.max(0, this.times[clip]) });
    }
    this.avatar.pose(entries);
  }

  private fade(): number {
    if (this.sinceJump < ANIMATION_TUNING.takeoff) return ANIMATION_TUNING.takeoffFade;
    const landing = this.skater.state === "rolling" && this.sinceLanding < ANIMATION_TUNING.landHold;
    return landing ? ANIMATION_TUNING.landFade : ANIMATION_TUNING.fade;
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
}
