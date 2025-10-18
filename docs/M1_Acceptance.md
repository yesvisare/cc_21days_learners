# Module 1 – Acceptance (rag21d)


## Pre‑reqs
- `.env` set: `OPENAI_API_KEY, PINECONE_API_KEY, PINECONE_INDEX=rag-course, PINECONE_NAMESPACE=21days, ALLOW_AMBER=1, GREEN_THRESHOLD=0.7, AMBER_THRESHOLD=0.3`.
- Ingest (advanced):
```powershell
$env:PYTHONPATH = "$PWD"
python -m modules.M1_Core_RAG.M1_2_Pinecone_Indexing.ingest_advanced

Start API:
uvicorn modules.M1_Core_RAG.M1_4_Query_and_Response.app.main:app --host 127.0.0.1 --port 8000

Verification Steps

Health & Config
iwr http://127.0.0.1:8000/health
iwr http://127.0.0.1:8000/api/debug/config

Debug Search
$body = @{ query = "facilitation payments"; top_k = 5 } | ConvertTo-Json
irm -Method Post http://127.0.0.1:8000/api/debug/search -ContentType "application/json" -Body $body
Expect top‑k results with numeric scores and previews.

Golden Regression
$env:PYTHONPATH = "$PWD"
python .\tests\run_golden.py
Artifacts: logs/golden_results_*.csv, logs/golden_raw_*.jsonl.

Acceptance Criteria (Pass/Fail)




Sign‑off

Module: M1 | Tester: ____ | Date: ____ Verdict: PASS / FAIL Evidence: screenshots in docs/screenshots/m1/; files in logs/ listed above.
