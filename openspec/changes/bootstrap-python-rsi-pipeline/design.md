# Design

## Context

- 调研结论见 `docs/03-universal-pipeline-architecture.md`、`docs/07-prime-agent-and-similar.md`、`docs/blog/prime-agent-architecture.md`、`docs/blog/thirdparty-rsi-agents-source-review.md`。
- 本地只读对照（不提交）：`thirdparty/prime-agent`、`pi-continual-harness`、`dsh-continual-harness`（状态机）；`kamil-harness`、`continual-coder`、`OpenRsi`（门控/外环）。
- 仓库现状：仅有 `docs/`、规划与协作文件；**无** Python 管线实现。本设计供批准后实施，当前 change **不写** `src/` 业务代码。

## Goals / Non-Goals

**Goals:**

- 定义可落地的 Python 包边界与核心抽象，使任意「Git + 确定性评价命令」工程可接入。
- 明确阶段 0（人工补丁跑通隔离+评价+门控）与阶段 1（LLM Mutator + 预算 + hold-out）的增量。
- 把第三方源码中的可吸收点写成可核对的设计决策，而不是口号。

**Non-Goals:**

- 实现完整交互式编码 Agent（chat UI、subagent 产品化）。
- Fork prime-agent / Continual Harness 论文仓为默认运行时。
- MVP 内默认 Agentic RL / 权重更新。
- 把 `thirdparty/` 打进发行物或 Git 子模块。

## Decisions

### D1. Python 包结构（建议）

```text
src/simplersi/
  __init__.py
  config.py          # rsi.yaml 加载与校验
  adapter.py         # ProjectAdapter 协议与默认适配器
  workspace.py       # git worktree 后端
  runner.py          # 执行任务，产出轨迹
  evaluator.py       # 只读打分 → Scorecard
  gate.py            # 非补偿门控 + hold-out
  mutator.py         # 阶段0 ManualMutator；阶段1 LlmMutator
  archive.py         # 候选档案 / MAP-Elites 预留接口
  memory.py          # 可选教训记忆（外环）
  loop.py            # 核心循环编排
  models.py          # Patch / Scorecard / Trace 等数据结构
cli/ 或 python -m simplersi  # 批准后的 CLI
tests/               # 契约测试；用夹具仓库，不依赖 thirdparty 提交
examples/demo-repo/  # 最小可评价示例工程（批准后）
```

依赖方向：`loop` → 各端口；适配器与 worktree 后端可替换；**禁止**业务包 import `thirdparty/`。

### D2. 核心抽象（与 docs/03 对齐）

| 抽象 | 职责 |
| --- | --- |
| `ProjectAdapter` | 看见工程：可编辑/禁止路径、基线 ref |
| `Workspace` | spawn / apply_patch / promote / discard |
| `Runner` | 在 Workspace 跑任务，不打分 |
| `Evaluator` | 只读命令 → `Scorecard` |
| `Gate` | 多条件 AND；开发集 vs hold-out |
| `Mutator` | 产出 `Patch` + 假设 + 预算声明 |
| `Archive` | 记录接受/拒绝与多样性档案钩子 |
| `Memory` | 可选：跨轮教训（不可替代 Gate） |

### D3. `rsi.yaml` 约定（MVP 字段）

最小字段（名称可在实施时微调，但语义固定）：

- `editable` / `forbidden` 路径模式
- `baseline`（分支或 SHA）
- `run` / `evaluate` 命令（evaluate 必须确定性、可重复）
- `gate`：阈值、噪声带、硬性套件、`holdout` 命令或路径、编辑预算
- `mutator`：`manual` | `llm`（阶段 1），模型与提示模板路径；**无**默认 `rl` 键

校验：forbidden 必须覆盖评价脚本与 hold-out；缺 evaluate → 禁止自动接受。

### D4. 状态机借鉴（CRUD / plan-apply-rollback）

