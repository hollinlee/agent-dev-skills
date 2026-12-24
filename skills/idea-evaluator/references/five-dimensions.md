# Five ways to strengthen an improvement idea

Use the relevant dimensions to discover comparisons and trade-offs. A
single meaningful improvement can carry a project. For an observation,
explanation or theoretical result, start with what it changes in our
understanding. There is no obligation to improve a performance metric.

## Higher (Effectiveness)

### Definition

Improves accuracy, quality, or effectiveness metrics over the
strongest current baseline.

### Canonical entry strategies

- **Information or modality augmentation**. Does the baseline ignore
  an input signal that would help? Example: Text-to-SQL models using
  only schema plus query could also be tested with data distribution
  summaries or domain documents.
- **Feedback-driven refinement**. Can execution feedback (compiler
  errors, runtime exceptions, test failures) drive iterative
  self-correction? Example: test whether code-generation success rates improve
  when errors from the execution environment are returned to the
  agent for self-reflection.
- **Error-driven root-cause analysis**. Run the baseline, cluster
  failures, identify the dominant failure mode, and build a module
  that targets it. Example: if Text-to-SQL failures concentrate on
  complex JOIN operations, design a sub-agent that decomposes JOIN
  logic.

### What to compare

With inputs, model and total budget fixed, which errors disappear and which new errors appear? Separate improvement in candidate coverage from improvement in final selection.

## Faster (Efficiency)

### Definition

Reduces wall-clock time, token cost, memory footprint, or compute
budget while preserving effectiveness.

### Canonical entry strategies

- **Caching and experience reuse**. Cache successful trajectories so
  repeated tasks do not replan from scratch. Example: an LLM agent
  that retrieves and reuses past successful plans for similar tasks.
- **Parallelisation and decoupling**. Break a long serial pipeline into
  independent sub-tasks handled by specialised agents running in
  parallel. Example: a multi-agent data-analysis framework with one
  agent per step (ingestion, transformation, visualisation).
- **Early exit and dynamic routing**. Route simple cases to cheap
  models, escalate only hard cases. Example: a cascade that uses a
  small model for filtering and only invokes a large model on
  ambiguous instances.

### What to compare

Compare end-to-end latency or throughput on the same workload at comparable quality. Include cache misses, setup costs and tail behavior. Identify the workload at which the trade-off changes.

## Stronger (Robustness and Generalisation)

### Definition

Maintains performance under noise, out-of-distribution inputs, or
cross-domain transfer.

### Canonical entry strategies

- **Noise tolerance and fault tolerance**. Handle malformed or
  ambiguous inputs gracefully. Example: intent-clarification modules
  that ask users for disambiguation instead of failing silently.
- **Exception recovery**. Detect API failures, unexpected outputs, or
  tool crashes and retry with alternatives. Example: an agent that
  falls back to a simpler tool when the primary one returns an
  unexpected response.
- **Decoupled representations**. Separate general reasoning from
  domain-specific knowledge so the same reasoning module transfers
  zero-shot to new domains.

### What to compare

Name the shift the design should resist. Compare clean and shifted inputs, report both the absolute performance and change, and check who loses under the new policy.

## Cheaper (Data or Solution Cost)

### Definition

Reduces data annotation cost, training cost, or deployment cost while
preserving effectiveness.

### Canonical entry strategies

- **LLM-based data synthesis**. Use a strong foundation model to
  synthesise labelled training data or simulate agent trajectories,
  reducing human annotation demand.
- **Active learning with human in the loop**. Select the smallest set
  of samples for human review that maximises model improvement,
  rather than annotating the whole corpus.
- **Knowledge distillation**. Distill a large model's reasoning paths
  into a small deployable model, preserving accuracy at lower
  inference cost.

### What to compare

Account for annotation, training, serving and quality control over a stated usage horizon. If costs move from one phase to another, estimate where the investment pays back.

## Broader (Cross-Domain and Unification)

### Definition

Transplants a mature idea from one domain to another, or unifies a
fragmented set of tasks under a single framework.

### Canonical entry strategies

- **Cross-domain transplantation**. Take a mature technique from one
  field and apply it to another. Example: database query optimisers
  bring cost estimation and plan caching to LLM-agent planning.
- **Generalisation and unification**. Unify a family of tasks (Text
  to SQL, Text to Python, Text to Chart) under a single data-agent
  framework with one shared underlying structure.

### What to compare

Identify the shared structure and a boundary case. Hold out a setting during development. Compare with a specialized approach and account for any new adaptation work.

## If the researcher requests scores

Agree on what matters in the decision and use the same criteria for
each candidate. If a 1–10 rating is useful, define its meaning. For
example, 1 can mean little expected benefit on this criterion, 5 a useful
but limited gain, and 10 a gain that would change the decision. Explain
the judgment in words. Mark irrelevant criteria N/A and missing grounds
unknown. Never convert missing evidence to a neutral score.

Keep **potential** and **confidence** separate. A principled but untested
mechanism can have high potential. State the predicted direction, why,
what alternative also predicts it, and a test. Do not invent a gain or
translate a rating into a publication probability. Report the observed
comparison separately, especially if it contradicts expectations.

## Attribution

When the proposed change also adds routing, post-processing, stronger
models or favorable samples, credit the measured change only to the
tested combination. Isolate the component under matched conditions.
If that is infeasible, identify what remains uncertain and consider
whether the system-level result still answers the researcher's question.
