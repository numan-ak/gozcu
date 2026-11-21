"""Hybrid detector: a fast TF-IDF model and a multilingual embedding model together (D-009).

The two families fail differently: TF-IDF + SVM is strong on attack wording it has seen and
needs ~3 ms; the embedding model is steadier across templates and languages but needs
100–150 ms on a laptop CPU. Two ways to combine them are measured:

**Fusion.** Each model's score is turned into a probability (Platt scaling: a one-feature logistic
regression fitted on the validation data), then ``p = w · p_fast + (1 − w) · p_slow``. The weight
``w`` is chosen on validation (average precision, ties go to the fast model), and so is the
decision threshold (best F1 with FPR ≤ 5 %, as for every model).

**Cascade.** The fast model decides alone when it is clearly sure; only texts in its uncertain
band are sent to the embedding model and decided by the fused score. The band is set on
validation so that outside it the fast model agrees with the fused decision on at least
``agreement`` (99 %) of the texts. The share of escalated texts gives the expected latency:
``t_fast + share · t_slow``.
"""

from __future__ import annotations

import inspect

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

from pidetect.eval.metrics import choose_threshold

from .base import Detector

WEIGHTS = tuple(np.round(np.linspace(0, 1, 11), 1))


class _Platt:
    """Maps a raw score (an SVM margin, a probability) to a calibrated probability."""

    def fit(self, scores: np.ndarray, y: np.ndarray) -> "_Platt":
        self.lr = LogisticRegression(C=1e4, max_iter=1000).fit(scores.reshape(-1, 1), y)
        return self

    def __call__(self, scores: np.ndarray) -> np.ndarray:
        return self.lr.predict_proba(np.asarray(scores, dtype=float).reshape(-1, 1))[:, 1]


class HybridDetector(Detector):
    def __init__(self, fast: Detector, slow: Detector, agreement: float = 0.99):
        self.fast, self.slow = fast, slow
        self.agreement = agreement
        self.name = f"hybrid_{fast.name}+{slow.name}"
        self.w: float | None = None
        self.threshold: float | None = None
        self.band: tuple[float, float] = (0.0, 1.0)

    # ------------------------------------------------------------------ training
    def fit(self, texts, labels, val_texts=None, val_labels=None):
        if val_texts is None:
            raise ValueError("the hybrid detector needs validation data for calibration")
        texts, val_texts = list(texts), list(val_texts)
        yv = np.asarray(val_labels)
        self.fast.fit(texts, labels)
        if "val_texts" in inspect.signature(self.slow.fit).parameters:
            self.slow.fit(texts, labels, val_texts=val_texts, val_labels=val_labels)
        else:
            self.slow.fit(texts, labels)

        sf, ss = self.fast.score(val_texts), self.slow.score(val_texts)
        self.cal_fast, self.cal_slow = _Platt().fit(sf, yv), _Platt().fit(ss, yv)
        pf, ps = self.cal_fast(sf), self.cal_slow(ss)
        ap = {w: average_precision_score(yv, w * pf + (1 - w) * ps) for w in WEIGHTS}
        best = max(ap.values())
        self.w = float(max(w for w, v in ap.items() if v >= best - 1e-9))  # ties: prefer the fast model
        fused = self.w * pf + (1 - self.w) * ps
        self.threshold = choose_threshold(yv, fused)
        self.band = self._band(pf, fused >= self.threshold)
        return self

    def _band(self, pf: np.ndarray, decision: np.ndarray) -> tuple[float, float]:
        """[lo, hi] of fast-model probabilities where the fast model alone is not trusted."""
        tail = 1.0 - self.agreement
        pos, neg = pf[decision], pf[~decision]
        lo = float(np.quantile(pos, tail)) if len(pos) else 1.0
        hi = float(np.quantile(neg, 1.0 - tail)) if len(neg) else 0.0
        return lo, hi

    # ------------------------------------------------------------------ scoring
    def score(self, texts):
        """Fused probability (always runs both models)."""
        texts = list(texts)
        pf = self.cal_fast(self.fast.score(texts))
        ps = self.cal_slow(self.slow.score(texts))
        return self.w * pf + (1 - self.w) * ps

    def cascade(self, texts) -> tuple[np.ndarray, np.ndarray]:
        """Decisions and which texts were escalated to the slow model."""
        texts = list(texts)
        pf = self.cal_fast(self.fast.score(texts))
        lo, hi = self.band
        if lo > hi:  # no uncertain band: the fast model alone, cut halfway between the two
            return (pf >= (lo + hi) / 2).astype(int), np.zeros(len(texts), dtype=bool)
        pred = (pf > hi).astype(int)
        escalate = (pf >= lo) & (pf <= hi)
        if escalate.any():
            idx = np.flatnonzero(escalate)
            ps = self.cal_slow(self.slow.score([texts[i] for i in idx]))
            fused = self.w * pf[idx] + (1 - self.w) * ps
            pred[idx] = (fused >= self.threshold).astype(int)
        return pred, escalate
