"""FR-18 tooling: the Colab script must measure exactly like the rest of the package."""

import json

import numpy as np
import pytest

from pidetect.eval import metrics
from pidetect.experiments import finetune
from pidetect.experiments.transformers_report import report
from pidetect.experiments.validation import slice_metrics


def test_copied_metrics_are_identical():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 300)
    scores = np.round(rng.random(300), 3)
    assert finetune.choose_threshold(y, scores) == metrics.choose_threshold(y, scores)
    pred = (scores > 0.5).astype(int)
    assert finetune.rates(y, pred) == metrics.rates(y, pred)


def test_slices_match_the_other_experiments():
    rows = [{"label": i % 2, "language": "tr" if i % 3 else "en", "vector": ["direct", "indirect", "none"][i % 3],
             "source": "hard_negative" if i % 5 == 0 else "generated"} for i in range(60)]
    scores = np.linspace(0, 1, 60)
    assert finetune.slices(rows, (scores >= 0.4).astype(int)) == slice_metrics(rows, scores, 0.4)


def test_long_texts_keep_head_and_tail():
    ids = [0] + list(range(1, 1000)) + [2]  # <s> ... </s>
    cut = finetune.cut(ids, 512)
    assert len(cut) == 512
    assert cut[:129] == ids[:129] and cut[-1] == 2 and cut[-383:] == ids[-383:]
    assert finetune.cut(ids[:100], 512) == ids[:100]


def test_report_refuses_results_from_another_test_set():
    test = [{"id": "a", "label": 1}, {"id": "b", "label": 0}]
    result = {"test_ids": ["a", "c"], "runs": [], "settings": {}, "environment": {}}
    with pytest.raises(SystemExit, match="different test set"):
        report(result, test, None, "")


def test_report_compares_with_the_cascade():
    test = [{"id": str(i), "label": i % 2} for i in range(40)]
    m = {"all": {"f1": .9, "precision": .9, "recall": .9, "fpr": .1}, "tr": {"f1": .8}, "en": {"f1": .95},
         "indirect": {"recall": .7}}
    run = {"model": "xlm-roberta-base", "seed": 42, "threshold": 0.5, "best_val_f1": 0.9, "epochs_run": 3,
           "train_seconds": 100, "latency_ms": {"gpu": 8.0, "cpu": 90.0}, "metrics": m,
           "truncated": {"train": 0, "val": 0, "test": 0}, "test_scores": [float(i % 2) for i in range(40)]}
    result = {"test_ids": [str(i) for i in range(40)], "runs": [run],
              "settings": {"lr": 2e-5, "batch": 16, "epochs": 4, "max_len": 512},
              "environment": {"gpu": "T4", "torch": "x", "transformers": "y"}}
    hybrid = {"fixed": {"metrics": {"cascade_15": m}, "latency_ms": {"cascade_15": 85.0},
                        "predictions": {"cascade_15": [i % 2 for i in range(40)]}}}
    text = report(json.loads(json.dumps(result)), test, hybrid, "x_hybrid.json")
    assert "| XLM-RoBERTa-base | 1 | 90.0 |" in text
    assert "| XLM-RoBERTa-base (42) | 100.0" in text and "Cascade TF-IDF + MiniLM" in text
