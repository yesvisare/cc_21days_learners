# -*- coding: utf-8 -*-
from fastapi.testclient import TestClient
from day4_app.app.main_patch import app

# Monkeypatch RAGEngine.query to avoid external calls
class DummyEngine:
    def query(self, query: str, top_k: int = 3, filter_dict=None):
        ctx = [
            {"text": "RAG stands for Retrieval Augmented Generation.", "score": 0.82, "source": "doc://sample#1"}
        ]
        return {"answer": "RAG is Retrieval Augmented Generation.", "contexts": ctx, "cached": False}

def test_query_endpoint_monkeypatch(monkeypatch):
    import day4_app.app.main_patch as mp
    monkeypatch.setattr(mp, "rag_engine", DummyEngine())

    client = TestClient(app)
    r = client.post("/api/query", json={"query":"What is RAG?"})
    assert r.status_code == 200
    j = r.json()
    assert j["confidence"]["level"] == "GREEN"
    assert j["contexts"][0]["source"] == "doc://sample#1"

def test_audit_export(tmp_path, monkeypatch):
    import json
    import day4_app.app.main_patch as mp
    fake = tmp_path / "queries.jsonl"
    fake.write_text(json.dumps({"ts":1,"user_id":"u","version":"v1","sources":["s"]})+"\n", encoding="utf-8")
    monkeypatch.setattr(mp, "LOG_PATH", fake)

    client = TestClient(app)
    r = client.get("/api/audit/export")
    assert r.status_code == 200
    assert "user_id,ts,version,sources" in r.text
