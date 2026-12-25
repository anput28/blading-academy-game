/**
 * Ossa dello scheletro "game engine" di MPFB che servono al corpo inerte (ragdoll.ts). Stanno a parte,
 * senza Babylon, perché le usa anche il controllo degli asset (scripts/assets/validate.ts).
 */
export const RAGDOLL_BONES = [
  "pelvis",
  "spine_01",
  "neck_01",
  "head",
  "upperarm_l",
  "upperarm_r",
  "lowerarm_l",
  "lowerarm_r",
  "hand_l",
  "hand_r",
  "thigh_l",
  "thigh_r",
  "calf_l",
  "calf_r",
  "foot_l",
  "foot_r",
  "ball_l",
  "ball_r",
] as const;
export type RagdollBone = (typeof RAGDOLL_BONES)[number];
