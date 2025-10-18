# rag_engine.py
# RAG engine with namespace support, version filter, health/index_stats, and safe fallbacks.

from __future__ import annotations
import os
from typing import Any, Dict, List, Optional, Tuple

from openai import OpenAI
from pinecone import Pinecone

def _as_bool(val: Optional[str], default: bool = False) -> bool:
    if val is None:
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "y", "on")

def _clean(s: Optional[str]) -> str:
    if not s:
        return ""
    table = {
        "â€™": "’", "â€˜": "‘", "â€œ": "“", "â€ ": "”", "â€“": "–", "â€”": "—", "â€¢": "•",
        "Â ": " ", "Â": "", "\u2011": "-", "\\u0026": "&", " \u0026 ": " & ", "â": "—"
    }
    out = s
    for bad, good in table.items():
        out = out.replace(bad, good)
    return " ".join(out.split())

class RAGEngine:
    def __init__(
        self,
        namespace: Optional[str] = None,
        index_name: Optional[str] = None,
        embed_model: Optional[str] = None,
        chat_model: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        # Index + namespace
        self.index_name: str = index_name or os.getenv("PINECONE_INDEX", "rag-course")
        self.namespace: str = namespace or os.getenv("PINECONE_NAMESPACE", "kickstart")

        # Models
        self.embed_model: str = embed_model or os.getenv("EMBED_MODEL", "text-embedding-3-small")
        self.chat_model: str = chat_model or os.getenv("CHAT_MODEL", "gpt-4o-mini")

        # Thresholds (engine-local; app-level gating uses its own env too)
        self.th_green: float = float(os.getenv("CONF_GREEN", os.getenv("GREEN_THRESHOLD", 0.7)))
        self.th_amber: float = float(os.getenv("CONF_AMBER", os.getenv("AMBER_THRESHOLD", 0.3)))

        # Clients
        self.oclient = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        self.index = self.pc.Index(self.index_name)

    # ---------- diagnostics ----------
    def health(self) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            # light ping: describe stats (namespaces, counts)
            st = self.index.describe_index_stats(namespace=self.namespace)
            ok = bool(st)
            return ok, self.index_name, {
                "namespace": self.namespace,
                "total_vector_count": getattr(st, "total_vector_count", st.get("total_vector_count", None)),
            }
        except Exception as e:
            return False, self.index_name, {"error": f"{type(e).__name__}: {e}", "namespace": self.namespace}

    def index_stats(self) -> Dict[str, Any]:
        """
        Return JSON-serializable stats only (no raw SDK objects).
        """
        try:
            st = self.index.describe_index_stats(namespace=self.namespace)

            # Coerce to dict safely (pc3 is dict-like; still normalize)
            if hasattr(st, "to_dict"):
                st = st.to_dict()
            elif not isinstance(st, dict):
                try:
                    st = dict(st)
                except Exception:
                    st = {}

            total = st.get("total_vector_count")
            dim = st.get( "dimension")
            namespaces_raw = st.get("namespaces") or {}
            namespaces = list(namespaces_raw.keys()) if isinstance(namespaces_raw, dict) else None

            return {
                "ok": True,
                "index": self.index_name,
                "namespace": self.namespace,
                "total_vector_count": total,
                "dimension": dim,
                "namespaces": namespaces,
            }
        except Exception as e:
            return {
                "ok": False,
                "error": f"{type(e).__name__}: {e}",
                "index": self.index_name,
                "namespace": self.namespace,
            }

    # ---------- embeddings ----------
    def _embed(self, text: str) -> List[float]:
        t = (text or "").strip()
        if not t:
            return []
        resp = self.oclient.embeddings.create(model=self.embed_model, input=t)
        return resp.data[0].embedding  # type: ignore[no-any-return]

    # ---------- retrieval ----------
    def _version_filter(self, policy_version: Optional[str]) -> Optional[Dict[str, Any]]:
        if policy_version is None:
            return None
        v = policy_version.strip()
        if not v:
            return None
        # Pinecone filter syntax
        return {"version": {"$eq": v}}

    def retrieve_context(
        self,
        query: str,
        top_k: int = 5,
        policy_version: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        vec = self._embed(query)
        if not vec:
            return []
        res = self.index.query(
            vector=vec,
            top_k=top_k,
            include_metadata=True,
            namespace=self.namespace,
            filter=self._version_filter(policy_version),
        )
        hits: List[Dict[str, Any]] = []
        for m in getattr(res, "matches", []) or []:
            md = (m.metadata or {})  # type: ignore[assignment]
            text = md.get("chunk_text") or md.get("text") or md.get("content") or ""
            source = md.get("source") or md.get("file") or ""
            hits.append({
                "text": _clean(text),
                "score": float(getattr(m, "score", 0.0) or 0.0),
                "source": source,
                "metadata": md,
            })
        return hits

    # For /api/debug/search parity
    def search(self, query: str, top_k: int = 5, policy_version: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.retrieve_context(query, top_k=top_k, policy_version=policy_version)

    # ---------- LLM answer ----------
    def _llm_answer(self, query: str, contexts: List[Dict[str, Any]]) -> str:
        if not contexts:
            system = (
                "You are a concise compliance assistant. "
                "If source material is absent, answer briefly and note that policy references are not available."
            )
            ctx_block = "No policy excerpts available."
        else:
            system = (
                "You are a concise compliance assistant. Use ONLY the provided snippets. "
                "Quote minimally and include a parenthetical source path when you assert a policy rule."
            )
            previews: List[str] = []
            for c in contexts[:3]:
                src = c.get("source") or "unknown"
                snippet = (c.get("text") or "").strip()
                previews.append(f"[Source: {src}]\n{snippet}")
            ctx_block = "\n\n".join(previews)

        user = f"Question: {query}\n\nRelevant snippets:\n{ctx_block}\n\nAnswer in 2–4 sentences."

        chat = self.oclient.chat.completions.create(
            model=self.chat_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.2,
        )
        out = chat.choices[0].message.content or ""
        return _clean(out.strip())

    # ---------- scoring snapshot (optional to app) ----------
    def _confidence(self, max_score: float) -> Dict[str, Any]:
        if max_score >= self.th_green:
            level = "GREEN"
        elif max_score >= self.th_amber:
            level = "AMBER"
        else:
            level = "RED"
        return {"level": level, "max_score": float(max_score),
                "thresholds": {"GREEN": float(self.th_green), "AMBER": float(self.th_amber)}}

    # ---------- main query ----------
    def query(
        self,
        query: str,
        top_k: int = 6,
        policy_version: Optional[str] = None,
        allow_fallback: bool = False,
    ) -> Dict[str, Any]:
        matches = self.retrieve_context(query, top_k=top_k, policy_version=policy_version)

        if not matches and allow_fallback:
            # retry without version filter
            matches = self.retrieve_context(query, top_k=top_k, policy_version=None)

        max_score = max((m["score"] for m in matches), default=0.0)
        conf = self._confidence(max_score)

        # Let the app do gating/hand-off; engine always returns best effort
        answer = self._llm_answer(query, matches) if matches else ""
        contexts = [{
            "text": m["text"], "score": m["score"], "source": m["source"], "metadata": m.get("metadata", {})
        } for m in matches]

        return {"answer": answer, "contexts": contexts, "cached": False, "confidence": conf}
