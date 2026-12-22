---
name: dev-ui
description: >-
  设计或评审网站与应用界面，按项目 Token 与 DESIGN.md 统一视觉风格，检查重复文案、容器嵌套、
  配色和虚假占位数据。需要比较设计方向时可生成交互式同屏预览。
---

# 界面设计与验证

优先从现有页面、设计资产和用户操作路径确定约束。需要检查常见视觉问题时读[反模式示例](references/anti-ai-slop.md)，探索新风格时读[设计方向](references/design-directions.md)。

决定布局前读取相邻的[视觉设计基础](../design-foundations/SKILL.md)及其网页说明。以产品现有 Token 为准，先辨认列表与详情、并列浏览或主区与工具的关系，再根据真实长内容决定窄屏如何重排。单独安装时仍按这里的用户路径、状态与预览检查执行。

## 先确认用户路径与设计资产

用户直接调用时，主管按 `dev-delegate` 将调研交给 Iris，人物、视觉与交互方案交给 Mira。每个实例只交付指定的一项。人物设计要交代角色用途、轮廓、表情、动作和不同场景中需保持的特征。只做设计时止于交稿。获准实现后，主管把签收的设计交给 Kai 落地，Echo 独立试用。受派专员不再分派。

先找到用户实际操作的入口，明确成功、等待、失败和空状态。以已有 `DESIGN.md`、组件实现与 `.agents/project-registry.yaml` 中的 `style_tokens`、`shared_modules` 为准。涉及性能时区分可见反馈、操作完成和数据落地的时间。

- 局部改动沿用现有设计体系。已有任务计划时，把现存规范和 Token 文件列入 `must_reuse`，把实际交互与可观察结果写入 `acceptance`。
- 需要建立长期规范且已获授权时，运行 `python3 skills/dev-ui/scripts/ui_audit.py init-design`。按[模板](references/DESIGN.template.md)填写真实字体、间距、颜色和组件约定，核对已有登记表的 `docs_whitelist` 与 `assets.style_tokens`。脚本路径按安装位置调整。
- 只要求评审时，直接检查现有页面、代码与证据，保留原文件。

## 选择设计方式

用户已指定方向或现有设计已经明确时，直接完成一套方案。全新站点需要定调或用户要求比选时，再做三方向探索。

1. Mira 交付设计规格。需要可操作预览时，由 Kai 在 `.dev/tasks/<id>/ui-explorer/` 生成 `direction-a.html`、`direction-b.html`、`direction-c.html`，可附 `manifest.json`。用相同的内容和核心任务对比。任意两稿在版式、字体、明暗配色、边框质感这四项中最多共享一项。各稿有独立输入、文件、环境且可分别验收时，主管可并行派给不同实例。共享预览和清单待各稿签收后统一生成。
2. 运行 `python3 skills/dev-ui/scripts/build_explorer.py .dev/tasks/<id>/ui-explorer`。预览生成的 `style-explorer.html`，可切换 1440、768、390 像素视口。
3. 比较关键操作是否易找、任务能否完成、窄屏是否仍清楚。用户要先选方向时停在候选稿，否则根据结果推荐方向。实施范围遵循用户授权。

## 实现与视觉复核

- **文案**。删去不提供新信息的眉题胶囊和复述界面的副标题。保留用户需要的格式、风险、错误和下一步提示。
- **层级**。优先使用间距、字重或单侧细分隔线。去掉重复圆角、边框和阴影，保留明确的控件边界。检查对齐轴和嵌套圆角是否协调。
- **配色**。复用项目样式 Token。让主强调色服务关键操作，状态色对应真实含义。无品牌依据时避免默认紫蓝渐变和装饰性光晕。
- **数据**。按真实接口与业务状态设计。禁止虚构统计、增长率和凑数占位内容。预览样本应能暴露长文本、缺值与数字对齐问题。

## 用真实页面验收

```bash
python3 skills/dev-ui/scripts/ui_audit.py audit --task-id example --strict
# 也可直接指定需要检查的文件或目录
python3 skills/dev-ui/scripts/ui_audit.py audit src/pages src/components --strict
```

`--task-id` 只标记报告。未传路径时，工具扫描 Git 变更中的 UI 文件。确认 `scanned_files` 实际包含目标。逐条核实告警，修复真实问题。可重复出现的缺陷优先用共享组件、Token 或交互测试消除。

将稳定版本的地址、样例和验收条件单独交给 Echo。能打开页面时，在真实浏览器用桌面 1440×900、手机 390×844 重放核心操作，检查键盘焦点、溢出、截断和状态转换。报告观察结果和未实测的部分。需要收尾时按 `dev-govern` 核对规范与登记表，再处理预览草稿。
