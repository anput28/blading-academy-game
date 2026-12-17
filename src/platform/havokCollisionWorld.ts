import { Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { Scene } from "@babylonjs/core/scene";
import type { HavokPlugin } from "@babylonjs/core/Physics/v2/Plugins/havokPlugin";
import { PhysicsShapeSphere } from "@babylonjs/core/Physics/v2/physicsShape";
import { ShapeCastResult } from "@babylonjs/core/Physics/shapeCastResult";
import { RAGDOLL_COLLISION_GROUP } from "../core/config";
import type { CollisionWorld, SphereHit } from "../sim/skater/collisionWorld";

/** CollisionWorld basato sugli shape cast di Havok contro le collisioni del livello. */
export class HavokCollisionWorld implements CollisionWorld {
  private readonly shapes = new Map<number, PhysicsShapeSphere>();
  private readonly localResult = new ShapeCastResult();
  private readonly hitResult = new ShapeCastResult();
  private readonly rotation = Quaternion.Identity();

  constructor(
    private readonly scene: Scene,
    private readonly plugin: HavokPlugin,
  ) {}

  castSphere(from: Vector3, to: Vector3, radius: number): SphereHit | null {
    if (Vector3.DistanceSquared(from, to) < 1e-12) return null;
    this.localResult.reset();
    this.hitResult.reset();
    this.plugin.shapeCast(
      { shape: this.shapeFor(radius), rotation: this.rotation, startPosition: from, endPosition: to, shouldHitTriggers: false },
      this.localResult,
      this.hitResult,
    );
    if (!this.hitResult.hasHit) return null;
    const fraction = this.hitResult.hitFraction;
    return {
      center: Vector3.Lerp(from, to, fraction),
      point: this.hitResult.hitPoint.clone(),
      normal: this.hitResult.hitNormal.clone().normalize(),
      fraction,
    };
  }

  private shapeFor(radius: number): PhysicsShapeSphere {
    let shape = this.shapes.get(radius);
    if (!shape) {
      shape = new PhysicsShapeSphere(Vector3.Zero(), radius, this.scene);
      shape.filterCollideMask = ~RAGDOLL_COLLISION_GROUP; // il corpo che cade non è un ostacolo
      this.shapes.set(radius, shape);
    }
    return shape;
  }
}
