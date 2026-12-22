# 审稿人心态识别启发式规则

对 Review 文本逐项打分（1=低，5=高），再对照心态簇特征匹配。

## 行为信号评分表

| 信号 | 高（5）典型表述 | 低（1）典型表述 |
|------|----------------|----------------|
| **Openness** | "willing to raise", "if addressed", "open to" | "reject", "not convincing", "final decision" |
| **Severity** | "fundamental flaw", "fatal issue", "strong reject" | "minor concern", "small issue" |
| **Constructiveness** | "I suggest", "would strengthen if", "recommend adding" | 纯否定，无改进路径 |
| **Specificity** | 引用 Table 2、Sec 3、方程编号 | "overall not convincing"，无具体指向 |
| **Skepticism** | "not convinced", "insufficient evidence", "doubtful" | 中性措辞，未表达怀疑 |
| **Harshness** | "reject", "misleading", "wrong", "unacceptable" | 礼貌委婉 |
| **Actionability** | "add experiment", "compare to X", "ablation needed" | 无可执行建议 |

## 六类心态速查（当前 6-cluster 数据驱动版）

| 簇 ID | 心态 | 信号与应对 |
|---|---|---|
| 3 | 精准建设型 | 具体且可执行：逐条引用证据 |
| 4 | 温和质疑型 | 措辞温和但存疑：澄清疑点 |
| 0 | 权威否定型 | 判断明确：直接回应核心依据 |
| 5 | 严厉否定型 | 强烈否定：给出证据并界定局限 |
| 1 | 温和建设型 | 礼貌建议：逐项说明可行改动 |
| 2 | 简洁肯定型 | 简短肯定：聚焦剩余问题 |

详细统计（涨分率、Cohen's d 效应）见 [mindset-library.md](mindset-library.md)。

## 匹配流程

1. 对 5–7 个信号打分，记录触发该分数的具体原文短语。
2. 将信号组合与上表对照，选最接近的心态。
3. 若两个心态接近，标注 **primary + secondary**。
4. 置信度：3 个以上信号对齐 → **高**；Review 过短/通用 → **低**。

## 置信度对输出的影响

| 置信度 | 操作 |
|--------|------|
| 高 | 直接使用该心态的 success_patterns 指导策略 |
| 中 | 列出 primary + secondary，分别给出策略差异说明 |
| 低 | 以通用策略为主，说明心态判断不确定 |
