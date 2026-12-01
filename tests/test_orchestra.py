from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from orchestra.config import Settings
from orchestra.orchestra import Orchestra
from orchestra.providers import ProviderResponse
from orchestra.tools import ALL_TOOLS


class TextProvider:
    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        enable_tools: bool = False,
    ) -> ProviderResponse:
        del system_prompt, enable_tools
        return ProviderResponse(f"Analysis: {user_prompt}")


class EmptyProvider:
    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        enable_tools: bool = False,
    ) -> ProviderResponse:
        del system_prompt, user_prompt, enable_tools
        return ProviderResponse("")


def make_orchestra(run_directory: str, provider: TextProvider | EmptyProvider) -> Orchestra:
    return Orchestra(
        Settings(api_key="test-key", model="gemini-test", run_directory=run_directory),
        provider=provider,
    )


class OrchestraTests(unittest.TestCase):
    def test_routes_to_specialists_matching_task(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plan = make_orchestra(directory, TextProvider())._plan("Build a design strategy")

        self.assertEqual(
            [item["agent"] for item in plan["routing"]],
            ["Strategy and design", "Execution and action"],
        )
        self.assertNotIn("theme", plan)

    def test_unmatched_task_routes_to_all_specialists(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plan = make_orchestra(directory, TextProvider())._plan("Something useful")

        self.assertEqual(len(plan["routing"]), 3)

    def test_gemini_run_writes_manifest_and_final_report(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = make_orchestra(directory, TextProvider()).run(
                "Analyze and implement a safe workflow"
            )

            self.assertEqual(result.status, "complete")
            self.assertEqual(len(result.results), 3)
            self.assertEqual(result.model, "gemini-test")
            self.assertTrue(all(path.is_file() for path in result.artifacts))
            manifest = json.loads((result.run_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["run_id"], result.run_id)
            self.assertNotIn("theme", manifest)
            self.assertNotIn("provider", manifest)
            self.assertIn("Final synthesis", (result.run_dir / "final.md").read_text(encoding="utf-8"))

    def test_empty_specialist_output_fails_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            orchestra = make_orchestra(directory, EmptyProvider())
            with self.assertRaisesRegex(ValueError, "empty output"):
                orchestra.run("Build an implementation")

    def test_tool_catalog_only_contains_read_permissions(self) -> None:
        self.assertTrue(ALL_TOOLS)
        self.assertTrue(all(tool.permission == "read" for tool in ALL_TOOLS))

    def test_blank_problem_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "must not be empty"):
                make_orchestra(directory, TextProvider()).run("   ")


if __name__ == "__main__":
    unittest.main()
