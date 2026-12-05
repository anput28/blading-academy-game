import { applyFriction, sweep } from "../motor";
import { projectOnPlane } from "../skaterMath";
import type { SkaterStateBehavior } from "./types";

/** Decelerazione mentre lo skater è a terra dopo una caduta (m/s²). */
const BAIL_DECELERATION = 3;
/** Velocità conservata nell'istante della caduta. */
const BAIL_SPEED_KEPT = 0.3;

/** Caduta: lo skater scivola fino a fermarsi, poi si rialza nell'ultimo punto sicuro (ADR 0005). */
export const bailing: SkaterStateBehavior = {
  name: "bailing",

  enter(s) {
    s.bailTimer = s.tuning.bail.duration;
    s.velocity.scaleInPlace(BAIL_SPEED_KEPT);
    s.jumpCharge = 0;
    s.pendingJump = false;
  },

  step(s, dt) {
    s.bailTimer -= dt;
    s.velocity.addInPlace(s.gravity.scale(dt));
    applyFriction(s, dt, BAIL_DECELERATION);
    sweep(s, s.velocity.scale(dt), (hit) => {
      s.velocity = projectOnPlane(s.velocity, hit.normal);
      return false;
    });
    if (s.bailTimer <= 0) s.respawn();
  },
};
