"""Mutator：产出 ``Proposal``（Patch + Trace）。

阶段 0：``ManualMutator``，从补丁文件 / diff / 整文件映射读入，强制假设与预算字段。
阶段 1：``LlmMutator``，向 LLM 要一段 unified diff；上下文显式排除 hold-out 原文，
且任何超过编辑预算的提案在应用前就被拒绝。

两个实现都不写权重：MVP 只改仓库文件。
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

from .adapter import ProjectContext
from .config import MutatorSpec
from .models import EditBudget, Patch, PatchStats, Proposal, Trace, new_id
from .patch import PatchError, compute_stats, load_patch_file


class MutatorError(RuntimeError):
    """提案缺失归因字段或无法产出补丁。"""


@dataclass(frozen=True)
class MutationRequest:
    """一轮迭代交给 Mutator 的只读上下文。"""

    trace_id: str
    iteration: int
    budget: EditBudget
    editable: tuple[str, ...]
    forbidden: tuple[str, ...]
    # 允许 Mutator 看到的公开上下文；hold-out 原文 MUST NOT 出现在这里。
    public_context: dict[str, Any] = field(default_factory=dict)
    feedback: tuple[str, ...] = ()


class Mutator(Protocol):
    def propose(self, ctx: ProjectContext, request: MutationRequest) -> list[Proposal]: ...


def _make_trace(
    trace_id: str,
    hypothesis: str,
    budget: EditBudget,
    mutator: str,
    iteration: int,
    notes: str = "",
) -> Trace:
    if not hypothesis or not hypothesis.strip():
        raise MutatorError("提案必须提供非空假设（hypothesis）")
    return Trace(
        trace_id=trace_id,
        hypothesis=hypothesis.strip(),
        budget=budget,
        mutator=mutator,
        iteration=iteration,
        notes=notes,
    )


def enforce_budget(patch: Patch, budget: EditBudget, root: Path | None = None) -> PatchStats:
    """计算统计并检查预算；超预算抛 ``MutatorError``（不进入 Workspace）。"""
    stats = patch.stats or compute_stats(patch, root)
    problems = stats.exceeds(budget.max_files, budget.max_diff_lines, budget.max_bytes)
    if problems:
        raise MutatorError("超出编辑预算：" + "；".join(problems))
    patch.stats = stats
    return stats


class ManualMutator:
    """阶段 0：人工补丁。补丁文件可以是 unified diff 或 JSON。"""

    name = "manual"

    def __init__(
        self,
        patch_paths: list[Path] | None = None,
        *,
        hypothesis: str = "",
        expected_delta: str = "",
        files: dict[str, str | None] | None = None,
        diff_text: str | None = None,
        notes: str = "",
    ) -> None:
        self.patch_paths = list(patch_paths or [])
        self.hypothesis = hypothesis
        self.expected_delta = expected_delta
        self.files = files or {}
        self.diff_text = diff_text
        self.notes = notes

    def _build_patch(self) -> Patch:
        if self.diff_text or self.files:
            return Patch(files=dict(self.files), diff_text=self.diff_text)
        if not self.patch_paths:
            raise MutatorError("手动模式需要 --patch 文件，或 --hypothesis 配合整文件输入")
        diff_texts: list[str] = []
        files: dict[str, str | None] = {}
        for path in self.patch_paths:
            try:
                patch = load_patch_file(Path(path))
            except (OSError, PatchError, json.JSONDecodeError) as exc:
                raise MutatorError(f"读取补丁失败 {path}：{exc}") from exc
            if patch.files:
                files.update(patch.files)
            if patch.diff_text:
                diff_texts.append(patch.diff_text)
        return Patch(files=files, diff_text="\n".join(diff_texts) or None)

    def propose(self, ctx: ProjectContext, request: MutationRequest) -> list[Proposal]:
        patch = self._build_patch()
        if patch.is_empty():
            raise MutatorError("补丁为空")
        hypothesis = self.hypothesis or _hypothesis_from_patch(self.patch_paths)
        trace = _make_trace(
            request.trace_id,
            hypothesis,
            request.budget,
            self.name,
            request.iteration,
            notes=self.notes,
        )
        enforce_budget(patch, request.budget, ctx.root)
        return [
            Proposal(
                patch=patch,
                trace=trace,
                expected_delta=self.expected_delta,
                notes=self.notes,
            )
        ]


def _hypothesis_from_patch(paths: list[Path]) -> str:
    """从 JSON 补丁的 ``hypothesis`` 字段取假设（diff 文件没有归因，必须显式提供）。"""
    for path in paths:
        if Path(path).suffix.lower() != ".json":
            continue
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and isinstance(data.get("hypothesis"), str):
            return data["hypothesis"]
    raise MutatorError("必须提供假设：用 --hypothesis，或在 JSON 补丁里写 hypothesis 字段")


# ---------------------------------------------------------------------------
# 阶段 1：LLM Mutator
# ---------------------------------------------------------------------------

_DIFF_BLOCK_RE = re.compile(r"```(?:diff|patch)\n(.*?)```", re.DOTALL)


class LlmClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


@dataclass
class HttpLlmClient:
    """OpenAI 兼容 ``/chat/completions`` 的最小客户端（无额外 SDK 依赖）。"""

    model: str
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    timeout: float = 120.0
    temperature: float = 0.2

    def complete(self, system: str, user: str) -> str:
        key = self.api_key or os.environ.get("SIMPLE_RSI_API_KEY", "")
        if not key:
            raise MutatorError("缺少 LLM API Key：设置 SIMPLE_RSI_API_KEY 或 mutator.api_key")
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise MutatorError(f"LLM 调用失败：{exc}") from exc
        try:
            return body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise MutatorError(f"LLM 响应结构异常：{body}") from exc


MUTATOR_SYSTEM_PROMPT = """你是 SimpleRSI 的代码变异器。只输出一个 unified diff 代码块。
规则：
- 只能修改给定的可编辑路径；禁止修改评价脚本、hold-out 数据与配置。
- 不要写模型权重、不要调用训练。
- 改动尽量小；如果无法提出有依据的改动，输出空 diff 代码块。"""


class LlmMutator:
    """阶段 1：要求 LLM 产出文件补丁；上下文不含 hold-out 原文。"""

    name = "llm"

    def __init__(
        self,
        spec: MutatorSpec,
        client: LlmClient | None = None,
        *,
        hypothesis: str = "",
        file_reader: Callable[[Path, str], str] | None = None,
        max_context_files: int = 20,
    ) -> None:
        self.spec = spec
        self.client = client or HttpLlmClient(model=spec.model or "gpt-4o-mini")
        self.hypothesis = hypothesis
        self.file_reader = file_reader or _read_text
        self.max_context_files = max_context_files

    def build_context(self, ctx: ProjectContext, request: MutationRequest) -> dict[str, Any]:
        """允许 Mutator 看见的内容：可编辑文件片段 + 公开反馈；不含 hold-out。"""
        files: dict[str, str] = {}
        patterns = self.spec.context_globs or request.editable
        for pattern in patterns:
            for path in _glob_files(ctx.root, pattern):
                if len(files) >= self.max_context_files:
                    break
                rel = path.relative_to(ctx.root).as_posix()
                if ctx.classify(rel) != "editable":
                    continue
                files[rel] = self.file_reader(path, rel)
        return {
            "editable": list(request.editable),
            "forbidden": list(request.forbidden),
            "budget": request.budget.as_dict(),
            "files": files,
            "feedback": list(request.feedback),
            "public_context": request.public_context,
        }

    def propose(self, ctx: ProjectContext, request: MutationRequest) -> list[Proposal]:
        context = self.build_context(ctx, request)
        user_prompt = _render_prompt(self.spec.prompt_template, context)
        response = self.client.complete(MUTATOR_SYSTEM_PROMPT, user_prompt)
        diff_text = _extract_diff(response)
        if not diff_text.strip():
            return []
        hypothesis = self.hypothesis or _hypothesis_from_response(response) or _fallback_hypothesis(response)
        patch = Patch(diff_text=diff_text)
        enforce_budget(patch, request.budget, ctx.root)
        trace_id = _trace_from_response(response) or request.trace_id
        trace = _make_trace(
            trace_id, hypothesis, request.budget, self.name, request.iteration
        )
        return [Proposal(patch=patch, trace=trace)]


def _read_text(path: Path, rel: str) -> str:
    try:
        return path.read_text(encoding="utf-8")[:8000]
    except (OSError, UnicodeDecodeError):
        return ""


def _glob_files(root: Path, pattern: str) -> list[Path]:
    """按 ``rsi.yaml`` 的路径模式枚举文件；``src/**`` 这类需要再补一层。"""
    seen: dict[Path, None] = {}
    globs = [pattern]
    if pattern.endswith("/**"):
        globs.append(pattern + "/*")
    for glob in globs:
        for path in root.glob(glob):
            if path.is_file():
                seen[path] = None
    return sorted(seen)


def _render_prompt(template: str | None, context: dict[str, Any]) -> str:
    body = json.dumps(context, ensure_ascii=False, indent=2)
    if not template:
        return "当前工程上下文（JSON）：\n" + body + "\n请给出 unified diff。"
    template_path = Path(template)
    if template_path.is_file():
        text = template_path.read_text(encoding="utf-8")
    else:
        text = template
    try:
        return text.format(context=body)
    except (KeyError, IndexError):
        return text + "\n\n" + body


def _extract_diff(response: str) -> str:
    match = _DIFF_BLOCK_RE.search(response)
    if match:
        return match.group(1)
    if response.lstrip().startswith(("--- ", "diff --git")):
        return response
    return ""


def _hypothesis_from_response(response: str) -> str:
    for line in response.splitlines():
        stripped = line.strip()
        for prefix in ("hypothesis:", "假设：", "假设:"):
            if stripped.lower().startswith(prefix.lower()):
                return stripped[len(prefix) :].strip()
    return ""


def _trace_from_response(response: str) -> str:
    for line in response.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("trace:") or stripped.lower().startswith("trace_id:"):
            return stripped.split(":", 1)[1].strip()
    return ""


def _fallback_hypothesis(response: str) -> str:
    """模型没写假设时，用其首段文字作归因（仍非空，可审计）。"""
    for line in response.splitlines():
        text = line.strip().strip("#").strip()
        if text and not text.startswith(("```", "---", "+++")):
            return text[:200]
    raise MutatorError("LLM 提案缺少假设，且响应无可用的说明文字")


def build_mutator(
    ctx: ProjectContext,
    *,
    patch_paths: list[Path] | None = None,
    hypothesis: str = "",
    client: LlmClient | None = None,
) -> Mutator:
    """按配置挑选 Mutator；``rl`` 一类权重入口在配置层已被拒绝。"""
    spec = ctx.config.mutator
    if spec.kind == "llm":
        return LlmMutator(spec, client=client, hypothesis=hypothesis)
    return ManualMutator(patch_paths=patch_paths, hypothesis=hypothesis)


def trace_for_iteration(iteration: int, prefix: str = "trace") -> str:
    return new_id(f"{prefix}{iteration}")
