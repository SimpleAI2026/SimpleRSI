# Spec Delta

## Purpose

定义 SimpleRSI 核心自迭代循环：在声明式配置下对目标工程提出候选变更、隔离执行、门控决策，并记录可回滚结果；覆盖阶段 0（人工补丁）与阶段 1（LLM Mutator）的共同行为边界。

## ADDED Requirements

### Requirement: 核心循环阶段顺序

系统 SHALL 按固定顺序执行一次候选迭代：加载配置与适配器 → 创建隔离 Workspace → 应用提案 → Runner 执行 → Evaluator 打分 → Gate 裁决 → 接受提升或拒绝丢弃并记录 Archive。跳过 Evaluator 或 Gate 的「直通合并」MUST 被拒绝。

#### Scenario: 完整一次迭代

- **WHEN** 用户或调度器对已配置工程发起一次候选迭代且评价命令可用
- **THEN** 系统依次完成隔离、应用、运行、评价、门控，并产出带 Trace ID 的接受或拒绝记录

#### Scenario: 试图跳过门控

- **WHEN** 调用方请求在无 Scorecard / 无 Gate 裁决的情况下提升候选
- **THEN** 系统拒绝提升并返回明确错误

### Requirement: 阶段 0 人工补丁路径

阶段 0 SHALL 允许人工提供补丁或文件替换作为提案，仍 MUST 经过 Workspace 隔离与只读评价及 Gate；不得因提案来源是人类而绕过 hold-out 或 forbidden paths 检查。

#### Scenario: 人工补丁被拒绝

- **WHEN** 人工补丁触及 `forbidden_paths` 或导致开发集/hold-out 门控失败
- **THEN** Workspace 被丢弃，基线保持不变，Archive 记录拒绝原因

#### Scenario: 人工补丁被接受

- **WHEN** 人工补丁仅改可编辑路径且 Gate 全部条件通过
- **THEN** 候选可提升到约定分支，并写入可归因 Trace

### Requirement: 阶段 1 启用 LLM Mutator 不改变门控语义

阶段 1 引入 LLM Mutator 时，Gate / Evaluator / hold-out 语义 MUST 与阶段 0 相同；模型自评 MUST NOT 替代确定性评价器结果。

#### Scenario: 模型声称通过但脚本失败

- **WHEN** Mutator 或轨迹中声称「测试已通过」，但 Evaluator 脚本返回失败或分数未达阈值
- **THEN** Gate 以脚本 Scorecard 为准拒绝候选

### Requirement: 最优路径依赖确定性评价器

系统 SHALL 将「可声明、可重复执行的评价命令」视为最优路径的前置条件；若工程无法提供确定性评价器，系统 MUST 拒绝进入自动接受路径，仅可停留在提案/干跑模式（若实现）并明确告警。

#### Scenario: 缺少评价命令

- **WHEN** `rsi.yaml` 未配置可用的 evaluate 命令或命令不可执行
- **THEN** 系统不得自动接受任何候选，并提示配置确定性评价器
