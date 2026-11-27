---
name: dev-delegate
description: >-
  通过 codex-cli 将有界子任务（方案挑刺 critique、受控编码实现 implement、独立代码审查 review）派发给
  Astra 或 Sol，提供操作系统级沙箱隔离、按角色独立持久化的会话续接（thread_id）、去 AI 味协议注入、净结果提取与
  2 轮未收敛自动熔断机制。在人类批准方案后委派 Sol 写代码，或作为 dev-plan / dev-review 的底层执行通道时调用。
---

# `dev-delegate` —— Codex CLI 角色调度器与受控代码实现

`dev-delegate` 负责连接主控编排会话（**Gemini Carbon**）与外部 **`codex-cli`** 执行进程（**GPT Astra** 负责方案挑刺与独立审查，**Sol** 负责受控代码编写）。严禁在命令行手拼裸的 `codex exec` 参数——所有跨模型调度一律通过 [codex_dispatch.py](./scripts/codex_dispatch.py) 执行，以确保沙箱权限、角色独立会话、返工计数与熔断规则得到确定性强制执行。

## 角色与系统沙箱矩阵

| 调度角色 (`--role`) | 默认目标模型 | Codex OS 沙箱 | 允许的动作边界 | 强制状态尾行（脚本自动解析） |
| :--- | :--- | :--- | :--- | :--- |
| `critique` | `astra` | `read-only` | 只读审阅代码库、资产登记表与 `plan.md` 草案并挑刺 | `VERDICT: APPROVED \| REVISE \| FUNDAMENTAL_DISAGREEMENT` |
| `implement` | `sol` | `workspace-write` | 仅修改 `allowed_files`、清理 `cleanup_targets`、运行 `fast_checks` | `STATUS: COMPLETED \| BLOCKED_SCOPE_BREACH \| BLOCKED_ERROR` |
| `review` | `astra` | `read-only` | 在全新无污染上下文中只读核查 `plan.md` 与 `git diff` | `VERDICT: PASS \| CHANGES_REQUESTED \| ESCALATE_TO_HUMAN` |

## 标准命令

### 1. 环境与 Profile 健康自检（`doctor`）
在首次跨进程派发前或调用报错时运行自检（自动校验 `codex` 二进制及 `~/.codex/<name>.config.toml` 配置文件）：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py doctor
```
*（安装在业务仓库 `.agents/skills/` 下时，路径调整为 `.agents/skills/dev-delegate/scripts/codex_dispatch.py`。）*

### 2. 受控代码实现（`--role implement`）
仅在**人类门禁 1 明确批准 `.dev/tasks/<task-id>/plan.md` 后**（或在 `<= max_rework_rounds` 的自动返修轮次中）调用：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role implement \
  --prompt "严格按照已批准的 .dev/tasks/<task-id>/plan.md 契约完成代码实现与旧代码清理。"
```

当 `dev-review` 返回 `CHANGES_REQUESTED` 需要定向返修时，传入 `--resume` 让 Sol 续接它自己的实现线程（无需重新扫描全仓，且不会串入 Astra 的审查线程）：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role implement \
  --resume \
  --prompt "修复 .dev/tasks/<task-id>/review-round-1.md 中指出的所有问题，严格保持在 allowed_files 范围内。"
```

### 2b. 多 Sol 分片并行实现（`--shard` 并发提速）
当已批准的 `plan.md` 涉及多个互不耦合的模块（例如前后端分离实现、多个独立组件或 `dev-ui` 的 3 方向候选稿）时，可在同一 `<task-id>` 下并发拉起多个 Sol 进程提速，但必须遵守**三步并行安全守则**：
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
3. **全部汇合后再跑门禁与审查**：必须等待**所有并发分片全部返回 `COMPLETED`** 后，再统一运行 **1 次** `verify_gate.py`（及 `ui_audit.py`）和 `Astra review`，避免中途因其他分片尚未写完或互相看见未提交文件而误判越界。

### 3. 方案挑刺与独立审查通道（`--role critique` / `--role review`）
供 `dev-plan` 与 `dev-review` 调用，底层强制锁死 `codex exec --sandbox read-only`，从操作系统层杜绝评审模型顺手改文件：

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role critique \
  --prompt "对照 .agents/project-registry.yaml 独立审阅 .dev/tasks/<task-id>/plan.md。"
```

## 熔断与升级停机规则（强制遵守）

每次调用后检查 `codex_dispatch.py` 输出的 JSON。一旦出现 `"escalate_to_human": true`，**必须立即停止一切自动重试循环**，向用户做结构化汇报并请示决策：

1. **`BLOCKED_SCOPE_BREACH`（破界阻断）**：Sol 发现不修改 `allowed_files` 之外的文件或核心公共配置就无法完成任务。停机询问用户是批准扩大契约范围还是调整技术方案。
2. **`FUNDAMENTAL_DISAGREEMENT`（重大架构分歧）**：Astra 在方案阶段对核心设计提出根本性异议。并列展示主控方案与 Astra 替代方案供用户拍板。
3. **返工超限熔断（`rework_count >= max_rework_rounds`，默认 `2` 轮）**：Sol 与 Astra 经过 2 轮返修仍未达成 `PASS`。总结当前剩余差异与争议焦点，交由人类裁决。

## 配置文件说明

角色与 Codex Profile / 模型名的映射依次读取 `~/.config/agent-dev-skills/delegate.yaml`（全局默认）与 `.agents/delegate.yaml`（项目覆盖）。字段示例详见 [delegate.example.yaml](./references/delegate.example.yaml)。
