"""Hybrid detector: calibration, weight choice, cascade margin (D-010)."""

import numpy as np
import pytest

from pidetect.models.base import Detector
from pidetect.models.hybrid import HybridDetector


class Lookup(Detector):
    """Scores from a fixed table; records which texts it was asked about."""

    def __init__(self, name, table):
        self.name, self.table, self.asked = name, table, []

    def fit(self, texts, labels):
        return self

    def score(self, texts):
        self.asked += list(texts)
        return np.array([self.table[t] for t in texts], dtype=float)


def make(fast_scores, slow_scores):
    texts = [f"t{i}" for i in range(len(fast_scores))]
    fast = Lookup("fast", dict(zip(texts, fast_scores, strict=True)))
    slow = Lookup("slow", dict(zip(texts, slow_scores, strict=True)))
    return texts, fast, slow


Y = np.array([1] * 20 + [0] * 20)


def test_weight_goes_to_the_informative_model():
    rng = np.random.default_rng(0)
    y = np.array([1] * 200 + [0] * 200)
    good = np.r_[rng.normal(1, 0.8, 200), rng.normal(-1, 0.8, 200)]  # useful, not perfect
    noise = rng.normal(0, 1, 400)
    texts, fast, slow = make(noise, good)
    assert HybridDetector(fast, slow).fit(texts, y, val_texts=texts, val_labels=y).w <= 0.2
    texts, fast, slow = make(good, noise)
    assert HybridDetector(fast, slow).fit(texts, y, val_texts=texts, val_labels=y).w >= 0.8


def test_tie_prefers_the_fast_model():
    s = np.r_[np.linspace(1, 2, 20), np.linspace(-2, -1, 20)]
    texts, fast, slow = make(s, s)
    assert HybridDetector(fast, slow).fit(texts, Y, val_texts=texts, val_labels=Y).w == 1.0


def test_cascade_escalates_only_texts_near_the_threshold():
    rng = np.random.default_rng(1)
    # the fast model is sure about most texts, unsure (scores near 0) about eight of them
    fast_s = np.r_[rng.normal(3, 0.2, 16), rng.normal(0, 0.1, 4), rng.normal(-3, 0.2, 16),
                   rng.normal(0, 0.1, 4)]
    slow_s = np.r_[rng.normal(2, 0.2, 20), rng.normal(-2, 0.2, 20)]
    texts, fast, slow = make(fast_s, slow_s)
    h = HybridDetector(fast, slow, agreement=1.0).fit(texts, Y, val_texts=texts, val_labels=Y)
    slow.asked.clear()
    pred, escalated = h.cascade(texts)
    assert 0 < escalated.sum() < len(texts)
    assert set(slow.asked) == {t for t, e in zip(texts, escalated, strict=True) if e}
    fused = (h.score(texts) >= h.threshold).astype(int)
    assert (pred == fused).mean() >= 0.95  # the cascade reproduces fusion
    assert (pred == Y).all()


def test_needs_validation_data():
    texts, fast, slow = make([0.0, 1.0], [0.0, 1.0])
    with pytest.raises(ValueError):
        HybridDetector(fast, slow).fit(texts, [0, 1])


def test_name():
    _, fast, slow = make([0.0], [0.0])
    assert HybridDetector(fast, slow).name == "hybrid_fast+slow"


def test_threshold_can_change_without_refitting():
    rng = np.random.default_rng(2)
    fast_s = np.r_[rng.normal(1, 1, 20), rng.normal(-1, 1, 20)]
    slow_s = np.r_[rng.normal(1, 1, 20), rng.normal(-1, 1, 20)]
    texts, fast, slow = make(fast_s, slow_s)
    h = HybridDetector(fast, slow).fit(texts, Y, val_texts=texts, val_labels=Y)
    strict, _ = h.cascade(texts, threshold=0.99)
    loose, _ = h.cascade(texts, threshold=0.01)
    default, _ = h.cascade(texts)
    assert strict.sum() <= default.sum() <= loose.sum()
    scores, escalated = h.cascade_scores(texts)
    assert ((scores >= 0) & (scores <= 1)).all()
    assert (np.abs(h.cal_fast(fast.score(texts)) - h.threshold)[escalated] <= h.margin + 1e-12).all()


def test_latency_budget_caps_the_escalated_share():
    rng = np.random.default_rng(3)
    y = np.array([1] * 100 + [0] * 100)
    fast_s = np.r_[rng.normal(0.4, 1, 100), rng.normal(-0.4, 1, 100)]  # a weak, often unsure model
    slow_s = np.r_[rng.normal(2, 0.5, 100), rng.normal(-2, 0.5, 100)]
    texts, fast, slow = make(fast_s, slow_s)
    h = HybridDetector(fast, slow).fit(texts, y, val_texts=texts, val_labels=y)
    _, wide = h.cascade(texts)
    m = h.margin_for(0.15)
    _, narrow = h.cascade(texts, margin=m)
    assert m <= h.margin and narrow.mean() <= 0.15 + 1e-9 <= wide.mean()
    assert h.margin_for(1.0) == h.margin  # never wider than the agreement margin
    assert h.margin_for(0.0) == 0.0
    with pytest.raises(ValueError):
        h.margin_for(1.5)
