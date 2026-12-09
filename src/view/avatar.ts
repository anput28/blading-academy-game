import type { Scene } from "@babylonjs/core/scene";
import type { AnimationGroup } from "@babylonjs/core/Animations/animationGroup";
import { ImportMeshAsync } from "@babylonjs/core/Loading/sceneLoader";
import type { TransformNode } from "@babylonjs/core/Meshes/transformNode";

/** Un personaggio caricato da GLB (ADR 0009): la radice da agganciare allo skater e le sue azioni. */
export interface Avatar {
  root: TransformNode;
  animations: Map<string, AnimationGroup>;
}

/**
 * Carica un personaggio esportato da scripts/blender/build_avatar.py. Il GLB guarda verso +Z
 * con i piedi a y = 0, come la vista dello skater; le azioni di Blender diventano gruppi di
 * animazione, fermi finché la vista non ne avvia uno.
 */
export async function loadAvatar(scene: Scene, url: string): Promise<Avatar> {
  const result = await ImportMeshAsync(url, scene);
  const root = result.meshes[0]; // "__root__": converte gli assi del glTF in quelli di Babylon
  root.name = "avatar";
  for (const mesh of result.meshes) mesh.isPickable = false;
  const animations = new Map<string, AnimationGroup>();
  for (const group of result.animationGroups) {
    group.stop();
    animations.set(group.name, group);
  }
  return { root, animations };
}
