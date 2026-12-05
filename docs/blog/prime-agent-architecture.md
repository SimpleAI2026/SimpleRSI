# Prime Agent 架构与实现深读

> 分析对象：[`https://github.com/PrimeIntellect-ai/prime-agent`](https://github.com/PrimeIntellect-ai/prime-agent)  
> 本地对照：`thirdparty/prime-agent`（SimpleRSI 仓库内克隆）  
> 快照：分支 `main`，commit `5efc589ffbd7b0017685b657059c321b304a5500`（2026-12-04 17:03 +0100，合 Asia/Shanghai 2026-12-05 00:03），附标签 `nightly`  
> 版本声明：`Cargo.toml` workspace `version = "0.10.7"`；最近稳定标签 `v0.10.7`（`e955fba080…`，2026-12-01）。HEAD 比该标签超前 **44** 个 commit，因此下文按「0.10.7 线 + main/nightly 快照」描述，不以营销页为准。  
> 官方设计文：[Prime Agent 博客](https://www.primeintellect.ai/blog/prime-agent)（2026-08-05）、[arXiv:2608.23552](https://arxiv.org/abs/2608.23552)、Continual Harness [arXiv:2605.09998](https://arxiv.org/abs/2605.09998)  
> 撰写日期：2026-12-05（Asia/Shanghai）

本文基于克隆下来的源码、`README.md`、`AGENTS.md`、`CHANGELOG.md` 与官方安装脚本核对。它是可独立阅读的技术笔记；更短的调研定位见 [`docs/07-prime-agent-and-similar.md`](../07-prime-agent-and-similar.md)。

---

## 1. 它是什么（以及不是什么）

Prime Agent 是 **开源、MIT 许可的编码与长程研究 Agent**：用持久 Python REPL（官方称 Recursive Language Model / RLM）做程序化工具调用与子 Agent，用 **Continual Harness** 把轨迹里的教训沉淀成可 CRUD 的补充脚手架。自我改进发生在 harness 层，**不在这条闭环里更新模型权重**。

两件事要先划清边界：

| 东西 | 位置 | 改什么 |
| --- | --- | --- |
| Prime Agent `/refine` | 本仓库 `crates/pa-core/src/refinement/` | 补充 prompt / memory / skill / subagent / **factory**；基座系统提示不可变 |
| [verifiers](https://github.com/PrimeIntellect-ai/verifiers) / [prime-rl](https://github.com/PrimeIntellect-ai/prime-rl) | 同组织其它仓库（README 相关链接） | RL 环境与 Agentic RL 训练。**不是** `/refine` 的实现 |

因此：说它是 **冻结权重的 RSI / Continual Harness 编码 Agent** 成立；说它是 PPO/GRPO 训练器不成立。它也不是 SimpleRSI 那种「任意工程 + 密封 hold-out + worktree 合并」的通用管线内核——后文会说明门控差在哪里。

---

## 2. 仓库形态与模块划分

当前主干是 **Rust workspace**（早期 TypeScript 发行说明仍挂在 `v0.9.8` 路径的 CHANGELOG 链接里）。顶层大致是：

```text
prime-agent/
├── crates/                 # Rust 实现
│   ├── pa-cli/             # 组合根：prime-agent 二进制
│   ├── pa-daemon/          # 守护进程：每会话一个 worker
│   ├── pa-tui/             # 终端 UI（只吃 wire types）
│   ├── pa-core/            # 会话引擎：kernel / skills / refine / autonomous …
│   ├── pa-agent/           # 与 provider 无关的 agent loop
│   ├── pa-ai/ · pa-models/ # 模型与流式传输 / 目录
│   ├── pa-factory/         # factory 状态机格式
│   ├── pa-types/           # 共享线协议与领域类型
│   └── pa-telemetry/ · pa-perf/
├── prime-agent-runtime/    # Python/IPython 运行时（RLM kernel）
├── skills/                 # 捆绑技能
├── install-rust.sh         # 官方一键安装脚本源（发布为 install.sh）
└── AGENTS.md               # 给贡献者/Agent 的架构契约（极有用）
```

`AGENTS.md` 把 crate 职责写死成单向依赖：`pa-cli` 只做装配，不含业务；`pa-tui` 不链接会话引擎；会话持久化是 append-only JSONL，布局与 `~/.prime/agent/sessions` 一致；daemon 是 **supervisor**，每个活跃会话一个 worker 进程，可崩溃恢复后重连。

模型可见的工具面（同文件「Surface contract」）是固定的：

- 工具：`bash`、`edit`、`python_repl`（内部还有 `rename`、`stdout`）
- REPL 内 RLM API：`rlm.spawn` / `find_models` / `collect` / `list_subagents` / …、`rlm.harness` CRUD、`agent_message.send`、`compact`、`goal`、`refine`、`attach_image` 等
- 系统提示：分层静态层 + 动态尾；**harness digest 单独作为 `[harness-digest]` 用户消息**，不塞进不可变基座层

### 2.1 运行时总图

```mermaid
flowchart TB
  User[用户 / A2A 客户端] --> CLI[pa-cli<br/>prime-agent]
  CLI --> TUI[pa-tui]
  CLI --> Daemon[pa-daemon supervisor]
  Daemon --> Worker[session worker]
  Worker --> Core[pa-core session engine]
  Core --> AgentLoop[pa-agent loop]
  Core --> Kernel[IPython / RLM kernel<br/>prime-agent-runtime]
  Core --> Harness[Continual Harness<br/>refinement/]
  Core --> Auto[autonomous gates]
  AgentLoop --> Providers[pa-ai / pa-models]
  Kernel --> Tools["bash / edit / python_repl<br/>rlm.* / refine"]
  Harness --> DiskLocal["session/.../harness/<br/>refinement_history.jsonl"]
  Harness --> DiskGlobal["agent_dir/harness/"]
  Worker --> SessionStore["~/.prime/agent/sessions<br/>append-only JSONL"]
```

---

## 3. Continual Harness：改什么、存在哪

### 3.1 五种可编辑条目

源码常量（`crates/pa-core/src/refinement/mod.rs`）：

```rust
pub const REFINEMENT_KINDS: [&str; 5] =
    ["prompt", "memory", "skill", "subagent", "factory"];
pub const HARNESS_STATE_DIR_NAME: &str = "harness";
pub const REFINEMENT_HISTORY_FILE_NAME: &str = "refinement_history.jsonl";
```

对应 `RefinementKind` 枚举与 CRUD 动作 `Create | Update | Delete`，以及作用域 `HarnessScope::{Local, Global}`。

和官方博客公式 \(H=(\rho,G,K,M)\) 相比：**当前实现多了 `factory`**（声明式状态机工作流，规格在 `arguments.machine`；`pa-factory` crate 负责加载/校验/编译）。TUI 里 `/refine` 的描述文案仍写「prompt notes, skills, subagents, and memory」，读源码时以五种 kind 为准。

路径辅助函数：

- 全局：`agent_dir/harness/`（`get_global_harness_state_dir`）
- 本地：会话产物目录下的 `harness/`（`get_local_harness_state_dir`）
- 历史：`harness/refinement_history.jsonl`

### 3.2 基座系统提示不可变

`/refine` 的规划器系统提示（`REFINEMENT_SYSTEM_PROMPT`，`planner.rs`）明确写：

- `prompt` 只允许 **supplemental prompt notes**
- **The base system prompt is immutable and MUST NOT be rewritten**

这和 Continual Harness 论文参考实现（`sethkarten/continual-harness` 可重写系统提示 \(p\)）是产品化上的关键差异：Prime Agent 把「宪法」锁死，只进化四周的补充层。

`AGENTS.md` 进一步规定：系统提示分层组装；harness digest 是单独的用户消息块，由 fingerprint 决定是否在冷边界重投递（见 `session_engine/harness_digest` 与 `refinement/ranking.rs` 的 digest fingerprint）。

---

## 4. `/refine` 闭环：实现方案

### 4.1 入口

用户面：

- 会话 slash：`/refine`（`SlashCommandExecution::Session`，定义在 `crates/pa-types/src/slash_commands.rs`）
- Daemon 线协议：`DaemonCommand::Refine { instructions, rollback_id, global, … }`（`pa-types/src/daemon/command.rs`）
- REPL：Agent 可调用 `refine`（`AGENTS.md` Surface contract）

会话级 slash 四件套是：`compact`、`refine`、`goal`、`autonomous`（`SESSION_SLASH_COMMAND_NAMES`）。

### 4.2 控制流

```mermaid
sequenceDiagram
  participant U as 用户/Agent
  participant SE as session engine
  participant P as refinement planner
  participant E as refinement executor
  participant FS as harness 目录

  U->>SE: /refine 或 refine.run(instructions)
  SE->>P: 后台规划（读轨迹 + harness 概览）
  Note over P: 产出最小 CRUD<br/>禁止改基座提示<br/>scope=local|global
  P-->>SE: proposal
  SE->>FS: 应用前重读 harness 状态
  SE->>E: apply（回合边界）
  E->>FS: 写条目 + append refinement_history.jsonl
  SE-->>U: 更新后的 harness digest
  U->>SE: /refine rollback（rollback_id）
  SE->>E: 按历史回滚
```

实现落点：

| 步骤 | 源码 | 行为 |
| --- | --- | --- |
| 规划 / 校验 / 应用 API | `refinement/planner.rs` | 解析提案、校验编辑、应用与回滚逻辑的主战场；模块注释写明 *proposal parsing, edit validation, application, and rollback* |
| 执行与历史 | `refinement/executor.rs` | 写入、历史、回滚辅助 |
| 状态模型 | `refinement/mod.rs` | `HarnessEntry`（id/kind/title/content/path/scope/reference/arguments/version…）、`HarnessRefinementEvent`（trigger/changes/evidence/outcome） |
| 检索排序 | `refinement/ranking.rs` | harness 查询打分、digest 渲染与 fingerprint |

官方博客与 CHANGELOG 一致的工程细节：

1. **Plan / Apply 分离**：规划是 LLM 调用，后台跑；应用快，写盘并在回合边界重建 prompt。
2. **应用前重读**：避免规划期间并发写入被覆盖。
3. **默认 Local**：session 级教训；Global 必须显式请求，且应为可跨 session 复用的稳定内容。
4. **Skill 创建/更新**要求带 `reference: {"type":"python", …}` 与 `arguments`（规划器提示约束）；README 还强调 `/refine` **不能替代**打包并审查新的可执行技能。
5. **回滚**：历史在 `refinement_history.jsonl`；daemon `Refine` 带 `rollback_id`。

### 4.3 门控：诚实对照

`/refine` **有**：

- 结构与策略校验（不可变基座、scope、skill reference、factory 由 kernel/`rlm.factory` 校验）
- 版本号与可回滚历史
- 「evidence / expected outcome」字段（由规划模型根据轨迹填写）

`/refine` **没有**（不要和 RRSI / RSIBench 混谈）：

- 独立、对 Mutator 只读的 Evaluator
- 密封 hold-out / RSI lift 作为接受条件
- 泄漏审查、编辑预算退火那一套非补偿门

自治模式另有 **用户定义的 shell quality gate**（下一节），那是任务执行门，不是 harness 合并门。

---

## 5. `/autonomous` 与「隔离」

`crates/pa-core/src/autonomous/`：

- `gates.rs`：每回合后跑用户配置的 shell 命令；失败可重试；用 **git worktree 快照** 避免工作区未变时反复跑失败门。快照采集故意关掉一批 git hook/外部 diff 路径，但仍注明 `.gitattributes` clean filter 等残余风险。
- CLI 可传入 gates / retries / timeout / max turns / tokens 等（`pa-cli/src/args.rs` 的 `AutonomousConfig`、`AutonomousGates`）。
- Slash：`/autonomous [status|off|on … --gate <command>]`。

README 警告（必须写进任何「能不能当沙盒」的讨论）：

> Prime Agent executes model-generated Python and project commands with your user permissions. … **not** a security sandbox.

`AGENTS.md` 的可靠性模型是 **进程级监督与会话磁盘恢复**，不是威胁模型隔离。实践建议与官方一致：用可丢弃 clone / 干净 worktree；不信任的代码放到外部沙盒。

---

## 6. 具体功能清单（以源码/README 为准）

### 6.1 CLI 顶层（`command_registry.rs`）

安装后的 `prime-agent` 除默认进入 TUI 外，还注册了例如：

| 命令 | 用途（registry 描述） |
| --- | --- |
| `agents` / `list` / `sessions` | 浏览会话 |
| `attach` | 重连 |
| `stop` / `rename` / `send` | 会话控制 |
| `schedule`（list/add/cancel） | 定时进入会话 |
| `status` / `doctor` / `incident` / `shutdown` | 运行状况与关停 |
| `mcp`（add/list/get/remove） | 用户 MCP |
| `package`（install/remove/list/update） | 能力包（skills/prompts/themes） |
| `update` | 更新 |
| `model list` | 模型 |
| `session export` | 导出 |
| `config` | 配置 |
| `factory`（list/validate/compile/convert/import/export） | 状态机工作流 |
| `prompt` | 导出组装后的系统提示分层 |
| `skills` | 技能相关 |
| `telemetry` | 遥测 |

README 还写了 `--mode a2a`：按 Agent2Agent 1.0 提供服务（默认 `127.0.0.1:7800`，需 Bearer token；`PRIME_AGENT_A2A_TOKEN` 或 `--a2a-clients` 文件）。`args.rs` 里 `Mode` 枚举为：`text | json | rpc | acp | a2a | daemon`。

### 6.2 会话内 Builtin Slash（41 个）

完整表在 `pa-types/src/slash_commands.rs` 的 `CANONICAL_BUILTIN_SLASH_COMMANDS`。与自我改进/长程工作最相关的是：

| 命令 | 执行侧 | 说明 |
| --- | --- | --- |
| `/refine` | Session | Continual Harness  refinement |
| `/compact` | Session | 压缩上下文 |
| `/goal` | Session | 持久目标（pause/resume/clear） |
| `/autonomous` | Session | 预算 + 可选 `--gate` |
| `/heartbeat` · `/heartbeats` | Client | 周期拉回会话 |
| `/factory` | Client | machines 页 / opt-in |
| `/login` · `/logout` | Client | 鉴权 |
| `/model` · `/effort` · `/tier` | Client | 模型与推理档 |
| `/tree` · `/fork` · `/clone` | Client | 会话树与分支 |
| `/system-prompt` | Client | 查看真实系统提示 |
| `/mcp` · `/plugins` · `/traces` | Client | 集成与轨迹 |
| `/update` · `/nightly` | Client | 更新通道 |

其余如 `/settings`、`/export`、`/btw`、`/quit` 等见源码表，此处不重复抄写。

### 6.3 长程能力（产品叙述 ∩ 源码）

README「Built for Long-Running Work」与实现对应关系：

- Continual Harness + `/refine` → `refinement/`
- Agent-to-agent → `agent_message` / daemon roster
- Daemon 连续性 → `pa-daemon` supervisor + JSONL sessions
- Heartbeats / schedules → slash + `cron/` + CLI `schedule`
- Persistent goals → `goals.rs` / `goal_driver`
- Autonomous + quality gates → `autonomous/`

---

## 7. 如何安装（macOS）

依据官方 README 与仓库内 `install-rust.sh`（发布通道上的 `install.sh` 同源）。用户环境：macOS。

### 7.1 推荐：一键安装稳定通道

```bash
curl -fsSL https://app.primeintellect.ai/prime-agent/install.sh | sh
```

脚本要点（读 `install-rust.sh` 注释与逻辑，而非臆造）：

1. 用 `uname -s` / `uname -m` 选择已发布的 Rust 构建；没有对应资产则失败退出。
2. 读发布通道的 `latest.json`（稳定）或 beta 指针，下载 tarball，并用 `SHA256SUMS` 校验。
3. 载荷默认落在 `${XDG_DATA_HOME:-~/.local/share}/prime-agent`，启动器在 `~/.local/bin/prime-agent`。
4. 依赖 **uv** 做 Python 运行时相关准备；默认找 `PATH` 或 `~/.local/bin/uv`（可用 `PRIME_AGENT_UV_BIN_DIR` 覆盖）。
5. 会接管旧 TypeScript/`prime-agent-rust` 布局，并在替换前尽量干净停止旧 daemon（注释写明顺序，避免机器上短暂没有可用的 `prime-agent`）。
6. 更新入口：`prime-agent update` 与 TUI `/update` 会再跑同一安装脚本。

Windows 另有 `install.ps1`；本机是 macOS，走上面的 `install.sh` 即可。

### 7.2 最小可跑通流程（README）

```bash
cd /path/to/your/project   # 建议可丢弃的 clone / 干净 worktree
prime-agent
# 首次进入后：
/login                     # 选订阅或 API key provider
```

常用运维命令（README）：

```bash
prime-agent agents
prime-agent attach <agent>
prime-agent --resume [path|id]
prime-agent status
prime-agent doctor [--fix]
prime-agent update [--force]
prime-agent shutdown [--force]
```

### 7.3 从本仓库源码构建（开发者路径）

SimpleRSI 已把源码放在 `thirdparty/prime-agent`。若要从源码编译，需要本机 Rust 工具链，并遵循仓库 `Makefile` / `CONTRIBUTING.md`（本文不把未在 README 写明的私货步骤写成「官方安装」）。对大多数使用者，官方二进制安装更短、也带校验和。

### 7.4 与「克隆到 thirdparty」的关系

- **跑产品**：用 `install.sh` 装到 `~/.local/...`。
- **读架构 / 给 SimpleRSI 对照**：用 `thirdparty/prime-agent` 这份 git 工作树即可，不必也不应该把产品装进仓库目录。

---

## 8. 实际应用场景

### 8.1 适合

1. **长期编码会话里沉淀脚手架**  
   例：连续几天改同一服务。偶发 flaky 测试、固定排查步骤、子 Agent 分工，用 `/refine` 写成 memory / skill note / subagent spec；第二天新会话若提升为 global，可复用。基座行为不变，补充层可回滚。

2. **长程评测或自治任务的运行时**  
   例：overnight 跑一组基准或 Factorio 类长期目标。用 `/goal` + `/autonomous --gate 'make test'`（或项目真实检查命令）限制「乱结束」；daemon 断线可 `attach`。论文中的数字（如 ARC-AGI-3 等）是作者报告，**本仓库克隆分析未复现**，引用时请标明出处。

3. **研究「在线 harness 进化」的对照实现**  
   例：对比 Continual Harness 论文仓（可改系统提示、可选改权重）与 Prime Agent（锁基座、产品化编码 Agent）。读 `refinement/` + `AGENTS.md` 比只读博客更准。

### 8.2 不适合

1. **当 SimpleRSI / RRSI 式通用管线内核**  
   没有密封 hold-out、没有对 Mutator 只读的独立评分器；不能把 `/refine` 的「evidence」当成 Gate 通过证明。

2. **无人值守地自动合并「自我改进」到生产规则**  
   默认应审阅 harness diff；全局作用域尤其危险。

3. **当安全沙盒或多租户隔离层**  
   官方已写明：用户权限执行模型代码。需要隔离时用外部容器/虚拟机/权限边界。

4. **指望它在闭环内把基座模型训强**  
   那是 `prime-rl` / `verifiers` 或其它 RL 栈的事。

---

## 9. 对 SimpleRSI 的启示

可直接借鉴的机制（落到 `rsi.yaml` / Mutator / Memory 设计）：

1. **类型化 harness 状态**：规则（prompt notes）/ 事实（memory）/ 程序（skill）/ 协作（subagent）/ 工作流（factory），CRUD 而不是整页重写。
2. **不可变基座 + 可进化补充层**。
3. **Plan/Apply 分离、应用前重读、jsonl 历史与按 id 回滚**。
4. **默认 local、显式 global**。
5. **自治执行的用户 shell gate + worktree 快照**——作为 Runner 侧可选能力，不代替评估门控。

不要照搬：

- 用 LLM 自写 evidence 代替独立 Evaluator + hold-out。
- Fork 整个 `pa-daemon`/`pa-tui` 当 SimpleRSI 内核。
- 把「生命周期隔离」写成安全边界。

定位一句话：**Prime Agent = 可参考的完整自我改进编码 Agent + 可拆的 Continual Harness 模块；SimpleRSI = 带确定性 Gate 的通用工程适配管线。** 二者互补，不要互相替换。

---

## 10. 与既有调研文档（07）的差异备忘

对照 `docs/07-prime-agent-and-similar.md` 与本次克隆：

| 点 | 07 文档 | 本次源码快照 |
| --- | --- | --- |
| 版本 | 写稳定版 0.10.7，并提到 `v0.10.8-beta.*` 标签 | `Cargo.toml` 仍是 **0.10.7**；HEAD 为 **`nightly` 标签**，比 `v0.10.7` 超前 44 commit |
| factory | 07 已写到五种 kind | 再次确认：常量与枚举含 `factory`；slash 文案未写 factory |
| 会话路径 | 07 偏产品叙述 | `AGENTS.md` 明确 `~/.prime/agent/sessions` JSONL |
| 工具面 | 07 略写 | `AGENTS.md` 固定为 `bash`/`edit`/`python_repl` |
| 安装落点 | 07 写一键脚本 | 脚本确认：`~/.local/bin/prime-agent` + `~/.local/share/prime-agent` + SHA256 |

若 07 需要跟进版本漂移，应以 `thirdparty/prime-agent` 的 `git describe` / `Cargo.toml` 为准做小补丁，而不是改故事线。

---

## 参考路径速查

| 主题 | 路径 |
| --- | --- |
| Crate 契约 | `AGENTS.md` |
| Harness 状态与历史 | `crates/pa-core/src/refinement/mod.rs` |
| Refine 规划/应用 | `crates/pa-core/src/refinement/planner.rs`、`executor.rs` |
| Autonomous gates | `crates/pa-core/src/autonomous/gates.rs` |
| Slash 表 | `crates/pa-types/src/slash_commands.rs` |
| CLI 子命令 | `crates/pa-cli/src/command_registry.rs`、`args.rs` |
| 安装 | `install-rust.sh`；远端 `https://app.primeintellect.ai/prime-agent/install.sh` |
| 引擎职责说明 | `crates/pa-core/README.md` |

