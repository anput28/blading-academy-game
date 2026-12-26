import type { Scene } from "@babylonjs/core/scene";
import type { Animation } from "@babylonjs/core/Animations/animation";
import { ImportMeshAsync } from "@babylonjs/core/Loading/sceneLoader";
import { Matrix, Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { AbstractMesh } from "@babylonjs/core/Meshes/abstractMesh";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import { type Leg, plantFoot, refreshWorldMatrix } from "./legIk";

/** Un'animazione del GLB, campionabile a qualunque tempo. */
interface Clip {
  from: number;
  fps: number;
  duration: number;
  /** Per ogni canale del personaggio, l'animazione di questa clip (o null). */
  channels: (Animation | null)[];
}

interface Channel {
  target: Record<string, unknown>;
  property: "rotationQuaternion" | "position" | "scaling";
}

/**
 * Punta e tacco delle ruote rispetto alla caviglia, negli assi del glTF (m): dove il pattino tocca terra.
 * Vengono da pattino_aggressive.py; un pattino con altre misure avrà le sue.
 */
const WHEEL_CONTACTS = [new Vector3(0, -0.164, 0.21), new Vector3(0, -0.164, -0.09)];

/** Ossa intermedie (add_half_bones in personaggio.py): ognuna ruota di metà rispetto alla sua articolazione. */
const HALF_BONES = [["hip_half_l", "thigh_l"], ["hip_half_r", "thigh_r"], ["knee_half_l", "calf_l"], ["knee_half_r", "calf_r"]];

/**
 * Personaggio caricato da GLB, con le animazioni fuse a mano: ogni fotogramma si chiede a
 * ogni clip la posa al suo tempo e le pose si mescolano con i pesi. Così ogni clip ha il suo
 * tempo (cicli, clip eseguite una volta e ferme in fondo) senza dipendere dai gruppi di
 * animazione di Babylon, che restano fermi.
 */
export class Avatar {
  private readonly channels: Channel[] = [];
  private readonly clips = new Map<string, Clip>();
  private readonly q = new Quaternion();
  private readonly v = new Vector3();

  /** Ossa dello scheletro per nome (i nodi che le animazioni muovono). */
  readonly bones = new Map<string, TransformNode>();

  /** I due pattini: il piede e i punti che toccano terra, nel suo spazio. */
  private readonly skates: { foot: TransformNode; contacts: Vector3[] }[] = [];

  /** Le ossa intermedie, con l'articolazione che seguono e la sua rotazione a riposo. */
  private readonly halves: { half: TransformNode; joint: TransformNode; rest: Quaternion }[] = [];

  private readonly legs: Leg[] = [];

  private constructor(readonly root: AbstractMesh) {}

  static async load(scene: Scene, url: string): Promise<Avatar> {
    const result = await ImportMeshAsync(url, scene);
    const avatar = new Avatar(result.meshes[0]); // "__root__": converte gli assi del glTF
    avatar.root.name = "avatar";
    for (const mesh of result.meshes) {
      mesh.isPickable = false;
      mesh.alwaysSelectAsActiveMesh = true; // con il corpo inerte le ossa escono dai limiti della posa a riposo
    }
    for (const skeleton of result.skeletons) {
      for (const bone of skeleton.bones) {
        const node = bone.getTransformNode();
        if (node instanceof TransformNode) avatar.bones.set(bone.name, node);
      }
    }
    for (const name of ["foot_l", "foot_r"]) {
      const foot = avatar.bones.get(name);
      if (!foot) continue;
      const world = refreshWorldMatrix(foot);
      const toFoot = Matrix.Invert(world);
      const contacts = WHEEL_CONTACTS.map((offset) => {
        const point = Vector3.TransformNormal(offset, avatar.root.getWorldMatrix()).add(world.getTranslation());
        return Vector3.TransformCoordinates(point, toFoot);
      });
      avatar.skates.push({ foot, contacts });
    }
    for (const side of ["l", "r"]) {
      const [thigh, calf, foot] = ["thigh", "calf", "foot"].map((name) => avatar.bones.get(`${name}_${side}`));
      if (thigh && calf && foot) avatar.legs.push({ thigh, calf, foot });
    }
    for (const [name, jointName] of HALF_BONES) {
      const [half, joint] = [avatar.bones.get(name), avatar.bones.get(jointName)];
      if (half?.rotationQuaternion && joint?.rotationQuaternion) {
        avatar.halves.push({ half, joint, rest: joint.rotationQuaternion.clone() });
      }
    }
    const index = new Map<string, number>();
    for (const group of result.animationGroups) {
      group.stop();
      const channels: (Animation | null)[] = [];
      for (const { target, animation } of group.targetedAnimations) {
        const property = animation.targetProperty as Channel["property"];
        const key = `${target.uniqueId ?? target.name}:${property}`;
        let i = index.get(key);
        if (i === undefined) {
          i = avatar.channels.push({ target, property }) - 1;
          index.set(key, i);
        }
        channels[i] = animation;
      }
      const fps = group.targetedAnimations[0]?.animation.framePerSecond ?? 60;
      avatar.clips.set(group.name, { from: group.from, fps, duration: (group.to - group.from) / fps, channels });
    }
    for (const clip of avatar.clips.values()) {
      for (let i = 0; i < avatar.channels.length; i++) clip.channels[i] ??= null;
    }
    return avatar;
  }

  has(name: string): boolean {
    return this.clips.has(name);
  }

  duration(name: string): number {
    return this.clips.get(name)?.duration ?? 0;
  }

  /** Porta le ossa intermedie a metà delle loro articolazioni: le animazioni lo fanno già, il corpo inerte no. */
  followJoints(): void {
    for (const { half, joint, rest } of this.halves) {
      Quaternion.SlerpToRef(rest, joint.rotationQuaternion!, 0.5, half.rotationQuaternion!);
    }
  }

  /** Muove il corpo con `move` lasciando i pattini dove sono: si piegano anche e ginocchia. */
  keepingFeet(move: () => void): void {
    const planted = this.legs.map(({ foot }) => refreshWorldMatrix(foot).clone());
    move();
    this.legs.forEach((leg, i) => plantFoot(leg, planted[i], this.root));
    this.followJoints();
  }

  /** Quota del punto più basso dei pattini nella posa attuale, rispetto a un piano (m, negativa se affonda). */
  skateHeight(origin: Vector3, up: Vector3): number {
    let lowest = Number.POSITIVE_INFINITY;
    for (const { foot, contacts } of this.skates) {
      const world = refreshWorldMatrix(foot);
      for (const contact of contacts) {
        Vector3.TransformCoordinatesToRef(contact, world, this.v);
        lowest = Math.min(lowest, Vector3.Dot(this.v.subtractInPlace(origin), up));
      }
    }
    return lowest;
  }

  /** Mescola le clip: per ciascuna peso e tempo (s, già riportato dentro la clip). */
  pose(entries: readonly { name: string; weight: number; time: number }[]): void {
    const active = entries
      .map((e) => ({ clip: this.clips.get(e.name), weight: e.weight, time: e.time }))
      .filter((e) => e.clip && e.weight > 1e-3);
    if (active.length === 0) return;
    for (let i = 0; i < this.channels.length; i++) {
      const channel = this.channels[i];
      const rotation = channel.property === "rotationQuaternion";
      let total = 0;
      if (rotation) this.q.set(0, 0, 0, 0);
      else this.v.setAll(0);
      for (const { clip, weight, time } of active) {
        const animation = clip!.channels[i];
        if (!animation) continue;
        const value = animation.evaluate(clip!.from + time * clip!.fps);
        total += weight;
        if (rotation) {
          const q = value as Quaternion;
          const sign = Quaternion.Dot(this.q, q) < 0 ? -weight : weight;
          this.q.set(this.q.x + q.x * sign, this.q.y + q.y * sign, this.q.z + q.z * sign, this.q.w + q.w * sign);
        } else {
          (value as Vector3).scaleAndAddToRef(weight, this.v);
        }
      }
      if (total === 0) continue;
      if (rotation) {
        const target = channel.target.rotationQuaternion as Quaternion | null;
        this.q.normalize();
        if (target) target.copyFrom(this.q);
        else channel.target.rotationQuaternion = this.q.clone();
      } else {
        (channel.target[channel.property] as Vector3).copyFrom(this.v.scaleInPlace(1 / total));
      }
    }
  }
}
