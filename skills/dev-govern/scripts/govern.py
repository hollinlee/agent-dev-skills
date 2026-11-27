#!/usr/bin/env python3
"""Repository governance manager: bootstrap registry, validate doc whitelist & asset paths, and clean finished tasks."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


IGNORED_WALK_DIRS = {
    ".git",
    ".dev",
    ".agents",
    ".agent",
    ".claude",
    ".codex",
    ".cursor",
    "node_modules",
    "dist",
    "build",
    ".venv",
    "venv",
    "__pycache__",
    "target",
    "vendor",
}
SAFE_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists() or (candidate / ".agents").exists():
            return candidate
    return cur


def load_yaml(text: str) -> Dict[str, Any]:
    dispatch_dir = Path(__file__).resolve().parents[2] / "dev-delegate" / "scripts"
    sys.path.insert(0, str(dispatch_dir))
    import codex_dispatch  # type: ignore

    return codex_dispatch.parse_simple_yaml(text)


def ensure_gitignore_entry(repo_root: Path, entry: str = ".dev/") -> bool:
    gitignore = repo_root / ".gitignore"
    if gitignore.is_file():
        lines = [ln.strip() for ln in gitignore.read_text(encoding="utf-8").splitlines()]
        if entry in lines or entry.rstrip("/") in lines or f"/{entry}" in lines:
            return False
        raw = gitignore.read_text(encoding="utf-8")
        sep = "" if raw.endswith("\n") or not raw else "\n"
        gitignore.write_text(f"{raw}{sep}{entry}\n", encoding="utf-8")
        return True
    gitignore.write_text(f"{entry}\n", encoding="utf-8")
    return True


def cmd_init(repo_root: Path, force: bool = False) -> int:
    agents_dir = repo_root / ".agents"
    agents_dir.mkdir(parents=True, exist_ok=True)

    refs_dir = Path(__file__).resolve().parents[1] / "references"
    delegate_ref = Path(__file__).resolve().parents[2] / "dev-delegate" / "references" / "delegate.example.yaml"

    created: List[str] = []
    skipped: List[str] = []

    targets = [
        (agents_dir / "project-registry.yaml", refs_dir / "project-registry.example.yaml"),
        (agents_dir / "delegate.yaml", delegate_ref),
        (repo_root / "AGENTS.md", refs_dir / "AGENTS.example.md"),
    ]
    for dest, src in targets:
        rel = str(dest.relative_to(repo_root))
        if dest.exists() and not force:
            skipped.append(rel)
            continue
        dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        created.append(rel)

    gitignore_updated = ensure_gitignore_entry(repo_root, ".dev/")
    print(
        json.dumps(
            {
                "ok": True,
                "repo_root": str(repo_root),
                "created": created,
                "skipped_existing": skipped,
                "gitignore_updated": gitignore_updated,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _extract_asset_paths(group_val: Any) -> List[str]:
    paths: List[str] = []
    if isinstance(group_val, list):
        for item in group_val:
            if isinstance(item, str) and item.strip():
                paths.append(item.strip())
            elif isinstance(item, dict) and item.get("path"):
                paths.append(str(item["path"]).strip())
    return paths


def _has_glob(pattern: str) -> bool:
    return any(ch in pattern for ch in ("*", "?", "["))


def _matches_any(rel_path: str, patterns: List[str]) -> bool:
    return any(rel_path == p or fnmatch.fnmatch(rel_path, p) for p in patterns if p)


def find_repo_markdown_files(repo_root: Path) -> List[str]:
    found: List[str] = []
    # If scanning the skill library repo itself, ignore skills/*/SKILL.md & skills/*/references/*
    is_skill_pack_repo = (repo_root / "skills" / "dev-govern" / "SKILL.md").is_file()
    for root, dirs, files in os.walk(repo_root):
        rel_root = Path(root).relative_to(repo_root)
        dirs[:] = [
            d
            for d in dirs
            if d not in IGNORED_WALK_DIRS
            and not (is_skill_pack_repo and rel_root == Path(".") and d == "skills")
        ]
        for fname in files:
            if fname.lower().endswith(".md"):
                rel_file = (rel_root / fname).as_posix()
                if rel_file.startswith("./"):
                    rel_file = rel_file[2:]
                found.append(rel_file)
    return sorted(found)


def run_validation(repo_root: Path) -> Dict[str, Any]:
    registry_path = repo_root / ".agents" / "project-registry.yaml"
    issues: List[Dict[str, Any]] = []
    if not registry_path.is_file():
        issues.append(
            {
                "type": "MISSING_REGISTRY",
                "message": "Missing `.agents/project-registry.yaml`. Run `govern.py init`.",
            }
        )
        return {"ok": False, "issue_count": len(issues), "issues": issues}

    registry = load_yaml(registry_path.read_text(encoding="utf-8"))
    assets = registry.get("assets") or {}
    for group_name in ("style_tokens", "config_centers", "shared_modules"):
        for pat in _extract_asset_paths(assets.get(group_name)):
            if _has_glob(pat):
                matched = list(repo_root.glob(pat))
                if not matched:
                    issues.append(
                        {
                            "type": "STALE_ASSET_GLOB",
                            "group": group_name,
                            "pattern": pat,
                            "message": f"Registered asset glob '{pat}' in `{group_name}` matched 0 files.",
                        }
                    )
            else:
                if not (repo_root / pat).exists():
                    issues.append(
                        {
                            "type": "MISSING_REGISTERED_ASSET",
                            "group": group_name,
                            "path": pat,
                            "message": f"Registered asset '{pat}' in `{group_name}` does not exist.",
                        }
                    )

    docs_whitelist = [str(x).strip() for x in (registry.get("docs_whitelist") or []) if str(x).strip()]
    for doc_pat in docs_whitelist:
        if not _has_glob(doc_pat) and doc_pat not in ("README.md", "AGENTS.md"):
            if not (repo_root / doc_pat).exists():
                issues.append(
                    {
                        "type": "MISSING_WHITELISTED_DOC",
                        "path": doc_pat,
                        "message": f"Whitelisted doc '{doc_pat}' does not exist on disk.",
                    }
                )

    for md_rel in find_repo_markdown_files(repo_root):
        if not _matches_any(md_rel, docs_whitelist):
            issues.append(
                {
                    "type": "UNWHITELISTED_MARKDOWN",
                    "path": md_rel,
                    "message": (
                        f"Markdown file '{md_rel}' is not listed in `docs_whitelist` of `.agents/project-registry.yaml`."
                    ),
                }
            )

    max_lines = int(((registry.get("governance") or {}).get("agents_md_max_lines")) or 120)
    agents_md = repo_root / "AGENTS.md"
    if agents_md.is_file():
        line_count = len(agents_md.read_text(encoding="utf-8").splitlines())
        if line_count > max_lines:
            issues.append(
                {
                    "type": "AGENTS_MD_BLOAT",
                    "path": "AGENTS.md",
                    "line_count": line_count,
                    "max_lines": max_lines,
                    "message": f"AGENTS.md has {line_count} lines (budget: {max_lines}). Trim or move details to whitelisted docs.",
                }
            )

    return {
        "ok": len(issues) == 0,
        "repo_root": str(repo_root),
        "issue_count": len(issues),
        "issues": issues,
    }


def cmd_validate(repo_root: Path) -> int:
    report = run_validation(repo_root)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


def cmd_status(repo_root: Path) -> int:
    tasks_root = repo_root / ".dev" / "tasks"
    tasks: List[Dict[str, Any]] = []
    if tasks_root.is_dir():
        for entry in sorted(tasks_root.iterdir()):
            if not entry.is_dir():
                continue
            state_file = entry / "state.json"
            state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
            tasks.append(
                {
                    "task_id": entry.name,
                    "has_explore": (entry / "explore.md").is_file(),
                    "has_plan": (entry / "plan.md").is_file(),
                    "implement_runs": state.get("implement_runs", 0),
                    "shards": sorted((state.get("shards") or {}).keys()),
                    "rework_count": state.get("rework_count", 0),
                    "review_round": state.get("review_round", 0),
                    "last_review_verdict": state.get("last_review_verdict"),
                    "escalated": state.get("escalated", False),
                    "escalation_reason": state.get("escalation_reason"),
                }
            )
    print(json.dumps({"ok": True, "active_task_count": len(tasks), "tasks": tasks}, indent=2, ensure_ascii=False))
    return 0


def cmd_finish(repo_root: Path, task_id: str) -> int:
    if not SAFE_TASK_ID_RE.match(task_id):
        print(json.dumps({"ok": False, "error": f"Invalid task_id '{task_id}'."}), file=sys.stderr)
        return 2
    task_dir = repo_root / ".dev" / "tasks" / task_id
    removed = False
    if task_dir.is_dir():
        shutil.rmtree(task_dir)
        removed = True

    validation = run_validation(repo_root)
    result = {
        "ok": validation["ok"],
        "task_id": task_id,
        "drafts_removed": removed,
        "validation": validation,
        "post_acceptance_reminders": [
            "Register any newly created shared components, style tokens, or config modules in .agents/project-registry.yaml.",
            "Update affected canonical docs in `docs_whitelist` in-place (never add unwhitelisted .md files).",
        ],
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if validation["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Project asset registry & markdown hygiene manager.")
    parser.add_argument("--repo-root", help="Override repository root.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    init_p = sub.add_parser("init", help="Bootstrap .agents/project-registry.yaml, delegate.yaml, and AGENTS.md.")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing files.")

    sub.add_parser("validate", help="Audit registered asset paths, markdown whitelist, and AGENTS.md line budget.")
    sub.add_parser("status", help="List active tasks under .dev/tasks/.")

    fin_p = sub.add_parser("finish", help="Delete .dev/tasks/<task-id>/ drafts after human acceptance and run validate.")
    fin_p.add_argument("--task-id", required=True)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())

    if args.subcommand == "init":
        return cmd_init(repo_root, force=args.force)
    if args.subcommand == "validate":
        return cmd_validate(repo_root)
    if args.subcommand == "status":
        return cmd_status(repo_root)
    if args.subcommand == "finish":
        return cmd_finish(repo_root, args.task_id)
    return 2


if __name__ == "__main__":
    sys.exit(main())
