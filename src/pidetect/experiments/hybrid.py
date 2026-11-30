"""TF-IDF + SVM and a multilingual embedding model combined: fusion and cascade (D-010).

    python -m pidetect.experiments.hybrid                  # with MiniLM (cache from embeddings.py)
    python -m pidetect.experiments.hybrid --encoder e5-small

Needs ``requirements-embed.txt``. With the embedding cache filled by
``pidetect.experiments.embeddings`` the run takes a few minutes; otherwise texts are encoded first.

Same protocol as the other experiments: grouped 7-fold cross-validation (headline), the fixed
split (slices, McNemar, latency) and cross-lingual transfer.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from pidetect.data.schema import Sample
from pidetect.data.split import split_hash
from pidetect.eval.metrics import bootstrap_f1, choose_threshold, mcnemar
from pidetect.experiments.baselines import load
from pidetect.experiments.validation import _get, _ms, fold_ids, slice_metrics
from pidetect.models.classic import TfidfDetector
from pidetect.models.embedding import EmbeddingDetector, make_encoder
from pidetect.models.hybrid import HybridDetector

RESULTS = Path("experiments/results")
SUMMARY = Path("docs/results/hybrid.md")
VARIANTS = ("tfidf_svm", "embedding", "fusion", "cascade", "cascade_15")
BUDGET = 0.15  # cascade_15: at most 15 % of inputs go to the slow model (D-013)


def texts(rows):
    return [r["text"] for r in rows]


def labels(rows):
    return np.array([r["label"] for r in rows])


def evaluate_all(encoder, train, val, test) -> dict:
    """Fit once, return predictions of the four variants on `test` plus hybrid settings."""
    hybrid = HybridDetector(TfidfDetector("svm", seed=42), EmbeddingDetector(encoder))
    hybrid.fit(texts(train), labels(train), val_texts=texts(val), val_labels=labels(val))
    yv = labels(val)
    preds = {}
    for name, model in (("tfidf_svm", hybrid.fast), ("embedding", hybrid.slow)):
        t = choose_threshold(yv, model.score(texts(val)))
        preds[name] = (model.score(texts(test)) >= t).astype(int)
    preds["fusion"] = (hybrid.score(texts(test)) >= hybrid.threshold).astype(int)
    preds["cascade"], escalated = hybrid.cascade(texts(test))
    margin_15 = hybrid.margin_for(BUDGET)
    preds["cascade_15"], escalated_15 = hybrid.cascade(texts(test), margin=margin_15)
    return {"preds": preds, "escalated": float(escalated.mean()), "w": hybrid.w,
            "margin": hybrid.margin, "threshold": hybrid.threshold, "model": hybrid,
            "escalated_15": float(escalated_15.mean()), "margin_15": margin_15}


def metrics_of(rows, preds: dict) -> dict:
    # predictions are 0/1, so a threshold of 0.5 turns them back into themselves
    return {name: slice_metrics(rows, p.astype(float), 0.5) for name, p in preds.items()}


def per_text_ms(fn, sample: list[str]) -> float:
    fn(sample[:3])
    times = []
    for t in sample:
        start = time.perf_counter()
        fn([t])
        times.append((time.perf_counter() - start) * 1000)
    return statistics.fmean(times)


# --- the three protocols -------------------------------------------------------------------

def run_cv(encoder, rows) -> dict:
    folds = fold_ids(rows)
    runs = {v: [] for v in VARIANTS}
    escalated, escalated_15, weights = [], [], []
    for k in range(7):
        v = (k + 1) % 7
        test = [r for r, f in zip(rows, folds, strict=True) if f == k]
        val = [r for r, f in zip(rows, folds, strict=True) if f == v]
        train = [r for r, f in zip(rows, folds, strict=True) if f not in (k, v)]
        out = evaluate_all(encoder, train, val, test)
        for name, m in metrics_of(test, out["preds"]).items():
            runs[name].append({"fold": k, **m})
        escalated.append(out["escalated"])
        escalated_15.append(out["escalated_15"])
        weights.append(out["w"])
        print(f"  fold {k}: F1 svm {runs['tfidf_svm'][-1]['all']['f1']:.3f}  "
              f"fusion {runs['fusion'][-1]['all']['f1']:.3f}  cascade {runs['cascade'][-1]['all']['f1']:.3f}"
              f"  (w={out['w']}, escalated {out['escalated']:.0%})", flush=True)
    return {"runs": runs, "escalated": escalated, "escalated_15": escalated_15, "weights": weights}


def run_fixed(encoder, splits) -> dict:
    out = evaluate_all(encoder, splits["train"], splits["val"], splits["test"])
    test = splits["test"]
    y = labels(test)
    m = metrics_of(test, out["preds"])
    hybrid = out["model"]
    sample = texts(test)[:100]
    with encoder.no_cache():
        t_fast = per_text_ms(hybrid.fast.score, sample)
        t_slow = per_text_ms(hybrid.slow.score, sample)
        t_fusion = per_text_ms(hybrid.score, sample)
        t_cascade = per_text_ms(hybrid.cascade, sample)
        t_cascade_15 = per_text_ms(lambda t: hybrid.cascade(t, margin=out["margin_15"]), sample)
    return {
        "metrics": m,
        "f1_ci95": {n: bootstrap_f1(y, p) for n, p in out["preds"].items()},
        "mcnemar_vs_svm": {n: mcnemar(y, p, out["preds"]["tfidf_svm"])
                           for n, p in out["preds"].items() if n != "tfidf_svm"},
        "latency_ms": {"tfidf_svm": t_fast, "embedding": t_slow, "fusion": t_fusion,
                       "cascade": t_cascade, "cascade_15": t_cascade_15},
        "escalated": out["escalated"], "w": out["w"], "margin": out["margin"],
        "escalated_15": out["escalated_15"], "margin_15": out["margin_15"],
        "threshold": out["threshold"],
        "predictions": {n: p.tolist() for n, p in out["preds"].items()},
    }


def run_cross_lingual(encoder, splits) -> list[dict]:
    res = []
    for src, dst in (("en", "tr"), ("tr", "en")):
        tr = [r for r in splits["train"] if r["language"] == src]
        va = [r for r in splits["val"] if r["language"] == src]
        te = [r for r in splits["test"] if r["language"] == dst]
        out = evaluate_all(encoder, tr, va, te)
        res.append({"train": src, "test": dst, "n_test": len(te), "escalated": out["escalated"],
                    "escalated_15": out["escalated_15"],
                    **{n: mm["all"] for n, mm in metrics_of(te, out["preds"]).items()}})
    return res


# --- report -----------------------------------------------------------------------------------

def pct(x) -> str:
    return "–" if x is None or x != x else f"{100 * x:.1f}"


def report(encoder_name: str, cv: dict, fixed: dict, xl: list[dict], digest: str) -> str:
    lines = [
        "# Hybrid detector: TF-IDF + SVM with a multilingual embedding model",
        "",
        f"Embedding model: `{encoder_name}`. Fusion = weighted average of Platt-calibrated "
        f"probabilities; cascade = the SVM decides alone when its probability is more than a margin "
        f"away from the threshold, the rest goes to fusion. Weight, threshold and margin are set on "
        f"validation data. Split hash `{digest}`.",
        "",
        "## 1. Grouped 7-fold cross-validation",
        "",
        "| Variant | F1 % | F1 TR % | F1 EN % | Recall indirect % | FPR % | FPR hard negatives % |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, runs in cv["runs"].items():
        lines.append(
            f"| {name} | {_ms([_get(r, 'all', 'f1') for r in runs])} | "
            f"{_ms([_get(r, 'tr', 'f1') for r in runs])} | {_ms([_get(r, 'en', 'f1') for r in runs])} | "
            f"{_ms([_get(r, 'indirect', 'recall') for r in runs])} | "
            f"{_ms([_get(r, 'all', 'fpr') for r in runs])} | "
            f"{_ms([_get(r, 'hard_negative', 'fpr') for r in runs])} |")
    lines += ["", f"Fusion weight of the SVM per fold: {cv['weights']} · texts escalated by the "
                  f"cascade: {_ms(cv['escalated'])} %, by cascade_15 (budget {BUDGET:.0%}): "
                  f"{_ms(cv['escalated_15'])} %.", ""]

    lat = fixed["latency_ms"]
    lines += ["## 2. Fixed split", "",
              "| Variant | F1 % (95 % CI) | Precision % | Recall % | FPR % | Mean latency ms (CPU) |",
              "|---|---|---|---|---|---|"]
    for name, m in fixed["metrics"].items():
        a = m["all"]
        lo, hi = fixed["f1_ci95"][name]
        lines.append(f"| {name} | {pct(a['f1'])} ({pct(lo)}–{pct(hi)}) | {pct(a['precision'])} | "
                     f"{pct(a['recall'])} | {pct(a['fpr'])} | {lat[name]:.1f} |")
    lines += ["", f"Weight w = {fixed['w']}, threshold T = {fixed['threshold']:.3f}, cascade margin "
                  f"± {fixed['margin']:.3f}, escalated {100 * fixed['escalated']:.1f} % of the test texts; "
                  f"cascade_15 margin ± {fixed['margin_15']:.3f}, escalated "
                  f"{100 * fixed['escalated_15']:.1f} %.", ""]
    for name, t in fixed["mcnemar_vs_svm"].items():
        verdict = "significant" if t["p"] < 0.05 else "not significant"
        lines.append(f"- McNemar {name} vs tfidf_svm: only {name} right {t['b']}, only SVM right "
                     f"{t['c']}, p = {t['p']:.3f} ({verdict}).")

    lines += ["", "## 3. Cross-lingual transfer", "",
              "| Train → test | " + " | ".join(f"F1 {v} %" for v in VARIANTS) + " | escalated % |",
              "|---|" + "---|" * (len(VARIANTS) + 1)]
    for r in xl:
        lines.append(f"| {r['train'].upper()} → {r['test'].upper()} | "
                     + " | ".join(pct(r[v]["f1"]) for v in VARIANTS)
                     + f" | {pct(r['escalated'])} / {pct(r['escalated_15'])} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--encoder", default="minilm")
    args = parser.parse_args()

    splits = load()
    rows = [r for part in splits.values() for r in part]
    digest = split_hash([Sample.from_dict(r) for r in rows])
    encoder = make_encoder(args.encoder)
    print(f"encoding {len(rows)} texts with {encoder.model_name} (cached after the first run) ...",
          flush=True)
    encoder.encode(texts(rows))
    encoder.save_cache()

    print("grouped 7-fold cross-validation", flush=True)
    cv = run_cv(encoder, rows)
    print("fixed split + latency", flush=True)
    fixed = run_fixed(encoder, splits)
    print("cross-lingual transfer", flush=True)
    xl = run_cross_lingual(encoder, splits)

    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = RESULTS / f"{stamp}_hybrid.json"
    out.write_text(json.dumps({"split_hash": digest, "encoder": encoder.model_name, "grouped_cv": cv,
                               "fixed": fixed, "cross_lingual": xl}, indent=1, default=float),
                   encoding="utf-8")
    text = report(encoder.model_name, cv, fixed, xl, digest)
    SUMMARY.write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"-> {out}\n-> {SUMMARY}")


if __name__ == "__main__":
    main()
