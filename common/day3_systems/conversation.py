# -*- coding: utf-8 -*-
from typing import List, Dict, Optional
from datetime import datetime
import json

class ConversationManager:
    """Manage conversation history and context."""
    def __init__(self, max_history: int = 10, max_tokens: int = 2000):
        self.max_history = max_history
        self.max_tokens = max_tokens
        self.conversations = {}

    def start_conversation(self, conversation_id: str) -> None:
        self.conversations[conversation_id] = {"messages": [], "created_at": datetime.now().isoformat(), "total_tokens": 0}

    def add_message(self, conversation_id: str, role: str, content: str, token_count: int = 0):
        if conversation_id not in self.conversations:
            self.start_conversation(conversation_id)
        message = {"role": role, "content": content, "timestamp": datetime.now().isoformat(), "tokens": token_count}
        self.conversations[conversation_id]["messages"].append(message)
        self.conversations[conversation_id]["total_tokens"] += token_count
        self._trim_history(conversation_id)

    def get_messages(self, conversation_id: str) -> List[Dict]:
        if conversation_id not in self.conversations:
            return []
        return [{"role": m["role"], "content": m["content"]} for m in self.conversations[conversation_id]["messages"]]

    def _trim_history(self, conversation_id: str):
        conv = self.conversations[conversation_id]
        messages = conv["messages"]
        system_msg = None
        if messages and messages[0]["role"] == "system":
            system_msg = messages[0]; messages = messages[1:]
        if len(messages) > self.max_history:
            messages = messages[-self.max_history:]
        total_tokens = sum(m["tokens"] for m in messages)
        while total_tokens > self.max_tokens and len(messages) > 1:
            removed = messages.pop(0); total_tokens -= removed["tokens"]
        if system_msg:
            messages.insert(0, system_msg)
        conv["messages"] = messages; conv["total_tokens"] = total_tokens

    def clear_conversation(self, conversation_id: str):
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]

    def save_to_file(self, conversation_id: str, filepath: str):
        if conversation_id in self.conversations:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.conversations[conversation_id], f, indent=2)
