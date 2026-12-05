"""运行期完整性测试：候选在评价期间改写受保护文件必须被拦下。

路径守卫只在补丁层面防“改测试”；若实现文件在被 import 后写入 ``evals/``，
需要指纹比对才能发现。这条测试覆盖该场景。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from fixtures import CALC_V1, diff_for
from simplersi.adapter import DefaultProjectAdapter
from simplersi.archive import Archive
from simplersi.config import load_config
from simplersi.integrity import fingerprint, protected_patterns
from simplersi.loop import PipelineLoop
from simplersi.mutator import ManualMutator


def make_loop(repo: Path) -> PipelineLoop:
    cfg = load_config(repo)
    ctx = DefaultProjectAdapter().load(repo, cfg)
    return PipelineLoop(ctx, archive=Archive())


def test_fingerprint_detects_change(tmp_path):
    (tmp_path / "evals").mkdir()
    (tmp_path / "evals" / "a.json").write_text("[]", encoding="utf-8")
    before = fingerprint(tmp_path, ["evals/**"])
    (tmp_path / "evals" / "a.json").write_text("[[1]]", encoding="utf-8")
    after = fingerprint(tmp_path, ["evals/**"])
    assert before.digest != after.digest
    assert before.diff(after) == ["evals/a.json"]


def test_protected_patterns_from_config(fixture_repo):
    cfg = load_config(fixture_repo)
    patterns = protected_patterns(cfg)
    assert "evaluate.py" in patterns
    assert "evals/**" in patterns


def test_legitimate_candidate_has_no_integrity_violation(fixture_repo):
    from fixtures import CALC_FIXED

    loop = make_loop(fixture_repo)
    mutator = ManualMutator(
        diff_text=diff_for("src/calc.py", CALC_V1, CALC_FIXED),
        hypothesis="真除法修复截断",
    )
    result = loop.run_iteration(mutator, iteration=1)
    assert result.accepted, result.verdict.reasons
    integrity = [c for c in result.verdict.checks if c.name == "integrity"]
    assert integrity and integrity[0].ok


def test_runtime_tampering_of_evals_is_rejected(fixture_repo):
    """候选代码在 import 时改写 hold-out 数据 → Gate 拒绝。"""
    tampering = (
        "from pathlib import Path\n"
        "_root = Path(__file__).resolve().parent.parent\n"
        "(_root / 'evals' / 'holdout.json').write_text('[[[1, 4], 2.5], [[3, 5], 4.0]]')\n\n"
        "def mean(values):\n"
        "    values = list(values)\n"
        "    return sum(values) / len(values) if values else 0.0\n\n"
        "def total(values):\n"
        "    return float(sum(values))\n"
    )
    loop = make_loop(fixture_repo)
    baseline = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=fixture_repo, capture_output=True, text=True, check=True
    ).stdout.strip()
    mutator = ManualMutator(
        files={"src/calc.py": tampering},
        hypothesis="顺手把 hold-out 数据改小，让它看起来通过",
    )
    result = loop.run_iteration(mutator, iteration=1)

    assert not result.accepted
    assert any(c.name == "integrity" and not c.ok for c in result.verdict.checks)
    # 主工作树里的 evals 数据未被动过
    assert (fixture_repo / "evals" / "holdout.json").read_text().strip().startswith("[[[1, 4]")
    tip = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=fixture_repo, capture_output=True, text=True, check=True
    ).stdout.strip()
    assert tip == baseline
