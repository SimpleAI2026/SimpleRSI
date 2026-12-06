"""冒烟锚点：只要求模块可导入、关键符号存在。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


class SmokeTests(unittest.TestCase):
    def test_importable(self) -> None:
        import calc

        self.assertTrue(callable(calc.mean))
        self.assertTrue(callable(calc.total))

    def test_evaluate_cases_exist(self) -> None:
        self.assertTrue((ROOT / "evals" / "evolve.json").is_file())
        self.assertTrue((ROOT / "evals" / "holdout.json").is_file())


if __name__ == "__main__":
    unittest.main()
