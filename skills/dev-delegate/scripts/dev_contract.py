"""Shared, side-effect-free plan and registry checks for local work and optional CLI jobs."""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Any

SAFE_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse YAML using PyYAML if available, otherwise a clean indentation-based subset + JSON fallback."""
    stripped = text.strip()
    if not stripped:
        return {}
    if stripped.startswith("{"):
        return json.loads(stripped)
    try:
        import yaml  # type: ignore

        try:
            loaded = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML: {exc}") from exc
        return loaded if isinstance(loaded, dict) else {}
    except ImportError:
        pass

    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        clean = _strip_yaml_comment(raw).rstrip()
        if not clean.strip():
            continue
        indent = len(clean) - len(clean.lstrip(" "))
        lines.append((indent, clean.strip()))

    if not lines:
        return {}
    val, _ = _parse_yaml_block(lines, 0, lines[0][0])
    return val if isinstance(val, dict) else {}


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and (idx == 0 or line[idx - 1].isspace()):
            return line[:idx]
    return line


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if not val or val in ("null", "~"):
        return None
    if val in ("true", "True"):
        return True
    if val in ("false", "False"):
        return False
    if (val.startswith("[") and val.endswith("]")) or (val.startswith("{") and val.endswith("}")):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                if not inner:
                    return []
                return [_parse_scalar(part) for part in inner.split(",")]
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        if val.startswith('"'):
            try:
                return json.loads(val)
            except json.JSONDecodeError:
                return val[1:-1]
        return val[1:-1]
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    return val


def _parse_yaml_block(lines: list[tuple[int, str]], start: int, base_indent: int) -> tuple[Any, int]:
    if start >= len(lines):
        return {}, start
    _, first_content = lines[start]
    if first_content.startswith("- ") or first_content == "-":
        items: list[Any] = []
        idx = start
        while idx < len(lines):
            indent, content = lines[idx]
            if indent < base_indent or not (content.startswith("- ") or content == "-"):
                break
            if indent > base_indent:
                break
            rest = content[1:].strip()
            idx += 1
            if not rest:
                if idx < len(lines) and lines[idx][0] > base_indent:
                    sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                    items.append(sub)
                else:
                    items.append(None)
            elif re.match(r"^[a-zA-Z_][\w-]*:(?: |$)", rest):
                k, v = rest.split(":", 1)
                entry: dict[str, Any] = {k.strip(): _parse_scalar(v) if v.strip() else None}
                if not v.strip() and idx < len(lines) and lines[idx][0] > base_indent:
                    sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                    entry[k.strip()] = sub
                elif idx < len(lines) and lines[idx][0] > base_indent:
                    sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                    if isinstance(sub, dict):
                        entry.update(sub)
                items.append(entry)
            else:
                items.append(_parse_scalar(rest))
        return items, idx

    if first_content in ("[]", "{}"):
        return _parse_scalar(first_content), start + 1

    mapping: dict[str, Any] = {}
    idx = start
    while idx < len(lines):
        indent, content = lines[idx]
        if indent < base_indent:
            break
        if indent > base_indent or content.startswith("- "):
            break
        if ":" not in content:
            idx += 1
            continue
        key, rest = content.split(":", 1)
        key = key.strip().strip('"').strip("'")
        rest = rest.strip()
        idx += 1
        if rest:
            mapping[key] = _parse_scalar(rest)
        else:
            if idx < len(lines) and lines[idx][0] > base_indent:
                sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                mapping[key] = sub
            else:
                mapping[key] = None
    return mapping, idx


def matches_any_pattern(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern.strip()) for pattern in patterns if pattern.strip())


def string_list(data: dict[str, Any], key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise ValueError(f"{key} must be a list of non-empty strings.")
    return [item.strip() for item in value]


def validate_path(root: Path, path: str) -> None:
    if (
        not path
        or "\\" in path
        or "\x00" in path
        or re.match(r"^[A-Za-z]:", path)
        or any(p in ("", ".", "..", ".git") for p in path.split("/"))
        or not (root / path).resolve().is_relative_to(root)
    ):
        raise ValueError(f"Expected a repository-relative path, got {path!r}.")


def validate_scope(root: Path, paths: list[str], docs: list[str]) -> None:
    if not paths:
        raise ValueError("Declare a non-empty allowed_files list or pass --allowed-files.")
    for path in paths:
        validate_path(root, path)
        if path in ("*", "**", "**/*"):
            raise ValueError("Narrow the scope to the files or module being changed.")
        if path.lower().endswith(".md") and not matches_any_pattern(path, docs):
            raise ValueError(f"{path!r} is outside docs_whitelist.")


def read_contract(
    root: Path, task_id: str | None, quick: list[str] | None = None
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """Validate write intent before starting work. Never run commands supplied by a plan."""
    registry_path = root / ".agents/project-registry.yaml"
    registry = parse_simple_yaml(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {}
    docs = string_list(registry, "docs_whitelist") if "docs_whitelist" in registry else ["README.md", "AGENTS.md"]
    if quick is not None:
        validate_scope(root, quick, docs)
        return {"allowed_files": quick, "cleanup_targets": []}, registry, docs

    if not task_id or not SAFE_TASK_ID_RE.fullmatch(task_id):
        raise ValueError("A valid task ID is required.")
    plan = root / ".dev/tasks" / task_id / "plan.md"
    if not plan.is_file():
        raise ValueError(f"Contract not found: {plan}")
    lines = plan.read_text(encoding="utf-8").splitlines()
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if not end or lines[0].strip() != "---":
        raise ValueError("plan.md requires YAML frontmatter between --- lines.")
    fm = parse_simple_yaml("\n".join(lines[1:end]))
    version = fm.get("contract_version", 1)
    if version not in (1, 2) or fm.get("task_id", task_id) != task_id:
        raise ValueError("Check contract_version (1 or 2) and task_id against the task directory.")
    if fm.get("status") == "draft" or (version == 2 and fm.get("status") not in ("ready", "approved")):
        raise ValueError("Finish the draft and set status to ready when the scope and checks are defined.")
    for key in ("allowed_files", "cleanup_targets", "must_reuse", "fast_checks", "acceptance"):
        fm[key] = string_list(fm, key)
    validate_scope(root, fm["allowed_files"], docs)
    if version == 2 and not fm["acceptance"]:
        raise ValueError("acceptance must describe at least one observable result and how to check it.")
    for asset in fm["must_reuse"]:
        path = asset.split("#", 1)[0]
        validate_path(root, path)
        if version == 2 and not (root / path).exists():
            raise ValueError(f"Missing must_reuse asset: {path}")
    for target in fm["cleanup_targets"]:
        kind, _, spec = target.partition(":")
        path, _, needle = spec.partition("::")
        if (
            kind not in ("file", "symbol", "pattern")
            or (kind == "file" and path != spec)
            or (kind != "file" and not needle.strip())
            or any(c in path for c in "*?[")
        ):
            raise ValueError(f"Invalid cleanup target {target!r}. Use file:path or symbol:path::name.")
        validate_scope(root, [path], docs)
        if kind != "file" and not matches_any_pattern(path, fm["allowed_files"]):
            raise ValueError(f"Add {path} to allowed_files for the requested symbol cleanup.")
    return fm, registry, docs
