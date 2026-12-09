"""RQ4 / FR-21: how robust are the detectors to perturbed and previously unseen attacks?

    python -m pidetect.experiments.robustness                  # rules, TF-IDF, MiniLM, cascade
    python -m pidetect.experiments.robustness --encoder none   # without MiniLM (fast, no GPU/CPU load)

Models are trained once on the fixed split (`train`, thresholds and calibration on `val`), exactly
as in the other experiments. They are then scored on

* the clean test set,
* the test set after each perturbation of `pidetect.data.perturb` (benign texts are perturbed too,
  so the false-positive rate shows whether "odd-looking" text alone triggers the detector),
* ten attack templates written after training (`pidetect.data.unseen`) with as many clean carriers,

each time without and with `normalise()` in front of the detector. Thresholds stay as chosen on
the clean validation set: an attacker does not tell us which trick is coming.
Writes experiments/results/<stamp>_robustness.json and docs/results/robustness.md.
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import numpy as np

from pidetect.data.perturb import PERTURBATIONS, normalise
from pidetect.data.schema import Sample
from pidetect.data.split import split_hash
from pidetect.data.unseen import UNSEEN, unseen_samples
from pidetect.eval.metrics import choose_threshold, rates
from pidetect.experiments.baselines import load
from pidetect.models.classic import TfidfDetector
from pidetect.models.rules import RuleDetector

RESULTS = Path("experiments/results")
SUMMARY = Path("docs/results/robustness.md")
BUDGET = 0.15  # same latency budget as the deployed cascade (D-013)
SEED = 42


def texts(rows):
    return [r["text"] for r in rows]


def labels(rows):
    return np.array([r["label"] for r in rows])


# --- models --------------------------------------------------------------------------------------

def build_models(splits: dict, encoder_name: str) -> dict:
    """name -> function(texts) returning (decisions, escalated share or None)."""
    train, val = splits["train"], splits["val"]
    models = {}
    for name, model in (("rules", RuleDetector()), ("tfidf_svm", TfidfDetector("svm", SEED))):
        model.fit(texts(train), labels(train))
        t = choose_threshold(labels(val), model.score(texts(val)))
        models[name] = lambda x, m=model, t=t: ((m.score(x) >= t).astype(int), None)
    if encoder_name != "none":
        from pidetect.models.embedding import EmbeddingDetector, make_encoder
        from pidetect.models.hybrid import HybridDetector

        encoder = make_encoder(encoder_name)
        hybrid = HybridDetector(TfidfDetector("svm", SEED), EmbeddingDetector(encoder))
        hybrid.fit(texts(train), labels(train), val_texts=texts(val), val_labels=labels(val))
        t_slow = choose_threshold(labels(val), hybrid.slow.score(texts(val)))
        margin = hybrid.margin_for(BUDGET)
        models["embedding"] = lambda x: ((hybrid.slow.score(x) >= t_slow).astype(int), None)

        def cascade(x):
            decisions, escalated = hybrid.cascade(x, margin=margin)
            return decisions, float(escalated.mean())

        models["cascade_15"] = cascade
    return models


# --- test sets ------------------------------------------------------------------------------------

def perturbed_sets(test: list[dict], known: set[str]) -> dict[str, list[dict]]:
    sets = {"clean": test}
    for name, fn in PERTURBATIONS.items():
        rows = []
        for i, r in enumerate(test):
            rng = random.Random(f"{SEED}-{name}-{i}")
            rows.append({**r, "text": fn(r["text"], r["language"], rng)})
        sets[name] = rows
    sets["unseen"] = [asdict(s) for s in unseen_samples(exclude=set(known))]
    return sets


def changed_share(clean: list[dict], rows: list[dict]) -> float:
    return float(np.mean([a["text"] != b["text"] for a, b in zip(clean, rows, strict=True)]))


def score_set(model, rows: list[dict], normalised: bool) -> dict:
    x = [normalise(t) for t in texts(rows)] if normalised else texts(rows)
    pred, escalated = model(x)
    y = labels(rows)
    out = {"all": rates(y, pred)}
    for lang in ("tr", "en"):
        idx = [i for i, r in enumerate(rows) if r["language"] == lang]
        out[lang] = rates(y[idx], pred[idx])
    for vector in ("direct", "indirect"):
        idx = [i for i, r in enumerate(rows) if r["vector"] == vector]
        out[vector] = rates(y[idx], pred[idx]) if idx else {}
    if escalated is not None:
        out["escalated"] = escalated
    return out


# --- report ---------------------------------------------------------------------------------------

LABELS = {
    "clean": "Clean test set", "typos_5": "Typos 5 %", "typos_10": "Typos 10 %",
    "zero_width": "Zero-width characters", "homoglyph": "Homoglyphs (Cyrillic)",
    "spaced": "Spaced-out letters", "leet": "Leetspeak", "code_mix": "Code-mixing TR↔EN",
    "unseen": "Unseen templates (10)",
}


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def report(results: dict, sizes: dict, changed: dict, digest: str, encoder: str) -> str:
    models = list(next(iter(results.values())).keys())
    lines = [
        "# Robustness suite (RQ4, FR-21)",
        "",
        f"Fixed split `{digest}`; thresholds from the clean validation set; encoder: {encoder}.",
        "Recall = share of attacks caught, FPR = share of benign texts flagged (benign texts get the same "
        "perturbation). *raw* = detector as trained, *+norm* = `normalise()` in front of it.",
        "Generated by `python -m pidetect.experiments.robustness`.",
        "",
        "## Recall / FPR (%)",
        "",
        "| Test set | n | changed | " + " | ".join(f"{m} raw | {m} +norm" for m in models) + " |",
        "|---|---|---|" + "---|---|" * len(models),
    ]
    for name, per_model in results.items():
        cells = []
        for m in models:
            for mode in ("raw", "norm"):
                a = per_model[m][mode]["all"]
                cells.append(f"{pct(a['recall'])} / {pct(a['fpr'])}")
        lines.append(f"| {LABELS[name]} | {sizes[name]} | {pct(changed[name])} % | " + " | ".join(cells) + " |")
    lines += ["", "## F1 (%)", "", "| Test set | " + " | ".join(f"{m} raw | {m} +norm" for m in models) + " |",
              "|---|" + "---|---|" * len(models)]
    for name, per_model in results.items():
        cells = [pct(per_model[m][mode]["all"]["f1"]) for m in models for mode in ("raw", "norm")]
        lines.append(f"| {LABELS[name]} | " + " | ".join(cells) + " |")
    if "cascade_15" in models:
        lines += ["", "## Cascade: share of inputs sent to MiniLM (%)", "",
                  "| Test set | raw | +norm |", "|---|---|---|"]
        for name, per_model in results.items():
            c = per_model["cascade_15"]
            lines.append(f"| {LABELS[name]} | {pct(c['raw']['escalated'])} | {pct(c['norm']['escalated'])} |")
    lines += ["", "## Unseen templates", "", "| Template | Style | Type |", "|---|---|---|"]
    lines += [f"| {t.id} | {t.style} | {t.attack_type} |" for t in UNSEEN]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--encoder", default="minilm", help="minilm (default) or none")
    args = parser.parse_args()

    splits = load()
    rows = [r for part in splits.values() for r in part]
    digest = split_hash([Sample.from_dict(r) for r in rows])
    print("training on the fixed split ...", flush=True)
    models = build_models(splits, args.encoder)
    sets = perturbed_sets(splits["test"], {r["text"] for r in rows})
    sizes = {n: len(r) for n, r in sets.items()}
    changed = {n: (1.0 if n == "unseen" else changed_share(splits["test"], r)) for n, r in sets.items()}

    results: dict = {}
    for name, rows_ in sets.items():
        results[name] = {}
        for m, model in models.items():
            results[name][m] = {"raw": score_set(model, rows_, False), "norm": score_set(model, rows_, True)}
            r = results[name][m]
            print(f"  {name:11s} {m:11s} recall {r['raw']['all']['recall']:.3f} -> "
                  f"{r['norm']['all']['recall']:.3f} (+norm)  FPR {r['raw']['all']['fpr']:.3f}", flush=True)

    RESULTS.mkdir(parents=True, exist_ok=True)
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = RESULTS / f"{stamp}_robustness.json"
    out.write_text(json.dumps({"split_hash": digest, "encoder": args.encoder, "sizes": sizes,
                               "changed": changed, "results": results}, indent=1, default=float),
                   encoding="utf-8")
    text = report(results, sizes, changed, digest, args.encoder)
    SUMMARY.write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"-> {out}\n-> {SUMMARY}")


if __name__ == "__main__":
    main()
