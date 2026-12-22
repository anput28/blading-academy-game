# Piano del primo traguardo

- **Stato:** Approvato
- **Data:** 2026-12-03

## Obiettivo

Un prototipo giocabile nel browser con:
- **un personaggio:** l'avatar di Angelo;
- **un paio di pattini**;
- **un grind:** il Soul;
- **un luogo:** il **Tombstoned Skatepark di Bari**.

La priorità è una **fisica di pattinata convincente**. Non sono previsti punteggi, livelli o sblocchi.

## Decisioni

| Tema | Decisione |
|---|---|
| Realismo della fisica | Si parte da **"arcade realistico"**. Ogni tolleranza è un **parametro di configurazione** (distanza di aggancio, angolo massimo di atterraggio, difficoltà dell'equilibrio, attrito…). Le modalità Facile e Pro di `input-system.md` saranno insiemi diversi degli stessi parametri. |
| Pannello di debug | In sviluppo, cursori per modificare i parametri a gioco avviato, senza ricompilare. |
| Dispositivi di input | Nel primo traguardo solo **tastiera e gamepad**. Il touch arriva dopo. Lo strato di input usa fin da subito azioni astratte (vedi `input-system.md`). |
| Playtest | Angelo prova ogni versione intermedia. 2-3 compagni di livelli diversi provano le fasi chiave. Ogni versione viene pubblicata su GitHub Pages e accompagnata da una breve scheda di feedback. |

## Fasi

| Fase | Contenuto | Criterio di completamento | Stato |
|---|---|---|---|
| **0. Setup** | Repository, Vite + Babylon + Havok, game loop a passo fisso, input da tastiera e gamepad, deploy su GitHub Pages, licenze | Una scena si apre dal link di GitHub Pages e un oggetto si muove con tastiera e gamepad | ✅ Completata (gamepad ancora da provare) |
| **1. Pipeline asset** | Un oggetto di prova creato in Blender (rampa + rail marcato come superficie da grind) → GLB → caricato nel gioco | Il gioco riconosce automaticamente collisioni e curve di grind dal file | ✅ Completata |
| **2. Pattinata** | Nello skatepark di prova (fase 1): spinta, curve, frenata, rampe, quarter, salto, atterraggio, caduta. Camera in terza persona e pannello di debug | Angelo e i tester trovano la pattinata convincente | ✅ Completata (il controller si rifinisce dopo la fase 5) |
| **3. Grind Soul** | Aggancio alla curva, equilibrio, uscita con salto, caduta, nome del trick a schermo | Un Soul si esegue in modo affidabile su rail (metallo) e ledge (cemento) | In playtest (ADR 0007) |
| **4. Asset veri** | Tombstoned Skatepark, avatar di Angelo, un paio di pattini, animazioni | Lo skatepark finto è sostituito e le prestazioni restano a 60 fps | In corso: greybox del park e dei dintorni completato (ADR 0008). L'avatar riparte dalla scansione con KIRI Engine (ADR 0014, guida in [guida-scansione.md](guida-scansione.md)): si attende la scansione di prova di Angelo. Animazioni secondo l'ADR 0013 (catalogo nell'ADR 0012), dopo il modello. Restano anche le texture del park (maglie di recinzione e ringhiere, graffiti) |
| **5. Rifinitura** | Suoni, HUD minimo, menu essenziale | Il prototipo è pubblicato e i compagni lo possono provare | Da fare |

## Rimandato a dopo la fase 5

Per arrivare prima a un prototipo completo, alcune rifiniture aspettano la fine della fase 5:
- **Controller della pattinata:** le migliorie che Angelo ha già individuato giocando.
- **Dettagli del park e dei dintorni** emersi dopo il greybox.

## Materiale per gli asset

La raccolta del materiale per gli asset (foto, misure, video dei trick) procede **in parallelo** a partire dalla fase 2. Per lo skatepark vedi [riferimenti-skatepark.md](riferimenti-skatepark.md).
