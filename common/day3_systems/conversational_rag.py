# -*- coding: utf-8 -*-
import os
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv
from conversation import ConversationManager
import tiktoken

load_dotenv()

openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index = pc.Index(os.getenv("PINECONE_INDEX", "rag-course"))

conv_manager = ConversationManager(max_history=10, max_tokens=2000)
encoder = tiktoken.encoding_for_model("gpt-4")

def count_tokens(text: str) -> int:
    return len(encoder.encode(text))

def retrieve_context(query: str, top_k: int = 3):
    query_embedding = openai_client.embeddings.create(model="text-embedding-3-small", input=query).data[0].embedding
    results = index.query(vector=query_embedding, top_k=top_k, include_metadata=True)
    return [m['metadata'].get('chunk_text') or m['metadata'].get('text','') for m in results['matches']]

def generate_with_history(query: str, contexts: list, conversation_id: str):
    context_str = "\n\n".join(contexts)
    history = conv_manager.get_messages(conversation_id)
    messages = history or [{"role": "system", "content": "You are a helpful assistant that answers questions based on provided context. If the answer is not in the context, say so."}]
    user_message = f"""Context:
{context_str}

Question: {query}"""
    messages.append({"role": "user", "content": user_message})

    stream = openai_client.chat.completions.create(model="gpt-4o-mini", messages=messages, temperature=0.7, stream=True)
    full = ""
    print("\n💬 Assistant: ", end="", flush=True)
    for chunk in stream:
        if chunk.choices[0].delta.content is not None:
            piece = chunk.choices[0].delta.content
            full += piece
            print(piece, end="", flush=True)
    print("\n")

    conv_manager.add_message(conversation_id, "user", user_message, count_tokens(user_message))
    conv_manager.add_message(conversation_id, "assistant", full, count_tokens(full))
    return full

def main():
    cid = "default"
    conv_manager.start_conversation(cid)
    print("Conversational RAG System\nType 'quit' to exit, 'clear' to reset conversation\n")
    while True:
        q = input("You: ").strip()
        if q.lower() in ['quit', 'exit', 'q']: break
        if q.lower() == 'clear':
            conv_manager.clear_conversation(cid); conv_manager.start_conversation(cid)
            print("✓ Conversation cleared\n"); continue
        if not q: continue
        ctx = retrieve_context(q)
        if not ctx:
            print("\n⚠️  No relevant context found for your question.\n"); continue
        generate_with_history(q, ctx, cid)

if __name__ == "__main__":
    main()
