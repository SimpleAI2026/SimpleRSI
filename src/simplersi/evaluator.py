"""Evaluator：执行 ``rsi.yaml`` 声明的只读评价命令，产出 ``Scorecard``。

关键约束：

- 评价命令来自配置，不来自 Mutator；Mutator 的“自评”永远不是唯一依据。
- 命令在候选 Workspace 内执行，但评价脚本与 hold-out 数据属于受保护路径，
  候选不得修改（由 Workspace/Gate 双重把关）。
- 指标解析失败时退化为“退出码 0 记 1.0，否则 0.0”，保证确定性。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from .config import CommandSpec, EvaluateSpec, HoldoutSpec
from .models import Scorecard
from .runner import run_command

_NUMBER_RE = re.compile(r"(?P<value>-?\d+(?:\.\d+)?)")


def parse_primary(stdout: str, stderr: str, spec: EvaluateSpec) -> tuple[float, dict[str, float]]:
    """按 ``metric_regex`` 抓主指标；抓不到返回 ``None`` 由调用方退化。"""
    metrics: dict[str, float] = {}
    if not spec.metric_regex:
        return float("nan"), metrics
    combined = stdout + "\n" + stderr
    for match in re.finditer(spec.metric_regex, combined):
        group = match.groupdict()
        name = group.get("name") or spec.primary_metric or "primary"
        raw = group.get("value")
        if raw is None:
            continue
        try:
            metrics[name] = float(raw)
        except ValueError:
            continue
    if spec.primary_metric and spec.primary_metric in metrics:
        return metrics[spec.primary_metric], metrics
    if metrics:
        return next(iter(metrics.values())), metrics
    return float("nan"), metrics


class CommandEvaluator:
    """默认 Evaluator 实现。"""

    def __init__(self, spec: EvaluateSpec, extra_env: dict[str, str] | None = None) -> None:
        self.spec = spec
        self.extra_env = extra_env or {}

    def score(self, cwd: Path, split: Literal["evolve", "anchor", "holdout", "baseline"] = "evolve") -> Scorecard:
        cmd = CommandSpec(command=self.spec.command, timeout=self.spec.timeout, env=self.spec.env, name=split)
        trace = run_command(cwd, cmd, self.extra_env)
        primary, metrics = parse_primary(trace.stdout, trace.stderr, self.spec)
        if primary != primary:  # NaN
            primary = 1.0 if trace.ok else 0.0
        passed = trace.ok
        if passed and self.spec.threshold is not None:
            passed = compare(primary, self.spec.threshold, self.spec.higher_is_better) >= 0
        return Scorecard(
            split=split,
            primary=primary,
            passed=passed,
            metrics=metrics,
            command=self.spec.command,
            stdout=trace.stdout,
            stderr=trace.stderr,
            exit_code=trace.exit_code,
        )


class HoldoutEvaluator:
    """hold-out 评价：调用密封命令，产出 holdout 分。

    ``metric_regex`` 默认沿用 ``evaluate`` 的解析规则，这样 hold-out 退化可以按
    连续指标比较，而不是只看退出码。
    """

    def __init__(
        self,
        spec: HoldoutSpec,
        extra_env: dict[str, str] | None = None,
        metric_regex: str | None = None,
    ) -> None:
        self.spec = spec
        self.extra_env = extra_env or {}
        self.metric_regex = metric_regex

    def score(self, cwd: Path) -> Scorecard:
        cmd = CommandSpec(
            command=self.spec.command, timeout=self.spec.timeout, env=self.spec.env, name="holdout"
        )
        trace = run_command(cwd, cmd, self.extra_env)
        primary, metrics = 1.0 if trace.ok else 0.0, {}
        if self.metric_regex:
            spec = EvaluateSpec(command=self.spec.command, metric_regex=self.metric_regex)
            parsed, parsed_metrics = parse_primary(trace.stdout, trace.stderr, spec)
            if parsed == parsed:  # 非 NaN
                primary = parsed
                metrics = parsed_metrics
        metrics.setdefault("duration_s", trace.duration_s)
        return Scorecard(
            split="holdout",
            primary=primary,
            passed=trace.ok,
            metrics=metrics,
            command=self.spec.command,
            stdout=trace.stdout,
            stderr=trace.stderr,
            exit_code=trace.exit_code,
        )


def compare(left: float, right: float, higher_is_better: bool) -> float:
    """按方向返回差值的“越大越好”语义。"""
    return left - right if higher_is_better else right - left


def improvement(candidate: float, baseline: float, higher_is_better: bool) -> float:
    """候选相对基线的提升量（已按方向归一）。"""
    return compare(candidate, baseline, higher_is_better)
