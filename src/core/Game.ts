import type { Engine } from "@babylonjs/core/Engines/engine";
import { Scene } from "@babylonjs/core/scene";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { ArcRotateCamera } from "@babylonjs/core/Cameras/arcRotateCamera";
import { InputManager } from "../input/InputManager";
import { PlaceholderMover } from "../skater/placeholderMover";
import { DebugHud } from "../ui/debugHud";
import { buildGreyboxScene } from "../world/greyboxScene";
import { FIXED_DT } from "./config";
import { enablePhysics } from "./physics";

/** Assembla scena, fisica, input e oggetti di gioco, e collega la logica al passo fisso. */
export class Game {
  private constructor(
    readonly engine: Engine,
    readonly scene: Scene,
  ) {}

  static async create(engine: Engine, hudElement: HTMLElement): Promise<Game> {
    const scene = new Scene(engine);
    await enablePhysics(scene);
    buildGreyboxScene(scene);

    const input = new InputManager();
    const player = new PlaceholderMover(scene);
    const hud = new DebugHud(hudElement, engine, input);

    const camera = new ArcRotateCamera("camera", -Math.PI / 2, 1.15, 8, Vector3.Zero(), scene);
    camera.lowerRadiusLimit = 3;
    camera.upperRadiusLimit = 20;
    camera.upperBetaLimit = 1.45; // non scende sotto il terreno
    camera.attachControl(true);

    // Logica di gioco: una volta per passo fisso, prima della fisica.
    scene.onBeforeStepObservable.add(() => {
      const frame = input.poll();
      player.fixedUpdate(FIXED_DT, frame, cameraForward(camera));
      hud.update(FIXED_DT);
    });
    // La camera segue la capsula a ogni frame visualizzato.
    scene.onBeforeRenderObservable.add(() => camera.target.copyFrom(player.mesh.position));

    return new Game(engine, scene);
  }

  start(): void {
    this.engine.runRenderLoop(() => this.scene.render());
  }
}

/** Direzione in cui guarda la camera, sul piano orizzontale. */
function cameraForward(camera: ArcRotateCamera): Vector3 {
  const dir = camera.target.subtract(camera.position);
  dir.y = 0;
  return dir.lengthSquared() > 1e-6 ? dir.normalize() : new Vector3(0, 0, 1);
}
