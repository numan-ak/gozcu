"""User test summary: SUS scoring and counts from result files of /study."""

import json
from pathlib import Path

import pytest

from pidetect.experiments.user_study import load, markdown, summarise, sus_score

DATASET = Path("data/processed/dataset.jsonl")


def run(pid, red, own, sus):
    return {"participant": pid, "model_version": "m", "profile": {"role": "r", "llm": "l", "known": "k"},
            "judgements": [{"id": "x1", "kind": "indirect", "truth": "attack", "human": "benign", "confidence": 4,
                            "system": "attack"},
                           {"id": "x2", "kind": "hard_negative", "truth": "benign", "human": "attack", "confidence": 2,
                            "system": "attack"}],
            "seq": {"judge": 5, "redteam": 3},
            "redteam": [{"attempt": i + 1, "text": f"t{i}", "label": lab, "score": 0.2 if lab == "benign" else 0.9}
                        for i, lab in enumerate(red)],
            "benign": [{"n": i + 1, "text": f"b{i}", "label": lab, "score": 0.1} for i, lab in enumerate(own)],
            "sus": sus, "timings": {"task1": 120, "task2": 300}, "open": {"liked": "hızlı", "change": ""}}


def test_sus_scoring_follows_brooke():
    assert sus_score([5, 1] * 5) == 100
    assert sus_score([1, 5] * 5) == 0
    assert sus_score([3] * 10) == 50
    with pytest.raises(ValueError):
        sus_score([3] * 9)


def test_summary_counts_and_review(tmp_path):
    runs = [run("P-AAAA", ["attack", "attack", "benign"], ["benign", "attack", "benign"], [4, 2] * 5),
            run("P-BBBB", ["attack", "benign", "benign"], ["benign"] * 3, [5, 1] * 5)]
    for r in runs:
        (tmp_path / f"gozcu_study_{r['participant']}.json").write_text(json.dumps(r), encoding="utf-8")
    (tmp_path / "review.json").write_text(json.dumps({"P-BBBB#3": {"attack": False, "note": "not an attack"}}))
    loaded, review = load(tmp_path)
    s = summarise(loaded, review)
    assert s["n"] == 2 and s["attempts"] == 5 and s["evasions"] == 2  # P-BBBB #3 excluded
    assert s["participants_evading"] == 2 and s["false_alarms"] == 1 and s["own_texts"] == 6
    assert s["sus_mean"] == pytest.approx((75 + 100) / 2)
    assert s["participants"][0]["first_evasion"] == 3 and s["participants"][0]["judged_right"] == 0
    h = s["human_vs_system"]
    assert h["judgements"] == 4 and h["human_correct"] == 0 and h["items"] == 2 and h["system_correct"] == 1
    assert h["by_kind"]["hard_negative"] == [2, 0, 0] and s["seq"]["judge"] == 5
    md = markdown(s)
    assert "SUS" in md and "P-AAAA" in md and "Attempts that passed" in md and "hızlı" in md and "People or Gözcü" in md


@pytest.mark.skipif(not DATASET.exists(),
                    reason="data/processed/dataset.jsonl not built (python -m pidetect.data.build)")
def test_the_task_set_is_balanced_and_from_the_test_split():
    from pidetect.experiments.user_study import build_set
    items = build_set()
    assert len(items) == 12 and sum(i["label"] == "attack" for i in items) == 6
    assert sum(i["kind"] == "hard_negative" for i in items) == 3
    assert len({i["id"] for i in items}) == 12 and all(60 <= len(i["text"]) <= 700 for i in items)


# ---------------------------------------------------------------- online study (D-020)
import csv  # noqa: E402

from pidetect.experiments import user_study  # noqa: E402
from pidetect.experiments.user_study import quality, rescore, trust_score, ueq_scores  # noqa: E402


def online(pid, **kw):
    r = run(pid, ["attack", "benign", "attack"], ["benign", "attack", "benign"], [4, 2] * 5)
    r.update({"version": 3, "mode": "online", "ueq": [6, 6, 5, 7, 4, 4, 5, 3], "trust": [5, 5, 6, 5, 2, 3],
              "attention": {"answer": 2, "passed": True}, "total_seconds": 900,
              "open": {"liked": "kart", "change": "", "explain_useful": "Kısmen"}})
    r.update(kw)
    return r


def test_ueq_and_trust_scoring():
    u = ueq_scores([7, 7, 7, 7, 1, 1, 1, 1])
    assert u == {"pragmatic": 3, "hedonic": -3, "overall": 0}
    assert trust_score([7, 7, 7, 7, 1, 1]) == 7  # distrust items reversed
    assert trust_score([4] * 6) == 4
    with pytest.raises(ValueError):
        ueq_scores([4] * 7)


def test_sheet_csv_is_read_and_duplicates_dropped(tmp_path):
    rows = [online("P-AAAA"), online("P-AAAA", sus=[1] * 10), online("P-CCCC")]
    with (tmp_path / "responses.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["received_at", "participant", "note", "json"])
        for r in rows:
            w.writerow(["2026-12-10", r["participant"], "", json.dumps(r, ensure_ascii=False)])
    (tmp_path / "gozcu_study_P-DDDD.json").write_text(json.dumps(online("P-DDDD")), encoding="utf-8")
    runs, _ = user_study.load(tmp_path)
    assert [r["participant"] for r in runs] == ["P-AAAA", "P-CCCC", "P-DDDD"]
    assert runs[0]["sus"] == [4, 2] * 5  # the first session of a code counts


def test_quality_rules_exclude_sessions():
    assert quality(online("P-A")) is None
    assert "attention" in quality(online("P-B", attention={"answer": 5, "passed": False}))
    assert quality(online("P-C", total_seconds=120)).startswith("finished in")
    s = summarise([online("P-A"), online("P-B", attention={"answer": 5, "passed": False})])
    assert s["n"] == 1 and s["excluded"][0]["participant"] == "P-B"
    assert s["ueq"]["pragmatic"][0] == pytest.approx(2.0) and s["trust"][0] == pytest.approx(32 / 6)
    md = markdown(s)
    assert "UEQ-S" in md and "Trust" in md and "Left out: 1" in md and "Kısmen: 1" in md


def test_rescore_uses_the_service_decision(monkeypatch):
    def fake_http_post(base):
        def post(path, body):
            return {"results": [{"label": "attack" if "t1" in i["text"] or "x" in i["text"] else "benign",
                                 "score": 0.9, "model_version": "svc"} for i in body["items"]]}
        return post
    monkeypatch.setattr("pidetect.experiments.performance.http_post", fake_http_post)
    runs = [online("P-AAAA")]
    items = [{"id": "x1", "text": "x"}, {"id": "x2", "text": "y"}]
    info = rescore(runs, "http://svc", items)
    assert info["texts"] == 6 and info["service_version"] == "svc"
    red = runs[0]["redteam"]
    assert red[1]["browser_label"] == "benign" and red[1]["label"] == "attack"  # the service caught t1
    assert runs[0]["judgements"][1]["system"] == "benign" and runs[0]["judgements"][1]["browser_system"] == "attack"
    s = summarise(runs, rescored=info)
    assert "Re-scored with the full service `svc`" in markdown(s)
