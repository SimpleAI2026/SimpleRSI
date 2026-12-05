# 07 相关第三方源码对照：clone 后的实测

> 撰写日期：2026-12-05（Asia/Shanghai）  
> 依据：`docs/07-prime-agent-and-similar.md` 列出的 GitHub 仓库，克隆于 `/Volumes/my/github/SimpleRSI/thirdparty/`  
> 方法：以默认分支 `--depth 1` 克隆后阅读 README 与关键源码；**不**只复述 07。  
> 跳过：[`selfimproving-agent/Awesome-Self-Improving-Agents`](https://github.com/selfimproving-agent/Awesome-Self-Improving-Agents)（书单，非可运行项目）。

## 0. 克隆快照（HEAD）

| 目录 | 远程 | 分支 | HEAD（短） | 体积 |
| --- | --- | --- | --- | ---: |
| `prime-agent` | PrimeIntellect-ai/prime-agent | main | `5efc589` | 167M |
| `continual-harness` | sethkarten/continual-harness | main | `3cf0485` | 50M |
| `pi` | earendil-works/pi | main | `0c09d43` | 101M |
| `pi-continual-harness` | pungggi/pi-continual-harness | main | `8f3dded` | 2.1M |
| `pi-continual` | edverma/pi-continual | main | `04c2076` | 180K |
| `pi-rlm` | florianguyonnet/pi-rlm | main | `b064e51` | 428K |
| `dsh-continual-harness` | jasen215/dsh-continual-harness | main | `0432de6` | 1.7M |
| `dsh-refine` | dushaobindoudou/dsh-refine | main | `9e2d1af` | 440K |
| `dsh-prime` | theguy000/dsh-prime | main | `54cac04` | 508K |
| `RLM-Agent` | Pankaj2512/RLM-Agent | main | `8c19dd5` | 128K |
| `hello-harness` | liuyueyi/hello-harness | main | `feb1e6b` | 3.2M |
| `gravit-agent` | KairosPan/gravit-agent | main | `d84a017` | 43M |
| `self_improving_coding_agent` | MaximeRobeyns/… | master | `ed8275d` | 2.8M |
| `AetherLabsAI-RSIAgent` | AetherLabsAI/RSIAgent | main | `88d1486` | 39M |
| `acosmi-RSIAgent` | acosmi/RSIAgent | main | `3a7496b` | 48M |
| `OpenRsi` | AlexWortega/OpenRsi | main | `65cfb01` | 42M |
| `FrontisAI-OpenRSI` | FrontisAI/OpenRSI | main | `71ae803` | 111M |
| `fibona-agent` | FibonaAI/fibona-agent | main | `5d44e51` | 2.0M |
| `continual-coder` | daz-williams/continual-coder | main | `2368d81` | 600K |
| `kamil-harness` | oyekamal/kamil-harness | main | `3545cdc` | 24M |
| `anton` | mindsdb/anton | main | `e4cffb2` | 29M |
| `operator-memory` | aerovato/operator-memory | main | `605cf6b` | 3.4M |
| `20x` | peakflo/20x | main | `72d09ec` | 22M |
| `self-improving-agent` | pskoett/… | master | `e958afb` | 416K |
| `self-improving-skills` | UniM0cha/… | main | `1a30f16` | 2.1M |
| `microagents` | aymenfurter/microagents | main | `5d52c80` | 17M |
| `self-improving-agents` | BetterForAll/… | main | `5f78237` | 9.1M |
| `verifiers` | PrimeIntellect-ai/verifiers | main | `5c80814` | 6.7M |
| `prime-rl` | PrimeIntellect-ai/prime-rl | main | `c730e98` | 13M |

说明：Mac 全局 git 配置把 `https://github.com/` 重写成 `git@github.com:`，克隆时用 `GIT_CONFIG_GLOBAL=/dev/null` 强制 HTTPS。`prime-agent` / `pi-continual-harness` 等已存在目录保留原 remote（多为 SSH URL），未删重来。

---

## 1. 总览对照

```mermaid
flowchart TB
  subgraph product ["完整可装产品"]
    PA[prime-agent]
  end
  subgraph transplant ["Continual Harness / RLM 移植"]
    CH[continual-harness 论文仓]
    PICH[pi-continual-harness]
    PIC[pi-continual]
    PIRLM[pi-rlm]
    DSH[dsh-continual-harness + dsh-refine]
    DSP[dsh-prime]
  end
  subgraph other ["机制不同的自改进"]
    SICA[SICA 改自身代码]
    AETH[AetherLabsAI RSIAgent]
    ORSI[AlexWortega OpenRsi]
    FIB[fibona-agent]
    CC[continual-coder]
    KAM[kamil-harness]
  end
  subgraph notcore ["记忆/技能/训练栈/空壳"]
    MEM[anton / operator-memory / 20x / skills 插件]
    RL[verifiers / prime-rl]
    EMPTY[RLM-Agent 仅 README]
  end
  PA --> transplant
```

| 项目 | 改什么 | 门控 / hold-out | 成熟度（源码观感） | 与 prime-agent |
| --- | --- | --- | --- | --- |
| **prime-agent** | 补充 harness：prompt/memory/skill/subagent/**factory**；基座提示不可变 | `/refine` 结构校验+模型 evidence+回滚；`/autonomous` 用户 shell gate；**无密封 hold-out** | 完整 Rust 产品，可安装 | 基准 |
| **continual-harness** | \(p,G,K,M)\)，**可重写系统提示**；可选 DAgger+PRM **改权重** | 宝可梦环境反馈；非个人编码门控 | 研究仓，体量大 | 方法来源，产品策略不同 |
| **pi-continual-harness** | prompt/memory/skill/subagent 四类；`harness_mutate` CRUD | 结构化 delta；回滚靠 pi session tree；无 hold-out | npm 包+大量测试，需挂 pi | 明确的 online-only 最小实现 |
| **pi-continual** | REPL+CRUD+`/refine`+goal/gate | 有 `/gate` 叙述；体积极小 | 单扩展，几乎无社区 | inspired by PA |
| **pi-rlm** | **仅 memory/prompt**（刻意不做 skill/subagent/factory） | child LLM 提案；local/global | 小移植，`src/refine.ts` 可读 | 注释写明 port of PA refinement |
| **dsh-continual-harness** | prompt/memory/skill/subagent（**无 factory**）；基座 id 不可变 | baseline fingerprint、rollback、growth/自动 gate | 有 `src/refine.ts`+测试，插件形态 | DSH 上的参考实现 |
| **dsh-refine** | UX 壳 | 转发引擎 | 面板/历史 | 非第二算法 |
| **dsh-prime** | REPL+continual harness 复刻 | README 自认无跨轮独立 quality-gate evaluator | 小 JS 插件 | 功能复刻 |
| **RLM-Agent** | — | — | **仓库仅 148 字节 README，无实现** | 07 判断正确：空壳话术 |
| **hello-harness** | 教程文档+示例 | 教学 | 文档仓 | 非产品 |
| **gravit-agent** | 交易桌面场景 harness 叙事 | 账户/策略门（领域） | 中等体量领域产品 | 同方法换域 |
| **SICA** | **Agent 自身代码** | benchmark 评估→档案→再改 | Docker 实验可跑 | 近 DGM，非 `/refine` |
| **AetherLabsAI-RSIAgent** | 记忆/流程（权重固定） | Verifier；官方分不进学习环 | 研究框架 | 非编码助手 |
| **acosmi-RSIAgent** | 运行时/进化双环（Rust） | 配置含 holdout 等测试痕迹；维护者称约 80%、勿宣称递归收益 | 未完成运行时 | 06 已标；勿与 Aether 混淆 |
| **OpenRsi** | 内环 `scaffold.json` | 私有集+对抗复评 | `src/rsiLoop.ts` 存在 | 基准求解 RSI |
| **FrontisAI-OpenRSI** | 含 SFT/RL 后训练路径 | MLE 基准 | 大仓，非 PA 同类 | 名称易混 |
| **fibona-agent** | 运行中写自己的代码 | 未见 PA 级 refine/hold-out | 小通用于 | 自修改参考 |
| **continual-coder** | **长期记忆 CRUD**（非完整四元组） | 测试作 verifier；可选 visual gate | 小而清晰 | 思想迷你实现 |
| **kamil-harness** | Claude Code 规则/技能 | `harness_evolve.py` 声称 two-split / holdout / 生产者不打分 | 有实质脚本（~96KB） | 门控表述最接近 SimpleRSI 愿景之一，仍需自测 |
| **anton / operator-memory / 20x / pskoett / UniM0cha / microagents / BetterForAll** | 记忆、技能、编排或教材 | 各异；非 CH `/refine` | 见分类节 | 非 PA 同类 |
| **verifiers / prime-rl** | RL 环境与训练 | 训练评估 | 训练栈 | PA 旁路，非 `/refine` |

---

## 2. 最接近 prime-agent 的移植（源码核对）

### 2.1 状态模型是否完整？

| | prompt | memory | skill | subagent | factory | 基座不可变 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| prime-agent (`REFINEMENT_KINDS`) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| pi-continual-harness (`KIND_VALUES`) | ✓ | ✓ | ✓ | ✓ | ✗ | 结构化 delta，不整页重写 |
| dsh-continual-harness (`REFINEMENT_KINDS`) | ✓ | ✓ | ✓ | ✓ | ✗ | `BASE_SYSTEM_PROMPT_ID` 禁改 |
| pi-rlm (`HarnessKind`) | ✓ | ✓ | ✗ | ✗ | ✗ | 注释：刻意不做 skill/subagent |
| pi-continual | ✓（prompts/memory 目录） | ✓ | skill 目录叙述 | agent 规格 | 弱/无 PA 级 factory | 扩展级 |
| continual-harness 论文实现 | 可重写 \(p\) | ✓ | ✓ | ✓ | 领域技能 | **可改系统提示**；还可选改权重 |

**结论：** 没有一个移植在源码里完整复制 PA 的五元组（含 `factory`）。最接近的是 **pi-continual-harness** 与 **dsh-continual-harness**（四元组 + 不可变基座/反整页重写）。

### 2.2 `/refine` 是否真实存在？

```mermaid
flowchart LR
  Traj[轨迹] --> Plan[规划/提案]
  Plan --> Val[校验]
  Val --> Apply[应用 CRUD]
  Apply --> Hist[历史/回滚]
```

- **pi-continual-harness**：README + `harness_mutate` + 测试（`test/proposer.test.ts` 等）→ **真有**在线 `/refine`。回滚复用 pi session tree，不自造 snapshot 体系。  
- **pi-rlm**：`src/refine.ts` 明确 *port of prime-agent's core/refinement*；child LLM 出 structured edits → **真有**，但能力子集。  
- **pi-continual**：`extensions/continual.ts` 注册 `/refine` 与 `refine` tool → **真有**，实现更薄。  
- **dsh-continual-harness**：`src/refine.ts` 做校验/应用/fingerprint；`rollback.ts`；自动 driver → **真有**，工程味重。  
- **dsh-prime**：`index.js`/`tool.js` 挂 `/refine` → 复刻层，依赖 DSH 生态。  
- **RLM-Agent**：**没有实现文件**，只有一句 README → 07「不要当独立设计」被源码证实。

### 2.3 门控差异（相对 PA / SimpleRSI）

- 移植普遍：**无** RSIBench 式密封 hold-out 绑在 refine 接受条件上。  
- dsh：baseline conflict、blast radius、growth 限制——偏数据完整性，不是任务泛化门。  
- pi-continual-harness：强调 ACE 式结构化 delta，防 context collapse——是上下文工程门，不是评测门。  
- continual-harness 论文仓：环境奖励 + 可选权重学习，和「个人编码 Agent 产品」不是一条路。

---

## 3. 机制不同的自改进 Agent

### 3.1 SICA（`self_improving_coding_agent`）

- 循环：benchmark 评估 → 档案 → Agent 在 Docker 里改**自己的代码库** → 再评估（`runner.py` / `base_agent/`）。  
- 与 PA：改的是 **Agent 源码**，不是会话 harness CRUD。  
- 日常助手：否；研究/实验：是（需 Docker、API key）。

### 3.2 AetherLabsAI/RSIAgent vs acosmi/RSIAgent

- **Aether**：训练-free 探索 + 记忆；Verifier；测试时冻记忆（README / `core/`）。研究框架。  
- **acosmi**：Rust 双环（在线执行 / 离线进化），README 明确 **勿宣称测到递归收益或生产宿主**；测试里出现 holdout 等词，但是未完成产品。  
- 同名异物：目录已用 `AetherLabsAI-RSIAgent` / `acosmi-RSIAgent` 分开。

### 3.3 AlexWortega/OpenRsi vs FrontisAI/OpenRSI

- **OpenRsi**：`agent/inner/scaffold.json` + `src/rsiLoop.ts`——外环改内环 scaffold，私有分/复评。基准求解 RSI。  
- **FrontisAI-OpenRSI**：大仓，含 OpenMLE / SFT-RL 路径（源码树可见 `OpenMLE-ERL`）——更宽，和 PA 冻结权重 harness 不是一类。

### 3.4 fibona-agent / continual-coder / kamil-harness

- **fibona**：bootstrap 自写代码；未见 PA 级 refine 历史机。  
- **continual-coder**：`harness/refiner.py` 明确 *trajectory → memory CRUD*；测试当内环 verifier——小而诚实。  
- **kamil-harness**：`.claude/skills/harness-evolve/scripts/harness_evolve.py`（约 96KB）写明 two-split、holdout、生产者不打分、worktree gate——**源码层比 07 仅读 README 时更值得看**；仍须自行跑 `selfcheck`，不能当已验证成品。

---

## 4. 记忆型 / 插件 / 训练栈（为何不当内核）

- **anton**：产品向助手；记忆文件与技能，未见 CH 式 refine 状态机。  
- **operator-memory / 20x / pskoett self-improving-agent / UniM0cha self-improving-skills**：上下文引擎、任务桌面、OpenClaw 技能、Hermes 式 SKILL 蒸馏——可借鉴 Skill 生命周期，不是完整 RSI Agent。  
- **microagents / BetterForAll self-improving-agents**：早期实验与四级教材。  
- **verifiers / prime-rl**：GRPO/PPO 等训练与环境库——与 `/refine` 正交；可作 SimpleRSI 后期可选权重分支，不能替换 Gate。

---

## 5. 对 SimpleRSI 的具体借鉴

**值得打开源码精读（按优先级）：**

1. `prime-agent/crates/pa-core/src/refinement/` — 五元组 + plan/apply/rollback 产品级参考。  
2. `dsh-continual-harness/src/refine.ts` + `domain.ts` — 校验、fingerprint、不可变基座 id、无 factory 的四元组实现。  
3. `pi-continual-harness/src/{types,store,proposer}.ts` — 最小 online CRUD + 测试。  
4. `pi-rlm/src/refine.ts` — 刻意裁剪后的移植说明（哪些故意不做）。  
5. `kamil-harness/.../harness_evolve.py` — 双边/holdout 门控的工程草稿（需验证）。  
6. `continual-coder/harness/refiner.py` — 记忆 CRUD 外环的最小可读实现。  
7. `OpenRsi/src/rsiLoop.ts` + `scaffold.json` — 「改 scaffold + 私有评价」对照。  
8. `self_improving_coding_agent/runner.py` — 改自身代码 + benchmark 档案。

**体量太小或空壳，不必当内核：**  
`RLM-Agent`（空）、`pi-continual`（薄）、`dsh-prime`（复刻）、纯文档 `hello-harness`、教材仓。

**组合注意：**

- 移植几乎都 **缺 factory**、**缺密封 hold-out**；不要把「有 `/refine`」当成 SimpleRSI Gate。  
- `continual-harness` 论文实现 **允许改系统提示甚至权重**——与 SimpleRSI「冻结权重 + 不可变评价器」默认配方冲突，只能当对照。  
- Skill 插件族（UniM0cha 等）可做 Adapter 目标，合并仍走 `rsi.yaml` Gate。  
- `verifiers`/`prime-rl` 与 Agent Lightning 一样：可选 RL 后端，不是第一代闭环。

---

## 6. 与 07 文档的重要差异（源码证实）

1. **RLM-Agent 比 07 更空**：07 已怀疑话术仓；实测 **仅 README 148 字节，无任何实现文件**。  
2. **factory 几乎未被移植**：07 写 PA 有 factory；克隆的 pi/dsh 移植源码多为 **四类 kind**，pi-rlm 仅两类。  
3. **kamil-harness 门控代码比 07 观感更实**：07 因 0 star 降权；源码中有完整 `harness_evolve.py` 与 split/holdout 设计注释——**仍未复现**，但「可看源码优先级」应上调。  
4. **pi-rlm 主动裁剪**：源码注释写明不做 skill/subagent/rollback history 的完整 PA 集——07 写「含 `/refine`」正确，但完整度低于四元组移植。  
5. **gravit-agent**：目录是交易 desk/account/strategies，不是通用编码 Agent 骨架——07「换领域」判断成立。  
6. **版本**：`prime-agent` HEAD 仍为分析博客时的 `5efc589`（未强行 fetch）。

其余分类（SICA≈DGM、OpenRsi≠FrontisAI、anton 偏记忆、训练栈旁路）与 07 **一致**，源码未推翻。

---

## 7. 主要结论（可转述）

07 文里真正「像 prime-agent」的开源物，克隆后确认多数是 **挂在 pi / DeepSeek Harness 上的小型 Continual Harness 层**：`/refine` 或等价 CRUD **确实存在**，但状态模型普遍少于 PA（常见缺 `factory`），门控也到不了密封 hold-out。  
**SICA / OpenRsi / Aether RSIAgent** 是另一条机制（改自身代码、改 scaffold、探索记忆），不能当 PA 平替。  
**Pankaj2512/RLM-Agent 是空壳。**  
对 SimpleRSI：继续以 PA + dsh/pi-continual-harness 为 harness 状态机参考，以 kamil/continual-coder/OpenRsi 为门控与外环对照；内核仍应自建 Worktree + 独立 Gate，不要 fork 任一移植当通用管线。
