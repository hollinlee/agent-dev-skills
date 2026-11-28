---
name: dev-ui
description: >-
  面向网站与应用程序的 UI/UX 设计、风格探索、视觉减法与去“AI 味”审查技能。强制对齐项目样式 Token 与 DESIGN.md，
  严禁无意义顶部胶囊小标签、说明书式废话副标题、圆角框套圆角框、无来由默认紫蓝配色及一眼假的凑数占位数据；支持按需生成
  3 方向交互式同屏对比页（build_explorer.py）与零 Token 静态审查（ui_audit.py）。凡涉及新建页面、界面改版、组件样式设计或前端视觉评审时调用。
---

# `dev-ui` —— 高级感 UI 设计、多方向探索与去“AI 味”规范

`dev-ui` 是 `agent-dev-skills` 中的**视觉审美判断与全局风格统一层**（设计理念参考 [oil-oil/oil-ui](https://github.com/oil-oil/oil-ui)）。核心职责是由 Superagent 制定视觉北极星与 `DESIGN.md` 宪法，阻止编码阶段的外部 Worker 模型吐出套路化的廉价“AI 界面”，同时确保跨页面、跨组件的视觉语言高度统一。

在起草前端方案或编写界面代码前，必须先阅读 [anti-ai-slop.md](./references/anti-ai-slop.md)（去 AI 味解剖指南）与 [design-directions.md](./references/design-directions.md)（高质感方向与排版手册）。

---

## 四大去“AI 味”铁律（不可违背的底线）

所有页面、弹窗、列表与组件开发必须严格遵守以下四条底线：

1. **拒绝废话文学与三段式标题（Zero Self-Narration & Eyebrow Ban）**
   - **严禁无意义小标签**：绝对禁止不管什么模块都在标题上方先顶一个毫无信息量的胶囊小标签 / 眉题（如 `OVERVIEW`、`CORE MODULE`、`核心模块`、`数据概览`、`智能引擎`）。
   - **严禁说明书式副标题**：绝对禁止在清晰的标题下方跟一段长长的解释性副标题或说明文案去“复述界面上本来就看得见的东西”（例如：*“在这里您可以集中查看并管理所有系统参数与运行状态”* / *“Manage and monitor your workspace settings in real time below”*）。
   - **自明即静音**：标题或控件标签本身含义清楚时，直接留白进入正题。辅助说明文字**仅允许**用于提示不可逆风险、隐蔽业务约束或格式限制。

2. **拒绝圆角框套圆角框（Flat Surface Hierarchy）**
   - **严禁套娃容器**：绝对禁止“大圆角背景框 → 套中圆角卡片 → 再套小圆角指标框/边框标签”的俄罗斯套娃结构。
   - **四级分组优先级**：组织信息层级时，**第一优先用留白间距（Spacing）**，**第二用字重与字色对比（Typography）**，**第三用单侧 `1px` 极细分割线（Hairline Divider）**，**最后才考虑加卡片外框**。
   - **单层容器上限**：同一视觉区域最多只允许 **1 层**卡片表面容器；卡片内部的子项应直接排布在卡片底色上或使用无边框分割线，严禁在卡片里继续套带边框和阴影的子卡片（输入框、按钮等交互控件除外）。

3. **拒绝无来由默认配色，强制全局统一（Motivated Palette & Token Unity）**
   - **严禁 AI 默认紫蓝渐变**：在业务品牌未明确要求紫色系时，严禁拍脑袋使用默认蓝紫/紫粉渐变（`#6366f1` → `#a855f7`）、弥散霓虹发光阴影或五颜六色的彩虹图标底框。
   - **克制色阶比例**：色彩必须锚定具体的业务气质（Design North Star）——以**带微妙冷暖倾向的中性色阶**（暖纸灰或冷岩灰，占画面 `85%–90%`）为主体，搭配**唯一主强调色**（占画面 `<= 10%`，仅用于主操作按钮与激活态）。红/黄/绿语义色仅在表达真实运行状态时出现。
   - **Token 单一真相源**：所有颜色、圆角、阴影、字体与间距必须读取 `DESIGN.md` 及 `.agents/project-registry.yaml` 中登记的 `assets.style_tokens`，禁止在业务组件内硬编码裸色值。

4. **拒绝一眼假的占位数据与凑数指标（Authentic Domain Content）**
   - **严禁编造虚荣指标栏**：严禁为了“把页面塞满”而在顶部凭空编造一排后端根本不存在的假统计卡（如 `+24.8% vs last month`、`99.99% Uptime`、`12,840 活跃用户`）。
   - **严禁套路假文案**：严禁出现 `Lorem ipsum`、`John Doe`、`Acme Corp`、`foo/bar` 或字数完全一致的克隆段落。
   - **忠于真实数据结构**：界面字段必须严格贴合真实接口 Schema 与业务上下文；示例数据需体现真实的字段长短差异、数字等宽对齐（`tabular-nums`）与干净克制的空状态（Empty State）。

---

## 标准执行流程

### 第一步：对齐 `DESIGN.md` 与项目样式 Token
1. 检查 `.agents/project-registry.yaml`（`assets.style_tokens`、`assets.shared_modules`）以及仓库根目录是否存在 `DESIGN.md`。
2. **已有 `DESIGN.md` 时**：将其视为最高视觉宪法，严格沿用既有的字体层级、圆角尺度、背景色阶与主色规则，保证新老页面宛如出自同一位设计师之手。
3. **尚无 `DESIGN.md` 时**（全新网站/应用起步，或全局视觉重构）：
   - 结合业务品类与核心用户任务，提炼**一句话视觉北极星（Design North Star）**（参见 [design-directions.md](./references/design-directions.md)）。
   - 初始化 `DESIGN.md`（脚本会自动将其加入 `.agents/project-registry.yaml` 的 `docs_whitelist` 白名单）：
     ```bash
     python3 skills/dev-ui/scripts/ui_audit.py init-design
     ```
   - 将确立的 CSS 变量 / 主题配置写入 `DESIGN.md` 并同步登记到 `assets.style_tokens`。

### 第二步：选择推进策略 —— 单向直出 vs. 3 方向差异化探索
- **单向直出模式（默认）**：当项目已有 `DESIGN.md`、属于局部功能扩展或用户已明确指定视觉风格时，直接收敛到 **1 套高完成度方案**，不浪费算力做无谓发散。
- **3 方向探索模式（全新站点定调，或用户希望比选不同风格时）**：
  1. 在临时草稿目录 `.dev/tasks/<task-id>/ui-explorer/` 下生成 **3 套真正截然不同的候选静态稿**（`direction-a.html`、`direction-b.html`、`direction-c.html` 及可选 `manifest.json`）。
  2. **硬性正交差异约束**：任意两套方案在「版式拓扑结构、字体搭配气质、明暗与色彩冷暖、表面边框质感」四个维度中**最多只能共享 1 项特征**——严禁拿同一个居中卡片模板换三种颜色糊弄。
  3. 编译本地交互式同屏对比页：
     ```bash
     python3 skills/dev-ui/scripts/build_explorer.py .dev/tasks/<task-id>/ui-explorer
     ```
  4. 引导用户打开或通过浏览器预览 `.dev/tasks/<task-id>/ui-explorer/style-explorer.html`（支持并排对比 / 单屏精看，以及桌面 `1440px` / 平板 `768px` / 手机 `390px` 视口一键切换），待人类拍板选定方向后再编写正式生产代码。（所有 `.dev/` 下的探索草稿均已被 `.gitignore` 忽略，并在 `dev-govern finish` 时自动清理。）

### 第三步：编码实现与强制“视觉减法”（Subtraction Pass）
初版界面写完后，交付前必须执行一轮主动的**视觉减法自检**：
- **删废话文案**：逐一审视每个标题上下的标签和副标题——删掉它之后用户还能看懂这个模块吗？能看懂就立刻删掉。
- **拆多余外框**：逐一检查内部容器——去掉它的 `border`、背景色块或 `box-shadow`，改用留白或 `1px` 分割线后是否更通透？是就拆掉外框。
- **收圆角与对齐轴**：检查所有元素左边缘是否落在统一的垂直网格参考线上；若外层容器确需圆角 `R_outer` 且内边距为 `P`，内部交互子元素的圆角应遵循同心几何收敛（`R_inner = max(4px, R_outer - P)`），绝不内外都套大圆角。
- **清虚假装饰**：删掉所有没有真实业务数据支撑的凑数图表、假增长率徽章和装饰性彩色图标框。

### 第四步：零 Token 静态去 AI 味审查 & 真实浏览器双视口验收
1. **运行确定性 UI 静态审查脚本**：
   ```bash
   python3 skills/dev-ui/scripts/ui_audit.py audit --task-id <task-id> --strict
   ```
   *（若不在任务流内，也可直接传目录：`python3 skills/dev-ui/scripts/ui_audit.py audit src/pages src/components`。）*
   清零所有报出的 `EYEBROW_SUBTITLE_STACK`（三段式标题堆叠）、`NESTED_ROUNDED_BOXES`（3 层及以上圆角框套娃）、`SELF_NARRATING_COPY`（说明书式废话）、`UNMOTIVATED_AI_GRADIENT`（无来由默认紫蓝渐变）、`PLACEHOLDER_SLOP`（假指标与套路人名）及 `RAW_STYLE_DRIFT`（绕过 Token 的硬编码色值）。
2. **真实视口渲染检查（拒绝盲写 CSS）**：
   只要本地开发服务或静态页面可打开，务必在真实浏览器的 **桌面端（`1440x900`）** 与 **移动端（`390x844`）** 双视口下检查排版呼吸感、长文本截断、对齐轴线与溢出情况。

---

## 与多模型开发流水线的协同关系

- **`dev-plan`（规划阶段）**：将 `DESIGN.md` 与 `style_tokens` 列入 `must_reuse`，在 `plan.md` 中明确视觉北极星与去 AI 味约束。
- **`dev-delegate`（Worker 实现阶段）**：调度器会自动向 `implement` / `quick` 编码 Worker 注入去 AI 味硬约束，要求其严格遵守 `DESIGN.md` 与四大铁律（3 方向探索稿也可按 `--shard` 并发派发生成）。
- **`dev-review`（审查阶段）**：与 `verify_gate.py` 同步运行 `ui_audit.py`，随后由独立只读评审 Worker 审查样式复用与视觉减法完成度。
- **`dev-govern`（验收收尾）**：代码验收后先通过 `govern.py sync-check` 核对 `DESIGN.md` 与 `style_tokens` 是否已同步最新视觉/Token 改动，再经 `govern.py finish --docs-synced`（或 `--no-doc-impact`）门禁校验后自动清除 `.dev/tasks/<task-id>/ui-explorer/` 对比草稿，仅保留正式的 `DESIGN.md` 与注册的样式资产。
