# Idea di gioco — documento di lavoro

> **Come usare questo documento**
> Non è un modulo da compilare tutto e subito. Serve a mettere su carta l'idea così com'è oggi, anche se incompleta o contraddittoria.
> - Scrivi liberamente: va bene una frase, un elenco, uno schizzo descritto a parole.
> - Se una domanda non ti dice niente, saltala o scrivi `?`.
> - Se hai più ipotesi, scrivile tutte: le valutiamo insieme.
> - Usa questi segni per dare peso alle cose:
>   - **[!]** = fondamentale, senza questo non è il gioco che ho in mente
>   - **[+]** = mi piacerebbe, ma è trattabile
>   - **[?]** = non sono sicuro, ne parliamo
>
> Le domande tra parentesi sono solo spunti, non devi rispondere a tutte.

---

## 1. L'idea in breve

**In una frase:**
_Un gioco in cui puoi fare grind con pattini aggressive in diversi luoghi reali._

**Cosa fa il giocatore, minuto per minuto:**
_L'utente avvia una nuova partita dal menù. L'utente seleziona lo skater da usare, i pattini da indossare e il luogo in cui fare skate (uno skatepark, una bowl oppure un luogo "street"). Una volta caricata la mappa, l'utente pattina liberamente, salta, effettua rotazioni. Sfruttando i comandi dedicati l'utente può effettuare grind ed air tricks. Se il grind/trick viene eseguito bene l'utente guadagna punti ed sale di livello quando raggiugne dei checkpoint; se invece il grind/trick fallisce il giocatore cade o perde l'equilibrio, l'utente perde punti e scende eventualmente di livello.
Se l'utente sale di livello sblocca nuovi trick e nuovi pattini da indossare.
Il sistema di comandi descritto dopo permetti di effettuare più trick/grind in rapida successione. 
Quando l'utente non vuole più giocare, mette pausa ed esce dal gioco tornando al menu._

**La sensazione che voglio dare:**
_Sfida e divertimento: questo deve essere uno gioco per i miei compagni di allenamento (facciamo parte di una academy di pattinaggio aggressive) in cui loro possono provare dei grind con i loro personaggi digitali nei luoghi della Puglia in cui ci alleniamo._

**Cosa lo rende diverso / interessante:**
_Questo è un vero e proprio simulatore di pattinaggio aggressive in luoghi reali. I luoghi selezionabili devono essere luoghi reali in Puglia, come skatepark, bowl o zone della città, ricreati in 3d partendo da riferimenti reali come immagini e progetti trovati online. I personaggi saranno reali, perchè saranno gli avatar dei miei compagni. I modelli di pattini anche saranno quelli realmente in commercio, o comunque molto simili per non avere problemi legati. I grind e gli air trick saranno le repliche di quelli descritti in https://bookofgrinds.com/index.html._

---

## 2. Ispirazioni e riferimenti

_Il riferimento deve essere il pattinaggio aggressive reale, in quanto il gioco deve essere un simulatore. Magari il linea generale il gioco può ispirarsi a Tony Hawk's Pro Skater 5. La bibbia del gioco è Book Of Grinds (https://bookofgrinds.com/index.html), un sito storico che spiega tutti i grind del pattinaggio aggressive._

| Riferimento | Cosa mi piace / cosa prenderei come spunto | Cosa invece NON voglio |
|---|---|---|
| | | |
| | | |

---

## 3. Gameplay

### 3.1 Obiettivo
_Una partita non ha una durata definita. L'utente può selezionare qualsiasi personaggio prima della partita. Ogni personaggio usato dall'utente avrà un livello, quindi i punti accumulati durante il gioco non sono legati all'utente che gioca, ma al personaggio con cui l'utente gioca. All'inizio sono disponibili solo alcuni modelli di pattini e pochi grind. Man mano che l'utente guadagna punti e sele di livello sblocca pattini e grind. Il sistema di livelli, permette di accumulare punti ad ogni grind eseguito bene. Ci saranno N livelli sbloccabili al raggiungimento di un certo numero di punti sempre crescente. Quando si raggiunge un nuovo il livello si sbloccano grind e/o pattini nuovi._

### 3.2 Azioni del giocatore
_Tutto quello che il giocatore può fare è descritto specificamente nel file [input_system.md](./input_system.md)._

### 3.3 Controlli
_Il sistema di controlli e combinazioni di comandi è descritto specificamente nel file [input_system.md](./input_system.md)._

### 3.4 Ciclo di gioco
_pattina → fai grind → accumula punti → raggiungi un nuovo livello → sblocchi grind e pattini → riprovi._

### 3.5 Sfida e difficoltà
_Il gioco è un simulatore quindi il posti in cui fare trick sono gli ostacoli e la complessità dei trick determina la difficoltà del gioco._

