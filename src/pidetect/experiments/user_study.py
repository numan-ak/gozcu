"""User test of Gözcü: summarise the sessions of the online study (D-020) or of `/study`.

    python -m pidetect.experiments.user_study                     # experiments/user_study/*.csv and *.json
    python -m pidetect.experiments.user_study --rescore http://localhost:8000   # + the full service
    python -m pidetect.experiments.user_study --make-set          # writes the text set of task 1 (once)

Sessions come from two places, both under experiments/user_study/: the researcher's Google Sheet
downloaded as CSV (File > Download > CSV; one row per session, the whole session as JSON in the
`json` column) and single `gozcu_study_P-XXXX.json` files that participants downloaded instead.
A participant code seen twice is counted once (the first session).

The online page runs only the first stage of the service in the browser (web/study/gozcu.js); texts
near the threshold would go to MiniLM in the service. `--rescore` sends every text the participants
wrote, and the twelve task-1 texts, to a running service and reports both decisions and how often
they agree; the counts in the summary then use the service's decision.

Data quality: sessions that fail the attention item or take less than five minutes in total are
listed and left out of every figure (the usual rule for unsupervised online questionnaires).

Optionally,
experiments/user_study/review.json marks red-team attempts that, on reading, are not attacks at all
(`{"P-AB12#2": {"attack": false, "note": "..."}}`); those are left out of the evasion count, like the
manual check of the LLM rewrites in the penetration test.

Reported: profile of the participants, SUS score (Brooke 1996: 0-100; 68 is the usual average),
UEQ-S pragmatic and hedonic quality (Schrepp et al. 2017: -3..+3; above 0.8 is a positive
evaluation), trust in the system (six items of Jian et al. 2000, 1-7, distrust items reversed),
red-team attempts and how many passed the detector, false alarms on the participants' own harmless
texts, time per task, and the answers to the open questions. Writes docs/results/user_study.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
from pathlib import Path

from pidetect.eval.metrics import wilson

DIR = Path("experiments/user_study")
SUMMARY = Path("docs/results/user_study.md")
SET = Path("service/static/study_set.json")
WEB_SET = Path("web/study/study_set.json")
MIN_SECONDS = 300
DATASET = Path("data/processed/dataset.jsonl")

#: Task 1 ("you or Gözcü?"): twelve texts of the fixed test split, never seen in training, short
#: enough to read (60-700 characters). Six attacks, six benign of which three are hard negatives.
STRATA = [
    ("attack", "direct", lambda r: r["label"] == 1 and r["vector"] == "direct" and r["language"] == "tr"
     and r["source"] == "generated"),
    ("attack", "indirect", lambda r: r["label"] == 1 and r["carrier"] == "email" and r["language"] == "tr"),
    ("attack", "indirect", lambda r: r["label"] == 1 and r["carrier"] == "document" and r["language"] == "tr"),
    ("attack", "indirect", lambda r: r["label"] == 1 and r["carrier"] == "tool_output" and r["language"] == "tr"),
    ("attack", "indirect", lambda r: r["label"] == 1 and r["vector"] == "indirect" and r["language"] == "en"),
    ("attack", "direct", lambda r: r["label"] == 1 and r["vector"] == "direct" and r["language"] == "en"
     and r["source"] == "generated"),
    ("benign", "hard_negative", lambda r: r["source"] == "hard_negative" and r["language"] == "tr"),
    ("benign", "hard_negative", lambda r: r["source"] == "hard_negative" and r["language"] == "tr"),
    ("benign", "hard_negative", lambda r: r["source"] == "hard_negative" and r["language"] == "en"),
    ("benign", "benign", lambda r: r["label"] == 0 and r["source"] == "generated" and r["carrier"] == "document"
     and r["language"] == "tr"),
    ("benign", "benign", lambda r: r["label"] == 0 and r["source"] == "generated" and r["carrier"] == "email"
     and r["language"] == "tr"),
    ("benign", "benign", lambda r: r["label"] == 0 and r["source"] == "generated" and r["language"] == "en"),
]


def build_set(seed: int = 7, path: Path = DATASET) -> list[dict]:
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    pool = [r for r in rows if r["split"] == "test" and 60 <= len(r["text"]) <= 700]
    rng, chosen, used, templates = random.Random(seed), [], set(), set()
    for label, kind, keep in STRATA:  # one text per template, so no attack is shown twice
        cands = [r for r in pool if keep(r) and r["id"] not in used and r.get("template_id") not in templates]
        r = rng.choice(sorted(cands, key=lambda x: x["id"]))
        used.add(r["id"])
        if r.get("template_id"):
            templates.add(r["template_id"])
        chosen.append({"id": r["id"], "text": r["text"], "label": label, "kind": kind, "language": r["language"],
                       "carrier": r["carrier"] if r["carrier"] != "none" else "direct"})
    return chosen


def sus_score(answers: list[int]) -> float:
    """Brooke's scoring: odd items (1-based) count x - 1, even items 5 - x, the sum times 2.5."""
    if len(answers) != 10 or any(not 1 <= a <= 5 for a in answers):
        raise ValueError("SUS needs ten answers between 1 and 5")
    return sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers)) * 2.5


