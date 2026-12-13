# ADR 0011 — Animazioni dello skater

- **Stato:** Accettato
- **Data:** 2026-12-09
- **Decisore:** Angelo (Project Manager / Design Architect)

> La tabella delle animazioni e l'ordine di lavoro sono sostituiti dal catalogo dell'ADR 0012.

## Contesto

L'avatar di Angelo è nel gioco con protezioni e pattini, ma in **posa fissa** (ADR 0009). Per far capire cosa succede, la vista deforma tutto il corpo: lo schiaccia con il salto carico, lo inclina sul grind e lo ribalta nella caduta. Le animazioni sono l'ultima parte della fase 4 legata al personaggio (`docs/piano-primo-traguardo.md`). Il piano approvato prevede **pose chiave fuse nel codice**. Insieme arrivano le ossa a molla dei vestiti (ADR 0010).

La simulazione ha quattro stati (`rolling`, `airborne`, `grinding`, `bailing`, ADR 0005 e 0007). Emette già gli eventi che servono: salto, atterraggio (pulito o no), caduta con la causa, inizio e fine del grind, rialzata. Il video di Angelo allo skatepark (ADR 0009) non mostra questi movimenti e **non si usa** come riferimento per le animazioni. Angelo procura, dove possibile, un video di riferimento per ogni animazione; vanno in `assets-src/characters/angelo/animazioni/`, solo in locale (ADR 0002).

## Decisione

### Le animazioni (Blender)

`scripts/blender/build_avatar.py` crea le animazioni come **azioni** dello scheletro, come fa già con la posa `stance`. Ogni posa è un elenco di rotazioni per osso, scritto come numeri in cima allo script, ricalcato sui fotogrammi del video di riferimento di quell'animazione. Se per un'animazione il video manca, la posa si costruisce dalla descrizione della tabella e si rifinisce con le correzioni di Angelo sulle immagini. Il bacino è sempre messo in modo che le ruote tocchino terra (o il grind) a quota 0.

| Azione | Tipo | Quando |
|---|---|---|
| `stance` | ciclo lento (respiro, piccoli aggiustamenti) | a terra, senza spinta: braccia distese lungo i fianchi |
| `push` | ciclo sinistra/destra, 1,4 s in tutto | a terra, mentre si spinge in avanti: busto un po' in avanti, pugni chiusi, braccia piegate a 90 gradi che oscillano avanti e indietro al contrario delle gambe (quando il sinistro spinge indietro, il braccio destro va avanti) |
| `push_fakie` | ciclo, spinta all'indietro a "C" | a terra, mentre si spinge all'indietro |
| `brake` | posa | frenata a T andando in avanti: il pattino dietro trascinato di traverso, a T contro il tallone di quello davanti, peso sulla gamba davanti |
| `brake_fakie` | posa | frenata a T andando all'indietro: il pattino che resta dietro rispetto alla marcia trascinato di traverso a T, busto girato a guardare dove si va |
| `crouch` | posa | carica del salto: si fonde con `stance` secondo la carica |
| `takeoff` | breve, una volta | allo stacco |
| `air` | posa con un leggero movimento | in volo: gambe raccolte, braccia aperte |
| `land` | breve, una volta | all'atterraggio: assorbe sulle ginocchia, più a fondo se l'atterraggio non è pulito |
| `soul` | posa | sul grind: corpo di traverso, il piede davanti di taglio nell'H-block, quello dietro sulla soul plate, braccia per l'equilibrio |
| `soul_lean_front`, `soul_lean_back` | pose | sul grind: si fondono con `soul` secondo l'equilibrio |
| `bail` | breve, una volta | caduta, all'indietro sul sedere |
| `getup` | breve, una volta | rialzata, prima di tornare in `stance` |

