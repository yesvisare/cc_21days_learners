# -*- coding: utf-8 -*-
import tiktoken
from typing import List, Dict

class SmartChunker:
    """Advanced text chunking with token awareness."""
    def __init__(self, chunk_size=512, chunk_overlap=50, model_name="text-embedding-3-small"):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.encoder = tiktoken.encoding_for_model("gpt-4")

    def count_tokens(self, text: str) -> int:
        return len(self.encoder.encode(text))

    def chunk_by_tokens(self, text: str) -> List[Dict]:
        sentences = self._split_into_sentences(text)
        chunks = []
        current_chunk = []
        current_tokens = 0

        for sentence in sentences:
            sentence_tokens = self.count_tokens(sentence)
            if sentence_tokens > self.chunk_size:
                if current_chunk:
                    chunks.append(" ".join(current_chunk))
                    current_chunk = []
                    current_tokens = 0
                chunks.extend(self._split_long_sentence(sentence))
                continue

            if current_tokens + sentence_tokens > self.chunk_size:
                chunks.append(" ".join(current_chunk))
                overlap_sentences = []
                overlap_tokens = 0
                for s in reversed(current_chunk):
                    s_tokens = self.count_tokens(s)
                    if overlap_tokens + s_tokens <= self.chunk_overlap:
                        overlap_sentences.insert(0, s)
                        overlap_tokens += s_tokens
                    else:
                        break
                current_chunk = overlap_sentences
                current_tokens = overlap_tokens

            current_chunk.append(sentence)
            current_tokens += sentence_tokens

        if current_chunk:
            chunks.append(" ".join(current_chunk))

        return [{ "text": c, "token_count": self.count_tokens(c) } for c in chunks]

    def _split_into_sentences(self, text: str):
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]

    def _split_long_sentence(self, sentence: str):
        words = sentence.split()
        chunks = []
        current = []
        current_tokens = 0
        for word in words:
            word_tokens = self.count_tokens(word)
            if current_tokens + word_tokens > self.chunk_size:
                chunks.append(" ".join(current))
                current = [word]; current_tokens = word_tokens
            else:
                current.append(word); current_tokens += word_tokens
        if current:
            chunks.append(" ".join(current))
        return chunks
