# ADR 0009 — Avatar di Angelo

- **Stato:** Accettato
- **Data:** 2026-12-09
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

La fase 4 del primo traguardo chiede l'avatar di Angelo al posto della capsula provvisoria, poi un paio di pattini e le animazioni (vedi `docs/piano-primo-traguardo.md`). Il personaggio è **ispirato** ad Angelo, non una sua copia esatta (ADR 0002).

Il materiale di riferimento sono le foto del viso (`viso.jpg`, `viso2.jpg`), tre foto della testa con il casco (`viso-avanti`, `viso-lato`, `viso-dietro`) e un video di Angelo allo skatepark mentre prova un grind su un p-rail. Il video e i frame estratti stanno in `assets-src/characters/angelo/`, solo in locale (ADR 0002). Dati forniti da Angelo: **1,65 m, corporatura magra**. Dal video si ricavano:
- barba corta scura;
- casco da skate nero opaco;
- maglietta nera oversize a maniche corte;
- cargo militari mimetici oversize fino al ginocchio, con le tasche laterali;
- ginocchiere, gomitiere e polsiere nere, sul modello delle ENNUI Street;
- pattini aggressive neri;
- la posizione da pattinata: ginocchia piegate, braccia lungo i fianchi e un po' aperte.

## Decisione

### Costruzione con MakeHuman (MPFB) da script

L'avatar si genera con **MPFB**, l'estensione di MakeHuman per Blender. Uno script, `scripts/blender/build_avatar.py`, lo ricrea da zero ogni volta, come la scena del park (ADR 0008). Tutte le scelte sono in cima allo script, così si correggono in un punto solo:
- **corpo:** maschio, circa 25 anni, magro, alto 1,65 m senza scarpe;
- **pelle:** la pelle chiara di MakeHuman, scurita verso un tono mediterraneo;
- **mesh del corpo:** quella a bassa risoluzione di MakeHuman (`male1591`, circa 2.100 triangoli);
- **scheletro:** quello di MPFB per i motori di gioco (`game_engine`, 53 ossa).

