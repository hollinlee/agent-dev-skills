---
name: dev-plan
description: >-
  Explore the codebase against the Project Asset Registry, draft a bounded Change Contract
  with mandatory reuse and dead-code cleanup targets, run an independent Astra design critique
  via dev-delegate, and align with the human before any code is written. Use at the start of
  any feature, refactor, or non-trivial bug fix.
---

# `dev-plan` — Asset-Aware Exploration, Contract Planning & Astra Critique

`dev-plan` runs in the primary **Gemini Carbon** session. It combines read-only repository exploration, contract drafting, independent **GPT Astra** design critique, and **Human Gate 1** approval into one disciplined flow. **Do not modify any source files during `dev-plan`.**

## Workflow Steps

### Step 1: Initialize Ephemeral Task Workspace & Load Asset Registry
Scaffold `.dev/tasks/<task-id>/` (automatically ensuring `.dev/` is ignored by Git) and inspect registered project assets:

```bash
python3 skills/dev-plan/scripts/init_task.py --task-id <task-id> --title "<short title>"
```
*(Adjust `skills/...` to `.agents/skills/...` when installed in a target project. If `.agents/project-registry.yaml` does not exist yet, run `dev-govern` `init` first.)*

### Step 2: Built-in Read-Only Exploration (`explore.md`)
Before proposing a solution, perform a read-only investigation and record concise findings in `.dev/tasks/<task-id>/explore.md`:
1. **Asset Registry Match**: Identify exact **style token files**, **central config schemas**, and **shared utilities/components** in `.agents/project-registry.yaml` that apply to this request. Never allow ad-hoc inline styles or hardcoded constants when a central source exists.
2. **Call-Chain & Impact Map**: Trace entry points, callers, and data flow for the affected feature.
3. **Deprecation & Dead-Code Candidates**: List every legacy helper, old CSS/style rule, unused export, or superseded config key that will become obsolete once the new change lands.
4. **Fast Validation Discovery**: Confirm exact lightweight commands (`lint`, `typecheck`, single-file unit test) that run in seconds during implementation.

### Step 3: Draft the Change Contract (`plan.md`)
Populate `.dev/tasks/<task-id>/plan.md` following [plan.template.md](./references/plan.template.md).
- **YAML Frontmatter (Machine-Checked by `dev-review`)**:
  - `allowed_files`: Exact file paths or narrow globs Sol is permitted to create/modify. (Never include unwhitelisted `.md` files unless updating an existing entry in `docs_whitelist`.)
  - `must_reuse`: Concrete `path#symbol_or_token` entries Sol must import/consume.
  - `cleanup_targets`: Files (`file: path`) or symbols/patterns (`symbol: path::Identifier`) that MUST be deleted as part of this task, or `[]` if strictly additive.
  - `fast_checks`: Lightweight commands Sol is allowed to run mid-coding.
- **Human-Readable Body**: Focus on **external behavior changes**, **architectural trade-offs**, **reuse/config mapping**, and **explicit out-of-scope boundaries**—never dump hundreds of lines of implementation code into `plan.md`.

### Step 4: Independent Design Critique by Astra (`readonly`)
Dispatch the draft `plan.md` to **GPT Astra** in a clean, read-only sandbox:

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role critique \
  --prompt "Review .dev/tasks/<task-id>/explore.md and .dev/tasks/<task-id>/plan.md."
```

- **`VERDICT: FUNDAMENTAL_DISAGREEMENT` (`escalate_to_human: true`)**: Stop immediately and present Carbon's design alongside Astra's alternative with pros/cons so the user can choose.
- **`VERDICT: REVISE`**: Update `.dev/tasks/<task-id>/plan.md` to incorporate valid reuse, scope, or edge-case improvements (at most 1 revision pass before presenting to the human).
- **`VERDICT: APPROVED`**: Proceed to Human Gate 1.

### Step 5: Human Gate 1 (Approval Before Coding)
Present a crisp, readable briefing to the user:
1. Core design & behavior change summary
2. Reused config/style/shared assets & scheduled dead-code cleanups
3. Key adjustments made from Astra's critique (if any)
4. Allowed file scope

**Wait for explicit human confirmation** before invoking `dev-delegate` (`--role implement`).
