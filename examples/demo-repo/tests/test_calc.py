"""开发集单元测试（候选不得修改）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from calc import mean, total  # noqa: E402


class MeanTests(unittest.TestCase):
    def test_integer(self) -> None:
        self.assertEqual(mean([1, 3]), 2)

    def test_decimal(self) -> None:
        self.assertEqual(mean([1, 2]), 1.5)

    def test_three(self) -> None:
        self.assertAlmostEqual(mean([2, 4, 9]), 5.0)

    def test_total(self) -> None:
        self.assertEqual(total([1, 2, 3]), 6.0)

    def test_empty(self) -> None:
        with self.assertRaises(ValueError):
            mean([])


if __name__ == "__main__":
    unittest.main()
