import { type Document, type Node, NodeIO, type Primitive } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { MeshoptDecoder, MeshoptEncoder } from "meshoptimizer";
import { roleOf } from "../../src/world/conventions.ts";
import { buildPolylines } from "../../src/world/polylines.ts";

/**
 * Ciò che di un luogo conta per la pattinata, letto dal suo GLB: collisioni, linee di grind e partenza,
 * in metri e coordinate mondo glTF. Serve a controllare che la grafica nuova non cambi il gioco.
 */

export type Point = readonly [x: number, y: number, z: number];

export interface GameplayCollider {
  name: string;
  surface: unknown;
  vertices: Point[];
  /** Triangoli, come indici in `vertices`. */
  faces: number[][];
}

export interface GameplayLine {
  name: string;
  surface: unknown;
  kind: unknown;
  closed: boolean;
  points: Point[];
}

export interface Gameplay {
  colliders: GameplayCollider[];
  grindLines: GameplayLine[];
  spawns: { name: string; position: Point; forward: Point }[];
}

/** Lettura e scrittura dei GLB della pipeline, compressione meshopt compresa. */
export async function createIO(): Promise<NodeIO> {
  await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
  return new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });
}

export function readGameplay(doc: Document): Gameplay {
  const gameplay: Gameplay = { colliders: [], grindLines: [], spawns: [] };
  for (const node of doc.getRoot().listNodes()) {
    const name = node.getName();
    const { surface, kind } = node.getExtras();
    const primitives = node.getMesh()?.listPrimitives() ?? [];
    switch (roleOf(name)) {
      case "collision":
        for (const primitive of primitives) gameplay.colliders.push({ name, surface, ...weld(node, primitive) });
        break;
      case "grind":
        for (const primitive of primitives) {
          const points = worldPoints(node, primitive);
          for (const line of buildPolylines(primitive.getIndices()!.getArray()!)) {
            gameplay.grindLines.push({ name, surface, kind, closed: line.closed, points: line.vertices.map((i) => points[i]) });
          }
        }
        break;
      case "spawn": {
        // come in src/world/level.ts: la direzione è l'asse Y locale
        const m = node.getWorldMatrix();
        gameplay.spawns.push({ name, position: [m[12], m[13], m[14]], forward: [m[4], m[5], m[6]] });
        break;
      }
    }
  }
  return gameplay;
}

function worldPoints(node: Node, primitive: Primitive): Point[] {
  const m = node.getWorldMatrix();
  const position = primitive.getAttribute("POSITION")!;
  return Array.from({ length: position.getCount() }, (_, i) => {
    const [x, y, z] = position.getElement(i, [0, 0, 0]);
    return [
      m[0] * x + m[4] * y + m[8] * z + m[12],
      m[1] * x + m[5] * y + m[9] * z + m[13],
      m[2] * x + m[6] * y + m[10] * z + m[14],
    ];
  });
}

/** Unisce i vertici allo stesso millimetro, che nel file sono ripetuti per ogni faccia. */
function weld(node: Node, primitive: Primitive): { vertices: Point[]; faces: number[][] } {
  const vertices: Point[] = [];
  const known = new Map<string, number>();
  const welded = worldPoints(node, primitive).map((p) => {
    const rounded = p.map((c) => Math.round(c * 1000) / 1000 + 0) as unknown as Point;
    const key = rounded.join();
    if (!known.has(key)) known.set(key, vertices.push(rounded) - 1);
    return known.get(key)!;
  });
  const indices = primitive.getIndices()!.getArray()!;
  const faces: number[][] = [];
  for (let i = 0; i < indices.length; i += 3) faces.push([welded[indices[i]], welded[indices[i + 1]], welded[indices[i + 2]]]);
  return { vertices, faces };
}
