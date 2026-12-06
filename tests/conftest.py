"""测试配置：让 ``import simplersi`` 与夹具模块无需安装即可使用。"""

from __future__ import annotations

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from fixtures import fixture_repo, git_helpers, write_fixture  # noqa: E402,F401

# 显式重导出：pytest 通过 conftest 命名空间查找夹具，静态分析看不到这层引用。
__all__ = ["fixture_repo", "git_helpers", "write_fixture"]
