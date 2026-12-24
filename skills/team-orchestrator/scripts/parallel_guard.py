"""Check whether two declared repository tasks can run in parallel."""

from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import Path, PureWindowsPath


def _has_glob(part: str) -> bool:
    return any(char in part for char in "*?[")


def _normalize(path: str, root: Path | None) -> tuple[str, ...]:
    # Use a single portable spelling for declarations.
    windows_path = PureWindowsPath(path)
    if path.startswith("/") or windows_path.drive or "\\" in path:
        raise ValueError(f"Expected a repository-relative POSIX path: {path!r}")
    parts = tuple(part for part in path.split("/") if part not in ("", "."))
    if ".." in parts:
        raise ValueError(f"Parent traversal is forbidden: {path!r}")
    if root is None:
        return parts

    prefix_length = next((i for i, part in enumerate(parts) if _has_glob(part)), len(parts))
    try:
        resolved = root.joinpath(*parts[:prefix_length]).resolve()
        prefix = resolved.relative_to(root).parts
    except (ValueError, OSError, RuntimeError) as error:
        raise ValueError(f"Cannot resolve path inside the repository: {path!r}") from error
    return prefix + parts[prefix_length:]


def _fields(task: dict, root: Path | None) -> tuple:
    def valid_string(value: object) -> bool:
        return isinstance(value, str) and bool(value.strip()) and "\x00" not in value

    if not isinstance(task, dict) or not valid_string(task.get("id")):
        raise ValueError("Each task must have a nonempty string id")
    for field in ("reads", "writes", "resources"):
        values = task.get(field)
        if not isinstance(values, list) or not all(map(valid_string, values)):
            raise ValueError(f"Task {task['id']!r} must declare {field} as a list of strings")
    return (
        task["id"],
        [_normalize(path, root) for path in task["reads"]],
        [_normalize(path, root) for path in task["writes"]],
        set(task["resources"]),
    )


def _literal_prefix(pattern: str) -> str:
    return pattern[
        : next(
            (i for i, char in enumerate(pattern) if char in "*?["),
            len(pattern),
        )
    ]


def _paths_overlap(a: tuple[str, ...], b: tuple[str, ...]) -> bool:
    # A wildcard directory can hide a symlink to any other scope.
    if any(_has_glob(part) for parts in (a, b) for part in parts[:-1]):
        return True
    if not a or not b:
        return True
    left, right = ("/".join(parts).casefold() for parts in (a, b))
    left_prefix, right_prefix = map(_literal_prefix, (left, right))
    if left_prefix == left and right_prefix == right:
        return left == right or left.startswith(right + "/") or right.startswith(left + "/")
    if left_prefix != left and right_prefix != right:
        # The first wildcard may span slashes. Divergent literal prefixes still
        # prove disjoint coverage, even when either pattern can match descendants.
        return left_prefix.startswith(right_prefix) or right_prefix.startswith(left_prefix)

    literal, pattern, prefix = (left, right, right_prefix) if left_prefix == left else (right, left, left_prefix)
    parts = literal.split("/")
    if any(fnmatchcase("/".join(parts[:i]), pattern) for i in range(1, len(parts) + 1)):
        return True
    # A declaration for a directory also covers any possible match beneath it.
    descendant_prefix = literal + "/"
    return prefix.startswith(descendant_prefix) or descendant_prefix.startswith(prefix)


def conflict(a: dict, b: dict, *, root: Path | None = None) -> str | None:
    """Return a conflict reason or None, raising ValueError on invalid declarations.

    Globs use whole-path fnmatch syntax, including wildcards that match slashes.
    Path comparisons fold case to account for case-insensitive filesystems.
    With root, only literal prefixes are resolved, so wildcard matches through
    symlinks are not expanded.
    """
    if root is not None:
        try:
            root = root.resolve(strict=True)
        except (OSError, RuntimeError) as error:
            raise ValueError("root must be an existing repository directory") from error
        if not root.is_dir():
            raise ValueError("root must be an existing repository directory")

    a_id, a_reads, a_writes, a_resources = _fields(a, root)
    b_id, b_reads, b_writes, b_resources = _fields(b, root)
    if a_id == b_id:
        return f"same task id: {a_id!r}"
    resources = a_resources & b_resources
    if resources:
        return f"shared resource: {min(resources)!r}"
    for kind, first, second in (
        ("write/write", a_writes, b_writes),
        ("write/read", a_writes, b_reads),
        ("read/write", a_reads, b_writes),
    ):
        for left in first:
            for right in second:
                if _paths_overlap(left, right):
                    return f"{kind} overlap: {'/'.join(left) or '.'!r} and {'/'.join(right) or '.'!r}"
    return None
