---
name: shtu-slides
description: >-
  上海科技大学（ShanghaiTech University）学术演示文稿制作技能：基于 SHTU-Beamer（CambridgeUS + 上科大深红 #A60003
  + 内置校徽与现代化 shanghaitech.sty）生成 16:9 / 4:3、中英文兼容的 LaTeX Beamer 幻灯片，提供零依赖 Python 脚手架
  init、静态体检 audit（拦截缺 fragile、断图、未闭合 frame、页面拥挤与占位词）及 XeLaTeX / Overleaf 编译交付流程。
  凡需要制作上海科技大学风格学术汇报、组会报告、开题/中期/毕业答辩或课程展示 Slides 时调用。
---

# `shtu-slides` —— 上海科技大学 LaTeX Beamer 学术幻灯片技能

本技能演进自 [piaozhx/SHTU-Beamer](https://github.com/piaozhx/SHTU-Beamer)，保留其经典视觉规范并针对现代 TeX Live / Overleaf 做了全面升级：
- **视觉体系**：`CambridgeUS` 布局 + 上科大深红主色 `shanghaitech`（`#A60003` / `rgb(0.651, 0, 0.011)`）+ 浅灰 `slightgray`（`#ECECEC`）
- **结构要素**：无导航符号、顶部双色章节/小节进度条、底部三段式页脚（作者邮箱 / 短标题 / 机构与页码）、封面页隐藏校徽 + 正文页右下角显示上科大校徽（`img/logo.png`）、居中圆角阴影标题框与章节过渡页
- **现代增强**：原生支持 `16:9` 宽屏（默认）与经典 `4:3`；用现代 `\usepackage[UTF8]{ctex}` 替代已废弃的 `ctexcap`；解耦标题/作者/日期宏（兼容上游 `\setInstitudeName`）；内置 `alertblock`、`exampleblock`、`booktabs` 与 `\makeThankYouPage`

> 编写具体内容页前，建议先查阅 [slide-patterns.md](./references/slide-patterns.md) 中的标准版式配方（双栏图文、定理公式、三线表、代码 `[fragile]`、实验对比与致谢页）。

---

## 标准制作流程

### 第一步：对齐汇报元信息与结构大纲
动笔前先与用户确认（或从上下文提取）以下 5 项：
1. **主题与场景**：组会进展 / 论文精读 / 课程展示 / 开题或毕业答辩（决定详略与时长节奏）
2. **元信息**：完整标题、页脚短标题（建议 ≤ 18 字防溢出）、可选副标题、作者姓名、邮箱（如 `xxx@shanghaitech.edu.cn`）、学院/机构名（默认 `ShanghaiTech University`）
3. **版式选项**：画幅比例（默认 `169` 即 16:9；投影仪老旧时可选 `43`）、语言（默认 `zh` 启用 `ctex`；全英文汇报选 `en`）
4. **页数预算**：每页约讲 1–1.5 分钟；10 分钟报告控制在 8–12 页内容页，避免塞爆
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

### 第三步：编写高质量内容页（`main.tex`）
严格遵守以下**学术幻灯片排版铁律**：
1. **一页一核心观点**：`frametitle` 写清本页结论或主题，避免泛泛的“方法介绍 (1)/(2)/(3)”；善用可选副标题 `\begin{frame}{主标题}{副标题}` 补充层次。
2. **严控信息密度，杜绝大段散文**：
   - 单页 `itemize` 要点控制在 **3–6 条**（硬上限 8 条），每条尽量 ≤ 2 行，提炼关键词加粗（`\textbf{...}`）。
   - 若单页内容超过 1 屏，立即拆分为两页或改用 `columns` 左右双栏（左图右文 / 左结论右公式）。
3. **代码与特殊环境必加 `[fragile]`**：凡帧内包含 `lstlisting`、`verbatim`、`minted` 时，必须写 `\begin{frame}[fragile]{标题}`，否则 Beamer 编译必报神秘错误。
4. **图表与表格防溢出**：
   - 图片统一限制尺寸（如 `width=0.9\linewidth, height=0.68\textheight, keepaspectratio`），避免遮挡右下角上科大校徽。
   - 表格一律使用 `booktabs` 三线表（`\toprule` / `\midrule` / `\bottomrule`），禁止竖线与过宽列；必要时外包 `\resizebox{\linewidth}{!}{...}`。
5. **章节节律清晰**：默认 `\AtBeginSection[]` 会自动插入上科大红圆角章节过渡页；若为 ≤ 6 页的超短汇报，可在导言区调用 `\disableSectionFrames` 关闭过渡页以保持紧凑。
6. **善用 `shanghaitech.sty` 内置宏**：
   - `\makeTitlePage[目录]`（或 `\makeTitlePage[Overview]`）：自动生成无校徽封面 + 带校徽目录页
   - `\begin{block}{...}` / `\begin{alertblock}{...}` / `\begin{exampleblock}{...}`：分别用于核心定义/定理、关键警示/痛点、示例/实验亮点
   - `\makeThankYouPage[感谢聆听][欢迎各位老师同学批评指正]`：生成风格统一的致谢尾页

### 第四步：静态体检（`audit`）与编译交付（`build`）
**每次修改完 `.tex` 后，必须先跑静态体检**：

```bash
python3 skills/shtu-slides/scripts/shtu_slides.py audit <输出目录>/main.tex
```
- 检查 JSON 返回中的 `error_count`（必须为 `0`）：自动拦截缺失 `shanghaitech.sty`、断图路径、未闭合 `frame`、代码块漏写 `[fragile]` 等高频编译错误。
- 检查 `warning_count`：清理残留占位词（`TODO`/`TBD`）、废弃 `ctexcap` 及拥挤页面（`OVERCROWDED_FRAME` / `LONG_FRAME`）。

**本地编译 PDF**：
```bash
python3 skills/shtu-slides/scripts/shtu_slides.py build <输出目录>/main.tex
```
- 本机装有 `latexmk` 或 `xelatex` 时，脚本自动执行双遍编译（确保目录与总页码准确）并输出 `main.pdf`。
- 若当前环境未安装 TeX 发行版，脚本会返回清晰提示：直接将整个目录打包上传至 **Overleaf**，在左上角 **Menu → Compiler** 中选择 **`XeLaTeX`** 即可一键编译出片。

---

## `shanghaitech.sty` 常用宏速查

| 宏命令 | 说明 |
| :--- | :--- |
| `\setTitle[短标题]{完整标题}` | 设置封面主标题与底部页脚短标题 |
| `\setSubtitle{副标题}` | 设置封面副标题 |
| `\setAuthorName{姓名}` / `\setAuthorEmail{邮箱}` | 设置作者与邮箱（自动排版到封面与左下角页脚） |
| `\setInstituteName{机构名}` | 设置机构/学院名（默认 `ShanghaiTech University`，兼容 `\setInstitudeName`） |
| `\setDate{日期}` | 设置封面日期（默认 `\today`） |
| `\setLogoPath{路径}` / `\setLogoHeight{高度}` | 调整校徽路径（默认 `img/logo.png`）与尺寸（默认 `1.2cm`） |
| `\disableSectionFrames` | 关闭 `\AtBeginSection` 自动章节过渡页 |
| `\makeTitlePage[目录标题]` | 生成封面页 + 目录页（默认 `Overview`） |
| `\makeThankYouPage[主标语][副标语]` | 生成居中深红圆角致谢页 |
