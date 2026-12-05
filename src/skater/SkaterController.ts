import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { InputFrame } from "../input/actions";
import type { CollisionWorld, SphereHit } from "./collisionWorld";
import {
  angleBetween,
  applyGrip,
  checkLanding,
  chargedJumpHeight,
  DEG_TO_RAD,
  isWalkable,
  jumpSpeedForHeight,
  projectOnPlane,
  rotateAround,
  tiltToward,
  turnRate,
} from "./skaterMath";
import type { SkatingTuning } from "./tuning";

export type SkaterState = "rolling" | "airborne" | "bailing" | "grinding";

export interface SkaterSpawn {
  /** Punto a terra da cui partire. */
  position: Vector3;
  /** Direzione iniziale (orizzontale, normalizzata). */
  forward: Vector3;
}

const WORLD_UP = Vector3.Up();
/** Sotto questa velocità non si aggiorna lo stato fakie (m/s). */
const FAKIE_MIN_SPEED = 0.5;
/** Distacco minimo dopo un contatto: evita che la sfera resti "incollata" alla superficie (m). */
const SKIN = 0.005;
/** Decelerazione mentre lo skater è a terra dopo una caduta (m/s²). */
const BAIL_DECELERATION = 3;
/** Tentativi di scivolamento per passo quando si urtano più superfici. */
const MAX_SLIDES = 3;
/** Fin dove si prevede la traiettoria in aria per l'aiuto all'atterraggio (s). */
const PREDICT_HORIZON = 1.5;
/** Passo della previsione (s): 15 shape cast al massimo per passo di simulazione. */
const PREDICT_STEP = 0.1;
/** Sotto questa quota (m) lo skater è uscito dal livello e si rialza. */
const KILL_Y = -10;
/** Normale con componente verticale sotto questa soglia: superficie "quasi verticale". */
const STEEP_NORMAL_Y = 0.5;
/** Normale con componente verticale sopra questa soglia: superficie piana, punto sicuro per rialzarsi. */
const FLAT_NORMAL_Y = 0.95;
/** Sotto questo cambio di pendenza (gradi) non si considera uno spigolo. */
const MIN_EDGE_ANGLE = 2;

/**
 * Controller dello skater (ADR 0005): macchina a stati rolling / airborne / bailing
 * (grinding nella fase 3). Non conosce il modello 3D: espone posizione, orientamento
 * e stato, che la vista e (in futuro) le animazioni leggono.
 *
 * `position` è il centro della sfera delle ruote; i piedi sono a `feet`.
 */
export class SkaterController {
  state: SkaterState = "rolling";
  position: Vector3;
  velocity = Vector3.Zero();
  /** Asse verticale dello skater (normale della superficie quando è a terra). */
  up = WORLD_UP.clone();
  /** Direzione in cui puntano i pattini. */
  heading: Vector3;
  /** True se lo skater va all'indietro rispetto ai pattini. */
  fakie = false;
  /** Carica del salto accumulata (s). */
  jumpCharge = 0;
  /** Normale della superficie su cui si trova (valida in rolling). */
  groundNormal = WORLD_UP.clone();

  private coyoteTimer = 0;
  private bufferTimer = 0;
  private bailTimer = 0;
  private pendingJump = false;
  /** Stacco da una superficie quasi verticale con l'aiuto sul quarter attivo. */
  private vertLaunch = false;
  private lastGroundNormal = WORLD_UP.clone();
  private safePosition: Vector3;
  private safeHeading: Vector3;

  constructor(
    private readonly world: CollisionWorld,
    readonly tuning: SkatingTuning,
    spawn: SkaterSpawn,
  ) {
    this.position = spawn.position.add(WORLD_UP.scale(tuning.collision.wheelRadius));
    this.heading = spawn.forward.clone().normalize();
    this.safePosition = this.position.clone();
    this.safeHeading = this.heading.clone();
  }

  get feet(): Vector3 {
    return this.position.subtract(this.up.scale(this.tuning.collision.wheelRadius));
  }

  get speed(): number {
    return this.velocity.length();
  }

  /** Direzione di marcia: i pattini, o il loro opposto se si va all'indietro. */
  get travelDirection(): Vector3 {
    return this.fakie ? this.heading.negate() : this.heading.clone();
  }

