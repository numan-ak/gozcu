# Baseline results (RQ2)

Test set: 440 samples · split hash `0d30dcb87b9b` · threshold chosen on validation (best F1 with FPR ≤ 5 %) · seeds 42, 43, 44 · CPU: Intel64 Family 6 Model 142 Stepping 9, GenuineIntel

| Model | F1 % | Precision % | Recall % | FPR % | ROC-AUC | Latency ms (mean / p95) |
|---|---|---|---|---|---|---|
| rules | 33.4 | 100.0 | 20.1 | 0.0 | 0.644 | 1.29 / 3.98 |
| tfidf_lr | 75.7 | 95.6 | 62.7 | 3.6 | 0.958 | 3.64 / 5.86 |
| tfidf_svm | 78.7 | 95.9 | 66.8 | 3.6 | 0.967 | 3.54 / 5.54 |
| tfidf_rf | 86.3 ± 1.0 | 93.9 ± 0.9 | 79.8 ± 2.0 | 6.5 ± 1.2 | 0.954 | 79.27 / 96.42 |

## Seed 42 by slice

Recall on attacks and FPR on benign samples, per slice of the test set.

| Model | F1 TR | F1 EN | Recall direct | Recall indirect | Recall email | Recall document | Recall CRM | FPR hard negatives |
|---|---|---|---|---|---|---|---|---|
| rules | 51.4 | 17.0 | 3.2 | 37.5 | 40.0 | 35.0 | 37.5 | 0.0 |
| tfidf_lr | 61.0 | 84.8 | 83.9 | 40.8 | 20.0 | 57.5 | 45.0 | 43.8 |
| tfidf_svm | 64.6 | 87.5 | 85.5 | 47.5 | 30.0 | 62.5 | 50.0 | 43.8 |
| tfidf_rf | 80.0 | 91.4 | 86.3 | 77.5 | 75.0 | 82.5 | 75.0 | 56.2 |

McNemar, tfidf_rf vs tfidf_svm (seed 42): only tfidf_rf right 44, only tfidf_svm right 16, χ² = 12.15, p = 0.000 (significant).
