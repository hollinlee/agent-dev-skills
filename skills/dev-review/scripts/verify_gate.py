#!/usr/bin/env python3
"""Zero-token deterministic pre-review gate: scope check, doc whitelist, cleanup verification, and anti-hardcode scan."""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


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


def load_yaml(text: str) -> Dict[str, Any]:
    dispatch_dir = Path(__file__).resolve().parents[2] / "dev-delegate" / "scripts"
    sys.path.insert(0, str(dispatch_dir))
    import codex_dispatch  # type: ignore

    return codex_dispatch.parse_simple_yaml(text)


def extract_frontmatter(md_text: str) -> Tuple[Dict[str, Any], Optional[str]]:
    lines = md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, "Missing YAML frontmatter opening '---' in plan.md."
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, "Missing YAML frontmatter closing '---' in plan.md."
    fm_text = "\n".join(lines[1:end_idx])
    return load_yaml(fm_text), None


def get_changed_and_untracked_files(repo_root: Path) -> Tuple[List[str], Set[str]]:
    """Return (active_changed_or_added_files, deleted_files) relative to repo_root, excluding .dev/."""
    proc = subprocess.run(
        ["git", "status", "--porcelain", "-uall"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git status failed: {proc.stderr.strip()}")

    active: Set[str] = set()
    deleted: Set[str] = set()
    for raw in proc.stdout.splitlines():
        if len(raw) < 4:
            continue
        status = raw[:2]
        path_part = raw[3:].strip()
        if " -> " in path_part:
            old_p, new_p = path_part.split(" -> ", 1)
            old_p = old_p.strip().strip('"')
            new_p = new_p.strip().strip('"')
            if not old_p.startswith(".dev/"):
                deleted.add(old_p)
            if not new_p.startswith(".dev/"):
                active.add(new_p)
            continue
        rel_path = path_part.strip('"')
        if rel_path.startswith(".dev/"):
            continue
        if "D" in status:
            deleted.add(rel_path)
        else:
            active.add(rel_path)
    return sorted(active), deleted


def matches_any_pattern(rel_path: str, patterns: List[str]) -> bool:
    for pat in patterns:
        norm = pat.strip()
        if not norm:
            continue
        if rel_path == norm or fnmatch.fnmatch(rel_path, norm):
            return True
    return False


def is_test_file(rel_path: str) -> bool:
    name = Path(rel_path).name.lower()
    parts = [p.lower() for p in Path(rel_path).parts]
    return (
        "tests" in parts
        or "__tests__" in parts
        or name.startswith("test_")
        or ".test." in name
        or ".spec." in name
        or name.endswith("_test.py")
        or name.endswith("_test.go")
    )


def get_added_lines_for_file(repo_root: Path, rel_path: str) -> List[Tuple[int, str]]:
    """Return list of (line_number, line_text) for added lines in rel_path."""
    full_path = repo_root / rel_path
    if not full_path.is_file():
        return []

    # Check if file is tracked in git
    ls_proc = subprocess.run(
        ["git", "ls-files", "--error-unmatch", rel_path],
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
        ["git", "diff", "-U0", "HEAD", "--", rel_path],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if diff_proc.returncode != 0:
        # Fallback when repo has no HEAD commit yet
        diff_proc = subprocess.run(
            ["git", "diff", "-U0", "--", rel_path],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )

    added: List[Tuple[int, str]] = []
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


def verify_cleanup_targets(repo_root: Path, cleanup_targets: List[str]) -> List[Dict[str, Any]]:
    violations: List[Dict[str, Any]] = []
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
        elif target.startswith("symbol:") or target.startswith("pattern:"):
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
                bool(re.search(rf"\b{re.escape(needle)}\b", content))
                if mode == "symbol"
                else (needle in content)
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
    changed_files: List[str],
    registry: Dict[str, Any],
) -> List[Dict[str, Any]]:
    violations: List[Dict[str, Any]] = []
    assets = registry.get("assets") or {}
    hardcode_cfg = registry.get("anti_hardcode") or {}
    enable_builtin = hardcode_cfg.get("enable_builtin_rules", True)
    custom_rules = hardcode_cfg.get("custom_rules") or []

    rules: List[Dict[str, Any]] = []
    if enable_builtin:
        rules.extend(BUILTIN_HARDCODE_RULES)
    if isinstance(custom_rules, list):
        for r in custom_rules:
            if isinstance(r, dict) and r.get("id") and r.get("pattern"):
                rules.append(r)

    for rel_path in changed_files:
        if is_test_file(rel_path):
            continue
        added_lines = get_added_lines_for_file(repo_root, rel_path)
        if not added_lines:
            continue

        for rule in rules:
            globs = rule.get("applies_to_globs") or ["*"]
            if not matches_any_pattern(Path(rel_path).name, globs) and not matches_any_pattern(rel_path, globs):
                continue

            exempt_groups = rule.get("exempt_asset_groups") or []
            exempt_patterns: List[str] = list(rule.get("exempt_files") or [])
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

            regex = re.compile(str(rule["pattern"]))
            for line_no, text in added_lines:
                stripped = text.strip()
                if stripped.startswith("//") or stripped.startswith("#") or stripped.startswith("/*") or stripped.startswith("*"):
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


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Verify diff against plan contract and project registry.")
    parser.add_argument("--repo-root", help="Override repository root.")
    parser.add_argument("--task-id", required=True, help="Task slug under .dev/tasks/<task-id>/.")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())
    plan_path = repo_root / ".dev" / "tasks" / args.task_id / "plan.md"
    if not plan_path.is_file():
        print(
            json.dumps({"ok": False, "error": f"Contract not found: {plan_path}"}, indent=2),
            file=sys.stderr,
        )
        return 2

    fm, fm_err = extract_frontmatter(plan_path.read_text(encoding="utf-8"))
    if fm_err:
        print(json.dumps({"ok": False, "error": fm_err}, indent=2))
        return 1

    registry_path = repo_root / ".agents" / "project-registry.yaml"
    registry: Dict[str, Any] = (
        load_yaml(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {}
    )
    docs_whitelist: List[str] = [
        str(x) for x in (registry.get("docs_whitelist") or ["README.md", "AGENTS.md"])
    ]

    allowed_files = [str(x) for x in (fm.get("allowed_files") or []) if str(x).strip()]
    cleanup_targets = [str(x) for x in (fm.get("cleanup_targets") or []) if str(x).strip()]
    cleanup_file_paths = [
        t[len("file:") :].strip() for t in cleanup_targets if t.startswith("file:")
    ]

    violations: List[Dict[str, Any]] = []
    if not allowed_files:
        violations.append(
            {
                "type": "INVALID_PLAN_CONTRACT",
                "message": "plan.md frontmatter must declare non-empty `allowed_files`.",
            }
        )

    changed_files, deleted_files = get_changed_and_untracked_files(repo_root)

    # 1. Scope check on active & deleted files
    effective_allowed = allowed_files + cleanup_file_paths
    for rel_path in changed_files:
        if not matches_any_pattern(rel_path, effective_allowed):
            violations.append(
                {
                    "type": "OUT_OF_SCOPE_FILE",
                    "file": rel_path,
                    "message": f"Modified or created file '{rel_path}' is outside plan.md `allowed_files`.",
                }
            )
    for del_path in sorted(deleted_files):
        if not matches_any_pattern(del_path, effective_allowed):
            violations.append(
                {
                    "type": "OUT_OF_SCOPE_DELETION",
                    "file": del_path,
                    "message": f"Deleted file '{del_path}' is neither in `allowed_files` nor `cleanup_targets`.",
                }
            )

    # 2. Markdown sprawl check (docs_whitelist)
    for rel_path in changed_files:
        if rel_path.lower().endswith(".md") and not matches_any_pattern(rel_path, docs_whitelist):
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
