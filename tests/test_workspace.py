"""Workspace 隔离测试（对应 spec ``workspace-isolation``）。"""

from __future__ import annotations

import subprocess

import pytest

from fixtures import CALC_FIXED, CALC_V1, diff_for
from simplersi.adapter import DefaultProjectAdapter
from simplersi.config import load_config
from simplersi.models import Patch
from simplersi.workspace import (
    ForbiddenPathError,
    GitWorktreeWorkspace,
    WorkspaceError,
)


def make_workspace(repo):
    cfg = load_config(repo)
    ctx = DefaultProjectAdapter().load(repo, cfg)
    return GitWorktreeWorkspace(ctx), ctx


def head(repo):
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_spawn_creates_isolated_worktree(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-1")
    try:
        assert wt.path.is_dir()
        assert (wt.path / "src" / "calc.py").is_file()
        assert wt.head == head(fixture_repo)
    finally:
        ws.discard(wt)


def test_apply_patch_in_editable_path(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-2")
    main_copy = (fixture_repo / "src" / "calc.py").read_text()
    try:
        patch = Patch(diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED))
        applied = ws.apply_patch(wt, patch)
        assert applied.stats is not None
        assert "sum(values) / len(values)" in (wt.path / "src" / "calc.py").read_text()
        # 主工作树未被污染
        assert (fixture_repo / "src" / "calc.py").read_text() == main_copy
    finally:
        ws.discard(wt)


def test_forbidden_path_write_rejected(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-3")
    original = (fixture_repo / "tests" / "test_calc.py").read_text()
    try:
        patch = Patch(files={"tests/test_calc.py": original.replace("1.5", "2.0")})
        with pytest.raises(ForbiddenPathError, match="禁止路径"):
            ws.apply_patch(wt, patch)
        # 基线工作树与 worktree 都未被改写
        assert (fixture_repo / "tests" / "test_calc.py").read_text() == original
        assert (wt.path / "tests" / "test_calc.py").read_text() == original
    finally:
        ws.discard(wt)


def test_evaluate_script_write_rejected(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-4")
    try:
        with pytest.raises(ForbiddenPathError):
            ws.apply_patch(wt, Patch(files={"evaluate.py": "print('SCORE evolve pass_rate=1.0')\n"}))
    finally:
        ws.discard(wt)


def test_undeclared_path_rejected(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-5")
    try:
        with pytest.raises(ForbiddenPathError, match="未声明"):
            ws.apply_patch(wt, Patch(files={"docs/readme.md": "hi\n"}))
    finally:
        ws.discard(wt)


def test_discard_keeps_baseline_tip(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    before = head(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-6")
    ws.apply_patch(wt, Patch(diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED)))
    ws.discard(wt)
    assert head(fixture_repo) == before
    assert not wt.path.exists()
    # 候选分支也被清理
    branches = subprocess.run(
        ["git", "branch", "--list", "rsi/cand/*"], cwd=fixture_repo, capture_output=True, text=True
    ).stdout
    assert "cand-6" not in branches


def test_promote_fast_forwards_evolve_branch(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    before = head(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-7")
    ws.apply_patch(wt, Patch(diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED)))
    promotion = ws.promote(wt)
    ws.discard(wt)
    assert promotion["before"] == before
    assert promotion["after"] != before
    evolve_tip = subprocess.run(
        ["git", "rev-parse", "evolve/main"], cwd=fixture_repo, capture_output=True, text=True
    ).stdout.strip()
    assert evolve_tip == promotion["after"]
    # 可通过记录的 before 回滚
    subprocess.run(["git", "update-ref", "refs/heads/evolve/main", promotion["before"]], cwd=fixture_repo, check=True)
    rolled = subprocess.run(
        ["git", "rev-parse", "evolve/main"], cwd=fixture_repo, capture_output=True, text=True
    ).stdout.strip()
    assert rolled == before


def test_empty_patch_rejected(fixture_repo):
    ws, ctx = make_workspace(fixture_repo)
    wt = ws.spawn(ctx.baseline_ref, "cand-8")
    try:
        with pytest.raises(WorkspaceError, match="补丁为空"):
            ws.apply_patch(wt, Patch())
    finally:
        ws.discard(wt)
