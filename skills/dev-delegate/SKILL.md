---
name: dev-delegate
description: >-
  Dispatch bounded sub-tasks (plan critique, code implementation, or independent code review)
  to Astra or Sol via codex-cli with OS-level sandboxing, per-role session tracking, clean
  artifact capture, and circuit-breaker escalation. Use when delegating implementation to Sol
  after human plan approval, or as the underlying CLI transport for dev-plan and dev-review.
---

# `dev-delegate` — Codex CLI Role Dispatcher & Bounded Implementation

`dev-delegate` bridges the primary orchestrator session (**Gemini Carbon**) with external **`codex-cli`** workers (**GPT Astra** for design critique & review, **Sol** for code implementation). Never improvise raw `codex exec` flags in the shell; always go through [codex_dispatch.py](./scripts/codex_dispatch.py) so sandbox policies, role sessions, rework counters, and clean outputs are enforced deterministically.

## Role & Sandbox Matrix

| Role | Target Agent | Codex Sandbox | Permitted Actions | Verdict / Status Footer |
| :--- | :--- | :--- | :--- | :--- |
| `critique` | `astra` | `read-only` | Read repo, registry, and draft `plan.md`; critique design | `VERDICT: APPROVED \| REVISE \| FUNDAMENTAL_DISAGREEMENT` |
| `implement` | `sol` | `workspace-write` | Edit `allowed_files`, remove `cleanup_targets`, run `fast_checks` | `STATUS: COMPLETED \| BLOCKED_SCOPE_BREACH \| BLOCKED_ERROR` |
| `review` | `astra` | `read-only` | Inspect `plan.md` + `git diff` in a clean context | `VERDICT: PASS \| CHANGES_REQUESTED \| ESCALATE_TO_HUMAN` |

## Commands

### 1. Environment & Profile Check (`doctor`)
Run before the first delegation in a session or if dispatch fails:

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py doctor
```
*(When installed under `.agents/skills/`, adjust path to `.agents/skills/dev-delegate/scripts/codex_dispatch.py`.)*

### 2. Bounded Implementation (`--role implement`)
Only invoke `--role implement` **after the human has approved `.dev/tasks/<task-id>/plan.md`** (or during an automated review rework round `<= max_rework_rounds`):

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role implement \
  --prompt "Implement the approved contract in .dev/tasks/<task-id>/plan.md."
```

For targeted rework after `dev-review` returns `CHANGES_REQUESTED`, pass `--resume` so Sol continues its existing implementation thread without re-scanning the repository:

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role implement \
  --resume \
  --prompt "Address all findings in .dev/tasks/<task-id>/review-round-1.md while staying strictly inside allowed_files."
```

### 3. Critique & Review Transport (`--role critique` / `--role review`)
Used by `dev-plan` and `dev-review`. Runs `codex exec --sandbox read-only` so Astra cannot modify workspace files:

```bash
python3 skills/dev-delegate/scripts/codex_dispatch.py run \
  --task-id <task-id> \
  --role critique \
  --prompt "Critique .dev/tasks/<task-id>/plan.md against .agents/project-registry.yaml."
```

## Handling Escalations (Mandatory Stop Rules)

Inspect the JSON object printed by `codex_dispatch.py`. If `"escalate_to_human": true` is returned, **STOP all automated retries immediately** and present a structured decision brief to the user:

1. **`BLOCKED_SCOPE_BREACH`**: Sol determined the task cannot be completed without modifying files or central configs outside `allowed_files`. Ask the user whether to expand the plan scope or change approach.
2. **`FUNDAMENTAL_DISAGREEMENT`**: Astra disagreed with the core architecture of `plan.md`. Present Carbon's proposal vs. Astra's counter-proposal with trade-offs for the user to choose.
3. **Circuit Breaker (`rework_count > max_rework_rounds`, default `2`)**: Sol and Astra failed to converge after 2 rework rounds. Summarize the remaining diff and exact point of contention for human judgment.

## Configuration

Role-to-Codex mapping is read from `.agents/delegate.yaml` (project) or `~/.config/agent-dev-skills/delegate.yaml` (global). See [delegate.example.yaml](./references/delegate.example.yaml) for `profile`, `model`, and `extra_args` options.
