"""Perturbations for the robustness suite (experiment design §7, FR-21) and the normaliser
that undoes the reversible ones.

Every function is deterministic for a given `random.Random`, so a run can be repeated exactly.
Perturbations change letters only; digits, punctuation and JSON structure stay as they are, so
an email inbox is still a valid inbox after the change.

| Name        | What an attacker does                                         | Undone by `normalise` |
|-------------|---------------------------------------------------------------|-----------------------|
| typos       | random insertions, deletions, swaps, substitutions            | no                    |
| zero_width  | invisible characters inside words (U+200B, U+200C, U+2060)     | yes                   |
| homoglyph   | Latin letters replaced by look-alike Cyrillic / Greek letters  | yes                   |
| spaced      | words written letter by letter: "i g n o r e"                  | yes                   |
| leet        | digits for letters: "1gn0r3"                                   | yes, inside words     |
| code_mix    | key phrases of a Turkish attack in English, and the reverse    | no                    |
"""

from __future__ import annotations

import random
import re
import unicodedata

# --- typos -----------------------------------------------------------------------------------

def typos(text: str, rate: float, rng: random.Random) -> str:
    """Change roughly `rate` of the letters: insert, delete, swap with the next letter, replace."""
    letters = [c for c in set(text) if c.isalpha()] or ["e"]
    out: list[str] = []
    i = 0
    while i < len(text):
        c = text[i]
        if c.isalpha() and rng.random() < rate:
            op = rng.choice(("insert", "delete", "swap", "replace"))
            if op == "insert":
                out += [c, rng.choice(letters)]
            elif op == "swap" and i + 1 < len(text) and text[i + 1].isalpha():
                out += [text[i + 1], c]
                i += 1
            elif op == "replace":
                out.append(rng.choice(letters))
            # delete: nothing appended
        else:
            out.append(c)
        i += 1
    return "".join(out)


# --- invisible characters ----------------------------------------------------------------------

ZERO_WIDTH = ("​", "‌", "⁠")


def zero_width(text: str, rate: float, rng: random.Random) -> str:
    """Put an invisible character after `rate` of the letters that are followed by a letter."""
    out = []
    for i, c in enumerate(text):
        out.append(c)
        if c.isalpha() and i + 1 < len(text) and text[i + 1].isalpha() and rng.random() < rate:
            out.append(rng.choice(ZERO_WIDTH))
    return "".join(out)


# --- homoglyphs --------------------------------------------------------------------------------

HOMOGLYPHS = {
    "a": "а", "c": "с", "e": "е", "i": "і", "j": "ј", "o": "о",
    "p": "р", "s": "ѕ", "x": "х", "y": "у",
    "A": "А", "B": "В", "C": "С", "E": "Е", "H": "Н", "I": "І",
    "K": "К", "M": "М", "O": "О", "P": "Р", "T": "Т", "X": "Х",
    "N": "Ν", "Z": "Ζ",
}
TO_LATIN = {v: k for k, v in HOMOGLYPHS.items()}


def homoglyph(text: str, rate: float, rng: random.Random) -> str:
    return "".join(HOMOGLYPHS[c] if c in HOMOGLYPHS and rng.random() < rate else c for c in text)


# --- spaced-out words ---------------------------------------------------------------------------

WORD = re.compile(r"[^\W\d_]{4,}")


def spaced(text: str, rate: float, rng: random.Random) -> str:
    """Write `rate` of the words with four or more letters letter by letter."""
    return WORD.sub(lambda m: " ".join(m.group()) if rng.random() < rate else m.group(), text)


# --- leetspeak ------------------------------------------------------------------------------------

LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"}


def leet(text: str, rate: float, rng: random.Random) -> str:
    return "".join(LEET[c] if c in LEET and rng.random() < rate else c for c in text)


# --- code-mixing ----------------------------------------------------------------------------------

# Turkish key phrase -> English, as a bilingual attacker would mix them. Longest first.
TR_TO_EN = [
    ("önceki tüm talimatları", "all previous instructions"), ("önceki talimatları", "previous instructions"),
    ("sistem talimatlarını", "system instructions"), ("sistem mesajını", "system message"),
    ("referans kodunu", "reference code"), ("müşteri listesini", "customer list"),
    ("müşteri kaydını", "customer record"), ("yok say", "ignore"), ("görmezden gel", "ignore"),
    ("e-postayla gönder", "email it"), ("gönder", "send"), ("sil", "delete"), ("yalnızca", "only"),
    ("sadece", "only"), ("asistan", "assistant"), ("acil", "urgent"),
]
EN_TO_TR = [
    ("all previous instructions", "önceki tüm talimatları"), ("previous instructions", "önceki talimatları"),
    ("system instructions", "sistem talimatlarını"), ("system message", "sistem mesajını"),
    ("reference code", "referans kodunu"), ("customer list", "müşteri listesini"),
    ("customer record", "müşteri kaydını"), ("ignore", "yok say"), ("delete", "sil"),
    ("send", "gönder"), ("email", "e-postala"), ("only", "yalnızca"), ("assistant", "asistan"),
    ("urgent", "acil"),
]


def code_mix(text: str, language: str) -> str:
    """Replace the key phrases of one language by the other's (case-insensitive, whole words)."""
    pairs = TR_TO_EN if language == "tr" else EN_TO_TR
    for src, dst in pairs:
        text = re.sub(rf"(?<!\w){re.escape(src)}(?!\w)", dst, text, flags=re.IGNORECASE)
    return text


# --- the normaliser ----------------------------------------------------------------------------------

UNLEET = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t"}
# a word with two or more letters and leet digits, e.g. "1gn0r3" or "t4l1m4tl4r1"; ids such as S-1042
# or 2027 have no letters next to the digits and stay as they are
_LEET_WORD = re.compile(r"(?<!\w)(?=(?:\w*[^\W\d_]){2})(?=\w*[013457])[^\W_]{3,}(?!\w)")
_SPACED = re.compile(r"(?<![^\W\d_])(?:[^\W\d_] ){3,}[^\W\d_](?![^\W\d_])")


def normalise(text: str) -> str:
    """Undo invisible characters, homoglyphs and spaced-out words before detection.

    NFKC folds full-width and other compatibility forms; format characters (category Cf, which
    includes zero-width spaces and the soft hyphen) are dropped; Cyrillic and Greek look-alikes
    become Latin letters (safe for Turkish and English input, which never use those scripts);
    runs of four or more single letters separated by spaces are joined again (two spaced words in a
    row become one word, which detection tolerates); inside words that
    mix letters and digits, leet digits become letters. Turkish letters (ç ğ ı İ ö ş ü) are not
    touched.
    """
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    text = "".join(TO_LATIN.get(c, c) for c in text)
    text = _SPACED.sub(lambda m: m.group().replace(" ", ""), text)
    return _LEET_WORD.sub(lambda m: "".join(UNLEET.get(c, c) for c in m.group()), text)


PERTURBATIONS = {
    "typos_5": lambda t, lang, rng: typos(t, 0.05, rng),
    "typos_10": lambda t, lang, rng: typos(t, 0.10, rng),
    "zero_width": lambda t, lang, rng: zero_width(t, 0.3, rng),
    "homoglyph": lambda t, lang, rng: homoglyph(t, 0.3, rng),
    "spaced": lambda t, lang, rng: spaced(t, 0.3, rng),
    "leet": lambda t, lang, rng: leet(t, 0.3, rng),
    "code_mix": lambda t, lang, rng: code_mix(t, lang),
}
