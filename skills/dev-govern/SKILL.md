---
name: dev-govern
description: >-
  从工程经验提炼可验证的防错措施，精简 AGENTS.md，按需维护资产登记和文档白名单。
  核验任务状态、文档同步和记录保留情况，归档已完成的工作。
---

# 项目治理与经验沉淀

先看项目已有的约定、自动化检查和近期返工。普通改动无需初始化。由 `team-orchestrator` 负责团队分工和签收，`dev-docs` 核实文档内容，本技能维护项目规则与记录。

## 让经验在下一次改动时生效

- **从故障找约束。** 记录触发条件、后果和当时漏过的原因。区分可推广的风险和一次性偏好。高代价的单次故障也值得防范。
- **把检查放到最早可靠的位置。** 先查现有覆盖。按 `dev-plan` 优先从接口、类型和数据归属消除错误状态，再考虑 lint、测试或回放。选维护成本合理的一处。例如比较基准无效时就中止归档，另用有效基准确认正常收尾。
- **证明措施有用。** 按 `dev-review` 用旧错反例和合法输入验证，再确认日常开发或 CI 确实运行该检查。误报较多时先提示。已有可靠保护后，删去重复提醒，保留业务原因和例外。

## 保持项目指令简短

`AGENTS.md` 留下项目入口、权限边界、关键业务语义和需要判断的取舍。操作细节链接到维护源。遇到冲突先核对适用范围和实际流程。不要为缩短篇幅移除审批、安全或兼容性要求。

从项目根目录按需运行[治理脚本](scripts/govern.py)，按安装位置调整路径。

```bash
python3 skills/dev-govern/scripts/govern.py validate
python3 skills/dev-govern/scripts/govern.py status
```

`validate` 检查本地链接及已启用的项目规则。默认超过 120 行仅提示复核，可用 `governance.agents_md_max_lines` 调整，设为 0 关闭。`status` 查看活跃任务、未签收项与审查试用状态。

## 按需接入

- 需要[协作模板](references/AGENTS.example.md)时运行 `python3 skills/dev-govern/scripts/govern.py init`。同时提供可选 CLI 配置示例并忽略本地 `.dev/`。已有文件默认保留，检查 `skipped_existing`。
- 共享模块、配置或样式经常被重复实现时，用 `init --registry` 创建[登记表](references/project-registry.example.yaml)，只登记确有复用价值的路径。
- 项目要限制正式文档时，新建登记表可用 `init --whitelist`，初始允许 `README.md` 和 `AGENTS.md`。已有登记表直接维护 `docs_whitelist`，可用 `docs/*.md` 等模式。省略或设为 `[]` 时关闭白名单，任务的文件范围仍然生效。

## 收尾与记录保留

先核对是否还有未决工作。对照实际变更与文档，已提交的改动在两步均传相同的 `--base-ref`。有影响时同步后使用 `--docs-synced`，无影响时改用 `--no-doc-impact "具体原因"`。

```bash
python3 skills/dev-govern/scripts/govern.py sync-check --task-id export-stream
python3 skills/dev-govern/scripts/govern.py finish --task-id export-stream --docs-synced
```

经授权收尾前检查任务目录。保留能复现实验的版本、输入、命令、原始结果，以及决策依据、放弃的路线和适用边界。需要团队长期访问的记录，按项目约定放入已有实验库或决策文档，核对引用并排除敏感数据。

`finish` 默认将整个任务移到本地 `.dev/archive/`，通过 `archived_to` 找回。同名任务分别保存。归档随本地工作区保留，不会自动备份到 Git。只有确认无需保留且获准永久删除时才加 `--discard`。两种方式都检查在途作业、签收和文档同步。Git 比较失败、验证未通过或仍在等待验收时保留原任务。
