import type { Scene } from "@babylonjs/core/scene";
import { Matrix, Quaternion, Vector3 } from "@babylonjs/core/Maths/math.vector";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode";
import { PhysicsBody } from "@babylonjs/core/Physics/v2/physicsBody";
import { PhysicsShapeCapsule } from "@babylonjs/core/Physics/v2/physicsShape";
import { Physics6DoFConstraint, type Physics6DoFLimit } from "@babylonjs/core/Physics/v2/physicsConstraint";
import { PhysicsConstraintAxis, PhysicsMotionType } from "@babylonjs/core/Physics/v2/IPhysicsEnginePlugin";
import { RAGDOLL_COLLISION_GROUP } from "../core/config";
import type { RagdollBone } from "./ragdollBones";

/** Un pezzo rigido del corpo: capsula fra due punti (nomi di ossa), con l'osso che muove. */
interface PartSpec {
  name: string;
  bone: RagdollBone;
  from: (p: Points) => Vector3;
  to: (p: Points) => Vector3;
  radius: number;
  mass: number;
}

/** Giunto fra due pezzi, nel punto in cui inizia l'osso del figlio. */
interface JointSpec {
  parent: string;
  child: string;
  /** Snodo a cerniera (gomito, ginocchio): piegatura massima in radianti; se assente è uno snodo sferico. */
  hinge?: number;
  /** Snodo sferico: ampiezza massima (rad) dell'oscillazione e della torsione. */
  swing?: number;
  twist?: number;
}

type Points = (bone: RagdollBone) => Vector3;

const UP = new Vector3(0, 1, 0);

function along(p: Points, a: RagdollBone, b: RagdollBone, extra: number): Vector3 {
  const pa = p(a);
  const pb = p(b);
  return pb.add(pb.subtract(pa).normalize().scale(extra));
}

const PARTS: PartSpec[] = [
  { name: "pelvis", bone: "pelvis", from: (p) => p("thigh_l"), to: (p) => p("thigh_r"), radius: 0.11, mass: 11 },
  { name: "torso", bone: "spine_01", from: (p) => p("spine_01").add(UP.scale(0.05)), to: (p) => p("neck_01").subtract(UP.scale(0.08)), radius: 0.14, mass: 24 },
  { name: "head", bone: "neck_01", from: (p) => p("neck_01").add(UP.scale(0.06)), to: (p) => along(p, "neck_01", "head", 0.1), radius: 0.1, mass: 5 },
  ...(["l", "r"] as const).flatMap((s): PartSpec[] => [
    { name: `upperarm_${s}`, bone: `upperarm_${s}`, from: (p) => p(`upperarm_${s}`), to: (p) => p(`lowerarm_${s}`), radius: 0.05, mass: 2.2 },
    { name: `lowerarm_${s}`, bone: `lowerarm_${s}`, from: (p) => p(`lowerarm_${s}`), to: (p) => along(p, `lowerarm_${s}`, `hand_${s}`, 0.08), radius: 0.045, mass: 1.6 },
    { name: `thigh_${s}`, bone: `thigh_${s}`, from: (p) => p(`thigh_${s}`), to: (p) => p(`calf_${s}`), radius: 0.075, mass: 8 },
    { name: `calf_${s}`, bone: `calf_${s}`, from: (p) => p(`calf_${s}`), to: (p) => p(`foot_${s}`), radius: 0.06, mass: 3.5 },
    // il pattino: dal tallone alla punta, all'altezza delle ruote
    { name: `foot_${s}`, bone: `foot_${s}`, from: (p) => p(`foot_${s}`).subtract(UP.scale(0.08)), to: (p) => p(`ball_${s}`).subtract(UP.scale(0.03)), radius: 0.065, mass: 2.5 },
  ]),
];

const JOINTS: JointSpec[] = [
  { parent: "pelvis", child: "torso", swing: 0.5, twist: 0.4 },
  { parent: "torso", child: "head", swing: 0.6, twist: 0.7 },
  ...(["l", "r"] as const).flatMap((s): JointSpec[] => [
    { parent: "torso", child: `upperarm_${s}`, swing: 1.5, twist: 0.8 },
    { parent: `upperarm_${s}`, child: `lowerarm_${s}`, hinge: 2.5 },
    { parent: "pelvis", child: `thigh_${s}`, swing: 1.1, twist: 0.4 },
    { parent: `thigh_${s}`, child: `calf_${s}`, hinge: 2.4 },
    { parent: `calf_${s}`, child: `foot_${s}`, swing: 0.35, twist: 0.2 },
  ]),
];

