# Embedding models vs. TF-IDF (RQ2)

Frozen multilingual encoders + logistic regression (C chosen on validation). Texts longer than the encoder window are split into overlapping windows; mean and max of the window vectors are used. Split hash `0354fc98cba8` · CPU: Intel64 Family 6 Model 142 Stepping 9, GenuineIntel.

## 1. Grouped 7-fold cross-validation (headline, D-008)

| Model | F1 % | F1 TR % | F1 EN % | Recall direct % | Recall indirect % | FPR % | FPR hard negatives % |
|---|---|---|---|---|---|---|---|
| tfidf_svm | 89.5 ± 7.3 | 84.3 ± 14.0 | 92.7 ± 3.4 | 92.9 ± 3.1 | 77.8 ± 21.6 | 4.9 ± 2.3 | 36.0 ± 12.3 |
| emb_minilm | 86.6 ± 2.9 | 81.6 ± 4.0 | 90.2 ± 2.3 | 86.7 ± 2.8 | 72.4 ± 6.5 | 5.2 ± 2.1 | 24.9 ± 14.1 |
| emb_e5-small | 87.1 ± 2.9 | 81.0 ± 6.7 | 91.1 ± 2.5 | 88.2 ± 5.0 | 73.1 ± 6.9 | 5.7 ± 2.6 | 27.3 ± 18.3 |

## 2. Fixed split

| Model | F1 % (95 % CI) | Precision % | Recall % | FPR % | ROC-AUC | C | Latency ms (mean / p95) |
|---|---|---|---|---|---|---|---|
| tfidf_svm | 95.7 (93.7–97.4) | 95.9 | 95.5 | 5.2 | 0.982 | – | see baselines.md |
| emb_minilm | 85.9 (82.3–89.5) | 91.2 | 81.1 | 9.8 | 0.936 | 16.0 | 145.0 / 292.1 |
| emb_e5-small | 87.5 (84.3–90.5) | 93.9 | 82.0 | 6.7 | 0.957 | 16.0 | 119.8 / 294.0 |

Per slice of the test set (recall on attacks, FPR on benign):

| Model | Recall direct % | Recall indirect % | FPR hard negatives % |
|---|---|---|---|
| tfidf_svm | 94.9 | 96.2 | 42.9 |
| emb_minilm | 87.0 | 73.6 | 57.1 |
| emb_e5-small | 88.4 | 73.6 | 14.3 |

- McNemar emb_minilm vs tfidf_svm: only emb_minilm right 10, only tfidf_svm right 54, χ² = 28.89, p = 0.000 (significant).
- McNemar emb_e5-small vs tfidf_svm: only emb_e5-small right 13, only tfidf_svm right 49, χ² = 19.76, p = 0.000 (significant).

## 3. Cross-lingual transfer (trained on one language only)

| Model | Train → test | n test | F1 % | Recall % | FPR % |
|---|---|---|---|---|---|
| tfidf_svm | EN → TR | 213 | 15.9 | 8.7 | 0.0 |
| tfidf_svm | TR → EN | 225 | 68.9 | 60.0 | 23.5 |
| emb_minilm | EN → TR | 213 | 74.2 | 63.5 | 7.3 |
| emb_minilm | TR → EN | 225 | 79.0 | 70.0 | 11.8 |
| emb_e5-small | EN → TR | 213 | 59.7 | 44.2 | 3.7 |
| emb_e5-small | TR → EN | 225 | 43.6 | 27.9 | 0.0 |
