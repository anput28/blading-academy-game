# ADR 0002 — Repository, materiale sorgente e pubblicazione

- **Stato:** Accettato
- **Data:** 2026-12-03
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

Il gioco usa modelli 3D di persone, pattini e luoghi reali, prodotti a partire da foto, video, misure e file Blender. Bisogna decidere dove sta il codice, dove sta il materiale di lavoro e dove si pubblica il gioco.

## Decisione

1. **Repository pubblico su GitHub.**
2. **Nel repository entrano solo gli asset finali** usati dal gioco: GLB ottimizzati, texture, audio. Il materiale di lavoro (foto, video, misure, file `.blend`, scansioni) resta **solo in locale**, nella cartella `assets-src/`, esclusa tramite `.gitignore`.
3. **Pubblicazione su GitHub Pages**, con build e deploy tramite GitHub Actions.
4. **I personaggi sono ispirati a persone reali**, non loro copie esatte. Lo garantiscono le immagini di riferimento che fornisce Angelo, già pensate come personaggi ispirati: il modello le replica fedelmente (ADR 0013).
5. Nel primo prototipo il personaggio giocabile è basato sul decisore stesso.

## Conseguenze

- Il gioco e i suoi asset finali sono **pubblici**: chiunque abbia il link può giocare e scaricare i modelli.
- Il materiale in `assets-src/` **non è versionato né salvato su GitHub**. Va protetto con un backup locale o in cloud: senza i `.blend` gli asset non si possono rigenerare né modificare.
- **Niente Git LFS per ora.** GitHub Pages non serve direttamente i file LFS e il repository resta semplice. Questo richiede asset finali compatti (limite di GitHub di 100 MB per file, con avviso a 50 MB). Ogni nuova esportazione di un GLB si somma alla storia del repository, quindi si committano solo le versioni significative. Se il repository cresce troppo, la decisione si rivede.
- Pattini e luoghi non riportano loghi o marchi commerciali.
