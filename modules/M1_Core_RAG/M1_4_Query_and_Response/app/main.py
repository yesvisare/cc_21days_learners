# main.py
# FastAPI app for RAG21d — M1/M2/M3/M4 endpoints (+ P2 polish & pre-warm)
# - Confidence gating (GREEN/AMBER/RED) with ALLOW_AMBER
# - Strict versioning compatible (ALLOW_VERSION_FALLBACK)
# - Citations deduped by source; UTF-8 cleanup for titles/snippets
# - Metrics endpoint + simple LRU cache
# - Audit CSV export
# - Debug endpoints: config, search, index_stats
# - P2: polished refusal copy + friendly handoff
# - P2: cache pre-warm on startup + admin trigger
# - Patch: prewarm config search order prefers common/config/prewarm_json.json

# main.py
# FastAPI app for RAG21d — M1/M2/M3/M4 endpoints (+ P2 polish & pre-warm)
# - Confidence gating (GREEN/AMBER/RED) with ALLOW_AMBER
# - Versioning: can be disabled via SINGLE_VERSION_MODE (ignores metadata)
# - Citations deduped by source; UTF-8 cleanup for titles/snippets
# - Metrics endpoint + simple LRU cache
# - Audit CSV export
# - Debug endpoints: config, search, index_stats, prewarm config
# - P2: polished refusal copy + friendly handoff
# - P2: cache pre-warm on startup + admin trigger
# - Patch: prewarm config search order prefers common/config/prewarm_json.json

# main.py
# RAG21d FastAPI — M1/M2/M3/M4 endpoints with P2 polish
# - Explicit .env load (override=True) so root .env always wins
# - Confidence gating (GREEN/AMBER/RED) with ALLOW_AMBER
# - Versioning toggle + single-version mode
# - Citations deduped by source; UTF-8 cleanup
# - /api/metrics endpoint + simple LRU cache
# - Audit CSV export
# - Debug endpoints: config, search, index_stats, prewarm config
# - Cache pre-warm (startup + admin trigger)

from __future__ import annotations

import os, time, json, csv, math, threading, asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, Body, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# app/main.py
from fastapi import FastAPI
from middleware.reliability import ReliabilityMiddleware

app = FastAPI()
app.add_middleware(ReliabilityMiddleware)

# ---------- .env loading (force root .env to win) ----------
def _load_root_env() -> Path:
    """Locate repo root and load .env with override=True."""
    from dotenv import load_dotenv  # ensure `pip install python-dotenv`
    here = Path(__file__).resolve()
    # climb up a few levels until we find a .env (repo root)
    candidates = [here.parent, here.parent.parent, here.parent.parent.parent, here.parent.parent.parent.parent]
    env_path = None
    for base in candidates:
        p = base / ".env"
        if p.exists():
            env_path = p
            break
    if env_path is None:
        # fallback: current working directory
        env_path = Path.cwd() / ".env"
    load_dotenv(env_path, override=True)
    return env_path

try:
    _ENV_PATH = _load_root_env()
except Exception:
    _ENV_PATH = Path("")

# ---------- Engine import (robust) ----------
try:
    # side-by-side import
    from .rag_engine import RAGEngine
except Exception:
    # plain import if running in a flat app/
    from rag_engine import RAGEngine

# ---------- Configuration ----------
ENV = os.environ

GREEN_THRESHOLD = float(ENV.get("GREEN_THRESHOLD", ENV.get("CONF_GREEN", "0.7")))
AMBER_THRESHOLD = float(ENV.get("AMBER_THRESHOLD", ENV.get("CONF_AMBER", "0.3")))
ALLOW_AMBER = bool(int(ENV.get("ALLOW_AMBER", "1")))

DEFAULT_VERSION = ENV.get("DEFAULT_POLICY_VERSION", "1.0")
ALLOW_VERSION_FALLBACK = bool(int(ENV.get("ALLOW_VERSION_FALLBACK", "1")))
NAMESPACE = ENV.get("PINECONE_NAMESPACE", "kickstart")

