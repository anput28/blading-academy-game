import type { Engine } from "@babylonjs/core/Engines/engine";
import type { Scene } from "@babylonjs/core/scene";
import type { InputFrame } from "./actions";
import { FIXED_DT } from "./config";
import type { GameModule } from "./module";

/** Fonte delle azioni astratte, letta una volta per passo di simulazione. */
export interface InputSource {
  poll(): InputFrame;
}

/**
 * Ciclo di gioco (ADR 0001, ADR 0006): chiama i moduli registrati, nell'ordine di
 * registrazione, a ogni passo fisso (`step`, prima della fisica) e a ogni frame (`render`).
 */
export class GameLoop {
  private readonly modules: GameModule[] = [];

  constructor(
    private readonly engine: Engine,
    private readonly scene: Scene,
    private readonly input: InputSource,
  ) {}

  add<M extends GameModule>(module: M): M {
    this.modules.push(module);
    return module;
  }

  start(): void {
    this.scene.onBeforeStepObservable.add(() => {
      const input = this.input.poll();
      for (const module of this.modules) module.step?.(FIXED_DT, input);
    });
    this.scene.onBeforeRenderObservable.add(() => {
      const dt = this.engine.getDeltaTime() / 1000;
      for (const module of this.modules) module.render?.(dt);
    });
    this.engine.runRenderLoop(() => this.scene.render());
  }
}