  /** Carica del salto da 0 a 1 (per la vista: accovacciamento). */
  get jumpChargeRatio(): number {
    const time = this.tuning.jump.chargeTime;
    return time > 0 ? Math.min(1, this.jumpCharge / time) : 0;
  }

  private get gravity(): Vector3 {
    return new Vector3(0, -9.81 * this.tuning.air.gravityScale, 0);
  }

  step(dt: number, input: InputFrame): void {
    switch (this.state) {
      case "rolling":
        this.stepRolling(dt, input);
        break;
      case "airborne":
        this.stepAirborne(dt, input);
        break;
      case "bailing":
        this.stepBailing(dt);
        break;
      case "grinding":
        // Fase 3.
        break;
    }
    if (this.position.y < KILL_Y) this.respawn();
  }

  // --- A terra ---------------------------------------------------------------

  private stepRolling(dt: number, input: InputFrame): void {
    const { movement } = this.tuning;
    const n = this.groundNormal;

    // Curve: ruotare i pattini ruota allo stesso modo la marcia, anche in fakie,
    // così lo stick a destra porta sempre a destra la direzione di marcia.
    if (input.move.x !== 0) {
      this.heading = rotateAround(this.heading, n, input.move.x * turnRate(this.speed, movement) * dt);
    }

    this.pushOrBrake(dt, input.move.y);

    // Gravità lungo la pendenza (pumping, rampe)
    this.velocity.addInPlace(projectOnPlane(this.gravity, n).scale(dt));

    // Tenuta delle ruote e direzione di marcia
    this.velocity = applyGrip(this.velocity, this.heading, movement.grip, dt);
    if (this.speed > FAKIE_MIN_SPEED) this.fakie = Vector3.Dot(this.velocity, this.heading) < 0;

    this.applyFriction(dt, movement.rollingFriction);

    // Salto: si carica tenendo premuto, parte al rilascio (o subito se era nel buffer)
    if (input.buttons.jump.down) {
      this.jumpCharge = Math.min(this.jumpCharge + dt, this.tuning.jump.chargeTime);
    }
    if (input.buttons.jump.released || this.pendingJump) {
      this.pendingJump = false;
      this.jump(n);
      return;
    }

    this.moveOnGround(dt);
  }

  /**
   * Avanti (+) spinge verso la punta dei pattini, indietro (-) verso i talloni (fakie),
   * anche da fermo. Se si va nel verso opposto a quello comandato, prima si frena fino a
   * fermarsi, poi si riparte nell'altro verso.
   */
  private pushOrBrake(dt: number, command: number): void {
    if (command === 0) return;
    const { movement } = this.tuning;
    const direction = Math.sign(command);
    const along = Vector3.Dot(this.velocity, this.heading) * direction;
    if (along < 0) {
      this.reduceSpeed(movement.brakeDeceleration * Math.abs(command) * dt);
      return;
    }
    if (this.speed <= FAKIE_MIN_SPEED) this.fakie = direction < 0;
    if (along < movement.maxPushSpeed) {
      this.velocity.addInPlace(this.heading.scale(direction * movement.pushAcceleration * Math.abs(command) * dt));
    }
  }

  private moveOnGround(dt: number): void {
    const { collision } = this.tuning;
    const n = this.groundNormal;
    let target = this.position.add(this.velocity.scale(dt));

    // Ruote: ostacoli bassi e muri (le rampe invece si seguono)
    const feetHit = this.world.castSphere(this.position, target, collision.wheelRadius);
    if (feetHit) {
      if (isWalkable(feetHit.normal, n, collision.maxTransitionAngle)) {
        // Inizio di una rampa (o giuntura tra due facce): si passa subito sulla nuova
        // superficie e si percorre lì il resto del passo, senza perdere tempo né velocità.
        this.followSurface(feetHit.normal);
        target = feetHit.center.add(this.velocity.scale((1 - feetHit.fraction) * dt));
      } else {
        if (this.hitWall(feetHit)) return;
        target = feetHit.center.add(feetHit.normal.scale(SKIN));
      }
    }

    // Corpo: ginocchia e petto contro rail, muri, bordi alti
    for (const height of [collision.kneeHeight, collision.chestHeight]) {
      const offset = this.up.scale(height - collision.wheelRadius);
      const bodyHit = this.world.castSphere(this.position.add(offset), target.add(offset), collision.bodyRadius);
      if (bodyHit && !isWalkable(bodyHit.normal, n, collision.maxTransitionAngle)) {
        if (this.hitWall(bodyHit)) return;
        target = bodyHit.center.add(bodyHit.normal.scale(SKIN)).subtract(offset);
      }
    }

    // Ricerca del terreno sotto la nuova posizione (lungo la normale aggiornata)
    const normal = this.groundNormal;
    const ground = this.world.castSphere(
      target.add(normal.scale(collision.stepUp)),
      target.subtract(normal.scale(collision.groundSnap)),
      collision.wheelRadius,
    );
    if (ground && isWalkable(ground.normal, normal, collision.maxTransitionAngle) && !this.launchesOffEdge(ground.normal)) {
      this.position = ground.center;
      this.followSurface(ground.normal);
      if (this.groundNormal.y > FLAT_NORMAL_Y) {
        this.safePosition = this.position.clone();
        this.safeHeading = this.heading.clone();
      }
    } else {
      this.position = target;
      this.leaveGround();
    }
  }

