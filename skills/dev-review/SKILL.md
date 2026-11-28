---
name: dev-review
description: >-
  执行零 Token 确定性门禁检查（文件越界拦截、未授权 Markdown 禁令、死代码清理核销、硬编码拦截及 UI 去 AI 味静态审查）
  与只读沙箱下的独立代码审查，内置最多 2 轮受控返修与超限熔断机制。在编码 Worker 完成代码实现或返修后调用。
---

# `dev-review` —— 确定性脚本门禁 + 独立只读代码审查

在将代码交付人类做本地实测验收（**人类门禁 2**）之前，Superagent 通过 `dev-review` 强制执行两道关卡：
1. **关卡 A —— 确定性静态脚本门禁（0 Token 消耗）**：通过 [verify_gate.py](./scripts/verify_gate.py)（以及涉及前端时的 `ui_audit.py`）对契约边界与反模式做硬性拦截。
2. **关卡 B —— 独立上下文代码审查（经 `dev-delegate --role review` 运行于 `codex exec --sandbox read-only`）**：在全新无污染上下文中挑刺业务逻辑、边界条件、架构一致性与视觉减法质量。

## 执行步骤

### 第一步：运行零 Token 确定性前置门禁
调用外部评审模型之前**必须先跑过确定性门禁脚本**——绝不在越界修改、漏删死代码或塞满硬编码的改动上浪费评审 Token：

```bash
python3 skills/dev-review/scripts/verify_gate.py --task-id <task-id>
```
*（若本次改动涉及前端/UI 文件，同步执行 `python3 skills/dev-ui/scripts/ui_audit.py audit --task-id <task-id> --strict`，静态拦截三段式废话标题、3 层以上圆角框套娃、默认紫蓝渐变与假占位数据。）*

`verify_gate.py` 强制核查以下四项：
- **文件修改范围（Allowed Scope）**：工作区所有新增、修改、删除的文件（`.dev/` 除外）必须匹配 `plan.md` 中的 `allowed_files` 或 `cleanup_targets`。
- **禁止擅自新建 Markdown（Markdown Sprawl Ban）**：任何新建或修改的 `.md` 文件必须存在于 `.agents/project-registry.yaml` 的 `docs_whitelist` 白名单内。
- **死代码核销验证（Cleanup Verification）**：`cleanup_targets` 中声明的每一个 `file:<路径>` 或 `symbol:<路径>::<标识符>` 必须已从磁盘或源码中彻底移除。
- **反硬编码扫描（Anti-Hardcode Scan）**：对非 Token、非配置中心的新增代码行做正则扫描（如拦截业务组件中的裸 6 位十六进制色值或硬编码本地端口地址）。

若静态门禁未通过：
- 若属于编码 Worker 的疏忽遗漏（如漏删 `cleanup_targets`、写出了裸色值或假占位数据），直接把 JSON 违规报告通过 `dev-delegate`（`--role implement --resume`）发回定向修复。
- 若修复确实需要改动 `allowed_files` 之外的文件，**立即停机请示人类**批准扩大契约范围。

### 第二步：调度独立只读 Code Review（`--role review`）
当静态门禁返回 `"ok": true` 后，启动全新的只读评审 Worker（默认 `astra`）审查当前 `git diff`：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role review \
  --prompt "对照 .dev/tasks/<task-id>/plan.md 与 .agents/project-registry.yaml（含 DESIGN.md 如存在）严格审查当前 git diff。"
```

### 第三步：受控返修闭环与熔断机制
Superagent 根据 `codex_dispatch.py` 返回的审查结论流转：
- **`VERDICT: PASS`**：进入 **人类门禁 2** —— 向用户清晰汇报本次完成的改动摘要与本地运行/体验方式；待用户本地实测验收通过后，调用 `dev-govern` 执行 **`sync-check` → 对照真实实现原地整理 `docs_whitelist` 正式文档与资产登记表（杜绝“新实现旧文档”）→ `finish --docs-synced`（或 `--no-doc-impact "<原因>"`）** 完成无痕收尾。
- **`VERDICT: CHANGES_REQUESTED` 且 `"escalate_to_human": false`（`rework_count < max_rework_rounds`）**：
  - 调用 `dev-delegate`（`--role implement --resume`），要求编码 Worker 对照 `.dev/tasks/<task-id>/review-round-<N>.md` 逐条修复。
  - 修复完成后，重新执行 **第一步（静态门禁）** 与 **第二步（独立复审）**。
- **`"escalate_to_human": true`（返工满 2 轮仍未收敛或触发 `ESCALATE_TO_HUMAN`）**：
  - **立即终止自动返修循环**，向用户简明呈现核心分歧或未解缺陷及可选处理方案。
