/**
 * Schemi dei parametri regolabili (ADR 0006). Uno schema descrive una volta sola ogni
 * parametro (etichetta, unità, intervallo, descrizione); da lì derivano il tipo TypeScript
 * dei valori, la validazione del JSON in content/tuning/ e il pannello di debug (F4).
 */

export interface NumberParam {
  readonly label: string;
  readonly unit?: string;
  readonly min: number;
  readonly max: number;
  readonly step: number;
  readonly help?: string;
}

export interface BooleanParam {
  readonly label: string;
  readonly type: "boolean";
  readonly help?: string;
}

export type ParamSpec = NumberParam | BooleanParam;

export interface TuningGroupSpec {
  readonly title: string;
  readonly params: Readonly<Record<string, ParamSpec>>;
}

export type TuningSchema = Readonly<Record<string, TuningGroupSpec>>;

/** Valori descritti da uno schema: numeri, o booleani per i parametri `type: "boolean"`. */
export type TuningValues<S extends TuningSchema> = {
  -readonly [G in keyof S]: {
    -readonly [P in keyof S[G]["params"]]: S[G]["params"][P] extends BooleanParam ? boolean : number;
  };
};

/** Un insieme di parametri con il suo file: valori attuali (modificabili a caldo) e valori del file. */
export interface TuningSet<S extends TuningSchema = TuningSchema> {
  /** Titolo nel pannello di debug. */
  readonly title: string;
  /** File da cui vengono i valori, relativo alla radice del progetto. */
  readonly file: string;
  readonly schema: S;
  readonly defaults: Readonly<TuningValues<S>>;
  readonly values: TuningValues<S>;
}

export function isBooleanParam(spec: ParamSpec): spec is BooleanParam {
  return "type" in spec && spec.type === "boolean";
}

/** Controlla che `value` contenga tutti e soli i parametri dello schema, con il tipo giusto. */
export function validateTuning(schema: TuningSchema, value: unknown, path = "tuning"): string[] {
  if (!isRecord(value)) return [`${path}: atteso un oggetto`];
  const errors: string[] = [];
  for (const [groupName, group] of Object.entries(schema)) {
    const groupValue = value[groupName];
    const groupPath = `${path}.${groupName}`;
    if (!isRecord(groupValue)) {
      errors.push(`${groupPath}: atteso un oggetto`);
      continue;
    }
    for (const [paramName, spec] of Object.entries(group.params)) {
      const v = groupValue[paramName];
      const paramPath = `${groupPath}.${paramName}`;
      if (isBooleanParam(spec)) {
        if (typeof v !== "boolean") errors.push(`${paramPath}: atteso un booleano`);
      } else if (typeof v !== "number" || !Number.isFinite(v)) {
        errors.push(`${paramPath}: atteso un numero`);
      }
    }
    for (const key of Object.keys(groupValue)) {
      if (!(key in group.params)) errors.push(`${groupPath}.${key}: parametro sconosciuto`);
    }
  }
  for (const key of Object.keys(value)) {
    if (!(key in schema)) errors.push(`${path}.${key}: gruppo sconosciuto`);
  }
  return errors;
}

/** Crea un insieme di parametri dal JSON, fermandosi subito se il file non rispetta lo schema. */
export function createTuningSet<S extends TuningSchema>(title: string, file: string, schema: S, json: unknown): TuningSet<S> {
  const errors = validateTuning(schema, json, file);
  if (errors.length > 0) throw new Error(`Parametri non validi:\n${errors.join("\n")}`);
  const defaults = structuredClone(json) as TuningValues<S>;
  return { title, file, schema, defaults, values: structuredClone(defaults) };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
