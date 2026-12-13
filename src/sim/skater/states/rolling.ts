import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import type { InputFrame } from "../../../core/actions";
import { FAKIE_MIN_SPEED } from "../constants";
import { applyFriction, moveOnGround, reduceSpeed } from "../motor";
import { applyGrip, projectOnPlane, rotateAround, turnRate } from "../skaterMath";
import type { Skater } from "../Skater";
import { tryStartGrind } from "./grinding";
import type { SkaterStateBehavior } from "./types";

/** A terra: spinta, frenata, curve, pendenze, salto caricato (ADR 0005). */
export const rolling: SkaterStateBehavior = {
  name: "rolling",

  enter(s) {
    s.vertLaunch = false;
    s.coyoteTimer = 0;
  },

  step(s, dt, input) {
    const { movement } = s.tuning;
    const n = s.groundNormal;

    // Curve: ruotare i pattini ruota allo stesso modo la marcia, anche in fakie,
    // così lo stick a destra porta sempre a destra la direzione di marcia.
    if (input.move.x !== 0) {
      s.heading = rotateAround(s.heading, n, input.move.x * turnRate(s.speed, movement) * dt);
    }

    pushOrBrake(s, dt, input.move.y);

    // Gravità lungo la pendenza (pumping, rampe)
    s.velocity.addInPlace(projectOnPlane(s.gravity, n).scale(dt));

    // Tenuta delle ruote e direzione di marcia
    s.velocity = applyGrip(s.velocity, s.heading, movement.grip, dt);
    if (s.speed > FAKIE_MIN_SPEED) s.fakie = Vector3.Dot(s.velocity, s.heading) < 0;

    applyFriction(s, dt, movement.rollingFriction);

    // Grind chiesto in aria o subito dopo il contatto: vale ancora per il buffer
    s.sinceLanding += dt;
    if (s.grindRequest) {
      if (s.sinceLanding > s.tuning.grind.inputBuffer) s.grindRequest = null;
      else if (tryStartGrind(s, dt)) return;
    }

    if (chargeAndJump(s, dt, input)) return;
    moveOnGround(s, dt);
  },
};

/**
 * Avanti (+) spinge verso la punta dei pattini, indietro (-) verso i talloni (fakie),
 * anche da fermo. Se si va nel verso opposto a quello comandato, prima si frena fino a
 * fermarsi, poi si riparte nell'altro verso.
 */
function pushOrBrake(s: Skater, dt: number, command: number): void {
  if (command === 0) return;
  const { movement } = s.tuning;
  const direction = Math.sign(command);
  const along = Vector3.Dot(s.velocity, s.heading) * direction;
  if (along < 0) {
    s.drive = { kind: "brake", amount: Math.abs(command) };
    reduceSpeed(s, movement.brakeDeceleration * Math.abs(command) * dt);
    return;
  }
  s.drive = { kind: "push", amount: Math.abs(command) };
  if (s.speed <= FAKIE_MIN_SPEED) s.fakie = direction < 0;
  if (along < movement.maxPushSpeed) {
    s.velocity.addInPlace(s.heading.scale(direction * movement.pushAcceleration * Math.abs(command) * dt));
  }
}

/** Salto: si carica tenendo premuto, parte al rilascio (o subito se era nel buffer). */
function chargeAndJump(s: Skater, dt: number, input: InputFrame): boolean {
  if (input.buttons.jump.down) {
    s.jumpCharge = Math.min(s.jumpCharge + dt, s.tuning.jump.chargeTime);
  }
  if (input.buttons.jump.released || s.pendingJump) {
    s.pendingJump = false;
    s.jump(s.groundNormal);
    return true;
  }
  return false;
}
