---
name: dev-plan
description: >-
  结合项目资产登记表（Project Registry）与 DESIGN.md 对代码库进行只读探索（大范围摸底可派 dev-delegate --role explore），
  起草带强制复用项与死代码清理目标的有界变更契约（plan.md），通过 dev-delegate 调用独立只读模型挑刺评审，
  并在写任何业务代码前提交人类拍板（人类门禁 1）。凡启动新功能开发、重构、界面改版或复杂缺陷修复时首先调用。
---

# `dev-plan` —— 资产感知探索、变更契约规划与独立挑刺

`dev-plan` 运行在主控 **Superagent（当前对话模型）** 会话中，将「代码库只读摸底 → 起草受控变更契约 → 独立只读模型架构挑刺 → **人类门禁 1** 拍板」收敛为一条严谨流水线。**在 `dev-plan` 阶段严禁修改任何业务源码。**

## 执行步骤

### 第一步：初始化临时任务空间并读取项目资产登记表
初始化 `.dev/tasks/<task-id>/` 草稿目录（自动确保 `.dev/` 已加入 `.gitignore`），并加载项目已登记的全局资产：

```bash
python3 skills/dev-plan/scripts/init_task.py --task-id <task-id> --title "<任务简短标题>"
```
*（当安装在目标业务仓库 `.agents/skills/` 下时，将路径相应调整为 `.agents/skills/...`。若业务仓库尚不存在 `.agents/project-registry.yaml`，请先执行 `dev-govern` 的 `init` 初始化资产档案。）*

### 第二步：资产感知型只读探索（写入 `explore.md`）
在构思具体改法之前，先对受影响模块做只读调查，并将关键事实精炼记录到 `.dev/tasks/<task-id>/explore.md`。
- 若受影响代码范围较大或需要深挖多模块调用链，优先通过 `dev-delegate --role explore --task-id <task-id>` 派发只读 Worker 侦察（可配合 `--shard` 并行探索多个子系统），再由 Superagent 汇总提炼到 `explore.md`，保持主会话上下文清爽。
- 探索报告须覆盖四项关键事实：
  1. **匹配可复用资产与 UI 规范**：对照 `.agents/project-registry.yaml` 找出本次必须复用的**全局样式 Token 文件（`style_tokens`）**、**配置中心（`config_centers`）**与**公共组件/工具函数（`shared_modules`）**。若涉及前端界面变更，同步检查 `DESIGN.md` 并激活 `dev-ui`，严禁另起炉灶写内联样式或魔法常量。
  2. **调用链与影响面摸底**：梳理目标功能的入口、上下游调用方与数据流向。
  3. **待淘汰旧代码与清理清单**：列出新方案落地后将被替代的旧函数、废弃 CSS 规则、无用导出或过期配置项，防止新旧代码并存腐化。
  4. **快速校验命令确认**：核实编码期间可在数秒内跑完的轻量级检查命令（如 `lint`、`typecheck`、单文件单测）。

### 第三步：起草有界变更契约（写入 `plan.md`）
按照 [plan.template.md](./references/plan.template.md) 模板填写 `.dev/tasks/<task-id>/plan.md`：
- **YAML Frontmatter（后续由 `dev-review` 脚本做确定性校验）**：
  - `allowed_files`：允许编码 Worker 新建或修改的精确文件路径或窄匹配模式。（严禁包含未列入 `docs_whitelist` 的 `.md` 文档；正式文档的统一整理默认在代码验收后的 `dev-govern` 收尾阶段完成，编码阶段聚焦业务代码与测试。）
  - `must_reuse`：强制要求编码 Worker 导入或消费的具体资产（格式如 `path#symbol_or_token`）。
  - `cleanup_targets`：本次变更**必须同步删除**的废弃文件（`file:路径`）或废弃符号/片段（`symbol:路径::标识符`）；纯增量需求填 `[]`。
  - `fast_checks`：允许编码 Worker 在编码中途执行的快速本地校验命令。
- **方案正文（面向人类阅读）**：聚焦讲清**外部行为变化**、**核心架构权衡**、**全局配置/样式复用映射**以及**明确不做的边界（Out of Scope）**——严禁往 `plan.md` 里倾倒几百行实现伪代码。

### 第四步：调度独立只读模型挑刺（`--role critique`）
将起草好的 `plan.md` 派发给运行在操作系统只读沙箱中的评审 Worker（默认 `astra`，可在 `.agents/delegate.yaml` 配置）进行独立审视：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role critique \
  --prompt "审阅 .dev/tasks/<task-id>/explore.md 与 .dev/tasks/<task-id>/plan.md，重点检查资产复用、死代码清理完整性与边界风险。"
```

- **`VERDICT: FUNDAMENTAL_DISAGREEMENT`（`escalate_to_human: true`）**：立即停止自动修订，将 Superagent 方案与评审替代方案及各自利弊并列呈报给用户裁决。
- **`VERDICT: REVISE`**：吸收合理的复用补充、清理遗漏或边界修正并更新 `plan.md`（提交人类拍板前最多自动修订 1 轮）。
- **`VERDICT: APPROVED`**：进入人类门禁 1。

### 第五步：人类门禁 1（编码前拍板确认）
向用户输出简明易读的方案汇报：
1. 核心改动目标与外部行为变化摘要
2. 复用的全局配置 / 样式 Token / 公共组件，以及计划同步清除的死代码
3. 根据独立挑刺意见所做的关键调整（如有）
4. 允许改动的文件范围（`allowed_files`），以及是否可拆分为互不重叠的并行分片（`--shard`）交由多个编码 Worker 并发实现

**必须等待用户明确确认同意后**，才允许调用 `dev-delegate`（`--role implement`）启动代码实现。
