# 03 SimpleRSI 通用自迭代管线方案

目标一句话：给**任意一个可运行、可打分的工程**接上同一条闭环——提案、隔离执行、确定性门控、版本化合并——而不把自身绑死在某个 Agent 框架或某门语言上。

本方案吸收 [RRSI](https://github.com/google-research/rrsi) 的 Domain + 正则化搜索、[ARSI](https://github.com/ARSI-LAB/ARSI) / [Proteus](https://github.com/proteus-evolve/Proteus) 的配方与插件、[GEPA](https://github.com/gepa-ai/gepa) 的 Adapter、[RSI-Flow](https://github.com/quqxui/RSI-Flow) 的三分离契约、[OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve) 的评分函数 + 进化档案。不假设用户已经有 Agent Harness；一个普通 Git 仓库加测试命令就应能起步。

## 1. 设计原则

1. **进化对象是仓库里的文件，不是模型权重。** 权重更新如需出现，只能作为后续可选插件，且必须走另一条数据与门控通道。
2. **通用性来自适配器，不来自「一个能改一切的超级提示」。** 核心循环不理解 Go、Python 或 LangGraph，它只理解 Workspace、RunResult 和 Scorecard。
3. **评估器与门控对候选只读。** 这是防 Reward Hacking 的第一约束，不可配置关闭；最多允许「更严」，不允许「更松到可改测试」。
4. **每次合并都必须可归因、可回滚。** 无 Trace ID、无假设、超预算的大补丁直接拒绝。
5. **选候选和报成绩用不同数据。** 训练/开发集用于 Gate 的日常选择；密封 hold-out 只用于 milestone 与对外指标。

```mermaid
flowchart TB
    YAML["rsi.yaml<br/>声明：改什么 / 怎么跑 / 怎么评 / 何时合并"]
    YAML --> Core["SimpleRSI Core Loop"]
    subgraph Adapters["项目适配层"]
        PA["ProjectAdapter"]
        WS["Workspace"]
        RN["Runner"]
        EV["Evaluator"]
    end
    subgraph CoreMods["与项目无关的核心"]
        MU["Mutator"]
        GT["Gate"]
        AR["Archive"]
        MEM["Memory"]
    end
    PA --> WS
    Core --> MU
    MU --> WS
    Core --> RN
    RN --> EV
    EV --> GT
    GT --> AR
    GT --> MEM
    GT -->|"accept"| WS
```

## 2. 核心抽象

下面是逻辑接口，首版建议用 Python 实现（生态最齐：git、pytest、评估库、LLM SDK）。其他语言工程通过 Adapter 调它们已有的测试命令，不必重写为核心语言。

### 2.1 `ProjectAdapter`

一个工程如何被「看见」。RRSI 的 Domain、ARSI 的 Application、GEPA 的 Adapter 都是这个角色。

```python
class ProjectAdapter(Protocol):
    def load(self, root: Path, cfg: RsiConfig) -> ProjectContext: ...
    def editable_paths(self, ctx: ProjectContext) -> list[PathPattern]: ...
    def forbidden_paths(self, ctx: ProjectContext) -> list[PathPattern]: ...
    def baseline_ref(self, ctx: ProjectContext) -> GitRef: ...
    def detect_stack(self, ctx: ProjectContext) -> StackHint: ...
```

`editable_paths` 是进化空间；`forbidden_paths` 必须包含评估器、门控、hold-out 数据、CI 密钥、`.rsi/locked/**`。

### 2.2 `Workspace`

一次候选的隔离副本。默认后端是 `git worktree`；可选 Docker / 临时目录。

```python
class Workspace(Protocol):
    def spawn(self, parent: GitRef, cand_id: str) -> Worktree: ...
    def apply_patch(self, wt: Worktree, patch: Patch) -> ApplyResult: ...
    def commit(self, wt: Worktree, msg: str) -> GitRef: ...
    def promote(self, wt: Worktree) -> GitRef: ...  # fast-forward 到 evolve 分支
    def discard(self, wt: Worktree) -> None: ...
```

规则：候选只能写 worktree 内的可编辑路径；对只读挂载的评测目录即使 `open(w)` 也要失败。

### 2.3 `Runner`

在 Workspace 里执行「任务」。任务可以是单测、基准脚本、Agent rollout、训练一步验证。Runner 不打分，只产出轨迹。

```python
class Runner(Protocol):
    def run(self, wt: Worktree, task: Task, budget: RunBudget) -> RunTrace: ...
```

`RunTrace` 至少包含：退出码、stdout/stderr 截断、耗时、资源用量、工具调用摘要（如有）、产物路径。超时和 OOM 是合法结果，记为失败轨迹而不是抛给核心循环崩溃。

### 2.4 `Evaluator`

把轨迹变成分数。必须是确定性或可校准的随机（固定种子 + 多次 trial）。

```python
class Evaluator(Protocol):
    def score(self, traces: list[RunTrace], split: Literal["evolve", "anchor", "holdout"]) -> Scorecard: ...
```

`Scorecard` 建议包含：

- `primary`: 主指标（通过率、误差、延迟的约定方向）
- `aux`: 成本（token、秒、内存）、稳定性（trial 方差）、回归锚点结果
- `passed_smoke`: 是否通过构建与冒烟

Evaluator 进程应在候选文件系统之外启动，或通过只读挂载取产物。**禁止**让候选代码自己调用 `evaluator.py` 并返回一个数字。

### 2.5 `Gate`

非补偿门控。任一条款失败即拒绝，不允许「主指标很高就忽略泄漏」。

```python
class Gate(Protocol):
    def decide(self, cand: Candidate, baseline: Scorecard, hist: History) -> Verdict: ...
```

默认条款（全部打开）：

| 条款 | 失败即拒绝的条件 |
| --- | --- |
| 路径守卫 | 修改了 forbidden 路径，或无法归属到 editable 路径 |
| 编辑预算 | 独立编辑数或 diff 行数超过本轮 `b_t` |
| 泄漏预审 | 出现 hold-out 标识、标准答案、任务专有硬编码（规则 + 可选 Critic） |
| 冒烟 | 构建失败、单测收集失败、约定入口无法启动 |
| 噪声地板 | `primary` 提升不超过已校准 `δ` |
| 回归锚点 | 既有必过任务回退 |
| 成本 | token/时延增加且主指标没有成比例提升 |
| 复杂度 | 文件体积或规则条数超阈值且无剪枝计划 |
| hold-out 大考 | 每 N 轮或 milestone 时密封集退化（触发回滚，不只是拒当轮） |

### 2.6 `Mutator`

提案器。可以是一个 LLM、一套进化策略、或多种策略的插件（RRSI / GEPA / OpenEvolve 交叉）。

```python
class Mutator(Protocol):
    def propose(self, ctx: ProjectContext, traces: list[RunTrace],
                memory: Memory, archive: Archive, budget: EditBudget) -> list[Proposal]: ...
```

每条 `Proposal` 强制字段：`trace_ids`、`component`、`hypothesis`、`expected_delta`、`patch`。缺任一字段则核心循环拒收。停滞时（收益落入噪声带）核心循环应要求 Mutator 把部分预算花在未尝试组件上。

### 2.7 `Archive`

质量-多样性档案，而不是一个 `best.json`。

```python
class Archive(Protocol):
    def add(self, cand: Candidate, scorecard: Scorecard, verdict: Verdict) -> None: ...
    def sample_parents(self, k: int, objective: str) -> list[Candidate]: ...
    def elites(self, feature_keys: list[str]) -> list[Candidate]: ...
```

最小特征平面：`primary` × `cost`。有余力再加复杂度、结构族（prompt / 工具 / 工作流 / 脚本）。拒绝的候选也要入档，供 SIM 和避免重复提案使用。

### 2.8 `Memory`

优化器级 SIM，按问题族而不是按任务 id 存储。

```python
class Memory(Protocol):
    def remember(self, rec: EditRecord) -> None: ...
    def recall(self, query: str | RunTrace, k: int = 8) -> list[EditRecord]: ...
    def falsified_hypotheses(self, cluster: str) -> list[str]: ...
```

`EditRecord`：问题簇、假设、diff 引用、预期、实测、评估上下文、裁决、复用建议。

## 3. 声明式接入：`rsi.yaml`

接入一个工程，理想情况只新增一个文件，而不是改业务代码。下面是推荐最小规范。

```yaml
schema: simplersi/v0

project:
  name: my-service
  root: .
  adapter: go-test          # go-test | python-pytest | ts-vitest | agent-harness | ml-script | custom
  evolve_branch: evolve/main

editable:
  - "src/**"
  - "prompts/**"
  - "skills/**"
  - "scripts/optimize/**"
forbidden:
  - "evals/**"
  - "testdata/holdout/**"
  - ".rsi/locked/**"
  - "rsi.yaml"
  - "**/*_gen_secret*"

tasks:
  evolve:                   # 用于日常选候选
    runner: command
    command: "go test ./internal/... -count=1"
    timeout: 10m
  anchors:                  # 累积回归锚点
    runner: command
    command: "go test ./internal/regression/... -count=1"
    timeout: 10m
  holdout:                  # 密封大考，选候选时不可见标签
    runner: command
    command: "go test ./evals/holdout/... -count=1"
    timeout: 15m
    sealed: true

metrics:
  primary: tests.pass_rate  # 越大越好
  cost: run.seconds
  minimize_cost: true

gate:
  noise_delta: auto         # 开跑前对 baseline 重复测量
  max_edit_hunks: {start: 4, end: 1, schedule: cosine}
  max_diff_lines: 120
  cost_slack: 0.15          # 成本最多恶化 15%，除非 primary 提升覆盖
  holdout_every: 5          # 每 5 轮大考
  require_trace_id: true

mutator:
  provider: llm
  model: env:SIMPLE_RSI_MODEL
  strategies: [repair, regularized_edit]   # 以后可加 gepa, map_elites, crossover

archive:
  backend: sqlite           # .rsi/archive.db
  features: [primary, cost]

memory:
  backend: sqlite
  index: lexical            # 先用关键词/组件名；后续可换向量

resources:
  max_parallel_candidates: 2
  sandbox: worktree         # worktree | docker
  network: deny
```

放置约定：

- 配置文件在仓库根目录 `rsi.yaml`，或 `.rsi/rsi.yaml`。
- 运行时状态在 `.rsi/runs/<run_id>/`：worktree 指针、TRACE、scorecard、patches。
- 锁住的评估器副本可以放在 `.rsi/locked/`（由核心在开跑时拷贝，权限只读）。

## 4. 核心循环（伪代码）

```text
load rsi.yaml
lock evaluator + holdout
calibrate noise δ on baseline
H := current commit

for t in 1..T:
    traces := Runner.run(H, evolve_tasks)
    mem := Memory.recall(traces)
    budget := anneal(t, T)
    proposals := Mutator.propose(H, traces, mem, Archive, budget)
    for p in proposals:
        if missing hypothesis or trace_id: reject
        wt := Workspace.spawn(H)
        apply p.patch if paths legal else reject
        smoke + score(evolve, anchors)
        verdict := Gate.decide(...)
        Archive.add(...)
        Memory.remember(...)
        if verdict.accept: survivors.append(wt)
    H := select_survivor(survivors) or H   # 无幸存者则保持
    if t % holdout_every == 0:
        if holdout(H) < holdout(milestone) - δ:
            H := rollback(milestone)
        else:
            milestone := H
```

内环（可选，对应 Harness²）：对单个失败任务允许在不合并主干的前提下做 Propose–Probe–Compose，任务结束丢弃临时 harness，只把「有证据的 lesson」交给 Memory。外环才改 `evolve` 分支。

## 5. 适配示例

### 5.1 Go 服务 / 库

- Adapter：`go-test`。
- Runner：`go test ./... -count=1` 或项目已有 `make test`。
- Evaluator：解析 `go test -json` 的通过率、失败用例、耗时。
- 可编辑：`*.go` 实现，但默认禁止改 `_test.go` 里的断言，除非用户显式打开「测试也可进化」（不推荐作为默认）。
- 冒烟：`go build ./...`。
- 适用改动：重试/超时策略、内部启发式、错误处理、提示词（若服务内嵌）。

### 5.2 Python 库或应用

- Adapter：`python-pytest`。
- Runner：`pytest -q --timeout=...`。
- Evaluator：pytest JUnit/JSON report。
- 可与 coverage 或 mypy 作为辅助指标，但不要让类型/覆盖率补偿功能回退。
- 若是数据脚本：用固定 fixture 目录当 evolve set，另备 hold-out fixture。

### 5.3 TypeScript / Node

- Adapter：`ts-vitest` 或 `ts-jest`。
- Runner：`pnpm test -- --reporter=json`。
- 冒烟：`pnpm typecheck && pnpm build`。
- 前端可视化回归不是确定性评估，默认不要当 primary；可用快照测试作锚点，但要防止候选「更新快照即通过」。快照文件应列入 forbidden 或需人工批准。

### 5.4 Agent Harness（提示、工具、Skill、工作流）

- Adapter：`agent-harness`。
- 可编辑：`prompts/`、`skills/`、工具包装、编排脚本。
- Runner：调用已有 harness（Pi、DeepSeek Harness、Claude Code、自研）在任务集上 rollout。
- Evaluator：单元式 verifier（代码执行、格式校验、任务脚本），禁止用「同一个模型打分自己的产物」作为唯一 primary。
- 强烈建议直接复用 RRSI/Harness² 的组件划分，和外环 lesson 沉淀。若要为已有 LangChain / AutoGen / OpenAI Agents 或裸 Python Agent **采集 rollout 与 reward**，可以把 [Agent Lightning](https://microsoft.github.io/agent-lightning/stable/05-basics/) 的 Gateway 代理当作 Runner / Trace Collector，而不是把训练器做成 Mutator。v1.0 的 `run_ppo` 会改权重，必须单独授权，不能作为默认进化后端。非权重改提示/工具的路径应看同仓库 [Skill](https://github.com/microsoft/agent-lightning/tree/main/skills)，并仍走 SimpleRSI 的 Gate。

### 5.5 ML 训练 / 数据管线脚本

- Adapter：`ml-script`。
- 可编辑：训练脚本、特征处理、搜索空间配置。
- Runner：短预算的训练或回放（分钟级 smoke + 稍长 evolve）。
- Evaluator：验证集指标 + 吞吐量/显存；hold-out 用单独数据集。
- 严禁进化对象包含测试标签或评估脚本。OpenRSI/OpenMLE 证明 MLE 域可行，但那条路线还会训练元模型，超出 SimpleRSI MVP。

### 5.6 「任意工程」的最低接入门槛

一个工程能被接入，当且仅当：

1. 是 Git 仓库（或可被导入为 Git）。
2. 能用一条命令在隔离目录里跑一组任务。
3. 能从命令输出解析出一个主指标。
4. 另有一份候选在选择阶段看不到的 hold-out 任务（再小也可以，没有则不能宣称泛化）。

不满足第 4 条时，系统可以运行，但必须在报告里标注「无密封集，结果不可信」。

## 6. 技术栈选型建议

| 层 | 建议 | 理由 |
| --- | --- | --- |
| 核心语言 | Python 3.12+ | RRSI / OpenEvolve / GEPA / RSI-Flow 均可对照；LLM SDK 成熟 |
| 包与 CLI | `uv` + `simplersi` 命令 | 与 Harness² 等现代 Python 项目一致，安装负担低 |
| 状态 | Git + worktree | 无需自研快照；与 RRSI 对齐 |
| 沙盒（第二阶段） | Docker：无网络、只读挂载 evals、cpu/内存限额 | 模型生成代码不能直接跑在宿主机 |
| 档案与记忆 | SQLite（第一阶段） | 零运维，可导出 JSONL 做审计 |
| 轨迹 | 结构化 JSONL（trace、scorecard、verdict） | 先不要绑定完整可观测平台；需要时再导出到 OpenTelemetry / Langfuse |
| Mutator 模型 | 用户自带 API Key，接口做成 provider 插件 | 核心不绑定某一家模型 |
| 可选 RL 后端（非 MVP） | [Agent Lightning](https://github.com/microsoft/agent-lightning) v1.0 + `verl` + vLLM | 只在明确要联合优化权重时接入；它改的是 policy，不是 `rsi.yaml` 里的可编辑文件。详见 [04](./04-agent-lightning.md) |
| 配置 | `rsi.yaml`（Pydantic 校验） | 声明式接入 |
| 许可证注意 | 核心建议 Apache-2.0 或 MIT | 不要把 CC BY-NC 的 OpenRSI 代码直接搬进主干 |

刻意不选 LangGraph / 某个 Agent OS 作为内核：那会把「适配任意工程」做成「先迁移到我们的框架」。Agent 只应出现在 Adapter 和 Mutator 插件里。也不要把 Agent Lightning 做成核心循环：它很适合训练「已经能跑的 Agent」的模型，但要求 GPU、`verl` 栈，并且优化目标与 SimpleRSI 的文件化门控不同。

## 7. MVP 分阶段路线图

### 阶段 0：脚手架（约 1 周）

- 仓库布局：`simplersi` 核心、`adapters/`、`examples/python-pytest`、本 `docs/`。
- 实现 `rsi.yaml` 解析、路径守卫、worktree 生命周期、命令 Runner、基于退出码/正则的通用 Evaluator。
- 人工提供一个 patch 也能走完「应用 → 测试 → 拒绝/接受」——先不接 LLM。
- 验收：对 example 仓库注入一个故意失败的补丁会被拒绝；一个真正修掉单测的补丁会被 fast-forward，并留下 TRACE。

### 阶段 1：最小自迭代闭环（推荐第一代对外可用版本）

- 接入一个 LLM Mutator，强制 hypothesis + trace_id + 编辑预算。
- Gate：冒烟、主指标、噪声校准、禁止改 forbidden。
- 密封 hold-out 每 N 轮跑一次，失败则回滚 milestone。
- SQLite Archive（至少保留全部候选）+ 简易 Memory（按组件/关键词召回失败假设）。
- 先打透 **一个** 适配器（建议 `python-pytest` 或用户主语言，如 Go）。
- 验收：在 example 上自动修复若干植入 bug，hold-out 不退化；故意把答案写进源码的补丁被 Critic/规则拒绝。

### 阶段 2：通用化与正则化

- 增加 `go-test`、`ts-vitest`、`agent-harness`、`ml-script`。
- 退火编辑预算、成本规则、锚点回归、基础泄漏规则（任务名/答案字符串）。
- Archive 升级为 `primary × cost` 的 MAP-Elites 采样。
- 可选 Docker 沙盒与网络 deny。
- 提供 `simplersi init`：扫描仓库、生成 `rsi.yaml` 草稿。

### 阶段 3：双层递归与策略插件

- 任务级临时 Propose–Probe–Compose（不合并主干）。
- Mutator 插件：GEPA 提示优化、OpenEvolve 风格交叉、RRSI 风格组件标签。
- SIM 聚类与跨运行记忆；Skill 生命周期（可参考 autoharness 的容量与淘汰，但做成可选）。
- 报告：evolve / hold-out / 成本对照，明确区分「选中用的分」和「密封集上的 ΔRSI」。
- 可选预研（不要阻塞本阶段）：若已有可接入 OpenAI 兼容 API 的 Agent，可试用 Agent Lightning 只做轨迹采集；权重更新留到单独的「RL 分支」，与 harness 合并门控隔离。

### 明确不做（至少在阶段 3 之前）

- 让管线修改评估器、测试标签或 Gate 本身。
- 无人类检查地开放网络与宿主机权限。
- 宣称「全自动无监督的通用 RSI 已完成」。公开系统能证明的是：在冻结权重和只读评估下，脚手架/代码的受约束自我改进。
- 把 OpenRSI 的模型后训练、AlphaEvolve 内部基础设施、或 Agent Lightning 的 `run_ppo` 权重更新当成 MVP 范围。后者是有价值的后续插件，不是第一代闭环的必要条件。

## 8. 建议的仓库形态（实现阶段再用）

```text
SimpleRSI/
  docs/                 # 本调研
  rsi.yaml              # 若自身也要被进化，可后加
  src/simplersi/
    config.py
    loop.py
    workspace.py
    gate.py
    archive.py
    memory.py
    mutator/
    adapters/
      python_pytest.py
      go_test.py
      ts_vitest.py
      agent_harness.py
      ml_script.py
  examples/
    python-pytest-demo/
    go-test-demo/
  tests/                # 测试的是核心循环，不给候选改
```

## 9. 落地时的决策摘要

若现在就要开工，推荐按这个顺序做选择：

1. **内核**：自研一个薄循环（Worktree + Gate + YAML），不要直接 fork 某个大而全框架。对照实现可以读 RRSI 与 RSI-Flow，体积更可控。
2. **第一个适配器**：选团队最熟、已有确定性测试的语言。对 linkxzhou 的常见工程习惯，Go 或 Python 都合适；有现成单测的那个先做。
3. **第一个 Mutator**：一个强推理模型 + 结构化 patch（unified diff）。先不要上种群和交叉。
4. **第一道防过拟合**：forbidden 路径、噪声带、hold-out 回滚。这三件事比「更多策略插件」更能决定系统是否可信。
5. **成功标准**：不是训练分接近 100%，而是密封集上的稳定正 `ΔRSI`，同时成本不失控、diff 可阅读。
6. **和 Agent Lightning 的分工**：SimpleRSI 负责「改哪些文件、如何验收、如何回滚」；Agent Lightning v1.0 负责「在真实 Harness 里跑 RL 并更新权重」。需要轨迹采集或后期联合优化时再嵌入，位置是可选的 Runner/Trace 或 RL 后端，不是替代品。Skill 的动作空间与「scorer 不可变」可以吸收进 Mutator 规范。

7. **Hugging Face 栈与个人助手**：若要做权重分支，官方可参考路径是真实 Harness 内训练（[harness adapters](https://huggingface.co/blog/harness-adapters-at-scale) 与 Agent Lightning 同类的代理采集）+ [OpenEnv](https://huggingface.co/blog/openenv) + TRL 或 verl，见 [05](./05-huggingface-rsi.md)。若第一批用户是个人编码助手，Adapter 可先对 Claude Code 工作区，或对 [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) 的 harness 状态目录；Skill 层可借鉴 [autoharness](https://github.com/tigerless-labs/autoharness) 或 [Letta Skill Learning](https://www.letta.com/blog/skill-learning/)，但合并必须仍走 SimpleRSI Gate。不要把「做个人 RSI 聊天伴侣」或 fork Prime Agent 当成 MVP：Prime Agent 已经是可运行的自我改进编码 Agent，可当完整参考和可选适配目标，却不能替代 Worktree + 密封门控，见 [06](./06-personal-rsi-agents.md) 与 [07](./07-prime-agent-and-similar.md)。

完成阶段 1 之后，再考虑是否把 RRSI 的 Domain、OpenEvolve 的档案或 GEPA 的 Adapter 以插件形式引进。那时 SimpleRSI 已经有自己的契约，引进的是策略，而不是被策略绑架。
