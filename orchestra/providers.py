"""Gemini model client used by all orchestration stages."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib.parse import quote

from orchestra.tools import ALL_TOOLS, TOOLS_BY_NAME


class ProviderError(RuntimeError):
    """Raised when a configured model provider cannot complete a request."""


@dataclass
class ProviderResponse:
    text: str
    tool_calls: list[str] = field(default_factory=list)


class Provider(Protocol):
    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        enable_tools: bool = False,
    ) -> ProviderResponse: ...


class GeminiProvider:
    API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, *, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        enable_tools: bool = False,
    ) -> ProviderResponse:
        contents: list[dict[str, Any]] = [
            {"role": "user", "parts": [{"text": user_prompt}]}
        ]
        tool_calls_used: list[str] = []
        request_body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
        }
        if enable_tools:
            request_body["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": self._gemini_schema(tool.parameters),
                        }
                        for tool in ALL_TOOLS
                    ]
                }
            ]

        for round_index in range(4):
            payload = self._generate(request_body)
            candidates = payload.get("candidates")
            if not isinstance(candidates, list) or not candidates:
                raise ProviderError("Gemini returned no response candidates")
            candidate_content = candidates[0].get("content", {})
            parts = candidate_content.get("parts", [])
            if not isinstance(parts, list):
                raise ProviderError("Gemini returned an invalid response")
            calls = [
                part["functionCall"]
                for part in parts
                if isinstance(part, dict) and isinstance(part.get("functionCall"), dict)
            ]
            if not calls:
                text = "\n".join(
                    part["text"].strip()
                    for part in parts
                    if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip()
                )
                if not text:
                    raise ProviderError("Gemini returned an empty response")
                return ProviderResponse(text=text, tool_calls=tool_calls_used)
            if not enable_tools:
                raise ProviderError("Gemini requested tools when tool use was disabled")
            if round_index == 3:
                raise ProviderError("Gemini exceeded the maximum of three tool-call rounds")

            contents.append(candidate_content)
            function_responses = []
            for call in calls:
                name = call.get("name")
                tool = TOOLS_BY_NAME.get(name)
                if tool is None:
                    raise ProviderError(f"Gemini requested unregistered tool {name!r}")
                arguments = call.get("args", {})
                if not isinstance(arguments, dict):
                    raise ProviderError(f"Gemini returned invalid arguments for tool {tool.name}")
                try:
                    result = tool.handler(arguments)
                except ValueError as exc:
                    raise ProviderError(f"Invalid arguments for tool {tool.name}: {exc}") from exc
                tool_calls_used.append(tool.name)
                function_responses.append(
                    {"functionResponse": {"name": tool.name, "response": {"result": result}}}
                )
            contents.append({"role": "user", "parts": function_responses})

        raise ProviderError("Gemini did not return a final response")

    @classmethod
    def _gemini_schema(cls, schema: dict[str, Any]) -> dict[str, Any]:
        converted: dict[str, Any] = {}
        for key, value in schema.items():
            if key == "additionalProperties":
                continue
            if key == "type" and isinstance(value, str):
                converted[key] = value.upper()
            elif key == "properties" and isinstance(value, dict):
                converted[key] = {
                    name: cls._gemini_schema(property_schema)
                    for name, property_schema in value.items()
                }
            else:
                converted[key] = value
        return converted

    def _generate(self, body: dict[str, Any]) -> dict[str, Any]:
        url = self.API_URL.format(model=quote(self.model, safe=""))
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                error_payload = json.loads(exc.read().decode("utf-8"))
                message = error_payload.get("error", {}).get("message", "")
            except (UnicodeDecodeError, json.JSONDecodeError):
                message = ""
            if not isinstance(message, str):
                message = ""
            message = message.replace(self.api_key, "[redacted]")[:500]
            detail = f": {message}" if message else ""
            raise ProviderError(f"Gemini API returned HTTP {exc.code}{detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ProviderError("Could not connect to the Gemini API") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError("Gemini returned an invalid JSON response") from exc
        if not isinstance(payload, dict):
            raise ProviderError("Gemini returned an invalid response")
        if "error" in payload:
            raise ProviderError("Gemini returned an API error")
        return payload
