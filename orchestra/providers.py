"""LLM provider implementations used by the orchestrator."""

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


class MockProvider:
    """Deterministic provider for local development and tests."""

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        enable_tools: bool = False,
    ) -> ProviderResponse:
        del enable_tools
        if "final synthesis" in system_prompt.lower():
            return ProviderResponse(
                "Offline synthesis: the specialist outputs below form the proposed response. "
                "Review their recommendations together, validate assumptions, and turn the "
                "highest-priority actions into the next work items.\n\n"
                + user_prompt[:6000]
            )
        return ProviderResponse(
            "Offline analysis prepared from the task and this agent's specialization. "
            "Use the following as a starting point, then verify assumptions with relevant "
            "evidence before acting.\n\n"
            f"Task context:\n{user_prompt[:2500]}"
        )


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str | None = None,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ProviderError(
                "The openai package is required for the openai provider; install requirements.txt"
            ) from exc

        self.model = model
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=60.0,
            max_retries=2,
            default_headers=default_headers,
        )

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        enable_tools: bool = False,
    ) -> ProviderResponse:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        tool_calls_used: list[str] = []
        tools = [tool.to_openai_tool() for tool in ALL_TOOLS] if enable_tools else None

        for round_index in range(4):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools,
                tool_choice="auto" if tools else None,
            )
            choice = response.choices[0]
            message = choice.message
            calls = message.tool_calls or []
            if not calls:
                text = (message.content or "").strip()
                if not text:
                    raise ProviderError("The model returned an empty response")
                return ProviderResponse(text=text, tool_calls=tool_calls_used)
            if not enable_tools:
                raise ProviderError("The model requested tools when tool use was disabled")
            if round_index == 3:
                raise ProviderError("The model exceeded the maximum of three tool-call rounds")

            messages.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.function.name,
                                "arguments": call.function.arguments,
                            },
                        }
                        for call in calls
                    ],
                }
            )
            for call in calls:
                tool = TOOLS_BY_NAME.get(call.function.name)
                if tool is None:
                    raise ProviderError(f"The model requested unregistered tool {call.function.name!r}")
                try:
                    arguments = json.loads(call.function.arguments)
                    if not isinstance(arguments, dict):
                        raise ValueError("tool arguments must be a JSON object")
                    result = tool.handler(arguments)
                except (json.JSONDecodeError, ValueError) as exc:
                    raise ProviderError(f"Invalid arguments for tool {tool.name}: {exc}") from exc
                tool_calls_used.append(tool.name)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": json.dumps(result),
                    }
                )

        raise ProviderError("The model did not return a final response")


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
            raise ProviderError(f"Gemini API returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ProviderError("Could not connect to the Gemini API") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError("Gemini returned an invalid JSON response") from exc
        if not isinstance(payload, dict):
            raise ProviderError("Gemini returned an invalid response")
        if "error" in payload:
            raise ProviderError("Gemini returned an API error")
        return payload


def create_provider(provider: str, *, api_key: str | None, model: str, base_url: str | None) -> Provider:
    if provider == "mock":
        return MockProvider()
    if provider == "openai":
        if not api_key:
            raise ProviderError("OPENAI_API_KEY must be set when using the openai provider")
        return OpenAICompatibleProvider(api_key=api_key, model=model, base_url=base_url)
    if provider == "openrouter":
        if not api_key:
            raise ProviderError("OPENROUTER_API_KEY must be set when using the openrouter provider")
        return OpenAICompatibleProvider(
            api_key=api_key,
            model=model,
            base_url=base_url or "https://openrouter.ai/api/v1",
        )
    if provider == "gemini":
        if not api_key:
            raise ProviderError("GEMINI_API_KEY or GOOGLE_API_KEY must be set when using Gemini")
        return GeminiProvider(api_key=api_key, model=model)
    raise ProviderError(f"Unsupported provider: {provider}")
