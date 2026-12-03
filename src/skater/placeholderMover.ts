import type { Scene } from "@babylonjs/core/scene";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import type { Mesh } from "@babylonjs/core/Meshes/mesh";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import { PhysicsAggregate } from "@babylonjs/core/Physics/v2/physicsAggregate";
import { PhysicsMotionType, PhysicsShapeType } from "@babylonjs/core/Physics/v2/IPhysicsEnginePlugin";
import type { InputFrame } from "../input/actions";

const SPEED = 6; // m/s
const HEIGHT = 1.8;

/**
 * Segnaposto della fase 0: una capsula che si muove con l'input, relativa alla camera.
 * Serve solo a verificare input, passo fisso e fisica. Nella fase 2 viene sostituita
 * dal controller dello skater (macchina a stati rolling / airborne / grinding / bailing).
 */
export class PlaceholderMover {
  readonly mesh: Mesh;

  constructor(scene: Scene) {
    this.mesh = MeshBuilder.CreateCapsule("player", { height: HEIGHT, radius: 0.3 }, scene);
    this.mesh.position.set(0, HEIGHT / 2, 0);
    const mat = new StandardMaterial("player-mat", scene);
    mat.diffuseColor = new Color3(0.2, 0.45, 0.9);
    this.mesh.material = mat;

    // Corpo "animated": lo muoviamo noi, ma spinge comunque gli oggetti dinamici.
    const aggregate = new PhysicsAggregate(this.mesh, PhysicsShapeType.CAPSULE, { mass: 0 }, scene);
    aggregate.body.setMotionType(PhysicsMotionType.ANIMATED);
    aggregate.body.disablePreStep = false; // il corpo fisico segue la posizione della mesh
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
  }
}
