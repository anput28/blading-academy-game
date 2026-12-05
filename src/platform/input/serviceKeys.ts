/**
 * Tasti di servizio (debug, parametri, ricomincia): registrati in un solo posto, così
 * l'aiuto a schermo si costruisce da qui e due moduli non usano per sbaglio lo stesso tasto.
 * Non sono azioni di gioco: quelle passano dalle azioni astratte (core/actions.ts).
 */
export class ServiceKeys {
  private readonly keys = new Map<string, { label: string; handler: () => void }>();

  constructor(target: Window = window) {
    target.addEventListener("keydown", (e) => {
      const key = this.keys.get(e.code);
      if (!key || e.repeat) return;
      e.preventDefault();
      key.handler();
    });
  }

  /** @param code codice del tasto (KeyboardEvent.code), es. "F3" */
  register(code: string, label: string, handler: () => void): void {
    if (this.keys.has(code)) throw new Error(`Tasto di servizio già usato: ${code}`);
    this.keys.set(code, { label, handler });
  }

  /** Righe di aiuto per l'HUD, es. "F3: debug livello". */
  get help(): string[] {
    return [...this.keys].map(([code, { label }]) => `${code.replace(/^Key/, "")}: ${label}`);
  }
}
