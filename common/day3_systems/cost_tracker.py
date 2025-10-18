# -*- coding: utf-8 -*-
from datetime import datetime
from typing import Dict
import json

class CostTracker:
    """Track API costs for monitoring and optimization."""
    PRICING = {
        "text-embedding-3-small": 0.02,
        "text-embedding-3-large": 0.13,
        "gpt-4o-mini-input": 0.150,
        "gpt-4o-mini-output": 0.600,
        "gpt-4o-input": 5.00,
        "gpt-4o-output": 15.00,
    }

    def __init__(self):
        self.costs = {"embedding": 0.0, "llm_input": 0.0, "llm_output": 0.0, "total": 0.0}
        self.usage = {"embedding_tokens": 0, "llm_input_tokens": 0, "llm_output_tokens": 0, "queries": 0}
        self.start_time = datetime.now()

    def add_embedding_cost(self, tokens: int, model: str = "text-embedding-3-small"):
        cost = (tokens / 1_000_000) * self.PRICING[model]
        self.costs["embedding"] += cost; self.costs["total"] += cost
        self.usage["embedding_tokens"] += tokens

    def add_llm_cost(self, input_tokens: int, output_tokens: int, model: str = "gpt-4o-mini"):
        inp = (input_tokens / 1_000_000) * self.PRICING[f"{model}-input"]
        outp = (output_tokens / 1_000_000) * self.PRICING[f"{model}-output"]
        self.costs["llm_input"] += inp; self.costs["llm_output"] += outp; self.costs["total"] += inp + outp
        self.usage["llm_input_tokens"] += input_tokens; self.usage["llm_output_tokens"] += output_tokens
        self.usage["queries"] += 1

    def get_stats(self) -> Dict:
        runtime = (datetime.now() - self.start_time).total_seconds()
        return {
            "costs": self.costs,
            "usage": self.usage,
            "runtime_seconds": runtime,
            "cost_per_query": self.costs["total"] / max(self.usage["queries"], 1),
            "queries_per_dollar": (max(self.usage["queries"], 1) / self.costs["total"]) if self.costs["total"] > 0 else float("inf"),
        }

    def to_json(self) -> str:
        return json.dumps(self.get_stats(), indent=2)

    def print_report(self):
        """Print detailed cost report."""
        stats = self.get_stats()
        print("\n" + "="*60)
        print("COST REPORT")
        print("="*60)
        print("\n📊 Usage:")
        print(f"  Queries: {stats['usage']['queries']}")
        print(f"  Embedding tokens: {stats['usage']['embedding_tokens']:,}")
        print(f"  LLM input tokens: {stats['usage']['llm_input_tokens']:,}")
        print(f"  LLM output tokens: {stats['usage']['llm_output_tokens']:,}")
        print("\n💰 Costs:")
        print(f"  Embeddings: ${stats['costs']['embedding']:.4f}")
        print(f"  LLM Input: ${stats['costs']['llm_input']:.4f}")
        print(f"  LLM Output: ${stats['costs']['llm_output']:.4f}")
        print(f"  Total: ${stats['costs']['total']:.4f}")
        print("\n📈 Efficiency:")
        print(f"  Cost per query: ${stats['cost_per_query']:.4f}")
        qp = stats['queries_per_dollar']
        print(f"  Queries per $1: {'∞' if qp==float('inf') else int(qp)}")
        print(f"  Runtime: {stats['runtime_seconds']:.1f}s")
        print("="*60 + "\n")

    def save_to_file(self, filepath: str):
        """Save cost data to JSON file."""
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(self.to_json())
