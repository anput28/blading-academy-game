import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { SphereHit } from "../collisionWorld";
import { FAKIE_MIN_SPEED, STEEP_NORMAL_Y, WORLD_UP } from "../constants";
import { applyFriction, sweep } from "../motor";
import { checkLanding, DEG_TO_RAD, projectOnPlane, rotateAround, tiltToward } from "../skaterMath";
import type { Skater } from "../Skater";
import { tryStartGrind } from "./grinding";
import type { SkaterStateBehavior } from "./types";

/** Fin dove si prevede la traiettoria in aria per l'aiuto all'atterraggio (s). */
const PREDICT_HORIZON = 1.5;
/** Passo della previsione (s): 15 shape cast al massimo per passo di simulazione. */
const PREDICT_STEP = 0.1;

/** In aria: gravità, spin, coyote time e buffer, inclinazione per l'atterraggio (ADR 0005). */
export const airborne: SkaterStateBehavior = {
  name: "airborne",

  enter(s) {
    s.airSpin = 0;
    startVertLaunch(s);
  },

  step(s, dt, input) {
    const { air, jump } = s.tuning;
    s.velocity.addInPlace(s.gravity.scale(dt));
    applyFriction(s, dt, 0);

    s.coyoteTimer = Math.max(0, s.coyoteTimer - dt);
    s.bufferTimer = Math.max(0, s.bufferTimer - dt);

    // Salto concesso subito dopo aver lasciato il bordo (coyote time)
    if (input.buttons.jump.released) {
      if (s.coyoteTimer > 0) {
        s.jump(s.lastGroundNormal);
        return;
      }
      s.bufferTimer = jump.bufferTime;
    }
    if (input.buttons.jump.down && s.coyoteTimer > 0) {
      s.jumpCharge = Math.min(s.jumpCharge + dt, jump.chargeTime);
    }

    // Spin attorno al proprio asse
    if (input.move.x !== 0) {
      const angle = input.move.x * air.spinSpeed * DEG_TO_RAD * dt;
      s.heading = rotateAround(s.heading, s.up, angle);
      s.airSpin += angle;
    }

    orientForLanding(s, dt);
    if (tryStartGrind(s, dt)) return;
    sweep(s, s.velocity.scale(dt), (hit) => land(s, hit));
  },
};

/** Aiuto sul quarter: da una superficie quasi verticale si sale dritti e si ricade sulla rampa. */
function startVertLaunch(s: Skater): void {
  const n = s.lastGroundNormal;
  s.vertLaunch = s.tuning.air.vertAssist && n.y < STEEP_NORMAL_Y && s.velocity.y > 0;
  if (!s.vertLaunch) return;
  const outward = new Vector3(n.x, 0, n.z);
  if (outward.length() < 1e-6) return;
  outward.normalize();
  s.velocity.subtractInPlace(outward.scale(Vector3.Dot(s.velocity, outward)));
}

/**
 * Inclinazione in aria. Con l'aiuto all'atterraggio lo skater si inclina come la superficie
 * su cui sta per arrivare (piano, rampa, deck), finendo la rotazione al momento del contatto.
 * Senza una superficie in vista si raddrizza gradualmente, tranne nel ritorno sul quarter.
 * Lo spin resta al giocatore: si corregge solo l'inclinazione, non la direzione dei pattini.
 */
function orientForLanding(s: Skater, dt: number): void {
  const { air } = s.tuning;
  let alpha = air.levelingRate > 0 ? 1 - Math.exp(-air.levelingRate * dt) : 0;
  let target: Vector3 | null = s.vertLaunch ? null : WORLD_UP;
  const landing = air.landingAssist ? predictLanding(s) : null;
  if (landing) {
    target = landing.normal;
    alpha = Math.max(alpha, Math.min(1, dt / Math.max(landing.time, dt)));
  }
  if (!target || alpha <= 0) return;
  const tilted = tiltToward(s.up, s.heading, target, alpha);
  s.up = tilted.up;
  s.heading = tilted.heading;
}

/** Segue la traiettoria balistica e restituisce la superficie su cui si sta per atterrare. */
function predictLanding(s: Skater): { normal: Vector3; time: number } | null {
  const gravity = s.gravity;
  const radius = s.tuning.collision.wheelRadius;
  let position = s.position;
  let velocity = s.velocity;
  for (let time = 0; time < PREDICT_HORIZON; time += PREDICT_STEP) {
    const next = position.add(velocity.scale(PREDICT_STEP)).addInPlace(gravity.scale(0.5 * PREDICT_STEP * PREDICT_STEP));
    const hit = s.world.castSphere(position, next, radius);
    const arrivalVelocity = velocity.add(gravity.scale(PREDICT_STEP * (hit?.fraction ?? 1)));
    if (hit && Vector3.Dot(arrivalVelocity, hit.normal) < 0) {
      // Una parete quasi verticale è un arrivo solo nel ritorno sul quarter: altrimenti
      // ci si scivola contro, e lo skater resta dritto.
      if (hit.normal.y < STEEP_NORMAL_Y && !s.vertLaunch) return null;
      return { normal: hit.normal, time: time + hit.fraction * PREDICT_STEP };
    }
    position = next;
    velocity = velocity.add(gravity.scale(PREDICT_STEP));
  }
  return null;
}

/** @returns true se lo skater si è fermato sulla superficie (atterraggio o caduta), false se ci scivola sopra */
function land(s: Skater, hit: SphereHit): boolean {
  const { landing, bail } = s.tuning;
  const check = checkLanding(s.up, hit.normal, s.heading, s.velocity, landing);

  if (check.outcome === "bail") {
    const into = -Vector3.Dot(s.velocity, hit.normal);
    const steep = hit.normal.y < STEEP_NORMAL_Y;
    // Contro una parete presa piano si scivola invece di cadere
    if (steep && into < bail.wallBailSpeed) {
      if (into > 0) s.velocity.addInPlace(hit.normal.scale(into));
      return false;
    }
    // Una parete presa di faccia è un ostacolo; il quarter su cui si torna già inclinati è un atterraggio
    const wall = steep && check.tilt > landing.maxTilt;
    if (!wall) {
      s.velocity = projectOnPlane(s.velocity, hit.normal); // si scivola lungo la superficie: da qui il verso della caduta
      if (s.speed > FAKIE_MIN_SPEED) s.fakie = check.yaw > 90;
    }
    s.bail({ cause: wall ? "wall" : "landing" });
    return true;
  }

  s.velocity = projectOnPlane(s.velocity, hit.normal);
  s.groundNormal = hit.normal.clone();
  s.up = hit.normal.clone();
  const heading = projectOnPlane(s.heading, hit.normal);
  if (heading.length() > 1e-6) s.heading = heading.normalize();
  if (!check.clean) {
    // Pattini ruotati rispetto alla marcia: le ruote non scorrono di lato, quindi si
    // conserva solo la velocità nella direzione dei pattini (a 90° ci si ferma).
    s.velocity = s.heading.scale(Vector3.Dot(s.velocity, s.heading));
  }
  if (s.speed > FAKIE_MIN_SPEED) s.fakie = check.outcome === "fakie";
  if (s.bufferTimer > 0) {
    s.bufferTimer = 0;
    s.pendingJump = true;
  }
  s.sinceLanding = 0;
  s.setState("rolling");
  s.events.emit("skater:land", { stance: check.outcome, clean: check.clean, speed: s.speed });
  return true;
}
