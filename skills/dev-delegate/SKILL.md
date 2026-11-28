---
name: dev-delegate
description: >-
  Superagent（当前对话模型）的核心派活与多模型调度引擎：通过 codex-cli 将只读代码调研（explore）、
  方案挑刺（critique）、契约内编码实现（implement）、轻量有界直派（quick）与独立代码审查（review）
  派发给可配置的外部 Worker 模型池，提供 OS 级沙箱隔离、按角色/分片独立持久化的会话续接（thread_id）、
  去 AI 味协议注入与 2 轮未收敛自动熔断机制。凡需要干活（查代码、写代码、修 Bug、做评审）时调用。
---

# `dev-delegate` —— Superagent 派活引擎与多模型 Worker 调度器

当前对话模型作为 **Superagent（总指挥）**，原则上不直接手写业务源码；凡需要**大范围代码调研、方案挑刺、代码编写、局部修 Bug 或独立 Code Review**，一律通过 [codex_dispatch.py](./scripts/codex_dispatch.py) 经由 `codex-cli` 派发给 `.agents/delegate.yaml` 中配置的外部 Worker 模型执行。严禁在命令行手拼裸的 `codex exec` 参数，以确保 OS 沙箱权限、独立会话、返工计数与熔断规则得到确定性强制执行。

## 角色与系统沙箱矩阵

| 调度角色 (`--role`) | 默认 Worker | Codex OS 沙箱 | 适用场景与动作边界 | 强制状态尾行（脚本自动解析） |
| :--- | :--- | :--- | :--- | :--- |
| `explore` | `astra` | `read-only` | 只读代码库摸底、调用链排查、Bug 定位（省主会话上下文；支持 `--shard` 并行侦察、`--task-id` 可省略） | `STATUS: COMPLETED \| BLOCKED_ERROR` |
| `critique` | `astra` | `read-only` | 只读审阅代码库、资产登记表与 `plan.md` 草案并挑刺 | `VERDICT: APPROVED \| REVISE \| FUNDAMENTAL_DISAGREEMENT` |
| `implement` | `sol` | `workspace-write` | 严格按已批准 `plan.md` 修改 `allowed_files`、清理 `cleanup_targets`、运行 `fast_checks`（支持 `--shard` 与 `--resume`） | `STATUS: COMPLETED \| BLOCKED_SCOPE_BREACH \| BLOCKED_ERROR` |
| `quick` | `sol` | `workspace-write` | 轻量有界直派（小修小补、局部 Bug 修复，无须完整 `plan.md`；通过 `--allowed-files` 划定范围，支持 `--resume`、`--task-id` 可省略） | `STATUS: COMPLETED \| BLOCKED_SCOPE_BREACH \| BLOCKED_ERROR` |
| `review` | `astra` | `read-only` | 在全新无污染上下文中只读核查变更契约与 `git diff` | `VERDICT: PASS \| CHANGES_REQUESTED \| ESCALATE_TO_HUMAN` |

> 可随时通过 `--agent <name>`、`--profile <name>` 或 `--model <model>` 在单次调用中临时切换目标模型，或在 `.agents/delegate.yaml` 中长期配置自定义 Worker 池。

## 标准命令

### 1. 环境与 Profile 健康自检（`doctor`）
在首次跨进程派发前或调用报错时运行自检（自动校验 `codex` 二进制及 `~/.codex/<name>.config.toml` 配置文件）：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py doctor
```
*（安装在业务仓库 `.agents/skills/` 下时，路径调整为 `.agents/skills/dev-delegate/scripts/codex_dispatch.py`。）*

### 2. 只读代码调研与 Bug 定位（`--role explore`）
当需要翻查大量文件、追踪调用链或排查复杂 Bug 时，派只读 Worker 先做侦察并回传高密度事实清单，避免把主会话上下文塞爆（`--task-id` 可省略，脚本会自动生成记录目录；也可与 `dev-plan` 共享同一 `--task-id`）：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --role explore \
  --prompt "追踪用户登录态刷新失败的完整调用链，列出相关文件路径、行号、可能根因及现有测试位置。"
```
*（跨多个子系统摸底时，可并发传入 `--task-id <id> --shard auth --shard-files "src/auth/*"` 与 `--shard api --shard-files "src/api/*"` 并行只读调研。）*

### 3. 轻量有界直派（`--role quick`）
对于不需要走完整 `dev-plan` 的明确小需求或局部 Bug 修复，Superagent 直接指定 `--allowed-files` 派发给编码 Worker 执行（`--task-id` 可省略，若需后续 `--resume` 续接建议显式指定）：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id fix-date-tz \
  --role quick \
  --allowed-files "src/utils/date.ts,tests/date.test.ts" \
  --prompt "修复 formatDate 在 UTC+8 下的跨日偏移问题，补充边界单测并运行单文件测试。"
