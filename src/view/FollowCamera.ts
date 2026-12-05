import type { Scene } from "@babylonjs/core/scene";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { TargetCamera } from "@babylonjs/core/Cameras/targetCamera";
import type { GameModule } from "../core/module";
import type { Skater } from "../sim/skater/Skater";
import type { CameraTuning } from "./cameraTuning";

/** Sotto questa velocità la camera non cambia direzione (m/s). */
const MIN_TRACK_SPEED = 1;

/**
 * Camera in terza persona (ADR 0005): resta alle spalle dello skater nella direzione
 * di marcia, con un ritardo regolabile. In aria mantiene la direzione, senza seguire lo spin.
 */
export class FollowCamera implements GameModule {
  readonly name = "camera";
  readonly camera: TargetCamera;
  private direction: Vector3;
  private readonly look: Vector3;

  constructor(
    scene: Scene,
    private readonly skater: Skater,
    private readonly tuning: CameraTuning["follow"],
  ) {
    this.direction = horizontal(skater.travelDirection) ?? new Vector3(0, 0, 1);
    this.look = this.lookTarget();
    this.camera = new TargetCamera("follow-camera", this.desiredPosition(), scene);
    this.camera.minZ = 0.05;
    this.camera.setTarget(this.look);
    scene.activeCamera = this.camera;
  }

  render(dt: number): void {
    const s = this.skater;
    if (s.state === "rolling" && s.speed > MIN_TRACK_SPEED) {
      const travel = horizontal(s.velocity);
      if (travel) this.direction = travel;
    }
    const blend = 1 - Math.exp(-this.tuning.lag * dt);
    this.camera.position = Vector3.Lerp(this.camera.position, this.desiredPosition(), blend);
    this.look.copyFrom(Vector3.Lerp(this.look, this.lookTarget(), blend));
    this.camera.setTarget(this.look);
  }

  private lookTarget(): Vector3 {
    return this.skater.feet.add(new Vector3(0, this.tuning.lookHeight, 0));
  }

  private desiredPosition(): Vector3 {
    return this.skater.feet
      .add(new Vector3(0, this.tuning.height, 0))
      .subtract(this.direction.scale(this.tuning.distance));
  }
}

function horizontal(v: Vector3): Vector3 | null {
  const h = new Vector3(v.x, 0, v.z);
  return h.length() > 1e-6 ? h.normalize() : null;
}
