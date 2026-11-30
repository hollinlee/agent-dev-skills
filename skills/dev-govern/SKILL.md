---
name: dev-govern
description: >-
  初始化并维护项目资产登记表 .agents/project-registry.yaml（全局样式 Token、配置中心、公共模块与正式文档白名单），
  管控 AGENTS.md 行数预算，巡检失效路径、失效文档链接与野生 Markdown 文档；与 dev-docs 自动前后联动
  （init 后自动衔接 dev-docs 盘点存量文档；人类验收后先经 sync-check + dev-docs 原地整理正式文档，
  再通过 finish --docs-synced 门禁清理 .dev/tasks/<task-id>/ 施工草稿）。
  在首次接入业务仓库、需求验收收尾或仓库健康巡检时调用。
---

# `dev-govern` —— 项目资产档案管家与验收后文档对齐收尾

`dev-govern` 负责对抗代码库的长期熵增：防止 `AGENTS.md` 越写越臃肿、防止新增公共组件无人登记导致后续重复造轮子、拦截满仓库乱建的野生说明文档、**在验收收尾时强制整理正式文档以杜绝“新实现、旧文档”**，并在所有校验通过后彻底清理施工草稿。

## 标准命令（[govern.py](./scripts/govern.py)）

### 1. 首次接入业务仓库（`init`）
一键生成 `.agents/project-registry.yaml`、`.agents/delegate.yaml`、精简版 `AGENTS.md`，并自动确保 `.dev/` 写入 `.gitignore`：

```bash
python3 skills/dev-govern/scripts/govern.py init
```
执行 `init` 后，Superagent 依次完成两件事：
1. 快速扫描一次当前业务仓库（大型仓库可派 `dev-delegate --role explore` 只读扫描），把真实的全局样式文件、配置中心目录、公共组件路径及正式 `.md` 文档填入 `.agents/project-registry.yaml`（前端项目如需建立统一视觉规范，可配合运行 `python3 skills/dev-ui/scripts/ui_audit.py init-design` 生成并自动加白 `DESIGN.md`）。
2. **后置自动联动 `dev-docs`**：若 `init` 输出提示仓库已有其他 `.md` 文档（`"recommended_next_skill": "dev-docs"`），自动衔接 `dev-docs` 盘点存量 `.md`、清理或归并过时碎片文档，并收敛干净的 `docs_whitelist`。

---

### 2. 验收后文档整理与无痕收尾（`sync-check` → 整理文档 → `finish`）
**必须在用户本地实测满意并明确验收（人类门禁 2 通过）后，按以下三步闭环执行；严禁跳过文档整理直接收尾：**

#### 第一步：运行收尾前文档漂移扫描（`sync-check`）
在删除 `.dev/tasks/<task-id>/` 草稿之前，先跑零 Token 漂移扫描（若改动已提交，可追加 `--base-ref <ref>`）：

```bash
python3 skills/dev-govern/scripts/govern.py sync-check --task-id <task-id>
```

脚本会自动对照 `plan.md` 与当前 `git diff`，输出：
- 本次任务变更/删除的代码文件与 `cleanup_targets` 清单；
- 全部白名单正式文档的关联提示（哪些文档提到了本次改动的文件 `mentions_changed_files`）；
- **硬性旧文档问题（`stale_doc_issues`）**：白名单文档中残留的已删文件/已删符号引用（`STALE_CLEANUP_REFERENCE`）以及失效本地链接（`BROKEN_DOC_LINK`）。

#### 第二步：自动衔接 `dev-docs` 原地整理正式文档与资产登记表（核心防漂移）
在**草稿尚未删除**的状态下，自动调用 **`dev-docs`**（结合 `docs_audit.py audit --with-drift`、`plan.md`、`git diff` 与 `sync-check` 报告），逐一完成三项整理：
1. **原地重写/清理受影响的 `docs_whitelist` 正式文档（杜绝“新实现旧文档”）**：
   - 优先核查 `mentions_changed_files` 非空或存在 `stale_doc_issues` 的文档，同时通览其余白名单文档（含 `README.md`、`AGENTS.md`、`DESIGN.md`、`docs/*`）。
   - **必须删除或改写**与新实现冲突的旧行为说明、旧架构图、旧命令参数、旧配置项、旧路径与旧代码示例——**严禁只在文档末尾追加新说明而保留相互矛盾的旧段落**。
   - 若项目文档较多或跨多个子系统，可先派 `dev-delegate --role explore`（只读）对照 `git diff` 排查全部白名单文档中的过期表述；确认后由 Superagent（或派 `dev-delegate --role quick --allowed-files "<白名单文档>"`）原地修改（严禁擅自新建未加白的 `.md` 总结文件；确需新增长期文档须先征得人类同意并加入 `docs_whitelist`）。
2. **同步维护 `.agents/project-registry.yaml`**：
   - 补充登记本次新增的**公共组件/工具函数**、**全局配置模块**或**样式 Token 文件**；
   - **移除已被本次重构/清理删除的旧资产路径**。
3. **重大变更交叉复核（推荐）**：
   - 若本次改动涉及核心架构、CLI/API 契约或配置变更且改写了多处正式文档，可补跑一次 `dev-delegate --role review`（只读），专门交叉核对「正式文档描述 vs. 当前真实实现」是否完全一致。

#### 第三步：带文档同步门禁执行无痕收尾（`finish`）
文档整理与资产回写全部完成后，再执行 `finish`：

```bash
# 情况 A：已原地更新受影响的正式文档（最常见）
python3 skills/dev-govern/scripts/govern.py finish --task-id <task-id> --docs-synced

# 情况 B：逐一核对全部白名单文档后，确认本次纯属内部改动、零文档影响
python3 skills/dev-govern/scripts/govern.py finish --task-id <task-id> --no-doc-impact "纯内部逻辑重构，未改变对外行为、配置、路径或公共 API"
```

**先过门禁、再删草稿（原子保护）**：`govern.py finish` 会在删除 `.dev/tasks/<task-id>/` **之前**执行四道硬拦截，任一未通过均直接阻断且**保留任务草稿不删**：
- 未传 `--docs-synced` 或 `--no-doc-impact "<原因>"`（`DOC_SYNC_REQUIRED`）；
- 白名单文档仍残留已删文件/已删符号引用或失效本地链接（`STALE_DOC_REFERENCES`，即便传了 `--no-doc-impact` 也会强阻断）；
- 工作区存在未提交代码改动但未改动任何白名单文档，却宣称 `--docs-synced`（`NO_DOC_EDITS_DETECTED`）；
- `validate` 仓库健康校验未通过（`VALIDATION_FAILED`）。

全部通过后，`finish` 才会清理 `.dev/tasks/<task-id>/` 下的探索、方案、评审及 UI 对比页草稿。

---

### 3. 仓库卫生巡检（`validate`）
校验登记的所有资产路径是否真实存在、仓库内是否混入了未列入白名单的 `.md` 文件、白名单文档内是否存在失效本地链接（`BROKEN_DOC_LINK`），以及 `AGENTS.md` 是否控制在行数预算（默认 120 行）以内：

```bash
python3 skills/dev-govern/scripts/govern.py validate
```
*（若返回 `"recommended_skill": "dev-docs"`，自动衔接 `dev-docs` 清理野生文档、修复失效链接/路径或精简 `AGENTS.md`。）*

### 4. 在途任务看板（`status`）
查看 `.dev/tasks/` 下所有进行中任务的当前轮次、返工次数与熔断状态：

```bash
python3 skills/dev-govern/scripts/govern.py status
```
