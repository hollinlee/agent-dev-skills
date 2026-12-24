# Codex CLI 通道

CLI 只使用临时岗位名与进程记录。长期成员绑定使用项目队列或原生任务板。需要独立进程、明确的 CLI 沙箱或现有 Profile 时，在目标仓库运行 [codex_dispatch.py](../scripts/codex_dispatch.py)。`run` 会实际启动进程。先核对 `doctor` 中的二进制、配置来源、岗位、路由与参数。路径按安装位置调整。

```bash
dispatch=skills/team-orchestrator/scripts/codex_dispatch.py
python3 "$dispatch" doctor
python3 "$dispatch" run --role explore --task-id date-fix --prompt "定位日期跨天的调用链、复现输入和已有测试。"
# 主管核实复现并圈定要修改的文件
python3 "$dispatch" run --role quick --task-id date-fix \
  --allowed-files "src/date.py,tests/test_date.py" --prompt "修复跨天并证明旧错被拦住。"
# 主管检查产物并运行项目测试，再将同一稳定版本分开交给审查者和试用者
python3 "$dispatch" run --role review --task-id date-fix \
  --prompt "只读核对 UTC+8 跨日边界、兼容性和回归证据。"
python3 "$dispatch" run --role trial --task-id date-fix \
  --prompt "从公开日期查询入口核对当前版本。输入 2026-01-01T16:00:00Z，UTC+8 显示应为 1 月 2 日，提前一秒应为 1 月 1 日。"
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
- 先由主管确认独立性。并行作业均传唯一 `--shard api`、独占范围 `--shard-files "src/api/*"`，共享可变环境另传 `--shard-resources "db:fixture,port:8000"`。写分片须在允许范围内。脚本检查同一任务中的在途分片，将列出的文件视为独占。不同任务 ID 之间不会互锁。`review`、`trial`、`critique` 必须独占任务。与原生记录互斥，避免两边重复派工。
- 所有写入完成后检查实际 diff 和行为，`workspace-write` 不限制具体文件。主管检查 `verdict` 与 `output_file`，`ok` 仅反映进程与协议处理。`REVISE` 或 `CHANGES_REQUESTED` 仍需处理，试用 `BLOCKED` 必须说明缺口。写入会使先前的审查与试用结果失效。
- 返修时交付具体反例。仅 `quick` 和 `implement` 能用 `--resume`，必须匹配任务、角色、分片、路由、Profile 和模型，`quick` 未传范围时沿用上次记录。换人先确认停机，新实例禁止续接。审查和试用每次新开上下文。
- 脚本按 `review` 要求改动后的写入计返修轮次，同轮分片只计一次，默认两轮。试用发现的问题也纳入主管的总预算。退出码 3 或 `escalate_to_human` 为真时停止该路径，交付分歧和证据。`--human-override` 仅用于已获授权的额外返修。

## 配置模型

参考[配置示例](delegate.example.yaml)。全局 `~/.config/agent-dev-skills/delegate.yaml`、项目 `.agents/delegate.yaml` 依次合并，同层也可用同名 JSON。选择顺序为 `--agent`、`roles.<role>.agent`、`tiers.<tier>.agent`、`default`。`--profile` 或 `--model` 可覆盖路由参数。旧角色映射优先于新档位配置，迁移时一并核对。

先指定可用模型。配置了 `tiers.frontier` 时，脚本拒绝把能识别的最高档模型或专用 Profile 分给普通岗位。没有显式配置时 CLI 沿用本机默认模型，脚本无法推断 Profile 内部的模型或真实能力。主管在启动前核对，避免低难度作业继承最高档。
