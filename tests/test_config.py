"""``rsi.yaml`` 加载与硬约束校验测试（对应 spec ``rsi-config-adapter``）。"""

from __future__ import annotations

import pytest
import yaml

from simplersi.adapter import DefaultProjectAdapter
from simplersi.config import ConfigError, load_config, parse_config

BASE = {
    "schema": "simplersi/v0",
    "project": {"name": "x", "adapter": "default", "evolve_branch": "evolve/main"},
    "editable": ["src/**"],
    "forbidden": ["tests/**", "evals/**", "evaluate.py", "rsi.yaml"],
    "baseline": "HEAD",
    "run": {"command": "python3 -m unittest discover -s tests -q", "timeout": 30},
    "evaluate": {
        "command": "python3 evaluate.py",
        "timeout": 30,
        "protected_paths": ["evaluate.py", "tests/**", "evals/**"],
        "primary_metric": "pass_rate",
        "metric_regex": "pass_rate=(?P<value>[0-9.]+)",
    },
    "gate": {"noise_delta": 0.0},
    "edit_budget": {"max_files": 2, "max_diff_lines": 20},
    "mutator": {"kind": "manual"},
}


def make(**overrides):
    data = yaml.safe_load(yaml.safe_dump(BASE))
    data.update(overrides)
    return data


def test_load_valid_config(fixture_repo):
    cfg = load_config(fixture_repo)
    assert cfg.project_name == "fixture"
    assert cfg.editable == ("src/**",)
    assert cfg.evaluate.primary_metric == "pass_rate"
    assert cfg.edit_budget.max_files == 3
    assert cfg.mutator.kind == "manual"
    assert cfg.has_holdout


def test_missing_evaluate_rejected(tmp_path):
    data = make()
    del data["evaluate"]
    with pytest.raises(ConfigError, match="evaluate"):
        parse_config(data, tmp_path)


def test_empty_editable_rejected(tmp_path):
    with pytest.raises(ConfigError, match="editable"):
        parse_config(make(editable=[]), tmp_path)


def test_forbidden_must_cover_evaluator(tmp_path):
    data = make(forbidden=["tests/**", "rsi.yaml"])
    with pytest.raises(ConfigError, match="forbidden"):
        parse_config(data, tmp_path)


def test_forbidden_must_cover_holdout(tmp_path):
    data = make()
    data["forbidden"] = ["tests/**", "evaluate.py", "rsi.yaml"]
    with pytest.raises(ConfigError, match="hold-out"):
        parse_config(data, tmp_path)


def test_editable_forbidden_conflict(tmp_path):
    data = make(editable=["src/**", "tests/**"])
    with pytest.raises(ConfigError, match="editable 与 forbidden"):
        parse_config(data, tmp_path)


def test_thirdparty_editable_rejected(tmp_path):
    data = make(editable=["src/**", "thirdparty/**"])
    with pytest.raises(ConfigError, match="thirdparty"):
        parse_config(data, tmp_path)


@pytest.mark.parametrize("kind", ["rl", "ppo", "grpo", "weight"])
def test_weight_update_mutator_rejected(tmp_path, kind):
    with pytest.raises(ConfigError, match="冻结权重"):
        parse_config(make(mutator={"kind": kind}), tmp_path)


def test_unknown_mutator_kind_rejected(tmp_path):
    with pytest.raises(ConfigError, match="mutator.kind"):
        parse_config(make(mutator={"kind": "magic"}), tmp_path)


def test_budget_required(tmp_path):
    with pytest.raises(ConfigError, match="edit_budget"):
        parse_config(make(edit_budget={}), tmp_path)


def test_default_config_has_no_rl_recipe(tmp_path):
    cfg = parse_config(BASE, tmp_path)
    assert cfg.mutator.kind == "manual"
    assert "rl" not in cfg.mutator.as_dict()


def test_rollback_requires_holdout(tmp_path):
    data = make()
    data["gate"] = {"on_holdout_regression": "rollback"}
    with pytest.raises(ConfigError, match="holdout"):
        parse_config(data, tmp_path)


def test_protected_paths_inferred_from_command(tmp_path):
    evaluate = {
        "command": "python3 evals/run_me.py",
        "timeout": 30,
        "primary_metric": "score",
    }
    (tmp_path / "evals").mkdir()
    (tmp_path / "evals" / "run_me.py").write_text("print('score=1')\n", encoding="utf-8")
    data = make(evaluate=evaluate)
    data["forbidden"] = ["evals/**", "tests/**", "rsi.yaml"]
    cfg = parse_config(data, tmp_path)
    assert "evals/run_me.py" in cfg.evaluate.command


def test_adapter_requires_git(tmp_path):
    data = make()
    cfg = parse_config(data, tmp_path)
    with pytest.raises(Exception):
        DefaultProjectAdapter().load(tmp_path, cfg)


def test_adapter_loads_plain_git_repo(fixture_repo):
    cfg = load_config(fixture_repo)
    ctx = DefaultProjectAdapter().load(fixture_repo, cfg)
    assert ctx.stack == "python"
    assert len(ctx.baseline_ref) == 40
    assert ctx.classify("src/calc.py") == "editable"
    assert ctx.classify("tests/test_calc.py") == "forbidden"
    assert ctx.classify("docs/readme.md") == "outside"
