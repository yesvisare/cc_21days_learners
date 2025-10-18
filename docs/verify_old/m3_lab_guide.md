# Module 3 Lab Guide

## Objectives
- Version pin + audit export
- —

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
curl -X POST http://127.0.0.1:8000/api/query -H 'Content-Type: application/json' -d '{"query":"What is RAG?","version":"v2"}'
curl http://127.0.0.1:8000/api/audit/export
```
