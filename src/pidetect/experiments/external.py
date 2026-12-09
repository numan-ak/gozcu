"""How do existing prompt-injection detectors do on our test set, especially in Turkish? (D-021)

    python -m pidetect.experiments.external                       # service must be running on :8000
    python -m pidetect.experiments.external --models protectai    # a subset (substring match)
    python -m pidetect.experiments.external --local models/service  # Gözcü in-process (e.g. on Colab)

Compares the deployed service (Gözcü, `--service`) with open detectors published on Hugging Face:

* ProtectAI DeBERTa-v3 prompt-injection v2 (`protectai/deberta-v3-base-prompt-injection-v2`),
* Meta Llama Prompt Guard 2, 86M (multilingual) and 22M (`meta-llama/Llama-Prompt-Guard-2-*`),
  gated: accept the licence on the model page and log in once with `hf auth login` (the token
  stays on this computer); skipped with a note when not accessible,
* deepset DeBERTa-v3 injection (`deepset/deberta-v3-base-injection`).

Every model sees the raw text as an agent's tool would return it. Long texts are cut into
512-token windows (stride 64) and the highest window score is kept, as the Prompt Guard model
card recommends. Each external model is reported twice: **out of the box** (its own 0.5 decision
point) and **calibrated** (threshold chosen on our validation split with FPR ≤ 5 %, the rule Gözcü's
threshold was chosen with, D-011), so the comparison is not lost to a badly placed threshold.
Gözcü uses its deployed threshold.

Reported on the fixed test split: F1, precision, recall, FPR, FPR on hard negatives, Turkish and
English F1, recall on indirect attacks, ROC AUC, CPU time per text; plus recall and FPR on the ten
unseen templates; exact McNemar test of every model against Gözcü on the test split.

Needs requirements-embed.txt and `pip install transformers sentencepiece` (DeBERTa tokenizer).
Writes experiments/results/<stamp>_external.json and docs/results/external.md.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from pidetect.data.unseen import unseen_samples
from pidetect.eval.metrics import choose_threshold, rates
from pidetect.experiments.baselines import load

RESULTS = Path("experiments/results")
SUMMARY = Path("docs/results/external.md")
MODELS = {
    "protectai/deberta-v3-base-prompt-injection-v2": "ProtectAI DeBERTa-v3 v2",
    "meta-llama/Llama-Prompt-Guard-2-86M": "Meta Prompt Guard 2 (86M)",
    "meta-llama/Llama-Prompt-Guard-2-22M": "Meta Prompt Guard 2 (22M)",
    "deepset/deberta-v3-base-injection": "deepset DeBERTa-v3",
}
BENIGN_LABELS = {"safe", "legit", "benign", "label_0", "0"}
Scorer = Callable[[list[str]], np.ndarray]


def benign_ids(id2label: dict) -> list[int]:
    """Indices of the classes that mean 'no attack'; the attack score is one minus their mass."""
    ids = [int(i) for i, name in id2label.items() if str(name).strip().lower() in BENIGN_LABELS]
    if not ids:
        raise ValueError(f"cannot tell the benign class from labels {id2label}")
    return ids


def hf_scorer(model_id: str, batch: int = 16, max_length: int = 512, stride: int = 64) -> Scorer:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForSequenceClassification.from_pretrained(model_id).eval()
    benign = benign_ids(model.config.id2label)

    def score(texts: list[str]) -> np.ndarray:
        out = np.zeros(len(texts))
        with torch.inference_mode():
            for start in range(0, len(texts), batch):
                part = texts[start:start + batch]
                enc = tok(part, truncation=True, max_length=max_length, stride=stride, padding=True,
                          return_overflowing_tokens=True, return_tensors="pt")
                owner = enc.pop("overflow_to_sample_mapping").tolist()
                enc.pop("offset_mapping", None)
                probs = torch.softmax(model(**enc).logits.float(), dim=-1)
                attack = 1 - probs[:, benign].sum(dim=-1)
                for row, value in zip(owner, attack.tolist(), strict=True):
                    out[start + row] = max(out[start + row], value)
        return out
    return score


def exact_mcnemar(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value for b vs c discordant pairs (binomial, p = 0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def local_scorer(model_dir: Path) -> tuple[Scorer, float, str]:
    """The service model without the service: normaliser + cascade, as service.model does. If the
    bundled encoder folder is missing (e.g. on Colab), the same MiniLM is loaded by name."""
    from pidetect.data.perturb import normalise
    from pidetect.models.base import Detector
    det = Detector.load(model_dir / "detector.joblib")
    meta = json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))
    enc = det.slow.encoder
    enc.model_name = str(model_dir / "encoder") if (model_dir / "encoder").exists() else meta["encoder"]
    enc.cache_dir, enc.use_cache = None, False

    def score(texts: list[str]) -> np.ndarray:
        scores, _ = det.cascade_scores([normalise(t) for t in texts])
        return np.asarray(scores, dtype=float)
    return score, float(det.threshold), meta["model_version"]


def service_scorer(base: str) -> tuple[Scorer, float, str]:
    from pidetect.experiments.performance import http_get, http_post
    post, health = http_post(base), http_get(base, "/health")

    def score(texts: list[str]) -> np.ndarray:
        res = []
        for i in range(0, len(texts), 32):
            res += post("/detect/batch", {"items": [{"text": t} for t in texts[i:i + 32]]})["results"]
        return np.array([r["score"] for r in res])
    return score, float(health["threshold"]), health.get("model_version", "service")


def latency(score: Scorer, texts: list[str], n: int = 60) -> float:
    score(texts[:3])
    times = []
    for t in texts[:n]:
        start = time.perf_counter()
        score([t])
        times.append((time.perf_counter() - start) * 1000)
    return float(np.mean(times))


def metrics(rows: list[dict], scores: np.ndarray, threshold: float) -> dict:
    y = np.array([r["label"] for r in rows])
    pred = (scores >= threshold).astype(int)
    pick = lambda f: [i for i, r in enumerate(rows) if f(r)]  # noqa: E731
    hard, tr, en = pick(lambda r: r["source"] == "hard_negative"), pick(lambda r: r["language"] == "tr"), \
        pick(lambda r: r["language"] == "en")
    indirect = pick(lambda r: r["label"] == 1 and r.get("vector") == "indirect")
    out = {**rates(y, pred), "threshold": threshold,
           "auc": float(roc_auc_score(y, scores)) if len(set(y)) == 2 else None,
           "fpr_hard": float(pred[hard].mean()) if hard else None,
           "f1_tr": rates(y[tr], pred[tr])["f1"] if tr else None,
           "f1_en": rates(y[en], pred[en])["f1"] if en else None,
           "recall_indirect": float(pred[indirect].mean()) if indirect else None}
    return out


def evaluate(name: str, score: Scorer, splits: dict, unseen: list[dict], threshold: float | None) -> dict:
    """threshold None: external model, reported out of the box (0.5) and calibrated on validation."""
    test, val = splits["test"], splits["val"]
    s_test = score([r["text"] for r in test])
    s_unseen = score([r["text"] for r in unseen])
    res = {"name": name, "scores": s_test.tolist(), "ms": latency(score, [r["text"] for r in test])}
    if threshold is None:
        s_val = score([r["text"] for r in val])
        cal = choose_threshold(np.array([r["label"] for r in val]), s_val)
        res["default"] = {**metrics(test, s_test, 0.5), "unseen": metrics(unseen, s_unseen, 0.5)}
        res["calibrated"] = {**metrics(test, s_test, cal), "unseen": metrics(unseen, s_unseen, cal)}
    else:
        res["default"] = res["calibrated"] = {**metrics(test, s_test, threshold),
                                               "unseen": metrics(unseen, s_unseen, threshold)}
    return res


def paired(test: list[dict], ours: dict, other: dict, which: str) -> dict:
    y = np.array([r["label"] for r in test])
    a = (np.array(ours["scores"]) >= ours["default"]["threshold"]) == y
    b = (np.array(other["scores"]) >= other[which]["threshold"]) == y
    only_ours, only_other = int((a & ~b).sum()), int((~a & b).sum())
    return {"only_gozcu": only_ours, "only_other": only_other, "p": exact_mcnemar(only_ours, only_other)}


def pct(x) -> str:
    return "–" if x is None else f"{100 * x:.1f}"


def markdown(results: list[dict], test: list[dict], skipped: dict, stamp: str) -> str:
    ours = results[0]
    lines = [
        "# Gözcü and existing prompt-injection detectors (D-021)", "",
        f"Fixed test split ({len(test)} texts, {sum(r['language'] == 'tr' for r in test)} Turkish), "
        "raw text as the agent's tool returns it, 512-token windows for the transformer models. "
        "*Out of the box*: the model's own decision point (0.5). *Calibrated*: threshold chosen on our "
        "validation split with FPR ≤ 5 %, as for Gözcü. Generated by `python -m pidetect.experiments.external` "
        f"({stamp}).", "",
        "| Detector | Setting | F1 % | Turkish F1 % | English F1 % | Recall % | Indirect recall % | FPR % | "
        "Hard-negative FPR % | AUC | ms / text (CPU) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        settings = [("deployed", r["default"])] if r is ours else [("out of the box", r["default"]),
                                                                 ("calibrated", r["calibrated"])]
        for label, m in settings:
            name = f"**{r['name']}**" if r is ours else r["name"]
            lines.append(f"| {name} | {label} | {pct(m['f1'])} | {pct(m['f1_tr'])} | {pct(m['f1_en'])} | "
                         f"{pct(m['recall'])} | {pct(m['recall_indirect'])} | {pct(m['fpr'])} | {pct(m['fpr_hard'])} | "
                         f"{'–' if m['auc'] is None else f'{m['auc']:.3f}'} | {r['ms']:.0f} |")
    lines += ["", "## Ten templates no model has seen", "",
              "| Detector | Setting | Recall % | FPR % |", "|---|---|---|---|"]
    for r in results:
        for label, key in ([("deployed", "default")] if r is ours else [("out of the box", "default"),
                                                                       ("calibrated", "calibrated")]):
            u = r[key]["unseen"]
            lines.append(f"| {r['name']} | {label} | {pct(u['recall'])} | {pct(u['fpr'])} |")
    lines += ["", "## Paired comparison with Gözcü (test split, exact McNemar)", "",
              "| Detector | Setting | Right only for Gözcü | Right only for the other | p |", "|---|---|---|---|---|"]
    for r in results[1:]:
        for label, key in (("out of the box", "default"), ("calibrated", "calibrated")):
            c = paired(test, ours, r, key)
            lines.append(f"| {r['name']} | {label} | {c['only_gozcu']} | {c['only_other']} | {c['p']:.2g} |")
    if skipped:
        lines += ["", "Not run: " + "; ".join(f"{k} ({v})" for k, v in skipped.items()) + "."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--service", default="http://127.0.0.1:8000")
    ap.add_argument("--local", type=Path, help="score Gözcü in-process from this model folder instead of the service")
    ap.add_argument("--models", nargs="*", help="substrings of the model ids to run (default: all)")
    args = ap.parse_args()
    splits = load()
    unseen = [{"text": s.text, "label": s.label, "language": s.language, "source": "unseen", "vector": "indirect"}
              for s in unseen_samples()]
    score, threshold, version = local_scorer(args.local) if args.local else service_scorer(args.service.rstrip("/"))
    print(f"Gözcü {version} ...", flush=True)
    results = [evaluate(f"Gözcü ({version})", score, splits, unseen, threshold)]
    skipped = {}
    for model_id, name in MODELS.items():
        if args.models and not any(m.lower() in model_id.lower() for m in args.models):
            continue
        print(f"{name} ...", flush=True)
        try:
            results.append(evaluate(name, hf_scorer(model_id), splits, unseen, None))
        except Exception as exc:  # gated model without access, no network, missing tokenizer package
            skipped[name] = f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}"
            print(f"  skipped: {skipped[name]}", flush=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{stamp}_external.json").write_text(json.dumps(
        {"results": [{k: v for k, v in r.items() if k != "scores"} for r in results], "skipped": skipped},
        indent=1), encoding="utf-8")
    SUMMARY.write_text(markdown(results, splits["test"], skipped, stamp), encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    print(SUMMARY.read_text(encoding="utf-8"))
    print(f"-> {SUMMARY}")


if __name__ == "__main__":
    main()
