# 量成品中的关系

已知哪些内容要一同阅读时使用。每个文件只放一个画幅，左上为原点，向右、向下为正。每个框依次填左、上、右、下，统一用该视图的坐标。网页可用 `getBoundingClientRect()`，文本可用 `Range`。Matplotlib 的 `get_window_extent()` 需在 draw 后读取并按画布高度翻转纵坐标。PDF 可用 PyMuPDF 的 `page.get_text("blocks")` 和 `page.get_image_info()`。查看结果并排除透明留白、装饰和无关子项。

例如下面的公式下方紧跟说明，再下方才是另一个主题。容差依据本次画幅选定。

```json
{
  "boxes": {
    "equation": [60, 100, 360, 146],
    "meaning": [40, 154, 380, 202],
    "next": [41, 230, 380, 260]
  },
  "checks": [
    ["group-y", 6, "equation", "meaning", "next"],
    ["left", 2, "meaning", "next"],
    ["separate", 0, "equation", "meaning"]
  ]
}
```

在技能目录运行 `python3 scripts/check_layout.py view.json`。输出每项的实际值。退出码 0 表示声明的关系满足，1 表示有偏差，2 表示输入无效。

- `left/right/top/bottom` 比较一组边缘的最大偏差。数字可以检查右缘，标题与正文通常检查左缘。
- `group-x/group-y` 按从左到右或从上到下提供三个对象，前两项为一组。组内距离须非负且比组外小，第二个参数是差值的下限。
- `gaps-x/gaps-y` 检查同级对象的连续间隙是否非负，最大差值是否在给定容差内。
- `separate` 检查两个对象是否相交。两轴交叠都超过容差才报偏差。刻意叠放、父子容器和标注与底图不适用。

成品中只测提问所需的关系。箭头指向、阅读方向、文本歧义与信号完整性仍需目检。不要为通过检查删除有效内容或放宽容差。
