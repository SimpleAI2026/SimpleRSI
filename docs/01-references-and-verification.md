# 01 参考资料核实与标杆全景

初稿核实时间：2026-12-03（Asia/Shanghai）。Agent Lightning、Hugging Face 博客、个人 RSI Agent，以及 Prime Agent 与同类检索增补核实：2026-12-04（Asia/Shanghai）。  
方法：对用户给出的 15 个 URL 做 HTTP 抓取（跟随重定向），交叉核对 GitHub 页面标题/描述、README、arXiv Atom API 摘要。GitHub REST API 在本次环境触发了匿名速率限制，仓库元数据改从公开 HTML 中的 `stargazerCount` / `createdAt` 字段读取，Star 数为当日快照。

## 1. 用户提供的 15 条链接：逐条核实

判定口径：

- **真实**：HTTP 最终可达，页面标题与用户描述的对象一致。
- **真实但有偏差**：对象存在，但 URL、范围或机制描述需要修正。
- **受限**：对象很可能存在，但本次无法直接读取指定页面正文。
- **404 / 不存在**：最终确认无此资源。本次没有出现这一档。

### 1.1 开源仓库

| # | 用户给出的链接 | HTTP | 最终 URL / 标题 | 快照（创建时间 → Asia/Shanghai，Star / Fork） | 核实结论 |
| --- | --- | ---: | --- | --- | --- |
| 1 | [google-research/rrsi](https://github.com/google-research/rrsi) | 200 | 仓库存在。README 标题 *RRSI: Regularized Recursive Self-Improvement of Agent Harnesses*，对应论文 [arXiv:2609.24972](https://arxiv.org/abs/2609.24972)，项目页 [regularized-rsi.com](https://regularized-rsi.com/) | 2026-09-16 12:50 · 1854 / 175 · Apache-2.0 | **真实**。工程要点与用户描述一致：开放编辑空间、退火编辑预算、Critic 泄漏审查、git worktree 隔离、接受后 fast-forward。同一套循环通过 `Domain` 适配器跑 Terminal-Bench 2.1、Harvey LAB、EngDesign。 |
| 2 | [google-research/harness2](https://github.com/google-research/harness2) | 200 | 仓库存在。README 将方法写作 *Harness²: Recursive Agent Harnessing for an Open World* | 2026-10-07 05:48 · 26491 / 2637 · Apache-2.0 | **真实**。双层递归与 Propose–Probe–Compose 描述准确。可编辑组件包括 system prompt、guardrails、memory、tool guidance、subagents、skills、scripts、plugins。执行器支持 OpenCode 与 Codex。Star 数异常高，此处仅记录页面快照，不作传播指标解读。 |
| 3 | [FrontisAI/OpenRSI](https://github.com/FrontisAI/OpenRSI) | 200 | *Executable, measurable, and reproducible AI4AI toward recursive self-improvement. Home of OpenMLE and Frontis-MA1.* 论文 [arXiv:2607.28568](https://arxiv.org/abs/2607.28568)，项目页 [frontisai.github.io/OpenRSI](https://frontisai.github.io/OpenRSI/) | 2026-08-01 01:19 · 935 / 86 · CC BY-NC 4.0 | **真实，但范围比「冻结权重只改脚手架」更宽**。四个原子算子 Draft / Improve / Debug / Crossover 确实存在，但它们同时用于 **Frontis-MA1 的 SFT/RL 后训练** 与 OpenMLE-Evo 长程搜索，并绑定 MLE 任务（OpenMLE-Gym）。许可证为非商业 CC BY-NC，商用复用需小心。 |
| 4 | [GaryTang32/RSI](https://github.com/GaryTang32/RSI) | 200 | *Recursive Self-Improvement Agent Harness*；文档站 [garytang32.github.io/RSI](https://garytang32.github.io/RSI/) | 2026-09-25 01:52 · 5 / 1 · MIT | **真实，但是小型个人仓库**。它把 GEPA、autoresearch、RRSI、Meta-Harness、SoL-Pi、Dream-RSI、EvoMap 等 8 种方法重写进同一套 **Guarded Loop**，并做成 Claude Code Skill。强调 grader 锁定、提升必须超过实测噪声带、hold-out 对循环密封。演示集较小（约 6–20 题），README 自己提醒不要当成正式基准。 |
| 5 | [tigerless-labs/autoharness](https://github.com/tigerless-labs/autoharness) | 200 | *Building the self-learning layer next-gen agents will ship with, learning skills from real work.* | 2026-06-10 05:05 · 10482 / 666 · MIT | **真实**。定位是「从真实会话里提炼 / 合并 / 淘汰 Skill」的自学习层，而不是完整的离线进化搜索器。工程上有容量上限、毕业/归档、快照与 hook 通知，适合作为 Memory/Skill 生命周期模块参考，而不是 SimpleRSI 的主循环。 |
| 6 | [quqxui/RSI-Flow](https://github.com/quqxui/RSI-Flow) | 200 | *A recursive self-improvement (RSI) workflow that evolves both target agents (e.g., Pi and DeepSeek Harness) and the RSI system itself.* | 2026-10-20 00:57 · 24 / 0 · MIT | **真实，体量较小**。六阶段：定义对象与协议 → 导入经验 → 诊断 → 构造候选 → 对比版本 → 选择并验证部署（可回滚）。任务执行、提案、评估是分离契约。集成 Pi、DeepSeek Harness、Harbor/Terminus-2、Codex。对「适配任意工程」的接口拆分很有参考价值。 |
| 7 | [leezythu/Awesome-Harness-Self-Improvement](https://github.com/leezythu/Awesome-Harness-Self-Improvement) | 200 | *A curated reading list on harness engineering for recursive self-improvement of LLM agents (EN/ZH).* | 2026-07-08 16:05 · 148 / 12 · MIT | **真实**。按 Lilian Weng 的分类组织论文与代码，中英双语。适合作为持续跟踪清单。 |
| 8 | [lobehub/awesome-rsi](https://github.com/lobehub/awesome-rsi) | 200 | *A curated research map of Recursive Self-Improvement (RSI): models, agents, harnesses, embodied systems, automated AI R&D, benchmarks, and safety.* | 2026-08-11 11:59 · 1175 / 101 · CC0-1.0 | **真实**。覆盖面比「只谈 Harness」更广，包含权重层、具身、安全与评测。 |
| 9 | [Prism-Shadow/awesome-rsi](https://github.com/Prism-Shadow/awesome-rsi) | 200 | *An Open Index of RSI Papers* | 2026-08-13 17:30 · 678 / 46 | **真实**。以论文索引为主，可与 lobehub 清单互补。 |

补充（非用户原链，核实中遇到的重定向）：`https://github.com/Liuziyu77/Awesome-RSI` 会转到 [Valen-Team/Awesome-RSI](https://github.com/Valen-Team/Awesome-RSI)（35 Star）。

### 1.2 博客、论文与官方文章

| # | 用户给出的链接 | HTTP | 核实结果 |
| --- | --- | ---: | --- |
| 10 | [lilianweng.github.io/posts/2026-07-04-harness/](https://lilianweng.github.io/posts/2026-07-04-harness/) | 200 | **真实**。标题 *Harness Engineering for Self-Improvement*，作者 Lilian Weng，日期 2026-07-04，Lil'Log 正式文章。将 Harness 优化分成五个递进层次：Context Engineering → Workflow Design → Self-Improving Harness → Evolutionary Search → Joint Optimization with Model Weights。设计模式强调工作流自动化、文件系统作为持久记忆、子 Agent / 后台任务。风险部分明确写了弱评估器、Reward Hacking、多样性崩塌、记忆生命周期和人类监督不足。用户资料中的「五层分类」与原文一致。 |
| 11 | [arxiv.org/abs/2609.24972](https://arxiv.org/abs/2609.24972) | 200 | **真实**。*RRSI: Regularized Recursive Self-Improvement of Agent Harnesses*。作者 Peng Xia, Rujun Han, Zifeng Wang, Yanfei Chen 等（含 Tomas Pfister, Chen-Yu Lee）。提交 2026-09-21，修订 v3 于 2026-10-04 10:18（Asia/Shanghai）。摘要要点：无约束进化会在 evolve set 上过拟合，OOD 增益缩小甚至消失；RRSI 用退火编辑预算约束提案，用 Critic + 剪枝约束选择；最多 +6.0（evolve split）、+4.3（五个 OOD benchmark），策略 token 约少 30%。代码即 google-research/rrsi。 |
| 12 | [arxiv.org/abs/2607.15524](https://arxiv.org/abs/2607.15524) | 200 | **真实**。*Recursive Harness Self-Improvement*（RHI）。作者 Hyunin Lee, Jinglue Xu, Jeffrey Seely, Donghyun Lee, Matei Zaharia, Yujin Tang。提交 2026-07-17。Harness 被表示为提示词级的循环规范，用修订历史的成对反馈迭代。30 个合成 ML 研究任务上，少量迭代让低推理力度 Agent 超过对应的最大推理配置，推理成本最多降 60%。注释写明本文只覆盖「模型–Harness 共同进化」的前半段（先优化 harness / 轨迹质量）。用户资料基本准确。 |
| 13 | [arxiv.org/abs/2611.18856](https://arxiv.org/abs/2611.18856) | 200 | **真实**。*Self-Improvement Memory Enables Continual Recursive Self-Improvement*。作者 Xin Yu, Fei Xia, Jiaqi Pan 等。提交 2026-11-13，v2 于 2026-11-30 01:52（Asia/Shanghai）。SIM 是给 **Harness 优化器** 用的记忆，不是给任务策略模型用的：按复发问题归类编辑，记录理由、预期/实测结果与评估上下文。跨数据集、跨模型延续时优于「只带上一个 harness」或「只带根因」。编码域 10 次独立源运行的配对延续平均 +2.36 分（p=0.003）。 |
| 14 | [openreview.net/pdf?id=Q9AHmuAk4Y](https://openreview.net/pdf?id=Q9AHmuAk4Y) | 403 / 校验页 | **论文实体存在，指定 PDF 链接本次无法直接读取**。匿名 curl 得到 403（*Access to this page is restricted*）；带 gzip 的请求被转到 OpenReview 浏览器校验页（`/challenge?redirect=...`），未能取得 PDF 或 forum 正文。交叉验证：官方站点 [harness-rsibench.com](https://harness-rsibench.com/) 与 [文档](https://harness-rsibench.com/docs/) 明确描述 RSIBench——冻结权重，Agent 阅读训练轨迹并修改自身开源 Pi harness，只用 train-side gate 接受候选，最终在未接触的 test split 上报告 `ΔRSI = test(A_last) − test(A0)`。二次来源将其记为 ICLR 2027 投稿 *RSIBench: Can AI Agents Improve Their Own Harnesses?*。在未打开 OpenReview 正文前，不把评审状态或文中具体数字当作已核原文。 |
| 15 | [deepmind.google/discover/blog/alphaevolve-...](https://deepmind.google/discover/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) | 200（重定向） | **真实，URL 有官方重定向**。`/discover/blog/...` 301 到现行地址 [deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/)。标题 *AlphaEvolve: A Gemini-powered coding agent for designing advanced algorithms*。对应白皮书 [arXiv:2506.13131](https://arxiv.org/abs/2506.13131)（2025-06-16）：用 LLM 直接改代码，由评估器反馈驱动进化；内部用过数据中心调度、加速器电路简化、以及加速 AlphaEvolve 自身依赖的 LLM 训练；并给出 4×4 复数矩阵乘法 48 次标量乘（改进 Strassen 设定下 56 年的纪录）。官方 PDF：[AlphaEvolve.pdf](https://storage.googleapis.com/deepmind-media/DeepMind.com/Blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/AlphaEvolve.pdf)。进化库受 MAP-Elites + 岛屿种群启发。 |

### 1.3 对用户两段资料的修正意见

总体判断：**链接几乎全部真实，不是幻觉清单**；机制描述大部分站得住，但有几处需要收窄：

1. **OpenRSI 不是「冻结权重、只改脚手架」的纯 Harness 进化器**。它是 AI4AI 全栈（环境 + 算子学习 + 搜索 + 后训练模型），四个算子既是推理动作也是训练动作。
2. **不要把 Google 内部生产蓝图说成已经开源**。公开可见的是 RRSI、Harness² 和 AlphaEvolve 白皮书/博客。内部 Borg/TPU/训练内核优化是 AlphaEvolve 论文中的应用声明，不是可下载的内部管线源码。
3. **GaryTang32/RSI、RSI-Flow 是真实但小的工程**，适合读设计，不适合当成「工业级已验证平台」。
4. **RSIBench 的 OpenReview PDF 不能在未登录/未过校验时当稳定引用**；对外文档请同时给出 [harness-rsibench.com](https://harness-rsibench.com/)。
5. **AlphaEvolve 请使用 `/blog/` 现行链接**。

## 2. 补充调研：2025–2026 仍有工程参考价值的标杆

下列项目均在本次检索中访问到仓库或论文，用于补全「通用适配 / 进化档案 / 工作流搜索 / 提示优化」拼图。Star 同样是 2026-12-03 快照。

| 项目 / 论文 | 链接 | 快照 | 它实际进化什么 | 对「适配任意工程」的价值 |
| --- | --- | --- | --- | --- |
| OpenEvolve | [GitHub](https://github.com/algorithmicsuperintelligence/openevolve) | 2025-05-15 创建 · 7923 / 1250 · Apache-2.0 | 用 `EVOLVE-BLOCK` 标记的程序片段；MAP-Elites + 岛屿种群 + LLM ensemble | 目前最成熟的 AlphaEvolve 开源复现。只要你能写出评分函数，就能进化一段代码。通用性来自「可打分的程序」而不是「特定 Agent 框架」。 |
| Darwin Gödel Machine (DGM) | [GitHub](https://github.com/jennyzzt/dgm) · [arXiv:2505.22954](https://arxiv.org/abs/2505.22954) | 2568 / 472 · Apache-2.0 | **改自己的编码 Agent 代码**，并用 SWE-bench / Polyglot 做经验验证；维护多样 Agent 档案树 | 真正的「自我修改 + 经验门控」。SWE-bench 20%→50%，Polyglot 14.2%→30.7%（论文数字）。强调沙盒与人工监督。 |
| ShinkaEvolve | [GitHub](https://github.com/SakanaAI/ShinkaEvolve) · [arXiv:2509.19349](https://arxiv.org/abs/2509.19349) | 1567 / 304 · Apache-2.0；ICLR 2026 | 程序种群；LLM 作为变异算子；并行评估（本地或 Slurm）；岛屿间知识迁移 | 样本效率更高的程序进化。2026 年已提供 CLI / agent skills（`shinka-convert`、`shinka-run`），可把已有仓库转成可进化任务。 |
| Meta-Harness | [GitHub](https://github.com/stanford-iris-lab/meta-harness) · [arXiv:2603.28052](https://arxiv.org/abs/2603.28052) | 2026-04-15 13:31 · 1831 / 182 · MIT | 任务相关的 **harness 源代码**（存取、检索、展示给模型的代码） | 外循环用编码 Agent 读「历史候选的源码、分数、轨迹」再提案。论文报告在分类、数学推理、Terminal-Bench 2 上超过手工脚手架。已有第三方把方法迁到法律、视频检索等域。 |
| GEPA | [GitHub](https://github.com/gepa-ai/gepa) · [arXiv:2507.19457](https://arxiv.org/abs/2507.19457) | 7679 / 643 · MIT | 提示词、代码及其他文本构件；与 DSPy 深度集成 | **Adapter 模式**最清晰：把任意系统接到「提案—执行—反馈—帕累托选择」。适合作为 SimpleRSI 里 Mutator 的一个策略插件，而不是整个管线。 |
| ARSI | [GitHub](https://github.com/ARSI-LAB/ARSI) | 2026-11-01 15:57 · 91 / 20 · Apache-2.0 | 由 Recipe 声明的 Application（Harness、推理参数、算子等） | 口号就是 *Make Everything RSI-able*。`recipe.yaml` 把优化对象、策略、评估器、编辑边界和预算连在一起；内置 Harness²、WikiSkill、GEPA 等策略。这是最接近「声明式接入任意工程」的框架之一，但项目较新、生态仍小。 |
| Gear | [GitHub](https://github.com/rsi-gear/gear) | 2026-08-18 13:35 · 570 / 46 · MIT | 指令、工具/hook、Skill/工作流、上下文管理（权重训练仍实验中） | 经典内外环：内环跑任务出轨迹，外环 Meta Agent 改 harness。强调「只进化你授权的组件」。 |
| Proteus | [GitHub](https://github.com/proteus-evolve/Proteus) | 2026-08-17 18:09 · 116 / 11 · MIT | 文本构件、playbook、记忆或源码；优化器 / 运行时 / 评估协议可独立配置 | *Self-evolution for any agent harness*。优化器 harness 和受试 harness 可以不是同一个（例如用 Codex 改候选，用 Pi 跑任务）。评估可组合 verifier、judge、隐藏测试。 |
| ADAS / Meta Agent Search | [GitHub](https://github.com/ShengranHu/ADAS) · [arXiv:2408.08435](https://arxiv.org/abs/2408.08435) | 1672 / 243 · Apache-2.0 · ICLR 2025 | 用代码发明新的 Agent 设计 | 搜索空间是「agent 程序」本身。适合理解「元 Agent 写 Agent」，不等于通用工程 CI 管线。 |
| AFlow | [GitHub](https://github.com/FoundationAgents/AFlow) · [arXiv:2410.10762](https://arxiv.org/abs/2410.10762) | 643 / 99 · MIT · ICLR 2025 Oral | 代码化的 Agent 工作流图，MCTS 搜索 | 把工作流当程序来搜。对「Workflow 组件」的变异与经验树有参考价值。 |
| AlphaEvolve（官方） | [博客](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) · [arXiv:2506.13131](https://arxiv.org/abs/2506.13131) · 结果仓 [alphaevolve_results](https://github.com/google-deepmind/alphaevolve_results) | 白皮书 2025-06 | 算法/系统代码；多评估器；进化数据库 | 工业级方法论来源。开源的是结果与白皮书，不是完整内部平台。 |
| RSIBench | [官网](https://harness-rsibench.com/) · [文档](https://harness-rsibench.com/docs/) | 文档可访问 | 不提供算法，提供「能否改进自身 harness」的评测协议 | 训练/测试隔离、注册可编辑模块、build+smoke、累积锚点回归、轨迹复盘、hold-out RSI lift。这些协议应直接写进 SimpleRSI 的 Gate。 |
| Agent Lightning | [GitHub](https://github.com/microsoft/agent-lightning) · [文档](https://microsoft.github.io/agent-lightning/stable/) · [v1.0 报告 arXiv:2608.17528](https://arxiv.org/abs/2608.17528) · [2025 论文 arXiv:2508.03680](https://arxiv.org/abs/2508.03680) | 2025-06-18 15:28 创建 · 2026-12-04 快照 19030 / 1738 · MIT · `1.0.3` | **v1.0 主线改模型权重**（Harnessed Agentic RL）；同仓库 Skill 可改 prompt/tool/workflow/model/settings；v0.x 另有 APO | 不要当成冻结权重的 RSI 内核。可借鉴：OpenAI 兼容代理做零改动接入、rollout/reward 事件、K8s 隔离与防 Reward Hacking。详细见 [04-agent-lightning.md](./04-agent-lightning.md)。 |
| Prime Agent | [GitHub](https://github.com/PrimeIntellect-ai/prime-agent) · [博客](https://www.primeintellect.ai/blog/prime-agent) · [arXiv:2608.23552](https://arxiv.org/abs/2608.23552) · 方法文 [arXiv:2605.09998](https://arxiv.org/abs/2605.09998) | 2026-05-08 09:42 创建 · 2026-12-04 晚间快照 23015 / 2541 · MIT · 稳定版 `0.10.7` | **冻结权重**，`/refine` 小步 CRUD 补充 prompt / memory / skill / subagent / factory；基座系统提示不可变；有快照回滚。自治模式才有用户定义的 shell gate。同组织 `verifiers` / `prime-rl` 是旁边的 RL 训练栈。 | 目前最完整、可安装的自我改进编码/研究 Agent。可拆 Continual Harness 状态模型与回滚历史，**不要当 SimpleRSI 内核**（`/refine` 没有密封 hold-out）。详见 [07-prime-agent-and-similar.md](./07-prime-agent-and-similar.md)。 |

## 3. 核心架构对照（读代码前先看这一张表）

| 能力 | RRSI | Harness² | OpenEvolve / Shinka / AlphaEvolve | DGM | Meta-Harness / GEPA / ARSI / Proteus / RSI-Flow |
| --- | --- | --- | --- | --- | --- |
| 冻结模型权重、改外围系统 | 是 | 是 | 通常是（进化的是程序） | 是（改 Agent 代码） | 是（OpenRSI/部分 Gear 路线会同时碰权重，需单独标注） |
| 隔离执行 | git worktree，每候选一分支 | 任务级并行探针；需自行限制网络以防泄漏 | 本地或集群并行评估 | 明确要求沙盒 | Proteus/ARSI/RSI-Flow 以实例或 workspace 隔离 |
| 确定性门控 | 噪声地板、成本规则、领域 guards；Critic 先筛泄漏 | 无 GT 时用行为对比；最终仍有 benchmark judge | 用户提供的评分函数 / 编译器 / 模拟器 | 基准测试经验验证 | GEPA/RRSI 风格可选；RSIBench 强调 train gate + 隐藏 test |
| 防过拟合 | 泄漏审查、剪枝、OOD 报告、编辑预算 | 元级只沉淀有证据的 lesson | 多样性格子，避免单点刷分 | 档案树保留多路径 | hold-out、隐藏测试、密封集（GaryTang / RSIBench） |
| 进化档案 | 完整编辑历史 JSONL，不一定是 MAP-Elites | 任务后保留采纳的 harness 与 lessons | MAP-Elites + 岛屿 | 分支树档案 | Proteus 可视化候选；SIM 记忆可外挂 |
| 通用适配 | `Domain` + 起始 harness | 绑定专业 benchmark / 执行器 | 评分函数 + 代码块标记 | 主要是编码 Agent | **最强**：Recipe / Adapter / 三分离契约 |

## 3.1 与 Agent Lightning 的对照（2026-12-04 增补）

上表比较的是「冻结权重、进化 Harness/程序」的系统。[Agent Lightning](https://github.com/microsoft/agent-lightning) 不适合直接填进同一列：它的 v1.0 核心循环是 **用真实 Harness 收集轨迹、再用 verl 更新策略权重**。Harness 参与训练，但通常不被当成搜索对象。

| 能力 | Agent Lightning v1.0 主线（RL） | Agent Lightning Skill（同仓库） | RRSI / OpenEvolve / GEPA 一类 |
| --- | --- | --- | --- |
| 主要改什么 | 模型权重（policy） | 提示、工具、工作流、模型选择、其它设置 | Harness / 程序 / 提示，权重默认冻结 |
| 是否改权重 | 是，这是训练目标 | 可以换模型，但主路径是改 Agent 代码与配置 | 通常否 |
| 隔离执行 | 本地进程或 Kubernetes Job；编码示例建议网络策略 | 取决于所用编码 Agent 与 benchmark 环境 | git worktree / 沙盒 |
| 门控 | 验证集 rollout；缺少正式的「harness diff 合并门」 | 强调不可变 scorer、hold-out、开发预算与部署成本分离 | 噪声带、泄漏审查、hold-out、编辑预算 |
| 防 Reward Hacking | 编码示例：隐藏 `.git`、拦截 git/pip/下载/改测试、建议只允许访问 Gateway | 禁止把 hold-out 标签暴露给部署路径；scorer 视为不可变测量面 | Critic、forbidden 路径、密封测试 |
| 通用适配 | 把 Agent 的 OpenAI 兼容 endpoint 指到 Gateway，几乎零改代码 | 给编码 Agent 一份可编辑 Agent + benchmark | Domain / Adapter / `rsi.yaml` |
| 对 SimpleRSI | 后期可选的 RL 训练后端，不是替代内核 | 可借鉴为 Mutator 工作方式 | 内核主要参考对象 |

## 3.2 与 Prime Agent 的对照（2026-12-04 增补）

[Prime Agent](https://github.com/PrimeIntellect-ai/prime-agent) 可以放进「冻结权重、改 Harness」这一列，但它是**在线产品循环**，不是 RRSI 那种隔离候选 + 密封门控的研究管线。详细拆解见 [07](./07-prime-agent-and-similar.md)。

| 能力 | Prime Agent `/refine` | RRSI / OpenEvolve / GEPA 一类 | Agent Lightning v1.0 |
| --- | --- | --- | --- |
| 主要改什么 | 补充 harness（prompt notes、memory、skill、subagent、factory） | Harness / 程序 / 提示 | 模型权重 |
| 是否改权重 | 否（旁路才是 prime-rl） | 通常否 | 是 |
| 基座提示 | 不可变 | 视项目而定；Continual Harness 论文实现可以重写系统提示 p | 不搜索 harness |
| 隔离执行 | worker/kernel 生命周期隔离，**不是**安全沙盒 | git worktree / 沙盒 | 进程或 K8s Job |
| 门控 | 结构校验 + 模型写的 evidence；`/autonomous` 才有用户 shell gate；历史可回滚 | 噪声带、泄漏审查、hold-out、编辑预算 | 验证集 rollout |
| 通用适配 | 自身就是编码/评测 Agent，不是 `rsi.yaml` | Domain / Adapter / Recipe | 把 endpoint 指到 Gateway |
| 对 SimpleRSI | 完整 Agent 参考与 Mutator 插件，不是内核 | 内核主要参考对象 | 后期可选 RL 后端 |

## 4. 几个值得拆源码的入口（按优先级）

1. **RRSI**：`rrsi/schedule.py`（退火预算）、`rrsi/critic.py`（泄漏审查）、`rrsi/selection.py`（非补偿门控）、`rrsi/history.py`（归因与剪枝）、Domain 适配器。这是防过拟合写得最完整的开源实现。
2. **RSI-Flow / ARSI / Proteus / GEPA Adapter**：看它们如何把「目标系统」抽象成插件，这是 SimpleRSI 要做「适配任何工程」的直接样本。
3. **OpenEvolve**：MAP-Elites、岛屿迁移、`EVOLVE-BLOCK`、评估器接口——适合作为 Archive + Runner 的参考实现。
4. **DGM**：自我修改与档案树，以及安全告诫（执行模型生成代码）。
5. **GaryTang32/RSI 的 Guarded Loop**：体量小，但把「噪声校准 + 密封 hold-out + 审计轨迹」收成一条可运行的技能，适合 MVP 抄结构。
6. **Agent Lightning（按需，不要当第一优先）**：v1.0 看 `agentlightning/server`、`controller`、`verl` 与 [Basics](https://microsoft.github.io/agent-lightning/stable/05-basics/)——学的是轨迹采集与 RL 更新，不是 harness 搜索。编码 Agent 示例的 [Preventing Reward Hacking](https://microsoft.github.io/agent-lightning/stable/75-example-coding-agent/) 与 [skills/](https://github.com/microsoft/agent-lightning/tree/main/skills) 更接近 SimpleRSI。完整核实见 [04-agent-lightning.md](./04-agent-lightning.md)。
7. **Prime Agent（按需，当完整 Agent 参考）**：看 `crates/pa-core/src/refinement/`（plan/apply/rollback）与 `crates/pa-core/src/autonomous/gates.rs`。学的是类型化 harness 状态与回滚历史，不是 SimpleRSI 的 Gate。完整核实见 [07-prime-agent-and-similar.md](./07-prime-agent-and-similar.md)。

下一篇文档把这些机制拆成可复用的工程模块，再在第 03 篇给出 SimpleRSI 的接口与路线图。Agent Lightning 的机制对照见第 02 篇增补节与第 04 篇专章；Prime Agent 见第 07 篇。

## 5. 2026-12-04 再增补：Hugging Face 与个人 RSI Agent

### Hugging Face 博客（详见 [05-huggingface-rsi.md](./05-huggingface-rsi.md)）

官方与员工文章的主线是 **Agentic RL**：在真实 Harness 或沙盒里用 TRL / OpenEnv / GRPO（及 DAPO 等变体）更新模型或 LoRA，例如 [harness adapters](https://huggingface.co/blog/harness-adapters-at-scale)、[A curriculum for post-training agents](https://huggingface.co/blog/huggingface/train-agents)、[OpenEnv 介绍](https://huggingface.co/blog/openenv)、[16 个开源 RL 库综述](https://huggingface.co/blog/async-rl-training-landscape)。这与「冻结权重进化脚手架」不是同一层。

明确讨论 RSI 或 Harness 进化的，主要是社区文：[RI Is Not RSI](https://huggingface.co/blog/daicelabs/ri-is-not-rsi)（要区分 RI 与 RSI，并做受保护对照）、[Reef](https://huggingface.co/blog/quao627/your-inference-server-is-secretly-a-learner-reef)（推理中采集经验，Harness 与权重都可进化，配套 [Human-Agent-Society/reef](https://github.com/Human-Agent-Society/reef)）、[RoboRSI](https://huggingface.co/blog/sensenova/roborsi)（模型–Harness 共进化消融）。检索范围内**没有**官方 HF 博客评述或复现 OpenEvolve / DGM / GEPA / AlphaEvolve。

| 资料 | 类别 | 对 SimpleRSI |
| --- | --- | --- |
| HF 官方 Agentic RL 系列 | 改权重 / 环境奖励 | 后期 RL 分支的选型，不是内核 |
| Daice Labs《RI Is Not RSI》 | 评测概念 | 不要只用训练分宣称 RSI |
| Reef / RoboRSI | Harness + 权重 | 可看版本化发布与分路径报告 |
| distilabel 合成数据文 | 数据飞轮 | 独立评判可借鉴，不要叫 RSI |

### 个人 RSI Agent（详见 [06-personal-rsi-agents.md](./06-personal-rsi-agents.md)）

**校正（2026-12-04 晚）**：此前写「没有成熟的日常个人 RSI 助手」仍然适用于「又好用又有密封 hold-out」。但 [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) 是目前最接近可安装的自我改进编码/研究 Agent（`/refine` 改补充 harness，门控弱于 RRSI），见 [07](./07-prime-agent-and-similar.md)。Skill 循环最接近的仍是 [autoharness](https://github.com/tigerless-labs/autoharness)、[Letta Skill Learning](https://www.letta.com/blog/skill-learning/)、以及带人审门但项目很小的 [cedricziel/assistant](https://github.com/cedricziel/assistant)。OpenHands / Aider / Goose 经 README 核查，不能算自改进脚手架。
