import requests


def test_health():
r = requests.get("http://127.0.0.1:8000/health", timeout=10)
assert r.status_code == 200
assert r.json().get("status") == "healthy"




def test_query_basic():
r = requests.post("http://127.0.0.1:8000/api/query", json={"query": "facilitation payments", "top_k": 5, "fallback": True}, timeout=30)
assert r.status_code == 200
data = r.json()
assert "citations" in data and isinstance(data["citations"], list)
assert "confidence" in data