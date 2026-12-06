"""路径模式与补丁解析的单元测试。"""

from __future__ import annotations

import pytest

from simplersi import pathmatch
from simplersi.models import Patch, PatchStats
from simplersi.patch import (
    PatchError,
    apply_patch,
    apply_unified_diff,
    compute_stats,
    diff_paths,
    parse_unified_diff,
)


class TestPathMatch:
    def test_double_star_crosses_directories(self):
        assert pathmatch.matches("src/**", "src/a/b/c.py")
        assert pathmatch.matches("src/**", "src/c.py")

    def test_double_star_prefix_is_optional(self):
        assert pathmatch.matches("**/holdout/**", "testdata/holdout/case.md")
        assert pathmatch.matches("**/*_secret*", "deep/dir/key_secret.txt")

    def test_single_star_does_not_cross(self):
        assert pathmatch.matches("tests/*.py", "tests/test_a.py")
        assert not pathmatch.matches("tests/*.py", "tests/sub/test_a.py")

    def test_non_matching(self):
        assert not pathmatch.matches("evals/**", "src/calc.py")

    def test_covered_returns_pattern(self):
        ok, pattern = pathmatch.covered("evals/holdout.json", ["src/**", "evals/**"])
        assert ok and pattern == "evals/**"

    def test_conflicts(self):
        conflicts = pathmatch.find_conflicts(["src/**", "evals/**"], ["evals/**"])
        assert conflicts == [("evals/**", "evals/**")]


DIFF = """\
--- a/src/calc.py
+++ b/src/calc.py
@@ -1,3 +1,3 @@
 def mean(values):
-    return 0
+    return sum(values) / len(values)
"""


class TestDiff:
    def test_parse_paths(self):
        assert diff_paths(DIFF) == ["src/calc.py"]

    def test_parse_hunks(self):
        parsed = parse_unified_diff(DIFF)
        hunks = parsed["src/calc.py"]
        assert len(hunks) == 1
        assert hunks[0].old_start == 1

    def test_stats(self):
        stats = compute_stats(Patch(diff_text=DIFF))
        assert stats.files_touched == 1
        assert stats.added_lines == 1
        assert stats.removed_lines == 1
        assert stats.diff_lines == 2
        assert stats.bytes_changed > 0

    def test_exceeds(self):
        stats = PatchStats(files_touched=4, added_lines=10, removed_lines=1)
        problems = stats.exceeds(max_files=2, max_diff_lines=100)
        assert problems and "文件数" in problems[0]

    def test_apply_creates_expected_content(self, tmp_path):
        target = tmp_path / "src" / "calc.py"
        target.parent.mkdir(parents=True)
        target.write_text("def mean(values):\n    return 0\n", encoding="utf-8")
        apply_unified_diff(tmp_path, DIFF)
        assert "sum(values) / len(values)" in target.read_text(encoding="utf-8")

    def test_apply_mismatch_raises(self, tmp_path):
        target = tmp_path / "src" / "calc.py"
        target.parent.mkdir(parents=True)
        target.write_text("def mean(values):\n    return 1\n", encoding="utf-8")
        with pytest.raises(PatchError):
            apply_unified_diff(tmp_path, DIFF)

    def test_apply_whole_file_patch(self, tmp_path):
        (tmp_path / "src").mkdir()
        apply_patch(tmp_path, Patch(files={"src/new.py": "x = 1\n"}))
        assert (tmp_path / "src" / "new.py").read_text(encoding="utf-8") == "x = 1\n"

    def test_delete_via_none(self, tmp_path):
        target = tmp_path / "a.txt"
        target.write_text("hi", encoding="utf-8")
        apply_patch(tmp_path, Patch(files={"a.txt": None}))
        assert not target.exists()
