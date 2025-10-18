# -*- coding: utf-8 -*-
"""FastAPI patch: confidence, guardrails, metrics, audit export, Ask-HR, + debug & fallback."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import HTMLResponse, PlainTextResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import os, time, json, csv, io
from pathlib import Path
from common.day3_systems.guardrails import check_query, refusal_copy


from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(), override=True)

# --- Feature flags / env-configurable thresholds ---
ALLOW_AMBER = os.getenv("ALLOW_AMBER", "1") == "1"
CONF_GREEN = float(os.getenv("CONF_GREEN", "0.70"))
CONF_AMBER = float(os.getenv("CONF_AMBER", "0.30"))

# ---------- Robust imports (prefer relative, then absolute; final stub fallback) ----------
try:
    from .rag_engine import RAGEngine  # package import
except Exception:
    try:
        from day4_app.app.rag_engine import RAGEngine  # absolute import
    except Exception:
        class RAGEngine:  # minimal stub so server can start
            def query(self, query: str, top_k: int = 3, filter_dict=None):
                return {"answer": "", "contexts": [], "cached": False}
            def retrieve_context(self, *a, **kw): return []

try:
    from .confidence import confidence_from_scores, DEFAULT_THRESHOLDS
except Exception:
    try:
        from day4_app.app.confidence import confidence_from_scores, DEFAULT_THRESHOLDS  # type: ignore
    except Exception:
        DEFAULT_THRESHOLDS = {"GREEN": 0.7, "AMBER": 0.3}
        def confidence_from_scores(scores: List[float], thresholds: Dict[str, float] | None = None):
            th = thresholds or DEFAULT_THRESHOLDS
            m = max(scores) if scores else 0.0
            lvl = "GREEN" if m >= th["GREEN"] else "AMBER" if m >= th["AMBER"] else "RED"
            return {"level": lvl, "max_score": m, "thresholds": th}

# Apply env overrides to thresholds if present
try:
    DEFAULT_THRESHOLDS["GREEN"] = CONF_GREEN
    DEFAULT_THRESHOLDS["AMBER"] = CONF_AMBER
except Exception:
    DEFAULT_THRESHOLDS = {"GREEN": CONF_GREEN, "AMBER": CONF_AMBER}

try:
    from .metrics import summary as metrics_summary
except Exception:
    def metrics_summary():
        return {"requests": 0, "avg_latency_ms": 0}

try:
    from day3_systems.guardrails import check_query, refusal_copy
except Exception:
    # if guardrails not present, allow everything (degraded mode)
    def check_query(q: str):
        return True, "ok"
    def refusal_copy(reason: str):
        return "I can’t help with that request."

LOG_PATH = Path(__file__).resolve().parents[2] / "logs" / "queries.jsonl"
TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"
STATIC_DIR = Path(__file__).resolve().parents[1] / "static"

app = FastAPI(title="Kickstart RAG", version="1.2.0")

# Static (ignore if not present)
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

rag_engine = RAGEngine()

class QueryRequest(BaseModel):
    query: str
    top_k: Optional[int] = 3
    filter: Optional[Dict[str, Any]] = None
    version: Optional[str] = None
    user_id: Optional[str] = None
    fallback: Optional[bool] = False  # allow non-RAG answer when confidence is RED

class QueryResponse(BaseModel):
    answer: str
    contexts: list
    cached: bool
    confidence: Dict[str, Any]

def _require_key(x_api_key: Optional[str] = None):
    expected = os.getenv("API_KEY")
    if expected and x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid API key")

def _log_event(payload: Dict[str, Any]):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")

@app.get("/", response_class=HTMLResponse)
def home():
    html_path = TEMPLATES_DIR / "index.html"
    html = html_path.read_text(encoding="utf-8") if html_path.exists() else "<h1>Kickstart RAG</h1>"
    return HTMLResponse(html)

@app.get("/health")
def health():
    return {"status": "ok", "index": os.getenv("PINECONE_INDEX", "rag-course")}

@app.get("/api/metrics")
def api_metrics():
    return metrics_summary()

@app.get("/api/debug/config")
def debug_config():
    return {
        "ALLOW_AMBER": ALLOW_AMBER,
        "thresholds": DEFAULT_THRESHOLDS,
    }

@app.post("/api/admin/cache/clear")
def admin_cache_clear():
    """Best-effort cache clear (no-op if the engine has no cache)."""
    try:
        cache_obj = getattr(rag_engine, "cache", None)
        if cache_obj is None:
            return {"ok": True, "cleared": False, "note": "no cache attribute on engine"}
        if hasattr(cache_obj, "clear"):
            cache_obj.clear()
        else:
            # dict or custom
            try:
                cache_obj.clear()  # dict-like
            except Exception:
                setattr(rag_engine, "cache", {})
        return {"ok": True, "cleared": True}
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

@app.get("/api/audit/export", response_class=PlainTextResponse)
def audit_export():
    """Export CSV: user_id, ts, version, sources"""
    rows = []
    if LOG_PATH.exists():
        for line in LOG_PATH.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                j = json.loads(line)
            except Exception:
                continue
            rows.append(j)

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["user_id", "ts", "version", "sources"])
    for r in rows:
        sources = ";".join(r.get("sources", []))
        w.writerow([r.get("user_id",""), r.get("ts",""), r.get("version",""), sources])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")

@app.post("/api/handoff/ask-hr")
def ask_hr_handoff(req: QueryRequest):
    """Build prefilled email + Slack message with cites and context."""
    cites = req.filter.get("sources", []) if req.filter else []
    email_subject = f"Ask-HR: {req.query[:60]}"
    email_body = "Hello HR Team,\n\nPlease review the following question and context.\n\nQuestion:\n{q}\n\nCitations:\n{c}\n\nThanks.".format(
        q=req.query, c="\n".join(f"- {s}" for s in cites) or "- (no cites provided)"
    )
    slack_text = f"*Ask-HR*: {req.query}\nCitations:\n" + ("\n".join(f"• {s}" for s in cites) or "• (no cites provided)")
    return {"email": {"subject": email_subject, "body": email_body}, "slack": {"text": slack_text}}

# ---------- Debug search endpoint ----------
@app.post("/api/debug/search")
def debug_search(req: QueryRequest):
    ctxs = rag_engine.retrieve_context(req.query, top_k=req.top_k or 3, filter_dict=req.filter)
    preview = [
        {"score": round(c.get("score", 0.0), 3), "source": c.get("source", "unknown"), "preview": (c.get("text","")[:160])}
        for c in ctxs
    ]
    return JSONResponse(preview)

@app.post("/api/query", response_model=QueryResponse)
def query_endpoint(req: QueryRequest, x_api_key: Optional[str] = Header(default=None)):
    _require_key(x_api_key)
    allowed, reason = check_query(req.query)
    if not allowed:
        conf = {"level": "RED", "max_score": 0.0, "thresholds": DEFAULT_THRESHOLDS}
        return QueryResponse(answer=refusal_copy(reason), contexts=[], cached=False, confidence=conf)

    start = time.time()
    result = rag_engine.query(query=req.query, top_k=req.top_k or 3, filter_dict=req.filter)

    contexts = result.get("contexts", []) or []
    scores = [c.get("score", 0.0) for c in contexts]
    # Some confidence modules expect thresholds, some don't — pass both ways
    try:
        conf = confidence_from_scores(scores, DEFAULT_THRESHOLDS)  # preferred
    except TypeError:
        conf = confidence_from_scores(scores)  # fallback

    # ----- Refusal logic with ALLOW_AMBER support -----
    if conf["level"] == "RED" and not req.fallback:
        ans = refusal_copy("low_confidence")
        contexts = []  # hide contexts on hard refuse
    elif conf["level"] == "AMBER" and not ALLOW_AMBER:
        ans = refusal_copy("low_confidence")
        contexts = []
    else:
        # If RED + fallback=True and no contexts, synthesize a minimal context to let LLM answer
        if conf["level"] == "RED" and req.fallback and not contexts:
            contexts = [{"text": "No RAG context available.", "source": "NO_CONTEXT", "score": 0.0, "metadata": {}}]
        ans = result.get("answer", "") or ""

    cached = result.get("cached", False)
    latency_ms = int((time.time() - start) * 1000)
    sources = [c.get("source","unknown") for c in contexts]

    _log_event({
        "ts": int(time.time()),
        "user_id": req.user_id,
        "version": req.version,
        "latency_ms": latency_ms,
        "cached": cached,
        "sources": sources,
        "confidence": conf,
        "cost_total": result.get("cost_total")
    })
    return QueryResponse(answer=ans, contexts=contexts, cached=cached, confidence=conf)
