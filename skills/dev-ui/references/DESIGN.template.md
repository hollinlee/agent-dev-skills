# 视觉与设计系统规范（`DESIGN.md`）

> 本文件是当前仓库在视觉方向、样式 Token、容器层级与文案克制尺度上的**唯一权威规范**。所有新增或修改的页面与组件均须严格遵循本文件，并复用 `.agents/project-registry.yaml` 中登记的 `style_tokens`。

## 1. 视觉北极星（Design North Star）
- **风格原型与气质**：`<例如：日光精密工具风 —— 以利落排版、充沛留白与 1px 极细分割线构建高信噪比工作台>`
- **核心用户任务**：`<用户进入产品最核心要快速完成的事情，无需阅读冗长说明即可上手>`

## 2. 色彩系统 Token（对应全局 CSS 变量 / 主题配置）
- **画布与表面层级**（占画面 `85%–90%`）：
  - `--bg-canvas`: `#FAFAFA`（页面基础主画布）
  - `--bg-surface`: `#FFFFFF`（单层上浮容器 / 模态框表面）
  - `--bg-subtle`: `#F3F4F6`（悬停态、选中行高亮、次级输入框浅底）
- **文字墨色阶梯**：
  - `--fg-primary`: `#111315`（主标题、核心数值）
  - `--fg-secondary`: `#4B5563`（常规正文、表格主内容）
  - `--fg-muted`: `#6B7280`（时间戳、辅助标签 —— 必须满足 WCAG AA 可读对比度）
- **边框与分割线**：
  - `--border-subtle`: `rgba(17, 19, 21, 0.08)`（`1px` 极细分割线与单层容器弱描边）
  - `--border-strong`: `rgba(17, 19, 21, 0.16)`（输入框、交互控件描边）
- **唯一主强调色**（占画面 `<= 10%` —— 仅用于主操作按钮与焦点激活态）：
  - `--accent-primary`: `#0F172A`
  - `--accent-foreground`: `#FFFFFF`
- **语义状态色**（仅用于表达真实业务运行状态，严禁用于装饰）：
  - `--status-success` / `--status-warning` / `--status-danger`

## 3. 字体、间距与圆角尺度
- **字体栈**：
  - 无衬线主力字体：`'Inter', -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Noto Sans SC', sans-serif`
  - 等宽数字与代码字体：`'JetBrains Mono', ui-monospace, SFMono-Regular, monospace`（金额、日期、耗时、编号强制启用 `font-variant-numeric: tabular-nums`）
- **字号阶梯**：
  - 页面主标题：`20px–24px`（`font-weight: 600`，`line-height: 1.25`）
  - 模块小标题：`15px–16px`（`font-weight: 600`，`line-height: 1.35`）
  - 正文与交互控件：`14px`（`font-weight: 400/500`，`line-height: 1.65`）
  - 辅助元数据 / 表头：`12px`（`font-weight: 500`，`line-height: 1.4`）
- **间距步进**：`4px`、`8px`、`12px`、`16px`、`24px`、`32px`、`48px`、`64px`
- **圆角收敛规范**：
  - 按钮 / 输入框等交互小控件（`--radius-sm`）：`6px`
  - 单层卡片 / 浮层面板（`--radius-md`）：`10px`
  - 同心原则：严禁在带边框圆角容器内部嵌套带边框圆角子卡片。

## 4. 去“AI 味”硬性禁令
1. **禁顶部装饰小标签**：模块标题上方一律不准加无意义的胶囊小标签（Eyebrow Badge）。
2. **禁复述式长副标题**：表格、表单、列表含义自明时，标题下方不写解释性说明段落。
3. **单层容器上限**：优先使用开放画布 + 留白 + `1px` 分割线，拒绝圆角框套圆角框。
4. **禁虚假凑数指标**：不编造无后端支撑的假统计卡片，不使用 `Lorem ipsum` 或 `John Doe` 占位。
