"""核心数据结构：Patch / Trace / Scorecard / Verdict / Proposal。

这些类型是核心循环与各端口之间的契约，本身不依赖 git、子进程或任何 LLM SDK。
"""

from __future__ import annotations

import dataclasses
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal

Split = Literal["evolve", "anchor", "holdout", "baseline"]


def new_id(prefix: str) -> str:
    """生成带前缀的短 ID（Trace ID / 候选 ID）。"""
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


# ---------------------------------------------------------------------------
# 补丁
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PatchStats:
    """补丁规模统计，用于编辑预算与归因。"""

    files_touched: int
    added_lines: int
    removed_lines: int
    paths: tuple[str, ...] = ()
    bytes_changed: int = 0

    @property
    def diff_lines(self) -> int:
        return self.added_lines + self.removed_lines

    def exceeds(
        self,
        max_files: int | None,
        max_diff_lines: int | None,
        max_bytes: int | None = None,
    ) -> list[str]:
        """返回被突破的预算条目说明；空列表表示未超预算。"""
        problems: list[str] = []
        if max_files is not None and self.files_touched > max_files:
            problems.append(f"文件数 {self.files_touched} > 上限 {max_files}")
        if max_diff_lines is not None and self.diff_lines > max_diff_lines:
            problems.append(f"改动行数 {self.diff_lines} > 上限 {max_diff_lines}")
        if max_bytes is not None and self.bytes_changed > max_bytes:
            problems.append(f"改动字节 {self.bytes_changed} > 上限 {max_bytes}")
        return problems

    def as_dict(self) -> dict[str, Any]:
        return {
            "files_touched": self.files_touched,
            "added_lines": self.added_lines,
            "removed_lines": self.removed_lines,
            "diff_lines": self.diff_lines,
            "bytes_changed": self.bytes_changed,
            "paths": list(self.paths),
        }


@dataclass
class Patch:
    """候选变更。

    两种承载方式：
    - ``files``：整文件替换（值为 ``None`` 表示删除）；
    - ``diff_text``：unified diff 文本，由 ``patch.parse_unified_diff`` 解析。

    两者可同时存在，应用时先落 ``diff_text``、再落 ``files``。
    """

    files: dict[str, str | None] = field(default_factory=dict)
    diff_text: str | None = None
    stats: PatchStats | None = None

    def is_empty(self) -> bool:
        return not self.files and not (self.diff_text or "").strip()

    def touched_paths(self) -> list[str]:
        paths = list(self.files)
        if self.diff_text:
            from .patch import diff_paths

            for path in diff_paths(self.diff_text):
                if path not in paths:
                    paths.append(path)
        return paths


# ---------------------------------------------------------------------------
# 归因
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EditBudget:
    """本轮编辑预算。``None`` 表示该项不设上限。"""

    max_files: int | None = None
    max_diff_lines: int | None = None
    max_bytes: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


@dataclass(frozen=True)
class Trace:
    """一次提案的归因记录：Trace ID、假设、编辑预算、来源。"""

    trace_id: str
    hypothesis: str
    budget: EditBudget
    mutator: str
    created_at: float = field(default_factory=time.time)
    iteration: int = 0
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.trace_id:
            raise ValueError("Trace 必须带 trace_id")
        if not self.hypothesis.strip():
            raise ValueError("提案必须提供非空假设（hypothesis）")

    def as_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "hypothesis": self.hypothesis,
            "budget": self.budget.as_dict(),
            "mutator": self.mutator,
            "created_at": self.created_at,
            "iteration": self.iteration,
            "notes": self.notes,
        }


@dataclass
class Proposal:
    """Mutator 输出：补丁 + 归因。缺少 Trace / 假设 / 预算的提案核心循环直接拒绝。"""

    patch: Patch
    trace: Trace
    expected_delta: str = ""
    notes: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "trace": self.trace.as_dict(),
            "expected_delta": self.expected_delta,
            "notes": self.notes,
            "stats": (self.patch.stats.as_dict() if self.patch.stats else None),
            "paths": self.patch.touched_paths(),
        }


# ---------------------------------------------------------------------------
# 执行与打分
# ---------------------------------------------------------------------------


@dataclass
class RunTrace:
    """Runner 的执行轨迹（不打分）。"""

    command: str
    exit_code: int | None
    stdout: str = ""
    stderr: str = ""
    duration_s: float = 0.0
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    def as_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "duration_s": round(self.duration_s, 3),
            "timed_out": self.timed_out,
        }


@dataclass
class Scorecard:
    """Evaluator 产出。``primary`` 方向由配置的 ``higher_is_better`` 决定。"""

    split: Split
    primary: float
    passed: bool
    metrics: dict[str, float] = field(default_factory=dict)
    command: str = ""
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "split": self.split,
            "primary": self.primary,
            "passed": self.passed,
            "metrics": self.metrics,
            "command": self.command,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }


@dataclass
class GateCheck:
    """Gate 单条判据的结果。非补偿：任一 ``ok=False`` 即整体拒绝。"""

    name: str
    ok: bool
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass
class Verdict:
    accepted: bool
    checks: list[GateCheck] = field(default_factory=list)

    @property
    def reasons(self) -> list[str]:
        return [f"{c.name}: {c.detail}" for c in self.checks if not c.ok]

    def as_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "checks": [c.as_dict() for c in self.checks],
            "reasons": self.reasons,
        }


@dataclass
class Candidate:
    """一次迭代的候选快照。"""

    candidate_id: str
    patch: Patch
    trace: Trace
    evolve: list[Scorecard] = field(default_factory=list)
    anchor: list[Scorecard] = field(default_factory=list)
    holdout: list[Scorecard] = field(default_factory=list)
    verdict: Verdict | None = None
    apply_error: str | None = None

    def all_scorecards(self) -> Iterable[tuple[str, Scorecard]]:
        for card in self.evolve:
            yield "evolve", card
        for card in self.anchor:
            yield "anchor", card
        for card in self.holdout:
            yield "holdout", card
