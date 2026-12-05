# ADR 0007 — Modello del grind (Soul)

- **Stato:** Accettato
- **Data:** 2026-12-05
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

La fase 3 del primo traguardo chiede un grind, il **Soul**, eseguibile in modo affidabile su rail (metallo) e ledge (cemento), con equilibrio, uscita con salto, caduta e nome del trick a schermo (vedi `docs/piano-primo-traguardo.md`). Le curve di grind arrivano già dai file dei luoghi (`GRIND_`, ADR 0004); lo schema dei comandi è in `docs/input-system.md`; l'architettura in ADR 0006.

## Decisione

### Aggancio

- Il grind si chiede con il **tasto della famiglia soul** (V, X/Quadrato). Il comando vale se dato **in aria** (resta valido per tutto il volo) oppure **entro un breve buffer** (150 ms) da quando si tocca terra vicino alla curva.
- Lo skater si aggancia quando i piedi arrivano **entro una distanza regolabile** (circa 35 cm) da una curva di grind, **dall'alto o alla stessa altezza** (non da sotto), con una **velocità minima lungo la curva**.
- Senza il tasto, rail e ledge restano ostacoli come prima.
- Dopo un'uscita serve un nuovo comando per riagganciarsi.

### Posizione e nome

- **Soul:** nella vista il corpo sta di traverso alla curva, come in Book of Grinds; nella simulazione i pattini restano orientati lungo la curva, nel verso (avanti o fakie) con cui si è arrivati, così l'uscita atterra pulita.
- Il gioco deduce le varianti dal modo in cui si arriva:
  - **Fakie:** si arrivava all'indietro.
  - **Alley-oop:** lo skater ruota "dal lato sbagliato", cioè lontano dall'ostacolo: con i pattini già girati verso il lato da cui si arriva, invece che verso l'ostacolo.
- Il nome si compone come varianti + grind base (es. "Fakie Alley-oop Soul").
- **Catalogo dei grind come dati** (`content/tricks/grinds.json`): famiglia, direzione, pagina e nome. Il gesto famiglia + direzione sceglie il grind; finché un grind non c'è, si usa quello neutro della famiglia (il Soul).

### Movimento sul grind

- Si scorre lungo la curva **conservando la velocità** lungo la curva al momento dell'aggancio (quella di traverso si perde).
- **Attrito per superficie** (`content/surfaces/surfaces.json`): il metallo scorre più del cemento. Si somma la resistenza dell'aria.
- La **gravità lungo la curva** accelera nei rail in discesa e rallenta in salita.
- A **fine curva** si esce in aria con la velocità che si ha, con il coyote time per saltare.
- Sotto una velocità minima lo skater **si ferma e scende** dalla curva.

### Equilibrio

- Un valore di equilibrio va da −1 a +1: oltre ±1 lo skater **cade** di lato.
- L'equilibrio è instabile: uno sbilanciamento tende a crescere. Spinte casuali lo disturbano, **sempre di più con il tempo e la velocità**.
- All'aggancio si parte già **sbilanciati da un lato a caso**: bisogna correggere subito. Senza toccare nulla si cade in circa un secondo, mentre chi corregge bene resta su diversi secondi (parametri tarati il 2026-12-05 dopo il primo playtest: "troppo facile").
- Il giocatore lo corregge con **sinistra/destra** (A/D, stick): si preme dal lato opposto a quello in cui pende.
- Ogni grandezza (instabilità, disturbo, correzione, smorzamento, crescita con tempo e velocità) è un parametro nel pannello F4. La modalità Facile sarà un insieme più permissivo degli stessi valori.
- Le spinte casuali usano un generatore con seme, così i test sono ripetibili.

### Uscita

- **Salto** (Spazio, si carica tenendo premuto): si salta via dalla curva e si atterra con le regole di ADR 0005.
- **Fine curva**, **stop** per velocità troppo bassa, **caduta** per equilibrio perso.

### Eventi e HUD

- Lo skater emette `skater:grind-start` (nome del trick, superficie) e `skater:grind-end` (causa, durata, distanza).
- L'HUD mostra il **nome del trick** al contatto e una **barra dell'equilibrio** durante il grind. Nella vista la capsula si mette di traverso, diventa gialla e si inclina con l'equilibrio.

### Struttura (ADR 0006)

- `sim/grind/`: rete delle curve (punto più vicino, posizione lungo la curva), equilibrio, superfici.
- `sim/tricks/`: catalogo dei grind e composizione dei nomi.
- `sim/skater/states/grinding.ts`: il nuovo stato.

## Conseguenze

- Aggiungere un grind della famiglia soul o groove significa aggiungere un record al catalogo (e, nella fase 4, la posa).
- Aggiungere una superficie significa aggiungere i suoi valori in `surfaces.json` (e la convenzione in ADR 0004).
- Le uscite più tecniche (rotazioni in uscita, transfer, cambio grind) restano fuori dal primo traguardo.
