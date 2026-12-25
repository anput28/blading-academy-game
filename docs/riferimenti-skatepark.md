# Materiale di riferimento per uno skatepark

Lo skatepark nel gioco deve essere **riconoscibile, non identico**: stessa disposizione, stessi elementi, proporzioni credibili. Basta il materiale che si trova online. Primo utilizzo: **Tombstoned Skatepark, Bari**.

> Il materiale raccolto si salva **solo in locale** in `assets-src/locations/<nome-luogo>/` e non va nel repository (ADR 0002). Le foto trovate online servono **solo come riferimento** e non finiscono nel gioco. Le texture saranno prese da librerie libere come Poly Haven o ambientCG, oppure fatte da noi.

## Cosa raccogliere

**Indispensabile**
- [ ] **Vista satellitare** dell'area (Google Maps o simili): da qui si ricavano la disposizione e le dimensioni generali.
- [ ] **Foto** che mostrino tutti gli elementi del park, anche se di bassa qualità. Fonti utili: Google Maps (foto e Street View), Instagram, Facebook, siti di skatepark.
- [ ] **Un elenco degli elementi** con una descrizione a parole (es. "quarter alto circa come una persona", "rail tondo lungo una decina di metri", "ledge in cemento con angolare metallico").

**Utile se si trova**
- [ ] **Video** di sessioni nel park, da YouTube o Instagram: mostrano bene le proporzioni rispetto agli skater e i percorsi tra un elemento e l'altro.
- [ ] **Dati progettuali:** progetto del comune, render del costruttore, articoli di inaugurazione con misure o planimetrie.
- [ ] Qualche misura che conosci già per esperienza (altezza di un rail, del quarter principale…).

## Le misure che mancano

Le stimo io dalle foto, usando come scala le persone e gli oggetti presenti nelle immagini, e completo con le **misure standard** degli skatepark (altezze tipiche di rail, ledge e quarter). Poi le verifichi tu: sai a occhio se qualcosa è troppo alto o troppo basso. In ogni caso le misure finali le aggiusteremo **giocando**: conta più che il park "funzioni" bene nel gioco che sia esatto al centimetro.

## Tombstoned Skatepark: cosa si trova online (ricerca del 2026-12-05)

| Dato | Valore | Fonte |
|---|---|---|
| Posizione | Sotto il Ponte Adriatico, quartiere Libertà, tra il cimitero monumentale e il tribunale; circa 41.1226 N, 16.8480 E | WeAreSkate, Trucks and Fins |
| Copertura | Coperto dalla campata del ponte (si usa anche con la pioggia) | WeAreSkate |
| Inaugurazione | 7 agosto 2020, costo circa 170.000 € | WeAreSkate |
| Superficie | Cemento | WeAreSkate, Trucks and Fins |
| Stile | Street, con molti bank e transizioni | Trucks and Fins |
| Elementi citati | Rampe rialzate con ringhiere e protezioni sugli spigoli; bank ramp; bank con sub box; fun box; quarter pipe; microquarter; mini rampe. Trucks and Fins cita anche volcano, jump box, ledge, wallride | WeAreSkate, Trucks and Fins |
| Dintorni | Nello stesso spazio: due mezzi campi da basket, recinzione, panchine | WeAreSkate |

Mancano: **misure, planimetria, progettista**. Gli elenchi degli elementi non coincidono tra le fonti.

⚠️ **La vista satellitare non serve:** il park è sotto l'impalcato del ponte, quindi dall'alto si vede solo il ponte. Servono foto e misure prese sul posto.

## Rilievo sul posto (Tombstoned)

Il park è il luogo dove ci si allena: un rilievo diretto vale più di qualsiasi foto online. Bastano un metro a nastro (meglio un metro laser) e il telefono.

**1. Video di insieme**
- [ ] Un giro lento a piedi lungo il perimetro, con la camera all'altezza del petto, inquadrando tutto il park.
- [ ] Un giro lento attraverso il centro, se possibile.

**2. Pianta a mano**
- [ ] Uno schizzo dall'alto (anche su carta, poi foto) con tutti gli elementi, numerati.
- [ ] Le dimensioni del perimetro e le distanze principali tra gli elementi (anche a passi: indica quanto è lungo il tuo passo).
- [ ] Dove sono i piloni del ponte, le ringhiere, i campi da basket, l'ingresso.

**3. Per ogni elemento numerato**
- [ ] Una foto frontale, una di lato e una d'angolo, con una persona o un oggetto noto vicino per la scala.
- [ ] **Quarter e mini rampe:** altezza, larghezza, lunghezza della piattaforma in cima, presenza e tipo di coping (tubo metallico, angolare, cemento).
- [ ] **Bank:** altezza, lunghezza della pendenza, larghezza.
- [ ] **Ledge, box, sub box:** altezza, lunghezza, larghezza, materiale dello spigolo (angolare metallico o cemento).
- [ ] **Rail e ringhiere:** altezza, lunghezza, diametro o forma del profilo, se sono grindabili.
- [ ] **Volcano, funbox, jump box:** altezza, misure della parte piana in cima, lunghezza delle rampe.

