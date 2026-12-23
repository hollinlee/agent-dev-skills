---
name: intro-drafter
description: >-
  按研究动机、已有局限和实际贡献起草或重构技术论文引言，核验相关引用。
  Draft, outline or restructure a technical paper Introduction using a six-part argument and verified citations.
license: CC-BY-NC-SA-4.0
---

# Introduction Drafter

## Overview

Write an Introduction that lets a reader explain the problem, why it
persists and what the paper contributes in two or three sentences.
Use the six parts below to plan. Combine or split paragraphs to fit the
actual argument, evidence and venue.

The delivered text must read as if a researcher wrote it: flowing
paragraphs, no inline tags, no "Paragraph 1: Background" headings, no
severity tables, no consistency reports. Just the Introduction.

An explicit outline is still available: see "Outline mode" below.

## Evidence rules (inherited)

This skill follows the shared evidence discipline: every factual claim
traces to the user's materials, this session's verified retrieval, or field
common knowledge; model memory is never a source; delivered prose carries
zero bracketed placeholder tags; details the user did not provide (specific
scenarios, mechanisms, magnitudes, procedures, identifiers) are omitted, not
invented.

See: references/evidence-discipline.md and references/prose-delivery.md
(shared with `paper-writer`).

## When to use this skill

- "Write the Introduction." "Draft the Intro from this idea."
- The user has a paragraph of research thinking and wants finished prose,
  not bullets.
- The user has Goal and Key Idea settled but no Introduction text yet.
- The user pastes references and asks for them woven into the Introduction.

## When NOT to use this skill

- Benchmark papers: `benchmark-paper-template` (the flowchart differs).
- Any non-Introduction section: `paper-writer`.
- Prose exists and needs polishing: `paper-polish`.
- The user wants a submission-readiness verdict: `pre-submission-reviewer`.

## Pre-check: STEM or not

The six-paragraph model (background, limitations, goal, challenges,
solution, contributions) is built for STEM and technical papers. If the
research is non-STEM by method (humanities, social science, economics,
law), do not force it through this scaffold; hand the task to `paper-writer`,
whose CER planning covers those paradigms, while all evidence rules still
apply. The test is the research method: technical papers presenting experiments, models, or
algorithms come here; everything else routes to `paper-writer`.

## Core procedure (STEM)

Internal thinking first, prose second. None of the intermediate thinking is
printed.

### Step 1: paper-type positioning (internal)

See: references/paper-types.md for the Technique versus New Problem/Setting
distinction and worked examples from Alpha-SQL, AFlow, and LEAD.

- **Technique paper**: the contribution is a new method for an existing
  problem; the narrative axis is the key idea; Paragraph 3 is a short
  bridge.
- **New Problem/Setting paper**: the contribution is the problem
  formulation itself; Paragraph 3 is load-bearing.

### Step 2: plan the argument (internal)

See: references/flowchart.md for each paragraph's purpose, writing points,
and common failures.

Before revealing the solution, show a real difficulty. Which requirement
does an existing approach miss, which goals compete, or which observation
challenges a documented assumption? Cite evidence for a claim of consensus.
If the material only establishes an open question, ask it directly.

1. Background and motivation; running example; why the problem matters.
2. Limitations of existing work (at most three).
3. Problem essence and goal; hard constraints explicit.
4. Key challenges (at most three).
5. High-level idea and how it addresses the obstacles. Defer tool versions,
   hyperparameters and unfamiliar notation unless they define the problem.
6. Distinct contributions, each traceable to its supporting section or data.

### Step 3: the running example (internal)

See: references/running-example.md for the design principles and patterns.

If the user has not provided a running example, **do not fabricate one**.
The reference file's first principle is that the example is real, drawn
from real data or a real deployment. Write the background paragraph from
the user's own abstract problem description, and in the closing note ask:
"a concrete running example would make Paragraph 1 stronger; can you share
a real case from your experiments or deployment?"

### Step 4: alignment checks (internal, before writing)

See: references/contribution-patterns.md for strong versus weak
contribution patterns.

