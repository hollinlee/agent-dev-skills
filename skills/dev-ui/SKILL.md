---
name: dev-ui
description: >-
  按项目设计系统和目标平台规范设计或评审网站与应用界面，复用组件和样式 Token，
  在实际页面验证操作路径、状态和响应式布局。按需生成交互式对比预览。
---

# 界面设计与验证

以用户指定的设计稿、项目组件和目标平台规范为依据。需要查证时从[官方规范索引](../design-foundations/references/sources.md)回到对应原文。区分规范要求、项目约定和待验证的建议。

决定布局前读取相邻的[视觉设计基础](../design-foundations/SKILL.md)及其网页说明。以产品现有 Token 为准，先辨认列表与详情、并列浏览或主区与工具的关系，再根据真实长内容决定窄屏如何重排。单独安装时仍按这里的用户路径、状态与预览检查执行。

## 先确认用户路径与设计资产

多人协作时按 `team-orchestrator` 交接调研、设计与实现。人物设计要交代角色用途、轮廓、表情、动作和不同场景中需保持的特征。只做设计时止于交稿。获准实现后，按确认的设计落地，交给独立执行者试用。

先找到用户实际操作的入口，明确成功、等待、失败和空状态。以已有 `DESIGN.md`、组件实现与 `.agents/project-registry.yaml` 中的 `style_tokens`、`shared_modules` 为准。涉及性能时区分可见反馈、操作完成和数据落地的时间。

- 局部改动沿用现有设计体系。已有任务计划时，把现存规范和 Token 文件列入 `must_reuse`，把实际交互与可观察结果写入 `acceptance`。
- 需要建立长期规范且已获授权时，运行 `python3 skills/dev-ui/scripts/ui_audit.py init-design`。按[模板](references/DESIGN.template.md)填写真实字体、间距、颜色和组件约定，核对已有登记表的 `docs_whitelist` 与 `assets.style_tokens`。脚本路径按安装位置调整。
- 只要求评审时，直接检查现有页面、代码与证据，保留原文件。

## 选择设计方式

已有明确方向时沿用它。需要比选时，围绕一项真实取舍准备候选稿，例如对比并排详情与单页切换对连续查阅的影响。

1. 先确定设计规格。需要可操作预览时，在 `.dev/tasks/<id>/ui-explorer/` 生成各方案的 HTML 文件，可附 `manifest.json`。用相同的内容和核心任务对比。各稿有独立输入、文件、环境且可分别验收时，主管可并行派给不同实例。共享预览和清单待各稿签收后统一生成。
2. 运行 `python3 skills/dev-ui/scripts/build_explorer.py .dev/tasks/<id>/ui-explorer`。预览生成的 `style-explorer.html`，可切换 1440、768、390 像素视口。
3. 比较关键操作是否易找、任务能否完成、窄屏是否仍清楚。用户要先选方向时停在候选稿，否则根据结果推荐方向。实施范围遵循用户授权。

## 实现与复核

按项目组件和样式 Token 实现。将页面数据与真实接口核对，预览样本覆盖长文本、零值和缺值。保留必要的风险、错误与恢复提示。评审意见附对应规范、项目依据或可复现的操作结果。

## 用真实页面验收

```bash
python3 skills/dev-ui/scripts/ui_audit.py audit --project-only --task-id example
# 也可直接指定需要检查的文件或目录
python3 skills/dev-ui/scripts/ui_audit.py audit --project-only src/pages src/components
```

`--project-only` 只在有设计规范或登记过样式 Token 时提示组件中的六位十六进制颜色。对照项目规范确认是否允许。`--task-id` 只标记报告。未传路径时扫描 Git 变更中的 UI 文件，核实 `scanned_files` 包含目标。

优先用共享组件、Token 和类型约束防错。可复现的交互问题用已有浏览器测试验证，例如长文件名下重试按钮仍可见、可操作，点击后确实重新发起请求。视觉层级和品牌适配结合渲染结果判断。

将稳定版本的地址、样例和验收条件单独交给试用者。能打开页面时，在真实浏览器用桌面 1440×900、手机 390×844 重放核心操作，检查键盘焦点、溢出、截断和状态转换。报告观察结果和未实测的部分。需要收尾时按 `dev-govern` 核对规范与登记表，再处理预览草稿。
