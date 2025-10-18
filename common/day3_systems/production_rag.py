# -*- coding: utf-8 -*-
"""Production RAG system with all features integrated."""

import os
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv
from conversation import ConversationManager
from cost_tracker import CostTracker
from cache import SimpleCache
from error_handling import safe_retrieve_context
import tiktoken

load_dotenv()

openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index = pc.Index(os.getenv("PINECONE_INDEX", "rag-course"))

conv_manager = ConversationManager(max_history=10)
cost_tracker = CostTracker()
cache = SimpleCache(ttl_seconds=1800)
encoder = tiktoken.encoding_for_model("gpt-4")

def count_tokens(text: str) -> int:
    return len(encoder.encode(text))

def query_with_all_features(query: str, conversation_id: str = "default"):
    cached_result = cache.get(query)
    if cached_result:
        print("[CACHE HIT]")
        return cached_result

    contexts = safe_retrieve_context(openai_client, index, query)
    if not contexts:
        return "Sorry, I couldn't find relevant information to answer your question."

    cost_tracker.add_embedding_cost(count_tokens(query))

    history = conv_manager.get_messages(conversation_id)
    messages = history or [{"role": "system", "content": "You are a helpful assistant. Answer based on provided context."}]

    context_str = "\n\n".join(contexts)
    user_message = f"""Context:
{context_str}

Question: {query}"""
    messages.append({"role": "user", "content": user_message})

    try:
        response = openai_client.chat.completions.create(model="gpt-4o-mini", messages=messages, temperature=0.7)
        answer = response.choices[0].message.content
        if hasattr(response, "usage"):
            cost_tracker.add_llm_cost(getattr(response.usage, "prompt_tokens", 0), getattr(response.usage, "completion_tokens", 0))
        conv_manager.add_message(conversation_id, "user", user_message, count_tokens(user_message))
        conv_manager.add_message(conversation_id, "assistant", answer, count_tokens(answer))
        cache.set(query, answer)
        return answer
    except Exception as e:
        print(f"[ERROR] Error generating response: {str(e)}")
        return "Sorry, an error occurred while generating the response."

def main():
    cid = "default"
    conv_manager.start_conversation(cid)
    print("Production RAG System")
    print("Commands: 'quit', 'clear', 'stats'\n")
    while True:
        q = input("You: ").strip()
        if q.lower() in ['quit', 'exit', 'q']:
            cost_tracker.print_report(); break
        if q.lower() == 'clear':
            conv_manager.clear_conversation(cid); conv_manager.start_conversation(cid)
            print("[OK] Conversation cleared\n"); continue
        if q.lower() == 'stats':
            cost_tracker.print_report()
            cs = cache.get_stats()
            print(f"Cache: {cs['entries']} entries, {cs['total_hits']} hits\n"); continue
        if not q: continue
        print()
        ans = query_with_all_features(q, cid)
        print(f"Assistant: {ans}\n")

if __name__ == "__main__":
    main()
