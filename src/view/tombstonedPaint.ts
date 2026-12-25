import type { Scene } from "@babylonjs/core/scene";
import { VertexBuffer } from "@babylonjs/core/Buffers/buffer";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { DynamicTexture } from "@babylonjs/core/Materials/Textures/dynamicTexture";
import { Texture } from "@babylonjs/core/Materials/Textures/texture";
import { Mesh } from "@babylonjs/core/Meshes/mesh";
import { VertexData } from "@babylonjs/core/Meshes/mesh.vertexData";
import type { Environment } from "./environment";
import { GOLDEN_HOUR } from "./goldenHour";
import { ATLAS, paintMurals, type Region, REGIONS } from "./murals";

/**
 * Provvisorio, dal prototipo dello stile: ricolora il Tombstoned a ogni avvio. Si toglie quando lo
 * script di Blender produce la grafica finita. Unisce le mesh grafiche in poche mesh con i colori
 * nei vertici e aggiunge i graffiti. Collisioni e linee di grind non si toccano.
 */

/** Scala del mondo in build_tombstoned.py. Coordinate "del progetto": bx = -x/S, by = -z/S, bz = y/S. */
const S = 1.5;
const FAR = new Set(["tomb", "building_white", "building_pink", "building_beige"]);
const GROUND = new Set(["slab", "asphalt", "gravel", "bricks", "sidewalk", "dirt", "court"]);
const LIPS = [1.6, 1.0, 1.3];

/** Colori dei materiali della scena, per nome (build_tombstoned.py). */
const COLORS: Readonly<Record<string, string>> = {
  slab: "#DCC3A2", ramp: "#F0DBBB", ledge: "#E2C6A8", metal: "#6A5A78", fence_post: "#6E5872", bin: "#5B4660", tire: "#3B2E44",
  court: "#C98468", hoop: "#6A5A78", asphalt: "#A98A94", gravel: "#D6B79C", bricks: "#C98F78", sidewalk: "#D2B3A2", dirt: "#C79A74",
  wall: "#EBCDB0", tomb: "#E9CFBA", cypress: "#4F6156", trunk: "#5A4150", building_white: "#EBCBB4", building_pink: "#E2A48E",
  building_beige: "#E0B78F", bridge: "#B99DAE", bridge_steel: "#9C82A0", barrier: "#E0714F", pier: "#D9B9AA", glass: "#5F5678",
  car_white: "#EAD8C8", car_grey: "#A98BA0", car_dark: "#5A4A68", car_blue: "#A98BA0", car_red: "#EAD8C8", fence: "#7A6078",
};
const COPING = "#FF5A2C";
const FENCE_ALPHA = 0.5;

interface Tri {
  bx: number;
  by: number;
  bz: number;
  nx: number;
  ny: number;
  nz: number;
}

// --- Colori e graffiti del park ------------------------------------------------------

function colorOf(material: string, t: Tri): string {
  if (material === "metal" && LIPS.some((h) => Math.abs(t.bz - h) < 0.032)) return COPING;
  if (material === "ledge" && t.nz > 0.6 && t.by > 12 && Math.abs(t.bx) < 11.5) return GOLDEN_HOUR.ledgeTop;
  return COLORS[material] ?? "#FF00FF"; // magenta: un materiale nuovo senza colore si deve notare
}

/** Riquadri dipinti: quali triangoli ricoprono e come il punto (bx, by, bz) cade sull'immagine (0..1). */
const PAINTED: { region: Region; material: string; test: (t: Tri) => boolean; uv: (bx: number, by: number, bz: number) => [number, number] }[] = [
  { region: "spalla", material: "wall", test: (t) => t.ny < -0.9 && t.by > 44 && t.by < 48 && Math.abs(t.bx) < 15.6, uv: (x, _y, z) => [(x + 15.5) / 31, z / 8.6] },
  { region: "parete", material: "ramp", test: (t) => t.by > 34.3 && t.by < 36.6 && t.ny < -0.3 && t.nz > 0.1, uv: (x, y) => [(x + 11) / 22, (y - 34.4) / 2.1] },
  { region: "funboxFronte", material: "ramp", test: (t) => t.by < 24 && t.by > 15 && t.bx < 0 && t.bx > -7.6 && t.ny < -0.1 && t.nz > 0.5, uv: (x, y) => [(x + 7.5) / 6, (y - 18.58) / 2.5] },
  { region: "funboxLato", material: "ramp", test: (t) => t.bx < 0 && t.bx > -5 && t.nx > 0.1 && t.nz > 0.5 && t.by > 15 && t.by < 32, uv: (x, y) => [(y - 18.58) / 9, (-1.5 - x) / 2.5] },
  { region: "mini", material: "ramp", test: (t) => t.bx > 4.45 && t.by > 12 && t.by < 34 && t.ny < -0.1 && Math.abs(t.nx) < 0.05 && t.nz > 0.05, uv: (x, _y, z) => [(x - 4.5) / 6, z / 1.0] },
  { region: "ingresso", material: "ramp", test: (t) => Math.abs(t.bx) > 5.9 && t.by < 12 && t.ny > 0.1 && Math.abs(t.nx) < 0.05 && t.nz > 0.05, uv: (x, _y, z) => [(11 - Math.abs(x)) / 5, z / 1.6] },
  { region: "pila", material: "pier", test: (t) => Math.abs(t.nz) < 0.1 && t.by > -10, uv: (x, _y, z) => [(Math.abs(x) - 5.6) / 1.8, z / 6.2] },
];

