import json from "../../../content/tuning/skating.json";
import { createTuningSet, type TuningSchema, type TuningSet, type TuningValues } from "../../core/tuning";

/**
 * Parametri della pattinata (ADR 0005), descritti una volta sola (ADR 0006).
 * Unità: metri, m/s, m/s², secondi, gradi. I valori stanno in content/tuning/skating.json.
 */
export const SKATING_SCHEMA = {
  movement: {
    title: "Movimento",
    params: {
      pushAcceleration: { label: "Accelerazione spinta", unit: "m/s²", min: 0, max: 15, step: 0.1 },
      maxPushSpeed: { label: "Velocità max spinta", unit: "m/s", min: 1, max: 15, step: 0.1, help: "Oltre questa velocità la spinta non ha più effetto." },
      maxSpeed: { label: "Velocità max assoluta", unit: "m/s", min: 5, max: 30, step: 0.5, help: "Limite di velocità, anche in discesa." },
      brakeDeceleration: { label: "Frenata", unit: "m/s²", min: 0, max: 20, step: 0.5, help: "Con il comando opposto al verso di marcia." },
      rollingFriction: { label: "Attrito rotolamento", unit: "m/s²", min: 0, max: 2, step: 0.05, help: "Decelerazione costante: in piano lo skater si ferma." },
      airDrag: { label: "Resistenza aria", unit: "1/m", min: 0, max: 0.05, step: 0.001, help: "Decelerazione = valore × velocità²." },
      turnRateSlow: { label: "Curva da fermo", unit: "°/s", min: 30, max: 360, step: 5 },
      turnRateFast: { label: "Curva in velocità", unit: "°/s", min: 10, max: 360, step: 5 },
      turnSpeedReference: { label: "Velocità di riferimento curva", unit: "m/s", min: 1, max: 20, step: 0.5, help: "Velocità alla quale si curva come 'Curva in velocità'." },
      grip: { label: "Tenuta ruote", unit: "1/s", min: 0, max: 30, step: 0.5, help: "Quanto in fretta la velocità si allinea ai pattini." },
    },
  },
  jump: {
    title: "Salto",
    params: {
      minHeight: { label: "Altezza minima", unit: "m", min: 0, max: 1.5, step: 0.05 },
      maxHeight: { label: "Altezza massima", unit: "m", min: 0, max: 2.5, step: 0.05 },
      chargeTime: { label: "Tempo di carica", unit: "s", min: 0, max: 1.5, step: 0.05, help: "Tempo per arrivare all'altezza massima." },
      coyoteTime: { label: "Coyote time", unit: "s", min: 0, max: 0.5, step: 0.01, help: "Tempo concesso per saltare dopo aver lasciato il bordo." },
      bufferTime: { label: "Buffer", unit: "s", min: 0, max: 0.5, step: 0.01, help: "Un salto premuto entro questo tempo prima del contatto parte all'arrivo." },
    },
  },
  air: {
    title: "Aria",
    params: {
      gravityScale: { label: "Gravità", unit: "×", min: 0.2, max: 3, step: 0.05 },
      spinSpeed: { label: "Velocità spin", unit: "°/s", min: 0, max: 1080, step: 10 },
      vertAssist: { label: "Aiuto sul quarter", type: "boolean", help: "Uscendo da una rampa quasi verticale si ricade sulla rampa." },
      levelingRate: { label: "Raddrizzamento", unit: "1/s", min: 0, max: 10, step: 0.1, help: "Quanto in fretta lo skater si raddrizza in aria." },
      landingAssist: { label: "Aiuto all'atterraggio", type: "boolean", help: "In aria lo skater si inclina come la superficie su cui sta per atterrare." },
    },
  },
  landing: {
    title: "Atterraggio",
    params: {
      maxTilt: { label: "Inclinazione max", unit: "°", min: 0, max: 90, step: 1, help: "Oltre, all'atterraggio si cade." },
      maxYawError: { label: "Tolleranza direzione pulita", unit: "°", min: 0, max: 90, step: 1, help: "Scarto tra pattini e marcia entro cui l'atterraggio conserva la velocità." },
      maxSideSpeed: { label: "Velocità di traverso max", unit: "m/s", min: 0, max: 10, step: 0.1, help: "Con i pattini ruotati oltre la tolleranza, velocità di traverso oltre cui si cade." },
    },
  },
  bail: {
    title: "Caduta",
    params: {
      wallBailSpeed: { label: "Velocità caduta contro muro", unit: "m/s", min: 0, max: 15, step: 0.5 },
      duration: { label: "Durata caduta", unit: "s", min: 0.2, max: 5, step: 0.1, help: "Tempo prima di rialzarsi." },
    },
  },
  collision: {
    title: "Collisioni",
    params: {
      wheelRadius: { label: "Raggio ruote", unit: "m", min: 0.05, max: 0.3, step: 0.01 },
      bodyRadius: { label: "Raggio corpo", unit: "m", min: 0.1, max: 0.4, step: 0.01 },
      kneeHeight: { label: "Altezza ginocchia", unit: "m", min: 0.2, max: 1, step: 0.05 },
      chestHeight: { label: "Altezza petto", unit: "m", min: 0.6, max: 1.8, step: 0.05 },
      groundSnap: { label: "Aggancio al terreno", unit: "m", min: 0.05, max: 1, step: 0.05, help: "Distanza entro cui lo skater resta incollato al terreno." },
      stepUp: { label: "Ricerca terreno dall'alto", unit: "m", min: 0.05, max: 0.5, step: 0.05 },
      maxTransitionAngle: { label: "Angolo max transizione", unit: "°", min: 10, max: 89, step: 1, help: "Oltre, una superficie è un muro e non una rampa." },
    },
  },
  grind: {
    title: "Grind: aggancio",
    params: {
      snapDistance: { label: "Distanza di aggancio", unit: "m", min: 0.05, max: 1, step: 0.01, help: "Distanza massima tra i piedi e la curva per agganciarsi." },
      minSpeed: { label: "Velocità minima di aggancio", unit: "m/s", min: 0, max: 5, step: 0.1, help: "Velocità minima lungo la curva per agganciarsi." },
      stopSpeed: { label: "Velocità di stop", unit: "m/s", min: 0, max: 3, step: 0.05, help: "Sotto questa velocità sul grind lo skater si ferma e scende." },
      inputBuffer: { label: "Buffer del comando", unit: "s", min: 0, max: 0.5, step: 0.01, help: "Tempo dopo il contatto con il terreno in cui il tasto del grind vale ancora." },
    },
  },
  balance: {
    title: "Grind: equilibrio",
    params: {
      instability: { label: "Instabilità", unit: "1/s²", min: 0, max: 15, step: 0.1, help: "Quanto in fretta uno sbilanciamento tende a crescere da solo." },
      disturbance: { label: "Disturbo", unit: "1/s²", min: 0, max: 10, step: 0.1, help: "Forza delle spinte casuali che sbilanciano." },
      timeGrowth: { label: "Crescita del disturbo nel tempo", unit: "1/s", min: 0, max: 2, step: 0.01, help: "Il disturbo cresce del valore × secondi di grind." },
      speedReference: { label: "Velocità di riferimento del disturbo", unit: "m/s", min: 1, max: 30, step: 0.5, help: "A questa velocità il disturbo è doppio rispetto a fermo." },
      control: { label: "Correzione", unit: "1/s²", min: 0, max: 30, step: 0.5, help: "Effetto di sinistra/destra sull'equilibrio." },
      damping: { label: "Smorzamento", unit: "1/s", min: 0, max: 10, step: 0.1 },
      entryKick: { label: "Sbilanciamento all'aggancio", unit: "1/s", min: 0, max: 3, step: 0.05, help: "All'aggancio si parte già sbilanciati da un lato a caso (tra metà e tutto il valore): bisogna correggere subito." },
    },
  },
} as const satisfies TuningSchema;

export type SkatingTuning = TuningValues<typeof SKATING_SCHEMA>;

/** Insieme dei parametri della pattinata, letto e validato da content/tuning/skating.json. */
export function createSkatingTuningSet(): TuningSet<typeof SKATING_SCHEMA> {
  return createTuningSet("Pattinata", "content/tuning/skating.json", SKATING_SCHEMA, json);
}

/** Copia indipendente dei valori del file (per i test e per usare lo skater da solo). */
export function createDefaultTuning(): SkatingTuning {
  return createSkatingTuningSet().values;
}
