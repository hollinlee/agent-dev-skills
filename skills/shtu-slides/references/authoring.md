# 从原始材料生成 PowerPoint 正文

以下例子在仓库根目录运行。独立安装时把 `skill` 指向该技能目录。改成真实报告时，换成自己的图、数据、选题与分节。`init` 只生成框架。用 `pages` 可以连续写同一章的多张投影片，无需替换模块内部函数。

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
