# -*- coding: utf-8 -*-
"""Quick tests for Day 1 functionality."""
import os
from dotenv import load_dotenv

def test_env_vars():
    """Test environment variables are set."""
    load_dotenv()
    assert os.getenv("OPENAI_API_KEY"), "Missing OPENAI_API_KEY"
    assert os.getenv("PINECONE_API_KEY"), "Missing PINECONE_API_KEY"
    print("✓ Environment variables OK")

def test_imports():
    """Test all imports work."""
    try:
        from openai import OpenAI  # noqa
        from pinecone import Pinecone  # noqa
        import tiktoken  # noqa
        print("✓ All imports successful")
    except ImportError as e:
        print(f"✗ Import failed: {e}")
        raise

def test_sample_data():
    """Test sample data exists."""
    assert os.path.exists("sample_data.txt"), "Missing sample_data.txt"
    with open("sample_data.txt", "r", encoding="utf-8") as f:
        content = f.read()
    assert len(content) > 0, "sample_data.txt is empty"
    print("✓ Sample data OK")

if __name__ == "__main__":
    test_env_vars()
    test_imports()
    test_sample_data()
    print("\n✅ All Day 1 tests passed!")
