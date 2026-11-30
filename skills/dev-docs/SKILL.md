---
name: dev-docs
description: >-
  主动文档整理、去重归并、失效链接/路径体检与代码-文档漂移同步技能。内置零 Token 体检脚本 docs_audit.py，
  自动与 dev-govern 前后联动：在 `dev-govern init` 之后自动盘点存量文档并收敛白名单；在人类验收后、`dev-govern finish`
  之前自动对照本次代码改动同步白名单正式文档；当 `dev-govern validate` 报出野生文档或用户要求整理/瘦身文档时也可自动调用。
---

# `dev-docs` —— 主动文档整理、体检与代码-文档同步

`dev-docs` 负责把仓库文档从“越积越乱、与代码脱节”拉回到**精简、单一真相源、与最新代码同步**的状态。它与 `dev-govern` 形成**前后自动闭环**：

- **后置联动（`dev-govern init` 之后）**：新接入老仓库完成 `govern.py init` 后，自动盘点存量 `.md`（合并碎片、清理过时记录、收敛正式文档进 `docs_whitelist`）。
- **前置联动（`dev-govern finish` 之前）**：需求通过**人类门禁 2**验收、尚未删除 `.dev/tasks/<id>/` 之前，自动对照本次代码改动与 `plan.md` 同步更新受影响的白名单文档，随后再交棒 `govern.py finish` 清草稿与终检。
- **按需独立触发**：用户提出“整理文档 / 检查文档是否过期 / 清理多余 `.md`”或 `govern.py validate` 发现未加白文档与超长 `AGENTS.md` 时调用。

---

## 文档整理四大原则

1. **单一真相源（SSOT）**：同一主题只保留一份权威文档。发现多份内容重叠的 `.md`，优先合并到主文档并删除冗余副本，不让相似文档长期并存。
2. **以最新代码为准（Code as Truth）**：文档里的命令、目录路径、配置项、接口说明与源码冲突时，一律以源码为准校准文档。
3. **删除/大幅合并前先确认**：原地修正死链接、校准过期描述或补充新功能说明可直接推进；但**删除存量 `.md` 或把多份文档合并销毁前，必须先列出清单请人类确认**，避免误删有价值的业务记录。
4. **零增生、严守白名单**：所有正式文档必须登记在 `.agents/project-registry.yaml` 的 `docs_whitelist`；临时分析草稿一律放 `.dev/`，严禁整理完反而多出新的野生 `.md`。

---

## 标准执行流程

### 第一步：运行零 Token 文档体检脚本（`docs_audit.py`）
在阅读或修改任何文档前，先运行确定性扫描脚本摸清全局现状：

```bash
# 常规全面体检（盘点所有 .md、未加白文档、失效相对链接、失效代码路径引用、重复标题、空壳/超长文档）
python3 skills/dev-docs/scripts/docs_audit.py audit --warn-only

# 验收收尾前（dev-govern finish 之前）：额外交叉比对 git 变更，定位可能发生漂移的白名单文档
python3 skills/dev-docs/scripts/docs_audit.py audit --with-drift --warn-only
```
*（安装在目标业务仓库 `.agents/skills/` 下时，路径调整为 `.agents/skills/dev-docs/scripts/docs_audit.py`。）*

`docs_audit.py` 零 Token 自动检出六类问题：
- `UNWHITELISTED_MARKDOWN`：未登记在 `docs_whitelist` 的野生 `.md`。
- `BROKEN_LINK`：文档中指向不存在文件/目录的相对链接。
- `STALE_CODE_REF`：行内反引号引用的仓库源码路径已不存在（如重构/改名后漏更新文档）。
- `DUPLICATE_TITLE`：多个 `.md` 使用相同 H1 标题（疑似重复文档）。
- `EMPTY_DOC` / `OVERSIZED_DOC`：几乎为空的占位文档或超过行数预算（默认 400 行）的臃肿文档。
- `drift_candidates`（传入 `--with-drift` 时）：正文引用了本次 `git` 已改动源码的白名单文档清单。

### 第二步：按场景执行整理动作

#### 场景 A：`dev-govern init` 之后的存量文档盘点
1. 对照 `docs_audit.py` 输出，将仓库现有 `.md` 分为三类呈现给用户确认：
   - **保留并加白**：核心正式文档（如 `README.md`、`AGENTS.md`、`DESIGN.md`、`docs/architecture.md`）。
   - **合并后删除**：零散但仍有价值的历史笔记/补充说明（说明合并到哪份主文档）。
   - **直接清理**：已彻底过期的临时记录、空壳文件或重复草稿。
2. 经用户确认后执行合并/清理（大型仓库核对文档与代码一致性时，可派 `dev-delegate --role explore` 只读核查；大批量文档改写可派 `dev-delegate --role quick --allowed-files "..."` 执行），并同步更新 `.agents/project-registry.yaml` 的 `docs_whitelist`。

#### 场景 B：`dev-govern finish` 之前的改动同步（推荐自动执行）
1. 配合 `govern.py sync-check --task-id <task-id>` 运行 `docs_audit.py audit --with-drift --warn-only`，结合 `.dev/tasks/<task-id>/plan.md` 与 `drift_candidates` 检查本次改动是否影响了外部用法、命令、配置项或目录结构。
2. 若无文档漂移且无 `BROKEN_LINK` / `STALE_CODE_REF`，直接放行进入 `govern.py finish --task-id <task-id> --no-doc-impact "<原因>"`。
3. 若存在漂移，**原地重写/清理**受影响的白名单文档（删除与新实现冲突的旧段落，严禁只追加不删旧、严禁新建未加白的总结 `.md`），随后再执行 `python3 skills/dev-govern/scripts/govern.py finish --task-id <task-id> --docs-synced`。

#### 场景 C：独立大扫除 / 专项整理
1. 对照体检报告逐项修复死链接、校准过期代码路径、精简超长文档与 `AGENTS.md`（确保不超过 120 行预算）。
2. 如需核对多模块文档与源码的一致性，通过 `dev-delegate --role explore` 分模块只读核查，避免塞爆 Superagent 上下文。

### 第三步：严格复检闭环
整理完成后，依次运行文档严格审计与仓库卫生校验，确保两项均返回 `"ok": true`：

```bash
python3 skills/dev-docs/scripts/docs_audit.py audit
python3 skills/dev-govern/scripts/govern.py validate
```