  /**
   * Spigolo convesso (bordo di un quarter, fine di un deck, cima di un bank): la superficie
   * "scappa" sotto le ruote. Per seguirla servirebbe un'accelerazione centripeta v²/r
   * (r = raggio delle ruote, che arrotondano lo spigolo); se supera la componente della
   * gravità che preme lo skater sulla superficie, lo skater si stacca, come nella realtà.
   */
  private launchesOffEdge(newNormal: Vector3): boolean {
    const convex = Vector3.Dot(this.velocity, newNormal) > 1e-3;
    if (!convex || angleBetween(this.groundNormal, newNormal) < MIN_EDGE_ANGLE) return false;
    const pressing = 9.81 * this.tuning.air.gravityScale * Math.max(0, this.groundNormal.y);
    return (this.speed * this.speed) / this.tuning.collision.wheelRadius > pressing;
  }

  /** Adotta la normale della nuova superficie e vi riallinea velocità e pattini, conservando la velocità. */
  private followSurface(normal: Vector3): void {
    const speed = this.speed;
    const tangent = projectOnPlane(this.velocity, normal);
    this.velocity = tangent.length() > 1e-6 ? tangent.normalize().scale(speed) : tangent;
    const heading = projectOnPlane(this.heading, normal);
    if (heading.length() > 1e-6) this.heading = heading.normalize();
    this.groundNormal = normal.clone();
    this.up = normal.clone();
  }

  private leaveGround(): void {
    this.state = "airborne";
    this.coyoteTimer = this.tuning.jump.coyoteTime;
    this.lastGroundNormal = this.groundNormal.clone();
    this.startVertLaunch();
  }

  private jump(normal: Vector3): void {
    const height = chargedJumpHeight(this.jumpCharge, this.tuning.jump);
    const g = 9.81 * this.tuning.air.gravityScale;
    // Il salto parte perpendicolare alla superficie e sostituisce la velocità già in quella direzione.
    const along = Vector3.Dot(this.velocity, normal);
    this.velocity.addInPlace(normal.scale(jumpSpeedForHeight(height, g) - Math.min(0, along)));
    this.jumpCharge = 0;
    this.coyoteTimer = 0;
    this.state = "airborne";
    this.lastGroundNormal = normal.clone();
    this.startVertLaunch();
    // Stacco dalla superficie per non ritoccarla nello stesso passo
    this.position.addInPlace(normal.scale(0.01));
  }

  /** Aiuto sul quarter: da una superficie quasi verticale si sale dritti e si ricade sulla rampa. */
  private startVertLaunch(): void {
    const n = this.lastGroundNormal;
    this.vertLaunch = this.tuning.air.vertAssist && n.y < STEEP_NORMAL_Y && this.velocity.y > 0;
    if (!this.vertLaunch) return;
    const outward = new Vector3(n.x, 0, n.z);
    if (outward.length() < 1e-6) return;
    outward.normalize();
    this.velocity.subtractInPlace(outward.scale(Vector3.Dot(this.velocity, outward)));
  }

  /**
   * Urto contro un muro: oltre una certa velocità si cade, altrimenti si scivola lungo il muro.
   * @returns true se lo skater è caduto
   */
  private hitWall(hit: SphereHit): boolean {
    const into = -Vector3.Dot(this.velocity, hit.normal);
    if (into > this.tuning.bail.wallBailSpeed) {
      this.bail();
      return true;
    }
    if (into > 0) this.velocity.addInPlace(hit.normal.scale(into));
    return false;
  }

