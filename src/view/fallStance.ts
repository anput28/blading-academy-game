import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { CollisionWorld } from "../sim/skater/collisionWorld";
import { WORLD_UP } from "../sim/skater/constants";

/** Sonde che cercano la superficie sotto il corpo che cade: raggio (piccolo, per leggere le facce e non gli spigoli), quanto partono sopra e finiscono sotto i piedi (m). */
const PROBE = { radius: 0.006, above: 0.45, below: 0.12 };
/** Quanto il corpo a terra si estende davanti, dietro e di lato (m). */
const REACH = { ahead: 0.55, aside: 0.25 };
/** Uno scalino più alto di così è un'altra superficie, parallela a quella sotto il corpo, per esempio il piano di un ledge accanto (m). */
const STEP = 0.12;
const PARALLEL = 0.98; // coseno
/** Due normali più lontane di così (coseno) sono di due superfici diverse. */
const SAME_SLOPE = 0.6;

/** Come sta la superficie sotto il corpo che cade. */
export interface FallGround {
  normal: Vector3;
  /** Quanto alzare il corpo dove la superficie è concava, perché testa e piedi non affondino (m). */
  lift: number;
}

/**
 * La superficie sotto un corpo disteso ai `feet`, girato verso `ahead`; null se è ancora in aria. Su una rampa curva la
 * pendenza è la media di tutta la zona occupata dal corpo. Un rail è troppo stretto per reggerlo: ci si scivola giù, come in aria.
 */
export function groundUnderFall(world: CollisionWorld, feet: Vector3, ahead: Vector3, up: Vector3): FallGround | null {
  const probe = (from: Vector3, along: Vector3) => world.castSphere(from.add(along.scale(PROBE.above)), from.subtract(along.scale(PROBE.below)), PROBE.radius);
  const under = probe(feet, up) ?? probe(feet, WORLD_UP);
  if (!under) return null;
  const { normal } = under;
  const right = Vector3.Cross(normal, ahead).normalize();
  const forward = Vector3.Cross(right, normal);
  const points: Vector3[] = [];
  const sum = normal.clone();
  let wide = false;
  for (const { axis, reach } of [{ axis: forward, reach: REACH.ahead }, { axis: right, reach: REACH.aside }].flatMap((o) => [o, { ...o, reach: -o.reach }])) {
    const hit = probe(under.point.add(axis.scale(reach)), normal);
    if (!hit || Vector3.Dot(hit.normal, normal) < SAME_SLOPE) continue;
    if (Vector3.Dot(hit.point.subtract(under.point), normal) > STEP && Vector3.Dot(hit.normal, normal) > PARALLEL) continue;
    sum.addInPlace(hit.normal);
    points.push(hit.point);
    wide ||= axis === right;
  }
  if (!wide) return null;
  sum.normalize();
  return { normal: sum, lift: Math.max(0, ...points.map((point) => Vector3.Dot(point.subtract(under.point), sum))) };
}

/** Da questa pendenza in su chi cade di lato dal grind si gira verso la discesa, per non finire a testa in giù (seno). */
const STEEP = { from: 0.2, full: 0.5 };

/** Il verso del corpo girato verso la discesa di quanto la superficie è ripida, al massimo di `most` radianti. */
export function turnDownhill(ahead: Vector3, normal: Vector3, most: number): Vector3 {
  const down = new Vector3(normal.x, 0, normal.z);
  const strength = Math.min(1, Math.max(0, (down.length() - STEEP.from) / (STEEP.full - STEEP.from)));
  const flat = new Vector3(ahead.x, 0, ahead.z);
  if (strength === 0 || flat.length() < 1e-6) return ahead;
  const angle = Math.atan2(flat.z * down.x - flat.x * down.z, Vector3.Dot(flat, down)); // positivo verso destra
  const turn = Math.sign(angle) * Math.min(Math.abs(angle), most * strength);
  const [sin, cos] = [Math.sin(turn), Math.cos(turn)];
  return new Vector3(flat.x * cos + flat.z * sin, 0, flat.z * cos - flat.x * sin).normalize();
}