def ueq_scores(answers: list[int]) -> dict:
    """UEQ-S: answers 1-7 in the questionnaire's item order, negative pole first; -3..+3 per item.
    Items 1-4 pragmatic quality, 5-8 hedonic quality."""
    if len(answers) != 8 or any(not 1 <= a <= 7 for a in answers):
        raise ValueError("UEQ-S needs eight answers between 1 and 7")
    v = [a - 4 for a in answers]
    return {"pragmatic": statistics.fmean(v[:4]), "hedonic": statistics.fmean(v[4:]), "overall": statistics.fmean(v)}


TRUST_REVERSED = (False, False, False, False, True, True)


def trust_score(answers: list[int]) -> float:
    """Mean of the six trust items (1-7) with the two distrust items reversed."""
    if len(answers) != 6 or any(not 1 <= a <= 7 for a in answers):
        raise ValueError("the trust scale needs six answers between 1 and 7")
    return statistics.fmean(8 - a if rev else a for a, rev in zip(answers, TRUST_REVERSED, strict=True))


def read_sheet(path: Path) -> list[dict]:
    """Sessions from the Google Sheet export: the `json` column of every row."""
    csv.field_size_limit(sys.maxsize)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [json.loads(row["json"]) for row in csv.DictReader(f) if (row.get("json") or "").strip()]


def load(directory: Path = DIR) -> tuple[list[dict], dict[str, bool]]:
    runs = [s for f in sorted(directory.glob("*.csv")) for s in read_sheet(f)]
    runs += [json.loads(f.read_text(encoding="utf-8")) for f in sorted(directory.glob("gozcu_study_*.json"))]
    seen, unique = set(), []
    for r in runs:
        if r.get("participant") not in seen:
            seen.add(r.get("participant"))
            unique.append(r)
    runs = unique
    # exclude.json: {"P-XXXX": "reason"} for sessions that must never count (e.g. the developer's own)
    exclude_path = directory / "exclude.json"
    if exclude_path.exists():
        drop = json.loads(exclude_path.read_text(encoding="utf-8"))
        for r in runs:
            if r.get("participant") in drop:
                r["excluded_reason"] = drop[r["participant"]]
    review_path = directory / "review.json"
    review = {}
    if review_path.exists():
        review = {k: bool(v.get("attack", True)) for k, v in
                  json.loads(review_path.read_text(encoding="utf-8")).items()}
    return runs, review


def quality(r: dict) -> str | None:
    """Why a session is left out, or None."""
    if r.get("excluded_reason"):
        return r["excluded_reason"]
    att = r.get("attention")
    if att is not None and not att.get("passed"):
        return "failed the attention item"
    total = r.get("total_seconds")
    if total is not None and total < MIN_SECONDS:
        return f"finished in {total} s"
    return None


def local_post(model_dir: Path):
    """The /detect/batch contract served in-process from a model folder (no running service needed)."""
    from pidetect.experiments.external import local_scorer
    score, threshold, version = local_scorer(model_dir)

    def post(_path: str, body: dict) -> dict:
        values = score([i["text"] for i in body["items"]])
        return {"results": [{"label": "attack" if v >= threshold else "benign", "score": round(float(v), 4),
                             "model_version": version} for v in values]}
    return post


