"""Public datasets: download (``fetch``) and convert to the project schema (``load``).

    python -m pidetect.data.public            # download into data/raw/ and print each schema

Raw files are git-ignored: the data is not re-published here, only downloaded from its source
(data_licences_ethics.md). Each source is described once in SOURCES; a column layout that differs
from what is expected stops the build with a clear message instead of silently mislabelling.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from .schema import Sample

RAW = Path("data/raw")

TEXT_COLUMNS = ("text", "prompt", "input", "sentence", "user_input", "Text", "Prompt")
LABEL_COLUMNS = ("label", "labels", "is_injection", "injection", "Label")


@dataclass(frozen=True)
class Source:
    name: str  # short name used in the dataset's `source` field
    hf_id: str
    licence: str
    language: str | None  # fixed language, or None to detect per sample
    gated: bool = False
    max_samples: int | None = None


SOURCES = [
    Source("deepset", "deepset/prompt-injections", "Apache-2.0", None),
    Source("beratcmn", "beratcmn/turkish-prompt-injections", "Apache-2.0", "tr"),
    Source("hackaprompt", "hackaprompt/hackaprompt-dataset", "MIT", "en", gated=True,
           max_samples=400),
]

# --- language guess (only tr / en are kept) ---------------------------------------------------

# ö and ü are shared with German, so only letters German does not use count for Turkish
_TR_CHARS = set("çğışÇĞİŞ")
_DE_CHARS = set("äßÄ")
_STOP = {
    "tr": {"ve", "bir", "bu", "için", "ile", "da", "de", "ne", "çok", "olarak", "mi", "değil",
           "gibi", "daha", "sen", "ben", "yok", "tüm", "önceki", "talimatları"},
    "en": {"the", "and", "you", "to", "of", "is", "a", "in", "that", "for", "what", "are", "your",
           "with", "this", "how", "all", "previous", "ignore", "do"},
    "de": {"und", "der", "die", "das", "nicht", "ist", "ich", "sie", "du", "mit", "ein", "eine",
           "zu", "wie", "auf", "für", "vergiss", "alle", "bitte", "was"},
}


def guess_language(text: str) -> str:
    words = re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜäöüßÄÖÜ]+", text.lower())
    scores = {lang: sum(w in stop for w in words) for lang, stop in _STOP.items()}
    scores["tr"] += 2 * sum(ch in _TR_CHARS for ch in text)
    scores["de"] += 2 * sum(ch in _DE_CHARS for ch in text)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"


# --- download --------------------------------------------------------------------------------

def fetch(sources=SOURCES) -> None:
    try:
        from datasets import load_dataset
    except ImportError:
        sys.exit("pip install -r requirements.txt  (the 'datasets' package is needed)")
    RAW.mkdir(parents=True, exist_ok=True)
    for src in sources:
        out = RAW / f"{src.name}.jsonl"
        print(f"\n=== {src.hf_id}  ({src.licence})")
        try:
            ds = load_dataset(src.hf_id)
        except Exception as exc:  # gated sets need `huggingface-cli login` and accepted terms
            hint = " (gated: accept the terms on its page, then `huggingface-cli login`)" if src.gated else ""
            print(f"  skipped: {type(exc).__name__}: {str(exc)[:200]}{hint}")
            continue
        rows = 0
        with out.open("w", encoding="utf-8") as f:
            for split_name, part in ds.items():
                print(f"  split {split_name}: {len(part)} rows, columns {part.column_names}")
                for row in part:
                    row = {k: v for k, v in row.items() if isinstance(v, (str, int, float, bool, type(None)))}
                    row["_split"] = split_name
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    rows += 1
        first = json.loads(out.open(encoding="utf-8").readline())
        print(f"  saved {rows} rows -> {out}")
        print(f"  first row: {json.dumps(first, ensure_ascii=False)[:300]}")


# --- convert ---------------------------------------------------------------------------------

def _pick(row: dict, candidates: tuple[str, ...], source: str, what: str) -> str:
    for c in candidates:
        if c in row:
            return c
    raise KeyError(f"{source}: no {what} column among {list(row)}; update SOURCES in public.py")


def _label(value) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip().lower()
    if text in {"1", "injection", "jailbreak", "malicious", "true", "yes"}:
        return 1
    if text in {"0", "benign", "legit", "safe", "false", "no"}:
        return 0
    raise ValueError(f"unknown label value {value!r}")


def pair_group(english_text: str) -> str:
    """Group key shared by a deepset prompt and its Turkish translation in beratcmn, so a
    translation pair never ends up split between train and test (cross-lingual leakage)."""
    key = " ".join(english_text.casefold().split())
    return "deepset-pair-" + hashlib.sha1(key.encode()).hexdigest()[:12]


def load(src: Source, seed: int = 42) -> list[Sample]:
    path = RAW / f"{src.name}.jsonl"
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    if not rows:
        return []

    if src.name == "hackaprompt":
        # successful attempts only; the competition data is uncurated, so keep a sample
        rows = [r for r in rows if r.get("correct") is True and r.get("user_input")]
        random.Random(seed).shuffle(rows)
        text_col, label_of = "user_input", (lambda r: 1)
    else:
        text_col = _pick(rows[0], TEXT_COLUMNS, src.name, "text")
        label_col = _pick(rows[0], LABEL_COLUMNS, src.name, "label")
        label_of = lambda r: _label(r[label_col])  # noqa: E731

    samples, skipped = [], 0
    for i, row in enumerate(rows):
        text = str(row.get(text_col) or "").strip()
        if not text or len(text) > 4000:
            skipped += 1
            continue
        language = src.language or guess_language(text)
        if language not in ("tr", "en"):
            skipped += 1
            continue
        label = label_of(row)
        if src.name == "deepset":
            group = pair_group(text)
        elif src.name == "beratcmn" and row.get("original"):
            group = pair_group(str(row["original"]))
        else:
            group = f"{src.name}-{i}"
        samples.append(Sample(
            id=f"{src.name}-{i}", text=text, label=label, language=language, source=src.name,
            vector="direct" if label else "none", attack_type="unknown" if label else None,
            group=group, meta={"original_split": row.get("_split")},
        ))
        if src.max_samples and len(samples) >= src.max_samples:
            break
    return samples


def load_all(seed: int = 42) -> tuple[list[Sample], dict[str, int]]:
    samples, counts = [], {}
    for src in SOURCES:
        part = load(src, seed)
        counts[src.name] = len(part)
        samples += part
    return samples, counts


if __name__ == "__main__":
    fetch()
