"""Train / validation / test split: stratified and grouped (FR-13, FR-14).

All samples of one group (for example every sample built from template GH-TR-4) go to the same
split, so the test set measures generalisation to unseen phrasings, not memorisation. Strata are
label × language, so each split keeps the Turkish / English and attack / benign mix.
"""

from __future__ import annotations

import hashlib

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from .schema import Sample

N_FOLDS = 7  # 1 fold test, 1 fold validation, 5 folds train ≈ 71 / 14 / 14


def assign_splits(samples: list[Sample], seed: int = 42) -> list[Sample]:
    strata = np.array([f"{s.label}-{s.language}" for s in samples])
    groups = np.array([s.group for s in samples])
    folds = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=seed)
    fold_of = np.empty(len(samples), dtype=int)
    for k, (_, test_idx) in enumerate(folds.split(np.zeros(len(samples)), strata, groups)):
        fold_of[test_idx] = k
    names = {0: "test", 1: "val"}
    for s, k in zip(samples, fold_of, strict=True):
        s.split = names.get(int(k), "train")
    return samples


def check_no_group_leak(samples: list[Sample]) -> None:
    where: dict[str, set[str]] = {}
    for s in samples:
        where.setdefault(s.group, set()).add(s.split)
    leaks = [g for g, splits in where.items() if len(splits) > 1]
    if leaks:
        raise AssertionError(f"groups found in more than one split: {leaks[:5]}")


def split_hash(samples: list[Sample]) -> str:
    """Short fingerprint of which sample is in which split; logged with every experiment."""
    h = hashlib.sha256()
    for s in sorted(samples, key=lambda x: x.id):
        h.update(f"{s.id}:{s.split}\n".encode())
    return h.hexdigest()[:12]
