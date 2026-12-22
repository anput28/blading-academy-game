# ADR 0014 — Personaggi da scansione

- **Stato:** Accettato (2026-12-22)
- **Data:** 2026-12-22
- **Decisore:** Angelo (Project Manager / Design Architect)
- **Sostituisce:** l'ADR 0013 per la parte del modello (sezioni 1 e 2). La parte delle animazioni (sezione 3) resta valida finché non se ne riparla, dopo che il modello è fatto.

## Contesto

Modellare i personaggi con il codice, sia in Python puro sia con script Blender, non ha dato risultati soddisfacenti: pieghe dei vestiti, viso e capelli si fermano a un livello che non convince. Anche le deformazioni erano un problema: i jeans si tendevano come un lenzuolo tra le gambe. Il lavoro non committato del 21-22 dicembre è stato eliminato.

Le alternative considerate per l'origine della forma erano quattro: codice; AI da immagine a 3D online (Tripo, Meshy, Rodin); scansione fotogrammetrica della persona; un ibrido tra AI e codice. Si sceglie la **scansione**, perché dà la forma e i vestiti veri della persona. Il limite della GPU locale (4 GB) escludeva comunque i generatori AI in locale.

## Decisione

### Obiettivo

- **Somiglianza riconoscibile**, non replica (vedi `GLOSSARY.md`).
- Si giudica nelle **inquadrature di riferimento**: camera di gioco (5 m dietro, 2 m sopra) e mezzo busto. Il primo piano del viso non è un obiettivo.
- Stile **fotorealistico**: forma e texture arrivano dalla scansione.

### Scansione

- Con **KIRI Engine**, modalità *Photo Scan* (piano gratuito: export illimitati, massimo 150 foto), export in GLB. La procedura è in [guida-scansione.md](../guida-scansione.md).
- Il personaggio indossa il suo **corredo** completo e i pattini, sta in A-pose con braccia lontane dal corpo e dita aperte.
- **Solo ciò che il personaggio indossa durante la scansione entra nel modello.** Niente protezioni nella scansione vuol dire niente protezioni nel modello.

### Niente ritocchi estetici

Il modello che arriva dalla scansione resta com'è: forma, colori e stampe compresi. Sono ammesse solo riparazioni tecniche dove la scansione manca o è rotta:
- chiudere i buchi (ascelle, inforcatura, sotto il mento), riempiendo la texture con il colore vicino;
- sostituire le mani con mani MakeHuman colorate come la pelle della scansione, solo se le dita sono fuse o deformate;
- tagliare via i pattini.

### Pattini separati

Ogni **pattino** è un modello a sé, fatto singolarmente e montabile su qualsiasi personaggio. Tutti i pattini rispettano una **forma di aggancio** comune (altezza e diametro del collo), su cui si appoggia il fondo dei pantaloni di ogni personaggio. La scansione si fa con i pattini ai piedi, così postura e piega dei pantaloni sono vere; poi i pattini si tagliano.

### Struttura per il gioco

- **Pezzo unico:** corpo e vestiti sono una sola mesh. I vestiti non sono intercambiabili.
- **Mesh di gioco:** il corpo MakeHuman di base viene avvolto sulla scansione, così eredita la topologia adatta alle articolazioni. I dettagli e il colore della scansione passano sulle texture con il baking.
- **Contro le deformazioni**, obbligatori per ogni personaggio:
  1. anelli di poligoni attorno a gomiti, ginocchia, spalle e anche;
  2. pesi presi dal corpo e corretti a mano in inforcatura, ascelle e spalle;
  3. ossa di torsione su braccio, avambraccio e coscia;
  4. forme correttive sulle articolazioni che si piegano molto.
  Ossa a molla solo per orlo della felpa e fondo dei pantaloni, e solo se il foglio delle pose mostra che servono.
- **Viso:** occhi e bocca restano quelli della scansione; nessuna espressione, nessun battito di palpebre nel primo traguardo.

### Scheletro comune

Tutti i personaggi usano lo stesso scheletro: le ossa MakeHuman per i giochi più le ossa di torsione. I personaggi si adattano allo scheletro, mai il contrario: è ciò che permette alle animazioni di valere per tutti.

### Strumenti

Blender solo da script in background (`blender -b --python scripts/blender/...`), **mai tramite il server MCP**: gli script restano nel repo e rigenerano lo stesso modello a ogni correzione.

### Revisione

- Una **parte** alla volta, con un **foglio di confronto** fisso (scansione e modello di gioco dalla stessa camera, viste davanti, lato, dietro e tre quarti, più uno screenshot nel gioco) e un **foglio delle pose**.
- Angelo dà tutte le correzioni insieme, in una lista numerata.

### Criterio di "fatto"

Un personaggio è finito quando:
1. il foglio di confronto è approvato;
2. il foglio delle pose è approvato, senza strozzature, compenetrazioni o pieghe a lenzuolo;
3. nel gioco, con un pattino montato, i piedi poggiano bene e il fondo dei pantaloni sta sulla forma di aggancio;
4. il modello ha al massimo 40.000 triangoli, con poche texture da 2048, e il gioco resta a 60 fps su un portatile di fascia media degli ultimi 4-5 anni con grafica integrata.

## Conseguenze

- **Lavoro di Angelo:** una scansione per personaggio, con un aiutante.
- **Stampe di terzi:** le grafiche sui vestiti restano nella texture. Il repo è pubblico: vanno elencate in `CREDITS.md` (ADR 0003).
- **Limiti:** pieghe e forme dei vestiti sono quelle del momento della scansione e si deformano solo con lo scheletro. Le parti sottili, scure o lucide si scansionano male.
- **Primo passo:** una scansione di prova di Angelo (`assets-src/characters/angelo/scansione/prova.glb`) per giudicare la qualità di KIRI prima di quella definitiva.