# Single-version mode — ignore version metadata entirely
SINGLE_VERSION_MODE = bool(int(ENV.get("SINGLE_VERSION_MODE", "0")))

CACHE_SIZE = int(ENV.get("RAG_CACHE_SIZE", "128"))
CACHE_TTL = int(ENV.get("RAG_CACHE_TTL", "600"))  # seconds

AUDIT_LOG = ENV.get("AUDIT_CSV_PATH", "logs/audit.csv")
if os.path.dirname(AUDIT_LOG):
    os.makedirs(os.path.dirname(AUDIT_LOG), exist_ok=True)

# ---------- Prewarm config ----------
PREWARM_CONFIG_PATHS = [
    Path("common/config/prewarm_json.json"),
    Path("common/config/prewarm.json"),
    Path("config/prewarm.json"),
]
PREWARM_LOG_PATH = Path("logs/prewarm.log")
_LAST_PREWARM_CONFIG_PATH: Optional[str] = None

# ---------- Utilities ----------
def sanitize_text(s: Optional[str]) -> Optional[str]:
    if not s:
        return s
    repl = {
        "â€“": "–", "â€”": "—", "â€˜": "‘", "â€™": "’", "â€œ": "“", "â€\x9d": "”",
        "â€³": "″", "â€¢": "•", "â€¦": "…", "Â": "", "â€\x90": "", "â": "", "\u2011": "-", "\u0026": "&",
    }
    for k, v in repl.items():
        s = s.replace(k, v)
    return s

def confidence_from_scores(scores: List[float], thr: Tuple[float, float]) -> Dict[str, Any]:
    if not scores:
        return {"level": "red", "max_score": 0.0}
    mx = max(scores)
    green, amber = thr
    if mx >= green:
        return {"level": "green", "max_score": round(mx, 4)}
    if mx >= amber:
        return {"level": "amber", "max_score": round(mx, 4)}
    return {"level": "red", "max_score": round(mx, 4)}

