"""补丁解析、统计与应用。

只处理文本文件；unified diff 采用纯 Python 应用（不依赖外部 ``patch``），
这样单元测试可以脱离 git 运行，worktree 后端只需在其中调用本模块。
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .models import Patch, PatchStats


class PatchError(RuntimeError):
    """补丁无法解析或无法在目标目录应用。"""


_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_FILE_HEADER_RE = re.compile(r"^(?:diff --git a/(\S+) b/(\S+)|--- (?:a/)?(\S+)|\+\+\+ (?:b/)?(\S+))")


@dataclass(frozen=True)
class Hunk:
    old_start: int
    old_len: int
    new_start: int
    new_len: int
    lines: tuple[tuple[str, str], ...]


def normalize_path(raw: str) -> str:
    """把 diff 头里的路径归一化为仓库相对 POSIX 路径。"""
    path = raw.strip()
    if path in ("/dev/null", "dev/null"):
        return ""
    if path.startswith(("a/", "b/")):
        path = path[2:]
    return str(PurePosixPath(path))


def parse_unified_diff(diff_text: str) -> dict[str, list[Hunk]]:
    """解析 unified diff，返回 ``{路径: [Hunk, ...]}``。"""
    if not diff_text.strip():
        return {}
    files: dict[str, list[Hunk]] = {}
    current_path: str | None = None
    current: list[Hunk] = []
    i = 0
    lines = diff_text.splitlines()
    pending_old_path = ""

    def flush() -> None:
        if current_path and current:
            files.setdefault(current_path, []).extend(current)

    while i < len(lines):
        line = lines[i]
        if line.startswith("diff --git "):
            flush()
            current, current_path = [], None
            parts = line.split()
            if len(parts) >= 4:
                pending_old_path = normalize_path(parts[2])
            i += 1
            continue
        if line.startswith("--- "):
            pending_old_path = normalize_path(line[4:])
            i += 1
            continue
        if line.startswith("+++ "):
            new_path = normalize_path(line[4:])
            next_path = new_path or pending_old_path
            if next_path != current_path:
                flush()
                current = []
            current_path = next_path
            if current_path is None:
                raise PatchError(f"无法从 diff 头推断路径：{line!r}")
            i += 1
            continue
        match = _HUNK_RE.match(line)
        if match:
            if current_path is None:
                raise PatchError("hunk 出现在文件头之前")
            old_start = int(match.group(1))
            old_len = int(match.group(2) or "1")
            new_start = int(match.group(3))
            new_len = int(match.group(4) or "1")
            i += 1
            body: list[tuple[str, str]] = []
            while i < len(lines):
                nxt = lines[i]
                if nxt.startswith("@@") or nxt.startswith("diff --git ") or nxt.startswith("--- "):
                    break
                if nxt.startswith("\\"):
                    i += 1
                    continue
                if not nxt:
                    body.append((" ", ""))
                elif nxt[0] in "+- ":
                    body.append((nxt[0], nxt[1:]))
                else:
                    raise PatchError(f"非法 hunk 行：{nxt!r}")
                i += 1
            current.append(Hunk(old_start, old_len, new_start, new_len, tuple(body)))
            continue
        i += 1
    flush()
    return files


def diff_paths(diff_text: str) -> list[str]:
    """返回 diff 涉及的路径（按出现顺序去重）。"""
    return list(parse_unified_diff(diff_text))


def diff_stats(diff_text: str) -> PatchStats:
    """从 unified diff 计算规模统计。"""
    parsed = parse_unified_diff(diff_text)
    added = removed = 0
    changed_bytes = 0
    for hunks in parsed.values():
        for hunk in hunks:
            for kind, text in hunk.lines:
                if kind == "+":
                    added += 1
                    changed_bytes += len(text.encode("utf-8"))
                elif kind == "-":
                    removed += 1
                    changed_bytes += len(text.encode("utf-8"))
    return PatchStats(
        files_touched=len(parsed),
        added_lines=added,
        removed_lines=removed,
        paths=tuple(parsed),
        bytes_changed=changed_bytes,
    )


def _file_lines(path: Path) -> list[str] | None:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8").splitlines()


def file_mode_stats(files: dict[str, str | None], root: Path | None) -> PatchStats:
    """整文件替换模式的统计；有 ``root`` 时用真实内容比较，否则按新增计。"""
    added = removed = changed_bytes = 0
    for rel, content in files.items():
        old_lines = _file_lines(root / rel) if root is not None else None
        new_lines = [] if content is None else content.splitlines()
        if content is not None:
            changed_bytes += len(content.encode("utf-8"))
        if old_lines is None:
            added += len(new_lines)
            continue
        diff = list(
            difflib.unified_diff(old_lines, new_lines, lineterm="", n=0)
        )
        for line in diff:
            if line.startswith("+") and not line.startswith("+++"):
                added += 1
            elif line.startswith("-") and not line.startswith("---"):
                removed += 1
    return PatchStats(
        files_touched=len(files),
        added_lines=added,
        removed_lines=removed,
        paths=tuple(files),
        bytes_changed=changed_bytes,
    )


def compute_stats(patch: Patch, root: Path | None = None) -> PatchStats:
    """计算补丁统计（diff 与整文件两种模式合并）。"""
    files_touched = 0
    added = removed = changed_bytes = 0
    paths: list[str] = []
    if patch.diff_text:
        stats = diff_stats(patch.diff_text)
        files_touched += stats.files_touched
        added += stats.added_lines
        removed += stats.removed_lines
        changed_bytes += stats.bytes_changed
        paths.extend(stats.paths)
    if patch.files:
        stats = file_mode_stats(patch.files, root)
        files_touched += stats.files_touched
        added += stats.added_lines
        removed += stats.removed_lines
        changed_bytes += stats.bytes_changed
        paths.extend(p for p in stats.paths if p not in paths)
    return PatchStats(files_touched, added, removed, tuple(paths), changed_bytes)


def apply_unified_diff(root: Path, diff_text: str) -> list[str]:
    """在 ``root`` 下应用 unified diff，返回受影响路径。"""
    parsed = parse_unified_diff(diff_text)
    touched: list[str] = []
    plan: list[tuple[Path, list[str] | None, str]] = []
    for rel, hunks in parsed.items():
        target = root / rel
        original = _file_lines(target)
        base = original if original is not None else []
        output: list[str] = []
        cursor = 0
        for hunk in hunks:
            start = max(hunk.old_start - 1, 0)
            if start > cursor:
                output.extend(base[cursor:start])
                cursor = start
            for kind, text in hunk.lines:
                if kind == " ":
                    if cursor >= len(base) or base[cursor] != text:
                        actual = base[cursor] if cursor < len(base) else "<EOF>"
                        raise PatchError(
                            f"{rel}: 上下文不匹配（期望 {text!r}，实际 {actual!r}）"
                        )
                    output.append(base[cursor])
                    cursor += 1
                elif kind == "-":
                    if cursor >= len(base) or base[cursor] != text:
                        actual = base[cursor] if cursor < len(base) else "<EOF>"
                        raise PatchError(
                            f"{rel}: 删除行不匹配（期望 {text!r}，实际 {actual!r}）"
                        )
                    cursor += 1
                elif kind == "+":
                    output.append(text)
        output.extend(base[cursor:])
        plan.append((target, output, rel))
        touched.append(rel)
    for target, output, rel in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        text = "\n".join(output or [])
        if output:
            text += "\n"
        target.write_text(text, encoding="utf-8")
    return touched


def apply_patch(root: Path, patch: Patch) -> list[str]:
    """把补丁落到 ``root``。整文件替换可创建或删除文件。"""
    touched: list[str] = []
    if patch.diff_text:
        touched.extend(apply_unified_diff(root, patch.diff_text))
    for rel, content in patch.files.items():
        target = root / rel
        if content is None:
            if target.exists():
                target.unlink()
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        if rel not in touched:
            touched.append(rel)
    return touched


def load_patch_file(path: Path) -> Patch:
    """从 ``.diff`` / ``.patch`` / ``.json`` 文件读取补丁。

    JSON 结构：``{"hypothesis": ..., "files": {path: content|null}}``
    或 ``{"diff": "..."}``；也接受纯 diff 文本。
    """
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        import json

        data = json.loads(text)
        if not isinstance(data, dict):
            raise PatchError("补丁 JSON 顶层必须是对象")
        files = data.get("files") or {}
        if not isinstance(files, dict):
            raise PatchError("补丁 JSON 的 files 必须是对象")
        return Patch(files={str(k): v for k, v in files.items()}, diff_text=data.get("diff"))
    return Patch(diff_text=text)
