import type { Engine } from "@babylonjs/core/Engines/engine";
import type { Scene } from "@babylonjs/core/scene";
import { DirectionalLight } from "@babylonjs/core/Lights/directionalLight";
import { ShadowGenerator } from "@babylonjs/core/Lights/Shadows/shadowGenerator";
import "@babylonjs/core/Lights/Shadows/shadowGeneratorSceneComponent";
import { Matrix, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { RenderTargetTexture } from "@babylonjs/core/Materials/Textures/renderTargetTexture";
import type { AbstractMesh } from "@babylonjs/core/Meshes/abstractMesh";

const PLACE_MAP = 4096;
const PLACE_HEIGHT = 4; // altezza sopra il suolo in cui le ombre devono cadere giuste (m)
const SUN_DISTANCE = 140; // distanza del sole dal centro dell'area in ombra (m)
const SKATER_MAP = 512;
const SKATER_RADIUS = 1.6; // metà lato dell'area attorno allo skater coperta dalla sua mappa (m)
const SKATER_DEPTH = 4; // profondità della mappa dello skater, prima e dopo il suo centro (m)
/** Livello delle luci che non illuminano nessuna mesh: quelle normali non hanno questo bit. */
const NO_MESH_LAYER = 0x10000000;

/** Zona del luogo coperta dalla mappa d'ombra (metri, assi di Babylon): più è piccola, più le ombre sono nitide. */
export interface ShadowArea {
  readonly x: readonly [min: number, max: number];
  readonly z: readonly [min: number, max: number];
}

/**
 * Le ombre del sole, in due mappe:
 * - il luogo è fermo, quindi la sua mappa è grande e nitida ma si disegna una volta sola;
 * - lo skater ha una mappa piccola che lo segue, ridisegnata a ogni fotogramma.
 * La prima è quella normale della luce; la seconda la combinano i materiali dello stile, perché in Babylon
 * una luce ha una mappa sola. Gli stessi materiali rileggono la prima vicino alla camera, per il bordo.
 */
export class SunShadows {
  /** Punto attorno a cui sta la mappa dello skater: il centro del suo corpo. */
  target: () => Vector3 = Vector3.Zero;
  private readonly place: ShadowGenerator;
  private readonly skater: ShadowGenerator;

  constructor(scene: Scene, sun: DirectionalLight, area: ShadowArea) {
    this.place = placeShadows(sun, area);
    const map = this.place.getShadowMap()!;
    map.refreshRate = RenderTargetTexture.REFRESHRATE_RENDER_ONCE;
    // si ridisegna quando tutto è caricato, e se la scheda grafica perde e recupera i dati
    scene.executeWhenReady(() => map.resetRefreshCounter());
    (scene.getEngine() as Engine).onContextRestoredObservable.add(() => map.resetRefreshCounter());

    const light = new DirectionalLight("sun-skater", sun.direction, scene);
    light.includeOnlyWithLayerMask = NO_MESH_LAYER; // serve solo a disegnare la mappa
    light.autoUpdateExtends = false;
    light.autoCalcShadowZBounds = false;
    light.orthoLeft = light.orthoBottom = -SKATER_RADIUS;
    light.orthoRight = light.orthoTop = SKATER_RADIUS;
    light.shadowMinZ = 0;
    light.shadowMaxZ = 2 * SKATER_DEPTH;
    this.skater = generator(SKATER_MAP, light, 0.004);
    scene.onBeforeRenderTargetsRenderObservable.add(() => {
      light.position = this.target().subtract(sun.direction.scale(SKATER_DEPTH));
    });
  }

  addPlace(meshes: readonly AbstractMesh[]): void {
    for (const mesh of meshes) this.place.addShadowCaster(mesh, false);
    this.place.getShadowMap()!.resetRefreshCounter();
  }

  addSkater(meshes: readonly AbstractMesh[]): void {
    for (const mesh of meshes) this.skater.addShadowCaster(mesh, false);
  }

  /** Le due mappe, con la matrice che porta dal mondo a ciascuna. */
  get maps(): Record<"place" | "skater", { matrix: Matrix; texture: RenderTargetTexture }> {
    const map = (shadows: ShadowGenerator) => ({ matrix: shadows.getTransformMatrix(), texture: shadows.getShadowMap()! });
    return { place: map(this.place), skater: map(this.skater) };
  }
}

function generator(size: number, light: DirectionalLight, bias: number): ShadowGenerator {
  const shadows = new ShadowGenerator(size, light);
  shadows.usePercentageCloserFiltering = true;
  shadows.filteringQuality = ShadowGenerator.QUALITY_LOW; // una lettura sola: i materiali ammorbidiscono il bordo dove serve
  shadows.bias = bias;
  shadows.normalBias = 0.02;
  return shadows;
}

/** Mappa del luogo, inquadrata sull'area in cui si pattina. */
function placeShadows(sun: DirectionalLight, area: ShadowArea): ShadowGenerator {
  const center = new Vector3((area.x[0] + area.x[1]) / 2, 0, (area.z[0] + area.z[1]) / 2);
  sun.position = center.subtract(sun.direction.scale(SUN_DISTANCE));
  sun.autoUpdateExtends = false;
  sun.autoCalcShadowZBounds = false;
  const view = Matrix.LookAtLH(sun.position, sun.position.add(sun.direction), Vector3.Up());
  const corners = area.x.flatMap((x) =>
    [0, PLACE_HEIGHT].flatMap((y) => area.z.map((z) => Vector3.TransformCoordinates(new Vector3(x, y, z), view))),
  );
  sun.orthoLeft = Math.min(...corners.map((c) => c.x));
  sun.orthoRight = Math.max(...corners.map((c) => c.x));
  sun.orthoBottom = Math.min(...corners.map((c) => c.y));
  sun.orthoTop = Math.max(...corners.map((c) => c.y));
  sun.shadowMinZ = 20;
  sun.shadowMaxZ = 260;
  return generator(PLACE_MAP, sun, 0.0005);
}
