# Guida alla scansione di un personaggio

Come fare la scansione 3D di una persona con il telefono e **KIRI Engine**, per creare il suo personaggio nel gioco (ADR 0014). Servono due persone: chi viene scansionato e chi scansiona. Tempo: circa 20 minuti, più l'elaborazione di KIRI.

## Prima di cominciare

- **App:** installa KIRI Engine (Android o iPhone) e crea un account gratuito. Il piano gratuito basta.
- **Luce:** uniforme e senza ombre nette. L'ideale è all'aperto con il cielo coperto, oppure una stanza con tante luci diffuse. Niente sole diretto, niente faretto da un lato solo.
- **Spazio:** serve poter girare intorno alla persona a circa 1,5 m di distanza. Pavimento con un po' di disegno (piastrelle, cemento) aiuta l'app; evita pavimenti lucidi.
- **Sfondo:** meglio fermo e con dettagli. Nessuno deve passare dietro durante la scansione.

## Chi viene scansionato

- Indossa **tutto quello che deve avere il personaggio**: vestiti, casco, protezioni e pattini. Quello che non indossa non ci sarà nel modello.
- Posa: **in piedi sui pattini**, gambe un po' divaricate, **braccia lontane dal corpo a circa 40°**, **dita aperte**, sguardo dritto avanti, bocca chiusa.
- **Restare immobile** per tutta la scansione: niente movimenti di testa, braccia o respiro profondo. Se è difficile restare fermi sui pattini, appoggiarli a terra bloccati (per esempio contro un listello) va bene.

## Chi scansiona

1. Apri KIRI Engine e scegli **Photo Scan**.
2. Fai **tre giri completi** intorno alla persona, camminando lentamente e tenendo tutta la persona nell'inquadratura:
   - **giro alto:** telefono sopra la testa, inclinato verso il basso (si vedono casco e spalle);
   - **giro medio:** telefono all'altezza del petto;
   - **giro basso:** telefono all'altezza delle ginocchia, inclinato verso l'alto (si vedono sotto le braccia e i pattini).
3. Scatta una foto ogni pochi passi: **100-150 foto in tutto**, che si sovrappongono molto tra loro. Il piano gratuito ne accetta al massimo 150.
4. Aggiungi qualche foto ravvicinata del **viso** e delle **mani**, sempre girando intorno.
5. Carica le foto e avvia l'elaborazione. Le impostazioni predefinite vanno bene.

## Export

1. Quando KIRI ha finito, apri il modello e controlla che sia completo: testa, braccia, mani e pattini presenti.
2. Esporta in formato **GLB**, con la texture.
3. Copia il file sul computer in `assets-src/characters/<nome>/scansione/`. Per la prova di Angelo il nome è `prova.glb`.

Da qui in poi il lavoro è di Claude: pulizia, adattamento allo scheletro e fogli di confronto da approvare.

## Se qualcosa va storto

- **Buchi o parti mancanti:** rifai la scansione con più foto nella zona mancante, di solito sotto le braccia o tra le gambe.
- **Modello "sdoppiato" o sfocato:** la persona si è mossa. Rifai la scansione.
- **Parti scure o lucide deformate** (pattini, casco): è normale; i pattini si rifanno comunque a parte.
