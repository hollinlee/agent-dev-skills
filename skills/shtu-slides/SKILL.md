---
name: shtu-slides
description: >-
  上海科技大学（ShanghaiTech University）学术演示文稿制作技能：提供 **PPTX 幻灯片母版模式（推荐，易修改，内置 6 套
  PowerPoint / Keynote / WPS 母版版式与零依赖生成器 shtu_pptx.py）** 及 **LaTeX Beamer 模式**，忠实延续上科大深红
  #A60003 视觉规范（等宽均分顶栏、左对齐单行标题、#820002|#A60003|#BA1C20 三阶质感红页脚、阴影圆角封面/章节/致谢框）。
  凡需要制作上海科技大学风格学术汇报、组会报告、开题/中期/毕业答辩或课程展示 Slides 时调用。
---

# `shtu-slides` —— 上海科技大学学术幻灯片技能（PPTX 幻灯片母版 + LaTeX Beamer）

本技能演进自 [piaozhx/SHTU-Beamer](https://github.com/piaozhx/SHTU-Beamer)，同时提供 **PPTX 幻灯片母版（推荐，日常修改最顺手）** 与 **LaTeX Beamer（适合重公式论文/Overleaf）** 双模式：

---

## 科研 / 论文型汇报标准叙事骨架（PPTX 与 Beamer 通用）

制作开题、中期、答辩、基金汇报或论文精讲 Slides 时，优先按完整科研论文逻辑组织叙事，正文表现形式保持灵动：
1. **研究背景（Background）**：宏观需求、领域痛点与现实制约。
2. **核心科学问题与研究目标（Scientific Problem & Objectives）**：
   - 科学假说是灵魂，“拟解决的科学问题”是落脚点。提炼科学问题时，**必须逐条对照国自然（NSFC）五大特征自检**：
     1. **别人没做过**（创新性高，前人未研究或研究不深入）
     2. **符合科学常识**（扎根前人科研成果铺垫）
     3. **问题有意义**（有助于推动新科学发现或重要应用落地）
     4. **预实验支持**（由自身预实验结果结合国内外现状推导而来）
     5. **量力而为的探索**（匹配自身当前研究实力与团队能力）
   - 下接 2–3 条可量化、可验证的具体研究目标。
3. **国内外研究现状总览 + 附录低调超链接跳转（State of the Art ↔ Appendix）**：
   - 正文只放 **1 页精炼的研究现状对比总表**（代表工作 / 核心思路 / 目标场景局限），避免流水账式铺陈过多基线；
   - 具体基线方案的架构原图与深度拆解统一放到**感谢页之后的附录页**（左论文原图 + 图源标注，右「核心思路 / 为何不适用」）；
   - **超链接克制原则**：不要画抢镜的大按钮或单独的“操作列”——总表直接用**方案名称纯文本（可附极小 `↗`）**点击跳转附录，附录页右上角仅放一个极简无框小图标 `↩` 返回总表（原生 `ppaction://hlinksldjump`）。
4. **总体技术路线（Technical Roadmap — 经典三栏纵向泳道拓扑）**：
   - 保留学术标书/开题最直观的**三栏纵向泳道拓扑**：左栏「**研究框架**」（`提出问题 ↓ 分析问题 ↓ 解决问题 ↓ 验证总结`）、中栏「**研究内容**」（与左栏逐行严格对齐的**虚线圆角分组框**）、右栏「**研究方法**」（与中栏逐行对应的技术手段卡片）；
   - 视觉上摒弃杂乱的彩虹配色，统一收束到上科大深红 + 中性灰阶。
5. **研究内容（每个研究点强制“三段论总览页” + 按需 2–3 页细节展开）**：
   - **上段——具体怎么做（思路主题句）**：微边框通栏条，正常黑字陈述核心思路，**仅对 1–2 个关键创新词用上科大红 `#A60003` 加粗高亮**。
   - **中段——主体展示区（灵动图文/表格双栏）**：左栏放指标三线表/架构图/算法流，右栏放对比图/系统截图/关键公式。
   - **下段——总结句（预期效果 / 创新性 / 国内外水平）**：淡红微边通栏条，**一句话简短拔高**（黑字为主 + 少量上科大红突出核心指标）。
   - 若该研究点包含公式推导、消融分析或系统细节，在其后顺延 **2–3 页**展开。
   - **全文统一铁律**：整套 Slides 字体、字号层级严格统一，正文用深黑、仅少量强调词用上科大红。
6. **具体实验与验证（Experiments）**：主实验对比、消融实验、案例与鲁棒性验证。
7. **工作计划与预期成果（Work Plan & Milestones）**：阶段时间线 + 预期产出（论文、原型、开源、专利）。
8. **参考文献页 + 正文上标引用（References & Superscripts）**：
   - 感谢页前设置独立的**参考文献页**（`[1]`、`[2]`... 统一学术引用格式）；
   - 正文与表格中对文献的引用一律使用**原生上标**（`[1,2]`、`[3]`，OOXML `baseline="30000"`），并可附带跳转至参考文献页的超链接。

---

## 模式一：PPTX 幻灯片母版（推荐，直接改内容）

内置预生成母版 [shtu-template.pptx](./assets/shtu-template.pptx) 与零依赖 Python 生成器 [shtu_pptx.py](./scripts/shtu_pptx.py)，将顶部章节栏、三阶红页脚、自动页码、配色主题与多级项目符号全部固化到真正的 **Slide Master（幻灯片母版）** 与 **10 套可复用科研版式（Slide Layouts）** 中：
- `封面页 (Title Slide)`：顶部纯红留白条 + 居中阴影圆角深红主标题/副标题框 + 居中作者/邮箱/学校/日期（无校徽）
- `目录页 (Outline)`：等宽均分顶栏 + 左对齐单行「目录」标题 + 多级目录正文占位符
- `章节过渡页 (Section Divider)`：居中阴影圆角深红章节标题框
- `正文单栏 (Single Column)`：左对齐单行主标题 + 一级深红方块 `■` / 二级橙色三角 `▶` 正文占位符（亦适用于参考文献页）
- `正文双栏 (Two Columns)`：左对齐单行主标题 + 左图/右要点双栏占位符（亦适用于感谢页后的附录基线详述页）
- `科学问题与目标 (Scientific Problem)`：左权衡/机理图 + 右痛点剖析（含上标引用）+ 底部核心科学问题通栏凝练框
- `研究现状总览 (Related Work Table)`：原生三线对比表区（带跳转附录超链接）+ 底部研究空白总结条
- `技术路线 (Technical Roadmap)`：**三栏纵向泳道拓扑**（左「研究框架 ↓」｜中「研究内容虚线框」｜右「研究方法」）
- `研究内容·三段论 (Three-Part Research)`：**上思路主题句 + 中左右双栏图文展示 + 下预期效果/水平总结条**
- `致谢页 (Thank You)`：居中阴影圆角深红单句致谢框（`感谢聆听`）

### 一键生成带定制母版的 `.pptx`
```bash
python3 skills/shtu-slides/scripts/shtu_pptx.py init <输出路径.pptx> \
  --title "完整汇报标题" \
  --short-title "页脚短标题" \
  --subtitle "可选副标题" \
  --author "你的姓名" \
  --email "name@shanghaitech.edu.cn" \
  --institute "ShanghaiTech University" \
  --sections "研究背景与动机,核心方法设计,实验评估,总结与展望"
```
- 打开生成的 `.pptx` 后，直接点击每页占位符修改内容；点「**新建幻灯片 / 版式**」即可按需选用上述 6 套母版版式；如需全局修改作者/短标题/页脚，在「**视图 → 幻灯片母版**」中改一次即可全稿生效。
- 校验 `.pptx` 的 OOXML、母版结构与公式兼容性（自动拦截 `<a14:m>` OMML）：
  ```bash
  python3 skills/shtu-slides/scripts/shtu_pptx.py audit <输出路径.pptx>
  ```

### PPTX 数学公式规范（100% 兼容 WPS / PowerPoint / Keynote）

- **严禁使用 DrawingML `<a14:m>`（OMML）公式**：WPS Office 声明支持 `a14` 命名空间因而会命中 `<mc:Choice Requires="a14">`，但实际未实现 `<a14:m>` 渲染且不会回退 `<mc:Fallback>`，会导致所有公式在 WPS 中静默显示为空白。`shtu_pptx.py audit` 已内置 `OMML_A14_UNSUPPORTED_IN_WPS` 硬报错拦截。
- **展示级公式（推荐方案：MathJax TeX → 高清透明 PNG → `<p:pic>` 嵌入）**：
  - 凡含**上下分式、根号、自适应大括号、求和/积分**的展示公式或表格公式，使用内置 [render_eq.js](./scripts/render_eq.js)（基于 `mathjax-full` TeX → Computer Modern 矢量 SVG，`fontCache: 'none'` + `@resvg/resvg-js` 2× 超采样约 600 DPI 透明 8-bit PNG）渲染，再用 `shtu_pptx.py embed-png` 按原始宽高比无畸变嵌入 `<p:pic>`；支持在 TeX 中直接用 `\color{#A60003}{...}` 对核心结论做上科大红高亮。
  - **推荐参数**：SVG 视图框四周留白 `pad = 120`（MathJax 单位），`scale = 0.085` 后再 `fitTo.width = pxW * 2` 输出 PNG，保证 16:9 投影边缘锐利、与正文颜色（`#1A1A1A` / `#A60003`）一致且透明融入卡片底色。
  - **两步命令行调用**（首次在工作区按需安装 `npm install mathjax-full @resvg/resvg-js`）：
    ```bash
    # 1. 渲染高清透明 PNG（支持 --batch jobs.json 批量渲染）
    node skills/shtu-slides/scripts/render_eq.js \
      --latex "\\mathcal{L}(\\theta) = \\frac{1}{N} \\sum_{i=1}^{N} \\color{#A60003}{\\ell(f_\\theta(x_i), y_i)}" \
      --color "#1A1A1A" \
      --out eq1.png

    # 2. 按真实宽高比居中嵌入指定页（16:9 幻灯片高 19.05 cm，省略 --x-cm 自动水平居中）
    python3 skills/shtu-slides/scripts/shtu_pptx.py embed-png <输出路径.pptx> \
      --slide 7 --png eq1.png --y-cm 10.5 --height-cm 1.8
    ```
  - **最小可执行渲染片段（Node.js）**：
    ```js
    const { mathjax } = require('mathjax-full/js/mathjax.js');
    const { TeX } = require('mathjax-full/js/input/tex.js');
    const { SVG } = require('mathjax-full/js/output/svg.js');
    const { liteAdaptor } = require('mathjax-full/js/adaptors/liteAdaptor.js');
    const { RegisterHTMLHandler } = require('mathjax-full/js/handlers/html.js');
    const { AllPackages } = require('mathjax-full/js/input/tex/AllPackages.js');
    const { Resvg } = require('@resvg/resvg-js');

    const adaptor = liteAdaptor();
    RegisterHTMLHandler(adaptor);
    const html = mathjax.document('', {
      InputJax: new TeX({ packages: AllPackages }),
      OutputJax: new SVG({ fontCache: 'none' }),
    });

    function renderEqPng(latex, colorHex = '#1A1A1A') {
      let svg = adaptor.innerHTML(html.convert(latex, { display: true }))
        .replace(/currentColor/g, colorHex);
      const [x, y, w, h] = svg.match(/viewBox="([^"]+)"/)[1].split(/\s+/).map(Number);
      const pad = 120, scale = 0.085;
      const pxW = Math.max(40, Math.round((w + 2 * pad) * scale));
      const pxH = Math.max(40, Math.round((h + 2 * pad) * scale));
      svg = svg
        .replace(/viewBox="[^"]+"/, `viewBox="${x - pad} ${y - pad} ${w + 2 * pad} ${h + 2 * pad}"`)
        .replace(/width="[^"]+"/, `width="${pxW}"`)
        .replace(/height="[^"]+"/, `height="${pxH}"`)
        .replace(/style="[^"]*"/, '');
      return new Resvg(svg, { fitTo: { mode: 'width', value: pxW * 2 } }).render().asPng();
    }
    ```
- **行内简单符号（原生 DrawingML 兜底）**：正文句中的简单变量/上下标（如 $O(S^2)$、$T_{\text{comm}}(t)$、$S^*$）直接使用普通 `<a:r>` 文本 + `Cambria Math` 斜体 + 原生 OOXML 真上标（`baseline="30000"`）/ 真下标（`baseline="-25000"`），保持与正文行高自然对齐且可直接编辑。

---

## 模式二：LaTeX Beamer（重公式 / Overleaf 学术汇报）
- **视觉体系**：忠实延续原版 SHTU-Beamer 经典上科大红（`#A60003` / `rgb(0.651, 0, 0.011)`）辨识度，采用**简洁两级结构 + 三阶质感红页脚**：顶部单行深红横向一级章节导航（无圆点、无多余分割线，封面页顶栏留白无字）→ 正文白底深红单行帧标题；正底部以**上科大招牌红 `#A60003` 居中**，左右两侧分别衔接更深/更亮一阶的纯正红（左 `#820002` 作者｜中 `#A60003` 短标题｜右 `#BA1C20` 学校与页码），白字清晰收口；封面/章节/致谢红框保留原版经典投影（`shadow=true`），正文卡片保持扁平清爽（`shadow=false`）。
- **封面与校徽策略**：封面沿用原版 SHTU-Beamer 经典圆角深红标题框与居中信息主体（无校徽，保持上下重心稳重）；目录页保留原版清爽风格并支持展示子章节；正文默认不叠加右下角悬浮校徽，绝不与右栏内容冲突（如确需显示可调 `\enableContentLogo`）。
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
1. **一页一观点，单行干净标题，严控文字密度**：
   - **一律使用单行精准标题**：写 `\begin{frame}{策略 1：P-Replay — 零常态开销的三级流水线边界重放}`，**禁止**在主标题下方再挂一行说明书式副标题（`\begin{frame}{主标题}{副标题}`），保持顶部干净利落。
   - 单页 `itemize` 要点控制在 **3–6 条**（`audit` 超过 6 条即预警），每条尽量 ≤ 2 行，提炼关键词加粗（`\textbf{...}`）。
   - 单页可见总字符数控制在 **≤ 360 字符**，底部始终留出充裕呼吸感，绝不撞底页脚。
   - **避免孤字断行**：短标题或卡片标题如在栏宽下折行成孤零零的 1–2 个字，必须精简标题措辞或手动换行平衡。
2. **单页最多 1 个高亮 `block`（严禁双灰框堆砌）**：
   - `block` / `alertblock` / `exampleblock` 一页最多只允许出现 **1 个**（仅用于最核心的定理、公式或警示结论），其余要点直接写在干净白底上。
   - **绝对禁止**把架构/算法/原理页做成“左右两个塞满纯文字的大灰框”！
3. **架构与原理页“图优先”（首选原生 TikZ，严守绘图四铁律）**：
   - 流水线、时序/甘特图、配对拓扑、系统架构等示意图，**第一优先用原生 LaTeX `TikZ` 绘制**（矢量锐利、直接复用 `shanghaitech` 配色、零外部转换风险，参见 [slide-patterns.md](./references/slide-patterns.md)），右侧配 3 条极简短句。
   - **TikZ 绘图五条硬禁令（杜绝白字隐身、文字穿框、标签撞框、纵向溢出）**：
     1. **严禁“手画固定框再叠字”**：永远把文字直接写在带 `draw` / `fill` 的 `\node[inner xsep=8pt, inner ysep=5pt, align=center]` 内，让 TikZ **按文字自然撑开边框**；绝不写过窄的 `minimum width` 或独立的 `\draw rectangle` 去套长文字。
     2. **宽度与高度双重缩放防溢出**：普通宽图用 `\resizebox{\linewidth}{!}{...}` 等比缩放；**多层纵向/树状/决策流 TikZ 图必须加高度上限约束**（例如 `\resizebox{!}{0.54\textheight}{...}` 或 `adjustbox` 的 `max width=\linewidth, max height=0.56\textheight`），确保编译日志 **0 `Overfull \vbox` 且 0 `Overfull \hbox`**。
     3. **折线（`|-` / `-|`）标签严禁骑线挡箭头**：禁止在水平段长度 `< 2.0cm` 的 `|-` / `-|` 折线上使用 `midway` / `pos=0.7` + `fill=white` 骑线放中文标签（极易盖住菱形顶点和箭头）；分支标签限 **2–6 字**，优先用 `above` / `below` / `left` / `right` 放到线段**外侧**，长标签放到竖直段外侧（如 `pos=0.28, left=4pt`），节点间距 `>= 1.0cm`。
     4. **深色块配白字必须单节点全包裹**：凡 `text=white` 节点，必须确保该节点的 `fill` 背景完整包住全部文字（含中英文及公式）。
     5. **SVG/PDF 转 PNG 强制 8-bit（防 XeLaTeX/xdvipdfmx 静默白图）**：ImageMagick Q16 默认输出 16-bit PNG，在 `xelatex` / `tectonic` 下不报错但渲染为全白！SVG 根节点**必须写死像素 `width` 与 `height` 及 `viewBox`**（严禁 `width="100%"`），且转换命令**必须强制 8-bit**：
        ```bash
        convert input.svg -depth 8 -background white -alpha remove PNG24:output.png
        ```
        *（`audit` 会自动读取 PNG IHDR 第 24 字节，发现 16-bit PNG 直接以 `PNG_16BIT_XDVIPDFMX` 报错拦截。）*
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
   - 本机装有 `latexmk` / `xelatex` / `tectonic` 时自动编译出 `main.pdf`，并在安装了 `pdftoppm` 时同步渲染 `preview/slide-*.png`。
   - 若本机无 TeX 环境，上传整个目录至 **Overleaf**，在 **Menu → Compiler** 中选择 **`XeLaTeX`** 编译。

3. **交付前强制全量视觉自检门禁（Visual QA Gate — 严禁跳过、严禁只抽查！）**：
   只要本地编译生成了 `main.pdf` / `preview/slide-*.png`（或生成了任何外部 PNG 图表），**在向用户交付前，Agent 必须逐页调用读图/视觉工具检查全部 `preview/slide-*.png`**（含封面、所有含图页、最后一页致谢页），逐项核对以下 **6 条零容忍底线**；**发现任意 1 项缺陷必须立刻修复 → 重新编译 → 重新看图确认，直到全量清零才允许交付**：
   - [ ] **外部插图非空白且图例清晰可读**：所有外部 PNG/PDF 与 TikZ 图均正常渲染、清晰锐利，无 16-bit PNG 或 SVG 百分比导致的纯白空图。
   - [ ] **无文字溢出框外 / 白字隐身**：所有彩色块、圆角框、菱形框完整包住内部文字，绝无白字冲到白底被吃掉或文字穿出边框。
   - [ ] **所有 TikZ 箭头尖端 100% 完整可见**：无任何标签、白底框压线、压箭头或压菱形/矩形节点。
   - [ ] **底部留白安全且 0 Overfull**：`build` 返回 `overfull_count == 0`（无 `Overfull \vbox` / `Overfull \hbox`），正文/公式与底栏三阶红页脚之间留有明确安全间距。
   - [ ] **章节编号与尾页完全正确**：第一章过渡页及目录编号从 1 开始无偏移，致谢页无多余 `[` / `]` 或意外空白页。
   - [ ] **无红底红字隐身与孤字断行**：顶栏横向章节文字与底栏白字清晰可读，单行主标题无 1–2 字尴尬孤字断行。

---

## `shanghaitech.sty` 常用宏速查

| 宏命令 | 说明 |
| :--- | :--- |
| `\setTitle[短标题]{完整标题}` | 设置封面主标题与底部页脚短标题 |
| `\setSubtitle{副标题}` | 设置封面副标题 |
| `\setAuthorName{姓名}` / `\setAuthorEmail{邮箱}` | 设置作者与邮箱（自动排版到封面与左下角页脚） |
| `\setInstituteName{机构名}` | 设置机构/学院名（默认 `ShanghaiTech University`，兼容 `\setInstitudeName`） |
| `\setDate{日期}` | 设置封面日期（默认 `\today`） |
| `\enableContentLogo` / `\setLogoHeight{高度}` | 可选开启正文页右下角校徽（默认关闭；开启后默认 `0.8cm`） |
| `\disableSectionFrames` | 关闭 `\AtBeginSection` 自动章节过渡页 |
| `\makeTitlePage[目录标题]` | 生成经典 SHTU 封面页（无校徽）+ 含子章节目录页（默认 `Overview`） |
| `\makeThankYouPage[主标语][副标语]` | 生成经典上科大红圆角致谢页 |
