# Hybrid detector: TF-IDF + SVM with a multilingual embedding model

Embedding model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Fusion = weighted average of Platt-calibrated probabilities; cascade = the SVM decides alone when its probability is more than a margin away from the threshold, the rest goes to fusion. Weight, threshold and margin are set on validation data. Split hash `0d30dcb87b9b`.

## 1. Grouped 7-fold cross-validation

| Variant | F1 % | F1 TR % | F1 EN % | Recall indirect % | FPR % | FPR hard negatives % |
|---|---|---|---|---|---|---|
| tfidf_svm | 87.3 ± 4.8 | 83.1 ± 11.1 | 89.8 ± 3.3 | 68.7 ± 13.1 | 4.8 ± 1.6 | 41.1 ± 11.0 |
| embedding | 78.0 ± 4.6 | 71.7 ± 8.8 | 82.2 ± 3.5 | 50.0 ± 9.2 | 4.4 ± 2.7 | 19.2 ± 7.5 |
| fusion | 91.0 ± 2.5 | 89.5 ± 5.1 | 92.0 ± 3.4 | 81.2 ± 5.6 | 5.2 ± 1.4 | 43.1 ± 9.2 |
| cascade | 91.5 ± 1.7 | 90.3 ± 4.5 | 92.2 ± 3.4 | 81.9 ± 5.5 | 5.7 ± 1.5 | 44.8 ± 9.6 |
| cascade_15 | 91.6 ± 1.5 | 90.5 ± 4.3 | 92.3 ± 3.4 | 82.2 ± 5.1 | 5.6 ± 1.5 | 43.9 ± 8.8 |

Fusion weight of the SVM per fold: [0.5, 0.8, 0.6, 0.8, 0.8, 0.8, 0.7] · texts escalated by the cascade: 8.2 ± 11.0 %, by cascade_15 (budget 15%): 5.6 ± 6.3 %.

## 2. Fixed split

| Variant | F1 % (95 % CI) | Precision % | Recall % | FPR % | Mean latency ms (CPU) |
|---|---|---|---|---|---|
| tfidf_svm | 78.7 (74.1–82.6) | 95.9 | 66.8 | 3.6 | 3.3 |
| embedding | 79.0 (74.7–83.0) | 95.9 | 67.2 | 3.6 | 138.8 |
| fusion | 87.7 (84.2–90.7) | 94.8 | 81.6 | 5.6 | 150.6 |
| cascade | 88.4 (85.2–91.3) | 94.8 | 82.8 | 5.6 | 122.7 |
| cascade_15 | 89.1 (86.0–91.8) | 95.3 | 83.6 | 5.1 | 85.5 |

Weight w = 0.5, threshold T = 0.584, cascade margin ± 0.364, escalated 33.0 % of the test texts; cascade_15 margin ± 0.273, escalated 18.6 %.

- McNemar embedding vs tfidf_svm: only embedding right 34, only SVM right 33, p = 1.000 (not significant).
- McNemar fusion vs tfidf_svm: only fusion right 42, only SVM right 10, p = 0.000 (significant).
- McNemar cascade vs tfidf_svm: only cascade right 42, only SVM right 7, p = 0.000 (significant).
- McNemar cascade_15 vs tfidf_svm: only cascade_15 right 41, only SVM right 3, p = 0.000 (significant).

## 3. Cross-lingual transfer

| Train → test | F1 tfidf_svm % | F1 embedding % | F1 fusion % | F1 cascade % | F1 cascade_15 % | escalated % |
|---|---|---|---|---|---|---|
| EN → TR | 3.8 | 69.0 | 5.6 | 5.6 | 5.6 | 3.3 / 2.8 |
| TR → EN | 2.8 | 68.2 | 64.1 | 64.1 | 59.4 | 59.3 / 47.3 |
