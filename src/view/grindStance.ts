import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { PreparedRail } from "../sim/grind/rails";
import type { CollisionWorld } from "../sim/skater/collisionWorld";
import type { ObstacleSide } from "./characterAnimation";

/** Dove i due pattini toccano lo spigolo nel Soul, nel verso in cui è girato e rispetto all'origine del personaggio (m; nico_pose.py). */
const BACK_CONTACT = -0.06;
const FRONT_CONTACT = 0.57;

/** Sonda che cerca il piano dell'ostacolo accanto allo spigolo: distanza, raggio, partenza e arrivo rispetto allo spigolo (m). */
const PROBE = { aside: 0.12, radius: 0.02, from: 0.08, to: -0.01 };

/**
 * Origine e direzione del personaggio, girato nel verso `facing` della curva, con tutti e due i pattini sulla curva: dove la pendenza cambia, il pattino davanti
 * è già sul tratto seguente. Oltre la fine la curva continua dritta.
 */
export function stanceOnRail(rail: PreparedRail, s: number, facing: 1 | -1): { position: Vector3; ahead: Vector3 } {
  const at = (offset: number) => {
    const wanted = s + offset * facing;
    const { point, tangent } = rail.at(wanted);
    const beyond = rail.closed ? 0 : wanted - Math.min(Math.max(wanted, 0), rail.length);
    return point.add(tangent.scale(beyond));
  };
  const back = at(BACK_CONTACT);
  const ahead = at(FRONT_CONTACT).subtract(back).normalize();
  return { position: back.add(ahead.scale(-BACK_CONTACT)), ahead };
}

/**
 * Un coping di metallo è un tubo con la linea di grind al centro, non in cima: il personaggio sale del suo raggio e si
 * scosta verso la rampa, perché il telaio passi accanto al tubo.
 */
export const COPING_REST = { up: 0.045, outward: 0.01 };

export function restOnTube(rail: PreparedRail, right: Vector3, up: Vector3, obstacle: ObstacleSide): Vector3 {
  if (rail.source.kind !== "coping" || rail.surface !== "metal") return Vector3.Zero();
  return up.scale(COPING_REST.up).add(right.scale(obstacle === "right" ? -COPING_REST.outward : COPING_REST.outward));
}

/** Da che parte del corpo c'è il piano dell'ostacolo. */
export function obstacleSide(world: CollisionWorld, edge: Vector3, right: Vector3, up: Vector3): ObstacleSide {
  const solid = (side: number) => {
    const beside = edge.add(right.scale(side * PROBE.aside));
    return world.castSphere(beside.add(up.scale(PROBE.from)), beside.add(up.scale(PROBE.to)), PROBE.radius) !== null;
  };
  return solid(-1) && !solid(1) ? "left" : "right";
}
