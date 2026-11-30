# Validation of the baseline results

## 1. Grouped 7-fold cross-validation

Template-grouped folds; each fold is test once, the next fold is validation. Mean ± standard deviation over 7 runs (seed 42).

| Model | F1 % | F1 TR % | F1 EN % | Recall direct % | Recall indirect % | FPR % | FPR hard negatives % | Fixed-split F1 % |
|---|---|---|---|---|---|---|---|---|
| tfidf_lr | 86.7 ± 4.9 | 82.4 ± 10.4 | 89.2 ± 4.4 | 90.9 ± 5.5 | 68.1 ± 12.6 | 4.8 ± 1.3 | 43.1 ± 9.0 | 75.7 |
| tfidf_svm | 87.3 ± 4.8 | 83.1 ± 11.1 | 89.8 ± 3.3 | 92.3 ± 4.7 | 68.7 ± 13.1 | 4.8 ± 1.6 | 41.1 ± 11.0 | 78.7 |

## 2. Cross-source generalisation (TF-IDF + SVM, fixed split)

| Trained on | Tested on | n test | F1 % | Recall % | FPR % |
|---|---|---|---|---|---|
| all sources | full test set | 440 | 78.7 | 66.8 | 3.6 |
| without HackAPrompt | HackAPrompt attacks (unseen source) | 62 | – | 62.9 | – |
| without HackAPrompt | test without HackAPrompt | 378 | 76.2 | 64.3 | 4.1 |
| public data only | indirect attacks + hard negatives | 136 | 94.1 | 100.0 | 93.8 |
| generated data only | public direct attacks + benign prompts | 187 | 60.2 | 47.7 | 15.8 |