def dedupe_citations(contexts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, cites = set(), []
    for c in contexts:
        src = (c.get("source") or "").strip()
        key = src.lower()
        if not key or key in seen:
            continue
        seen.add(key)
        cites.append({
            "id": src.replace("\\", "/"),
            "title": sanitize_text(c.get("metadata", {}).get("title") or c.get("title") or src.split("/")[-1]),
            "url": c.get("url"),
            "score": float(c.get("score", 0.0)),
        })
    return cites

def refusal_copy(kind: str) -> str:
    messages = {
        "low_confidence": ("I don't have high confidence on this. I’ve prepared a quick summary for HR to review with you."),
        "guardrails": ("I can’t help with that type of request. If it’s a policy question, try rephrasing or contact HR."),
        "sensitive": ("This touches sensitive personal info. Please contact HR directly or use the confidential hotline."),
        "injection": ("Something looks off in the request. If it’s a policy question, ask it plainly, or reach Compliance."),
        "out_of_scope": ("That’s outside my lane. I cover company policies on compliance, ethics, and conduct."),
    }
    if kind in ("amber", "red"):
        kind = "low_confidence"
    return messages.get(kind, "I’m unable to answer confidently. Please contact HR or Compliance for guidance.")

def build_friendly_handoff_message(question: str, level: str, citations: List[Dict[str, Any]]) -> str:
    level_l = (level or "").lower()
    if level_l == "red":
        confidence_phrase = "VERY LOW CONFIDENCE"
        urgency = "This likely indicates a coverage gap."
    elif level_l == "amber":
        confidence_phrase = "MODERATE CONFIDENCE"
        urgency = "Employee may benefit from tailored guidance."
    else:
        confidence_phrase = "UNCERTAIN CONFIDENCE"
        urgency = "Please review to ensure accuracy."
    if citations:
        sources_text = "\n".join([f"  • {c.get('title', 'Unknown')} (relevance: {float(c.get('score', 0.0)):.2f})" for c in citations[:3]])
    else:
        sources_text = "  • No relevant policy sources found"
    return (
        "Employee Question (AI Assistant Handoff)\n\n"
        f"Question: {question}\n\n"
        f"Confidence Level: {confidence_phrase}\n{urgency}\n\n"
        f"Relevant Policy Sources:\n{sources_text}\n\n"
        "Action Requested:\nPlease reach out to the employee with accurate guidance.\n\n"
        "---\nThis message was generated by the AI Policy Assistant.\n"
    )

def _build_handoff_payload(question: str, level: str, citations: List[Dict[str, Any]]) -> Dict[str, Any]:
    friendly_message = build_friendly_handoff_message(question, level, citations)
    level_l = (level or "").lower()
    subject = (
        "[URGENT] Employee Policy Question - Low Confidence" if level_l == "red"
        else "[Review Needed] Employee Policy Question" if level_l == "amber"
        else "[FYI] Employee Policy Question"
    )
    top_refs = [f"• {c.get('title','source')}" for c in citations[:3]]
    refs_block = "\n".join(top_refs) if top_refs else "• No sources found"
    slack_message = (
        f"*{subject}*\n\n"
        f"*Question:* {question}\n\n"
        f"*Confidence:* {level.upper()}\n\n"
        f"*Top Sources:*\n{refs_block}\n\n"
        f"_AI Assistant needs human review_"
    )
    return {
        "reason": "low_confidence" if level_l in ("amber", "red") else "policy_guard",
        "confidence_level": level_l,
        "channels": {
            "email": {
                "to": os.getenv("ASK_HR_EMAIL", os.getenv("HANDOFF_EMAIL", "hr@example.com")),
                "cc": os.getenv("ASK_HR_CC", "compliance@example.com"),
                "subject": subject,
                "body": friendly_message,
                "priority": "high" if level_l == "red" else "normal",
            },
            "slack": {
                "webhook_url": os.getenv("SLACK_WEBHOOK_URL", ""),
                "channel": os.getenv("SLACK_HR_CHANNEL", "#hr-inquiries"),
                "text": slack_message,
                "username": "Policy Assistant",
                "icon_emoji": ":warning:" if level_l == "red" else ":question:",
            },
        },
        "preview": friendly_message,
        "metadata": {
            "timestamp": datetime.utcnow().isoformat(),
            "question_length": len(question),
            "citation_count": len(citations),
            "top_score": float(citations[0].get("score", 0)) if citations else 0.0,
        }
    }

# ---------- LRU cache ----------
class LRUCache:
    def __init__(self, capacity: int, ttl: int):
        self.capacity, self.ttl = capacity, ttl
        self.store: Dict[str, Tuple[float, Any]] = {}
        self.order: List[str] = []
        self.lock = threading.Lock()

    def _evict(self):
        while len(self.order) > self.capacity:
            k = self.order.pop(0)
            self.store.pop(k, None)

    def get(self, key: str):
        now = time.time()
        with self.lock:
            if key in self.store:
                ts, val = self.store[key]
                if now - ts <= self.ttl:
                    if key in self.order:
                        self.order.remove(key)
                    self.order.append(key)
                    return val
                self.store.pop(key, None)
                if key in self.order:
                    self.order.remove(key)
        return None

    def set(self, key: str, value: Any):
        with self.lock:
            if key in self.order:
                self.order.remove(key)
            self.order.append(key)
            self.store[key] = (time.time(), value)
            self._evict()

CACHE = LRUCache(CACHE_SIZE, CACHE_TTL)

# ---------- Metrics ----------
REQ_COUNT = 0
CACHE_HITS = 0
LAT_MS: List[float] = []
METRICS_LOCK = threading.Lock()

def record_metrics(lat_ms: float, cache_hit: bool):
    global REQ_COUNT, CACHE_HITS
    with METRICS_LOCK:
        REQ_COUNT += 1
        if cache_hit:
            CACHE_HITS += 1
        LAT_MS.append(lat_ms)
        if len(LAT_MS) > 1000:
            del LAT_MS[:len(LAT_MS) - 1000]

# ---------- App ----------
app = FastAPI(title="RAG21d API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

# ---------- Engine ----------
ENGINE = RAGEngine(namespace=NAMESPACE)

# ---------- Schemas ----------
class QueryIn(BaseModel):
    query: str
    top_k: Optional[int] = 6
    fallback: Optional[bool] = True
    policy_version: Optional[str] = None  # ignored in SINGLE_VERSION_MODE

# ---------- Internal query helper ----------
def rag_call(q: str, k: int = 6, version: Optional[str] = None) -> Dict[str, Any]:
    v = (version or DEFAULT_VERSION).strip() if version is not None else DEFAULT_VERSION
    if SINGLE_VERSION_MODE:
        v = None  # ignore version metadata entirely

    cache_v = v if v is not None else "*"
    cache_key = json.dumps({"q": q, "k": k, "v": cache_v}, sort_keys=True)

    cached = CACHE.get(cache_key)
    if cached is not None:
        return {**cached, "cached": True}

    result = ENGINE.query(q, k, policy_version=v, allow_fallback=(ALLOW_VERSION_FALLBACK and not SINGLE_VERSION_MODE))
    result.setdefault("answer", "")
    result.setdefault("contexts", [])
    result.setdefault("confidence", {"level": "RED", "max_score": 0.0})
    result["cached"] = False

    CACHE.set(cache_key, result)
    return result

# ---------- Pre-warm helpers ----------
def _load_prewarm_config() -> Dict[str, Any]:
    global _LAST_PREWARM_CONFIG_PATH
    override = os.getenv("PREWARM_CONFIG_PATH")
    if override:
        p = Path(override)
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                _LAST_PREWARM_CONFIG_PATH = str(p)
                return cfg
            except Exception:
                return {"enabled": False, "queries": []}
    for p in PREWARM_CONFIG_PATHS:
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                _LAST_PREWARM_CONFIG_PATH = str(p)
                return cfg
            except Exception:
                return {"enabled": False, "queries": []}
    _LAST_PREWARM_CONFIG_PATH = None
    return {"enabled": False, "queries": []}

def prewarm_cache_internal() -> Dict[str, Any]:
    cfg = _load_prewarm_config()
    if not cfg.get("enabled", False):
        return {"enabled": False, "queries_processed": 0, "config_path": _LAST_PREWARM_CONFIG_PATH}
    queries = cfg.get("queries", []) or []
    if not queries:
        return {"enabled": True, "queries_processed": 0, "config_path": _LAST_PREWARM_CONFIG_PATH}

    start = time.time()
    results, ok, err = [], 0, 0
    for i, qcfg in enumerate(queries, 1):
        qtext = (qcfg.get("query") or "").strip()
        top_k = int(qcfg.get("top_k", 6))
        desc = qcfg.get("description", "")
        if not qtext:
            continue
        try:
            t0 = time.time()
            res = rag_call(qtext, top_k, DEFAULT_VERSION)
            ms = (time.time() - t0) * 1000.0
            contexts = res.get("contexts", [])
            max_score = max((float(c.get("score", 0.0)) for c in contexts), default=0.0)
            results.append({
                "index": i, "query": qtext, "description": desc,
                "time_ms": round(ms, 2), "max_score": round(max_score, 4),
                "cached": res.get("cached", False), "success": True,
            })
            ok += 1
        except Exception as e:
            err += 1
            results.append({"index": i, "query": qtext, "description": desc, "error": str(e), "success": False})
        time.sleep(0.05)  # gentle rate limit

    stats = {
        "enabled": True,
        "queries_configured": len(queries),
        "queries_processed": ok + err,
        "success_count": ok,
        "error_count": err,
        "total_time_sec": round(time.time() - start, 2),
        "avg_time_ms": round(((time.time() - start) * 1000) / max(1, (ok + err)), 2),
        "timestamp": datetime.utcnow().isoformat(),
        "config_path": _LAST_PREWARM_CONFIG_PATH,
        "results": results,
    }
    if cfg.get("log_results", False):
        try:
            PREWARM_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(PREWARM_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(stats, ensure_ascii=False) + "\n")
        except Exception:
            pass
    return stats

@app.on_event("startup")
async def startup_prewarm():
    asyncio.create_task(asyncio.to_thread(prewarm_cache_internal))

@app.post("/api/admin/prewarm")
def trigger_prewarm(api_key: Optional[str] = Query(None, description="Admin API key")) -> Dict[str, Any]:
    required = os.getenv("ADMIN_API_KEY")
    if required and api_key != required:
        raise HTTPException(status_code=403, detail="Unauthorized")
    return prewarm_cache_internal()

@app.get("/api/debug/prewarm/config")
def prewarm_config_path() -> Dict[str, Any]:
    return {"path": _LAST_PREWARM_CONFIG_PATH}

# ---------- Endpoints ----------
@app.get("/health")
def health():
    try:
        ok, index_name, details = ENGINE.health()
        return {
            "ok": ok, "namespace": NAMESPACE, "index": index_name, "details": details,
            "default_version": None if SINGLE_VERSION_MODE else DEFAULT_VERSION,
            "allow_version_fallback": int(ALLOW_VERSION_FALLBACK and not SINGLE_VERSION_MODE),
            "allow_amber": int(ALLOW_AMBER),
            "single_version_mode": int(SINGLE_VERSION_MODE),
            "env_loaded_from": str(_ENV_PATH) if _ENV_PATH else "",
        }
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}

@app.get("/api/debug/config")
def debug_config():
    return {
        "ALLOW_AMBER": 1 if ALLOW_AMBER else 0,
        "GREEN_THRESHOLD": GREEN_THRESHOLD,
        "AMBER_THRESHOLD": AMBER_THRESHOLD,
        "namespace": NAMESPACE,
        "defaults": {"GREEN": 0.7, "AMBER": 0.3},
        "has_guardrails": True,
        "ALLOW_VERSION_FALLBACK": 1 if (ALLOW_VERSION_FALLBACK and not SINGLE_VERSION_MODE) else 0,
        "default_version": None if SINGLE_VERSION_MODE else DEFAULT_VERSION,
        "single_version_mode": 1 if SINGLE_VERSION_MODE else 0,
    }

@app.get("/api/debug/index_stats")
def index_stats():
    try:
        return ENGINE.index_stats()
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}

