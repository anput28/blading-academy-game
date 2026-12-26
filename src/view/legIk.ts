import { Matrix, Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";

export interface Leg {
  thigh: TransformNode;
  calf: TransformNode;
  foot: TransformNode;
}

const MAX_REACH = 0.999; // la gamba non arriva mai del tutto dritta, dove il ginocchio non avrebbe più un verso

/** La matrice di un nodo appena mosso, ricalcolata con tutti i nodi sopra di lui. */
export function refreshWorldMatrix(node: TransformNode): Matrix {
  if (node.parent instanceof TransformNode) refreshWorldMatrix(node.parent);
  return node.computeWorldMatrix(true);
}

/**
 * Riporta il piede dov'era (`target`, matrice nel mondo) dopo che il bacino si è mosso: piega anca e ginocchio nel piano
 * in cui la gamba è già piegata. I conti si fanno nello spazio di `root`, che nel glTF è specchiato rispetto al mondo.
 */
export function plantFoot({ thigh, calf, foot }: Leg, target: Matrix, root: TransformNode): void {
  refreshWorldMatrix(foot);
  const toRoot = Matrix.Invert(root.getWorldMatrix());
  const local = (world: Matrix) => {
    const [position, rotation] = [new Vector3(), new Quaternion()];
    world.multiply(toRoot).decompose(undefined, rotation, position);
    return { position, rotation };
  };
  const [h, k, a, goal] = [thigh, calf, foot].map((node) => local(node.getWorldMatrix())).concat(local(target));
  const parent = local((thigh.parent as TransformNode).getWorldMatrix()).rotation;

  const [upper, lower] = [Vector3.Distance(h.position, k.position), Vector3.Distance(k.position, a.position)];
  const toGoal = goal.position.subtract(h.position);
  const reach = Math.min(toGoal.length(), (upper + lower) * MAX_REACH);
  toGoal.normalize();

  // tutta la gamba gira verso il punto d'arrivo, poi il ginocchio si apre o si chiude quanto serve
  const swing = between(a.position.subtract(h.position), toGoal);
  const thighDirection = rotate(k.position.subtract(h.position), swing);
  const hinge = Vector3.Cross(thighDirection, toGoal).normalize();
  const angle = Math.acos(Math.min(1, Math.max(-1, (upper ** 2 + reach ** 2 - lower ** 2) / (2 * upper * reach))));
  const newThigh = rotate(toGoal, Quaternion.RotationAxis(hinge, -angle)).scale(upper);
  const newCalf = toGoal.scale(reach).subtract(newThigh);
  const thighRotation = between(thighDirection, newThigh).multiply(swing).multiply(h.rotation);
  const calfDirection = rotate(a.position.subtract(k.position), swing);
  const calfRotation = between(calfDirection, newCalf).multiply(swing).multiply(k.rotation);

  thigh.rotationQuaternion = Quaternion.Inverse(parent).multiply(thighRotation).normalize();
  calf.rotationQuaternion = Quaternion.Inverse(thighRotation).multiply(calfRotation).normalize();
  foot.rotationQuaternion = Quaternion.Inverse(calfRotation).multiply(goal.rotation).normalize();
}

function between(from: Vector3, to: Vector3): Quaternion {
  return Quaternion.FromUnitVectorsToRef(from.normalizeToNew(), to.normalizeToNew(), new Quaternion());
}

function rotate(v: Vector3, q: Quaternion): Vector3 {
  return v.rotateByQuaternionToRef(q, new Vector3());
}
