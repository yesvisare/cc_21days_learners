
# -*- coding: utf-8 -*-
import os
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv

load_dotenv()

openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index = pc.Index(os.getenv("PINECONE_INDEX", "rag-course"))

print("✓ Clients initialized")

def retrieve_context(query, top_k=3):
    query_embedding = openai_client.embeddings.create(model="text-embedding-3-small", input=query).data[0].embedding
    results = index.query(vector=query_embedding, top_k=top_k, include_metadata=True)
    contexts = []
    for match in results['matches']:
        md = match.get('metadata', {})
        # Note: Day 1 uses 'text', Day 2+ uses 'chunk_text' as metadata key
        contexts.append(md.get('chunk_text') or md.get('text', ''))
    return [c for c in contexts if c]

def generate_answer(query, contexts):
    context_str = "\n\n".join(contexts)
    prompt = f"""Answer the question based on the context below.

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
        temperature=0.7,
        max_tokens=500
    )
    return response.choices[0].message.content

def main():
    queries = [
        "What is Pinecone?",
        "How many dimensions does OpenAI's embedding model have?",
        "What is RAG?"
    ]
    for query in queries:
        print(f"\n{'='*60}")
        print(f"Query: {query}")
        print(f"{'='*60}")
        contexts = retrieve_context(query)
        if not contexts:
            print("\n⚠️  No relevant context found\n"); continue
        print(f"\nRetrieved {len(contexts)} context chunks:")
        for i, ctx in enumerate(contexts, 1):
            print(f"\n[{i}] {ctx[:100]}...")
        answer = generate_answer(query, contexts)
        print(f"\nAnswer: {answer}")

if __name__ == "__main__":
    main()
