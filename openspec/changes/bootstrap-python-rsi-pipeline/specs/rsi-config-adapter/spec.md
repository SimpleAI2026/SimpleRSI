# Spec Delta

## Purpose

约定声明式 `rsi.yaml` 与 `ProjectAdapter` 如何描述目标工程的可进化空间、运行与评价，使核心循环不绑定特定语言或 Agent 框架。

## ADDED Requirements

### Requirement: 声明式 rsi.yaml 描述进化空间

每个接入工程 SHALL 提供 `rsi.yaml`（或等价声明），至少包含：可编辑路径、禁止路径、基线引用、运行命令、评价命令、门控阈值（含 hold-out 相关字段）。核心循环 MUST 只通过配置与适配器理解工程，不得硬编码某一语言工具链为唯一路径。

#### Scenario: 加载合法配置

- **WHEN** 工程根目录存在合法 `rsi.yaml` 且适配器 `load` 成功
- **THEN** 系统得到可编辑/禁止路径集合与 Runner/Evaluator 入口，可进入迭代

#### Scenario: 缺少禁止路径中的评价器保护

- **WHEN** 配置未将评价脚本或 hold-out 数据列入 forbidden（或等价只读）集合
- **THEN** 适配器或校验步骤失败，拒绝开始迭代

### Requirement: ProjectAdapter 抽象

系统 SHALL 提供 `ProjectAdapter` 协议（或等价接口）：`load`、`editable_paths`、`forbidden_paths`、`baseline_ref`；可选 `detect_stack`。不同工程通过适配器插件接入，MUST NOT 要求目标仓库改用特定 Agent 运行时。

#### Scenario: 普通 Git 仓库接入

- **WHEN** 目标是仅含测试脚本的普通 Git 仓库且配置了评价命令
- **THEN** 默认或最小适配器可完成 load，无需安装第三方 Agent Harness

### Requirement: 冻结权重默认配方

默认 `rsi.yaml` 配方 SHALL 将进化对象限制为仓库文件与声明式 harness 配置；MUST NOT 将模型权重更新或 `run_ppo` 类训练步骤设为默认 Mutator。权重相关步骤若出现，MUST 标记为可选且走独立通道。

#### Scenario: 默认配置不含 RL Mutator

- **WHEN** 用户使用文档提供的 MVP 示例 `rsi.yaml`
- **THEN** 配置中的提案/变异步骤不包含权重训练入口作为默认路径
