---
name: figure-designer
description: >-
  设计或评审论文动机图、方法示意图、实验结果图与表格，检查图注、数据表达和最终版面。
  Design or critique paper figures, Figure 1, method diagrams, results plots, research tables and captions.
license: CC-BY-NC-SA-4.0
---

# Figure Designer

## Start with the reader's question

Identify the comparison or operation a reader should be able to explain
after seeing the figure or table. For an audit, inspect the supplied
artifact before reading the surrounding argument. Write down what the
visual alone suggests, then read its caption, then compare that reading
with the paper and source data. Flag any missing condition that would
change the conclusion.

Use the requested venue, final column width and existing paper style.
For layout and visual review, use the paper-figure branch of
[design foundations](../design-foundations/SKILL.md) when installed.
Standalone installations can use [design rules](references/design-rules.md).

## Choose the form

- A [motivating example](references/motivated-example.md) shows why the
  problem matters. If the introduction follows a real case, reuse that
  input and check its outputs against the supplied material.
- A [method diagram](references/solution-overview.md) explains the key
  change. Choose a mechanism sketch or a detailed pipeline according to
  the reader's question.
- For [experimental results](references/experimental-results.md), use a
  plot to reveal a trend or trade-off, a table for precise comparisons,
  and matched samples to show actual behavior. For visual generation,
  show outputs alongside aggregate scores. If samples are missing,
  identify the missing evidence and keep the design separate from results.

A paper can be planned around an early figure. Keep provisional ideas
visibly distinct from measurements. For a full manuscript review use
`pre-submission-reviewer`, for editable reconstruction of an existing
diagram use `drawio-reconstruction`, and for slides use `shtu-slides`.

## Compose and verify

1. Sketch the reading order. Specify panel positions, data marks or
   table columns, exact labels, units and the target of each annotation.
   Keep one comparison per row of panels. If two layouts tell different
   stories, compare them at publication size before polishing either.
2. Use the [tool matrix](references/tools.md) when choosing an editor or
   plotting library. Keep the editable source and generation inputs with
   the export. Regenerate numbers from data when available.
3. Draft a caption that states the finding or mechanism, identifies the
   conditions and explains any symbols, error bars or exceptions a reader
   needs. Check numbers, signs and units against the source.
4. Apply the [design rules](references/design-rules.md) to the actual
   output. Check grayscale, annotation endpoints and placement in the
   compiled page. A screenshot can show clutter but cannot establish
   vector content or physical font size by itself.

## Deliver

Match the requested scope. For a design brief give the recommended form,
a drawable layout, labels, caption and export guidance. For a requested
artifact provide the file and editable source when available. For an audit
identify each problem by page, panel or cell, explain the likely misreading
and give the smallest effective fix. Prioritize misleading comparisons,
then illegibility, then polish. Distinguish inspected results from proposed
checks when the data, introduction or final PDF is missing.

For a full design report, cover the figure type, choice of representation
and alternatives, layout, annotations, tool, visual audit, evidence checks
and prioritized fixes. In `figure-audit` mode start with the supplied
visual and lead with findings. Mark a materially false reading CRITICAL,
a barrier to recovering the comparison MAJOR and minor polish MINOR.
Report unverified properties separately from passes and failures.

Adapted for research workflows from Zhuang Liu (Princeton),
[Figure & Table Guide](https://github.com/zlab-princeton-internal/figure-guide)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
