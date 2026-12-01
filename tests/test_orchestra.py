from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from orchestra.config import Settings
from orchestra.orchestra import Orchestra
from orchestra.providers import MockProvider, ProviderResponse
from orchestra.tools import ALL_TOOLS


class EmptyProvider:
    def complete(self, system_prompt: str, user_prompt: str, *, enable_tools: bool = False) -> ProviderResponse:
        return ProviderResponse("")


class OrchestraTests(unittest.TestCase):
    def test_provider_defaults_to_mock_without_api_key(self) -> None:
        with patch.dict(os.environ, {"OPENAI_API_KEY": "", "ORCHESTRA_PROVIDER": ""}):
            settings = Settings.from_env()
        self.assertEqual(settings.provider, "mock")

    def test_openai_requires_api_key(self) -> None:
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                Settings.from_env(provider="openai")

    def test_routes_to_specialists_matching_task(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            orchestra = Orchestra(
                Settings(provider="mock", model="test", run_directory=directory),
                provider=MockProvider(),
            )
            plan = orchestra._plan("Build a design strategy", "")

        self.assertEqual(
            [item["agent"] for item in plan["routing"]],
            ["strategy and design", "execution and action"],
        )

    def test_unmatched_task_routes_to_all_specialists(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            orchestra = Orchestra(
                Settings(provider="mock", model="test", run_directory=directory),
                provider=MockProvider(),
            )
            plan = orchestra._plan("Something useful", "")

        self.assertEqual(len(plan["routing"]), 3)

    def test_offline_run_writes_manifest_and_final_report(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = Orchestra(
                Settings(provider="mock", model="test", run_directory=directory),
                provider=MockProvider(),
            ).run("Analyze and implement a safe workflow", theme="AI")

            self.assertEqual(result.status, "complete")
            self.assertEqual(result.provider, "mock")
            self.assertEqual(len(result.results), 3)
            self.assertEqual(result.mode, "offline-simulated")
            self.assertTrue(all(path.is_file() for path in result.artifacts))
            manifest = json.loads((result.run_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["run_id"], result.run_id)
            self.assertIn("Offline synthesis", (result.run_dir / "final.md").read_text(encoding="utf-8"))

    def test_empty_specialist_output_fails_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            orchestra = Orchestra(
                Settings(provider="mock", model="test", run_directory=directory),
                provider=EmptyProvider(),
            )
            with self.assertRaisesRegex(ValueError, "empty output"):
                orchestra.run("Build an implementation")

    def test_tool_catalog_only_contains_read_permissions(self) -> None:
        self.assertTrue(ALL_TOOLS)
        self.assertTrue(all(tool.permission == "read" for tool in ALL_TOOLS))

    def test_blank_problem_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            orchestra = Orchestra(
                Settings(provider="mock", model="test", run_directory=directory),
                provider=MockProvider(),
            )
            with self.assertRaisesRegex(ValueError, "must not be empty"):
                orchestra.run("   ")


if __name__ == "__main__":
    unittest.main()
