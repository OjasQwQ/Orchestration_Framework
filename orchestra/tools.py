"""Small, read-only tools available to agent runs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable


@dataclass(frozen=True)
class ToolSpec:
    name: str
    permission: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[dict[str, Any]], dict[str, Any]]

    def to_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def _text_stats(arguments: dict[str, Any]) -> dict[str, Any]:
    text = arguments.get("text")
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    return {
        "characters": len(text),
        "words": len(text.split()),
        "lines": len(text.splitlines()),
    }


def _utc_time(_: dict[str, Any]) -> dict[str, str]:
    return {"utc": datetime.now(timezone.utc).isoformat()}


ALL_TOOLS = (
    ToolSpec(
        name="text_stats",
        permission="read",
        description="Count the characters, words, and lines in supplied text.",
        parameters={
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
        handler=_text_stats,
    ),
    ToolSpec(
        name="current_utc_time",
        permission="read",
        description="Get the current time in UTC.",
        parameters={
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        handler=_utc_time,
    ),
)

TOOLS_BY_NAME = {tool.name: tool for tool in ALL_TOOLS}
