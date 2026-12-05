# 04 Agent Lightning：核实、机制与在 SimpleRSI 中的位置

增补核实日期：2026-12-04（Asia/Shanghai）。  
对象：[https://github.com/microsoft/agent-lightning](https://github.com/microsoft/agent-lightning)。  
本文是对既有 01–03 的专章补充，不改写 SimpleRSI「冻结权重、进化文件化 Harness」的主方案。

## 1. 结论先讲清楚

**Agent Lightning 的主线是 RL，不是 RRSI 那种 RSI。v1.0 明确改模型权重。**

更细一点：

| 路径 | 是否在当前 main（v1.0.3） | 优化对象 | 改不改权重 |
| --- | --- | --- | --- |
| Harnessed Agentic RL（Trainer + Gateway + Controller） | 是，这是官方主线 | 策略模型（policy） | **改。** Trainer 在 `verl` 上更新权重 |
| [Agent Lightning Skill](https://github.com/microsoft/agent-lightning/tree/main/skills) | 是，同仓库独立技能包 | 另一 Agent 的 prompt / tool / workflow / model / settings | 主路径是改代码与配置；动作空间里**允许换模型**，但不是 `run_ppo` 那种梯度更新 |
| v0.x [APO](https://github.com/microsoft/agent-lightning/blob/v0.x/agentlightning/algorithm/apo/apo.py)（Automatic Prompt Optimization） | **不在 main**：请求 `agentlightning/algorithm/apo/apo.py` 返回 404 | 提示模板 | 不改权重（文本梯度 + beam search） |

因此：不要把「Train ANY AI Agents」读成「进化任意工程的脚手架」。它首先解决的是——已有 Agent 几乎不用改代码，就能把真实 Harness 里的交互变成可训练轨迹，并用 RL 微调背后的 LLM。

对 SimpleRSI 的定位：**不是替代内核**；是后期可选的 **RL 训练后端 / 轨迹采集器**。同仓库 Skill 更接近 Mutator 的工作方式，但仍须走 SimpleRSI 自己的 Gate。

## 2. 仓库核实

| 项 | 核实结果 |
| --- | --- |
| GitHub | HTTP 200，无重定向。[microsoft/agent-lightning](https://github.com/microsoft/agent-lightning) |
| 标题 / 描述 | *The absolute trainer to light up AI agents.* README 副标题：*3,500-Line Lightweight Agentic RL Framework for Training Agents with Real Harnesses!* |
| 创建时间 | `2025-06-18T07:28:45Z` → 2025-06-18 15:28（Asia/Shanghai） |
| 快照（2026-12-04，页面 `stargazerCount`） | 约 **19030** star / **1738** fork / 78 watcher |
| 许可证 | [MIT](https://github.com/microsoft/agent-lightning/blob/main/LICENSE) |
| 当前版本 | `pyproject.toml` 中 `version = "1.0.3"`；包描述为 *agentic RL infrastructure* |
| Topics | `agent`, `agentic-ai`, `llm`, `mlops`, `reinforcement-learning` |
| 官方文档 | [stable](https://microsoft.github.io/agent-lightning/stable/) 与 [latest](https://microsoft.github.io/agent-lightning/latest/) 均为 HTTP 200，标题 *Agent Lightning v1.0* |
| 遗留版本 | [v0.x 分支](https://github.com/microsoft/agent-lightning/tree/v0.x) HTTP 200；[v0.3.0 文档](https://microsoft.github.io/agent-lightning/0.3.0/) HTTP 200 |
| CLI | `agl-server`、`agl-controller`（见 `pyproject.toml` 的 `[project.scripts]`） |

v1.0 主分支可见结构（根据仓库树，不编造未列出的包）：

```text
agentlightning/
  server/        # API Gateway，agl-server
  controller/    # Rollout Controller，agl-controller
  verl/          # 与 verl ppo_trainer 的集成，含 run_ppo
  client.py, hooks.py, schemas.py, config/
examples/        # Calc-X、GSM8K、Search-R1、LLM-in-Sandbox、Coding Agent 等
skills/          # Agent Lightning Skill
docs/            # 与文档站对应的 Markdown
```

README 写明：v1.0 是完全重构；早于 v1.0 的代码见 `v0.x`。

### 已核实的论文与文档 URL

| 资源 | 状态 |
| --- | --- |
| [arXiv:2508.03680](https://arxiv.org/abs/2508.03680) *Agent Lightning: Train ANY AI Agents with Reinforcement Learning* | 200。提交 2025-08-05 17:50 UTC → 2025-08-06 01:50（Asia/Shanghai）。作者 Xufang Luo, Yuge Zhang, Zhiyuan He 等（Microsoft Research） |
| [arXiv:2608.17528](https://arxiv.org/abs/2608.17528) *Agent Lightning v1.0: Towards Harnessed Agentic RL* | 200。提交 2026-08-18 08:50 UTC → 2026-08-18 16:50（Asia/Shanghai）。[PDF](https://arxiv.org/pdf/2608.17528) 亦可直接下载（约 788 KB） |
| [Basics](https://microsoft.github.io/agent-lightning/stable/05-basics/)、[Trainer Configuration](https://microsoft.github.io/agent-lightning/stable/20-trainer-configuration/)、[Coding Agent](https://microsoft.github.io/agent-lightning/stable/75-example-coding-agent/)、[Asynchronous Training](https://microsoft.github.io/agent-lightning/latest/35-asynchronous-training/)、[Score Centering](https://microsoft.github.io/agent-lightning/latest/85-example-score-centering/) | 均为 200 |
| [Microsoft Research 项目页](https://www.microsoft.com/en-us/research/project/agent-lightning/) 与 [2025-12-11 研究博客](https://www.microsoft.com/en-us/research/blog/agent-lightning-adding-reinforcement-learning-to-ai-agents-without-code-rewrites/) | 仓库 README 引用；本次带浏览器头的抓取曾成功（200）。后续部分自动化请求返回 403，链接本身有效，但不保证无头抓取稳定 |
| [skills/README.md](https://github.com/microsoft/agent-lightning/tree/main/skills) 与 `skills/agent-lightning/SKILL.md` | 200。技术报告 PDF：[skills/assets/agl-skill.pdf](https://github.com/microsoft/agent-lightning/blob/main/skills/assets/agl-skill.pdf)（200，约 247 KB） |
| [microsoft/SkillOpt](https://github.com/microsoft/SkillOpt) | 200。Skill 文档中的对照方法之一，不是 Agent Lightning 本身 |

原 2025 论文摘要要点：把任意 Agent（LangChain、OpenAI Agents SDK、AutoGen，或从零编写）的执行与训练解耦；把执行建模为 MDP；提出层次化 **LightningRL**（含 credit assignment，把轨迹拆成 transition）；系统是 Training-Agent Disaggregation，并把可观测性带进 runtime。实验覆盖 text-to-SQL、RAG、数学工具使用。

v1.0 技术报告摘要要点：部署时 Harness 直接参与后训练（*harnessed agentic RL*）。Harness 拥有环境循环，Trainer 只观察 LLM 的请求-响应对。挑战包括 retokenization、样本合并、advantage、loss 归一化与调度。核心约 3500 行。编码 Agent 完整可复现管线：仅用约 6K 训练样本，把 Qwen3.5-9B 在 SWE-bench Verified 上从 **41.8% 提到 56.4%**（+14.6）。README 另报 MoE 示例：Qwen3.5-35B-A3B 用约 1.8K 样本从 **47.8% 提到 61.6%**（+13.8）。这些数字来自官方 README / 文档，不是本目录自行实验。

## 3. v1.0 RL 闭环如何工作

官方把系统拆成三个轻量组件，见 [Basics](https://microsoft.github.io/agent-lightning/stable/05-basics/)：

```mermaid
flowchart TB
    subgraph Train["GPU 侧"]
        Trainer["Customized Trainer<br/>verl ppo_trainer + vLLM"]
    end
    subgraph Mid["控制面"]
        GW["API Gateway<br/>rollout 状态、代理、事件存储"]
        Ctrl["Rollout Controller<br/>本地 subprocess 或 K8s Job"]
    end
    subgraph AgentSide["部署侧，尽量零改动"]
        A["既有 Agent"]
        H["真实 Harness：工具 / 上下文 / 控制流 / 环境"]
    end
    Trainer -->|"1. 注册推理 endpoint<br/>2. 为每个训练样本创建 1..n 条 rollout"| GW
    Ctrl -->|"调和 QUEUING/RUNNING 状态并拉起进程"| GW
    Ctrl --> A
    A -->|"改 base URL 到 /proxy/rollout/{id}/.../openai/v1"| GW
    A --> H
    GW -->|"记录 model_request（token id + logprob）"| GW
    A -->|"结束时上报 reward 事件"| GW
    GW -->|"导出轨迹"| Trainer
    Trainer -->|"聚合、计算 advantage、更新 policy"| Trainer
```

### 3.1 如何把 Agent 执行变成可训练数据

- **Rollout**：一次输入上的一次完整执行，有全局 ID 与状态机（`QUEUING` → `RUNNING` → `SUCCEEDED` / `FAILED`）。它不等于一条训练样本：像 GRPO 这种算法可能对同一 example 创建多条独立 rollout，以便比较奖励。
- **代理采集，而不是改 Agent 内部循环**。Gateway 提供 OpenAI 兼容反向代理。训练用路径形如：

  `POST /proxy/rollout/{rollout_id}/attempt/{attempt_id}/mode/train/openai/v1/chat/completions`

  验证走 `mode/val`。因为 rollout ID 在 URL 里，每次模型调用自动归属到正确执行。现有 Agent 只需改 endpoint。
- **事件**：`model_request` 由代理自动记录（prompt token IDs、response token IDs、chosen-token log probabilities）；`reward` 通常由 Agent 在执行结束时上报；还可以有自定义诊断事件。
- **聚合**（[Trainer Configuration](https://microsoft.github.io/agent-lightning/stable/20-trainer-configuration/)）：默认 `trace_aggregator.level: trajectory`。仅当下一轮 prompt 的 token 序列恰好以「上一轮 prompt+response」为前缀时才合并；工具观察等中间 token 保留为上下文，但从 policy loss 中 mask。前缀不连续就另起一行。另有 `transition` 模式（一次调用一行）。这是 v1.0 相对「把整段对话拼成超长序列再 mask」的关键工程点，也对应 2025 论文里 LightningRL 把 episode 拆成 transition 的想法。

2025 论文对 LightningRL 的 credit assignment 写过：当前实现把 episode 的最终回报 \(R\) 赋给其中每个 action，再交给现成的单轮 RL 算法做 token 级 advantage。v1.0 文档则强调 **rollout 级 advantage** 与 `per_rollout_mean` 损失归一化，避免一次 rollout 被拆成更多行就获得更大更新权重。不要把论文里的层次化理想实现，和当前默认「整局同一回报」简单等同为已经做了精细逐步归因。

### 3.2 算法与训练后端（只写文档写过的）

v1.0 配置叠在 `verl` 的 `ppo_trainer` Hydra 配置之上，入口是 `from agentlightning.verl.entrypoint import run_ppo`。`verl` 依赖在项目里标明为 `>=0.7.1,<0.9.0`（0.9.0 有不兼容重命名）。

有官方依据、可以写进方案的算法/机制：

- **GRPO**：Quick Start 写明该路径需要 `verl` / vLLM 的 GPU 栈做 policy inference 与 GRPO 更新；异步训练文档用 `actor_rollout_ref.rollout.n = 4` 说明必须等同一 prompt 组的全部兄弟 rollout 完成，以保留 **GRPO/RLOO** 的组统计。Score Centering 示例提供 `grpo` 预设。
- **PPO 更新循环**：配置与指标用语是 PPO mini-batch / `max_ppo_update_times`；这来自叠在 `ppo_trainer` 上，不意味着文档另外提供了一份独立的「从零实现 PPO」教程。
- **Score Centering（SC）**：2026-11 示例，作为与 GRPO 对照的训练目标预设，见 [Score Centering](https://microsoft.github.io/agent-lightning/latest/85-example-score-centering/)。
- **异步收集**：同一 GPU 池上 rollout 与更新重叠；未完成的 group 可跨 step 结转，但 group 必须完整。

**本文不声称** v1.0 官方一等公民支持 REINFORCE、AWR，或官方第一方接入 HuggingFace TRL / Azure 训练服务。原论文把 PPO、GRPO、REINFORCE++ 当作单轮 RL 背景，并说 LightningRL 可接现成单轮算法；那是论文兼容性论述，不是 v1.0 文档里的现成配方清单。模型 `path` 可以填 Hugging Face 名或本地路径，只说明权重来源，不说明 TRL 集成。README 列出过 Tinker 相关文章，本文不把它升级成官方后端。

**Reward 如何定义**：框架本身提供事件通道和 `reward_fillna_value`（默认 0.0），并不内置统一的任务奖励函数。奖励由任务侧上报。编码示例中，最终奖励来自隔离仓库里的任务测试 `FAIL_TO_PASS` 与 `PASS_TO_PASS`。数学示例（Score Centering）用 `math_verify` 对等价答案给 1，否则 0，截断补全为 0。这是「确定性外部验证器」，和 SimpleRSI 的门控理念一致，但发生在 **给 RL 的标量奖励**，不是「是否合并一份 harness diff」。

**离线收集与在线更新**：Trainer 每步注册当前推理入口、创建 rollout、等待足够完成、取回请求与奖励、转成 `verl` 样本、算 advantage 并更新 policy。这是在线（或异步在线）的收集-更新环。文档没有把「纯离线数据集 + 不更新在线策略」写成默认模式；数据集以 JSON 对象列表形式传入 `run_ppo`。

### 3.3 防 Reward Hacking（编码训练示例）

[Coding Agent 文档](https://microsoft.github.io/agent-lightning/stable/75-example-coding-agent/) 专节 *Preventing Reward Hacking* 列出的攻击面包括：翻 Git 历史、`curl`/`wget` 拉上游、`pip` 安装原包、Python 联网库等。对策：

- 开工前检出任务分支，并把 `.git` 移出可见工作区；拦截 git、隐藏元数据、装包、下载、修改测试 harness 的命令。
- 强烈建议 K8s NetworkPolicy：除 AGL Gateway 外拒绝出站。
- 奖励只来自隔离环境中的指定测试。文档写明：削弱这些控制会让 Agent 取回参考代码并污染奖励。

这些实践可以直接借鉴到 SimpleRSI 的 Runner 沙盒，即使不做 RL。

## 4. 非权重路径：Skill，以及已经离开 main 的 APO

### 4.1 Agent Lightning Skill（仍在 main）

[skills/README.md](https://github.com/microsoft/agent-lightning/blob/main/skills/README.md) 开宗明义：*Agent Lightning helps a coding agent improve another AI agent.* 给编码 Agent（Claude Code / Codex / GitHub Copilot）一份可编辑 Agent 和一份 benchmark，去试改 prompts、tools、workflows、models 和其它 settings，目标是在不破坏使用方式的前提下改进质量、成本、速度或可靠性。

`SKILL.md` 给出的动作空间包括：输入接地、输出契约、Prompt、Tools、Model、推理力度、失败隔离、条件修复、路由、规划与交互、检索、critique/selection。评估纪律与 SimpleRSI / RSIBench 高度同方向：

- 保持外部接口与部署环境。
- 不要把 hold-out 标签或仅训练可见字段暴露给部署路径。
- 把 scorer 与评估契约视为**不可变测量面**。
- 区分「优化期花费」和「最终 Agent 单次运行成本」；开发预算花完前应继续有证据的搜索，而不是第一次变好就停。
- 提醒随机性、验证集回退、以及依赖部署时不存在的标签不算真正改进。

报告中的对照表把「带 / 不带该 Skill 的编码 Agent」与 GEPA、TextGrad、SkillOpt 等放在一起（SpreadsheetBench / OfficeQA / ALFWorld）。本文只引用仓库表格的存在与设置（\$5/\$10/\$25 预算、hold-out 在优化后再跑且不计入预算），不把具体分数当作本目录复现结果。

这是仓库里最接近 RSI / Harness 进化的部分，但它是**给编码 Agent 用的工作流程与约束**，不是 v1.0 那个 Gateway-Trainer 权重循环。

### 4.2 v0.x APO（提示优化，已不在 main）

v0.x README 曾写：算法可以输出「refined prompt templates or new policy weights」，并列举 RL、Automatic Prompt Optimization、SFT。`APO` 类文档（v0.x 源码）定义：用 LLM 生成 textual gradient，再编辑提示，经 beam search，在验证集上选 top-k。思想来自 ProTeGi 与 TextGrad。

对 **main / v1.0.3** 抓取 `apo.py` 为 404。若方案里还要提 APO，必须标明「仅历史 v0.x / 0.3.0 文档」，不能写成当前默认能力。

## 5. 和 SimpleRSI 已有方案怎么比、怎么接

| 维度 | SimpleRSI（本目录方案） | Agent Lightning v1.0 主线 | AGL Skill |
| --- | --- | --- | --- |
| 目标 | 适配任意工程的文件化自迭代 | 为已有 Agent 做 RL 后训练 | 用编码 Agent 改进另一 Agent |
| 改什么 | `rsi.yaml` 允许的源码 / 提示 / 脚本 | 模型权重 | 提示、工具、工作流、设置，也可换模型 |
| 适配方式 | `ProjectAdapter` + 声明式配置 | 改 OpenAI 兼容 endpoint | 提供可编辑仓库 + benchmark |
| 可观测性 | TRACE / scorecard / JSONL | Gateway 事件：`model_request`、`reward` | 编码 Agent 的评测记录与成本预算文件 |
| 门控 | 非补偿 Gate：预算、泄漏、噪声带、hold-out、回滚 | 验证 rollout；没有「合并 harness diff」这道门 | scorer 不可变 + hold-out；不是 Git fast-forward 协议 |
| 防 hacking | forbidden 路径、只读评估器、断网 | 编码示例的 Git/网络/测试隔离 | 禁止部署路径看见标签 |
| 嵌入关系 | 内核 | **可插的 Runner/Trace 或后期 RL 后端** | **可借鉴的 Mutator 规范**，仍须进 SimpleRSI Gate |

借鉴（值得吸收）：

1. 用代理采集轨迹，而不是强迫业务 Agent 先迁到某一框架。对「Agent 型工程」的 Adapter 很有用。
2. 奖励必须来自外部确定性测试，并默认切断外网与版本控制泄漏。
3. Skill 把开发成本与线上成本拆开，并强调验证集与不可变 scorer。
4. Rollout 级归一化：防止「轨迹更长 / 拆行更多就学得更猛」——若以后做 RL 分支，这条要保留。

不要照搬：

1. 不要把 `run_ppo` 当作默认 Mutator。MVP 明确冻结权重，也没有默认 GPU/`verl` 依赖。
2. 不要用「只要改 endpoint 就适配任意工程」替代 `rsi.yaml`。对 Go 服务或普通库，没有 LLM endpoint 可指。
3. 不要把 Skill 动作空间里「换模型 / 加大推理力度」默认打开；那会绕过 SimpleRSI 的成本门控，也离开「先改脚手架」的范围。
4. 不要把 v0 APO 或论文背景里的算法名单，写成 v1.0 已经交付的菜单。

推荐接入顺序：

1. **现在（阶段 0–2）**：只读它的隔离与防 hacking 实践；Skill 的评估纪律写进 Mutator 规范。
2. **已有 OpenAI 兼容 Agent 时**：可用 Gateway **只采集** rollout/reward，评估与合并仍走 SimpleRSI Gate。
3. **阶段 3 之后、明确要联合优化权重时**：把 Agent Lightning v1.0 做成可选 RL 分支，与 harness 进化分支隔离——两套状态、两套门控、两套回滚，禁止 RL 任务改评估器或 `rsi.yaml` 的 forbidden 路径。

## 6. 一句话落到架构图

```mermaid
flowchart TB
    YAML["rsi.yaml / Gate / Archive"] --> Core["SimpleRSI 核心循环<br/>冻结权重，进化文件"]
    Core --> Mut["Mutator 插件"]
    Core --> Run["Runner / Trace"]
    Mut -.->|"借鉴 Skill 的动作纪律与 hold-out"| Skill["AGL Skill 工作方式"]
    Run -.->|"可选：Gateway 采集 model_request/reward"| AGL["Agent Lightning v1.0"]
    AGL -->|"仅在单独授权的 RL 分支"| W["更新模型权重 via verl"]
```

SimpleRSI 继续做「改哪些文件、如何验收、如何回滚」。Agent Lightning v1.0 做「在真实 Harness 里收集轨迹并训练模型」。二者互补，不要合并成一个不加区分的 while 循环。
