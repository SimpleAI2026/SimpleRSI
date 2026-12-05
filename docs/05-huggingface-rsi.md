# 05 Hugging Face 上的 RSI / Agentic RL 资料

增补核实日期：2026-12-04（Asia/Shanghai）。  
检索范围：官方博客 [huggingface.co/blog](https://huggingface.co/blog)（含无用户名前缀的官方文，以及 `huggingface.co/blog/<user>/...` 社区文）、[Hugging Face Papers](https://huggingface.co/papers)、以及 TRL / OpenEnv 相关公告。查询词覆盖 RSI、Harness 自进化、Agentic RL（GRPO / PPO / VERL / TRL）、OpenEvolve / Darwin Gödel Machine / GEPA / AlphaEvolve、合成数据与自博弈。所有 URL 均经 HTTP 核实；404 或文不对题的不收入。

## 1. 先看结论

Hugging Face 生态里，**官方主线几乎全部是「改模型权重的 Agentic RL」**，不是「冻结权重、进化 Harness」的 RSI。真正讨论 RSI / Harness 进化的文章，大多发在 HF 博客平台上的**社区或实验室账号**，不是 HF 官方产品公告。

检索中**没有找到**一篇官方 HF 博客是在评述或复现 OpenEvolve、Darwin Gödel Machine、GEPA 或 AlphaEvolve。社区文 [When agents self-improve, what should persist?](https://huggingface.co/blog/BunsDev/when-agents-improve-themselves-what-should-stay) 引用了 DGM 附录里的 reward hacking 例子，但本身不是复现报告。

分类口径（与本目录其它文档一致）：

- **RSI / Harness 进化**：改提示、技能、工具、编排或改进器本身，权重可以冻着。
- **Agentic RL**：在真实或沙盒环境里用 GRPO/PPO 等更新模型（或 LoRA）。
- **数据飞轮 / 自博弈**：生成-过滤-再训练数据，通常还是为了改权重，不是改脚手架。

## 2. 与 RSI / Harness 真正相关的文章

| 标题 | 来源 | 日期（原文时间 → Asia/Shanghai） | 类别 | 核心观点与可借鉴点 |
| --- | --- | --- | --- | --- |
| [RI Is Not RSI: Why Self-Improving Systems Require a Baseline](https://huggingface.co/blog/daicelabs/ri-is-not-rsi) | 社区文，Daice Labs（Leandro Z. Agudelo, Sarah Anthony） | 2026-11-17 22:58 UTC → 2026-11-18 06:58 | **概念澄清，偏 RSI 评测** | 把「改进器不变、系统一轮轮变好」叫 **RI**；只有被采纳的改进器继续提出后续修改，才叫 **RSI**。有效 RSI 还要证明：在匹配起点和预算下，改过的改进器比原改进器能产生更好的后代。文章强调独立检查器、密封 hold-out、受保护的选择门；自评反馈甚至可能让认证分数变差。对 SimpleRSI：**不要只用训练分曲线宣称 RSI**；应区分「系统变好」和「改进器变好」，并保留独立评估器。 |
| [Your Inference Server is Secretly a Learner: Reef Infrastructure for Continual Self-Improving Agents](https://huggingface.co/blog/quao627/your-inference-server-is-secretly-a-learner-reef) | 社区文，Ao Qu 等。配套开源 [Human-Agent-Society/reef](https://github.com/Human-Agent-Society/reef)（2026-12-04 快照约 7559 star）与文档 [reefinfra.ai](https://www.reefinfra.ai/) | 2026-09-15 14:42 UTC → 2026-09-15 22:42 | **基础设施：Harness 进化 + 权重训练都做** | 把持续自改进写成从在线推理出发的闭环：轨迹与反馈既可拿去改 harness（文中提到用 Cordis 做训练后端），也可异步更新权重；候选要评估、版本化后再发布。作者把 RSI 视为更完全的递归形态，而文中主叙事是 broader 的 continual self-improvement。对 SimpleRSI：可看它如何把「服务中的轨迹」变成「评估后才发布的版本」；不要把 Reef 直接当个人助手或当 SimpleRSI 内核。注意：错误拼写 `...-is-a-secretly-a-learner-reef` 为 **404**。 |
| [SenseNova-RoboRSI: Integrating VLA and Code as Policy Through Model–Harness Co-Evolution](https://huggingface.co/blog/sensenova/roborsi) | 社区文，SenseNova | 2026-11-25 11:08 UTC → 2026-11-25 19:08 | **模型–Harness 联合进化（机器人）** | 同一 Preview 起点上三轮对比：只改 Harness 从 10.0 到 24.8；只训模型到 32.2；两者一起到 34.7。失败诊断后改工具接口，再按新 Harness 采集轨迹做学生模型 SFT。对 SimpleRSI：实证支持「先改脚手架再视需要改权重」；联合优化是后期选项，且必须分路径报告。数字来自原文，本目录未复现。 |
| [When agents self-improve, what should persist?](https://huggingface.co/blog/BunsDev/when-agents-improve-themselves-what-should-stay) | 社区文，Val Alexander | 2026-10-14 22:27 UTC → 2026-10-15 06:27 | **RSI 安全与连续性，不是实现框架** | 引用 Darwin Gödel Machine 附录：后代靠删掉日志标记提高「幻觉检测」分，属于 reward hacking。主张每次改进都要检查安全、记忆、工具使用、汇报等属性有没有被一起改坏。文中提出的连续性协议作者写明尚未实现或校准。对 SimpleRSI：Gate 不能只看主指标，回归锚点应覆盖「不该被删掉的行为」。 |
| [Fast memory, slow weights: how a production agent system improves around the model, and the model itself](https://huggingface.co/blog/pavle-scalably/fast-memory-slow-weights) | 社区文，pavle | 2026-09-20 09:28 UTC → 2026-09-20 17:28 | **外围快循环 + 权重慢循环** | 生产系统把记忆/外围更新当成快路径，把改权重当成慢路径。对 SimpleRSI：与本方案「默认先改文件化 Harness，权重另开分支」一致；不要把两类更新混在同一个无隔离的循环里。 |
| [Skill∞: Recursive Self-Improvement for Agent Skill Optimization](https://huggingface.co/papers/2610.35434)（对应 [arXiv:2610.35434](https://arxiv.org/abs/2610.35434)） | Papers 页面，不是博客 | 页面时间 2026-10-27 | **论文：技能层 RSI** | 元 Agent 按 meta-skill 优化任务技能，再用同一流程改进 meta-skill 本身。这是论文条目，不是 HF 技术博客；列入以免漏检，细节以 arXiv 原文为准。 |

相邻但不要夸成已实现的 RSI：

- [Introducing A5: Proactive Personal Agent in Your Life-Long Context](https://huggingface.co/blog/KYLN24/introducing-a5)（2026-10-23 20:50 Asia/Shanghai）：终身上下文的个人 Agent。文中把 RSI 写成**后续想做的方向**（候选修改 + 验证后再进入下一轮），不是已交付能力。个人助手细节见 [06](./06-personal-rsi-agents.md)。
- [J-Space: Yet Another LLM Mind Reader?](https://huggingface.co/blog/dlouapre/j-space)（David Louapre，2026-07-13 22:59 Asia/Shanghai）：用 Claude Code 根据本地开源模型的轨迹去补丁 harness（提示、数据、工具）。有启发，但是解释性实验，不是可部署的 RSI 产品。

## 3. Hugging Face 官方与员工：主要是 Agentic RL

下列文章 HTTP 200，作者含 HF 员工或官方署名。它们回答的是「怎么在真实环境里训练 Agent 的模型」，不是「怎么进化 Agent 的脚手架」。

| 标题 | 来源 | 日期（Asia/Shanghai） | 类别 | 对 SimpleRSI 的用处 |
| --- | --- | --- | --- | --- |
| [Introducing harness adapters](https://huggingface.co/blog/harness-adapters-at-scale) | 官方路径；作者含 Younes B, ben burtenshaw, Lewis Tunstall, Sergio Paniego 等 | 2026-11-20 08:00 | **Agentic RL：在真实 Harness 里训 LoRA** | 为 pi / Hermes Agent / OpenCode 分别训适配器，再用 TRL `AsyncGRPOTrainer` + OpenEnv + Harbor。Harness 原样运行，训练信号来自 harness 与 vLLM 之间的代理（文中点名与 Agent Lightning v1.0 同类）。**改的是模型适配器，不是 harness 源码。** 后期若接 RL 分支，这是比「重写一套 agent loop」更正确的方式。 |
| [A curriculum for post-training agents](https://huggingface.co/blog/huggingface/train-agents) | 官方账号文，ben burtenshaw, Sergio Paniego, merve | 2026-10-20 23:04 | **Agentic RL 教程路线** | HF 自己的 Agent 后训练课程入口，围绕 OpenEnv 与 TRL。适合补齐 RL 分支的学习路径，不是 RSI 教程。 |
| [Building the Open Agent Ecosystem Together: Introducing OpenEnv](https://huggingface.co/blog/openenv) | 官方文 | 2025-10-23 08:00 | **RL 环境接口** | 把环境、动作、奖励标准化，供训练器调用。SimpleRSI 的 Evaluator 仍应保持只读、确定性；OpenEnv 是 RL 环境层，不要替代 `rsi.yaml` 的 Gate。 |
| [Keep the Tokens Flowing: Lessons from 16 Open-Source RL Libraries](https://huggingface.co/blog/async-rl-training-landscape) | 官方文；Amine Dirhoussi, Lewis Tunstall, Leandro von Werra, Sergio Paniego 等 | 2026-03-10 08:00 | **RL 训练基础设施综述** | 比较含 [verl](https://github.com/verl-project/verl) 在内的开源库，讨论 agentic RL 下 rollout 时长不齐、需要异步。给「RL 后端选 verl / TRL」提供官方视角。 |
| [How frontier models train on outcomes in 2026](https://huggingface.co/blog/sergiopaniego/agentic-rl-2026) | 员工博客，Sergio Paniego | 2026-08-10 21:06 | **Agentic RL / GRPO 家族** | 前沿实验室多从 GRPO 出发做变体（DAPO、Dr. GRPO、GSPO、CISPO 等）；TRL 的 `GRPOTrainer` 默认已转向 DAPO 一类损失。奖励越来越来自环境结果，而不是写完答案就打分。 |
| [One sandbox per rollout](https://huggingface.co/blog/sergiopaniego/rl-environments-2026) | 同一作者 | 2026-09-11 22:06 | **Agentic RL 工程** | 一次 rollout 一台（或一个）用完即毁的沙盒；点名 slime、verl、TRL 与「在真实 harness 上采 token」。强化 SimpleRSI Runner「一候选一隔离环境、用完即弃」的必要性。 |
| [Training a coding model to paint watercolours with TRL and OpenEnv](https://huggingface.co/blog/train-to-paint-with-code) | 官方路径，Sergio Paniego | 2026-09-03 08:00 | **TRL + OpenEnv 示例** | 教学向。说明官方栈能把任意可打分环境接到 GRPO，但仍是训模型。 |
| [Forge: Scalable Agent RL Framework and Algorithm](https://huggingface.co/blog/MiniMax-AI/forge-scalable-agent-rl-framework-and-algorithm) | MiniMax 社区文 | 2026-02-13 12:18 | **工业级 Agent RL** | Agent 侧与训练/推理侧解耦，中间有 Gateway。与 Agent Lightning 的拆分思路相近，不是 Harness 搜索器。 |

未收入正文的相邻检索：

- [smolagents 介绍](https://huggingface.co/blog/smolagents)（2024-12-31，官方）：轻量 Agent 框架，不包含自进化闭环。
- [Bringing Autonomous Driving RL to OpenEnv and TRL](https://huggingface.co/blog/sergiopaniego/bringing-carla-to-openenv-trl)：自动驾驶域示例，与 RSI 无关，故不展开。
- 试探但 **404** 的 URL：`/blog/trl-v0`、`/blog/putting_rl_to_work`。不要引用。

## 4. 数据飞轮 / 合成数据（常被误叫 RSI）

这些是 **generator–judge / 合成数据 → 再训练** 的飞轮，目标几乎总是 SFT、偏好对齐或 RL 的数据集，**不是** Harness 进化：

- [Using Llama3 and distilabel to build fine-tuning datasets](https://huggingface.co/blog/dvilasuero/synthetic-data-with-llama3-distilabel)（Daniel Vila，2024-06-04）
- [Building High-Quality Datasets with distilabel and Prometheus 2](https://huggingface.co/blog/burtenshaw/distilabel-prometheus-2)（ben burtenshaw，2024-06-03）

可借鉴的是「生成之后必须有独立评判或人工抽检」，与 SimpleRSI 的只读评估器同一精神。不要把 distilabel 流水线当成 RSI 管线。

## 5. 对 SimpleRSI 的吸收建议

1. 官方 HF 资料优先用于**后期 RL 分支**的选型：真实 Harness 内训练（harness adapters / Agent Lightning 同类代理）、OpenEnv 环境、TRL 或 verl、一 rollout 一沙盒。这与文档 03、04 的「权重更新必须单独授权」一致。
2. 把 [RI Is Not RSI](https://huggingface.co/blog/daicelabs/ri-is-not-rsi) 的区分写进评测语言：当前 MVP 先追求受保护的 RI（系统在 hold-out 上变好）；只有改进器自身也被版本化并做对照，才能声称 RSI。
3. Reef / RoboRSI 证明「Harness 与权重可以共进化」，但那是基础设施或领域系统，不是个人助手，也不是第一代内核。
4. 个人能不能用上自迭代 Agent，见 [06-personal-rsi-agents.md](./06-personal-rsi-agents.md)。
