# SimpleRSI — Agent 指南

面向在本仓库工作的人与编码 Agent。简体中文。行为变更以 OpenSpec 为准，不要另建 `plan/`。

## 1. 项目定位与目录边界

SimpleRSI 要做一条 **Python** 实现的通用自迭代 RSI 管线：给任意「可运行、可用确定性脚本打分」的工程接上提案 → 隔离执行 → 门控 → 合并/回滚。进化对象是**仓库文件与声明式配置**，MVP **冻结模型权重**。

| 路径 | 角色 |
| --- | --- |
| `openspec/` | **唯一活动计划**。`openspec/specs/` 是归档后的行为基线；进行中的变更在 `openspec/changes/<id>/`。 |
| `docs/` | 调研与博客（`01`–`08`、`blog/`）。可进 Git；`08` 是实现后的使用文档，**不是**实施任务清单。 |
| `thirdparty/` | 本地只读对照源码（prime-agent、pi-continual-harness 等）。**禁止修改、禁止提交**（见 `.gitignore`）。 |
| `src/` / `tests/` / `pyproject.toml` | 阶段 0/1 实现（`bootstrap-python-rsi-pipeline` 已实施）。行为变更仍须先走 OpenSpec。 |
| `AGENTS.md` / `README.md` | 协作约定与诚实现状说明。 |

参考调研：`docs/03-universal-pipeline-architecture.md`、`docs/07-prime-agent-and-similar.md`、`docs/blog/prime-agent-architecture.md`、`docs/blog/thirdparty-rsi-agents-source-review.md`。

## 2. 架构硬约束

1. **MVP 冻结权重**：默认 Mutator 是补丁 / LLM 改文件，不是 `run_ppo` / Agentic RL。权重训练若出现，必须是可选插件且走独立数据与门控通道。
2. **薄核心 + 适配器**：核心只认识 `ProjectAdapter` / `Workspace` / `Runner` / `Evaluator` / `Gate` / `Mutator` / `Archive` / `Memory` 与 `rsi.yaml`；不绑死某一 Agent 框架或语言。
3. **Worktree 隔离**：候选在 `git worktree`（或等价隔离）中应用；失败丢弃，成功才可提升。
4. **Evaluator 与 hold-out 对 Mutator 只读**：禁止改评估脚本、禁止硬编码测试答案、禁止把 hold-out 泄露进提案上下文。Gate 只可更严，不可配置成「可改测试」。
5. **非补偿 Gate + hold-out**：日常选择用训练/开发集；密封 hold-out 用于 milestone / 对外指标与回滚判据。模型自评不能代替确定性评价器。
6. **Mutator 可归因**：每次提案必须绑定 Trace ID、假设、编辑预算；超预算或无假设直接拒绝。
7. **不要 fork prime-agent 当内核**：`thirdparty/prime-agent` 与 pi/dsh 移植是状态机参考；kamil-harness / continual-coder / OpenRsi 是门控与外环对照。SimpleRSI 自建 Python 管线。

## 3. 计划与变更（OpenSpec）

新功能、重构或行为变化一律走 OpenSpec（`proposal → specs → design → tasks`），不新建 `plan/`。`openspec/specs/<capability>/spec.md` 是现状基线（首次落地前可能为空），先查再动手。

本机 CLI：`openspec` **2.2.0**（`~/.local/bin/openspec`）。根配置：`openspec/config.yaml`，schema `spec-driven`。产物用**简体中文**；change-id 用 **kebab-case**（动词开头）；OpenSpec 结构标题与 `SHALL` / `MUST` 保留英文。

### 3.1 初始化与环境

```bash
openspec --version
# 未安装：curl -fsSL https://openspec.dev/cli/install.sh | sh
# 本仓库已 init 后勿重复破坏；其他工具接入用 openspec update
openspec context --json   # 必须指向本仓库；失败则停止写入
```

### 3.2 创建变更（提案阶段只写 openspec/）

```bash
openspec new change <change-id> --description "…" --goal "…"
openspec status --change <change-id> --json
openspec instructions <artifact> --change <change-id> --json   # proposal | specs | design | tasks
```

按依赖顺序写入：`proposal.md` → `specs/<capability>/spec.md` → `design.md` → `tasks.md`。写每个文件前重读其依赖。  
行为设计 **不得** 在 `.openspec.yaml` 设 `skip_specs: true`。纯重构 / 工具 / 文档且无行为变化时才可 `skip_specs: true`，且不要为凑校验编造需求。

每个 Requirement 至少含一个 `#### Scenario:`；delta 使用 `## ADDED Requirements` / `## MODIFIED Requirements` 等 OpenSpec 语法。

### 3.3 校验与实施边界

```bash
openspec validate <change-id> --strict
openspec validate --all --strict
openspec status --change <change-id> --json
```

**`validate --strict` 通过 ≠ 已批准实施**。用户要求先检查 OpenSpec 时，Agent 停在提案阶段：可以改规划文件，**不得**开始实现 `src/` 业务管线、不得安装大套运行时依赖、不得改 `thirdparty/`。

### 3.4 批准后实施与归档

用户明确批准后，按 `tasks.md` 实施；完成后：

```bash
openspec archive <change-id>
```

delta 合入 `openspec/specs/`。

首个 change `openspec/changes/bootstrap-python-rsi-pipeline/` **已获批准并实施**（阶段 0 + 阶段 1），归档由用户确认验收后执行。

## 4. 提交前自查

1. `openspec validate <相关 change> --strict`（有活动 change 时）通过，或确认本次提交不含行为计划改动。
2. 若已有测试：相关测试通过；本次若仅规划，不要求虚构测试绿。
3. `git status`：**确认 `thirdparty/` 未进入暂存**；无密钥 / `.env` / `.venv`。
4. 本仓库 local `user.email` / `user.name` 按项目约定设置；**禁止改全局 git email**。
5. 不把「模型说通过了」当成 Gate；有评价器则以脚本结果为准。

## 5. 明确不做（首期）

- 把 Continual Harness 论文实现或 prime-agent Rust 内核整仓 fork 成默认运行时。
- 默认闭环里更新模型权重（Agent Lightning / prime-rl / verifiers 仅作后续可选旁路）。
- 提交或修改 `thirdparty/` 克隆。
- 在用户批准 OpenSpec 之前写 Python 管线实现代码。