Le parti che MakeHuman non ha si costruiscono nello script:
- **testa e viso:** modificatori di MakeHuman regolati sovrapponendo il modello alle tre foto con il casco, con la stessa inquadratura e prospettiva. La testa è lunga dalla fronte alla nuca, la parte bassa del viso è lunga e il mento stretto. Il naso è largo con la punta tonda, la bocca larga, le labbra piene, gli occhi un po' più grandi, le sopracciglia basse. Le orecchie sono più grandi e più indietro. Le sopracciglia sono le più folte e dritte della libreria, scurite;
- **barba e capelli:** dipinti nella texture della pelle. Le zone si calcolano sulla mesh ad alta risoluzione di MakeHuman, che usa le stesse coordinate di texture del corpo per il gioco, quindi i contorni vengono precisi. La barba è corta (2 mm) e poco folta, con la stessa densità ovunque, e la pelle si vede tra i peli. La forma: intorno alla bocca solo baffi e pizzetto, separati (foto `viso2.jpg`): i baffi sono una fascia ordinata sopra il labbro, più bassa verso gli angoli della bocca; sulle guance la barba sta sotto una linea dritta che scende dalla basetta, a metà orecchio, fino al lato del pizzetto, dove le due parti si uniscono; bordi netti, morbido solo sotto il mento. I capelli sono rasati cortissimi e si vedono sotto il casco. Un rumore fine dà l'effetto dei peli corti;
- **vestiti:** si parte da un completo di MakeHuman (`male_casualsuit04`: maglietta a maniche corte e jeans). La maglietta ha la vestibilità oversize "boxy" del riferimento `tshirt-vestibilita.png`: dal petto in giù il corpo cade dritto, largo quanto il petto più 3 cm di agio, e l'orlo scende sotto i fianchi. Le spalle sono scese e le maniche larghe arrivano quasi al gomito; sotto si vede il braccio. Dopo la forma, la stoffa **cade sul corpo con una simulazione di tessuto** di Blender: cotone morbido, gravità, collisioni con il corpo e con i pantaloncini, collo fermo. Così si appoggia sulle spalle e fa le pieghe. La maglia è infittita una volta prima della simulazione, per avere stoffa abbastanza fitta da piegarsi. Nella posa del gioco le cosce si piegano in avanti: la parte bassa della maglia ne segue in parte il movimento, così i pantaloncini non la bucano. Il nero è appena sollevato, così si leggono le pieghe. È nera **senza scritte**, perché la scritta della maglia vera è un marchio registrato. I jeans diventano **cargo militari oversize** come nel riferimento `cargo.png`. Sono tagliati appena sotto il ginocchio e sotto il cavallo ogni gamba diventa un tubo dritto, largo quanto la coscia più l'agio (3 cm all'esterno, meno all'interno coscia) e appena svasato all'orlo. Le gambe larghe pendono soprattutto dalla coscia, così quando il ginocchio si piega l'orlo resta pulito. Sul lato esterno di ogni coscia c'è una tasca a soffietto con la patta, modellata sulla stoffa e con le cuciture dipinte. La stoffa è ridipinta in una mimetica woodland scura generata dal codice: fondo grigio oliva con macchie beige-grigio, grigio scuro e nero. Conserva le cuciture e le tasche dei jeans;
- **casco:** è il **BTWIN MF500** di Angelo, misurato sulle tre foto. Il contorno del casco nelle foto è stato adattato numericamente, in prospettiva, a una calotta a superellisse: circa 24 cm di larghezza, 29 di lunghezza, 17 sopra gli occhi. Il bordo forma una piccola visiera sulla fronte e scende al rivetto davanti all'orecchio. Poi sale ad arco sopra l'orecchio, lasciandolo scoperto, e dietro scende fino alla nuca. Le prese d'aria stanno dove sono nelle foto: due davanti con la cornice incassata, tre coppie sulla cima e quattro dietro con la cornice. Ci sono i rivetti dei cinturini, la rotella di regolazione dietro e l'imbottitura scura. I cinturini blu scendono dai rivetti al passante sotto l'orecchio e si chiudono sotto il mento, con la fibbia sul lato destro. L'adesivo sul lato destro è semplificato in tre ovali nei suoi colori, perché il disegno originale è di altri. I loghi non ci sono;
- **protezioni:** ginocchiere, gomitiere e polsiere riprendono il disegno delle ENNUI Street, **senza loghi né etichette scritte**. Ginocchiere e gomitiere hanno un manicotto di tela nera tipo denim, imbottito sul davanti, e un guscio rigido di plastica opaca. Il guscio è un rettangolo arrotondato, più piatto dell'arto, con il bordo che affonda nella tela e i rivetti metallici (sei sulla ginocchiera, quattro sulla gomitiera). In alto c'è uno strap elastico con un'etichetta liscia. Le polsiere avvolgono polso e palmo, hanno le stecche rigide su dorso e palmo e tre strap a velcro. Tutto è generato dal codice e misurato sul corpo lanciando raggi dall'asse dell'arto. La pelle è fatta di quadrilateri non piani, quindi vale sempre la superficie più esterna, perché la tela non venga bucata. Ogni vertice prende i pesi delle ossa dalla pelle sotto, mentre il guscio si muove rigido con il ginocchio o il gomito. Davanti al ginocchio l'orlo dei cargo si muove come il guscio, così quando il ginocchio si piega il guscio resta sotto i pantaloncini;
- **legame alle ossa:** ogni accessorio segue un osso (testa, polpaccio, avambraccio);
- **pattini:** pattini aggressive neri sul modello delle foto `cult*.jpg`, **senza loghi né scritte** (niente marchio, nome del modello, scritte su telaio e ruote). Sono generati dal codice sulle misure del piede, prese dalle scarpe di MakeHuman, che poi vengono tolte; i piedi restano nascosti dentro il pattino. Il guscio rigido è fatto a sezioni lungo il piede, con punta e tallone arrotondati, e sale fino alla caviglia. Ci sono i lacci incrociati con il fiocco, il perno a cupola ai lati della caviglia, lo strap dentellato con la fibbia a cricchetto sul lato esterno e il collo imbottito con la linguetta dietro. Sotto ci sono la soul plate, che sale sul tallone, e il telaio piatto con l'H-block in mezzo e le viti degli assi. Le quattro ruote grigie da 56 mm hanno il mozzo scuro. In basso il pattino segue il piede; la parte alta attorno alla caviglia segue lo stinco, come la cuffia snodata dei pattini veri. Nella posa il bacino è alzato quanto lo spessore sotto il piede (piastra, telaio e ruote), così le ruote toccano terra a quota 0.

### Posa da pattinata

In attesa delle animazioni, lo script salva una **posa da pattinata** come azione `stance`: ginocchia piegate, busto un po' in avanti, braccia lungo i fianchi. Il gioco la ripete in continuo.

### Nel gioco

- **File:** `public/assets/characters/angelo/angelo.glb`, prodotto da `npm run assets` come gli altri asset (ADR 0004).
- **Peso:** circa 27.000 triangoli e 580 KB (la maglietta simulata ne ha circa 7.000, le sei protezioni circa 5.200, i due pattini circa 5.100), texture al massimo di 1024 pixel.
- **Vista dello skater:** il personaggio sostituisce la capsula, con i pattini ai piedi e le ruote a terra, e resta orientato come il controller. Finché non ci sono le animazioni, il corpo si schiaccia (salto carico), pende (grind) o si ribalta (caduta) attorno alle ruote, come faceva la capsula.
- **Direzione dei pattini:** resta la freccia gialla a terra; le scatole provvisorie con le punte gialle sono state tolte.
- **Stato dello skater:** il colore della capsula non c'è più. Lo stato si legge nel pannello di debug.

### Licenze

Gli asset di MakeHuman usati (mesh, pelle, occhi, sopracciglia, vestiti; le scarpe servono solo a misurare il piede) sono **CC0** e sono registrati in `CREDITS.md`. MPFB, che è GPL, gira solo in Blender e non finisce nel gioco.

## Conseguenze

- **Ritocchi:** cambiare l'aspetto dell'avatar vuol dire correggere i numeri in cima allo script e rigenerare. Il file `.blend` resta solo un risultato.
- **Prossimi passi:**
  - le animazioni (spinta, salto, atterraggio, Soul, caduta), che sostituiranno schiacciamento e ribaltamento del corpo.
- **Altri personaggi:** per i compagni basterà un altro elenco di scelte con lo stesso script.
