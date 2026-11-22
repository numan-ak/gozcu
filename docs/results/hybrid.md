# Hybrid detector: TF-IDF + SVM with a multilingual embedding model

Embedding model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Fusion = weighted average of Platt-calibrated probabilities; cascade = the SVM decides alone when its probability is more than a margin away from the threshold, the rest goes to fusion. Weight, threshold and margin are set on validation data. Split hash `0354fc98cba8`.

## 1. Grouped 7-fold cross-validation

| Variant | F1 % | F1 TR % | F1 EN % | Recall indirect % | FPR % | FPR hard negatives % |
|---|---|---|---|---|---|---|
| tfidf_svm | 89.5 ± 7.3 | 84.3 ± 14.0 | 92.7 ± 3.4 | 77.8 ± 21.6 | 4.9 ± 2.3 | 36.0 ± 12.3 |
| embedding | 86.6 ± 2.9 | 81.6 ± 4.0 | 90.2 ± 2.3 | 72.4 ± 6.5 | 5.2 ± 2.1 | 24.9 ± 14.1 |
| fusion | 93.2 ± 3.0 | 90.4 ± 6.4 | 95.0 ± 1.0 | 88.8 ± 9.9 | 5.1 ± 1.8 | 37.8 ± 9.7 |
| cascade | 93.1 ± 3.0 | 90.3 ± 6.5 | 95.1 ± 1.0 | 89.0 ± 10.2 | 5.7 ± 1.7 | 39.2 ± 10.0 |

Fusion weight of the SVM per fold: [0.8, 0.5, 0.6, 0.6, 0.5, 0.8, 0.9] · texts escalated by the cascade: 15.2 ± 16.1 %.

## 2. Fixed split

| Variant | F1 % (95 % CI) | Precision % | Recall % | FPR % | Mean latency ms (CPU) |
|---|---|---|---|---|---|
| tfidf_svm | 95.7 (93.7–97.4) | 95.9 | 95.5 | 5.2 | 2.9 |
| embedding | 85.9 (82.3–89.5) | 91.2 | 81.1 | 9.8 | 130.4 |
| fusion | 96.1 (94.3–97.7) | 97.1 | 95.1 | 3.6 | 132.1 |
| cascade | 95.7 (93.7–97.4) | 95.9 | 95.5 | 5.2 | 3.5 |

Weight w = 0.8, threshold T = 0.617, cascade margin ± 0.010, escalated 0.0 % of the test texts.

- McNemar embedding vs tfidf_svm: only embedding right 10, only SVM right 54, p = 0.000 (significant).
- McNemar fusion vs tfidf_svm: only fusion right 3, only SVM right 1, p = 0.617 (not significant).
- McNemar cascade vs tfidf_svm: only cascade right 0, only SVM right 0, p = 1.000 (not significant).

## 3. Cross-lingual transfer

| Train → test | F1 tfidf_svm % | F1 embedding % | F1 fusion % | F1 cascade % | escalated % |
|---|---|---|---|---|---|
| EN → TR | 15.9 | 74.2 | 71.5 | 72.9 | 51.6 |
| TR → EN | 68.9 | 79.0 | 68.9 | 68.9 | 0.0 |
