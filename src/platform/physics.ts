import HavokPhysics from "@babylonjs/havok";
import havokWasmUrl from "@babylonjs/havok/lib/esm/HavokPhysics.wasm?url";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { HavokPlugin } from "@babylonjs/core/Physics/v2/Plugins/havokPlugin";
import type { Scene } from "@babylonjs/core/scene";
import "@babylonjs/core/Physics/joinedPhysicsEngineComponent";
import { FIXED_DT, GRAVITY_ACCELERATION } from "../core/config";

const GRAVITY = new Vector3(0, -GRAVITY_ACCELERATION, 0);

/** Carica il modulo WebAssembly di Havok e abilita la fisica sulla scena a passo fisso. */
export async function enablePhysics(scene: Scene): Promise<HavokPlugin> {
  const havok = await HavokPhysics({ locateFile: () => havokWasmUrl });
  const plugin = new HavokPlugin(true, havok);
  scene.enablePhysics(GRAVITY, plugin);
  scene.getPhysicsEngine()?.setTimeStep(FIXED_DT);
  return plugin;
}
