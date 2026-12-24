#!/usr/bin/env python3
"""Audit local Markdown links and identify documentation to recheck after changes."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "team-orchestrator" / "scripts"))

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

MD_LINK_RE = re.compile(r"""\[[^\]]*\]\((<[^>]+>|[^)\s]+)(?:\s+["'][^"']*["'])?\)""")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
CODE_PATH_RE = re.compile(
    r"^(?:\./)?(?:[\w.-]+/)+[\w.-]+\.(?:py|ts|tsx|js|jsx|mjs|cjs|css|scss|less|html|json|yaml|yml|toml|sh|go|rs|java|kt|rb|php|sql|md)$"
)
H1_RE = re.compile(r"^\s*#\s+(.+?)\s*$")
PLACEHOLDER_CHARS = set("<>*{}$|")


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists() or (candidate / ".agents").exists():
            return candidate
    return cur


def load_yaml(text: str) -> dict[str, Any]:
    import dev_contract  # type: ignore

    return dev_contract.parse_simple_yaml(text)


def find_repo_markdown_files(repo_root: Path) -> list[str]:
    found: list[str] = []
    for root, dirs, files in os.walk(repo_root):
        rel_root = Path(root).relative_to(repo_root)
        dirs[:] = [d for d in dirs if d not in IGNORED_WALK_DIRS]
        for fname in files:
            if fname.lower().endswith(".md"):
                rel_file = (rel_root / fname).as_posix()
                rel_file = rel_file.removeprefix("./")
                found.append(rel_file)
    return sorted(found)


def _strip_fenced_code_blocks(lines: list[str]) -> list[tuple[int, str]]:
    """Keep original line numbers and respect nested, shorter fence examples."""
    result = []
    fence = ""
    for idx, line in enumerate(lines, start=1):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if fence:
            if marker and marker[1].startswith(fence) and not line[marker.end():].strip():
                fence = ""
        elif marker:
            fence = marker[1]
        else:
            result.append((idx, line))
    return result


def _resolve_relative_target(repo_root: Path, doc_path: Path, raw_target: str) -> Path | None:
    clean = raw_target.strip().strip("<>")
    if clean.startswith(("#", "//")) or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", clean):
        return None
    clean = clean.split("#", 1)[0].split("?", 1)[0].strip()
    if not clean:
        return None
    if any(ch in clean for ch in PLACEHOLDER_CHARS):
        return None
    clean = unquote(clean)
    if clean.startswith("/"):
        return (repo_root / clean.lstrip("/")).resolve()
    return (doc_path.parent / clean).resolve()


def run_docs_audit(
    repo_root: Path,
    with_drift: bool = False,
    max_doc_lines: int | None = None,
    base_ref: str | None = None,
) -> dict[str, Any]:
    registry_path = repo_root / ".agents" / "project-registry.yaml"
    registry: dict[str, Any] = {}
    if registry_path.is_file():
        registry = load_yaml(registry_path.read_text(encoding="utf-8"))

    governance = registry.get("governance") or {}
    line_budget = int(governance.get("doc_max_lines", 400) if max_doc_lines is None else max_doc_lines)
    if line_budget < 1:
        raise ValueError("Line budget must be positive.")

    if not repo_root.is_dir():
        raise ValueError(f"Missing repository directory: {repo_root}")
    md_files = find_repo_markdown_files(repo_root)
    docs_inventory: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    title_map: dict[str, list[str]] = {}
    doc_contents: dict[str, str] = {}

    for rel in md_files:
        abs_path = repo_root / rel
        try:
            text = abs_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            issues.append({"type": "UNREADABLE_DOC", "path": rel, "message": str(exc)})
            continue
        doc_contents[rel] = text
        raw_lines = text.splitlines()
        line_count = len(raw_lines)
        non_empty = [ln for ln in raw_lines if ln.strip()]

        visible_lines = _strip_fenced_code_blocks(raw_lines)
        h1_title: str | None = None
        for _, ln in visible_lines:
            m = H1_RE.match(ln)
            if m:
                h1_title = m.group(1).strip()
                break

        check_structure = abs_path.name.lower() != "agents.md"
        if h1_title and check_structure:
            norm_title = re.sub(r"\s+", " ", h1_title).lower()
            title_map.setdefault(norm_title, []).append(rel)

        docs_inventory.append(
            {
                "path": rel,
                "lines": line_count,
                "bytes": len(text.encode("utf-8")),
                "h1_title": h1_title,
            }
        )

        if check_structure and len(non_empty) <= 2:
            warnings.append(
                {
                    "type": "EMPTY_DOC",
                    "path": rel,
                    "lines": line_count,
                    "message": f"Markdown '{rel}' is nearly empty ({len(non_empty)} non-empty lines).",
                }
            )

        if check_structure and line_count > line_budget:
            warnings.append(
                {
                    "type": "OVERSIZED_DOC",
                    "path": rel,
                    "lines": line_count,
                    "max_lines": line_budget,
                    "message": f"Markdown '{rel}' has {line_count} lines (budget: {line_budget}). Consider trimming or splitting cleanly.",
                }
            )

        # Check relative links and stale inline code path references
        seen_broken_links: set[tuple[int, str]] = set()
        seen_stale_refs: set[tuple[int, str]] = set()
        for line_no, ln in visible_lines:
            for link_match in MD_LINK_RE.finditer(INLINE_CODE_RE.sub("", ln)):
                raw_target = link_match.group(1)
                resolved = _resolve_relative_target(repo_root, abs_path, raw_target)
                if resolved is not None and not resolved.exists():
                    key = (line_no, raw_target)
                    if key not in seen_broken_links:
                        seen_broken_links.add(key)
                        issues.append(
                            {
                                "type": "BROKEN_LINK",
                                "path": rel,
                                "line": line_no,
                                "target": raw_target,
                                "message": f"Broken relative link '{raw_target}' at {rel}:{line_no}.",
                            }
                        )

            for code_match in INLINE_CODE_RE.finditer(ln):
                token = code_match.group(1).strip()
                if not token or any(ch in token for ch in PLACEHOLDER_CHARS):
                    continue
                if token.startswith(("~", "/")):
                    continue
                if not CODE_PATH_RE.match(token):
                    continue
                candidate_rel = token.removeprefix("./")
                # Avoid flagging illustrative paths from unrelated projects.
                top_dir = candidate_rel.split("/", 1)[0]
                if not (repo_root / top_dir).exists() and not (abs_path.parent / top_dir).exists():
                    continue
                if not (repo_root / candidate_rel).exists() and not (abs_path.parent / candidate_rel).exists():
                    key = (line_no, token)
                    if key not in seen_stale_refs:
                        seen_stale_refs.add(key)
                        warnings.append(
                            {
                                "type": "STALE_CODE_REF",
                                "path": rel,
                                "line": line_no,
                                "ref": token,
                                "message": f"Referenced path `{token}` at {rel}:{line_no} does not exist in repository.",
                            }
                        )

    for norm_title, paths in sorted(title_map.items()):
        if len(paths) > 1:
            warnings.append(
                {
                    "type": "DUPLICATE_TITLE",
                    "title": norm_title,
                    "paths": paths,
                    "message": f"Duplicate H1 title '{norm_title}' shared by: {', '.join(paths)}. Consider consolidating.",
                }
            )

    drift_candidates: list[dict[str, Any]] = []
    changed_files: list[str] = []
    if with_drift or base_ref is not None:
        from git_changes import changed_paths

        changed_files = changed_paths(repo_root, base_ref)
        changed_non_md = [f for f in changed_files if not f.lower().endswith(".md")]
        for doc_rel, content in doc_contents.items():
            matched_changes: list[str] = []
            for cf in changed_non_md:
                basename = Path(cf).name
                if cf in content or (
                    len(basename) >= 6 and basename in content
                    and re.search(rf"(?<![\w./-]){re.escape(basename)}(?![\w.-])", content)
                ):
                    matched_changes.append(cf)
            if matched_changes:
                drift_candidates.append(
                    {
                        "doc": doc_rel,
                        "matched_changed_files": sorted(set(matched_changes)),
                        "reason": "Document mentions changed files. Check the documented behavior.",
                    }
                )

    return {
        "ok": len(issues) == 0,
        "repo_root": str(repo_root),
        "registry_found": registry_path.is_file(),
        "doc_count": len(docs_inventory),
        "issue_count": len(issues),
        "docs": docs_inventory,
        "issues": issues,
        "warning_count": len(warnings),
        "warnings": warnings,
        "base_ref": base_ref,
        "changed_files": changed_files,
        "drift_candidates": drift_candidates,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Deterministic documentation auditor & drift detector.")
    parser.add_argument("--repo-root", help="Override repository root.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    aud_p = sub.add_parser("audit", help="Scan markdown inventory, broken links, stale code refs, and drift.")
    aud_p.add_argument(
        "--with-drift",
        action="store_true",
        help="Find documents that mention files with uncommitted changes.",
    )
    aud_p.add_argument("--base-ref", help="Also include changes from this commit to HEAD. Implies --with-drift.")
    aud_p.add_argument("--max-lines", type=int, help="Override max line budget per markdown doc (default 400).")
    aud_p.add_argument(
        "--warn-only",
        action="store_true",
        help="Always exit 0 even if issues are found (useful during initial inventory).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())

    if args.subcommand == "audit":
        try:
            report = run_docs_audit(repo_root, args.with_drift, args.max_lines, args.base_ref)
        except (ValueError, OSError, ImportError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
            return 2
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if args.warn_only:
            return 0
        return 0 if report["ok"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