**4. Grind e linee**
- [ ] Quali spigoli e rail si grindano davvero durante gli allenamenti: diventeranno le linee `GRIND_`.
- [ ] Le linee preferite (da dove si parte, su cosa si va): servono per provare il park giocando.

**5. Aspetto**
- [ ] Foto ravvicinate di cemento, coping, ringhiere, graffiti e scritte, pavimento sotto il ponte (per scegliere le texture).
- [ ] Una foto della luce in un giorno normale (il ponte fa ombra: conta per l'illuminazione).

## Note per le texture (Tombstoned)

Dettagli osservati nelle foto e decisi durante il greybox (ADR 0008). Servono quando passeremo da forme grigie a materiali veri. Tra parentesi la foto di riferimento in `assets-src/locations/tombstoned/`.

**Park**
- **Recinzione esterna e ringhiere delle rampe** (sul branch `alternative-dev` le ringhiere hanno invece le bacchette verticali: ADR 0008)**:** tutte e due a maglia, ma **diverse tra loro**. La recinzione è una rete a rombi su pali; le ringhiere sui deck hanno una maglia più fitta, a griglia (lato-skatepark-da-cimitero-1, zoom-ingresso-principale). Si fanno con un'immagine con le parti vuote trasparenti su pannelli piatti, non con fili modellati. Le collisioni restano quelle di oggi.
- **Rampe e platea:** cemento grigio, coperto di **graffiti originali** nello stesso stile di quelli veri, mai copie dei pezzi reali.
- **Coping:** tubi metallici tondi.
- **Panchine e bidone:** davanti all'ingresso principale due panchine di cemento chiaro, vuote al centro: una lastra di seduta su due blocchi alle estremità (panchina), vicine alla recinzione, su un rettangolo di mattoni che va dalla recinzione a subito dopo le panchine (guardando l'ingresso da fuori, quella a sinistra parallela all'ingresso, quella a destra perpendicolare), e un bidone dell'immondizia cilindrico scuro attaccato alla recinzione, dal lato della panchina di sinistra (zoom-ingresso-principale).

**Intorno al park**
- **Cordolo:** cemento chiaro a blocchi con i giunti a intervalli regolari, sporco e con qualche crepa. Largo 60 cm (lato-skatepark-da-cimitero-1, lato-skatepark-da-lato-opposto-cimitero-1).
- **Brecciolino:** ghiaia chiara, bianco-grigia. Sul lato città ha una striscia d'erba e ciuffi lungo il cordolo; davanti all'ingresso principale è un grande spiazzo con le due pile del ponte (ingresso-skatepark-da-lato-opposto-cimitero, zoom-ingresso-principale).
- **Piazzale dietro l'ingresso secondario:** mattoncini autobloccanti grigio-marroni, con erba tra le fughe; poi una striscia di brecciolino attaccata al muro della spalla, con pallet e rifiuti (altro-ingresso-skatepark-da-cimitero-).
- **Davanti all'ingresso principale** (esterno-avanti-ingresso-1 e -2): oltre la punta curva dell'isola, la strada d'inversione, uno spartitraffico di brecciolino con cordolo a forma di osso, da una strada laterale all'altra: estremità larghe con gli angoli arrotondati, lati curvi verso l'interno, molta erba alta con fiori gialli (separatore; a terra una zebratura bianca davanti alle estremità), poi una seconda strada d'inversione e un'isola con cordolo e due mezzi campi da basket. I campi hanno una recinzione alta a rete, il fondo di asfalto grigio, pali dei canestri blu e tabelloni bianchi. Sugli spigoli: cartelli di dare precedenza, direzione obbligatoria e divieto d'accesso.
- **Muro della spalla del ponte:** rivestito di lastre chiare rettangolari sfalsate, con graffiti e tag in basso (altro-ingresso-skatepark-da-lato-opposto-cimitero).

**Ponte e strada**
- **Ponte:** impalcato e travi di cemento grigio chiaro, travi metalliche reticolari sotto, barriere antirumore rosso-arancio con pannelli trasparenti in alto. Le pile sono cilindri di cemento chiaro con graffiti alla base.
- **Muro del cimitero:** intonaco chiaro con un motivo a linee ondulate, cipressi dietro (ingresso-skatepark-da-lato-opposto-cimitero).
- **Strada:** asfalto grigio con strisce pedonali e la scritta "Via Nazariantz Hrand" a terra (lato-skatepark-da-lato-opposto-cimitero-1).
- **Oggetti da aggiungere più avanti** (non texture): lampioni alti, cartelli di divieto d'accesso, senso unico e attraversamento pedonale, un paletto di ghisa sul piazzale dietro l'ingresso secondario.
