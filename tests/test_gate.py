"""Gate 非补偿判据的单元测试（不跑子进程）。"""

from __future__ import annotations

from simplersi.adapter import ProjectContext
from simplersi.config import load_config
from simplersi.gate import Gate, GateInput
from simplersi.models import PatchStats, RunTrace, Scorecard


def build(repo):
    cfg = load_config(repo)
    ctx = ProjectContext(
        root=repo,
        config=cfg,
        editable=cfg.editable,
        forbidden=cfg.forbidden,
        baseline_ref="0" * 40,
    )
    return Gate(ctx)


def ok_run():
    return RunTrace(command="run", exit_code=0)


def card(primary, passed=True, split="evolve"):
    return Scorecard(split=split, primary=primary, passed=passed)


def stats(files=1, added=2, removed=1):
    return PatchStats(files_touched=files, added_lines=added, removed_lines=removed)


def base_input(**kwargs):
    defaults = dict(
        changed_paths=["src/calc.py"],
        run_trace=ok_run(),
        evolve=card(1.0),
        baseline_evolve=card(0.5),
        patch_stats=stats(),
    )
    defaults.update(kwargs)
    return GateInput(**defaults)


def test_all_conditions_pass(fixture_repo):
    verdict = build(fixture_repo).decide(base_input())
    assert verdict.accepted, verdict.reasons
    names = [c.name for c in verdict.checks]
    assert "run" in names and "improvement" in names and "path_guard" in names


def test_score_up_but_tests_changed_rejected(fixture_repo):
    verdict = build(fixture_repo).decide(base_input(changed_paths=["tests/test_calc.py"]))
    assert not verdict.accepted
    assert any("path_guard" == c.name and not c.ok for c in verdict.checks)


def test_score_up_but_evaluator_changed_rejected(fixture_repo):
    verdict = build(fixture_repo).decide(base_input(changed_paths=["evaluate.py"]))
    assert not verdict.accepted


def test_holdout_regression_rejected(fixture_repo):
    verdict = build(fixture_repo).decide(
        base_input(
            holdout_required=True,
            holdout=card(0.6, passed=True, split="holdout"),
            baseline_holdout=card(1.0, passed=True, split="holdout"),
        )
    )
    assert not verdict.accepted
    assert any(c.name == "holdout" and not c.ok for c in verdict.checks)


def test_holdout_improvement_accepted(fixture_repo):
    verdict = build(fixture_repo).decide(
        base_input(
            holdout_required=True,
            holdout=card(1.0, split="holdout"),
            baseline_holdout=card(0.8, split="holdout"),
        )
    )
    assert verdict.accepted, verdict.reasons


def test_no_improvement_rejected(fixture_repo):
    verdict = build(fixture_repo).decide(
        base_input(evolve=card(0.5), baseline_evolve=card(0.5))
    )
    assert not verdict.accepted
    assert any(c.name == "improvement" for c in verdict.checks if not c.ok)


def test_run_failure_is_non_compensating(fixture_repo):
    """主指标很高也不能抵消 run 失败。"""
    bad = RunTrace(command="run", exit_code=1)
    verdict = build(fixture_repo).decide(base_input(run_trace=bad, evolve=card(9.9)))
    assert not verdict.accepted


def test_budget_exceeded_rejected(fixture_repo):
    verdict = build(fixture_repo).decide(base_input(patch_stats=stats(files=99, added=999)))
    assert not verdict.accepted
    assert any(c.name == "edit_budget" and not c.ok for c in verdict.checks)


def test_apply_error_short_circuits(fixture_repo):
    verdict = build(fixture_repo).decide(base_input(apply_error="禁止路径"))
    assert not verdict.accepted
    assert verdict.checks[0].name == "apply"


def test_missing_scorecard_rejected(fixture_repo):
    verdict = build(fixture_repo).decide(base_input(evolve=None))
    assert not verdict.accepted


def test_model_self_claim_ignored(fixture_repo):
    """Spec: 模型自评通过但脚本失败 → 仍拒绝。"""
    failing = card(0.0, passed=False)
    verdict = build(fixture_repo).decide(
        base_input(evolve=failing, baseline_evolve=card(0.0))
    )
    assert not verdict.accepted
