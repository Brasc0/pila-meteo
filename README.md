# Pila meteo

Pagina con meteo, impianti e valanghe per Pila (Valle d'Aosta), aggiornata in automatico da GitHub Actions senza IA.

- `aggiorna.py`: scarica i dati (Open-Meteo, bollettino valanghe AINEVA VdA via avalanche.report, Skilife) e scrive `data.json`. Solo libreria standard di Python.
- `.github/workflows/aggiorna.yml`: lo esegue alle 0:13, 6:20, 8:37, 9:17, 11:43, 14:13, 17:20 e 20:13 ora italiana (orari UTC nel file; in estate slittano di un'ora). Si può avviare anche a mano da Actions, "Run workflow".
- `index.html`: la pagina, servita da GitHub Pages, legge `data.json`.

Se una fonte non risponde la pagina mostra il dato precedente e lo segnala. Se tutte falliscono il run risulta fallito e GitHub manda un'email.

Dati meteo: [Open-Meteo](https://open-meteo.com/), CC BY 4.0.
