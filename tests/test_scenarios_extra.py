"""补充场景：空提案、回滚策略、阶段 0 人工路径与第三方依赖约束。"""

from __future__ import annotations

import subprocess
from pathlib import Path

from fixtures import CALC_FIXED, CALC_V1, diff_for
from simplersi.adapter import DefaultProjectAdapter
from simplersi.archive import Archive
from simplersi.config import load_config
from simplersi.loop import PipelineLoop
from simplersi.mutator import ManualMutator
from simplersi.runner import truncate


def make_loop(repo: Path) -> PipelineLoop:
    cfg = load_config(repo)
    ctx = DefaultProjectAdapter().load(repo, cfg)
    return PipelineLoop(ctx, archive=Archive())


def head(repo: Path, ref: str = "HEAD") -> str:
    return subprocess.run(
        ["git", "rev-parse", ref], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_empty_proposal_is_archived_as_rejection(fixture_repo):
    loop = make_loop(fixture_repo)

    class SilentMutator:
        name = "silent"

        def propose(self, ctx, request):
            return []

    result = loop.run_iteration(SilentMutator(), iteration=1)
    assert not result.accepted
    assert result.verdict.checks[0].name == "proposal"
    assert result.archive_record is not None
    assert result.archive_record.accepted is False


def test_no_thirdparty_dependency_importable():
    """MVP 不得把 thirdparty/prime-agent 当运行时 import 路径。"""
    import simplersi
    import simplersi.config
    import simplersi.gate
    import simplersi.loop
    import simplersi.mutator
    import simplersi.workspace

    modules = [
        simplersi,
        simplersi.config,
        simplersi.gate,
        simplersi.loop,
        simplersi.mutator,
        simplersi.workspace,
    ]
    for module in modules:
        source = Path(module.__file__).read_text(encoding="utf-8")
        for line in source.splitlines():
            stripped = line.strip()
            assert not (stripped.startswith(("import ", "from ")) and "thirdparty" in stripped), line


def test_runner_truncates_long_output():
    assert "已截断" in truncate("x" * 50000, limit=100)


def test_gitignore_excludes_thirdparty():
    root = Path(__file__).resolve().parents[1]
    text = (root / ".gitignore").read_text(encoding="utf-8")
    assert "thirdparty/" in text
    assert ".venv/" in text


def test_manual_stage0_path_needs_no_llm(fixture_repo):
    """阶段 0：人类提供补丁即可走完隔离 → 评价 → 门控 → 提升。"""
    loop = make_loop(fixture_repo)
    mutator = ManualMutator(
        diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED),
        hypothesis="真除法修复截断，开发集与 hold-out 同时受益",
        expected_delta="pass_rate 0 → 1",
    )
    result = loop.run_iteration(mutator, iteration=1)
    assert result.accepted
    assert result.candidate.trace.mutator == "manual"
    assert result.archive_record is not None
    assert result.archive_record.promotion


def test_rollback_policy_moves_evolve_branch_back(fixture_repo):
    """配置 rollback 且 hold-out 退化时，evolve 分支回到候选前的 ref。"""
    repo = fixture_repo
    yaml_path = repo / "rsi.yaml"
    text = yaml_path.read_text(encoding="utf-8").replace(
        "on_holdout_regression: reject", "on_holdout_regression: rollback"
    )
    yaml_path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "rollback policy"], cwd=repo, check=True)

    baseline = head(repo)
    subprocess.run(["git", "branch", "evolve/main", baseline], cwd=repo, check=True)

    loop = make_loop(repo)
    overfit = (
        "def mean(values):\n"
        "    values = list(values)\n"
        "    if values == [1, 3]:\n"
        "        return 2\n"
        "    if values == [1, 2]:\n"
        "        return 1.5\n"
        "    if values == [2, 4]:\n"
        "        return 3\n"
        "    if values == [5, 7]:\n"
        "        return 6\n"
        "    return 0.0\n\n"
        "def total(values):\n"
        "    return float(sum(values))\n"
    )
    mutator = ManualMutator(files={"src/calc.py": overfit}, hypothesis="记忆开发集")
    result = loop.run_iteration(mutator, iteration=1)

    assert not result.accepted
    assert result.rolled_back is True
    assert head(repo, "evolve/main") == baseline
