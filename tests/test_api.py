"""Smoke tests for the optional continuous-assurance API."""

import unittest

from api import app, health


class ApiTests(unittest.TestCase):
    def test_health_endpoint(self) -> None:
        self.assertEqual(health()["status"], "ok")
        self.assertEqual(app.title, "A²PEC Assurance API")


if __name__ == "__main__":
    unittest.main()
