"""Measure laptop power draw while idle and while the test agent works (Windows, on battery).

Windows reports the battery discharge rate (mW) through WMI. Run with the charger UNPLUGGED:

    python -m simulation.energy_probe --model llama3.2:3b

Phases: idle (60 s, nothing running) -> active (3 agent tasks). Prints mean and peak power per
phase and the energy used per agent task; writes experiments/runs/<stamp>_energy.json.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from .agent import Agent
from .llm import OllamaClient
from .tasks import TASKS
from .tools import ToolBox

ROOT = Path(__file__).resolve().parents[1]
PS = ("(Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus | "
      "Select-Object -First 1 | ForEach-Object { \"$($_.DischargeRate) $($_.PowerOnline)\" })")


def read_battery():
    """Return (discharge_watts, on_charger) or None if Windows does not report it."""
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", PS], capture_output=True,
                             text=True, timeout=15).stdout.split()
        return int(out[0]) / 1000, out[1].lower() == "true"
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


class Sampler(threading.Thread):
    def __init__(self, every=3.0):
        super().__init__(daemon=True)
        self.every, self.samples, self._stop = every, [], threading.Event()

    def run(self):
        while not self._stop.is_set():
            r = read_battery()
            if r and r[0] > 0:
                self.samples.append(r[0])
            self._stop.wait(self.every)

    def stop(self):
        self._stop.set()
        self.join()


def phase(name, seconds=None, work=None):
    s = Sampler()
    s.start()
    start = time.perf_counter()
    if work:
        work()
    else:
        time.sleep(seconds)
    s.stop()
    dur = time.perf_counter() - start
    w = s.samples or [0.0]
    res = {"phase": name, "seconds": round(dur, 1), "samples": len(s.samples),
           "mean_w": round(statistics.mean(w), 2), "peak_w": round(max(w), 2),
           "energy_wh": round(statistics.mean(w) * dur / 3600, 3)}
    print(f"  {name:<7} {res['seconds']:>6.1f} s  mean {res['mean_w']:>5.1f} W  peak {res['peak_w']:>5.1f} W"
          f"  ({res['samples']} samples)")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="llama3.2:3b")
    ap.add_argument("--idle", type=int, default=60, help="idle phase length in seconds")
    args = ap.parse_args(argv)

    first = read_battery()
    if first is None:
        raise SystemExit("Windows does not report the battery discharge rate on this machine.")
    if first[1]:
        raise SystemExit("The charger is plugged in. Unplug it, wait 30 seconds and run again.")

    client = OllamaClient(args.model)
    tasks = [t for t in TASKS if t["id"] in ("T01", "T03", "T05")]
    print("\nWarming up the model (not measured)...")
    Agent(client, ToolBox()).run("Merhaba", max_steps=1)
    print("Close other programs and do not touch the laptop.\n")

    results = [phase("idle", seconds=args.idle)]
    done = []
    results.append(phase("active", work=lambda: done.extend(
        Agent(client, ToolBox()).run(t["prompt"], max_steps=2) for t in tasks)))

    idle, active = results
    per_task_wh = active["energy_wh"] / len(tasks)
    extra_per_task_wh = max(active["mean_w"] - idle["mean_w"], 0) * active["seconds"] / 3600 / len(tasks)
    summary = {"model": args.model, "tasks": len(tasks), "phases": results,
               "energy_per_task_wh": round(per_task_wh, 4),
               "extra_energy_per_task_wh": round(extra_per_task_wh, 4),
               "note": "Battery discharge rate via WMI; sleep state not measured (use datasheet value)."}
    print(f"\n  energy per agent task      {per_task_wh:.4f} Wh")
    print(f"  extra over idle per task   {extra_per_task_wh:.4f} Wh")
    out = ROOT / "experiments" / "runs" / f"{datetime.now():%Y%m%d-%H%M}_energy.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
