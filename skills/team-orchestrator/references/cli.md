# 三个 CLI 共用一份任务记录

已有正式队列时遵守项目流程。本地团队用[任务板](supervision.md)的 `execute`，单独委派用 [dispatch.py](../scripts/dispatch.py) 的 `run`。两者共享通道与权限规则，不能为同一任务重复建账。旧入口 `codex_dispatch.py` 仍可用。

先核对项目允许的服务、可提供的材料、工具权限和费用。按工作需要选通道，不按品牌固定分工。只在可信项目中使用本机已授权的 CLI，核对配置来源和二进制路径。`doctor` 查看安装和路由，登录、额度和模型可用性另行确认。

| `--provider` | 本次调用的边界 |
| --- | --- |
| [`codex`](https://developers.openai.com/codex/noninteractive/) | 默认通道。在项目目录使用 `codex exec`。只读角色使用 `read-only`，写入角色默认 `workspace-write`。能看到工作区，写沙箱不会逐文件限制范围。 |
| [`claude`](https://code.claude.com/docs/en/cli-reference) | Claude Code 使用安全模式和指定文件工具，写入角色增加 Edit、Write。 |
| [`agy`](https://antigravity.google/docs/cli/headless/) | Antigravity CLI 也接受通道名 `antigravity`。用流式 JSON 交付单轮任务。通过[会话权限](https://antigravity.google/docs/permissions/?tab=cli)限制命令、MCP、网址访问和只读任务写入。 |

Claude 和 agy 在临时副本中工作。单项用重复的 `--input-file` 提供只读文件，任务板用 `reads`。现有写目标也会复制。只传具体普通文件，排除密钥、个人记忆和无关材料。计划中的要求摘入任务说明。副本不能替代系统隔离。只有返回 `COMPLETED` 且文件范围和原始输入通过检查才回写。不支持删除、链接或通配符。回写后仍须检查差异并实测，文件工具不能完成真实入口试用。此时 `trial` 的 PASS 会被拦下。换用具备相应工具和权限的独立实例。

以下示例假定两个源文件均已获准提供给对应服务。每步先验看上一项交付。实际执行会调用模型。

```bash
dispatch=skills/team-orchestrator/scripts/dispatch.py
python3 "$dispatch" doctor
python3 "$dispatch" run --provider agy --member Ren --role explore --task-id date-fix \
  --input-file src/date.py --prompt "从该文件定位跨日边界，给出最小反例。"
python3 "$dispatch" run --provider codex --member Kai --role quick --task-id date-fix \
  --allowed-files src/date.py,tests/test_date.py --prompt "修复跨天并证明旧错被拦住。"
python3 "$dispatch" run --provider claude --member Lin --role review --task-id date-fix \
  --input-file src/date.py --input-file tests/test_date.py --prompt "独立核对 UTC+8 跨日边界和回归用例。"
python3 "$dispatch" run --provider codex --member Rui --role trial --task-id date-fix \
  --prompt "从公开查询入口验证 2026-01-01T16:00:00Z 在 UTC+8 显示为 1 月 2 日，提前一秒为 1 月 1 日。"
python3 "$dispatch" status --task-id date-fix
```

## 单项任务

同一任务用一个 `--task-id`，只有 `explore` 和 `quick` 可以省略。每次传 `--prompt` 或 `--prompt-file`。表中前缀仅写一次，尾行必须独占一行，例如 `VERDICT: PASS`。

| 角色 | 进程权限与输入 | 尾行前缀和合法值 |
| --- | --- | --- |
| `explore`、`plan`、`design` | 只读，分别调查、拟定技术方案、交付视觉或交互设计 | `STATUS:` `COMPLETED` / `BLOCKED_ERROR` |
| `solve` | 只读，必须用 `--reason` 列明具体难点和证据 | 同上 |
| `critique` | 只读，给待审方案 | `VERDICT:` `APPROVED` / `REVISE` / `FUNDAMENTAL_DISAGREEMENT` |
| `quick`、`docs` | 默认工作区写入，传 `--allowed-files`。文档岗位仅接受文档路径 | `STATUS:` `COMPLETED` / `BLOCKED_SCOPE_BREACH` / `BLOCKED_ERROR` |
| `implement` | 默认工作区写入，需要已就绪的 `plan.md` | 同上 |
| `review` | 只读，给比较基准、实际 diff 和验收条件 | `VERDICT:` `PASS` / `CHANGES_REQUESTED` / `ESCALATE_TO_HUMAN` |
| `trial` | 只读，只给稳定入口、输入和预期，不给作者或审查者结论 | `VERDICT:` `PASS` / `CHANGES_REQUESTED` / `BLOCKED` |

## 主管的操作

- `run` 同步等待。长任务保留进程句柄，在另一终端用 `status` 核对 `active_runs`、`instance` 和开始时间。此通道不支持向运行中的进程发追问，需实时问答时优先使用原生代理。超时或异常退出先核实进程和残留修改。进程被强杀可能遗留占用，核对实际状态后再恢复。
- 具名成员用 `--member`，已有共同作者用 `--coauthors`。换模型仍沿用成员 ID。按记录检查作者回避及审查与试用分离，主管核实身份。并行作业均传唯一 `--shard api`、独占范围 `--shard-files "src/api/*"`，共享可变环境另传 `--shard-resources "db:fixture,port:8000"`。写分片须在允许范围内。脚本检查同一任务中的在途分片，将列出的文件视为独占。不同任务 ID 之间不会互锁。`review`、`trial`、`critique` 必须独占任务。
- 所有写入完成后检查实际 diff 和行为，`workspace-write` 不限制具体文件。主管检查 `verdict` 与 `output_file`，`ok` 仅反映进程与协议处理。`REVISE` 或 `CHANGES_REQUESTED` 仍需处理，试用 `BLOCKED` 必须说明缺口。写入会使先前的审查与试用结果失效。
- 返修时交付具体反例。仅 `quick` 和 `implement` 能用 `--resume`，必须匹配任务、角色、分片、成员、通道、路由、Profile 和模型，副本的输入范围也须保持一致，`quick` 未传范围时沿用上次记录。换人先确认停机，新实例禁止续接。审查和试用每次新开上下文。
- 脚本按 `review` 要求改动后的写入计返修轮次，同轮分片只计一次，默认两轮。试用发现的问题也纳入主管的总预算。退出码 3 或 `escalate_to_human` 为真时停止该路径，交付分歧和证据。`--human-override` 仅用于已获授权的额外返修。

## 配置模型

参考[配置示例](delegate.example.yaml)。全局 `~/.config/agent-dev-skills/delegate.yaml`、项目 `.agents/delegate.yaml` 依次合并，同层也可用同名 JSON。选择顺序为 `--agent`、`roles.<role>.agent`、`tiers.<tier>.agent`、`default`。`--profile` 或 `--model` 可覆盖路由参数。旧角色映射优先于新档位配置，迁移时一并核对。

通道由 `agents.<name>.provider` 决定，省略时沿用 Codex。显式 `--provider` 切换通道时丢弃原通道参数，不能同时指定冲突的 `--agent`。Profile 和 `extra_args` 仅供 Codex。可用 `CODEX_BIN`、`CLAUDE_BIN`、`AGY_BIN` 指定程序。失败时不自动换服务。记录中的 `model` 是请求值，`actual_model` 只记可核实的返回值。

配置了 `tiers.frontier` 时，脚本拒绝把能识别的最高档模型或专用 Profile 分给普通岗位。没有显式配置时 CLI 沿用本机默认模型，脚本无法推断 Profile 内部的模型或真实能力。主管在启动前核对，避免低难度作业继承最高档。
