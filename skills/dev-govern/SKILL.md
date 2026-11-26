---
name: dev-govern
description: >-
  Bootstrap and maintain .agents/project-registry.yaml (style tokens, config centers,
  shared modules, and markdown whitelist), enforce AGENTS.md brevity, audit stale links
  or stray docs, and clean up .dev/tasks/<task-id>/ construction drafts after human
  acceptance. Use when onboarding a repository, closing an accepted task, or auditing hygiene.
---

# `dev-govern` — Asset Registry Steward & Post-Acceptance Cleanup

`dev-govern` prevents long-term repository entropy: bloated `AGENTS.md` files, duplicated helpers that nobody registered, stale asset paths, unauthorized `.md` sprawl, and leftover `.dev/tasks/` drafts.

## Commands ([govern.py](./scripts/govern.py))

### 1. Onboard a Repository (`init`)
Bootstrap `.agents/project-registry.yaml`, `.agents/delegate.yaml`, a concise `AGENTS.md`, and `.gitignore` protection for `.dev/`:

```bash
python3 skills/dev-govern/scripts/govern.py init
```
After `init`, scan the target repository once to populate real paths under `assets.style_tokens`, `assets.config_centers`, `assets.shared_modules`, and `docs_whitelist` in `.agents/project-registry.yaml`.

### 2. Post-Acceptance Task Closure (`finish`) — Run After Human Gate 2
**Only run `finish` after the human has tested and accepted the change:**

```bash
python3 skills/dev-govern/scripts/govern.py finish --task-id <task-id>
```

Closure checklist performed during `finish`:
1. If the completed task introduced a **new shared component/helper**, **new config center**, or **new theme token file**, register it in `.agents/project-registry.yaml`.
2. If user-facing or architectural behavior changed, **update the relevant existing file in `docs_whitelist` in-place** (never invent a new unwhitelisted `.md` file).
3. `govern.py finish` deletes `.dev/tasks/<task-id>/` so construction drafts never linger, then runs `validate` to confirm clean repository health.

### 3. Repository Hygiene Audit (`validate`)
Verify that all registered asset paths exist, no unwhitelisted `.md` files exist, and `AGENTS.md` stays within its line budget (default 120 lines):

```bash
python3 skills/dev-govern/scripts/govern.py validate
```

### 4. Active Task Board (`status`)
Inspect all in-flight tasks under `.dev/tasks/` (current review round, rework count, and escalation flags):

```bash
python3 skills/dev-govern/scripts/govern.py status
```
