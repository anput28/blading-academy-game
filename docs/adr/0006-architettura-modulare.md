# ADR 0006 — Architettura modulare

- **Stato:** Accettato
- **Data:** 2026-12-05
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

Dopo la fase 2 il codice è ordinato per cartelle, ma due punti crescerebbero male con le fasi successive (grind, animazioni, suoni, punteggio, menu):

- il controller dello skater è un unico file di circa 500 righe, in cui finirebbe ogni nuova meccanica;
- `Game.ts` collega tutto a mano, quindi ogni nuova funzionalità richiede di modificarlo.

Inoltre ogni parametro di gioco è descritto in tre posti (tipo TypeScript, JSON, pannello di debug).

## Decisione

### Principi

1. **Logica separata dalla grafica.** La simulazione (`sim/`) non conosce scena, mesh o camera: usa solo la matematica di Babylon (`Vector3`) e si testa senza browser. La grafica (`view/`, `ui/`) legge lo stato della simulazione e non lo modifica.
2. **Eventi tra i moduli.** La simulazione annuncia ciò che accade (salto, atterraggio, caduta, inizio grind…) su un bus di eventi tipizzato. HUD, suoni, punteggio si iscrivono senza che la simulazione li conosca.
3. **Un modulo per funzionalità.** Ogni funzionalità (skater, camera, HUD…) è un *modulo di gioco* con, se servono, un passo di simulazione (`step`, a 60 Hz) e un aggiornamento grafico (`render`, a ogni frame). `Game` registra i moduli nell'ordine voluto: aggiungere una funzionalità significa aggiungere un modulo.
4. **Contenuti come dati.** Parametri, trick, superfici e, più avanti, personaggi e pattini stanno in JSON in `content/`, validati all'avvio e nei test.
5. **Una sola fonte per i parametri.** Ogni insieme di parametri ha uno *schema* (etichetta, unità, intervallo, descrizione) da cui derivano tipo TypeScript, validazione del JSON e pannello di debug (F4).

### Struttura

```
src/
  app/       composizione del gioco: l'unico punto che conosce tutti i moduli e li registra
  core/      game loop e interfaccia dei moduli, eventi, azioni astratte, schemi dei parametri
  platform/  adattatori verso Babylon e il browser: engine, fisica Havok, loader, collisioni, dispositivi di input, tasti di servizio
  sim/       logica pura, testabile senza browser
    skater/  corpo dello skater, movimento e collisioni, macchina a stati
      states/  un file per stato (rolling, airborne, bailing; grinding nella fase 3)
  world/     convenzioni degli asset e caricamento dei luoghi
  view/      rappresentazione 3D: skater, camera, ambiente, debug del livello
  ui/        HUD e pannello dei parametri
content/
  tuning/    parametri, un file per insieme (skating.json, camera.json)
```

Nella fase 3 si aggiungono `sim/grind/`, `sim/tricks/` e i dati `content/tricks/` e `content/surfaces/`.

### Regole

- **Le dipendenze vanno in una sola direzione.** `core` non dipende da nessuno; `sim` dipende solo da `core`; `world` solo da `core`; `platform` da `core` e `sim`; `view` da `core`, `sim` e `world`; `ui` da `core`, `sim` e `platform`. Solo `app` li conosce tutti. Un test (`src/architecture.test.ts`) fallisce se un import viola queste regole.
- **La logica legge solo le azioni astratte** (`InputFrame`), mai tastiera o gamepad.
- **Le interrogazioni fisiche passano da interfacce** (`CollisionWorld`): Havok è un adattatore in `platform/`, sostituito nei test da mondi finti.
- **Ogni modulo di `sim` ha i suoi test.**
- **Lo skater è una macchina a stati:** ogni stato è un file con `step` ed eventuale `enter`. Le transizioni passano dallo skater, che emette gli eventi. Un nuovo stato (es. `grinding`) non richiede di modificare gli altri.

## Conseguenze

- Aggiungere suoni, punteggio, animazioni o menu significa scrivere un modulo che ascolta gli eventi, senza toccare la simulazione.
- Aggiungere un parametro significa aggiungerlo allo schema e al JSON: pannello e validazione si aggiornano da soli.
- La riorganizzazione non cambia il comportamento di gioco: i test della fase 2 restano la rete di sicurezza.
- Qualche file in più e un livello di indirezione (moduli, eventi) rispetto a un codice tutto collegato a mano.
