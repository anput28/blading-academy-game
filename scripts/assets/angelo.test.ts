import { statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { ANIMATION_TUNING, CLIPS, type ClipName } from "../../src/view/characterAnimation.ts";
import { COPING_REST } from "../../src/view/grindStance.ts";
import { type Frame, framesOf, gazeAngles, shoulderTwist } from "./clipSampler.ts";
import { createIO } from "./io.ts";
import { fileSizeError, validateDocument } from "./validate.ts";

/** Il file pubblicato, quello che carica il gioco. */
const FILE = path.resolve(import.meta.dirname, "../../public/assets/characters/angelo/angelo.glb");
const published = await (await createIO()).read(FILE);

/** Le animazioni in fakie a terra e in aria; quelle sui grind hanno i loro controlli. */
const FAKIE_CLIPS = CLIPS.filter((clip) => clip.includes("fakie") && !clip.startsWith("soul"));

describe("Angelo pubblicato", () => {
  it("supera il controllo dei personaggi", () => {
    expect(validateDocument(published, "character").errors).toEqual([]);
    expect(fileSizeError(statSync(FILE).size, "character")).toBeNull();
  });

  it("è a tinte unite: nessuna immagine, un solo materiale con i colori nei vertici", () => {
    expect(published.getRoot().listTextures()).toEqual([]);
    expect(published.getRoot().listMaterials()).toHaveLength(1);
    const primitives = published.getRoot().listMeshes().flatMap((mesh) => mesh.listPrimitives());
    expect(primitives.every((primitive) => primitive.getAttribute("COLOR_0") !== null)).toBe(true);
  });

  it.each(FAKIE_CLIPS)("%s: spalle girate a sinistra di 50-60 gradi rispetto ai fianchi", (clip) => {
    const twists = framesOf(published, clip).map(shoulderTwist);
    expect(Math.min(...twists)).toBeGreaterThanOrEqual(50);
    expect(Math.max(...twists)).toBeLessThanOrEqual(60);
  });
});

describe("Angelo pubblicato, sguardo in fakie", () => {
  it.each(FAKIE_CLIPS)("%s: guarda oltre la spalla sinistra, dove va, e non in alto", (clip) => {
    for (const { turn, up } of framesOf(published, clip).map(gazeAngles)) {
      expect(turn).toBeGreaterThan(112);
      expect(turn).toBeLessThan(130);
      expect(up).toBeGreaterThan(-5);
      expect(up).toBeLessThan(27);
    }
  });
});

describe.each<ClipName>(["idle", "push", "push_fakie", "brake", "brake_fakie"])("Angelo pubblicato, %s", (clip) => {
  const frames = framesOf(published, clip);

  it("si ripete senza scatti: posizioni e velocità tornano quelle dell'inizio", () => {
    const last = frames.length - 1;
    for (const bone of ["head", "pelvis", "hand_l", "hand_r", "foot_l", "foot_r"]) {
      expect(distance(frames[0].bone(bone), frames[last].bone(bone))).toBeLessThan(0.001);
      const jump = distance(step(frames[last - 1], frames[last], bone), step(frames[0], frames[1], bone));
      expect(jump, bone).toBeLessThan(0.012);
    }
  });

  it("un pattino è sempre in appoggio, e nessuno affonda", () => {
    for (const frame of frames) {
      const lowest = Math.min(frame.skate("l")[1], frame.skate("r")[1]);
      expect(lowest).toBeGreaterThan(-0.004);
      expect(lowest).toBeLessThan(0.004);
    }
  });

  it.runIf(clip !== "push")("tutti e due i pattini restano a terra", () => {
    for (const frame of frames) {
      expect(Math.max(frame.skate("l")[1], frame.skate("r")[1])).toBeLessThan(0.004);
    }
  });

  it("in ogni momento un pattino in appoggio porta il peso, senza scivolare di lato", () => {
    for (let i = 0; i < frames.length - 1; i++) {
      const steady = (["l", "r"] as const).some((side) =>
        frames[i].skate(side)[1] < 0.004 && Math.abs(step(frames[i], frames[i + 1], `foot_${side}`)[0]) < 0.002);
      expect(steady, `fotogramma ${i}`).toBe(true);
    }
  });
});

describe.each(["", "_fakie"])("Angelo pubblicato, salto%s", (stance) => {
  const clip = (name: string) => framesOf(published, `${name}${stance}`);
  const lowest = (frame: Frame) => Math.min(frame.skate("l")[1], frame.skate("r")[1]);

  it.each(["jump_charge", "land_impact", "land_recover"])("%s: tutti e due i pattini a terra, senza affondare", (name) => {
    for (const frame of clip(name)) {
      expect(lowest(frame)).toBeGreaterThan(-0.004);
      expect(Math.max(frame.skate("l")[1], frame.skate("r")[1])).toBeLessThan(0.004);
    }
  });

  it("allo stacco le gambe si distendono, poi si raccolgono, senza mai affondare", () => {
    const frames = clip("jump_takeoff");
    const legs = frames.map((frame) => Math.min(extension(frame, "l"), extension(frame, "r")));
    const stretched = legs.indexOf(Math.max(...legs));
    expect(legs[stretched]).toBeGreaterThan(0.93);
    expect(stretched).toBeGreaterThan(0);
    expect(legs.at(-1)).toBeLessThan(0.75);
    for (const frame of frames) expect(lowest(frame)).toBeGreaterThan(-0.004);
  });

  it("all'impatto il bacino scende fino in fondo, poi risale", () => {
    const height = (frame: Frame) => frame.bone("pelvis")[1];
    const [impact, back] = [clip("land_impact"), clip("land_recover")];
    expect(height(impact[0]) - height(impact.at(-1)!)).toBeGreaterThan(0.2);
    expect(height(back.at(-1)!) - height(back[0])).toBeGreaterThan(0.15);
  });

  it.each([
    ["jump_charge", "jump_takeoff"],
    ["jump_takeoff", "air"],
    ["land_impact", "land_recover"],
  ])("%s finisce nella posa in cui comincia %s", (before, after) => {
    const [last, first] = [clip(before).at(-1)!, clip(after)[0]];
    for (const bone of ["head", "pelvis", "hand_l", "hand_r", "foot_l", "foot_r"]) {
      expect(distance(last.bone(bone), first.bone(bone)), bone).toBeLessThan(0.03);
    }
  });
});

describe("Angelo pubblicato, gambe", () => {
  it.each(["push", "push_fakie"])("%s: la gamba che spinge si distende", (clip) => {
    for (const side of ["l", "r"]) {
      expect(Math.max(...framesOf(published, clip).map((frame) => extension(frame, side)))).toBeGreaterThan(0.89);
    }
  });

  it.each([
    { clip: "brake", toe: "a destra", side: -1 },
    { clip: "brake_fakie", toe: "a sinistra, con l'interno verso il corpo", side: 1 },
  ])("$clip: il pattino destro è trascinato di traverso, con la punta $toe e la gamba quasi distesa", ({ clip, side }) => {
    for (const frame of framesOf(published, clip)) {
      const [ankle, toe] = [frame.bone("foot_r"), frame.bone("ball_r")];
      const turned = side * Math.atan2(toe[0] - ankle[0], toe[2] - ankle[2]) * 180 / Math.PI;
      expect(turned).toBeGreaterThan(70);
      expect(turned).toBeLessThan(110);
      expect(extension(frame, "r")).toBeGreaterThan(0.89);
    }
  });
});

describe("Angelo pubblicato, cadute", () => {
  const FPS = 30;
  const contact = Math.round(ANIMATION_TUNING.fallContact * FPS);

  it.each([
    { clip: "bail_knees", from: 0 },
    { clip: "bail_back", from: 0 },
    { clip: "bail_grind", from: contact },
    { clip: "bail_grind_mirror", from: contact },
  ])("$clip: da quando tocca terra il corpo ci resta appoggiato, senza affondare né galleggiare", ({ clip, from }) => {
    const frames = framesOf(published, clip);
    for (const [i, frame] of frames.entries()) {
      if (i % 3 !== 0 && i !== from) continue;
      expect(frame.lowest(), `fotogramma ${i}`).toBeGreaterThan(-0.01);
      if (i >= from) expect(frame.lowest(), `fotogramma ${i}`).toBeLessThan(0.01);
    }
  });

  it("bail_knees: scivola sulle ginocchia, con i pattini dietro e il viso avanti", () => {
    for (const frame of framesOf(published, "bail_knees").slice(12)) {
      for (const side of ["l", "r"]) {
        expect(frame.bone(`calf_${side}`)[1]).toBeLessThan(0.16);
        expect(frame.bone(`foot_${side}`)[2]).toBeLessThan(frame.bone(`calf_${side}`)[2] - 0.2);
      }
      expect(Math.abs(gazeAngles(frame).turn)).toBeLessThan(30);
    }
  });

  it("bail_back: finisce seduto, con i pattini davanti e le mani dietro", () => {
    const end = framesOf(published, "bail_back").at(-1)!;
    expect(end.bone("pelvis")[1]).toBeLessThan(0.25);
    for (const side of ["l", "r"]) {
      expect(end.bone(`foot_${side}`)[2]).toBeGreaterThan(end.bone("pelvis")[2] + 0.35);
      expect(end.bone(`hand_${side}`)[2]).toBeLessThan(end.bone("pelvis")[2] + 0.05);
    }
  });

  it.each([
    { clip: "bail_grind", side: 1 },
    { clip: "bail_grind_mirror", side: -1 },
  ])("$clip: finisce seduto dal suo lato, con le gambe verso il rail", ({ clip, side }) => {
    const end = framesOf(published, clip).at(-1)!;
    expect(end.bone("pelvis")[1]).toBeLessThan(0.25);
    expect(end.bone("pelvis")[0] * side).toBeGreaterThan(0.2);
    for (const foot of ["foot_l", "foot_r"]) expect(end.bone(foot)[0] * side).toBeLessThan(0);
  });
});

const RAIL_RADIUS = 0.025; // il rail del park di prova: un tubo di 5 cm

// L'origine è sullo spigolo e il corpo è girato in avanti (Z), dove va; in fakie va all'indietro. Nel Soul l'ostacolo è a destra, in quello allo specchio a sinistra.
describe.each([
  { clip: "soul", obstacle: -1, back: "r", front: "l", fakie: false },
  { clip: "soul_fakie", obstacle: -1, back: "r", front: "l", fakie: true },
  { clip: "soul_mirror", obstacle: 1, back: "l", front: "r", fakie: false },
  { clip: "soul_mirror_fakie", obstacle: 1, back: "l", front: "r", fakie: true },
] as const)("Angelo pubblicato, $clip", ({ clip, obstacle, back, front, fakie }) => {
  const frames = framesOf(published, clip);
  /** Distanza di un punto dall'ostacolo, negativa se è dentro. */
  const obstacles = {
    ledge: ([x, y]: readonly number[]) => {
      const outside = -x * obstacle;
      return outside < 0 && y < 0 ? Math.max(outside, y) : Math.hypot(Math.max(0, outside), Math.max(0, y));
    },
    rail: ([x, y]: readonly number[]) => Math.hypot(x, y + RAIL_RADIUS) - RAIL_RADIUS,
  };

  it.each(["ledge", "rail"] as const)("su un %s tutti e due i pattini toccano, senza attraversarlo", (kind) => {
    for (let i = 0; i < frames.length; i += 10) {
      for (const side of [back, front]) {
        const gap = frames[i].skateSurface(side).reduce((low, p) => Math.min(low, obstacles[kind](p)), Number.POSITIVE_INFINITY);
        expect(gap, `foot_${side}, fotogramma ${i}`).toBeGreaterThan(-0.003);
        expect(gap, `foot_${side}, fotogramma ${i}`).toBeLessThan(0.003);
      }
    }
  });

  it("sul coping del Tombstoned, un tubo più grosso, i pattini toccano e non affondano più di 1 cm", () => {
    const { up, outward } = COPING_REST;
    for (const side of [back, front]) {
      const gap = frames[0].skateSurface(side).reduce((low, [x, y]) => Math.min(low, Math.hypot(x - outward * obstacle, y + up) - up), Number.POSITIVE_INFINITY);
      expect(gap, `foot_${side}`).toBeGreaterThan(-0.01);
      expect(gap, `foot_${side}`).toBeLessThan(0.003);
    }
  });

  it("dietro il pattino è lungo lo spigolo, davanti è di traverso con la punta sopra l'ostacolo; il corpo è basso sul piede dietro", () => {
    for (const frame of frames) {
      const direction = (side: string) => {
        const [ankle, toe] = [frame.bone(`foot_${side}`), frame.bone(`ball_${side}`)];
        return (Math.atan2((toe[0] - ankle[0]) * obstacle, toe[2] - ankle[2]) * 180) / Math.PI;
      };
      expect(Math.abs(direction(back))).toBeLessThan(10);
      expect(direction(front)).toBeGreaterThan(60);
      expect(direction(front)).toBeLessThan(110);
      expect(extension(frame, back)).toBeLessThan(0.65);
      expect(extension(frame, front)).toBeGreaterThan(0.82);
    }
  });

  it("guarda dove va: avanti, o in fakie oltre la spalla dalla parte dell'ostacolo", () => {
    for (const { turn, up } of frames.map(gazeAngles)) {
      const wanted = fakie ? 122 * obstacle : 0;
      expect(Math.abs(turn - wanted)).toBeLessThan(10);
      expect(up).toBeGreaterThan(-20);
      expect(up).toBeLessThan(0);
    }
  });

  it.runIf(fakie)("in fakie le spalle sono girate verso l'ostacolo di 50-60 gradi rispetto ai fianchi", () => {
    for (const twist of frames.map(shoulderTwist)) {
      expect(twist * obstacle).toBeGreaterThanOrEqual(50);
      expect(twist * obstacle).toBeLessThanOrEqual(60);
    }
  });

  it("si ripete senza scatti", () => {
    const last = frames.length - 1;
    for (const bone of ["head", "pelvis", "hand_l", "hand_r", "foot_l", "foot_r"]) {
      expect(distance(frames[0].bone(bone), frames[last].bone(bone))).toBeLessThan(0.001);
      const jump = distance(step(frames[last - 1], frames[last], bone), step(frames[0], frames[1], bone));
      expect(jump, bone).toBeLessThan(0.002);
    }
  });
});

/** Distanza tra anca e caviglia rispetto alla gamba tutta distesa. */
function extension(frame: Frame, side: string): number {
  const [hip, knee, ankle] = ["thigh", "calf", "foot"].map((bone) => frame.bone(`${bone}_${side}`));
  return distance(hip, ankle) / (distance(hip, knee) + distance(knee, ankle));
}

function step(from: Frame, to: Frame, bone: string): number[] {
  const [a, b] = [from.bone(bone), to.bone(bone)];
  return b.map((x, i) => x - a[i]);
}

function distance(a: readonly number[], b: readonly number[]): number {
  return Math.hypot(...a.map((x, i) => x - b[i]));
}
