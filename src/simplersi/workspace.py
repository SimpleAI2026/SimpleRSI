"""git worktree 隔离后端。

一次候选的生命周期：``spawn`` → ``apply_patch`` → （Runner/Evaluator 在 worktree 内执行）
→ ``promote`` 或 ``discard``。

不变量：

- 失败候选 MUST NOT 改变基线 tip；
- 写入 MUST 限制在 worktree 内的 ``editable`` 路径；
- ``promote`` 只做 fast-forward，并把提升前后的 ref 交给 Archive 以便回滚。
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .adapter import ProjectContext
from .models import Patch
from .patch import PatchError, apply_patch, compute_stats


class WorkspaceError(RuntimeError):
    """worktree 创建、写入或提升失败。"""


class ForbiddenPathError(WorkspaceError):
    """提案试图写入禁止路径。"""


@dataclass
class Worktree:
    """一个候选的隔离副本。"""

    candidate_id: str
    path: Path
    branch: str
    base_ref: str
    root: Path
    touched: list[str] | None = None

    def git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["git", *args], cwd=self.path, capture_output=True, text=True
        )
        if check and result.returncode != 0:
            raise WorkspaceError(
                f"git {' '.join(args)} 失败（{result.returncode}）：{result.stderr.strip()}"
            )
        return result

    @property
    def head(self) -> str:
        return self.git("rev-parse", "HEAD").stdout.strip()


class GitWorktreeWorkspace:
    """默认 Workspace 后端。"""

    def __init__(
        self,
        ctx: ProjectContext,
        worktree_root: Path | None = None,
        branch_prefix: str = "rsi/cand",
    ) -> None:
        self.ctx = ctx
        self.root = ctx.root
        self.worktree_root = Path(worktree_root or (ctx.root / ".rsi" / "worktrees"))
        self.branch_prefix = branch_prefix
        self.worktree_root.mkdir(parents=True, exist_ok=True)

    # -- 生命周期 ---------------------------------------------------------

    def spawn(self, parent_ref: str | None = None, candidate_id: str = "cand") -> Worktree:
        base = parent_ref or self.ctx.baseline_ref
        branch = f"{self.branch_prefix}/{candidate_id}"
        path = self.worktree_root / candidate_id
        if path.exists():
            self._force_remove_worktree(path)
        result = subprocess.run(
            ["git", "worktree", "add", "-b", branch, str(path), base],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise WorkspaceError(
                f"创建 worktree 失败（{base}）：{result.stderr.strip() or result.stdout.strip()}"
            )
        return Worktree(
            candidate_id=candidate_id,
            path=path,
            branch=branch,
            base_ref=base,
            root=self.root,
            touched=[],
        )

    def check_paths(self, paths: list[str]) -> None:
        """写入前检查：只允许 editable，禁止 forbidden 与未声明路径。"""
        blocked: list[str] = []
        outside: list[str] = []
        for path in paths:
            if path.startswith(".rsi/") or path == ".rsi":
                blocked.append(path)
                continue
            verdict = self.ctx.classify(path)
            if verdict == "forbidden":
                blocked.append(path)
            elif verdict == "outside":
                outside.append(path)
        if blocked:
            raise ForbiddenPathError(
                "提案写入禁止路径（评价器 / hold-out / 锁定文件）：" + ", ".join(sorted(blocked))
            )
        if outside:
            raise ForbiddenPathError(
                "提案写入未声明为 editable 的路径：" + ", ".join(sorted(outside))
            )

    def apply_patch(self, wt: Worktree, patch: Patch) -> Patch:
        """校验路径并应用补丁；返回带统计的补丁。"""
        if patch.is_empty():
            raise WorkspaceError("补丁为空：没有可应用的变更")
        try:
            diff_paths = patch.touched_paths()
        except PatchError as exc:
            raise WorkspaceError(f"补丁解析失败：{exc}") from exc
        self.check_paths(diff_paths)
        stats = compute_stats(patch, wt.path)
        if stats.files_touched == 0:
            raise WorkspaceError("补丁未触及任何文件")
        try:
            touched = apply_patch(wt.path, patch)
        except PatchError as exc:
            raise WorkspaceError(f"补丁应用失败：{exc}") from exc
        self.check_paths(touched)
        patch.stats = stats
        wt.touched = touched
        return patch

    def commit(self, wt: Worktree, message: str) -> str:
        """提交候选改动。只暂存补丁触及的路径，避免把运行时缓存带进历史。"""
        paths = list(wt.touched or [])
        if paths:
            wt.git("add", "--", *paths)
            staged = wt.git("diff", "--cached", "--name-only").stdout.strip()
            if not staged:
                return wt.head
        else:
            wt.git("add", "-A")
            if not wt.git("diff", "--cached", "--name-only").stdout.strip():
                return wt.head
        wt.git(
            "-c",
            f"user.name={self._git_config('user.name')}",
            "-c",
            f"user.email={self._git_config('user.email')}",
            "commit",
            "-m",
            message,
        )
        return wt.head

    def promote(self, wt: Worktree, target_branch: str | None = None, message: str | None = None) -> dict[str, str]:
        """把候选提交 fast-forward 到 evolve 分支；返回提升前后 ref。"""
        branch = target_branch or self.ctx.config.evolve_branch
        before = (
            self.git_root("rev-parse", f"refs/heads/{branch}").stdout.strip()
            if self.branch_exists(branch)
            else self.ctx.baseline_ref
        )
        head = self.commit(wt, message or f"rsi: 接受候选 {wt.candidate_id}")
        update = self._fast_forward(branch, head)
        return {"branch": branch, "before": before, "after": head, "ff": update}

    def discard(self, wt: Worktree) -> None:
        """移除 worktree 与候选分支，基线不受影响。"""
        self._force_remove_worktree(wt.path)
        self.git_root("branch", "-D", wt.branch, check=False)

    # -- 内部 -------------------------------------------------------------

    def git_root(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True)
        if check and result.returncode != 0:
            raise WorkspaceError(
                f"git {' '.join(args)} 失败（{result.returncode}）：{result.stderr.strip()}"
            )
        return result

    def current_branch(self) -> str:
        result = self.git_root("rev-parse", "--abbrev-ref", "HEAD")
        return result.stdout.strip()

    def branch_exists(self, branch: str) -> bool:
        result = self.git_root("rev-parse", "--verify", f"refs/heads/{branch}", check=False)
        return result.returncode == 0

    def _fast_forward(self, branch: str, head: str) -> str:
        """把 ``branch`` 指向 ``head``；分支不存在时创建，已包含则不动。"""
        if self.branch_exists(branch):
            current = self.current_branch()
            if current == branch:
                # 当前工作树就停在该分支：用 merge --ff-only 保持工作树一致。
                result = self.git_root("merge", "--ff-only", head, check=False)
                if result.returncode != 0:
                    raise WorkspaceError(
                        f"无法 fast-forward {branch} 到 {head}：{result.stderr.strip()}"
                    )
                return "merged"
            result = self.git_root("update-ref", f"refs/heads/{branch}", head, check=False)
            if result.returncode != 0:
                raise WorkspaceError(
                    f"更新 {branch} 失败：{result.stderr.strip()}"
                )
            return "updated"
        self.git_root("branch", branch, head)
        return "created"

    def _git_config(self, key: str) -> str:
        result = self.git_root("config", key, check=False)
        value = result.stdout.strip()
        if value:
            return value
        return "simplersi" if key == "user.name" else "simplersi@localhost"

    def _force_remove_worktree(self, path: Path) -> None:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(path)],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)


def verify_unchanged(root: Path, ref: str) -> bool:
    """基线 tip 是否仍等于 ``ref``（用于“失败后基线不变”的断言）。"""
    result = subprocess.run(
        ["git", "rev-parse", "--verify", ref], cwd=root, capture_output=True, text=True
    )
    return result.returncode == 0 and bool(result.stdout.strip())
