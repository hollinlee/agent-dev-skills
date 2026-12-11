# SHTU-Beamer 常用学术版式配方（`slide-patterns.md`）

以下片段均与 `shanghaitech.sty` 扁平配色和 `16:9` / `4:3` 比例完全兼容。
**核心排版原则**：单页最多 **1 个**高亮 `block`；架构/原理/时序页一律采用「**左图（优先原生 TikZ）+ 右侧 3–4 条极简短句**」，禁止左右堆砌两个大灰框纯文字。

---

## 1. 架构 / 原理页：左侧原生 TikZ 矢量示意图 + 右侧 3 条短句（强烈推荐）

> 导言区按需引入 `\usepackage{tikz}` 与 `\usetikzlibrary{arrows.meta,positioning,shapes.geometric}`。
> **防文字穿框/遮挡铁律**：所有文字直接放进带 `fill` / `draw` + `inner xsep=8pt, inner ysep=5pt` 的 `\node` 让边框**自动贴合文字**，不要手画固定小框去套字；外层用 `\resizebox{\linewidth}{!}{...}` 统一等比适配栏宽，箭头标签控制在 2–6 字并加 `fill=white`。

```latex
\begin{frame}{核心流水线设计}{三阶段重叠隐藏通信延迟}
  \begin{columns}[T,onlytextwidth]
    \begin{column}{0.56\textwidth}
      \centering
      \resizebox{\linewidth}{!}{%
      \begin{tikzpicture}[
        node distance=0.65cm,
        stage/.style={rectangle, rounded corners=3pt, draw=shanghaitech, fill=slightgray,
                      inner xsep=10pt, inner ysep=6pt, font=\small\bfseries, align=center},
        accent/.style={stage, fill=shanghaitech!12, line width=0.9pt},
        arr/.style={-{Stealth[length=2.2mm]}, thick, color=shanghaitech}
      ]
        \node[stage] (s1) {1. 分片调度与负载均衡};
        \node[accent, below=of s1] (s2) {2. 异步通信与计算重叠};
        \node[stage, below=of s2] (s3) {3. 无掩码结果合并（LSE）};
        \draw[arr] (s1) -- node[right=2pt, font=\scriptsize, color=sdarkgray] {均衡分块} (s2);
        \draw[arr] (s2) -- node[right=2pt, font=\scriptsize, color=sdarkgray] {零额外开销} (s3);
      \end{tikzpicture}}
      \vspace{0.4em}
      {\scriptsize\color{sdarkgray} 图 1：端到端异步重叠执行流程示意图}
    \end{column}
    \begin{column}{0.40\textwidth}
      \vspace{0.3em}
      \begin{itemize}
        \item \textbf{均衡切分}：按计算量配对分块，消除长尾空闲
        \item \textbf{隐藏通信}：通信流与计算流异步重叠执行
        \item \textbf{零额外开销}：合并阶段无需构造显式掩码
      \end{itemize}
    \end{column}
  \end{columns}
\end{frame}
```

---

## 2. 外部高清图表：左图右文（注意图片高度上限防溢出）

> 若由 SVG 转 PNG，务必在 `<svg>` 根节点写死像素 `width` 与 `height`（严禁 `width="100%"`），转换后必须视觉确认 PNG 非空白。

```latex
\begin{frame}{系统整体架构}{核心模块与数据流}
  \begin{columns}[T,onlytextwidth]
    \begin{column}{0.56\textwidth}
      \centering
      \includegraphics[width=\linewidth,height=0.66\textheight,keepaspectratio]{img/architecture.pdf}
      \vspace{0.3em}
      {\scriptsize\color{sdarkgray} 图 2：系统端到端处理流水线示意图}
    \end{column}
    \begin{column}{0.40\textwidth}
      \begin{itemize}
        \item \textbf{前端解析层}：统一接入多源异构输入
        \item \textbf{核心调度层}：基于优先级队列实现毫秒级分发
        \item \textbf{安全沙箱层}：OS 级隔离保障只读/可写边界
      \end{itemize}
    \end{column}
  \end{columns}
\end{frame}
```

---

## 3. 核心公式 / 定理页（单 `block` + 干净白底要点）

> 单页仅保留 1 个高亮 `block` 突出公式，下方说明直接写在干净白底上，避免叠加第二个灰框。

