/**
 * I valori dello stile "Ora d'oro" (ADR 0015), l'unico del gioco: approvati da Angelo sul prototipo,
 * si ritoccano solo mantenendo l'aspetto di docs/prototipi/stile-scelto.jpg.
 */
export const GOLDEN_HOUR = {
  /** Direzione in cui viaggia la luce del sole, assi di Babylon. */
  sunDirection: [0.8, -0.37, 0.46],
  sun: { color: "#FFB04F", intensity: 1.75 },
  /** Luce del cielo (dall'alto) e rimbalzo (dal basso): sono il colore delle ombre. */
  sky: { up: "#8A84C8", down: "#B87A80", intensity: 0.825 },
  dome: { top: "#7C8FD0", middle: "#F2B59A", horizon: "#FFCF94", glow: "#FFE3A6", disc: 1 },
  /** Foschia: colore `dome.horizon`, che verso il sole diventa `dome.glow`. `max` lascia leggibile il fondo. */
  fog: { density: 0.0085, start: 10, max: 0.86 },
  /** Luce di bordo, solo sul personaggio. */
  rim: { color: "#FFC67A", strength: 0.55 },
  vignette: 0.28,
  /** Quanto le tinte vivaci restano accese anche in ombra (0..1). */
  glow: 0.55,
  /** Colore del piano dei ledge e quanto resta chiaro in ombra (0..1): si deve leggere in velocità. */
  ledgeTop: "#FFF0D2",
  ledgeGlow: 0.5,
} as const;

/** Colori dell'Angelo del prototipo, per nome del materiale. Il modello definitivo avrà i suoi nel file. */
export const PROTOTYPE_CHARACTER_COLORS: Readonly<Record<string, string>> = {
  pelle: "#D09A74", felpa: "#12A5A0", jeans: "#2C2838", nero: "#201C28", barba: "#35231F",
  occhi: "#17100F", bocca: "#9A5A4B", ruote: "#FFF0D2", telaio: "#4A4358",
};
