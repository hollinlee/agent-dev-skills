# 上科大 Beamer 制作与检查

从仓库根目录运行，独立安装时替换脚本路径。按需查阅 [TikZ、公式、表格、代码与文献页示例](slide-patterns.md)。

脚本复制 `shanghaitech.sty`、校徽和 Makefile，并生成 `main.tex`。默认中文宽屏，英文用 `--lang en`，老投影仪可用 `--aspect 43`。制作提示只留在 TeX 注释里。短稿默认关闭章节过渡，长稿可用 `\enableSectionFrames`，需要目录时用 `\makeTitlePage[目录]` 替换单独的封面帧。

```bash
python3 skills/shtu-slides/scripts/shtu_slides.py init talk \
  --title "单核作业调度" --short-title "作业调度" --aspect 169 --lang zh
```

- 用简短的主题名作为帧标题，正文按需使用 `itemize`。一张图已经说明问题时，无需再凑要点。`audit` 默认在超过 6 项、360 字符或 1 个高亮块时提示检查密度。
- TikZ 的文字放在节点内，留足内边距。控制图的最大宽度和高度，箭头与标签错开，检查深色节点是否包住全部白字。外部图片设 `width=\linewidth,height=0.68\textheight,keepaspectratio`，表格优先用 `booktabs`。
- 使用 `lstlisting`、`verbatim` 或 `minted` 的帧加 `[fragile]`。SVG 明确指定像素宽高与 `viewBox`。若转 PNG，导出 8-bit，避免 XeLaTeX 空图。脚本会拦截 16-bit PNG。

## 编译与预览

```bash
python3 skills/shtu-slides/scripts/shtu_slides.py audit talk/main.tex
python3 skills/shtu-slides/scripts/shtu_slides.py build talk/main.tex --preview-png
```

先处理审计错误并复核警告。编译后核对 `overfull_count`，查看溢出的页面。编译需 `latexmk`、`xelatex` 或 `tectonic`，预览需 `pdftoppm`。自定义 `SHTU_TEX_BIN` 需支持所选引擎的输出目录选项。编译成功且 PDF 结构检查通过后才替换旧文件。PDF 与 PNG 分开发布，只查看本轮返回的 `preview_pngs`。缺依赖时交付工程并注明未验证项。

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
