## How to run (learner)

1. Create a virtual environment and install deps:
   `powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   `

2. Fill your environment:
   - Copy .env.example to .env and add your real keys.

3. Start the API:
   `powershell
   uvicorn modules.M1_Core_RAG.M1_4_Query_and_Response.app.main:app --host 127.0.0.1 --port 8000
   `

4. Sanity checks:
   `powershell
   Invoke-RestMethod http://127.0.0.1:8000/health
   Invoke-RestMethod http://127.0.0.1:8000/api/debug/config
   `

> Notebooks are intentionally excluded here to avoid confusion. The course videos demonstrate the same flows using this codebase.