```mermaid
stateDiagram-v2
  [*] --> LoadConfig
  LoadConfig --> Plan: Mutator 提案
  Plan --> Validate: 预算/禁止路径/假设
  Validate --> Apply: 通过
  Validate --> Reject: 失败
  Apply --> RunEval
  RunEval --> Gate
  Gate --> Promote: accept
  Gate --> Discard: reject
  Promote --> Archive
  Discard --> Archive
  Archive --> [*]
```

吸收点：

- **prime-agent**：补充状态 CRUD、plan/apply/rollback、基座提示不可变、refinement history 思想 → SimpleRSI 映射为「对**允许路径内文件**的小步补丁 + Trace 历史」，**不是**嵌入 Rust Agent 会话。
- **pi-continual-harness**：结构化 delta、四类 kind、online `/refine`、测试友好 → 若未来支持「改 harness 声明文件」，用结构化补丁而非整页重写。
- **dsh-continual-harness**：fingerprint / rollback / 不可变 base id → Gate 前完整性检查与 Archive 回滚引用。

刻意不吸收：论文仓可改系统提示甚至权重；移植普遍**无 factory、无密封 hold-out**——SimpleRSI Gate 必须自建 hold-out，不假装移植已有。

Session vs global：阶段 0/1 以 **仓库 global 进化分支** 为主；会话级临时状态仅存在于 Workspace 生命周期，接受后才写入 global（与 PA session/global 分层同构，但载体是 git ref，不是 Agent 内存表）。

### D5. 门控 / 外环对照

| 对照 | 吸收 | 不吸收 |
| --- | --- | --- |
| kamil-harness `harness_evolve.py` | two-split / holdout、生产者不打分、worktree 上比 base/candidate | 未复现的 Claude Code 技能栈；不整文件拷贝 |
| continual-coder `refiner.py` | 轨迹 → 记忆 CRUD 作为 **Memory 外环** | 不把「只改 memory」当成完整 Gate |
| OpenRsi `rsiLoop.ts` | 改 scaffold + 私有复评的外环形状 | 不绑其基准求解产品形态 |

**最优路径**：确定性评价器（脚本/测试）是接受条件的事实来源；模型证据文本只能作日志，不能作唯一 Gate 输入。

### D6. 阶段划分

| 阶段 | 交付 | Mutator | 门控 |
| --- | --- | --- | --- |
| **0** | 包骨架、CLI 干跑、demo 仓库、worktree、只读 evaluate、接受/拒绝 | 仅人工 Patch | 开发集硬门槛；hold-out 命令可先手工跑通 |
| **1** | LLM Mutator、编辑预算强制、hold-out 自动纳入 Gate、失败回滚 | LLM 文件补丁 | 完整非补偿 Gate + hold-out |

阶段 0 验收：对 demo 仓库人工改一处逻辑 → worktree 跑测 → 分数变好则 accept，改测试文件则 reject。  
阶段 1 验收：同一 Gate 下 LLM 提案；超预算或 hold-out 退化必拒。

### D7. 测试策略（批准后）

- 单元：配置校验、预算统计、forbidden 匹配。
- 集成：临时 git 仓库 + worktree；**不**依赖 GitHub 上的 thirdparty。
- 契约：Gate 在「升分但改了测试」时必须红。

## Risks / Trade-offs

| 风险 | 缓解 |
| --- | --- |
| 用户期望「开箱即用的 PA 式 Agent」 | README/AGENTS 明确：管线而非 Agent OS；交互 Agent 另开 change |
| hold-out 配置困难 | 阶段 0 允许先声明 hold-out 命令并在文档给最小示例；无 hold-out 则禁止宣称 RSI lift |
| LLM 改文件不稳定 | 编辑预算 + 只读评价 + 拒绝无假设补丁 |
| 误提交 thirdparty | `.gitignore` + AGENTS 自查 + CI（批准后）拒绝该路径 |

## Open Questions

1. CLI 命名：`simplersi` vs `python -m simplersi`（实施时二选一，不影响规格语义）。
2. Archive 首版是否上 MAP-Elites，还是只做线性日志（建议阶段 0 线性，阶段 1 预留接口）。
3. hold-out 是独立命令还是 evaluate 的 profile 开关（规格要求语义分离，编码形状可选）。
