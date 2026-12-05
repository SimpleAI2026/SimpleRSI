# Spec Delta

## Purpose

规定 Mutator 提案的归因、编辑预算与冻结权重边界，避免无假设大补丁与默认 RL 变异。

## ADDED Requirements

### Requirement: Trace 假设与编辑预算

每个提案 SHALL 绑定 Trace ID、显式假设（或等价说明）以及编辑预算（如最大改动文件数/行数/字节）；缺少假设或超出预算的提案 MUST 在应用前或 Gate 中被拒绝。

#### Scenario: 无假设提案

- **WHEN** 提案未提供假设字段
- **THEN** 系统拒绝应用或拒绝接受

#### Scenario: 超出编辑预算

- **WHEN** 补丁统计超过 `rsi.yaml` 配置的编辑预算
- **THEN** 系统拒绝该候选并记录超预算明细

### Requirement: MVP 冻结模型权重

MVP Mutator SHALL 仅产生对仓库文件（含允许的声明式 harness/技能文件）的补丁；MUST NOT 将更新模型权重作为默认变异动作。

#### Scenario: 默认 Mutator 输出

- **WHEN** 阶段 1 LLM Mutator 运行成功
- **THEN** 其产出是文件补丁 / 结构化文件操作，而不是权重 checkpoint 写入

### Requirement: 借鉴状态机概念而非 fork 内核

实现 MAY 借鉴 prime-agent / pi-continual-harness / dsh-continual-harness 的 plan→apply→rollback 与 session/global 状态分层来管理「补充配置」类变更；MUST NOT 将 `thirdparty/prime-agent` 作为运行时内核依赖或子模块提交。

#### Scenario: 运行时依赖检查

- **WHEN** 安装或运行 SimpleRSI MVP
- **THEN** 不要求存在已提交的 `thirdparty/prime-agent` 树作为 import 路径
