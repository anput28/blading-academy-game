import type { Scene } from "@babylonjs/core/scene";
import { Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import type { EventBus } from "../core/events";
import type { GameModule } from "../core/module";
import type { SkaterEvents } from "../sim/skater/events";
import type { Skater } from "../sim/skater/Skater";
import type { GrindContact } from "../sim/skater/states/grinding";
import type { Avatar } from "./avatar";
import { Ragdoll } from "./ragdoll";
import { ANIMATION_TUNING, chooseClips, ClipMixer, CLIPS, type ClipName, FROM_START, MIN_WEIGHT, type ObstacleSide, ONE_SHOT, RESTART_WEIGHT } from "./characterAnimation";
import { obstacleSide, restOnTube, stanceOnRail } from "./grindStance";

const GRIND_LEAN = 0.35; // inclinazione sul grind con equilibrio al limite (rad)
const SETTLE_TIME = 0.28; // in quanto tempo il corpo si gira e si sposta agganciando o lasciando una curva (s)
const SETTLE_MAX = 0.8; // oltre questa distanza non è un aggancio ma una ripartenza da un altro punto (m)
const RAGDOLL_SPEED_KEPT = 0.8; // velocità conservata dal corpo che cade
const RAGDOLL_TUMBLE = 0.5; // rotazione in avanti del corpo che cade, per m/s di velocità (rad/s)
const RAGDOLL_TUMBLE_MAX = 4; // rotazione massima (rad/s)

/**
 * Lo skater con il suo personaggio (Angelo, scripts/blender/build_angelo.py): orientato come il
 * controller, con le animazioni scelte dallo stato della simulazione e fuse con i pesi.
 * In curva il corpo resta dritto; sul grind guarda dove va e pende secondo l'equilibrio, con i pattini fermi
 * sull'ostacolo; cadendo diventa inerte.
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
  /** La curva su cui sta e da che parte ha l'ostacolo: si decide all'aggancio. */
  private grind: GrindContact | null = null;
  private obstacle: ObstacleSide = "right";
  /** Quanto il corpo pende a destra della marcia (rad). */
  private lean = 0;
  /** Scarto dalla posizione e dall'orientamento giusti nel momento dell'aggancio o dell'uscita: si azzera in SETTLE_TIME. */
  private readonly settling = { time: Number.POSITIVE_INFINITY, shift: Vector3.Zero(), axis: Vector3.Up(), angle: 0 };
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
      for (const clip of ["jump_takeoff", "jump_takeoff_fakie"] as const) this.restart(clip);
    });
    events.on("skater:land", () => {
      this.sinceLanding = 0;
      for (const clip of ["land_impact", "land_impact_fakie"] as const) this.restart(clip);
      // il ritorno aspetta la fine dell'impatto, così comincia dalla sua prima posa
      for (const clip of ["land_recover", "land_recover_fakie"] as const) this.restart(clip, -ANIMATION_TUNING.landImpact);
    });
  }

  private restart(clip: ClipName, from = 0): void {
    this.mixer.restart(clip, Math.max(0, this.times[clip]));
    this.times[clip] = from;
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
      this.grind = null;
      this.lean = 0;
      this.settling.time = Number.POSITIVE_INFINITY;
      return;
    }
    if (this.ragdoll) {
      this.ragdoll.dispose();
      this.ragdoll = null;
    }
    this.lastVelocity.copyFrom(s.velocity);
    const grind = s.state === "grinding" ? s.grind : null;
    this.placeRoot(grind, dt);
    this.body.rotation.z = 0;
    this.animate(dt);
    this.keepSkatesAboveGround(dt);
    this.leanBody(grind, dt);
  }

  /** Il personaggio sullo skater; nel grind guarda sempre dove va, anche se è arrivato in fakie. */
  private placeRoot(grind: GrindContact | null, dt: number): void {
    const s = this.skater;
    const { position, ahead } = grind
      ? stanceOnRail(grind.rail, grind.s, grind.speed >= 0 ? 1 : -1)
      : { position: s.feet, ahead: s.heading };
    const right = Vector3.Cross(s.up, ahead).normalize();
    const rotation = Quaternion.RotationQuaternionFromAxis(right, Vector3.Cross(ahead, right).normalize(), ahead);
    if (grind && grind !== this.grind) this.obstacle = obstacleSide(s.world, s.feet, right, s.up);
    if (grind) position.addInPlace(restOnTube(grind.rail, right, s.up, this.obstacle));
    if (grind !== this.grind) {
      this.startSettling(position, rotation, grind !== null, dt);
      this.grind = grind;
    }
    const { shift, axis, angle } = this.settling;
    this.settling.time += dt;
    const u = Math.min(1, this.settling.time / SETTLE_TIME);
    const left = 1 - u * u * (3 - 2 * u);
    this.root.position.copyFrom(position).addInPlace(shift.scale(left));
    Quaternion.RotationAxis(axis, angle * left).multiplyToRef(rotation, this.root.rotationQuaternion!);
  }

  /**
   * La simulazione aggancia e lascia la curva in un istante: il corpo parte da dov'era e ci arriva piano. In fakie fa
   * mezzo giro: verso sinistra, dove sta già guardando, e uscendo torna dalla stessa parte.
   */
  private startSettling(position: Vector3, rotation: Quaternion, entering: boolean, dt: number): void {
    const shift = this.root.position.add(this.skater.velocity.scale(dt)).subtract(position);
    if (shift.length() > SETTLE_MAX) {
      this.settling.time = Number.POSITIVE_INFINITY;
      return;
    }
    const turn = this.root.rotationQuaternion!.multiply(Quaternion.Inverse(rotation)).normalize();
    const half = Math.acos(Math.min(1, Math.max(-1, turn.w)));
    let angle = 2 * half;
    let axis = angle > 1e-3 ? new Vector3(turn.x, turn.y, turn.z).normalize() : Vector3.Up();
    if (angle > Math.PI) [angle, axis] = [2 * Math.PI - angle, axis.negate()];
    const wrongWay = Vector3.Dot(axis, this.skater.up) > 0 !== entering;
    if (angle > Math.PI * 0.9 && wrongWay) [angle, axis] = [2 * Math.PI - angle, axis.negate()];
    Object.assign(this.settling, { time: 0, shift, axis, angle });
  }

  /** Equilibrio positivo = pende a destra della marcia. Pende il corpo, non i pattini: quelli restano appoggiati all'ostacolo. */
  private leanBody(grind: GrindContact | null, dt: number): void {
    this.lean = grind ? grind.balance.value * GRIND_LEAN : this.lean * Math.exp(-dt / ANIMATION_TUNING.takeoffFade);
    if (Math.abs(this.lean) > 1e-3) this.avatar.keepingFeet(() => (this.body.rotation.z = -this.lean));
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
      obstacle: this.obstacle,
    });
    for (const clip of FROM_START) {
      if (targets.weights[clip] && this.mixer.weights[clip] < RESTART_WEIGHT) this.times[clip] = 0;
    }
    this.mixer.update(dt, targets, targets.fade);
    const entries = this.mixer.leaving.map(({ clip, weight, time }) => ({ name: clip, weight, time }));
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
