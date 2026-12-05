import type { Scene } from "@babylonjs/core/scene";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import type { Surface } from "../world/conventions";
import type { Level } from "../world/level";

const SURFACE_COLORS: Record<Surface, Color3> = {
  metal: new Color3(0.2, 0.9, 1),
  concrete: new Color3(1, 0.6, 0.1),
  wood: new Color3(0.75, 0.45, 0.2),
};

/**
 * Vista di debug del livello: collisioni in wireframe verde, linee di grind
 * colorate per superficie (metallo azzurro, cemento arancio, legno marrone)
 * e freccia del punto di partenza.
 */
export class LevelDebugView {
  private readonly root: TransformNode;

  constructor(scene: Scene, level: Level) {
    this.root = new TransformNode("level-debug", scene);

    const wire = new StandardMaterial("debug-collider", scene);
    wire.wireframe = true;
    wire.emissiveColor = new Color3(0.2, 1, 0.3);
    wire.disableLighting = true;
    for (const { mesh } of level.colliders) {
      const copy = mesh.clone(`${mesh.name}-debug`, this.root, true);
      copy.isVisible = true;
      copy.material = wire;
      // Il clone non deve avere un corpo fisico: è solo grafica.
      copy.physicsBody = null;
    }

    for (const line of level.grindLines) {
      const points = line.closed ? [...line.points, line.points[0]] : line.points;
      const lines = MeshBuilder.CreateLines(`${line.name}-debug`, { points }, scene);
      lines.color = SURFACE_COLORS[line.surface];
      lines.parent = this.root;
      lines.isPickable = false;
    }

    const { position, forward } = level.spawn;
    const arrow = MeshBuilder.CreateLines(
      "spawn-debug",
      { points: [position.add(new Vector3(0, 0.05, 0)), position.add(forward).add(new Vector3(0, 0.05, 0))] },
      scene,
    );
    arrow.color = new Color3(1, 0.2, 0.8);
    arrow.parent = this.root;
  }

  get visible(): boolean {
    return this.root.isEnabled();
  }

  set visible(value: boolean) {
    this.root.setEnabled(value);
  }
}
