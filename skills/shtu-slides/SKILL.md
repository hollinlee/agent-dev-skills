---
name: shtu-slides
description: >-
  用上海科技大学（上科大）模板制作组会、开题或答辩幻灯片，支持十套 PPTX 版式和 LaTeX Beamer。
  Create or audit ShanghaiTech University (SHTU) research presentations in PowerPoint, Keynote, WPS or LaTeX Beamer.
---

# 上科大学术汇报

制作新稿或改稿先读[研究汇报的版式与文字](references/orbit-style.md)。默认沿用上科大参考稿的标题取舍、图文关系与 [SHTU-Beamer](https://github.com/piaozhx/SHTU-Beamer) 校色。用户本次材料和要求优先。仅在明确要求对照历史版本时查[OrbitRecover 标题演变与页码](references/orbit-comparison.md)。独立试做只给通用文字、工具和原始材料。若要求无图无参考稿，排除范例、图片、历史版本对照和含图附件，直接从数据绘制，交稿后再评审。

排版或视觉复核时读取同级[视觉设计基础](../design-foundations/SKILL.md)的幻灯片说明。用实际投影尺寸检查主图、式子与解释的归属。用户指定每篇论文一页时，优先采用原图和原式，把题名、作者与发表信息合在标题栏，正文保留机制。只展开正文中确有疑问的术语或公式，用其自身作跳转入口。补充页标题直写主题，返回图标指向原页，避免页角文字菜单。单独安装时沿用本技能的版式说明。

## 动笔前

- 先看汇报场合、时长和现有图表。署名、单位、日期按用户和材料确认。任务代号、智能体名字和原论文作者都不能代替汇报人。缺少的个人信息留空。列出听众需要弄清的问题，给每个问题配一张图、一组数据、一个推导或一段明确的事实。提纲和制作理由留在工作记录里。
- 用课题自身的问题开场。观测研究先交代观测对象与比较单位，从分布、分组或反例提出解释。工程研究可用一个具体场景说明代价，再让同一对象贯穿方法、推导和实验。短组会可以直接讲一次异常及其证据。论文精读按理解方法所需的前置知识展开。开题再补假设、可行性与计划。按材料决定是否需要目录、过渡、综述、总结和附录。
- **标题告诉听众这页讲什么。** 优先采用简短的名词短语，如“单核调度模型”“故障触发与接管”。不设悬念，不用问句引出答案，不把主题句、步骤清单或实验结论塞进标题。模型名、场景、指标等只在区分相邻页时保留。结论放在图注或正文，补充图上看不出的条件、例外或比较依据。区分假设、推导、实测与计划，不补造文献、数值或研究成果。
- 先放大主图或表格，再安排文字。白底、深色正文、左对齐红标题，保留上科大章节栏与页脚。避免网页式卡片阵列、指标磁贴、胶囊标签和装饰性编号。仅在有额外信息时用题下引句或页底注释。
- 多个章节各含子题时优先做两级目录。目录用红方块章名和橙三角子题。条件句用白底浅灰细框，结论可用淡红底细框。并列项统一句式和基线，流程箭头只表示确有的先后或依赖。引用用红色数字上标，文献按首次引用顺序编号，常规字号单栏能放下就用单栏。书目密集时按实际换行和投影可读性考虑小幅缩字、双栏或分页。
- 连看整套缩略图，逐页说明要展示的关系。表格适合查值和逐项对照，过程用时序图，取舍可用散点图，参数变化用曲线。示范模板要展示多种可复用的操作，真实报告中同一组对照实验应保持一致的版式。
- 科研图按 `figure-designer` 的论文插图标准复核。绘制系统、流程或时序图前读[无参考图的设计与制图](references/system-figures.md)。系统概念图可用生图模型，默认从研究材料编写纯文字提示，逐项核对拓扑。框图按真实资源归属分层，时序图按事件时间标差值，数据图与公式用可复现的代码。保留图源、提示词和绘图脚本。
- **每页写到证据完整为止。** 图表已给起止事件时，不在表下再列未计时项。影响判断的条件直接写在指标名、表头或相关行。删去重复的前提、自我辩解和泛泛的范围声明，不给每页补一句总结。复现实验所需的其余细节放在来源记录。
- 讲稿、跳转说明、排版提示和给用户的解释都不进投影片。稿件交付前按下方检查表逐页复核。回复以文件和仍需确认的事实为主。

## PowerPoint

[内置范例](assets/shtu-template.pptx) 用一个调度算例展示系统示意、公式与事件标注、策略对比表、共享时间轴、参数曲线、分面点图、单栏文献和代码附录。即使没有范例和图片，也可用 [Page 与 Figure 制作示例](references/authoring.md) 传入正文页，自动保留封面、目录、章节高亮和页码。用外部数据时，在首次使用处注明来源。正文中用 `[@key]` 配合 `references` 生成上标和可跳转书目。只搭框架时使用 `init`，默认生成封面和每节一张可编辑正文页。`--toc` 增加目录，按章依次传入 `--topic` 会自动生成两级目录。未提供的作者、邮箱和副标题留空。章节名用短语，具体页标题在填充材料时改写。只有框架的文件不能作为完成稿交付。

```bash
python3 skills/shtu-slides/scripts/shtu_pptx.py init talk.pptx \
  --title "单核作业调度" --short-title "作业调度" \
  --sections "作业与指标,调度策略,结果比较" \
  --topic "队列 · 到达时刻" --topic "先来先服务 · 时间片轮转" --topic "响应时间 · 周转时间"
python3 skills/shtu-slides/scripts/shtu_pptx.py audit talk.pptx
```

十套版式包括封面、目录、章节过渡、正文单栏、正文双栏、主图与条件、对比表、通栏流程图、时序与结果、致谢。按材料增删页，沿用母版和可编辑占位符。新增或调整页面后核对当前章节、高亮和页码。`example sample.pptx` 可重建内置范例；不要把算例、个人信息或参考稿的研究内容带入用户文件。

### 公式与跨端兼容

行内变量优先用可编辑文本和 Cambria Math。原生上标用 `baseline="30000"`，下标用 `baseline="-25000"`。`audit` 会拦截 WPS 中有空白风险的 `<a14:m>`。复杂公式可用 [render_eq.js](scripts/render_eq.js) 由同一份 TeX 生成 SVG 路径和配套透明 PNG，需 `mathjax-full` 与 `@resvg/resvg-js`。按实际页码和空白区定位，保留宽高比。

```bash
node skills/shtu-slides/scripts/render_eq.js --latex 'T=t_1-t_0' --out eq.png --svg eq.svg
python3 skills/shtu-slides/scripts/shtu_pptx.py embed-png talk.pptx \
  --slide 4 --png eq.png --svg eq.svg --name "响应时间" --y-cm 10.5 --height-cm 1.8
```

同一命令也能插入科研图。用 `--width-cm` 指定图宽，省略 `--svg` 时只嵌入 PNG。保留可重建的 TeX 及数据源，分别检查矢量图和回退图在目标软件中的效果。

## LaTeX Beamer

[版式示例](references/slide-patterns.md) 包含 TikZ、图文、公式、三线表、代码与文献页。脚本复制 `shanghaitech.sty`、校徽和 Makefile，并生成 `main.tex`。默认中文宽屏，英文用 `--lang en`，老投影仪可用 `--aspect 43`。制作提示只留在 TeX 注释里。短稿默认关闭章节过渡，长稿可用 `\enableSectionFrames`，需要目录时用 `\makeTitlePage[目录]` 替换单独的封面帧。

```bash
python3 skills/shtu-slides/scripts/shtu_slides.py init talk \
  --title "单核作业调度" --short-title "作业调度" --aspect 169 --lang zh
```

- 用简短的主题名作为帧标题，正文按需使用 `itemize`。一张图已经说明问题时，无需再凑要点。`audit` 默认在超过 6 项、360 字符或 1 个高亮块时提示检查密度。
- TikZ 的文字放在节点内，留足内边距。控制图的最大宽度和高度，箭头与标签错开，检查深色节点是否包住全部白字。外部图片设 `width=\linewidth,height=0.68\textheight,keepaspectratio`，表格优先用 `booktabs`。
- 使用 `lstlisting`、`verbatim` 或 `minted` 的帧加 `[fragile]`。SVG 明确指定像素宽高与 `viewBox`。若转 PNG，导出 8-bit，避免 XeLaTeX 空图。脚本会拦截 16-bit PNG。

### 编译与预览

```bash
python3 skills/shtu-slides/scripts/shtu_slides.py audit talk/main.tex
python3 skills/shtu-slides/scripts/shtu_slides.py build talk/main.tex --preview-png
```

先处理审计错误并复核警告。编译需 `latexmk`、`xelatex` 或 `tectonic`，预览需 `pdftoppm`。自定义 `SHTU_TEX_BIN` 需支持所选引擎的输出目录选项。编译成功且 PDF 结构检查通过后才替换旧文件。PDF 与 PNG 分开发布，只查看本轮返回的 `preview_pngs`。缺依赖时交付工程并注明未验证项。

## 两种格式的交付检查

1. 完成修改后重新运行对应的 `audit`。PPTX 另用可用的放映或导出工具渲染。逐页查看本轮产物，检查中文缺字、孤字、遮挡、白图、箭头、表格单位、页脚和章节导航。Beamer 同时核对 `overfull_count`。修复后重渲染复查。
2. 核对每处数字、比较条件和引用。抽一组核心结果从原始记录反算，核对纳入条件、分组、分母及单位。遮住结论，检查主图能否让听众找出差异来自哪些样本、条件或事件。确认正文与附录能往返，图源可追溯。另交 PDF 时复查表格链接，部分转换器会把内部跳转写成文件链接。没有可核对的数据就收窄表述。不能核验的内容另行说明。
3. 单独读一遍页标题，应能看出议题和顺序。把解释性长句、反问和结果从标题移出。再连看相邻页，删掉换一个课题也能用的评价和所有制作指令。若连续多页全是“引句＋通栏图表＋脚注”，检查有无被挤到脚注的关键证据，按需改用图旁并列说明、公式对照或分阶段图。对照实验保留一致的版式。正文页只剩标题时，补材料或删页。若用户要的是空白模板，则保留可编辑位置。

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
