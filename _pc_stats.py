import os
from pinecone import Pinecone

pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
index = pc.Index(os.environ.get("PINECONE_INDEX","rag-course"))
ns = os.environ.get("PINECONE_NAMESPACE","kickstart")

stats = index.describe_index_stats()
print("namespaces:", stats.get("namespaces",{}))
print("kickstart total:", stats.get("namespaces",{}).get(ns,{}).get("vector_count"))
