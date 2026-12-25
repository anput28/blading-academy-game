import { statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { createIO } from "./io.ts";
import { fileSizeError, validateDocument } from "./validate.ts";

/** Il file pubblicato, quello che carica il gioco. */
const FILE = path.resolve(import.meta.dirname, "../../public/assets/characters/angelo/angelo.glb");
const published = await (await createIO()).read(FILE);

describe("Angelo pubblicato", () => {
  it("supera il controllo dei personaggi", () => {
    expect(validateDocument(published, "character").errors).toEqual([]);
    expect(fileSizeError(statSync(FILE).size, "character")).toBeNull();
  });

  it("è a tinte unite: nessuna immagine, un solo materiale con i colori nei vertici", () => {
    expect(published.getRoot().listTextures()).toEqual([]);
    expect(published.getRoot().listMaterials()).toHaveLength(1);
    const primitives = published.getRoot().listMeshes().flatMap((mesh) => mesh.listPrimitives());
    expect(primitives.every((primitive) => primitive.getAttribute("COLOR_0") !== null)).toBe(true);
  });
});
