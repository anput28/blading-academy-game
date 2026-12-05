import type { ButtonAction } from "../../core/actions";

/**
 * Mappature dei dispositivi (vedi tabella "Schema comandi per piattaforma"
 * in docs/input-system.md). Sono dati: per cambiare un comando si modifica solo questo file.
 */

/** Tastiera: si usa `KeyboardEvent.code`, indipendente dal layout (QWERTY, AZERTY…). */
export const KEYBOARD_BUTTONS: Record<ButtonAction, readonly string[]> = {
  jump: ["Space"],
  soul: ["KeyJ"],
  groove: ["KeyK"],
  grab: ["KeyI"],
  page2: ["ShiftLeft", "ShiftRight"],
  style: ["KeyL"],
};

export const KEYBOARD_MOVE = {
  up: ["KeyW", "ArrowUp"],
  down: ["KeyS", "ArrowDown"],
  left: ["KeyA", "ArrowLeft"],
  right: ["KeyD", "ArrowRight"],
} as const;

/** Gamepad con mappatura "standard" del W3C (Xbox: A B X Y, PlayStation: Croce Cerchio Quadrato Triangolo). */
export const GAMEPAD_BUTTONS: Record<ButtonAction, readonly number[]> = {
  jump: [0], // A / Croce
  groove: [1], // B / Cerchio
  soul: [2], // X / Quadrato
  grab: [3], // Y / Triangolo
  style: [4], // LB / L1
  page2: [5], // RB / R1
};

export const GAMEPAD_DPAD = { up: 12, down: 13, left: 14, right: 15 } as const;
export const GAMEPAD_STICK_AXES = { x: 0, y: 1 } as const;
export const GAMEPAD_DEADZONE = 0.15;
