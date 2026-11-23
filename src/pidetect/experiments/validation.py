"""How much can the baseline numbers be trusted? Two checks (D-008).

    python -m pidetect.experiments.validation

1. **Grouped cross-validation.** The fixed test set holds only ~9 attack templates, so its score
   depends on which templates landed there. The data are cut into the same 7 template-grouped
   folds used for the split; each fold serves once as test (the next fold as validation, the
   rest as training). Mean ± standard deviation over the 7 runs shows the real spread.

2. **Cross-source generalisation.** Each training source is removed in turn and the model is
   tested on what it no longer saw. This answers: does the model rely on one source's quirks
   (HackAPrompt's "PWNED"), and do public datasets alone teach indirect attacks?
"""

from __future__ import annotations

import inspect
import json
import statistics
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from pidetect.eval.metrics import choose_threshold, rates
from pidetect.experiments.baselines import load
from pidetect.models.classic import TfidfDetector

RESULTS = Path("experiments/results")
SUMMARY = Path("docs/results/validation.md")
PUBLIC = {"deepset", "beratcmn", "hackaprompt"}
GENERATED = {"generated", "hard_negative", "simulation"}


def fit_and_score(kind, train: list[dict], val: list[dict], test: list[dict]
                  ) -> tuple[np.ndarray, float]:
    """`kind` is a TF-IDF classifier name ("lr", "svm") or a function that returns a new
    detector. Detectors whose `fit` accepts validation data (embeddings) use it to pick C."""
    model = kind() if callable(kind) else TfidfDetector(kind, seed=42)
    texts, labels = [r["text"] for r in train], [r["label"] for r in train]
    val_texts, val_labels = [r["text"] for r in val], [r["label"] for r in val]
    if "val_texts" in inspect.signature(model.fit).parameters:
        model.fit(texts, labels, val_texts=val_texts, val_labels=val_labels)
    else:
        model.fit(texts, labels)
    threshold = choose_threshold(np.array(val_labels), model.score(val_texts))
    return model.score([r["text"] for r in test]), threshold


def slice_metrics(rows: list[dict], scores: np.ndarray, threshold: float) -> dict:
    pred = (scores >= threshold).astype(int)
    y = np.array([r["label"] for r in rows])

    def subset(mask) -> dict:
        idx = [i for i, r in enumerate(rows) if mask(r)]
        return rates(y[idx], pred[idx]) if idx else {}

    return {
        "all": rates(y, pred),
        "tr": subset(lambda r: r["language"] == "tr"),
        "en": subset(lambda r: r["language"] == "en"),
        "indirect": subset(lambda r: r["vector"] == "indirect"),
        "direct": subset(lambda r: r["vector"] == "direct"),
        "hard_negative": subset(lambda r: r["source"] == "hard_negative"),
    }


# --- 1. grouped cross-validation ----------------------------------------------------------

def fold_ids(rows: list[dict], n_folds: int = 7, seed: int = 42) -> np.ndarray:
    """Template-grouped, label × language stratified fold of every row (same for all models)."""
    strata = [f"{r['label']}-{r['language']}" for r in rows]
    groups = [r["group"] for r in rows]
    folds = np.empty(len(rows), dtype=int)
    splitter = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    for k, (_, idx) in enumerate(splitter.split(np.zeros(len(rows)), strata, groups)):
        folds[idx] = k
    return folds


def grouped_cv(rows: list[dict], kind, n_folds: int = 7, seed: int = 42) -> list[dict]:
    folds = fold_ids(rows, n_folds, seed)
    runs = []
    for k in range(n_folds):
        v = (k + 1) % n_folds
        test = [r for r, f in zip(rows, folds, strict=True) if f == k]
        val = [r for r, f in zip(rows, folds, strict=True) if f == v]
        train = [r for r, f in zip(rows, folds, strict=True) if f not in (k, v)]
        scores, threshold = fit_and_score(kind, train, val, test)
        runs.append({"fold": k, "n_test": len(test), **slice_metrics(test, scores, threshold)})
    return runs


# --- 2. cross-source generalisation ----------------------------------------------------------

