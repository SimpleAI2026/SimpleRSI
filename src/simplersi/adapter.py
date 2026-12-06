"""``ProjectAdapter``：核心循环如何“看见”一个工程。

默认适配器只依赖 ``rsi.yaml`` 与 git；核心循环 MUST NOT 认识某一门语言的工具链，
因此适配器把“可编辑路径 / 禁止路径 / 基线引用 / 运行与评价入口”整理成契约。
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from . import pathmatch
from .config import ConfigError, RsiConfig
from .models import EditBudget


class AdapterError(ConfigError):
    """适配器无法完成 ``load``。"""


@dataclass(frozen=True)
class ProjectContext:
    """``load`` 的产物：后续环节只依赖它，不再回读 YAML。"""

    root: Path
    config: RsiConfig
    editable: tuple[str, ...]
    forbidden: tuple[str, ...]
    baseline_ref: str
    stack: str = "generic"

    @property
    def edit_budget(self) -> EditBudget:
        return self.config.edit_budget

    def classify(self, path: str) -> str:
        """把路径分类为 ``forbidden`` / ``editable`` / ``outside``。"""
        forbidden, _ = pathmatch.covered(path, self.forbidden)
        if forbidden:
            return "forbidden"
        editable, _ = pathmatch.covered(path, self.editable)
        if editable:
            return "editable"
        return "outside"


@runtime_checkable
class ProjectAdapter(Protocol):
    """适配器协议；``detect_stack`` 可选。"""

    def load(self, root: Path, cfg: RsiConfig) -> ProjectContext: ...

    def editable_paths(self, ctx: ProjectContext) -> list[str]: ...

    def forbidden_paths(self, ctx: ProjectContext) -> list[str]: ...

    def baseline_ref(self, ctx: ProjectContext) -> str: ...


class DefaultProjectAdapter:
    """最小适配器：仅要求目标工程是 git 仓库并给出确定性评价命令。"""

    name = "default"

    def load(self, root: Path, cfg: RsiConfig) -> ProjectContext:
        root = Path(root).resolve()
        if not root.is_dir():
            raise AdapterError(f"工程根目录不存在：{root}")
        if shutil.which("git") is None:
            raise AdapterError("找不到 git：Workspace 隔离依赖 git worktree")
        if not (root / ".git").exists():
            raise AdapterError(f"{root} 不是 git 仓库：请先 git init 并提交基线")
        ref = self.baseline_ref_raw(root, cfg.baseline)
        return ProjectContext(
            root=root,
            config=cfg,
            editable=cfg.editable,
            forbidden=cfg.forbidden,
            baseline_ref=ref,
            stack=self.detect_stack(root),
        )

    def editable_paths(self, ctx: ProjectContext) -> list[str]:
        return list(ctx.editable)

    def forbidden_paths(self, ctx: ProjectContext) -> list[str]:
        return list(ctx.forbidden)

    def baseline_ref(self, ctx: ProjectContext) -> str:
        return ctx.baseline_ref

    def baseline_ref_raw(self, root: Path, baseline: str) -> str:
        """把 ``baseline`` 解析为具体 SHA；不存在则失败。"""
        result = subprocess.run(
            ["git", "rev-parse", "--verify", f"{baseline}^{{commit}}"],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise AdapterError(f"基线 ref 无效：{baseline}（{result.stderr.strip()}）")
        return result.stdout.strip()

    def detect_stack(self, root: Path) -> str:
        if (root / "pyproject.toml").exists() or (root / "setup.py").exists():
            return "python"
        if (root / "go.mod").exists():
            return "go"
        if (root / "package.json").exists():
            return "node"
        return "generic"


def get_adapter(name: str) -> DefaultProjectAdapter:
    """MVP 只有默认适配器；其余名字也回落到它，保证任意 git 工程可接入。"""
    return DefaultProjectAdapter()
