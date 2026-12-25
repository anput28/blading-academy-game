import type { Scene } from "@babylonjs/core/scene";
import { DirectionalLight } from "@babylonjs/core/Lights/directionalLight";
import { HemisphericLight } from "@babylonjs/core/Lights/hemisphericLight";
import { ShadowGenerator } from "@babylonjs/core/Lights/Shadows/shadowGenerator";
import "@babylonjs/core/Lights/Shadows/shadowGeneratorSceneComponent";
import { VertexBuffer } from "@babylonjs/core/Buffers/buffer";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Matrix, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { Constants } from "@babylonjs/core/Engines/constants";
import { Effect } from "@babylonjs/core/Materials/effect";
import type { Material } from "@babylonjs/core/Materials/material";
import { MaterialPluginBase } from "@babylonjs/core/Materials/materialPluginBase";
import { ShaderMaterial } from "@babylonjs/core/Materials/shaderMaterial";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import { DynamicTexture } from "@babylonjs/core/Materials/Textures/dynamicTexture";
import { Texture } from "@babylonjs/core/Materials/Textures/texture";
import type { AbstractMesh } from "@babylonjs/core/Meshes/abstractMesh";
import { Mesh } from "@babylonjs/core/Meshes/mesh";
import { VertexData } from "@babylonjs/core/Meshes/mesh.vertexData";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import { ATLAS, paintMurals, type Region, REGIONS } from "./murals";
import type { Piece, Variant } from "./variants";

/**
 * PROTOTIPO: veste la scena con una variante. Il GLB del Tombstoned resta quello di oggi: qui si
 * uniscono le mesh grafiche in poche mesh con i colori nei vertici, e si aggiungono sole con
 * ombre, cielo, foschia e graffiti. Collisioni e linee di grind non si toccano.
 */

/** Scala del mondo in build_tombstoned.py. Coordinate "del progetto": bx = -x/S, by = -z/S, bz = y/S. */
const S = 1.5;
const FAR = new Set(["tomb", "building_white", "building_pink", "building_beige"]);
const GROUND = new Set(["slab", "asphalt", "gravel", "bricks", "sidewalk", "dirt", "court"]);
const LIPS = [1.6, 1.0, 1.3];
const SHADOW_SIZE = 2048;

interface Tri {
  bx: number;
  by: number;
  bz: number;
  nx: number;
  ny: number;
  nz: number;
}

function glsl(hex: string, scale = 1): string {
  const c = Color3.FromHexString(hex);
  return `vec3(${(c.r * scale).toFixed(4)},${(c.g * scale).toFixed(4)},${(c.b * scale).toFixed(4)})`;
}

/** Colore della foschia e del cielo all'orizzonte in una direzione: più caldo verso il sole. */
function hazeCode(v: Variant): string {
  const s = new Vector3(...v.sunDirection).normalize().scale(-1);
  const flat = new Vector3(s.x, 0, s.z).normalize();
  return `
vec3 stileHaze(vec3 d) {
  float g = max(0.0, dot(normalize(vec3(d.x, 0.0, d.z) + 1e-5), vec3(${flat.x.toFixed(4)}, 0.0, ${flat.z.toFixed(4)})));
  return mix(${glsl(v.dome.horizon)}, ${glsl(v.dome.glow)}, g * g * g);
}`;
}

/** Foschia colorata (dipende dalla distanza e dalla direzione del sole) e luce di bordo sul personaggio. */
class StylePlugin extends MaterialPluginBase {
  constructor(
    material: Material,
    private readonly v: Variant,
    private readonly rim: boolean,
  ) {
    super(material, "PrototipoStile", 200, undefined, false);
    this._pluginManager._addPlugin(this); // dopo il costruttore base: getCustomCode usa i campi qui sopra
    this._enable(true);
  }

  override getClassName(): string {
    return "PrototipoStilePlugin";
  }

  override getCustomCode(type: string): { [point: string]: string } | null {
    if (type !== "fragment") return null;
    const { fog, rim } = this.v;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: hazeCode(this.v),
      CUSTOM_FRAGMENT_BEFORE_FRAGCOLOR: `
vec3 stileTint = baseColor.rgb * diffuseColor;
float stileSat = max(stileTint.r, max(stileTint.g, stileTint.b)) - min(stileTint.r, min(stileTint.g, stileTint.b));
color.rgb = mix(color.rgb, max(color.rgb, stileTint), ${this.v.glow.toFixed(2)} * smoothstep(0.28, 0.7, stileSat));
${this.v.ledgeGlow ? `color.rgb = mix(color.rgb, max(color.rgb, stileTint), ${this.v.ledgeGlow.toFixed(2)} * (1.0 - step(0.01, distance(stileTint, ${glsl(this.v.ledgeTop)}))));` : ""}
vec3 stileRay = vPositionW - vEyePosition.xyz;
float stileDist = length(stileRay);
${this.rim ? `float stileEdge = 1.0 - max(0.0, dot(normalW, -stileRay / stileDist));
color.rgb += ${glsl(rim.color, rim.strength)} * stileEdge * stileEdge * stileEdge;` : ""}
float stileFog = ${fog.max.toFixed(3)} * (1.0 - exp(-max(0.0, stileDist - ${fog.start.toFixed(1)}) * ${fog.density.toFixed(5)}));
color.rgb = mix(color.rgb, stileHaze(stileRay), stileFog);`,
    };
  }
}

