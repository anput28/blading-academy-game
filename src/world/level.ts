import type { Scene } from "@babylonjs/core/scene";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { VertexBuffer } from "@babylonjs/core/Buffers/buffer";
import type { AbstractMesh } from "@babylonjs/core/Meshes/abstractMesh";
import { Mesh } from "@babylonjs/core/Meshes/mesh";
import type { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import { ImportMeshAsync } from "@babylonjs/core/Loading/sceneLoader";
import { PBRMaterial } from "@babylonjs/core/Materials/PBR/pbrMaterial";
import { Texture } from "@babylonjs/core/Materials/Textures/texture";
import { PhysicsAggregate } from "@babylonjs/core/Physics/v2/physicsAggregate";
import { PhysicsShapeType } from "@babylonjs/core/Physics/v2/IPhysicsEnginePlugin";
import { type GrindKind, type Surface, isGrindKind, isSurface, roleOf } from "./conventions";
import { buildPolylines } from "./polylines";

/** Una linea su cui si può grindare, in coordinate mondo. */
export interface GrindLine {
  name: string;
  surface: Surface;
  kind: GrindKind | null;
  points: Vector3[];
  closed: boolean;
}

export interface Collider {
  mesh: Mesh;
  surface: Surface | null;
}

export interface Spawn {
  position: Vector3;
  /** Direzione verso cui guarda lo skater alla partenza (orizzontale, normalizzata). */
  forward: Vector3;
}

export interface Level {
  /** Mesh grafiche, da vestire con i materiali dello stile. */
  visuals: Mesh[];
  colliders: Collider[];
  grindLines: GrindLine[];
  spawn: Spawn;
}

/**
 * Carica un luogo da GLB e lo interpreta secondo le convenzioni dell'ADR 0004:
 * geometria visibile così com'è (con le immagini esterne indicate dai materiali), COL_ → corpi fisici statici invisibili,
 * GRIND_ → linee di grind, SPAWN_ → punto di partenza.
 */
export async function loadLevel(scene: Scene, url: string): Promise<Level> {
  const result = await ImportMeshAsync(url, scene);
  const nodes: TransformNode[] = [...result.meshes, ...result.transformNodes];

  const level: Level = { visuals: [], colliders: [], grindLines: [], spawn: { position: Vector3.Zero(), forward: new Vector3(0, 0, 1) } };
  let spawnFound = false;

  for (const node of nodes) {
    const role = roleOf(node.name);
    if (role === "visual") {
      if (node instanceof Mesh && node.getTotalVertices() > 0) {
        node.isPickable = false;
        node.freezeWorldMatrix();
        level.visuals.push(node);
      }
      continue;
    }
    node.computeWorldMatrix(true);
    const extras = (node.metadata?.gltf?.extras ?? {}) as Record<string, unknown>;

    switch (role) {
      case "collision":
        for (const mesh of meshesOf(node)) {
          level.colliders.push({ mesh: makeStaticCollider(mesh, scene), surface: isSurface(extras.surface) ? extras.surface : null });
        }
        break;

      case "grind":
        if (!isSurface(extras.surface)) {
          console.warn(`[level] ${node.name}: surface mancante, linea ignorata`);
          break;
        }
        for (const mesh of meshesOf(node)) {
          mesh.isVisible = false;
          mesh.isPickable = false;
          for (const line of extractPolylines(mesh)) {
            level.grindLines.push({
              name: node.name,
              surface: extras.surface,
              kind: isGrindKind(extras.kind) ? extras.kind : null,
              ...line,
            });
          }
        }
        break;

      case "spawn": {
        // La freccia dell'Empty in Blender (asse Z locale) diventa l'asse Y locale in glTF.
        const forward = node.getDirection(Vector3.Up());
        forward.y = 0;
        level.spawn = {
          position: node.getAbsolutePosition().clone(),
          forward: forward.lengthSquared() > 1e-6 ? forward.normalize() : new Vector3(0, 0, 1),
        };
        spawnFound = true;
        break;
      }
    }
  }

  loadExternalImages(scene, level.visuals, url.slice(0, url.lastIndexOf("/") + 1));

  if (!spawnFound) console.warn("[level] nessun SPAWN_: partenza nell'origine");
  return level;
}

/**
 * Immagini separate dalla geometria (ADR 0004): il materiale ne porta il nome nella proprietà `image`
 * e il file sta accanto al GLB. Così si cambiano sostituendo il file, senza rigenerare il luogo.
 */
function loadExternalImages(scene: Scene, visuals: readonly Mesh[], folder: string): void {
  for (const material of new Set(visuals.map((mesh) => mesh.material))) {
    const image: unknown = material?.metadata?.gltf?.extras?.image;
    if (!(material instanceof PBRMaterial) || typeof image !== "string") continue;
    const texture = new Texture(folder + image, scene, {
      invertY: false, // come nelle texture glTF: v parte dall'alto
      onError: (message) => console.error(`[level] immagine ${image} non caricata: ${message ?? "errore sconosciuto"}`),
    });
    texture.anisotropicFilteringLevel = 8;
    material.albedoTexture = texture;
  }
}

/** Le mesh di un nodo: il nodo stesso, oppure i figli se la mesh ha più primitive. */
function meshesOf(node: TransformNode): Mesh[] {
  if (node instanceof Mesh && node.getTotalVertices() > 0) return [node];
  return node.getChildMeshes(true).filter((m: AbstractMesh): m is Mesh => m instanceof Mesh);
}

/**
 * Porta la mesh in coordinate mondo (il loader glTF aggiunge un nodo radice che
 * converte gli assi) e ne crea un corpo fisico statico invisibile.
 */
function makeStaticCollider(mesh: Mesh, scene: Scene): Mesh {
  mesh.setParent(null);
  mesh.bakeCurrentTransformIntoVertices();
  mesh.isVisible = false;
  mesh.isPickable = false;
  new PhysicsAggregate(mesh, PhysicsShapeType.MESH, { mass: 0 }, scene);
  return mesh;
}

function extractPolylines(mesh: Mesh): { points: Vector3[]; closed: boolean }[] {
  const positions = mesh.getVerticesData(VertexBuffer.PositionKind);
  const indices = mesh.getIndices();
  if (!positions || !indices) return [];
  const world = mesh.getWorldMatrix();
  return buildPolylines(indices).map((line) => ({
    closed: line.closed,
    points: line.vertices.map((i) => Vector3.TransformCoordinates(Vector3.FromArray(positions, i * 3), world)),
  }));
}
