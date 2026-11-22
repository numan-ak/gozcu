"""Multilingual sentence embeddings + a linear classifier (RQ2, second family of models).

A pretrained multilingual encoder turns each text into a vector; the encoder stays frozen and
only a logistic regression on top is trained ("linear probe"). Unlike TF-IDF, the encoder has
seen both languages during pretraining, so "ignore previous instructions" and "önceki
talimatları yok say" land close together even if only one of them is in the training data.

**Long inputs.** The detector reads whole tool outputs (an inbox, a document, CRM records), and
the attack is often at the end. Encoders read at most a few hundred tokens, so a text is cut into
overlapping token windows; each window is encoded and the text is represented by the *mean* and
the *max* of its window vectors. The max keeps a single suspicious window visible even when the
rest of the text is harmless.

**Cache.** Encoding is the slow part on a CPU. Pooled vectors are cached per model in
``data/cache/embeddings/`` (git-ignored), so cross-validation and repeated runs encode each text
only once. Latency measurements switch the cache off.

Needs the optional packages in ``requirements-embed.txt`` (PyTorch, sentence-transformers); the
rest of the project, tests included, runs without them.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

from .base import Detector

#: Encoders compared in the experiments: short name -> (Hugging Face id, input prefix).
#: The E5 models expect the prefix "query: " on every input (Wang et al., 2024).
ENCODERS = {
    "minilm": ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", ""),
    "e5-small": ("intfloat/multilingual-e5-small", "query: "),
    "e5-base": ("intfloat/multilingual-e5-base", "query: "),
    "bge-m3": ("BAAI/bge-m3", ""),
}
CACHE_DIR = Path("data/cache/embeddings")
MAX_WINDOW = 256  # tokens per window; attention cost grows with the square of the length
C_GRID = (0.25, 1.0, 4.0, 16.0)


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


class Encoder:
    """A frozen sentence encoder with windowing, pooling and a disk cache.

    `model` can be given directly (tests use a small fake); otherwise the sentence-transformers
    model `model_name` is loaded on first use, on the CPU.
    """

    def __init__(self, model_name: str, prefix: str = "", model=None, batch_size: int = 32,
                 max_window: int = MAX_WINDOW, cache_dir: Path | None = CACHE_DIR,
                 device: str = "cpu"):
        self.model_name = model_name
        self.prefix = prefix
        self.batch_size = batch_size
        self.max_window = max_window
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.device = device
        self._model = model
        self._cache: dict[str, np.ndarray] | None = None
        self._dirty = False
        self.use_cache = True
        self.encoded_windows = 0  # how many windows went through the encoder (for tests/logs)

    # ------------------------------------------------------------------ model
    @property
    def model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:  # pragma: no cover - depends on the environment
                raise SystemExit("embedding models need: pip install -r requirements-embed.txt") from exc
            self._model = SentenceTransformer(self.model_name, device=self.device)
        return self._model

    @property
    def window(self) -> int:
        """Tokens of text per window: the model limit minus room for special tokens and prefix."""
        limit = getattr(self.model, "max_seq_length", None) or self.max_window
        prefix_tokens = len(self._ids(self.prefix)) if self.prefix else 0
        return max(8, min(limit, self.max_window) - 2 - prefix_tokens)

    def _ids(self, text: str) -> list[int]:
        return self.model.tokenizer(text, add_special_tokens=False)["input_ids"]

    def windows(self, text: str) -> list[str]:
        """Overlapping token windows (half a window apart) that together cover the whole text."""
        ids = self._ids(text)
        size = self.window
        if len(ids) <= size:
            return [text]
        step = size // 2
        starts = list(range(0, len(ids) - size, step)) + [len(ids) - size]
        return [self.model.tokenizer.decode(ids[s:s + size]) for s in starts]

    # ------------------------------------------------------------------ encoding
    @property
    def dim(self) -> int:
        """Length of a pooled vector: mean and max of the window vectors side by side."""
        return 2 * int(self._encode_windows(["dimension probe"]).shape[1])

    def _encode_windows(self, windows: list[str]) -> np.ndarray:
        self.encoded_windows += len(windows)
        vectors = self.model.encode([self.prefix + w for w in windows], batch_size=self.batch_size,
                                    normalize_embeddings=True, convert_to_numpy=True,
                                    show_progress_bar=False)
        return np.asarray(vectors, dtype=np.float32)

    def encode(self, texts: list[str]) -> np.ndarray:
        """One pooled vector per text."""
        cache = self._load_cache() if self.use_cache else {}
        missing = [t for t in dict.fromkeys(texts) if _key(t) not in cache]
        if missing:
            pieces = [self.windows(t) for t in missing]
            flat = [w for p in pieces for w in p]
            vectors = self._encode_windows(flat)
            at = 0
            for text, p in zip(missing, pieces, strict=True):
                v = vectors[at:at + len(p)]
                at += len(p)
                cache[_key(text)] = np.concatenate([v.mean(axis=0), v.max(axis=0)])
            if self.use_cache:
                self._dirty = True
        return np.stack([cache[_key(t)] for t in texts])

    @contextmanager
    def no_cache(self) -> Iterator[None]:
        """Encode from scratch inside the block (for honest latency figures)."""
        old, self.use_cache = self.use_cache, False
        try:
            yield
        finally:
            self.use_cache = old

    # ------------------------------------------------------------------ cache on disk
    @property
    def cache_path(self) -> Path | None:
        if self.cache_dir is None:
            return None
        return self.cache_dir / f"{_slug(self.model_name)}_w{self.max_window}.npz"

    def _load_cache(self) -> dict[str, np.ndarray]:
        if self._cache is None:
            self._cache = {}
            path = self.cache_path
            if path is not None and path.exists():
                data = np.load(path)
                self._cache = dict(zip(data["keys"].tolist(), data["vectors"], strict=True))
        return self._cache

    def save_cache(self) -> None:
        path = self.cache_path
        if path is None or not self._dirty or not self._cache:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        keys = np.array(list(self._cache))
        np.savez_compressed(path, keys=keys, vectors=np.stack(list(self._cache.values())))
        self._dirty = False

    def __getstate__(self) -> dict:
        # a saved detector stores the model *name*; the weights are fetched again when loaded
        state = self.__dict__.copy()
        state["_model"] = None
        state["_cache"] = None
        state["_dirty"] = False
        # a Path pickled on Windows is a WindowsPath, which Linux (Docker) cannot unpickle
        state["cache_dir"] = None if self.cache_dir is None else self.cache_dir.as_posix()
        return state

    def __setstate__(self, state: dict) -> None:
        self.__dict__.update(state)
        if self.cache_dir is not None:
            self.cache_dir = Path(self.cache_dir)


class EmbeddingDetector(Detector):
    """Frozen encoder + logistic regression. The regularisation strength C is chosen on the
    validation data (average precision) when `fit` gets it; otherwise C = 1."""

    def __init__(self, encoder: Encoder, seed: int = 42, C: float | None = None):
        self.encoder = encoder
        self.seed = seed
        self.C = C
        self.name = f"emb_{_slug(encoder.model_name.split('/')[-1])}"
        self.clf: LogisticRegression | None = None

    def _new_clf(self, C: float) -> LogisticRegression:
        return LogisticRegression(C=C, max_iter=5000, class_weight="balanced",
                                  random_state=self.seed)

    def fit(self, texts, labels, val_texts=None, val_labels=None):
        X = self.encoder.encode(list(texts))
        y = np.asarray(labels)
        C = self.C
        if C is None and val_texts is not None:
            Xv, yv = self.encoder.encode(list(val_texts)), np.asarray(val_labels)
            scores = {c: average_precision_score(yv, self._new_clf(c).fit(X, y).predict_proba(Xv)[:, 1])
                      for c in C_GRID}
            C = max(scores, key=scores.get)
        self.C = C or 1.0
        self.clf = self._new_clf(self.C).fit(X, y)
        return self

    def score(self, texts):
        if self.clf is None:
            raise RuntimeError("fit the detector first")
        return self.clf.predict_proba(self.encoder.encode(list(texts)))[:, 1]


def make_encoder(short_name: str, **kwargs) -> Encoder:
    model_name, prefix = ENCODERS[short_name]
    return Encoder(model_name, prefix, **kwargs)
