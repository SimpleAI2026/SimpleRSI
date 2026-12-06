# Tasks

> **状态：已批准并实施。** 阶段 0（人工补丁闭环）与阶段 1（LLM Mutator）均已落地；
> 勾选项均有对应实现与测试。归档（7.2）待用户验收后执行。

## 1. 仓库与工程基线

- [x] 1.1 新增 `pyproject.toml`（包名 `simplersi`、Python 版本下限、pytest 开发依赖）；保持依赖最小
- [x] 1.2 创建 `src/simplersi/` 包骨架与空模块文件（按 design D1），无第三方 Agent 运行时依赖
- [x] 1.3 添加 `tests/` 与最小夹具 git 仓库生成工具（不引用 `thirdparty/`）
- [x] 1.4 确认 `.gitignore` 仍排除 `thirdparty/`、`.venv/`；CI 拒绝暂存该路径

## 2. 配置与适配器

- [x] 2.1 实现 `rsi.yaml` 加载与校验（editable/forbidden/run/evaluate/gate/mutator）
- [x] 2.2 实现默认 `ProjectAdapter`；forbidden 未覆盖评价器/hold-out 时失败
- [x] 2.3 编写示例 `examples/demo-repo/rsi.yaml` 与确定性评价脚本

## 3. Workspace 隔离

- [x] 3.1 实现 git worktree 后端：spawn / apply_patch / discard / promote
- [x] 3.2 禁止路径写入检测测试（改测试文件必须失败）
- [x] 3.3 失败丢弃后基线 tip 不变的集成测试

## 4. Runner / Evaluator / Gate

- [x] 4.1 Runner：在 Workspace 执行 `run`，收集退出码与日志轨迹
- [x] 4.2 Evaluator：执行只读 `evaluate`，产出 Scorecard
- [x] 4.3 Gate：非补偿条件（硬性套件、阈值、预算）；开发集与 hold-out 分离
- [x] 4.4 测试：分数上升但改评价脚本 → 拒绝；hold-out 退化 → 拒绝

## 5. 阶段 0 闭环

- [x] 5.1 `ManualMutator`：从补丁文件或 diff 读入，强制假设与预算字段
- [x] 5.2 `loop` 编排一次迭代；CLI 跑通 demo：accept / reject 路径
- [x] 5.3 Archive 写入 JSON/日志（提升前后 ref、Trace ID、拒绝原因）
- [x] 5.4 文档：阶段 0 使用说明（诚实：非 Agent 产品）

## 6. 阶段 1（LLM Mutator）

- [x] 6.1 `LlmMutator`：产出文件补丁；上下文禁止 hold-out 原文
- [x] 6.2 编辑预算强制；超预算不 apply
- [x] 6.3 hold-out 自动进入 Gate；接受失败可回滚到 Archive 记录的 ref
- [x] 6.4 回归：模型自评通过但脚本失败 → 仍拒绝

## 7. 收尾

- [x] 7.1 `openspec validate bootstrap-python-rsi-pipeline --strict` 在实施末态仍通过
- [ ] 7.2 用户确认阶段 0/1 验收后执行 `openspec archive bootstrap-python-rsi-pipeline`
- [x] 7.3 确认 GitHub 树仍无 `thirdparty/`
