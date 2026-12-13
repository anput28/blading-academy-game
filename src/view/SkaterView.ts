import type { Scene } from "@babylonjs/core/scene";
import { Color3 } from "@babylonjs/core/Maths/math.color";
import { Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import type { GameModule } from "../core/module";
import type { Skater } from "../sim/skater/Skater";
import { type GrindContact, travelRight } from "../sim/skater/states/grinding";
import type { AnimationGroup } from "@babylonjs/core/Animations/animationGroup";
import { AnimationMixer, chooseClips, CLIPS, type ClipName } from "./animationMixer";
import type { AnimationTuning } from "./animationTuning";
import type { Avatar } from "./avatar";

const CROUCH = 0.3; // accovacciamento massimo con il salto carico
const GRIND_LEAN = 0.35; // inclinazione laterale sul grind con equilibrio al limite (rad, ~20°)

/**
 * Lo skater: il personaggio (ADR 0009, con i pattini ai piedi), orientato come il controller.
 * A terra le animazioni (ADR 0011) fondono posa di base, spinte e frenate a T. Finché non ci
 * sono le altre animazioni, il corpo si schiaccia (salto carico), pende (grind) o si ribalta
 * (caduta) dalle ruote.
 * Per riconoscere la direzione dei pattini (spin, fakie): freccia gialla a terra.
 */
export class SkaterView implements GameModule {
  readonly name = "skater-view";
  private readonly root: TransformNode;
  private readonly body: TransformNode;
  private readonly clips = new Map<ClipName, AnimationGroup>();
  readonly mixer = new AnimationMixer();

  constructor(
    scene: Scene,
    private readonly skater: Skater,
    avatar: Avatar,
    private readonly tuning: AnimationTuning["blend"],
  ) {
    this.root = new TransformNode("skater", scene);
    this.root.rotationQuaternion = Quaternion.Identity();

    // Il corpo ruota e si schiaccia attorno alle ruote: nella posa l'origine del personaggio è a terra
    this.body = new TransformNode("skater-body", scene);
    this.body.parent = this.root;
    avatar.root.parent = this.body;
    // Tutte le azioni girano insieme; i pesi decidono quanto conta ciascuna
    for (const name of CLIPS) {
      const group = avatar.animations.get(name);
      if (!group) continue;
      group.weight = name === "stance" ? 1 : 0;
      group.start(true);
      this.clips.set(name, group);
    }

    const toe = new StandardMaterial("skater-toe", scene);
    toe.diffuseColor = new Color3(1, 0.85, 0.1);

    // Freccia a terra davanti ai pattini: indica la direzione in cui guardano
    const arrow = MeshBuilder.CreateCylinder("skater-arrow", { height: 0.35, diameterTop: 0, diameterBottom: 0.3, tessellation: 16 }, scene);
    arrow.material = toe;
    arrow.parent = this.root;
    arrow.rotation.x = Math.PI / 2; // la punta (asse Y del cono) va verso Z = avanti
    arrow.scaling.z = 0.1; // schiacciata sul terreno
    arrow.position.set(0, 0.02, 0.55);
  }

  get position(): Vector3 {
    return this.root.position;
  }

  render(dt: number): void {
    const s = this.skater;
    this.animate(dt);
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
  }

  private animate(dt: number): void {
    const s = this.skater;
    const targets = chooseClips(
      { state: s.state, fakie: s.fakie, speed: s.speed, maxPushSpeed: s.tuning.movement.maxPushSpeed, drive: s.drive },
      this.tuning,
    );
    this.mixer.update(dt, targets, this.tuning.fade);
    for (const [name, group] of this.clips) {
      group.weight = this.mixer.weights[name];
      const speed = targets.speeds[name];
      if (speed !== undefined) group.speedRatio = speed;
    }
  }

  /**
   * Equilibrio positivo = si pende a destra della marcia (come nella simulazione).
   * Per il corpo girato di traverso quel lato è davanti (+1) o dietro (-1).
   */
  private leanSign(grind: GrindContact): number {
    return Vector3.Dot(travelRight(this.skater, grind), grind.facing) >= 0 ? 1 : -1;
  }
}
