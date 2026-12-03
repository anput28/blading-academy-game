# ADR 0003 — Licenze

- **Stato:** Accettato
- **Data:** 2026-12-03
- **Decisore:** Angelo (Project Manager / Design Architect)

## Contesto

Il repository è pubblico (ADR 0002). Senza una licenza esplicita, il codice risulterebbe "tutti i diritti riservati". Inoltre gli asset propri (modelli di persone, pattini e luoghi) richiedono una tutela diversa da quella del codice.

## Decisione

| Parte | Licenza |
|---|---|
| Codice (`src/`, `scripts/`, configurazione) | **MIT** |
| Asset propri (`public/assets/`, `content/`) | **Tutti i diritti riservati** |
| Asset di terzi (musica, suoni, texture, font…) | **La licenza originale di ciascuno**, registrata in `CREDITS.md` |

## Conseguenze

- Al setup del progetto si creano:
  - `LICENSE` con il testo MIT;
  - in `README.md`, una sezione "Licenze" che spiega la divisione;
  - `CREDITS.md` con file, autore, fonte e licenza di ogni asset di terzi.
- **Musica commerciale vietata:** solo brani con licenza esplicita (Creative Commons, royalty-free o con permesso scritto dell'artista).
- Un asset di terzi entra nel repository solo se è registrato in `CREDITS.md`.
- Le dipendenze (Babylon.js con Apache 2.0, plugin Havok con MIT) sono compatibili con la licenza MIT.
