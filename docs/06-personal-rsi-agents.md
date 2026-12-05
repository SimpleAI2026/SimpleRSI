# 06 有没有「个人 RSI」的 Agent？

增补核实日期：2026-12-04（Asia/Shanghai）。当晚按 [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) 专项检索校正了第 1 节结论。  
问题：有没有面向个人、可自部署或开源的自迭代 Agent（日常助手级），而不只是实验室管线。

## 1. 一句话结论

**没有已经成熟、可直接当日常助手、又带严格评估门控（密封 hold-out）的个人 RSI Agent。** 但上一版「公开项目里还没有可安装的完整自我改进 Agent」需要校正。

目前最接近、而且个人或开发者真能装起来用的，分层如下——门控普遍弱于 RRSI / RSIBench：

1. **最接近完整、可安装的自我改进编码/研究 Agent**：[PrimeIntellect-ai/prime-agent](https://github.com/PrimeIntellect-ai/prime-agent)（2026-12-04 晚间快照约 23015 star / 2541 fork，MIT，稳定版 0.10.7）。一键安装 + TUI；`/refine` 冻结权重，小步改补充 prompt / memory / skill / subagent / factory，基座系统提示不可变，历史可回滚。这不是 RRSI 式密封门控，也不是「聊天伴侣」，但已经是完整产品而不只是 Skill 插件。拆解见 [07](./07-prime-agent-and-similar.md)。
2. **日常最好用的 Skill 循环接近物**：[tigerless-labs/autoharness](https://github.com/tigerless-labs/autoharness)（2026-12-04 快照约 10487 star）。挂在 Claude Code 上，从真实会话里提炼、合并、更新、淘汰它自己写的 Skill。门控是「后续会话里是否被遵守」，不是密封 hold-out。
3. **有公开基准数字的技能学习**：[Letta Skill Learning](https://www.letta.com/blog/skill-learning/)（2025-12-02）做进 [Letta Code](https://github.com/letta-ai/letta)（约 25647 star）。从轨迹（最好再加上 verifier 日志）反思并生成 Skill；论文式评估在 Terminal Bench 2.0 上有相对 +36.8% 的报告。更像可编程的 Agent 平台，不完全是「装上就能当私人助理」。
4. **真正的个人助手形态，但项目很小**：[cedricziel/assistant](https://github.com/cedricziel/assistant)（约 6 star，MIT，本地 Ollama）。会根据技能执行统计提出 `SKILL.md` 修改，**必须人审 `/review` 才应用**。这是目前门控最干净的个人向设计，生态几乎还没有。
5. **会夜间改技能的 Telegram 个人 Agent**：[mr-tharun-sure/opengriffin](https://github.com/mr-tharun-sure/opengriffin)（与 [opengriffin.com](https://opengriffin.com/) 一致，约 1 star，Apache-2.0）。可读的日记 + 夜间提出新技能；风险操作有 Telegram 确认。仓库很新，技能自动编写/退役的门控强度不足以当成熟产品。

OpenHands、Aider、Goose 是好用的个人编码 Agent，但各自 README **没有**声称会自动改进自身 harness / prompt / skill。有记忆或可手动装 Skill，不等于 RSI。

## 2. 三类分法（避免把「有记忆」说成 RSI）

| 类型 | 含义 | 本目录怎么用这个标签 |
| --- | --- | --- |
| **1. 个人 RSI 接近物** | 会改自己的 prompt / skill / workflow / 工具配置，并且有某种接受机制（人审、使用率、测试、或至少明确的提议-应用分离） | **prime-agent**（完整编码 Agent + `/refine`）；autoharness、Letta Skill Learning、cedricziel/assistant；OpenGriffin 算边缘（会改技能，门控不完整） |
| **2. 个人记忆型 Agent** | 积累记忆、用户画像、偏好，不系统改脚手架 | Letta 的核心记忆 / MemGPT 传统；OpenGriffin 的 `MEMORY.md` / `USER.md` / `SOUL.md`；[mindsdb/anton](https://github.com/mindsdb/anton) 的 lessons/rules（宣传 self-improving，公开说明仍以记忆为主）；多数「第二大脑」助手 |
| **3. 研究级框架** | 有完整或半完整的自改进管线，但不适合当日常个人助手 | RRSI、Harness²、Reef、[acosmi/RSIAgent](https://github.com/acosmi/RSIAgent)、[AetherLabsAI/RSIAgent](https://github.com/AetherLabsAI/RSIAgent)、SICA、GaryTang32/RSI、Agent Lightning 主线 |

## 3. 核实到的项目

Star 为 2026-12-04 GitHub 页面快照，会变。

### 3.1 类型 1：最接近个人 RSI

**Prime Agent** — [GitHub](https://github.com/PrimeIntellect-ai/prime-agent) · MIT · 约 23015 star / 2541 fork · 稳定版 0.10.7  
- **能做什么**：可安装的编码与长程研究 Agent。`/refine` 根据当前轨迹，对补充 harness 做小步、可回滚的 CRUD；也可用作日常编码助手（TUI、daemon、`/login`）。  
- **改什么**：补充 prompt notes、memory、skill、subagent、factory；**不改**基座系统提示，**不在此环改权重**。  
- **门控**：结构校验 + 模型写下的 evidence / 预期结果 + 快照回滚。自治模式可挂用户定义的 shell quality gate。没有 RSIBench 那种密封 hold-out。执行隔离不是安全沙盒。  
- **好不好用**：安装路径与文档在本目录个人向项目里最完整，社区也最大。面向开发者/研究员，不是聊天伴侣。  
- **和 SimpleRSI**：当完整 Agent 参考和可选 Adapter 目标，不要当内核。详见 [07](./07-prime-agent-and-similar.md)。

**autoharness** — [GitHub](https://github.com/tigerless-labs/autoharness) · MIT · 约 10487 star  
- **能做什么**：在 Claude Code 会话里自动（或 `/learn`）从已发生的工作提炼 Skill，合并重复场景，更新仍在用的规则，按容量淘汰长期不用的规则。只改它自己生成的技能，用户手写或插件技能只读。  
- **改什么**：Skill 文件层，不是模型权重。  
- **门控**：存活依据是后续轮次里的遵守/调用，而不是 hold-out 分数。作者写明故意不用专用评测、活跃路径上没有 oracle。  
- **好不好用**：对已经在用 Claude Code 的个人几乎是零配置，这是当前落地门槛最低的一条。  
- **和 SimpleRSI**：可借鉴 Skill 生命周期（合并、容量、只改自己写的文件）。不能当内核——缺少密封集和确定性门控。详见既有文档对它的记录。

**Letta Skill Learning** — [博文](https://www.letta.com/blog/skill-learning/)（Letta，2025-12-02）· 平台 [letta-ai/letta](https://github.com/letta-ai/letta) · Apache-2.0 · 约 25647 star  
- **能做什么**：在 Letta Code 里对一次任务轨迹做反思，再用 skill-creator 写成可复用 Skill；可用 `/skill` 进入学习模式。博文报告：仅轨迹相对基线 +21.1%（Terminal Bench 2.0），加上 verifier 文本反馈达到相对 +36.8%（绝对 +15.7%），并降低成本和工具调用。数字来自原文，本目录未复现。  
- **改什么**：**不改权重**。Skill 是可 git 管理的 markdown；另外还有跨任务的核心记忆 / 系统提示学习。层次是「核心记忆（agent 个性）+ 可互换的任务 Skill」。  
- **门控**：研究里用了任务 verifier 日志；日常 `/skill` 并不等于每次都跑密封基准。  
- **好不好用**：有产品级仓库和文档，但定位是带记忆的 Agent 平台 + 研究预览 harness，不是开箱即用的聊天伴侣。  
- **和 SimpleRSI**：反射-生成 Skill 的两段式、以及「技能用 git 管、评估器尽量外部化」可直接借鉴。Letta 传统记忆功能属于类型 2，不要整包当成 RSI。

**cedricziel/assistant** — [GitHub](https://github.com/cedricziel/assistant) · MIT · 约 6 star · 2026-02 创建  
- **能做什么**：本地 Rust + Ollama 的个人助手，遵循 Agent Skills 标准；按日程或手动分析某项技能的调用次数、错误和耗时，提出 `SKILL.md` 改进，写入数据库后等人 `/review`。也可当 MCP 服务器把技能暴露给 Claude Code。  
- **改什么**：Skill 文档。  
- **门控**：**人类审查后才应用**。没有自动 hold-out，但「提议与应用分离」是对的。  
- **好不好用**：个人可自部署，依赖本地模型质量；社区很小，不要当成稳定产品。  
- **和 SimpleRSI**：人审门的交互可以抄；工程成熟度不够当内核。

**OpenGriffin** — [GitHub](https://github.com/mr-tharun-sure/opengriffin)（`ManasaEdavalli-TharunSure/opengriffin` 会转到同一仓库）· [官网](https://opengriffin.com/) · Apache-2.0 · 约 1 star  
- **能做什么**：跑在自己机器上的 Telegram 个人 Agent（也可 CLI），基于 Claude Agent SDK，技能目录与 Claude Code 共用 `~/.claude/skills/`。夜间任务会读昨天的记录、整理记忆文件、写日记并**建议新技能**；README 同时写技能图可在运行时编写、修改、退役。风险操作走 Telegram 确认按钮。  
- **改什么**：Skill + `MEMORY.md` / `USER.md` / `SOUL.md`（后三项是记忆型）。  
- **门控**：危险动作有人审；技能自进化的自动接受规则不够清楚，不像 RRSI 那样有噪声带和密封集。  
- **好不好用**：形态最像「私人助手」，但仓库极新、star 极少，稳定性与安全性需自行判断。  
- **和 SimpleRSI**：日记与提议可见性值得借鉴；不建议当内核或默认依赖。

**local-skills-agent** — [GitHub](https://github.com/ArneJanning/local-skills-agent) · MIT · 约 22 star  
- **能做什么**：完全本地的 Ollama Agent，可用自然语言让 `skill_creator` 写出新技能并立刻调用。  
- **改什么**：本地 `.skills/` 文件，等于自我扩展能力。  
- **门控**：公开 README 强调的是「能自己造技能」，**没有**对标的评估或人审流程。这更接近无门控的自我扩展，严格说只能算类型 1 的弱形式。  
- **和 SimpleRSI**：可作「本地 skill 文件约定」参考；缺少 Gate，不能当模板内核。

**GaryTang32/RSI** 与 **Agent Lightning Skill**：前者把多种论文算法收成 Claude Skill + 防护循环，演示集很小；后者是「编码 Agent 对着基准改另一个 Agent」。它们能给个人开发者用，但不是陪伴式个人助手。详见 01 与 04。

### 3.2 类型 2：记忆型，或 RSI 尚未交付

- **Letta 平台本身**（源自 MemGPT）：强项是可编辑的核心记忆与状态 Agent。「能学习、能自我改进」出现在仓库描述里，但默认能力仍是记忆与工具，Skill Learning 才是明确的脚手架改进。  
- **OpenGriffin 的三份记忆文件**：属于记忆/人设层，应和夜间技能提议分开评价。  
- **[A5](https://huggingface.co/blog/KYLN24/introducing-a5)**：终身上下文的个人 Agent 设想，RSI 被写成未来工作，不是现成闭环。  
- **[mindsdb/anton](https://github.com/mindsdb/anton)**（约 753 star，MIT，可一键安装）：产品称 self-improving，公开能力主要是多层记忆（`rules.md` / `lessons.md` / topics）与技能加载，未见 Prime Agent 那种 `/refine` + 回滚门。按类型 2 记录，见 [07](./07-prime-agent-and-similar.md)。

### 3.3 类型 3：研究或基础设施，不适合当日常助手

- **[Reef](https://github.com/Human-Agent-Society/reef)**（约 7559 star）+ [HF 博文](https://huggingface.co/blog/quao627/your-inference-server-is-secretly-a-learner-reef)：面向服务的持续自改进基础设施（Harness + 权重），不是个人聊天助手。见 [05](./05-huggingface-rsi.md)。  
- **[acosmi/RSIAgent](https://github.com/acosmi/RSIAgent)**（约 12 star）：Rust 运行时，在线执行与离线进化分开，有预算、独立 Evaluator、禁止候选自我批准。维护者在 2026-10-16 写明工程约 80%、**不要宣称已测到递归收益或生产级宿主**。方向对，但不能当日常助手。  
- Google RRSI / Harness²、ARSI、Proteus 等：研究与框架，见 01。  
- 同日检索新增、但不适合当日常助手的研究 Agent：[MaximeRobeyns/self_improving_coding_agent](https://github.com/MaximeRobeyns/self_improving_coding_agent)（SICA，改自身代码 + benchmark）、[AetherLabsAI/RSIAgent](https://github.com/AetherLabsAI/RSIAgent)（新环境探索 + 冻结记忆；勿与 acosmi/RSIAgent 混淆）、[AlexWortega/OpenRsi](https://github.com/AlexWortega/OpenRsi)（外环改 solver scaffold，勿与 FrontisAI/OpenRSI 混淆）。见 [07](./07-prime-agent-and-similar.md)。

### 3.4 核查过、但不算个人 RSI 的常用个人 Agent

| 项目 | 2026-12-04 快照 | 为什么不算 |
| --- | --- | --- |
| [OpenHands](https://github.com/All-Hands-AI/OpenHands)（约 94858 star，MIT） | README 未声称自动改进自身 harness / skill。是强大的软件工程 Agent，技能若存在也是可发现/可配置，不是自进化主循环。 |
| [Aider](https://github.com/Aider-AI/aider)（约 50362 star，Apache-2.0） | 终端结对编程 + git，没有自改进 harness 的产品叙述。 |
| [Goose](https://github.com/block/goose)（约 57293 star，Apache-2.0；页面标题现为 Open Intelligence Kit and goose） | 可扩展个人/编码 Agent，README 未描述自动改进自身脚手架的闭环。 |

它们都可以作为 SimpleRSI 的**任务执行器**（被进化的对象），而不是进化器本身。

## 4. 对 SimpleRSI 的建议

- **不要**把「做一个能陪用户聊天并且自己越来越强的个人 RSI Agent」或 fork Prime Agent 当成 MVP。公开证据仍然表明：好用的个人/编码 Agent 往往没有密封 hold-out；有严门控的系统往往不是日常助手。Prime Agent 填上了「可安装的完整自我改进编码 Agent」这一格，但没有填上「严门控」。  
- **可以**把第一批 Adapter 对准「个人已经在用的编码助手」：例如给 Claude Code 工作区或 Prime Agent 的 harness 状态目录接 `rsi.yaml`，Skill 层借鉴 autoharness 的生命周期，状态模型借鉴 Continual Harness 的 CRUD，接受步骤仍走 SimpleRSI Gate（可再加人审）。  
- 若用户只是想「今天就用」：要完整编码 Agent 用 [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent)；已有 Claude Code 可用 autoharness 或 Letta Code 的 `/skill`。同族还有 [UniM0cha/self-improving-skills](https://github.com/UniM0cha/self-improving-skills)；[oyekamal/kamil-harness](https://github.com/oyekamal/kamil-harness) 声称盲目双边 eval，但 0 star、未复现，不能当成品。SimpleRSI 仍应提供那一层缺失的 hold-out 与 forbidden 路径。
