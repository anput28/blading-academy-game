# Grind Game – Schema comandi e interazione

Dec 3, 2026 · @Angelo

## Riassunto

Il giocatore sceglie il trick con **un tasto famiglia + una direzione**: tutto il resto lo deduce il gioco dal modo in cui lo skater arriva sull'ostacolo.

- **Cosa sceglie il giocatore:** solo ciò che uno skater vero decide (soul o groove, quale grind).
- **Cosa deduce il gioco:** lato del corpo (frontside/backside), alley-oop, topside, fakie/switch, rotazioni.
- **Risultato:** circa 28 grind base selezionabili con 2 tasti, 8 direzioni e 1 dorsale; le centinaia di combinazioni di Book of Grinds (es. Kindgrind = AO Topside Mizou) nascono dal gameplay, non da comandi dedicati. Gli air trick usano lo stesso schema: tasto Grab + direzione, rotazione con lo stick, flip allo stacco.
- **Obiettivi:** imparabile in 5 minuti, profondo per chi vuole fare combo, identico su gamepad, tastiera e touch.

## Struttura dei trick

I trick di [Book of Grinds](https://bookofgrinds.com/index.html) sono combinazioni di pochi elementi, quindi l'input deve selezionare solo il grind base.

| Livello | Contenuto | Quantità | Chi lo decide |
| --- | --- | --- | --- |
| Famiglia soul | Soul, Makio, Mizou, PStar, Acid, Citric Acid, X Grind, Mistrial, Torque Soul, Stub Soul, Hot Dog, Tea Kettle, Negative Tea Kettle, Sidewalk | 14 | Giocatore |
| Famiglia groove | Frontside, Royale, Unity, Torque, Full Torque, Backslide, Darkslide, Fastslide, Pudslide, Cab driver, Tabernacle, Wheelbarrow, UFO | circa 14 (ognuno anche in versione Backside) | Giocatore; il lato lo decide il gioco |
| Varianti | Alleyoop, Topside, Fakie, Switch, Truespin, Zero Spin, Half Cab, Full Cab, Spin, Negative, Rough, Tough, Darkside, Farside, Disaster, Step, Stall, Channel, Christ, Grabbed, Rocket | 21 | Per lo più il contesto del salto |
| Nomi speciali | Fishbrain (Topside Makio), Kindgrind (AO Topside Mizou), Soyale (AO Torque Soul), Sunny Day, Cloudy Night, Misfit, Savannah… | 13 | Calcolati: base + varianti |

## Sistema di input a tre livelli

I primi due livelli li sceglie il giocatore, il terzo lo calcola il gioco al momento del contatto.

&#91;embedded content: sistema di input · 3 livelli\]

Un solo gesto (tasto + direzione) produce il grind base; le varianti si aggiungono da sole in base a come lo skater è saltato e arrivato.

## Mappatura direzione → grind

Ogni famiglia ha 9 posizioni (neutro + 8 direzioni) su 2 pagine: 18 slot per famiglia, sufficienti per tutti i grind base. La pagina 2 si attiva tenendo premuto il dorsale. Assegnazione provvisoria, da validare nei playtest.

**Famiglia soul**

| Stick | Pagina 1 | Pagina 2 (dorsale) |
| --- | --- | --- |
| Neutro | Soul | Hot Dog |
| ↑ | Makio | Tea Kettle |
| ↓ | Mizou | Negative Tea Kettle |
| ← | Acid | Citric Acid |
| → | PStar | Sidewalk |
| ↖ | X Grind | — |
| ↗ | Mistrial | — |
| ↙ | Torque Soul | — |
| ↘ | Stub Soul | — |

**Famiglia groove** (frontside o backside deciso dal gioco)

| Stick | Pagina 1 | Pagina 2 (dorsale) |
| --- | --- | --- |
| Neutro | Frontside / Backside | UFO |
| ↑ | Royale | Tabernacle |
| ↓ | Unity | Wheelbarrow |
| ← | Torque | Cab driver |
| → | Full Torque | — |
| ↖ | Backslide | — |
| ↗ | Darkslide | — |
| ↙ | Fastslide | — |
| ↘ | Pudslide | — |

Criterio di assegnazione: grind simili su direzioni vicine (es. le varianti "girate" del soul a sinistra, i grind su un piede solo in alto), così un errore di direzione produce comunque un trick simile.

## Varianti dedotte dal contesto

Le varianti non hanno un tasto: il gioco le legge dallo stato dello skater al momento del contatto.

| Variante | Regola di rilevamento | Input del giocatore |
| --- | --- | --- |
| Frontside / Backside | Petto o schiena rivolti all'ostacolo durante l'approccio | Nessuno |
| Alleyoop (AO) | Rotazione nel salto nel verso opposto a quello naturale verso l'ostacolo | Direzione della rotazione in aria |
| Topside | Contatto con la parte superiore dell'ostacolo dopo un salto sopra il bordo | Altezza del salto |
| Fakie / Switch | Posizione di pattinata (all'indietro / piedi invertiti) all'arrivo | Posizione corrente |
| Truespin, Zero Spin, Half Cab, Full Cab | Gradi di rotazione accumulati in aria e verso | Rotazione in aria |
| Negative, Rough, Tough, Darkside, Farside | Varianti tecniche avanzate | Tasto modificatore in modalità Pro (da definire) |
| Christ, Grabbed, Rocket, Channel | Posa di stile durante il grind, dà punti extra | Tasto stile tenuto premuto + direzione |
| Stall | Velocità sotto una soglia durante il contatto | Nessuno |

Il nome mostrato a schermo si compone come: varianti + grind base, sostituito dal nome speciale quando esiste (Topside + Makio → Fishbrain).

## Air trick

Gli air trick seguono la stessa logica dei grind: in aria **tasto Grab + direzione** sceglie la presa, la rotazione si fa con lo stick e i flip si lanciano allo stacco dalla rampa.

**Grab** (tasto Grab in aria)

| Stick | Pagina 1 | Pagina 2 (dorsale) |
| --- | --- | --- |
| Neutro | Mute | Rocket |
| ↑ | Japan | Med |
| ↓ | Safety | Double |
| ← | Method | — |
| → | Stale | — |
| ↖ | Liu Kang | — |
| ↗ | Judo | — |
| ↙ | Canon | — |
| ↘ | X Grab | — |

**Spin e flip**

| Trick | Come si esegue | Note |
| --- | --- | --- |
| Spin 180, 360, 540, 720… | Stick ruotato a sinistra o destra in aria; i gradi si sommano | Il verso decide anche l'alley-oop sul grind successivo |
| Late spin | Rotazione iniziata dopo la presa | Riconosciuto dal gioco |
| Frontflip / Backflip | Salto tenuto allo stacco + ↑ / ↓ | Solo da rampa o quarter |
| Misty flip / Corkscrew | Salto tenuto allo stacco + ← / → | Combinabili con lo spin |
| Flat spin | Salto tenuto allo stacco + ↙ o ↘ | Asse di rotazione orizzontale |
| Versioni fakie | Stessi comandi partendo all'indietro | Dedotte dalla posizione |
| Bio flip, McTwist | Flip + spin combinati | Riconosciuti dalla combinazione |

Tenere premuto Grab più a lungo accentua la presa (tweak) e dà più punti; se non la si rilascia prima di toccare terra, lo skater cade. Il nome a schermo si compone come per i grind, ad esempio "Fakie 540 Liu Kang".

## Schema comandi per piattaforma

Le stesse azioni su tutte le piattaforme; cambia solo il dispositivo fisico.

| Azione | Gamepad | Tastiera | Touch |
| --- | --- | --- | --- |
| Movimento / direzione trick | Stick sinistro | W A S D | Joystick virtuale a sinistra |
| Salto | A / Croce | Spazio | Tap sul tasto Salto |
| Grind famiglia soul | X / Quadrato | J | Tasto Soul a destra + swipe nella direzione |
| Grind famiglia groove | B / Cerchio | K | Tasto Groove a destra + swipe nella direzione |
| Grab in aria | Y / Triangolo + direzione | I + direzione | Tasto Grab + swipe nella direzione |
| Flip (da rampa) | Salto tenuto allo stacco + direzione | Spazio tenuto + direzione | Pressione prolungata su Salto + swipe |
| Pagina 2 (grind e grab) | Dorsale destro (R1/RB) | Shift | Pressione prolungata sul tasto |
| Stile (Christ, Grabbed…) | Dorsale sinistro (L1/LB) + direzione | L + direzione | Due dita sullo schermo |
| Rotazione in aria | Stick sinistro durante il salto | A / D in aria | Swipe circolare |
| Uscita dal grind | Salto | Spazio | Tap sul tasto Salto |

In three.js gamepad e tastiera si leggono con la Gamepad API e gli eventi da tastiera del browser; il touch usa i Pointer Events.

## Tempi, feedback e modalità

Il sistema perdona il timing: il comando conta se arriva in aria o subito dopo il contatto.

- **Buffer di input:** il comando vale se dato durante il salto o entro circa 150 ms dal contatto con l'ostacolo; vale l'ultimo comando ricevuto.
- **Cambio grind:** durante il grind, tasto famiglia + nuova direzione passa a un altro grind (transfer); ogni cambio aumenta il moltiplicatore della combo.
- **HUD in aria:** un piccolo indicatore radiale mostra la silhouette del grind associato a ogni direzione per la famiglia premuta.
- **Nome del trick:** appare al contatto, composto da varianti + grind base o dal nome speciale.
- **Modalità Facile:** un solo tasto grind; il gioco sceglie un grind adatto all'ostacolo e all'approccio.
- **Modalità Pro:** schema completo, con varianti tecniche e tasto modificatore.

## Fonti

- [Book of Grinds – indice dei trick](https://bookofgrinds.com/index.html)
- [SkaMiDan – Airs, Grabs & Spins, trick list aggressive inline](https://www.skamidan.com/en/blogs/aggressive-inline-skating-tutorials-and-learning/airs-grabs-spins-trick-list-of-aggressive-inline-skating-tricks-and-difficulty-levels-flips-jumps-jumping)
