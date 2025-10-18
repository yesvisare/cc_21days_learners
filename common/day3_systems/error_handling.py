# -*- coding: utf-8 -*-
import time
from functools import wraps

def retry_with_exponential_backoff(max_retries: int = 3, initial_delay: float = 1.0, exponential_base: float = 2.0):
    """Decorator for retrying with exponential backoff."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise
                    print(f"⚠  Attempt {attempt + 1} failed: {str(e)}")
                    print(f"   Retrying in {delay:.1f}s...")
                    time.sleep(delay)
                    delay *= exponential_base
        return wrapper
    return decorator

import os
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv

@retry_with_exponential_backoff(max_retries=3)
def get_embedding_with_retry(client, text: str):
    try:
        response = client.embeddings.create(model="text-embedding-3-small", input=text)
        return response.data[0].embedding
    except Exception as e:
        print(f"Embedding error: {str(e)}")
        raise

@retry_with_exponential_backoff(max_retries=3)
def query_pinecone_with_retry(index, vector, top_k):
    try:
        return index.query(vector=vector, top_k=top_k, include_metadata=True)
    except Exception as e:
        print(f"Pinecone query error: {str(e)}")
        raise

def safe_retrieve_context(client, index, query: str, top_k: int = 3):
    try:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")
        if len(query) > 10000:
            raise ValueError("Query too long (max 10,000 characters)")
        embedding = get_embedding_with_retry(client, query)
        results = query_pinecone_with_retry(index, embedding, top_k)
        if not results or 'matches' not in results:
            return []
        contexts = []
        for match in results['matches']:
            md = match.get('metadata', {})
            if md.get('chunk_text') or md.get('text'):
                contexts.append(md.get('chunk_text') or md.get('text'))
        return contexts
    except ValueError as e:
        print(f"❌ Validation error: {str(e)}")
        return []
    except Exception as e:
        print(f"❌ Unexpected error during retrieval: {str(e)}")
        return []
