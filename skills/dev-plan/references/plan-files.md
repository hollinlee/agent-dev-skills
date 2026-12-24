# 保存计划与写入前预检

从目标仓库运行，按安装位置调整脚本路径。草稿位于 `.dev/tasks/<id>/`，重复初始化会保留已有内容。没有登记表也可以规划。

```bash
python3 skills/dev-plan/scripts/init_task.py --task-id export-stream --title "降低导出内存峰值"
```

将已核实的调研事实按需写入 `explore.md`。在生成的 [plan.md 模板](plan.template.md) 中用实际文件、可复现的验收条件替换空项，例如以下字段。

```yaml
allowed_files: ["src/export.py", "tests/test_export.py"]
must_reuse: ["src/csv_format.py#encode_row"]
cleanup_targets: ["symbol:src/export.py::collect_all_rows"]
acceptance:
  - "回放空表和含引号字段，与旧版逐字节比较 CSV 输出，均应一致"
  - "同一百万行样本运行导出，记录峰值 RSS，须低于约定的 128 MiB"
fast_checks: ["python3 -m unittest tests.test_export"]
```

- 文件用仓库相对路径或窄模式，项目启用非空 `docs_whitelist` 时，Markdown 还须匹配其中的路径或模式。`must_reuse` 填现有资产，可加 `#符号`。整文件删除写 `file:路径`，局部清理写 `symbol:路径::标识符` 或 `pattern:路径::文本`，该文件须在允许范围内。
- `acceptance` 至少写一个可观察结果及其验证方式。`fast_checks` 填已核实的快速命令，可为空。无复用或清理项时保留 `[]`。不把示例数据当作用户要求。
- 填好后把 `status` 从 `draft` 改为 `ready`。这是计划可执行的标记，不能代替用户授权。运行预检，根据错误修正声明。预检核对声明和复用文件是否存在。具体符号是否存在、调用方是否实际复用仍需看代码。核实后另行运行 `fast_checks`，预检不会执行这些命令。

```bash
python3 skills/dev-review/scripts/verify_gate.py --task-id export-stream --preflight
```
