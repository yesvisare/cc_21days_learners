# -*- coding: utf-8 -*-
"""
Advanced ingestion: loads PDFs + Markdown from configurable folders,
chunks, embeds with OpenAI, and upserts to Pinecone using a namespace.
"""
from __future__ import annotations

# OLD:
# from chunker import SmartChunker
# from loaders.markdown_loader import MarkdownLoader
# from loaders.pdf_loader import PDFLoader
# from loaders.web_loader import WebLoader

# NEW (relative to this folder):
from .chunker import SmartChunker
from .loaders.markdown_loader import MarkdownLoader
from .loaders.pdf_loader import PDFLoader
from .loaders.web_loader import WebLoader

import os, math, time, hashlib
from pathlib import Path
from typing import List, Dict

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(), override=True)

from openai import OpenAI
from pinecone import Pinecone


#from chunker import SmartChunker
#from loaders.pdf_loader import PDFLoader
#from loaders.markdown_loader import MarkdownLoader
#from loaders.web_loader import WebLoader  # optional

# ----------------- Metadata sanitizer -----------------
ALLOWED_SCALARS = (str, int, float, bool)

def sanitize_metadata(meta: Dict) -> Dict:
    """Make sure metadata only contains Pinecone-legal values."""
    clean: Dict[str, object] = {}
    for k, v in (meta or {}).items():
        if v is None:
            continue
        if isinstance(v, ALLOWED_SCALARS):
            clean[k] = v
            continue
        if isinstance(v, (list, tuple)):
            clean[k] = [str(x) for x in v if x is not None]
            continue
        try:
            clean[k] = str(v)
        except Exception:
            pass
    return clean

# ----------------- Config (env-driven) -----------------
INDEX_NAME    = os.getenv("PINECONE_INDEX", "rag-course")
NAMESPACE     = os.getenv("PINECONE_NAMESPACE", "")  # "" = default namespace
DATA_MD_DIR   = Path(os.getenv("DATA_MD_DIR",  "common/data/md"))
DATA_PDF_DIR  = Path(os.getenv("DATA_PDF_DIR", "common/data/pdfs"))
DATA_WEB_LIST = Path(os.getenv("DATA_WEB_LIST", "common/data/web/urls.txt"))
BATCH_SIZE    = int(os.getenv("BATCH_SIZE", "100"))

# ----------------- Clients -----------------
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
print("→ Indexes visible to this API key:", [i["name"] for i in pc.list_indexes()])
index = pc.Index(INDEX_NAME)

openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
chunker = SmartChunker(chunk_size=512, chunk_overlap=50)
print("✓ Initialized clients and chunker")

# ----------------- Helpers -----------------
def get_embedding(text: str) -> List[float]:
    """Get OpenAI embedding for a text chunk."""
    resp = openai_client.embeddings.create(
        model="text-embedding-3-small",  # 1536-dim
        input=text
    )
    return resp.data[0].embedding

def _short_source(meta: Dict) -> str:
    """Short, stable fragment from metadata['source'] for readable vector IDs."""
    src = meta.get("source") or "doc"
    try:
        p = Path(src)
        if "data" in p.parts:
            i = p.parts.index("data")
            src = "/".join(p.parts[i+1:])
        return src.replace("\\", "/")[:120]
    except Exception:
        return str(src)[:120]

def process_documents(documents: List[Dict]):
    """Chunk each doc, embed chunks, and stage Pinecone vectors."""
    vectors: List[Dict] = []
    total_chunks = 0

    for d_i, doc in enumerate(documents):
        text = doc["text"]
        metadata = dict(doc.get("metadata") or {})
        chunks = chunker.chunk_by_tokens(text)

        src = metadata.get("source", "unknown")
        print(f"  Document {d_i+1}: {len(chunks)} chunks from {src}")

        # Compute a stable doc hash once per document (based on source/title/text prefix)
        basis = metadata.get("source") or metadata.get("title") or text[:2048]
        doc_hash = hashlib.md5(str(basis).encode("utf-8", "ignore")).hexdigest()[:8]

        for c_i, ch in enumerate(chunks):
            chunk_text = ch["text"]
            try:
                embedding = get_embedding(chunk_text)
            except Exception as e:
                print(f"   ✗ embedding failed @ {src} chunk {c_i}: {e}")
                continue

            base_meta = sanitize_metadata(metadata)

            # Ensure we always have a readable source for UI
            if not base_meta.get("source"):
                title = base_meta.get("title") or (Path(src).stem if isinstance(src, str) else "doc")
                base_meta["source"] = f"md/{title}.md"
                if c_i == 0:
                    print(f"  • no metadata['source'] → using fallback: {base_meta['source']} (hash={doc_hash})")

            # Build collision-proof vector id: short path + doc hash + chunk index
            short = _short_source(base_meta)
            vid = f"{short}-{doc_hash}#c{c_i}".replace(" ", "_")

            vmeta: Dict[str, object] = {
                **base_meta,
                "chunk_index": c_i,
                "chunk_text": chunk_text,  # Day 2+ canonical key
            }
            tc = ch.get("token_count")
            if isinstance(tc, (int, float)):
                vmeta["token_count"] = tc  # keep if numeric; skip if None

            vectors.append({"id": vid, "values": embedding, "metadata": vmeta})
            total_chunks += 1

    return vectors, total_chunks

