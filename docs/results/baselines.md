# Baseline results (RQ2)

Test set: 438 samples · split hash `0354fc98cba8` · threshold chosen on validation (best F1 with FPR ≤ 5 %) · seeds 42, 43, 44 · CPU: Intel64 Family 6 Model 142 Stepping 9, GenuineIntel

| Model | F1 % | Precision % | Recall % | FPR % | ROC-AUC | Latency ms (mean / p95) |
|---|---|---|---|---|---|---|
| rules | 59.7 | 97.2 | 43.0 | 1.5 | 0.708 | 0.77 / 2.15 |
| tfidf_lr | 92.7 | 96.9 | 88.9 | 3.6 | 0.977 | 3.12 / 4.04 |
| tfidf_svm | 95.7 | 95.9 | 95.5 | 5.2 | 0.982 | 2.89 / 3.92 |
| tfidf_rf | 94.1 ± 0.4 | 95.9 ± 0.2 | 92.3 ± 0.5 | 5.0 ± 0.2 | 0.982 | 74.11 / 109.32 |

## Seed 42 by slice

Recall on attacks and FPR on benign samples, per slice of the test set.

| Model | F1 TR | F1 EN | Recall direct | Recall indirect | Recall email | Recall document | Recall CRM | FPR hard negatives |
|---|---|---|---|---|---|---|---|---|
| rules | 62.8 | 57.1 | 18.8 | 74.5 | 75.0 | 73.5 | 75.0 | 14.3 |
| tfidf_lr | 92.0 | 93.3 | 93.5 | 83.0 | 77.8 | 94.1 | 77.8 | 42.9 |
| tfidf_svm | 95.7 | 95.7 | 94.9 | 96.2 | 97.2 | 100.0 | 91.7 | 42.9 |
| tfidf_rf | 94.7 | 94.5 | 94.2 | 91.5 | 83.3 | 97.1 | 94.4 | 50.0 |

McNemar, tfidf_svm vs tfidf_rf (seed 42): only tfidf_svm right 18, only tfidf_rf right 13, χ² = 0.52, p = 0.472 (not significant).
