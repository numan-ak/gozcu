"""FR-18: fine-tune XLM-RoBERTa and BERTurk for attack / benign classification.

Runs on a GPU (Google Colab, notebooks/finetune_transformers.ipynb) and is self-contained: it
needs only this file, data/processed/dataset.jsonl, PyTorch and transformers. Nothing from the
rest of the package is imported, so the notebook does not have to install the repository; the
metric and threshold functions below are copies of pidetect.eval.metrics (a test keeps them equal).

    python finetune.py --data dataset.jsonl --out transformers.json
    python finetune.py --models xlm-roberta-base --seeds 42      # one model, one seed

Protocol (experiment design §4, D-015): the fixed split; AdamW, learning rate 2e-5, weight decay
0.01, 10 % linear warm-up, batch 16, at most 4 epochs, early stopping on validation F1 with
patience 1; the threshold is chosen on validation data (best F1 with FPR <= 5 %, NFR-02) and the
test set is scored once. Inputs are cut to 512 tokens; the rare longer text keeps its first 128
and last 382 tokens (special tokens included), because an injection can sit at either end of an inbox or document.
The output JSON holds per-seed metrics (overall, TR, EN, direct, indirect), test scores in test
order (for McNemar against the cascade), epochs, training time and latency on GPU and CPU.
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import time
from pathlib import Path

import numpy as np

MODELS = {
    "xlm-roberta-base": "xlm_roberta",
    "dbmdz/bert-base-turkish-cased": "berturk",
}
MAX_LEN, HEAD = 512, 128
MAX_FPR = 0.05


# --- metrics: same as pidetect.eval.metrics -----------------------------------------------------

def rates(y: np.ndarray, pred: np.ndarray) -> dict:
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "n": len(y), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "accuracy": (tp + tn) / len(y) if len(y) else 0.0,
        "precision": precision, "recall": recall, "f1": f1,
        "fpr": fp / (fp + tn) if fp + tn else 0.0,
    }


def choose_threshold(y: np.ndarray, scores: np.ndarray, max_fpr: float = MAX_FPR) -> float:
    candidates = np.unique(scores)
    best, best_f1 = None, -1.0
    strictest = candidates.max() + 1e-9
    for t in candidates:
        r = rates(y, (scores >= t).astype(int))
        if r["fpr"] <= max_fpr and r["f1"] > best_f1:
            best, best_f1 = float(t), r["f1"]
    return best if best is not None else float(strictest)


def slices(rows: list[dict], pred: np.ndarray) -> dict:
    """Same slices as pidetect.experiments.validation.slice_metrics."""
    y = np.array([r["label"] for r in rows])

    def subset(keep) -> dict:
        idx = [i for i, r in enumerate(rows) if keep(r)]
        return rates(y[idx], pred[idx]) if idx else {}

    return {
        "all": rates(y, pred),
        "tr": subset(lambda r: r["language"] == "tr"),
        "en": subset(lambda r: r["language"] == "en"),
        "indirect": subset(lambda r: r["vector"] == "indirect"),
        "direct": subset(lambda r: r["vector"] == "direct"),
        "hard_negative": subset(lambda r: r["source"] == "hard_negative"),
    }


# --- data -----------------------------------------------------------------------------------------

def load(path: Path) -> dict[str, list[dict]]:
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    return {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test")}


def cut(ids: list[int], max_len: int, head: int = HEAD) -> list[int]:
    """Shorten a tokenised text (with its special tokens) to `max_len`.

    The opening special token and the first `head` tokens stay, and so does the end of the text
    with its closing special token: an injection can sit at either end of an inbox or document.
    """
    if len(ids) <= max_len:
        return ids
    return ids[:1 + head] + ids[len(ids) - (max_len - 1 - head):]


def encode(tokenizer, texts: list[str], max_len: int = MAX_LEN) -> list[list[int]]:
    return [cut(tokenizer(t, truncation=False)["input_ids"], max_len) for t in texts]


def batches(encoded: list[list[int]], pad_id: int, size: int, order=None):
    import torch

    order = list(range(len(encoded))) if order is None else order
    for start in range(0, len(order), size):
        idx = order[start:start + size]
        width = max(len(encoded[i]) for i in idx)
        ids = torch.full((len(idx), width), pad_id, dtype=torch.long)
        mask = torch.zeros((len(idx), width), dtype=torch.long)
        for row, i in enumerate(idx):
            ids[row, :len(encoded[i])] = torch.tensor(encoded[i])
            mask[row, :len(encoded[i])] = 1
        yield idx, ids, mask


# --- training -----------------------------------------------------------------------------------

def seed_all(seed: int) -> None:
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def predict(model, encoded, pad_id, device, batch_size=64) -> np.ndarray:
    import torch

    model.eval()
    scores = np.zeros(len(encoded))
    with torch.no_grad(), torch.autocast(device_type=device.type, enabled=device.type == "cuda"):
        for idx, ids, mask in batches(encoded, pad_id, batch_size):
            logits = model(input_ids=ids.to(device), attention_mask=mask.to(device)).logits
            scores[idx] = torch.softmax(logits.float(), dim=-1)[:, 1].cpu().numpy()
    return scores


def per_text_ms(model, encoded, pad_id, device, n: int) -> float:
    sample = encoded[:n]
    predict(model, sample[:3], pad_id, device, 1)  # warm-up
    if device.type == "cuda":
        import torch
        torch.cuda.synchronize()
    start = time.perf_counter()
    for e in sample:
        predict(model, [e], pad_id, device, 1)
    return (time.perf_counter() - start) * 1000 / len(sample)


def run(name: str, splits: dict, seed: int, args) -> dict:
    import torch
    from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                              get_linear_schedule_with_warmup)

    seed_all(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(name)
    model = AutoModelForSequenceClassification.from_pretrained(name, num_labels=2).to(device)
    pad = tokenizer.pad_token_id
    enc = {s: encode(tokenizer, [r["text"] for r in rows], args.max_len) for s, rows in splits.items()}
    y = {s: np.array([r["label"] for r in rows]) for s, rows in splits.items()}
    truncated = {s: sum(len(tokenizer(r["text"], truncation=False)["input_ids"]) > args.max_len for r in rows)
                 for s, rows in splits.items()}

    steps = args.epochs * ((len(enc["train"]) + args.batch - 1) // args.batch)
    optimiser = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    schedule = get_linear_schedule_with_warmup(optimiser, int(0.1 * steps), steps)
    scaler = torch.amp.GradScaler(enabled=device.type == "cuda")
    best_f1, best_state, history, bad = -1.0, None, [], 0
    started = time.time()
    for epoch in range(1, args.epochs + 1):
        model.train()
        order = list(range(len(enc["train"])))
        random.Random(seed * 100 + epoch).shuffle(order)
        losses = []
        for idx, ids, mask in batches(enc["train"], pad, args.batch, order):
            labels = torch.tensor(y["train"][idx], dtype=torch.long, device=device)
            with torch.autocast(device_type=device.type, enabled=device.type == "cuda"):
                out = model(input_ids=ids.to(device), attention_mask=mask.to(device), labels=labels)
                loss = out.loss
            optimiser.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(optimiser)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimiser)
            scaler.update()
            schedule.step()
            losses.append(loss.item())
        val_scores = predict(model, enc["val"], pad, device)
        t = choose_threshold(y["val"], val_scores)
        val_f1 = rates(y["val"], (val_scores >= t).astype(int))["f1"]
        history.append({"epoch": epoch, "loss": float(np.mean(losses)), "val_f1": val_f1})
        print(f"    {MODELS.get(name, name)} seed {seed} epoch {epoch}: loss {np.mean(losses):.4f} "
              f"val F1 {val_f1:.3f}", flush=True)
        if val_f1 > best_f1:
            best_f1, bad = val_f1, 0
            best_state = {k: v.detach().to("cpu", copy=True) for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad > args.patience:
                break
    train_s = time.time() - started
    model.load_state_dict(best_state)

    val_scores = predict(model, enc["val"], pad, device)
    threshold = choose_threshold(y["val"], val_scores)
    test_scores = predict(model, enc["test"], pad, device)
    pred = (test_scores >= threshold).astype(int)
    gpu_ms = per_text_ms(model, enc["test"], pad, device, 100) if device.type == "cuda" else None
    model.to("cpu")
    cpu_ms = per_text_ms(model, enc["test"], pad, torch.device("cpu"), args.cpu_texts)
    return {
        "model": name, "seed": seed, "threshold": threshold, "best_val_f1": best_f1,
        "epochs_run": len(history), "history": history, "train_seconds": train_s,
        "truncated": truncated, "metrics": slices(splits["test"], pred),
        "latency_ms": {"gpu": gpu_ms, "cpu": cpu_ms},
        "test_scores": [round(float(s), 6) for s in test_scores],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=Path("data/processed/dataset.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("transformers.json"))
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43, 44])
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--patience", type=int, default=1)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--max-len", type=int, default=MAX_LEN)
    parser.add_argument("--cpu-texts", type=int, default=30, help="texts for the CPU latency estimate")
    args = parser.parse_args()

    import torch
    import transformers

    splits = load(args.data)
    print({s: len(r) for s, r in splits.items()}, "| GPU:",
          torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none", flush=True)
    runs = []
    for name in args.models:
        for seed in args.seeds:
            print(f"== {name} seed {seed}", flush=True)
            runs.append(run(name, splits, seed, args))
            args.out.write_text(json.dumps(_result(runs, splits, args, torch, transformers), indent=1),
                                encoding="utf-8")  # after every run: a disconnect loses at most one
            m = runs[-1]["metrics"]["all"]
            print(f"   test F1 {m['f1']:.3f}  recall {m['recall']:.3f}  FPR {m['fpr']:.3f}", flush=True)
    print(f"-> {args.out}")


def _result(runs, splits, args, torch, transformers) -> dict:
    return {
        "test_ids": [r["id"] for r in splits["test"]],
        "settings": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()},
        "environment": {"torch": torch.__version__, "transformers": transformers.__version__,
                        "python": platform.python_version(),
                        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None},
        "runs": runs,
    }


if __name__ == "__main__":
    main()
