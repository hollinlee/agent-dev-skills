#!/usr/bin/env python3
"""Repository governance manager: bootstrap registry, validate doc whitelist & asset paths, audit doc drift, and clean finished tasks."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "team-orchestrator" / "scripts"))
from dev_contract import parse_simple_yaml as load_yaml
from dev_contract import string_list
from git_changes import GitComparisonError, changed_paths
from task_state import state_file_lock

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
URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
GENERIC_FILE_STEMS = {
    "index",
    "main",
    "app",
    "utils",
    "util",
    "helpers",
    "helper",
    "types",
    "type",
    "constants",
    "config",
    "styles",
    "style",
    "readme",
    "agents",
    "mod",
    "__init__",
    "lib",
    "common",
    "shared",
}
HISTORICAL_DOC_NAMES = {"changelog.md", "history.md", "releases.md"}


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists() or (candidate / ".agents").exists():
            return candidate
    return cur


def extract_frontmatter(md_text: str) -> Dict[str, Any]:
    lines = md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}
    return load_yaml("\n".join(lines[1:end_idx]))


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


def cmd_init(repo_root: Path, force: bool = False, registry: bool = False, whitelist: bool = False) -> int:
    agents_dir = repo_root / ".agents"
    agents_dir.mkdir(parents=True, exist_ok=True)

    refs_dir = Path(__file__).resolve().parents[1] / "references"
    delegate_ref = Path(__file__).resolve().parents[2] / "team-orchestrator" / "references" / "delegate.example.yaml"

    created: List[str] = []
    skipped: List[str] = []

    targets = [
        (agents_dir / "delegate.yaml", delegate_ref),
        (repo_root / "AGENTS.md", refs_dir / "AGENTS.example.md"),
    ]
    registry_path = agents_dir / "project-registry.yaml"
    if registry or whitelist:
        targets.append((registry_path, refs_dir / "project-registry.example.yaml"))
    for dest, src in targets:
        rel = str(dest.relative_to(repo_root))
        if dest.exists() and not force:
            skipped.append(rel)
            continue
        content = src.read_text(encoding="utf-8")
        if dest == registry_path and whitelist:
            content += '\ndocs_whitelist:\n  - "README.md"\n  - "AGENTS.md"\n'
        dest.write_text(content, encoding="utf-8")
        created.append(rel)

    gitignore_updated = ensure_gitignore_entry(repo_root, ".dev/")
    existing_md = find_repo_markdown_files(repo_root)
    non_default_md = [m for m in existing_md if m not in ("README.md", "AGENTS.md")]
    settings = load_yaml(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {}
    enabled = bool(string_list(settings, "docs_whitelist"))
    next_step_hint = "Use existing project conventions. Asset registration and document restrictions are optional."
    if whitelist and not enabled:
        next_step_hint = "Existing registry preserved. Set docs_whitelist in that file to enable restrictions."
    elif non_default_md:
        next_step_hint = "Use dev-docs to check existing content. Review any configured whitelist in dev-govern."
    print(
        json.dumps(
            {
                "ok": True,
                "repo_root": str(repo_root),
                "created": created,
                "skipped_existing": skipped,
                "registry_found": registry_path.is_file(),
                "whitelist_enabled": enabled,
                "gitignore_updated": gitignore_updated,
                "existing_markdown_files": existing_md,
                "recommended_next_skill": "dev-docs" if non_default_md else None,
                "next_step_hint": next_step_hint,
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


def _strip_fenced_code_blocks_preserve_lines(text: str) -> List[str]:
    """Return lines with fenced code block interiors blanked out so 1-based line numbers stay intact."""
    result: List[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        stripped = line.lstrip()
        if not in_fence:
            m = re.match(r"^(`{3,}|~{3,})", stripped)
            if m:
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                result.append("")
                continue
            result.append(line)
        else:
            if re.match(rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$", stripped):
                in_fence = False
            result.append("")
    return result


def find_broken_doc_links(repo_root: Path, md_rel: str, content: str) -> List[Dict[str, Any]]:
    """Detect broken relative local links inside a Markdown document (ignoring code blocks and external URLs)."""
    issues: List[Dict[str, Any]] = []
    repo_resolved = repo_root.resolve()
    doc_dir = (repo_root / md_rel).parent

    for line_no, raw_line in enumerate(_strip_fenced_code_blocks_preserve_lines(content), start=1):
        if not raw_line or "](" not in raw_line:
            continue
        cleaned_line = INLINE_CODE_RE.sub("", raw_line)
        for match in MD_LINK_RE.finditer(cleaned_line):
            raw_target = match.group(1).strip().strip("<>")
            if not raw_target:
                continue
            if raw_target.startswith("#") or raw_target.startswith("/"):
                continue
            if URI_SCHEME_RE.match(raw_target):
                continue
            if any(ch in raw_target for ch in ("<", ">", "{", "}", "*", "$")):
                continue
            path_part = raw_target.split("#", 1)[0].split("?", 1)[0].strip()
            if not path_part:
                continue
            path_part = unquote(path_part)
            resolved = (doc_dir / path_part).resolve()
            try:
                resolved.relative_to(repo_resolved)
            except ValueError:
                continue
            if not resolved.exists():
                issues.append(
                    {
                        "type": "BROKEN_DOC_LINK",
                        "path": md_rel,
                        "line": line_no,
                        "target": raw_target,
                        "message": (
                            f"Whitelisted doc '{md_rel}' (line {line_no}) links to missing local path '{raw_target}'."
                        ),
                    }
                )
    return issues


def _is_specific_filename(rel_path: str) -> bool:
    p = Path(rel_path)
    stem = p.stem.lower()
    return len(stem) >= 4 and stem not in GENERIC_FILE_STEMS


def _find_line_matches(lines: List[str], pattern: re.Pattern[str], max_hits: int = 3) -> List[Tuple[int, str]]:
    hits: List[Tuple[int, str]] = []
    for idx, text in enumerate(lines, start=1):
        if pattern.search(text):
            hits.append((idx, text.strip()[:140]))
            if len(hits) >= max_hits:
                break
    return hits


def scan_stale_doc_references(
    repo_root: Path,
    whitelisted_docs: List[str],
    cleanup_targets: List[str],
    deleted_files: List[str],
    active_files: List[str],
) -> List[Dict[str, Any]]:
    """Scan whitelisted docs for references to removed files/symbols from cleanup_targets or git deletions."""
    active_basenames = {Path(p).name for p in active_files}
    stale_specs: List[Tuple[str, str, re.Pattern[str]]] = []
    seen_keys: Set[Tuple[str, str]] = set()

    def add_spec(needle: str, source: str, regex: re.Pattern[str]) -> None:
        key = (needle, source)
        if key not in seen_keys:
            seen_keys.add(key)
            stale_specs.append((needle, source, regex))

    def add_removed_file(rel_p: str, source: str) -> None:
        norm = rel_p.strip().lstrip("./")
        if not norm or norm.lower().endswith(".md"):
            return
        # Always match full relative path
        add_spec(
            norm,
            source,
            re.compile(rf"(?<![A-Za-z0-9_./-]){re.escape(norm)}(?![A-Za-z0-9_./-])"),
        )
        # Also match specific non-generic filename if no active file shares that basename
        fname = Path(norm).name
        if fname != norm and _is_specific_filename(norm) and fname not in active_basenames:
            add_spec(
                fname,
                source,
                re.compile(rf"(?<![A-Za-z0-9_.-]){re.escape(fname)}(?![A-Za-z0-9_.-])"),
            )

    for raw_target in cleanup_targets:
        target = str(raw_target).strip()
        if not target or target.lower() == "none":
            continue
        if target.startswith("file:"):
            rel_p = target[len("file:") :].strip()
            add_removed_file(rel_p, target)
        elif target.startswith("symbol:"):
            spec = target[len("symbol:") :]
            if "::" in spec:
                _, symbol = spec.split("::", 1)
                symbol = symbol.strip()
                if symbol:
                    add_spec(symbol, target, re.compile(rf"\b{re.escape(symbol)}\b"))
        elif target.startswith("pattern:"):
            spec = target[len("pattern:") :]
            if "::" in spec:
                _, needle = spec.split("::", 1)
                needle = needle.strip()
                if needle:
                    add_spec(needle, target, re.compile(re.escape(needle)))

    for del_p in deleted_files:
        add_removed_file(del_p, f"deleted:{del_p}")

    if not stale_specs:
        return []

    issues: List[Dict[str, Any]] = []
    for doc_rel in whitelisted_docs:
        if Path(doc_rel).name.lower() in HISTORICAL_DOC_NAMES:
            continue
        doc_path = repo_root / doc_rel
        if not doc_path.is_file():
            continue
        try:
            lines = doc_path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue

        reported_lines: Set[Tuple[str, int]] = set()
        for needle, source, regex in stale_specs:
            for line_no, snippet in _find_line_matches(lines, regex, max_hits=3):
                if (doc_rel, line_no) in reported_lines:
                    continue
                reported_lines.add((doc_rel, line_no))
                issues.append(
                    {
                        "type": "STALE_CLEANUP_REFERENCE",
                        "path": doc_rel,
                        "line": line_no,
                        "stale_ref": needle,
                        "source": source,
                        "snippet": snippet,
                        "message": (
                            f"Whitelisted doc '{doc_rel}' (line {line_no}) still references removed target "
                            f"'{needle}' ({source}). Update or remove stale documentation before finishing."
                        ),
                    }
                )
    return issues


def _doc_mentions_changed_files(doc_text: str, changed_code_files: List[str]) -> List[str]:
    mentioned: List[str] = []
    for rel_p in changed_code_files:
        norm = rel_p.lstrip("./")
        fname = Path(norm).name
        if norm in doc_text:
            mentioned.append(norm)
            continue
        if _is_specific_filename(norm) and re.search(
            rf"(?<![A-Za-z0-9_.-]){re.escape(fname)}(?![A-Za-z0-9_.-])", doc_text
        ):
            mentioned.append(norm)
            continue
        parent = Path(norm).parent.as_posix()
        if parent and parent != "." and "/" in parent and parent in doc_text:
            mentioned.append(norm)
    return mentioned


def run_doc_sync_check(
    repo_root: Path,
    task_id: Optional[str] = None,
    base_ref: Optional[str] = None,
) -> Dict[str, Any]:
    """Audit project docs against task plan cleanup_targets and current git diff to prevent stale docs."""
    registry_path = repo_root / ".agents" / "project-registry.yaml"
    registry: Dict[str, Any] = (
        load_yaml(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {}
    )
    docs_whitelist = string_list(registry, "docs_whitelist")

    plan_found = False
    plan_title = ""
    allowed_files: List[str] = []
    cleanup_targets: List[str] = []
    if task_id:
        plan_path = repo_root / ".dev" / "tasks" / task_id / "plan.md"
        if plan_path.is_file():
            plan_found = True
            fm = extract_frontmatter(plan_path.read_text(encoding="utf-8"))
            plan_title = str(fm.get("title") or "")
            allowed_files = [str(x).strip() for x in (fm.get("allowed_files") or []) if str(x).strip()]
            cleanup_targets = [str(x).strip() for x in (fm.get("cleanup_targets") or []) if str(x).strip()]

    try:
        paths = changed_paths(repo_root, base_ref)
    except GitComparisonError as exc:
        return {
            "ok": False, "task_id": task_id, "base_ref": base_ref,
            "git_available": False, "error": str(exc),
        }
    active_files, deleted_files = [], []
    for path in paths:
        (active_files if os.path.lexists(repo_root / path) else deleted_files).append(path)
    repo_md_files = find_repo_markdown_files(repo_root)
    whitelisted_docs = [md for md in repo_md_files if not docs_whitelist or _matches_any(md, docs_whitelist)]

    active_set = set(active_files)
    modified_docs = [doc for doc in whitelisted_docs if doc in active_set]
    registry_modified = ".agents/project-registry.yaml" in active_set
    changed_code_files = [
        p
        for p in active_files
        if not p.lower().endswith(".md") and not p.startswith(".agents/")
    ]

    stale_doc_issues: List[Dict[str, Any]] = []
    stale_doc_issues.extend(
        scan_stale_doc_references(
            repo_root=repo_root,
            whitelisted_docs=whitelisted_docs,
            cleanup_targets=cleanup_targets,
            deleted_files=deleted_files,
            active_files=active_files,
        )
    )

    doc_summaries: List[Dict[str, Any]] = []
    for doc_rel in whitelisted_docs:
        doc_path = repo_root / doc_rel
        content = ""
        if doc_path.is_file():
            try:
                content = doc_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                content = ""
        broken_links = find_broken_doc_links(repo_root, doc_rel, content)
        stale_doc_issues.extend(broken_links)

        doc_stale_count = sum(1 for issue in stale_doc_issues if issue.get("path") == doc_rel)
        mentions = _doc_mentions_changed_files(content, changed_code_files)
        doc_summaries.append(
            {
                "path": doc_rel,
                "modified_in_diff": doc_rel in active_set,
                "mentions_changed_files": mentions,
                "stale_issue_count": doc_stale_count,
            }
        )

    return {
        "ok": len(stale_doc_issues) == 0,
        "repo_root": str(repo_root),
        "task_id": task_id,
        "git_available": True,
        "base_ref": base_ref,
        "plan_found": plan_found,
        "plan_title": plan_title,
        "allowed_files": allowed_files,
        "cleanup_targets": cleanup_targets,
        "changed_code_files": changed_code_files,
        "deleted_files": deleted_files,
        "modified_docs": modified_docs,
        "registry_modified": registry_modified,
        "whitelist_enabled": bool(docs_whitelist),
        "whitelisted_docs": doc_summaries,
        "stale_doc_issue_count": len(stale_doc_issues),
        "stale_doc_issues": stale_doc_issues,
        "reconciliation_checklist": [
            "Review the listed documents (especially ones with mentions_changed_files or stale_issue_count > 0) against plan.md and git diff.",
            "Rewrite or delete outdated behavior descriptions, commands, paths, and examples in-place — never append new notes while leaving contradictory old sections.",
            "If using an asset registry, update affected entries.",
            "Run `govern.py finish --task-id <task-id> --docs-synced` (or `--no-doc-impact \"<reason>\"` if verified zero doc impact) to clean up .dev/tasks/<task-id>/.",
        ],
    }


def run_validation(repo_root: Path) -> Dict[str, Any]:
    registry_path = repo_root / ".agents" / "project-registry.yaml"
    issues: List[Dict[str, Any]] = []
    warnings = []
    registry = load_yaml(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {}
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

    docs_whitelist = string_list(registry, "docs_whitelist")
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
        if docs_whitelist and not _matches_any(md_rel, docs_whitelist):
            issues.append(
                {
                    "type": "UNWHITELISTED_MARKDOWN",
                    "path": md_rel,
                    "message": (
                        f"Markdown file '{md_rel}' is not listed in `docs_whitelist` of `.agents/project-registry.yaml`."
                    ),
                }
            )
        else:
            md_path = repo_root / md_rel
            if md_path.is_file():
                try:
                    content = md_path.read_text(encoding="utf-8")
                    issues.extend(find_broken_doc_links(repo_root, md_rel, content))
                except UnicodeDecodeError:
                    pass

    max_lines = int((registry.get("governance") or {}).get("agents_md_max_lines", 120))
    agents_md = repo_root / "AGENTS.md"
    if agents_md.is_file():
        line_count = len(agents_md.read_text(encoding="utf-8").splitlines())
        if max_lines > 0 and line_count > max_lines:
            warnings.append(
                {
                    "type": "AGENTS_MD_BLOAT",
                    "path": "AGENTS.md",
                    "line_count": line_count,
                    "max_lines": max_lines,
                    "message": f"AGENTS.md has {line_count} lines (budget: {max_lines}). Check for duplicated or obsolete instructions before trimming.",
                }
            )

    recommended = None
    if issues:
        recommended = "dev-docs" if all(item["type"] == "BROKEN_DOC_LINK" for item in issues) else "dev-govern"
    return {
        "ok": len(issues) == 0,
        "repo_root": str(repo_root),
        "issue_count": len(issues),
        "issues": issues,
        "registry_found": registry_path.is_file(),
        "whitelist_enabled": bool(docs_whitelist),
        "warning_count": len(warnings),
        "warnings": warnings,
        "recommended_skill": recommended,
    }


def cmd_validate(repo_root: Path) -> int:
    report = run_validation(repo_root)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


def cmd_sync_check(repo_root: Path, task_id: Optional[str], base_ref: Optional[str]) -> int:
    if task_id and not SAFE_TASK_ID_RE.match(task_id):
        print(json.dumps({"ok": False, "error": f"Invalid task_id '{task_id}'."}), file=sys.stderr)
        return 2
    report = run_doc_sync_check(repo_root, task_id=task_id, base_ref=base_ref)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


def task_snapshot(directory: Path) -> Dict[str, Any]:
    state_path = directory / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    board = directory / "team.json"
    jobs = {}
    if board.is_file():
        data = json.loads(board.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("jobs"):
            raise ValueError("Missing team jobs")
        jobs = {key: job["state"] for key, job in data["jobs"].items()}
    return {**state, "team": jobs}


def pending_work(directory: Path) -> List[Dict[str, Any]]:
    try:
        state = task_snapshot(directory)
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        return [{"type": "INVALID_TASK_STATE", "message": str(exc)}]
    issues = []
    pending = {k: v for k, v in state["team"].items() if v != "accepted"}
    if pending:
        issues.append({"type": "TEAM_PENDING", "jobs": pending})
    if state.get("active_runs"):
        issues.append({"type": "WORKERS_ACTIVE", "runs": sorted(state["active_runs"])})
    if (state.get("requires_trial") or state.get("trial_runs")) and state.get("last_trial_verdict") != "PASS":
        issues.append({"type": "TRIAL_PENDING", "message": "Obtain an independent trial on the current build."})
    if state.get("review_round") and state.get("last_review_verdict") != "PASS":
        issues.append({"type": "REVIEW_PENDING", "message": "Resolve the outstanding review on the current build."})
    return issues


def cmd_status(repo_root: Path) -> int:
    tasks_root = repo_root / ".dev" / "tasks"
    tasks: List[Dict[str, Any]] = []
    if tasks_root.is_dir():
        for entry in sorted(tasks_root.iterdir()):
            if not entry.is_dir():
                continue
            state = task_snapshot(entry)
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
                    "last_trial_verdict": state.get("last_trial_verdict"),
                    "requires_trial": state.get("requires_trial", False),
                    "active_runs": state.get("active_runs", {}),
                    "team": state["team"],
                    "escalated": state.get("escalated", False),
                    "escalation_reason": state.get("escalation_reason"),
                }
            )
    print(json.dumps({"ok": True, "active_task_count": len(tasks), "tasks": tasks}, indent=2, ensure_ascii=False))
    return 0


def archive_task(repo_root: Path, task_dir: Path) -> str:
    """Move one completed task intact, without overwriting an earlier run."""
    archive = repo_root / ".dev" / "archive"
    if archive.resolve() != archive:
        raise OSError("Refusing a linked archive directory.")
    archive.mkdir(exist_ok=True)
    container = Path(tempfile.mkdtemp(prefix=f"{task_dir.name}-", dir=archive))
    destination = container / task_dir.name
    ignore = container / ".gitignore"
    try:
        ignore.write_text("*\n", encoding="utf-8")
        task_dir.rename(destination)
    except OSError:
        ignore.unlink(missing_ok=True)
        container.rmdir()
        raise
    return destination.relative_to(repo_root).as_posix()


def cmd_finish(
    repo_root: Path,
    task_id: str,
    docs_synced: bool = False,
    no_doc_impact: Optional[str] = None,
    base_ref: Optional[str] = None,
    discard: bool = False,
) -> int:
    if not SAFE_TASK_ID_RE.match(task_id):
        print(json.dumps({"ok": False, "error": f"Invalid task_id '{task_id}'."}), file=sys.stderr)
        return 2
    if docs_synced and no_doc_impact is not None:
        print(
            json.dumps(
                {"ok": False, "error": "Cannot pass both `--docs-synced` and `--no-doc-impact`."},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2
    if no_doc_impact is not None and not no_doc_impact.strip():
        print(
            json.dumps(
                {"ok": False, "error": "`--no-doc-impact` requires a non-empty reason."},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2

    # Check the plan and original evidence before moving or removing the task.
    sync_report = run_doc_sync_check(repo_root, task_id=task_id, base_ref=base_ref)
    if not sync_report["git_available"]:
        result = {
            "ok": False, "task_id": task_id, "drafts_removed": False,
            "blocking_reasons": [{"type": "GIT_COMPARISON_FAILED", "message": sync_report["error"]}],
            "sync_check": sync_report,
        }
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1
    blocking_reasons: List[Dict[str, Any]] = []

    if not docs_synced and no_doc_impact is None:
        blocking_reasons.append(
            {
                "type": "DOC_SYNC_REQUIRED",
                "message": (
                    "Refusing to close the task before documentation reconciliation. "
                    "Review `whitelisted_docs` against `plan.md` and `git diff`, update affected canonical docs "
                    "in-place (removing outdated descriptions), then re-run `finish` with `--docs-synced` "
                    "or `--no-doc-impact \"<reason>\"`."
                ),
            }
        )

    if sync_report["stale_doc_issues"]:
        blocking_reasons.append(
            {
                "type": "STALE_DOC_REFERENCES",
                "count": len(sync_report["stale_doc_issues"]),
                "message": (
                    "Checked documents still contain stale references to removed files/symbols or broken local links. "
                    "Fix all `stale_doc_issues` to prevent new-implementation / old-documentation drift."
                ),
            }
        )

    has_code_or_deletions = bool(sync_report["changed_code_files"] or sync_report["deleted_files"])
    if docs_synced and has_code_or_deletions and not sync_report["modified_docs"]:
        blocking_reasons.append(
            {
                "type": "NO_DOC_EDITS_DETECTED",
                "message": (
                    "`--docs-synced` was passed alongside uncommitted code changes, but no checked `.md` doc "
                    "was modified. Update affected documents first, or pass `--no-doc-impact \"<reason>\"` "
                    "if you verified no canonical doc requires updates."
                ),
            }
        )

    validation = run_validation(repo_root)
    if not validation["ok"]:
        blocking_reasons.append(
            {
                "type": "VALIDATION_FAILED",
                "count": validation["issue_count"],
                "message": "Repository governance validation failed. Fix `validation.issues` before finishing.",
            }
        )

    task_dir = repo_root / ".dev" / "tasks" / task_id
    archive_path = None
    if task_dir.resolve() != task_dir:
        print(json.dumps({"ok": False, "drafts_removed": False, "error": "Refusing a linked task directory."}))
        return 1
    exists = task_dir.is_dir()
    with state_file_lock(task_dir) if exists else nullcontext():
        if exists:
            blocking_reasons.extend(pending_work(task_dir))
        if blocking_reasons:
            result = {
                "ok": False,
                "task_id": task_id,
                "drafts_removed": False,
                "blocking_reasons": blocking_reasons,
                "sync_check": sync_report,
                "validation": validation,
            }
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 1
        if exists:
            try:
                if discard:
                    shutil.rmtree(task_dir)
                else:
                    archive_path = archive_task(repo_root, task_dir)
            except OSError as exc:
                print(json.dumps({"ok": False, "drafts_removed": False, "error": str(exc)}, ensure_ascii=False))
                return 1

    warnings: List[str] = []
    if no_doc_impact is not None:
        mentioning_docs = [
            d["path"] for d in sync_report["whitelisted_docs"] if d.get("mentions_changed_files")
        ]
        if mentioning_docs:
            warnings.append(
                f"`--no-doc-impact` was used while document(s) {mentioning_docs} mention changed files; "
                "double-check that their behavior descriptions remain accurate."
            )

    result = {
        "ok": True,
        "task_id": task_id,
        "drafts_removed": exists,  # Compatibility: removed from the active task list.
        "archived_to": archive_path,
        "discarded": exists and discard,
        "doc_sync_mode": "docs_synced" if docs_synced else "no_doc_impact",
        "no_doc_impact_reason": no_doc_impact.strip() if no_doc_impact is not None else None,
        "modified_docs": sync_report["modified_docs"],
        "registry_modified": sync_report["registry_modified"],
        "warnings": warnings,
        "validation": validation,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Project asset registry, doc-drift audit & markdown hygiene manager.")
    parser.add_argument("--repo-root", help="Override repository root.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    init_p = sub.add_parser("init", help="Bootstrap project instructions and optional governance settings.")
    init_p.add_argument("--registry", action="store_true", help="Create an optional project asset registry.")
    init_p.add_argument("--whitelist", action="store_true", help="Create a registry with README.md and AGENTS.md allowed.")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing files.")

    sub.add_parser("validate", help="Audit registered asset paths, markdown whitelist, broken links, and AGENTS.md line budget.")
    sub.add_parser("status", help="List active tasks under .dev/tasks/.")

    sync_p = sub.add_parser(
        "sync-check",
        help="Audit project docs against plan cleanup_targets and git diff before finishing a task.",
    )
    sync_p.add_argument("--task-id", help="Optional task slug under .dev/tasks/<task-id>/.")
    sync_p.add_argument("--base-ref", help="Optional git ref (e.g. HEAD~1 or main) to include committed changes.")

    fin_p = sub.add_parser(
        "finish",
        help="Verify completion and move the task to .dev/archive/ by default.",
    )
    fin_p.add_argument("--task-id", required=True)
    fin_p.add_argument("--discard", action="store_true", help="Delete the task permanently instead of archiving it.")
    fin_p.add_argument(
        "--docs-synced",
        action="store_true",
        help="Confirm affected docs were updated in-place to match the new implementation.",
    )
    fin_p.add_argument(
        "--no-doc-impact",
        default=None,
        help="Reason no checked document required an update.",
    )
    fin_p.add_argument("--base-ref", help="Optional git ref (e.g. HEAD~1 or main) to include committed changes.")
    return parser


def run(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())
    if not repo_root.is_dir():
        raise ValueError(f"Missing project directory: {repo_root}")

    if args.subcommand == "init":
        return cmd_init(repo_root, force=args.force, registry=args.registry, whitelist=args.whitelist)
    if args.subcommand == "validate":
        return cmd_validate(repo_root)
    if args.subcommand == "sync-check":
        return cmd_sync_check(repo_root, task_id=args.task_id, base_ref=args.base_ref)
    if args.subcommand == "status":
        return cmd_status(repo_root)
    if args.subcommand == "finish":
        return cmd_finish(
            repo_root,
            args.task_id,
            docs_synced=args.docs_synced,
            no_doc_impact=args.no_doc_impact,
            base_ref=args.base_ref,
            discard=args.discard,
        )
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    try:
        return run(argv)
    except (ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
