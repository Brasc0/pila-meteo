# Sci: meteo, impianti e valanghe

Pagine con meteo, impianti e valanghe per alcuni comprensori (Pila, Cervinia, San Domenico, Alagna, Bormio), aggiornate in automatico da GitHub Actions senza IA.

- Pila resta alla radice del sito (link storico), gli altri comprensori sono in `cervinia/`, `san-domenico/`, `alagna/`, `bormio/`. La home con tutti i comprensori è in `home/`. `pila/` rimanda alla radice.
- `impianti.json`: configurazione dei comprensori (coordinate e quota per le previsioni, pagina Skilife, zone valanghe, link).
- `aggiorna.py`: scarica i dati e scrive `data.json` di ogni comprensorio più `home/impianti.json`. Solo libreria standard di Python.
- `genera_pagine.py`: crea le `index.html` dei comprensori da `modello.html`. Va lanciato a mano solo quando cambiano il modello o la configurazione.
- `app.js`: script comune delle pagine dei comprensori. `home/app.js`: script della home.
- `.github/workflows/aggiorna.yml`: esegue `aggiorna.py` alle 0:13, 6:20, 8:37, 9:17, 11:43, 14:13, 17:20 e 20:13 ora italiana (orari UTC nel file; in estate slittano di un'ora). Si può avviare anche a mano da Actions, "Run workflow".

Se una fonte non risponde la pagina mostra il dato precedente e lo segnala. Se tutte le fonti di tutti i comprensori falliscono il run risulta fallito e GitHub manda un'email.

Fonti: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0; scelta automatica, ECMWF IFS, MeteoSwiss ICON-CH2), [MET Norway](https://api.met.no/) (CC BY 4.0), bollettino del Centro Funzionale della Regione Valle d'Aosta, bollettini valanghe AINEVA (via avalanche.report), Skilife.
