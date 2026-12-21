# `agent-dev-skills`

面向 **Superagent + 多模型 Worker 协同开发**的轻量级 Agent Skills 套件（演进自 [oil-oil/oil-dev-skills](https://github.com/oil-oil/oil-dev-skills) 与 [oil-oil/oil-ui](https://github.com/oil-oil/oil-ui)）。

核心理念：**让当前对话模型作为 Superagent（总指挥）**，专注与人类对齐、需求拆解、契约规划、门禁验收与最终裁决；凡涉及**代码调研、方案挑刺、代码编写、局部修 Bug 或独立 Code Review**，一律通过 **`dev-delegate`** 经由 `codex-cli` 跨进程沙箱调度外部可配置模型池执行，并配合**确定性 Python 脚本硬门禁**根治 AI 编程中的五大顽疾：
1. **样式各自为政与硬编码** —— 引入 `.agents/project-registry.yaml` 与 `DESIGN.md` 登记样式 Token、视觉规范与公共组件，`dev-plan` 强制检索、`dev-review` 静态拦截硬编码。
2. **前端界面的廉价“AI 味”** —— 通过 `dev-ui` 严禁无意义顶部胶囊小标签（Eyebrow Pill）、说明书式废话副标题、圆角框套圆角框、无来由紫蓝渐变与一眼假的凑数占位指标；支持 3 方向差异化同屏探索与强制“视觉减法”。
3. **重复造轮子与冗余死代码残留** —— 变更契约强制声明 `must_reuse` 与 `cleanup_targets`（精确到待删文件或废弃符号），写新逻辑时同步核销旧代码。
4. **文档不断累积与“新实现旧文档”漂移** —— 探索/方案/评审/UI 对比页等施工草稿物理隔离在 `.dev/tasks/<id>/`；正式文档实行 `docs_whitelist` 白名单制，只准原地更新、禁止擅自新建 `.md`。代码验收后必须先经 `dev-govern sync-check` 排查过期引用与断链、原地整理正式文档与资产登记表，再经 `finish --docs-synced`（或 `--no-doc-impact`）门禁校验通过后才清理施工草稿。
5. **自审放水与死循环空转** —— 通过 `codex exec --sandbox read-only` 在操作系统层锁死写权限做独立调研与审查；遇到破界修改或返工满 2 轮未收敛时立即触发熔断，交回人类决策。

---

## Superagent 分工原则

| 角色 | 承担者 | 职责边界 |
| :--- | :--- | :--- |
| **Superagent（总指挥）** | **当前对话模型**（模型无关） | 理解需求、与人类对齐（Human Gate 1/2）、起草 `plan.md`、维护资产登记表、运行确定性门禁脚本、汇总 Worker 结果并裁决。**不直接手写业务源码。** |
| **只读侦察 / 评审 Worker** | `dev-delegate` 调度（默认 `astra`，`read-only`） | 大范围代码库只读调研（`explore`）、方案挑刺（`critique`）、独立代码审查（`review`），在 OS 沙箱层锁死写权限。 |
| **受控编码 Worker** | `dev-delegate` 调度（默认 `sol`，`workspace-write`） | 按 `plan.md` 受控实现（`implement`）、多模块并发分片施工（`--shard`）以及无须完整规划的轻量有界修改（`quick`）。 |

---

## 核心技能（`skills/`）

### 一、软件工程与 Superagent 编排技能

| 技能目录 | 触发时机与职责 | 执行通道 |
| :--- | :--- | :--- |
| **`dev-delegate`** | **Superagent 的核心派活引擎**：经 `codex-cli` 调度外部模型池，支持 `explore`（只读调研）、`critique`（方案挑刺）、`implement`（契约实现）、`quick`（轻量有界直派）、`review`（独立审查），内置 `doctor` 自检、OS 沙箱切换、并行分片 `--shard`、独立 `thread_id` 续接与熔断机制 | `codex exec`（可配置 Worker 池） |
| **`dev-plan`** | 新功能/重构起点：资产感知探索（大模块可派 `dev-delegate --role explore`）→ 起草含 `cleanup_targets` 的契约 → 调只读 Worker 独立挑刺 → **人类门禁 1 拍板** | Superagent + `dev-delegate` (`read-only`) |
| **`dev-ui`** | 前端/应用界面设计与改造：`DESIGN.md` 规范对齐、按需生成 3 方向交互式同屏对比页（`build_explorer.py`）、视觉减法与去 AI 味静态审查（`ui_audit.py`） | Superagent + Python 脚本 + 浏览器校验 |
| **`dev-review`** | 零 Token 确定性门禁 `verify_gate.py` & `ui_audit.py`（核查文件白名单、`.md` 禁令、死代码清理、硬编码与 AI 味反模式）+ 独立只读审查 + 2 轮熔断机制 | Python 脚本 + `dev-delegate` (`read-only`) |
| **`dev-docs`** | **主动文档整理与漂移同步**：零 Token 体检脚本 `docs_audit.py`（盘点 `.md`、拦截未加白文档、断链、过期代码路径、重复标题、空壳/超长文档与 `git` 漂移）；**自动与 `dev-govern` 前后联动**（`init` 后盘点存量文档，`finish` 前原地整理同步） | Superagent + Python 脚本 |
| **`dev-govern`** | 初始化/校验 `.agents/project-registry.yaml` 与精简 `AGENTS.md`；**人类门禁 2 实测验收后**强制执行 `sync-check` + 联动 `dev-docs` 原地整理白名单文档，通过 `finish` 门禁后再清理 `.dev/` 草稿 | Superagent + Python 脚本 |

### 二、学术科研、论文写作与汇报技能

> 以下 11 项科研写作与图表技能吸收并本土化自 [HKUSTDial/Supervisor-Skills](https://github.com/HKUSTDial/Supervisor-Skills)（科研主线技能及 `rebuttal-guidance` 遵循 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，`drawio-reconstruction` 遵循 MIT License），与 `shtu-slides` 共同覆盖「选题评估 → 文献调研 → 骨架规划 → 正文写作/润色 → 作图/重建 → 投稿前审稿 → Rebuttal → 学术汇报」全流程。

| 技能目录 | 阶段 | 触发时机与职责 |
| :--- | :--- | :--- |
| **`idea-evaluator`** | 选题评估 | 5 维打分框架（更高/更快/更强/更省/更广）、致命缺陷早筛（含真实文献检索查重与数据证伪熔断）、生命周期与能力匹配、范式转移探针与审稿人式裁决 |
| **`deep-research`** | 文献调研 | 综述级深度文献调查：冻结研究问题（RQs）→ 多对抗视角并行检索 → 两步引用核验 → MECE 分类综合与句内交叉对比 → 证据先行报告 |
| **`tech-paper-template`** | 论文骨架 | 技术类 / 新问题类 Full Paper 逻辑骨架（7 格思考模板 + 4 项 CRITICAL 自洽检查 + 方法论大纲） |
| **`benchmark-paper-template`** | 论文骨架 | Benchmark / Evaluation 类论文五支柱审计、六段式 Benchmark Intro 逻辑链、§2–§7 章节骨架与投稿前自查清单 |
| **`intro-drafter`** | 正文写作 | 基于六段式内部脚手架直接产出可投稿级 Introduction 正文（15–25 篇核验引用、零占位符、去 AI 味；支持按需输出大纲） |
| **`paper-writer`** | 正文写作 | 证据门控的论文正文写作（单段到整篇，覆盖 STEM 与非 STEM CER 范式）：强溯源 Evidence Map、防编造红线与独立上下文引用核验（可配合 `dev-delegate --role review`） |
| **`paper-polish`** | 润色改写 | 忠于原意的学术语言润色：语法修复、证据强度措辞校准、去 AI 味、中文稿改写为投稿级英文，逐条标出可能触及科学含义的改动供确认 |
| **`figure-designer`** | 科研作图 | 动机图（Figure 1）、方法总览图与实验结果图的范式选型、布局草图、配色/字号规范与通用视觉质检 |
| **`drawio-reconstruction`** | 图表重建 | 将论文图、架构图、流程图、幻灯片或 UI 截图高保真重建为可编辑 `.drawio` 文件（含 `check_drawio.py` / `export_drawio.py` / `crop_assist.py` 与批量校验脚本） |
| **`pre-submission-reviewer`** | 投稿审稿 | 顶会审稿人视角 5 维全面体检（宏观逻辑、写作细节、英文语法、LaTeX 格式、图表质量 + AI 禁用词/破折号全扫，可配合 `dev-delegate --role review` 独立执行） |
| **`rebuttal-guidance`** | 审稿申诉 | 基于条件说服模型 `P(Z\|X,Y)` 的逐条 Rebuttal 策略指导：审稿人心态聚类匹配、分 concern 策略优先级、证据指针与防防御性措辞检查 |
| **`shtu-slides`** | 学术汇报 | **上海科技大学学术幻灯片（PPTX 幻灯片母版 + LaTeX Beamer）**：内置 10 套 PowerPoint / Keynote / WPS 母版版式与现代化 `shanghaitech.sty`，支持 `init` / `audit` / `build` 与跨端公式渲染 |

---

## 快速上手

### 1. 配置 `codex-cli` 的独立 Worker Profile（默认示例：`astra` 与 `sol`）
按照新版 `codex-cli` 官方规范，Profile 使用位于 `~/.codex/`（或 `$CODEX_HOME/`）下的独立 `<name>.config.toml` 覆盖层文件（不再使用已废弃的 `[profiles.*]` 内联表写法）。你可以沿用默认的 `astra` / `sol` 命名，或在 `.agents/delegate.yaml` 中自由新增和绑定任意模型：

**`~/.codex/astra.config.toml`**（用于只读调研、方案挑刺与独立 Code Review）：
```toml
model = "your-review-model"  # 替换为你实际用于调研与评审的模型名（如 gpt-6.3-astra）
model_reasoning_effort = "high"
```

**`~/.codex/sol.config.toml`**（用于受控代码实现与轻量直派）：
```toml
model = "your-coding-model"  # 替换为你实际用于代码实现的模型名（如 gpt-6.2-sol）
model_reasoning_effort = "medium"
```
> **推理强度建议（评审/调研 `high` + 编码 `medium`）**：架构权衡、根因排查与独立挑刺由 `high` 强度模型把关；编码 Worker 显式设为 `medium` 可防止隐式继承全局 `high` 配置，兼顾编码速度、Token 成本与契约服从度（避免在写业务代码或 UI 时“想太多、擅自加戏”）。
*(调用时 `dev-delegate` 会通过 `codex exec --profile <name>` 自动叠加到基础 `~/.codex/config.toml` 之上；如果不拆独立 Profile 文件，也可以直接在目标项目的 `.agents/delegate.yaml` 中将 `profile` 置空并填写 `model` 字段。)*

### 2. 安装 Skills
直接通过 `skills` CLI 安装（支持全局安装或安装到当前业务仓库，兼容 Antigravity / Claude Code / Codex）：

```bash
npx skills add hollinlee/agent-dev-skills
```

### 3. 首次接入业务仓库（建立项目资产档案）
刚装好 Skills 时，Superagent 还不清楚你这个业务仓库的**全局样式文件在哪、配置文件在哪、哪些是正式文档**。

直接对当前对话的 Superagent 说一句话即可：
> **“用 `dev-govern` 初始化当前项目，帮我扫描并登记现有的样式变量、全局配置、公共组件和正式文档。”**

Superagent 会自动在你的业务仓库里生成并填好以下文件（只需首次接入时做一次）：
- **`.agents/project-registry.yaml`（核心登记表）**：记录本项目的样式 Token 路径、配置中心路径、公共模块目录，以及允许存在的正式 `.md` 文档白名单。
- **`.agents/delegate.yaml`**：将 `explore` / `critique` / `implement` / `quick` / `review` 映射到本机 `codex-cli` 的 Worker Profile 或具体模型（最多允许自动打回返修 2 轮）。
- **`AGENTS.md` & `.gitignore`**：写入 Superagent 编排铁律与协作守则，并自动把存放施工草稿的 `.dev/` 加入 `.gitignore`。

---

## 日常开发两条流转路径

### 路径 A：完整契约流（新功能 / 重构 / UI 改版）
1. **规划与方案预审**：让 Superagent 使用 `dev-plan` 规划需求 → 大模块可派 `dev-delegate --role explore` 只读摸底 → 起草 `plan.md` 并经只读 Worker 挑刺后向你汇报（**Human Gate 1**）。
2. **受控实现与独立审查**：你确认方案后，Superagent 通过 `dev-delegate --role implement` 派发编码 Worker 实现（跨模块大需求可按互不重叠的文件分片 `--shard` 并发拉起多个 Worker 同时施工），全部完成后统一用 `dev-review` 执行确定性门禁 + 独立只读审查（≤2 轮小问题自动闭环，重大分歧或超限自动停机请示你）。
3. **实测验收、文档对齐与无痕收尾**：你本地实际运行满意后（**Human Gate 2**），让 Superagent 收尾 —— 自动串接 **`dev-govern sync-check` → `dev-docs`（对照 `git diff` 原地整理白名单正式文档与资产登记表，删除/重写旧描述，杜绝“新实现旧文档”）→ `dev-govern finish --docs-synced`（或 `--no-doc-impact "<原因>"`）**，所有门禁校验通过后自动清空 `.dev/tasks/<id>/` 施工草稿。

### 路径 B：轻量直派流（排查 Bug / 局部小修 / 定向改动）
不需要走完整 `dev-plan` 时，Superagent 直接用 `dev-delegate` 指挥外部模型干活：
1. **只读侦察（省主会话上下文）**：`dev-delegate --role explore` 派只读 Worker 排查调用链、定位根因或并行调研多个模块（支持 `--shard`）。
2. **有界直派修改**：`dev-delegate --role quick --allowed-files "src/foo.ts"` 派编码 Worker 在限定文件内完成修改与秒级自验（支持 `--resume` 续接对话）。
3. **按需复核**：改动完成后按需跑 `dev-delegate --role review` 独立把关。

---

## 本地测试

本仓库所有脚本均基于 Python 3 标准库实现（零第三方依赖），运行全套单元与契约测试：

```bash
python3 -m unittest discover -s tests -v
```
