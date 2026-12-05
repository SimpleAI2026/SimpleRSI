# SimpleRSI 调研文档

> 目标：为 SimpleRSI 设计一套**不改模型权重、可适配任意工程**的自我迭代 RSI 管线。  
> 阶段：方案调研（本目录）。初稿核实日期：2026-12-03（Asia/Shanghai）；增补 Agent Lightning、Hugging Face 博客、个人 RSI Agent，以及 Prime Agent 与同类检索：2026-12-04。  
> 原则：只引用已核验的 URL；用户原先资料中的偏差会在核实表中标明。

## 文档导航

| 文件 | 内容 |
| --- | --- |
| [01-references-and-verification.md](./01-references-and-verification.md) | 用户提供的 15 条链接逐条核实；补充标杆项目与论文对照表；架构要点摘录 |
| [02-core-mechanisms.md](./02-core-mechanisms.md) | 自反馈闭环的关键机制：Git Worktree 隔离、双层递归、MAP-Elites、确定性门控、退火编辑预算、SIM 记忆 |
| [03-universal-pipeline-architecture.md](./03-universal-pipeline-architecture.md) | SimpleRSI 通用管线方案：抽象接口、`rsi.yaml`、多语言/多任务适配示例、技术栈与 MVP 路线图 |
| [04-agent-lightning.md](./04-agent-lightning.md) | 增补：[microsoft/agent-lightning](https://github.com/microsoft/agent-lightning) 核实与拆解。v1.0 主线是改权重的 Harnessed Agentic RL；同仓库 Skill 才更接近不改权重的脚手架优化 |
| [05-huggingface-rsi.md](./05-huggingface-rsi.md) | 增补：Hugging Face 官方与社区博文核实。官方主线是 Agentic RL（TRL / OpenEnv / harness adapters）；RSI 讨论主要在社区文（RI≠RSI、Reef、RoboRSI） |
| [06-personal-rsi-agents.md](./06-personal-rsi-agents.md) | 增补：有没有个人 RSI Agent。结论已按 Prime Agent 校正：最接近可安装的完整自我改进编码 Agent 是 prime-agent；仍没有「又好用又有密封 hold-out」的日常助手 |
| [07-prime-agent-and-similar.md](./07-prime-agent-and-similar.md) | 增补：[PrimeIntellect-ai/prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) 拆解，以及 GitHub 同类 RSI Agent 检索 |
| [08-stage0-usage.md](./08-stage0-usage.md) | 阶段 0/1 使用说明：`rsi.yaml` 字段、非补偿判据表、归档与回滚（实现后的操作文档） |
| [blog/](./blog/) | 技术博客（源码深读）：[Prime Agent 架构](./blog/prime-agent-architecture.md)；[07 第三方 clone 源码对照](./blog/thirdparty-rsi-agents-source-review.md)（2026-12-05） |

## 一页结论

近两年（2025–2026）业界已经把「递归自我改进」从改权重，下放到改 **Harness**（系统提示、工具、工作流、记忆、编排代码）。这条路径更适合工程落地：评估可确定、改动能回滚、可适配不同代码库。

对 SimpleRSI 最有参考价值的分层是：

1. **编排内核（推荐先学）**：Google Research [RRSI](https://github.com/google-research/rrsi) 的「开放编辑空间 + 正则化搜索」、git worktree 候选隔离、泄漏审查与复杂度/成本门控；[Harness²](https://github.com/google-research/harness2) 的任务级 Propose–Probe–Compose 与元级经验沉淀。
2. **通用适配层（推荐一起学）**：[ARSI](https://github.com/ARSI-LAB/ARSI) 的 `recipe.yaml` + 插件、[Proteus](https://github.com/proteus-evolve/Proteus) 的 harness-agnostic 配方、[GEPA](https://github.com/gepa-ai/gepa) 的 Adapter、[RSI-Flow](https://github.com/quqxui/RSI-Flow) 的执行/提案/评估三分离契约。
3. **进化搜索与档案**：[AlphaEvolve](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) 及其开源实现 [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve)、[ShinkaEvolve](https://github.com/SakanaAI/ShinkaEvolve)、[Darwin Gödel Machine](https://github.com/jennyzzt/dgm)——MAP-Elites / 岛屿种群 / 分支树，避免只保留全局最高分。
4. **评测与防过拟合**：[RSIBench](https://harness-rsibench.com/) 把「训练集提升」和「未参与选择的 hold-out 提升（RSI lift）」拆开；[SIM](https://arxiv.org/abs/2611.18856) 给优化器而非任务模型做长期记忆，减少重复踩坑。

5. **不要和 RSI 混为一谈的 RL 基础设施**：[Agent Lightning](https://github.com/microsoft/agent-lightning)（Microsoft，MIT）的 **v1.0 主线是 Harnessed Agentic RL**：Agent 仍用真实 Harness，只把 OpenAI 兼容入口指到 Gateway，Trainer 基于 [verl](https://microsoft.github.io/agent-lightning/stable/20-trainer-configuration/) 更新**模型权重**。同仓库的 [Agent Lightning Skill](https://github.com/microsoft/agent-lightning/tree/main/skills) 才是「编码 Agent 对着 benchmark 改提示/工具/工作流」的非权重优化路径。历史 [v0.x](https://github.com/microsoft/agent-lightning/tree/v0.x) 还包含 APO 提示优化，但已不在 v1.0 主分支。详细拆解见 [04](./04-agent-lightning.md)。

6. **Hugging Face 与个人助手**：HF 官方博客几乎不讲「冻结权重的 Harness RSI」，而是讲在真实环境里用 TRL / OpenEnv / GRPO 训模型，见 [05](./05-huggingface-rsi.md)。个人向的 Skill 循环仍见 [autoharness](https://github.com/tigerless-labs/autoharness)、[Letta Skill Learning](https://www.letta.com/blog/skill-learning/)、[cedricziel/assistant](https://github.com/cedricziel/assistant)。**校正**：目前最接近「可安装的自我改进编码/研究 Agent」的是 [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent)（冻结权重、`/refine` 改补充 harness，不是密封 hold-out 管线），详见 [06](./06-personal-rsi-agents.md) 与 [07](./07-prime-agent-and-similar.md)。OpenHands / Aider / Goose 不会自动改自己的脚手架。

**不建议**一上来复现「全管线无人工、连评估器一起改」的闭环。公开证据表明，真正能收敛的系统都把评估器、测试集、沙盒策略设为只读，并把一次 diff 的幅度管住。

## 推荐路线（先做什么）

MVP 不要从「进化整个 Agent OS」起步，而从**任意 Git 仓库 + 确定性评估器**起步：

1. 用声明式 `rsi.yaml` 描述「可以改什么、怎么跑、怎么打分、什么条件才合并」。
2. 每个候选在独立 `git worktree`（或容器）里运行；失败即丢弃，成功才快进合并。
3. 门控必须同时满足：评估脚本只读、提升超过噪声带、hold-out 不退化、diff 不超过编辑预算、成本不无故膨胀。
4. 先支持一类工程（例如 Go/Python 单测或脚本 benchmark），再通过 `ProjectAdapter` 扩展到 TS、Agent Harness、ML 训练脚本。

详细接口、配置样例与分阶段实现见 [03-universal-pipeline-architecture.md](./03-universal-pipeline-architecture.md)。 Agent Lightning 不要当作 SimpleRSI 的替代内核：MVP 仍冻结权重；若以后要做 Lilian Weng 分类里的「与模型权重联合优化」，再把它当作可插的 RL 训练后端。

## 核实快览（15 条用户链接）

| 状态 | 数量 | 说明 |
| --- | ---: | --- |
| 真实可访问，标题与描述基本吻合 | 13 | 9 个 GitHub 仓库 + Lilian Weng 博客 + 3 篇 arXiv + AlphaEvolve（URL 有重定向） |
| 论文实体存在，但指定 PDF URL 无法直接抓取 | 1 | OpenReview `Q9AHmuAk4Y` 返回 403 / 浏览器校验；请改用 [harness-rsibench.com](https://harness-rsibench.com/) |
| 失效 / 完全虚构 | 0 | — |

AlphaEvolve 的旧路径 `/discover/blog/...` 会 301 到现行路径 `/blog/...`。逐条证据见文档 01。

## 2026-12-04 增补：Agent Lightning

| 状态 | 说明 |
| --- | --- |
| 仓库与文档真实可访问 | [microsoft/agent-lightning](https://github.com/microsoft/agent-lightning) HTTP 200。当日快照约 19030 star / 1738 fork，MIT，版本 `1.0.3`。文档站：[stable](https://microsoft.github.io/agent-lightning/stable/) / [latest](https://microsoft.github.io/agent-lightning/latest/)。 |
| 主线是 RL，不是 RSI | v1.0 官方定位 *agentic RL infrastructure*：改的是策略模型权重，Harness 作为部署时环境参与训练，但不是被搜索/进化的主对象。论文：[arXiv:2508.03680](https://arxiv.org/abs/2508.03680)、[arXiv:2608.17528](https://arxiv.org/abs/2608.17528)。 |
| 同仓库另有非权重路径 | [AGL-SKILL](https://github.com/microsoft/agent-lightning/tree/main/skills) 让编码 Agent 在 benchmark 上改另一 Agent 的 prompts / tools / workflows / models / settings。v0.x 的 APO 仍在 [v0.x 分支](https://github.com/microsoft/agent-lightning/tree/v0.x)，[0.3.0 文档](https://microsoft.github.io/agent-lightning/0.3.0/) 可访问，但 **main 上已无 `apo.py`**。 |

## 2026-12-04 再增补：Hugging Face 博客与个人 RSI Agent

| 状态 | 说明 |
| --- | --- |
| HF 官方主线是 Agentic RL，不是 Harness RSI | 已核实：[harness adapters](https://huggingface.co/blog/harness-adapters-at-scale)、[train-agents 课程](https://huggingface.co/blog/huggingface/train-agents)、[OpenEnv](https://huggingface.co/blog/openenv)、[异步 RL 综述](https://huggingface.co/blog/async-rl-training-landscape)，以及 Sergio Paniego 的 [outcome RL](https://huggingface.co/blog/sergiopaniego/agentic-rl-2026) / [一 sandbox 一 rollout](https://huggingface.co/blog/sergiopaniego/rl-environments-2026)。未找到官方评述或复现 OpenEvolve / DGM / GEPA / AlphaEvolve 的博客。 |
| 社区侧才有明确的 RSI 讨论 | [RI Is Not RSI](https://huggingface.co/blog/daicelabs/ri-is-not-rsi)、[Reef](https://huggingface.co/blog/quao627/your-inference-server-is-secretly-a-learner-reef)、[RoboRSI](https://huggingface.co/blog/sensenova/roborsi)。合成数据类 [distilabel](https://huggingface.co/blog/dvilasuero/synthetic-data-with-llama3-distilabel) 是数据飞轮，不要叫 RSI。 |
| Skill 循环仍无密封 hold-out | 最接近的 Skill 循环仍是 [autoharness](https://github.com/tigerless-labs/autoharness)、[Letta Skill Learning](https://www.letta.com/blog/skill-learning/)、[cedricziel/assistant](https://github.com/cedricziel/assistant)。完整对照见 [05](./05-huggingface-rsi.md) 与 [06](./06-personal-rsi-agents.md)。此条已被下文 Prime Agent 增补校正。 |

## 2026-12-04 再增补：Prime Agent 与同类检索

| 状态 | 说明 |
| --- | --- |
| 仓库、博客、论文均真实可访问 | [PrimeIntellect-ai/prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) HTTP 200，MIT，Rust 主干 **0.10.7**（CHANGELOG 日期 2026-12-01）。当日晚间快照约 **23015 star / 2541 fork**。设计说明：[官方博客](https://www.primeintellect.ai/blog/prime-agent)（2026-08-05）、[arXiv:2608.23552](https://arxiv.org/abs/2608.23552)。方法来源 [Continual Harness](https://arxiv.org/abs/2605.09998)。 |
| 是冻结权重的 RSI Agent，不是 RL | `/refine` 对补充 prompt / memory / skill / subagent / factory 做小步、可回滚 CRUD；基座系统提示不可变。不在这条闭环里更新模型权重。同组织 [verifiers](https://github.com/PrimeIntellect-ai/verifiers) / [prime-rl](https://github.com/PrimeIntellect-ai/prime-rl) 是旁边的训练栈。 |
| 门控弱于 RRSI | 「证据」由规划模型写在轨迹上；自治模式才有用户定义的 shell quality gate。生命周期隔离**不是**安全沙盒。对 SimpleRSI：当完整 Agent 参考和可拆模块，不要当内核。 |
| 同类开源多为移植，不是第二个同等产品 | 最接近的是 pi / DeepSeek Harness 上的小型 `/refine` 层。另有机制不同的 SICA、[AetherLabsAI/RSIAgent](https://github.com/AetherLabsAI/RSIAgent)、[AlexWortega/OpenRsi](https://github.com/AlexWortega/OpenRsi)。详见 [07](./07-prime-agent-and-similar.md)。 |


## 2026-12-05 增补：thirdparty 源码对照

已将 [07](./07-prime-agent-and-similar.md) 中相关 GitHub 仓库（跳过 Awesome 书单）克隆到 `thirdparty/`，并基于源码写了博客：[thirdparty-rsi-agents-source-review.md](./blog/thirdparty-rsi-agents-source-review.md)。要点：多数 pi/DSH 移植确有 `/refine` 但缺 `factory` 与密封 hold-out；`RLM-Agent` 为空壳；SICA/OpenRsi/Aether 为不同机制。不改写 01–07 正文。

本目录初稿依据 2026-12-03（Asia/Shanghai）对 GitHub 页面、arXiv Atom API、官方博客与项目站点的现场抓取撰写；Agent Lightning、Hugging Face 博客、个人 RSI Agent，以及 Prime Agent 与同类检索专章于 2026-12-04 增补。Star / Fork 为各次抓取当日 HTML 快照，会随时间变化。OpenReview 因反爬未能读取 PDF 正文，相关结论以官网文档与二次引用交叉验证，并在核实表中标注限制。Microsoft Research 博客/项目页部分自动化请求会返回 403，正文以带浏览器头的成功抓取及仓库 README 引用为准。
