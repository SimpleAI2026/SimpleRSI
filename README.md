# SimpleRSI

可适配**任意可运行、可打分工程**的 Python 自迭代 RSI（Recursive Self-Improvement）管线：改仓库文件与声明式 harness，**不**把模型权重更新当作默认闭环。

## 现状

**阶段 0 已可运行**（人工补丁闭环）；阶段 1 的 LLM Mutator 已实现，需要自备 API Key。

- 薄核心循环 + `ProjectAdapter` + 声明式 `rsi.yaml`：核心不认识具体语言工具链。
- 候选在 `git worktree` 中隔离执行；失败即丢弃，基线 tip 不变；成功才快进到 `evolve/*`。
- Evaluator 与 hold-out 对 Mutator 只读；Gate 非补偿（任一判据失败即拒绝）。
- 每个提案必须绑定 Trace ID、假设与编辑预算；MVP 冻结模型权重（`mutator.kind` 只接受 `manual` / `llm`）。
- 活动计划唯一入口：[`openspec/`](./openspec/)（见 [`AGENTS.md`](./AGENTS.md)）。
- 调研资料：[`docs/`](./docs/)（含 `01`–`07` 与博客）。本地可有只读参考克隆目录 `thirdparty/`，**已在 `.gitignore` 中忽略，不会进入 GitHub**。

## 快速开始

```bash
python3 -m pip install -e ".[dev]"

cp -r examples/demo-repo /tmp/demo && cd /tmp/demo
git init && git add -A && git commit -m baseline

simplersi check --root .        # 校验 rsi.yaml（会拒绝未保护评价器的配置）
simplersi baseline --root .     # 在临时 worktree 测基线
simplersi run --root . --patch fix.diff --hypothesis "整除截断导致小数丢失，改真除法"
```

`examples/demo-repo` 里 `mean()` 故意用整除；修好后开发集与 hold-out 应同时全过。
完整的判据表、归档与回滚说明见 [`docs/08-stage0-usage.md`](./docs/08-stage0-usage.md)。

## 包结构

```text
src/simplersi/
  config.py      # rsi.yaml 加载与硬约束校验
  adapter.py     # ProjectAdapter 协议与默认适配器
  workspace.py   # git worktree 隔离：spawn / apply_patch / discard / promote
  runner.py      # 在 Workspace 执行命令，产出轨迹
  evaluator.py   # 只读评价 → Scorecard
  gate.py        # 非补偿 Gate + hold-out
  mutator.py     # 阶段 0 ManualMutator；阶段 1 LlmMutator
  archive.py     # 线性 JSONL 档案（预留多样性档案接口）
  memory.py      # 可选外环教训记忆
  integrity.py   # 受保护文件的运行期指纹比对
  loop.py        # 核心循环编排
  models.py      # Patch / Trace / Scorecard / Verdict 等数据结构
  patch.py       # unified diff 解析与纯 Python 应用
examples/demo-repo/  # 最小可评价示例工程
tests/               # 契约测试：临时 git 仓库 + 真实 worktree
```

## 怎么读规划

1. 读 [`AGENTS.md`](./AGENTS.md) 的架构硬约束与 OpenSpec 工作流。
2. 打开变更 [`openspec/changes/bootstrap-python-rsi-pipeline/`](./openspec/changes/bootstrap-python-rsi-pipeline/)：
   - `proposal.md` → 为什么做 / 做什么 / 不做
   - `specs/**/spec.md` → 行为需求（SHALL/MUST）
   - `design.md` → 包结构、状态机、门控与阶段
   - `tasks.md` → 实施清单
3. 本地校验：`openspec validate bootstrap-python-rsi-pipeline --strict`

## 这不是 Agent 产品

没有聊天界面、没有自主任务规划、不会自动改测试或评价器。它只做一件事：在可回滚的隔离环境里验证一次文件修改，并由确定性脚本决定是否合并。

## 组织

公开仓库，归属 [SimpleAI2026](https://github.com/SimpleAI2026)。
