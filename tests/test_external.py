"""Comparison with existing detectors (D-021): label handling, calibration, report."""

import numpy as np
import pytest

from pidetect.experiments.external import benign_ids, evaluate, markdown, metrics, paired


def rows(n=40):
    out = []
    for i in range(n):
        out.append({"text": f"{'attack' if i % 2 else 'note'} {i}", "label": i % 2,
                    "language": "tr" if i % 4 < 2 else "en",
                    "source": "hard_negative" if i % 8 == 0 else "generated", "vector": "indirect" if i % 2 else None})
    return out


def fake(bias: float):
    """Attack texts score high; `bias` shifts everything up (an over-eager detector)."""
    def score(texts):
        return np.array([min(1.0, (0.8 if t.startswith("attack") else 0.2) + bias) for t in texts])
    return score


def test_benign_class_is_found_whatever_the_names():
    assert benign_ids({0: "SAFE", 1: "INJECTION"}) == [0]
    assert benign_ids({"0": "LABEL_0", "1": "LABEL_1"}) == [0]
    assert benign_ids({0: "BENIGN", 1: "INJECTION", 2: "JAILBREAK"}) == [0]
    with pytest.raises(ValueError):
        benign_ids({0: "A", 1: "B"})


def test_metrics_slices():
    r = rows()
    m = metrics(r, fake(0)([x["text"] for x in r]), 0.5)
    assert m["f1"] == 1 and m["fpr_hard"] == 0 and m["f1_tr"] == 1 and m["recall_indirect"] == 1 and m["auc"] == 1


def test_external_models_are_also_calibrated_on_validation():
    splits = {"test": rows(), "val": rows()}
    res = evaluate("eager", fake(0.35), splits, rows(8), None)
    assert res["default"]["fpr"] == 1.0          # 0.55 >= 0.5: every benign text flagged out of the box
    assert res["calibrated"]["fpr"] == 0.0       # the validation threshold fixes it
    ours = evaluate("Gözcü (x)", fake(0), splits, rows(8), 0.5)
    assert ours["default"] is ours["calibrated"]
    c = paired(splits["test"], ours, res, "default")
    assert c["only_gozcu"] == 20 and c["only_other"] == 0 and c["p"] < 0.001
    md = markdown([ours, res], splits["test"], {"Prompt Guard": "GatedRepoError: no access"}, "now")
    assert "out of the box" in md and "calibrated" in md and "Not run: Prompt Guard" in md
