import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { SphereHit } from "./collisionWorld";
import { FLAT_NORMAL_Y, MAX_SLIDES, MIN_EDGE_ANGLE, SKIN } from "./constants";
import { angleBetween, isWalkable, projectOnPlane } from "./skaterMath";
import type { Skater } from "./Skater";

/**
 * Movimento fisico dello skater, condiviso dagli stati: spostamento della sfera delle ruote
 * con le collisioni, inseguimento del terreno, urti contro i muri, attrito.
 */

/**
 * Sposta la sfera delle ruote lungo `motion` scivolando sulle superfici urtate.
 * `onContact` decide cosa succede all'urto: true ferma il movimento (atterraggio, caduta),
 * false prosegue scivolando lungo la superficie con il movimento rimasto.
 */
export function sweep(s: Skater, motion: Vector3, onContact: (hit: SphereHit) => boolean): void {
  const radius = s.tuning.collision.wheelRadius;
  for (let i = 0; i < MAX_SLIDES && motion.lengthSquared() > 1e-10; i++) {
    const target = s.position.add(motion);
    const hit = s.world.castSphere(s.position, target, radius);
    if (!hit) {
      s.position = target;
      return;
    }
    // Ci si ferma appena prima della superficie, così il passo dopo non risulta "incollati"
    s.position = hit.center.add(hit.normal.scale(SKIN));
    const separating = Vector3.Dot(s.velocity, hit.normal) >= 0;
    if (!separating && onContact(hit)) return;
    motion = projectOnPlane(target.subtract(s.position), hit.normal);
  }
}

/** Un passo a terra: rampe e giunture si seguono, muri e ostacoli alti si urtano, poi si cerca il terreno. */
export function moveOnGround(s: Skater, dt: number): void {
  const { collision } = s.tuning;
  const n = s.groundNormal;
  let target = s.position.add(s.velocity.scale(dt));

  // Ruote: ostacoli bassi e muri (le rampe invece si seguono)
  const feetHit = s.world.castSphere(s.position, target, collision.wheelRadius);
  if (feetHit) {
    if (isWalkable(feetHit.normal, n, collision.maxTransitionAngle)) {
      // Inizio di una rampa (o giuntura tra due facce): si passa subito sulla nuova
      // superficie e si percorre lì il resto del passo, senza perdere tempo né velocità.
      followSurface(s, feetHit.normal);
      target = feetHit.center.add(s.velocity.scale((1 - feetHit.fraction) * dt));
    } else {
      if (hitWall(s, feetHit)) return;
      target = feetHit.center.add(feetHit.normal.scale(SKIN));
    }
  }

  // Corpo: ginocchia e petto contro rail, muri, bordi alti
  for (const height of [collision.kneeHeight, collision.chestHeight]) {
    const offset = s.up.scale(height - collision.wheelRadius);
    const bodyHit = s.world.castSphere(s.position.add(offset), target.add(offset), collision.bodyRadius);
    if (bodyHit && !isWalkable(bodyHit.normal, n, collision.maxTransitionAngle)) {
      if (hitWall(s, bodyHit)) return;
      target = bodyHit.center.add(bodyHit.normal.scale(SKIN)).subtract(offset);
    }
  }

  // Ricerca del terreno sotto la nuova posizione (lungo la normale aggiornata)
  const normal = s.groundNormal;
  const ground = s.world.castSphere(
    target.add(normal.scale(collision.stepUp)),
    target.subtract(normal.scale(collision.groundSnap)),
    collision.wheelRadius,
  );
  if (ground && isWalkable(ground.normal, normal, collision.maxTransitionAngle) && !launchesOffEdge(s, ground.normal)) {
    s.position = ground.center;
    followSurface(s, ground.normal);
    if (s.groundNormal.y > FLAT_NORMAL_Y) s.markSafe();
  } else {
    s.position = target;
    s.leaveGround();
  }
}

/** Adotta la normale della nuova superficie e vi riallinea velocità e pattini, conservando la velocità. */
export function followSurface(s: Skater, normal: Vector3): void {
  const speed = s.speed;
  const tangent = projectOnPlane(s.velocity, normal);
  s.velocity = tangent.length() > 1e-6 ? tangent.normalize().scale(speed) : tangent;
  const heading = projectOnPlane(s.heading, normal);
  if (heading.length() > 1e-6) s.heading = heading.normalize();
  s.groundNormal = normal.clone();
  s.up = normal.clone();
}

/**
 * Spigolo convesso (bordo di un quarter, fine di un deck, cima di un bank): la superficie
 * "scappa" sotto le ruote. Per seguirla servirebbe un'accelerazione centripeta v²/r
 * (r = raggio delle ruote, che arrotondano lo spigolo); se supera la componente della
 * gravità che preme lo skater sulla superficie, lo skater si stacca, come nella realtà.
 */
function launchesOffEdge(s: Skater, newNormal: Vector3): boolean {
  const convex = Vector3.Dot(s.velocity, newNormal) > 1e-3;
  if (!convex || angleBetween(s.groundNormal, newNormal) < MIN_EDGE_ANGLE) return false;
  const pressing = s.gravityAcceleration * Math.max(0, s.groundNormal.y);
  return (s.speed * s.speed) / s.tuning.collision.wheelRadius > pressing;
}

/**
 * Urto contro un muro: oltre una certa velocità si cade, altrimenti si scivola lungo il muro.
 * @returns true se lo skater è caduto
 */
export function hitWall(s: Skater, hit: SphereHit): boolean {
  const into = -Vector3.Dot(s.velocity, hit.normal);
  if (into > s.tuning.bail.wallBailSpeed) {
    s.bail({ cause: "wall" });
    return true;
  }
  if (into > 0) s.velocity.addInPlace(hit.normal.scale(into));
  return false;
}

export function reduceSpeed(s: Skater, amount: number): void {
  const speed = s.speed;
  if (speed <= amount) s.velocity.setAll(0);
  else s.velocity.scaleInPlace(1 - amount / speed);
}

/**
 * Attrito (decelerazione costante, in m/s²: in piano lo skater si ferma) più resistenza
 * dell'aria (cresce con il quadrato della velocità), poi limite di velocità.
 */
export function applyFriction(s: Skater, dt: number, deceleration: number): void {
  const { movement } = s.tuning;
  const speed = s.speed;
  reduceSpeed(s, (deceleration + movement.airDrag * speed * speed) * dt);
  if (s.speed > movement.maxSpeed) s.velocity.scaleInPlace(movement.maxSpeed / s.speed);
}
