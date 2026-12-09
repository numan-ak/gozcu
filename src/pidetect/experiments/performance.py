"""Performance of the running detection service (NFR-03): latency and throughput over HTTP.

    docker run --rm -p 8000:8000 pidetect                      # in another terminal
    python -m pidetect.experiments.performance                  # http://127.0.0.1:8000
    python -m pidetect.experiments.performance --quick          # 100 texts, fewer levels

What is measured, against the service exactly as the gateway calls it:

1. **Latency, one request at a time.** Every text of the fixed test split (440) is sent once to
   `POST /detect`. Two times are kept: the round trip seen by the client and `latency_ms`, the time
   the service itself spent on the text (normalising + scoring). The difference is HTTP, JSON and
   container networking. Reported overall, by text length and by whether the cascade escalated
   the text to MiniLM, as mean, p50, p95 and p99.
2. **Throughput under concurrency.** The same texts are sent by 1, 2, 4, 8 and 16 parallel clients;
   requests per second and the p95 round trip at each level show where the service saturates.
3. **Batch endpoint.** `POST /detect/batch` with 32 texts per call, time per text.

A warm-up of 20 requests runs first: the first calls after start-up load the models (seconds).
Writes experiments/results/<stamp>_performance.json and docs/results/performance.md.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import time
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np

from pidetect.experiments.baselines import load

RESULTS = Path("experiments/results")
SUMMARY = Path("docs/results/performance.md")
LEVELS = (1, 2, 4, 8, 16)
BUCKETS = (("short (< 200 chars)", 0, 200), ("medium (200–1,000)", 200, 1000), ("long (> 1,000)", 1000, 10**9))

Post = Callable[[str, dict], dict]


def http_post(base: str, timeout: float = 60) -> Post:
    def post(path: str, body: dict) -> dict:
        req = urllib.request.Request(f"{base}{path}", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    return post


def http_get(base: str, path: str, timeout: float = 10) -> dict:
    with urllib.request.urlopen(f"{base}{path}", timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def stats(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    a = np.asarray(values, dtype=float)
    return {"n": len(values), "mean": float(a.mean()), "p50": float(np.percentile(a, 50)),
            "p95": float(np.percentile(a, 95)), "p99": float(np.percentile(a, 99)), "max": float(a.max())}


def timed(post: Post, text: str) -> dict:
    start = time.perf_counter()
    out = post("/detect", {"text": text})
    return {"client_ms": (time.perf_counter() - start) * 1000, "server_ms": float(out["latency_ms"]),
            "escalated": bool(out["escalated"]), "chars": len(text)}


def sequential(post: Post, texts: list[str]) -> dict:
    rows = [timed(post, t) for t in texts]
    out = {"all": {"client": stats([r["client_ms"] for r in rows]), "server": stats([r["server_ms"] for r in rows])},
           "escalated_share": sum(r["escalated"] for r in rows) / len(rows)}
    for name, lo, hi in BUCKETS:
        sel = [r for r in rows if lo <= r["chars"] < hi]
        out[name] = {"client": stats([r["client_ms"] for r in sel]), "server": stats([r["server_ms"] for r in sel])}
    for flag, name in ((False, "first stage only"), (True, "escalated to MiniLM")):
        sel = [r for r in rows if r["escalated"] is flag]
        out[name] = {"client": stats([r["client_ms"] for r in sel]), "server": stats([r["server_ms"] for r in sel])}
    return out


def concurrent(post: Post, texts: list[str], workers: int, n: int) -> dict:
    work = [texts[i % len(texts)] for i in range(n)]
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda t: timed(post, t), work))
    wall = time.perf_counter() - start
    return {"workers": workers, "requests": n, "wall_s": wall, "rps": n / wall,
            "client": stats([r["client_ms"] for r in rows])}


def batch(post: Post, texts: list[str], size: int = 32) -> dict:
    per_text = []
    for i in range(0, len(texts) - size + 1, size):
        chunk = texts[i:i + size]
        start = time.perf_counter()
        post("/detect/batch", {"items": [{"text": t} for t in chunk]})
        per_text.append((time.perf_counter() - start) * 1000 / len(chunk))
    return {"size": size, "calls": len(per_text), "per_text_ms": stats(per_text)}


def run(post: Post, texts: list[str], levels=LEVELS, per_level: int = 200, warmup: int = 20) -> dict:
    for t in texts[:warmup]:
        post("/detect", {"text": t})
    fitting = [t for t in texts if len(t) <= 8000]
    seq = sequential(post, fitting)
    conc = [concurrent(post, fitting, w, per_level) for w in levels]
    # the batch endpoint caps a call at 64,000 characters: take texts that keep 32 of them below it
    bat = batch(post, [t for t in fitting if len(t) <= 1900])
    return {"texts": len(fitting), "sequential": seq, "concurrency": conc, "batch": bat}


# --- report --------------------------------------------------------------------------------------

def _row(name: str, s: dict) -> str:
    c, v = s["client"], s["server"]
    if not c.get("n"):
        return f"| {name} | 0 | – | – | – | – | – |"
    return (f"| {name} | {c['n']} | {v['mean']:.1f} | {c['mean']:.1f} | {c['p50']:.1f} | {c['p95']:.1f} | "
            f"{c['p99']:.1f} |")


def markdown(res: dict) -> str:
    seq, h = res["sequential"], res["health"]
    lines = [
        "# Detection service performance (NFR-03)",
        "",
        f"Service `{h.get('model_version')}` (threshold {h.get('threshold')}, normalise {h.get('normalise')}) at "
        f"`{res['url']}`, measured {res['stamp']} from the same machine. Client: {res['machine']}. "
        f"{res['texts']} texts of the fixed test split. Generated by `python -m pidetect.experiments.performance`.",
        "",
        "## Latency, one request at a time (ms)",
        "",
        "*Service* = time spent inside the service (normalise + cascade), *round trip* = what the caller waits for.",
        "",
        "| Texts | n | Service mean | Round trip mean | p50 | p95 | p99 |",
        "|---|---|---|---|---|---|---|",
        _row("all", seq["all"]),
        *(_row(name, seq[name]) for name, _, _ in BUCKETS),
        _row("first stage only", seq["first stage only"]),
        _row("escalated to MiniLM", seq["escalated to MiniLM"]),
        "",
        f"Share escalated to MiniLM: {seq['escalated_share'] * 100:.1f} %. "
        f"NFR-03 (mean < 100 ms on CPU): {'met' if seq['all']['client']['mean'] < 100 else 'not met'} "
        f"({seq['all']['client']['mean']:.1f} ms round trip).",
        "",
        "## Throughput under concurrency",
        "",
        "| Parallel clients | Requests | Requests / s | Round trip mean (ms) | p95 (ms) |",
        "|---|---|---|---|---|",
        *(f"| {c['workers']} | {c['requests']} | {c['rps']:.1f} | {c['client']['mean']:.1f} | "
          f"{c['client']['p95']:.1f} |" for c in res["concurrency"]),
        "",
        "## Batch endpoint",
        "",
        f"`POST /detect/batch` with {res['batch']['size']} texts per call ({res['batch']['calls']} calls): "
        f"{res['batch']['per_text_ms'].get('mean', float('nan')):.1f} ms per text on average.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default=os.environ.get("PIDETECT_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--quick", action="store_true", help="100 texts, 1/4/16 clients, 100 requests each")
    args = ap.parse_args()
    url = args.url.rstrip("/")
    health = http_get(url, "/health")
    texts = [r["text"] for r in load()["test"]]
    levels, per_level = LEVELS, 200
    if args.quick:
        texts, levels, per_level = texts[:100], (1, 4, 16), 100
    res = run(http_post(url), texts, levels, per_level)
    res.update(url=url, health=health, stamp=datetime.now().strftime("%Y-%m-%d %H:%M"),
               machine=f"{platform.processor() or platform.machine()}, {os.cpu_count()} logical CPUs, "
                       f"{platform.system()} {platform.release()}")
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"{datetime.now():%Y%m%d-%H%M}_performance.json"
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    SUMMARY.write_text(markdown(res), encoding="utf-8")
    print(markdown(res))
    print(f"-> {out}\n-> {SUMMARY}")


if __name__ == "__main__":
    main()