### 3.6 Progressione
_Il sistema di livelli, permette di accumulare punti ad ogni grind eseguito bene. Ci saranno N livelli sbloccabili al raggiungimento di un certo numero di punti sempre crescente. Quando si raggiunge un nuovo il livello si sbloccano grind e/o pattini nuovi._

### 3.7 Durata
Non c'è una durata fissa, l'utente può giocare quanto vuole.

---

## 4. Mondo, personaggi e storia

- **Ambientazione:** _Puglia attuale: il gioco permette di pattinare in luoghi reali della puglia ricreati in 3d tramite tutti i riferimenti necessari._
- **Protagonista:** _Ogni utente può scegliere il suo giocatore all'inizio, da una lista predefinita, e può giocare solo con quello._
- **Storia o pretesto:** _Non c'è una trama, questo è un simulatore di pattinaggio aggressive._
- **Tono:** _Realistico_

---

## 5. Aspetto visivo e audio

- **Visuale:** 3D in terza persona
- **Stile grafico:** _3d realistico ma non eccessivamente per non appesantire il gioco._
- **Musica:** _ci saranno dei brani a rotazione_
- **Effetti sonori:** _il suono del pattinaggio, il suono dei grind su metallo e cemento, il suono di atterraggio dopo un salto._
- **Ho già degli asset?** _Gli asset saranno predisposti in una apposita cartella "Assets"_

---

## 6. Interfaccia e schermate

_(Quali schermate immagini? Elenca e descrivi brevemente.)_

- [x] Menu principale
- [x] Schermata di selezione del personaggio (solo al primo avvio)
- [x] Schermata di selezione dei pattini (sempre)
- [x] Schermata di selezione del luogo (sempre)
- [x] Schermata di gioco (cosa si vede a schermo: punteggio e livello, tempo)
- [x] Pausa
- [x] Impostazioni
- [x] Classifica

---

## 7. Aspetti social e online

- _Giocatore singolo_
- Classifiche condivise: _per ora no_
- Salvataggio dei progressi: _nel browser va bene_
- Condivisione di risultati / replay: _per ora no_

---

## 8. Obiettivi del progetto

- **Perché lo faccio:** _per divertimento, per imparare e per fornire un gioco ad hoc all'associazione con cui faccio pattinaggio._
- **Chi ci giocherà:** _io e i miei compagni di corso di pattinaggio aggressive._
- **Dove lo pubblicherei:** _ su itch.io o su github pages._
- **Il mio ruolo:** _Sono un programmatore con esperienza in web development. In questo progetto voglio svolgere la parte del Project Manager e Design Architect. Voglio che sia tu a scrivere il codice ma io devo validare qualsiasi decisione. Soprattuto per la parte dei modelli 3d dei personaggi, pattini e luoghi io ti devo fornire tutto il materiale che potrebbe servirti a creare dei modelli 3d fedeli, sarai tu a decidere se usare blender con mcp o altre soluzioni tecniche, basta che me lo dici e documenti tutto._

---

## 9. Preferenze tecniche (solo se ne hai)
- Linguaggio / framework / motore preferito o da evitare: _Stavo pensando a Three.js con modelli blender, ma non ho una preferenza, valutiamo insieme la soluzione ideale._
- Deve girare offline? Su browser vecchi? Su dispositivi poco potenti? _Deve girare su browser moderni._

---

## 10. Primo traguardo

**La versione più piccola che sarebbe già divertente da provare:**
_Il primo prototipo non deve avere il sistema di punteggio con livelli e grind/pattini sbloccabili. Il giocatore può selezionare un personaggio, un paio di pattini tra tutti quelli disponibili e giocare eseguendo tutti i trick disponibili. In particolare, nel primo traguardo voglio un solo personaggio, un solo paio di pattini e un solo grind eseguibile. Ci sarà un solo luogo giocabile e sarà uno skatepark._

**Cosa vorrei vedere funzionare per primo:**
_Vorrei vedere funzionare bene la fisica del pattinaggio all'interno di uno skatepark._
---

## 11. Paletti

**Cose che il gioco NON deve essere / fare:**
_Il gioco non deve essere laggare; non deve soffrire di prestazioni, quindi nel caso si utilizzano modelli meno dettagliati per favorire le performance._

---

## 12. Dubbi e domande aperte
_Non so bene come creare i modelli 3d per il gioco in modo fedele. Ho un mcp server di blender con una skill per claude, ma non so se può essere utile per il gioco. Questo vale sia per i personaggi, sia per modelli dei pattini e sia per i luoghi. Tutti i modelli devono replicare entità reali e posso fornire tutti i riferimenti visivi che servono per ricreare in modo fedele i modelli. Non so se ci sono librerie o tecnologie in qualsiasi linguaggio che possono tornare utili per questo scopo, aiutami a capire come affrontare la creazione dei modelli e come organizzare tutte le risorse necessarie. In generale, aiutami a gestire la manutenibilità del progetto in modo da avere una code base organizzata._

---

## 13. Note libere
