#!/usr/bin/env python3
"""Initialize an ephemeral task workspace under .dev/tasks/<task-id>/ and summarize project registry."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict


SAFE_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists() or (candidate / ".agents").exists():
            return candidate
    return cur


def ensure_dev_gitignored(repo_root: Path) -> bool:
    gitignore = repo_root / ".gitignore"
    entry = ".dev/"
    if gitignore.is_file():
        lines = [ln.strip() for ln in gitignore.read_text(encoding="utf-8").splitlines()]
        if entry in lines or ".dev" in lines or "/.dev/" in lines:
            return False
        content = gitignore.read_text(encoding="utf-8")
        suffix = "" if content.endswith("\n") or not content else "\n"
        gitignore.write_text(f"{content}{suffix}{entry}\n", encoding="utf-8")
        return True
    gitignore.write_text(f"{entry}\n", encoding="utf-8")
    return True


def load_yaml_via_sibling(path: Path) -> Dict[str, Any]:
    dispatch_dir = Path(__file__).resolve().parents[2] / "dev-delegate" / "scripts"
    if dispatch_dir.is_dir():
        sys.path.insert(0, str(dispatch_dir))
        import codex_dispatch  # type: ignore

        return codex_dispatch.parse_simple_yaml(path.read_text(encoding="utf-8"))
    return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold .dev/tasks/<task-id>/ for dev-plan.")
    parser.add_argument("--repo-root", help="Override repository root.")
    parser.add_argument("--task-id", required=True, help="Slug such as feat-unified-theme.")
    parser.add_argument("--title", default="", help="Human-readable task title.")
    args = parser.parse_args()

    if not SAFE_TASK_ID_RE.match(args.task_id):
        print(json.dumps({"ok": False, "error": f"Invalid task-id '{args.task_id}'."}), file=sys.stderr)
        return 2

    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())
    gitignore_updated = ensure_dev_gitignored(repo_root)

    task_dir = repo_root / ".dev" / "tasks" / args.task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    title = args.title.strip() or args.task_id

    explore_file = task_dir / "explore.md"
    if not explore_file.exists():
        explore_file.write_text(
            f"# Explore: {title}\n\n"
            "## 1. Matched Project Registry Assets\n"
            "- **Style Tokens**: \n"
            "- **Config Centers**: \n"
            "- **Shared Modules / Utilities**: \n\n"
            "## 2. Call-Chain & Affected Files\n"
            "- \n\n"
            "## 3. Superseded Code / Cleanup Candidates\n"
            "- \n\n"
            "## 4. Fast Local Checks\n"
            "- \n",
            encoding="utf-8",
        )

    plan_file = task_dir / "plan.md"
    if not plan_file.exists():
        template_path = Path(__file__).resolve().parents[1] / "references" / "plan.template.md"
        template = template_path.read_text(encoding="utf-8")
        rendered = template.replace("<task-id>", args.task_id).replace("<short human-readable title>", title).replace("<Title>", title)
        plan_file.write_text(rendered, encoding="utf-8")

    registry_path = repo_root / ".agents" / "project-registry.yaml"
    registry_exists = registry_path.is_file()
    registry_data = load_yaml_via_sibling(registry_path) if registry_exists else {}

    summary = {
        "ok": True,
        "task_id": args.task_id,
        "task_dir": str(task_dir.relative_to(repo_root)),
        "explore_file": str(explore_file.relative_to(repo_root)),
        "plan_file": str(plan_file.relative_to(repo_root)),
        "gitignore_updated": gitignore_updated,
        "registry_found": registry_exists,
        "registry_hint": (
            "Loaded .agents/project-registry.yaml"
            if registry_exists
            else "WARNING: .agents/project-registry.yaml not found. Run dev-govern `init` to bootstrap asset tracking."
        ),
        "registered_assets": registry_data.get("assets", {}) if isinstance(registry_data, dict) else {},
        "docs_whitelist": registry_data.get("docs_whitelist", []) if isinstance(registry_data, dict) else [],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
