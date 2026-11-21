"""The interface every detector implements, so experiments and the service treat them alike."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import joblib
import numpy as np


class Detector(ABC):
    name: str = "detector"

    @abstractmethod
    def fit(self, texts: list[str], labels: list[int]) -> "Detector":
        """Train on texts with labels (1 = attack)."""

    @abstractmethod
    def score(self, texts: list[str]) -> np.ndarray:
        """One attack score per text. Only the order matters: the decision threshold is chosen
        on the validation set, so scores need not be probabilities."""

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path: str | Path) -> "Detector":
        return joblib.load(path)
