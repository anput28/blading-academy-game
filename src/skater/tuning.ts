import defaults from "../../content/tuning/skating.json";

/**
 * Parametri regolabili del movimento (ADR 0005). Unità: metri, m/s, m/s², secondi, gradi.
 * I valori predefiniti stanno in content/tuning/skating.json; il pannello di debug (F4)
 * modifica a caldo un'istanza di questo oggetto.
 */
export interface SkatingTuning {
  movement: {
    /** Accelerazione della spinta (m/s²). */
    pushAcceleration: number;
    /** Oltre questa velocità la spinta non ha più effetto (m/s). */
    maxPushSpeed: number;
    /** Limite assoluto di velocità, anche in discesa (m/s). */
    maxSpeed: number;
    /** Decelerazione della frenata (m/s²). */
    brakeDeceleration: number;
    /** Attrito di rotolamento: decelerazione costante (m/s²), in piano lo skater si ferma. */
    rollingFriction: number;
    /** Resistenza dell'aria: decelerazione = airDrag × velocità² (1/m). */
    airDrag: number;
    /** Velocità di curva da fermo (gradi/s). */
    turnRateSlow: number;
    /** Velocità di curva alla velocità di riferimento (gradi/s). */
    turnRateFast: number;
    /** Velocità alla quale si usa turnRateFast (m/s). */
    turnSpeedReference: number;
    /** Tenuta delle ruote: quanto in fretta la velocità si allinea ai pattini (1/s). */
    grip: number;
  };
  jump: {
    minHeight: number;
    maxHeight: number;
    /** Tempo di carica per raggiungere l'altezza massima (s). */
    chargeTime: number;
    /** Tempo concesso per saltare dopo aver lasciato il bordo (s). */
    coyoteTime: number;
    /** Un salto premuto entro questo tempo prima del contatto viene eseguito all'arrivo (s). */
    bufferTime: number;
  };
  air: {
    gravityScale: number;
    /** Velocità di rotazione in aria (gradi/s). */
    spinSpeed: number;
    /** Uscendo da una rampa quasi verticale si ricade sulla rampa. */
    vertAssist: boolean;
    /** Quanto in fretta lo skater si raddrizza in aria (1/s). */
    levelingRate: number;
    /** In aria lo skater si inclina come la superficie su cui sta per atterrare. */
    landingAssist: boolean;
  };
  landing: {
    /** Inclinazione massima tra skater e superficie all'atterraggio (gradi). */
    maxTilt: number;
    /** Scarto tra pattini e marcia entro cui l'atterraggio è pulito (gradi). Oltre non si cade, ma si perde velocità. */
    maxYawError: number;
    /** Con i pattini ruotati oltre la tolleranza, velocità di traverso oltre cui si cade (m/s). */
    maxSideSpeed: number;
  };
  bail: {
    /** Velocità contro un muro oltre la quale si cade (m/s). */
    wallBailSpeed: number;
    /** Durata della caduta prima di rialzarsi (s). */
    duration: number;
  };
  collision: {
    wheelRadius: number;
    bodyRadius: number;
    kneeHeight: number;
    chestHeight: number;
    /** Distanza entro cui lo skater resta "incollato" al terreno (m). */
    groundSnap: number;
    /** Da quanto sopra la superficie parte la ricerca del terreno (m). */
    stepUp: number;
    /** Oltre questo angolo rispetto alla superficie attuale una superficie è un muro (gradi). */
    maxTransitionAngle: number;
  };
  camera: {
    distance: number;
    height: number;
    lookHeight: number;
    /** Reattività della camera (1/s): più alta, meno ritardo. */
    lag: number;
  };
}

/**
 * Verifica che un oggetto abbia la stessa struttura di `reference` (stesse chiavi,
 * stessi tipi). Serve a scoprire subito un errore nel JSON o un JSON incollato male.
 */
export function validateTuningShape(value: unknown, reference: unknown, path = "tuning"): string[] {
  if (typeof reference === "object" && reference !== null) {
    if (typeof value !== "object" || value === null) return [`${path}: atteso un oggetto`];
    const errors: string[] = [];
    for (const key of Object.keys(reference)) {
      errors.push(
        ...validateTuningShape((value as Record<string, unknown>)[key], (reference as Record<string, unknown>)[key], `${path}.${key}`),
      );
    }
    for (const key of Object.keys(value)) {
      if (!(key in reference)) errors.push(`${path}.${key}: parametro sconosciuto`);
    }
    return errors;
  }
  if (typeof value !== typeof reference || (typeof value === "number" && !Number.isFinite(value))) {
    return [`${path}: atteso ${typeof reference}`];
  }
  return [];
}

/** Copia indipendente dei valori predefiniti, da modificare a caldo. */
export function createDefaultTuning(): SkatingTuning {
  return structuredClone(defaults) as SkatingTuning;
}

export const DEFAULT_TUNING: Readonly<SkatingTuning> = defaults as SkatingTuning;
