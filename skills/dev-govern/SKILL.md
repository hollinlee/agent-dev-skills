---
name: dev-govern
description: >-
  初始化或巡检项目资产登记表、正式文档白名单和 AGENTS.md，核对代码与文档漂移，在验收后安全清理指定任务草稿。
  用于项目接入、规则治理与任务收尾。
---

# 项目治理和任务收尾

在目标仓库运行 [govern.py](scripts/govern.py)，路径按安装位置调整。普通修复不依赖项目初始化。由 `dev-delegate` 的主管负责交接与清理决策，受派专员保留其他人的记录。

## 首次接入

```bash
python3 skills/dev-govern/scripts/govern.py init
```

默认保留已有文件。检查输出中的 `skipped_existing`，核对旧版 `AGENTS.md` 的单会话约定、固定模型和允许并行的条件。用户要求迁移时只改相关条款，保留项目自己的约束。避免用 `--force` 覆盖本地配置。

- 对照真实调用点，把样式 Token、配置中心、公共模块和正式 Markdown 登记在 `.agents/project-registry.yaml`。已有文档按 `dev-docs` 盘点。UI 项目按需核对 `DESIGN.md`。
- `AGENTS.md` 保留项目入口、适用边界和需要判断的规则。`.agents/delegate.yaml` 是可选 CLI 配置样例，默认无有效覆盖。`.dev/` 用于临时材料，初始化时加入 `.gitignore`。

## 巡检与 Shift Left

```bash
python3 skills/dev-govern/scripts/govern.py validate
python3 skills/dev-govern/scripts/govern.py status
```

`validate` 检查登记路径、Markdown 白名单、断链和 `AGENTS.md` 行数预算。`status` 汇总原生任务签收状态、CLI 在途作业和最近审查、试用结论。主管用 `supervise.py status` 查看具体跟进时点。

整理规则时，从近期修复、返工或用户纠正中挑出有证据的重复问题。先找能消除错误的代码边界，其次用类型、lint、测试或运行时验证。用一个已知错例和一个合法样例检验，再精简被替代的指令。对仍需判断的规则，用同一批任务对比有无规则的结果。保留项目政策和风险说明，避免把个别偏好升级成全仓禁令。

## 验收与清理

1. 任务有草稿且准备收尾时，先运行 `sync-check`。已提交的改动用 `--base-ref <ref>` 指定比较基准，收尾也传相同基准。
2. 结合 `mentions_changed_files`、`stale_doc_issues` 和真实 diff，按 `dev-docs` 原地修订受影响的正式文档与登记表。清除已删除接口的旧引用、失效链接，补登新公共资产。重新检查。
3. 满足项目验收要求且获准清理后，仅对指定 ID 执行 `finish`。有需要保留的调试记录、实测证据或等待用户验收时，保留草稿。

```bash
python3 skills/dev-govern/scripts/govern.py sync-check --task-id export-stream
# 确认后按实际情况选择一条
python3 skills/dev-govern/scripts/govern.py finish --task-id export-stream --docs-synced
python3 skills/dev-govern/scripts/govern.py finish --task-id export-stream --no-doc-impact "内部实现变更，导出接口与使用说明均未变化"
```

`finish` 会删除该任务目录。原生任务还有未签收项、CLI 作业在途、已启动的审查或试用尚未通过时，清理会被拦截。新版 CLI 的实现任务还须取得独立试用通过记录。没有脚本记录时由主管逐项核验。缺少同步说明、残留旧引用、声称已同步却无相应文档改动，或仓库校验失败时，会保留草稿并报告原因。按报告修正后重试。