function regionBackground(region: Region): string {
  if (region === "spalla") return COLORS.wall;
  if (region === "pila") return COLORS.pier;
  return COLORS.ramp;
}

function atlasUv(region: Region, u: number, w: number): [number, number] {
  const [x, y, width, height] = REGIONS[region];
  const cl = (k: number) => Math.min(1, Math.max(0, k));
  return [(x + cl(u) * width) / ATLAS, 1 - (y + (1 - cl(w)) * height) / ATLAS];
}

// --- Unione delle mesh ----------------------------------------------------------------

class Batch {
  readonly positions: number[] = [];
  readonly normals: number[] = [];
  readonly colors: number[] = [];
  readonly uvs: number[] = [];

  /** Ammorbidisce le normali tra facce quasi complanari: le curve delle rampe non sembrano gradini. */
  smooth(): void {
    const near = new Map<string, number[]>();
    const p = this.positions;
    const flat = this.normals.slice();
    const key = (i: number) => `${p[i * 3].toFixed(2)},${p[i * 3 + 1].toFixed(2)},${p[i * 3 + 2].toFixed(2)}`;
    for (let i = 0; i < p.length / 3; i++) (near.get(key(i)) ?? (near.set(key(i), []), near.get(key(i))!)).push(i);
    for (const group of near.values()) {
      for (const i of group) {
        const sum = [0, 0, 0];
        for (const j of group) {
          const dot = flat[i * 3] * flat[j * 3] + flat[i * 3 + 1] * flat[j * 3 + 1] + flat[i * 3 + 2] * flat[j * 3 + 2];
          if (dot > 0.965) for (let k = 0; k < 3; k++) sum[k] += flat[j * 3 + k];
        }
        const l = Math.hypot(...sum) || 1;
        for (let k = 0; k < 3; k++) this.normals[i * 3 + k] = sum[k] / l;
      }
    }
  }

  build(name: string, scene: Scene): Mesh {
    const data = new VertexData();
    data.positions = new Float32Array(this.positions);
    data.normals = new Float32Array(this.normals);
    data.colors = new Float32Array(this.colors);
    data.uvs = new Float32Array(this.uvs);
    data.indices = new Uint32Array(this.positions.length / 3).map((_, i) => i);
    const mesh = new Mesh(name, scene);
    data.applyToMesh(mesh);
    mesh.isPickable = false;
    mesh.freezeWorldMatrix();
    return mesh;
  }
}

