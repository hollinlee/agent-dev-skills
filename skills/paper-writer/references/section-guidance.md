# Per-section drafting guidance

## Table of contents

1. Abstract
2. Related Work
3. Methods
4. Results
5. Discussion
6. Conclusion
7. Future Work

Content contracts for drafting each non-Introduction section. The evidence
discipline applies throughout; this file adds the per-section form.
(Introductions have their own skill: intro-drafter.)

## 1. Abstract

Stay within the venue limit. State the problem and the specific obstacle,
the key move, and the strongest supported finding with its decisive
condition. Cut implementation details first. A reader should be able to
repeat the contribution without decoding a list of newly named modules.

No citations in the abstract. No undefined acronyms. Any name introduced
(framework, dataset, model) must appear again in the paper. No superlatives.
Write it last.

## 2. Related Work

If the venue allows, place this section just before the conclusion when
readers can go straight from the motivation to the method. Move essential
background earlier when the method would otherwise be hard to follow.

Organize as themes, not as a chronological list. Two to four themes is
typical. For each theme: state the line of work, name two to four
representative works with a brief note on their approach, and end with one
sentence naming the specific limitation this paper addresses. That closing
sentence ties the theme to the paper's argument.

Do not write "for a survey, see ...". Do not write "while many works have
explored ...". Each paragraph should leave the reader knowing exactly where
this paper sits.

## 3. Methods

Open with the transformation that matters. Trace an input through the
decisive operation to its output. For a short algorithm, consider a few
lines of reproducible pseudocode drawn from the supplied implementation.

For each module, a subsection that states its purpose (which challenge it
addresses), describes the technical mechanism, optionally walks the paper's
running example through it, and notes practical implementation
considerations.

Equations: include only those the user supplied, or where a formal statement
is genuinely necessary for the mechanism. Never invent an equation. If a
formal expression is needed but the user has not provided one, write the
mechanism in prose, omit the equation, and raise it in the delivery note as
something for the author to supply. Format: `$$...$$` display, `$...$`
inline.

## 4. Results

Open with a brief paragraph naming the evaluation setup (datasets, baselines,
metrics), using only values the user actually gave.

Lead with the comparison that tests the main claim. Name the metric,
baseline and setting, point to the relevant panel or table cells, and
report any reversal that changes the conclusion. Missing values do not
establish a direction or a margin. Keep explanations for Discussion unless
the venue combines the two sections.

For visual generation, pair scores with actual outputs for matched inputs.
Include documented failures and describe how examples were selected when
known. A case illustrates what happened there. Frequency needs separate data.

## 5. Discussion

The Discussion is where the paper earns its venue tier. Three layers:

1. **Mechanism**: explain why the results are what they are, connected to the
   paper's key idea. Label an author's untested explanation as a hypothesis.
   If the mechanism is unknown, say what the comparison leaves unresolved.
2. **Connection to prior work**: relate the findings to the limitations of
   prior work. Cite specifically where the user supplied references;
   otherwise search with the session's literature capability, and if nothing
   suitable is found, keep the connection at citation level or drop it. Never
   patch the gap with a placeholder.
3. **Limits and future work**: name two or three specific things this paper
   does not establish. Not a generic limitations paragraph: "we have not
   validated X under condition Y" or "the proposed mechanism for Z needs
   experiment W".

Voice discipline is critical here: "is consistent with" for agreement with
prior reports; "suggests that" for supported hypotheses; "we hypothesise
that" for proposed but untested mechanisms; "would require further
validation" for tentative claims. Avoid "proves", "demonstrates
conclusively", "establishes", unless the user stated the experiment provides
that level of proof.

## 6. Conclusion

Answer the opening question. Then ask what the reader can now decide
or which specific uncertainty remains. Compare with the abstract and
keep a supported implication, boundary or next question that adds something.
Leave new empirical claims out.

## 7. Future Work (when separate from the Conclusion)

Two to three items, each stating a specific gap this paper leaves open, why
it matters, and a feasible next experiment or extension. List the extensions
the findings most directly call for, not every possibility.
