# 07 Prime Agent 拆解，以及 GitHub 上还有没有类似的 RSI Agent

增补核实日期：2026-12-04（Asia/Shanghai）。  
问题：[`PrimeIntellect-ai/prime-agent`](https://github.com/PrimeIntellect-ai/prime-agent) 是不是 RSI Agent；它改什么、闭环怎么走；GitHub 上还有没有同类开源项目。

本文只收录已核实到公开仓库或文档的项目。已在 01–06 长篇讨论过的 RRSI、Harness²、OpenRSI（FrontisAI）、OpenEvolve、DGM、Meta-Harness、GEPA、ARSI、Proteus、Gear、autoharness、Letta、cedricziel/assistant、OpenGriffin、Agent Lightning、Reef、[`acosmi/RSIAgent`](https://github.com/acosmi/RSIAgent) 等，只在对照表里点明关系，不当成「全新发现」。

## 1. 仓库核实

| 项 | 核实结果 |
| --- | --- |
| 仓库 | [https://github.com/PrimeIntellect-ai/prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) HTTP 200 |
| 定位（README / 论文标题） | *A Self-Improving RLM Harness*；页面描述：*A self-improving RLM agent for coding workflows and long-running autonomous tasks.* |
| License | [MIT](https://github.com/PrimeIntellect-ai/prime-agent/blob/main/LICENSE)（文件开头 *The MIT License (MIT)*，版权 2025–2026 Prime Intellect Ltd.；[`Cargo.toml`](https://github.com/PrimeIntellect-ai/prime-agent/blob/main/Cargo.toml) 也写 `license = "MIT"`） |
| 创建时间 | 2026-05-08 09:42（Asia/Shanghai；GitHub `createdAt` 为 2026-05-08T01:42:41Z） |
| 2026-12-04 晚间快照 | **23015 star / 2541 fork** / 86 watcher（来自仓库 HTML 嵌入字段，会变） |
| 版本 | 工作区 `Cargo.toml` 为 **0.10.7**；[`CHANGELOG.md`](https://github.com/PrimeIntellect-ai/prime-agent/blob/main/CHANGELOG.md) 最新稳定条目是 `[0.10.7] - 2026-12-01`。标签另有预发布 `v0.10.8-beta.2` 等。CHANGELOG 写明更早的 TypeScript 发行说明在 [`v0.9.8` 路径](https://github.com/PrimeIntellect-ai/prime-agent/blob/v0.9.8/packages/coding-agent/CHANGELOG.md)，当前主干已是 Rust workspace。 |
| 安装 | 官方一键脚本：[install.sh](https://app.primeintellect.ai/prime-agent/install.sh) / Windows [install.ps1](https://app.primeintellect.ai/prime-agent/install.ps1)。本地进入项目目录后运行 `prime-agent`。 |
| 独立文档站 | **没有**单独的 docs 站点。README 的 Documentation 锚到安装节。仓库 `docs/` 目前是运维/集成札记（如 `daily-stats.md`、MCP 说明），不是用户手册。设计说明主要靠官方博客与论文。 |
| 官方博客 | [Prime Agent: A self-improving RLM agent](https://www.primeintellect.ai/blog/prime-agent) HTTP 200，页面标注 **AUG 5TH, 2026** / `2026-08-05`。RLM 抽象另见 [Recursive Language Model 博文](https://www.primeintellect.ai/blog/rlm)（HTTP 200）。 |
| 论文 | [arXiv:2608.23552](https://arxiv.org/abs/2608.23552) *Prime Agent: A Self-Improving RLM Harness*（Atom：published 2026-08-24T17:54:19Z，合 2026-08-25 01:54 Asia/Shanghai；技术报告，16 页）。作者含 Seth Karten 等。 |
| 相关论文 | Continual Harness 方法文 [arXiv:2605.09998](https://arxiv.org/abs/2605.09998) *Continual Harness: Online Adaptation for Self-Improving Foundation Agents*（published 2026-05-11T05:21:33Z，合 2026-05-11 13:21 Asia/Shanghai）。参考实现见 [sethkarten/continual-harness](https://github.com/sethkarten/continual-harness)。 |
| 同组织训练栈（不是本 Agent 主循环） | [PrimeIntellect-ai/verifiers](https://github.com/PrimeIntellect-ai/verifiers)（HTTP 200，快照约 4828 star，*RL environments + evals*）、[PrimeIntellect-ai/prime-rl](https://github.com/PrimeIntellect-ai/prime-rl)（HTTP 200，快照约 2290 star，*Agentic RL Training at Scale*）。README 把它们列为相关链接。 |

核心源码结构（`main` 目录树，已核对）：

- Rust workspace：`crates/pa-core`（会话引擎：RLM kernel、skills、system prompt、compaction、**harness refinement**、autonomous quality gates）、`pa-agent`、`pa-daemon`、`pa-tui`、`pa-cli`、`pa-factory`、`pa-ai`、`pa-models` 等。
- `prime-agent-runtime/`：Python/IPython 运行时。
- 自改进实现入口：[`crates/pa-core/src/refinement/`](https://github.com/PrimeIntellect-ai/prime-agent/tree/main/crates/pa-core/src/refinement)（`mod.rs` / `planner.rs` / `executor.rs` / `ranking.rs`）。
- 自治模式门控：[`crates/pa-core/src/autonomous/`](https://github.com/PrimeIntellect-ai/prime-agent/tree/main/crates/pa-core/src/autonomous)（`gates.rs` / `driver.rs`）。

## 2. 它是不是 RSI Agent？

**是，但要按「冻结权重、在线改进自身 Harness」来理解，不要把它说成改模型权重的 RL，也不要把它说成 RRSI 那种带密封 hold-out 的研究管线。**

判断依据不是仓库营销词，而是机制：

- 官方与论文明确把自我改进写成：把执行轨迹变成**持久、可版本化的 harness 状态**，从而改变后续行为，**模型权重保持固定**。论文还说，轨迹以后可以拿去训练下一代模型——那是后路，不是 `/refine` 本身。
- 它改的是自身（及可声明的全局）补充脚手架，不是把基座系统提示整篇重写，也不是在这条闭环里跑 PPO/GRPO。
- 它是可安装的编码/研究 **Agent 产品**，同时也是长程评测的运行时；不是「给任意工程接 `rsi.yaml`」的通用管线。

和 06 原先「没有可装起来的完整个人 RSI Agent」的表述需要校正：Prime Agent 正是目前公开生态里**最接近「可运行的自我改进编码/研究 Agent」**的产品。校正见第 8 节与 [06](./06-personal-rsi-agents.md)，但它的 `/refine` **仍不是**第 02 篇那种非补偿、密封 hold-out 门控。

## 3. 它改什么

Continual Harness 把可编辑状态形式化成 \(H=(\rho, G, K, M)\)：补充提示（prompt notes）、子 Agent 规格、技能、记忆。博客与论文主要讲这四类。当前源码还多了一类 **`factory`**（声明式状态机工作流，存在 `arguments.machine` / 旧的 DAG 糖），`REFINEMENT_KINDS` 为 `prompt | memory | skill | subagent | factory`。

明确**不改**或单独处理的部分：

| 对象 | 行为 |
| --- | --- |
| 补充 prompt / memory / skill 描述 / subagent spec / factory | `/refine` 或 `rlm.harness.create_*` / `update_*` / `delete_*` 做小步 CRUD。默认写**当前 session 本地**；全局条目必须显式请求，且应是可跨 session 复用的稳定教训。 |
| 基座系统提示 | **不可变**。规划器系统提示写明 *The base system prompt is immutable and MUST NOT be rewritten.* `/refine` 只改四周的补充层。 |
| 可执行 Skill | Python 技能可从用户配置导入 kernel；仓库内 Markdown 技能只提供说明、不自动执行代码。README 强调：`/refine` **不能替代**打包并人工审查新的可执行技能。源码要求 skill 的 create/update 必须带 `reference: {"type":"python", ...}` 与 `arguments`。 |
| 模型权重 | 本闭环不更新。同组织的 `verifiers` / `prime-rl` 是另一条 Agentic RL 训练栈，不要和 `/refine` 混为一谈。 |

## 4. 自反馈闭环怎么走

主路径是轨迹 → 提案 → 校验 → 在回合边界应用 → 记录与回滚。

1. **收集轨迹**：会话本身就是证据源。规划器读当前轨迹（尝试过什么、发生了什么）以及 harness 概览。
2. **提出修改**：用户或 Agent 调 `/refine`，或 Agent 直接 `await refine.run("...")`。规划（LLM 调用）在后台跑，不阻塞对话；目标是**最小相关 CRUD**，而不是重写整个 harness。每条 refinement 记录 `trigger`、`evidence`、预期 `outcome`。
3. **校验**：结构/策略校验，不是密封评测。源码与规划器提示包括：禁止改基座提示；一次 refinement 只作用于请求的 scope；本地 refinement 里全局条目只读；skill 必须带合法 reference；factory 由 kernel 的 `rlm.factory` 做语义校验。应用前会重新读取 `harness` 状态，避免规划期间的并发写入被覆盖（plan/apply 分离）。
4. **合并**：应用步骤较快，写盘并在下一回合边界重建系统提示中的 harness digest。条目有 `version`，历史写入 `refinement_history.jsonl`（常量 `REFINEMENT_HISTORY_FILE_NAME`）。
5. **回滚**：记录的快照/历史支持按 refinement 回滚。CHANGELOG / 早期 PR 说明跨 session 的 rollback 从全局 jsonl 取历史。

这是**在线、reset-free** 的 harness 进化（论文对照：提示优化方法往往要按 episode 重置；Continual Harness 在一次连续轨迹里改状态）。它不是「先在隔离 worktree 里跑完整 benchmark，再决定是否合并」的外环。

## 5. 评估、隔离、防 Reward Hacking

这里必须说清楚「有」和「没有」，避免把产品能力写成研究管线。

| 机制 | 实际情况 |
| --- | --- |
| `/refine` 的「证据」 | 由规划模型根据轨迹写下 trigger / evidence / expected outcome，**不是**独立 scorer，也**没有**看到 hold-out 协议绑在 `/refine` 接受条件上。 |
| 确定性评估 | 自治模式 `/autonomous` 支持**用户定义的 shell quality gates**（源码 `autonomous/gates.rs`）：每回合后跑命令，失败则带重试窗口继续；用 git worktree 快照避免在未变化的工作区重复跑失败门。README 写明：门通过只说明该门检查的那件事；碰到回合/token/时间上限**不等于**任务成功。 |
| 隔离执行 | worker 与 kernel 改善生命周期隔离和恢复。README **警告**：这**不是**安全沙盒；模型生成的 Python 与项目命令以用户权限执行。建议用可丢弃的 clone / 干净 worktree，不信任的代码要放到外部沙盒。 |
| 防 Reward Hacking | 没有 RRSI 式泄漏审查 + 密封集，作为 `/refine` 的硬门。能依靠的是：不可变基座提示、小步编辑、scope 默认本地、历史可回滚、自治模式下用户自己提供的命令门。论文把标准化 verification / recovery 写成评测膜，是为了让评测更接近模型能力，并不等于 SimpleRSI 需要的 forbidden 路径。 |

论文报告（**未在本次调研中独立复现**）：ARC-AGI-3 RHAE Best@1 从 30% 提到 95.5%，并在长上下文编码、GPU kernel、模拟器构造、nanoGPT speedrun 上声称达到或超过常见 harness；Factorio 上 refinement 支持持续科技进展。引用时请标明这是论文数字。

## 6. 面向谁

三者都有，主形态是**可安装的开发者/研究员 Agent**，不是纯实验室脚本，也不是只做训练的平台。

- **个人/开发者**：一键安装、TUI、`/login` 选订阅或 API key、在当前目录做编码助手；可后台 daemon、重连、A2A 协议服务。
- **研究评测运行时**：README 与论文都强调长程自治评测；标准化执行、恢复、verification 与资源记账，把策略构造留给模型。
- **不是** SimpleRSI 这类「任意工程 + `rsi.yaml`」通用优化器；也不是 `prime-rl` 那种训练基础设施。

## 7. 与已调研项目的关键差异

| 对照对象 | 关键差异 |
| --- | --- |
| RRSI / Harness² / RSIBench | 研究管线：隔离候选、非补偿门、泄漏审查、hold-out / RSI lift。Prime Agent 是在线产品循环，门控明显更弱，但开箱可跑。 |
| DGM / OpenEvolve | 外环改 Agent 源码或程序种群，用基准验收。Prime Agent 默认不改自身 Rust/Python 实现，只改会话/全局 harness 状态。 |
| autoharness / Letta Skill Learning | 主要进化 Skill。Prime Agent 的动作空间更宽（prompt/memory/skill/subagent/factory），并且是完整 Agent 而非挂在 Claude Code 上的插件。 |
| Agent Lightning / prime-rl | 主线改权重。Prime Agent 的 `/refine` 不改权重；若要用它的轨迹做 RL，那是另一条栈。 |
| Continual Harness 论文仓 [sethkarten/continual-harness](https://github.com/sethkarten/continual-harness) | 同一作者线的参考实现，评测在宝可梦等具身环境；Refiner **可以重写系统提示 \(p\)**，还可选在线 DAgger + PRM **更新开源模型权重**。Prime Agent 把基座提示锁死，产品化到编码 Agent，并把权重更新拆到旁边的训练库。 |
| 06 中的 cedricziel / OpenGriffin / acosmi/RSIAgent | 个人向或未完成运行时，体量很小。Prime Agent 是目前这一类里文档、安装路径和社区规模都明显更大的产品（不要和 [`acosmi/RSIAgent`](https://github.com/acosmi/RSIAgent) 或下文 [AetherLabsAI/RSIAgent](https://github.com/AetherLabsAI/RSIAgent) 混淆）。 |

## 8. 对 SimpleRSI 的借鉴与定位

**把它当「可参考的完整 Agent」和「可拆的 Continual Harness 模块」，不要当内核，也不要 fork 成通用管线。**

可吸收：

- 把可编辑状态类型化（规则 / 事实 / 程序 / 协作模式 / 工作流），CRUD 而不是整篇重写提示。
- 基座策略不可变；默认本地、全局需显式；plan/apply 分离并在应用前重读状态。
- 每条修改留下 trigger / evidence / 预期结果和可回滚历史。
- 自治执行用用户定义的 shell 门 + worktree 快照；门的语义要写清楚，不要把「跑完预算」当成成功。
- `/refine` 不替代可执行技能的打包与审查。

不要直接照搬：

- 用 LLM 自己写的「证据」代替独立 Evaluator 与 hold-out。
- 把「生命周期隔离」当成安全沙盒。
- 把 Prime Agent 的 REPL 运行时绑死为 SimpleRSI 的唯一 Runner。
- 把 `prime-rl` / `verifiers` 或 Agent Lightning 的权重更新塞进 MVP。

在 [03](./03-universal-pipeline-architecture.md) 里的位置：可选的 **ProjectAdapter 目标**（把已有 Prime Agent 工作区接进 `rsi.yaml`，用 SimpleRSI Gate 决定哪些 harness 条目升级为全局/持久规则），或一个 **Mutator 策略插件**（小步 CRUD、不可变基座、jsonl 历史）。内核仍然是 Worktree + 确定性 Gate。

## 9. GitHub 上还有没有类似项目

检索范围（2026-12-04，仓库搜索 + 网页检索，仓库页与 raw README 已核对 HTTP 200，除非另注）：

- GitHub 仓库搜索：`self-improving agent continual harness`、`"recursive self-improvement" agent`、`self-improving coding agent`、`"self-improving agent"`、`/refine continual harness agent`。
- Web 搜索：Prime Agent、self-improving coding / continual harness agent。

下面按「和新发现的关系」分组。Star 为当日 HTML/API 快照，会变。0 star 的仓库若机制清楚也会写，但成熟度按「很早/很薄」处理，不当成交付品。

### 9.1 新发现：最接近 Prime Agent 的实现或移植

这些明确做 RLM 和/或 Continual Harness 式 `/refine` CRUD，多数是挂在 [pi](https://github.com/earendil-works/pi)（`badlogic/pi` 会重定向到该仓）或 DeepSeek Harness 上的扩展，而不是另一个同等体量的完整 Agent。

| 项目 | 快照 | 改什么 / 门控 | 和 Prime Agent 的关系 |
| --- | --- | --- | --- |
| [sethkarten/continual-harness](https://github.com/sethkarten/continual-harness) | 351 / 100 · MIT · 论文件 | 在线 CRUD \(p,G,K,M)\)；**可以重写系统提示**；可选 DAgger+PRM 改权重。评测在 Pokémon。 | 方法来源/参考实现，不是日常编码 Agent。 |
| [pungggi/pi-continual-harness](https://github.com/pungggi/pi-continual-harness) | 5 / 1 · MIT · 2026-08-07 | 只做在线层：`/refine` 产出结构化 CRUD delta；回滚复用 pi 的 session tree。自称吸收 ACE（[arXiv:2510.04618](https://arxiv.org/abs/2510.04618)）「不要整段重写 prompt」的教训。可与 pi-reflect / pi-mem 组合。 | 作者写明：Prime Agent 在 pi 上做了 Continual Harness，本包是最小的 online-only 实现。 |
| [edverma/pi-continual](https://github.com/edverma/pi-continual) | 0 / 0 · MIT · 2026-08-06；检索里出现的 `pi-pod/pi-continual` **重定向到此仓** | pi 扩展：持久 REPL、harness CRUD（memory/prompt/agent/skill）、`/refine` 写 `.pi/harness/refine-log.jsonl`。 | 明确写 *inspired by Prime Agent's RLM + Continual Harness*。几乎无社区信号。 |
| [florianguyonnet/pi-rlm](https://github.com/florianguyonnet/pi-rlm) | 3 / 0 · MIT | `ipython` 工具 + `rlm()` 子 Agent + `/refine`。可用 `pi install npm:@florianguyonnet/pi-rlm`。 | 自称为 Prime Agent RLM 能力在 pi 公共扩展 API 上的移植。文中「prime-agent vendors a whole pi fork」是**第三方说法**；当前 Prime Agent 主干已是 Rust，本文不加认定为事实。 |
| [jasen215/dsh-continual-harness](https://github.com/jasen215/dsh-continual-harness) | 21 / 2 · MIT | DeepSeek Harness 插件：规划/应用/回滚、版本递增、增长上限；自动 driver（回合间隔 / compaction / cooldown）。历史在 `refinements.jsonl`。 | Continual Harness 在 DSH 上的参考实现，不是独立 Agent。 |
| [dushaobindoudou/dsh-refine](https://github.com/dushaobindoudou/dsh-refine) | 2 / 0 · MIT | 上述引擎的 UX：`/refine` 面板、历史时间线、一键回滚、auto-gate audit。 | 外壳，不是第二套算法。 |
| [theguy000/dsh-prime](https://github.com/theguy000/dsh-prime) | 0 / 0 | 自称 *prime-agent, as a first-class DeepSeek Harness mode*：持久 Python REPL + Continual Harness，带 snapshot/rollback 与「evidence gate」。README 写明**没有**跨轮次的独立 quality-gate evaluator。 | 明确的功能复刻，成熟度很低。 |
| [Pankaj2512/RLM-Agent](https://github.com/Pankaj2512/RLM-Agent) | 1 / 0 | README 表述与 Prime Agent 官方介绍高度相近。 | **不要当成独立设计**；未做源码级 fork 分析，仅作「存在同名话术的薄仓库」记录。 |
| [liuyueyi/hello-harness](https://github.com/liuyueyi/hello-harness) | 2 / 1 | 从 Tool Calling 讲到 Runtime / Recursive / Continual / Self-Improving Harness 的教学仓。 | 教程，不是可日常使用的 Agent。 |
| [KairosPan/gravit-agent](https://github.com/KairosPan/gravit-agent) | 3 / 1 · Apache-2.0 | 美股交易场景的 Continual Harness \(H=(p,G,K,M)\) 双环。 | 同方法换领域，不是通用编码 Agent。 |

### 9.2 新发现：自我改进 Agent / 研究框架（同类但机制不同）

| 项目 | 快照 | 一句话差异 |
| --- | --- | --- |
| [MaximeRobeyns/self_improving_coding_agent](https://github.com/MaximeRobeyns/self_improving_coding_agent)（SICA） | 428 / 72 · MIT · 2025-04-11 | **改自己的 Agent 代码**：benchmark 评估 → 档案 → 在 Docker 里让 Agent 改自身代码库 → 再评估。更接近 DGM，而不是在线 `/refine`。Workshop 论文 PDF（[OpenReview `rShJCyLsOr`](https://openreview.net/pdf?id=rShJCyLsOr)）本次抓取 403，与目录里其他 OpenReview 限制相同，结论以 README 为准。 |
| [AetherLabsAI/RSIAgent](https://github.com/AetherLabsAI/RSIAgent) | 626 / 71 · Apache-2.0 · [arXiv:2609.15364](https://arxiv.org/abs/2609.15364) HTTP 200 | **无训练**的多 Agent 探索框架：在新环境里做广/深递归探索，把流程、脚本、失败教训写入记忆；权重固定，测试时冻结记忆。有 Verifier、官方分不进学习环。是研究框架，不是编码助手。勿与 [`acosmi/RSIAgent`](https://github.com/acosmi/RSIAgent) 混淆。 |
| [AlexWortega/OpenRsi](https://github.com/AlexWortega/OpenRsi) | 55 / 7 · 2026-07-15 | 复现 Weco [AIDE² 风格 RSI](https://www.weco.ai/blog/first-evidence-of-recursive-self-improvement)（博客 HTTP 200）：**外环改内环 solver 的 `scaffold.json`**（系统提示、搜索等），用私有集/对抗复评决定是否成为 champion。这是基准求解器的 RSI 环，不是个人助手。勿与已收录的 [FrontisAI/OpenRSI](https://github.com/FrontisAI/OpenRSI) 混淆。 |
| [FibonaAI/fibona-agent](https://github.com/FibonaAI/fibona-agent) | 106 / 10 · MIT | 最小通用于**运行中写自己的代码**。README 未见与 Prime Agent 同级的 `/refine` 历史或 hold-out 门；当作「自修改 Agent」参考，成熟度与门控都未在本文验证到产品级。 |
| [daz-williams/continual-coder](https://github.com/daz-williams/continual-coder) | 0 / 1 · MIT | 用测试当 verifier：Agent 修失败测试，refiner 按轨迹对长期记忆做 CRUD；可选 visual gate；走本地 OpenAI 兼容端点。作者写明是 Continual Harness / Voyager / DGM **思想的小实现**。 |
| [oyekamal/kamil-harness](https://github.com/oyekamal/kamil-harness) | 0 / 0 · MIT · 2026-10-27 | Claude Code 个人 harness：会话教训 + 每周 `harness-evolve`，README 声称**盲目双边 eval，无退化才改规则**。机制表述接近 SimpleRSI 想要的门，但仓库无 star、本文未复现该 eval，不能当成熟产品。 |

### 9.3 检索碰到、但应归入记忆型 / 技能插件 / 编排，而不是 Prime Agent 同类

| 项目 | 快照 | 为什么不放进 9.1 |
| --- | --- | --- |
| [mindsdb/anton](https://github.com/mindsdb/anton) | 753 / 126 · MIT | 可安装的个人/工作 Agent，宣传 self-improving，但公开说明主要是多层记忆（`rules.md` / `lessons.md` / topics）与技能加载，未见 Continual Harness 式 `/refine` + 回滚门。更接近 06 的类型 2。 |
| [aerovato/operator-memory](https://github.com/aerovato/operator-memory) | 532 / 20 · BSD-3-Clause | 给已有编码 Agent 用的 Markdown 上下文引擎（文档/记忆/索引/skills），不是自改 harness 的 Agent。 |
| [peakflo/20x](https://github.com/peakflo/20x) | 169 / 22 · MIT | 本地任务编排桌面；人审反馈可变成可复用 skill，不是自动 RSI 环。 |
| [pskoett/self-improving-agent](https://github.com/pskoett/self-improving-agent) | 796 / 116 | OpenClaw 的知识/技能插件：记录教训与需求，不是完整 Agent。 |
| [UniM0cha/self-improving-skills](https://github.com/UniM0cha/self-improving-skills) | 53 / 10 · MIT | Hermes 风格：把工作流教训写成 `SKILL.md`，有校验与畸形文件回滚；面向 Claude Code / Codex 等。与 autoharness 同类，不是完整 RSI Agent。 |
| [aymenfurter/microagents](https://github.com/aymenfurter/microagents) | 820 / 36 · MIT · 2023-12 | 早期「Self-improving Agents」实验，不是 2026 这套 Continual Harness 产品形态。 |
| [BetterForAll/self-improving-agents](https://github.com/BetterForAll/self-improving-agents) | 140 / 18 · MIT | 四级教学递进（一直到对抗场与自修改），教材仓库。 |
| [selfimproving-agent/Awesome-Self-Improving-Agents](https://github.com/selfimproving-agent/Awesome-Self-Improving-Agents) | 665 / 76 · MIT | 书单，不是 Agent。 |

### 9.4 只是旧项目换角度对照（不是新发现）

- **DGM**：改自身编码 Agent 代码 + 基准验证 —— 与 SICA 同类，已在 01 收录。
- **autoharness / Letta Skill Learning / cedricziel / OpenGriffin**：个人向 Skill/记忆循环，见 06；UniM0cha、kamil-harness 是这一族的新增近邻。
- **Agent Lightning / Reef / prime-rl / verifiers**：训练或服务端基础设施，不是「自我改进的编码 Agent 产品」。
- **FrontisAI/OpenRSI、RRSI、OpenEvolve、Gear、Proteus、ARSI**：研究/通用框架，不要和 AlexWortega/OpenRsi 或 Prime Agent 混名。

## 10. 小结

Prime Agent **是**开源的自我改进（Harness）RSI Agent：冻结权重，用 `/refine` 把轨迹变成对补充 prompt / memory / skill / subagent / factory 的小步、可回滚 CRUD；基座系统提示不可变。它同时面向个人开发者与长程评测，是目前这一方向里安装路径最完整、社区最大的公开产品。它**不是**带密封 hold-out 的通用 RSI 管线，也**不是**改权重的 RL 训练器。

GitHub 上真正「像 Prime Agent」的开源物，多半是 pi / DeepSeek Harness 上的小型移植，体量差一个数量级。另外还有 SICA、AetherLabsAI/RSIAgent、AlexWortega/OpenRsi 这类**机制不同**但确实自我改进的研究 Agent，值得对照，不要当成同一个产品形态。

对 SimpleRSI：学它的状态模型、不可变基座、plan/apply 与回滚历史；内核与门控仍跟 RRSI / RSIBench，不要用 `/refine` 的「证据」代替 Gate。
