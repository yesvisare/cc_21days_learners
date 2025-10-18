
# -*- coding: utf-8 -*-
import os, sys
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv

load_dotenv()

openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index = pc.Index(os.getenv("PINECONE_INDEX", "rag-course"))

def retrieve_context(query: str, top_k: int = 3):
    query_embedding = openai_client.embeddings.create(model="text-embedding-3-small", input=query).data[0].embedding
    results = index.query(vector=query_embedding, top_k=top_k, include_metadata=True)
    return [m['metadata'].get('chunk_text') or m['metadata'].get('text','') for m in results['matches']]

def stream_answer(query: str, contexts: list, conversation_history: list = None):
    context_str = "\n\n".join(contexts)
    prompt = f"""Answer the question based on the context below.

Context:
{context_str}

Question: {query}

Answer:"""
    messages = conversation_history or []
    messages.extend([
        {"role": "system", "content": "You are a helpful assistant that answers questions based on the provided context. If the answer is not in the context, say so."},
        {"role": "user", "content": prompt}
    ])

    stream = openai_client.chat.completions.create(model="gpt-4o-mini", messages=messages, temperature=0.7, stream=True)
    full = ""
    for chunk in stream:
        if chunk.choices[0].delta.content is not None:
            piece = chunk.choices[0].delta.content
            full += piece
            print(piece, end="", flush=True)
    print()
    return full

def main():
    q = input("Ask a question: ")
    print("\n🔍 Retrieving context...")
    ctx = retrieve_context(q)
    if not ctx:
        print("\n⚠️  No relevant context found\n"); return
    print("💬 Generating answer...\n")
    stream_answer(q, ctx)

if __name__ == "__main__":
    main()
