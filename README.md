# Agentic AI Orchestra

A hub-and-spoke AI orchestration framework with a web interface, FastAPI endpoint, and command-line runner. Gemini is the only model provider.

## Architecture

- **Orchestrator:** routes a task to relevant specialists, checks that their outputs are present, and synthesizes a final response.
- **Research and data:** facts, context, evidence, and risks.
- **Strategy and design:** workflows, solution structure, and experience.
- **Execution and action:** concrete outputs, steps, and metrics.
- **Gemini:** the model used for all specialist calls and final synthesis.
- **Tools:** agents can call the bounded, read-only `text_stats` and `current_utc_time` tools. No shell, filesystem, or network tool is available.

Routing uses keywords in the task. If no specialist keywords match, all three specialists run.

Each successful run writes `manifest.json` and `final.md` under `runs/<run-id>/`. Set `ORCHESTRA_RUN_DIRECTORY` to change the output directory.

## Setup

Python 3.10+ is recommended.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

Add your Gemini key to the root `.env` file:

```dotenv
GEMINI_API_KEY=your-key
GEMINI_MODEL=gemini-3.5-flash-lite
```

The `.env` file is Git-ignored. `.env.example` is a safe template. The key can also be supplied as `GOOGLE_API_KEY`. The model defaults to `gemini-3.5-flash-lite` and can be changed through `GEMINI_MODEL`.

## Run the web app

```powershell
py -m uvicorn api.index:app --reload
```

Open `http://127.0.0.1:8000`. The FastAPI app serves the frontend and `POST /api/orchestrate` from the same origin. The endpoint accepts only a task:

```json
{"problem": "Design a workflow for analyzing support feedback"}
```

`GET /api/health` is available for a health check.

## CLI

```powershell
py run.py --problem "Design an agent workflow for analyzing support feedback"
py run.py --problem-file task.md --json
py run.py --list-tools
```

The CLI always uses Gemini. Its remaining flags control task input and output (`--quiet`, `--json`, `--list-tools`, and `--version`); no provider selection is exposed.

## Validate

```powershell
py -m unittest discover -s tests -v
node --check app.js
```

## Security notes

- The Gemini API key is read from the server environment or `.env`; it is never accepted in API request bodies.
- `.env`, private key files, Python environments, and generated runs are excluded by `.gitignore`.
- The included tools are read-only and have no arbitrary code execution or network access.
- Do not expose the development server directly to untrusted networks without deployment-appropriate authentication, rate limiting, and operational controls.
