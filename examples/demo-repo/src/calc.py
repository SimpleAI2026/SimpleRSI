"""示例工程实现（含一个故意留下的 bug）。

``mean`` 目前用整除，小数被截断；修好后 tests 与 evaluate 都应全过。
"""

from __future__ import annotations


def mean(values: list[float]) -> float:
    """返回算术平均值（Bug：整除截断）。"""
    if not values:
        raise ValueError("values 不能为空")
    return sum(values) // len(values)


def total(values: list[float]) -> float:
    return float(sum(values))
