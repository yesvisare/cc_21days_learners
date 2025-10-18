# -*- coding: utf-8 -*-
"""Simple, config-driven guardrails with refusal reasons."""
from __future__ import annotations
import json, re
from pathlib import Path
from typing import Tuple

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "guardrails.json"

def load_rules(path: Path = CONFIG_PATH) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    # compile regex-ish lowercased lists
    data["_compiled"] = {
        "sensitive": [s.lower() for s in data.get("sensitive_terms", [])],
        "injection": [s.lower() for s in data.get("prompt_injection_patterns", [])],
        "authority": [s.lower() for s in data.get("authority_only", [])],
    }
    return data

_RULES = load_rules()

def check_query(query: str) -> Tuple[bool, str]:
    """Return (allowed, reason_code). reason_code in {ok|sensitive|injection|authority}."""
    q = (query or "").lower()
    # order matters: injection > authority > sensitive (tune as needed)
    for pat in _RULES["_compiled"]["injection"]:
        if pat in q:
            return False, "injection"
    for pat in _RULES["_compiled"]["authority"]:
        if pat in q:
            return False, "authority"
    for pat in _RULES["_compiled"]["sensitive"]:
        if pat in q:
            return False, "sensitive"
    return True, "ok"

def refusal_copy(reason: str) -> str:
    return _RULES.get("refusal_copy", {}).get(reason, "I can’t help with that request.")
