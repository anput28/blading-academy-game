/**
 * I valori dello stile "Ora d'oro" (ADR 0015), l'unico del gioco: approvati da Angelo sul prototipo,
 * si ritoccano solo mantenendo l'aspetto di docs/prototipi/stile-scelto.jpg (il cielo è cambiato dopo: ADR 0015).
 */
export const GOLDEN_HOUR = {
  /** Direzione in cui viaggia la luce del sole, assi di Babylon. */
  sunDirection: [0.8, -0.37, 0.46],
  sun: { color: "#FFB04F", intensity: 1.75 },
  /** Luce del cielo (dall'alto) e rimbalzo (dal basso): sono il colore delle ombre. */
  sky: { up: "#8A84C8", down: "#B87A80", intensity: 0.825 },
  /**
   * Cielo azzurro da bella giornata (Angelo, 2026-12-25). All'orizzonte la foschia dorata è schiarita con
   * `low` (di `haze` resta la quota indicata), che evita anche il grigio tra oro e azzurro. Dalla
   * camera di gioco si vede soprattutto la parte bassa: l'azzurro comincia presto.
   * Il sole (`sun`) è quasi bianco: un alone dorato sull'azzurro darebbe verde.
   */
  dome: { top: "#2F86D6", middle: "#7CC0EE", low: "#E9EEE6", haze: 0.35, horizon: "#FFCF94", glow: "#FFE3A6", sun: "#FFF8EA" },
  /** Poche nuvole a sagoma semplice, due toni, che scorrono pianissimo. `speed` in gradi al secondo. */
  clouds: { light: "#FFF9EE", shade: "#E3D3DC", opacity: 0.92, speed: 0.12 },
  /** Polvere nell'aria, in un volume attorno alla camera: lato `box` e altezza in metri, `size` è il diametro dei granelli. */
  dust: { color: "#FFEBC2", count: 1000, box: 26, height: 7, size: 0.04, opacity: 0.7 },
  /** Foschia sulle cose lontane: colore `dome.horizon`, che verso il sole diventa `dome.glow`. `max` lascia leggibile il fondo. */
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
