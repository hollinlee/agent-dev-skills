---
name: dev-plan
description: >-
  为跨模块开发、复杂缺陷、迁移或重构建立可验证的变更方案。用于请求规划、讨论技术取舍、约定修改范围和验收条件。
  局部小修由 dev-delegate 直接派单。
---

# 先确定怎样知道改对了

用户直接调用时，主管按 `dev-delegate` 派 Iris 核实未知项，再把事实交给 Lin 设计技术方案。已有计划先核对实际代码和未完成项。受派的 Lin 只交方案，缺证据时交还主管补查。只要求讨论时不创建文件。

## 从事实到方案

1. 用调用方的语言复述预期结果、保持不变的行为和范围。查项目指令、工作区现状、真实入口和上下游。登记表存在时核对 `.agents/project-registry.yaml` 的可复用资产，UI 任务另查 `DESIGN.md`。
2. 用最小失败输入、调用示例或性能基线描述现状。区分证据和假设。遇到不熟悉的概念，先明确术语对应的可观察行为，例如用户感知延迟和请求耗时的计时终点不同。
3. 有重大取舍时，比较可行方案和维持现状的代价。用调用示例、接口草图或隔离的小实验回答最影响决策的问题。找一个足以否决首选方案的反例。避免在抽象方案上反复评审。
4. 按能独立验证的行为切分。先确定共享接口，再迁移调用方，最后删除确认无依赖的路径。每段写清单一交付、依赖、读写范围、独占资源和验证方法。把面向用户的验收例与实现提示分开，供独立试用。涉及不可逆操作时确定回退策略与授权。

## 需要落盘、跨会话或脚本验收时

从目标仓库运行，按安装位置调整脚本路径。草稿位于 `.dev/tasks/<id>/`，重复初始化会保留已有内容。没有登记表也可以规划。

```bash
python3 skills/dev-plan/scripts/init_task.py --task-id export-stream --title "降低导出内存峰值"
```

由主管将已签收的调研事实按需写入 `explore.md`。在生成的 [plan.md 模板](references/plan.template.md) 中用实际文件、可复现的验收条件替换空项，例如以下字段。

```yaml
allowed_files: ["src/export.py", "tests/test_export.py"]
must_reuse: ["src/csv_format.py#encode_row"]
cleanup_targets: ["symbol:src/export.py::collect_all_rows"]
acceptance:
  - "回放空表和含引号字段，与旧版逐字节比较 CSV 输出，均应一致"
  - "同一百万行样本运行导出，记录峰值 RSS，须低于约定的 128 MiB"
fast_checks: ["python3 -m unittest tests.test_export"]
```

- 文件用仓库相对路径或窄模式，登记过的 Markdown 受 `docs_whitelist` 约束。`must_reuse` 填现有资产，可加 `#符号`。整文件删除写 `file:路径`，局部清理写 `symbol:路径::标识符` 或 `pattern:路径::文本`，该文件须在允许范围内。
- `acceptance` 至少写一个可观察结果及其验证方式。`fast_checks` 填已核实的快速命令，可为空。无复用或清理项时保留 `[]`。不把示例数据当作用户要求。
- 填好后把 `status` 从 `draft` 改为 `ready`。这是计划可执行的标记，不能代替用户授权。运行预检，根据错误修正声明。脚本只校验契约，不运行计划里的命令。

```bash
python3 skills/dev-review/scripts/verify_gate.py --task-id export-stream --preflight
```

用户要求先审方案、项目有强制审批或存在实质性产品取舍时，在相应边界处说明决定和影响。已经授权的可逆工作可直接继续。有关键设计争议时由主管派 Quinn 用真实调用方检验方案，只有常规实验无法裁决的难点才给 Sage。获授权实施时，按 `dev-delegate` 分派实现、独立审查和试用。
