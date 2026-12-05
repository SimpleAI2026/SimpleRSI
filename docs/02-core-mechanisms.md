# 02 自反馈闭环：关键机制拆解

这篇只谈「怎么做成一个不会跑飞的闭环」。算法名词都映射到可实现的工程模块。引用均已在 [01-references-and-verification.md](./01-references-and-verification.md) 核实。

## 1. 总图：冻结权重，进化 Harness

当代可落地的 RSI 几乎都采用同一骨架：**模型当提议者，环境给确定性反馈，版本系统保存状态**。

```mermaid
flowchart LR
    subgraph State["状态层"]
        H["当前 Harness / 代码 H_t<br/>Git commit"]
        Mem["编辑历史 / SIM / Archive"]
    end
    subgraph Loop["一轮迭代"]
        Run["Runner 执行任务"]
        Trace["轨迹 Trace"]
        Diag["诊断根因"]
        Prop["Mutator 提出受限 Diff"]
        Sandbox["隔离 Workspace 验证"]
        Gate["确定性 Gate"]
    end
    H --> Run --> Trace --> Diag --> Prop
    Mem --> Diag
    Mem --> Prop
    Prop --> Sandbox --> Gate
    Gate -->|"通过：fast-forward"| H
    Gate -->|"拒绝：归档并回滚"| Mem
    Sandbox --> Mem
```

