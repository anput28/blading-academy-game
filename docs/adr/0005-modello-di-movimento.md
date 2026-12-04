# ADR 0005 — Modello di movimento dello skater

- **Stato:** Accettato
- **Data:** 2026-12-04
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

La fase 2 del primo traguardo deve rendere convincente la pattinata (spinta, curve, frenata, rampe, quarter, salto, atterraggio, caduta), con una fisica "arcade realistica" i cui parametri si possano regolare durante i playtest (vedi `docs/piano-primo-traguardo.md`). Il controller deve restare indipendente dal modello 3D del personaggio: il modello fedele arriverà nella fase 4.

## Decisione

### Controller su misura con macchina a stati

| Stato | Quando | Comportamento |
|---|---|---|
| `rolling` | Le ruote toccano una superficie | Lo skater segue la superficie e si inclina con la sua pendenza (anche sul quarter). La gravità lungo la pendenza accelera o rallenta. Lo stick dà spinta, frenata e curve. |
| `airborne` | Dopo un salto o staccandosi da una superficie | Gravità. Lo stick ruota lo skater (spin). |
| `bailing` | Atterraggio fuori tolleranza o urto forte | Lo skater perde velocità e si rialza dopo un tempo regolabile, nell'ultimo punto sicuro. |
| `grinding` | Fase 3 | Previsto, non implementato. |

L'atterraggio non è uno stato a sé: al contatto si controllano inclinazione e direzione, e lo skater torna in `rolling` (anche all'indietro, in fakie) oppure passa in `bailing`.

### Regole fisiche

- **Tenuta delle ruote:** la velocità viene riallineata gradualmente alla direzione dei pattini, conservandone il modulo, così una curva diventa un carving.
- **Spinta** solo sotto una velocità massima. Con la gravità si può andare oltre, fino a un limite assoluto.
- **Avanti e fakie sempre disponibili:** avanti spinge verso la punta dei pattini, indietro verso i talloni (fakie), anche da fermo. Il comando opposto al verso di marcia frena fino a fermarsi, poi si riparte nell'altro verso. I pattini non ruotano: la direzione si cambia solo curvando o con uno spin.
- **Attrito di rotolamento** come decelerazione costante (in piano lo skater si ferma) e **resistenza dell'aria** proporzionale al quadrato della velocità.
- **Salto caricato:** tenendo premuto ci si accovaccia, al rilascio si salta perpendicolarmente alla superficie. L'altezza va da un minimo a un massimo in base al tempo di carica.
- **Tolleranze sui tempi:** coyote time (salto concesso poco dopo aver lasciato il bordo) e buffer (salto premuto poco prima del contatto, eseguito all'arrivo).
- **Aiuto sul quarter:** uscendo da una superficie quasi verticale, si annulla la componente orizzontale verso l'esterno, così lo skater ricade sulla rampa. Si può disattivare.
- **Fakie:** il controller sa sempre se lo skater va in avanti o all'indietro.

### Collisioni

- Una **sfera all'altezza delle ruote** segue il terreno con shape cast di Havok. La sfera non cambia forma con l'inclinazione, e questo rende stabile la salita sul quarter fino alla verticale.
- Due **sfere sul corpo** (ginocchia e petto) rilevano gli urti contro muri e ostacoli alti: sotto una certa velocità lo skater scivola lungo l'ostacolo, sopra cade.
- Una superficie conta come **terreno** se il suo angolo rispetto a quella attuale è entro una soglia (transizione), altrimenti è un **muro**.
- Il character controller di Babylon non è usato: presuppone un personaggio sempre dritto, mentre qui lo skater deve inclinarsi fino alla verticale.

### Parametri e pannello di debug

- **Tutti i parametri** (movimento, salto, aria, atterraggio, caduta, collisioni, camera) stanno in `content/tuning/skating.json`, versionato. Le grandezze sono in unità leggibili: metri, m/s, secondi, gradi.
- **Il pannello di debug usa `lil-gui`** (MIT) e si apre con **F4** anche nella versione pubblicata, per regolare i parametri durante i playtest. Il pulsante "Copia JSON" copia i valori, da incollare nel file per renderli definitivi.
- **Le modalità Facile e Pro** (`docs/input-system.md`) saranno, in futuro, insiemi diversi di questi stessi parametri.

### Camera

Segue lo skater alle spalle nella direzione di marcia, con ritardo regolabile. In aria non segue lo spin.

## Conseguenze

- Il controller non dipende dal modello del personaggio: lo strato di animazione (fase 4) leggerà stato, velocità, carica del salto e inclinazione.
- La logica di decisione (atterraggio, salto, tenuta) è in funzioni pure testabili senza Babylon. Le interrogazioni fisiche passano da un'interfaccia sostituibile nei test.
- Regolare la sensazione di gioco non richiede di modificare il codice.
