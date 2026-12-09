import type { Scene } from "@babylonjs/core/scene";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { HemisphericLight } from "@babylonjs/core/Lights/hemisphericLight";
import { DirectionalLight } from "@babylonjs/core/Lights/directionalLight";

/** Cielo e luci: gestiti dal gioco, non esportati da Blender (ADR 0004). */
export function setupEnvironment(scene: Scene): void {
  scene.clearColor.set(0.55, 0.7, 0.85, 1);
  const sky = new HemisphericLight("sky", new Vector3(0, 1, 0), scene);
  sky.intensity = 0.7;
  // Luce riflessa dal suolo: senza, ciò che guarda in basso (es. il sotto di un ponte) è nero.
  sky.groundColor.set(0.5, 0.49, 0.46);
  const sun = new DirectionalLight("sun", new Vector3(-0.5, -1, -0.3), scene);
  sun.intensity = 0.8;
}
