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

def analyze_retrieval_quality(query: str, top_k: int = 10):
    query_embedding = openai_client.embeddings.create(model="text-embedding-3-small", input=query).data[0].embedding
    results = index.query(vector=query_embedding, top_k=top_k, include_metadata=True)
    scores = [m['score'] for m in results.get('matches', [])]
    if not scores:
        print("No results found"); return

    print(f"\nRetrieval Quality Analysis for: '{query}'")
    print("="*60)
    print(f"Results retrieved: {len(scores)}")
    print(f"Average score: {sum(scores)/len(scores):.4f}")
    print(f"Max score: {max(scores):.4f}")
    print(f"Min score: {min(scores):.4f}")
    print(f"Score range: {max(scores)-min(scores):.4f}\n")
    print("Score distribution:")
    for i, s in enumerate(scores, 1):
        bar = "█" * int(s * 50)
        print(f"  {i:2d}. {bar} {s:.4f}")

    quality = "Excellent" if max(scores) > 0.8 else "Good" if max(scores) > 0.6 else "Fair" if max(scores) > 0.4 else "Poor"
    print(f"\nQuality assessment: {quality}")
    if max(scores) < 0.4:
        print("⚠  Low scores suggest query mismatch or insufficient data")

if __name__ == "__main__":
    analyze_retrieval_quality("vector database scalability")
