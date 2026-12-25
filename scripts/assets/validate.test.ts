import { describe, expect, it } from "vitest";
import { Document, Primitive } from "@gltf-transform/core";
import { CLIPS } from "../../src/view/characterAnimation.ts";
import { RAGDOLL_BONES } from "../../src/view/ragdollBones.ts";
import { fileSizeError, validateDocument } from "./validate.ts";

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
    const result = validateDocument(validLocation(), "location");
    expect(result.errors).toEqual([]);
    expect(result.triangles).toBe(2);
  });

  it("richiede collisioni e punto di partenza nei luoghi", () => {
    const doc = new Document();
    doc.createScene("scene");
    const { errors } = validateDocument(doc, "location");
    expect(errors.join("\n")).toMatch(/nessuna collisione/);
    expect(errors.join("\n")).toMatch(/nessun punto di partenza/);
  });

  it("segnala grind senza surface, con facce o biforcati", () => {
    const doc = validLocation();
    addMeshNode(doc, "GRIND_nosurface", Primitive.Mode.LINES, [0, 1]);
    addMeshNode(doc, "GRIND_faces", Primitive.Mode.TRIANGLES, [0, 1, 2], { surface: "metal" });
    addMeshNode(doc, "GRIND_fork", Primitive.Mode.LINES, [0, 1, 0, 2, 0, 3], { surface: "metal" });
    const text = validateDocument(doc, "location").errors.join("\n");
    expect(text).toMatch(/"GRIND_nosurface": manca la proprietà surface/);
    expect(text).toMatch(/"GRIND_faces": .*solo spigoli/);
    expect(text).toMatch(/"GRIND_fork": la linea si biforca/);
  });

  it("segnala un valore di shadows non valido sulla grafica", () => {
    const doc = validLocation();
    addMeshNode(doc, "skyline", Primitive.Mode.TRIANGLES, [0, 1, 2], { shadows: "none" });
    addMeshNode(doc, "road", Primitive.Mode.TRIANGLES, [0, 1, 2], { shadows: "off" });
    expect(validateDocument(doc, "location").errors).toEqual(['"road": shadows "off" non valido (receive o none)']);
  });

  it("segnala prefissi sconosciuti e scala non applicata", () => {
    const doc = validLocation();
    addMeshNode(doc, "GRND_typo", Primitive.Mode.LINES, [0, 1]);
    addMeshNode(doc, "COL_scaled", Primitive.Mode.TRIANGLES, [0, 1, 2]).setScale([2, 1, 1]);
    const text = validateDocument(doc, "location").errors.join("\n");
    expect(text).toMatch(/prefisso sconosciuto GRND_/);
    expect(text).toMatch(/"COL_scaled": scala/);
  });
});

/** Personaggio minimo: una mesh con lo scheletro e le animazioni indicate. */
function character({ bones = RAGDOLL_BONES as readonly string[], clips = CLIPS as readonly string[], triangles = 1 } = {}): Document {
  const doc = new Document();
  doc.createScene("scene");
  const body = addMeshNode(doc, "angelo", Primitive.Mode.TRIANGLES, Array.from({ length: triangles }, () => [0, 1, 2]).flat());
  const skin = doc.createSkin("scheletro");
  for (const bone of bones) skin.addJoint(doc.createNode(bone));
  body.setSkin(skin);
  const buffer = doc.getRoot().listBuffers()[0];
  for (const clip of clips) {
    const input = doc.createAccessor().setType("SCALAR").setArray(new Float32Array([0, 1])).setBuffer(buffer);
    const output = doc.createAccessor().setType("VEC4").setArray(new Float32Array([0, 0, 0, 1, 0, 0, 0, 1])).setBuffer(buffer);
    const sampler = doc.createAnimationSampler().setInput(input).setOutput(output);
    const channel = doc.createAnimationChannel().setTargetNode(skin.listJoints()[0] ?? body).setTargetPath("rotation").setSampler(sampler);
    doc.createAnimation(clip).addSampler(sampler).addChannel(channel);
  }
  return doc;
}

describe("validateDocument sui personaggi", () => {
  it("accetta un personaggio con ossa e animazioni, senza chiedergli collisioni o partenza", () => {
    expect(validateDocument(character(), "character").errors).toEqual([]);
  });

  it("segnala le ossa che mancano al corpo inerte", () => {
    const bones = RAGDOLL_BONES.filter((bone) => bone !== "calf_l" && bone !== "neck_01");
    const { errors } = validateDocument(character({ bones }), "character");
    expect(errors).toHaveLength(1);
    expect(errors[0]).toMatch(/ossa mancanti.*neck_01.*calf_l/);
  });

  it("non conta come osso un nodo fuori dallo scheletro", () => {
    const doc = character({ bones: RAGDOLL_BONES.filter((bone) => bone !== "head") });
    doc.createNode("head");
    expect(validateDocument(doc, "character").errors.join()).toMatch(/ossa mancanti.*head/);
  });

  it("segnala le animazioni usate dal gioco che mancano o sono vuote", () => {
    const doc = character({ clips: CLIPS.filter((clip) => clip !== "soul" && clip !== "push") });
    doc.createAnimation("push");
    const { errors } = validateDocument(doc, "character");
    expect(errors).toHaveLength(1);
    expect(errors[0]).toMatch(/animazioni mancanti.*push.*soul/);
  });

  it("segnala oltre 40.000 triangoli", () => {
    expect(validateDocument(character({ triangles: 40_000 }), "character").errors).toEqual([]);
    expect(validateDocument(character({ triangles: 40_001 }), "character").errors.join()).toMatch(/40001 triangoli: oltre il limite di 40000/);
  });
});

describe("fileSizeError", () => {
  const MB = 1024 * 1024;

  it("ferma i personaggi oltre 2 MB e i luoghi oltre 15 MB", () => {
    expect(fileSizeError(2 * MB, "character")).toBeNull();
    expect(fileSizeError(2 * MB + 1, "character")).toMatch(/limite di 2/);
    expect(fileSizeError(15 * MB, "location")).toBeNull();
    expect(fileSizeError(15 * MB + 1, "location")).toMatch(/limite di 15/);
  });

  it("non limita gli altri asset", () => {
    expect(fileSizeError(50 * MB, "other")).toBeNull();
  });
});
