import os
from pinecone import Pinecone
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
index = pc.Index(os.environ.get("PINECONE_INDEX","rag-course"))
index.delete(delete_all=True, namespace="")  # <-- purge the empty namespace
stats = index.describe_index_stats()
print(stats)
