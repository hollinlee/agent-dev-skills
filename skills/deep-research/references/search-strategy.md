# Search strategy

## Follow the question

Start with the supplied topic, puzzle, paper or working question. For
exploration, collect the terms used by different groups and allow a
better question to emerge. For a specific decision, search for close
alternatives and counterexamples. For a review, record the sources,
dates, queries, inclusion rules, version choices and exclusions needed
to interpret coverage. Respect any fixed review protocol.

Choose relevant perspectives from mainstream methods, critiques,
neighboring fields, measurement design and applications. If sources
are limited to a supplied collection, search within that collection
and distinguish bibliography leads from documents actually inspected.

## Keyword construction

Keywords are constructed systematically, not free-associated. Patterns:

**Pattern 1: core method x application domain**
- "retrieval augmented generation" + "question answering"
- "CRISPR base editing" + "clinical trial"

**Pattern 2: core mechanism x target task**
- "chain of thought" + "scientific reasoning"

**Pattern 3: field + survey / benchmark / meta-analysis**
- "LLM agent survey"
- "social media adolescent mental health meta-analysis"

**Pattern 4: key researcher x direction** (when the brief names specific
researchers)
- "Haidt social media adolescent"
- "Orben screen time well-being"

**Pattern 5: citation network of known papers**
- extract key terms from already-found core papers; search what they cite
  and what cites them

Select queries that could change the answer. Search both older terminology
and current names. Follow foundational citations back to their original
claims. Look forward for replications, revisions, errata, failed attempts
and competing explanations. Inspect the citing passage to establish
the relationship. Do not infer influence from citation count or date.
When checking a potential gap, search for work that would close it.

Keep track of papers needing full text. Try official versions, public
author copies and institutional repositories before declaring a key text
unavailable. Record the version actually read.

## Blind-spot discovery

Before concluding, check the most consequential blind spots.

1. **Coverage**: does every sub-direction of the brief have verified evidence, or a documented gap after targeted follow-up?
2. **School check**: is any method school entirely absent?
3. **Citation-chain check**: are the high-frequency works cited by the found
   papers themselves in the list?
4. **Discard check**: do the "found but not planned for use" results point
   to an uncovered sub-direction? Do not throw them away; they are the
   blind-spot clues.
5. **Recency check**: anything important from the last year? All-old results
   usually mean the keywords missed the current wave.

## Adjusting by discipline

Literature distributes differently across fields:

- **CS / AI**: arXiv preprints dominate and move fast; the last six months
  can be decisive.
- **Biomedicine**: clinical journals matter; search "clinical trial" plus
  the disease name; note trial phase.
- **Social science**: search effect sizes and designs (RCT, DID, IV)
  alongside the topic.
- **Cross-disciplinary topics**: search each discipline separately, then
  merge; a single discipline's keywords will not surface the others.