  // --- In aria ---------------------------------------------------------------

  private stepAirborne(dt: number, input: InputFrame): void {
    const { air, jump } = this.tuning;
    this.velocity.addInPlace(this.gravity.scale(dt));
    this.applyFriction(dt, 0);

    this.coyoteTimer = Math.max(0, this.coyoteTimer - dt);
    this.bufferTimer = Math.max(0, this.bufferTimer - dt);

    // Salto concesso subito dopo aver lasciato il bordo (coyote time)
    if (input.buttons.jump.released) {
      if (this.coyoteTimer > 0) {
        this.jump(this.lastGroundNormal);
        return;
      }
      this.bufferTimer = jump.bufferTime;
    }
    if (input.buttons.jump.down && this.coyoteTimer > 0) {
      this.jumpCharge = Math.min(this.jumpCharge + dt, jump.chargeTime);
    }

    // Spin attorno al proprio asse
    if (input.move.x !== 0) {
      this.heading = rotateAround(this.heading, this.up, input.move.x * air.spinSpeed * DEG_TO_RAD * dt);
    }

    this.orientForLanding(dt);

    this.sweep(this.velocity.scale(dt), (hit) => this.land(hit));
  }

  /**
   * Inclinazione in aria. Con l'aiuto all'atterraggio lo skater si inclina come la superficie
   * su cui sta per arrivare (piano, rampa, deck), finendo la rotazione al momento del contatto.
   * Senza una superficie in vista si raddrizza gradualmente, tranne nel ritorno sul quarter.
   * Lo spin resta al giocatore: si corregge solo l'inclinazione, non la direzione dei pattini.
   */
  private orientForLanding(dt: number): void {
    const { air } = this.tuning;
    let alpha = air.levelingRate > 0 ? 1 - Math.exp(-air.levelingRate * dt) : 0;
    let target: Vector3 | null = this.vertLaunch ? null : WORLD_UP;
    const landing = air.landingAssist ? this.predictLanding() : null;
    if (landing) {
      target = landing.normal;
      alpha = Math.max(alpha, Math.min(1, dt / Math.max(landing.time, dt)));
    }
    if (!target || alpha <= 0) return;
    const tilted = tiltToward(this.up, this.heading, target, alpha);
    this.up = tilted.up;
    this.heading = tilted.heading;
  }

  /** Segue la traiettoria balistica e restituisce la superficie su cui si sta per atterrare. */
  private predictLanding(): { normal: Vector3; time: number } | null {
    const gravity = this.gravity;
    const radius = this.tuning.collision.wheelRadius;
    let position = this.position;
    let velocity = this.velocity;
    for (let time = 0; time < PREDICT_HORIZON; time += PREDICT_STEP) {
      const next = position
        .add(velocity.scale(PREDICT_STEP))
        .addInPlace(gravity.scale(0.5 * PREDICT_STEP * PREDICT_STEP));
      const hit = this.world.castSphere(position, next, radius);
      const arrivalVelocity = velocity.add(gravity.scale(PREDICT_STEP * (hit?.fraction ?? 1)));
      if (hit && Vector3.Dot(arrivalVelocity, hit.normal) < 0) {
        // Una parete quasi verticale è un arrivo solo nel ritorno sul quarter: altrimenti
        // ci si scivola contro, e lo skater resta dritto.
        if (hit.normal.y < STEEP_NORMAL_Y && !this.vertLaunch) return null;
        return { normal: hit.normal, time: time + hit.fraction * PREDICT_STEP };
      }
      position = next;
      velocity = velocity.add(gravity.scale(PREDICT_STEP));
    }
    return null;
  }

  /**
   * Sposta la sfera delle ruote lungo `motion` scivolando sulle superfici urtate.
   * `onContact` decide cosa succede all'urto: true ferma il movimento (atterraggio, caduta),
   * false prosegue scivolando lungo la superficie con il movimento rimasto.
   */
  private sweep(motion: Vector3, onContact: (hit: SphereHit) => boolean): void {
    const radius = this.tuning.collision.wheelRadius;
    for (let i = 0; i < MAX_SLIDES && motion.lengthSquared() > 1e-10; i++) {
      const target = this.position.add(motion);
      const hit = this.world.castSphere(this.position, target, radius);
      if (!hit) {
        this.position = target;
        return;
      }
      // Ci si ferma appena prima della superficie, così il passo dopo non risulta "incollati"
      this.position = hit.center.add(hit.normal.scale(SKIN));
      const separating = Vector3.Dot(this.velocity, hit.normal) >= 0;
      if (!separating && onContact(hit)) return;
      motion = projectOnPlane(target.subtract(this.position), hit.normal);
    }
  }

