"""The model behind the detection service: the D-010 cascade, packaged in one folder.

    python -m service.export            # train on the dataset, write models/service/

``models/service/`` holds everything the service needs, so the Docker image runs offline:

- ``detector.joblib`` — the fitted cascade (TF-IDF + SVM, logistic regression on MiniLM, calibration)
- ``encoder/`` — the MiniLM weights and tokenizer, saved from Hugging Face
- ``meta.json`` — version, threshold, margin, training data hash and test-set results

Nothing a caller sends is stored: the embedding cache is switched off in the service (NFR-05).
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pidetect.data.perturb import normalise as normalise_text
from pidetect.data.public import guess_language
from pidetect.models.base import Detector
from pidetect.models.hybrid import HybridDetector
from pidetect.models.segment import SegmentMaxDetector, segments

MODEL_DIR = Path("models/service")
VERSION = "cascade-segsvm-minilm-0.5.0"  # D-022: business language and short secret requests
VERSION_SEG = "cascade-segsvm-minilm-0.4.0"  # first stage scores segments too (D-018)
VERSION_WHOLE = "cascade-svm-minilm-0.3.0"


@dataclass
class Prediction:
    score: float
    label: str
    escalated: bool
    language: str


def detect_language(text: str) -> str:
    lang = guess_language(text)
    return lang if lang in ("tr", "en") else "other"


class ServiceModel:
    """Thread-safe wrapper the API calls. Holds the cascade and its threshold (FR-26)."""

    def __init__(self, detector: HybridDetector, meta: dict, threshold: float | None = None,
                 normalise: bool = True):
        self.detector = detector
        self.normalise = normalise  # undo invisible characters, homoglyphs, spacing, leet (D-014)
        self.meta = meta
        self.version = meta.get("model_version", VERSION)
        self.threshold = float(detector.threshold if threshold is None else threshold)
        self._lock = threading.Lock()

    @classmethod
    def load(cls, model_dir: str | Path = MODEL_DIR, threshold: float | None = None,
             normalise: bool = True) -> "ServiceModel":
        model_dir = Path(model_dir)
        detector = Detector.load(model_dir / "detector.joblib")
        encoder = detector.slow.encoder
        encoder.model_name = str(model_dir / "encoder")  # the bundled copy, no download
        encoder.cache_dir = None  # never write embeddings of submitted text to disk
        encoder.use_cache = False
        meta = json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))
        model = cls(detector, meta, threshold, normalise)
        detector.slow.score(["warm-up"])  # load the encoder now, not on the first escalated request
        return model

    def predict(self, texts: list[str]) -> list[Prediction]:
        seen = [normalise_text(t) for t in texts] if self.normalise else texts
        with self._lock:  # the encoder is not guaranteed to be thread-safe
            scores, escalated = self.detector.cascade_scores(seen)
        return [Prediction(score=float(np.clip(s, 0.0, 1.0)),
                           label="attack" if s >= self.threshold else "benign",
                           escalated=bool(e), language=detect_language(t))
                for s, e, t in zip(scores, escalated, texts, strict=True)]

    def top_segment(self, text: str) -> dict | None:
        """The part of `text` the first stage finds most suspicious (D-018), for the console.

        Only for a segment-scoring model; the score is the calibrated first-stage probability of
        that part alone. The text returned is the caller's own (normalised), never stored."""
        fast = self.detector.fast
        if not isinstance(fast, SegmentMaxDetector):
            return None
        seen = normalise_text(text) if self.normalise else text
        parts = [seen, *segments(seen, fast.size, fast.max_segments)]
        with self._lock:
            probs = self.detector.cal_fast(np.asarray(fast.base.score(parts), dtype=float))
        i = int(np.argmax(probs))
        return {"text": parts[i][:600], "score": round(float(probs[i]), 4), "whole_text": i == 0,
                "segments": len(parts) - 1}

