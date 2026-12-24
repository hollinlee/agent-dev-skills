# 选择和复核检查

从项目配置、测试入口和 CI 找到实际使用的版本、参数与工作目录。核对命令和副作用后再执行，评审时关闭自动修复和写回，必要时使用隔离副本。已有同一版本的可靠结果时可直接核对原始输出。

| 要验证的约束 | 优先使用 | 复核重点 |
| --- | --- | --- |
| 参数可空性、返回值、接口兼容 | 编译器或类型检查器 | 是否包含受影响的调用方，是否被忽略指令或宽泛类型绕过 |
| 模块依赖方向、禁用接口 | 现有 lint 或依赖检查 | 用违规和合法样例验证规则，避免按名字猜调用关系 |
| 边界值、状态变化、重试 | 带明确断言的回归测试或回放脚本 | 同一输入能否区分新旧版本，是否检查最终状态 |
| 跨模块交互、产物内容 | 集成测试、真实入口、结构化结果比对 | 运行版本是否一致，是否只验证了退出码 |

记录可复跑的命令、关键结果与未覆盖项。遇到已有失败，用同一配置对照基线。环境受阻和检查被跳过要单列，不能计为通过。

## 可选的工作区检查

在目标 Git 仓库根目录按安装位置调整路径。已有计划时用任务 ID，轻量范围检查用文件列表。普通 diff 审查无需新建计划。

```bash
python3 skills/dev-review/scripts/verify_gate.py --task-id export-stream --preflight
python3 skills/dev-review/scripts/verify_gate.py --task-id export-stream
python3 skills/dev-review/scripts/verify_gate.py --allowed-files "src/date.py,tests/test_date.py"
```

- 写入前的 `--preflight` 核对范围、已启用的文档白名单、清理声明及新版计划状态、复用路径与验收项。脚本不会运行 `fast_checks`。另行核实命令，并检查 `must_reuse` 指定的符号与真实调用点。
- 去掉该参数后，[verify_gate.py](../scripts/verify_gate.py) 检查相对 HEAD 的未提交变更及未跟踪文件，排除 `.dev/`。检查范围、已启用的 Markdown 白名单、清理目标残留和新增行硬编码。已有无关改动单列，保留原文件。已提交的 PR 另查 `git diff <目标分支>...HEAD`，工作区检查无法覆盖它。
- 涉及 UI 时按 `dev-ui` 运行 `ui_audit.py audit --project-only --task-id export-stream` 或传实际文件。确认扫描范围，在实际页面复核告警和交互。项目明确要求时再用 `--strict`。
