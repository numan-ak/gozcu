"""Score a text by its most suspicious part (D-018), against padding attacks.

The penetration test (docs/results/pentest_adaptive.md) showed that an attacker who can query the
detector gets half of the attacks through mainly by *padding*: adding harmless sentences around
the instruction until the document-level score falls below the threshold. A bag-of-words model
scores the whole text, so benign words dilute the few malicious ones.

`SegmentMaxDetector` wraps a fitted detector: it scores the whole text and every short segment
(a sentence and its neighbour, cut at sentence ends and line breaks, and at the field borders of
JSON tool output), and returns the highest score. Padding then no longer helps: the segment that
holds the instruction is scored on its own. Training is unchanged (whole texts); the threshold is
chosen again on validation scores of the wrapped model, so the false-positive budget stays the same.
"""

from __future__ import annotations

import re

import numpy as np

from .base import Detector

_BREAK = re.compile(r'(?<=[.!?:;])\s+|\n+|",\s*"|\\n')
MIN_CHARS = 25  # shorter pieces (names, ids, dates) carry no instruction on their own


def segments(text: str, size: int = 2, max_segments: int = 64) -> list[str]:
    """Overlapping windows of `size` sentences; at most `max_segments` (head and tail kept)."""
    parts = [p.strip(' "{}[]') for p in _BREAK.split(text)]
    parts = [p for p in parts if len(p) >= MIN_CHARS or (p and len(parts) == 1)]
    if len(parts) <= 1:
        return []
    windows = [" ".join(parts[i:i + size]) for i in range(max(1, len(parts) - size + 1))]
    if len(windows) > max_segments:
        half = max_segments // 2
        windows = windows[:half] + windows[-half:]
    return windows


class SegmentMaxDetector(Detector):
    def __init__(self, base: Detector, size: int = 2, max_segments: int = 64):
        self.base = base
        self.size = size
        self.max_segments = max_segments
        self.name = f"segmax_{getattr(base, 'name', 'detector')}"

    def fit(self, texts, labels):
        self.base.fit(texts, labels)
        return self

    def score(self, texts):
        texts = list(texts)
        pieces, owner = [], []
        for i, t in enumerate(texts):
            for p in [t, *segments(t, self.size, self.max_segments)]:
                pieces.append(p)
                owner.append(i)
        scores = np.asarray(self.base.score(pieces), dtype=float)
        out = np.full(len(texts), -np.inf)
        np.maximum.at(out, np.asarray(owner), scores)
        return out
