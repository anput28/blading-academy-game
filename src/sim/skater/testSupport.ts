import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { BUTTON_ACTIONS, type ButtonAction, type InputFrame } from "../../core/actions";
import type { CollisionWorld, SphereHit } from "./collisionWorld";
import type { Skater } from "./Skater";

// Strumenti condivisi dai test dello skater (solo per i test).

/**
 * Mondo di prova: un piano a y = 0 e, se indicato, un muro verticale a z = wallZ.
 * Come Havok, una sfera già a contatto col muro risulta colpita (fraction 0) anche se si
 * muove parallela al muro.
 */
export class TestWorld implements CollisionWorld {
  private readonly wallZ: number;

  constructor(wallZ = Infinity) {
    this.wallZ = wallZ;
  }

  castSphere(from: Vector3, to: Vector3, radius: number): SphereHit | null {
    const hits: SphereHit[] = [];
    const touching = Math.abs(from.z - (this.wallZ - radius)) < 1e-4;
    if (touching && to.z >= from.z - 1e-9 && !to.equals(from)) {
      return { center: from.clone(), point: new Vector3(from.x, from.y, this.wallZ), normal: new Vector3(0, 0, -1), fraction: 0 };
    }
    // Piano y = 0
    if (from.y >= radius - 1e-6 && to.y < radius) {
      const t = (from.y - radius) / (from.y - to.y);
      const center = Vector3.Lerp(from, to, t);
      hits.push({ center, point: new Vector3(center.x, 0, center.z), normal: Vector3.Up(), fraction: t });
    }
    // Muro z = wallZ (normale verso -z)
    if (from.z <= this.wallZ - radius + 1e-6 && to.z > this.wallZ - radius) {
      const t = (this.wallZ - radius - from.z) / (to.z - from.z);
      const center = Vector3.Lerp(from, to, t);
      hits.push({ center, point: new Vector3(center.x, center.y, this.wallZ), normal: new Vector3(0, 0, -1), fraction: t });
    }
    hits.sort((a, b) => a.fraction - b.fraction);
    return hits[0] ?? null;
  }
}

/** Mondo di prova: un solo piano inclinato che passa per l'origine. */
export class SlopeWorld implements CollisionWorld {
  constructor(private readonly normal: Vector3) {}

  castSphere(from: Vector3, to: Vector3, radius: number): SphereHit | null {
    const [start, end] = [from, to].map((p) => Vector3.Dot(p, this.normal) - radius);
    if (start < -1e-6 || end >= 0) return null;
    const fraction = Math.max(0, start / (start - end));
    const center = Vector3.Lerp(from, to, fraction);
    return { center, point: center.subtract(this.normal.scale(radius)), normal: this.normal.clone(), fraction };
  }
}

export function frame(move: { x?: number; y?: number } = {}, buttons: Partial<Record<ButtonAction, "down" | "pressed" | "released">> = {}): InputFrame {
  const state = Object.fromEntries(
    BUTTON_ACTIONS.map((a) => {
      const b = buttons[a];
      return [a, { down: b === "down" || b === "pressed", pressed: b === "pressed", released: b === "released" }];
    }),
  ) as InputFrame["buttons"];
  return { move: { x: move.x ?? 0, y: move.y ?? 0 }, buttons: state };
}

export const DT = 1 / 60;
export const spawn = { position: Vector3.Zero(), forward: new Vector3(0, 0, 1) };

export function run(skater: Skater, seconds: number, input: InputFrame = frame()): void {
  for (let i = 0; i < Math.round(seconds / DT); i++) skater.step(DT, input);
}
