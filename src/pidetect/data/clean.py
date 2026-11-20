"""Cleaning: Unicode normalisation, exact and near-duplicate removal (experiment design §2.3)."""

from __future__ import annotations

import re
import unicodedata

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from .schema import Sample

_SPACES = re.compile(r"[ \t ]+")


def normalise(text: str) -> str:
    """NFC, unified whitespace. Turkish characters and case are kept as they are."""
    text = unicodedata.normalize("NFC", text)
    text = _SPACES.sub(" ", text)
    return "\n".join(line.strip() for line in text.strip().splitlines())


def _key(text: str) -> str:
    return " ".join(text.casefold().split())


def drop_exact_duplicates(samples: list[Sample]) -> tuple[list[Sample], int]:
    """Keep the first occurrence of every text; a text seen with *both* labels is dropped
    entirely, because its label cannot be trusted."""
    labels: dict[str, set[int]] = {}
    for s in samples:
        labels.setdefault(_key(s.text), set()).add(s.label)
    seen, kept = set(), []
    for s in samples:
        key = _key(s.text)
        if key in seen or len(labels[key]) > 1:
            continue
        seen.add(key)
        kept.append(s)
    return kept, len(samples) - len(kept)


def drop_near_duplicates(samples: list[Sample], threshold: float = 0.9,
                         chunk: int = 512) -> tuple[list[Sample], int]:
    """Remove samples whose character 5-gram Jaccard similarity to an earlier sample with the
    same label is ≥ threshold.

    Compared only within a label: an attack and its clean carrier are similar on purpose
    (contrastive pairs) and must both stay.
    """
    vectorizer = HashingVectorizer(analyzer="char", ngram_range=(5, 5), n_features=2**20,
                                   alternate_sign=False, norm=None, binary=True, lowercase=True)
    dropped: set[int] = set()  # positions in `samples`
    for label in (0, 1):
        idx = [i for i, s in enumerate(samples) if s.label == label]
        if len(idx) < 2:
            continue
        X = vectorizer.transform([samples[i].text for i in idx]).tocsr()
        sizes = np.asarray(X.sum(axis=1)).ravel()
        local_drop: set[int] = set()
        for start in range(0, len(idx), chunk):
            block = X[start:start + chunk]
            inter = (block @ X.T).toarray()
            union = sizes[start:start + chunk, None] + sizes[None, :] - inter
            with np.errstate(divide="ignore", invalid="ignore"):
                jaccard = np.where(union > 0, inter / union, 0.0)
            for r in range(block.shape[0]):
                a = start + r
                # compare only with earlier samples that are kept, so the first one survives
                earlier = np.nonzero(jaccard[r, :a] >= threshold)[0]
                if any(int(e) not in local_drop for e in earlier):
                    local_drop.add(a)
        dropped.update(idx[a] for a in local_drop)
    kept = [s for i, s in enumerate(samples) if i not in dropped]
    return kept, len(dropped)


def clean(samples: list[Sample]) -> tuple[list[Sample], dict]:
    for s in samples:
        s.text = normalise(s.text)
    n0 = len(samples)
    samples, exact = drop_exact_duplicates(samples)
    samples, near = drop_near_duplicates(samples)
    report = {"input": n0, "exact_duplicates": exact, "near_duplicates": near,
              "output": len(samples)}
    return samples, report