```latex
\begin{frame}{核心优化目标}
  \begin{block}{联合损失函数（Joint Objective）}
    在给定数据集 $\mathcal{D} = \{(x_i, y_i)\}_{i=1}^{N}$ 上最小化经验风险与正则项：
    \begin{equation}
      \min_{\theta} \; \frac{1}{N}\sum_{i=1}^{N} \ell\bigl(f_\theta(x_i), y_i\bigr) + \lambda \|\theta\|_2^2
    \end{equation}
  \end{block}
  \vspace{0.6em}
  \begin{itemize}
    \item \textbf{核心瓶颈}：长尾分布下标准交叉熵会显著拉低尾部类别召回率
    \item \textbf{改进方向}：引入自适应重加权项平衡头尾梯度幅值
  \end{itemize}
\end{frame}
```

---

## 4. 学术三线表（`booktabs`）

> 严禁画竖线；最优指标用 `\textcolor{shanghaitech}{\textbf{...}}` 突出。

```latex
\begin{frame}{主实验结果对比}{Benchmark 评测（越高越好）}
  \centering
  \renewcommand{\arraystretch}{1.2}
  \begin{tabular}{lccc}
    \toprule
    \textbf{方法} & \textbf{Top-1 Acc (\%)} & \textbf{F1-Score} & \textbf{延迟 (ms)} \\
    \midrule
    Baseline A & 81.4 & 0.79 & 18.2 \\
    Baseline B & 84.1 & 0.82 & 24.5 \\
    \midrule
    \textbf{Ours (SHTU)} & \textcolor{shanghaitech}{\textbf{88.7}} & \textcolor{shanghaitech}{\textbf{0.87}} & \textbf{12.6} \\
    \bottomrule
  \end{tabular}
  \vspace{0.7em}
  \begin{itemize}
    \item 相比最强基线精度提升 \textbf{+4.6\%}，同时推理延迟降低 \textbf{48.6\%}。
  \end{itemize}
\end{frame}
```

---

## 5. 双栏对比页（清爽无框左栏 + 单高亮右栏）

> 用白底标题 + 分割线呈现基线局限，仅右侧本文方案使用 1 个高亮 `block`，视觉主次分明、告别双灰框笨重感。

```latex
\begin{frame}{现有方案与本文方法对比}
  \begin{columns}[T,onlytextwidth]
    \begin{column}{0.46\textwidth}
      {\bfseries\color{sdarkgray} 传统方案局限}
      \vspace{0.3em}
      {\color{sbargray}\hrule height 1pt}
      \vspace{0.5em}
      \begin{itemize}
        \item 依赖人工规则，泛化能力差
        \item 串行处理导致高尾延迟
        \item 显存峰值随序列长度二次增长
      \end{itemize}
    \end{column}
    \begin{column}{0.48\textwidth}
      \begin{block}{本文方案优势}
        \begin{itemize}
          \item 端到端自适应建模，零手工调参
          \item 并行分片执行，吞吐提升 $3.2\times$
          \item 峰值显存降低 45\%，支持超长上下文
        \end{itemize}
      \end{block}
    \end{column}
  \end{columns}
\end{frame}
```

---

## 6. 代码展示页（必须加 `[fragile]`）

导言区按需引入 `\usepackage{listings}`：

```latex
\usepackage{listings}
\lstset{
  basicstyle=\ttfamily\scriptsize,
  keywordstyle=\color{shanghaitech}\bfseries,
  commentstyle=\color{sdarkgray}\itshape,
  backgroundcolor=\color{slightgray},
  frame=single,
  rulecolor=\color{sbargray},
  breaklines=true
}
```

正文帧必须带 `[fragile]`：

```latex
\begin{frame}[fragile]{核心实现片段}
\begin{lstlisting}[language=Python]
def score_candidate(latency_ms: float, accuracy: float) -> float:
    """Compute Pareto-weighted utility score."""
    return accuracy - 0.002 * latency_ms
\end{lstlisting}
\end{frame}
```

---

## 7. 参考文献页（精简学术风格）

```latex
\begin{frame}{主要参考文献}
  \footnotesize
  \begin{thebibliography}{9}
    \bibitem{vaswani2017}
    A. Vaswani et al., ``Attention Is All You Need,'' \emph{NeurIPS}, 2017.
    \bibitem{he2016}
    K. He et al., ``Deep Residual Learning for Image Recognition,'' \emph{CVPR}, 2016.
  \end{thebibliography}
\end{frame}
```
