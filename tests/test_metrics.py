# -*- coding: utf-8 -*-
import json, time
from pathlib import Path
from day4_app.app.metrics import summary, LOG_PATH

def test_metrics_summary_handles_empty():
    # ensure empty state
    if LOG_PATH.exists(): LOG_PATH.unlink()
    s = summary()
    assert s["count"] == 0 and s["p95_ms"] is None

def test_metrics_summary_with_data(tmp_path, monkeypatch):
    # Write fake logs
    data = [
        {"latency_ms": 100, "cached": False},
        {"latency_ms": 200, "cached": True},
        {"latency_ms": 300, "cached": False},
        {"latency_ms": 400, "cached": True},
        {"latency_ms": 500, "cached": False},
    ]
    fake = tmp_path / "queries.jsonl"
    fake.write_text("\n".join(json.dumps(d) for d in data), encoding="utf-8")

    # Redirect LOG_PATH to fake
    from day4_app.app import metrics as m
    monkeypatch.setattr(m, "LOG_PATH", fake)

    s = m.summary()
    assert s["count"] == 5
    assert s["p95_ms"] == 500
    assert 0.0 <= (s["cache_hit_rate"] or 0.0) <= 1.0
