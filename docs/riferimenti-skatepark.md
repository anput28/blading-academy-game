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
