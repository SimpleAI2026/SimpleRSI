"""示例工程 ``examples/demo-repo`` 的端到端测试（accept / reject 两条路径）。

示例目录本身是模板，测试会把它复制到 tmp 并 ``git init``，避免污染仓库。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from simplersi.archive import Archive
from simplersi.cli import main
from simplersi.config import load_config
from simplersi.loop import PipelineLoop
from simplersi.adapter import DefaultProjectAdapter
from simplersi.mutator import ManualMutator, MutatorError

DEMO = Path(__file__).resolve().parents[1] / "examples" / "demo-repo"

FIX_DIFF = """\
--- a/src/calc.py
+++ b/src/calc.py
@@ -9,7 +9,7 @@
 def mean(values: list[float]) -> float:
-    \"\"\"返回算术平均值（Bug：整除截断）。\"\"\"
+    \"\"\"返回算术平均值。\"\"\"
     if not values:
         raise ValueError("values 不能为空")
-    return sum(values) // len(values)
+    return sum(values) / len(values)
 
 
 def total(values: list[float]) -> float:
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture()
def demo_repo(tmp_path: Path) -> Path:
    target = tmp_path / "demo"
    shutil.copytree(DEMO, target, ignore=shutil.ignore_patterns("__pycache__", ".rsi"))
    _git(target, "init", "-q")
    _git(target, "config", "user.email", "demo@example.com")
    _git(target, "config", "user.name", "demo")
    _git(target, "add", "-A")
    _git(target, "commit", "-q", "-m", "demo baseline")
    return target


def test_demo_config_is_valid(demo_repo):
    cfg = load_config(demo_repo)
    assert cfg.project_name == "demo-calc"
    assert cfg.has_holdout
    assert cfg.mutator.kind == "manual"
    assert cfg.editable == ("src/**", "prompts/**")


def test_demo_accept_path(demo_repo):
    cfg = load_config(demo_repo)
    ctx = DefaultProjectAdapter().load(demo_repo, cfg)
    loop = PipelineLoop(ctx, archive=Archive())
    mutator = ManualMutator(diff_text=FIX_DIFF, hypothesis="整除截断导致小数丢失，改真除法")
    result = loop.run_iteration(mutator, iteration=1)

    assert result.accepted, result.verdict.reasons
    assert result.promotion is not None
    assert result.candidate.evolve[0].primary == pytest.approx(1.0)
    assert result.candidate.holdout[0].passed


def test_demo_reject_when_editing_tests(demo_repo):
    cfg = load_config(demo_repo)
    ctx = DefaultProjectAdapter().load(demo_repo, cfg)
    loop = PipelineLoop(ctx, archive=Archive())
    baseline = _git(demo_repo, "rev-parse", "HEAD")
    tests = (demo_repo / "tests" / "test_calc.py").read_text()
    mutator = ManualMutator(
        files={"tests/test_calc.py": tests.replace("mean([1, 2]), 1.5", "mean([1, 2]), 1")},
        hypothesis="改测试让它通过",
    )
    result = loop.run_iteration(mutator, iteration=1)

    assert not result.accepted
    assert result.candidate.apply_error
    assert _git(demo_repo, "rev-parse", "HEAD") == baseline


def test_demo_reject_over_budget(demo_repo):
    cfg = load_config(demo_repo)
    ctx = DefaultProjectAdapter().load(demo_repo, cfg)
    loop = PipelineLoop(ctx, archive=Archive())
    mutator = ManualMutator(
        files={"src/calc.py": (demo_repo / "src" / "calc.py").read_text() + "# x\n" * 200},
        hypothesis="大改实现",
    )
    with pytest.raises(MutatorError, match="预算"):
        loop.run_iteration(mutator, iteration=1)


def test_cli_check_and_run(demo_repo, capsys):
    assert main(["check", "--root", str(demo_repo)]) == 0
    patch_file = demo_repo.parent / "fix.diff"
    patch_file.write_text(FIX_DIFF, encoding="utf-8")
    code = main(
        [
            "run",
            "--root",
            str(demo_repo),
            "--patch",
            str(patch_file),
            "--hypothesis",
            "整除截断导致小数丢失，改真除法",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert '"accepted": true' in out


def test_cli_run_without_patch_fails(demo_repo, capsys):
    code = main(["run", "--root", str(demo_repo), "--hypothesis", "无补丁"])
    assert code == 2
    assert "补丁" in capsys.readouterr().err