@app.post("/api/debug/search")
def debug_search(payload: QueryIn):
    q = payload.query.strip()
    k = payload.top_k or 6
    version = (payload.policy_version or DEFAULT_VERSION).strip()
    if SINGLE_VERSION_MODE:
        version = None  # ignore version in single-mode

    # Use retrieve_context for broad compatibility
    results = ENGINE.retrieve_context(q, top_k=k, policy_version=version)
    if not results and (ALLOW_VERSION_FALLBACK and not SINGLE_VERSION_MODE):
        results = ENGINE.retrieve_context(q, top_k=k, policy_version=None)

    # Normalize output for previews
    for r in results:
        r["title"] = sanitize_text(r.get("title"))
        r["text"] = sanitize_text(r.get("text"))
        if "preview" not in r:
            r["preview"] = (r.get("text") or "")[:300]

    return {"query": q, "top_k": k, "results": results}

@app.get("/api/metrics")
def metrics():
    with METRICS_LOCK:
        count = REQ_COUNT
        hit_rate = (CACHE_HITS / count) if count else 0.0
        if LAT_MS:
            arr = sorted(LAT_MS)
            avg = sum(arr) / len(arr)
            def pct(p):
                if not arr:
                    return 0.0
                idx = max(0, min(len(arr)-1, int(math.ceil(p * len(arr)) - 1)))
                return arr[idx]
            return {
                "count": count, "cache_hit_rate": hit_rate,
                "avg_ms": avg, "p50_ms": pct(0.50), "p95_ms": pct(0.95),
                "sample_size": len(arr),
            }
        return {"count": count, "cache_hit_rate": hit_rate, "avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "sample_size": 0}

@app.get("/api/version")
def get_version():
    if SINGLE_VERSION_MODE:
        return {"mode": "single", "default_version": None}
    return {"default_version": DEFAULT_VERSION}

@app.post("/api/version")
def set_version(body: Dict[str, Any] = Body(...)):
    if SINGLE_VERSION_MODE:
        return {"mode": "single", "default_version": None}
    global DEFAULT_VERSION
    dv = body.get("default_version")
    if isinstance(dv, str) and dv.strip():
        DEFAULT_VERSION = dv.strip()
    return {"default_version": DEFAULT_VERSION}

def _audit_log(row: Dict[str, Any]) -> None:
    try:
        file_exists = os.path.exists(AUDIT_LOG)
        with open(AUDIT_LOG, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["timestamp","user_id","query","policy_version","top_sources","max_score","confidence_level","cached"])
            writer.writerow([
                row.get("timestamp",""), row.get("user_id",""), row.get("query",""),
                row.get("policy_version",""), row.get("top_sources",""),
                row.get("max_score",""), row.get("confidence_level",""),
                1 if row.get("cached") else 0
            ])
    except Exception:
        pass

@app.get("/api/audit/export")
def audit_export(since: Optional[str] = Query(None, description="ISO timestamp")):
    try:
        with open(AUDIT_LOG, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "timestamp,user_id,query,policy_version,top_sources,max_score,confidence_level,cached\r\n"

@app.post("/api/query")
def query(payload: QueryIn):
    start = time.time()
    q = payload.query.strip()
    k = payload.top_k or 6
    requested_version = payload.policy_version
    version = (requested_version or DEFAULT_VERSION).strip()
    if SINGLE_VERSION_MODE:
        version = None

    raw = rag_call(q, k, version)
    cache_hit = bool(raw.get("cached", False))

    contexts = raw.get("contexts") or []
    for c in contexts:
        c["title"] = sanitize_text(c.get("metadata", {}).get("title") or c.get("title"))
        c["text"] = sanitize_text(c.get("text"))

    scores = [float(c.get("score", 0.0)) for c in contexts]
    conf = confidence_from_scores(scores, (GREEN_THRESHOLD, AMBER_THRESHOLD))
    citations = dedupe_citations(contexts)

    if conf["level"] == "green":
        answer_text = raw.get("answer") or ""
    elif conf["level"] == "amber":
        answer_text = (raw.get("answer") or "") if ALLOW_AMBER else refusal_copy("low_confidence")
    else:
        answer_text = refusal_copy("low_confidence")

    handoff = None
    if conf["level"] in ("amber", "red"):
        handoff = _build_handoff_payload(q, conf["level"], citations)

    resp = {
        "answer": sanitize_text(answer_text),
        "citations": citations,
        "contexts": contexts,
        "cached": cache_hit,
        "confidence": {
            "level": conf["level"], "max_score": conf.get("max_score", 0.0),
            "thresholds": {"GREEN": GREEN_THRESHOLD, "AMBER": AMBER_THRESHOLD}
        },
        "version": None if SINGLE_VERSION_MODE else version,
    }
    if handoff:
        resp["handoff"] = handoff

    try:
        ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
        _audit_log({
            "timestamp": ts, "user_id": "", "query": q,
            "policy_version": None if SINGLE_VERSION_MODE else version,
            "top_sources": "|".join([c["id"] for c in citations]),
            "max_score": conf.get("max_score", 0.0), "confidence_level": conf["level"],
            "cached": cache_hit,
        })
    except Exception:
        pass

    record_metrics(lat_ms=(time.time() - start) * 1000.0, cache_hit=cache_hit)
    return resp
