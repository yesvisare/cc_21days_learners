# -*- coding: utf-8 -*-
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

import os
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv

load_dotenv()

openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index = pc.Index(os.getenv("PINECONE_INDEX", "rag-course"))

def simple_keyword_score(query: str, text: str) -> float:
    terms = set(query.lower().split())
    t2 = set(text.lower().split())
    if not terms: return 0.0
    return len(terms.intersection(t2)) / len(terms)

def hybrid_retrieve(query: str, top_k: int = 10):
    query_embedding = openai_client.embeddings.create(model="text-embedding-3-small", input=query).data[0].embedding
    results = index.query(vector=query_embedding, top_k=top_k, include_metadata=True)
    hybrid_results = []
    for match in results['matches']:
        text = match['metadata'].get('chunk_text') or match['metadata'].get('text','')
        vector_score = match['score']
        keyword_score = simple_keyword_score(query, text)
        hybrid_score = 0.7 * vector_score + 0.3 * keyword_score
        hybrid_results.append({
            "text": text,
            "score": hybrid_score,
            "vector_score": vector_score,
            "keyword_score": keyword_score,
            "source": match['metadata'].get('source', 'unknown')
        })
    hybrid_results.sort(key=lambda x: x['score'], reverse=True)
    return hybrid_results[:5]

def main():
    q = "vector database scalability"
    print(f"Query: {q}\n")
    results = hybrid_retrieve(q)
    for i, r in enumerate(results, 1):
        print(f"\n[{i}] Score: {r['score']:.4f} (Vector: {r['vector_score']:.4f}, Keyword: {r['keyword_score']:.4f})")
        print(f"Source: {r['source']}")
        print(f"Text: {r['text'][:200]}...")

if __name__ == "__main__":
    main()
