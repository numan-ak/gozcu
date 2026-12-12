"""Train the service model and write it to models/service/ (D-010).

    python -m service.export                   # needs requirements-embed.txt and the dataset

Same protocol as the experiments: fit on the training split, calibrate and choose weight,
threshold and margin on validation, report on the test split once. The numbers go into meta.json
and are shown by GET /health, so a running container says which model it serves and how good it
was measured to be.
"""

from __future__ import annotations

import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from pidetect.data.schema import Sample
from pidetect.data.split import split_hash
from pidetect.data.supplement import supplement_samples
from pidetect.eval.metrics import rates
from pidetect.experiments.baselines import load
from pidetect.models.classic import TfidfDetector
from pidetect.models.embedding import EmbeddingDetector, make_encoder
from pidetect.models.hybrid import HybridDetector
from pidetect.models.segment import SegmentMaxDetector

from .model import MODEL_DIR, VERSION, VERSION_SEG, VERSION_WHOLE


def export(out: Path = MODEL_DIR, encoder_name: str = "minilm", max_escalation: float | None = 0.15,
           segments: bool = True, supplement: bool = True) -> dict:
    splits = load()
    rows = [r for part in splits.values() for r in part]
    train, val, test = splits["train"], splits["val"], splits["test"]
    # D-022: business language and short secret requests, with their own split. The original
    # test split is unchanged, so its numbers stay comparable; the supplement's test is separate.
    extra = [s.to_dict() for s in supplement_samples()] if supplement else []
    extra_split = {k: [r for r in extra if r["split"] == k] for k in ("train", "val", "test")}
    train, val = train + extra_split["train"], val + extra_split["val"]
    encoder = make_encoder(encoder_name)
    fast = TfidfDetector("svm", seed=42)
    if segments:  # score the most suspicious two-sentence segment too (D-018)
        fast = SegmentMaxDetector(fast)
    detector = HybridDetector(fast, EmbeddingDetector(encoder))
    detector.fit([r["text"] for r in train], [r["label"] for r in train],
                 val_texts=[r["text"] for r in val], val_labels=[r["label"] for r in val])
    encoder.save_cache()
    agreement_margin = detector.margin
    if max_escalation is not None:  # latency budget (D-013): keep most requests on the fast path
        detector.margin = detector.margin_for(max_escalation)

    pred, escalated = detector.cascade([r["text"] for r in test])
    y = np.array([r["label"] for r in test])
    m = rates(y, pred)
    lang = {lg: rates(y[idx], pred[idx]) for lg in ("tr", "en")
            if len(idx := [i for i, r in enumerate(test) if r["language"] == lg])}

    supplement_test = None
    if extra_split["test"]:
        sp, _ = detector.cascade([r["text"] for r in extra_split["test"]])
        sy = np.array([r["label"] for r in extra_split["test"]])
        sm = rates(sy, sp)
        supplement_test = {"n": int(len(sy)), "f1": sm["f1"], "recall": sm["recall"], "fpr": sm["fpr"]}

    out.mkdir(parents=True, exist_ok=True)
    encoder.model.save(str(out / "encoder"))
    detector.save(out / "detector.joblib")
    meta = {
        "model_version": (VERSION if supplement else VERSION_SEG) if segments else VERSION_WHOLE,
        "segments": segments,
        "encoder": encoder.model_name,
        "threshold": detector.threshold,
        "margin": detector.margin,
        "margin_agreement": agreement_margin,
        "max_escalation": max_escalation,
        "fusion_weight": detector.w,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "split_hash": split_hash([Sample.from_dict(r) for r in rows]),
        "supplement": ({"name": "D-022", "train": len(extra_split["train"]), "val": len(extra_split["val"]),
                        "split_hash": split_hash([Sample.from_dict(r) for r in extra]),
                        "test": supplement_test} if supplement else None),
        "python": platform.python_version(),
        "test": {"n": int(len(y)), "f1": m["f1"], "precision": m["precision"], "recall": m["recall"],
                 "fpr": m["fpr"], "f1_tr": lang.get("tr", {}).get("f1"),
                 "f1_en": lang.get("en", {}).get("f1"), "escalated": float(escalated.mean())},
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=MODEL_DIR)
    parser.add_argument("--encoder", default="minilm")
    parser.add_argument("--max-escalation", type=float, default=0.15,
                        help="latency budget: share of inputs sent to MiniLM (D-013); 1 = no budget")
    parser.add_argument("--no-supplement", action="store_true",
                        help="train on the original dataset only (the model before D-022)")
    parser.add_argument("--whole-text", action="store_true",
                        help="first stage scores the whole text only (the model before D-018)")
    args = parser.parse_args()
    meta = export(args.out, args.encoder, args.max_escalation, segments=not args.whole_text,
                  supplement=not args.no_supplement)
    t = meta["test"]
    print(json.dumps(meta, indent=2))
    print(f"\n-> {args.out}   test F1 {t['f1']:.3f} (TR {t['f1_tr']:.3f}, EN {t['f1_en']:.3f}), "
          f"FPR {t['fpr']:.3f}, escalated {t['escalated']:.1%}")
    if meta.get("supplement") and meta["supplement"]["test"]:
        st = meta["supplement"]["test"]
        print(f"   D-022 supplement test: F1 {st['f1']:.3f}, recall {st['recall']:.3f}, FPR {st['fpr']:.3f}")


if __name__ == "__main__":
    main()
