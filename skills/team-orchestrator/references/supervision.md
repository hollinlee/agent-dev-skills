# 主管怎样使用任务记录

`supervise.py` 是本地登记与派工检查工具。主管通过宿主管理原生实例，或显式用 `execute` 启动 CLI。脚本不在后台追问，产物质量由负责人判断。短串行任务可用同样的交接规则在会话内完成。

## 绑定长期成员

有正式队列时按[项目分工与交接](teamwork.md)执行，避免重复记账。本地板可独立使用，示例见[工作台交互任务](members.example.json)。

- `role` 指定本次职责。可选 `member` 为已核实的长期成员 ID，省略时使用岗位默认名和临时实例。可选 `skills` 列出本单需要的方法，按实际安装情况使用。字段只描述派单，不会查找私聊、启动成员、获得权限或自动安装技能。
- 用 `coauthors` 列出额外的共同作者 ID，包括外部已有成果的作者。标识使用字母、数字、点、短横线或下划线，首位字母或数字。脚本按不区分大小写的 ID 避免同一成员并发接单，检查上游作者和共同作者不能承担下游独审或试用，两项检查不能共用成员。成员身份可跨任务保留，每张新任务单都绑定新的执行句柄。不要把长期会话 ID 当作不同任务的执行句柄。身份真实性及申报完整性由负责人核实。
- `replace` 默认更换执行实例，长期成员不变。改派另一位长期成员时传 `--member 新ID`。已接手工作的前任保留作者记录。只向试用者提供入口、数据、版本和预期，不转发作者信息及结论。

## 先把工作拆成可验收的单项

参考[订单页改版与导出](team.example.json)。从目标仓库根目录运行，按实际安装位置设置 `base`。任务说明用 JSON 数组，每项列出 `id`、`role`、`goal`、`accept`、`depends_on`、`reads`、`writes`、`resources`。空列表也要写出。`solve` 另需 `reason`。有实现时需有一个下游 `trial` 覆盖所有实现。代码审查与试用是两份独立作业。安排代码审查时，其中至少一次也应覆盖整合后的实现。

- 只有主管判断确实可以独立执行的项才写相同 `parallel` 组名。即使同组，前置项未签收、文件或独占资源冲突也会被挡住。同一任务只用一份记录，勿以不同任务 ID 或两种执行通道绕过检查。输入不确定时去掉组名。
- 路径相对仓库根目录。声明实际目标，通配符按保守方式处理。避开通配范围内的符号链接、硬链接和其他文件别名。有疑问时用共享资源名串行处理。声明不能替代权限隔离。正式契约存在时，写入项也须符合 `plan.md`。计划只在调研后才确定时，可先完成调研，再为已确定的实施阶段建记录。
- 调研两路可以并行。签收技术契约后，示例允许视觉设计和后端开发同时开始。前端要等设计交稿。两端整合后，独立审查与黑盒试用可以分开做。共享查询构造器若还需变更，先把它作为单独的前置作业签收。

```bash
base=skills/team-orchestrator
board="$base/scripts/supervise.py"
python3 "$board" --task-id orders init "$base/references/team.example.json" --interval 120
python3 "$board" --task-id orders status
python3 "$board" --task-id orders reserve page
```

`next_batch` 是当前兼容的一批，实际数量仍受宿主限制。主管逐项 `reserve`，成功才启动。只转发返回的 `assignment` 中与本项有关的内容及必要输入，不要转发整份状态或其他人的汇报。每次 `reserve` 返回新的 `attempt`，之后绑定、汇报、提交、签收、返修和换人都必须带上本次 `--attempt`。拒绝过期决策，先重读当前产物再决定。用宿主返回的真实 ID 绑定，以下 `$handle` 代表该 ID。

```bash
python3 "$board" --task-id orders bind page --attempt 1 --handle "$handle"
python3 "$board" --task-id orders progress page --handle "$handle" --attempt 1 --note "已定位请求构造函数，正在核对分页字段"
python3 "$board" --task-id orders submit page --handle "$handle" --attempt 1 --note "已交付请求样例和调用点"
python3 "$board" --task-id orders accept page --attempt 1 --note "已与第二页网络请求核对，分页参数一致"
```

## 用同一张板调度三个 CLI

已 `reserve` 的任务，可用 `execute` 代替手动 `bind` 和 `submit`。按[通道说明](cli.md)核实可见范围、登录和预算。明确写出每个任务的目标、输入版本和必要上下文。脚本不会自动转发上游结论或成员记忆。Claude 和 agy 只接收列出的文件副本。Codex 在项目目录执行。

```bash
python3 "$board" --task-id orders execute page --attempt 1 --provider codex
```

一次执行只启动一个新进程。核对 `status` 和 `runs/<句柄>/` 中的原始结果。成功也只到 `submitted`。超时、拒绝访问或缺少有效结论时先检查进程和工作区。暂停和交接不会终止进程。过期结果不能回传副本或签收，Codex 直接写入的内容要另行核对。

## 需要主管交接和逐项独审时

以研究复核为例。将下列内容保存为 `jobs.json`，准备已获准使用的 `sample.csv`。启动前核实成员与授权。此模式适合独立项目，已有正式队列的团队继续按原流程运作。

