# `agent-dev-skills`

面向多模型协同开发的轻量级 Agent Skills 套件（演进自 [oil-oil/oil-dev-skills](https://github.com/oil-oil/oil-dev-skills) 与 [oil-oil/oil-ui](https://github.com/oil-oil/oil-ui)）。

核心目标是用 **「主控规划（Gemini Carbon）+ 跨进程沙箱调度（codex-cli 驱动 GPT Astra 评审 & Sol 实现）+ 确定性脚本硬门禁」** 根治 AI 编程中的五大顽疾：
1. **样式各自为政与硬编码** —— 引入 `.agents/project-registry.yaml` 与 `DESIGN.md` 登记样式 Token、视觉规范与公共组件，`dev-plan` 强制检索、`dev-review` 静态拦截硬编码。
2. **前端界面的廉价“AI 味”** —— 通过 `dev-ui` 严禁无意义顶部胶囊小标签（Eyebrow Pill）、说明书式废话副标题、圆角框套圆角框、无来由紫蓝渐变与一眼假的凑数占位指标；支持 3 方向差异化同屏探索与强制“视觉减法”。
3. **重复造轮子与冗余死代码残留** —— 变更契约强制声明 `must_reuse` 与 `cleanup_targets`（精确到待删文件或废弃符号），写新逻辑时同步核销旧代码。
4. **文档不断累积与过期混乱** —— 探索/方案/评审/UI 对比页等施工草稿物理隔离在 `.dev/tasks/<id>/`（验收后由 `dev-govern finish` 一键删除）；正式文档实行 `docs_whitelist` 白名单制，只准原地更新、禁止擅自新建 `.md`。
5. **自审放水与死循环空转** —— 通过 `codex exec --sandbox read-only` 在操作系统层锁死写权限做独立审查；遇到破界修改或返工满 2 轮未收敛时立即触发熔断，交回人类决策。

---

## 五大核心技能（`skills/`）

| 技能目录 | 触发时机与职责 | 执行通道 |
| :--- | :--- | :--- |
| **`dev-plan`** | 新功能/重构起点：内置资产感知型 `Explore` → 起草含 `cleanup_targets` 的契约 → 调 Astra 独立挑刺 → **人类门禁 1 拍板** | Carbon + `codex exec` (`astra`, `read-only`) |
| **`dev-ui`** | 前端/应用界面设计与改造：`DESIGN.md` 规范对齐、按需生成 3 方向交互式同屏对比页（`build_explorer.py`）、视觉减法与去 AI 味静态审查（`ui_audit.py`） | Carbon + Python 脚本 + 真实浏览器视口校验 |
| **`dev-delegate`** | 底层 `codex-cli` 角色路由器（含 `doctor` 自检、OS 沙箱切换、多 `sol` 分片并行 `--shard`、角色独立 `thread_id` 续接、去 AI 味协议注入）及受控代码实现 | `codex exec` (`sol` / `astra`) |
| **`dev-review`** | 零 Token 确定性门禁 `verify_gate.py` & `ui_audit.py`（核查文件白名单、`.md` 禁令、死代码清理、硬编码与 AI 味反模式）+ Astra 独立审查 + 2 轮熔断机制 | Python 脚本 + `codex exec` (`astra`, `read-only`) |
| **`dev-govern`** | 初始化/校验 `.agents/project-registry.yaml` 与精简 `AGENTS.md`；**人类门禁 2 实测验收后**清理 `.dev/` 草稿并同步权威文档 | Carbon + Python 脚本 |

---

## 快速上手

### 1. 配置 `codex-cli` 的独立 Profile 文件（`astra` 与 `sol`）
按照新版 `codex-cli` 官方规范，Profile 使用位于 `~/.codex/`（或 `$CODEX_HOME/`）下的独立 `<name>.config.toml` 覆盖层文件（不再使用已废弃的 `[profiles.*]` 内联表写法）：

**`~/.codex/astra.config.toml`**（用于方案挑刺与独立 Code Review）：
```toml
model = "gpt-astra"          # 替换为你实际用于评审的模型名
model_reasoning_effort = "high"
sandbox_mode = "read-only"
```

**`~/.codex/sol.config.toml`**（用于受控代码实现）：
```toml
model = "sol"                # 替换为你实际用于代码实现的模型名
model_reasoning_effort = "medium"
sandbox_mode = "workspace-write"
```
> **推理强度建议（`astra = high` + `sol = medium`）**：架构权衡与独立挑刺已在 `dev-plan` / `dev-review` 由 `high` 强度的 `astra` 把关；`sol` 显式设为 `medium` 可防止隐式继承全局 `high` 配置，兼顾编码速度、Token 成本与契约服从度（避免高推理强度模型在写业务代码或 UI 时“想太多、擅自加戏”）。
*(调用时 `dev-delegate` 会通过 `codex exec --profile astra` / `--profile sol` 自动叠加到基础 `~/.codex/config.toml` 之上；如果不拆独立 Profile 文件，也可以直接在目标项目的 `.agents/delegate.yaml` 中将 `profile` 置空并填写 `model` 字段。)*

### 2. 安装 Skills
直接通过 `skills` CLI 安装（支持全局安装或安装到当前业务仓库，兼容 Antigravity / Claude Code / Codex）：

```bash
npx skills add hollinlee/agent-dev-skills
```

### 3. 首次接入业务仓库（建立项目资产档案）
刚装好 Skills 时，AI 还不清楚你这个业务仓库的**全局样式文件在哪、配置文件在哪、哪些是正式文档**。

你不需要手敲脚本，直接对主会话 Agent 说一句话即可：
> **“用 `dev-govern` 初始化当前项目，帮我扫描并登记现有的样式变量、全局配置、公共组件和正式文档。”**

Agent 会自动在你的业务仓库里生成并填好以下文件（只需首次接入时做一次）：
- **`.agents/project-registry.yaml`（核心登记表）**：记录本项目的样式 Token 路径、配置中心路径、公共模块目录，以及允许存在的正式 `.md` 文档白名单——后续规划和审查全靠这张表防止硬编码与重复造轮子。
- **`.agents/delegate.yaml`**：默认将方案挑刺/Code Review 绑定到 `astra`、代码实现绑定到 `sol`（最多允许自动打回返修 2 轮）。
- **`AGENTS.md` & `.gitignore`**：写入极简协作守则，并自动把存放施工草稿的 `.dev/` 加入 `.gitignore` 防止误提交。

---

## 日常开发流转口令

1. **规划与方案预审**：让主会话（Carbon）使用 `dev-plan` 规划需求 → 自动检索资产索引、经 Astra 挑刺后向你汇报设计方案（**Human Gate 1**）。
2. **受控实现与独立审查**：你确认方案后，Carbon 通过 `dev-delegate` 派发给 Sol 实现（跨模块大需求可按互不重叠的文件分片 `--shard` 并发拉起多个 Sol 同时施工），全部完成后统一用 `dev-review` 执行确定性门禁 + Astra 独立审查（≤2 轮小问题自动闭环，重大分歧或超限自动停机请示你）。
3. **实测验收与无痕收尾**：你本地实际运行满意后（**Human Gate 2**），让 Carbon 执行 `dev-govern` 的 `finish`，自动清空 `.dev/tasks/<id>/` 施工草稿并原地同步白名单文档。

---

## 本地测试

本仓库所有脚本均基于 Python 3 标准库实现（零第三方依赖），运行全套单元与契约测试：

```bash
python3 -m unittest discover -s tests -v
```
