"""Train the browser demo model and write it to web/demo/model.json.

The browser demo runs the first stage of the cascade: TF-IDF features (word 1-2 grams and
char_wb 2-5 grams) with a linear SVM, calibrated to a probability with Platt scaling. The same
protocol as the service export: fit on the training split, calibrate and pick the threshold on
validation, report on the test split once. detector.js re-implements the feature extraction and
scoring in JavaScript; the GitHub Pages workflow runs this script before every deploy.

    python -m pidetect.data.public   # optional: public sets (the workflow does this)
    python -m pidetect.data.build
    python web/demo/export_model.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from pidetect.eval.metrics import choose_threshold, rates  # noqa: E402
from pidetect.experiments.baselines import load  # noqa: E402
from pidetect.models.classic import TfidfDetector  # noqa: E402
from pidetect.models.hybrid import _Platt  # noqa: E402

OUT = Path(__file__).resolve().parent / "model.json"


def main() -> None:
    splits = load(ROOT / "data" / "processed" / "dataset.jsonl")
    train, val, test = splits["train"], splits["val"], splits["test"]
    detector = TfidfDetector("svm", seed=42).fit([r["text"] for r in train], [r["label"] for r in train])

    val_scores = detector.score([r["text"] for r in val])
    y_val = np.array([r["label"] for r in val])
    platt = _Platt().fit(val_scores, y_val)
    threshold = choose_threshold(y_val, platt(val_scores))

    y_test = np.array([r["label"] for r in test])
    pred = (platt(detector.score([r["text"] for r in test])) >= threshold).astype(int)
    turkish = np.array([r["language"] == "tr" for r in test])
    m_all = rates(y_test, pred)
    m_tr = rates(y_test[turkish], pred[turkish])
    m_en = rates(y_test[~turkish], pred[~turkish])

    features = detector.pipeline.named_steps["features"]
    coef = detector.pipeline.named_steps["clf"].coef_.ravel()
    blocks, offset = {}, 0
    for name, vectorizer in features.transformer_list:
        terms = [None] * len(vectorizer.vocabulary_)
        for term, i in vectorizer.vocabulary_.items():
            terms[i] = term
        n = len(terms)
        blocks[name] = {"terms": terms, "idf": [round(float(x), 5) for x in vectorizer.idf_],
                        "w": [round(float(x), 6) for x in coef[offset:offset + n]]}
        offset += n
    assert offset == len(coef)

    rows = [*train, *val, *test]
    sources = Counter(r.get("source", "unknown") for r in rows)
    model = {
        "version": "gozcu-browser-svm-0.3.0",
        "trained": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "data": {"samples": len(rows), "train": len(train), "val": len(val), "test": len(test),
                 "turkish": round(sum(r["language"] == "tr" for r in rows) / len(rows), 3),
                 "sources": dict(sources.most_common())},
        "test": {"f1": round(m_all["f1"], 4), "precision": round(m_all["precision"], 4),
                 "recall": round(m_all["recall"], 4), "fpr": round(m_all["fpr"], 4),
                 "f1_tr": round(m_tr["f1"], 4), "f1_en": round(m_en["f1"], 4)},
        "intercept": round(float(detector.pipeline.named_steps["clf"].intercept_[0]), 6),
        "platt": [round(float(platt.lr.coef_[0][0]), 6), round(float(platt.lr.intercept_[0]), 6)],
        "threshold": round(float(threshold), 6),
        "word": blocks["word"],
        "char": blocks["char"],
    }
    OUT.write_text(json.dumps(model, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.2f} MB): {len(rows)} samples, "
          f"test F1 {m_all['f1']:.3f} (TR {m_tr['f1']:.3f}, EN {m_en['f1']:.3f}), FPR {m_all['fpr']:.3f}, "
          f"threshold {threshold:.3f}; sources {dict(sources)}")


if __name__ == "__main__":
    main()
