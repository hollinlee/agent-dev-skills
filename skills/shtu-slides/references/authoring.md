# 从原始材料生成 PowerPoint 正文

使用 [PPTX 母版与示例](../assets/shtu-template.pptx) 时，将示例的研究内容、图表和署名替换为本次材料。也可直接用 `pages` 为同一章生成多张正文页。

## 搭建框架

从仓库根目录运行。独立安装时替换脚本路径，并将下文的 `skill` 指向技能目录。`init` 生成封面和每节一张可编辑正文页，`--toc` 增加目录，按章节传入 `--topic` 可生成两级目录。正式报告用下方的 `pages` 写入内容。

```bash
python3 skills/shtu-slides/scripts/shtu_pptx.py init talk.pptx \
  --title "单核作业调度" --short-title "作业调度" \
  --sections "作业与指标,调度策略,结果比较" \
  --topic "队列 · 到达时刻" --topic "先来先服务 · 时间片轮转" --topic "响应时间 · 周转时间"
python3 skills/shtu-slides/scripts/shtu_pptx.py audit talk.pptx
```

## 有自制图件时

以下示例使用技能包里的素材演示接口。无图试做时跳过示例素材，直接使用自己计算后导出的文件。`Figure` 的 PNG 参数为本次绘图的回退图。

```python
from pathlib import Path
import sys

skill = Path("skills/shtu-slides")
sys.path.insert(0, str(skill / "scripts"))
from shtu_pptx import Page, Figure, comparison_table, create_shtu_pptx, figure_notes

art = skill / "assets/figures"
def plot(stem, description):
    return Figure(art / (stem + ".png"), description, art / (stem + ".svg"))

pages = [
    Page("单核调度模型", 0, 6, (plot("model", "三个作业的需求与就绪队列"),),
         content_xml=figure_notes("作业与队列", [
             ("初始状态  ", "A、B、C 同时到达，按字母顺序入队。"),
             ("处理器  ", "同一时刻只运行一个作业。"),
         ])),
    Page("作业执行时序", 0, 9, (
        "时间片为 1 ms，不计上下文切换开销。",
        plot("timeline", "同一时间轴上三种算法的调度轨迹"),
        "轮转时 B 在 1 ms 首次运行，到 5 ms 完成。",
    )),
    Page("作业 B 的响应与周转", 1, 7, (None, "到达时刻为 0，单位为 ms。"),
         content_xml=comparison_table(
             ["策略", "首次运行", "完成"],
             [["先来先服务", "6", "8"], ["短作业优先", "1", "3"], ["时间片轮转", "1", "5"]],
             [2, 1, 1])),
]
create_shtu_pptx(Path("talk.pptx"), title="单核作业调度",
                 sections=["模型与调度", "时延比较"],
                 topics=["处理器与队列 · 运行时序", "响应时间 · 周转时间"], pages=pages)
```

`Page(标题, 章节索引, 版式号, 内容位置)` 的章节从 0 开始，无高亮用 `None`。`topics` 与章节一一对应，省略时用 `toc=True` 可生成单层目录。目录分页后，图片仍跟随所属正文页。

- 版式 3、10 只传标题和章节索引，分别用于章节过渡与致谢。
- 版式 4、8 传 `(正文或图,)`，版式 5 传 `(左栏, 右栏)`。普通位置用字符串、分段字符串元组或 `Figure`，留空用 `None`。
- 版式 6 的左图配右栏说明。`figure_notes` 用红方块标并列项。版式 7 的 `comparison_table` 接收表头、各行文本和列宽比例，内容多时主动拆表。
- 版式 9 的条件和结果可分别省掉。用 `(None, 图, None)` 仍会预留两端空间。只需一幅主图时用版式 8。

`Figure` 按实际槽位等比居中，PNG 与可选的 SVG 共用一个图片对象。插图后检查图中文字在投影尺寸下是否可读。横向时序图适合通栏，接近正方形的图适合图文并列。生成后执行 `audit` 并渲染放映。`embed-png --slide` 按放映顺序从 1 起算，图片越界会停止写入。已有文件中的 `PICTURE_OUTSIDE_SLIDE` 提醒复查裁切，仅覆盖未旋转、未分组且显式标明坐标的图片。布局、遮挡、数值含义仍需看图核对。

## 没有范例、图片与模板时

