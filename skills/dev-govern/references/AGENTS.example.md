# Project Agent Guidelines

This repository uses structured multi-agent workflows (`dev-plan` -> `dev-delegate` -> `dev-review` -> `dev-govern`).

## Core Invariants

1. **Single Source of Truth**: Before planning or editing code, read `.agents/project-registry.yaml` for canonical style tokens, central config modules, and shared utilities. Never hardcode colors, magic constants, or duplicate existing helpers.
2. **Zero Dead-Code Residue**: Every replacement or refactor must declare superseded files/symbols in `cleanup_targets` and delete them in the same change.
3. **Zero Markdown Sprawl**: Ephemeral exploration, plans, and reviews belong strictly in `.dev/tasks/<task-id>/` (gitignored and deleted on acceptance). Permanent Markdown files are restricted to `docs_whitelist` in `.agents/project-registry.yaml`—update existing docs in-place rather than creating new `.md` files.
4. **Bounded Validation**: Run only fast targeted checks (`lint`, `typecheck`, unit tests) mid-implementation; reserve heavy full-repo suites for final verification.
