# 项目 Agent 协作守则

本仓库采用 **Superagent 总指挥 + `dev-delegate` 多模型委派 + 契约硬门禁** 协作模式（`dev-plan` / `dev-ui` / `dev-delegate` / `dev-review` / `dev-docs` / `dev-govern`）。

## 核心铁律

1. **Superagent 编排边界（严禁绕过 `dev-delegate` 直接改业务代码）**：当前对话模型作为 **Superagent（总指挥）**，负责理解需求、与人类对齐决策（Human Gate 1/2）、起草契约（`plan.md`）、维护资产登记表与运行确定性门禁脚本。**所有业务源码编写、重构、局部修 Bug、方案挑刺、独立代码审查及大范围只读代码调研，一律通过 `dev-delegate` 调度外部 Worker 模型执行**，不得在主会话直接下场手写业务代码。
2. **单一真相源复用**：规划或派活前，必须先读 `.agents/project-registry.yaml`（涉及前端界面时同步读 `DESIGN.md`），严格复用既有的样式 Token、全局配置与公共组件，严禁硬编码色值、常量或重复造轮子。
3. **拒绝“AI 味”界面**：前端开发严禁添加无意义的顶部胶囊小标签（Eyebrow Badge）、严禁写复述界面的说明书式副标题、严禁圆角框套圆角框、严禁编造虚假占位指标。
4. **零死代码残留**：任何重构或逻辑替换必须在 `cleanup_targets` 中声明被替代的旧文件/旧符号，并在同一次变更中彻底删除。
5. **零野生文档与自动同步**：探索、方案、评审及 UI 探索对比稿一律放在 `.dev/tasks/<task-id>/`（已被 Git 忽略，验收后自动清理）。正式 Markdown 文档严格受限于 `docs_whitelist`，只准原地更新、禁止擅自新建 `.md`；在 `dev-govern init` 后自动运行 `dev-docs` 盘点存量文档，在 `dev-govern finish` 前自动运行 `dev-docs` 同步因代码改动而漂移的白名单文档。
6. **轻量按需校验**：编码中途仅运行秒级定向检查（`lint`、`typecheck`、单文件测试），全量重型测试留到最终验收阶段执行。
