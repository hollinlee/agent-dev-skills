"""Git paths shared by documentation audits and pre-cleanup checks."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


class GitComparisonError(ValueError):
    """The requested comparison could not be verified."""


def changed_paths(repo_root: Path, base_ref: str | None = None) -> list[str]:
    """Inspect uncommitted changes and, optionally, a verified commit range."""
    def git(*args: str) -> bytes:
        try:
            proc = subprocess.run(["git", *args], cwd=repo_root, capture_output=True, timeout=20, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitComparisonError(str(exc)) from exc
        if proc.returncode:
            raise GitComparisonError(os.fsdecode(proc.stderr).strip() or "Git comparison failed")
        return proc.stdout

    status = git("status", "--porcelain=v1", "-z", "--no-renames", "-uall")
    paths = {os.fsdecode(entry[3:]) for entry in status.split(b"\0") if entry}
    if base_ref is not None:
        base = git("rev-parse", "--verify", "--end-of-options", base_ref + "^{commit}").decode().strip()
        diff = git("diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--")
        paths.update(os.fsdecode(entry) for entry in diff.split(b"\0") if entry)
    return sorted(path for path in paths if not path.startswith(".dev/"))
