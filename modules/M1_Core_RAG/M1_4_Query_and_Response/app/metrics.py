# -*- coding: utf-8 -*-
"""Metrics aggregator for logs/queries.jsonl (p95, avg, cache hit, cost/query)."""
from __future__ import annotations
from typing import Dict, Any, List
from pathlib import Path
import json

LOG_PATH = Path(__file__).resolve().parents[2] / "logs" / "queries.jsonl"

def _read() -> list[dict]:
    if not LOG_PATH.exists():
        return []
    rows = []
    with LOG_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            line=line.strip()
            if not line: 
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows

def summary() -> Dict[str, Any]:
    rows = _read()
    if not rows:
        return {"count": 0, "p95_ms": None, "avg_ms": None, "cache_hit_rate": None, "cost_per_query": None}
    lat = [r.get("latency_ms", 0) for r in rows if "latency_ms" in r]
    cache = [1 if r.get("cached") else 0 for r in rows if "cached" in r]
    costs = [r.get("cost_total", 0.0) for r in rows if "cost_total" in r]
    p95 = None
    if lat:
        lat_sorted = sorted(lat)
        idx = int(round(0.95 * (len(lat_sorted)-1)))
        p95 = lat_sorted[idx]
    avg = (sum(lat)/len(lat)) if lat else None
    hit = (sum(cache)/len(cache)) if cache else None
    cpp = (sum(costs)/len(costs)) if costs else None
    return {"count": len(rows), "p95_ms": p95, "avg_ms": avg, "cache_hit_rate": hit, "cost_per_query": cpp}
