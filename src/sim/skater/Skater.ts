import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { InputFrame } from "../../core/actions";
import { GRAVITY_ACCELERATION } from "../../core/config";
import { type EventSink, NO_EVENTS } from "../../core/events";
import type { GameModule } from "../../core/module";
import { createDefaultSurfaces, type Surfaces } from "../grind/surfaces";
import { NO_RAILS, type RailNetwork } from "../grind/rails";
import { seededRandom } from "../grind/random";
import { directionOf, type Direction, type GrindCatalog, type GrindFamily, loadGrindCatalog } from "../tricks/catalog";
import type { CollisionWorld } from "./collisionWorld";
import { KILL_Y, WORLD_UP } from "./constants";
import type { Fall, SkaterEvents } from "./events";
import { chargedJumpHeight, jumpSpeedForHeight } from "./skaterMath";
import { airborne } from "./states/airborne";
import { bailing } from "./states/bailing";
import { type GrindContact, grinding } from "./states/grinding";
import { rolling } from "./states/rolling";
import type { SkaterStateBehavior, SkaterStateName } from "./states/types";
import type { SkatingTuning } from "./tuning";

export type { SkaterStateName } from "./states/types";

export interface SkaterSpawn {
  /** Punto a terra da cui partire. */
  position: Vector3;
  /** Direzione iniziale (orizzontale, normalizzata). */
  forward: Vector3;
}

/** Dove e come si può fare grind (ADR 0007). Tutto facoltativo: senza, lo skater non trova curve. */
export interface SkaterGrindSetup {
  rails?: RailNetwork;
  catalog?: GrindCatalog;
  surfaces?: Surfaces;
  /** Generatore casuale per l'equilibrio: con seme nei test, per ripetibilità. */
  random?: () => number;
}

/** Richiesta di grind del giocatore: famiglia, direzione e pagina al momento del tasto. */
export interface GrindRequest {
  family: GrindFamily;
  direction: Direction;
  page: 1 | 2;
}

/** Stati disponibili (ADR 0006: un file per stato). */
const STATES: ReadonlyMap<SkaterStateName, SkaterStateBehavior> = new Map(
  [rolling, airborne, bailing, grinding].map((state) => [state.name, state]),
);

/**
 * Lo skater (ADR 0005, ADR 0006): corpo fisico, macchina a stati e transizioni comuni.
 * Non conosce il modello 3D: espone posizione, orientamento e stato, che la vista,
 * la camera e (in futuro) le animazioni leggono; annuncia ciò che accade con gli eventi.
 *
 * `position` è il centro della sfera delle ruote; i piedi sono a `feet`.
 * I campi segnati "interno" servono agli stati e al movimento, non agli altri moduli.
 */
/** Spinta o frenata del passo corrente; amount è quanto è premuto il comando (0..1). */
export interface SkaterDrive {
  readonly kind: "none" | "push" | "brake";
  readonly amount: number;
}

const NO_DRIVE: SkaterDrive = { kind: "none", amount: 0 };

export class Skater implements GameModule {
  readonly name = "skater";
  position: Vector3;
  velocity = Vector3.Zero();
  /** Asse verticale dello skater (normale della superficie quando è a terra). */
  up = WORLD_UP.clone();
  /** Direzione in cui puntano i pattini. */
  heading: Vector3;
  /** True se lo skater va all'indietro rispetto ai pattini. */
  fakie = false;
  /**
   * Cosa fa il giocatore con il comando avanti/indietro in questo passo (per le animazioni,
   * ADR 0012): spinta nel verso di marcia, frenata con il comando opposto, o niente.
   */
  drive: SkaterDrive = { kind: "none", amount: 0 };
  /** Carica del salto accumulata (s). */
  jumpCharge = 0;
  /** Normale della superficie su cui si trova (valida in rolling). */
  groundNormal = WORLD_UP.clone();

  /** Interno: tempo rimasto per saltare dopo aver lasciato il bordo (s). */
  coyoteTimer = 0;
  /** Interno: tempo rimasto perché un salto premuto in aria parta all'atterraggio (s). */
  bufferTimer = 0;
  /** Interno: tempo rimasto prima di rialzarsi (s). */
  bailTimer = 0;
  /** Interno: salto da eseguire al prossimo passo a terra (dal buffer). */
  pendingJump = false;
  /** Interno: stacco da una superficie quasi verticale con l'aiuto sul quarter attivo. */
  vertLaunch = false;
  /** Interno: normale dell'ultima superficie lasciata. */
  lastGroundNormal = WORLD_UP.clone();
  /** Interno: rotazione accumulata con lo spin in questo volo (radianti, positiva a destra). */
  airSpin = 0;
  /** Interno: tempo dall'ultimo atterraggio (s), per il buffer del comando di grind. */
  sinceLanding = Number.POSITIVE_INFINITY;
  /** Interno: grind chiesto dal giocatore e non ancora eseguito. */
  grindRequest: GrindRequest | null = null;
  /** Grind in corso (valido nello stato grinding). */
  grind: GrindContact | null = null;
  /** L'ultima caduta (valida nello stato bailing). */
  fall: Fall | null = null;

