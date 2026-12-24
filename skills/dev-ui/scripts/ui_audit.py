#!/usr/bin/env python3
"""Deterministic Anti-AI-Slop UI auditor and DESIGN.md bootstrapper (zero external dependencies)."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


UI_FILE_EXTS = {".html", ".htm", ".tsx", ".jsx", ".vue", ".svelte", ".astro", ".css", ".scss"}
MARKUP_FILE_EXTS = {".html", ".htm", ".tsx", ".jsx", ".vue", ".svelte", ".astro"}
IGNORED_DIRS = {
    ".git",
    ".dev",
    ".agents",
    ".agent",
    "node_modules",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "coverage",
    "__pycache__",
    ".venv",
    "venv",
}

PLACEHOLDER_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    (
        "lorem-ipsum",
        re.compile(r"\blorem\s+ipsum\b|\bdolor\s+sit\s+amet\b", re.IGNORECASE),
        "Forbidden 'Lorem ipsum' placeholder copy. Use realistic domain content.",
    ),
    (
        "cliche-persona",
        re.compile(r"\b(?:John\s+Doe|Jane\s+Doe|Acme\s+(?:Corp|Inc))\b", re.IGNORECASE),
        "Cliché placeholder identity ('John Doe' / 'Acme Corp'). Use domain-authentic names.",
    ),
    (
        "fake-growth-badge",
        re.compile(r"[+-]\d+(?:\.\d+)?%\s+(?:from|vs\.?)\s+last\s+(?:month|week|quarter|year)", re.IGNORECASE),
        "Formulaic AI vanity metric ('+X% vs last month'). Bind to real data or remove decorative stat cards.",
    ),
    (
        "vanity-uptime-slop",
        re.compile(r"\b99\.99?%\s+(?:Uptime|SLA|Availability)\b|\b10[kK]\+\s+Active\s+Users\b", re.IGNORECASE),
        "Unbacked AI marketing vanity stat ('99.99% Uptime' / '10k+ Active Users').",
    ),
]

SELF_NARRATION_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    (
        "zh-self-narration",
        re.compile(
            r"(?:在这里您可以(?:轻松|集中|随时)?|本模块用于(?:展示|管理|配置)|通过下方(?:列表|面板|卡片)您可以|一站式(?:轻松)?(?:管理|掌控|洞察))"
        ),
        "Self-narrating UI filler copy ('AI 说明书式废话副标题'). Let headings and labels speak for themselves.",
    ),
    (
        "en-self-narration",
        re.compile(
            r"\b(?:Manage\s+and\s+monitor\s+all\s+your\b.*?\bin\s+one\s+(?:centralized\s+)?place|Below\s+you\s+can\s+(?:view|find|manage)\s+and|This\s+section\s+(?:allows\s+you\s+to|displays\s+all))\b",
            re.IGNORECASE,
        ),
        "Self-narrating UI filler subtitle restating obvious controls. Delete redundant explanation.",
    ),
]

AI_GRADIENT_PATTERNS: List[re.Pattern[str]] = [
    re.compile(r"\bfrom-(?:indigo|violet|purple)-\d{2,3}\b[^\n]*\b(?:via|to)-(?:indigo|violet|purple|pink|fuchsia)-\d{2,3}\b"),
    re.compile(r"linear-gradient\([^)]*(?:#6366f1|#8b5cf6|#a855f7)[^)]*(?:#8b5cf6|#a855f7|#ec4899|#d946ef)[^)]*\)", re.IGNORECASE),
]

EYEBROW_LINE_RE = re.compile(
    r"<(?:span|div|p|small)\b[^>]*(?:eyebrow|kicker|pill|badge|tracking-widest|uppercase)[^>]*>[^<]{2,42}</(?:span|div|p|small)>",
    re.IGNORECASE,
)
HEADING_OPEN_RE = re.compile(r"<h[1-4]\b[^>]*>", re.IGNORECASE)
SUBTITLE_PARA_RE = re.compile(
    r"<p\b[^>]*(?:subtitle|subhead|description|text-(?:muted|slate|gray|zinc|neutral)|lead)[^>]*>([^<]{28,})</p>",
    re.IGNORECASE,
)

TAG_TOKEN_RE = re.compile(r"<!--.*?-->|<(/?)([A-Za-z][A-Za-z0-9:-]*)(\b[^>]*?)(/?)>", re.DOTALL)
CONTAINER_TAGS = {"div", "section", "article", "aside", "main"}
ROUNDED_CLASS_RE = re.compile(r"\brounded(?:-(?:sm|md|lg|xl|2xl|3xl))?\b|border-radius\s*:", re.IGNORECASE)
SURFACE_CHROME_RE = re.compile(
    r"\bborder(?:-[a-z0-9/]+)?\b|\bshadow(?:-(?:sm|md|lg|xl|2xl))?\b|\bring-1\b|border\s*:\s*1px|box-shadow\s*:",
    re.IGNORECASE,
)
RAW_HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b")


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists() or (candidate / ".agents").exists():
            return candidate
    return cur


def load_yaml(text: str) -> Dict[str, Any]:
    dispatch_dir = Path(__file__).resolve().parents[2] / "team-orchestrator" / "scripts"
    if dispatch_dir.is_dir():
        sys.path.insert(0, str(dispatch_dir))
        import dev_contract  # type: ignore

        return dev_contract.parse_simple_yaml(text)
    return {}


def is_test_path(rel_path: str) -> bool:
    name = Path(rel_path).name.lower()
    parts = {p.lower() for p in Path(rel_path).parts}
    return (
        "tests" in parts
        or "__tests__" in parts
        or name.startswith("test_")
        or ".test." in name
        or ".spec." in name
        or ".stories." in name
    )


def matches_any(rel_path: str, patterns: Sequence[str]) -> bool:
    return any(rel_path == p or fnmatch.fnmatch(rel_path, p) for p in patterns if p)


def ensure_design_whitelisted(registry_path: Path) -> bool:
    if not registry_path.is_file():
        return False
    raw = registry_path.read_text(encoding="utf-8")
    parsed = load_yaml(raw)
    whitelist = [str(x) for x in (parsed.get("docs_whitelist") or [])]
    if not whitelist or matches_any("DESIGN.md", whitelist):
        return False

    lines = raw.splitlines()
    out_lines: List[str] = []
    inserted = False
    for idx, line in enumerate(lines):
        out_lines.append(line)
        if not inserted and re.match(r"^docs_whitelist\s*:\s*$", line.strip()):
            # Detect list indentation from next line if possible
            indent = "  "
            if idx + 1 < len(lines):
                m = re.match(r"^(\s*)-\s+", lines[idx + 1])
                if m:
                    indent = m.group(1)
            out_lines.append(f'{indent}- "DESIGN.md"')
            inserted = True

    # Preserve inline lists and custom formatting. Governance reports missing entries.
    if not inserted:
        return False

    registry_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return True


def cmd_init_design(repo_root: Path, force: bool = False) -> int:
    template_path = Path(__file__).resolve().parents[1] / "references" / "DESIGN.template.md"
    dest = repo_root / "DESIGN.md"
    created = False
    if not dest.exists() or force:
        dest.write_text(template_path.read_text(encoding="utf-8"), encoding="utf-8")
        created = True

    registry_path = repo_root / ".agents" / "project-registry.yaml"
    whitelisted = ensure_design_whitelisted(registry_path)

    print(
        json.dumps(
            {
                "ok": True,
                "design_file": str(dest.relative_to(repo_root)),
                "created_or_overwritten": created,
                "registry_whitelist_updated": whitelisted,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def discover_changed_ui_files(repo_root: Path) -> List[Path]:
    proc = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "--no-renames", "-uall"],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(os.fsdecode(proc.stderr).strip() or "git status failed")
    files: List[Path] = []
    for raw in proc.stdout.split(b"\0"):
        if not raw:
            continue
        status, rel = raw[:2], os.fsdecode(raw[3:])
        if b"D" in status:
            continue
        if rel.startswith(".dev/") or is_test_path(rel):
            continue
        full = repo_root / rel
        if full.is_file() and full.suffix.lower() in UI_FILE_EXTS:
            files.append(full)
    return sorted(set(files))


def expand_target_paths(repo_root: Path, raw_paths: Sequence[str]) -> List[Path]:
    collected: Set[Path] = set()
    for raw in raw_paths:
        p = Path(raw)
        full = p.resolve() if p.is_absolute() else (repo_root / p).resolve()
        if full.is_file():
            if full.suffix.lower() in UI_FILE_EXTS:
                collected.add(full)
        elif full.is_dir():
            for root, dirs, fnames in os.walk(full):
                dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
                for fn in fnames:
                    cand = Path(root) / fn
                    try:
                        rel = cand.relative_to(repo_root).as_posix()
                    except ValueError:
                        rel = cand.name
                    if not is_test_path(rel) and cand.suffix.lower() in UI_FILE_EXTS:
                        collected.add(cand)
    return sorted(collected)


def detect_nested_rounded_boxes(text: str, rel_path: str) -> List[Dict[str, Any]]:
    """Flag 3+ concentric rounded+bordered/shadowed container elements (Card-in-Card-in-Card)."""
    findings: List[Dict[str, Any]] = []
    # Stack entries: (tag_name, is_boxed_card, line_number)
    stack: List[Tuple[str, bool, int]] = []
    already_reported_lines: Set[int] = set()

    # Precompute line offsets for fast line number lookup
    newline_offsets = [-1]
    for idx, ch in enumerate(text):
        if ch == "\n":
            newline_offsets.append(idx)

    def offset_to_line(pos: int) -> int:
        lo, hi = 0, len(newline_offsets) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if newline_offsets[mid] < pos:
                lo = mid + 1
            else:
                hi = mid - 1
        return hi + 1

    for m in TAG_TOKEN_RE.finditer(text):
        whole = m.group(0)
        if whole.startswith("<!--"):
            continue
        closing, raw_tag, attrs, self_closing = m.group(1), m.group(2), m.group(3) or "", m.group(4)
        tag = raw_tag.lower()
        if tag not in CONTAINER_TAGS:
            continue
        if self_closing or whole.endswith("/>"):
            continue

        if not closing:
            is_boxed = bool(ROUNDED_CLASS_RE.search(attrs) and SURFACE_CHROME_RE.search(attrs))
            line_no = offset_to_line(m.start())
            stack.append((tag, is_boxed, line_no))
            boxed_depth = sum(1 for _, b, _ in stack if b)
            if is_boxed and boxed_depth >= 3 and line_no not in already_reported_lines:
                already_reported_lines.add(line_no)
                findings.append(
                    {
                        "severity": "warning",
                        "rule_id": "NESTED_ROUNDED_BOXES",
                        "file": rel_path,
                        "line": line_no,
                        "snippet": re.sub(r"\s+", " ", whole).strip()[:140],
                        "message": (
                            f"Nested rounded/bordered container depth={boxed_depth} ('圆角框套圆角框'). "
                            "Unbox inner containers using whitespace, typography, or 1px hairline dividers."
                        ),
                    }
                )
        else:
            # Pop matching open container tag
            for rev_idx in range(len(stack) - 1, -1, -1):
                if stack[rev_idx][0] == tag:
                    del stack[rev_idx:]
                    break

    return findings


def detect_eyebrow_subtitle_stacks(lines: List[str], rel_path: str) -> List[Dict[str, Any]]:
    """Detect 3-tier Eyebrow Badge + Heading + Explanatory Subtitle stacks within a compact window."""
    findings: List[Dict[str, Any]] = []
    total = len(lines)
    idx = 0
    while idx < total:
        window = "\n".join(lines[idx : min(total, idx + 12)])
        eyebrow_m = EYEBROW_LINE_RE.search(window)
        if eyebrow_m:
            after_eyebrow = window[eyebrow_m.end() :]
            heading_m = HEADING_OPEN_RE.search(after_eyebrow)
            if heading_m:
                after_heading = after_eyebrow[heading_m.end() :]
                sub_m = SUBTITLE_PARA_RE.search(after_heading)
                if sub_m:
                    findings.append(
                        {
                            "severity": "warning",
                            "rule_id": "EYEBROW_SUBTITLE_STACK",
                            "file": rel_path,
                            "line": idx + 1,
                            "snippet": lines[idx].strip()[:140],
                            "message": (
                                "Formulaic 3-tier AI header stack (Eyebrow pill + Heading + Explanatory subtitle). "
                                "Remove decorative eyebrow badges and self-explaining subtitles."
                            ),
                        }
                    )
                    idx += 10
                    continue
        idx += 1
    return findings


def audit_file(
    file_path: Path,
    repo_root: Path,
    token_patterns: Sequence[str],
    design_md_text: str,
    has_token_system: bool,
    *,
    project_only: bool = False,
) -> List[Dict[str, Any]]:
    try:
        rel_path = file_path.relative_to(repo_root).as_posix()
    except ValueError:
        rel_path = str(file_path)

    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []

    lines = content.splitlines()
    ext = file_path.suffix.lower()
    is_token_file = matches_any(rel_path, token_patterns)
    findings: List[Dict[str, Any]] = []

    for line_no, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            continue

        if has_token_system and not is_token_file and ext in MARKUP_FILE_EXTS and RAW_HEX_RE.search(raw_line):
            findings.append(
                {
                    "severity": "warning",
                    "rule_id": "RAW_STYLE_DRIFT",
                    "file": rel_path,
                    "line": line_no,
                    "snippet": stripped[:140],
                    "message": "Check this literal hex color against the project's style tokens.",
                }
            )

        if project_only:
            continue

        # 1. Placeholder / fake vanity data (hard error)
        for _, regex, msg in PLACEHOLDER_PATTERNS:
            if regex.search(raw_line):
                findings.append(
                    {
                        "severity": "error",
                        "rule_id": "PLACEHOLDER_SLOP",
                        "file": rel_path,
                        "line": line_no,
                        "snippet": stripped[:140],
                        "message": msg,
                    }
                )

        # 2. Self-narrating UI prose
        for _, regex, msg in SELF_NARRATION_PATTERNS:
            if regex.search(raw_line):
                findings.append(
                    {
                        "severity": "warning",
                        "rule_id": "SELF_NARRATING_COPY",
                        "file": rel_path,
                        "line": line_no,
                        "snippet": stripped[:140],
                        "message": msg,
                    }
                )

        # 3. Unmotivated default AI purple/indigo gradients (unless explicitly documented in DESIGN.md or token file)
        if not is_token_file:
            for grad_re in AI_GRADIENT_PATTERNS:
                if grad_re.search(raw_line) and "indigo" not in design_md_text.lower() and "violet" not in design_md_text.lower():
                    findings.append(
                        {
                            "severity": "warning",
                            "rule_id": "UNMOTIVATED_AI_GRADIENT",
                            "file": rel_path,
                            "line": line_no,
                            "snippet": stripped[:140],
                            "message": (
                                "Default AI indigo/violet/purple gradient detected without DESIGN.md authorization. "
                                "Use motivated domain tokens and restrained tinted neutrals."
                            ),
                        }
                    )
                    break

    if not project_only and ext in MARKUP_FILE_EXTS:
        findings.extend(detect_eyebrow_subtitle_stacks(lines, rel_path))
        findings.extend(detect_nested_rounded_boxes(content, rel_path))

    return findings


def cmd_audit(args: argparse.Namespace, repo_root: Path) -> int:
    registry_path = repo_root / ".agents" / "project-registry.yaml"
    registry = load_yaml(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {}
    assets = registry.get("assets") or {}
    raw_tokens = assets.get("style_tokens") or []
    token_patterns: List[str] = []
    if isinstance(raw_tokens, list):
        for item in raw_tokens:
            if isinstance(item, str) and item.strip():
                token_patterns.append(item.strip())
            elif isinstance(item, dict) and item.get("path"):
                token_patterns.append(str(item["path"]).strip())

    design_path = repo_root / "DESIGN.md"
    design_text = design_path.read_text(encoding="utf-8") if design_path.is_file() else ""
    has_token_system = bool(token_patterns or design_path.is_file())

    if args.paths:
        targets = expand_target_paths(repo_root, args.paths)
    else:
        try:
            targets = discover_changed_ui_files(repo_root)
        except (OSError, RuntimeError) as exc:
            print(json.dumps({"ok": False, "error": str(exc), "task_id": args.task_id}, ensure_ascii=False))
            return 2

    all_findings: List[Dict[str, Any]] = []
    scanned_rel: List[str] = []
    for fpath in targets:
        try:
            scanned_rel.append(fpath.relative_to(repo_root).as_posix())
        except ValueError:
            scanned_rel.append(str(fpath))
        all_findings.extend(
            audit_file(fpath, repo_root, token_patterns, design_text, has_token_system, project_only=args.project_only)
        )

    if args.strict:
        for f in all_findings:
            f["severity"] = "error"

    error_count = sum(1 for f in all_findings if f["severity"] == "error")
    warning_count = sum(1 for f in all_findings if f["severity"] == "warning")
    ok = error_count == 0

    report = {
        "ok": ok,
        "task_id": args.task_id,
        "project_only": args.project_only,
        "design_md_found": design_path.is_file(),
        "registered_style_tokens": token_patterns,
        "scanned_file_count": len(scanned_rel),
        "scanned_files": scanned_rel,
        "error_count": error_count,
        "warning_count": warning_count,
        "findings": all_findings,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Anti-AI-Slop UI auditor & DESIGN.md bootstrapper.")
    parser.add_argument("--repo-root", help="Override repository root.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    init_p = sub.add_parser("init-design", help="Create DESIGN.md from template and whitelist it in project-registry.yaml.")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing DESIGN.md.")

    aud_p = sub.add_parser("audit", help="Scan frontend files for AI-slop patterns, nested cards, fake data, and token drift.")
    aud_p.add_argument("--task-id", help="Optional task ID for reporting context.")
    aud_p.add_argument("--project-only", action="store_true", help="Only check raw colors against project token conventions.")
    aud_p.add_argument("--strict", action="store_true", help="Treat enabled warnings as errors.")
    aud_p.add_argument("paths", nargs="*", help="Optional files or directories to audit (defaults to git-modified UI files).")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())

    if args.subcommand == "init-design":
        return cmd_init_design(repo_root, force=args.force)
    if args.subcommand == "audit":
        return cmd_audit(args, repo_root)
    return 2


if __name__ == "__main__":
    sys.exit(main())
