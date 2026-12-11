---
name: shtu-slides
description: >-
  上海科技大学（ShanghaiTech University）学术演示文稿制作技能：基于 SHTU-Beamer（CambridgeUS + 上科大深红 #A60003
  + 扁平现代卡片 + 封面校徽）生成 16:9 / 4:3、中英文兼容的 LaTeX Beamer 幻灯片，提供零依赖 Python 脚手架 init、
  静态体检 audit（拦截红底红字 linkcolor、缺 fragile、断图、SVG 相对尺寸白图、多 block 堆砌、文字过密与未闭合 frame）
  及 XeLaTeX / Overleaf 编译与视觉自检交付流程。凡需要制作上海科技大学风格学术汇报、组会报告、开题/中期/毕业答辩或课程展示 Slides 时调用。
---

# `shtu-slides` —— 上海科技大学 LaTeX Beamer 学术幻灯片技能

本技能演进自 [piaozhx/SHTU-Beamer](https://github.com/piaozhx/SHTU-Beamer)，保留其经典上科大视觉辨识度并针对现代宽屏学术汇报做了深度优化：
- **视觉体系**：`CambridgeUS` 布局 + 上科大深红主色 `shanghaitech`（`#A60003` / `rgb(0.651, 0, 0.011)`）+ 清爽浅灰 `slightgray`（`#F4F4F4`），**去除老式厚重阴影（`shadow=false`）**，呈现现代扁平学术质感。
- **校徽克制策略**：**默认仅在封面页（Title Page）展示上科大校徽**，正文内容页彻底关闭右下角悬浮校徽（底部页脚右侧已印有 `ShanghaiTech University`），不抢注意力、绝不与右栏正文或图表冲突。（如需在正文页显示，可在导言区调用 `\enableContentLogo`，默认缩小为 `0.8cm`。）
- **现代增强**：原生支持 `16:9` 宽屏（默认）与经典 `4:3`；用 `\usepackage[UTF8]{ctex}` 替代已废弃的 `ctexcap`；`hyperref` 强制 `linkcolor=.` 杜绝红底红字隐身；解耦元数据宏（兼容上游 `\setInstitudeName`）；内置 `\makeThankYouPage`。

> 编写内容页前，请先查阅 [slide-patterns.md](./references/slide-patterns.md) 中的标准版式配方（原生 TikZ 架构/时序示意图、左图右文、单 block 公式、三线表、`[fragile]` 代码页等）。

---

## 标准制作流程

### 第一步：对齐汇报元信息与结构大纲
动笔前先与用户确认（或从上下文提取）以下 5 项：
1. **主题与场景**：组会进展 / 论文精读 / 课程展示 / 开题或毕业答辩（决定详略与时长节奏）
2. **元信息**：完整标题、页脚短标题（建议 ≤ 18 字防溢出）、可选副标题、作者姓名、邮箱（如 `xxx@shanghaitech.edu.cn`）、学院/机构名（默认 `ShanghaiTech University`）
3. **版式选项**：画幅比例（默认 `169` 即 16:9；老投影仪可选 `43`）、语言（默认 `zh` 启用 `ctex`；全英文汇报选 `en`）
4. **页数预算**：每页约讲 1–1.5 分钟；10 分钟报告控制在 8–12 页内容页，绝不硬塞
5. **素材清单**：已有图表路径（`img/` 下 PNG/PDF/JPG）、关键公式、核心实验表格数据或待引用的论文

### 第二步：一键初始化 SHTU-Beamer 工程
使用内置脚本生成完整可编译目录（自动拷贝 `shanghaitech.sty`、`img/logo.png`、`Makefile`、`.gitignore` 与初始 `main.tex`）：

```bash
python3 skills/shtu-slides/scripts/shtu_slides.py init <输出目录> \
  --title "完整汇报标题" \
  --short-title "页脚短标题" \
  --subtitle "可选副标题" \
  --author "你的姓名" \
  --email "name@shanghaitech.edu.cn" \
  --institute "ShanghaiTech University" \
  --aspect 169 \
  --lang zh
```
*（安装到业务仓库 `.agents/skills/` 下时，脚本路径调整为 `.agents/skills/shtu-slides/scripts/shtu_slides.py`。）*

### 第三步：编写高质感内容页（`main.tex`）
严格遵守以下**学术幻灯片排版铁律**：
1. **一页一观点，严控文字密度**：
   - 单页 `itemize` 要点控制在 **3–6 条**（`audit` 超过 6 条即预警），每条尽量 ≤ 2 行，提炼关键词加粗（`\textbf{...}`）。
   - 单页可见总字符数控制在 **≤ 360 字符**，底部始终留出充裕呼吸感，绝不撞底页脚。
   - **避免孤字断行**：短标题或卡片标题如在栏宽下折行成孤零零的 1–2 个字，必须精简标题措辞或手动换行平衡。
2. **单页最多 1 个高亮 `block`（严禁双灰框堆砌）**：
   - `block` / `alertblock` / `exampleblock` 一页最多只允许出现 **1 个**（仅用于最核心的定理、公式或警示结论），其余要点直接写在干净白底上。
   - **绝对禁止**把架构/算法/原理页做成“左右两个塞满纯文字的大灰框”！
3. **架构与原理页“图优先”（首选原生 TikZ，严守绘图四铁律）**：
   - 流水线、时序/甘特图、配对拓扑、系统架构等示意图，**第一优先用原生 LaTeX `TikZ` 绘制**（矢量锐利、直接复用 `shanghaitech` 配色、零外部转换风险，参见 [slide-patterns.md](./references/slide-patterns.md)），右侧配 3 条极简短句。
   - **TikZ 绘图四条硬禁令（杜绝白字隐身、文字穿框、标签撞框）**：
     1. **严禁“手画固定框再叠字”**：永远把文字直接写在带 `draw` / `fill` 的 `\node[inner xsep=8pt, inner ysep=5pt, align=center]` 内，让 TikZ **按文字自然撑开边框**；绝不写过窄的 `minimum width` 或独立的 `\draw rectangle` 去套长文字。
     2. **全图必包 `\resizebox` 防越界**：在自由排布较宽的时间轴、流程图或决策树时，用 `\resizebox{\linewidth}{!}{\begin{tikzpicture}...\end{tikzpicture}}` 统一等比缩放，严禁靠“把框压窄”硬塞进栏宽（否则白字溢出彩色块到白底上直接隐身！）。
     3. **分支/箭头标签极简且留白**：箭头标签最多 **2–6 字**（如 `是` / `否` / `长序列`），禁止把括号长解释塞在连线上；节点间距 `node distance >= 1.0cm`，标签加 `fill=white, inner sep=2pt` 防止撞进相邻菱形或矩形框。
     4. **深色块配白字必须单节点全包裹**：凡 `text=white` 节点，必须确保该节点的 `fill` 背景完整包住全部文字（含中英文及公式）。
   - 若必须由 SVG 栅格化为 PNG：**SVG 根节点必须写死像素 `width` 与 `height` 及 `viewBox`**（例如 `width="1200" height="720" viewBox="0 0 1200 720"`），**严禁写 `width="100%"`**（ImageMagick `convert` 极易栅格化成纯白空图）；优先用 `rsvg-convert` 或 `cairosvg`，且**转换后必须立刻视觉检查 PNG 内容**。
4. **代码与特殊环境必加 `[fragile]`**：凡帧内包含 `lstlisting`、`verbatim`、`minted` 时，必须写 `\begin{frame}[fragile]{标题}`。
5. **图表与三线表防溢出**：
   - 图片统一限制高度（如 `width=\linewidth, height=0.68\textheight, keepaspectratio`）。
   - 表格一律使用 `booktabs` 三线表（`\toprule` / `\midrule` / `\bottomrule`），禁画竖线；过宽时外包 `\resizebox{\linewidth}{!}{...}`。
6. **章节节律清晰**：默认 `\AtBeginSection[]` 自动插入上科大红圆角章节过渡页；≤ 6 页的超短汇报可在导言区调用 `\disableSectionFrames` 关闭过渡页。

### 第四步：静态体检（`audit`）、编译（`build`）与视觉自检（Visual QA）
1. **编译前静态体检（必须执行）**：
   ```bash
   python3 skills/shtu-slides/scripts/shtu_slides.py audit <输出目录>/main.tex
   ```
   - `error_count` 必须为 `0`（自动拦截 `linkcolor=shanghaitech` 红底红字 Bug、缺失 `shanghaitech.sty`、断图、未闭合 `frame`、漏写 `[fragile]`）。
   - 认真处理 `warnings`：`TOO_MANY_BLOCKS`（单页多个灰框）、`DENSE_FRAME_TEXT` / `OVERCROWDED_FRAME`（文字过密撞底）、`SVG_RELATIVE_SIZE`（SVG 百分比宽高白图隐患）、`PLACEHOLDER_TEXT`（残留 `TODO`）。

2. **编译 PDF 并导出逐页 PNG 预览**：
   ```bash
   python3 skills/shtu-slides/scripts/shtu_slides.py build <输出目录>/main.tex --preview-png
   ```
   - 本机装有 `latexmk` / `xelatex` 时自动双遍编译出 `main.pdf`，并在安装了 `pdftoppm` 时同步渲染 `preview/slide-*.png`。
   - 若本机无 TeX 环境，上传整个目录至 **Overleaf**，在 **Menu → Compiler** 中选择 **`XeLaTeX`** 编译。

3. **交付前强制全量视觉自检门禁（Visual QA Gate — 严禁跳过、严禁只抽查！）**：
   只要本地编译生成了 `main.pdf` / `preview/slide-*.png`（或生成了任何外部 PNG 图表），**在向用户交付前，Agent 必须逐页调用读图/视觉工具检查全部 `preview/slide-*.png`**（含封面、所有含图页、最后一页致谢页），逐项核对以下 **6 条零容忍底线**；**发现任意 1 项缺陷必须立刻修复 → 重新编译 → 重新看图确认，直到全量清零才允许交付**：
   - [ ] **无空白图 / 残缺图**：所有外部图与 TikZ 图均正常渲染、清晰锐利。
   - [ ] **无文字溢出框外 / 白字隐身**：所有彩色块、圆角框、菱形框完整包住内部文字，绝无白字冲到白底被吃掉或文字穿出边框。
   - [ ] **无元素互相遮挡重叠**：连线标签、箭头、菱形、矩形与图注之间留白清晰，互不盖字。
   - [ ] **无底部撞页脚裁切**：正文、公式与卡片底部留白充足，绝不贴近或被底部页脚切掉。
   - [ ] **无宏解析错乱或多余空白页**：检查目录页、章节页、致谢页无多余 `[` / `]` 符号或意外多出的空白尾页。
   - [ ] **无红底红字隐身与孤字断行**：顶部红色导航栏白字清晰可见，标题/卡片无 1–2 字的尴尬孤字断行。

---

## `shanghaitech.sty` 常用宏速查

| 宏命令 | 说明 |
| :--- | :--- |
| `\setTitle[短标题]{完整标题}` | 设置封面主标题与底部页脚短标题 |
| `\setSubtitle{副标题}` | 设置封面副标题 |
| `\setAuthorName{姓名}` / `\setAuthorEmail{邮箱}` | 设置作者与邮箱（自动排版到封面与左下角页脚） |
| `\setInstituteName{机构名}` | 设置机构/学院名（默认 `ShanghaiTech University`，兼容 `\setInstitudeName`） |
| `\setDate{日期}` | 设置封面日期（默认 `\today`） |
| `\setLogoPath{路径}` / `\setTitleLogoHeight{高度}` | 调整封面校徽路径（默认 `img/logo.png`）与高度（默认 `2.0cm`） |
| `\enableContentLogo` / `\setLogoHeight{高度}` | 可选开启正文页右下角校徽（默认关闭；开启后默认 `0.8cm`） |
| `\disableSectionFrames` | 关闭 `\AtBeginSection` 自动章节过渡页 |
| `\makeTitlePage[目录标题]` | 生成带校徽封面页 + 干净目录页（默认 `Overview`） |
| `\makeThankYouPage[主标语][副标语]` | 生成清爽白底深红分割线致谢页 |
