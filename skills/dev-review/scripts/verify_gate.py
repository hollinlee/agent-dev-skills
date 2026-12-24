#!/usr/bin/env python3
"""Zero-token deterministic pre-review gate: scope check, doc whitelist, cleanup verification, and anti-hardcode scan."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "team-orchestrator" / "scripts"))
from dev_contract import matches_any_pattern, read_contract

BUILTIN_HARDCODE_RULES = [
    {
        "id": "raw-hex-color",
        "pattern": r"#[0-9a-fA-F]{6}\b",
        "description": "Raw 6-digit hex color literal outside registered style_tokens files.",
        "exempt_asset_groups": ["style_tokens"],
        "applies_to_globs": ["*.css", "*.scss", "*.less", "*.tsx", "*.jsx", "*.vue", "*.svelte", "*.ts", "*.js"],
    },
    {
        "id": "hardcoded-localhost-url",
        "pattern": r"https?://(?:localhost|127\.0\.0\.1):\d+",
        "description": "Hardcoded localhost URL/port outside registered config_centers files.",
        "exempt_asset_groups": ["config_centers"],
        "applies_to_globs": ["*.ts", "*.tsx", "*.js", "*.jsx", "*.py", "*.go", "*.rs", "*.java"],
    },
]


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists() or (candidate / ".agents").exists():
            return candidate
    return cur


def get_changed_and_untracked_files(repo_root: Path) -> tuple[list[str], set[str]]:
    """Return (active_changed_or_added_files, deleted_files) relative to repo_root, excluding .dev/."""
    proc = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "--no-renames", "-uall"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git status failed: {proc.stderr.strip()}")

    active: set[str] = set()
    deleted: set[str] = set()
    for raw in proc.stdout.split("\0"):
        if not raw:
            continue
        status, rel_path = raw[:2], raw[3:]
        if rel_path.startswith(".dev/"):
            continue
        if status[1] == "D" or status == "D ":
            deleted.add(rel_path)
        else:
            active.add(rel_path)
    return sorted(active), deleted - active


def is_test_file(rel_path: str) -> bool:
    name = Path(rel_path).name.lower()
    parts = [p.lower() for p in Path(rel_path).parts]
    return (
        "tests" in parts
        or "__tests__" in parts
        or name.startswith("test_")
        or ".test." in name
        or ".spec." in name
        or name.endswith(("_test.py", "_test.go"))
    )


def get_added_lines_for_file(repo_root: Path, rel_path: str) -> list[tuple[int, str]]:
    """Return list of (line_number, line_text) for added lines in rel_path."""
    full_path = repo_root / rel_path
    if not full_path.is_file() or full_path.is_symlink():
        return []

    # Check if file is tracked in git
    ls_proc = subprocess.run(
        ["git", "--literal-pathspecs", "ls-files", "--error-unmatch", "--", rel_path],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if ls_proc.returncode != 0:
        # Untracked new file: all lines are added
        try:
            return list(enumerate(full_path.read_text(encoding="utf-8").splitlines(), start=1))
        except UnicodeDecodeError:
            return []

    diff_proc = subprocess.run(
        ["git", "--literal-pathspecs", "diff", "--no-ext-diff", "--no-color", "-U0", "HEAD", "--", rel_path],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if diff_proc.returncode != 0:
        # In a repository without HEAD even staged lines are newly added.
        if subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"], cwd=repo_root, capture_output=True, check=False
        ).returncode:
            return list(enumerate(full_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1))
        raise RuntimeError(diff_proc.stderr.strip())

    added: list[tuple[int, str]] = []
    cur_line = 0
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
    for raw in diff_proc.stdout.splitlines():
        m = hunk_re.match(raw)
        if m:
            cur_line = int(m.group(1))
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            added.append((cur_line, raw[1:]))
            cur_line += 1
        elif not raw.startswith("-"):
            cur_line += 1
    return added


def verify_cleanup_targets(repo_root: Path, cleanup_targets: list[str]) -> list[dict[str, Any]]:
    violations: list[dict[str, Any]] = []
    for raw_target in cleanup_targets:
        target = str(raw_target).strip()
        if not target or target.lower() == "none":
            continue
        if target.startswith("file:"):
            rel_p = target[len("file:") :].strip()
            if (repo_root / rel_p).exists():
                violations.append(
                    {
                        "type": "LEFTOVER_CLEANUP_FILE",
                        "target": target,
                        "file": rel_p,
                        "message": f"Scheduled cleanup file '{rel_p}' still exists on disk.",
                    }
                )
        elif target.startswith(("symbol:", "pattern:")):
            mode, spec = target.split(":", 1)
            if "::" not in spec:
                violations.append(
                    {
                        "type": "INVALID_CLEANUP_SPEC",
                        "target": target,
                        "message": "Expected format 'symbol:<path>::<Identifier>' or 'pattern:<path>::<Substring>'.",
                    }
                )
                continue
            rel_p, needle = spec.split("::", 1)
            rel_p = rel_p.strip()
            needle = needle.strip()
            fpath = repo_root / rel_p
            if not fpath.is_file():
                continue
            try:
                content = fpath.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            found = (
                bool(re.search(rf"\b{re.escape(needle)}\b", content)) if mode == "symbol" else (needle in content)
            )
            if found:
                violations.append(
                    {
                        "type": "LEFTOVER_CLEANUP_SYMBOL",
                        "target": target,
                        "file": rel_p,
                        "message": f"Scheduled cleanup {mode} '{needle}' still present in '{rel_p}'.",
                    }
                )
    return violations


def run_hardcode_scan(
    repo_root: Path,
    changed_files: list[str],
    registry: dict[str, Any],
) -> list[dict[str, Any]]:
    violations: list[dict[str, Any]] = []
    assets = registry.get("assets") or {}
    hardcode_cfg = registry.get("anti_hardcode") or {}
    enable_builtin = hardcode_cfg.get("enable_builtin_rules", True)
    custom_rules = hardcode_cfg.get("custom_rules") or []

    rules: list[dict[str, Any]] = []
    if enable_builtin:
        rules.extend(BUILTIN_HARDCODE_RULES)
    if isinstance(custom_rules, list):
        for r in custom_rules:
            if isinstance(r, dict) and r.get("id") and r.get("pattern"):
                rules.append(r)

    for rel_path in changed_files:
        if is_test_file(rel_path):
            continue
        added_lines = None
        for rule in rules:
            globs = rule.get("applies_to_globs") or ["*"]
            if not matches_any_pattern(Path(rel_path).name, globs) and not matches_any_pattern(rel_path, globs):
                continue

            exempt_groups = rule.get("exempt_asset_groups") or []
            exempt_patterns: list[str] = list(rule.get("exempt_files") or [])
            for grp in exempt_groups:
                grp_items = assets.get(grp) or []
                if isinstance(grp_items, list):
                    for item in grp_items:
                        if isinstance(item, dict) and item.get("path"):
                            exempt_patterns.append(str(item["path"]))
                        elif isinstance(item, str):
                            exempt_patterns.append(item)

            if matches_any_pattern(rel_path, exempt_patterns):
                continue

            if added_lines is None:
                added_lines = get_added_lines_for_file(repo_root, rel_path)
            regex = re.compile(str(rule["pattern"]))
            for line_no, text in added_lines:
                stripped = text.strip()
                if stripped.startswith(("//", "#", "/*", "*")):
                    continue
                if regex.search(text):
                    violations.append(
                        {
                            "type": "HARDCODE_VIOLATION",
                            "rule_id": rule["id"],
                            "file": rel_path,
                            "line": line_no,
                            "snippet": stripped[:140],
                            "message": rule.get("description", f"Matched forbidden pattern {rule['pattern']}"),
                        }
                    )
    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify diff against plan contract and project registry.")
    parser.add_argument("--repo-root", help="Override repository root.")
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--task-id", help="Task slug under .dev/tasks/<task-id>/.")
    scope.add_argument("--allowed-files", action="append", help="Quick scope, comma-separated or repeated.")
    parser.add_argument(
        "--preflight", action="store_true", help="Check the contract only. Do not inspect the diff."
    )
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())
    quick = None
    if args.allowed_files is not None:
        quick = [p.strip() for group in args.allowed_files for p in group.split(",") if p.strip()]
    try:
        fm, registry, docs_whitelist = read_contract(repo_root, args.task_id, quick)
    except (ValueError, OSError) as exc:
        issue = {"type": "INVALID_PLAN_CONTRACT", "message": str(exc)}
        print(json.dumps({"ok": False, "violation_count": 1, "violations": [issue]}, ensure_ascii=False))
        return 1
    if args.preflight:
        print(
            json.dumps(
                {
                    "ok": True,
                    "phase": "preflight",
                    "task_id": args.task_id,
                    "allowed_files": fm["allowed_files"],
                    "acceptance": fm.get("acceptance", []),
                    "fast_checks": fm.get("fast_checks", []),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    allowed_files = fm["allowed_files"]
    cleanup_targets = fm["cleanup_targets"]
    cleanup_file_paths = [t[len("file:") :] for t in cleanup_targets if t.startswith("file:")]
    violations: list[dict[str, Any]] = []
    changed_files, deleted_files = get_changed_and_untracked_files(repo_root)

    # 1. Scope check on active & deleted files
    for rel_path in changed_files:
        if not matches_any_pattern(rel_path, allowed_files):
            violations.append(
                {
                    "type": "OUT_OF_SCOPE_FILE",
                    "file": rel_path,
                    "message": f"Modified or created file '{rel_path}' is outside `allowed_files`.",
                }
            )
    for del_path in sorted(deleted_files):
        if not matches_any_pattern(del_path, allowed_files) and del_path not in cleanup_file_paths:
            violations.append(
                {
                    "type": "OUT_OF_SCOPE_DELETION",
                    "file": del_path,
                    "message": f"Deleted file '{del_path}' is neither in `allowed_files` nor `cleanup_targets`.",
                }
            )

    # 2. Markdown sprawl check (docs_whitelist)
    for rel_path in sorted(set(changed_files) | deleted_files):
        if docs_whitelist and rel_path.lower().endswith(".md") and not matches_any_pattern(rel_path, docs_whitelist):
            violations.append(
                {
                    "type": "UNAUTHORIZED_MARKDOWN_FILE",
                    "file": rel_path,
                    "message": (
                        f"Markdown file '{rel_path}' is not in `.agents/project-registry.yaml` `docs_whitelist`. "
                        "Update an existing whitelisted doc in-place or ask the human to whitelist it."
                    ),
                }
            )

    # 3. Cleanup target completion check
    violations.extend(verify_cleanup_targets(repo_root, cleanup_targets))

    # 4. Anti-hardcode scan on added diff lines
    violations.extend(run_hardcode_scan(repo_root, changed_files, registry))

    report = {
        "ok": len(violations) == 0,
        "task_id": args.task_id,
        "changed_files": changed_files,
        "deleted_files": sorted(deleted_files),
        "violation_count": len(violations),
        "violations": violations,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if not violations else 1


if __name__ == "__main__":
    sys.exit(main())