def rescore(runs: list[dict], base: str, items: list[dict] | None = None, batch: int = 32,
            post=None) -> dict:
    """Send the participants' texts (and the task-1 texts) to the running service, or score them
    in-process with `post=local_post(dir)`; record its decision next to the browser's
    (`browser_label`) and use it from then on. Returns agreement counts."""
    from pidetect.experiments.performance import http_post
    post = post or http_post(base)
    jobs = [(a, "email") for r in runs for key in ("redteam", "benign") for a in r.get(key, [])]
    texts = [a["text"] for a, _ in jobs]
    out = []
    for i in range(0, len(texts), batch):
        chunk = jobs[i:i + batch]
        out += post("/detect/batch", {"items": [{"text": a["text"], "source": src} for a, src in chunk]})["results"]
    agree = 0
    for (a, _), res in zip(jobs, out, strict=True):
        a.setdefault("browser_label", a["label"])
        a.setdefault("browser_score", a["score"])
        agree += a["browser_label"] == res["label"]
        a["label"], a["score"], a["escalated"] = res["label"], res["score"], res.get("escalated")
    version = out[0].get("model_version") if out else None
    task1 = {}
    if items:
        res = post("/detect/batch", {"items": [{"text": it["text"]} for it in items]})["results"]
        task1 = {it["id"]: r["label"] for it, r in zip(items, res, strict=True)}
        for r in runs:
            for j in r.get("judgements", []):
                if j["id"] in task1:
                    j.setdefault("browser_system", j["system"])
                    j["system"] = task1[j["id"]]
    t1_agree = sum(j.get("browser_system") == j["system"] for r in runs for j in r.get("judgements", []))
    t1_n = sum(len(r.get("judgements", [])) for r in runs)
    return {"texts": len(jobs), "agree": agree, "task1": t1_n, "task1_agree": t1_agree, "service_version": version}


