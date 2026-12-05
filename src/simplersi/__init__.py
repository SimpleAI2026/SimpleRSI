"""SimpleRSI：可适配任意工程的 Python 自迭代（RSI）管线。

薄核心循环 + ``ProjectAdapter`` + 声明式 ``rsi.yaml``；MVP 冻结模型权重，
候选在 git worktree 中隔离执行，Evaluator 与 hold-out 对 Mutator 只读，Gate 非补偿。
"""

from __future__ import annotations

from .config import ConfigError, load_config
from .loop import IterationResult, PipelineLoop

__all__ = [
    "ConfigError",
    "IterationResult",
    "PipelineLoop",
    "load_config",
    "__version__",
]

__version__ = "0.1.0"
