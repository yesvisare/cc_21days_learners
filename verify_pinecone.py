# -*- coding: utf-8 -*-
"""
verify_pinecone.py
Lists indexes and verifies your PINECONE_INDEX exists + is ready.
Reads .env if present.
"""
import os, sys
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

try:
    from pinecone import Pinecone
except Exception:
    print("[ERROR] pinecone-client not installed. Try: pip install pinecone-client==3.2.2")
    raise

def main():
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        print("[ERROR] Missing PINECONE_API_KEY")
        sys.exit(1)

    index_name = os.getenv("PINECONE_INDEX", "rag-course")
    pc = Pinecone(api_key=api_key)

    print("[INFO] Index list:")
    lst = pc.list_indexes()
    for it in lst:
        print("  -", it)

    try:
        desc = pc.describe_index(index_name)
        ready = bool(desc.status.get("ready"))
        print(f"[CHECK] {index_name}: ready={ready}, dimension={desc.dimension}, metric={desc.metric}")
    except Exception as e:
        print(f"[FAIL] Could not describe index '{index_name}': {e}")

if __name__ == "__main__":
    main()
