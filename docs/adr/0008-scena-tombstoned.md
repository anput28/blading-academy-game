# ADR 0008 — Scena del Tombstoned Skatepark

- **Stato:** Accettato (2026-12-09)
- **Data:** 2026-12-06
- **Decisore:** Angelo (Project Manager / Design Architect)

> **Sul branch `alternative-dev`** la grafica definitiva segue l'[ADR 0015](0015-stile-e-personaggi-stilizzati.md) (2026-12-25): tinte unite nei vertici, mesh unite per gruppo e non per materiale, graffiti e rete della recinzione in immagini a parte. File pubblicato: circa 69.000 triangoli, 650 KB, 6 mesh grafiche. Le **ringhiere delle rampe** non sono a maglia: hanno le bacchette verticali, come quelle dei balconi (Angelo, 2026-12-25), modellate nello script. Forme, misure e collisioni di questo ADR restano valide.

## Contesto

La fase 4 del primo traguardo sostituisce lo skatepark di prova con il **Tombstoned Skatepark** di Bari, sotto il Ponte Adriatico. La scena deve essere **fedele al posto**: il park, il ponte sopra e la parte di città intorno. Deve anche tenere i **60 fps** nel browser.

**Non esistono misure del park.** Il materiale a disposizione, in `assets-src/locations/tombstoned/` e solo in locale (ADR 0002), è questo:
- una descrizione scritta degli elementi e dei dintorni;
- foto da Street View, dall'esterno e dagli ingressi;
- foto e video dall'interno;
- un'immagine satellitare, che però non mostra il park, coperto dal ponte.

## Decisione

### Ricostruzione "simile", non rilevata

Il park si ricostruisce **simile** all'originale:
- disposizione e tipi di elementi presi dalla descrizione e dalle foto;
- misure **stimate** e raccolte in cima allo script che costruisce la scena, così si correggono in un punto solo.

Dopo il primo playtest Angelo ha trovato il park troppo piccolo rispetto allo skater. **Tutta la scena è scalata di 1,5** (`WORLD_SCALE` nello script): park, collisioni, linee di grind, punto di partenza e contesto. Lo skater resta della sua misura.

Se più avanti arriva un rilievo sul posto (checklist in `docs/riferimenti-skatepark.md`), si aggiornano i numeri e si rigenera la scena.

### Tre livelli di dettaglio

| Livello | Cosa contiene | Come |
|---|---|---|
| **Park** | Platea, rampe, funbox, ledge, recinzione | 3D completo, collisioni `COL_` e linee `GRIND_` (ADR 0004) |
| **Contesto vicino** (circa 30 m) | Ponte con travi e pile, spalla del ponte, isola di brecciolino attorno al park con il cordolo (che davanti all'ingresso principale curva per l'inversione delle auto e dall'altra parte finisce contro il muro della spalla), piazzale di mattoni dietro l'ingresso secondario, davanti all'ingresso principale la strada d'inversione, uno spartitraffico di brecciolino a osso, una seconda strada d'inversione e i due mezzi campi da basket recintati, strade, marciapiedi, auto parcheggiate, muro del cimitero, cipressi, spiazzi abbandonati | 3D semplicissimo, **senza collisioni**, oggetti uniti per materiale (meno draw call) |
| **Città lontana** | Cimitero, palazzi, pilone del ponte strallato | Per ora blocchi semplici; in seguito un'immagine di sfondo a 360° ricavata da Blender |

### Disposizione

- **Passaggio lungo la recinzione:** dentro il park resta una fascia libera tutto intorno, per chi non pattina. Nessun pezzo tocca la recinzione.
- **Pezzi centrali al centro:** il gruppo del funbox e le mini rampe sono a distanza esattamente uguale dalle rampe dei due ingressi. Lo script calcola la posizione dalle misure delle rampe, così resta vera anche quando le misure cambiano.
- **Fedeltà alle foto:** quando la descrizione e le foto non coincidono, valgono le foto indicate da Angelo (es. photo2 per il gruppo del funbox, la foto della parete per le 5 rampe in fondo).

### Lo skater resta nel park

Lungo la recinzione c'è un **muro invisibile** di collisione alto 6 m (`COL_boundary_*`). Lo skater non può uscire dalla platea, nemmeno saltando. Ingressi e cancelli sono chiusi. Tutto quello che sta fuori è scenografia.

### Scena generata da script

Il park e il contesto sono costruiti da uno **script versionato**, `scripts/blender/build_tombstoned.py`. Le funzioni comuni stanno in `scripts/blender/kit.py`, condivise con lo skatepark di prova.

Il file `.blend` e l'export restano in locale. Nel repository entrano solo lo script e il GLB ottimizzato. Lo script si può rieseguire in qualunque momento e dà sempre lo stesso risultato: anche la disposizione casuale di auto, cipressi e palazzi usa un seme fisso.

### Graffiti originali

Il vero park è coperto di graffiti. Nel gioco i graffiti saranno **originali**, nello stesso stile, e non copie dei pezzi reali, che appartengono ai rispettivi autori. Arrivano con le texture, dopo il greybox.

### Maglie di recinzione e ringhiere

La recinzione del park e le ringhiere delle rampe hanno una **struttura a maglia, diversa tra loro**. Le maglie arrivano con le texture: un'immagine con le parti vuote trasparenti su pannelli piatti, non fili modellati, che costerebbero centinaia di migliaia di triangoli. Le collisioni non cambiano: restano le forme semplici di oggi.

Tutti i dettagli per le texture osservati nelle foto (maglie, cordolo, brecciolino, mattoni, muro della spalla, ponte) sono raccolti in [riferimenti-skatepark.md](../riferimenti-skatepark.md#note-per-le-texture-tombstoned).

### Budget delle prestazioni

| Voce | Limite | Greybox attuale |
|---|---|---|
| Triangoli del luogo | 500.000 (ADR 0004) | circa 60.000 (metà sono le auto parcheggiate) |
| Peso del GLB ottimizzato | 15 MB (ADR 0004) | 521 KB |
| Mesh grafiche | Poche decine (unione per materiale) | circa 40 |

### Scelta del luogo

Il gioco parte su Tombstoned. Lo skatepark di prova resta disponibile per i test aggiungendo `?luogo=test-park` all'indirizzo.

## Conseguenze

- La scena si migliora per passi senza cambiare il codice del gioco: prima il greybox, poi le forme rifinite, poi texture, graffiti e sfondo.
- Le misure sono stime: alcune rampe potrebbero risultare più alte o più basse del vero. Si correggono con il playtest di Angelo, che conosce il park.
- Il contesto non ha collisioni: costa poco, e lo skater comunque non lo raggiunge.
- Nel greybox i metalli non sono "metallici". Senza una mappa d'ambiente nel gioco risulterebbero neri. La mappa d'ambiente arriverà con la rifinitura della grafica.
