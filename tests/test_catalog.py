#!/usr/bin/env python3
"""Run the catalog consistency check."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CatalogValidationTest(unittest.TestCase):
    def test_validate_catalog(self) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/research/validate_catalog.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            result.stdout + result.stderr,
        )
        self.assertIn("catalog ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
