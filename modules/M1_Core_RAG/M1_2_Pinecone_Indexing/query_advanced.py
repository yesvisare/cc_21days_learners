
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

def retrieve_with_filter(query: str, filter_dict: dict = None, top_k: int = 5):
    query_embedding = openai_client.embeddings.create(model="text-embedding-3-small", input=query).data[0].embedding
    results = index.query(vector=query_embedding, top_k=top_k, filter=filter_dict, include_metadata=True)
    contexts = []
    for match in results['matches']:
        md = match['metadata']
        contexts.append({ "text": md.get('chunk_text') or md.get('text',''), "score": match['score'], "source": md.get('source','unknown'), "page": md.get('page', 'N/A') })
    return contexts

def generate_answer(query: str, contexts: list):
    context_str = "\n\n".join([f"[Source: {c['source']}; Page: {c['page']}]\n{c['text']}" for c in contexts])
    prompt = f"""Answer the question based on the context below. Cite the source and page number for your answer.

Context:
{context_str}

Question: {query}

Answer:"""
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a helpful assistant that answers questions based on the provided context. If the answer is not in the context, say so."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.7
    )
    return response.choices[0].message.content

def main():
    print("RAG with Metadata Filtering\n")
    print("="*60); print("Example 1: Search all documents"); print("="*60)
    q = "What are vector databases?"
    ctx = retrieve_with_filter(q)
    print(f"\nQuery: {q}"); print(f"Retrieved {len(ctx)} chunks:")
    for c in ctx: print(f"  - {c['source']} (Page {c['page']}) - Score: {c['score']:.4f}")
    print("\nAnswer:", generate_answer(q, ctx), "\n")

    print("="*60); print("Example 2: Search only PDFs"); print("="*60)
    q = "What is mentioned in the research paper?"
    ctx = retrieve_with_filter(q, filter_dict={"type": {"$eq": "pdf"}})
    for c in ctx: print(f"  - {c['source']} (Page {c['page']}) - Score: {c['score']:.4f}")
    print("\nAnswer:", generate_answer(q, ctx), "\n")

    print("="*60); print("Example 3: Search specific page"); print("="*60)
    q = "What's on page 1?"
    ctx = retrieve_with_filter(q, filter_dict={"page": {"$eq": 1}})
    for c in ctx: print(f"  - {c['source']} (Page {c['page']}) - Score: {c['score']:.4f}")
    print("\nAnswer:", generate_answer(q, ctx), "\n")

if __name__ == "__main__":
    main()