Lilian Weng 在 [Harness Engineering for Self-Improvement](https://lilianweng.github.io/posts/2026-07-04-harness/) 里把这件事分成五层。SimpleRSI 的近期目标停在第 3–4 层，不要一上来做第 5 层（和权重联合优化）：

1. 上下文工程
2. 工作流设计
3. 自改进 Harness
4. 进化搜索（种群 / 档案 / 多样性格子）
5. 与模型权重联合优化

## 2. Git Worktree：把候选当成可丢弃的提交

[RRSI](https://github.com/google-research/rrsi) 把这一条做成了硬约束：每个候选 Harness 在从 `evolve/<domain>` 拉出的独立 worktree 里起草、审查、评估；接受则 fast-forward，拒绝则扔掉 worktree。现任版本永远是一个 commit。

工程含义：

- **状态文件化**：system prompt、工具描述、路由、Skill、脚本全部落在仓库里，而不是藏在会话或数据库里改完无法回放。
- **并发隔离**：多个候选可以同时跑，互不污染工作区。
- **失败成本低**：`git reset` / 删除 worktree 即可，不必写一套自己的快照格式。
- **审计便宜**：每个 diff 绑定 hypothesis、trace id、分数与成本变化，和 RRSI 的 `history.py` JSONL 一条记录对应一次编辑。

实践建议：

- 评估脚本、hold-out 数据、门控代码放在 **候选不可写** 的路径（单独 repo、或 worktree 外只读挂载）。否则第一件被黑的就是测试。
- 对模型生成代码必须再套一层执行沙盒（容器、seccomp、网络策略）。[DGM](https://github.com/jennyzzt/dgm) 和 [ADAS](https://github.com/ShengranHu/ADAS) 都把「执行不可信代码」写成显著警告；[Harness²](https://github.com/google-research/harness2) 也提醒：若不限制执行器网络，模型可能直接读到公开基准答案。

```mermaid
flowchart TB
    Main["main / evolve 分支<br/>H_t = commit C_t"]
    Main --> W1["worktree candidate A"]
    Main --> W2["worktree candidate B"]
    W1 --> G{"Gate"}
    W2 --> G
    G -->|"A 胜出"| FF["fast-forward C_t → C_{t+1}"]
    G -->|"B 失败"| Drop["删除 worktree，写入 Archive"]
```

## 3. 双层递归：任务级修补 vs 元级沉淀

只做「离线刷基准」会慢，只做「当前任务现场改提示」会过拟合。[Harness²](https://github.com/google-research/harness2) 把两层拆开：

**内环 / 任务级（Propose–Probe–Compose）**

- Propose：为当前任务提出多种脚手架变体（通用变体与领域变体）。
- Probe：在同一任务上并行（或顺序）试跑，对比执行轨迹差异。这里允许 **没有标准答案**，用行为对比当信号。
- Compose：根据对比证据合成下一版执行 harness。
- 预算 `--k`：并行是「更宽」，顺序是「更深」。

**外环 / 元级（Harnessing-level）**

- 任务结束后，只把「被采纳的 harness + 有证据支持的 lessons」写进持久的 *improvement harness*，指导后续任务。
- 不是把这次任务的 if-else 全盘并入主干。

[Gear](https://github.com/rsi-gear/gear) 用元学习语言描述了同一结构：内环是任务执行，外环是被授权组件的 harness 优化。[RHI](https://arxiv.org/abs/2607.15524) 则把 harness 压缩成提示级循环规范，靠修订历史的成对反馈更新，目标包括「轨迹质量」（为未来训练服务），而不只是当下分数。

SimpleRSI 建议默认采用双层，但 **外环合并必须经过比内环更严的 Gate**（hold-out、回归锚点、复杂度惩罚）。内环的临时修补可以在任务结束后丢弃。

## 4. MAP-Elites 与档案树：不要只留一个全球第一

[AlphaEvolve](https://arxiv.org/abs/2506.13131) 的进化数据库受 MAP-Elites 与岛屿模型启发：[OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve) 和 [ShinkaEvolve](https://github.com/SakanaAI/ShinkaEvolve) 把这套公开化了。

核心思想：

- 不是 `if score > best: keep`。
- 在特征网格（性能、延迟、代码复杂度、内存、token 成本、结构族……）的每个格子里保留精英。
- 岛屿种群周期性迁移，降低早熟收敛。
- 交叉（crossover）从不同格子或岛屿取样，而不是只改当前最优。

[DGM](https://arxiv.org/abs/2505.22954) 用的是另一形态：档案是一棵不断长出的 Agent 树。每次从档案中取样一个祖先再变异，于是搜索可以同时探索多条路径，而不是一条贪心链。RSIBench 也要求拒绝的候选必须归档，便于事后归因。

这对 SimpleRSI 的实践含义：

- `Archive` 至少保存：候选 id、父节点、diff、指标向量、特征描述、接受/拒绝原因。
- 选择下一个变异源时，按质量和多样性采样，而不是永远从最新赢家出发。
- 定期剪枝「不再带来收益的组件」，但剪枝对象进档案而不是物理销毁，便于回滚。

```mermaid
flowchart LR
    subgraph Archive["Archive / MAP-Elites"]
        C1["高分 / 高复杂度"]
        C2["中分 / 低成本"]
        C3["高分 / 低 token"]
        C4["新结构族"]
    end
    C1 --> Mut["Mutator 取样 + 交叉"]
    C2 --> Mut
    C3 --> Mut
    C4 --> Mut
    Mut --> Eval["隔离评估"]
    Eval --> Archive
```

## 5. 确定性门控：这是整条管线会不会跑飞的分界线

所有认真的实现都同意一件事：**不能只靠 LLM-as-Judge 决定是否合并。**

### 5.1 门控应该是非补偿的（non-compensatory）

RRSI 的选择器不是「总分最高就上」，而是一串必须同时满足的规则（见其 `rrsi/selection.py` 与 README 的方法-代码对照表）：

1. **泄漏预审（Critic）**：diff 不得显式编码任务名、实体、答案或套件特有逻辑。领域还有 regex 拒绝列表，外加 LLM 审查与有限次修复。
2. **噪声地板**：提升必须超过评估方差带 `δ`（可对基线 trial 做 bootstrap 校准）。GaryTang32/RSI 把「先测噪声再开跑」写成默认流程，并指出朴素「变好就留」在分数不变时仍有约一半误接受。
3. **成本规则**：多花的推理 token 必须被测到的增益所支付。
4. **领域硬约束**：例如有效提交率下降、空提交上升，直接否决。
5. **剪枝**：不再有用、过小或过贵的改动被标进 prune set，强制下一轮提案删除。

### 5.2 评估器必须对 Mutator 只读

Reward Hacking 的常见手法，在公开讨论和 RSIBench 协议里反复出现：

- 改测试脚本或 `try/except: return True`
- 把 hold-out 答案写进 system prompt
- 关闭沙盒或去网上翻基准答案
- 用 LLM judge 给自己打满分

对策（应写成默认安全策略，而不是可选项）：

- Evaluator、测试数据、Gate 代码在独立只读卷；候选进程对它们没有写权限，最好也没有读 hold-out 标签的权限。
- 网络默认关闭，白名单另开。
- 接受前做 build + smoke，再跑「本轮目标 + 累积回归锚点」（RSIBench 的 Select 步骤）。
- 用隐藏测试或密封 hold-out 做最终报告；**选候选时不准看 test 分**。

```mermaid
flowchart TB
    Diff["候选 Diff"] --> Critic{"泄漏 / 黑名单 / 编辑预算"}
    Critic -->|否决| Reject["归档拒绝原因"]
    Critic -->|通过| Smoke["build + smoke"]
    Smoke --> TrainEval["训练集 / 锚点回归<br/>只读评估器"]
    TrainEval --> Rules{"噪声带 AND 成本 AND 领域守卫"}
    Rules -->|否| Reject
    Rules -->|是| Accept["可进入主干候选"]
    Accept --> Holdout["每隔 N 轮：密封 hold-out 大考"]
    Holdout -->|退化| Rollback["回滚到上一个 milestone"]
    Holdout -->|通过| Promote["标记 milestone"]
```

RSIBench 的指标设计值得直接采用：`A0` 与 `A_last` 都在未参与选择的 test 上以 avg@k 重测，`ΔRSI = test(A_last) − test(A0)`。训练分数只负责选候选，不负责对外宣称「自我改进成功」。

## 6. 退火编辑预算与反过拟合

无约束进化的典型失败模式：某一轮把很多无关改动捆在一起，训练分暴涨，却无法归因，随后在 OOD 上消失。RRSI 对此做了三件事（提案侧正则）：

1. **退火预算 `b_t`**：一轮允许的「可独立归因的编辑」数量从宽到窄（余弦退火，到后期接近 1）。早期允许组合探索，后期强制稀疏、可归因。
2. **证据条件化**：提案器能看到完整编辑历史。已被证伪的假设不要再提；成功机制保留信用。
3. **停滞时的结构化探索**：若最近 w 轮的收益落在噪声带内，预算中留出槽位给从未试过的组件族（工具、Skill、记忆、子 Agent 等）。

配合选择侧的剪枝，这就是「正则化的是搜索轨迹，而不是把 harness 能改的东西锁死」。对 SimpleRSI：`rsi.yaml` 里应同时声明 *允许改的路径*（编辑空间）和 *单轮最大 diff*（搜索正则）。

[RHI](https://arxiv.org/abs/2607.15524) 从另一头说明：很多收益来自更好的上下文与信息流，而不是更长的思维链。门控里加入 token / 延迟预算，不只是省钱，也是在逼系统学「可迁移机制」。

## 7. 自进化记忆 SIM

[SIM](https://arxiv.org/abs/2611.18856) 要解决的问题是：换了数据集或换了策略模型之后，优化器不知道旧 diff「当时为什么改、预期是什么、实际如何」。只把最终 harness 接着用，会丢掉决策依据。

SIM 的结构（给优化器，不是给任务 Agent）：

- 按复发的 harness 问题聚类（而不是按任务 id 零散堆日志）
- 每条记录：假设 / 理由、预期结果、实测结果、当时的评估上下文
- 新的尝试追加到同一问题族的历史上

autoharness 提供了另一种更产品化的记忆：从真实会话提炼 Skill，合并重复规则，并用容量上限淘汰长期未触发的规则。两者可以叠：SIM 管「优化决策的长期记忆」，Skill 层管「运行时程序知识的生命周期」。

SimpleRSI 最低实现可以是一张结构化表（或 JSONL + 向量检索）：

```text
memory_id, problem_cluster, hypothesis, diff_ref, expected, observed,
eval_context, verdict, reuse_advice
```

提案器每次必须先查询相近失败与已证伪假设，再出 diff。这比「把全部历史塞进上下文」更稳，也更省 token。

## 8. 机制组合建议（给 SimpleRSI 的默认配方）

把上面模块压成默认策略，而不是让用户面对十几篇论文：

| 模块 | 默认采用 | 来源 |
| --- | --- | --- |
| 状态 | Git 文件化 + worktree 候选 | RRSI |
| 循环 | 内环可无 GT 对比；外环严格门控后才入主干 | Harness² / Gear |
| 变异 | 先单点、可归因的 diff；后期再开交叉 | RRSI + OpenEvolve |
| 档案 | 指标向量 + 父节点树，至少按「分数 × 成本」保留多样精英 | AlphaEvolve / DGM |
| 门控 | 只读评估器 + 噪声带 + hold-out 大考 + 编辑预算 + 成本规则 | RRSI / RSIBench / GaryTang |
| 记忆 | 优化器级 SIM；可选 Skill 生命周期 | SIM / autoharness |
| 安全 | 沙盒、网络默认关、评估器隔离、人类可审计的 TRACE | DGM / Harness²；编码场景可参考 Agent Lightning 的网络与 Git 隔离 |

下一篇把这些模块落成接口、`rsi.yaml` 和分阶段 MVP。Agent Lightning 与上述 RSI 机制的差别见下一节；完整核实与源码路径见 [04-agent-lightning.md](./04-agent-lightning.md)。

## 9. 增补：Agent Lightning 是 RL 闭环，不是 RRSI 那类 RSI

[Agent Lightning](https://github.com/microsoft/agent-lightning) 很容易被放进「自我改进 Agent」清单，但它的 **v1.0 主线与 RRSI / OpenEvolve / GEPA / DGM 不在同一层**。

- **RRSI / GEPA / OpenEvolve / DGM**：默认冻结（或不训练）基础模型，搜索 Harness、提示或 Agent 代码，用确定性评估决定是否接受一个 diff。
- **Agent Lightning v1.0**：官方定位 *agentic RL infrastructure*（`pyproject.toml` 亦如此）。Agent 继续使用真实 Harness（工具、上下文、控制流、环境都在环内），但优化对象是 **策略模型权重**。论文把这称作 *Harnessed Agentic RL*：Harness 拥有环境交互循环，Trainer 只看到 LLM 的请求-响应序列，然后做 advantage / loss 并更新 policy。见 [arXiv:2608.17528](https://arxiv.org/abs/2608.17528) 与 [Basics](https://microsoft.github.io/agent-lightning/stable/05-basics/)。

核心机制可以画成：

```mermaid
flowchart LR
    T["Trainer<br/>verl + vLLM"] -->|"注册推理入口、创建 rollout"| GW["API Gateway"]
    GW -->|"OpenAI 兼容代理"| Agent["既有 Agent + 真实 Harness"]
    C["Rollout Controller<br/>本地进程或 K8s Job"] -->|"拉起执行"| Agent
    Agent -->|"model_request / reward 事件"| GW
    GW -->|"轨迹与奖励"| T
    T -->|"更新 policy 权重"| T
```

要点（均来自官方文档，不外推未写明的算法）：

1. **接入方式**：把 Agent 的 OpenAI 兼容 base URL 指到带 `rollout_id` 的 Gateway 路径，几乎不用改交互循环。这是「适配任意 Python Agent / LangChain / AutoGen 等」的实现方式，适配的是**推理入口**，不是 `rsi.yaml` 那种文件编辑边界。
2. **轨迹**：一次 rollout = 一次任务执行。事件包括自动记录的 `model_request`（prompt/response token id、chosen-token logprob）以及通常在结束时由 Agent 上报的 `reward`。缺奖励时配置项 `reward_fillna_value` 默认为 0.0。GRPO 之类算法可对同一训练样本拉起多条独立 rollout，以便比较奖励。
3. **训练后端**：Trainer 叠在 `verl` 的 `ppo_trainer` 上，入口为 `run_ppo`。官方示例与文档明确使用 **GRPO**（`actor_rollout_ref.rollout.n` 为组大小），并保留与 **RLOO** 分组统计相容的异步收集约束。另有 [Score Centering](https://microsoft.github.io/agent-lightning/latest/85-example-score-centering/) 预设。v1.0 文档没有把 REINFORCE 或 AWR 写成一等公民配方，本文不臆造。推理侧示例以 **vLLM** 为主；MoE 编码示例使用 Megatron + R3。模型路径可以是 Hugging Face 名或本地路径，这不等于官方接入了 HuggingFace TRL。
4. **聚合与稳定性**：默认 `trajectory` 聚合——仅当下一轮 prompt 的 token 前缀与上一轮 prompt+response 完全连续时才合并；工具观察保留为上下文但从 policy loss 中 mask。并做 rollout 级 advantage 与 `per_rollout_mean` 归一化，避免「一次 rollout 拆出更多训练行就占更大更新权重」。
5. **防 Reward Hacking（编码示例）**：[Coding Agent 文档](https://microsoft.github.io/agent-lightning/stable/75-example-coding-agent/) 写明：隐藏 `.git`、拦截 git / 装包 / 下载 / 改测试 harness 的命令，并强烈建议 K8s 网络策略只允许访问 Gateway。奖励来自隔离仓库内的 `FAIL_TO_PASS` 与 `PASS_TO_PASS` 测试，而不是模型自评。

同仓库还有两条**不要算进 v1.0 训练内核**的路径，以免把 RL 说成 RSI：

- **[Agent Lightning Skill](https://github.com/microsoft/agent-lightning/tree/main/skills)**（2026-08 起，main 上仍在）：编码 Agent 对着 benchmark 改另一 Agent 的 prompts、tools、workflows、models 与其它设置。这更接近 SimpleRSI / Meta-Harness。它明确要求 scorer 不可变、不把 hold-out 标签暴露给部署路径，并把「优化期花费」和「最终 Agent 单次运行成本」分开。
- **v0.x 的 APO**（Automatic Prompt Optimization，文本梯度 + beam search，思路来自 ProTeGi / TextGrad）：在 [v0.x](https://github.com/microsoft/agent-lightning/tree/v0.x) 与 [0.3.0 文档](https://microsoft.github.io/agent-lightning/0.3.0/) 中存在；对 main（v1.0.3）请求 `agentlightning/algorithm/apo/apo.py` 返回 **404**。不能再把 APO 写成当前默认算法。

对 SimpleRSI：默认配方仍然是冻结权重的文件化搜索。Agent Lightning v1.0 是以后可选的权重训练分支；Skill 的评估纪律和动作空间可以借鉴给 Mutator。不要指望用它替代 Git 门控与 `rsi.yaml`。

## 10. 再增补：RI≠RSI，以及个人 Skill 循环的门控差在哪

[RI Is Not RSI](https://huggingface.co/blog/daicelabs/ri-is-not-rsi) 给本目录补了一条评测语言：系统在 hold-out 上变好，只说明 **RI**；只有提出修改的组件自己也被采纳、并且在匹配预算下优于旧改进器，才能说 **有效 RSI**。SimpleRSI 的 MVP 应先把 RI 做扎实（独立评估器、密封集、可回滚版本），再考虑让 Mutator 自身进化。

个人向的 Skill 自改进（autoharness 的使用率淘汰、Letta 的 `/skill`、cedricziel 的人审）是缩小版外环，通常**没有**第 5 节那种非补偿门控。可以把它们当 Skill 生命周期插件，但不能降低 Gate 标准。对照见 [05](./05-huggingface-rsi.md) 与 [06](./06-personal-rsi-agents.md)。

[Prime Agent](https://github.com/PrimeIntellect-ai/prime-agent) 的 Continual Harness 也属于「冻结权重、在线改脚手架」，而且已经是可安装产品：`/refine` 做小步 CRUD，基座提示不可变，历史可回滚。它仍然**没有**第 5 节那种 hold-out / 泄漏审查；规划器写下的 evidence 不能当成独立 Evaluator。自治模式的 shell quality gate 更接近「用户自备命令门」，可以借鉴，但不能替代 SimpleRSI Gate。拆解见 [07](./07-prime-agent-and-similar.md)。
