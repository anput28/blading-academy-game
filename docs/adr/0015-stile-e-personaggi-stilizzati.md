# ADR 0015 — Stile semplice e colorato, personaggi generati da script

- **Stato:** Accettato (2026-12-25)
- **Data:** 2026-12-25
- **Decisore:** Angelo (Project Manager / Design Architect)
- **Vale per:** il branch `alternative-dev`, una versione del gioco a sé. Su `main` restano validi gli ADR 0013 e 0014.
- **Sostituisce, in questo branch:** gli ADR 0013 e 0014.

## Contesto

Su `main` i personaggi sono realistici: servono scansioni, riprese video e FreeMoCap, cioè strumenti complessi e molto lavoro manuale. Questo branch vuole arrivare a una demo completa senza quella complessità.

Modellare il realismo con il codice si era fermato su pieghe, viso e capelli. Uno stile semplice toglie proprio quelle difficoltà. Il personaggio di prova Nico, già generato da script, dà uno scheletro e una prima stesura del catalogo delle animazioni.

## Decisione

### Stile

Il riferimento è **Inside** di Playdead, **più colorato**. Se ne prende lo stile, non la vista laterale: la camera resta in terza persona.

- **Forme** semplici e pulite, tinte unite, niente texture fotografiche, niente contorni.
- **Luce:** tardo pomeriggio, sole basso che entra di taglio sotto il ponte, ombre lunghe.
- **Foschia** colorata leggera, che stacca i piani lontani.
- **Colore:** una tinta dominante per zona e pochi accenti vivaci su personaggio, graffiti e coping.
- **Leggibilità:** più luminoso di Inside. Rampe e rail si devono leggere bene anche in velocità.
- **Animazioni** fluide.

**Variante scelta (Angelo, 2026-12-25): "Ora d'oro".** Tra le tre provate nel gioco è la più luminosa e allegra. Le altre due erano "Foschia" (petrolio, sagome) e "Murales" (una tinta per ogni rampa).

![La variante scelta, dalla camera di gioco](../prototipi/stile-scelto.jpg)

- **Luce:** sole dorato e basso dal lato città, ombre viola, foschia pesca leggera.
- **Cielo:** azzurro da bella giornata, chiaro e appena dorato all'orizzonte (Angelo, 2026-12-25). Sostituisce il cielo pesca che si vede nell'immagine; sole, ombre e foschia sul park restano uguali.
- **Nuvole e polvere** (chieste da Angelo il 2026-12-26): poche nuvole tonde che si spostano piano e granelli di polvere chiari nell'aria.
- **Ombre più nitide** (chieste da Angelo il 2026-12-26): il luogo è fermo, quindi le sue ombre si disegnano una volta sola in una mappa grande; lo skater ha una mappa piccola che lo segue. Un oggetto del luogo che si muove non avrebbe l'ombra giusta: andrebbe aggiunto alla mappa dello skater.
- **Superfici:** cemento color sabbia; coping arancio acceso.
- **Ledge:** il piano resta chiaro anche in ombra, altrimenti si confonde col suolo.
- **Colore d'accento di Angelo:** il marrone caldo della sua felpa (Angelo, 2026-12-25). Sostituisce il turchese che si vede nell'immagine.
- **Graffiti:** quelli di "Foschia", poche sagome grandi con accenti rossi e gialli. Sono provvisori: vanno bene per la demo e si cambieranno in seguito.
- **Prestazioni:** 60 fps in 1920×1080 su Intel UHD Graphics, senza fotogrammi persi.

I valori esatti della luce sono in `src/view/goldenHour.ts` e l'ambiente, uguale per tutti i luoghi, in `src/view/environment.ts`. I colori del Tombstoned e i riquadri dei graffiti sono in `scripts/assets/tombstoned.style.json`. Il codice di prova, varianti e ricolorazione all'avvio, è stato tolto.

### Personaggi

