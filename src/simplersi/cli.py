"""CLI：``python -m simplersi`` 与安装后的 ``simplersi`` 命令共用。

阶段 0 用法（人工补丁）：

    simplersi run --root examples/demo-repo --patch candidate.diff --hypothesis "..."
    simplersi check --root examples/demo-repo          # 只校验 rsi.yaml
    simplersi baseline --root examples/demo-repo       # 测基线分数

诚实说明：这是工程管线，不是交互式 Agent 产品。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .adapter import AdapterError, get_adapter
from .archive import rollback_to
from .config import ConfigError, load_config
from .loop import LoopError, PipelineLoop
from .mutator import LlmMutator, ManualMutator, MutatorError


def _load_loop(root: Path) -> PipelineLoop:
    return PipelineLoop.from_root(root)


def cmd_check(args: argparse.Namespace) -> int:
    cfg = load_config(args.root, args.config)
    adapter = get_adapter(cfg.adapter)
    ctx = adapter.load(cfg.root, cfg)
    print(json.dumps({"ok": True, "config": cfg.as_dict(), "baseline_ref": ctx.baseline_ref}, ensure_ascii=False, indent=2))
    return 0


def cmd_baseline(args: argparse.Namespace) -> int:
    loop = _load_loop(Path(args.root))
    evolve, holdout = loop._baseline_scores(loop.ctx.baseline_ref)
    print(json.dumps({
        "baseline_ref": loop.ctx.baseline_ref,
        "evolve": evolve.as_dict(),
        "holdout": holdout.as_dict() if holdout else None,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    loop = _load_loop(Path(args.root))
    if loop.cfg.mutator.kind == "llm":
        mutator = LlmMutator(loop.cfg.mutator, hypothesis=args.hypothesis)
    else:
        files: dict[str, str | None] = {}
        if args.files:
            try:
                data = json.loads(args.files)
            except json.JSONDecodeError as exc:
                print(f"--files 不是合法 JSON：{exc}", file=sys.stderr)
                return 2
            if not isinstance(data, dict):
                print("--files 必须是 {path: content|null} 形式的对象", file=sys.stderr)
                return 2
            files = {str(k): v for k, v in data.items()}
        if not args.patch and not files:
            print("阶段 0 需要 --patch 指定补丁文件（或 --files JSON）", file=sys.stderr)
            return 2
        mutator = ManualMutator(
            patch_paths=[Path(p) for p in (args.patch or [])],
            hypothesis=args.hypothesis,
            expected_delta=args.expected_delta or "",
            files=files,
        )
    result = loop.run_iteration(mutator, iteration=args.iteration)
    print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    return 0 if result.accepted else 1


def cmd_rollback(args: argparse.Namespace) -> int:
    cfg = load_config(args.root)
    rollback_to(cfg.root, args.ref, args.branch or cfg.evolve_branch)
    print(f"已将 {args.branch or cfg.evolve_branch} 回滚到 {args.ref}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="simplersi", description="SimpleRSI 管线（冻结权重 MVP）")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="校验 rsi.yaml 与适配器")
    check.add_argument("--root", default=".")
    check.add_argument("--config", default=None)
    check.set_defaults(func=cmd_check)

    baseline = sub.add_parser("baseline", help="测量基线开发集/hold-out 分数")
    baseline.add_argument("--root", default=".")
    baseline.set_defaults(func=cmd_baseline)

    run = sub.add_parser("run", help="执行一次候选迭代")
    run.add_argument("--root", default=".")
    run.add_argument("--patch", action="append", help="补丁文件（可多次指定）")
    run.add_argument("--files", default=None, help="整文件 JSON：{path: content|null}")
    run.add_argument("--hypothesis", default="", help="这次改动要验证的假设（必填）")
    run.add_argument("--expected-delta", default="", help="预期指标变化说明")
    run.add_argument("--iteration", type=int, default=1)
    run.set_defaults(func=cmd_run)

    rollback = sub.add_parser("rollback", help="把 evolve 分支回滚到指定 ref")
    rollback.add_argument("--root", default=".")
    rollback.add_argument("--ref", required=True)
    rollback.add_argument("--branch", default=None)
    rollback.set_defaults(func=cmd_rollback)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, AdapterError, MutatorError, LoopError, RuntimeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
