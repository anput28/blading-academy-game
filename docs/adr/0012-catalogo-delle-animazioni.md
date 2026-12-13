# ADR 0012 — Catalogo delle animazioni

- **Stato:** Accettato
- **Data:** 2026-12-13
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

L'ADR 0011 ha fissato come si fanno e si fondono le animazioni. La sua tabella era una bozza con le animazioni di base. L'obiettivo del prototipo è più alto: **movimenti realistici da skater**, non le animazioni essenziali dei giochi di vent'anni fa. Angelo ha stilato la lista dei movimenti; dopo le domande di dettaglio e le proposte accettate, questo ADR la fissa e indica quali animazioni chiedono comportamenti nuovi nella simulazione.

Il **metodo di produzione** è in prova: video girati da Angelo con un solo telefono, motion capture senza marcatori (FreeMoCap in locale, oppure DeepMotion o Plask online), poi pulizia in Blender. La prova si fa sulla spinta; il metodo definitivo avrà un suo ADR. Restano valide le regole dell'ADR 0011:
- piede sinistro avanti;
- animazioni sul posto (lo spostamento lo dà la simulazione);
- pattini a terra fissati con l'IK;
- fusioni nel gioco con i pesi.

## Decisione

### Il catalogo

Sostituisce la tabella dell'ADR 0011. "Ciclo" ripete, "una volta" si esegue e lascia il posto, "posa" è un'animazione ferma o quasi, "fusione" si mescola con altre secondo un valore del gioco. Le parti in **grassetto** nella colonna "Gioco" chiedono un comportamento nuovo della simulazione (vedi sotto).

#### A terra

| # | Azione | Tipo | Descrizione | Gioco |
|---|---|---|---|---|
| 1 | `idle` | ciclo | Completamente fermo, con il respiro. | velocità zero |
| 2 | `idle_shift`, `idle_look`, `idle_gear`, `idle_rock` | una volta | Varianti da fermo a lungo, scelte a caso ogni tanto: sposta il peso da un piede all'altro, si guarda intorno, si sistema casco o protezioni, va avanti e indietro sui pattini. | dopo qualche secondo fermo |
| 3 | `glide_slow`, `glide_fast` | fusione | Scorre senza spingere: rilassato quando va piano, più basso e raccolto quando va veloce. | secondo la velocità |
| 4 | `push` | ciclo | Spinta in avanti (ADR 0011): busto un po' in avanti, pugni chiusi, braccia a 90 gradi al contrario delle gambe. | velocità del ciclo secondo la velocità |
| 5 | `push_start` | ciclo | Spinta in avanti da fermo: la stessa spinta, più lenta. Se non basta rallentare `push`, diventa un'animazione a sé. | da fermo |
| 6 | `push_fakie` | ciclo | Spinta all'indietro a "C", guardando oltre la spalla. | come la spinta |
| 7 | `push_fakie_start` | una volta, poi ciclo | Spinta in fakie da fermo: prima si gira a guardare dietro, poi parte. | da fermo |
| 8 | `turn_around` | una volta | Giro di 180 gradi sul posto, da fermo. | **comando da definire** |
| 9 | `brake`, `brake_fakie` | fusione | Frenate a T (ADR 0011). | come oggi |
| 10 | `carve_left`, `carve_right`, `carve_fakie_left`, `carve_fakie_right` | fusione | Curva in appoggio: inclinazione e ginocchia piegate che crescono con la stretta della curva. | secondo la curva |
| 11 | `crossover_left`, `crossover_right` | ciclo | Incroci: nelle curve strette e veloci il piede esterno passa sopra quello interno e spinge. | curva stretta e veloce |
| 12 | `stumble` | una volta | Barcolla e si riprende senza cadere. | atterraggio sporco e **urti leggeri** |

#### Salti e spin

| # | Azione | Tipo | Descrizione | Gioco |
|---|---|---|---|---|
| 13 | `hop` | una volta | Saltello per evitare un piccolo ostacolo o un gradino. | **tocco breve del tasto salto** |
| 14 | `jump_charge` | fusione | Carica del salto: si accovaccia secondo la carica. | come oggi |
| 15 | `jump_takeoff` | una volta | Stacco. | come oggi |
| 16 | `air` | posa | In volo con le gambe raccolte. | come oggi |
| 17 | `land_impact` | una volta | Impatto: si piega più a fondo quanto più alto è il salto. | dall'altezza di caduta |
| 18 | `land_recover` | una volta | Ritorno alla posa dopo l'impatto. | dopo `land_impact` |
| 19 | `land_sloppy` | una volta | Atterraggio sporco (pattini non allineati): piccolo sbilanciamento, le braccia recuperano. | come oggi |
| 20 | varianti `_fakie` di 14–19 | come sopra | Salto e atterraggio in fakie, e passaggio da avanti a fakie e viceversa: busto e testa girati oltre la spalla. | dal verso |
| 21 | `drop` | posa, poi atterraggio | Cade giù da un gradino o da un ledge senza saltare e ammortizza. | lascia un bordo senza saltare |
| 22 | `spin_windup` | fusione | Carica dello spin: il busto si torce al contrario e le braccia caricano la rotazione. | **direzione tenuta mentre si carica il salto** |
| 23 | `spin_rotate` | posa | Rotazione, raccolto. | rotazione 180, 360 e 540 gradi |
| 24 | `spin_land`, `spin_land_fakie` | una volta | Equilibrio finale: braccia che fermano la rotazione. Il 180 e il 540 atterrano in fakie, guardando oltre la spalla. | dal verso all'atterraggio |

#### Rampe

