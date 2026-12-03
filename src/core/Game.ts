import type { Engine } from "@babylonjs/core/Engines/engine";
import { Scene } from "@babylonjs/core/scene";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { ArcRotateCamera } from "@babylonjs/core/Cameras/arcRotateCamera";
import { InputManager } from "../input/InputManager";
import { PlaceholderMover } from "../skater/placeholderMover";
import { DebugHud } from "../ui/debugHud";
import { setupEnvironment } from "../world/environment";
import { type Level, loadLevel } from "../world/level";
import { LevelDebugView } from "../world/levelDebug";
import { FIXED_DT } from "./config";
import { enablePhysics } from "./physics";

/** Luogo caricato all'avvio (fase 1: skatepark di prova). */
const LEVEL_URL = `${import.meta.env.BASE_URL}assets/locations/test-park/test-park.glb`;

/** Assembla scena, fisica, input e oggetti di gioco, e collega la logica al passo fisso. */
export class Game {
  private constructor(
    readonly engine: Engine,
    readonly scene: Scene,
    readonly level: Level,
    readonly levelDebug: LevelDebugView,
  ) {}

  static async create(engine: Engine, hudElement: HTMLElement): Promise<Game> {
    const scene = new Scene(engine);
    await enablePhysics(scene);
    setupEnvironment(scene);
    const level = await loadLevel(scene, LEVEL_URL);

    const levelDebug = new LevelDebugView(scene, level);
    levelDebug.visible = import.meta.env.DEV;
    window.addEventListener("keydown", (e) => {
      if (e.code === "F3") levelDebug.visible = !levelDebug.visible;
    });

    const input = new InputManager();
    const player = new PlaceholderMover(scene, level.spawn);
    const hud = new DebugHud(hudElement, engine, input);

    // Camera alle spalle dello skater, rivolta come il punto di partenza.
    const behind = level.spawn.forward.scale(-1);
    const camera = new ArcRotateCamera("camera", Math.atan2(behind.z, behind.x), 1.15, 8, player.mesh.position.clone(), scene);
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

    return new Game(engine, scene, level, levelDebug);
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
