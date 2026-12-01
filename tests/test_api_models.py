from __future__ import annotations

import unittest

from pydantic import ValidationError

from api.index import OrchestrateRequest


class ApiRequestTests(unittest.TestCase):
    def test_strips_problem_and_theme(self) -> None:
        request = OrchestrateRequest(problem="  build a plan ", theme=" AI ")
        self.assertEqual(request.problem, "build a plan")
        self.assertEqual(request.theme, "AI")

    def test_rejects_whitespace_only_problem(self) -> None:
        with self.assertRaises(ValidationError):
            OrchestrateRequest(problem="   ")

    def test_rejects_unexpected_request_fields(self) -> None:
        with self.assertRaises(ValidationError):
            OrchestrateRequest(problem="hello", api_key="not-accepted")

    def test_accepts_selected_provider(self) -> None:
        request = OrchestrateRequest(problem="hello", provider="gemini")
        self.assertEqual(request.provider, "gemini")

    def test_rejects_unknown_provider(self) -> None:
        with self.assertRaises(ValidationError):
            OrchestrateRequest(problem="hello", provider="unknown")


if __name__ == "__main__":
    unittest.main()
