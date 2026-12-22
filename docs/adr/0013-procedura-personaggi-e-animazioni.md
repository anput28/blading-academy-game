# ADR 0013 — Procedura per personaggi e animazioni

- **Stato:** Accettato (2026-12-14); sostituito dall'ADR 0014 per il modello (sezioni 1 e 2), la sezione 3 sulle animazioni resta valida
- **Data:** 2026-12-14
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

Il primo tentativo è stato eliminato: modello e animazioni erano troppo imperfetti. Il modello di Angelo era generato da uno script, con texture dipinte dal codice. Le pose erano scritte a mano e c'era una prima prova di motion capture sulla spinta.

Si riparte da zero con una procedura fissa, valida per ogni personaggio e ogni animazione:
- il modello replica in modo fedele le immagini che fornisce Angelo;
- le animazioni nascono da riprese video elaborate con FreeMoCap;
- le animazioni sono **comuni a tutti i personaggi**.

Il catalogo delle animazioni resta quello dell'ADR 0012.

## Decisione

### 1. Riferimenti di un personaggio

Angelo fornisce una o più immagini del personaggio **completo di tutto**: vestiti, protezioni, casco e pattini. Le immagini stanno in `assets-src/characters/<nome>/riferimenti/`, solo in locale (ADR 0002).

Per avere il risultato migliore servono:
- **viste a figura intera:** davanti, dietro, i due lati, possibilmente anche di tre quarti;
- **dettagli ravvicinati:** viso (davanti e di lato), pattini, protezioni;
- **dati:** l'altezza; se ci sono, le misure dei pattini (taglia, diametro delle ruote).

### 2. Il modello

**Cosa si replica, fedelmente:** viso, corporatura, capelli e barba, vestiti con le loro forme e pieghe, protezioni, casco e pattini.

**Cosa non si replica:** disegni, stampe, scritte e loghi. Nella texture si sostituiscono con il colore di fondo del capo; se sono in rilievo, come i loghi stampati in rilievo sui pattini, anche la forma diventa liscia.

**Scheletro comune.** Tutti i personaggi hanno lo stesso scheletro: stesse ossa, stessi nomi, stessa gerarchia, stessa posa di riposo. Cambiano solo le proporzioni, cioè la lunghezza delle ossa. È questo che permette di usare le stesse animazioni per tutti.

**Costruzione in due fasi.** Prima la forma, poi le texture: si giudica la fedeltà della forma senza che il colore la mascheri.

**Fase 1: modellazione, senza colori.** Il modello è grigio neutro uniforme in ogni parte: niente colori, texture o materiali diversi.
- Tutta la fedeltà è nella forma: lineamenti del viso, corporatura, capelli e barba in volume, pieghe dei vestiti, cuciture, tasche, protezioni con gusci, rivetti e strap, casco, pattini con lacci, fibbie, telaio e ruote.
- **Corpo e viso:**
  - si parte da un corpo umano di base con buona topologia, già legato allo scheletro comune;
  - si modella sulle immagini, confrontando continuamente il modello con le foto con la stessa inquadratura e prospettiva.
- **Vestiti, protezioni, casco e pattini:** mesh separate, modellate sulle immagini e legate alle stesse ossa.
- **Versione ad alto dettaglio:** si costruisce anche una versione con tutte le pieghe della stoffa, le cuciture e i bordi. I suoi dettagli si "stampano" sul modello del gioco (*baking*) come rilievo e ombre nelle pieghe. Così il modello del gioco resta dettagliato con meno triangoli.

**Fase 2: texture fatte ad hoc.** Comincia quando la forma è approvata. Tutte le texture si fanno su misura, per il viso come per vestiti, protezioni, casco e pattini. Non si usano le foto proiettate: porterebbero dentro la luce e le ombre dello scatto.
- **Viso e pelle:**
  - il tono della pelle e le sue variazioni;
  - i dettagli fini: pori, barba, sopracciglia, labbra, occhi.
- **Vestiti, protezioni, casco e pattini:** materiali realistici con:
  - il colore preso dalle foto;
  - la trama della stoffa e il denim delle protezioni;
  - la plastica opaca dei gusci, il metallo di rivetti e viti, la gomma delle ruote;
  - quanto ogni superficie è lucida o opaca.
- **Rilievo e ombre:** le texture usano quelli stampati dalla versione ad alto dettaglio.

**Ossa a molla:** maglietta e pantaloni oversize si muovono con ossa a molla, simulate nel gioco. Si aggiungono quando ci sono le prime animazioni.

**Ottimizzazione bilanciata:** il realismo del modello viene prima. L'ottimizzazione non deve togliere dettagli che si vedono nel gioco. Se servono più triangoli o texture più grandi, si usano, e le prestazioni si recuperano altrove nel gioco.
- **Triangoli:** circa 25.000 per personaggio, pattini compresi, è un punto di partenza, non un tetto. Il dettaglio va dove si vede: viso, mani, pieghe dei vestiti, pattini.
- **Cosa si toglie:** solo ciò che non cambia l'aspetto:
  - le facce nascoste, come il corpo sotto i vestiti e i piedi dentro i pattini;
  - le superfici piatte con troppi poligoni;
  - i materiali duplicati.
