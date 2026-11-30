#!/usr/bin/env python3
"""Zero-token deterministic documentation auditor & code-drift detector for dev-docs."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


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

MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
CODE_PATH_RE = re.compile(
    r"^(?:\./)?(?:[A-Za-z0-9._-]+/)+[A-Za-z0-9._-]+\.(?:py|ts|tsx|js|jsx|mjs|cjs|css|scss|less|html|json|yaml|yml|toml|sh|go|rs|java|kt|rb|php|sql|md)$"
)
H1_RE = re.compile(r"^\s*#\s+(.+?)\s*$")
PLACEHOLDER_CHARS = set("<>*{}$|")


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


def find_repo_markdown_files(repo_root: Path) -> List[str]:
    found: List[str] = []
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


def _matches_any(rel_path: str, patterns: List[str]) -> bool:
    return any(rel_path == p or fnmatch.fnmatch(rel_path, p) for p in patterns if p)


def _strip_fenced_code_blocks(lines: List[str]) -> List[Tuple[int, str]]:
    """Return (1-based line_no, text) tuples outside ``` / ~~~ fenced code blocks."""
    result: List[Tuple[int, str]] = []
    in_fence = False
    fence_marker = ""
    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif stripped.startswith(fence_marker):
                in_fence = False
                fence_marker = ""
            continue
        if not in_fence:
            result.append((idx, line))
    return result


def _is_external_or_anchor(target: str) -> bool:
    lower = target.lower()
    return (
        lower.startswith("#")
        or lower.startswith("http://")
        or lower.startswith("https://")
        or lower.startswith("mailto:")
        or lower.startswith("file://")
        or lower.startswith("tel:")
        or lower.startswith("data:")
    )


def _resolve_relative_target(repo_root: Path, doc_path: Path, raw_target: str) -> Optional[Path]:
    clean = raw_target.strip().strip("<>")
    if not clean or _is_external_or_anchor(clean):
        return None
    clean = clean.split("#", 1)[0].split("?", 1)[0].strip()
    if not clean:
        return None
    if any(ch in clean for ch in PLACEHOLDER_CHARS):
        return None
    if clean.startswith("/"):
        return (repo_root / clean.lstrip("/")).resolve()
    return (doc_path.parent / clean).resolve()


def _detect_git_changed_files(repo_root: Path) -> List[str]:
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except OSError:
        return []
    if proc.returncode != 0:
        return []
    changed: List[str] = []
    for raw in proc.stdout.splitlines():
        if len(raw) < 4:
            continue
        entry = raw[3:].strip()
        if " -> " in entry:
            entry = entry.split(" -> ", 1)[1].strip()
        entry = entry.strip('"')
        if entry and not entry.startswith(".dev/"):
            changed.append(entry)
    return sorted(set(changed))


def run_docs_audit(
    repo_root: Path,
    with_drift: bool = False,
    max_doc_lines: Optional[int] = None,
) -> Dict[str, Any]:
    registry_path = repo_root / ".agents" / "project-registry.yaml"
    registry: Dict[str, Any] = {}
    if registry_path.is_file():
        registry = load_yaml(registry_path.read_text(encoding="utf-8"))

    docs_whitelist = [str(x).strip() for x in (registry.get("docs_whitelist") or []) if str(x).strip()]
    governance = registry.get("governance") or {}
    line_budget = int(max_doc_lines or governance.get("doc_max_lines") or 400)

    md_files = find_repo_markdown_files(repo_root)
    docs_inventory: List[Dict[str, Any]] = []
    issues: List[Dict[str, Any]] = []
    title_map: Dict[str, List[str]] = {}
    doc_contents: Dict[str, str] = {}

    for rel in md_files:
        abs_path = repo_root / rel
        try:
            text = abs_path.read_text(encoding="utf-8")
        except OSError:
            continue
        doc_contents[rel] = text
        raw_lines = text.splitlines()
        line_count = len(raw_lines)
        non_empty = [ln for ln in raw_lines if ln.strip()]
        whitelisted = _matches_any(rel, docs_whitelist) if docs_whitelist else True

        visible_lines = _strip_fenced_code_blocks(raw_lines)
        h1_title: Optional[str] = None
        for _, ln in visible_lines:
            m = H1_RE.match(ln)
            if m:
                h1_title = m.group(1).strip()
                break

        if h1_title:
            norm_title = re.sub(r"\s+", " ", h1_title).lower()
            title_map.setdefault(norm_title, []).append(rel)

        docs_inventory.append(
            {
                "path": rel,
                "lines": line_count,
                "bytes": len(text.encode("utf-8")),
                "whitelisted": whitelisted,
                "h1_title": h1_title,
            }
        )

        if docs_whitelist and not whitelisted:
            issues.append(
                {
                    "type": "UNWHITELISTED_MARKDOWN",
                    "path": rel,
                    "message": f"Markdown '{rel}' is not in `docs_whitelist`. Merge into canonical docs, delete, or whitelist it.",
                }
            )

        if len(non_empty) <= 2:
            issues.append(
                {
                    "type": "EMPTY_DOC",
                    "path": rel,
                    "lines": line_count,
                    "message": f"Markdown '{rel}' is nearly empty ({len(non_empty)} non-empty lines).",
                }
            )

        if line_count > line_budget:
            issues.append(
                {
                    "type": "OVERSIZED_DOC",
                    "path": rel,
                    "lines": line_count,
                    "max_lines": line_budget,
                    "message": f"Markdown '{rel}' has {line_count} lines (budget: {line_budget}). Consider trimming or splitting cleanly.",
                }
            )

        # Check relative links and stale inline code path references
        seen_broken_links: Set[Tuple[int, str]] = set()
        seen_stale_refs: Set[Tuple[int, str]] = set()
        for line_no, ln in visible_lines:
            for link_match in MD_LINK_RE.finditer(ln):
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
                if token.startswith("~") or token.startswith("/"):
                    continue
                if not CODE_PATH_RE.match(token):
                    continue
                candidate_rel = token[2:] if token.startswith("./") else token
                # Only treat as repo-internal path if its top-level directory exists in repo_root
                top_dir = candidate_rel.split("/", 1)[0]
                if not (repo_root / top_dir).exists():
                    continue
                if not (repo_root / candidate_rel).exists():
                    key = (line_no, token)
                    if key not in seen_stale_refs:
                        seen_stale_refs.add(key)
                        issues.append(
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
            issues.append(
                {
                    "type": "DUPLICATE_TITLE",
                    "title": norm_title,
                    "paths": paths,
                    "message": f"Duplicate H1 title '{norm_title}' shared by: {', '.join(paths)}. Consider consolidating.",
                }
            )

    drift_candidates: List[Dict[str, Any]] = []
    changed_files: List[str] = []
    if with_drift:
        changed_files = _detect_git_changed_files(repo_root)
        changed_non_md = [f for f in changed_files if not f.lower().endswith(".md")]
        for doc_rel, content in doc_contents.items():
            if docs_whitelist and not _matches_any(doc_rel, docs_whitelist):
                continue
            matched_changes: List[str] = []
            for cf in changed_non_md:
                basename = Path(cf).name
                if cf in content or (len(basename) >= 6 and basename in content):
                    matched_changes.append(cf)
            if matched_changes:
                drift_candidates.append(
                    {
                        "doc": doc_rel,
                        "matched_changed_files": sorted(set(matched_changes)),
                        "reason": "Whitelisted doc mentions recently modified code files; verify for doc drift.",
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
        help="Cross-reference current git changes against whitelisted docs to surface doc-drift candidates.",
    )
    aud_p.add_argument("--max-lines", type=int, help="Override max line budget per markdown doc (default 400).")
    aud_p.add_argument(
        "--warn-only",
        action="store_true",
        help="Always exit 0 even if issues are found (useful during initial inventory).",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())

    if args.subcommand == "audit":
        report = run_docs_audit(repo_root, with_drift=args.with_drift, max_doc_lines=args.max_lines)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if args.warn_only:
            return 0
        return 0 if report["ok"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
