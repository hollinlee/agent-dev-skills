---
name: dev-review
description: >-
  Run zero-token deterministic diff gates (scope boundaries, unauthorized markdown ban,
  dead-code cleanup verification, and anti-hardcode checks) followed by an independent
  read-only Astra code review via dev-delegate, with bounded rework loops and human
  escalation. Use after Sol completes implementation or rework.
---

# `dev-review` — Deterministic Diff Gates + Independent Astra Code Review

`dev-review` enforces a strict two-stage audit before handing work back to the human for real-world acceptance (**Human Gate 2**):
1. **Stage A — Deterministic Script Gate (0 Tokens)**: Hard structural checks via [verify_gate.py](./scripts/verify_gate.py).
2. **Stage B — Independent Contextual Review (`Astra` via `codex exec --sandbox read-only`)**: Logic, architecture, edge cases, and reuse quality.

## Workflow Steps

### Step 1: Run Deterministic Pre-Review Gate
Always run `verify_gate.py` **before** calling Astra—do not waste review tokens on diffs that violate contract boundaries or leave dead code behind:

```bash
python3 skills/dev-review/scripts/verify_gate.py --task-id <task-id>
```

What `verify_gate.py` enforces:
- **Allowed Scope**: Every modified/untracked file (outside `.dev/`) must match `allowed_files` in `.dev/tasks/<task-id>/plan.md`.
- **Markdown Sprawl Ban**: Any created/modified `.md` file must appear in `docs_whitelist` of `.agents/project-registry.yaml`.
- **Cleanup Target Verification**: Every `file:<path>` or `symbol:<path>::<Name>` in `cleanup_targets` must actually be removed.
- **Anti-Hardcode Diff Scan**: Added lines in non-token, non-config source files are checked against registered anti-hardcode patterns (such as raw hex colors outside `style_tokens` or hardcoded localhost URLs outside `config_centers`).

If `verify_gate.py` fails:
- If the failure is an accidental omission by Sol (e.g., forgot to delete a `cleanup_target` or used a raw hex color), send the JSON violation report directly back to Sol via `dev-delegate` (`--role implement --resume`).
- If fixing the failure legitimately requires touching files outside `allowed_files`, **escalate to the human** to approve scope expansion.

### Step 2: Independent Astra Code Review (`readonly`)
Once `verify_gate.py` returns `"ok": true`, invoke **GPT Astra** in a fresh, read-only sandbox:

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role review \
  --prompt "Audit current git diff against .dev/tasks/<task-id>/plan.md and .agents/project-registry.yaml."
```

### Step 3: Bounded Rework Loop & Circuit Breaker
Handle Astra's verdict from `codex_dispatch.py`:
- **`VERDICT: PASS`**: Proceed to **Human Gate 2**—summarize what changed, how to run/experience the feature, and wait for the user's real-world verification before running `dev-govern finish`.
- **`VERDICT: CHANGES_REQUESTED` with `"escalate_to_human": false` (`rework_count < max_rework_rounds`)**:
  - Dispatch Sol (`--role implement --resume`) referencing `.dev/tasks/<task-id>/review-round-<N>.md`.
  - After Sol finishes, re-run **Step 1 (`verify_gate.py`)** and **Step 2 (`Astra review`)**.
- **`"escalate_to_human": true` (`rework_count >= max_rework_rounds` or `ESCALATE_TO_HUMAN`)**:
  - **STOP automatic looping immediately.** Present a concise root-cause brief to the human with the conflicting requirements or unresolved bug and concrete options.
