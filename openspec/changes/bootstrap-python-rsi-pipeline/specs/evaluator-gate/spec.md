# Spec Delta

## Purpose

规定只读 Evaluator、非补偿 Gate，以及开发集选择与密封 hold-out 的分工，防止奖励劫持与过拟合。

## ADDED Requirements

### Requirement: Evaluator 对 Mutator 只读

评价脚本、门控配置与 hold-out 数据对 Mutator / 候选 Workspace 而言 MUST 只读；系统 MUST 禁止候选修改评价脚本或硬编码测试期望答案以「通过」门控。

#### Scenario: 候选修改测试文件

- **WHEN** 提案包含对评价脚本或锁定测试答案文件的变更
- **THEN** 应用或 Gate 前置检查拒绝该候选

#### Scenario: 评价命令由配置指定

- **WHEN** Evaluator 运行
- **THEN** 它执行 `rsi.yaml` 声明的命令并产出 Scorecard，不执行 Mutator 提供的替代「自评」命令作为唯一依据

### Requirement: 非补偿 Gate

Gate SHALL 要求一组必要条件同时满足方可接受（例如：开发集提升超过噪声带、无回归项、编辑预算内、成本/复杂度上限）；MUST NOT 用单一加权总分抵消硬性失败（如测试红、hold-out 崩坏）。

#### Scenario: 开发集升但硬性失败

- **WHEN** 开发集分数上升但必测套件失败或触碰复杂度硬顶
- **THEN** Gate 拒绝候选

### Requirement: 开发集选择与密封 hold-out

日常候选选择 MAY 使用训练/开发集分数；密封 hold-out MUST 不进入 Mutator 提示上下文，并用于 milestone / 对外指标或回滚判据。hold-out 退化超过阈值时，系统 SHALL 拒绝接受或触发回滚策略（按配置）。

#### Scenario: hold-out 未参与提案

- **WHEN** Mutator 生成提案
- **THEN** 其上下文不含 hold-out 原始题目或标签（配置允许的统计摘要除外且不得可反推单题）

#### Scenario: hold-out 退化

- **WHEN** 开发集通过但 hold-out 相对基线退化超过配置阈值
- **THEN** Gate 拒绝接受该候选
