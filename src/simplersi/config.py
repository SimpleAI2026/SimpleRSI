"""``rsi.yaml`` 加载与校验。

设计要点（见 design D3）：

- 语义固定的最小字段：``editable`` / ``forbidden`` / ``baseline`` / ``run`` /
  ``evaluate`` / ``holdout`` / ``gate`` / ``edit_budget`` / ``mutator``。
- 校验在“开始迭代前”失败，而不是在候选跑完后才发现评价器可被改。
- ``mutator`` 只允许 ``manual`` 与 ``llm``；出现 ``rl`` / ``ppo`` 一类权重训练入口
  直接报错，保证 MVP 冻结权重。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import pathmatch
from .models import EditBudget

SUPPORTED_SCHEMA = "simplersi/v0"
MUTATOR_KINDS = ("manual", "llm")
WEIGHT_UPDATE_MARKERS = ("rl", "ppo", "grpo", "weight", "finetune", "sft")


class ConfigError(ValueError):
    """配置缺失、类型错误或违反硬约束。"""


# ---------------------------------------------------------------------------
# 子结构
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CommandSpec:
    """一条在 Workspace 内执行的命令。"""

    command: str
    timeout: float = 300.0
    env: dict[str, str] = field(default_factory=dict)
    name: str = "command"

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "command": self.command,
            "timeout": self.timeout,
            "env": dict(self.env),
        }


@dataclass(frozen=True)
class EvaluateSpec:
    """只读评价命令及其解析规则。

    ``primary_metric``：从 stdout/stderr 用 ``metric_regex`` 抓取的数字键名；
    若缺省，则退化为“退出码 0 记 1.0，否则 0.0”。
    """

    command: str
    timeout: float = 300.0
    primary_metric: str | None = None
    metric_regex: str | None = None
    higher_is_better: bool = True
    threshold: float | None = None
    min_delta: float = 0.0
    protected_paths: tuple[str, ...] = ()
    env: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "timeout": self.timeout,
            "primary_metric": self.primary_metric,
            "metric_regex": self.metric_regex,
            "higher_is_better": self.higher_is_better,
            "threshold": self.threshold,
            "min_delta": self.min_delta,
            "protected_paths": list(self.protected_paths),
        }


@dataclass(frozen=True)
class HoldoutSpec:
    """密封 hold-out：默认不进入 Mutator 上下文，由 Gate 在里程碑处调用。"""

    command: str
    timeout: float = 600.0
    max_regression: float = 0.0
    protected_paths: tuple[str, ...] = ()
    every: int = 1
    sealed: bool = True
    env: dict[str, str] = field(default_factory=dict)
    metric_regex: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "timeout": self.timeout,
            "max_regression": self.max_regression,
            "protected_paths": list(self.protected_paths),
            "every": self.every,
            "sealed": self.sealed,
            "metric_regex": self.metric_regex,
        }


@dataclass(frozen=True)
class GateSpec:
    """非补偿门控参数。任一判据失败即拒绝，不做加权抵消。"""

    require_run_pass: bool = True
    require_evaluate_pass: bool = True
    hard_suites: tuple[CommandSpec, ...] = ()
    noise_delta: float = 0.0
    holdout_every: int = 1
    on_holdout_regression: str = "reject"  # reject | rollback
    min_improvement: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "require_run_pass": self.require_run_pass,
            "require_evaluate_pass": self.require_evaluate_pass,
            "hard_suites": [s.as_dict() for s in self.hard_suites],
            "noise_delta": self.noise_delta,
            "holdout_every": self.holdout_every,
            "on_holdout_regression": self.on_holdout_regression,
            "min_improvement": self.min_improvement,
        }


@dataclass(frozen=True)
class MutatorSpec:
    """Mutator 声明。``llm`` 仅阶段 1 使用；不存在 ``rl`` 默认路径。"""

    kind: str = "manual"
    model: str = ""
    prompt_template: str | None = None
    context_globs: tuple[str, ...] = ()
    provider: str = "openai-compatible"

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "model": self.model,
            "prompt_template": self.prompt_template,
            "context_globs": list(self.context_globs),
            "provider": self.provider,
        }


@dataclass(frozen=True)
class RsiConfig:
    """一份已校验的工程配置。"""

    root: Path
    source_path: Path
    schema: str
    project_name: str
    adapter: str
    evolve_branch: str
    baseline: str
    editable: tuple[str, ...]
    forbidden: tuple[str, ...]
    run: CommandSpec
    evaluate: EvaluateSpec
    holdout: HoldoutSpec | None
    anchors: CommandSpec | None
    gate: GateSpec
    edit_budget: EditBudget
    mutator: MutatorSpec
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    # -- 便捷访问 ---------------------------------------------------------

    @property
    def has_holdout(self) -> bool:
        return self.holdout is not None

    def holdout_enabled_for(self, iteration: int) -> bool:
        if self.holdout is None:
            return False
        every = self.holdout.every or self.gate.holdout_every or 1
        return every <= 1 or iteration % every == 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "root": str(self.root),
            "project": {
                "name": self.project_name,
                "adapter": self.adapter,
                "evolve_branch": self.evolve_branch,
            },
            "baseline": self.baseline,
            "editable": list(self.editable),
            "forbidden": list(self.forbidden),
            "run": self.run.as_dict(),
            "evaluate": self.evaluate.as_dict(),
            "holdout": self.holdout.as_dict() if self.holdout else None,
            "anchors": self.anchors.as_dict() if self.anchors else None,
            "gate": self.gate.as_dict(),
            "edit_budget": self.edit_budget.as_dict(),
            "mutator": self.mutator.as_dict(),
        }


# ---------------------------------------------------------------------------
# 解析工具
# ---------------------------------------------------------------------------


def _require_mapping(value: Any, field_name: str, where: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ConfigError(f"{where}.{field_name} 必须是对象")
    return value


def _as_str_list(value: Any, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,)
    if not isinstance(value, (list, tuple)):
        raise ConfigError(f"{field_name} 必须是字符串或字符串列表")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ConfigError(f"{field_name} 的条目必须是字符串")
        if item.strip():
            result.append(item.strip())
    return tuple(result)


def _as_command(value: Any, field_name: str, default_timeout: float = 300.0) -> CommandSpec:
    """接受字符串或 ``{command, timeout, env, name}`` 对象。"""
    if isinstance(value, str):
        if not value.strip():
            raise ConfigError(f"{field_name} 不能为空")
        return CommandSpec(command=value.strip(), timeout=default_timeout)
    data = _require_mapping(value, field_name, "rsi.yaml")
    command = data.get("command") or data.get("cmd")
    if not command or not isinstance(command, str):
        raise ConfigError(f"{field_name}.command 缺失或不是字符串")
    timeout = data.get("timeout", default_timeout)
    try:
        timeout_f = float(timeout)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{field_name}.timeout 必须是数字") from exc
    env = data.get("env") or {}
    if not isinstance(env, dict):
        raise ConfigError(f"{field_name}.env 必须是对象")
    return CommandSpec(
        command=command.strip(),
        timeout=timeout_f,
        env={str(k): str(v) for k, v in env.items()},
        name=str(data.get("name") or field_name),
    )


def _as_float(value: Any, field_name: str) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{field_name} 必须是数字") from exc


def _as_int(value: Any, field_name: str) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{field_name} 必须是整数") from exc


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------


def find_config(root: Path) -> Path:
    """定位 ``rsi.yaml``：根目录优先，其次 ``.rsi/rsi.yaml``。"""
    for candidate in (root / "rsi.yaml", root / ".rsi" / "rsi.yaml"):
        if candidate.is_file():
            return candidate
    raise ConfigError(f"在 {root} 下找不到 rsi.yaml（或 .rsi/rsi.yaml）")


def load_config(root: str | Path, config_path: str | Path | None = None) -> RsiConfig:
    """加载并校验配置；失败抛 ``ConfigError``。"""
    root_path = Path(root).resolve()
    if config_path is None:
        source = find_config(root_path)
    else:
        source = Path(config_path)
        if not source.is_absolute():
            source = root_path / source
        if not source.is_file():
            raise ConfigError(f"配置文件不存在：{source}")
    try:
        raw = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"rsi.yaml 解析失败：{exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("rsi.yaml 顶层必须是映射")
    return parse_config(raw, root_path, source)


def parse_config(raw: dict[str, Any], root: Path, source: Path | None = None) -> RsiConfig:
    """从已解析的映射构建配置（测试可直接调用）。"""
    source = source or (root / "rsi.yaml")
    schema = str(raw.get("schema") or SUPPORTED_SCHEMA)
    if schema != SUPPORTED_SCHEMA:
        raise ConfigError(f"不支持的 schema：{schema}（期望 {SUPPORTED_SCHEMA}）")

    project = _require_mapping(raw.get("project"), "project", "rsi.yaml")
    project_name = str(project.get("name") or root.name)
    adapter = str(project.get("adapter") or "default")
    evolve_branch = str(project.get("evolve_branch") or "evolve/main")

    editable = _as_str_list(raw.get("editable"), "editable")
    forbidden = _as_str_list(raw.get("forbidden"), "forbidden")
    if not editable:
        raise ConfigError("editable 不能为空：必须声明可进化路径")
    if not forbidden:
        raise ConfigError("forbidden 不能为空：至少应保护评价器与 hold-out")

    baseline = str(raw.get("baseline") or project.get("baseline") or "HEAD")

    tasks = _require_mapping(raw.get("tasks"), "tasks", "rsi.yaml")

    run_raw = raw.get("run") or tasks.get("evolve")
    if run_raw is None:
        raise ConfigError("缺少 run 命令（在 Workspace 内执行任务）")
    run = _as_command(run_raw, "run")

    evaluate_raw = raw.get("evaluate") or raw.get("evaluate_command")
    if evaluate_raw is None:
        raise ConfigError("缺少 evaluate 命令：没有确定性评价器时禁止自动接受")
    eval_map = evaluate_raw if isinstance(evaluate_raw, dict) else {"command": evaluate_raw}
    evaluate = _build_evaluate(eval_map, root)

    holdout = _build_holdout(raw.get("holdout") or tasks.get("holdout"))
    anchors = _as_command(tasks["anchors"], "tasks.anchors") if tasks.get("anchors") else None

    gate, gate_budget_raw = _build_gate(raw.get("gate"), holdout)
    edit_budget = _build_budget(raw.get("edit_budget") or gate_budget_raw)
    mutator = _build_mutator(raw.get("mutator"))

    config = RsiConfig(
        root=root,
        source_path=source,
        schema=schema,
        project_name=project_name,
        adapter=adapter,
        evolve_branch=evolve_branch,
        baseline=baseline,
        editable=editable,
        forbidden=forbidden,
        run=run,
        evaluate=evaluate,
        holdout=holdout,
        anchors=anchors,
        gate=gate,
        edit_budget=edit_budget,
        mutator=mutator,
        raw=raw,
    )
    validate_config(config)
    return config


def _build_evaluate(data: dict[str, Any], root: Path) -> EvaluateSpec:
    command = data.get("command") or data.get("cmd")
    if not command or not isinstance(command, str):
        raise ConfigError("evaluate.command 缺失或不是字符串")
    protected = _as_str_list(data.get("protected_paths"), "evaluate.protected_paths")
    script = data.get("script")
    if script and str(script) not in protected:
        protected = protected + (str(script),)
    metric_regex = data.get("metric_regex")
    if metric_regex is not None and not isinstance(metric_regex, str):
        raise ConfigError("evaluate.metric_regex 必须是字符串")
    threshold = _as_float(data.get("threshold"), "evaluate.threshold")
    return EvaluateSpec(
        command=command.strip(),
        timeout=float(data.get("timeout", 300)),
        primary_metric=(str(data["primary_metric"]) if data.get("primary_metric") else None),
        metric_regex=metric_regex,
        higher_is_better=bool(data.get("higher_is_better", True)),
        threshold=threshold,
        min_delta=float(data.get("min_delta", 0.0) or 0.0),
        protected_paths=protected,
        env={str(k): str(v) for k, v in (data.get("env") or {}).items()},
    )


def _build_holdout(value: Any) -> HoldoutSpec | None:
    if value is None:
        return None
    data = value if isinstance(value, dict) else {"command": value}
    command = data.get("command") or data.get("cmd")
    if not command or not isinstance(command, str):
        raise ConfigError("holdout.command 缺失或不是字符串")
    protected = _as_str_list(data.get("protected_paths"), "holdout.protected_paths")
    if data.get("path") and str(data["path"]) not in protected:
        protected = protected + (str(data["path"]),)
    every = _as_int(data.get("every"), "holdout.every") or 1
    if every < 1:
        raise ConfigError("holdout.every 必须 >= 1")
    return HoldoutSpec(
        command=command.strip(),
        timeout=float(data.get("timeout", 600)),
        max_regression=float(data.get("max_regression", 0.0) or 0.0),
        protected_paths=protected,
        every=every,
        sealed=bool(data.get("sealed", True)),
        env={str(k): str(v) for k, v in (data.get("env") or {}).items()},
        metric_regex=data.get("metric_regex") or None,
    )


def _build_gate(value: Any, holdout: HoldoutSpec | None) -> tuple[GateSpec, Any]:
    data = _require_mapping(value, "gate", "rsi.yaml")
    suites_raw = data.get("hard_suites") or ()
    suites: list[CommandSpec] = []
    if isinstance(suites_raw, str):
        suites_raw = [suites_raw]
    for index, item in enumerate(suites_raw):
        suites.append(_as_command(item, f"gate.hard_suites[{index}]"))
    on_regression = str(data.get("on_holdout_regression", "reject"))
    if on_regression not in ("reject", "rollback"):
        raise ConfigError("gate.on_holdout_regression 只能是 reject 或 rollback")
    gate = GateSpec(
        require_run_pass=bool(data.get("require_run_pass", True)),
        require_evaluate_pass=bool(data.get("require_evaluate_pass", True)),
        hard_suites=tuple(suites),
        noise_delta=float(data.get("noise_delta", 0.0) or 0.0),
        holdout_every=int(data.get("holdout_every", 1) or 1),
        on_holdout_regression=on_regression,
        min_improvement=_as_float(data.get("min_improvement"), "gate.min_improvement"),
    )
    return gate, data.get("edit_budget")


def _build_budget(value: Any) -> EditBudget:
    data = _require_mapping(value, "edit_budget", "rsi.yaml")
    budget = EditBudget(
        max_files=_as_int(data.get("max_files"), "edit_budget.max_files"),
        max_diff_lines=_as_int(data.get("max_diff_lines"), "edit_budget.max_diff_lines"),
        max_bytes=_as_int(data.get("max_bytes"), "edit_budget.max_bytes"),
    )
    for name in ("max_files", "max_diff_lines", "max_bytes"):
        limit = getattr(budget, name)
        if limit is not None and limit < 0:
            raise ConfigError(f"edit_budget.{name} 不能为负")
    return budget


def _build_mutator(value: Any) -> MutatorSpec:
    data = _require_mapping(value, "mutator", "rsi.yaml")
    kind = str(data.get("kind") or data.get("provider") or "manual").lower()
    if kind in WEIGHT_UPDATE_MARKERS:
        raise ConfigError(
            f"mutator.kind={kind!r} 属于权重训练入口；MVP 冻结权重，只允许 {MUTATOR_KINDS}"
        )
    if kind not in MUTATOR_KINDS:
        raise ConfigError(f"mutator.kind 只能是 {MUTATOR_KINDS}，收到 {kind!r}")
    template = data.get("prompt_template")
    return MutatorSpec(
        kind=kind,
        model=str(data.get("model") or ""),
        prompt_template=str(template) if template else None,
        context_globs=_as_str_list(data.get("context_globs"), "mutator.context_globs"),
        provider=str(data.get("provider") or "openai-compatible"),
    )


def _guard_thirdparty(pattern: str) -> None:
    normalized = pattern.strip().lstrip("./").replace("\\", "/")
    if normalized == "thirdparty" or normalized.startswith("thirdparty/") or normalized.startswith("thirdparty*"):
        raise ConfigError(
            f"editable 指向 thirdparty/（{pattern!r}）：该目录是只读对照参考，不能作为进化目标"
        )


def _protected_paths(config: RsiConfig) -> list[str]:
    """评价器与 hold-out 的受保护路径；与 ``integrity.protected_patterns`` 同源。"""
    from .integrity import protected_patterns

    return protected_patterns(config)


def scan_command_paths(command: str, root: Path) -> list[str]:
    """从命令字符串里挑出确实存在于仓库内的路径 token。

    只是补充手段：配置若显式声明 ``evaluate.protected_paths`` 就不依赖它。
    """
    found: list[str] = []
    for token in command.replace(";", " ").replace("&&", " ").split():
        candidate = token.strip("'\"")
        if not candidate or candidate.startswith("-") or "/" not in candidate:
            continue
        cleaned = candidate.split("=", 1)[-1]
        if (root / cleaned).exists():
            found.append(cleaned)
    return found


def validate_config(config: RsiConfig) -> None:
    """硬约束校验。失败即拒绝开始迭代。"""
    for pattern in config.editable:
        _guard_thirdparty(pattern)

    conflicts = pathmatch.find_conflicts(config.editable, config.forbidden)
    if conflicts:
        detail = ", ".join(sorted({p for p, _ in conflicts}))
        raise ConfigError(f"路径同时出现在 editable 与 forbidden：{detail}")

    protected = _protected_paths(config)
    if not protected:
        raise ConfigError(
            "无法确定评价器/hold-out 的文件路径：请在 evaluate.protected_paths "
            "或 holdout.protected_paths 中显式声明，并确保 forbidden 覆盖它们"
        )
    for path in protected:
        is_forbidden, pattern = pathmatch.covered(path, config.forbidden)
        if not is_forbidden:
            raise ConfigError(
                f"forbidden 未覆盖评价器/hold-out 路径 {path!r}："
                "评价脚本与 hold-out 必须对 Mutator 只读"
            )

    if not config.evaluate.command.strip():
        raise ConfigError("evaluate.command 不能为空")

    for label, spec in (("run", config.run), ("evaluate", config.evaluate)):
        if spec.timeout <= 0:
            raise ConfigError(f"{label}.timeout 必须为正数")
    for suite in config.gate.hard_suites:
        if suite.timeout <= 0:
            raise ConfigError(f"gate.hard_suites[{suite.name}].timeout 必须为正数")

    if config.gate.on_holdout_regression == "rollback" and config.holdout is None:
        raise ConfigError("gate.on_holdout_regression=rollback 需要配置 holdout")

    budget = config.edit_budget
    if all(getattr(budget, f) is None for f in ("max_files", "max_diff_lines", "max_bytes")):
        raise ConfigError(
            "edit_budget 至少需要一项上限（max_files / max_diff_lines / max_bytes）"
        )
