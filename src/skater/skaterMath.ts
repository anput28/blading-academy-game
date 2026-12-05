import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { SkatingTuning } from "./tuning";

/**
 * Funzioni pure del modello di movimento (ADR 0005): nessuna dipendenza dalla scena,
 * quindi testabili da sole. Convenzione: `right = cross(up, forward)`, un angolo
 * positivo ruota verso destra.
 */

export const DEG_TO_RAD = Math.PI / 180;

export const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

/** Velocità verticale iniziale per raggiungere l'altezza `height` con gravità `g`. */
export function jumpSpeedForHeight(height: number, g: number): number {
  return Math.sqrt(2 * g * Math.max(0, height));
}

/** Altezza del salto in base al tempo di carica. */
export function chargedJumpHeight(charge: number, jump: SkatingTuning["jump"]): number {
  const t = jump.chargeTime > 0 ? clamp01(charge / jump.chargeTime) : 1;
  return jump.minHeight + (jump.maxHeight - jump.minHeight) * t;
}

/** Velocità di curva (rad/s): più stretta da fermi, più larga in velocità. */
export function turnRate(speed: number, movement: SkatingTuning["movement"]): number {
  const t = movement.turnSpeedReference > 0 ? clamp01(speed / movement.turnSpeedReference) : 1;
  return (movement.turnRateSlow + (movement.turnRateFast - movement.turnRateSlow) * t) * DEG_TO_RAD;
}

/** Componente di `v` sul piano di normale `n` (n normalizzata). */
export function projectOnPlane(v: Vector3, n: Vector3): Vector3 {
  return v.subtract(n.scale(Vector3.Dot(v, n)));
}

/** Angolo in gradi tra due vettori. */
export function angleBetween(a: Vector3, b: Vector3): number {
  const la = a.length();
  const lb = b.length();
  if (la < 1e-9 || lb < 1e-9) return 0;
  const cos = Math.min(1, Math.max(-1, Vector3.Dot(a, b) / (la * lb)));
  return Math.acos(cos) / DEG_TO_RAD;
}

/** Una superficie è "terreno" (e non muro) se è entro `maxAngle` gradi da quella di riferimento. */
export function isWalkable(normal: Vector3, reference: Vector3, maxAngle: number): boolean {
  return angleBetween(normal, reference) <= maxAngle;
}

/** Ruota `forward` attorno ad `axis` (perpendicolare a forward) di `angle` radianti, verso destra se positivo. */
export function rotateAround(forward: Vector3, axis: Vector3, angle: number): Vector3 {
  const right = Vector3.Cross(axis, forward);
  return forward.scale(Math.cos(angle)).addInPlace(right.scale(Math.sin(angle))).normalize();
}

/**
 * Inclina lo skater verso una nuova normale: ruota `up` di una frazione `alpha` (0..1)
 * dell'angolo che lo separa da `target`, e ruota `heading` della stessa rotazione,
 * così i pattini mantengono la direzione rispetto al corpo.
 */
export function tiltToward(up: Vector3, heading: Vector3, target: Vector3, alpha: number): { up: Vector3; heading: Vector3 } {
  const cos = Math.min(1, Math.max(-1, Vector3.Dot(up, target)));
  const angle = Math.acos(cos) * Math.min(1, Math.max(0, alpha));
  let axis = Vector3.Cross(up, target);
  if (angle < 1e-6) return { up: up.clone(), heading: heading.clone() };
  if (axis.length() < 1e-6) axis = Vector3.Cross(up, heading); // normali opposte: si ruota in avanti
  axis.normalize();
  return { up: rotateAboutAxis(up, axis, angle).normalize(), heading: rotateAboutAxis(heading, axis, angle).normalize() };
}

/** Rotazione di `v` attorno all'asse unitario `axis` (formula di Rodrigues). */
function rotateAboutAxis(v: Vector3, axis: Vector3, angle: number): Vector3 {
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  return v
    .scale(cos)
    .addInPlace(Vector3.Cross(axis, v).scale(sin))
    .addInPlace(axis.scale(Vector3.Dot(axis, v) * (1 - cos)));
}

/**
 * Tenuta delle ruote: riallinea gradualmente la velocità alla direzione dei pattini
 * (in avanti o all'indietro, quella più vicina), conservandone il modulo.
 */
export function applyGrip(velocity: Vector3, heading: Vector3, grip: number, dt: number): Vector3 {
  const speed = velocity.length();
  if (speed < 1e-6) return velocity.clone();
  const sign = Vector3.Dot(velocity, heading) >= 0 ? 1 : -1;
  const target = heading.scale(sign * speed);
  const blend = 1 - Math.exp(-grip * dt);
  const mixed = Vector3.Lerp(velocity, target, blend);
  const mixedLength = mixed.length();
  return mixedLength > 1e-6 ? mixed.scale(speed / mixedLength) : target;
}

export type LandingOutcome = "forward" | "fakie" | "bail";

export interface LandingCheck {
  outcome: LandingOutcome;
  /** Pattini allineati alla marcia (entro la tolleranza): si conserva tutta la velocità. */
  clean: boolean;
  /** Inclinazione tra lo skater e la superficie (gradi). */
  tilt: number;
  /** Scarto tra direzione dei pattini e direzione di marcia (gradi, 0-180). */
  yaw: number;
}

/** Sotto questa velocità tangenziale la direzione di marcia non conta all'atterraggio (m/s). */
const LANDING_MIN_SPEED = 0.5;

/**
 * Decide l'esito di un atterraggio. Si cade solo se il corpo arriva troppo inclinato rispetto
 * alla superficie. La direzione dei pattini decide se si atterra in avanti o in fakie (il verso
 * più vicino) e se l'atterraggio è pulito. Con i pattini ruotati oltre la tolleranza si perde
 * la velocità di traverso (vedi SkaterController.land) e, se questa è troppa, si cade.
 * @param up asse verticale dello skater
 * @param normal normale della superficie toccata
 * @param heading direzione dei pattini
 * @param velocity velocità al contatto
 */
export function checkLanding(
  up: Vector3,
  normal: Vector3,
  heading: Vector3,
  velocity: Vector3,
  landing: SkatingTuning["landing"],
): LandingCheck {
  const tilt = angleBetween(up, normal);
  const travel = projectOnPlane(velocity, normal);
  const feet = projectOnPlane(heading, normal);
  const yaw = travel.length() < LANDING_MIN_SPEED || feet.length() < 1e-6 ? 0 : angleBetween(feet, travel);

  const clean = yaw <= landing.maxYawError || yaw >= 180 - landing.maxYawError;
  if (tilt > landing.maxTilt) return { outcome: "bail", clean: false, tilt, yaw };
  // Pattini ruotati: la velocità di traverso va assorbita dalle ruote; troppa fa cadere
  const sideSpeed = travel.length() * Math.sin(yaw * DEG_TO_RAD);
  if (!clean && sideSpeed > landing.maxSideSpeed) return { outcome: "bail", clean: false, tilt, yaw };
  return { outcome: yaw <= 90 ? "forward" : "fakie", clean, tilt, yaw };
}
