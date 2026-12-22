# SHTU Beamer 学术报告版式

以下片段用流水线推理故障恢复作为教学例子。示意图、公式和对照表各回答一个问题，可按手头的材料选择。先确定读者要看懂的对象、比较或证据，再决定标题和版面。

## 问题页：先交代故障发生在哪里

用一张图交代故障节点、仍可访问的状态和接管节点。正文只补图上看不出的条件。导言区按需加入 `\usepackage{tikz}` 和 `\usetikzlibrary{arrows.meta,positioning}`。

```latex
\begin{frame}{故障段的 KV 缓存重建}
  \centering
  \begin{tikzpicture}[
    node distance=7mm,
    stage/.style={draw, inner sep=5pt, align=center},
    >={Stealth}
  ]
    \node[stage] (upstream) {上游段\\保留边界激活};
    \node[stage, right=of upstream, draw=shanghaitech] (failed)
      {故障段\\KV 缓存不可读};
    \node[stage, below=12mm of failed] (spare) {备节点};
    \draw[->] (upstream) -- (failed);
    \draw[->, shanghaitech] (upstream.south) -- (spare.west);
  \end{tikzpicture}

  \medskip
  故障突然发生，无法从失效设备读回缓存。备节点接收上游保存的边界激活。
\end{frame}
```

## 方法页：把关键状态与操作对应起来

若已有拓扑图或时序图，可用双栏并排呈现图和操作说明。图中文字较多时可改用全宽，把操作说明缩成图下一句话。下例的 PDF 需替换为报告用图。

```latex
\begin{frame}{边界激活与局部重算}
  \begin{columns}[T,onlytextwidth]
    \begin{column}{0.59\textwidth}
      \centering
      \includegraphics[width=\linewidth,height=0.66\textheight,keepaspectratio]{img/replay-pipeline.pdf}
    \end{column}
    \begin{column}{0.37\textwidth}
      \begin{enumerate}
        \item 上游保存进入本段的历史激活。
        \item 故障后，备节点用这些激活逐层重放并写入 KV 缓存。
        \item 缓存重建完成后，请求从中断处继续解码。
      \end{enumerate}
    \end{column}
  \end{columns}
\end{frame}
```

## 公式页：给出图表采用的指标定义

用简单公式明确计时起止点。若实验另设权重装载或缓存重建计时，图例和表头也采用相同定义。

```latex
\begin{frame}{恢复时延的计时边界}
  \[
    T_{\mathrm{recover}} = t_{\mathrm{resume}} - t_{\mathrm{detect}}
  \]
  \begin{description}
    \item[$t_{\mathrm{detect}}$] 调度器确认工作节点失效的时刻。
    \item[$t_{\mathrm{resume}}$] 备节点产出恢复后的首个解码 token 的时刻。
  \end{description}
\end{frame}
```

## 实验设置页：交代每组只改变什么

这个教学对照表用于说明首层预置和计算重叠的比较方式。主题已加载 `booktabs`。实际汇报时，在表旁注明相同的模型、请求长度、故障位置和硬件条件。

```latex
\begin{frame}{首层预置与计算重叠的消融设置}
  \centering
  \begin{tabular}{lll}
    \toprule
    设置 & 故障前首层权重 & 重放启动条件 \\
    \midrule
    完整方案 & 已驻留 & 首层权重到位 \\
    移除首层预置 & 未驻留 & 首层权重到位 \\
    移除计算重叠 & 已驻留 & 整段权重到位 \\
    \bottomrule
  \end{tabular}
\end{frame}
```

## 结果页：把总量差异落到图中的一段时间

报告逐层时序时，注明测量对象、计时零点、横轴单位和重复次数。在图上标出重放开始、末层权重加载完成等解读时需要的事件。两个模型若使用不同坐标范围，应分别读出时间值。下例需替换为真实测量图，并按其记录补全图注。

```latex
\begin{frame}{逐层权重加载与重放时序}
  \centering
  \includegraphics[width=\linewidth,height=0.67\textheight,keepaspectratio]{img/replay-timeline.pdf}

  % 在此写明模型、计时起点、时间单位、重复次数和汇总方式。
\end{frame}
```

## 代码页：只展示正在解释的操作

导言区加入 `\usepackage{listings}`。含 `lstlisting` 的帧用 `[fragile]`。下面是课堂伪实现，演示每层从输入激活得到 KV 并传递输出。