- **Texture:**
  - poche, raccolte in atlanti, convertite in WebP da `npm run assets` (ADR 0004);
  - 2048 pixel di partenza, di più se il viso o i capi lo richiedono.
- **Verifica:** il personaggio nel park deve restare a 60 fps. Se non ci resta, si cerca prima cosa alleggerire nel resto del gioco: livelli di dettaglio, ombre, park. Si semplifica il personaggio solo se non c'è altra scelta, e con l'approvazione di Angelo.

**Approvazione a tappe:** Angelo riceve i rendering con le stesse inquadrature delle foto, affiancati alle foto, e approva ogni tappa prima di passare alla successiva:
- nella fase 1, grigi, una parte alla volta: corpo e viso, vestiti, protezioni e casco, pattini;
- nella fase 2, con le texture, una parte alla volta, con le stesse tappe.

**File:**
- il risultato è `public/assets/characters/<nome>/<nome>.glb`, solo il modello, senza animazioni;
- il `.blend` resta in `assets-src/characters/<nome>/`;
- il lavoro si fa con Blender tramite il server MCP, con script salvati in `scripts/blender/` per i passaggi ripetibili: esportazione, legame allo scheletro, controlli.

### 3. Le animazioni

**Le riprese, di Angelo.** Per ogni animazione del catalogo serve un video:
- telefono fermo e in orizzontale, a 60 fps;
- obiettivo all'altezza del bacino;
- corpo intero sempre in quadro, a 5–10 m;
- dalla vista che mostra meglio il movimento.

Per i movimenti che vanno molto avanti e indietro rispetto alla telecamera, aiuta una seconda ripresa da un'altra vista: da dietro e di lato. Tutto il materiale di un'animazione sta in `assets-src/animations/<azione>/`:
- i video: `<vista>.mp4`;
- le registrazioni di FreeMoCap: `recordings/<azione>-<vista>/`.

**FreeMoCap, di Angelo:**
1. Nella scheda **Playback**, scegli **Import Videos**, poi **Choose Video Files** e un solo video. Il nome è `<azione>-<vista>`. Poi **Import**.
2. Scegli **Continue to Mocap Setup** e imposta:
   - nessuna calibrazione;
   - **Detector:** RTMPose;
   - **Sampling Rate:** 60.
3. Avvia **Process Mocap**.

FreeMoCap salva in `~/freemocap_data/recordings/<azione>-<vista>/`. Finita l'elaborazione, Angelo sposta la cartella in `assets-src/animations/<azione>/recordings/`, che è dove la legge lo script della profondità.

**La profondità, di Claude.** Con una sola telecamera FreeMoCap dà solo la posa nel piano dell'immagine: lo si è verificato sulla spinta, sia con RTMPose sia con MediaPipe. La profondità si stima con uno script in `scripts/mocap/`, che usa:
- il modello della telecamera: la scala dai piedi a terra rispetto all'orizzonte;
- le lunghezze delle ossa;
- la continuità nel tempo e l'equilibrio;
- regole del gesto, scritte per ogni animazione, per capire se un osso va avanti o indietro.

Con due viste le stime si combinano. Prima di andare avanti, Angelo riceve un video di controllo: scheletro di lato e dall'alto, accanto alla ripresa.

**L'animazione in Blender, di Claude:**
1. I punti del corpo diventano rotazioni delle ossa dello scheletro comune. I pattini restano a terra con l'IK.
2. L'animazione è sul posto: lo spostamento lo dà la simulazione.
3. I cicli si chiudono ad anello.
4. Si fa la pulizia: rumore, piedi che scivolano, compenetrazioni.
5. Angelo approva i rendering, poi la prova nel gioco.

**Regole comuni:**
- il piede sinistro è quello avanti;
- nel gioco le animazioni si fondono con i pesi, secondo lo stato della simulazione (ADR 0012).

**Comuni a tutti i personaggi:**
- Le animazioni sono rotazioni delle ossa dello scheletro comune. Stanno in file separati dai personaggi, in `public/assets/animations/`, raggruppati come nel catalogo.
- Nel gioco ogni personaggio carica il suo modello e le stesse animazioni, applicate per nome d'osso.
- L'altezza del bacino si adatta alla lunghezza delle gambe del personaggio, così i pattini restano a terra.

## Conseguenze

- **Fedeltà e ADR 0002:** i personaggi restano *ispirati* a persone reali (ADR 0002). Lo garantiscono le immagini di riferimento, che Angelo prepara già come personaggi ispirati; il modello le replica fedelmente.
- **Lavoro di Angelo:** immagini per ogni personaggio e una o due riprese per ogni animazione, elaborate con FreeMoCap.
- **Ripetibilità:** stima della profondità e passaggio sullo scheletro sono script; ogni nuova animazione aggiunge solo le sue regole del gesto.
- **Limiti:** con una sola vista, il verso dei movimenti in profondità viene dalle regole del gesto, non dai dati. Dove conta, serve la seconda ripresa.
