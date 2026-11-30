#!/usr/bin/env python3
"""Unit tests for dev-docs (docs_audit.py) and its dev-govern auto-handoff hooks."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_AUDIT_SCRIPT = REPO_ROOT / "skills" / "dev-docs" / "scripts" / "docs_audit.py"
GOVERN_SCRIPT = REPO_ROOT / "skills" / "dev-govern" / "scripts" / "govern.py"


def run_py(script: Path, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    )


class DevDocsScriptsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self.tmp.name) / "docs-demo"
        self.proj.mkdir(parents=True)
        git(self.proj, "init")
        git(self.proj, "config", "user.email", "test@example.com")
        git(self.proj, "config", "user.name", "Tester")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_docs_audit_detects_issues_drift_and_integrates_with_govern(self) -> None:
        # 1. Seed a legacy repo with an extra stray markdown file before `govern.py init`
        (self.proj / "src").mkdir()
        (self.proj / "src" / "auth_service.py").write_text("def login(): return True\n", encoding="utf-8")
        (self.proj / "README.md").write_text(
            "# Demo App\n\n"
            "Auth logic lives in `src/auth_service.py` and legacy `src/deleted_module.py`.\n"
            "See [Missing Guide](./docs/missing.md) for details.\n"
            "```bash\n"
            "# Placeholder inside fenced block should NOT trigger STALE_CODE_REF\n"
            "cat src/not_a_real_example.py\n"
            "```\n",
            encoding="utf-8",
        )
        (self.proj / "OLD_NOTES.md").write_text("# Demo App\n", encoding="utf-8")

        # `govern.py init` should detect non-default .md and recommend `dev-docs`
        init_res = run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        self.assertEqual(init_res.returncode, 0, init_res.stderr)
        init_data = json.loads(init_res.stdout)
        self.assertEqual(init_data["recommended_next_skill"], "dev-docs")
        self.assertIn("OLD_NOTES.md", init_data["existing_markdown_files"])

        # `govern.py validate` should flag UNWHITELISTED_MARKDOWN and recommend `dev-docs`
        val_res = run_py(GOVERN_SCRIPT, "validate", cwd=self.proj)
        self.assertEqual(val_res.returncode, 1)
        val_data = json.loads(val_res.stdout)
        self.assertEqual(val_data["recommended_skill"], "dev-docs")

        git(self.proj, "add", ".")
        git(self.proj, "commit", "-m", "initial")

        # Modify src/auth_service.py to simulate post-implementation state before `govern finish`
        (self.proj / "src" / "auth_service.py").write_text("def login(): return 'v2'\n", encoding="utf-8")

        # 2. Run `docs_audit.py audit --with-drift` -> should catch all issue types + drift candidate
        bad_audit = run_py(DOCS_AUDIT_SCRIPT, "audit", "--with-drift", cwd=self.proj)
        self.assertEqual(bad_audit.returncode, 1)
        report = json.loads(bad_audit.stdout)
        self.assertFalse(report["ok"])

        issue_types = {item["type"] for item in report["issues"]}
        self.assertIn("UNWHITELISTED_MARKDOWN", issue_types)
        self.assertIn("BROKEN_LINK", issue_types)
        self.assertIn("STALE_CODE_REF", issue_types)
        self.assertIn("DUPLICATE_TITLE", issue_types)
        self.assertIn("EMPTY_DOC", issue_types)

        # Ensure fenced block path was NOT falsely reported
        stale_refs = {item["ref"] for item in report["issues"] if item["type"] == "STALE_CODE_REF"}
        self.assertEqual(stale_refs, {"src/deleted_module.py"})

        # Ensure README.md is surfaced as a drift candidate because it mentions src/auth_service.py
        drift_docs = {d["doc"]: d["matched_changed_files"] for d in report["drift_candidates"]}
        self.assertIn("README.md", drift_docs)
        self.assertIn("src/auth_service.py", drift_docs["README.md"])

        # `--warn-only` exits 0 even when issues exist
        warn_res = run_py(DOCS_AUDIT_SCRIPT, "audit", "--warn-only", cwd=self.proj)
        self.assertEqual(warn_res.returncode, 0)

        # 3. Clean up stray doc and fix broken link / stale code ref -> both audit & validate pass
        (self.proj / "OLD_NOTES.md").unlink()
        (self.proj / "README.md").write_text(
            "# Demo App\n\n"
            "Auth logic lives in `src/auth_service.py` (v2).\n"
            "See [Agent Rules](./AGENTS.md) for collaboration rules.\n",
            encoding="utf-8",
        )

        good_audit = run_py(DOCS_AUDIT_SCRIPT, "audit", cwd=self.proj)
        self.assertEqual(good_audit.returncode, 0, good_audit.stdout)
        self.assertTrue(json.loads(good_audit.stdout)["ok"])

        good_val = run_py(GOVERN_SCRIPT, "validate", cwd=self.proj)
        self.assertEqual(good_val.returncode, 0, good_val.stdout)
        self.assertIsNone(json.loads(good_val.stdout)["recommended_skill"])


if __name__ == "__main__":
    unittest.main()