const LINEAR_DAMPING = 0.1;
const ANGULAR_DAMPING = 2;
const FRICTION = 0.7;

interface Part {
  spec: PartSpec;
  node: TransformNode;
  body: PhysicsBody;
  shape: PhysicsShapeCapsule;
  /** Matrice dell'osso rispetto al pezzo, fissata all'inizio della caduta. */
  offset: Matrix;
  bone: TransformNode;
}

/**
 * Corpo inerte durante la caduta: pezzi rigidi di Havok uniti da giunti con i limiti di un
 * corpo umano, che partono dalla posa e dalla velocità del momento in cui si cade. A ogni
 * fotogramma le ossa del personaggio copiano la posizione dei pezzi.
 */
export class Ragdoll {
  private readonly parts = new Map<string, Part>();
  private readonly constraints: Physics6DoFConstraint[] = [];
  /** Trasformazioni locali delle ossa mosse, da ripristinare alla fine. */
  private readonly saved: { bone: TransformNode; position: Vector3; rotation: Quaternion; scaling: Vector3 }[] = [];
  private readonly world = new Matrix();
  private readonly local = new Matrix();

  constructor(
    scene: Scene,
    private readonly bones: Map<string, TransformNode>,
    velocity: Vector3,
    spin: Vector3,
  ) {
    for (const bone of bones.values()) bone.computeWorldMatrix(true);
    const points: Points = (name) => this.bone(name).getAbsolutePosition().clone();

    for (const spec of PARTS) {
      const a = spec.from(points);
      const b = spec.to(points);
      const center = a.add(b).scale(0.5);
      // pezzi creati senza rotazione: i loro assi locali sono quelli del mondo
      const node = new TransformNode(`ragdoll-${spec.name}`, scene);
      node.position.copyFrom(center);
      node.rotationQuaternion = Quaternion.Identity();
      node.computeWorldMatrix(true);
      const shape = new PhysicsShapeCapsule(a.subtract(center), b.subtract(center), spec.radius, scene);
      shape.filterMembershipMask = RAGDOLL_COLLISION_GROUP;
      shape.filterCollideMask = ~RAGDOLL_COLLISION_GROUP;
      shape.material = { friction: FRICTION, restitution: 0.05 };
      const body = new PhysicsBody(node, PhysicsMotionType.DYNAMIC, false, scene);
      body.shape = shape;
      body.setMassProperties({ mass: spec.mass });
      body.setLinearDamping(LINEAR_DAMPING);
      body.setAngularDamping(ANGULAR_DAMPING);
      body.setLinearVelocity(velocity.add(Vector3.Cross(spin, center.subtract(points("pelvis")))));
      body.setAngularVelocity(spin);
      const bone = this.bone(spec.bone);
      const offset = bone.getWorldMatrix().multiply(Matrix.Translation(-center.x, -center.y, -center.z));
      this.parts.set(spec.name, { spec, node, body, shape, offset, bone });
      this.saved.push({
        bone,
        position: bone.position.clone(),
        rotation: (bone.rotationQuaternion ?? Quaternion.Identity()).clone(),
        scaling: bone.scaling.clone(),
      });
    }

    for (const joint of JOINTS) this.connect(scene, joint, points);
  }

  /** Posa le ossa come i pezzi del corpo (dal bacino verso le estremità). */
  sync(): void {
    for (const part of this.parts.values()) {
      part.offset.multiplyToRef(part.node.computeWorldMatrix(true), this.world);
      const parent = part.bone.parent as TransformNode | null;
      if (parent) {
        refreshWorld(parent);
        this.world.multiplyToRef(parent.getWorldMatrix().clone().invert(), this.local);
      } else {
        this.local.copyFrom(this.world);
      }
      part.bone.rotationQuaternion ??= Quaternion.Identity();
      this.local.decompose(part.bone.scaling, part.bone.rotationQuaternion, part.bone.position);
      part.bone.computeWorldMatrix(true);
    }
  }