When a running example exists, return to it when explaining the solution.
Check that Figure 1 shows the same case if it illustrates that example.
Trace each challenge to a limitation or constraint and each contribution
to a response and its evidence. One idea can resolve multiple challenges.
If a single finding carries the paper, state it plainly in prose.

A failed check is fixed in the plan before any prose is written. Never
write around a broken chain.

### Step 5: write the prose

Write flowing paragraphs under these disciplines:

- **No paragraph labels in the output.** Natural transitions carry the
  structure ("Despite this progress, ...", "In this work, we ...", "We
  summarise our contributions as follows.").
- **One point per paragraph.** Use the lengths in references/paper-types.md
  as examples. Keep the names readers will need again.
- **Citations**: numeric citation-sequence, `[1]`, `[2]`, ... by first
  appearance. Prioritize support for each substantive claim. Citation density varies with the topic and carries no minimum. Search under alternative keywords while a specific claim needs evidence and retrieval is producing relevant sources. A claim whose
  source cannot be found is rewritten to drop the need, never tagged. The
  prose is followed by a **References** list matching the marks
  bidirectionally. At three or more citations, use the independent verification ladder in
  `paper-writer` when available. A delegated writer returns the prose and
  reference list to the coordinator for independent verification. Without
  the companion skill, check each entry's metadata and claim support against
  retrieved sources. Disclose whether an independent reviewer checked the
  sources, the writer checked them directly, or only supplied material was available.
- **Numbers and claims**: no invented percentages, speedups, or benchmark
  numbers. A specific gain appears only if the user reported it; without reported results, describe the evaluation goal and leave performance open.
- **Tense**: past for prior work and observations; present or future for
  the paper's own unvalidated claims ("this paper proposes"). Without
  reported results, never "we achieved" or "we demonstrated".
- **Tone pass**: before finalising, strip AI-tone signals and unsupported
  superlatives, and match verbs to evidence strength (see the "Tone
  references" section below for where the shared wordlists live).

### Step 6: a short closing note (optional, three lines at most)

After the prose (and References), at most a short plain-language note:
gaps the user should fill, a paragraph written tentatively for lack of
input, or the running-example request from Step 3. No tables, no lists, no
severity labels. Nothing useful to say means no note at all.

## What the user receives

- Introduction paragraphs separated by blank lines, citations
  as `[1]`, `[2]`, ...
- A References list right after the prose, when citations are present.
- Optionally, one one-to-three-line plain note.

Nothing else. The full prohibition list (headings, gate results, severity
summaries, placeholder tags, process preambles) lives in
references/prose-delivery.md and is binding.

## Outline mode (on explicit request)

When the user explicitly asks for an outline instead of prose ("just the
outline", "give me the skeleton first"), return the classic structure
instead: the type positioning (type, rationale, implication), then for each
of the six paragraphs its purpose, writing points, and gaps with severity,
then the five consistency checks (running-example loop,
limitations-to-challenges, goal-to-contribution-1, challenge-to-module
mapping, contribution-to-section mapping). The same internal planning,
externalized once, on request.

See: references/worked-examples.md for three worked outlines (Alpha-SQL,
AFlow, LEAD) with the type positioning and the six-paragraph plan. They
omit the gaps and the five checks; add those for the user.

## Tone references

The shared style references live with their canonical copies in
`paper-polish` (ai-tone-guardrails, academic-phrasebank,
section-conventions) and apply to this skill's prose pass; consult them
through that skill's references when finer wording support is needed.

## Cross-skill handoffs

- Introduction done, rest of the paper wanted: `paper-writer`.
- Prose in place but stiff: `paper-polish`.
- Doubts that the idea itself can carry a top-venue paper: do not write
  that into the Introduction; put one line in the closing note and point to
  `idea-evaluator`.

## Output language

Follow an explicit language request first; a named Chinese journal or
Chinese thesis means Chinese prose; otherwise default to English. Never
infer the output language from the language of the user's message.

Motivation and contribution guidance adapted from Zhuang Liu (Princeton),
[Writing Guide](https://github.com/zlab-princeton-internal/writing-guide)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
