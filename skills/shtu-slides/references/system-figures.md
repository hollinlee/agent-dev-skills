# 系统模型、接管流程与时序图

## 没有参考图时

从当前论文、原型或协议提取一张草图，逐项核对后再决定怎么画。草图可以是几行文字。借鉴既有作品时，提取标注层级、线宽和留白，默认不把原图交给生图工具。新建图只传文字提示，不传图片路径或最近对话的图片。

1. **列对象和关系。** 每个对象写唯一编号、角色、所在边界、显示名称。每条边写起点、终点、方向、传递内容、发生阶段。把不允许出现的连线也写清。区分逻辑连接和物理链路。
2. **定画幅和位置。** 先量投影片的图位，再选接近的宽高比。给节点中心分配相对坐标，为左右端点留出外侧标签区。以 5 节点菱形为例，外圈四点可取 (23%,49%)、(50%,20%)、(77%,49%)、(50%,77%)，中心 (50%,49%)。链、树、分区拓扑按实际关系另排。小型设备图符可从图宽的 7%–10% 起试，识别设备只需一两个结构特征。
3. **定线条与文字。** 同类设备统一视角、轮廓和尺度。主数据流用实线实心箭头，反馈用虚线，待命关系用细点线。颜色只辅助线型。主标签和次标签相邻，文字水平，斜边标注放在边外。场景信息只保留识别运行环境所需的一处轮廓，通常不超过画面一成。
4. **选生产方式。** 实体设备和运行场景有助于解释拓扑时，可用生图模型按纯文字生成完整概念示意图。标注很多、要求逐字可改、涉及复杂分支或生成结果不可靠时，用矢量工具精排。框图与流程图用 SVG、TikZ 或 draw.io 等；时序长度、实验坐标、公式和实测数字由代码绘制。按原始数据核对图中所有数值。

### 纯文字提示词骨架

把尖括号内容全部换成当前课题的事实，删掉不需要的句子。先描述系统关系，最后交代视觉细节。只写“顶刊风格”无法指定信息密度和技术细节。

```text
Draw a single publication-ready system model diagram for a <field> paper.
The reader must be able to trace <specific path or decision> at column width.
White canvas, <ratio>, no title or page furniture. Use a <W> × <H> coordinate grid.

Place exactly <N> nodes. For each, specify:
<ID> at <x,y>, <width>, <structural features>, label "<exact name>" at <anchor>,
second line "<exact detail>". Use the same small axonometric engineering glyph
for identical hardware. Flat muted fills, fine dark outlines, consistent scale.

Draw ONLY these edges:
<source → destination | payload | direction | line style | label position>
<other allowed edges>
No link between <pairs that could be mistaken as connected>.
Terminate each arrow at the target boundary. Interrupt a dotted line behind text.
Reserve solid arrowheads for actual transfers. Preserve direction in grayscale.

Use <color and stroke width> for <role>, <different line style> for <role>.
Horizontal sans-serif labels, dark bold names, smaller regular details.
Keep labels clear of icons, line crossings and arrowheads. No extra text.
Place <one context cue, if needed> only along <edge> within <fraction> of the canvas.
Keep the remaining ground blank. No atmosphere, decorative scenery, shadows or badges.
```

例如双路采集系统中，写出“探头 A、B 各自到采集器，采集器单向到存储端，A 与 B 不互连”。若仅要求“用箭头连起两个探头、采集器和存储端”，生成图容易把两条并发输入串起来。

### 收图验收

- 将输出逐项与对象、边和禁连清单比对。检查端点、上下标、层号范围、量纲和缩写。凡出现错箭头、添字或不符合系统的硬件关系，返工或换为矢量绘制。
- 用原图位试排。一个模型的层号只在该模型的示例中使用，模型名放在邻近的小标题里。若主角变成器材外观或背景，先减小图符和场景范围，增大关系和标签的可读面积。
- 保留本次文字提示和原生输出。位图用原始 PNG，禁止套一层 SVG 外壳充作矢量图。按目标期刊的实际尺寸、分辨率和生成图政策另验投稿资格。

## 框图与流程图

框的嵌套表示真实的资源归属。例如设备内可分主机内存与 GPU，GPU 内再分常驻部分和待加载部分。共用一条基线对齐同级节点，细边、极浅底色。保留状态用对勾和文字，丢失状态用虚边、断线与叉。只有在边界有技术意义时才加框。

传输箭头从数据实际所在位置开始，在消费方终止。把输入传输和本地加载画成两条独立路径，在计算侧汇合。恢复后的输出边标新位置，避免看起来像把全部历史重发给下游。若历史流与新请求容易混淆，拆成上下两个阶段，保持节点位置对应。沿任一条箭头能读出谁在什么时候把什么交给谁。

## 逐层时序

先把时序图与同稿的系统框图放在一起。对同一资源，沿用框图的浅底、细描边、深色文字与线宽。把重复的层号设为常规字重，加粗轨道名和关键端点。避免连续铺满高饱和色块、逐格使用粗白字。若尚无配色，加载可用浅琥珀底、传输用蓝线、计算用浅青绿底。已有配色优先。

按原始事件的起止时刻绘制。轨道名放左侧，时间单位放轴端，刻度和网格沿用相邻数据图。短传输在条带旁标就绪时刻，层号写在条带内。共享时间零点和刻度，保持同一组对照的轨道顺序。

用两条细虚线分别定位资源就绪和上一步结束的时刻。提前量用两线间的双向尺寸箭头标出。发生等待时，资源条带保持原色，只在真实等待区间加浅红底、细边和稀疏斜纹，窄段用引线标值。相邻时刻的标签向两侧避让，不为容纳文字放大时间间隙。单次差值、每轮累计、跨轮均值分别计算。若先对时间戳取均值会掩盖部分轮次的等待，选一轮作图，另报汇总。

导出后看整页及局部，特别检查下标缺字、最右端单位被裁、箭头压字和灰度下的短间隙。用确定的字体和下移的小字号排下标，再转路径。核对页面上的数字能从原始记录复算。
