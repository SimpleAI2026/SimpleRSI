"""受保护路径的完整性指纹。

路径守卫只能拦「补丁里改了测试」。候选代码在 Runner/Evaluator 运行期间仍可能
改写评价脚本或 hold-out 数据（例如实现文件被 import 后写到 ``evals/``），
因此核心在开跑前取一次指纹，评价后再取一次；不一致即视为泄漏并被 Gate 拒绝。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from . import pathmatch


@dataclass(frozen=True)
class Fingerprint:
    """受保护文件的 (相对路径 → sha256) 摘要。"""

    entries: dict[str, str]

    @property
    def digest(self) -> str:
        joined = "\n".join(f"{path}:{digest}" for path, digest in sorted(self.entries.items()))
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()

    def diff(self, other: "Fingerprint") -> list[str]:
        """返回发生变化的路径（新增、删除或内容变化）。"""
        changed = set(self.entries) ^ set(other.entries)
        for path in set(self.entries) & set(other.entries):
            if self.entries[path] != other.entries[path]:
                changed.add(path)
        return sorted(changed)


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


# 运行命令时产生的缓存与临时产物不算“改写受保护文件”，否则每次 run 都会误报。
TRANSIENT_DIRS = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git"})
TRANSIENT_SUFFIXES = (".pyc", ".pyo", ".log", ".coverage")


def _is_transient(rel: str) -> bool:
    parts = rel.split("/")
    if any(part in TRANSIENT_DIRS for part in parts[:-1]):
        return True
    return rel.endswith(TRANSIENT_SUFFIXES)


def fingerprint(root: Path, patterns: list[str] | tuple[str, ...]) -> Fingerprint:
    """按路径模式收集受保护文件的指纹。

    ``patterns`` 里的条目可以是通配模式（``tests/**``）或具体文件（``evaluate.py``）。
    缓存与临时产物被排除，避免把正常的 ``__pycache__`` 当成篡改。
    """
    entries: dict[str, str] = {}
    root = Path(root)
    for pattern in patterns:
        candidates = [root / pattern] if not _has_wildcard(pattern) else _expand(root, pattern)
        for path in candidates:
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if _is_transient(rel):
                continue
            entries[rel] = _hash_file(path)
    return Fingerprint(entries)


def _has_wildcard(pattern: str) -> bool:
    return any(ch in pattern for ch in "*?[")


def _expand(root: Path, pattern: str) -> list[Path]:
    globs = [pattern]
    if pattern.endswith("/**"):
        globs.append(pattern + "/*")
    found: dict[Path, None] = {}
    for glob in globs:
        for path in root.glob(glob):
            if path.is_file():
                found[path] = None
    return sorted(found)


def protected_patterns(config) -> list[str]:
    """评价器与 hold-out 的受保护路径（显式声明优先，否则回落到命令扫描）。"""
    from .config import scan_command_paths

    patterns: list[str] = list(config.evaluate.protected_paths)
    if config.holdout:
        patterns.extend(config.holdout.protected_paths)
    if not patterns:
        patterns.extend(scan_command_paths(config.evaluate.command, config.root))
        if config.holdout:
            patterns.extend(scan_command_paths(config.holdout.command, config.root))
    return [p for p in dict.fromkeys(patterns) if p]


def is_protected(path: str, patterns: list[str] | tuple[str, ...]) -> bool:
    ok, _ = pathmatch.covered(path, patterns)
    return ok
