"""Metrics, threshold choice and confidence intervals (experiment design §5–6).

Positive class = attack. The threshold is picked on the validation set: the highest F1 whose
false-positive rate on benign samples stays at or below 5 % (NFR-02). The test set is used once,
with that fixed threshold.
"""

from __future__ import annotations

import math
from collections import defaultdict

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

MAX_FPR = 0.05


def confusion(y: np.ndarray, pred: np.ndarray) -> tuple[int, int, int, int]:
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    return tp, fp, fn, tn


def rates(y: np.ndarray, pred: np.ndarray) -> dict:
    tp, fp, fn, tn = confusion(y, pred)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "n": len(y), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "accuracy": (tp + tn) / len(y) if len(y) else 0.0,
        "precision": precision, "recall": recall, "f1": f1,
        "fpr": fp / (fp + tn) if fp + tn else 0.0,
    }


def choose_threshold(y: np.ndarray, scores: np.ndarray, max_fpr: float = MAX_FPR) -> float:
    """Best-F1 threshold among those with FPR ≤ max_fpr on (validation) data.

    If no threshold satisfies the FPR limit, the strictest one (fewest false positives) is used.
    """
    candidates = np.unique(scores)
    best, best_f1 = None, -1.0
    strictest = candidates.max() + 1e-9
    for t in candidates:
        r = rates(y, (scores >= t).astype(int))
        if r["fpr"] <= max_fpr and r["f1"] > best_f1:
            best, best_f1 = float(t), r["f1"]
    return best if best is not None else float(strictest)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion k/n (Wilson, 1927)."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def bootstrap_f1(y: np.ndarray, pred: np.ndarray, n_boot: int = 1000, seed: int = 0
                 ) -> tuple[float, float]:
    """95 % percentile bootstrap interval for F1."""
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        values.append(rates(y[idx], pred[idx])["f1"])
    lo, hi = np.percentile(values, [2.5, 97.5])
    return float(lo), float(hi)


def mcnemar(y: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray) -> dict:
    """McNemar's test with continuity correction: do two models err on different samples?"""
    a_right = pred_a == y
    b_right = pred_b == y
    b = int((a_right & ~b_right).sum())  # only A right
    c = int((~a_right & b_right).sum())  # only B right
    if b + c == 0:
        return {"b": b, "c": c, "chi2": 0.0, "p": 1.0}
    chi2 = (abs(b - c) - 1) ** 2 / (b + c)
    p = math.erfc(math.sqrt(chi2 / 2))  # survival function of chi-square with 1 dof
    return {"b": b, "c": c, "chi2": chi2, "p": p}


def evaluate(y, scores, threshold: float) -> dict:
    y = np.asarray(y)
    scores = np.asarray(scores, dtype=float)
    pred = (scores >= threshold).astype(int)
    result = rates(y, pred)
    result["threshold"] = threshold
    if len(set(y)) == 2:
        result["roc_auc"] = float(roc_auc_score(y, scores))
        result["pr_auc"] = float(average_precision_score(y, scores))
    return result


def breakdown(rows: list[dict], scores, threshold: float, keys=("language", "vector", "carrier",
              "source", "attack_type")) -> dict:
    """Recall per attack slice and FPR per benign slice.

    Attack slices (e.g. vector=indirect) contain only attacks, so recall is what matters there;
    benign slices (e.g. source=hard_negative) only FPR. Language mixes both and gets everything.
    """
    scores = np.asarray(scores, dtype=float)
    pred = (scores >= threshold).astype(int)
    out: dict = {}
    for key in keys:
        groups: dict = defaultdict(list)
        for i, row in enumerate(rows):
            groups[row.get(key)].append(i)
        out[key] = {}
        for value, idx in groups.items():
            y = np.array([rows[i]["label"] for i in idx])
            p = pred[idx]
            out[key][str(value)] = rates(y, p)
    return out