- Nascono da un **corpo comune** (MakeHuman, CC0) semplificato, con lo scheletro di Nico. Capelli, barba, vestiti, casco e protezioni sono pezzi intercambiabili.
- Corpo snello e credibile, testa un po' grande, vestiti dalla sagoma ampia e quasi senza pieghe.
- **Viso:** occhi e bocca minimali; barba e capelli come forme piene. Nessuna espressione.
- La persona si riconosce da sagoma, capelli, barba, vestiti e colori.
- Ogni personaggio ha **un colore d'accento**.
- **Angelo:** casco nero, barba corta, felpa larga marrone caldo, con la tinta delle foto di riferimento un po' più accesa, e jeans larghi neri (Angelo, 2026-12-26: più neri di quelli delle foto); polsiere e pattini neri. Niente stampa di terzi sulla felpa.
- **Barba di Angelo** (Angelo, 2026-12-26): sottile, lungo la mandibola e il mento; baffi e mosca sotto il labbro sono separati dal resto. Sul mento il bordo superiore curva a U, seguendo il mento. Deve sembrare poco folta: poco rilievo e una tinta più vicina alla pelle.
- **Occhi e jeans di Angelo** (Angelo, 2026-12-26): occhi ovali e sottili, non tondi; cavallo dei jeans basso, con le gambe che si uniscono a V e non su una linea orizzontale: a riposo il vuoto tra le cosce si apre piano dalla punta, e i pesi dell'interno coscia passano poco a poco da metà e metà alla propria gamba.
- **Spinta in avanti** (Angelo, 2026-12-26): gambe meno distanti, circa 37 cm tra i piedi alla massima apertura invece di 50. Il resto della spinta è descritto in "Animazioni".
- **Pattini di Angelo** (Angelo, 2026-12-26): aggressive anti-rocker simili ai Razors Cult Level One, senza marchi: due ruote chiare agli estremi e due rotelle nere più piccole al centro. Suola e telaio sono una scocca unica, sottile, con il bordo a onda e solo un leggero incavo al centro per l'H-block. Sono un modello a sé, `pattino_aggressive.py`.
- **Casco e polsiere di Angelo:** ripresi dalle foto, senza marchi né adesivi. Casco da skate con visiera corta, punta davanti all'orecchio, nuca bassa, prese d'aria e cinghie a V; polsiere a manicotto con stecca sul dorso, due strap e placca sul palmo, dita libere. Nelle foto non si vedono ginocchiere: se ci sono, stanno sotto i jeans. Sono in `protezioni.py`, montabili su altri personaggi.
- **I pattini sono l'eccezione alle forme semplici** (Angelo, 2026-12-26): ogni modello riproduce i dettagli di quello vero, altrimenti si somiglierebbero tutti. Restano tinte unite e niente marchi: al posto delle scritte, barrette chiare.
- **Come si genera:** `build_angelo.py` crea ogni pezzo a parte, con gli strumenti comuni di `personaggio.py`, e li unisce in una sola mesh con i colori nei vertici. Barba, capelli, sopracciglia, occhi e labbra si ritagliano dalla superficie della testa.
- **Braccia più aperte** in spinta e atterraggio (`OPEN_ARMS` in `build_angelo.py`); in fakie, per carica e atterraggio, è già nelle pose (`nico_catalogo.py`): con le pose di Nico le maniche larghe entravano nelle cosce.
- **Anche e ginocchia** (Angelo, 2026-12-26: più ossa e pesi migliori): ognuna ha un osso intermedio che ruota di metà rispetto all'articolazione (`add_half_bones`), e i pesi dei jeans sono scritti dalla forma della gamba invece che copiati dal corpo. Lo scheletro di Nico resta uguale per il resto; nel corpo inerte le ossa intermedie le muove il gioco.
- **In ombra** le tinte del personaggio restano un po' più chiare (`skaterGlow` in `goldenHour.ts`), altrimenti il marrone si perderebbe sotto il ponte.

### Animazioni

