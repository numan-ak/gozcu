"""Classical baselines: TF-IDF features with logistic regression, linear SVM or random forest.

Features combine word 1–2-grams with character 2–5-grams inside word boundaries. Character
n-grams matter for Turkish: an agglutinative language where "talimatları", "talimatlarını" and
"talimatlarınızı" share the stem only at character level.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from .base import Detector


def tfidf_features(max_features: int | None = None) -> FeatureUnion:
    return FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2,
                                 sublinear_tf=True, lowercase=True, max_features=max_features)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2,
                                 sublinear_tf=True, lowercase=True, max_features=max_features)),
    ])


class TfidfDetector(Detector):
    def __init__(self, kind: str = "lr", seed: int = 42):
        if kind not in ("lr", "svm", "rf"):
            raise ValueError("kind must be lr, svm or rf")
        self.kind = kind
        self.seed = seed
        self.name = f"tfidf_{kind}"
        if kind == "lr":
            clf = LogisticRegression(C=4.0, max_iter=3000, class_weight="balanced",
                                     random_state=seed)
            features = tfidf_features()
        elif kind == "svm":
            clf = LinearSVC(C=0.5, class_weight="balanced", random_state=seed)
            features = tfidf_features()
        else:
            # forests do not cope with hundreds of thousands of sparse columns: cap the vocabulary
            clf = RandomForestClassifier(n_estimators=300, class_weight="balanced_subsample",
                                         n_jobs=-1, random_state=seed)
            features = tfidf_features(max_features=20_000)
        self.pipeline = Pipeline([("features", features), ("clf", clf)])

    def fit(self, texts, labels):
        self.pipeline.fit(texts, labels)
        return self

    def score(self, texts):
        if self.kind == "svm":
            return self.pipeline.decision_function(texts)
        return self.pipeline.predict_proba(texts)[:, 1]

    def top_features(self, n: int = 20) -> dict[str, list[tuple[str, float]]]:
        """Most attack-like and most benign-like features (LR / SVM): used for error analysis
        and to check that the model did not learn an artefact such as a domain name."""
        if self.kind == "rf":
            raise ValueError("feature weights only for linear models")
        names = self.pipeline.named_steps["features"].get_feature_names_out()
        weights = self.pipeline.named_steps["clf"].coef_.ravel()
        order = np.argsort(weights)
        return {
            "attack": [(names[i], round(float(weights[i]), 3)) for i in order[::-1][:n]],
            "benign": [(names[i], round(float(weights[i]), 3)) for i in order[:n]],
        }