```json
[{
  "id": "check", "role": "explore", "member": "Ren",
  "goal": "根据样本核对论文中的分组均值，指出能否复现",
  "accept": "列出分母、排除条件和复算结果，允许有依据的反证",
  "criteria": {"count": "分母可复核", "mean": "每组均值可复算"},
  "reads": ["sample.csv"], "writes": [], "resources": [], "depends_on": []
}]
```

```bash
python3 "$board" --task-id study init jobs.json --owner Lead
python3 "$board" --task-id study reserve check --owner Lead --epoch 1
python3 "$board" --task-id study execute check --attempt 1 --owner Lead --epoch 1 --provider agy
python3 "$board" --task-id study assign-review check --attempt 1 --owner Lead --epoch 1 \
  --reviewer Rui --note "独立复算每组样本数和均值"
```

`--owner` 要求声明成员，为普通交付启用逐项评审。未列 `criteria` 时按 `delivery` 复核 `accept`。简单任务板也可只给个别任务加 `criteria`。手动提交这类工作须带 `--evidence <仓库相对文件>`。主管指定独立评审人，使用新的上下文实际完成复核，保留复算记录。脚本只登记这次评审，不代写报告。

评审人提交 `report.json`，每项均须有理由。可选结果为 `pass`、`fail`、`unknown`，通过项必须引用实际非空文件。例如下面的未完成情况需要补证返工。

```json
{"attempt": 1, "reviewer": "Rui", "items": {
  "count": {"result": "pass", "reason": "逐组计数与声明一致", "evidence": "counts.csv"},
  "mean": {"result": "unknown", "reason": "缺少第二组的缺失值处理规则"}
}}
```

```bash
python3 "$board" --task-id study assess check --attempt 1 --owner Lead --epoch 1 \
  --reviewer Rui --report report.json --note "已核对独立复算记录"
```

每轮只登记一份完整评审。所有项通过且证据内容未改变，主管才可 `accept`。否则 `revise` 并重验。脚本核对文件摘要，证据质量仍由评审人和负责人把关。

主管变更时依次 `pause`、`transfer --to 新主管`、`resume`，各步提供当前 `--owner`、`--epoch` 和 `--note`。每步都会增加主管轮次，从 `status` 读取新值。恢复前逐项联系原实例并核实在途作业、产物、资源和继续授权。暂停期间不派单。成员 ID 和主管轮次用于防误操作，实际权限由项目管理。

## 把派单交给原生智能体

1. 读取本次可用的原生工具和模型。在宿主与用户允许时按 `tier` 选模型，按 `name` 标识实例，给专员 `instructions`、单项任务和必要原始输入。宿主支持时用独立上下文启动，例如 `fork_turns="none"`，尤其是审查与试用。只给试用者稳定的用户入口、版本、测试数据和期望。不要复制整个主管对话。
2. 绑定宿主返回的身份，保存 `attempt` 与 `check_in_seconds`。跟进原实例时用消息或续接功能。结果提前返回就立即核验，不必等待时限。等待中的独立工作可以继续。
3. 每次启动前重新检查依赖、可用名额和资源。记录只保护已声明的范围，不能探测未申报的端口、外部写入或跨项目使用的同一数据库。

## 跟进、返修和换人

- 主管在约定间隔查看 `status` 的 `check_in_due`。原生客户端优先向活跃代理发送一次具体询问，用真实回复更新 `progress`。已结束的代理按宿主能力续接。重启后先核对现存句柄。`reserved` 也会到期提醒，先确认是否已实际启动。
- `submit` 只登记证据，保留范围直至主管签收。`review` 和 `trial` 提交须另带 `--verdict pass|fail|blocked`。只有主管看过产物才可 `accept`，失败或未测不能签收。
- 需要修正时用 `revise <id> --attempt <轮次> --note "位置、差距、要求和复验例"`。重新 `reserve` 并 `bind` 同一人，使用新 `attempt`。返修已签收的上游前，先停止受影响的在途下游并释放占用。原下游结论随之失效，重测用新实例。
- 反馈后又交出同类错误，或确认无法继续时，先在宿主中停止原实例、检查有无残留写进程，再 `replace <id> --attempt <轮次> --stopped --note "可保留产物、缺口、复验条件"`。`--stopped` 是主管对实际停机的确认，不会替你关闭线程。然后重新 `reserve`、启动新实例、用新句柄 `bind`。旧回报不得计入结果。
- 实际操作、诊断和资源申请按项目权限分工。记录保存在 `.dev/tasks/<id>/team.json`，不要写入密钥。`complete` 只表示声明的作业已签收。手工改动或环境变化后要主动重开受影响的上游，禁止沿用旧验证。

## 原生具名代理

不安装配置也能按岗位指令与实例名派工。若用户希望为项目长期配置 [Codex 自定义代理](https://learn.chatgpt.com/docs/agent-configuration/subagents)，先从可用模型清单选型，再生成文件。以下变量代表三个实际可用的模型 ID。轻量与常规可以共用同一非最高档模型。

```bash
python3 "$base/scripts/crew.py"
python3 "$base/scripts/crew.py" --export .codex/agents --light "$light" --standard "$standard" --frontier "$frontier"
```

生成器不会覆盖同名文件。自定义 TOML 中的模型设置优先于启动时的选择。原生代理继承父会话的权限，岗位要求只读不会增加系统沙箱。使用技能、项目指令或用户实际允许的委派方式。若无法指定模型、独立上下文或联系运行中的代理，明确披露对应限制。
