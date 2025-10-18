# -*- coding: utf-8 -*-
"""
create_pinecone_index.py
Creates a Pinecone **index** if it doesn't exist yet.
Reads config from environment variables or .env:

  PINECONE_API_KEY   (required)
  PINECONE_INDEX     (default: rag-course)
  PINECONE_CLOUD     (default: aws)
  PINECONE_REGION    (default: us-east-1)
  PINECONE_DIM       (default: 1536)  # text-embedding-3-small
  PINECONE_METRIC    (default: cosine)
"""
import os, time, sys
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

try:
    from pinecone import Pinecone, ServerlessSpec
except Exception as e:
    print("[ERROR] pinecone-client not installed. Try: pip install pinecone-client==3.2.2")
    raise

def env(name: str, default: Optional[str]=None) -> Optional[str]:
    v = os.getenv(name)
    return v if v not in ("", None) else default

def main():
    api_key = env("PINECONE_API_KEY")
    if not api_key:
        print("[ERROR] Missing PINECONE_API_KEY. Set it in your shell or .env")
        sys.exit(1)

    index_name = env("PINECONE_INDEX", "rag-course")
    cloud = env("PINECONE_CLOUD", "aws")
    region = env("PINECONE_REGION", "us-east-1")
    metric = env("PINECONE_METRIC", "cosine")
    try:
        dim = int(env("PINECONE_DIM", "1536"))
    except Exception:
        dim = 1536

    pc = Pinecone(api_key=api_key)

    names = [i["name"] for i in pc.list_indexes()]
    if index_name in names:
        print(f"[OK] Index '{index_name}' already exists. Nothing to do.")
        print(pc.describe_index(index_name))
        return

    print(f"[CREATE] Creating index '{index_name}' (dim={dim}, metric={metric}, {cloud}/{region}) ...")
    pc.create_index(
        name=index_name,
        dimension=dim,
        metric=metric,
        spec=ServerlessSpec(cloud=cloud, region=region)
    )

    print("[WAIT] Waiting for index to be ready ...")
    for _ in range(60):
        try:
            if pc.describe_index(index_name).status.get("ready"):
                print("[READY] Index is ready.")
                break
        except Exception:
            pass
        time.sleep(1.5)
    else:
        print("[WARN] Timed out waiting. It might still be provisioning.")

    print("[INFO] Current indexes:", pc.list_indexes())

if __name__ == "__main__":
    main()
