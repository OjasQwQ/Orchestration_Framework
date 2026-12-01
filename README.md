# Agentic AI Orchestra

A small hub-and-spoke framework that routes a task to specialist agents, checks that their outputs are present, and synthesizes a final response. It includes a static web interface, a FastAPI endpoint, and a command-line runner.

## Architecture

- **Orchestrator:** routes by task keywords, runs the selected specialists, verifies non-empty outputs, and synthesizes a final response.
- **Research and data:** facts, context, evidence, and risks.
- **Strategy and design:** workflows, solution structure, and experience.
- **Execution and action:** concrete outputs, steps, and metrics.
- **Providers:** deterministic offline mode, OpenAI, Google Gemini, and OpenRouter. OpenAI-compatible endpoints can be configured with `OPENAI_BASE_URL`.
- **Tools:** model-backed agents can call two bounded, read-only tools: `text_stats` and `current_utc_time`. There is no shell, filesystem, or network tool.

Routing uses explicit keyword matches in the task and theme. If no specialist keywords match, all three specialists are run. The offline provider is selected automatically if no supported provider key is configured; its output is simulated and must not be treated as model-generated research. If more than one provider key is present, selection precedence is OpenAI, Gemini, then OpenRouter. Set `ORCHESTRA_PROVIDER` to choose a server default explicitly, or select a provider in the web interface.

Each successful run writes `manifest.json` and `final.md` under `runs/<run-id>/`. Set `ORCHESTRA_RUN_DIRECTORY` to change the output directory.

## Run locally

Python 3.10+ is recommended.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m uvicorn api.index:app --reload
```

Open `http://127.0.0.1:8000`. The FastAPI app serves the frontend and `POST /api/orchestrate` from the same origin. `GET /api/health` is available for a health check.

### Provider setup

Put the key in the root `.env` file. It is loaded when the app starts and ignored by Git:

```dotenv
ORCHESTRA_PROVIDER=gemini
GEMINI_API_KEY=put-your-key-here
GEMINI_MODEL=gemini-2.5-flash
```

The repository includes an ignored local `.env` file ready for your Gemini key and a safe `.env.example` template. Edit `.env`, save it, and restart the server:

```powershell
py -m uvicorn api.index:app --reload
```

Provider credentials:

| Provider | Required key | Optional model and endpoint |
|---|---|---|
| OpenAI | `OPENAI_API_KEY` | `OPENAI_MODEL`, `OPENAI_BASE_URL` |
| Gemini | `GEMINI_API_KEY` or `GOOGLE_API_KEY` | `GEMINI_MODEL` |
| OpenRouter | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL`, `OPENROUTER_BASE_URL` |

The web form sends only the selected provider name, never a key. The API reads keys from the server environment or root `.env` file. A missing key produces a configuration error instead of silently switching providers. For CLI runs, use `--provider openai|gemini|openrouter|mock`; `--model` overrides the provider's environment model.

## CLI

```powershell
py run.py --problem "Design an agent workflow for analyzing support feedback"
py run.py --problem-file task.md --provider mock --json
py run.py --list-tools
```

CLI options include `--theme`, `--provider mock|openai|gemini|openrouter`, `--model`, `--offline`, `--quiet`, and `--json`. Provider settings and credentials are read from environment variables.

## Validate

```powershell
py -m unittest discover -s tests -v
node --check app.js
```

## Security notes

- API keys are read only from environment variables and are not accepted in API request bodies.
- `.env` files, private key files, Python environments, and generated runs are excluded by `.gitignore`.
- The included tools are read-only and have no arbitrary code execution or network access.
- Do not expose the development server directly to untrusted networks without adding deployment-appropriate authentication, rate limiting, and operational controls.
