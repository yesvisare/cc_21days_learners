# -*- coding: utf-8 -*-
import time
from collections import deque
from datetime import datetime

class RateLimiter:
    """Simple rate limiter for API calls."""
    def __init__(self, max_requests: int, time_window: int):
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = deque()

    def acquire(self):
        now = time.time()
        while self.requests and self.requests[0] < now - self.time_window:
            self.requests.popleft()
        if len(self.requests) >= self.max_requests:
            oldest = self.requests[0]
            wait_time = self.time_window - (now - oldest)
            if wait_time > 0:
                print(f"⏳ Rate limit reached. Waiting {wait_time:.1f}s...")
                time.sleep(wait_time)
                return self.acquire()
        self.requests.append(time.time()); return True

    def get_stats(self):
        now = time.time()
        while self.requests and self.requests[0] < now - self.time_window:
            self.requests.popleft()
        util = len(self.requests) / self.max_requests if self.max_requests else 0
        return {"requests_in_window": len(self.requests), "max_requests": self.max_requests, "time_window": self.time_window, "utilization": util}

if __name__ == "__main__":
    limiter = RateLimiter(max_requests=5, time_window=10)
    print("Testing rate limiter (5 requests / 10s)\n")
    for i in range(8):
        limiter.acquire()
        print(f"Request {i+1} executed at {datetime.now().strftime('%H:%M:%S')}")
        print(f"  Window utilization: {limiter.get_stats()['utilization']*100:.0f}%\n")
        time.sleep(1)
