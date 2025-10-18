# -*- coding: utf-8 -*-
"""Confidence scoring & thresholds for RAG results."""
from __future__ import annotations
from typing import Dict, List

DEFAULT_THRESHOLDS = {"GREEN": 0.70, "AMBER": 0.30}

def confidence_from_scores(scores: List[float], thresholds: Dict[str, float] = None) -> Dict:
    if not scores:
        return {"level": "RED", "max_score": 0.0, "thresholds": thresholds or DEFAULT_THRESHOLDS}
    th = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        th.update(thresholds)
    mx = max(scores)
    if mx >= th["GREEN"]:
        level = "GREEN"
    elif mx >= th["AMBER"]:
        level = "AMBER"
    else:
        level = "RED"
    return {"level": level, "max_score": round(mx, 4), "thresholds": th}
