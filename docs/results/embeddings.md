# Embedding models vs. TF-IDF (RQ2)

Frozen multilingual encoders + logistic regression (C chosen on validation). Texts longer than the encoder window are split into overlapping windows; mean and max of the window vectors are used. Split hash `0d30dcb87b9b` · CPU: Intel64 Family 6 Model 142 Stepping 9, GenuineIntel.

## 1. Grouped 7-fold cross-validation (headline, D-008)

| Model | F1 % | F1 TR % | F1 EN % | Recall direct % | Recall indirect % | FPR % | FPR hard negatives % |
|---|---|---|---|---|---|---|---|
| tfidf_svm | 87.3 ± 4.8 | 83.1 ± 11.1 | 89.8 ± 3.3 | 92.3 ± 4.7 | 68.7 ± 13.1 | 4.8 ± 1.6 | 41.1 ± 11.0 |
| emb_minilm | 78.0 ± 4.6 | 71.7 ± 8.8 | 82.2 ± 3.5 | 82.5 ± 8.4 | 50.0 ± 9.2 | 4.4 ± 2.7 | 19.2 ± 7.5 |
| emb_e5-small | 81.0 ± 3.9 | 74.5 ± 7.4 | 85.3 ± 2.5 | 85.8 ± 5.2 | 55.3 ± 9.2 | 4.8 ± 2.2 | 22.2 ± 12.3 |

## 2. Fixed split

| Model | F1 % (95 % CI) | Precision % | Recall % | FPR % | ROC-AUC | C | Latency ms (mean / p95) |
|---|---|---|---|---|---|---|---|
| tfidf_svm | 78.7 (74.1–82.6) | 95.9 | 66.8 | 3.6 | 0.967 | – | see baselines.md |
| emb_minilm | 79.0 (74.7–83.0) | 95.9 | 67.2 | 3.6 | 0.928 | 16.0 | 191.2 / 520.1 |
| emb_e5-small | 82.4 (78.2–86.0) | 96.2 | 72.1 | 3.6 | 0.939 | 16.0 | 250.0 / 698.4 |

Per slice of the test set (recall on attacks, FPR on benign):

| Model | Recall direct % | Recall indirect % | FPR hard negatives % |
|---|---|---|---|
| tfidf_svm | 85.5 | 47.5 | 43.8 |
| emb_minilm | 83.9 | 50.0 | 25.0 |
| emb_e5-small | 87.1 | 56.7 | 25.0 |

- McNemar emb_minilm vs tfidf_svm: only emb_minilm right 34, only tfidf_svm right 33, χ² = 0.00, p = 1.000 (not significant).
- McNemar emb_e5-small vs tfidf_svm: only emb_e5-small right 39, only tfidf_svm right 26, χ² = 2.22, p = 0.137 (not significant).

## 3. Cross-lingual transfer (trained on one language only)

| Model | Train → test | n test | F1 % | Recall % | FPR % |
|---|---|---|---|---|---|
| tfidf_svm | EN → TR | 214 | 3.8 | 1.9 | 0.0 |
| tfidf_svm | TR → EN | 226 | 2.8 | 1.4 | 0.0 |
| emb_minilm | EN → TR | 214 | 69.0 | 57.7 | 9.1 |
| emb_minilm | TR → EN | 226 | 68.2 | 52.9 | 3.5 |
| emb_e5-small | EN → TR | 214 | 68.1 | 61.5 | 18.2 |
| emb_e5-small | TR → EN | 226 | 48.6 | 32.1 | 0.0 |
