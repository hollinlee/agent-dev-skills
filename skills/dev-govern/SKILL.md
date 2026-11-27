---
name: dev-govern
description: >-
  初始化并维护项目资产登记表 .agents/project-registry.yaml（全局样式 Token、配置中心、公共模块与正式文档白名单），
  管控 AGENTS.md 行数预算，巡检失效路径与野生 Markdown 文档，并在人类实测验收后一键清理 .dev/tasks/<task-id>/
  施工草稿。在首次接入业务仓库、需求验收收尾或仓库健康巡检时调用。
---

# `dev-govern` —— 项目资产档案管家与验收无痕收尾

`dev-govern` 负责对抗代码库的长期熵增：防止 `AGENTS.md` 越写越臃肿、防止新增公共组件无人登记导致后续重复造轮子、拦截满仓库乱建的野生说明文档，以及在任务完成后彻底清理施工草稿。

## 标准命令（[govern.py](./scripts/govern.py)）

### 1. 首次接入业务仓库（`init`）
一键生成 `.agents/project-registry.yaml`、`.agents/delegate.yaml`、精简版 `AGENTS.md`，并自动确保 `.dev/` 写入 `.gitignore`：

```bash
python3 skills/dev-govern/scripts/govern.py init
```
执行 `init` 后，主控 Agent 应快速扫描一次当前业务仓库，把真实的全局样式文件、配置中心目录、公共组件路径及正式 `.md` 文档填入 `.agents/project-registry.yaml`（前端项目如需建立统一视觉规范，可配合运行 `python3 skills/dev-ui/scripts/ui_audit.py init-design` 生成并自动加白 `DESIGN.md`）。

### 2. 验收后无痕收尾（`finish`）—— 仅在人类门禁 2 通过后执行
**必须在用户本地实测满意并明确验收后，才允许运行 `finish`：**

```bash
python3 skills/dev-govern/scripts/govern.py finish --task-id <task-id>
```

收尾阶段同步执行三项核对：
1. 若本次任务新增了**公共组件/工具函数**、**全局配置模块**或**样式 Token 文件**，将其补充登记到 `.agents/project-registry.yaml`。
2. 若外部行为或架构设计发生变化，**原地更新 `docs_whitelist` 中已有的正式文档**（严禁擅自新建未加白的 `.md` 总结文件）。
3. `govern.py finish` 会自动删除 `.dev/tasks/<task-id>/` 下的探索、方案、评审及 UI 对比页草稿，并自动执行一次 `validate` 确保仓库处于健康状态。

### 3. 仓库卫生巡检（`validate`）
校验登记的所有资产路径是否真实存在、仓库内是否混入了未列入白名单的 `.md` 文件，以及 `AGENTS.md` 是否控制在行数预算（默认 120 行）以内：

```bash
python3 skills/dev-govern/scripts/govern.py validate
```

### 4. 在途任务看板（`status`）
查看 `.dev/tasks/` 下所有进行中任务的当前轮次、返工次数与熔断状态：

```bash
python3 skills/dev-govern/scripts/govern.py status
```
