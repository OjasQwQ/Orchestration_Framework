"""Environment-backed runtime configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


SUPPORTED_PROVIDERS = ("mock", "openai")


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
        api_key = os.getenv("OPENAI_API_KEY")
        selected_provider = "mock" if offline else (
            provider or os.getenv("ORCHESTRA_PROVIDER") or ("openai" if api_key else "mock")
        ).lower()
        if selected_provider not in SUPPORTED_PROVIDERS:
            choices = ", ".join(SUPPORTED_PROVIDERS)
            raise ValueError(f"unsupported provider {selected_provider!r}; choose from {choices}")
        if selected_provider == "openai" and not api_key:
            raise ValueError("OPENAI_API_KEY must be set when using the openai provider")

        return cls(
            provider=selected_provider,
            model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            api_key=api_key,
            base_url=os.getenv("OPENAI_BASE_URL"),
            run_directory=os.getenv("ORCHESTRA_RUN_DIRECTORY", "runs"),
        )
