# Reliability & Error Handling utilities for CC21D
# - FastAPI middleware for structured errors
# - Retry/backoff helpers for external calls (LLM/Pinecone)
# - Simple circuit breaker
# - Timeout helper

from __future__ import annotations
import time
from typing import Callable, Any
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from tenacity import retry, stop_after_attempt, wait_exponential_jitter, retry_if_exception_type
import functools
import threading

DEFAULT_TIMEOUT_S = 15

class ReliabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        try:
            resp = await call_next(request)
            return resp
        except Exception as e:
            latency = round((time.time() - start) * 1000, 1)
            payload = {
                "error": "INTERNAL_ERROR",
                "detail": str(e),
                "latency_ms": latency,
                "path": str(request.url.path),
            }
            return JSONResponse(status_code=500, content=payload)

def retryable(max_attempts: int = 3):
    def wrapper(fn: Callable):
        @retry(
            stop=stop_after_attempt(max_attempts),
            wait=wait_exponential_jitter(initial=0.5, max=2.0),
            retry=retry_if_exception_type((TimeoutError, ConnectionError, RuntimeError)),
            reraise=True
        )
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            return fn(*args, **kwargs)
        return inner
    return wrapper

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, cooldown_s: int = 30):
        self.failure_threshold = failure_threshold
        self.cooldown_s = cooldown_s
        self.failures = 0
        self.state = "CLOSED"
        self.lock = threading.Lock()
        self.next_try = 0.0

    def call(self, fn: Callable, *args, **kwargs):
        with self.lock:
            now = time.time()
            if self.state == "OPEN" and now < self.next_try:
                raise RuntimeError("CircuitOpen")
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

def with_timeout(fn: Callable, timeout_s: int = DEFAULT_TIMEOUT_S):
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        fut = ex.submit(fn)
        try:
            return fut.result(timeout=timeout_s)
        except concurrent.futures.TimeoutError:
            raise TimeoutError(f"Operation exceeded {timeout_s}s")

def pinecone_call(cb: Callable, *args, **kwargs):
    return with_timeout(lambda: cb(*args, **kwargs), timeout_s=10)

def llm_call(cb: Callable, *args, **kwargs):
    return with_timeout(lambda: cb(*args, **kwargs), timeout_s=20)
