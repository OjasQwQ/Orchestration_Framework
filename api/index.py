"""FastAPI application and same-origin static frontend."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from orchestra.config import Settings
from orchestra.orchestra import Orchestra
from orchestra.providers import ProviderError

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class OrchestrateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    problem: str = Field(min_length=1, max_length=20_000)
    theme: str = Field(default="", max_length=500)
    provider: Literal["mock", "openai", "gemini", "openrouter"] | None = None

    @field_validator("problem")
    @classmethod
    def validate_problem(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("problem must not be empty")
        return value

    @field_validator("theme")
    @classmethod
    def normalize_theme(cls, value: str) -> str:
        return value.strip()


class OrchestrateResponse(BaseModel):
    run_id: str
    status: str
    plan: dict[str, Any]
    trace: list[dict[str, Any]]
    final: str
    meta: dict[str, Any]


app = FastAPI(title="Agentic AI Orchestra", version="0.1.0")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/orchestrate", response_model=OrchestrateResponse)
def orchestrate(request: OrchestrateRequest) -> dict[str, Any]:
    try:
        settings = Settings.from_env(provider=request.provider)
        result = Orchestra(settings).run(request.problem, theme=request.theme)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Orchestration failed")
        raise HTTPException(
            status_code=502,
            detail=f"Orchestration failed: {type(exc).__name__}",
        ) from exc

    return {
        "run_id": result.run_id,
        "status": result.status,
        "plan": result.plan,
        "trace": result.trace,
        "final": result.final,
        "meta": {
            "provider": result.provider,
            "mode": result.mode,
            "model": result.model,
            "duration_seconds": result.duration_seconds,
            "tool_calls": result.tool_calls,
            "artifacts": [str(path) for path in result.artifacts],
        },
    }


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(PROJECT_ROOT / "index.html")


@app.get("/app.js", include_in_schema=False)
def app_script() -> FileResponse:
    return FileResponse(PROJECT_ROOT / "app.js", media_type="text/javascript")


@app.get("/styles.css", include_in_schema=False)
def stylesheet() -> FileResponse:
    return FileResponse(PROJECT_ROOT / "styles.css", media_type="text/css")