| # | Azione | Tipo | Descrizione | Gioco |
|---|---|---|---|---|
| 25 | `ramp_down` | posa | Scende lungo la rampa accovacciandosi leggermente. | in discesa su una rampa |
| 26 | `pump` | fusione | Pompata: si raccoglie in fondo alla rampa e si estende in salita. | dalla curvatura della rampa |
| 27 | `drop_in` | una volta | Entrata in rampa dal deck, oltre il coping: un saltello e si accovaccia come in `ramp_down`. | **manovra nuova** |
| 28 | `ramp_to_deck_air` | una volta | La velocità lo fa volare oltre il coping: atterra sul deck con tutti e due i pattini e ammortizza. | **da verificare** |
| 29 | `ramp_step_up` | una volta | Arriva a stento al coping: mette una gamba sul deck e la usa come leva per salire con l'altra. | **manovra nuova** |

#### Grind (Soul)

| # | Azione | Tipo | Descrizione | Gioco |
|---|---|---|---|---|
| 30 | `grind_entry` | una volta | Raccoglie le gambe e mette i piedi in posizione Soul prima del contatto. | grind chiesto e curva vicina |
| 31 | `soul` | posa | Soul: corpo di traverso, piede davanti di taglio nell'H-block, quello dietro sulla soul plate. | come oggi |
| 32 | `soul_lean_front`, `soul_lean_back` | fusione | Sbilanciamento verso il davanti e il dietro del corpo, mescolato con `soul` secondo l'equilibrio. | come oggi |
| 33 | `soul_danger` | fusione | Grind in pericolo: braccia che si agitano e busto che corregge vicino al limite. | equilibrio vicino al limite |
| 34 | `alley_oop_soul` | posa | Soul con il corpo girato dal lato opposto. | come oggi |
| 35 | `grind_exit_jump`, `grind_exit_end` | una volta | Uscita con salto dalla curva, oppure a fine curva scivolando via e ammortizzando. | come oggi |

Per lo sbilanciamento del Soul (punto 14 di Angelo) basta **una sola animazione di base** con due pose estreme, avanti e dietro, mescolate di continuo secondo l'equilibrio: non servono animazioni complete per ogni sbilanciamento.

#### Cadute e rialzi

| # | Azione | Tipo | Descrizione | Gioco |
|---|---|---|---|---|
| 36 | `bail_knees` | una volta | In avanti, scivolando sulle ginocchiere (il modo vero di cadere in rampa). | **direzione della caduta** |
| 37 | `bail_back` | una volta | Indietro, sul sedere. | **direzione della caduta** |
| 38 | `bail_side_left`, `bail_side_right` | una volta | Di lato. | **direzione della caduta** |
| 39 | `bail_grind` | una volta | Scivola giù dal rail. | caduta dal grind |
| 40 | `bail_wall` | una volta | Contro un muro. | caduta contro un muro |
| 41 | `getup_*` | una volta | Un rialzo per ogni caduta, che parte dalla posizione in cui si è finiti. | dopo la caduta |

#### Sopra tutte le altre

| # | Azione | Tipo | Descrizione | Gioco |
|---|---|---|---|---|
| 42 | sguardo | calcolata nel gioco | La testa si gira un po' verso dove si va e verso i grind vicini. | sempre |

Fuori dal prototipo, per scelta di Angelo:
- animazione dedicata per l'air sul quarter (il volo con rientro resta come oggi);
- power slide e spin stop.

### Comportamenti nuovi della simulazione

Ognuno andrà descritto prima di farlo, come le fasi precedenti (ADR 0005 e 0007):

- **Saltello:** un tocco breve del tasto salto fa un salto basso e immediato; tenerlo premuto carica il salto vero.
- **Carica dello spin:** sinistra o destra tenute mentre si carica il salto preparano la rotazione, che parte allo stacco; in aria la direzione la fa continuare, come oggi. Rotazioni previste: 180, 360 e 540 gradi.
- **Drop-in:** entrata in rampa dal deck oltre il coping, invece di cadere dal bordo.
- **Salita sul deck:** in volo oltre il coping fino al deck, oppure, a velocità appena sufficiente, con la gamba usata come leva.
- **Cadute con direzione:** la caduta dice in che direzione si cade (avanti, indietro, di lato), oltre alla causa che c'è già. Gli urti leggeri fanno barcollare invece di far cadere.
- **Valori in sola lettura per la vista:** curvatura della rampa sotto i pattini (per la pompata), stretta della curva (per carving e incroci), altezza di caduta (per l'impatto).

### Ordine di lavoro

1. Prova del metodo sulla spinta e ADR del metodo.
2. A terra (1–12), poi salti e spin (13–24), poi grind (30–35), poi cadute e rialzi (36–41), poi rampe (25–29) e sguardo (42).
3. Le ossa a molla dei vestiti (ADR 0010) quando ci sono le prime animazioni catturate.
4. Ogni gruppo: video, cattura e pulizia, immagini per l'approvazione, prova nel gioco. I comportamenti nuovi della simulazione si fanno nel gruppo che li usa.

## Conseguenze

- **Volume:** circa 60 azioni contando varianti e rialzi. Con gli strumenti di cattura e lo script di pulizia ripetibile resta gestibile. Il peso nel GLB va tenuto d'occhio: ogni azione costa qualche KB.
- **Riprese:** servono video di Angelo per quasi ogni voce. Le cadute si possono girare su erba o tappetini, oppure costruire a mano se riprenderle è rischioso.
- **Simulazione:** i comportamenti nuovi cambiano il gioco, non solo l'aspetto. Restano regolabili nel pannello F4 e coperti da test, come gli altri.
- **ADR 0011:** restano valide le regole su fusione, piede avanti, animazioni sul posto e parametri; la tabella e l'ordine di lavoro sono sostituiti da questo ADR.