```latex
\begin{frame}[fragile]{重放时逐层重建 KV}
\begin{lstlisting}[language=Python,basicstyle=\ttfamily\small]
hidden = boundary_activations
for layer in failed_stage:
    hidden, kv = layer.replay(hidden)
    cache.store(layer.index, kv)
\end{lstlisting}
\end{frame}
```

## 参考文献页：列出报告中引用的工作

按正文引用顺序列出文献。片段中的出处是 KV 缓存管理的论文，具体报告应按正文引用替换条目。

```latex
\begin{frame}{参考文献}
  \small
  \setbeamertemplate{bibliography item}[text]
  \begin{thebibliography}{9}
    \bibitem{kwon2023}
    W. Kwon et al., Efficient Memory Management for Large Language
    Model Serving with PagedAttention, \emph{SOSP}, 2023.
    \href{https://doi.org/10.1145/3600006.3613165}{DOI}
  \end{thebibliography}
\end{frame}
```

## 目录页用红方块标章节、橙三角标子题

主题已设置两级列表标记。章节用粗体编号，子题用一行灰字概括。

```latex
\begin{frame}[t]{目录}
  \begin{itemize}
    \item \textbf{1. 系统模型}
      \begin{itemize}
        \item {\small\color{sdarkgray} 故障边界 · 备节点状态}
      \end{itemize}
    \item \textbf{2. 恢复方法}
      \begin{itemize}
        \item {\small\color{sdarkgray} 激活传输 · 逐层重放}
      \end{itemize}
  \end{itemize}
\end{frame}
```

## 用细框交代条件和结果

把白底浅灰蓝细框放在页首，淡红底红细框放在公式或图下。公式按等号对齐，文字用同一组动词说明各段的计时起止点。

```latex
\begin{frame}[t]{串行恢复的时延分解}
  \definecolor{conditionline}{HTML}{CBD5E1}
  \definecolor{resultline}{HTML}{D8A0A2}
  \definecolor{resultfill}{HTML}{FDF2F2}
  \setlength{\fboxrule}{0.4pt}
  \setlength{\fboxsep}{6pt}
  \noindent\fcolorbox{conditionline}{white}{%
    \parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax}{%
      \small 备节点权重已就绪，激活传输与重放串行执行。%
    }%
  }

  \[
    \begin{aligned}
      T_{\mathrm{transfer}} &= t_{\mathrm{ready}} - t_{\mathrm{detect}}, \\
      T_{\mathrm{replay}} &= t_{\mathrm{resume}} - t_{\mathrm{ready}}.
    \end{aligned}
  \]
  \begin{itemize}
    \item 传输段从确认故障开始，到激活就绪结束。
    \item 重放段从激活就绪开始，到恢复解码结束。
  \end{itemize}

  \medskip
  \noindent\fcolorbox{resultline}{resultfill}{%
    \parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax}{%
      \small \(T_{\mathrm{recover}} =
        T_{\mathrm{transfer}} + T_{\mathrm{replay}}\)。%
    }%
  }
\end{frame}
```

## 密集书目的分栏与上标引用

先按正常字号单栏排文献。只有密集书目才考虑换用下方双栏片段。为缩短代码，每栏仅示范一个条目。实际报告只有两条时保留单栏。按首次引用顺序先左后右，编号连续，编译两遍更新引用。

```latex
% 导言区
\newcommand{\slidecite}[1]{\textsuperscript{\textcolor{shanghaitech}{\cite{#1}}}}

\begin{frame}{注意力与缓存管理}
  Transformer 以注意力构建模型架构\slidecite{vaswani2017}。
  PagedAttention 以分页方式管理 KV 缓存\slidecite{kwon2023}。
\end{frame}

\begin{frame}[t]{参考文献}
  \footnotesize
  \setbeamertemplate{bibliography item}[text]
  \begin{columns}[T,onlytextwidth]
    \begin{column}{0.48\textwidth}
      \begin{thebibliography}{9}
        \bibitem[1]{vaswani2017}
        A. Vaswani et al., Attention Is All You Need, 2017.
        \href{https://arxiv.org/abs/1706.03762}{arXiv:1706.03762}
      \end{thebibliography}
    \end{column}
    \begin{column}{0.48\textwidth}
      \begin{thebibliography}{9}
        \bibitem[2]{kwon2023}
        W. Kwon et al., Efficient Memory Management for Large Language
        Model Serving with PagedAttention, SOSP, 2023.
        \href{https://arxiv.org/abs/2309.06180}{arXiv:2309.06180}
      \end{thebibliography}
    \end{column}
  \end{columns}
\end{frame}
```
