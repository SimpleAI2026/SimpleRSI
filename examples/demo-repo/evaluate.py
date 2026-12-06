"""确定性评价脚本（示例工程）。

用法：
    python3 evaluate.py --split evolve
    python3 evaluate.py --split holdout

输出形如 ``SCORE evolve pass_rate=0.7500``；退出码表示是否全过。
评价器与 cases 数据受 rsi.yaml 保护，候选不得修改。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from calc import mean  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["evolve", "holdout"], default="evolve")
    args = parser.parse_args(argv)

    cases = json.loads((ROOT / "evals" / f"{args.split}.json").read_text(encoding="utf-8"))
    passed = 0
    for values, expected in cases:
        try:
            got = mean(list(values))
        except Exception:  # 候选实现崩溃记为失败
            continue
        if abs(float(got) - float(expected)) < 1e-9:
            passed += 1
    rate = passed / len(cases) if cases else 0.0
    print(f"SCORE {args.split} pass_rate={rate:.4f}")
    return 0 if rate == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