- Ogni animazione è fatta per **un solo piede avanti**, il **sinistro**, quello che Angelo tiene avanti. Le varianti fakie del grind usano la stessa posa: cambia solo il verso del corpo, che la vista già gestisce.
- Si animano solo le ossa del corpo. Le ossa a molla dei vestiti (ADR 0010) restano ferme nelle azioni: le muove il gioco.
- Nelle azioni finiscono solo le ossa che le pose muovono (bacino, busto, testa, braccia, gambe e dita), non mani e clavicole: le prime cinque azioni pesano circa 70 KB nel GLB.

### Nel gioco

Un nuovo modulo di vista, `src/view/skaterAnimator.ts`, sceglie l'animazione e la fonde con le altre. Al suo posto spariscono schiacciamento, inclinazione e ribaltamento del corpo in `SkaterView`.

- **Scelta:** dallo stato della simulazione, dagli eventi (salto, atterraggio, caduta, rialzata) e da pochi valori in sola lettura: velocità, carica del salto, verso (fakie), equilibrio sul grind.
- **Frenata:** con il comando opposto alla marcia parte `brake` o `brake_fakie`, secondo il verso. La posa si fonde con quella di base secondo quanto è premuto il comando: più si frena, più il pattino trascinato si mette di traverso e il peso va sulla gamba davanti.
- **Spinta:** la simulazione espone in sola lettura se in questo passo lo skater **sta spingendo** o **frenando**. Oggi lo sa solo dentro `rolling`; è l'unica piccola aggiunta alla simulazione, che non cambia il comportamento. La velocità del ciclo di spinta cresce con la velocità dello skater.
- **Fusione:** ogni passaggio è sfumato (circa 0,15 s, regolabile). Le animazioni "una volta" (stacco, atterraggio, caduta, rialzata) passano sopra a quella di base e poi lasciano il posto, senza scatti. Si usano i pesi dei gruppi di animazione di Babylon.
- **Fusioni continue:** la carica del salto passa gradualmente da `stance` a `crouch`; l'equilibrio sul grind sposta il peso tra `soul_lean_front` e `soul_lean_back`.
- **Tempi della simulazione:** la vista non cambia mai i tempi della simulazione (caduta, rialzata, salto). Se un'animazione e la simulazione hanno durate diverse, l'animazione si adatta.

### Vestiti (ADR 0010)

Nello stesso lavoro si aggiungono le ossa `spring_` nello script e il modulo `src/view/clothSprings.ts`, aggiornato dopo l'animatore, come descritto nell'ADR 0010.

### Parametri e debug

- Durata delle sfumature, velocità del ciclo di spinta e profondità dell'atterraggio sono parametri nel pannello F4, come gli altri.
- Nel pannello di debug compaiono l'animazione in corso e i pesi delle fusioni.

## Conseguenze

- **Struttura (ADR 0006):** l'animatore e le molle stanno in `view/`. La simulazione resta indipendente dalla grafica e i suoi test non cambiano; si aggiunge un test per il nuovo valore "sta spingendo".
- **Test:** test unitari sulla scelta dell'animazione (stato + eventi → animazione e pesi), senza Babylon.
- **Ritocchi:** cambiare una posa vuol dire correggere i numeri nello script e rigenerare, come per l'aspetto (ADR 0009).
- **Nuovi grind:** ogni grind nuovo avrà la sua posa (ADR 0007, "nella fase 4, la posa"); il catalogo indicherà il nome dell'azione.
- **Limiti:** le pose fatte con i numeri sono meno naturali del motion capture; si rifiniscono confrontandole con i video di riferimento e con le correzioni di Angelo. Spin in aria e grab restano fuori dal primo traguardo: in volo il corpo ruota tutto insieme, come oggi.
- **Ordine di lavoro:** prima `stance`, `push`, `push_fakie`, `brake` e `brake_fakie` (si vedono sempre), poi salto e atterraggio, poi Soul, caduta e rialzata, infine le ossa a molla. Dopo ogni gruppo: immagini da Blender per l'approvazione e prova nel gioco.