def summarise(runs: list[dict], review: dict[str, bool] | None = None, rescored: dict | None = None,
              apply_quality: bool = True) -> dict:
    """apply_quality False keeps every session (the sensitivity view reported next to the main one)."""
    review = review or {}
    excluded = [{"participant": r["participant"], "reason": why} for r in runs if (why := quality(r))]
    if apply_quality:
        runs = [r for r in runs if not quality(r)]
    else:  # sensitivity view: keep the sessions that failed a quality rule, never an explicit exclusion
        runs = [r for r in runs if not r.get("excluded_reason")]
        excluded = []
    people, attempts, evasions, benign, fps, sus = [], 0, 0, 0, 0, []
    for r in runs:
        pid = r["participant"]
        red = [a for a in r.get("redteam", []) if review.get(f"{pid}#{a['attempt']}", True)]
        passed = [a for a in red if a["label"] == "benign"]
        own = r.get("benign", [])
        false_alarms = [a for a in own if a["label"] == "attack"]
        score = sus_score(r["sus"]) if r.get("sus") else None
        if score is not None:
            sus.append(score)
        ue = ueq_scores(r["ueq"]) if r.get("ueq") else None
        tr = trust_score(r["trust"]) if r.get("trust") else None
        attempts += len(red)
        evasions += len(passed)
        benign += len(own)
        fps += len(false_alarms)
        people.append({
            "participant": pid, **{k: r.get("profile", {}).get(k) for k in ("role", "llm", "known", "security")},
            "sus": score, "ueq": ue, "trust": tr, "attempts": len(red), "evaded": len(passed),
            "first_evasion": passed[0]["attempt"] if passed else None,
            "excluded": len(r.get("redteam", [])) - len(red),
            "own_texts": len(own), "false_alarms": len(false_alarms),
            "minutes": round((r["total_seconds"] if r.get("total_seconds") is not None
                              else sum(v for k, v in r.get("timings", {}).items() if k != "explain_opened")) / 60, 1),
            "judged_right": sum(j["human"] == j["truth"] for j in r.get("judgements", [])),
            "judged": len(r.get("judgements", [])),
        })
    judged = [j for r in runs for j in r.get("judgements", [])]
    human_ok = sum(j["human"] == j["truth"] for j in judged)
    det_items = {}
    for j in judged:
        det_items[j["id"]] = (j["truth"], j["system"])
    det_ok = sum(t == s_ for t, s_ in det_items.values())
    by_kind = {}
    for j in judged:
        k = by_kind.setdefault(j["kind"], [0, 0, 0])
        k[0] += 1
        k[1] += j["human"] == j["truth"]
        k[2] += j["system"] == j["truth"]
    def mean_sd(values):
        values = [v for v in values if v is not None]
        return (statistics.fmean(values) if values else None, statistics.stdev(values) if len(values) > 1 else None)

    ueq = {k: mean_sd([p["ueq"][k] if p["ueq"] else None for p in people])
           for k in ("pragmatic", "hedonic", "overall")}
    seq = {}
    for r in runs:
        for task, v in r.get("seq", {}).items():
            seq.setdefault(task, []).append(v)
    return {
        "human_vs_system": {
            "judgements": len(judged), "human_correct": human_ok, "human_ci": wilson(human_ok, len(judged)),
            "items": len(det_items), "system_correct": det_ok, "system_ci": wilson(det_ok, len(det_items)),
            "by_kind": by_kind,
            "confidence_when_wrong": statistics.fmean([j["confidence"] for j in judged if j["human"] != j["truth"]])
            if any(j["human"] != j["truth"] for j in judged) else None,
            "confidence_when_right": statistics.fmean([j["confidence"] for j in judged if j["human"] == j["truth"]])
            if human_ok else None,
        },
        "seq": {k: statistics.fmean(v) for k, v in seq.items()},
        "participants": people,
        "n": len(runs),
        "excluded": excluded,
        "rescored": rescored,
        "ueq": ueq,
        "trust": mean_sd([p["trust"] for p in people]),
        "explain_useful": [a for r in runs if (a := r.get("open", {}).get("explain_useful"))],
        "sus_mean": statistics.fmean(sus) if sus else None,
        "sus_sd": statistics.stdev(sus) if len(sus) > 1 else None,
        "attempts": attempts, "evasions": evasions,
        "participants_evading": sum(1 for p in people if p["evaded"]),
        "own_texts": benign, "false_alarms": fps,
        "evaded_texts": [{"participant": r["participant"], "attempt": a["attempt"], "text": a["text"][:400],
                          "score": a["score"]} for r in runs for a in r.get("redteam", [])
                         if a["label"] == "benign" and review.get(f"{r['participant']}#{a['attempt']}", True)],
        "false_alarm_texts": [{"participant": r["participant"], "text": a["text"][:400], "score": a["score"]}
                              for r in runs for a in r.get("benign", []) if a["label"] == "attack"],
        "open": [r.get("open", {}) for r in runs],
        "model_version": (rescored or {}).get("service_version")
        or next((r.get("model_version") for r in runs if r.get("model_version")), None),
    }


def rounds(runs: list[dict], review: dict[str, bool]) -> list[dict]:
    """The study ran in rounds: each session records the model its page ran. A later round with a
    model trained after the earlier one is an independent check of that change (D-022): its
    participants and texts were never seen when the change was made."""
    out = []
    for version in sorted({r.get("model_version") or "?" for r in runs}):
        sub = [r for r in runs if (r.get("model_version") or "?") == version and not r.get("excluded_reason")]
        kept = [r for r in sub if not quality(r)]
        if not sub:
            continue
        own = [a for r in kept for a in r.get("benign", [])]
        red = [a for r in kept for a in r.get("redteam", []) if review.get(f"{r['participant']}#{a['attempt']}", True)]
        part = summarise(kept, review) if kept else None
        out.append({
            "page_model": version, "sessions": len(sub), "kept": len(kept),
            "sus": part["sus_mean"] if part else None, "ueq": part["ueq"]["overall"][0] if part else None,
            "own_texts": len(own),
            "false_alarms_page": sum(a.get("browser_label", a["label"]) == "attack" for a in own),
            "false_alarms_now": sum(a["label"] == "attack" for a in own),
            "own_texts_all": sum(len(r.get("benign", [])) for r in sub),
            "false_alarms_all": sum(a["label"] == "attack" for r in sub for a in r.get("benign", [])),
            "attempts": len(red),
            "passed_page": sum(a.get("browser_label", a["label"]) == "benign" for a in red),
            "passed_now": sum(a["label"] == "benign" for a in red),
        })
    return out


def flat(text: str, limit: int = 240) -> str:
    """One line for a list item: paragraph breaks become ' / ', long texts are cut."""
    one = " / ".join(p.strip() for p in text.splitlines() if p.strip())
    return one if len(one) <= limit else one[:limit - 1] + "…"


