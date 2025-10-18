from typing import Iterable, Dict, Any
from middleware.reliability import retryable, pinecone_call, CircuitBreaker

# Distinct exception so retries skip when breaker is open
class CircuitOpen(RuntimeError):
    pass

class BetterCircuitBreaker(CircuitBreaker):
    def call(self, fn, *args, **kwargs):
        import time, threading
        if not hasattr(self, "lock"):
            self.lock = threading.Lock()
        with self.lock:
            now = time.time()
            if self.state == "OPEN" and now < self.next_try:
                raise CircuitOpen("Circuit is OPEN; respecting cooldown")
            if self.state == "OPEN" and now >= self.next_try:
                self.state = "HALF_OPEN"
        try:
            result = fn(*args, **kwargs)
            with self.lock:
                self.failures = 0
                self.state = "CLOSED"
            return result
        except Exception:
            with self.lock:
                self.failures += 1
                if self.failures >= self.failure_threshold:
                    self.state = "OPEN"
                    self.next_try = time.time() + self.cooldown_s
            raise

breaker = BetterCircuitBreaker(failure_threshold=5, cooldown_s=30)

def _is_transient(e: Exception) -> bool:
    transient = (TimeoutError, ConnectionError)
    try:
        from pinecone.core.client.exceptions import ApiException  # v3
        transient = transient + (ApiException,)
    except Exception:
        pass
    return isinstance(e, transient)

def retryable_transient(max_attempts: int = 3):
    from tenacity import retry, stop_after_attempt, wait_exponential_jitter
    def deco(fn):
        @retry(
            reraise=True,
            stop=stop_after_attempt(max_attempts),
            wait=wait_exponential_jitter(initial=0.5, max=2.0),
            retry=lambda s: (
                s.outcome is not None
                and s.outcome.failed
                and not isinstance(s.outcome.exception(), CircuitOpen)
                and _is_transient(s.outcome.exception())
            ),
        )
        def wrapped(*args, **kwargs):
            return fn(*args, **kwargs)
        return wrapped
    return deco

@retryable_transient(max_attempts=3)
def safe_upsert(index, vectors: Iterable[Dict[str, Any]] | Iterable[tuple], namespace: str, **kwargs):
    """Batched upsert with breaker, timeout, retry."""
    batch_size = int(kwargs.pop("batch_size", 100))
    buffer = []
    def _flush(buf):
        if not buf:
            return
        return breaker.call(lambda: pinecone_call(index.upsert, vectors=buf, namespace=namespace, **kwargs))

    for v in vectors:
        buffer.append(v)
        if len(buffer) >= batch_size:
            _flush(buffer)
            buffer = []
    _flush(buffer)
    return True