  /** @returns true se lo skater si è fermato sulla superficie (atterraggio o caduta), false se ci scivola sopra */
  private land(hit: SphereHit): boolean {
    const { landing, bail } = this.tuning;
    const check = checkLanding(this.up, hit.normal, this.heading, this.velocity, landing);

    if (check.outcome === "bail") {
      // Contro una parete presa piano si scivola invece di cadere
      const into = -Vector3.Dot(this.velocity, hit.normal);
      if (hit.normal.y < STEEP_NORMAL_Y && into < bail.wallBailSpeed) {
        if (into > 0) this.velocity.addInPlace(hit.normal.scale(into));
        return false;
      }
      this.bail();
      return true;
    }

    this.state = "rolling";
    this.vertLaunch = false;
    this.coyoteTimer = 0;
    this.velocity = projectOnPlane(this.velocity, hit.normal);
    this.groundNormal = hit.normal.clone();
    this.up = hit.normal.clone();
    const heading = projectOnPlane(this.heading, hit.normal);
    if (heading.length() > 1e-6) this.heading = heading.normalize();
    if (!check.clean) {
      // Pattini ruotati rispetto alla marcia: le ruote non scorrono di lato, quindi si
      // conserva solo la velocità nella direzione dei pattini (a 90° ci si ferma).
      this.velocity = this.heading.scale(Vector3.Dot(this.velocity, this.heading));
    }
    if (this.speed > FAKIE_MIN_SPEED) this.fakie = check.outcome === "fakie";
    if (this.bufferTimer > 0) {
      this.bufferTimer = 0;
      this.pendingJump = true;
    }
    return true;
  }

  // --- Caduta ----------------------------------------------------------------

  private bail(): void {
    this.state = "bailing";
    this.bailTimer = this.tuning.bail.duration;
    this.velocity.scaleInPlace(0.3);
    this.jumpCharge = 0;
    this.pendingJump = false;
  }

  private stepBailing(dt: number): void {
    this.bailTimer -= dt;
    // Lo skater cade e scivola fino a fermarsi
    this.velocity.addInPlace(this.gravity.scale(dt));
    this.applyFriction(dt, BAIL_DECELERATION);
    this.sweep(this.velocity.scale(dt), (hit) => {
      this.velocity = projectOnPlane(this.velocity, hit.normal);
      return false;
    });
    if (this.bailTimer <= 0) this.respawn();
  }

  /** Si rialza nell'ultimo punto piano toccato. */
  respawn(): void {
    this.state = "rolling";
    this.position = this.safePosition.clone();
    const flat = new Vector3(this.safeHeading.x, 0, this.safeHeading.z);
    this.heading = flat.length() > 1e-6 ? flat.normalize() : this.heading;
    this.velocity = Vector3.Zero();
    this.up = WORLD_UP.clone();
    this.groundNormal = WORLD_UP.clone();
    this.fakie = false;
    this.vertLaunch = false;
    this.bufferTimer = 0;
    this.coyoteTimer = 0;
  }

  // --- Utilità ---------------------------------------------------------------

  private reduceSpeed(amount: number): void {
    const speed = this.speed;
    if (speed <= amount) this.velocity.setAll(0);
    else this.velocity.scaleInPlace(1 - amount / speed);
  }

  /** Attrito (frazione al secondo) + resistenza dell'aria, poi limite di velocità. */
  /**
   * Attrito di rotolamento (decelerazione costante, in m/s²: in piano lo skater si ferma)
   * più resistenza dell'aria (cresce con il quadrato della velocità).
   */
  private applyFriction(dt: number, deceleration: number): void {
    const { movement } = this.tuning;
    const speed = this.speed;
    this.reduceSpeed((deceleration + movement.airDrag * speed * speed) * dt);
    if (this.speed > movement.maxSpeed) this.velocity.scaleInPlace(movement.maxSpeed / this.speed);
  }
}
