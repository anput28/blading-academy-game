/**
 * Bus di eventi tipizzato (ADR 0006). La simulazione annuncia ciò che accade; HUD, suoni,
 * punteggio e altri moduli si iscrivono senza che la simulazione li conosca.
 *
 * `Events` è una mappa nome evento → dati dell'evento, es. `{ "skater:jump": { height: number } }`.
 */
export type EventMap = object;

/** Chi può solo emettere eventi (la simulazione riceve questo, non l'intero bus). */
export interface EventSink<Events extends EventMap> {
  emit<K extends keyof Events>(type: K, payload: Events[K]): void;
}

export type Unsubscribe = () => void;

export class EventBus<Events extends EventMap> implements EventSink<Events> {
  private readonly listeners = new Map<keyof Events, Set<(payload: never) => void>>();

  on<K extends keyof Events>(type: K, listener: (payload: Events[K]) => void): Unsubscribe {
    let set = this.listeners.get(type);
    if (!set) {
      set = new Set();
      this.listeners.set(type, set);
    }
    set.add(listener as (payload: never) => void);
    return () => set.delete(listener as (payload: never) => void);
  }

  emit<K extends keyof Events>(type: K, payload: Events[K]): void {
    const set = this.listeners.get(type);
    if (!set) return;
    for (const listener of set) (listener as (payload: Events[K]) => void)(payload);
  }
}

/** Sink che scarta gli eventi: per usare la simulazione da sola (test, strumenti). */
export const NO_EVENTS: EventSink<never> = { emit: () => {} };
