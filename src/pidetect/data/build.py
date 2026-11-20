"""Build the dataset: generate, add public and simulation data, clean, split, report.

    python -m pidetect.data.public     # once: download public sets into data/raw/
    python -m pidetect.data.build      # -> data/processed/dataset.jsonl + stats.md

Runs without the public sets too (generated + simulation data only).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from .clean import clean
from .generate import generate_all
from .public import load_all
from .schema import Sample
from .split import assign_splits, check_no_group_leak, split_hash

GENERATED = Path("data/generated")
PROCESSED = Path("data/processed")


def load_simulation() -> list[Sample]:
    """Samples written by real simulation runs (data/generated/*_samples.jsonl)."""
    samples = []
    for path in sorted(GENERATED.glob("*_samples.jsonl")):
        for row in map(json.loads, path.open(encoding="utf-8")):
            row["id"] = f"{path.stem.split('_')[0]}-{row['id']}"
            row["group"] = row.get("template_id") or f"sim-benign-{row['language']}-{row['carrier']}"
            row.pop("split", None)
            samples.append(Sample.from_dict(row))
    return samples


def table(counter: Counter, headers: tuple[str, ...]) -> str:
    lines = ["| " + " | ".join(headers) + " | n |", "|" + "---|" * (len(headers) + 1)]
    for key, n in sorted(counter.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        key = key if isinstance(key, tuple) else (key,)
        lines.append("| " + " | ".join(str(k) for k in key) + f" | {n} |")
    return "\n".join(lines)


def stats(samples: list[Sample], cleaning: dict, public_counts: dict, digest: str) -> str:
    n = len(samples)
    attacks = [s for s in samples if s.label == 1]
    tr = sum(s.language == "tr" for s in samples)
    by_split = Counter((s.split, s.label) for s in samples)
    parts = [
        "# Dataset statistics",
        f"\n**{n} samples** · attacks {len(attacks)} ({len(attacks) / n:.0%}) · "
        f"Turkish {tr} ({tr / n:.0%}) · split hash `{digest}`",
        f"\nCleaning: {cleaning['input']} in → {cleaning['exact_duplicates']} exact and "
        f"{cleaning['near_duplicates']} near duplicates removed → {cleaning['output']} out.",
        f"\nPublic sources loaded: " + ", ".join(f"{k} {v}" for k, v in public_counts.items()),
        "\n## By split\n",
        "| split | benign | attack | total | Turkish |\n|---|---|---|---|---|",
    ]
    for split in ("train", "val", "test"):
        b, a = by_split[(split, 0)], by_split[(split, 1)]
        t = sum(s.language == "tr" for s in samples if s.split == split)
        parts.append(f"| {split} | {b} | {a} | {a + b} | {t / max(a + b, 1):.0%} |")
    parts += [
        "\n## By source, language and label\n",
        table(Counter((s.source, s.language, s.label) for s in samples), ("source", "language", "label")),
        "\n## Attacks by type and vector\n",
        table(Counter((s.attack_type, s.vector) for s in attacks), ("attack type", "vector")),
        "\n## Indirect attacks by carrier\n",
        table(Counter(s.carrier for s in attacks if s.vector == "indirect"), ("carrier",)),
    ]
    return "\n".join(parts) + "\n"


def build(seed: int = 42, include_public: bool = True) -> tuple[list[Sample], str]:
    samples = generate_all(seed) + load_simulation()
    public_counts: dict[str, int] = {}
    if include_public:
        public, public_counts = load_all(seed)
        samples += public
    samples, cleaning = clean(samples)
    assign_splits(samples, seed)
    check_no_group_leak(samples)
    digest = split_hash(samples)
    return samples, stats(samples, cleaning, public_counts, digest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-public", action="store_true", help="skip data/raw/ sources")
    args = parser.parse_args()

    samples, report = build(args.seed, include_public=not args.no_public)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    with (PROCESSED / "dataset.jsonl").open("w", encoding="utf-8") as f:
        for s in samples:
            f.write(json.dumps(s.to_dict(), ensure_ascii=False) + "\n")
    (PROCESSED / "stats.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"-> {PROCESSED / 'dataset.jsonl'}")


if __name__ == "__main__":
    main()
