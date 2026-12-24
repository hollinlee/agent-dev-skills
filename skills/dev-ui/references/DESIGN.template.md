# 视觉与设计系统规范（`DESIGN.md`）

> 按已确认的设计稿、组件库和平台规范填写。下列变量名与数值仅供示例，使用前替换为项目实际定义。

## 1. 项目依据
- 设计稿、组件库及版本或链接
- 目标平台与适用规范
- 用户核心任务和验收条件

## 2. 色彩系统 Token（对应全局 CSS 变量 / 主题配置）
- **画布与表面层级**：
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
- **强调色**：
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

## 4. 交互与数据
- 标明页面数据来源和预览样本。
- 记录关键流程的成功、等待、空状态、错误与恢复行为。