`scripts/shtu_pptx.py` 可独立生成母版和正文。无图表时直接传正文或原生表格。数据可视化时，把本次的 CSV、绘图脚本和输出放在项目内，不引用 `assets/figures`。未提供汇报人和日期就省略 `author` 与 `date_str`。使用 `pages` 生成的正式稿会留空，`init` 框架仍沿用默认日期。

以下代码单独演示正文引文与书目的关联，不需要示例资源。

```python
from pathlib import Path
import sys

sys.path.insert(0, "skills/shtu-slides/scripts")
from shtu_pptx import Page, create_shtu_pptx

create_shtu_pptx(
    Path("short.pptx"), title="调度指标", sections=["定义"],
    pages=[Page("周转时间", 0, 4, ("周转时间从作业到达算到作业完成[@ostep]。",))],
    references={"ostep": "R. H. Arpaci-Dusseau and A. C. Arpaci-Dusseau. Operating Systems: Three Easy Pieces, ch. 7."},
)
```

`[@key]` 跟在所引事实或名称后面，用于正文、图旁说明、表格单元格或条件句。传给 `references` 的键可以用字母、数字、下划线、点、冒号或连字符。同一键复用原编号，未引用的条目不进书目。脚本按首次出现顺序编号，自动分页并把上标链接到条目起始页。勿将标记写进图片。若需自定义附录与复杂跳转，仍可用 `Page.links`。

`audit` 检查带方括号的数字上标，报告无跳转、编号缺失、条目重复和目标页不匹配。它不校验题录真实性。渲染后检查上标是否拆行，并在交付的 PPTX 和 PDF 中测试链接。

## 公式与跨端兼容

行内变量优先用可编辑文本和 Cambria Math。原生上标用 `baseline="30000"`，下标用 `baseline="-25000"`。`audit` 会拦截 WPS 中有空白风险的 `<a14:m>`。复杂公式可用 [render_eq.js](../scripts/render_eq.js) 由同一份 TeX 生成 SVG 路径和配套透明 PNG，需 `mathjax-full` 与 `@resvg/resvg-js`。按实际页码和空白区定位，保留宽高比。

```bash
node skills/shtu-slides/scripts/render_eq.js --latex 'T=t_1-t_0' --out eq.png --svg eq.svg
python3 skills/shtu-slides/scripts/shtu_pptx.py embed-png talk.pptx \
  --slide 4 --png eq.png --svg eq.svg --name "响应时间" --y-cm 10.5 --height-cm 1.8
```

同一命令也能插入科研图。用 `--width-cm` 指定图宽，省略 `--svg` 时只嵌入 PNG。保留可重建的 TeX 及数据源，分别检查矢量图和回退图在目标软件中的效果。

## 重建单核调度范例

`assets/figures/schedules.json` 中每个字母代表该作业获得 CPU 的 1 ms。第 3 页把定量需求与队列示意分成两幅子图。第 4 页公式源为 `equations.json`，下方标出同一作业的三个事件。第 5 页仅用一张可编辑表格比较调度规则。第 6 页把三种策略放在同一时间轴，标出作业 B 的首次运行和完成时刻。第 7 页按 1 至 6 ms 的时间片重新模拟。第 8 页分面点图区分逐作业结果和均值。第 11 页为可复制的代码片段。

下列命令从技能根目录执行。重绘图表需要 Matplotlib 3.10 和中文字体（如思源黑体），重绘公式需要 Node 依赖 `mathjax-full@3`、`@resvg/resvg-js`。

```bash
python3 scripts/plot_schedule.py
(cd assets/figures && node ../../scripts/render_eq.js --batch equations.json)
python3 scripts/shtu_pptx.py example sample.pptx
python3 scripts/shtu_pptx.py audit sample.pptx
```

算例自行设定。调度术语可对照 [OSTEP 第 7 章](https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-sched.pdf)、[Operating System Concepts 第 10 版](https://www.os-book.com/OS10/)、[UIC 的 CPU 调度讲义](https://www.cs.uic.edu/~jbell/CourseNotes/OperatingSystems/5_CPU_Scheduling.html)和 [Berkeley CS 162 第 10 讲](https://people.eecs.berkeley.edu/~kubitron/courses/cs162-F07/Lectures/lec10-scheduling.pdf)。制作其他汇报时按当前资料重新核对。
