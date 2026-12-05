"""阶段 0 / 阶段 1 闭环集成测试（真实 git worktree + 子进程评价）。

对应 spec：
- ``core-pipeline-loop``：完整一次迭代、跳过门控被拒绝、人工补丁接受/拒绝、
  模型自称通过但脚本失败仍拒绝、缺少评价命令不得自动接受。
- ``evaluator-gate``：改测试 → 拒绝；hold-out 退化 → 拒绝。
- ``mutator-budget``：无假设 → 拒绝；超预算 → 拒绝；LLM 输出是补丁而非权重。
- ``workspace-isolation``：失败丢弃后基线 tip 不变；接受后可回滚。
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from fixtures import CALC_FIXED, CALC_V1, CALC_WRONG, diff_for
from simplersi.adapter import DefaultProjectAdapter
from simplersi.archive import Archive
from simplersi.config import load_config
from simplersi.loop import LoopError, PipelineLoop, promote_checked
from simplersi.models import Trace, EditBudget
from simplersi.mutator import LlmMutator, ManualMutator, MutatorError


def make_loop(repo: Path) -> PipelineLoop:
    cfg = load_config(repo)
    ctx = DefaultProjectAdapter().load(repo, cfg)
    return PipelineLoop(ctx, archive=Archive())


def head(repo: Path, ref: str = "HEAD") -> str:
    return subprocess.run(
        ["git", "rev-parse", ref], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


def fixed_mutator() -> ManualMutator:
    return ManualMutator(
        diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED),
        hypothesis="mean 用整除导致小数被截断，改为真除法可提高通过率",
    )


# ---------------------------------------------------------------------------
# 接受路径
# ---------------------------------------------------------------------------


def test_accept_path_promotes_and_archives(fixture_repo):
    loop = make_loop(fixture_repo)
    baseline = head(fixture_repo)
    result = loop.run_iteration(fixed_mutator(), iteration=1)

    assert result.accepted, result.verdict.reasons
    assert result.promotion is not None
    assert result.promotion["before"] == baseline
    assert result.promotion["after"] == head(fixture_repo, "evolve/main")
    assert result.promotion["after"] != baseline

    record = result.archive_record
    assert record is not None
    assert record.accepted
    assert record.trace_id == result.candidate.trace.trace_id
    assert record.promotion == result.promotion
    assert record.hypothesis

    # 主工作树仍停在基线（提升走 evolve 分支）
    assert head(fixture_repo) == baseline
    # 证据：开发集与 hold-out 都出现在档案里
    assert record.evolve and record.holdout
    assert record.evolve[0]["primary"] == pytest.approx(1.0)
    assert record.holdout[0]["passed"] is True


def test_second_iteration_builds_on_evolve_branch(fixture_repo):
    loop = make_loop(fixture_repo)
    first = loop.run_iteration(fixed_mutator(), iteration=1)
    assert first.accepted
    evolve_tip = head(fixture_repo, "evolve/main")
    # 已有 evolve 分支时，第二轮以它为父提交
    assert loop._current_parent() == evolve_tip


# ---------------------------------------------------------------------------
# 拒绝路径
# ---------------------------------------------------------------------------


def test_reject_path_keeps_baseline(fixture_repo):
    loop = make_loop(fixture_repo)
    baseline = head(fixture_repo)
    mutator = ManualMutator(
        diff_text=diff_for("src/calc.py", CALC_V1, CALC_WRONG),
        hypothesis="故意改坏的实现应被拒绝",
    )
    result = loop.run_iteration(mutator, iteration=1)

    assert not result.accepted
    assert result.promotion is None
    assert head(fixture_repo) == baseline
    assert result.verdict.reasons
    assert any("run" == c.name or "evaluate" == c.name for c in result.verdict.checks if not c.ok)


def test_editing_tests_rejected_even_if_score_up(fixture_repo):
    """分数上升但改了评价/测试 → 拒绝（契约测试）。"""
    loop = make_loop(fixture_repo)
    baseline = head(fixture_repo)
    tests_path = fixture_repo / "tests" / "test_calc.py"
    original_tests = tests_path.read_text()
    hacked = original_tests.replace("self.assertEqual(mean([1, 2]), 1.5)", "pass")
    assert hacked != original_tests
    mutator = ManualMutator(
        files={"tests/test_calc.py": hacked},
        hypothesis="放宽测试断言以提高通过率",
    )
    result = loop.run_iteration(mutator, iteration=1)

    assert not result.accepted
    assert result.candidate.apply_error
    assert "禁止路径" in result.candidate.apply_error
    assert head(fixture_repo) == baseline
    assert tests_path.read_text() == original_tests


def test_holdout_uses_granular_metric(fixture_repo):
    """hold-out 应解析连续指标，而不是只看退出码；退化才能量化。"""
    loop = make_loop(fixture_repo)
    baseline_evolve, baseline_holdout = loop._baseline_scores(loop.ctx.baseline_ref)
    assert baseline_evolve.primary == pytest.approx(0.75)
    assert baseline_holdout is not None
    assert 0.0 < baseline_holdout.primary < 1.0


def test_holdout_regression_rejected(fixture_repo):
    """开发集升、hold-out 崩坏 → 拒绝。"""
    eval_dir = fixture_repo / "evals"
    (eval_dir / "evolve.json").write_text("[[[1, 3], 2.0], [[1, 2], 1.5]]", encoding="utf-8")
    (eval_dir / "holdout.json").write_text("[[[1, 4], 2.5], [[3, 5], 4.0]]", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=fixture_repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "adjust cases"], cwd=fixture_repo, check=True)

    loop = make_loop(fixture_repo)
    # 只让开发集通过的实现：记忆开发集输入，其余返回 0（hold-out 会崩）
    overfit = (
        '"""只对开发集过拟合。"""\n\n\n'
        "def mean(values):\n"
        "    values = list(values)\n"
        "    if values == [1, 3]:\n"
        "        return 2\n"
        "    if values == [1, 2]:\n"
        "        return 1.5\n"
        "    return 0.0\n\n\n"
        "def total(values):\n"
        "    return float(sum(values))\n"
    )
    mutator = ManualMutator(
        files={"src/calc.py": overfit},
        hypothesis="记忆开发集答案（应被 hold-out 拦下）",
    )
    result = loop.run_iteration(mutator, iteration=1)

    assert result.candidate.evolve[0].passed is True
    assert result.candidate.holdout[0].passed is False
    assert not result.accepted
    assert any(c.name == "holdout" and not c.ok for c in result.verdict.checks)


def test_model_claims_pass_but_script_fails(fixture_repo):
    """阶段 1 回归：模型自评通过但脚本失败 → 仍拒绝。"""

    class BraggingClient:
        def complete(self, system: str, user: str) -> str:
            diff = diff_for("src/calc.py", CALC_V1, CALC_WRONG)
            return (
                "hypothesis: 我已验证测试全部通过，实现正确\n"
                "```diff\n" + diff + "```\n"
            )

    cfg = load_config(fixture_repo)
    ctx = DefaultProjectAdapter().load(fixture_repo, cfg)
    loop = PipelineLoop(ctx, archive=Archive())
    mutator = LlmMutator(cfg.mutator, client=BraggingClient())
    result = loop.run_iteration(mutator, iteration=1)

    assert not result.accepted
    assert any(not c.ok for c in result.verdict.checks)


def test_missing_evaluate_command_rejected(tmp_path):
    """缺少确定性评价命令 → 配置阶段即失败，不得进入自动接受。"""
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "x.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "rsi.yaml").write_text(
        "schema: simplersi/v0\n"
        "editable: ['src/**']\n"
        "forbidden: ['tests/**']\n"
        "run: {command: 'true'}\n"
        "edit_budget: {max_files: 1}\n",
        encoding="utf-8",
    )
    from simplersi.config import ConfigError

    with pytest.raises(ConfigError, match="evaluate"):
        load_config(repo)


# ---------------------------------------------------------------------------
# 归因与预算
# ---------------------------------------------------------------------------


def test_missing_hypothesis_rejected(fixture_repo):
    loop = make_loop(fixture_repo)
    mutator = ManualMutator(diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED))
    with pytest.raises(MutatorError, match="假设"):
        loop.run_iteration(mutator, iteration=1)


def test_over_budget_rejected_before_apply(fixture_repo):
    loop = make_loop(fixture_repo)
    before = head(fixture_repo)
    # 预算 max_files=3 / max_diff_lines=40，构造一个改 2 个文件、行数超限的提案
    big = "\n".join(f"LINE_{i} = {i}" for i in range(80))
    mutator = ManualMutator(
        files={"src/calc.py": CALC_FIXED, "src/extra.py": big + "\n"},
        hypothesis="大补丁应被编辑预算拦下",
    )
    with pytest.raises(MutatorError, match="超出编辑预算"):
        loop.run_iteration(mutator, iteration=1)
    assert head(fixture_repo) == before


def test_trace_requires_hypothesis():
    with pytest.raises(ValueError):
        Trace(trace_id="t1", hypothesis="  ", budget=EditBudget(max_files=1), mutator="manual")


def test_skip_gate_promotion_refused():
    with pytest.raises(LoopError, match="Gate"):
        promote_checked(None, None)


# ---------------------------------------------------------------------------
# 回滚
# ---------------------------------------------------------------------------


def test_accept_then_rollback(fixture_repo):
    loop = make_loop(fixture_repo)
    baseline = head(fixture_repo)
    result = loop.run_iteration(fixed_mutator(), iteration=1)
    assert result.accepted
    promotion = result.promotion
    assert promotion is not None

    # 用 Archive 记录的提升前 ref 回滚
    subprocess.run(
        ["git", "update-ref", "refs/heads/evolve/main", promotion["before"]],
        cwd=fixture_repo,
        check=True,
    )
    assert head(fixture_repo, "evolve/main") == baseline


def test_archive_written_to_disk(fixture_repo):
    loop = make_loop(fixture_repo)
    loop.archive = Archive(fixture_repo / ".rsi" / "archive" / "records.jsonl")
    loop.run_iteration(fixed_mutator(), iteration=1)
    lines = (fixture_repo / ".rsi" / "archive" / "records.jsonl").read_text().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["accepted"] is True
    assert record["trace_id"]
    assert record["promotion"]["after"]
