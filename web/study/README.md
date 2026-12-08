# Online user study (D-020)

A static page: Gözcü's first stage runs in the browser, finished sessions go to a Google Sheet.

| File | What it is |
|---|---|
| `index.html` | the study: consent, profile, three tasks, SUS, UEQ-S, trust, send |
| `gozcu.js` | JavaScript port of the service's first stage (normaliser, segments, TF-IDF + SVM, Platt) |
| `model.json` | weights of the service model, `python -m service.export_browser` (re-run after `service.export`) |
| `study_set.json` | the twelve task-1 texts, `python -m pidetect.experiments.user_study --make-set` |
| `config.js` | `endpoint`: URL of the Apps Script web app; empty = download only |
| `apps_script.gs` | receives a session and appends a row to the sheet; setup steps at the top |

Local check: `python -m http.server -d web/study 8080`, then open `http://localhost:8080`.
`tests/test_browser_model.py` checks the port against Python (needs Node.js).

After the study: download the sheet as CSV into `experiments/user_study/` (not committed) and run
`python -m pidetect.experiments.user_study --rescore http://localhost:8000` with the service up.
