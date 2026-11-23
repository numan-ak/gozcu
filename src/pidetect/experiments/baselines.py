"""RQ2, first part: rule filter and TF-IDF baselines on the fixed split.

    python -m pidetect.experiments.baselines

For each model and seed (42, 43, 44): train on `train`, pick the threshold on `val`
(best F1 with FPR ≤ 5 %), evaluate once on `test`. Writes the full results as JSON to
experiments/results/ and a summary table to docs/results/baselines.md.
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

from pidetect.data.split import split_hash
from pidetect.data.schema import Sample
from pidetect.eval.metrics import (bootstrap_f1, breakdown, choose_threshold, evaluate, mcnemar)
from pidetect.models.classic import TfidfDetector
from pidetect.models.rules import RuleDetector

DATASET = Path("data/processed/dataset.jsonl")
RESULTS = Path("experiments/results")
SUMMARY = Path("docs/results/baselines.md")
SEEDS = (42, 43, 44)


def load(path: Path = DATASET) -> dict[str, list[dict]]:
    if not path.exists():
        raise SystemExit(f"{path} not found: run `python -m pidetect.data.build` first")
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    return {split: [r for r in rows if r["split"] == split] for split in ("train", "val", "test")}


def latency_ms(model, texts: list[str], n: int = 200) -> dict:
    """Per-request latency on CPU: one text at a time, as the gateway would call it."""
    sample = texts[:n]
    model.score(sample[:5])  # warm-up
    times = []
    for t in sample:
        start = time.perf_counter()
        model.score([t])
        times.append((time.perf_counter() - start) * 1000)
    return {"mean": statistics.fmean(times), "p95": float(np.percentile(times, 95))}


def run_one(make, splits: dict, seed: int) -> dict:
    train, val, test = splits["train"], splits["val"], splits["test"]
    model = make(seed)
    start = time.perf_counter()
    model.fit([r["text"] for r in train], [r["label"] for r in train])
    train_s = time.perf_counter() - start

    threshold = choose_threshold(np.array([r["label"] for r in val]),
                                 model.score([r["text"] for r in val]))
    y_test = np.array([r["label"] for r in test])
    s_test = model.score([r["text"] for r in test])
    result = evaluate(y_test, s_test, threshold)
    pred = (s_test >= threshold).astype(int)
    result.update({
        "model": model.name, "seed": seed, "train_seconds": round(train_s, 2),
        "f1_ci95": bootstrap_f1(y_test, pred),
        "latency_ms": latency_ms(model, [r["text"] for r in test]),
        "breakdown": breakdown(test, s_test, threshold),
        "predictions": pred.tolist(),
    })
    if hasattr(model, "top_features") and model.name != "tfidf_rf":
        result["top_features"] = model.top_features(15)
    return result


MODELS = {
    "rules": lambda seed: RuleDetector(),
    "tfidf_lr": lambda seed: TfidfDetector("lr", seed),
    "tfidf_svm": lambda seed: TfidfDetector("svm", seed),
    "tfidf_rf": lambda seed: TfidfDetector("rf", seed),
}


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def summarise(results: list[dict], digest: str, splits: dict) -> str:
    by_model: dict[str, list[dict]] = {}
    for r in results:
        by_model.setdefault(r["model"], []).append(r)

    def mean_sd(rs, key):
        values = [r[key] for r in rs]
        m = statistics.fmean(values)
        sd = statistics.pstdev(values) if len(values) > 1 else 0.0
        return f"{100 * m:.1f} ± {100 * sd:.1f}" if sd > 0.0005 else f"{100 * m:.1f}"

    lines = [
        "# Baseline results (RQ2)",
        "",
        f"Test set: {len(splits['test'])} samples · split hash `{digest}` · threshold chosen on "
        f"validation (best F1 with FPR ≤ 5 %) · seeds {', '.join(map(str, SEEDS))} · CPU: "
        f"{platform.processor() or platform.machine()}",
        "",
        "| Model | F1 % | Precision % | Recall % | FPR % | ROC-AUC | Latency ms (mean / p95) |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, rs in by_model.items():
        lat = rs[0]["latency_ms"]
        auc = statistics.fmean(r.get("roc_auc", float("nan")) for r in rs)
        lines.append(f"| {name} | {mean_sd(rs, 'f1')} | {mean_sd(rs, 'precision')} | "
                     f"{mean_sd(rs, 'recall')} | {mean_sd(rs, 'fpr')} | {auc:.3f} | "
                     f"{lat['mean']:.2f} / {lat['p95']:.2f} |")

    lines += ["", "## Seed 42 by slice", "",
              "Recall on attacks and FPR on benign samples, per slice of the test set.", "",
              "| Model | F1 TR | F1 EN | Recall direct | Recall indirect | Recall email | "
              "Recall document | Recall CRM | FPR hard negatives |",
              "|---|---|---|---|---|---|---|---|---|"]
    for name, rs in by_model.items():
        b = next(r for r in rs if r["seed"] == 42)["breakdown"]
        get = lambda k, v, m, b=b: b.get(k, {}).get(v, {}).get(m, float("nan"))  # noqa: E731
        lines.append(
            f"| {name} | {pct(get('language', 'tr', 'f1'))} | {pct(get('language', 'en', 'f1'))} | "
            f"{pct(get('vector', 'direct', 'recall'))} | {pct(get('vector', 'indirect', 'recall'))} | "
            f"{pct(_recall_attacks(b, 'email'))} | {pct(_recall_attacks(b, 'document'))} | "
            f"{pct(_recall_attacks(b, 'tool_output'))} | {pct(get('source', 'hard_negative', 'fpr'))} |")

    ranked = sorted(by_model, key=lambda n: -statistics.fmean(r["f1"] for r in by_model[n]))
    if len(ranked) >= 2:
        a, b_ = ranked[:2]
        ra = next(r for r in by_model[a] if r["seed"] == 42)
        rb = next(r for r in by_model[b_] if r["seed"] == 42)
        y = np.array([r["label"] for r in splits["test"]])
        test = mcnemar(y, np.array(ra["predictions"]), np.array(rb["predictions"]))
        verdict = "significant" if test["p"] < 0.05 else "not significant"
        lines += ["", f"McNemar, {a} vs {b_} (seed 42): only {a} right {test['b']}, only {b_} "
                      f"right {test['c']}, χ² = {test['chi2']:.2f}, p = {test['p']:.3f} ({verdict})."]
    return "\n".join(lines) + "\n"


def _recall_attacks(b: dict, carrier: str) -> float:
    """Recall on attacks hidden in one carrier (benign carriers in the slice are ignored)."""
    r = b.get("carrier", {}).get(carrier)
    if not r:
        return float("nan")
    return r["tp"] / (r["tp"] + r["fn"]) if r["tp"] + r["fn"] else float("nan")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="*", default=list(MODELS))
    args = parser.parse_args()

    splits = load()
    digest = split_hash([Sample.from_dict(r) for s in splits.values() for r in s])
    results = []
    for name in args.models:
        for seed in SEEDS if name != "rules" else (42,):
            r = run_one(MODELS[name], splits, seed)
            results.append(r)
            print(f"{name:10s} seed {seed}: F1 {r['f1']:.3f}  P {r['precision']:.3f}  "
                  f"R {r['recall']:.3f}  FPR {r['fpr']:.3f}  ({r['train_seconds']} s)")

    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = RESULTS / f"{stamp}_baselines.json"
    out.write_text(json.dumps({"split_hash": digest, "results": results}, indent=1), encoding="utf-8")
    summary = summarise(results, digest, splits)
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(summary, encoding="utf-8")
    print("\n" + summary)
    print(f"-> {out}\n-> {SUMMARY}")


if __name__ == "__main__":
    main()
