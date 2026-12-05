# Spec Delta

## Purpose

规定候选变更在隔离 Workspace（默认 git worktree）中应用与执行，保证失败可丢弃、成功可归因提升，且不污染基线工作树。

## ADDED Requirements

### Requirement: 默认 git worktree 隔离

系统 SHALL 为每个候选创建独立 Workspace；默认后端为 `git worktree`（允许文档化的等价隔离，如干净临时克隆）。候选的文件写入 MUST 限制在该 Workspace 内的可编辑路径。

#### Scenario: 创建候选 Workspace

- **WHEN** 一次新迭代开始且基线 ref 有效
- **THEN** 系统创建独立 worktree（或等价），其初始内容对应该基线

#### Scenario: 写入禁止路径

- **WHEN** 提案试图修改 forbidden 路径（含评价脚本、hold-out、密钥）
- **THEN** 应用失败，Workspace 可丢弃，基线工作树无变更

### Requirement: 失败丢弃与成功提升

Gate 拒绝或执行失败时，系统 SHALL 丢弃 Workspace 且 MUST NOT 快进合并到 evolve/主集成分支。Gate 接受时，系统 MAY 将候选提升（如 fast-forward）到约定分支，并保留可回滚引用。

#### Scenario: 评价失败后丢弃

- **WHEN** Runner 或 Evaluator 失败
- **THEN** 候选 Workspace 被清理或标记丢弃，基线分支 tip 不变

#### Scenario: 接受后可回滚

- **WHEN** 候选被接受并提升
- **THEN** Archive 记录提升前后 ref，支持后续人工或工具回滚到提升前

### Requirement: 第三方参考仓只读

本地 `thirdparty/` 对照仓 SHALL 被视为只读参考；管线 Workspace MUST NOT 以修改 `thirdparty/` 作为候选进化目标，实现与文档 MUST 禁止提交该目录。

#### Scenario: 配置误指向 thirdparty

- **WHEN** 用户将 SimpleRSI 仓库自身的 `thirdparty/**` 配为 editable
- **THEN** 校验拒绝该配置或明确排除该路径
