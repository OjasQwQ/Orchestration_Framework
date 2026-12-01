from __future__ import annotations

import unittest

from pydantic import ValidationError

from api.index import OrchestrateRequest


class ApiRequestTests(unittest.TestCase):
    def test_strips_problem(self) -> None:
        request = OrchestrateRequest(problem="  build a plan ")
        self.assertEqual(request.problem, "build a plan")

    def test_rejects_whitespace_only_problem(self) -> None:
        with self.assertRaises(ValidationError):
            OrchestrateRequest(problem="   ")

    def test_rejects_removed_theme_and_provider_fields(self) -> None:
        for field in ("theme", "provider"):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    OrchestrateRequest(problem="hello", **{field: "not-supported"})

    def test_rejects_api_key_in_request(self) -> None:
        with self.assertRaises(ValidationError):
            OrchestrateRequest(problem="hello", api_key="not-accepted")


if __name__ == "__main__":
    unittest.main()
