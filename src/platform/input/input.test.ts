import { describe, expect, it } from "vitest";
import { emptyRawInput } from "../../core/actions";
import { applyRadialDeadzone } from "./gamepad";
import { clampLength, mergeRawInputs, toInputFrame } from "./merge";

describe("clampLength", () => {
  it("normalizza la diagonale da tastiera", () => {
    const v = clampLength({ x: 1, y: 1 });
    expect(Math.hypot(v.x, v.y)).toBeCloseTo(1);
  });
  it("lascia invariati i vettori corti", () => {
    expect(clampLength({ x: 0.3, y: 0.4 })).toEqual({ x: 0.3, y: 0.4 });
  });
});

describe("mergeRawInputs", () => {
  it("unisce i pulsanti in OR e prende la direzione più inclinata", () => {
    const keyboard = emptyRawInput();
    keyboard.buttons.jump = true;
    keyboard.move = { x: 0, y: 0.2 };
    const pad = emptyRawInput();
    pad.buttons.soul = true;
    pad.move = { x: -0.8, y: 0 };

    const merged = mergeRawInputs([keyboard, pad]);
    expect(merged.buttons.jump).toBe(true);
    expect(merged.buttons.soul).toBe(true);
    expect(merged.buttons.groove).toBe(false);
    expect(merged.move).toEqual({ x: -0.8, y: 0 });
  });
});

describe("toInputFrame", () => {
  it("rileva pressione e rilascio per un solo passo", () => {
    const up = emptyRawInput();
    const down = emptyRawInput();
    down.buttons.jump = true;

    expect(toInputFrame(down, up).buttons.jump).toEqual({ down: true, pressed: true, released: false });
    expect(toInputFrame(down, down).buttons.jump).toEqual({ down: true, pressed: false, released: false });
    expect(toInputFrame(up, down).buttons.jump).toEqual({ down: false, pressed: false, released: true });
  });
});

describe("applyRadialDeadzone", () => {
  it("azzera i piccoli movimenti dello stick", () => {
    expect(applyRadialDeadzone({ x: 0.1, y: 0.05 }, 0.15)).toEqual({ x: 0, y: 0 });
  });
  it("riscala da 0 a 1 oltre la soglia", () => {
    const full = applyRadialDeadzone({ x: 1, y: 0 }, 0.15);
    expect(full.x).toBeCloseTo(1);
    const mid = applyRadialDeadzone({ x: 0, y: 0.575 }, 0.15);
    expect(mid.y).toBeCloseTo(0.5);
  });
});
