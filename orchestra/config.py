"""Environment-backed runtime configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


SUPPORTED_PROVIDERS = ("mock", "openai", "gemini", "openrouter")
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    api_key: str | None = field(default=None, repr=False)
    base_url: str | None = None
    run_directory: str = "runs"

    @classmethod
    def from_env(
        cls,
        *,
        provider: str | None = None,
        model: str | None = None,
        offline: bool = False,
    ) -> Settings:
        load_dotenv(dotenv_path=ENV_FILE, override=False)
        env_provider = os.getenv("ORCHESTRA_PROVIDER")
        if offline:
            selected_provider = "mock"
        elif provider or env_provider:
            selected_provider = (provider or env_provider or "mock").lower()
        elif os.getenv("OPENAI_API_KEY"):
            selected_provider = "openai"
        elif os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
            selected_provider = "gemini"
        elif os.getenv("OPENROUTER_API_KEY"):
            selected_provider = "openrouter"
        else:
            selected_provider = "mock"

        if selected_provider not in SUPPORTED_PROVIDERS:
            choices = ", ".join(SUPPORTED_PROVIDERS)
            raise ValueError(f"unsupported provider {selected_provider!r}; choose from {choices}")

        provider_env = {
            "openai": ("OPENAI_API_KEY", os.getenv("OPENAI_API_KEY"), "gpt-4o-mini"),
            "gemini": (
                "GEMINI_API_KEY or GOOGLE_API_KEY",
                os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"),
                "gemini-2.5-flash",
            ),
            "openrouter": (
                "OPENROUTER_API_KEY",
                os.getenv("OPENROUTER_API_KEY"),
                "openai/gpt-4o-mini",
            ),
        }
        api_key = None
        default_model = "gpt-4o-mini"
        if selected_provider != "mock":
            key_name, api_key, default_model = provider_env[selected_provider]
            if not api_key:
                raise ValueError(f"{key_name} must be set when using the {selected_provider} provider")

        return cls(
            provider=selected_provider,
            model=model or os.getenv(f"{selected_provider.upper()}_MODEL") or default_model,
            api_key=api_key,
            base_url=(
                os.getenv("OPENAI_BASE_URL")
                if selected_provider == "openai"
                else os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
                if selected_provider == "openrouter"
                else None
            ),
            run_directory=os.getenv("ORCHESTRA_RUN_DIRECTORY", "runs"),
        )
