import type { Scene } from "@babylonjs/core/scene";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import type { Mesh } from "@babylonjs/core/Meshes/mesh";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import { DynamicTexture } from "@babylonjs/core/Materials/Textures/dynamicTexture";
import { Texture } from "@babylonjs/core/Materials/Textures/texture";
import { HemisphericLight } from "@babylonjs/core/Lights/hemisphericLight";
import { DirectionalLight } from "@babylonjs/core/Lights/directionalLight";
import { PhysicsAggregate } from "@babylonjs/core/Physics/v2/physicsAggregate";
import { PhysicsShapeType } from "@babylonjs/core/Physics/v2/IPhysicsEnginePlugin";

/**
 * Skatepark provvisorio fatto di forme semplici ("greybox"), per la fase 0.
 * Nelle fasi successive verrà sostituito da livelli caricati da file GLB.
 */
export function buildGreyboxScene(scene: Scene): void {
  scene.clearColor.set(0.55, 0.7, 0.85, 1);

  const sky = new HemisphericLight("sky", new Vector3(0, 1, 0), scene);
  sky.intensity = 0.7;
  const sun = new DirectionalLight("sun", new Vector3(-0.5, -1, -0.3), scene);
  sun.intensity = 0.8;

  const ground = MeshBuilder.CreateGround("ground", { width: 80, height: 80 }, scene);
  ground.material = checkerMaterial(scene);
  new PhysicsAggregate(ground, PhysicsShapeType.BOX, { mass: 0 }, scene);

  const concrete = solidMaterial(scene, "concrete", new Color3(0.62, 0.62, 0.6));
  const metal = solidMaterial(scene, "metal", new Color3(0.35, 0.4, 0.45));

  // Ledge in cemento
  staticBox(scene, "ledge", { width: 6, height: 0.45, depth: 0.6 }, new Vector3(-6, 0.225, 6), concrete);
  // Rail in metallo, sorretto da due piedini
  const rail = MeshBuilder.CreateCylinder("rail", { diameter: 0.05, height: 8 }, scene);
  rail.rotation.z = Math.PI / 2;
  rail.position.set(6, 0.5, 6);
  rail.material = metal;
  new PhysicsAggregate(rail, PhysicsShapeType.CYLINDER, { mass: 0 }, scene);
  for (const x of [3, 9]) {
    staticBox(scene, `rail-leg-${x}`, { width: 0.05, height: 0.5, depth: 0.05 }, new Vector3(x, 0.25, 6), metal);
  }
  // Rampa piana (bank) inclinata di circa 25°
  staticBox(scene, "bank", { width: 4, height: 0.2, depth: 4 }, new Vector3(0, 0.75, -10), concrete, new Vector3(-Math.atan2(1.6, 4), 0, 0));

  // Cubi dinamici: verificano che Havok sia attivo (cadono e si possono spingere).
  for (let i = 0; i < 3; i++) {
    const cube = MeshBuilder.CreateBox(`cube-${i}`, { size: 0.6 }, scene);
    cube.position.set(-2 + i * 2, 3 + i, 2);
    cube.material = solidMaterial(scene, `cube-mat-${i}`, new Color3(0.9, 0.5 - i * 0.15, 0.2));
    new PhysicsAggregate(cube, PhysicsShapeType.BOX, { mass: 2, restitution: 0.2 }, scene);
  }
}

function staticBox(
  scene: Scene,
  name: string,
  size: { width: number; height: number; depth: number },
  position: Vector3,
  material: StandardMaterial,
  rotation = Vector3.Zero(),
): Mesh {
  const box = MeshBuilder.CreateBox(name, size, scene);
  box.position.copyFrom(position);
  box.rotation.copyFrom(rotation); // va impostata prima di creare il corpo fisico
  box.material = material;
  new PhysicsAggregate(box, PhysicsShapeType.BOX, { mass: 0 }, scene);
  return box;
}

function solidMaterial(scene: Scene, name: string, color: Color3): StandardMaterial {
  const mat = new StandardMaterial(name, scene);
  mat.diffuseColor = color;
  mat.specularColor = new Color3(0.1, 0.1, 0.1);
  return mat;
}

/** Scacchiera da 1 m: serve a percepire velocità e distanze senza texture vere. */
function checkerMaterial(scene: Scene): StandardMaterial {
  const tiles = 80;
  const texture = new DynamicTexture("checker", { width: 256, height: 256 }, scene, true);
  const ctx = texture.getContext();
  ctx.fillStyle = "#9c9c98";
  ctx.fillRect(0, 0, 256, 256);
  ctx.fillStyle = "#6c6c68";
  ctx.fillRect(0, 0, 128, 128);
  ctx.fillRect(128, 128, 128, 128);
  texture.update();
  // DynamicTexture di default non si ripete (clamp): serve la ripetizione per la scacchiera.
  texture.wrapU = Texture.WRAP_ADDRESSMODE;
  texture.wrapV = Texture.WRAP_ADDRESSMODE;
  texture.uScale = tiles / 2;
  texture.vScale = tiles / 2;
  const mat = new StandardMaterial("ground-mat", scene);
  mat.diffuseTexture = texture;
  mat.specularColor = new Color3(0, 0, 0);
  return mat;
}
