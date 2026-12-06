"""可选外环：跨轮教训记忆。

只作为“给下一轮 Mutator 的提示”，**不能**替代 Gate。阶段 0 用内存实现，
接口保持可替换（阶段 1 可换 SQLite / 向量索引）。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class EditRecord:
    """一次编辑的教训：假设、变更路径、预期、实测、裁决。"""

    hypothesis: str
    changed_paths: tuple[str, ...]
    accepted: bool
    expected_delta: str = ""
    observed: dict[str, Any] = field(default_factory=dict)
    reasons: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "hypothesis": self.hypothesis,
            "changed_paths": list(self.changed_paths),
            "accepted": self.accepted,
            "expected_delta": self.expected_delta,
            "observed": self.observed,
            "reasons": list(self.reasons),
        }


class InMemoryMemory:
    """按问题簇（变更路径前缀）索引的简易记忆。"""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else None
        self.records: list[EditRecord] = []
        if self.path and self.path.is_file():
            self._load()

    def remember(self, record: EditRecord) -> None:
        self.records.append(record)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record.as_dict(), ensure_ascii=False) + "\n")

    def recall(self, query: str, k: int = 5) -> list[EditRecord]:
        tokens = {t for t in query.replace("/", " ").split() if t}

        def score(record: EditRecord) -> int:
            haystack = " ".join(record.changed_paths) + " " + record.hypothesis
            return sum(1 for token in tokens if token in haystack)

        ranked = sorted(self.records, key=score, reverse=True)
        return [r for r in ranked if score(r) > 0][:k] or self.records[-k:]

    def falsified_hypotheses(self, cluster: str, k: int = 8) -> list[str]:
        return [
            r.hypothesis
            for r in self.records
            if not r.accepted and any(cluster in path for path in r.changed_paths)
        ][-k:]

    def _load(self) -> None:
        assert self.path is not None
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            self.records.append(
                EditRecord(
                    hypothesis=data.get("hypothesis", ""),
                    changed_paths=tuple(data.get("changed_paths", ())),
                    accepted=bool(data.get("accepted")),
                    expected_delta=data.get("expected_delta", ""),
                    observed=data.get("observed", {}) or {},
                    reasons=tuple(data.get("reasons", ())),
                )
            )
