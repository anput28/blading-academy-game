import type { Scene } from "@babylonjs/core/scene";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import type { Mesh } from "@babylonjs/core/Meshes/mesh";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import { PhysicsRaycastResult } from "@babylonjs/core/Physics/physicsRaycastResult";
import type { PhysicsEngine } from "@babylonjs/core/Physics/v2/physicsEngine";
import type { InputFrame } from "../input/actions";
import type { Spawn } from "../world/level";

const SPEED = 6; // m/s
const HEIGHT = 1.8;
/** Da quanto sopra la capsula parte il raggio che cerca il terreno. */
const PROBE_UP = 2;
const PROBE_DOWN = 30;

/**
 * Segnaposto delle fasi 0-1: una capsula che si muove con l'input, relativa alla camera,
 * e si appoggia sulle collisioni del livello lanciando un raggio verso il basso.
 * Serve solo a verificare input, passo fisso e livello. Nella fase 2 viene sostituita
 * dal controller dello skater (macchina a stati rolling / airborne / grinding / bailing).
 */
export class PlaceholderMover {
  readonly mesh: Mesh;
  private readonly hit = new PhysicsRaycastResult();

  constructor(
    private readonly scene: Scene,
    spawn: Spawn,
  ) {
    this.mesh = MeshBuilder.CreateCapsule("player", { height: HEIGHT, radius: 0.3 }, scene);
    const mat = new StandardMaterial("player-mat", scene);
    mat.diffuseColor = new Color3(0.2, 0.45, 0.9);
    this.mesh.material = mat;
    this.mesh.position.copyFrom(spawn.position).addInPlaceFromFloats(0, HEIGHT / 2, 0);
    this.mesh.rotation.y = Math.atan2(spawn.forward.x, spawn.forward.z);
    this.snapToGround();
  }

  /**
   * @param forward direzione "avanti" della camera proiettata sul piano orizzontale (normalizzata)
   */
  fixedUpdate(dt: number, input: InputFrame, forward: Vector3): void {
    const right = Vector3.Cross(Vector3.Up(), forward);
    const velocity = forward.scale(input.move.y).addInPlace(right.scale(input.move.x)).scaleInPlace(SPEED);
    this.mesh.position.addInPlace(velocity.scaleInPlace(dt));
    if (velocity.lengthSquared() > 1e-6) {
      this.mesh.rotation.y = Math.atan2(velocity.x, velocity.z);
    }
    this.snapToGround();
  }

  private snapToGround(): void {
    const engine = this.scene.getPhysicsEngine() as PhysicsEngine | null; // fisica v2 (Havok)
    if (!engine) return;
    const feet = this.mesh.position.subtractFromFloats(0, HEIGHT / 2, 0);
    engine.raycastToRef(feet.add(new Vector3(0, PROBE_UP, 0)), feet.subtract(new Vector3(0, PROBE_DOWN, 0)), this.hit);
    if (this.hit.hasHit) {
      this.mesh.position.y = this.hit.hitPointWorld.y + HEIGHT / 2;
    }
  }
}
