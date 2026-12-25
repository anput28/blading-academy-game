import { describe, expect, it } from "vitest";
import { Document, Primitive } from "@gltf-transform/core";
import { validateDocument } from "./validate.ts";

/** Crea una mesh minimale con la modalità indicata (triangoli o spigoli). */
type Mode = Parameters<Primitive["setMode"]>[0];

function addMeshNode(doc: Document, name: string, mode: Mode, indices: number[], extras: Record<string, unknown> = {}) {
  const buffer = doc.getRoot().listBuffers()[0] ?? doc.createBuffer();
  const position = doc
    .createAccessor()
    .setType("VEC3")
    .setArray(new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0]))
    .setBuffer(buffer);
  const index = doc.createAccessor().setType("SCALAR").setArray(new Uint16Array(indices)).setBuffer(buffer);
  const prim = doc.createPrimitive().setMode(mode).setAttribute("POSITION", position).setIndices(index);
  const node = doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(prim)).setExtras(extras);
  doc.getRoot().listScenes()[0].addChild(node);
  return node;
}

function validLocation(): Document {
  const doc = new Document();
  doc.createScene("scene");
  addMeshNode(doc, "ground", Primitive.Mode.TRIANGLES, [0, 1, 2]);
  addMeshNode(doc, "COL_ground", Primitive.Mode.TRIANGLES, [0, 1, 2], { surface: "concrete" });
  addMeshNode(doc, "GRIND_rail", Primitive.Mode.LINES, [0, 1, 1, 2], { surface: "metal", kind: "rail" });
  doc.getRoot().listScenes()[0].addChild(doc.createNode("SPAWN_start"));
  return doc;
}

describe("validateDocument", () => {
  it("accetta un luogo che rispetta le convenzioni", () => {
    const result = validateDocument(validLocation(), { isLocation: true });
    expect(result.errors).toEqual([]);
    expect(result.triangles).toBe(2);
  });

  it("richiede collisioni e punto di partenza nei luoghi", () => {
    const doc = new Document();
    doc.createScene("scene");
    const { errors } = validateDocument(doc, { isLocation: true });
    expect(errors.join("\n")).toMatch(/nessuna collisione/);
    expect(errors.join("\n")).toMatch(/nessun punto di partenza/);
  });

  it("segnala grind senza surface, con facce o biforcati", () => {
    const doc = validLocation();
    addMeshNode(doc, "GRIND_nosurface", Primitive.Mode.LINES, [0, 1]);
    addMeshNode(doc, "GRIND_faces", Primitive.Mode.TRIANGLES, [0, 1, 2], { surface: "metal" });
    addMeshNode(doc, "GRIND_fork", Primitive.Mode.LINES, [0, 1, 0, 2, 0, 3], { surface: "metal" });
    const text = validateDocument(doc, { isLocation: true }).errors.join("\n");
    expect(text).toMatch(/"GRIND_nosurface": manca la proprietà surface/);
    expect(text).toMatch(/"GRIND_faces": .*solo spigoli/);
    expect(text).toMatch(/"GRIND_fork": la linea si biforca/);
  });

  it("segnala un valore di shadows non valido sulla grafica", () => {
    const doc = validLocation();
    addMeshNode(doc, "skyline", Primitive.Mode.TRIANGLES, [0, 1, 2], { shadows: "none" });
    addMeshNode(doc, "road", Primitive.Mode.TRIANGLES, [0, 1, 2], { shadows: "off" });
    expect(validateDocument(doc, { isLocation: true }).errors).toEqual(['"road": shadows "off" non valido (receive o none)']);
  });

  it("segnala prefissi sconosciuti e scala non applicata", () => {
    const doc = validLocation();
    addMeshNode(doc, "GRND_typo", Primitive.Mode.LINES, [0, 1]);
    addMeshNode(doc, "COL_scaled", Primitive.Mode.TRIANGLES, [0, 1, 2]).setScale([2, 1, 1]);
    const text = validateDocument(doc, { isLocation: true }).errors.join("\n");
    expect(text).toMatch(/prefisso sconosciuto GRND_/);
    expect(text).toMatch(/"COL_scaled": scala/);
  });
});