function mergeByRole(scene: Scene, sources: readonly Mesh[]): { park: Mesh; structure: Mesh; ground: Mesh; far: Mesh; fence: Mesh } {
  const batches = { park: new Batch(), structure: new Batch(), ground: new Batch(), far: new Batch(), fence: new Batch() };
  const p = new Vector3();
  const n = new Vector3();
  const cache = new Map<string, Color3>();
  const toColor = (hex: string) => cache.get(hex) ?? (cache.set(hex, Color3.FromHexString(hex)), cache.get(hex)!);

  for (const mesh of sources) {
    const material = mesh.material!.name;
    const pos = mesh.getVerticesData(VertexBuffer.PositionKind)!;
    const nor = mesh.getVerticesData(VertexBuffer.NormalKind)!;
    const idx = mesh.getIndices()!;
    const world = mesh.computeWorldMatrix(true);
    const wp: number[] = [];
    const wn: number[] = [];
    for (let i = 0; i < pos.length; i += 3) {
      Vector3.TransformCoordinatesFromFloatsToRef(pos[i], pos[i + 1], pos[i + 2], world, p);
      Vector3.TransformNormalFromFloatsToRef(nor[i], nor[i + 1], nor[i + 2], world, n);
      n.normalize();
      wp.push(p.x, p.y, p.z);
      wn.push(n.x, n.y, n.z);
    }
    const isPark = mesh.name.startsWith("park_");
    const batch = material === "fence" ? batches.fence : FAR.has(material) ? batches.far : GROUND.has(material) ? batches.ground : isPark ? batches.park : batches.structure;

    for (let t = 0; t < idx.length; t += 3) {
      const tri = [idx[t], idx[t + 1], idx[t + 2]];
      const [a, b, c] = tri.map((i) => new Vector3(wp[i * 3], wp[i * 3 + 1], wp[i * 3 + 2]));
      const face = Vector3.Cross(a.subtract(b), c.subtract(b)).normalize();
      const [i0] = tri;
      if (face.x * wn[i0 * 3] + face.y * wn[i0 * 3 + 1] + face.z * wn[i0 * 3 + 2] < 0) {
        tri.reverse();
        face.scaleInPlace(-1);
      }
      const info: Tri = {
        bx: -(a.x + b.x + c.x) / 3 / S, by: -(a.z + b.z + c.z) / 3 / S, bz: (a.y + b.y + c.y) / 3 / S,
        nx: -face.x, ny: -face.z, nz: face.y,
      };
      const paint = PAINTED.find((r) => r.material === material && r.test(info));
      const color = paint ? Color3.White() : toColor(colorOf(material, info));
      for (const i of tri) {
        const [x, y, z] = [wp[i * 3], wp[i * 3 + 1], wp[i * 3 + 2]];
        batch.positions.push(x, y, z);
        batch.normals.push(wn[i * 3], wn[i * 3 + 1], wn[i * 3 + 2]);
        batch.colors.push(color.r, color.g, color.b, 1);
        if (material === "fence") batch.uvs.push((x + z) * 1.6, y * 1.6);
        else batch.uvs.push(...(paint ? atlasUv(paint.region, ...paint.uv(-x / S, -z / S, y / S)) : atlasUv("bianco", 0.5, 0.5)));
      }
    }
    mesh.setEnabled(false);
  }
  batches.park.smooth();
  return {
    park: batches.park.build("tombstoned-park", scene),
    structure: batches.structure.build("tombstoned-structure", scene),
    ground: batches.ground.build("tombstoned-ground", scene),
    far: batches.far.build("tombstoned-far", scene),
    fence: batches.fence.build("tombstoned-fence", scene),
  };
}

function fenceTexture(scene: Scene): DynamicTexture {
  const size = 128;
  const texture = new DynamicTexture("tombstoned-fence", size, scene, true);
  const c = texture.getContext() as unknown as CanvasRenderingContext2D;
  c.clearRect(0, 0, size, size);
  c.strokeStyle = "#fff";
  c.lineWidth = 7;
  for (let k = -1; k <= 2; k++) {
    for (const d of [1, -1]) {
      c.beginPath();
      c.moveTo(k * 64 - 64, d > 0 ? -64 : 192);
      c.lineTo(k * 64 + 192, d > 0 ? 192 : -64);
      c.stroke();
    }
  }
  texture.update();
  texture.hasAlpha = true;
  texture.wrapU = texture.wrapV = Texture.WRAP_ADDRESSMODE;
  texture.anisotropicFilteringLevel = 8;
  return texture;
}

/** Veste il Tombstoned: `visuals` sono le sue mesh grafiche, che vengono nascoste e sostituite. */
export function paintTombstoned(scene: Scene, environment: Environment, visuals: readonly Mesh[]): void {
  const world = mergeByRole(scene, visuals);

  const atlas = new DynamicTexture("tombstoned-murals", ATLAS, scene, true);
  paintMurals(atlas.getContext() as unknown as CanvasRenderingContext2D, regionBackground);
  atlas.update();
  atlas.anisotropicFilteringLevel = 8;
  const solid = environment.flatMaterial("tombstoned-solid");
  solid.diffuseTexture = atlas;
  for (const mesh of [world.park, world.structure, world.ground, world.far]) mesh.material = solid;
  for (const mesh of [world.park, world.structure, world.ground]) mesh.receiveShadows = true;
  environment.castShadows([world.park, world.structure]);

  const net = environment.flatMaterial("tombstoned-fence");
  net.diffuseTexture = fenceTexture(scene);
  net.useAlphaFromDiffuseTexture = true;
  net.alpha = FENCE_ALPHA;
  net.backFaceCulling = false;
  world.fence.material = net;
}
