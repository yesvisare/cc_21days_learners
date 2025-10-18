# Compliance Copilot — Kickstart (Clean Build)

This repo aligns with the Kickstart scripts and your review notes. All TODO system prompts are resolved, docs expanded, and edge cases handled.

## Layout
```
.
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── sample_data.txt
├── data/
├── tests/
├── day1_basics/
├── day2_retrieval/
├── day3_systems/
└── day4_app/
```

## Day 1: Quick Start

### Prerequisites
- Python 3.9+
- OpenAI API key
- Pinecone account & index name (default: `rag-course`)

### Setup
```bash
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # add your keys
```

### Run
```bash
python day1_basics/ingest.py
python day1_basics/query.py
# or interactive:
python day1_basics/query_interactive.py
```
## API Quick Start (M1)

## Quick Start (rag21d · M1)

> Fast path to run, test, and accept Module 1.

**1) Ingest (advanced)**
```powershell
$env:PYTHONPATH="$PWD"
python -m modules.M1_Core_RAG.M1_2_Pinecone_Indexing.ingest_advanced

## Serve API
uvicorn modules.M1_Core_RAG.M1_4_Query_and_Response.app.main:app --host 127.0.0.1 --port 8000

## Useful links

UI Tester: http://127.0.0.1:8000/ui

Health: http://127.0.0.1:8000/health

Config: http://127.0.0.1:8000/api/debug/config

## Golden regression

$env:PYTHONPATH="$PWD"
python .\tests\run_golden.py


## Acceptance Checklists

docs/M1_Acceptance.md (and M2–M4)
