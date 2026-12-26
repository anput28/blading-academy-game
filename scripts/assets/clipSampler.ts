import type { Document, Primitive } from "@gltf-transform/core";

type Vec3 = [number, number, number];
type Quat = [number, number, number, number];
type Side = "l" | "r";

/** Assi del glTF: X verso la sinistra del personaggio, Y in alto, Z in avanti. */
export interface Frame {
  /** Posizione di un osso (m). */
  bone(name: string): Vec3;
  /** Dove punta il viso, come direzione. */
  gaze(): Vec3;
  /** Il punto più basso di un pattino (m). */
  skate(side: Side): Vec3;
}

/** I fotogrammi di un'animazione del file, uno per ogni chiave, con lo scheletro in posa. */
export function framesOf(doc: Document, clip: string): Frame[] {
  const animation = doc.getRoot().listAnimations().find((a) => a.getName() === clip);
  if (!animation) throw new Error(`animazione ${clip} non trovata`);
  const channels = animation.listChannels();
  const count = Math.max(...channels.map((c) => c.getSampler()!.getInput()!.getCount()));
  const joints = doc.getRoot().listSkins()[0].listJoints();
  const head = joints.findIndex((joint) => joint.getName() === "head");
  const headInverse: number[] = doc.getRoot().listSkins()[0].getInverseBindMatrices()!.getElement(head, []);
  const skates = { l: skatePoints(doc, "l"), r: skatePoints(doc, "r") };
  return Array.from({ length: count }, (_, i) => {
    for (const channel of channels) {
      const output = channel.getSampler()!.getOutput()!;
      const value: number[] = output.getElement(Math.min(i, output.getCount() - 1), []);
      const node = channel.getTargetNode()!;
      if (channel.getTargetPath() === "rotation") node.setRotation(value as Quat);
      else if (channel.getTargetPath() === "translation") node.setTranslation(value as Vec3);
      else if (channel.getTargetPath() === "scale") node.setScale(value as Vec3);
    }
    const matrices = new Map(joints.map((joint) => [joint.getName(), joint.getWorldMatrix()]));
    return {
      bone: (name) => transform(matrices.get(name)!, [0, 0, 0]),
      gaze: () => {
        // a riposo il viso guarda avanti (Z)
        const [from, to] = [[0, 0, 0], [0, 0, 1]].map((p) => transform(matrices.get("head")!, transform(headInverse, p as Vec3)));
        return to.map((x, i) => x - from[i]) as Vec3;
      },
      skate: (side) => {
        const matrix = matrices.get(`foot_${side}`)!;
        return skates[side].map((p) => transform(matrix, p)).reduce((low, p) => (p[1] < low[1] ? p : low));
      },
    };
  });
}

/** Angolo tra la linea delle spalle e quella dei fianchi, visto dall'alto (gradi, positivo se il busto gira a sinistra). */
export function shoulderTwist(frame: Frame): number {
  const heading = (left: Vec3, right: Vec3) => Math.atan2(-(left[2] - right[2]), left[0] - right[0]);
  const shoulders = heading(frame.bone("upperarm_l"), frame.bone("upperarm_r"));
  const hips = heading(frame.bone("thigh_l"), frame.bone("thigh_r"));
  return ((shoulders - hips) * 180) / Math.PI;
}

/** Lo sguardo in gradi: quanto è girato a sinistra (180 = all'indietro) e quanto punta in alto. */
export function gazeAngles(frame: Frame): { turn: number; up: number } {
  const [x, y, z] = frame.gaze();
  return { turn: (Math.atan2(x, z) * 180) / Math.PI, up: (Math.asin(y / Math.hypot(x, y, z)) * 180) / Math.PI };
}

/** I vertici del pattino, nello spazio dell'osso del piede a cui sono fissati. */
function skatePoints(doc: Document, side: Side): Vec3[] {
  const skin = doc.getRoot().listSkins()[0];
  const index = skin.listJoints().findIndex((joint) => joint.getName() === `foot_${side}`);
  const inverse = skin.getInverseBindMatrices()!.getElement(index, []);
  const primitives = doc.getRoot().listMeshes().flatMap((mesh) => mesh.listPrimitives());
  const points = primitives.flatMap((primitive) => [...rigidTo(primitive, index)]).map((p) => transform(inverse, p));
  if (points.length === 0) throw new Error(`nessun vertice fissato a foot_${side}`);
  return points;
}

function* rigidTo(primitive: Primitive, joint: number): Generator<Vec3> {
  const [position, joints, weights] = ["POSITION", "JOINTS_0", "WEIGHTS_0"].map((name) => primitive.getAttribute(name)!);
  for (let i = 0; i < position.getCount(); i++) {
    const slot = joints.getElement<number[]>(i, []).indexOf(joint);
    if (slot >= 0 && weights.getElement<number[]>(i, [])[slot] > 0.99) yield position.getElement<number[]>(i, []) as Vec3;
  }
}

function transform(m: readonly number[], [x, y, z]: Vec3): Vec3 {
  return [0, 1, 2].map((r) => m[r] * x + m[4 + r] * y + m[8 + r] * z + m[12 + r]) as Vec3;
}