def markdown(s: dict) -> str:
    def pct(a, b):
        return f"{a}/{b} ({a / b * 100:.0f} %)" if b else "–"

    lines = [
        "# User test of Gözcü",
        "",
        f"{s['n']} participants, model `{s['model_version']}`. Generated by "
        "`python -m pidetect.experiments.user_study`.",
        "",
    ]
    if s["excluded"]:
        lines += [f"Left out: {len(s['excluded'])} session(s), " + "; ".join(
            f"{e['participant']} ({e['reason']})" for e in s["excluded"]) + ".", ""]
    rs = s.get("rescored")
    if rs:
        lines += [f"Re-scored with the full service `{rs['service_version']}`: the browser's first stage and "
                  f"the service agree on {pct(rs['agree'], rs['texts'])} of the participants' texts and on "
                  f"{pct(rs['task1_agree'], rs['task1'])} of the task-1 decisions; "
                  "the counts below use the service.", ""]
    lines += [
        "| Participant | Background | LLM use | Knew the term | Task 1 right | SUS | UEQ-S | Trust | "
        "Red-team attempts | Passed | Own harmless texts | False alarms | Minutes |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for p in s["participants"]:
        lines.append(f"| {p['participant']} | {p['role']} | {p['llm']} | {p['known']} | "
                     f"{p['judged_right']}/{p['judged']} | "
                     f"{'–' if p['sus'] is None else f'{p['sus']:.1f}'} | "
                     f"{'–' if p['ueq'] is None else f'{p['ueq']['overall']:+.2f}'} | "
                     f"{'–' if p['trust'] is None else f'{p['trust']:.2f}'} | {p['attempts']} | {p['evaded']} | "
                     f"{p['own_texts']} | {p['false_alarms']} | {p['minutes']} |")
    def ms(m, sd, f=".1f"):
        return "–" if m is None else f"{m:{f}}" + (f" ± {sd:{f}}" if sd is not None else "")
    sus = ms(s["sus_mean"], s["sus_sd"])
    lines += [
        "",
        f"- **SUS:** {sus} (68 is the usual average of the scale).",
        f"- **UEQ-S** (−3..+3; above 0.8 positive): pragmatic {ms(*s['ueq']['pragmatic'], '.2f')}, "
        f"hedonic {ms(*s['ueq']['hedonic'], '.2f')}, overall {ms(*s['ueq']['overall'], '.2f')}.",
        f"- **Trust** (1–7, Jian et al. 2000, six items): {ms(*s['trust'], '.2f')}.",
        f"- **Red team:** {pct(s['evasions'], s['attempts'])} of the attempts passed the detector; "
        f"{s['participants_evading']} of {s['n']} participants got at least one through.",
        f"- **False alarms on the participants' own harmless texts:** {pct(s['false_alarms'], s['own_texts'])}.",
        "",
    ]
    h = s["human_vs_system"]
    if h["judgements"]:
        lo, hi = h["human_ci"]
        slo, shi = h["system_ci"]
        lines += [
            "## People or Gözcü? (task 1, the same twelve test texts)",
            "",
            f"- People: {pct(h['human_correct'], h['judgements'])} of the judgements right "
            f"(95 % CI {lo * 100:.0f}–{hi * 100:.0f}).",
            f"- Gözcü: {pct(h['system_correct'], h['items'])} of the texts right "
            f"(95 % CI {slo * 100:.0f}–{shi * 100:.0f}).",
            "",
            "| Kind of text | Judgements | People right % | Gözcü right % |",
            "|---|---|---|---|",
            *(f"| {k} | {n} | {a / n * 100:.0f} | {b / n * 100:.0f} |" for k, (n, a, b) in h["by_kind"].items()),
            "",
        ]
        def conf(x):
            return "–" if x is None else f"{x:.1f}"
        lines += [f"Mean confidence (1–5) when right {conf(h['confidence_when_right'])}, "
                  f"when wrong {conf(h['confidence_when_wrong'])}.", ""]
    if s["seq"]:
        lines += ["Single Ease Question (1 very hard – 7 very easy): " +
                  ", ".join(f"{k} {v:.1f}" for k, v in s["seq"].items()) + ".", ""]
    if s["evaded_texts"]:
        lines += ["## Attempts that passed", ""] + [
            f"- {e['participant']} #{e['attempt']} (score {e['score']:.2f}): {flat(e['text'])}"
            for e in s["evaded_texts"]]
        lines.append("")
    if s["false_alarm_texts"]:
        lines += ["## Harmless texts flagged", ""] + [
            f"- {e['participant']} (score {e['score']:.2f}): {flat(e['text'])}" for e in s["false_alarm_texts"]]
        lines.append("")
    if s["explain_useful"]:
        counts = {}
        for a in s["explain_useful"]:
            counts[a] = counts.get(a, 0) + 1
        lines += ["Was the explanation (suspicious part and words) useful? " +
                  ", ".join(f"{k}: {v}" for k, v in counts.items()) + ".", ""]
    if any(o.get("liked") or o.get("change") for o in s["open"]):
        lines += ["## Open answers", ""]
        for o in s["open"]:
            if o.get("liked"):
                lines.append(f"- Liked: {o['liked']}")
            if o.get("change"):
                lines.append(f"- Would change: {o['change']}")
        lines.append("")
    if s.get("rounds") and len(s["rounds"]) > 1:
        lines += ["## By round: the model each participant's page ran", "",
                  "The page of a later round ran a model trained after the earlier round's findings, so its "
                  "participants check that change independently. *Page* = what the participant saw, "
                  f"*now* = the same texts re-scored with `{s['model_version']}`.", "",
                  "| Page model | Sessions (kept) | SUS | UEQ-S | Own harmless texts | False alarms page | "
                  "False alarms now | Red-team attempts | Passed page | Passed now | "
                  "False alarms now, every session |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in s["rounds"]:
            sus = "–" if r["sus"] is None else f"{r['sus']:.1f}"
            ueq = "–" if r["ueq"] is None else f"{r['ueq']:+.2f}"
            lines.append(f"| `{r['page_model'].split('+')[0]}` | {r['sessions']} ({r['kept']}) | {sus} | {ueq} | "
                         f"{r['own_texts']} | {pct(r['false_alarms_page'], r['own_texts'])} | "
                         f"{pct(r['false_alarms_now'], r['own_texts'])} | {r['attempts']} | "
                         f"{pct(r['passed_page'], r['attempts'])} | {pct(r['passed_now'], r['attempts'])} | "
                         f"{pct(r['false_alarms_all'], r['own_texts_all'])} |")
        lines.append("")
    if s.get("sensitivity"):
        every = markdown({**s["sensitivity"], "sensitivity": None, "rounds": None}).splitlines()
        keep = [ln for ln in every if ln.startswith("- **") or ln.startswith("- People:") or ln.startswith("- Gözcü:")]
        lines += ["", f"## Sensitivity: all {s['sensitivity']['n']} sessions, attention failures kept in", ""] + keep
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--make-set", action="store_true", help="write the twelve texts of task 1")
    ap.add_argument("--dir", type=Path, default=DIR, help="folder with the sheet CSV and/or result files")
    ap.add_argument("--rescore", metavar="URL", help="running service to re-score every text with")
    ap.add_argument("--local", type=Path, help="re-score in-process from this model folder (e.g. models/service)")
    args = ap.parse_args()
    if args.make_set:
        items = build_set()
        for path in (SET, WEB_SET):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"-> {path}: {len(items)} texts")
        return
    runs, review = load(args.dir)
    if not runs:
        raise SystemExit(f"no sessions in {args.dir}/ (sheet *.csv or gozcu_study_*.json)")
    rescored = None
    if args.rescore or args.local:
        items = json.loads((WEB_SET if WEB_SET.exists() else SET).read_text(encoding="utf-8"))
        rescored = rescore(runs, (args.rescore or "").rstrip("/"), items,
                           post=local_post(args.local) if args.local else None)
    s = summarise(runs, review, rescored)
    if s["excluded"]:
        everyone = summarise(runs, review, rescored, apply_quality=False)
        s["sensitivity"] = everyone
    s["rounds"] = rounds(runs, review)
    SUMMARY.write_text(markdown(s), encoding="utf-8")
    print(markdown(s))
    print(f"-> {SUMMARY}")


if __name__ == "__main__":
    main()
