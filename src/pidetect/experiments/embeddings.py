"""RQ2, second part: multilingual sentence embeddings + logistic regression, against TF-IDF + SVM.

    pip install -r requirements-embed.txt            # once (PyTorch CPU, sentence-transformers)
    python -m pidetect.experiments.embeddings        # minilm and e5-small (about 10–20 min on CPU)
    python -m pidetect.experiments.embeddings --encoders minilm e5-small e5-base

Three measurements per encoder, the TF-IDF + SVM baseline run alongside on the same data:

1. **Fixed split** — train / val / test as in baselines.py, plus per-slice results, CPU latency
   per request (cache off) and McNemar's test against TF-IDF + SVM.
2. **Grouped 7-fold cross-validation** — the headline figure (D-008), same folds as validation.py.
3. **Cross-lingual transfer** — train on English only, test on Turkish (and the reverse). This is
   where a multilingual encoder should beat TF-IDF, which cannot know that "yok say" means
   "ignore".

The first run downloads the models from Hugging Face (MiniLM ≈ 470 MB, e5-small ≈ 470 MB) and
fills the embedding cache; later runs take a few minutes.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from pidetect.data.schema import Sample
from pidetect.data.split import split_hash
from pidetect.eval.metrics import bootstrap_f1, breakdown, choose_threshold, evaluate, mcnemar
from pidetect.experiments.baselines import load
from pidetect.experiments.validation import _get, _ms, fit_and_score, grouped_cv, slice_metrics
from pidetect.models.classic import TfidfDetector
from pidetect.models.embedding import ENCODERS, EmbeddingDetector, make_encoder

RESULTS = Path("experiments/results")
SUMMARY = Path("docs/results/embeddings.md")
DEFAULT_ENCODERS = ("minilm", "e5-small")


def svm_factory():
    return TfidfDetector("svm", seed=42)


def texts(rows):
    return [r["text"] for r in rows]


def labels(rows):
    return np.array([r["label"] for r in rows])


# --- 1. fixed split -------------------------------------------------------------------------

def latency_ms(model: EmbeddingDetector, sample: list[str], n: int = 100) -> dict:
    """One text per call, nothing cached: what the gateway would wait for."""
    sample = sample[:n]
    times = []
    with model.encoder.no_cache():
        model.score(sample[:3])  # warm-up
        for t in sample:
            start = time.perf_counter()
            model.score([t])
            times.append((time.perf_counter() - start) * 1000)
    return {"mean": statistics.fmean(times), "p95": float(np.percentile(times, 95))}


def run_fixed(make, splits: dict, measure_latency: bool = True) -> dict:
    train, val, test = splits["train"], splits["val"], splits["test"]
    model = make()
    start = time.perf_counter()
    if isinstance(model, EmbeddingDetector):
        model.fit(texts(train), labels(train), val_texts=texts(val), val_labels=labels(val))
    else:
        model.fit(texts(train), labels(train))
    fit_s = time.perf_counter() - start
    threshold = choose_threshold(labels(val), model.score(texts(val)))
    scores = model.score(texts(test))
    pred = (scores >= threshold).astype(int)
    result = evaluate(labels(test), scores, threshold)
    result.update({
        "model": model.name,
        "fit_seconds": round(fit_s, 1),
        "f1_ci95": bootstrap_f1(labels(test), pred),
        "breakdown": breakdown(test, scores, threshold),
        "predictions": pred.tolist(),
    })
    if isinstance(model, EmbeddingDetector):
        result["C"] = model.C
        if measure_latency:
            result["latency_ms"] = latency_ms(model, texts(test))
    return result


# --- 3. cross-lingual transfer ---------------------------------------------------------------

def cross_lingual(make, splits: dict) -> list[dict]:
    out = []
    for src, dst in (("en", "tr"), ("tr", "en")):
        tr = [r for r in splits["train"] if r["language"] == src]
        va = [r for r in splits["val"] if r["language"] == src]
        te = [r for r in splits["test"] if r["language"] == dst]
        scores, threshold = fit_and_score(make, tr, va, te)
        out.append({"train": src, "test": dst, "n_train": len(tr), "n_test": len(te),
                    **slice_metrics(te, scores, threshold)})
    return out


# --- report -----------------------------------------------------------------------------------

def pct(x) -> str:
    return "–" if x is None or x != x else f"{100 * x:.1f}"


def report(fixed: dict, cv: dict, xl: dict, digest: str, splits: dict) -> str:
    y = labels(splits["test"])
    lines = [
        "# Embedding models vs. TF-IDF (RQ2)",
        "",
        f"Frozen multilingual encoders + logistic regression (C chosen on validation). Texts longer "
        f"than the encoder window are split into overlapping windows; mean and max of the window "
        f"vectors are used. Split hash `{digest}` · CPU: {platform.processor() or platform.machine()}.",
        "",
        "## 1. Grouped 7-fold cross-validation (headline, D-008)",
        "",
        "| Model | F1 % | F1 TR % | F1 EN % | Recall direct % | Recall indirect % | FPR % | FPR hard negatives % |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, runs in cv.items():
        lines.append(
            f"| {name} | {_ms([_get(r, 'all', 'f1') for r in runs])} | "
            f"{_ms([_get(r, 'tr', 'f1') for r in runs])} | {_ms([_get(r, 'en', 'f1') for r in runs])} | "
            f"{_ms([_get(r, 'direct', 'recall') for r in runs])} | "
            f"{_ms([_get(r, 'indirect', 'recall') for r in runs])} | "
            f"{_ms([_get(r, 'all', 'fpr') for r in runs])} | "
            f"{_ms([_get(r, 'hard_negative', 'fpr') for r in runs])} |")

    lines += ["", "## 2. Fixed split", "",
              "| Model | F1 % (95 % CI) | Precision % | Recall % | FPR % | ROC-AUC | C | Latency ms (mean / p95) |",
              "|---|---|---|---|---|---|---|---|"]
    for name, r in fixed.items():
        lo, hi = r["f1_ci95"]
        lat = r.get("latency_ms")
        lat_s = f"{lat['mean']:.1f} / {lat['p95']:.1f}" if lat else "see baselines.md"
        lines.append(f"| {name} | {pct(r['f1'])} ({pct(lo)}–{pct(hi)}) | {pct(r['precision'])} | "
                     f"{pct(r['recall'])} | {pct(r['fpr'])} | {r.get('roc_auc', float('nan')):.3f} | "
                     f"{r.get('C', '–')} | {lat_s} |")
    lines += ["", "Per slice of the test set (recall on attacks, FPR on benign):", "",
              "| Model | Recall direct % | Recall indirect % | FPR hard negatives % |", "|---|---|---|---|"]
    for name, r in fixed.items():
        b = r["breakdown"]
        get = lambda k, v, m, b=b: b.get(k, {}).get(v, {}).get(m)  # noqa: E731
        lines.append(f"| {name} | {pct(get('vector', 'direct', 'recall'))} | "
                     f"{pct(get('vector', 'indirect', 'recall'))} | "
                     f"{pct(get('source', 'hard_negative', 'fpr'))} |")
    if "tfidf_svm" in fixed:
        lines += [""]
        base = np.array(fixed["tfidf_svm"]["predictions"])
        for name, r in fixed.items():
            if name == "tfidf_svm":
                continue
            t = mcnemar(y, np.array(r["predictions"]), base)
            verdict = "significant" if t["p"] < 0.05 else "not significant"
            lines.append(f"- McNemar {name} vs tfidf_svm: only {name} right {t['b']}, only tfidf_svm "
                         f"right {t['c']}, χ² = {t['chi2']:.2f}, p = {t['p']:.3f} ({verdict}).")

    lines += ["", "## 3. Cross-lingual transfer (trained on one language only)", "",
              "| Model | Train → test | n test | F1 % | Recall % | FPR % |", "|---|---|---|---|---|---|"]
    for name, runs in xl.items():
        for r in runs:
            a = r["all"]
            lines.append(f"| {name} | {r['train'].upper()} → {r['test'].upper()} | {r['n_test']} | "
                         f"{pct(a['f1'])} | {pct(a['recall'])} | {pct(a['fpr'])} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--encoders", nargs="*", default=list(DEFAULT_ENCODERS), choices=list(ENCODERS))
    parser.add_argument("--no-cv", action="store_true", help="skip grouped cross-validation")
    args = parser.parse_args()

    splits = load()
    rows = [r for part in splits.values() for r in part]
    digest = split_hash([Sample.from_dict(r) for r in rows])
    fixed, cv, xl = {}, {}, {}

    factories = {"tfidf_svm": svm_factory}
    encoders = {}
    for short in args.encoders:
        enc = encoders[short] = make_encoder(short)
        factories[f"emb_{short}"] = lambda enc=enc: EmbeddingDetector(enc)

    for name, make in factories.items():
        started = time.perf_counter()
        if name != "tfidf_svm":
            print(f"{name}: encoding {len(rows)} texts (cached after the first run) ...", flush=True)
            encoders[name[4:]].encode(texts(rows))
            encoders[name[4:]].save_cache()
        fixed[name] = run_fixed(make, splits)
        r = fixed[name]
        print(f"{name:14s} fixed split: F1 {r['f1']:.3f}  P {r['precision']:.3f}  R {r['recall']:.3f}  "
              f"FPR {r['fpr']:.3f}", flush=True)
        if not args.no_cv:
            cv[name] = grouped_cv(rows, make)
            print(f"{name:14s} grouped CV F1 per fold", [round(x["all"]["f1"], 3) for x in cv[name]],
                  flush=True)
        xl[name] = cross_lingual(make, splits)
        print(f"{name:14s} EN→TR F1 {xl[name][0]['all']['f1']:.3f}   TR→EN F1 {xl[name][1]['all']['f1']:.3f}"
              f"   ({time.perf_counter() - started:.0f} s)", flush=True)

    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = RESULTS / f"{stamp}_embeddings.json"
    out.write_text(json.dumps({"split_hash": digest, "encoders": {k: ENCODERS[k][0] for k in encoders},
                               "fixed": fixed, "grouped_cv": cv, "cross_lingual": xl}, indent=1),
                   encoding="utf-8")
    text = report(fixed, cv, xl, digest, splits)
    SUMMARY.write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"-> {out}\n-> {SUMMARY}")


if __name__ == "__main__":
    main()
