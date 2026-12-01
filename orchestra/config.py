"""Gemini configuration loaded from the project environment file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


@dataclass(frozen=True)
class Settings:
    model: str
    api_key: str = field(repr=False)
    run_directory: str = "runs"

    @classmethod
    def from_env(cls) -> Settings:
        load_dotenv(dotenv_path=ENV_FILE, override=False)
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("Set GEMINI_API_KEY in the root .env file")

        return cls(
            model=os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite",
            api_key=api_key,
            run_directory=os.getenv("ORCHESTRA_RUN_DIRECTORY", "runs"),
        )
