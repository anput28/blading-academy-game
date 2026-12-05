import GUI from "lil-gui";
import { DEFAULT_TUNING, type SkatingTuning } from "../skater/tuning";

/** Etichette, intervalli e passi dei cursori. Le chiavi corrispondono a SkatingTuning. */
const SLIDERS: { [G in keyof SkatingTuning]: { title: string; fields: { [K in keyof SkatingTuning[G]]: [string, number?, number?, number?] } } } = {
  movement: {
    title: "Movimento",
    fields: {
      pushAcceleration: ["Accelerazione spinta (m/s²)", 0, 15, 0.1],
      maxPushSpeed: ["Velocità max spinta (m/s)", 1, 15, 0.1],
      maxSpeed: ["Velocità max assoluta (m/s)", 5, 30, 0.5],
      brakeDeceleration: ["Frenata (m/s²)", 0, 20, 0.5],
      rollingFriction: ["Attrito rotolamento (m/s²)", 0, 2, 0.05],
      airDrag: ["Resistenza aria (1/m)", 0, 0.05, 0.001],
      turnRateSlow: ["Curva da fermo (°/s)", 30, 360, 5],
      turnRateFast: ["Curva in velocità (°/s)", 10, 360, 5],
      turnSpeedReference: ["Velocità di riferimento curva (m/s)", 1, 20, 0.5],
      grip: ["Tenuta ruote (1/s)", 0, 30, 0.5],
    },
  },
  jump: {
    title: "Salto",
    fields: {
      minHeight: ["Altezza minima (m)", 0, 1.5, 0.05],
      maxHeight: ["Altezza massima (m)", 0, 2.5, 0.05],
      chargeTime: ["Tempo di carica (s)", 0, 1.5, 0.05],
      coyoteTime: ["Coyote time (s)", 0, 0.5, 0.01],
      bufferTime: ["Buffer (s)", 0, 0.5, 0.01],
    },
  },
  air: {
    title: "Aria",
    fields: {
      gravityScale: ["Gravità (×)", 0.2, 3, 0.05],
      spinSpeed: ["Velocità spin (°/s)", 0, 1080, 10],
      vertAssist: ["Aiuto sul quarter"],
      levelingRate: ["Raddrizzamento (1/s)", 0, 10, 0.1],
      landingAssist: ["Aiuto all'atterraggio"],
    },
  },
  landing: {
    title: "Atterraggio",
    fields: {
      maxTilt: ["Inclinazione max (°)", 0, 90, 1],
      maxYawError: ["Tolleranza direzione pulita (°)", 0, 90, 1],
      maxSideSpeed: ["Velocità di traverso max (m/s)", 0, 10, 0.1],
    },
  },
  bail: {
    title: "Caduta",
    fields: {
      wallBailSpeed: ["Velocità caduta contro muro (m/s)", 0, 15, 0.5],
      duration: ["Durata caduta (s)", 0.2, 5, 0.1],
    },
  },
  collision: {
    title: "Collisioni",
    fields: {
      wheelRadius: ["Raggio ruote (m)", 0.05, 0.3, 0.01],
      bodyRadius: ["Raggio corpo (m)", 0.1, 0.4, 0.01],
      kneeHeight: ["Altezza ginocchia (m)", 0.2, 1, 0.05],
      chestHeight: ["Altezza petto (m)", 0.6, 1.8, 0.05],
      groundSnap: ["Aggancio al terreno (m)", 0.05, 1, 0.05],
      stepUp: ["Ricerca terreno dall'alto (m)", 0.05, 0.5, 0.05],
      maxTransitionAngle: ["Angolo max transizione (°)", 10, 89, 1],
    },
  },
  camera: {
    title: "Camera",
    fields: {
      distance: ["Distanza (m)", 1, 15, 0.1],
      height: ["Altezza (m)", 0, 6, 0.1],
      lookHeight: ["Punto guardato (m)", 0, 3, 0.1],
      lag: ["Reattività (1/s)", 0.5, 20, 0.5],
    },
  },
};

/**
 * Pannello di debug (ADR 0005), aperto con F4: modifica a caldo i parametri del
 * movimento. "Copia JSON" copia i valori da incollare in content/tuning/skating.json.
 */
export class TuningPanel {
  private readonly gui: GUI;

  constructor(private readonly tuning: SkatingTuning) {
    this.gui = new GUI({ title: "Parametri pattinata (F4)", width: 340 });
    for (const group of Object.keys(SLIDERS) as (keyof SkatingTuning)[]) {
      const { title, fields } = SLIDERS[group];
      const folder = this.gui.addFolder(title);
      const target = tuning[group] as unknown as Record<string, number | boolean>;
      for (const [key, [label, min, max, step]] of Object.entries(fields) as [string, [string, number?, number?, number?]][]) {
        const controller = typeof target[key] === "boolean" ? folder.add(target, key) : folder.add(target, key, min, max, step);
        controller.name(label);
      }
      folder.close();
    }
    this.gui.add({ copy: () => this.copyJson() }, "copy").name("📋 Copia JSON");
    this.gui.add({ reset: () => this.reset() }, "reset").name("↺ Ripristina valori del file");
    this.gui.hide();
    window.addEventListener("keydown", (e) => {
      if (e.code === "F4") {
        e.preventDefault();
        this.toggle();
      }
    });
  }

  toggle(): void {
    this.gui.show(this.gui._hidden);
  }

  private async copyJson(): Promise<void> {
    const json = `${JSON.stringify(this.tuning, null, 2)}\n`;
    try {
      await navigator.clipboard.writeText(json);
      console.info("[tuning] parametri copiati negli appunti");
    } catch {
      // Appunti non disponibili (es. pagina non sicura): il JSON resta leggibile in console.
      console.info(json);
    }
  }

  private reset(): void {
    for (const group of Object.keys(DEFAULT_TUNING) as (keyof SkatingTuning)[]) {
      Object.assign(this.tuning[group], structuredClone(DEFAULT_TUNING[group]));
    }
    this.gui.controllersRecursive().forEach((c) => c.updateDisplay());
  }
}
