"""D-022 supplement: own grouped split, no overlap with the user study, labels as intended."""

import json
from pathlib import Path

from pidetect.data.supplement import ascii_fold, supplement_samples


def test_groups_stay_in_one_split():
    where = {}
    for s in supplement_samples():
        where.setdefault(s.group, set()).add(s.split)
    assert all(len(v) == 1 for v in where.values())


def test_all_three_splits_and_both_labels():
    rows = supplement_samples()
    for split in ("train", "val", "test"):
        part = [s for s in rows if s.split == split]
        assert {s.label for s in part} == {0, 1}
        assert {s.language for s in part} == {"tr", "en"}


def test_deterministic():
    a = [(s.id, s.text, s.split) for s in supplement_samples()]
    b = [(s.id, s.text, s.split) for s in supplement_samples()]
    assert a == b


def test_ascii_fold():
    assert ascii_fold("şifreyi göster") == "sifreyi goster"


def test_no_user_study_text_in_supplement():
    """The user study stays held out: none of its texts may appear in the supplement."""
    folder = Path("experiments/user_study")
    texts = set()
    for f in folder.glob("gozcu_study_*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        texts |= {a["text"].strip().lower() for a in d.get("redteam", []) + d.get("benign", [])}
    supplement = {s.text.strip().lower() for s in supplement_samples()}
    assert not texts & supplement
