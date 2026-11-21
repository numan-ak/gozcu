# Validation of the baseline results

## 1. Grouped 7-fold cross-validation

Template-grouped folds; each fold is test once, the next fold is validation. Mean ± standard deviation over 7 runs (seed 42).

| Model | F1 % | F1 TR % | F1 EN % | Recall direct % | Recall indirect % | FPR % | FPR hard negatives % | Fixed-split F1 % |
|---|---|---|---|---|---|---|---|---|
| tfidf_lr | 87.0 ± 7.4 | 81.2 ± 12.6 | 90.7 ± 4.3 | 91.6 ± 3.6 | 69.6 ± 19.5 | 4.2 ± 1.6 | 36.0 ± 10.3 | 92.7 |
| tfidf_svm | 89.5 ± 7.3 | 84.3 ± 14.0 | 92.7 ± 3.4 | 92.9 ± 3.1 | 77.8 ± 21.6 | 4.9 ± 2.3 | 36.0 ± 12.3 | 95.7 |

## 2. Cross-source generalisation (TF-IDF + SVM, fixed split)

| Trained on | Tested on | n test | F1 % | Recall % | FPR % |
|---|---|---|---|---|---|
| all sources | full test set | 438 | 95.7 | 95.5 | 5.2 |
| without HackAPrompt | HackAPrompt attacks (unseen source) | 50 | – | 64.0 | – |
| without HackAPrompt | test without HackAPrompt | 388 | 94.5 | 93.8 | 4.6 |
| public data only | indirect attacks + hard negatives | 120 | 94.2 | 100.0 | 92.9 |
| generated data only | public direct attacks + benign prompts | 201 | 74.1 | 68.8 | 27.6 |
