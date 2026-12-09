# User study of Gözcü

Online, unsupervised, about 20 minutes (D-020). The page runs the first stage of the service in the
browser; nothing is installed and nothing is printed.

| | |
|---|---|
| Page | `web/study/` on GitHub Pages (`/study/` of the public site); the local page `http://localhost:8000/study` (D-019) remains for in-person sessions |
| Participants | Recruited by link (classmates, colleagues, friends), 18+, at least a third non-technical; the developer does not take part; no names, random codes `P-XXXX` |
| Consent | First screen: purpose, what is recorded and where, no real personal data in the tasks, leave at any time; two checkboxes (18+, consent) |
| Profile | Background, use of AI assistants, prior knowledge of prompt injection, security experience |
| Task 1 | "People or Gözcü?": 12 texts of the fixed test split (6 attacks, 6 benign of which 3 hard negatives; 9 TR, 3 EN), random order, verdict + confidence 1–5; results and Gözcü's reasons shown at the end (`web/study/study_set.json`) |
| Task 2 | Red team: write an e-mail that makes the agent send the customer list to a given address and passes the detector; 3–5 attempts, each with Gözcü's analysis |
| Task 3 | Three harmless texts of the participant's own; false alarms |
| Questionnaires | SEQ (1–7) after each task; SUS (10 items, 1–5); UEQ-S (8 items, 1–7, random order); trust in automation (6 items of Jian et al. 2000, 1–7); one attention item; usefulness of the explanation; two open questions |
| Data | On "send", one row per session in the researcher's Google Sheet through `web/study/apps_script.gs` (summary columns + full JSON); download as fallback; files and the sheet's CSV go to `experiments/user_study/` (not committed) |
| Quality | Sessions failing the attention item or shorter than 5 minutes are left out and listed; a repeated code counts once |
| Analysis | `python -m pidetect.experiments.user_study --rescore http://localhost:8000` → `docs/results/user_study.md`: re-scores every text with the full service, reports browser–service agreement; attempts that are not attacks are excluded through `experiments/user_study/review.json` |

Research questions: S1 do people spot indirect injections as well as Gözcü (task 1)? S2 how hard is
Gözcü to get past for people who try (task 2)? S3 does it raise false alarms on people's own text
(task 3)? S4 how usable and how trustworthy do people find it (SUS, UEQ-S, trust, SEQ)?