  /** Punto di riferimento per la camera: il bacino. */
  get focus(): Vector3 {
    return this.parts.get("pelvis")!.node.position;
  }

  /** Toglie i pezzi dalla fisica e rimette le ossa com'erano all'inizio della caduta. */
  dispose(): void {
    for (const c of this.constraints) c.dispose();
    for (const part of this.parts.values()) {
      part.body.dispose();
      part.shape.dispose();
      part.node.dispose();
    }
    for (const s of this.saved) {
      s.bone.position.copyFrom(s.position);
      s.bone.rotationQuaternion?.copyFrom(s.rotation);
      s.bone.scaling.copyFrom(s.scaling);
    }
  }

  private connect(scene: Scene, joint: JointSpec, points: Points): void {
    const parent = this.parts.get(joint.parent)!;
    const child = this.parts.get(joint.child)!;
    const pivot = points(child.spec.bone);
    const childDir = child.spec.to(points).subtract(child.spec.from(points)).normalize();
    const parentDir = parent.spec.to(points).subtract(parent.spec.from(points)).normalize();
    const locked = (axis: PhysicsConstraintAxis): Physics6DoFLimit => ({ axis, minLimit: 0, maxLimit: 0 });
    const limits: Physics6DoFLimit[] = [
      locked(PhysicsConstraintAxis.LINEAR_X),
      locked(PhysicsConstraintAxis.LINEAR_Y),
      locked(PhysicsConstraintAxis.LINEAR_Z),
    ];
    let axis: Vector3;
    let perp: Vector3;
    if (joint.hinge !== undefined) {
      // cerniera: asse perpendicolare ai due segmenti; si piega solo nel verso in cui è già piegata
      axis = Vector3.Cross(parentDir, childDir);
      if (axis.length() < 0.05) axis = Vector3.Cross(parentDir, Math.abs(parentDir.y) < 0.9 ? UP : new Vector3(1, 0, 0));
      axis.normalize();
      perp = childDir;
      const bent = Math.acos(Math.min(1, Math.max(-1, Vector3.Dot(parentDir, childDir))));
      limits.push(
        { axis: PhysicsConstraintAxis.ANGULAR_X, minLimit: -joint.hinge + bent, maxLimit: bent - 0.02 },
        { axis: PhysicsConstraintAxis.ANGULAR_Y, minLimit: -0.05, maxLimit: 0.05 },
        { axis: PhysicsConstraintAxis.ANGULAR_Z, minLimit: -0.05, maxLimit: 0.05 },
      );
    } else {
      // snodo sferico: torsione attorno all'osso del figlio, oscillazione limitata attorno agli altri assi
      axis = childDir;
      perp = Vector3.Cross(childDir, Math.abs(childDir.y) < 0.9 ? UP : new Vector3(1, 0, 0)).normalize();
      const swing = joint.swing ?? 0.5;
      const twist = joint.twist ?? 0.3;
      limits.push(
        { axis: PhysicsConstraintAxis.ANGULAR_X, minLimit: -twist, maxLimit: twist },
        { axis: PhysicsConstraintAxis.ANGULAR_Y, minLimit: -swing, maxLimit: swing },
        { axis: PhysicsConstraintAxis.ANGULAR_Z, minLimit: -swing, maxLimit: swing },
      );
    }
    const constraint = new Physics6DoFConstraint(
      {
        pivotA: pivot.subtract(parent.node.position),
        pivotB: pivot.subtract(child.node.position),
        axisA: axis,
        axisB: axis,
        perpAxisA: perp,
        perpAxisB: perp,
        collision: false,
      },
      limits,
      scene,
    );
    parent.body.addConstraint(child.body, constraint);
    this.constraints.push(constraint);
  }

  private bone(name: RagdollBone): TransformNode {
    const bone = this.bones.get(name);
    if (!bone) throw new Error(`Ragdoll: osso mancante "${name}"`);
    return bone;
  }
}

/** Ricalcola la matrice di un nodo partendo dalla radice, così riflette le ossa appena mosse. */
function refreshWorld(node: TransformNode): void {
  const chain: TransformNode[] = [];
  for (let n: TransformNode | null = node; n; n = n.parent as TransformNode | null) chain.push(n);
  for (let i = chain.length - 1; i >= 0; i--) chain[i].computeWorldMatrix(true);
}
