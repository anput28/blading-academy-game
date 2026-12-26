# Modo di lavorare

- **Vale per:** il branch `alternative-dev`, la versione del gioco descritta nell'[ADR 0015](adr/0015-stile-e-personaggi-stilizzati.md).
- **Ruoli:** Angelo decide e approva; Claude propone, realizza e documenta. Ad Angelo non si chiede lavoro manuale.

## Il percorso

Prima di tutto si sceglie lo stile, una volta sola. Poi il lavoro procede a blocchi, e ogni blocco ripete gli stessi passi.

| Passo | Skill | Risultato | Cosa fa Angelo |
|---|---|---|---|
| Stile (una volta) | `/mattpocock-skills:prototype` | Tre varianti di colore e luce nel gioco | Ne sceglie una |
| 1. Chiarire, se restano dubbi | `/mattpocock-skills:grill-with-docs` | Decisioni in ADR e glossario | Risponde alle domande |
| 2. Specifica | `/mattpocock-skills:to-spec` | Una issue che descrive il blocco | Conferma cosa si verifica con i test |
| 3. Ticket | `/mattpocock-skills:to-tickets` | Issue piccole, con le dipendenze | Approva l'elenco |
| 4. Realizzazione, un ticket per volta | `/mattpocock-skills:implement` | Codice, test, revisione e commit | Approva il risultato |
| 5. Bilancio | `/mattpocock-skills:retro` | Miglioramenti al metodo | Sceglie quali adottare |

Lo stile viene prima della specifica perché si decide guardandolo.

## I blocchi

1. **Aspetto e movimento** (✅ completato il 2026-12-26, issue #3)**:** Angelo, il park e le cinque animazioni della prova (fermo, spinta, salto, atterraggio, Soul), più le cadute.
2. **Grind e trick:** gli altri grind, gli spin e i grab. Comincia dal passo 1, perché i grind groove chiedono regole nuove, per esempio per distinguere frontside e backside.
3. **Demo completa:** una pattinata più fluida e divertente, il resto del catalogo delle animazioni, suoni, HUD e menu. Comincia dal passo 1, per decidere che cosa cambiare nella pattinata.

La specifica di un blocco si scrive solo quando il precedente è finito, così tiene conto di quello che si è imparato.

## Regole

### Sessioni

- Il prototipo ha una sessione sua. Dopo la scelta dello stile, specifica e ticket del primo blocco si fanno nella stessa sessione.
- Negli altri blocchi, i passi da 1 a 3 stanno in un'unica sessione.
- Ogni ticket parte da una sessione pulita: `/clear`, poi `/mattpocock-skills:implement` con il numero del ticket.
- Il bilancio si fa prima di `/clear`, nella sessione su cui si riflette.

### Branch

- Si lavora su `alternative-dev`. `main` segue la sua strategia e non si tocca da qui.
- Il codice del prototipo resta in un branch `prototype/<nome>`. Su `alternative-dev` arriva solo lo stile scelto.
- Ogni push su `alternative-dev` pubblica entrambe le versioni: `main` in `/`, questa in [`/alternative/`](https://anput28.github.io/blading-academy-game/alternative/). Un push su `main` toglie questa versione dal sito, finché il suo `deploy.yml` non è aggiornato: si ripubblica con `gh workflow run deploy.yml --ref alternative-dev`.

### Issue

- Le issue sono in comune con `main`: quelle di questa versione hanno l'etichetta `alternative-dev`.
- Si chiudono a mano a lavoro approvato: la chiusura automatica dai commit funziona solo su `main`.

### Approvazioni

- **Logica** (pattinata, grind, nomi dei trick): test automatici, poi la prova di Angelo nel gioco.
- **Aspetto e animazioni:** immagini dalla camera di gioco e, per ogni grind, il foglio con la posa da più lati. L'approvazione di Angelo è scritta tra i criteri del ticket.
- **Prestazioni:** gli fps si misurano a ogni cambiamento di luce, ombre, foschia o modelli.
- **Strumento:** immagini e fps si ottengono con `npm run scatti` (vedi il [README](../README.md#immagini-e-fps)).

### Un ticket per volta

Non si usa `/mattpocock-skills:implement-spec`, che realizza tutti i ticket in parallelo. Le approvazioni servono man mano, e più ticket modificherebbero lo stesso file 3D del personaggio, che non si può unire automaticamente.

## Problemi lungo la strada

- **Qualcosa non funziona e la causa non è chiara:** `/mattpocock-skills:diagnosing-bugs`.
- **Una decisione presa non regge più:** ci si ferma, se ne parla e si aggiorna l'ADR prima di continuare.
