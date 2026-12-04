import type { Engine } from "@babylonjs/core/Engines/engine";
import { Scene } from "@babylonjs/core/scene";
import type { HavokPlugin } from "@babylonjs/core/Physics/v2/Plugins/havokPlugin";
import { InputManager } from "../input/InputManager";
import { HavokCollisionWorld } from "../skater/havokCollisionWorld";
import { SkaterController } from "../skater/SkaterController";
import { SkaterView } from "../skater/SkaterView";
import { createDefaultTuning, type SkatingTuning } from "../skater/tuning";
import { DebugHud } from "../ui/debugHud";
import { TuningPanel } from "../ui/tuningPanel";
import { setupEnvironment } from "../world/environment";
import { type Level, loadLevel } from "../world/level";
import { LevelDebugView } from "../world/levelDebug";
import { FIXED_DT } from "./config";
import { FollowCamera } from "./FollowCamera";
import { enablePhysics } from "./physics";

/** Luogo caricato all'avvio (fase 1: skatepark di prova). */
const LEVEL_URL = `${import.meta.env.BASE_URL}assets/locations/test-park/test-park.glb`;

/** Assembla scena, fisica, input e oggetti di gioco, e collega la logica al passo fisso. */
export class Game {
  private constructor(
    readonly engine: Engine,
    readonly scene: Scene,
    readonly level: Level,
    readonly skater: SkaterController,
    readonly tuning: SkatingTuning,
  ) {}

  static async create(engine: Engine, hudElement: HTMLElement): Promise<Game> {
    const scene = new Scene(engine);
    const plugin: HavokPlugin = await enablePhysics(scene);
    setupEnvironment(scene);
    const level = await loadLevel(scene, LEVEL_URL);

    const levelDebug = new LevelDebugView(scene, level);
    levelDebug.visible = import.meta.env.DEV;

    const tuning = createDefaultTuning();
    const input = new InputManager();
    const skater = new SkaterController(new HavokCollisionWorld(scene, plugin), tuning, level.spawn);
    const view = new SkaterView(scene, skater);
    const followCamera = new FollowCamera(scene, skater, tuning.camera);
    scene.activeCamera = followCamera.camera;
    new TuningPanel(tuning);

    const hud = new DebugHud(hudElement, engine, input, () => [
      `Stato: ${skater.state}${skater.fakie ? " (fakie)" : ""}`,
      `Velocità: ${(skater.speed * 3.6).toFixed(1)} km/h`,
    ]);

    window.addEventListener("keydown", (e) => {
      if (e.code === "F3") levelDebug.visible = !levelDebug.visible;
      if (e.code === "KeyR") skater.respawn();
    });

    // Logica di gioco: una volta per passo fisso, prima della fisica.
    scene.onBeforeStepObservable.add(() => {
      skater.step(FIXED_DT, input.poll());
      hud.update(FIXED_DT);
    });
    // Grafica e camera: a ogni frame visualizzato.
    scene.onBeforeRenderObservable.add(() => {
      view.update();
      followCamera.update(engine.getDeltaTime() / 1000);
    });

    return new Game(engine, scene, level, skater, tuning);
  }

  start(): void {
    this.engine.runRenderLoop(() => this.scene.render());
  }
}
