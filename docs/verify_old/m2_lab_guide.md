# Module 2 Lab Guide

## Objectives
- Guardrails & refusals
- Ask‑HR handoff draft

## Steps (student)
- Follow README setup
- Run the commands listed below
- Verify acceptance checklist

## Acceptance checklist
- [ ] All commands run without errors
- [ ] Output matches screenshots
- [ ] Confidence banner reflects thresholds
- [ ] Sources are cited and clickable (if applicable)

## Commands
```
uvicorn day4_app.app.main_patch:app --reload
curl -X POST http://127.0.0.1:8000/api/handoff/ask-hr -H 'Content-Type: application/json' -d '{"query":"Escalate to HR","filter":{"sources":["doc://handbook"]}}'
```
