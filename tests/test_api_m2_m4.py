import os
import importlib
import time
from typing import Dict, Any
import pytest
from fastapi.testclient import TestClient

# IMPORTANT:
# These tests monkeypatch the RAG call + confidence calculator so we don't hit
# Pinecone/OpenAI during CI. They also poke the in-memory cache and metrics.


def reload_main_with_env(env_overrides: Dict[str, str] | None = None):
    # Set/override env vars for this test run
    if env_overrides:
        for k, v in env_overrides.items():
            os.environ[k] = v

    # Import (or reload) the app module
    from modules.M1_Core_RAG.M1_4_Query_and_Response.app import main
    importlib.reload(main)
    return main


@pytest.fixture
def app_ready():
    # Keep amber allowed by default so "answer + handoff" is possible too
    main = reload_main_with_env({
        "ALLOW_AMBER": "1",          # allow amber to proceed (answer + handoff hint)
        "GREEN_THRESHOLD": "0.60",   # matches your current config
        "AMBER_THRESHOLD": "0.30",
        # dial cache small-ish to observe hit-rate easily
        "RAG_CACHE_SIZE": "8",
        "RAG_CACHE_TTL": "120",
    })

    # Monkeypatch the engine call to avoid external dependencies.
    # We'll return a deterministic set: answer + 3 contexts with known scores.
    call_counter = {"n": 0}

    def fake_rag_call(q: str, k: int):
        call_counter["n"] += 1
        # default "amber-ish" scores: top around 0.42
        contexts = [
            {"title": "Doc A", "source": "common/data/md/anti-bribery-and-corruption.md", "score": 0.4177, "metadata": {"title": "Anti-Bribery & Corruption (ABAC) Policy"}},
            {"title": "Doc B", "source": "common/data/md/code-of-conduct.md", "score": 0.2717, "metadata": {"title": "Code of Conduct"}},
            {"title": "Doc C", "source": "common/data/md/whistleblowing-policy.md", "score": 0.2560, "metadata": {"title": "Speak-Up & Non-Retaliation Policy"}},
        ]
        return {"answer": f"dummy answer for: {q}", "contexts": contexts, "cached": False}

    main.rag_call = fake_rag_call  # patch
    main.CACHE.store.clear()       # clear cache between tests
    # also reset metrics
    with main.METRICS_LOCK:
        main.REQ_COUNT = 0
        main.CACHE_HITS = 0
        main.LAT_MS.clear()

    client = TestClient(main.app)
    return main, client, call_counter


def test_metrics_endpoint_exists(app_ready):
    main, client, _ = app_ready
    resp = client.get("/metrics")
    assert resp.status_code == 200
    j = resp.json()
    # minimal shape check
    for key in ("count", "cache_hit_rate", "avg_ms", "p50_ms", "p95_ms", "sample_size"):
        assert key in j


def test_cache_increases_hit_rate(app_ready):
    main, client, counter = app_ready

    # First query (cache miss)
    r1 = client.post("/api/query", json={"query": "facilitation payments", "top_k": 6})
    assert r1.status_code == 200

    # Second identical query (should hit cache)
    r2 = client.post("/api/query", json={"query": "facilitation payments", "top_k": 6})
    assert r2.status_code == 200

    # Engine should have been called exactly once
    assert counter["n"] == 1, "rag_call should be used once; second call served from cache"

    # Metrics should show at least one cache hit
    m = client.get("/metrics").json()
    assert m["count"] >= 2
    assert m["cache_hit_rate"] > 0.0


def test_amber_allowed_returns_answer_plus_handoff_hint(app_ready, monkeypatch):
    main, client, _ = app_ready

    # Force "amber" confidence regardless of scores to be deterministic
    def fake_confidence(_scores, _thr):
        return {"level": "amber", "max_score": 0.42}
    monkeypatch.setattr(main, "confidence_from_scores", fake_confidence)

    r = client.post("/api/query", json={"query": "ABAC question?", "top_k": 6, "fallback": False})
    j = r.json()
    assert r.status_code == 200
    assert j["confidence"]["level"] == "amber"
    # Because ALLOW_AMBER=1, we should still see the "answer", plus a handoff suggestion block
    assert "answer" in j and j["answer"].startswith("dummy answer")
    assert "handoff" in j and "channels" in j["handoff"]


def test_amber_refusal_when_allow_amber_false(monkeypatch):
    # Reload app with ALLOW_AMBER=0 to enforce refusal for amber
    main = reload_main_with_env({
        "ALLOW_AMBER": "0",
        "GREEN_THRESHOLD": "0.60",
        "AMBER_THRESHOLD": "0.30",
    })
    # Patch rag + confidence + refusal_copy to make output predictable
    def fake_rag_call(q: str, k: int):
        return {"answer": f"dummy answer for: {q}", "contexts": [{"source": "x", "score": 0.42}], "cached": False}
    main.rag_call = fake_rag_call

    def fake_confidence(_scores, _thr):
        return {"level": "amber", "max_score": 0.42}
    main.confidence_from_scores = fake_confidence

    main.refusal_copy = lambda kind: "LOW_CONF_REFUSAL"

    # Reset cache + metrics
    main.CACHE.store.clear()
    with main.METRICS_LOCK:
        main.REQ_COUNT = 0
        main.CACHE_HITS = 0
        main.LAT_MS.clear()

    client = TestClient(main.app)
    r = client.post("/api/query", json={"query": "edge case?", "top_k": 6, "fallback": False})
    j = r.json()
    assert r.status_code == 200
    assert j["confidence"]["level"] == "amber"
    # Since ALLOW_AMBER=0, the endpoint should refuse and provide a handoff payload
    assert j["answer"] == "LOW_CONF_REFUSAL"
    assert "handoff" in j


def test_red_always_refuses(monkeypatch, app_ready):
    main, client, _ = app_ready

    # Force "red"
    def fake_confidence(_scores, _thr):
        return {"level": "red", "max_score": 0.12}
    monkeypatch.setattr(main, "confidence_from_scores", fake_confidence)

    # Make refusal copy predictable
    main.refusal_copy = lambda kind: "LOW_CONF_REFUSAL"

    r = client.post("/api/query", json={"query": "gibberish?", "top_k": 6, "fallback": False})
    j = r.json()
    assert r.status_code == 200
    assert j["confidence"]["level"] == "red"
    assert j["answer"] == "LOW_CONF_REFUSAL"
    assert "handoff" in j
