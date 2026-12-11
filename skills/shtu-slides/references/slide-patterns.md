# SHTU-Beamer 常用学术版式配方（`slide-patterns.md`）

以下片段均与 `shanghaitech.sty` 配色和 `16:9` / `4:3` 比例完全兼容，可直接组合进 `main.tex`。

---

## 1. 左右双栏：左图右文（最常用架构/实验展示）

```latex
\begin{frame}{系统整体架构}{核心模块与数据流}
  \begin{columns}[T,onlytextwidth]
    \begin{column}{0.54\textwidth}
      \centering
      \includegraphics[width=\linewidth,height=0.65\textheight,keepaspectratio]{img/architecture.pdf}
      \vspace{0.3em}
      {\scriptsize\color{sdarkgray} 图 1：系统端到端处理流水线示意图}
    \end{column}
    \begin{column}{0.42\textwidth}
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

## 2. 定理 / 核心公式块 + 警示对比

```latex
\begin{frame}{核心优化目标}
  \begin{block}{联合损失函数（Joint Objective）}
    在给定数据集 $\mathcal{D} = \{(x_i, y_i)\}_{i=1}^{N}$ 上最小化经验风险与正则项：
    \begin{equation}
      \min_{\theta} \; \frac{1}{N}\sum_{i=1}^{N} \ell\bigl(f_\theta(x_i), y_i\bigr) + \lambda \|\theta\|_2^2
    \end{equation}
  \end{block}
  \vspace{0.4em}
  \begin{alertblock}{关键瓶颈}
    当样本分布发生长尾偏移时，标准交叉熵会显著拉低尾部类别召回率。
  \end{alertblock}
\end{frame}
```

---

## 3. 学术三线表（`booktabs`）

> 严禁画竖线；最优指标用 `\textbf{...}` 或 `\textcolor{shanghaitech}{\textbf{...}}` 突出。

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
  \vspace{0.6em}
  \begin{itemize}
    \item 相比最强基线精度提升 \textbf{+4.6\%}，同时推理延迟降低 \textbf{48.6\%}。
  \end{itemize}
\end{frame}
```

---

## 4. 代码展示页（必须加 `[fragile]`）

导言区按需引入 `\usepackage{listings}` 与基础配色：

```latex
% 导言区配置（可选）
\usepackage{listings}
\lstset{
  basicstyle=\ttfamily\scriptsize,
  keywordstyle=\color{shanghaitech}\bfseries,
  commentstyle=\color{sdarkgray}\itshape,
  backgroundcolor=\color{slightgray!60},
  frame=single,
  rulecolor=\color{slightgray},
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

## 5. 双栏对比卡片（方案 A vs. 方案 B）

```latex
\begin{frame}{现有方案与本文方法对比}
  \begin{columns}[T,onlytextwidth]
    \begin{column}{0.48\textwidth}
      \begin{alertblock}{传统方案局限}
        \begin{itemize}
          \item 依赖人工规则，泛化能力差
          \item 串行处理导致高尾延迟
        \end{itemize}
      \end{alertblock}
    \end{column}
    \begin{column}{0.48\textwidth}
      \begin{block}{本文方案优势}
        \begin{itemize}
          \item 端到端自适应建模，零手工调参
          \item 并行分片执行，吞吐提升 $3.2\times$
        \end{itemize}
      \end{block}
    \end{column}
  \end{columns}
\end{frame}
```

---

## 6. 参考文献页（精简学术风格）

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
