"""核心循环：一次迭代的编排。

固定顺序（见 spec ``core-pipeline-loop``）：加载配置与适配器 → 创建隔离 Workspace →
应用提案 → Runner 执行 → Evaluator 打分 → Gate 裁决 → 提升或丢弃 → 写 Archive。
不存在跳过 Evaluator / Gate 的“直通合并”路径。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .adapter import ProjectContext, get_adapter
from .archive import Archive, ArchiveRecord, rollback_to
from .config import RsiConfig, load_config
from .evaluator import CommandEvaluator, HoldoutEvaluator
from .gate import Gate, GateInput
from .integrity import fingerprint, protected_patterns
from .memory import EditRecord, InMemoryMemory
from .models import Candidate, GateCheck, Patch, Scorecard, Trace, Verdict, new_id
from .mutator import MutationRequest, Mutator
from .runner import CommandRunner, HardSuiteRunner
from .workspace import ForbiddenPathError, GitWorktreeWorkspace, Worktree, WorkspaceError


class LoopError(RuntimeError):
    """核心循环的前置条件或状态异常。"""


@dataclass
class IterationResult:
    """一次迭代的完整结果。"""

    candidate: Candidate
    verdict: Verdict
    promotion: dict[str, str] | None = None
    archive_record: ArchiveRecord | None = None
    rolled_back: bool = False
    started_at: float = field(default_factory=time.time)

    @property
    def accepted(self) -> bool:
        return self.verdict.accepted

    def as_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "candidate": self.candidate.patch.stats.as_dict() if self.candidate.patch.stats else None,
            "trace": self.candidate.trace.as_dict(),
            "verdict": self.verdict.as_dict(),
            "promotion": self.promotion,
            "rolled_back": self.rolled_back,
            "scorecards": {
                "evolve": [c.as_dict() for c in self.candidate.evolve],
                "anchor": [c.as_dict() for c in self.candidate.anchor],
                "holdout": [c.as_dict() for c in self.candidate.holdout],
            },
        }


class PipelineLoop:
    """薄核心。所有端口都可替换，便于测试与后续扩展。"""

    def __init__(
        self,
        ctx: ProjectContext,
        *,
        workspace: GitWorktreeWorkspace | None = None,
        archive: Archive | None = None,
        memory: InMemoryMemory | None = None,
        gate: Gate | None = None,
    ) -> None:
        self.ctx = ctx
        self.cfg: RsiConfig = ctx.config
        self.workspace = workspace or GitWorktreeWorkspace(ctx)
        self.runner = CommandRunner(self.cfg.run)
        self.hard_suites = HardSuiteRunner(self.cfg.gate.hard_suites)
        self.evaluator = CommandEvaluator(self.cfg.evaluate)
        self.holdout_evaluator = (
            HoldoutEvaluator(
                self.cfg.holdout,
                metric_regex=self.cfg.holdout.metric_regex or _split_agnostic(self.cfg.evaluate.metric_regex),
            )
            if self.cfg.holdout
            else None
        )
        self.gate = gate or Gate(ctx)
        self.archive = archive or Archive(self.cfg.root / ".rsi" / "archive" / "records.jsonl")
        self.memory = memory or InMemoryMemory(self.cfg.root / ".rsi" / "memory" / "records.jsonl")
        self._baseline_cache: dict[str, tuple[Scorecard, Scorecard | None]] = {}

    # -- 工程入口 ---------------------------------------------------------

    @classmethod
    def from_root(cls, root: str | Path, **kwargs: Any) -> "PipelineLoop":
        cfg = load_config(root)
        adapter = get_adapter(cfg.adapter)
        ctx = adapter.load(cfg.root, cfg)
        return cls(ctx, **kwargs)

    # -- 基线测量 ---------------------------------------------------------

    def _baseline_scores(self, ref: str) -> tuple[Scorecard, Scorecard | None]:
        """在独立 worktree 上测基线（开发集 + 可选 hold-out），按 ref 缓存。"""
        if ref in self._baseline_cache:
            return self._baseline_cache[ref]
        probe = self.workspace.spawn(ref, f"baseline-{ref[:8]}")
        try:
            evolve = self.evaluator.score(probe.path, split="baseline")
            holdout = (
                self.holdout_evaluator.score(probe.path)
                if self.holdout_evaluator is not None
                else None
            )
        finally:
            self.workspace.discard(probe)
        self._baseline_cache[ref] = (evolve, holdout)
        return evolve, holdout

    # -- 一次迭代 ---------------------------------------------------------

    def run_iteration(
        self,
        mutator: Mutator,
        *,
        iteration: int = 1,
        parent_ref: str | None = None,
        request_feedback: tuple[str, ...] = (),
    ) -> IterationResult:
        parent = parent_ref or self._current_parent()
        trace_id = new_id(f"trace{iteration}")
        budget = self.cfg.edit_budget
        feedback = tuple(request_feedback) + tuple(self.recall_lessons())
        request = MutationRequest(
            trace_id=trace_id,
            iteration=iteration,
            budget=budget,
            editable=tuple(self.ctx.editable),
            forbidden=tuple(self.ctx.forbidden),
            public_context={
                "project": self.cfg.project_name,
                "baseline_ref": parent,
                "iteration": iteration,
            },
            feedback=feedback,
        )

        proposals = mutator.propose(self.ctx, request)
        if not proposals:
            # 没有提案不是错误：记一条拒绝，保证 Archive 的完整性。
            candidate = Candidate(
                candidate_id=new_id("cand"),
                patch=Patch(),
                trace=Trace(
                    trace_id=trace_id,
                    hypothesis="（Mutator 未产出提案）",
                    budget=budget,
                    mutator=getattr(mutator, "name", "unknown"),
                    iteration=iteration,
                ),
            )
            verdict = Verdict(
                accepted=False,
                checks=[GateCheck("proposal", False, "Mutator 未产出任何可应用的提案")],
            )
            candidate.verdict = verdict
            record = self.archive.record_candidate(candidate, None, iteration)
            return IterationResult(
                candidate=candidate, verdict=verdict, archive_record=record
            )
        # 一次迭代只处理第一个提案；其余提案由调用方决定是否继续。
        proposal = proposals[0]

        candidate = Candidate(
            candidate_id=new_id("cand"), patch=proposal.patch, trace=proposal.trace
        )
        baseline_evolve, baseline_holdout = self._baseline_scores(parent)
        holdout_required = self.cfg.holdout_enabled_for(iteration)

        wt = self.workspace.spawn(parent, candidate.candidate_id)
        promotion: dict[str, str] | None = None
        rolled_back = False
        try:
            try:
                self.workspace.apply_patch(wt, candidate.patch)
            except (ForbiddenPathError, WorkspaceError) as exc:
                candidate.apply_error = str(exc)
                verdict = self.gate.decide(GateInput(apply_error=str(exc), patch_stats=candidate.patch.stats))
                candidate.verdict = verdict
            else:
                verdict = self._evaluate_and_gate(
                    wt, candidate, baseline_evolve, baseline_holdout, holdout_required
                )
                candidate.verdict = verdict
                if verdict.accepted:
                    promotion = self.workspace.promote(
                        wt,
                        message=(
                            f"rsi: 接受候选 {candidate.candidate_id}\n\n"
                            f"trace: {candidate.trace.trace_id}\n"
                            f"假设: {candidate.trace.hypothesis}"
                        ),
                    )
                elif self.gate.holdout_requires_rollback(verdict):
                    self._rollback(parent)
                    rolled_back = True
        finally:
            self.workspace.discard(wt)

        assert candidate.verdict is not None
        record = self.archive.record_candidate(candidate, promotion, iteration)
        self._remember(candidate, iteration)
        return IterationResult(
            candidate=candidate,
            verdict=candidate.verdict,
            promotion=promotion,
            archive_record=record,
            rolled_back=rolled_back,
        )

    def _evaluate_and_gate(
        self,
        wt: Worktree,
        candidate: Candidate,
        baseline_evolve: Scorecard,
        baseline_holdout: Scorecard | None,
        holdout_required: bool,
    ) -> Verdict:
        # 评价器 / hold-out 在运行期间的完整性：先取指纹，跑完再比对。
        protected = protected_patterns(self.cfg)
        before = fingerprint(wt.path, protected)

        run_trace = self.runner.run(wt.path)
        suites = [(spec.name, trace) for spec, trace in self.hard_suites.run_all(wt.path)]
        evolve = self.evaluator.score(wt.path, split="evolve")
        candidate.evolve.append(evolve)
        if self.cfg.anchors is not None:
            anchor_runner = CommandRunner(self.cfg.anchors)
            anchor_trace = anchor_runner.run(wt.path)
            candidate.anchor.append(
                Scorecard(
                    split="anchor",
                    primary=1.0 if anchor_trace.ok else 0.0,
                    passed=anchor_trace.ok,
                    command=self.cfg.anchors.command,
                    stdout=anchor_trace.stdout,
                    stderr=anchor_trace.stderr,
                    exit_code=anchor_trace.exit_code,
                )
            )
        holdout: Scorecard | None = None
        if holdout_required and self.holdout_evaluator is not None:
            holdout = self.holdout_evaluator.score(wt.path)
            candidate.holdout.append(holdout)

        extra_failures: list[GateCheck] = []
        after = fingerprint(wt.path, protected)
        tampered = before.diff(after)
        if tampered:
            extra_failures.append(
                GateCheck(
                    "integrity",
                    False,
                    "运行期间评价器/hold-out 被改写：" + ", ".join(tampered),
                )
            )
        else:
            extra_failures.append(
                GateCheck(
                    "integrity",
                    True,
                    f"{len(before.entries)} 个受保护文件在运行期间未变化",
                )
            )
        if self.cfg.anchors is not None and candidate.anchor and not candidate.anchor[-1].passed:
            extra_failures.append(GateCheck("anchor", False, "回归锚点失败"))

        return self.gate.decide(
            GateInput(
                changed_paths=candidate.patch.touched_paths(),
                run_trace=run_trace,
                hard_suite_results=suites,
                evolve=evolve,
                baseline_evolve=baseline_evolve,
                holdout=holdout,
                baseline_holdout=baseline_holdout,
                holdout_required=holdout_required,
                patch_stats=candidate.patch.stats,
                apply_error=candidate.apply_error,
                extra_failures=extra_failures,
            )
        )

    def _remember(self, candidate: Candidate, iteration: int) -> None:
        observed: dict[str, Any] = {}
        if candidate.evolve:
            observed["evolve_primary"] = candidate.evolve[-1].primary
        self.memory.remember(
            EditRecord(
                hypothesis=candidate.trace.hypothesis,
                changed_paths=tuple(candidate.patch.touched_paths()),
                accepted=bool(candidate.verdict and candidate.verdict.accepted),
                expected_delta="",
                observed=observed,
                reasons=tuple(candidate.verdict.reasons) if candidate.verdict else (),
            )
        )

    def _rollback(self, ref: str) -> None:
        """把 evolve 分支回退到 ``ref``；分支尚不存在时无需回滚。"""
        branch = self.cfg.evolve_branch
        if not self.workspace.branch_exists(branch):
            return
        rollback_to(self.ctx.root, ref, branch)

    def recall_lessons(self, query: str = "", k: int = 5) -> list[str]:
        """把记忆里的失败假设与成功假设整理成文本，供下一轮 Mutator 参考。"""
        records = self.memory.recall(query, k) if query else self.memory.records[-k:]
        return [
            ("[已接受] " if r.accepted else "[被拒绝] ") + r.hypothesis
            for r in records
            if r.hypothesis
        ]

    def _current_parent(self) -> str:
        """当前进化起点：evolve 分支存在则用它，否则用基线。"""
        branch = self.cfg.evolve_branch
        if self.workspace.branch_exists(branch):
            return self.workspace.git_root("rev-parse", f"refs/heads/{branch}").stdout.strip()
        return self.ctx.baseline_ref


def _split_agnostic(regex: str | None) -> str | None:
    """把 ``SCORE evolve pass_rate=...`` 这类带 split 名的正则放宽成任意 split。"""
    if not regex:
        return None
    return regex.replace("evolve", r"\w+")


def promote_checked(promotion: dict[str, str] | None, verdict: Verdict | None) -> dict[str, str]:
    """显式拒绝“跳过 Gate 直通合并”的调用方式。"""
    if verdict is None:
        raise LoopError("缺少 Gate 裁决：拒绝在无 Scorecard / 无 Verdict 的情况下提升候选")
    if not verdict.accepted:
        raise LoopError("Gate 未接受该候选：拒绝提升")
    if promotion is None:
        raise LoopError("缺少提升记录：拒绝返回未提升的候选")
    return promotion
