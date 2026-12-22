# 官方规范与应用边界

下列链接指向原始设计系统。各家的数值服务于对应平台。后面的应用示例是本技能的取舍，不能作为厂商对论文或投影片的要求。

## Apple Human Interface Guidelines

[Layout](https://developer.apple.com/design/human-interface-guidelines/layout.md) 从阅读方向、重要性、可用边界与对齐建立层级。[Typography](https://developer.apple.com/design/human-interface-guidelines/typography.md) 把字重、字号与观看条件一起考虑。右向左界面需要重新确定起点，不能固定左上为主位。

应用时用共同起点表达同级，用缩进表达从属。换字体时比较中文实际字面和英文基线。系统字体的默认尺寸只在原平台有直接意义。

## Google Material 3

[Material 3 布局](https://m3.material.io/foundations/layout/canonical-examples/overview) 对应的 [Android 官方实现](https://developer.android.com/develop/ui/compose/layouts/adaptive/canonical-layouts) 区分列表与详情、信息流和主区与辅助区。[自适应设计](https://developer.android.com/design/ui/mobile/guides/layout-and-content/adapt-layout) 关注可用空间变化时呈现哪些内容，如何重新定位。

应用时先测试副区能否独立工作。独立详情适合切换，紧密依附主图的图例必须随图。不要把设备断点和某个示例的分栏比例写进固定画幅。

## Microsoft Fluent 2

[Layout](https://fluent2.microsoft.design/layout) 用邻近性与负空间表达关联。间距以 4 px 为基础，同时保留 2、6、10 等光学校正值。[Typography](https://fluent2.microsoft.design/typography) 按平台组织文字角色。[Color](https://fluent2.microsoft.design/color) 将反馈与紧急状态的颜色留给对应语义。

应用时先移除一条分隔线。若归属仍然清楚，间距已经足够。图标内留白不同，先看可见轮廓再决定是否需要校正。科研图里的红色可能表示某一系列，不能擅自把它当作失败。

## IBM Carbon

[Spacing](https://carbondesignsystem.com/building-blocks/foundations/spacing/overview/) 的小步长处理局部关系，大步长调节整体密度，当前量表还包含 80、96 和 160 px。[Typography](https://carbondesignsystem.com/elements/typography/overview/) 区分高频任务与展示性阅读。[Axes and labels](https://carbondesignsystem.com/data-visualization/axes-and-labels/) 与 [Color palettes](https://carbondesignsystem.com/data-visualization/color-palettes/) 区分趋势、量值与分类语义。

应用时让字号服务查找或讲解。高密度数据页可以紧凑，不能压缩数据轴来制造差异。曲线的直接标注可省去图例查找，位置需在最终尺寸验证。

## Atlassian Design System

[Spacing](https://atlassian.design/foundations/spacing) 以 8 px 为基准，`space.100` 对应一个基准，`space.050` 对应半个。紧凑组件与版面区域可用同一量表的不同区段。元素视觉重量允许光学校正。

应用时复用项目 Token。一个段落和一个三行段落的文字框高度不同，若都在相同高度的框里垂直居中，即使边距变量相同，可见行间距也会漂移。优先让容器随内容生长或按首行对齐。

## Ant Design

[布局](https://ant.design/docs/spec/layout-cn/) 用 24 栏和一定范围内固定的栏间距组织可变列宽。[亲密性](https://ant.design/docs/spec/proximity-cn/) 用疏密区分层次。[对齐](https://ant.design/docs/spec/alignment-cn/) 区分标题、表单与数字的扫描方式。[字体](https://ant.design/docs/spec/font-cn/) 将字阶与行高配对，建议纵向比较数字时使用等宽数字。

应用时让论文题名与正文从同一条线开始，页码沿同一右缘收齐。相同物理量按有效精度显示，保留不确定度。论文图里的数据精度优先于视觉整齐。

## 规则冲突时

有明确项目语言时，复用自己的变量和组件。没有时从正在排的内容建立少数可复用关系，例如标签与图形、同级条目、独立段落。用实际内容验证三者可辨，避免把不同厂商的间距量表相加或取平均。比较两种方案时固定文字、画幅与数据，只改变正在检验的布局关系。
