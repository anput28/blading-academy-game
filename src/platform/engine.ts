import { Engine } from "@babylonjs/core/Engines/engine";
import { MAX_STEPS_PER_FRAME } from "../core/config";

/**
 * Crea l'engine Babylon in modalità "deterministic lockstep": Babylon accumula
 * il tempo reale e lo consuma a passi fissi, notificando `scene.onBeforeStepObservable`
 * a ogni passo. È lì che gira la logica di gioco (vedi ADR 0001).
 */
export function createEngine(canvas: HTMLCanvasElement): Engine {
  const engine = new Engine(canvas, true, {
    deterministicLockstep: true,
    lockstepMaxSteps: MAX_STEPS_PER_FRAME,
    adaptToDeviceRatio: true,
  });
  window.addEventListener("resize", () => engine.resize());
  return engine;
}