function flatMaterial(scene: Scene, name: string, v: Variant, rim = false): StandardMaterial {
  const m = new StandardMaterial(name, scene);
  m.specularColor = Color3.Black();
  m.maxSimultaneousLights = 2;
  new StylePlugin(m, v, rim);
  return m;
}

// --- Colori e graffiti del park ------------------------------------------------------

function pieceAt(t: Tri): Piece {
  if (t.by > 34) return `parete${Math.min(5, Math.max(1, Math.floor((11 - t.bx) / 4.4) + 1))}` as Piece;
  if (t.by < 11.8) return "ingresso";
  if (t.bx > 2) return "mini";
  return t.bx < -7.6 ? "vasca" : "funbox";
}

function colorOf(material: string, t: Tri, v: Variant): string {
  if (material === "metal" && LIPS.some((h) => Math.abs(t.bz - h) < 0.032)) return v.coping;
  if (material === "ledge" && t.nz > 0.6 && t.by > 12 && Math.abs(t.bx) < 11.5) return v.ledgeTop;
  if (material === "ramp" && v.pieces) {
    const p = v.pieces[pieceAt(t)];
    if (p) return p[t.nz > 0.995 ? 1 : 0];
  }
  return v.world[material] ?? "#FF00FF";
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

function regionBackground(region: Region, v: Variant): string {
  if (region === "spalla") return v.world.wall;
  if (region === "pila") return v.world.pier;
  const piece: Partial<Record<Region, Piece>> = { parete: "parete3", funboxFronte: "funbox", funboxLato: "funbox", mini: "mini", ingresso: "ingresso" };
  return v.pieces?.[piece[region]!]?.[0] ?? v.world.ramp;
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

/** Alberi da togliere: componenti connesse il cui centro cade in un varco lungo il park. */
function trianglesToSkip(p: number[], idx: ArrayLike<number>): Set<number> {
  const parent = new Map<string, string>();
  const find = (k: string): string => {
    let r = k;
    while (parent.get(r) !== r) r = parent.get(r)!;
    parent.set(k, r);
    return r;
  };
  const key = (i: number) => `${p[i * 3].toFixed(2)},${p[i * 3 + 1].toFixed(2)},${p[i * 3 + 2].toFixed(2)}`;
  const add = (k: string) => (parent.has(k) || parent.set(k, k), find(k));
  for (let t = 0; t < idx.length; t += 3) {
    const a = add(key(idx[t]));
    parent.set(add(key(idx[t + 1])), a);
    parent.set(add(key(idx[t + 2])), find(a));
  }
  const sums = new Map<string, [number, number, number]>();
  for (let t = 0; t < idx.length; t++) {
    const s = sums.get(find(key(idx[t]))) ?? [0, 0, 0];
    s[0] += p[idx[t] * 3];
    s[1] += p[idx[t] * 3 + 2];
    s[2]++;
    sums.set(find(key(idx[t])), s);
  }
  const skip = new Set<number>();
  for (let t = 0; t < idx.length; t += 3) {
    const s = sums.get(find(key(idx[t])))!;
    const along = (((s[1] / s[2]) % 17) + 17) % 17;
    if (s[0] / s[2] < 60 && along < 9.5) skip.add(t);
  }
  return skip;
}

function restyleWorld(scene: Scene, v: Variant): { park: Mesh; structure: Mesh; ground: Mesh; far: Mesh; fence: Mesh } {
  const batches = { park: new Batch(), structure: new Batch(), ground: new Batch(), far: new Batch(), fence: new Batch() };
  const p = new Vector3();
  const n = new Vector3();
  const linear = new Map<string, Color3>();
  const toColor = (hex: string) => linear.get(hex) ?? (linear.set(hex, Color3.FromHexString(hex)), linear.get(hex)!);

  const sources = scene.meshes.filter((m): m is Mesh => m instanceof Mesh && m.isVisible && !!m.material && m.getTotalVertices() > 0);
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
    const skip = v.cypressGaps && (material === "cypress" || material === "trunk") ? trianglesToSkip(wp, idx) : null;
    const isPark = mesh.name.startsWith("park_");
    const batch = material === "fence" ? batches.fence : FAR.has(material) ? batches.far : GROUND.has(material) ? batches.ground : isPark ? batches.park : batches.structure;

    for (let t = 0; t < idx.length; t += 3) {
      if (skip?.has(t)) continue;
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
      const color = paint ? Color3.White() : material === "fence" ? toColor(v.fence.color) : toColor(colorOf(material, info, v));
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
    park: batches.park.build("stile-park", scene),
    structure: batches.structure.build("stile-struttura", scene),
    ground: batches.ground.build("stile-suolo", scene),
    far: batches.far.build("stile-lontano", scene),
    fence: batches.fence.build("stile-rete", scene),
  };
}

function fenceTexture(scene: Scene): DynamicTexture {
  const size = 128;
  const texture = new DynamicTexture("stile-rete", size, scene, true);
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

// --- Cielo e fasci ---------------------------------------------------------------------

function buildDome(scene: Scene, v: Variant): void {
  const s = new Vector3(...v.sunDirection).normalize().scale(-1);
  Effect.ShadersStore.stileCieloVertexShader = `precision highp float; attribute vec3 position; uniform mat4 worldViewProjection; varying vec3 vDir;
void main() { vDir = position; gl_Position = worldViewProjection * vec4(position, 1.0); }`;
  Effect.ShadersStore.stileCieloFragmentShader = `precision highp float; varying vec3 vDir; ${hazeCode(v)}
void main() {
  vec3 d = normalize(vDir);
  float h = max(0.0, d.y);
  vec3 c = mix(stileHaze(d), ${glsl(v.dome.middle)}, smoothstep(0.03, 0.28, h));
  c = mix(c, ${glsl(v.dome.top)}, smoothstep(0.22, 0.75, h));
  float a = dot(d, vec3(${s.x.toFixed(4)}, ${s.y.toFixed(4)}, ${s.z.toFixed(4)}));
  c = mix(c, ${glsl(v.dome.glow)}, ${v.dome.disc.toFixed(2)} * (0.45 * pow(max(0.0, a), 14.0) + smoothstep(0.9975, 0.9985, a)));
  gl_FragColor = vec4(min(c, 1.0), 1.0);
}`;
  const material = new ShaderMaterial("stile-cielo", scene, "stileCielo", { attributes: ["position"], uniforms: ["worldViewProjection"] });
  material.backFaceCulling = false;
  material.disableDepthWrite = true;
  const dome = MeshBuilder.CreateSphere("stile-cielo", { diameter: 1500, segments: 16 }, scene);
  dome.material = material;
  dome.infiniteDistance = true;
  dome.isPickable = false;
}

/** Lame di luce che entrano sotto il ponte dai varchi tra i cipressi, sfumate ai bordi e da vicino. */
function buildShafts(scene: Scene, v: Variant): void {
  if (!v.shafts) return;
  Effect.ShadersStore.stileFascioVertexShader = `precision highp float; attribute vec3 position; attribute vec2 uv; uniform mat4 viewProjection; varying vec2 vUv; varying vec3 vP;
void main() { vUv = uv; vP = position; gl_Position = viewProjection * vec4(position, 1.0); }`;
  Effect.ShadersStore.stileFascioFragmentShader = `precision highp float; varying vec2 vUv; varying vec3 vP; uniform vec3 eye;
void main() {
  float side = smoothstep(0.0, 0.35, vUv.y) * smoothstep(1.0, 0.65, vUv.y);
  float along = smoothstep(0.0, 0.06, vUv.x) * (1.0 - 0.75 * vUv.x);
  float near = smoothstep(2.0, 9.0, distance(eye, vP)) * smoothstep(95.0, 45.0, distance(eye, vP));
  gl_FragColor = vec4(${glsl(v.shafts.color, v.shafts.strength)} * side * along * near, 1.0);
}`;
  const material = new ShaderMaterial("stile-fasci", scene, "stileFascio", { attributes: ["position", "uv"], uniforms: ["viewProjection", "eye"], needAlphaBlending: true });
  material.alphaMode = Constants.ALPHA_ONEONE;
  material.backFaceCulling = false;
  material.disableDepthWrite = true;
  scene.onBeforeRenderObservable.add(() => scene.activeCamera && material.setVector3("eye", scene.activeCamera.globalPosition));
  const dir = new Vector3(...v.sunDirection).normalize();
  const data = new VertexData();
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  const edge = 19.5 * Math.sign(-dir.x);
  for (let k = 0; k < 6; k++) {
    for (const dz of [-1.6, 1.6]) {
      // varchi ogni 17 m, a partire da z multipli di 17: il fascio arriva spostato lungo la luce
      const z = -k * 17 + 17 - 12 + dz + 6;
      const base = positions.length / 3;
      for (const [u, w] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
        const start = new Vector3(edge, 3.5 + 7.5 * w, z);
        const length = u * (start.y / -dir.y);
        positions.push(start.x + dir.x * length, Math.max(0.02, start.y + dir.y * length), start.z + dir.z * length);
        uvs.push(u, w);
      }
      indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
    }
  }
  Object.assign(data, { positions, uvs, indices });
  const mesh = new Mesh("stile-fasci", scene);
  data.applyToMesh(mesh);
  mesh.material = material;
  mesh.isPickable = false;
  mesh.alwaysSelectAsActiveMesh = true;
}

// --- Luce e ombre ------------------------------------------------------------------------

/** Inquadra il park (e poco intorno) dal punto di vista del sole: una sola mappa d'ombra, ben usata. */
function buildSun(scene: Scene, v: Variant): ShadowGenerator {
  const sky = new HemisphericLight("sky", Vector3.Up(), scene);
  sky.diffuse = Color3.FromHexString(v.sky.up);
  sky.groundColor = Color3.FromHexString(v.sky.down);
  sky.specular = Color3.Black();
  sky.intensity = v.sky.intensity * 1.25;
  const dir = new Vector3(...v.sunDirection).normalize();
  const sun = new DirectionalLight("sun", dir, scene);
  sun.diffuse = Color3.FromHexString(v.sun.color);
  sun.specular = Color3.Black();
  sun.intensity = v.sun.intensity;
  sun.position = new Vector3(0, 0, -30).subtract(dir.scale(140));
  sun.autoUpdateExtends = false;
  sun.autoCalcShadowZBounds = false;
  const view = Matrix.LookAtLH(sun.position, sun.position.add(dir), Vector3.Up());
  const corners = [-27, 27].flatMap((x) => [0, 4].flatMap((y) => [-70, 8].map((z) => Vector3.TransformCoordinates(new Vector3(x, y, z), view))));
  sun.orthoLeft = Math.min(...corners.map((c) => c.x));
  sun.orthoRight = Math.max(...corners.map((c) => c.x));
  sun.orthoBottom = Math.min(...corners.map((c) => c.y));
  sun.orthoTop = Math.max(...corners.map((c) => c.y));
  sun.shadowMinZ = 20;
  sun.shadowMaxZ = 260;
  const shadows = new ShadowGenerator(SHADOW_SIZE, sun);
  shadows.usePercentageCloserFiltering = true;
  shadows.filteringQuality = ShadowGenerator.QUALITY_MEDIUM;
  shadows.bias = 0.0012;
  shadows.normalBias = 0.02;
  return shadows;
}

export interface AppliedStyle {
  /** Veste il personaggio e lo aggiunge alle ombre. */
  dress(meshes: readonly AbstractMesh[]): void;
}

/** Da chiamare dopo loadLevel (che ha già nascosto collisioni e linee di grind). */
export function applyStyle(scene: Scene, v: Variant): AppliedStyle {
  scene.clearColor = Color3.FromHexString(v.dome.horizon).toColor4(1);
  const shadows = buildSun(scene, v);
  const world = restyleWorld(scene, v);

  const atlas = new DynamicTexture("stile-graffiti", ATLAS, scene, true);
  paintMurals(atlas.getContext() as unknown as CanvasRenderingContext2D, v, (r) => regionBackground(r, v));
  atlas.update();
  atlas.anisotropicFilteringLevel = 8;
  const solid = flatMaterial(scene, "stile-tinte", v);
  solid.diffuseTexture = atlas;
  for (const mesh of [world.park, world.structure, world.ground, world.far]) mesh.material = solid;
  for (const mesh of [world.park, world.structure, world.ground]) mesh.receiveShadows = true;
  for (const mesh of [world.park, world.structure]) shadows.addShadowCaster(mesh);

  const net = flatMaterial(scene, "stile-rete", v);
  net.diffuseTexture = fenceTexture(scene);
  net.useAlphaFromDiffuseTexture = true;
  net.alpha = v.fence.alpha;
  net.backFaceCulling = false;
  world.fence.material = net;

  buildDome(scene, v);
  buildShafts(scene, v);
  document.body.insertAdjacentHTML(
    "beforeend",
    `<div style="position:fixed;inset:0;pointer-events:none;background:radial-gradient(ellipse at 50% 55%,transparent 55%,rgba(10,10,30,${v.vignette}))"></div>`,
  );

  return {
    dress(meshes) {
      const made = new Map<string, StandardMaterial>();
      for (const mesh of meshes) {
        const name = mesh.material?.name;
        if (!name) continue;
        let material = made.get(name);
        if (!material) {
          material = flatMaterial(scene, `stile-${name}`, v, true);
          material.diffuseColor = Color3.FromHexString(v.character[name] ?? "#FF00FF");
          made.set(name, material);
        }
        mesh.material = material;
        mesh.receiveShadows = true;
        shadows.addShadowCaster(mesh, false);
      }
    },
  };
}
