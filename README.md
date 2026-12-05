# SimpleRSI

可适配**任意可运行、可打分工程**的 Python 自迭代 RSI（Recursive Self-Improvement）管线：改仓库文件与声明式 harness，**不**把模型权重更新当作默认闭环。

## 现状

- **实现尚未开始。** 本仓库当前交付的是调研文档 + OpenSpec 规划，供人工检查后再写代码。
- 活动计划唯一入口：[`openspec/`](./openspec/)（见 [`AGENTS.md`](./AGENTS.md)）。
- 调研资料：[`docs/`](./docs/)（含 `01`–`07` 与博客）。本地可有只读参考克隆目录 `thirdparty/`，**已在 `.gitignore` 中忽略，不会进入 GitHub**。

## 怎么读规划

1. 读 [`AGENTS.md`](./AGENTS.md) 的架构硬约束与 OpenSpec 工作流。
2. 打开变更 [`openspec/changes/bootstrap-python-rsi-pipeline/`](./openspec/changes/bootstrap-python-rsi-pipeline/)：
   - `proposal.md` → 为什么做 / 做什么 / 不做
   - `specs/**/spec.md` → 行为需求（SHALL/MUST）
   - `design.md` → 包结构、状态机、门控与阶段
   - `tasks.md` → 待批准后的实施清单
3. 本地校验：`openspec validate bootstrap-python-rsi-pipeline --strict`

## 组织

公开仓库，归属 [SimpleAI2026](https://github.com/SimpleAI2026)。
