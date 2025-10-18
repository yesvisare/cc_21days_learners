
# -*- coding: utf-8 -*-
import os
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv

load_dotenv()

openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index = pc.Index(os.getenv("PINECONE_INDEX", "rag-course"))

def retrieve_context(query, top_k=3):
    query_embedding = openai_client.embeddings.create(model="text-embedding-3-small", input=query).data[0].embedding
    results = index.query(vector=query_embedding, top_k=top_k, include_metadata=True)
    return [m['metadata'].get('chunk_text') or m['metadata'].get('text','') for m in results['matches']]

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
        temperature=0.7
    )
    return response.choices[0].message.content

def main():
    print("RAG Query System\nType 'quit' to exit\n")
    while True:
        query = input("Ask a question: ").strip()
        if query.lower() in ['quit', 'exit', 'q']:
            break
        if not query:
            continue
        ctxs = retrieve_context(query)
        if not ctxs:
            print("\n⚠️  No relevant context found\n"); continue
        ans = generate_answer(query, ctxs)
        print(f"\nAnswer: {ans}\n")

if __name__ == "__main__":
    main()