def load_all_documents() -> List[Dict]:
    """Load PDFs + Markdown from configured roots."""
    all_docs: List[Dict] = []

    # Ensure folders exist
    DATA_MD_DIR.mkdir(parents=True, exist_ok=True)
    DATA_PDF_DIR.mkdir(parents=True, exist_ok=True)
    DATA_WEB_LIST.parent.mkdir(parents=True, exist_ok=True)

    print("\n=== Loading Documents ===\n")

    # PDFs (point directly to data/pdfs; make your PDFLoader recurse if needed)
    try:
        pdf_loader = PDFLoader()
        pdf_docs = pdf_loader.load_directory(str(DATA_PDF_DIR))
        pdf_docs = [d for d in pdf_docs if d.get("text")]
        all_docs.extend(pdf_docs)
        print(f"✓ Loaded {len(pdf_docs)} PDF pages (root={DATA_PDF_DIR})")
    except Exception as e:
        print(f"✗ PDF loading failed: {e}")

    # Markdown (point directly to data/md; make your MarkdownLoader recurse if needed)
    try:
        md_loader = MarkdownLoader()
        md_docs = md_loader.load_directory(str(DATA_MD_DIR))
        md_docs = [d for d in md_docs if d.get("text")]
        print(f"✓ Loaded {len(md_docs)} Markdown files (root={DATA_MD_DIR})")
        all_docs.extend(md_docs)
    except Exception as e:
        print(f"✗ Markdown loading failed: {e}")

    # Optional: web urls file
    try:
        urls = []
        if DATA_WEB_LIST.exists():
            urls = [
                line.strip() for line in DATA_WEB_LIST.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
        if urls:
            web_loader = WebLoader()
            web_docs = web_loader.load_urls(urls)
            print(f"✓ Loaded {len(web_docs)} web pages")
            all_docs.extend(web_docs)
        else:
            print(f"WEB: no urls found in {DATA_WEB_LIST}")
    except Exception as e:
        print(f"✗ Web loading failed: {e}")

    return all_docs

def main():
    docs = load_all_documents()
    if not docs:
        print("No documents loaded. Add files to data/md or data/pdfs and retry.")
        return

    print(f"\n=== Processing {len(docs)} documents ===\n")
    vectors, total_chunks = process_documents(docs)
    print(f"\n✓ Created {total_chunks} chunks total")
    print(f"✓ Generated embeddings for {len(vectors)} chunks")

    if not vectors:
        print("✗ No vectors to upsert. Exiting.")
        return

    total_batches = math.ceil(len(vectors) / BATCH_SIZE)
    for i in range(0, len(vectors), BATCH_SIZE):
        batch = vectors[i:i + BATCH_SIZE]
        resp = index.upsert(vectors=batch, namespace=NAMESPACE or None)
        upserted = resp.get("upserted_count", len(batch))
        print(f"  Upserted batch {i//BATCH_SIZE + 1}/{total_batches} ({upserted} vectors)")

    # Stats can lag slightly; poll a bit
    expected_min = len(vectors)  # first time ingest; if re-ingesting, count may be higher
    for j in range(10):
        stats = index.describe_index_stats(namespace=NAMESPACE or None)
        total = (
            stats.get("total_vector_count")
            if isinstance(stats, dict) else getattr(stats, "total_vector_count", None)
        )
        print(f"  stats check {j+1}: total_vector_count={total} (ns='{NAMESPACE or 'default'}')")
        if isinstance(total, int) and total >= expected_min:
            break
        time.sleep(1.5)

    print("\n✓ Ingestion complete")

if __name__ == "__main__":
    main()
