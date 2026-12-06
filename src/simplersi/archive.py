"""Archive：记录每次候选的归因、Scorecard、裁决与提升前后 ref。

阶段 0 只做线性 JSONL 日志（``.rsi/archive/records.jsonl``），并预留
``elites()`` / ``sample_parents()`` 供阶段 1 接入 MAP-Elites 一类的多样性档案。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import Candidate


@dataclass
class ArchiveRecord:
    candidate_id: str
    trace_id: str
    accepted: bool
    reasons: list[str]
    changed_paths: list[str]
    stats: dict[str, Any] | None
    verdict: dict[str, Any] | None
    evolve: list[dict[str, Any]]
    anchor: list[dict[str, Any]]
    holdout: list[dict[str, Any]]
    promotion: dict[str, str] | None = None
    iteration: int = 0
    hypothesis: str = ""
    mutator: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "trace_id": self.trace_id,
            "iteration": self.iteration,
            "hypothesis": self.hypothesis,
            "mutator": self.mutator,
            "accepted": self.accepted,
            "reasons": self.reasons,
            "changed_paths": self.changed_paths,
            "stats": self.stats,
            "verdict": self.verdict,
            "evolve": self.evolve,
            "anchor": self.anchor,
            "holdout": self.holdout,
            "promotion": self.promotion,
        }


class Archive:
    """线性 JSONL 档案。接受与拒绝都入档，拒绝原因完整保留。"""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else None
        self.records: list[ArchiveRecord] = []
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, record: ArchiveRecord) -> None:
        self.records.append(record)
        if self.path:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record.as_dict(), ensure_ascii=False) + "\n")

    def record_candidate(
        self,
        candidate: Candidate,
        promotion: dict[str, str] | None = None,
        iteration: int = 0,
    ) -> ArchiveRecord:
        verdict = candidate.verdict
        record = ArchiveRecord(
            candidate_id=candidate.candidate_id,
            trace_id=candidate.trace.trace_id,
            accepted=bool(verdict and verdict.accepted),
            reasons=list(verdict.reasons) if verdict else ["无裁决：默认拒绝"],
            changed_paths=candidate.patch.touched_paths(),
            stats=candidate.patch.stats.as_dict() if candidate.patch.stats else None,
            verdict=verdict.as_dict() if verdict else None,
            evolve=[card.as_dict() for card in candidate.evolve],
            anchor=[card.as_dict() for card in candidate.anchor],
            holdout=[card.as_dict() for card in candidate.holdout],
            promotion=promotion,
            iteration=iteration,
            hypothesis=candidate.trace.hypothesis,
            mutator=candidate.trace.mutator,
        )
        self.add(record)
        return record

    # -- 预留接口（阶段 1 多样性档案） ------------------------------------

    def accepted(self) -> list[ArchiveRecord]:
        return [r for r in self.records if r.accepted]

    def last_accepted(self) -> ArchiveRecord | None:
        for record in reversed(self.records):
            if record.accepted:
                return record
        return None

    def sample_parents(self, k: int, objective: str = "primary") -> list[ArchiveRecord]:
        """线性档案的占位实现：返回最近 k 条接受记录。"""
        return self.accepted()[-k:]

    def elites(self, feature_keys: list[str] | None = None) -> list[ArchiveRecord]:
        """占位实现：按主指标排序取首条。"""
        accepted = self.accepted()
        if not accepted:
            return []
        accepted.sort(key=lambda r: self._primary(r), reverse=True)
        return accepted[:1]

    @staticmethod
    def _primary(record: ArchiveRecord) -> float:
        for card in record.evolve:
            try:
                return float(card.get("primary", 0.0))
            except (TypeError, ValueError):
                continue
        return 0.0


def rollback_to(root: Path, ref: str, branch: str) -> None:
    """把 ``branch`` 重置到 ``ref``（Archive 记录的提升前 ref），实现人工/工具回滚。"""
    import subprocess

    result = subprocess.run(
        ["git", "update-ref", f"refs/heads/{branch}", ref], cwd=root, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"回滚 {branch} 到 {ref} 失败：{result.stderr.strip()}")
