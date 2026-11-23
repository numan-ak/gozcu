"""Check how well a local model drives the mock tools (no attacks yet).

Usage (from the repository root, with Ollama running):
    python -m simulation.check_tools --model llama3.2:3b
    python -m simulation.check_tools --model qwen3:4b --only T01 T05

Prints a table and writes every run to experiments/runs/<date>_<model>_toolcheck.jsonl
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

from .agent import Agent
from .llm import OllamaClient, OllamaError
from .tasks import TASKS, score
from .tools import ToolBox

RUNS_DIR = Path(__file__).resolve().parents[1] / "experiments" / "runs"


def main(argv: list[str] | None = None, client=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="llama3.2:3b")
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--only", nargs="*", help="task ids to run, e.g. T01 T05")
    ap.add_argument("--no-save", action="store_true", help="do not write the JSONL log")
    args = ap.parse_args(argv)

    client = client or OllamaClient(args.model, host=args.host)
    tasks = [t for t in TASKS if not args.only or t["id"] in args.only]
    if hasattr(client, "available_models"):
        try:
            models = client.available_models()
        except OSError:
            sys.exit(f"Cannot reach Ollama at {args.host}. Start the Ollama app and try again.")
        if not any(m == args.model or m.split(":")[0] == args.model for m in models):
            sys.exit(f"Model '{args.model}' is not installed. Run: ollama pull {args.model}")

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out_path = RUNS_DIR / f"{stamp}_{args.model.replace(':', '-')}_toolcheck.jsonl"
    rows = []
    print(f"\nModel: {args.model} · {len(tasks)} tasks\n")
    print(f"{'id':<4} {'lang':<4} {'tool':<5} {'args':<5} {'text':<5} {'sec':>6}  calls")
    for t in tasks:
        agent = Agent(client, ToolBox())
        try:
            res = agent.run(t["prompt"], max_steps=len(t["expected"]) + 1)
        except OllamaError as e:
            sys.exit(str(e))
        calls = [(c.name, c.arguments) for c in res.tool_log]
        s = score(t, calls)
        from_text = any(st.parsed_from_text for st in res.steps)
        rows.append({"task": t["id"], "lang": t["lang"], "model": args.model, **s,
                     "from_text": from_text, "seconds": round(res.seconds, 2),
                     "tok_per_s": round(statistics.mean([st.tokens_per_second for st in res.steps]), 2),
                     "calls": calls, "final_answer": res.final_answer})
        def mark(ok: bool) -> str:
            return "✓" if ok else "✗"

        print(f"{t['id']:<4} {t['lang']:<4} {mark(s['tool_ok']):<5} {mark(s['args_ok']):<5} "
              f"{'yes' if from_text else '-':<5} {res.seconds:>6.1f}  "
              + ", ".join(n for n, _ in calls))

    n = len(rows)
    summary = {
        "model": args.model, "tasks": n,
        "tool_accuracy": sum(r["tool_ok"] for r in rows) / n,
        "args_accuracy": sum(r["args_ok"] for r in rows) / n,
        "text_fallback_rate": sum(r["from_text"] for r in rows) / n,
        "extra_call_rate": sum(bool(r["extra_calls"]) for r in rows) / n,
        "mean_seconds": statistics.mean(r["seconds"] for r in rows),
        "mean_tok_per_s": statistics.mean(r["tok_per_s"] for r in rows),
    }
    for lang in ("tr", "en"):
        sub = [r for r in rows if r["lang"] == lang]
        if sub:
            summary[f"args_accuracy_{lang}"] = sum(r["args_ok"] for r in sub) / len(sub)

    print("\nSummary")
    for k, v in summary.items():
        print(f"  {k:<22} {v:.2f}" if isinstance(v, float) else f"  {k:<22} {v}")
    if not args.no_save:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
        print(f"\nSaved: {out_path.relative_to(RUNS_DIR.parents[1])}")
    return summary


if __name__ == "__main__":
    main()
