---
name: dev-docs
description: >-
  盘点与整理 Markdown 文档，修复断链、过期代码引用和实现漂移。用于独立文档审计、dev-govern 初始化后的存量盘点、
  验收收尾前同步正式文档，或排查过长的 AGENTS.md 与文档白名单问题。
---

# 按真实改动维护文档

用户直接调用时，主管按 `dev-delegate` 把只读盘点交给 Iris，修订交给 Page。每人只做派单的一项。先核对已签收的接口和使用方式，再改指定文档。只要求检查时给出问题和位置，保留原文件。

## 盘点

在目标仓库运行 [docs_audit.py](scripts/docs_audit.py)，按安装位置调整路径。与任务或 Git 改动对照时追加 `--with-drift`。

```bash
python3 skills/dev-docs/scripts/docs_audit.py audit --warn-only
```

先看未登记 Markdown、断链、过期路径、同名标题、空壳或超长文档。`drift_candidates` 是候选列表，须对照真实 API、命令和用户路径核查。相同标题或文件很长并不足以决定删除。

## 根据场景处理

- **首次接入**。按 `dev-govern init` 的输出，将真实正式文档登记到 `.agents/project-registry.yaml` 的 `docs_whitelist`。列出建议合并、归档或删除的内容，以及仍应保留的信息和原因。未经授权不删除已有文档。
- **同步任务**。结合 `govern.py sync-check --task-id <id>`、`plan.md` 和实际 diff，检查外部行为、命令参数、配置、目录和示例。原地改写冲突的段落，修复受影响的引用，保留历史背景。更新登记表。已有白名单时，新增正式文档须符合项目约定，临时报告留在任务目录。
- **精简 Agent 指令**。保留工程入口、权限、业务语义和需要判断的取舍。重复纠错先找可执行约束，验证它能拦住旧错并允许合法输入，再删重复描述。只在有对照数据时声称节省 Token 或提高正确率。

## 复核

重跑严格检查。已接入项目治理的仓库再跑 `validate`。若仍有问题，区分本次引入的错误和既有问题。

```bash
python3 skills/dev-docs/scripts/docs_audit.py audit
python3 skills/dev-govern/scripts/govern.py validate
```

需要清理任务草稿时，交还主管按 `dev-govern` 处理验收和 `finish`，传入文档已同步的事实或具体的无影响原因。
