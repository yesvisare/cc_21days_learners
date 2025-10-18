# -*- coding: utf-8 -*-
import os
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv

load_dotenv()

# --- add right below your imports / load_dotenv ---
import os
from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(), override=True)

INDEX_NAME = os.getenv("PINECONE_INDEX", "rag-course")
NAMESPACE = os.getenv("PINECONE_NAMESPACE", "")  # "" = default namespace

from pinecone import Pinecone
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
print("→ Indexes visible to this API key:", [i["name"] for i in pc.list_indexes()])

index = pc.Index(INDEX_NAME)  # <-- use this 'index' everywhere below
# --- end add ---


openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index = pc.Index(os.getenv("PINECONE_INDEX", "rag-course"))



print("✓ Clients initialized")

def chunk_text(text, chunk_size=200, overlap=50):
    words = text.split()
    chunks = []
    for i in range(0, len(words), chunk_size - overlap):
        chunk = " ".join(words[i:i + chunk_size])
        chunks.append(chunk)
    return chunks

def get_embedding(text):
    response = openai_client.embeddings.create(model="text-embedding-3-small", input=text)
    return response.data[0].embedding

def main():
    with open("sample_data.txt", "r", encoding="utf-8") as f:
        text = f.read()

    print(f"✓ Loaded {len(text)} characters")

    chunks = chunk_text(text)
    print(f"✓ Created {len(chunks)} chunks")

    vectors = []
    for i, chunk in enumerate(chunks):
        embedding = get_embedding(chunk)
        vector = {
            "id": f"chunk_{i}",
            "values": embedding,
            "metadata": { "text": chunk, "chunk_index": i }
        }
        vectors.append(vector)
        print(f"  Processed chunk {i+1}/{len(chunks)}")

    
    index.upsert(vectors=vectors, namespace=NAMESPACE)
    

    print(f"✓ Upserted {len(vectors)} vectors to Pinecone")

    stats = index.describe_index_stats()
    total = stats.get('total_vector_count') if isinstance(stats, dict) else getattr(stats, 'total_vector_count', None)
    print(f"✓ Index now contains {total} vectors")

if __name__ == "__main__":
    main()
