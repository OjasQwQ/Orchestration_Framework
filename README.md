# agentic ai orchestra

common themed hub and spoke agentic ai web app for the theme "ai for a smarter tomorrow"

## architecture
- primary orchestrator: analyzes prompt, decomposes work, routes to sub-agents, verifies outputs, synthesizes final solution
- research and data sub-agent: facts, assumptions, risks, domain context
- strategy and design sub-agent: workflow, solution structure, experience plan
- execution and action sub-agent: concrete actions, metrics, implementation artifacts

## behavior
- frontend accepts a task or prompt and sends it to backend
- backend orchestrator processes the prompt and routes subtasks to matching sub-agent themes
- frontend shows architecture, plan, agent trace, and final synthesis
- works in fallback-simulated mode without api key; uses openai when `OPENAI_API_KEY` or request key is provided

## run locally
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn api.index:app --reload
```
serve the frontend statically and route `/api` to the fastapi app

## deploy
manual deploy to vercel or any host
- frontend: `index.html`, `app.js`, `styles.css`
- backend: `api/index.py` fastapi `app`, endpoint `POST /api/orchestrate`
- optional env vars: `OPENAI_API_KEY`, `OPENAI_MODEL` (default `gpt-4o-mini`)