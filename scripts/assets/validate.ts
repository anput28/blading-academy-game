import { type Document, type Mesh, Primitive } from "@gltf-transform/core";
import { PREFIXES, isGrindKind, isSurface, roleOf, unknownPrefix } from "../../src/world/conventions.ts";
import { BranchingPolylineError, buildPolylines } from "../../src/world/polylines.ts";

/** Limiti di peso per i luoghi (vedi "Paletti" nel GDD: il gioco non deve laggare). */
export const LOCATION_BUDGET = {
  maxTriangles: 500_000,
  maxFileBytes: 15 * 1024 * 1024,
};

export interface ValidationResult {
  errors: string[];
  triangles: number;
}

export interface ValidationOptions {
  /** I luoghi devono avere almeno una collisione e un punto di partenza. */
  isLocation: boolean;
}

const SCALE_TOLERANCE = 1e-3;

/** Controlla che un documento glTF rispetti le convenzioni dell'ADR 0004. */
export function validateDocument(doc: Document, options: ValidationOptions): ValidationResult {
  const errors: string[] = [];
  const triangles = countTriangles(doc);
  let collisions = 0;
  let spawns = 0;

  for (const node of doc.getRoot().listNodes()) {
    const name = node.getName();
    const mesh = node.getMesh();
    const extras = node.getExtras() as Record<string, unknown>;
    const where = `"${name}"`;

    const bad = unknownPrefix(name);
    if (bad) errors.push(`${where}: prefisso sconosciuto ${bad} (validi: ${Object.values(PREFIXES).join(", ")})`);

    const role = roleOf(name);

    if (role === "collision" || role === "grind") {
      const scale = node.getScale();
      if (scale.some((s) => Math.abs(s - 1) > SCALE_TOLERANCE)) {
        errors.push(`${where}: scala [${scale.map((s) => s.toFixed(3)).join(", ")}] non applicata (in Blender: Ctrl+A → Scale)`);
      }
    }

    switch (role) {
      case "collision":
        collisions++;
        if (!mesh) errors.push(`${where}: una collisione deve essere una mesh`);
        else if (!allPrimitives(mesh, Primitive.Mode.TRIANGLES)) errors.push(`${where}: una collisione deve avere solo facce`);
        if (extras.surface !== undefined && !isSurface(extras.surface)) {
          errors.push(`${where}: surface "${String(extras.surface)}" non valida`);
        }
        break;

      case "grind":
        if (!mesh) {
          errors.push(`${where}: una linea di grind deve essere una mesh di soli spigoli`);
          break;
        }
        if (!allPrimitives(mesh, Primitive.Mode.LINES)) {
          errors.push(`${where}: una linea di grind deve avere solo spigoli, senza facce`);
        } else {
          for (const prim of mesh.listPrimitives()) {
            const indices = prim.getIndices()?.getArray();
            if (!indices) {
              errors.push(`${where}: spigoli senza indici`);
              continue;
            }
            try {
              buildPolylines(indices);
            } catch (e) {
              if (e instanceof BranchingPolylineError) errors.push(`${where}: ${e.message}`);
              else throw e;
            }
          }
        }
        if (!isSurface(extras.surface)) {
          errors.push(`${where}: manca la proprietà surface (concrete, metal o wood)`);
        }
        if (extras.kind !== undefined && !isGrindKind(extras.kind)) {
          errors.push(`${where}: kind "${String(extras.kind)}" non valido (rail, ledge o coping)`);
        }
        break;

      case "spawn":
        spawns++;
        if (mesh) errors.push(`${where}: un punto di partenza deve essere un Empty, non una mesh`);
        break;

      case "visual":
        if (extras.shadows !== undefined && extras.shadows !== "receive" && extras.shadows !== "none") {
          errors.push(`${where}: shadows "${String(extras.shadows)}" non valido (receive o none)`);
        }
        break;
    }
  }

  if (options.isLocation) {
    if (collisions === 0) errors.push(`nessuna collisione (${PREFIXES.collision}): lo skater cadrebbe nel vuoto`);
    if (spawns === 0) errors.push(`nessun punto di partenza (${PREFIXES.spawn})`);
    if (triangles > LOCATION_BUDGET.maxTriangles) {
      errors.push(`${triangles} triangoli: oltre il limite di ${LOCATION_BUDGET.maxTriangles}`);
    }
  }

  return { errors, triangles };
}

/** Triangoli di tutte le mesh del file, collisioni comprese. */
export function countTriangles(doc: Document): number {
  return doc.getRoot().listNodes().reduce((total, node) => total + meshTriangles(node.getMesh()), 0);
}

/**
 * Immagini separate dalla geometria: il file 3D ne porta solo il nome, nella proprietà `image` del
 * materiale, e il gioco le carica dalla cartella del luogo (ADR 0004).
 */
export function externalImages(doc: Document): string[] {
  const images = doc.getRoot().listMaterials().map((material) => material.getExtras().image);
  return [...new Set(images.filter((image): image is string => typeof image === "string"))];
}

function allPrimitives(mesh: Mesh, mode: number): boolean {
  return mesh.listPrimitives().every((p) => p.getMode() === mode);
}

function meshTriangles(mesh: Mesh | null): number {
  let total = 0;
  for (const prim of mesh?.listPrimitives() ?? []) {
    if (prim.getMode() !== Primitive.Mode.TRIANGLES) continue;
    const count = prim.getIndices()?.getCount() ?? prim.getAttribute("POSITION")?.getCount() ?? 0;
    total += count / 3;
  }
  return total;
}
