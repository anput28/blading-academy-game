# assets-src — materiale sorgente (solo locale)

Questa cartella contiene il materiale di lavoro per produrre gli asset: file `.blend`, foto e video di riferimento, misure, scansioni. **Il suo contenuto non va su GitHub** (vedi `docs/adr/0002-repository-e-pubblicazione.md`): solo questo README è versionato.

⚠️ **Fai un backup** di questa cartella (ad esempio sincronizzandola con un servizio cloud): senza i `.blend` gli asset non si possono più modificare.

Organizzazione (personaggi e animazioni seguono l'ADR 0013):

```
assets-src/
├─ characters/<nome>/
│  ├─ riferimenti/        immagini del personaggio completo e dettagli (viso, pattini, protezioni)
│  └─ <nome>.blend
├─ animations/<azione>/   tutto il materiale di un'animazione
│  ├─ <vista>.mp4         riprese (es. dietro.mp4, lato.mp4)
│  └─ recordings/         registrazioni di FreeMoCap: <azione>-<vista>/
├─ skates/<modello>/
└─ locations/<luogo>/
```

FreeMoCap salva in `~/freemocap_data/recordings/`: a elaborazione finita, la registrazione si sposta in `animations/<azione>/recordings/`.
