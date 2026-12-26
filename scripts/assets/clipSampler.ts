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
  /** Quota del punto più basso di tutto il corpo, vestiti compresi (m). */
  lowest(): number;
  /** Punti fitti su tutta la superficie di un pattino, per misurare quanto dista da un ostacolo (m). */
  skateSurface(side: Side): Vec3[];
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
  const body = bodyVertices(doc);
  const surfaces: Partial<Record<Side, Vec3[]>> = {};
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
      lowest: () => {
        const heights = joints.map((joint, j) => heightRow(matrices.get(joint.getName())!, body.inverses[j]));
        const height = ({ point: [x, y, z], influences }: BodyVertex) =>
          influences.reduce((sum, [j, weight]) => sum + weight * (heights[j][0] * x + heights[j][1] * y + heights[j][2] * z + heights[j][3]), 0);
        return body.vertices.reduce((low, vertex) => Math.min(low, height(vertex)), Number.POSITIVE_INFINITY);
      },
      skateSurface: (side) => {
        const matrix = matrices.get(`foot_${side}`)!;
        return (surfaces[side] ??= skateSurfacePoints(doc, side)).map((p) => transform(matrix, p));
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

interface BodyVertex {
  point: Vec3;
  /** Le ossa che lo muovono, con il loro peso. */
  influences: [joint: number, weight: number][];
}

/** Tutti i vertici della mesh a riposo e, per ogni osso, la matrice che li porta nel suo spazio. */
function bodyVertices(doc: Document): { vertices: BodyVertex[]; inverses: number[][] } {
  const skin = doc.getRoot().listSkins()[0];
  const inverses = skin.listJoints().map((_, j) => skin.getInverseBindMatrices()!.getElement<number[]>(j, []));
  const vertices = doc.getRoot().listMeshes().flatMap((mesh) => mesh.listPrimitives()).flatMap((primitive) => {
    const [position, joints, weights] = ["POSITION", "JOINTS_0", "WEIGHTS_0"].map((name) => primitive.getAttribute(name)!);
    return Array.from({ length: position.getCount() }, (_, i): BodyVertex => {
      const share = weights.getElement<number[]>(i, []);
      const total = share.reduce((a, b) => a + b, 0);
      const influences = joints.getElement<number[]>(i, []).map((joint, k): [number, number] => [joint, share[k] / total]);
      return { point: position.getElement<number[]>(i, []) as Vec3, influences: influences.filter(([, weight]) => weight > 0) };
    });
  });
  return { vertices, inverses };
}

/** La riga della quota (Y) nel prodotto di due matrici 4×4 per colonne: prima b, poi a. */
function heightRow(a: readonly number[], b: readonly number[]): number[] {
  return [0, 1, 2, 3].map((column) => [0, 1, 2, 3].reduce((sum, k) => sum + a[1 + 4 * k] * b[4 * column + k], 0));
}

/** I vertici del pattino, nello spazio dell'osso del piede a cui sono fissati. */
function skatePoints(doc: Document, side: Side): Vec3[] {
  const points = skateVertices(doc, side).flatMap(({ vertices }) => [...vertices.values()]);
  if (points.length === 0) throw new Error(`nessun vertice fissato a foot_${side}`);
  return points;
}

const SURFACE_STEP = 0.004; // distanza massima tra due punti sulla superficie del pattino (m)

/** Punti fitti sui triangoli del pattino: dove tocca un ostacolo spesso non c'è un vertice. */
function skateSurfacePoints(doc: Document, side: Side): Vec3[] {
  return skateVertices(doc, side).flatMap(({ primitive, vertices }) => {
    const indices = primitive.getIndices()!.getArray()!;
    const points: Vec3[] = [];
    for (let i = 0; i < indices.length; i += 3) {
      const [a, b, c] = [0, 1, 2].map((k) => vertices.get(indices[i + k]));
      if (!a || !b || !c) continue;
      const longest = Math.max(...[[a, b], [b, c], [c, a]].map(([p, q]) => Math.hypot(...p.map((x, k) => x - q[k]))));
      const n = Math.max(1, Math.ceil(longest / SURFACE_STEP));
      for (let u = 0; u <= n; u++) {
        for (let v = 0; v <= n - u; v++) points.push(a.map((x, k) => x + ((b[k] - x) * u + (c[k] - x) * v) / n) as Vec3);
      }
    }
    return points;
  });
}

/** Per ogni pezzo della mesh, i vertici fissati al piede (per indice), nello spazio del suo osso. */
function skateVertices(doc: Document, side: Side): { primitive: Primitive; vertices: Map<number, Vec3> }[] {
  const skin = doc.getRoot().listSkins()[0];
  const index = skin.listJoints().findIndex((joint) => joint.getName() === `foot_${side}`);
  const inverse = skin.getInverseBindMatrices()!.getElement(index, []);
  const primitives = doc.getRoot().listMeshes().flatMap((mesh) => mesh.listPrimitives());
  return primitives.map((primitive) => {
    const [position, joints, weights] = ["POSITION", "JOINTS_0", "WEIGHTS_0"].map((name) => primitive.getAttribute(name)!);
    const vertices = new Map<number, Vec3>();
    for (let i = 0; i < position.getCount(); i++) {
      const slot = joints.getElement<number[]>(i, []).indexOf(index);
      if (slot >= 0 && weights.getElement<number[]>(i, [])[slot] > 0.99) {
        vertices.set(i, transform(inverse, position.getElement<number[]>(i, []) as Vec3));
      }
    }
    return { primitive, vertices };
  });
}

function transform(m: readonly number[], [x, y, z]: Vec3): Vec3 {
  return [0, 1, 2].map((r) => m[r] * x + m[4 + r] * y + m[8 + r] * z + m[12 + r]) as Vec3;
}
