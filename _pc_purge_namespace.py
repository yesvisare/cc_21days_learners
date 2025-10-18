import os
from pinecone import Pinecone
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
index = pc.Index(os.environ.get("PINECONE_INDEX","rag-course"))
ns = os.environ.get("PINECONE_NAMESPACE","kickstart")
print(f"Deleting all vectors in namespace={ns} ...")
index.delete(delete_all=True, namespace=ns)
print("Done.")
