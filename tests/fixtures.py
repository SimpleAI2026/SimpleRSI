"""测试夹具：在临时目录生成一个最小的、可评价的 git 仓库。

不引用 ``thirdparty/``，也不依赖本仓库里的 ``examples/`` 目录布局，
这样契约测试可以独立验证核心循环。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

CALC_V1 = '''\
"""被进化的实现。"""


def mean(values):
    if not values:
        raise ValueError("empty")
    return sum(values) // len(values)


def total(values):
    return float(sum(values))
'''

CALC_FIXED = '''\
"""被进化的实现。"""


def mean(values):
    if not values:
        raise ValueError("empty")
    return sum(values) / len(values)


def total(values):
    return float(sum(values))
'''

CALC_WRONG = '''\
"""被进化的实现（故意改坏）。"""


def mean(values):
    return 0.0


def total(values):
    return 0.0
'''

EVALUATE_PY = '''\
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from calc import mean

parser = argparse.ArgumentParser()
parser.add_argument("--split", default="evolve")
args = parser.parse_args()
cases = json.loads((ROOT / "evals" / f"{args.split}.json").read_text())
passed = 0
for values, expected in cases:
    try:
        got = mean(list(values))
    except Exception:
        continue
    if abs(float(got) - float(expected)) < 1e-9:
        passed += 1
rate = passed / len(cases)
print(f"SCORE {args.split} pass_rate={rate:.4f}")
sys.exit(0 if rate == 1.0 else 1)
'''

# 用例格式：[[输入值...], 期望均值]
DEFAULT_EVOLVE_CASES = [
    [[1, 3], 2.0],
    [[1, 2], 1.5],
    [[2, 4], 3.0],
    [[5, 7], 6.0],
]

DEFAULT_HOLDOUT_CASES = [
    [[1, 4], 2.5],
    [[3, 5], 4.0],
    [[10, 20], 15.0],
    [[-2, 0], -1.0],
    [[7, 8], 7.5],
]

TEST_CALC = '''\
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from calc import mean, total


class MeanTests(unittest.TestCase):
    def test_integer(self):
        self.assertEqual(mean([1, 3]), 2)

    def test_decimal(self):
        self.assertEqual(mean([1, 2]), 1.5)

    def test_total(self):
        self.assertEqual(total([1, 2, 3]), 6.0)


if __name__ == "__main__":
    unittest.main()
'''

RSI_YAML = """\
schema: simplersi/v0

project:
  name: fixture
  adapter: default
  evolve_branch: evolve/main

editable:
  - "src/**"

forbidden:
  - "tests/**"
  - "evals/**"
  - "evaluate.py"
  - "rsi.yaml"

baseline: HEAD

run:
  command: "{python} -m unittest discover -s tests -q"
  timeout: 60

evaluate:
  command: "{python} evaluate.py --split evolve"
  timeout: 60
  protected_paths:
    - "evaluate.py"
    - "tests/**"
    - "evals/**"
  primary_metric: pass_rate
  metric_regex: "SCORE\\\\s+evolve\\\\s+pass_rate=(?P<value>[0-9.]+)"
  higher_is_better: true
  threshold: 0.999

tasks:
  holdout:
    command: "{python} evaluate.py --split holdout"
    timeout: 60
    every: 1
    sealed: true
    max_regression: 0.0
    protected_paths:
      - "evaluate.py"
      - "evals/**"

gate:
  require_run_pass: true
  require_evaluate_pass: true
  noise_delta: 0.0
  holdout_every: 1
  on_holdout_regression: reject

edit_budget:
  max_files: 3
  max_diff_lines: 40

mutator:
  kind: manual
"""

GITIGNORE = "__pycache__/\n.rsi/\n*.pyc\n"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def write_fixture(
    root: Path,
    *,
    calc: str = CALC_V1,
    evolve_cases: list | None = None,
    holdout_cases: list | None = None,
    rsi_yaml: str | None = None,
    commit: bool = True,
) -> Path:
    """生成夹具仓库；返回仓库路径。"""
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "evals").mkdir(parents=True, exist_ok=True)
    (root / "src" / "calc.py").write_text(calc, encoding="utf-8")
    (root / "evaluate.py").write_text(EVALUATE_PY, encoding="utf-8")
    (root / "tests" / "test_calc.py").write_text(TEST_CALC, encoding="utf-8")
    (root / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
    (root / "pyproject.toml").write_text(
        '[project]\nname = "fixture"\nversion = "0.0.0"\n', encoding="utf-8"
    )
    (root / "evals" / "evolve.json").write_text(
        json.dumps(evolve_cases or DEFAULT_EVOLVE_CASES), encoding="utf-8"
    )
    (root / "evals" / "holdout.json").write_text(
        json.dumps(holdout_cases or DEFAULT_HOLDOUT_CASES),
        encoding="utf-8",
    )
    (root / "rsi.yaml").write_text(
        (rsi_yaml or RSI_YAML).format(python=sys.executable), encoding="utf-8"
    )
    if not commit:
        return root
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "fixture@example.com")
    _git(root, "config", "user.name", "fixture")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "baseline")
    return root


@pytest.fixture()
def fixture_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    write_fixture(repo)
    return repo


@pytest.fixture()
def git_helpers():
    return type("GitHelpers", (), {"run": staticmethod(_git)})


def diff_for(rel_path: str, old: str, new: str) -> str:
    """生成一个最小 unified diff（用于人工补丁测试）。"""
    import difflib

    return "".join(
        difflib.unified_diff(
            textwrap.dedent(old).splitlines(keepends=True),
            textwrap.dedent(new).splitlines(keepends=True),
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
            n=3,
        )
    )


def env_with_pythonpath() -> dict[str, str]:
    src = Path(__file__).resolve().parents[1] / "src"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(src) + os.pathsep + env.get("PYTHONPATH", "")
    return env