```
若局部改动中发现需要扩大修改范围，Worker 会停止并回报 `STATUS: BLOCKED_SCOPE_BREACH`，此时由 Superagent 决定扩大范围或升级为完整 `dev-plan`。

### 4. 受控契约实现（`--role implement`）
仅在**人类门禁 1 明确批准 `.dev/tasks/<task-id>/plan.md` 后**（或在 `<= max_rework_rounds` 的自动返修轮次中）调用：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role implement \
  --prompt "严格按照已批准的 .dev/tasks/<task-id>/plan.md 契约完成代码实现与旧代码清理。"
```

当 `dev-review` 返回 `CHANGES_REQUESTED` 需要定向返修时，传入 `--resume` 让编码 Worker 续接它自己的实现线程（无需重新扫描全仓，且不会串入审查 Worker 的线程）：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role implement \
  --resume \
  --prompt "修复 .dev/tasks/<task-id>/review-round-1.md 中指出的所有问题，严格保持在 allowed_files 范围内。"
```

### 4b. 多 Worker 分片并行实现（`--shard` 并发提速）
当已批准的 `plan.md` 涉及多个互不耦合的模块（例如前后端分离实现、多个独立组件或 `dev-ui` 的 3 方向候选稿）时，可在同一 `<task-id>` 下并发拉起多个编码 Worker 提速，但必须遵守**三步并行安全守则**：
1. **公共契约先行**：若各分片共享公共类型定义、路由注册表或 `style_tokens`，先串行落地共享文件（或在 `plan.md` 中写死接口签名），严禁两个分片同时写同一个文件。
2. **互不相交文件集（`--shard` + `--shard-files`）**：为每个并发进程指定独立的 `--shard <分片名>` 与专属文件子集 `--shard-files`（底层自动通过文件锁隔离 `state.json`、日志文件名与分片独立 `thread_id`）：
   ```bash
   # 进程 1（后端分片，可并发启动）
   python3 skills/dev-delegate/scripts/codex_dispatch.py run \
     --task-id <task-id> --role implement --shard api \
     --shard-files "src/api/*,src/services/*" \
     --prompt "按 plan.md 实现后端接口分片。"

   # 进程 2（前端分片，可并发启动）
   python3 skills/dev-delegate/scripts/codex_dispatch.py run \
     --task-id <task-id> --role implement --shard ui \
     --shard-files "src/components/*,src/pages/*" \
     --prompt "按 plan.md 与 DESIGN.md 实现前端视图分片。"
   ```
   *（若后续审查需针对某一分片定向返修，传入 `--shard ui --resume` 即可精准续接该分片的专属线程。）*
3. **全部汇合后再跑门禁与审查**：必须等待**所有并发分片全部返回 `COMPLETED`** 后，再统一运行 **1 次** `verify_gate.py`（及 `ui_audit.py`）和独立 `review`，避免中途因其他分片尚未写完而误判越界。

### 5. 方案挑刺与独立审查通道（`--role critique` / `--role review`）
供 `dev-plan` 与 `dev-review` 调用，底层强制锁死 `codex exec --sandbox read-only`，从操作系统层杜绝评审模型顺手改文件：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role critique \
  --prompt "对照 .agents/project-registry.yaml 独立审阅 .dev/tasks/<task-id>/plan.md。"
```

## 熔断与升级停机规则（强制遵守）

每次调用后检查 `codex_dispatch.py` 输出的 JSON。一旦出现 `"escalate_to_human": true`，**Superagent 必须立即停止一切自动重试循环**，向用户做结构化汇报并请示决策：

1. **`BLOCKED_SCOPE_BREACH`（破界阻断）**：编码 Worker 发现不修改 `allowed_files` 之外的文件或核心公共配置就无法完成任务。停机询问用户是批准扩大范围、升级为 `dev-plan`，还是调整技术方案。
2. **`FUNDAMENTAL_DISAGREEMENT`（重大架构分歧）**：评审 Worker 在方案阶段对核心设计提出根本性异议。并列展示 Superagent 方案与评审替代方案供用户拍板。
3. **返工超限熔断（`rework_count >= max_rework_rounds`，默认 `2` 轮）**：编码与审查 Worker 经过 2 轮返修仍未达成 `PASS`。总结当前剩余差异与争议焦点，交由人类裁决。

## 配置文件说明

角色与 Codex Profile / 模型名的映射依次读取 `~/.config/agent-dev-skills/delegate.yaml`（全局默认）与 `.agents/delegate.yaml`（项目覆盖）。字段示例详见 [delegate.example.yaml](./references/delegate.example.yaml)。
