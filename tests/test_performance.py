"""Performance benchmark of the detection service: run against a fake service, no network."""

import threading

from pidetect.experiments.performance import BUCKETS, batch, concurrent, markdown, run, stats


class FakeService:
    """Answers like the service; long texts are 'escalated' and take longer."""

    def __init__(self):
        self.calls = []
        self.lock = threading.Lock()

    def __call__(self, path, body):
        with self.lock:
            self.calls.append((path, body))
        if path == "/detect/batch":
            assert len(body["items"]) <= 32
            assert sum(len(i["text"]) for i in body["items"]) <= 64000
            return {"results": [{"label": "benign"} for _ in body["items"]]}
        text = body["text"]
        assert len(text) <= 8000
        return {"label": "benign", "score": 0.1, "escalated": len(text) > 1000,
                "latency_ms": 3.0 if len(text) <= 1000 else 120.0}


def texts():
    return ["kısa metin"] * 30 + ["orta " * 60] * 30 + ["uzun " * 300] * 30 + ["çok uzun " * 1500]


def test_stats_of_known_values():
    s = stats([1, 2, 3, 4, 100])
    assert s["n"] == 5 and s["p50"] == 3 and s["max"] == 100 and s["mean"] == 22
    assert stats([]) == {"n": 0}


def test_run_measures_every_text_once_after_warm_up_and_skips_oversized_ones():
    svc = FakeService()
    res = run(svc, texts(), levels=(1, 4), per_level=20, warmup=5)
    assert res["texts"] == 90  # the 13,500-character text is above the service limit
    seq = res["sequential"]
    assert seq["all"]["client"]["n"] == 90
    assert sum(seq[name]["client"]["n"] for name, _, _ in BUCKETS) == 90
    assert seq["escalated to MiniLM"]["server"]["mean"] == 120.0
    assert seq["first stage only"]["server"]["mean"] == 3.0
    assert abs(seq["escalated_share"] - 30 / 90) < 1e-9
    assert [c["workers"] for c in res["concurrency"]] == [1, 4]
    detect_calls = [c for c in svc.calls if c[0] == "/detect"]
    assert len(detect_calls) == 5 + 90 + 2 * 20


def test_concurrent_sends_the_requested_number_of_requests():
    svc = FakeService()
    out = concurrent(svc, ["a b c"], workers=8, n=50)
    assert out["requests"] == 50 and len(svc.calls) == 50 and out["rps"] > 0


def test_batch_respects_the_service_limits():
    svc = FakeService()
    out = batch(svc, ["x" * 1900] * 70)
    assert out["calls"] == 2  # 70 texts -> two full batches of 32


def test_markdown_reports_whether_nfr03_is_met():
    res = run(FakeService(), texts(), levels=(1,), per_level=10, warmup=1)
    res.update(url="http://x", health={"model_version": "m", "threshold": 0.5, "normalise": True},
               stamp="now", machine="cpu")
    md = markdown(res)
    assert "NFR-03" in md and "| 1 | 10 |" in md and "escalated to MiniLM" in md