  readonly rails: RailNetwork;
  readonly catalog: GrindCatalog;
  readonly surfaces: Surfaces;
  readonly random: () => number;

  private current: SkaterStateBehavior = rolling;
  private safePosition: Vector3;
  private safeHeading: Vector3;

  constructor(
    readonly world: CollisionWorld,
    readonly tuning: SkatingTuning,
    spawn: SkaterSpawn,
    readonly events: EventSink<SkaterEvents> = NO_EVENTS,
    grindSetup: SkaterGrindSetup = {},
  ) {
    this.rails = grindSetup.rails ?? NO_RAILS;
    this.catalog = grindSetup.catalog ?? loadGrindCatalog();
    this.surfaces = grindSetup.surfaces ?? createDefaultSurfaces();
    this.random = grindSetup.random ?? seededRandom(1);
    this.position = spawn.position.add(WORLD_UP.scale(tuning.collision.wheelRadius));
    this.heading = spawn.forward.clone().normalize();
    this.safePosition = this.position.clone();
    this.safeHeading = this.heading.clone();
  }

  // --- Lettura ---------------------------------------------------------------

  get state(): SkaterStateName {
    return this.current.name;
  }

  /** Cambia stato direttamente (test, strumenti di debug): usa le stesse transizioni del gioco. */
  set state(name: SkaterStateName) {
    this.setState(name);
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

  /** Gravità effettiva per lo skater (m/s²), scalabile dai parametri. */
  get gravityAcceleration(): number {
    return GRAVITY_ACCELERATION * this.tuning.air.gravityScale;
  }

  get gravity(): Vector3 {
    return new Vector3(0, -this.gravityAcceleration, 0);
  }

  // --- Simulazione -----------------------------------------------------------

  step(dt: number, input: InputFrame): void {
    this.drive = NO_DRIVE;
    this.readGrindRequest(input);
    this.current.step(this, dt, input);
    if (this.position.y < KILL_Y) this.respawn();
  }

  /** Il tasto di una famiglia di grind registra la richiesta con la direzione dello stick. */
  private readGrindRequest(input: InputFrame): void {
    if (this.state === "grinding") return;
    const family: GrindFamily | null = input.buttons.soul.pressed ? "soul" : input.buttons.groove.pressed ? "groove" : null;
    if (!family) return;
    this.grindRequest = { family, direction: directionOf(input.move), page: input.buttons.page2.down ? 2 : 1 };
  }

  // --- Transizioni comuni a più stati ----------------------------------------

  setState(name: SkaterStateName): void {
    const next = STATES.get(name);
    if (!next) throw new Error(`Stato dello skater non disponibile: ${name}`);
    const from = this.current.name;
    this.current = next;
    next.enter?.(this);
    if (from !== name) this.events.emit("skater:state", { from, to: name });
  }

  /** Stacco senza salto (fine di una rampa, bordo): si passa in aria con il coyote time. */
  leaveGround(): void {
    this.coyoteTimer = this.tuning.jump.coyoteTime;
    this.lastGroundNormal = this.groundNormal.clone();
    this.setState("airborne");
  }

  /** Salto perpendicolare alla superficie, alto in base alla carica. */
  jump(normal: Vector3): void {
    const height = chargedJumpHeight(this.jumpCharge, this.tuning.jump);
    // Il salto sostituisce la velocità già presente lungo la normale.
    const along = Vector3.Dot(this.velocity, normal);
    this.velocity.addInPlace(normal.scale(jumpSpeedForHeight(height, this.gravityAcceleration) - Math.min(0, along)));
    this.jumpCharge = 0;
    this.coyoteTimer = 0;
    this.lastGroundNormal = normal.clone();
    this.setState("airborne");
    // Stacco dalla superficie per non ritoccarla nello stesso passo
    this.position.addInPlace(normal.scale(0.01));
    this.events.emit("skater:jump", { height });
  }

  bail(fall: Fall): void {
    this.fall = fall;
    this.setState("bailing");
    this.events.emit("skater:bail", fall);
  }

  /** Ricorda il punto attuale come punto sicuro per rialzarsi. */
  markSafe(): void {
    this.safePosition = this.position.clone();
    this.safeHeading = this.heading.clone();
  }

  /** Si rialza nell'ultimo punto piano toccato. */
  respawn(): void {
    this.position = this.safePosition.clone();
    const flat = new Vector3(this.safeHeading.x, 0, this.safeHeading.z);
    this.heading = flat.length() > 1e-6 ? flat.normalize() : this.heading;
    this.velocity = Vector3.Zero();
    this.up = WORLD_UP.clone();
    this.groundNormal = WORLD_UP.clone();
    this.fakie = false;
    this.bufferTimer = 0;
    this.grind = null;
    this.grindRequest = null;
    this.setState("rolling");
    this.events.emit("skater:respawn", {});
  }
}
