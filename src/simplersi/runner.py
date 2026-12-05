"""Runner：在 Workspace 内执行任务，产出执行轨迹；不打分。

超时与异常都归一化为失败的 ``RunTrace``，不让子进程问题击穿核心循环。
"""

from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import CommandSpec
from .models import RunTrace

MAX_OUTPUT_CHARS = 20000


@dataclass
class CommandEnvironment:
    """执行命令时注入的只读环境变量（由核心填充，候选无法篡改）。"""

    extra: dict[str, str] = field(default_factory=dict)

    def merge(self, env: dict[str, str]) -> dict[str, str]:
        merged = dict(env)
        merged.update(self.extra)
        return merged


def truncate(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…（已截断，共 {len(text)} 字符）"


def run_command(
    cwd: Path,
    spec: CommandSpec,
    extra_env: dict[str, str] | None = None,
) -> RunTrace:
    """执行一条命令；不抛异常，把结果写进 ``RunTrace``。"""
    env = {**os.environ, **spec.env, **(extra_env or {})}
    env.setdefault("PYTHONUNBUFFERED", "1")
    started = time.monotonic()
    try:
        completed = subprocess.run(
            spec.command,
            cwd=cwd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=spec.timeout,
            env=env,
        )
        duration = time.monotonic() - started
        return RunTrace(
            command=spec.command,
            exit_code=completed.returncode,
            stdout=truncate(completed.stdout or ""),
            stderr=truncate(completed.stderr or ""),
            duration_s=duration,
        )
    except subprocess.TimeoutExpired as exc:
        duration = time.monotonic() - started
        return RunTrace(
            command=spec.command,
            exit_code=None,
            stdout=truncate((exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")),
            stderr=truncate("命令超时：" + str(exc.timeout)),
            duration_s=duration,
            timed_out=True,
        )
    except OSError as exc:
        duration = time.monotonic() - started
        return RunTrace(
            command=spec.command,
            exit_code=None,
            stderr=f"命令无法执行：{exc}",
            duration_s=duration,
        )


class CommandRunner:
    """默认 Runner：跑 ``run`` 命令，仅收集轨迹。"""

    def __init__(self, spec: CommandSpec, extra_env: dict[str, str] | None = None) -> None:
        self.spec = spec
        self.extra_env = extra_env or {}

    def run(self, cwd: Path) -> RunTrace:
        return run_command(cwd, self.spec, self.extra_env)


class HardSuiteRunner:
    """Gate 的硬性套件执行器（构建 / 必过回归等）。"""

    def __init__(self, specs: tuple[CommandSpec, ...], extra_env: dict[str, str] | None = None) -> None:
        self.specs = specs
        self.extra_env = extra_env or {}

    def run_all(self, cwd: Path) -> list[tuple[CommandSpec, RunTrace]]:
        return [(spec, run_command(cwd, spec, self.extra_env)) for spec in self.specs]
