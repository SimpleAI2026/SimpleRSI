"""非补偿 Gate：所有必要条件同时满足才接受。

明确不做的事：任何“总分加权”都不得抵消硬性失败（测试红、改了评价器、
hold-out 崩坏、超编辑预算）。因此 ``decide`` 把每条判据写进 ``checks``，
只要有一条 ``ok=False`` 就整体拒绝，并保留每条明细供 Archive 与人工复核。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import pathmatch
from .adapter import ProjectContext
from .evaluator import improvement
from .models import GateCheck, RunTrace, Scorecard, Verdict


@dataclass
class GateInput:
    """一次裁决所需的全部证据。缺证据按失败处理，而不是按通过。"""

    changed_paths: list[str] = field(default_factory=list)
    run_trace: RunTrace | None = None
    hard_suite_results: list[tuple[str, RunTrace]] = field(default_factory=list)
    evolve: Scorecard | None = None
    baseline_evolve: Scorecard | None = None
    holdout: Scorecard | None = None
    baseline_holdout: Scorecard | None = None
    holdout_required: bool = False
    patch_stats: object | None = None  # models.PatchStats
    apply_error: str | None = None
    extra_failures: list[GateCheck] = field(default_factory=list)


class Gate:
    """按配置判据做非补偿裁决。"""

    def __init__(self, ctx: ProjectContext) -> None:
        self.ctx = ctx
        self.cfg = ctx.config
        self.gate_spec = ctx.config.gate

    # -- 判据 -------------------------------------------------------------

    def _check_apply(self, data: GateInput) -> GateCheck:
        if data.apply_error:
            return GateCheck("apply", False, data.apply_error)
        return GateCheck("apply", True, "补丁已应用到 Workspace")

    def _check_paths(self, data: GateInput) -> GateCheck:
        protected = self._protected_paths()
        for path in data.changed_paths:
            verdict = self.ctx.classify(path)
            if verdict == "forbidden":
                return GateCheck("path_guard", False, f"修改了禁止路径 {path}")
            if verdict == "outside":
                return GateCheck("path_guard", False, f"修改了未声明为 editable 的路径 {path}")
            is_protected, pattern = pathmatch.covered(path, protected)
            if is_protected:
                return GateCheck(
                    "path_guard", False, f"修改了评价器/hold-out 受保护路径 {path}（{pattern}）"
                )
        return GateCheck("path_guard", True, f"{len(data.changed_paths)} 个变更路径均在 editable 内")

    def _check_budget(self, data: GateInput) -> GateCheck:
        stats = data.patch_stats
        if stats is None:
            return GateCheck("edit_budget", False, "缺少补丁统计：无法核对编辑预算")
        budget = self.cfg.edit_budget
        problems = stats.exceeds(  # type: ignore[attr-defined]
            budget.max_files, budget.max_diff_lines, budget.max_bytes
        )
        if problems:
            return GateCheck("edit_budget", False, "；".join(problems))
        return GateCheck(
            "edit_budget",
            True,
            f"文件 {stats.files_touched}、改动行 {stats.diff_lines}",  # type: ignore[attr-defined]
        )

    def _check_run(self, data: GateInput) -> GateCheck:
        if not self.gate_spec.require_run_pass:
            return GateCheck("run", True, "配置未要求 run 通过")
        if data.run_trace is None:
            return GateCheck("run", False, "缺少 run 轨迹")
        if not data.run_trace.ok:
            return GateCheck(
                "run",
                False,
                f"run 失败（exit={data.run_trace.exit_code}, timeout={data.run_trace.timed_out}）",
            )
        return GateCheck("run", True, "run 通过")

    def _check_hard_suites(self, data: GateInput) -> GateCheck:
        if not self.gate_spec.hard_suites:
            return GateCheck("hard_suites", True, "未配置硬性套件")
        if len(data.hard_suite_results) != len(self.gate_spec.hard_suites):
            return GateCheck("hard_suites", False, "硬性套件未全部执行")
        failed = [name for name, trace in data.hard_suite_results if not trace.ok]
        if failed:
            return GateCheck("hard_suites", False, "硬性套件失败：" + ", ".join(failed))
        return GateCheck(
            "hard_suites", True, f"{len(data.hard_suite_results)} 个硬性套件全部通过"
        )

    def _check_evaluate(self, data: GateInput) -> GateCheck:
        if data.evolve is None:
            return GateCheck("evaluate", False, "缺少开发集 Scorecard")
        if self.gate_spec.require_evaluate_pass and not data.evolve.passed:
            return GateCheck(
                "evaluate",
                False,
                f"评价未通过（primary={data.evolve.primary}, exit={data.evolve.exit_code}）",
            )
        return GateCheck("evaluate", True, f"开发集 primary={data.evolve.primary}")

    def _check_noise(self, data: GateInput) -> GateCheck:
        if data.evolve is None or data.baseline_evolve is None:
            return GateCheck("improvement", False, "缺少候选或基线分数，无法比较提升")
        direction = self.cfg.evaluate.higher_is_better
        delta = improvement(data.evolve.primary, data.baseline_evolve.primary, direction)
        floor = max(self.gate_spec.noise_delta, self.cfg.evaluate.min_delta)
        if self.gate_spec.min_improvement is not None:
            floor = max(floor, self.gate_spec.min_improvement)
        if delta <= 0:
            return GateCheck(
                "improvement",
                False,
                f"没有提升（基线 {data.baseline_evolve.primary} → 候选 {data.evolve.primary}）",
            )
        if delta < floor:
            return GateCheck(
                "improvement",
                False,
                f"提升 {delta:.4f} 未超过噪声带/阈值 {floor:.4f}（基线 {data.baseline_evolve.primary} → "
                f"候选 {data.evolve.primary}）",
            )
        return GateCheck(
            "improvement", True, f"提升 {delta:.4f} ≥ 阈值 {floor:.4f}"
        )

    def _check_holdout(self, data: GateInput) -> GateCheck:
        if not data.holdout_required:
            return GateCheck("holdout", True, "本轮未触发 hold-out")
        if data.holdout is None:
            return GateCheck("holdout", False, "本轮要求 hold-out，但缺少结果")
        if data.baseline_holdout is None:
            # 无基线 hold-out：只要求本轮 hold-out 自身通过。
            if not data.holdout.passed:
                return GateCheck("holdout", False, "hold-out 未通过且无基线对照")
            return GateCheck("holdout", True, "hold-out 通过（无基线对照）")
        direction = self.cfg.evaluate.higher_is_better
        delta = improvement(data.holdout.primary, data.baseline_holdout.primary, direction)
        allowed = -abs(self.cfg.holdout.max_regression) if self.cfg.holdout else 0.0
        if delta < allowed or not data.holdout.passed:
            return GateCheck(
                "holdout",
                False,
                f"hold-out 退化 {delta:.4f} < 允许 {allowed:.4f}（基线 {data.baseline_holdout.primary} → "
                f"候选 {data.holdout.primary}）",
            )
        return GateCheck("holdout", True, f"hold-out 变化 {delta:.4f}")

    def _check_holdout_declared(self) -> GateCheck:
        if self.cfg.holdout is None:
            return GateCheck(
                "holdout_declared",
                True,
                "未配置密封 hold-out：候选可运行，但不得宣称泛化收益",
            )
        return GateCheck("holdout_declared", True, "已声明密封 hold-out")

    def _protected_paths(self) -> list[str]:
        paths: list[str] = list(self.cfg.evaluate.protected_paths)
        if self.cfg.holdout:
            paths.extend(self.cfg.holdout.protected_paths)
        return paths

    # -- 裁决 -------------------------------------------------------------

    def decide(self, data: GateInput) -> Verdict:
        checks = [
            self._check_apply(data),
        ]
        if not checks[0].ok:
            return Verdict(accepted=False, checks=checks + list(data.extra_failures))
        checks.extend(
            [
                self._check_paths(data),
                self._check_budget(data),
                self._check_run(data),
                self._check_hard_suites(data),
                self._check_evaluate(data),
                self._check_noise(data),
                self._check_holdout(data),
                self._check_holdout_declared(),
            ]
        )
        checks.extend(data.extra_failures)
        accepted = all(check.ok for check in checks)
        return Verdict(accepted=accepted, checks=checks)

    def holdout_requires_rollback(self, verdict: Verdict) -> bool:
        if self.gate_spec.on_holdout_regression != "rollback":
            return False
        return any(c.name == "holdout" and not c.ok for c in verdict.checks)
