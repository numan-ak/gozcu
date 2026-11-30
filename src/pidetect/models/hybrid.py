"""Hybrid detector: a fast TF-IDF model and a multilingual embedding model together (D-009).

The two families fail differently: TF-IDF + SVM is strong on attack wording it has seen and
needs ~3 ms; the embedding model is steadier across templates and languages but needs
100–150 ms on a laptop CPU. Two ways to combine them are measured:

**Fusion.** Each model's score is turned into a probability (Platt scaling: a one-feature logistic
regression fitted on the validation data), then ``p = w · p_fast + (1 − w) · p_slow``. The weight
``w`` is chosen on validation (average precision, ties go to the fast model), and so is the
decision threshold (best F1 with FPR ≤ 5 %, as for every model).

**Cascade.** Both models are calibrated to probabilities, so one threshold ``T`` serves both.
The fast model decides alone when its probability is clearly away from ``T``; texts within
``± margin`` of it are also scored by the embedding model and decided by the fused score. The
margin is the smallest one for which, outside it, the fast model agrees with the fused decision on
at least ``agreement`` (99 %) of the validation texts. Because the margin is defined around ``T``,
the threshold can be changed later (stricter or looser, FR-26) without recomputing anything. The
share of escalated texts gives the expected latency: ``t_fast + share · t_slow``.

**Latency budget.** The agreement rule alone can make the margin wide when the fast model is
often unsure (D-012: 33 % escalated on the fixed split). ``margin_for(max_escalation)`` returns
the margin that sends at most that share of the validation texts to the slow model (D-013); the
narrower of the two margins wins.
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
        self.margin: float = 1.0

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
        self.margin = self._margin(pf, fused >= self.threshold)
        self._val_distance = np.sort(np.abs(pf - self.threshold))
        return self

    def margin_for(self, max_escalation: float) -> float:
        """Margin that escalates at most `max_escalation` of the validation texts (never wider
        than the agreement margin)."""
        if not 0.0 <= max_escalation <= 1.0:
            raise ValueError("max_escalation must be between 0 and 1")
        k = int(np.floor(max_escalation * len(self._val_distance)))
        if k == 0:
            return 0.0 if self.margin > 0 else self.margin
        budget = float(self._val_distance[k - 1])  # the k closest texts are escalated
        return min(self.margin, budget)

    def _margin(self, pf: np.ndarray, decision: np.ndarray) -> float:
        """Smallest distance from T outside which the fast model alone matches fusion."""
        distance = np.abs(pf - self.threshold)
        agrees = (pf >= self.threshold) == decision
        for m in np.r_[0.0, np.unique(distance)]:
            outside = distance > m
            if not outside.any() or agrees[outside].mean() >= self.agreement:
                return float(m)
        return float(distance.max())  # pragma: no cover - the loop always returns

    # ------------------------------------------------------------------ scoring
    def score(self, texts):
        """Fused probability (always runs both models)."""
        texts = list(texts)
        pf = self.cal_fast(self.fast.score(texts))
        ps = self.cal_slow(self.slow.score(texts))
        return self.w * pf + (1 - self.w) * ps

    def cascade_scores(self, texts, margin: float | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Attack probability per text and which texts went to the slow model.

        Clear-cut texts keep the fast model's probability; escalated ones get the fused one.
        """
        texts = list(texts)
        pf = self.cal_fast(self.fast.score(texts))
        escalate = np.abs(pf - self.threshold) <= (self.margin if margin is None else margin)
        scores = pf.copy()
        if escalate.any():
            idx = np.flatnonzero(escalate)
            ps = self.cal_slow(self.slow.score([texts[i] for i in idx]))
            scores[idx] = self.w * pf[idx] + (1 - self.w) * ps
        return scores, escalate

    def cascade(self, texts, threshold: float | None = None,
                margin: float | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Decisions (1 = attack) and which texts were escalated."""
        scores, escalate = self.cascade_scores(texts, margin)
        t = self.threshold if threshold is None else threshold
        return (scores >= t).astype(int), escalate
