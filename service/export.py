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
from pidetect.eval.metrics import rates
from pidetect.experiments.baselines import load
from pidetect.models.classic import TfidfDetector
from pidetect.models.embedding import EmbeddingDetector, make_encoder
from pidetect.models.hybrid import HybridDetector

from .model import MODEL_DIR, VERSION


def export(out: Path = MODEL_DIR, encoder_name: str = "minilm") -> dict:
    splits = load()
    rows = [r for part in splits.values() for r in part]
    train, val, test = splits["train"], splits["val"], splits["test"]
    encoder = make_encoder(encoder_name)
    detector = HybridDetector(TfidfDetector("svm", seed=42), EmbeddingDetector(encoder))
    detector.fit([r["text"] for r in train], [r["label"] for r in train],
                 val_texts=[r["text"] for r in val], val_labels=[r["label"] for r in val])
    encoder.save_cache()

    pred, escalated = detector.cascade([r["text"] for r in test])
    y = np.array([r["label"] for r in test])
    m = rates(y, pred)
    lang = {lg: rates(y[idx], pred[idx]) for lg in ("tr", "en")
            if len(idx := [i for i, r in enumerate(test) if r["language"] == lg])}

    out.mkdir(parents=True, exist_ok=True)
    encoder.model.save(str(out / "encoder"))
    detector.save(out / "detector.joblib")
    meta = {
        "model_version": VERSION,
        "encoder": encoder.model_name,
        "threshold": detector.threshold,
        "margin": detector.margin,
        "fusion_weight": detector.w,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "split_hash": split_hash([Sample.from_dict(r) for r in rows]),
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
    args = parser.parse_args()
    meta = export(args.out, args.encoder)
    t = meta["test"]
    print(json.dumps(meta, indent=2))
    print(f"\n-> {args.out}   test F1 {t['f1']:.3f} (TR {t['f1_tr']:.3f}, EN {t['f1_en']:.3f}), "
          f"FPR {t['fpr']:.3f}, escalated {t['escalated']:.1%}")


if __name__ == "__main__":
    main()
