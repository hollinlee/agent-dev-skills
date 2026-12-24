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

    def test_governance_policy_is_separate_from_content_review(self) -> None:
        run_py(GOVERN_SCRIPT, "init", "--whitelist", cwd=self.proj)
        (self.proj / "AGENTS.md").write_text("# Rules\n" + "Instruction\n" * 121, encoding="utf-8")
        (self.proj / "README.md").write_text("# Export\nSee the guide.\n", encoding="utf-8")
        (self.proj / "extra.md").write_text("# Export\nFirst step\nSecond step\n", encoding="utf-8")
        result = run_py(DOCS_AUDIT_SCRIPT, "audit", "--max-lines", "2", cwd=self.proj)
        self.assertEqual(result.returncode, 0, result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["issues"], [])
        self.assertEqual({w["type"] for w in report["warnings"]}, {"EMPTY_DOC", "DUPLICATE_TITLE", "OVERSIZED_DOC"})
        self.assertNotIn("AGENTS.md", [w.get("path") for w in report["warnings"]])
        governance = json.loads(run_py(GOVERN_SCRIPT, "validate", cwd=self.proj).stdout)
        self.assertEqual(governance["recommended_skill"], "dev-govern")
        self.assertEqual({i["type"] for i in governance["issues"]}, {"UNWHITELISTED_MARKDOWN"})
        self.assertEqual([w["type"] for w in governance["warnings"]], ["AGENTS_MD_BLOAT"])

    def test_scan_skill_pack_links_images_and_fences(self) -> None:
        folder = self.proj / "skills" / "dev-govern"
        folder.mkdir(parents=True)
        (folder / "介绍 文档.md").write_text("# Guide\n", encoding="utf-8")
        (folder / "SKILL.md").write_text(
            "# Example\n[Guide](介绍%20文档.md#part)\n[Guide](<介绍 文档.md>)\n"
            "````markdown\n```sh\n[ignored](missing.md)\n```\n````\n"
            "`[example](placeholder.md)`\n![Image](missing.png)\n",
            encoding="utf-8",
        )
        result = run_py(DOCS_AUDIT_SCRIPT, "audit", cwd=self.proj)
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["doc_count"], 2)
        self.assertEqual([(i["target"], i["line"]) for i in report["issues"]], [("missing.png", 10)])

    def test_committed_and_pending_changes_including_unicode_names(self) -> None:
        git(self.proj, "config", "core.quotePath", "true")
        cli = self.proj / "export_cli.py"
        cli.write_text("flag = '--out'\n", encoding="utf-8")
        (self.proj / "README.md").write_text(
            "# Export\n```sh\npython3 export_cli.py --out result.csv\n```\n", encoding="utf-8"
        )
        (self.proj / "guide.md").write_text("# 目录\n参见 `新增/订单.py`\n", encoding="utf-8")
        git(self.proj, "add", ".")
        git(self.proj, "commit", "-qm", "initial")
        cli.write_text("flag = '--output-file'\n", encoding="utf-8")
        git(self.proj, "commit", "-qam", "rename export flag")
        (self.proj / "新增").mkdir()
        (self.proj / "新增" / "订单.py").touch()
        result = run_py(DOCS_AUDIT_SCRIPT, "audit", "--base-ref", "HEAD~1", cwd=self.proj)
        self.assertEqual(result.returncode, 0, result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(
            {i["doc"]: i["matched_changed_files"] for i in report["drift_candidates"]},
            {"README.md": ["export_cli.py"], "guide.md": ["新增/订单.py"]},
        )
        sync = run_py(GOVERN_SCRIPT, "sync-check", "--base-ref", "HEAD~1", cwd=self.proj)
        self.assertEqual(json.loads(sync.stdout)["changed_code_files"], ["export_cli.py", "新增/订单.py"])
        invalid = run_py(DOCS_AUDIT_SCRIPT, "audit", "--warn-only", "--base-ref", "unknown-ref", cwd=self.proj)
        self.assertEqual(invalid.returncode, 2)
        self.assertFalse(json.loads(invalid.stdout)["ok"])

    def test_failed_comparison_cannot_authorize_cleanup(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        git(self.proj, "add", ".")
        git(self.proj, "commit", "-qm", "init")
        path = self.proj / ".dev" / "tasks" / "sample" / "plan.md"
        path.parent.mkdir(parents=True)
        path.write_text("# Unfinished work", encoding="utf-8")
        args = ("--task-id", "sample", "--base-ref", "missing-ref")
        check = run_py(GOVERN_SCRIPT, "sync-check", *args, cwd=self.proj)
        self.assertFalse(json.loads(check.stdout)["ok"])
        self.assertNotEqual(check.returncode, 0)
        for decision in [("--docs-synced",), ("--no-doc-impact", "internal change")]:
            result = run_py(GOVERN_SCRIPT, "finish", *args, *decision, cwd=self.proj)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertEqual(report["blocking_reasons"][0]["type"], "GIT_COMPARISON_FAILED")
            self.assertFalse(report["drafts_removed"])
            self.assertTrue(path.exists())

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
        init_res = run_py(GOVERN_SCRIPT, "init", "--whitelist", cwd=self.proj)
        self.assertEqual(init_res.returncode, 0, init_res.stderr)
        init_data = json.loads(init_res.stdout)
        self.assertEqual(init_data["recommended_next_skill"], "dev-docs")
        self.assertIn("OLD_NOTES.md", init_data["existing_markdown_files"])

        # `govern.py validate` should own the whitelist violation
        val_res = run_py(GOVERN_SCRIPT, "validate", cwd=self.proj)
        self.assertEqual(val_res.returncode, 1)
        val_data = json.loads(val_res.stdout)
        self.assertEqual(val_data["recommended_skill"], "dev-govern")
        self.assertIn("UNWHITELISTED_MARKDOWN", {i["type"] for i in val_data["issues"]})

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
        self.assertEqual(issue_types, {"BROKEN_LINK"})
        self.assertEqual(
            {item["type"] for item in report["warnings"]}, {"DUPLICATE_TITLE", "EMPTY_DOC", "STALE_CODE_REF"}
        )
        stale_refs = {item["ref"] for item in report["warnings"] if item["type"] == "STALE_CODE_REF"}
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