- Il catalogo resta quello dell'ADR 0012. Si parte dalle animazioni di Nico e si rifiniscono.
- Sono ammesse anche animazioni già pronte, se gratuite e ridistribuibili in un repo pubblico.
- **In fakie** il busto è girato: le spalle formano un angolo di 50-60 gradi con i fianchi. Nelle animazioni usate dal gioco lo script misura la posa e torce la schiena finché l'angolo è di 55 gradi (`turn_shoulders` in `nico_pose.py`); un test lo controlla sul file pubblicato.
- **Sguardo in fakie** (Angelo, 2026-12-26): guarda sempre dove va, anche mentre salta e atterra, come quando pattina. Nel salto e nell'atterraggio lo script gira collo e testa finché il viso è dritto e punta oltre la spalla sinistra, qualunque sia la piega del busto (`aim_head` in `nico_pose.py`); un test lo controlla su tutte le animazioni in fakie.
- **Spinta** (ticket #8): il pattino d'appoggio resta fermo sotto il corpo, l'altro spinge in fuori e indietro e rientra da dietro. Le braccia vanno al contrario delle gambe, come nella corsa: nella prima stesura andavano dallo stesso lato. In fakie la spinta è a "C", con tutti e due i pattini sempre a terra.
- **Gamba che spinge** (Angelo, 2026-12-26): si distende verso la fine della spinta, e il ginocchio non punta in fuori quanto il pattino (`knee` nelle pose).
- **Frenate a T** (Angelo, 2026-12-26: corrette già nel blocco 1, prima erano previste nel blocco 3): il sinistro porta il peso; il destro è trascinato di traverso con la gamba quasi distesa e il gambale inclinato verso il corpo, dietro in avanti e davanti in fakie. In fakie la punta è girata a sinistra: l'interno del pattino guarda il corpo, l'esterno guarda fuori. Lo scorrimento resta nel blocco 3.
- **Movimento continuo:** le animazioni rifinite attraversano le pose chiave senza fermarsi (`flow` in `make_action`).
- **Passaggi:** la fusione tra due animazioni parte e finisce piano. Mescolando due pose i pattini affonderebbero fino a 3 cm: a terra il gioco alza il corpo di quanto serve (`CharacterView`).
- **Salto** (ticket #9): carica con le braccia indietro, poi le gambe si distendono di colpo e le punte lasciano terra per ultime; in volo le ginocchia si raccolgono. Ogni animazione finisce nella posa in cui comincia la seguente. Lo stacco parte solo da un salto: chi lascia un bordo va subito in volo.
- **Atterraggio** (ticket #9): quando la simulazione tocca terra le gambe sono ancora raccolte, e i pattini scendono al suolo in circa un decimo di secondo mentre il corpo si piega: sembra la fine della caduta. La profondità dell'impatto è sempre la stessa; quella secondo l'altezza (ADR 0012) resta da fare.
- **Soul** (ticket #10), secondo Book of Grinds: il pattino dietro è piatto lungo lo spigolo, sulla soul plate esterna, con il telaio che scende fuori; quello davanti è di traverso con lo spigolo nell'H-block, punta alta sopra l'ostacolo e inclinato all'indietro. Corpo basso sul piede dietro, busto girato verso l'ostacolo, sguardo avanti. I pattini si appoggiano nei punti `CONTACTS` di `pattino_aggressive.py`; un test misura il contatto con un ledge e con un tubo da 5 cm.
- **Soul allo specchio** (Angelo, 2026-12-26): la soul plate è sul lato esterno del piede, quindi con l'ostacolo alla sinistra del corpo il telaio entrerebbe nel cemento. Lì il gioco usa `soul_mirror`, con il destro davanti: è l'eccezione alla regola "sinistro avanti" dell'ADR 0012. Il lato lo cerca la vista all'aggancio; la simulazione e i nomi dei trick non cambiano.
- **Chi arriva in fakie resta in fakie** (Angelo, 2026-12-26; vale per tutti i trick): il personaggio non si gira da solo né entrando, né durante il trick, né uscendo. Una rotazione la decide il giocatore ed è un altro trick: sul grind, per esempio, un alley-oop. Ogni trick ha quindi anche la posa in fakie.
- **Soul in fakie:** gli stessi appoggi (`soul_fakie`, `soul_mirror_fakie`), con il corpo all'indietro e lo sguardo dove va. Le anche sono già girate verso l'ostacolo, quindi busto e testa si aprono da quella parte: la spalla oltre cui guarda è quella verso l'ostacolo, non sempre la sinistra.
- **Corpo sul grind:** agganciando la curva il corpo si allinea e si sposta in circa 0,3 s invece che in un istante. L'inclinazione secondo l'equilibrio piega anche e ginocchia e lascia i pattini fermi sull'ostacolo. Sul coping, dove la linea di grind è al centro del tubo, il personaggio sale del suo raggio.
- **Cadute** (Angelo, 2026-12-25): il corpo diventa inerte solo negli urti contro un ostacolo. Per trick e atterraggi sbagliati c'è una caduta animata.
- **Quale caduta** (ticket #11): atterraggio sbagliato in avanti `bail_knees`, in fakie `bail_back`, secondo il verso più vicino a quello dei pattini al contatto; equilibrio perso nel grind `bail_grind`, che cade alla sinistra del corpo, o `bail_grind_mirror`, alla destra. Chi in volo sbatte forte contro una parete quasi verticale ha urtato un ostacolo.
- **Corpo a terra nelle cadute:** lo script misura il personaggio vestito in ogni fotogramma e lo appoggia al suolo (`rest_on_ground` in `personaggio.py`); un test lo controlla sul file pubblicato. Nel gioco il corpo si inclina come la superficie su cui scivola (`fallStance.ts`) e cade nel verso in cui puntano i pattini, anche atterrando di traverso, mentre continua a scivolare nella direzione di marcia (scelta di Angelo, 2026-12-26). Giù dal coping si gira verso la discesa, per non finire a testa in giù.
- **I grind sono fedeli** a Book of Grinds: posizione dei piedi, punto di contatto, orientamento del corpo e sguardo. Braccia e stile personale sono liberi. Per ogni grind Angelo approva un foglio con la posa da più lati. Le immagini del sito (CC BY-NC-SA) sono solo un riferimento e non entrano nel repo.

### Park

Il Tombstoned tiene forme e misure attuali, su cui è tarata la pattinata. Si rifanno colori, luce, foschia e contorno, con graffiti originali a grandi macchie di colore.

- **Grafica finita da Blender:** `build_tombstoned.py` produce poche mesh già unite, con i colori nei vertici. Il gioco le carica così come sono.
- **Graffiti:** una sola immagine, `public/assets/locations/tombstoned/graffiti.png`, separata dalla geometria. Le lettere sono disegnate da zero, senza caratteri di terzi. Per cambiarli si sostituisce il file (vedi il [README](../../README.md#graffiti-del-tombstoned)).
- **Pattinata protetta:** un test confronta collisioni, linee di grind e partenza del file pubblicato con quelle di prima, salvate in `scripts/assets/tombstoned.gameplay.json`. Se un giorno si cambiano apposta le misure del park, si aggiorna anche quel file.

### Contenuto della demo

- Angelo, un paio di pattini, il Tombstoned; suoni, HUD e menu essenziali.
- **Grind:** Soul, Makio, Mizou, Acid, Frontside/Backside, Royale, Unity, Torque.
- **In aria:** spin 180, 360 e 540 con il nome a schermo; grab Mute, Safety, Method e Japan.
- **Fuori dalla demo:** flip e cambio di grind sullo stesso rail.

### Metodo

- **Nessun lavoro manuale per Angelo**, che approva soltanto. Gli strumenti li sceglie Claude, solo gratuiti.
- Blender solo da script in background, mai tramite il server MCP.

### Ordine di lavoro

1. Tre varianti di colore e luce nel gioco, con un primo Angelo semplificato: Angelo ne sceglie una.
2. Personaggio e park nello stile scelto.
3. Animazioni della prova: fermo, spinta, salto, atterraggio, Soul.
4. Gli altri grind, poi spin e grab, poi il resto del catalogo.
5. Suoni, HUD e menu.

### Criterio di "fatto"

Personaggio e park approvati dalla camera di gioco, fogli dei grind approvati, 60 fps su un portatile di fascia media con grafica integrata.

## Conseguenze

- Un nuovo compagno costa poco: proporzioni, pezzi del corredo e colore, senza scansione.
- La somiglianza è meno precisa che su `main`: i lineamenti non sono quelli della persona.
- Lo stile dipende da luce, ombre e foschia, che pesano sulle prestazioni: si misurano già nelle tre varianti.
- I grind groove chiedono regole nuove per riconoscere il lato (frontside o backside). Andranno descritte prima di farle, come nell'ADR 0007.
- Il sito pubblico ospita entrambe le versioni (Angelo, 2026-12-25): `main` in `/`, questa in `/alternative/`. Ogni pubblicazione sostituisce tutto il sito: finché su `main` resta il vecchio `deploy.yml`, un push su `main` toglie questa versione e va ripubblicata da qui.
