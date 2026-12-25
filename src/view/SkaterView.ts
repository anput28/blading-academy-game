import type { Scene } from "@babylonjs/core/scene";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { AbstractMesh } from "@babylonjs/core/Meshes/abstractMesh";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import type { Mesh } from "@babylonjs/core/Meshes/mesh";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import type { GameModule } from "../core/module";
import type { Skater, SkaterStateName } from "../sim/skater/Skater";
import { type GrindContact, travelRight } from "../sim/skater/states/grinding";

const BODY_HEIGHT = 1.7;
const CROUCH = 0.3; // accovacciamento massimo con il salto carico
const GRIND_LEAN = 0.35; // inclinazione laterale sul grind con equilibrio al limite (rad, ~20°)

const STATE_COLORS: Record<SkaterStateName, Color3> = {
  rolling: new Color3(0.2, 0.45, 0.9),
  airborne: new Color3(0.25, 0.75, 0.45),
  bailing: new Color3(0.9, 0.25, 0.2),
  grinding: new Color3(0.9, 0.7, 0.2),
};

/**
 * Rappresentazione provvisoria dello skater: capsula + pattini, orientati come il
 * controller. Il colore indica lo stato. Verrà sostituita dal personaggio animato (fase 4).
 * Per riconoscere fronte e retro (spin, fakie): visiera bianca davanti, zaino scuro dietro,
 * punte gialle dei pattini e freccia gialla a terra verso cui guardano i pattini.
 */
export class SkaterView implements GameModule {
  readonly name = "skater-view";
  private readonly root: TransformNode;
  private readonly body: Mesh;
  private readonly bodyMaterial: StandardMaterial;

  constructor(
    scene: Scene,
    private readonly skater: Skater,
  ) {
    this.root = new TransformNode("skater", scene);
    this.root.rotationQuaternion = Quaternion.Identity();

    this.bodyMaterial = new StandardMaterial("skater-body", scene);
    this.body = MeshBuilder.CreateCapsule("skater-body", { height: BODY_HEIGHT, radius: 0.25 }, scene);
    this.body.material = this.bodyMaterial;
    this.body.parent = this.root;
    this.body.setPivotPoint(new Vector3(0, -BODY_HEIGHT / 2, 0)); // si accovaccia e cade dai piedi
    this.body.position.y = BODY_HEIGHT / 2 + 0.1;

    // Fronte: visiera bianca all'altezza degli occhi (segue accovacciamento e caduta)
    const visorMaterial = new StandardMaterial("skater-visor", scene);
    visorMaterial.diffuseColor = new Color3(1, 1, 1);
    visorMaterial.emissiveColor = new Color3(0.6, 0.6, 0.6);
    const visor = MeshBuilder.CreateBox("skater-visor", { width: 0.36, height: 0.12, depth: 0.12 }, scene);
    visor.material = visorMaterial;
    visor.parent = this.body;
    visor.position.set(0, 0.5, 0.2);

    // Retro: zaino scuro
    const packMaterial = new StandardMaterial("skater-pack", scene);
    packMaterial.diffuseColor = new Color3(0.12, 0.12, 0.14);
    const pack = MeshBuilder.CreateBox("skater-pack", { width: 0.34, height: 0.45, depth: 0.16 }, scene);
    pack.material = packMaterial;
    pack.parent = this.body;
    pack.position.set(0, 0.15, -0.27);

    const frame = new StandardMaterial("skater-skate", scene);
    frame.diffuseColor = new Color3(0.1, 0.1, 0.1);
    const toe = new StandardMaterial("skater-toe", scene);
    toe.diffuseColor = new Color3(1, 0.85, 0.1);
    for (const side of [-1, 1]) {
      const skate = MeshBuilder.CreateBox("skater-skate", { width: 0.09, height: 0.1, depth: 0.3 }, scene);
      skate.material = frame;
      skate.parent = this.root;
      skate.position.set(side * 0.13, 0.05, 0);
      // Punta gialla: indica la direzione dei pattini
      const tip = MeshBuilder.CreateBox("skater-toe", { width: 0.09, height: 0.1, depth: 0.05 }, scene);
      tip.material = toe;
      tip.parent = skate;
      tip.position.z = 0.17;
    }

    // Freccia a terra davanti ai pattini: indica la direzione in cui guardano
    const arrow = MeshBuilder.CreateCylinder("skater-arrow", { height: 0.35, diameterTop: 0, diameterBottom: 0.3, tessellation: 16 }, scene);
    arrow.material = toe;
    arrow.parent = this.root;
    arrow.rotation.x = Math.PI / 2; // la punta (asse Y del cono) va verso Z = avanti
    arrow.scaling.z = 0.1; // schiacciata sul terreno
    arrow.position.set(0, 0.02, 0.55);
  }

  get meshes(): AbstractMesh[] {
    return this.root.getChildMeshes();
  }

  get position(): Vector3 {
    return this.root.position;
  }

  render(): void {
    const s = this.skater;
    this.root.position.copyFrom(s.feet);
    // Assi locali: X = destra, Y = su, Z = avanti (direzione dei pattini).
    // Sul grind Soul il corpo sta di traverso alla curva: avanti = direzione del petto.
    const grind = s.state === "grinding" ? s.grind : null;
    const ahead = grind ? grind.facing : s.heading;
    const right = Vector3.Cross(s.up, ahead).normalize();
    const forward = Vector3.Cross(right, s.up).normalize();
    Quaternion.RotationQuaternionFromAxisToRef(right, s.up, forward, this.root.rotationQuaternion!);

    this.body.scaling.y = 1 - CROUCH * s.jumpChargeRatio;
    // Sul grind il corpo pende davanti o dietro (giù dalla curva) secondo l'equilibrio
    this.body.rotation.x = s.state === "bailing" ? Math.PI / 2.2 : grind ? grind.balance.value * GRIND_LEAN * this.leanSign(grind) : 0;
    this.bodyMaterial.diffuseColor = STATE_COLORS[s.state];
  }

  /**
   * Equilibrio positivo = si pende a destra della marcia (come nella simulazione).
   * Per il corpo girato di traverso quel lato è davanti (+1) o dietro (-1).
   */
  private leanSign(grind: GrindContact): number {
    return Vector3.Dot(travelRight(this.skater, grind), grind.facing) >= 0 ? 1 : -1;
  }
}
