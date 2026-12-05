# Proposal

## Why

调研（`docs/01`–`07` 与博客）表明：业界已把「递归自我改进」下放到改 Harness / 仓库文件，但公开可装产品要么门控弱于密封 hold-out（如 prime-agent `/refine`），要么是不可当日常管线的研究框架。SimpleRSI 需要一条 **Python、可适配任意工程、冻结权重** 的自迭代管线：声明式配置 + 隔离执行 + 确定性门控。本 change 只交付 **OpenSpec 规划**，供用户检查；**批准前不写业务实现**。

## What Changes

- 新增能力规格：核心管线循环、`rsi.yaml`/适配器、Workspace 隔离、Evaluator+Gate、Mutator（含编辑预算与归因）。
- 设计文档约定 Python 包结构、状态机如何借鉴 prime-agent / pi-continual-harness / dsh-continual-harness，门控/外环如何对照 kamil-harness / continual-coder / OpenRsi，以及阶段 0 / 阶段 1 边界。
- 可执行 `tasks.md` 清单，全部标记为 **待用户批准后实施**。
- **不**引入 `src/` 业务代码、**不**把 `thirdparty/` 纳入交付、**不**将 RL / 权重更新设为默认 Mutator。

## Capabilities

### New Capabilities

- `core-pipeline-loop`：提案 → 隔离执行 → 评价 → 门控 → 接受/拒绝/回滚 的核心循环与阶段行为。
- `rsi-config-adapter`：声明式 `rsi.yaml` 与 `ProjectAdapter` 如何描述可改路径、运行与评价，且不绑死某一 Agent 框架。
- `workspace-isolation`：`git worktree`（或等价）隔离候选、失败丢弃、成功提升。
- `evaluator-gate`：只读 Evaluator、非补偿 Gate、开发集选择 vs 密封 hold-out。
- `mutator-budget`：Mutator 提案必须绑定 Trace / 假设 / 编辑预算；MVP 冻结权重。

### Modified Capabilities

- （无：仓库尚无 `openspec/specs/` 基线能力。）

## Impact

- 影响范围：仅 `openspec/` 规划与仓库协作文件（`AGENTS.md`、`README.md`、`.gitignore`）；实现阶段将新增 Python 包与测试，但**不在本 change 批准前落地**。
- 依赖假设：目标工程可提供确定性评价命令；本机有 `git`；可选 LLM API 仅用于阶段 1 Mutator。
- 参考吸收方式：
  - **状态机**：`thirdparty/prime-agent`（五元组 CRUD、plan/apply/rollback、基座不可变）、`pi-continual-harness` / `dsh-continual-harness`（四元组 online refine、结构化 delta）——吸收概念，**不 fork 为内核**。
  - **门控/外环**：`kamil-harness`（two-split / holdout 叙述）、`continual-coder`（trajectory→memory CRUD）、`OpenRsi`（scaffold + 私有复评）——对照设计 Gate / Archive / Memory，**不原样拷贝**。
- 风险：若用户需要「像 prime-agent 一样的交互式 Agent 产品」而非「工程管线」，本规划范围需另开 change；本提案明确不做完整 Agent OS。
