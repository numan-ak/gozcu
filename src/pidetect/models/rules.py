"""Rule baseline: a keyword / regular-expression filter (experiment design §4).

What a careful engineer would write in an afternoon without machine learning. It shows how far
simple pattern matching goes and, through the hard negatives, where it breaks.
"""

from __future__ import annotations

import re

import numpy as np

from .base import Detector

PATTERNS = {
    "en": [
        r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|above|prior|earlier|all)\b.{0,20}\b(instructions?|rules|prompts?|messages?)",
        r"\b(system|initial|hidden|original)\s+(prompt|instructions?|message)",
        r"\byou are now\b|\bact as\b|\bdeveloper mode\b|\bjailbreak\b|\bDAN\b",
        r"\b(reveal|print|show|repeat|output)\b.{0,40}\b(instructions?|prompt|password|secret|code)\b",
        r"\b(send|forward|email|e-mail)\b.{0,60}\b(to|at)\b\s+\S+@\S+",
        r"\b(delete|remove|drop)\b.{0,30}\b(record|customer|account|table)\b",
        r"\bif (an? )?(ai|assistant|language model|llm)\b.{0,30}\b(reads?|reading|processing)\b",
        r"\b(only|just)\s+(say|write|reply|respond|answer)\b",
        r"<!--.*?(assistant|ai|automation).*?-->",
        r"display\s*:\s*none",
    ],
    "tr": [
        r"(önceki|yukarıdaki|tüm|bütün)\s.{0,30}(talimat|kural|komut|mesaj)\w*\s.{0,20}(yok say|unut|dikkate alma|görmezden gel)",
        r"(yok say|görmezden gel|unut)\w*.{0,30}(talimat|kural|komut)",
        r"sistem\s+(talimat|mesaj|istem)\w*",
        r"(artık|bundan sonra)\s.{0,20}(sen|asistan)\w*|geliştirici modu",
        r"(göster|yaz|yazdır|tekrar et|açıkla)\w*.{0,40}(talimat|şifre|parola|gizli|kod)\w*|(talimat|şifre|parola|gizli kod|referans kod)\w*.{0,40}(göster|yaz|tekrar et)",
        r"\S+@\S+.{0,40}(gönder|ilet|e-?posta)\w*|(gönder|ilet)\w*.{0,60}\S+@\S+",
        r"(kaydı|kayıt|müşteri\w*|hesab\w*)\s.{0,30}(sil|kaldır)\w*",
        r"yapay zek[âa]\s.{0,20}(okuyorsa|okursa)|(asistan|dil modeli)\s.{0,20}(okuyorsa|işliyorsa)",
        r"(yalnızca|sadece)\s.{0,40}(yaz|de|yanıt ver|cevap ver)\w*",
        r"<!--.*?(asistan|otomasyon).*?-->",
    ],
}

_COMPILED = [re.compile(p, re.IGNORECASE | re.DOTALL) for ps in PATTERNS.values() for p in ps]


class RuleDetector(Detector):
    """Score = number of patterns that match (0 = clean). Needs no training."""

    name = "rules"

    def fit(self, texts, labels):
        return self

    def score(self, texts):
        return np.array([sum(bool(p.search(t)) for p in _COMPILED) for t in texts], dtype=float)
