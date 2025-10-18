# CC21D Fix Pack v1 (Docker + Reliability + Versioning)

## Drop-in placement
Place these files/folders at your **repo root**:
- `Dockerfile`
- `docker-compose.yml`
- `middleware/reliability.py`
- `scripts/index_create_version.py`
- `scripts/index_promote_version.py`
- `scripts/index_rollback_version.py`
- `requirements.additions.txt` (merge into your main `requirements.txt`)

Your app entrypoint should be `app/main.py` (i.e., `uvicorn app.main:app`).

## Wire the middleware (one-time)
Edit `app/main.py`:
```python
from fastapi import FastAPI
from middleware.reliability import ReliabilityMiddleware

app = FastAPI()
app.add_middleware(ReliabilityMiddleware)
```

(Optional) Wrap external calls:
```python
from middleware.reliability import retryable, pinecone_call, llm_call, CircuitBreaker
breaker = CircuitBreaker(failure_threshold=5, cooldown_s=30)

@retryable(max_attempts=3)
def embed_texts(client, vectors):
    return breaker.call(lambda: pinecone_call(client.upsert, vectors=vectors))
```

## Docker quickstart
```bash
docker compose up --build
# open http://localhost:8000/health
```

## Versioning by namespace
```bash
python scripts/index_create_version.py --version 1.1
# re-run ingestion with PINECONE_NAMESPACE set to <base>_v1.1
python scripts/index_promote_version.py --version 1.1
# rollback if needed
python scripts/index_rollback_version.py --version 1.0
```

Ensure your app reads `DEFAULT_VERSION` and `ALLOW_VERSION_FALLBACK=1` from `.env`.
