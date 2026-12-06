"""Mutator 归因、编辑预算与 hold-out 上下文隔离测试（spec ``mutator-budget``）。"""

from __future__ import annotations

import json

import pytest

from fixtures import CALC_FIXED, CALC_V1, diff_for
from simplersi.adapter import DefaultProjectAdapter
from simplersi.config import load_config
from simplersi.models import EditBudget, Patch
from simplersi.mutator import (
    LlmMutator,
    ManualMutator,
    MutationRequest,
    MutatorError,
    enforce_budget,
)


class EchoClient:
    """记录收到的提示，返回固定 diff。"""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        return self.reply


def context(repo):
    cfg = load_config(repo)
    ctx = DefaultProjectAdapter().load(repo, cfg)
    return cfg, ctx


def request(budget=None):
    return MutationRequest(
        trace_id="trace-test",
        iteration=1,
        budget=budget or EditBudget(max_files=2, max_diff_lines=20),
        editable=("src/**",),
        forbidden=("tests/**", "evals/**", "evaluate.py"),
    )


def test_manual_mutator_requires_hypothesis(fixture_repo):
    cfg, ctx = context(fixture_repo)
    mutator = ManualMutator(diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED))
    with pytest.raises(MutatorError, match="假设"):
        mutator.propose(ctx, request())


def test_manual_mutator_binds_trace_and_budget(fixture_repo):
    cfg, ctx = context(fixture_repo)
    mutator = ManualMutator(
        diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED),
        hypothesis="真除法修复截断",
        expected_delta="pass_rate 0 → 1",
    )
    proposals = mutator.propose(ctx, request())
    assert len(proposals) == 1
    trace = proposals[0].trace
    assert trace.trace_id == "trace-test"
    assert trace.hypothesis == "真除法修复截断"
    assert trace.budget.max_files == 2
    assert proposals[0].patch.stats is not None


def test_manual_mutator_rejects_over_budget(fixture_repo):
    cfg, ctx = context(fixture_repo)
    big = "\n".join(f"X{i} = {i}" for i in range(50)) + "\n"
    mutator = ManualMutator(
        files={"src/calc.py": CALC_FIXED, "src/more.py": big},
        hypothesis="超出预算",
    )
    with pytest.raises(MutatorError, match="超出编辑预算"):
        mutator.propose(ctx, request(EditBudget(max_files=1, max_diff_lines=5)))


def test_enforce_budget_bytes(fixture_repo):
    patch = Patch(files={"src/calc.py": "x" * 500})
    with pytest.raises(MutatorError, match="字节"):
        enforce_budget(patch, EditBudget(max_bytes=10))


def test_llm_mutator_context_excludes_holdout(fixture_repo):
    cfg, ctx = context(fixture_repo)
    reply = "假设：修正实现\n```diff\n" + diff_for("src/calc.py", CALC_V1, CALC_FIXED) + "```\n"
    client = EchoClient(reply)
    mutator = LlmMutator(cfg.mutator, client=client)
    proposals = mutator.propose(ctx, request())

    assert len(proposals) == 1
    system, user = client.calls[0]
    # hold-out 用例数据绝不能出现在提示里
    holdout = json.loads((fixture_repo / "evals" / "holdout.json").read_text())
    for values, expected in holdout:
        assert str(values) not in user
    assert "holdout.json" not in user
    assert "evals/holdout" not in user
    # 可编辑文件内容可以出现
    assert "src/calc.py" in user
    # 输出是文件补丁，而不是权重
    assert proposals[0].patch.diff_text
    assert proposals[0].trace.hypothesis == "修正实现"


def test_llm_mutator_over_budget_not_applied(fixture_repo):
    cfg, ctx = context(fixture_repo)
    too_big = "".join(
        f"--- a/src/calc.py\n+++ b/src/calc.py\n@@ -{i+1},1 +{i+1},1 @@\n-x\n+y{i}\n"
        for i in range(30)
    )
    client = EchoClient("假设：大改\n```diff\n" + too_big + "```\n")
    mutator = LlmMutator(cfg.mutator, client=client)
    with pytest.raises(MutatorError, match="超出编辑预算"):
        mutator.propose(ctx, request(EditBudget(max_files=1, max_diff_lines=5)))


def test_llm_empty_diff_returns_no_proposal(fixture_repo):
    cfg, ctx = context(fixture_repo)
    client = EchoClient("假设：没有可改的\n```diff\n```\n")
    mutator = LlmMutator(cfg.mutator, client=client)
    assert mutator.propose(ctx, request()) == []


def test_llm_reply_without_hypothesis_uses_first_line(fixture_repo):
    cfg, ctx = context(fixture_repo)
    reply = "把整除改成真除法\n```diff\n" + diff_for("src/calc.py", CALC_V1, CALC_FIXED) + "```\n"
    client = EchoClient(reply)
    mutator = LlmMutator(cfg.mutator, client=client)
    proposals = mutator.propose(ctx, request())
    assert proposals[0].trace.hypothesis == "把整除改成真除法"
