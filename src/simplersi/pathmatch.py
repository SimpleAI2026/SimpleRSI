"""仓库相对路径模式匹配（``**`` 跨目录，``*`` 不跨目录）。

配置里的 ``editable`` / ``forbidden`` 都用这套语义，避免 ``fnmatch`` 把 ``*``
当成可跨目录、从而把 ``evals/**`` 误判为覆盖不到深层文件。
"""

from __future__ import annotations

import re
from functools import lru_cache

_SPECIAL = set("*.?[]")


@lru_cache(maxsize=256)
def _compile(pattern: str) -> re.Pattern[str]:
    pattern = pattern.strip().lstrip("./")
    if not pattern:
        return re.compile(r"^(?!)$")
    out: list[str] = ["^"]
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if char == "*":
            if pattern[i : i + 2] == "**":
                i += 2
                if i < len(pattern) and pattern[i] == "/":
                    i += 1
                    out.append("(?:.*/)?")
                else:
                    out.append(".*")
                continue
            out.append("[^/]*")
        elif char == "?":
            out.append("[^/]")
        elif char == "[":
            end = pattern.find("]", i + 1)
            if end == -1:
                out.append(re.escape(char))
            else:
                out.append(pattern[i : end + 1])
                i = end
        else:
            out.append(re.escape(char))
        i += 1
    out.append("$")
    return re.compile("".join(out))


def matches(pattern: str, path: str) -> bool:
    """``path`` 是否匹配 ``pattern``。"""
    normalized = path.strip().lstrip("./").replace("\\", "/")
    if normalized.endswith("/"):
        normalized = normalized.rstrip("/")
    return bool(_compile(pattern).match(normalized))


def covered(path: str, patterns: list[str] | tuple[str, ...]) -> tuple[bool, str | None]:
    """``path`` 是否被 ``patterns`` 中某一条覆盖；返回命中的模式。"""
    for pattern in patterns:
        if matches(pattern, path):
            return True, pattern
    return False, None


def find_conflicts(
    editable: list[str] | tuple[str, ...],
    forbidden: list[str] | tuple[str, ...],
) -> list[tuple[str, str]]:
    """找出可编辑与禁止集合的显式冲突（同一模式）。"""
    forbidden_set = {p.strip() for p in forbidden}
    return [(p, p) for p in editable if p.strip() in forbidden_set]
