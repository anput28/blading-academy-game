import { existsSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import type { Document } from "@gltf-transform/core";
import { GOLDEN_HOUR } from "../../src/view/goldenHour.ts";
import { roleOf } from "../../src/world/conventions.ts";
import { type Gameplay, type GameplayCollider, type Point, readGameplay } from "./gameplay.ts";
import { createIO } from "./io.ts";
import { countTriangles, externalImages, LOCATION_BUDGET } from "./validate.ts";

const ROOT = path.resolve(import.meta.dirname, "../..");
const FOLDER = path.join(ROOT, "public/assets/locations/tombstoned");

/** Il file pubblicato, quello che carica il gioco. */
const published = await (await createIO()).read(path.join(FOLDER, "tombstoned.glb"));

/** I dati su cui è tarata la pattinata, presi dal file pubblicato prima della grafica definitiva. */
const before: Gameplay = JSON.parse(readFileSync(path.join(import.meta.dirname, "tombstoned.gameplay.json"), "utf8"));

/** La compressione sposta i vertici di qualche millimetro. */
const TOLERANCE = 0.01;

const same = (a: Point, b: Point) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) <= TOLERANCE;
const sameLine = (a: readonly Point[], b: readonly Point[]) => a.length === b.length && a.every((p, i) => same(p, b[i]));
const byName = (a: { name: string }, b: { name: string }) => (a.name < b.name ? -1 : 1);

/** Quanti triangoli di `a` non esistono, con lo stesso verso, in `b`. */
function missingFaces(a: GameplayCollider, b: GameplayCollider): number {
  const triangles = b.faces.map((face) => face.map((i) => b.vertices[i]));
  return a.faces.filter((face) => {
    const [p, q, r] = face.map((i) => a.vertices[i]);
    return !triangles.some(([x, y, z]) => sameLine([p, q, r], [x, y, z]) || sameLine([p, q, r], [y, z, x]) || sameLine([p, q, r], [z, x, y]));
  }).length;
}

/** I colori dei vertici, come codici esadecimali (nel file sono lineari). */
function vertexColors(doc: Document): Set<string> {
  const encode = (c: number) => Math.round(255 * (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055));
  const colors = new Set<string>();
  for (const mesh of doc.getRoot().listMeshes()) {
    for (const primitive of mesh.listPrimitives()) {
      const color = primitive.getAttribute("COLOR_0");
      for (let i = 0; i < (color?.getCount() ?? 0); i++) {
        const [r, g, b] = color!.getElement(i, [0, 0, 0]).map(encode);
        colors.add(`#${[r, g, b].map((c) => c.toString(16).padStart(2, "0")).join("")}`.toUpperCase());
      }
    }
  }
  return colors;
}

describe("Tombstoned pubblicato", () => {
  const now = readGameplay(published);

  it("ha le stesse collisioni di prima", () => {
    const summary = (g: Gameplay) => g.colliders.map((c) => ({ name: c.name, surface: c.surface, faces: c.faces.length })).sort(byName);
    expect(summary(now)).toEqual(summary(before));
    const changed = before.colliders.filter((old) => {
      const current = now.colliders.find((c) => c.name === old.name)!;
      return missingFaces(old, current) + missingFaces(current, old) > 0;
    });
    expect(changed.map((c) => c.name)).toEqual([]);
  });

  it("ha le stesse linee di grind, con superficie e tipo", () => {
    expect(now.grindLines).toHaveLength(before.grindLines.length);
    const missing = before.grindLines.filter(
      (old) =>
        !now.grindLines.some(
          (line) =>
            line.name === old.name && line.surface === old.surface && line.kind === old.kind && line.closed === old.closed &&
            (sameLine(line.points, old.points) || sameLine([...line.points].reverse(), old.points)),
        ),
    );
    expect(missing.map((line) => line.name)).toEqual([]);
  });

  it("ha lo stesso punto di partenza", () => {
    expect(now.spawns.map((s) => s.name)).toEqual(before.spawns.map((s) => s.name));
    expect(same(now.spawns[0].position, before.spawns[0].position)).toBe(true);
    expect(same(now.spawns[0].forward, before.spawns[0].forward)).toBe(true);
  });

  it("resta nei limiti dei luoghi, con la grafica già unita in poche mesh", () => {
    const visuals = published.getRoot().listNodes().filter((node) => node.getMesh() && roleOf(node.getName()) === "visual");
    expect(visuals.length).toBeLessThanOrEqual(8);
    expect(countTriangles(published)).toBeLessThanOrEqual(LOCATION_BUDGET.maxTriangles);
    expect(statSync(path.join(FOLDER, "tombstoned.glb")).size).toBeLessThanOrEqual(LOCATION_BUDGET.maxFileBytes);
  });

  it("prende graffiti e rete da immagini a parte, che esistono", () => {
    const images = externalImages(published);
    expect(images.sort()).toEqual(["graffiti.png", "rete.png"]);
    for (const image of images) expect(existsSync(path.join(FOLDER, image)), image).toBe(true);
    expect(published.getRoot().listTextures()).toEqual([]);
  });

  it("ha il piano dei ledge nel colore che il gioco tiene chiaro anche in ombra", () => {
    expect([...vertexColors(published)]).toContain(GOLDEN_HOUR.ledgeTop);
  });
});
