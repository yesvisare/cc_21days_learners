# -*- coding: utf-8 -*-
"""Simple in-memory cache for query results."""

import hashlib
import json
from datetime import datetime, timedelta
from typing import Any, Optional

class SimpleCache:
    """Simple in-memory cache for query results."""
    def __init__(self, ttl_seconds: int = 3600):
        self.cache = {}
        self.ttl_seconds = ttl_seconds

    def _hash_key(self, query: str) -> str:
        return hashlib.md5(query.lower().encode()).hexdigest()

    def get(self, query: str) -> Optional[Any]:
        key = self._hash_key(query)
        if key not in self.cache:
            return None
        entry = self.cache[key]
        if datetime.now() > entry["expires"]:
            del self.cache[key]
            return None
        entry["hits"] += 1
        return entry["value"]

    def set(self, query: str, value: Any):
        key = self._hash_key(query)
        self.cache[key] = {
            "value": value,
            "expires": datetime.now() + timedelta(seconds=self.ttl_seconds),
            "created": datetime.now(),
            "hits": 0
        }

    def clear(self):
        self.cache.clear()

    def get_stats(self):
        total_entries = len(self.cache)
        total_hits = sum(entry["hits"] for entry in self.cache.values())
        return {
            "entries": total_entries,
            "total_hits": total_hits,
            "memory_estimate_kb": len(json.dumps(self.cache, default=str)) / 1024
        }
