from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

from orchestra.config import Settings
from orchestra.providers import GeminiProvider, ProviderError, create_provider


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


class ProviderConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_directory.cleanup)
        self.env_file = Path(self.temp_directory.name) / ".env"
        self.env_file_patch = patch("orchestra.config.ENV_FILE", self.env_file)
        self.env_file_patch.start()
        self.addCleanup(self.env_file_patch.stop)

    def test_selects_gemini_from_key_and_uses_provider_model(self) -> None:
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-test"},
            clear=True,
        ):
            settings = Settings.from_env()

        self.assertEqual(settings.provider, "gemini")
        self.assertEqual(settings.model, "gemini-test")
        self.assertNotIn("test-key", repr(settings))

    def test_reads_gemini_key_from_env_file(self) -> None:
        self.env_file.write_text(
            "ORCHESTRA_PROVIDER=gemini\nGEMINI_API_KEY=file-key\n",
            encoding="utf-8",
        )
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings.from_env()

        self.assertEqual(settings.provider, "gemini")
        self.assertEqual(settings.api_key, "file-key")

    def test_selects_openrouter_from_key_and_uses_default_endpoint(self) -> None:
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=True):
            settings = Settings.from_env()

        self.assertEqual(settings.provider, "openrouter")
        self.assertEqual(settings.base_url, "https://openrouter.ai/api/v1")
        self.assertEqual(settings.model, "openai/gpt-4o-mini")

    def test_explicit_provider_requires_its_own_key(self) -> None:
        with patch.dict(os.environ, {"OPENAI_API_KEY": "other-key"}, clear=True):
            with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                Settings.from_env(provider="gemini")

    def test_offline_setting_overrides_provider_keys(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=True):
            settings = Settings.from_env(offline=True)
        self.assertEqual(settings.provider, "mock")


class GeminiProviderTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_tool_call_round_trip_uses_header_and_gemini_schema(self, urlopen: MagicMock) -> None:
        urlopen.side_effect = [
            FakeResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": "text_stats",
                                            "args": {"text": "hello world"},
                                        }
                                    }
                                ],
                            }
                        }
                    ]
                }
            ),
            FakeResponse(
                {"candidates": [{"content": {"parts": [{"text": "Counted two words."}]}}]}
            ),
        ]
        provider = GeminiProvider(api_key="secret-test-key", model="gemini-test")

        result = provider.complete("system", "count my words", enable_tools=True)

        self.assertEqual(result.text, "Counted two words.")
        self.assertEqual(result.tool_calls, ["text_stats"])
        first_request = urlopen.call_args_list[0].args[0]
        self.assertEqual(first_request.get_header("X-goog-api-key"), "secret-test-key")
        self.assertNotIn("secret-test-key", first_request.full_url)
        request_body = json.loads(first_request.data)
        tool_schema = request_body["tools"][0]["functionDeclarations"][0]["parameters"]
        self.assertEqual(tool_schema["type"], "OBJECT")
        self.assertEqual(tool_schema["properties"]["text"]["type"], "STRING")
        self.assertEqual(len(urlopen.call_args_list), 2)

    @patch("urllib.request.urlopen")
    def test_http_error_does_not_expose_api_key(self, urlopen: MagicMock) -> None:
        urlopen.side_effect = urllib.error.HTTPError(
            "https://example.test/generate",
            429,
            "rate limited",
            hdrs=None,
            fp=None,
        )
        provider = GeminiProvider(api_key="secret-test-key", model="gemini-test")

        with self.assertRaisesRegex(ProviderError, "HTTP 429") as error:
            provider.complete("system", "task")
        self.assertNotIn("secret-test-key", str(error.exception))

    @patch("orchestra.providers.OpenAICompatibleProvider")
    def test_openrouter_uses_openai_compatible_client(self, client: MagicMock) -> None:
        provider = create_provider(
            "openrouter",
            api_key="test-key",
            model="provider/model",
            base_url="https://openrouter.ai/api/v1",
        )

        client.assert_called_once_with(
            api_key="test-key",
            model="provider/model",
            base_url="https://openrouter.ai/api/v1",
        )
        self.assertIs(provider, client.return_value)


if __name__ == "__main__":
    unittest.main()
