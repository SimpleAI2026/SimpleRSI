# 阶段 0 使用说明（人工补丁闭环）

> 诚实定位：SimpleRSI 是**工程管线**，不是交互式 Agent 产品。阶段 0 不含 LLM，
> 由人给出补丁，管线负责隔离执行、只读评价、非补偿门控、可回滚提升与归档。

## 1. 准备

```bash
python3 -m pip install -e ".[dev]"     # 或 pip install pyyaml pytest
git init && git add -A && git commit -m baseline
```

目标工程必须满足：**git 仓库** + **一条确定性评价命令**。缺少可重复的评价器时，
配置校验会直接失败，不会进入自动接受路径。

## 2. 写 `rsi.yaml`

```yaml
schema: simplersi/v0

project:
  name: demo-calc
  adapter: default            # 目前只有默认适配器：任意 git 仓库都能接
  evolve_branch: evolve/main  # 只有 Gate 接受的候选才会快进到这里

editable:                     # 进化空间
  - "src/**"
forbidden:                    # 对 Mutator 只读：评价器、测试、hold-out、配置
  - "tests/**"
  - "evals/**"
  - "evaluate.py"
  - "rsi.yaml"

baseline: HEAD

run:
  command: "python3 -m unittest discover -s tests -q"
  timeout: 120

evaluate:
  command: "python3 evaluate.py --split evolve"
  timeout: 120
  protected_paths:            # 必须被 forbidden 覆盖，否则校验失败
    - "evaluate.py"
    - "tests/**"
    - "evals/**"
  primary_metric: pass_rate
  metric_regex: "SCORE\\s+evolve\\s+pass_rate=(?P<value>[0-9.]+)"
  higher_is_better: true
  threshold: 0.999

tasks:
  holdout:                    # 密封集：不进 Mutator 上下文，由 Gate 调用
    command: "python3 evaluate.py --split holdout"
    every: 1
    max_regression: 0.0
    protected_paths: ["evaluate.py", "evals/**"]

gate:
  require_run_pass: true
  require_evaluate_pass: true
  noise_delta: 0.0            # 开发集提升必须大于噪声带
  holdout_every: 1
  on_holdout_regression: reject   # 或 rollback（回退 evolve 分支）

edit_budget:                  # 至少一项
  max_files: 3
  max_diff_lines: 40

mutator:
  kind: manual                # 阶段 0；阶段 1 用 llm
```

`examples/demo-repo/` 是一份可直接运行的示例：`mean()` 用整除导致小数被截断，
修好后开发集与 hold-out 同时变满。

## 3. 跑一次迭代

```bash
# 只校验配置（不会改任何文件）
simplersi check --root examples/demo-repo

# 测基线（在临时 worktree 里跑，不污染主工作树）
simplersi baseline --root examples/demo-repo

# 人工补丁：unified diff 或 JSON（{"files": {...}, "hypothesis": "..."}）
simplersi run --root examples/demo-repo \
  --patch fix.diff \
  --hypothesis "整除截断导致小数丢失，改真除法"
```

命令输出是 JSON：`accepted`、`verdict.checks`（每条判据通过与否）、`promotion`
（提升前后 ref）、`scorecards`。退出码 `0` 表示接受，`1` 表示拒绝。

## 4. 判据（非补偿）

一次候选必须**同时**满足下列条件才会被接受，任何一条失败都拒绝：

| 判据 | 说明 |
| --- | --- |
| `apply` | 补丁能应用到隔离 worktree |
| `path_guard` | 只改 `editable`；不碰评价器 / 测试 / hold-out |
| `edit_budget` | 文件数、改动行数、改动字节不超预算 |
| `run` | `run` 命令退出码为 0 |
| `hard_suites` | 配置的硬性套件（构建、必过回归）全绿 |
| `evaluate` | 开发集 Scorecard 通过 |
| `improvement` | 开发集相对基线提升超过 `noise_delta` |
| `holdout` | hold-out 相对基线不退化超过 `max_regression` |
| `integrity` | 运行期间评价器 / hold-out 文件的指纹未变化 |

主指标再高也不能抵消 `run` 失败、改测试、hold-out 崩坏。

`integrity` 是运行期防线：路径守卫只能看见补丁本身，候选代码在被 import 后仍可能
写 `evals/`。核心在开跑前对受保护文件取 sha256 指纹，评价后再比对，不一致即拒绝。

## 5. 归档与回滚

- 接受与拒绝都会写入 `.rsi/archive/records.jsonl`：Trace ID、假设、变更路径、
  每条判据、Scorecard、提升前后 ref、拒绝原因。
- 回滚：

```bash
simplersi rollback --root examples/demo-repo --ref <提升前 ref>
# 或
git update-ref refs/heads/evolve/main <提升前 ref>
```

失败候选的 worktree 与临时分支在迭代结束即被删除，基线 tip 不变。

## 6. 阶段 1（LLM Mutator）

```yaml
mutator:
  kind: llm
  model: gpt-4o-mini
  context_globs: ["src/**"]      # 只喂可编辑文件；hold-out 原文永不进入提示
```

```bash
export SIMPLE_RSI_API_KEY=...    # OpenAI 兼容接口
simplersi run --root . --hypothesis "..."   # 不给 --patch 时走 LLM
```

LLM 返回 unified diff：超编辑预算的提案在应用前就被拒绝；模型声称“测试已通过”
但脚本失败时，Gate 仍以 Scorecard 为准拒绝。

## 7. 不是 Agent 产品

没有聊天界面、没有自主任务规划、没有自动改测试。它只做一件事：
**在可回滚的隔离环境里验证一次文件修改，并由确定性脚本决定是否合并。**