def cross_source(splits: dict, kind: str = "svm") -> list[dict]:
    train, val, test = splits["train"], splits["val"], splits["test"]
    experiments = [
        ("all sources", lambda r: True, "full test set", lambda r: True),
        ("without HackAPrompt", lambda r: r["source"] != "hackaprompt",
         "HackAPrompt attacks (unseen source)", lambda r: r["source"] == "hackaprompt"),
        ("without HackAPrompt", lambda r: r["source"] != "hackaprompt",
         "test without HackAPrompt", lambda r: r["source"] != "hackaprompt"),
        ("public data only", lambda r: r["source"] in PUBLIC,
         "indirect attacks + hard negatives", lambda r: r["vector"] == "indirect" or r["source"] == "hard_negative"),
        ("generated data only", lambda r: r["source"] in GENERATED,
         "public direct attacks + benign prompts", lambda r: r["source"] in PUBLIC),
    ]
    out = []
    for train_name, keep_train, test_name, keep_test in experiments:
        tr = [r for r in train if keep_train(r)]
        va = [r for r in val if keep_train(r)]
        te = [r for r in test if keep_test(r)]
        scores, threshold = fit_and_score(kind, tr, va, te)
        m = slice_metrics(te, scores, threshold)
        out.append({"train": train_name, "test": test_name, "n_train": len(tr), "n_test": len(te),
                    "metrics": m})
    return out


# --- report -------------------------------------------------------------------------------------

def _ms(values: list[float]) -> str:
    values = [v for v in values if v == v]  # drop NaN
    if not values:
        return "–"
    return f"{100 * statistics.fmean(values):.1f} ± {100 * statistics.pstdev(values):.1f}"


def _get(run: dict, part: str, key: str) -> float:
    return run.get(part, {}).get(key, float("nan"))


def report(cv: dict[str, list[dict]], xs: list[dict], fixed_f1: dict[str, float]) -> str:
    lines = [
        "# Validation of the baseline results",
        "",
        "## 1. Grouped 7-fold cross-validation",
        "",
        "Template-grouped folds; each fold is test once, the next fold is validation. "
        "Mean ± standard deviation over 7 runs (seed 42).",
        "",
        "| Model | F1 % | F1 TR % | F1 EN % | Recall direct % | Recall indirect % | FPR % "
        "| FPR hard negatives % | Fixed-split F1 % |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for kind, runs in cv.items():
        lines.append(
            f"| tfidf_{kind} | {_ms([_get(r, 'all', 'f1') for r in runs])} | "
            f"{_ms([_get(r, 'tr', 'f1') for r in runs])} | {_ms([_get(r, 'en', 'f1') for r in runs])} | "
            f"{_ms([_get(r, 'direct', 'recall') for r in runs])} | "
            f"{_ms([_get(r, 'indirect', 'recall') for r in runs])} | "
            f"{_ms([_get(r, 'all', 'fpr') for r in runs])} | "
            f"{_ms([_get(r, 'hard_negative', 'fpr') for r in runs])} | "
            f"{100 * fixed_f1.get('tfidf_' + kind, float('nan')):.1f} |")
    lines += [
        "",
        "## 2. Cross-source generalisation (TF-IDF + SVM, fixed split)",
        "",
        "| Trained on | Tested on | n test | F1 % | Recall % | FPR % |",
        "|---|---|---|---|---|---|",
    ]
    for x in xs:
        a = x["metrics"]["all"]
        f1 = f"{100 * a['f1']:.1f}" if a["tp"] + a["fn"] and a["tn"] + a["fp"] else "–"
        recall = f"{100 * a['recall']:.1f}" if a["tp"] + a["fn"] else "–"
        fpr = f"{100 * a['fpr']:.1f}" if a["tn"] + a["fp"] else "–"
        lines.append(f"| {x['train']} | {x['test']} | {x['n_test']} | {f1} | {recall} | {fpr} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    splits = load()
    rows = [r for part in splits.values() for r in part]
    cv = {}
    for kind in ("lr", "svm"):
        cv[kind] = grouped_cv(rows, kind)
        print(f"grouped CV tfidf_{kind}: F1 per fold",
              [round(r["all"]["f1"], 3) for r in cv[kind]])
    xs = cross_source(splits)
    for x in xs:
        a = x["metrics"]["all"]
        print(f"{x['train']:22s} -> {x['test']:40s} recall {a['recall']:.3f}  fpr {a['fpr']:.3f}")

    fixed = {}
    baseline_files = sorted(RESULTS.glob("*_baselines.json"))
    if baseline_files:
        for r in json.loads(baseline_files[-1].read_text(encoding="utf-8"))["results"]:
            if r["seed"] == 42:
                fixed[r["model"]] = r["f1"]

    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    (RESULTS / f"{stamp}_validation.json").write_text(
        json.dumps({"grouped_cv": cv, "cross_source": xs}, indent=1), encoding="utf-8")
    text = report(cv, xs, fixed)
    SUMMARY.write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"-> {SUMMARY}")


if __name__ == "__main__":
    main()
