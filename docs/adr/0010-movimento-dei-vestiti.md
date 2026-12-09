# ADR 0010 — Movimento dei vestiti (ossa a molla)

- **Stato:** Accettato
- **Data:** 2026-12-09
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

I vestiti dell'avatar (ADR 0009) sono fermi: la caduta della maglietta oversize è simulata **una volta sola** in Blender, poi maglietta e cargo si muovono con lo scheletro come la pelle. Con le animazioni della fase 4 (spinta, salto, atterraggio, Soul, caduta) e con i movimenti che la vista già aggiunge al corpo (schiacciamento, inclinazione sul grind, ribaltamento), stoffa così larga sembra rigida. Vogliamo che reagisca al movimento: che resti indietro quando si accelera, sbatta all'atterraggio e si assesti.

Le strade considerate:

1. **Ondeggiamento finto nello shader:** semplicissimo e senza costo, ma non reagisce davvero ai movimenti. Sembra vento, non inerzia.
2. **Ossa a molla ("spring bones"):** poche ossa in più nei vestiti, mosse nel gioco da molle smorzate. È il metodo più diffuso nei giochi.
3. **Simulazione cotta in Blender per ogni animazione:** la più realistica, ma fa sempre lo stesso movimento qualunque cosa succeda nel gioco, e il file cresce a ogni animazione.
4. **Simulazione di tessuto in tempo reale nel browser:** Havok in Babylon.js simula i corpi rigidi, non i tessuti. Servirebbe un risolutore fatto da noi su migliaia di vertici, con le collisioni con il corpo. È la più complessa e la più costosa, e non ripaga per un personaggio visto da dietro.

## Decisione

Si usano le **ossa a molla** (strada 2).

### Ossa nei vestiti (Blender)

`scripts/blender/build_avatar.py` aggiunge allo scheletro circa **20 ossa con il prefisso `spring_`**, in catene corte attaccate al corpo:

- **orlo della maglietta:** sei catene da due ossa (davanti, dietro, fianchi), attaccate al busto;
- **maniche:** una catena da un osso per manica, attaccata alla spalla;
- **orlo dei cargo:** tre catene da un osso per gamba (davanti, esterno, dietro), attaccate alla coscia;
- **patte delle tasche:** un osso per tasca.

I vertici dei vestiti passano **gradualmente** dai pesi del corpo a quelli delle ossa a molla: niente sul busto o sul bacino, pieno peso all'orlo. Così la stoffa vicina al corpo resta ferma e si muove solo quella libera. Le ossa a molla stanno ferme nelle azioni esportate: le muove solo il gioco.

### Molle nel gioco

Un nuovo modulo di vista, `src/view/clothSprings.ts` (ADR 0006), aggiorna le catene a ogni fotogramma, dopo l'animazione:

- ogni osso ha una **posizione di riposo**, quella che avrebbe se fosse rigido con il genitore. La punta dell'osso la insegue con una **molla smorzata** in coordinate del mondo. Così risente dell'inerzia di tutto ciò che muove il corpo: animazioni, velocità, salti, rotazioni e i movimenti della vista;
- un po' di **gravità** tira la stoffa verso il basso;
- un **angolo massimo** dal riposo impedisce strappi esagerati;
- poche **sfere e capsule** sul corpo (busto, bacino, cosce) spingono fuori le punte, perché la stoffa non entri nel corpo;
- passo di calcolo **fisso**, con un limite ai passi per fotogramma, perché il risultato non dipenda dalla frequenza dei fotogrammi;
- dopo un teletrasporto (ricominciare con R) le molle ripartono dal riposo, senza scatti.

Il modulo tocca solo la vista: la simulazione dello skater non cambia.

### Parametri

Rigidità, smorzamento, gravità e angolo massimo sono regolabili **per gruppo** (orlo della maglietta, maniche, orlo dei cargo, patte) nel pannello F4, come gli altri parametri. Un interruttore spegne le molle per il debug e per confrontare.

## Conseguenze

- **Quando:** si fa insieme alle animazioni della fase 4, così le molle si regolano sui movimenti veri. Nella posa fissa di oggi reagirebbero solo a velocità, salti e rotazioni.
- **Prestazioni:** una ventina di ossa costa pochissimo; l'obiettivo dei 60 fps resta.
- **Limiti:** le ossa spostano la stoffa a blocchi morbidi, senza nuove pieghe che si formano e scompaiono. In movimenti molto bruschi qualche leggera compenetrazione è possibile. La strada 3 resta possibile per qualche momento speciale (per esempio una caduta), sopra le molle.
- **Test:** test unitari sulla molla: torna a riposo, resta stabile con passi lunghi, rispetta l'angolo massimo e le sfere.
- **Altri personaggi:** lo stesso script e lo stesso modulo valgono per i compagni, con le loro catene.
