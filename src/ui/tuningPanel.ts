import GUI from "lil-gui";
import { isBooleanParam, type TuningSet } from "../core/tuning";

/**
 * Pannello dei parametri (ADR 0005, ADR 0006), aperto con F4 anche nella versione pubblicata.
 * Si costruisce dagli schemi: ogni insieme di parametri ha una cartella e il suo pulsante
 * "Copia JSON", da incollare nel file indicato per rendere definitivi i valori.
 */
export class TuningPanel {
  private readonly gui: GUI;

  constructor(private readonly sets: readonly TuningSet[]) {
    this.gui = new GUI({ title: "Parametri (F4)", width: 360 });
    for (const set of sets) this.addSet(set);
    this.gui.add({ reset: () => this.reset() }, "reset").name("↺ Ripristina valori dei file");
    this.gui.hide();
  }

  toggle(): void {
    this.gui.show(this.gui._hidden);
  }

  private addSet(set: TuningSet): void {
    const setFolder = this.gui.addFolder(set.title);
    // Con un solo gruppo non serve una sottocartella
    const nested = Object.keys(set.schema).length > 1;
    for (const [groupName, group] of Object.entries(set.schema)) {
      const folder = nested ? setFolder.addFolder(group.title) : setFolder;
      const target = (set.values as Record<string, Record<string, number | boolean>>)[groupName];
      for (const [paramName, spec] of Object.entries(group.params)) {
        const controller = isBooleanParam(spec)
          ? folder.add(target, paramName)
          : folder.add(target, paramName, spec.min, spec.max, spec.step);
        const unit = !isBooleanParam(spec) && spec.unit ? ` (${spec.unit})` : "";
        controller.name(`${spec.label}${unit}`);
        if (spec.help) controller.domElement.title = spec.help;
      }
      if (nested) folder.close();
    }
    setFolder.add({ copy: () => copyJson(set) }, "copy").name(`📋 Copia JSON (${set.file.split("/").pop()})`);
    setFolder.close();
  }

  private reset(): void {
    for (const set of this.sets) {
      const values = set.values as Record<string, object>;
      for (const [group, defaults] of Object.entries(set.defaults)) Object.assign(values[group], structuredClone(defaults));
    }
    this.gui.controllersRecursive().forEach((c) => c.updateDisplay());
  }
}

async function copyJson(set: TuningSet): Promise<void> {
  const json = `${JSON.stringify(set.values, null, 2)}\n`;
  try {
    await navigator.clipboard.writeText(json);
    console.info(`[tuning] valori copiati: incollali in ${set.file}`);
  } catch {
    // Appunti non disponibili (es. pagina non sicura): il JSON resta leggibile in console.
    console.info(`[tuning] ${set.file}\n${json}`);
  }
}
