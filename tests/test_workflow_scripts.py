#!/usr/bin/env python3
"""End-to-end unit tests for agent-dev-skills scripts (zero external dependencies)."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DISPATCH_SCRIPT = REPO_ROOT / "skills" / "team-orchestrator" / "scripts" / "codex_dispatch.py"
INIT_TASK_SCRIPT = REPO_ROOT / "skills" / "dev-plan" / "scripts" / "init_task.py"
VERIFY_GATE_SCRIPT = REPO_ROOT / "skills" / "dev-review" / "scripts" / "verify_gate.py"
GOVERN_SCRIPT = REPO_ROOT / "skills" / "dev-govern" / "scripts" / "govern.py"


def run_py(script: Path, *args: str, cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
    # Never pick up developer-specific routes or profiles from the real home directory.
    merged_env.update(HOME=str(cwd.parent), CODEX_HOME=str(cwd.parent / ".codex"))
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        env=merged_env,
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


class WorkflowScriptsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self.tmp.name) / "demo-app"
        self.proj.mkdir(parents=True)
        git(self.proj, "init")
        git(self.proj, "config", "user.email", "test@example.com")
        git(self.proj, "config", "user.name", "Tester")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _create_mock_codex(self) -> Path:
        """Create an executable mock `codex` CLI recording args/stdin and simulating JSONL + -o output."""
        bin_dir = Path(self.tmp.name) / "mock-bin"
        bin_dir.mkdir(exist_ok=True)
        codex_path = bin_dir / "codex"
        script_code = """#!/usr/bin/env python3
import fcntl, json, os, sys
from pathlib import Path

args = sys.argv[1:]
if args == ["--version"]:
    print("codex-cli 0.99.0-mock")
    sys.exit(0)

prompt_stdin = sys.stdin.read()
log_file = Path(os.environ["MOCK_CODEX_LOG"])
lock_file = Path(str(log_file) + ".lock")
with lock_file.open("a+") as lfh:
    fcntl.flock(lfh.fileno(), fcntl.LOCK_EX)
    records = json.loads(log_file.read_text()) if log_file.exists() else []
    records.append({"args": args, "stdin_len": len(prompt_stdin), "stdin": prompt_stdin})
    seq = len(records)
    log_file.write_text(json.dumps(records))
    fcntl.flock(lfh.fileno(), fcntl.LOCK_UN)

out_path = None
if "-o" in args:
    out_path = Path(args[args.index("-o") + 1])

is_resume = "resume" in args
if is_resume:
    thread_id = args[args.index("resume") + 1]
else:
    profile = args[args.index("--profile") + 1] if "--profile" in args else "default"
    thread_id = f"thread-{profile}-{seq}"

reply = os.environ.get("MOCK_CODEX_REPLY", "All good.\\nVERDICT: APPROVED")
print(json.dumps({"type": "thread.started", "thread_id": thread_id}))
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": reply}}))
if out_path:
    out_path.write_text(reply + "\\n")
sys.exit(int(os.environ.get("MOCK_EXIT", 0)))
"""
        codex_path.write_text(script_code, encoding="utf-8")
        codex_path.chmod(codex_path.stat().st_mode | stat.S_IEXEC)
        return codex_path

    def test_optional_registry_keeps_scope_and_link_checks(self) -> None:
        (self.proj / "指南.md").write_text("# 指南\n", encoding="utf-8")
        gate = ["--allowed-files", "指南.md"]
        for flags in (["--preflight"], []):
            result = run_py(VERIFY_GATE_SCRIPT, *gate, *flags, cwd=self.proj)
            self.assertEqual(result.returncode, 0, result.stdout)
        outside = run_py(VERIFY_GATE_SCRIPT, "--allowed-files", "other.md", cwd=self.proj)
        self.assertEqual(json.loads(outside.stdout)["violations"][0]["type"], "OUT_OF_SCOPE_FILE")
        self.assertEqual(run_py(GOVERN_SCRIPT, "validate", cwd=self.proj).returncode, 0)
        init = run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        self.assertFalse(json.loads(init.stdout)["registry_found"])
        registry = self.proj / ".agents/project-registry.yaml"
        self.assertFalse(registry.exists())
        (self.proj / "AGENTS.md").write_text("rule\n" * 125, encoding="utf-8")
        init = run_py(GOVERN_SCRIPT, "init", "--registry", cwd=self.proj)
        self.assertFalse(json.loads(init.stdout)["whitelist_enabled"])
        self.assertTrue(registry.exists())
        valid = json.loads(run_py(GOVERN_SCRIPT, "validate", cwd=self.proj).stdout)
        self.assertTrue(valid["ok"], valid)
        self.assertEqual(valid["warnings"][0]["type"], "AGENTS_MD_BLOAT")
        (self.proj / "指南.md").write_text("[缺失](missing.md)\n", encoding="utf-8")
        for command in ("validate", "sync-check"):
            result = run_py(GOVERN_SCRIPT, command, cwd=self.proj)
            self.assertIn("BROKEN_DOC_LINK", result.stdout)
            self.assertEqual(result.returncode, 1)
        registry.write_text('assets:\n  shared_modules: ["missing.py"]\ndocs_whitelist: []\n', encoding="utf-8")
        invalid = json.loads(run_py(GOVERN_SCRIPT, "validate", cwd=self.proj).stdout)
        self.assertFalse(invalid["whitelist_enabled"])
        self.assertIn("MISSING_REGISTERED_ASSET", {i["type"] for i in invalid["issues"]})

    def test_finish_preserves_reused_task_evidence_and_requires_explicit_discard(self) -> None:
        task = self.proj / ".dev/tasks/profile"
        finish = ("finish", "--task-id", "profile", "--no-doc-impact", "benchmark only")
        saved = []
        for run in ("baseline", "candidate"):
            (task / "measurements").mkdir(parents=True)
            (task / "measurements/raw.csv").write_text(run, encoding="utf-8")
            (task / "decision.md").write_text("Keep old algorithm", encoding="utf-8")
            result = run_py(GOVERN_SCRIPT, *finish, cwd=self.proj)
            self.assertEqual(result.returncode, 0, result.stdout)
            report = json.loads(result.stdout)
            self.assertFalse(report["discarded"])
            saved.append(self.proj / report["archived_to"])
            self.assertFalse(task.exists())
        self.assertNotEqual(*saved)
        self.assertEqual(json.loads(run_py(GOVERN_SCRIPT, "status", cwd=self.proj).stdout)["tasks"], [])
        task.mkdir()
        (task / "state.json").write_text('{"active_runs":{"job":{}}}', encoding="utf-8")
        blocked = run_py(GOVERN_SCRIPT, *finish, "--discard", cwd=self.proj)
        self.assertEqual(blocked.returncode, 1)
        self.assertTrue((task / "state.json").is_file())
        (task / "state.json").write_text("{}", encoding="utf-8")
        discard = json.loads(run_py(GOVERN_SCRIPT, *finish, "--discard", cwd=self.proj).stdout)
        self.assertTrue(discard["discarded"])
        self.assertIsNone(discard["archived_to"])
        self.assertFalse(task.exists())
        self.assertEqual([(d / "measurements/raw.csv").read_text() for d in saved], ["baseline", "candidate"])
        for directory in saved:
            self.assertEqual((directory / "decision.md").read_text(), "Keep old algorithm")
            git(self.proj, "check-ignore", str(directory / "decision.md"))

    def test_govern_init_validate_and_finish_lifecycle(self) -> None:
        # 1. Init repository governance
        res = run_py(GOVERN_SCRIPT, "init", "--whitelist", cwd=self.proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        init_payload = json.loads(res.stdout)
        self.assertTrue(init_payload["ok"])
        self.assertTrue((self.proj / ".agents" / "project-registry.yaml").is_file())
        self.assertTrue((self.proj / ".agents" / "delegate.yaml").is_file())
        self.assertTrue((self.proj / "AGENTS.md").is_file())
        self.assertIn(".dev/", (self.proj / ".gitignore").read_text(encoding="utf-8"))

        # 2. Validate clean state
        val_ok = run_py(GOVERN_SCRIPT, "validate", cwd=self.proj)
        self.assertEqual(val_ok.returncode, 0, val_ok.stdout)

        # 3. Create an unwhitelisted stray markdown file -> validate must fail
        (self.proj / "RANDOM_NOTES.md").write_text("# Stray draft\n", encoding="utf-8")
        val_bad = run_py(GOVERN_SCRIPT, "validate", cwd=self.proj)
        self.assertEqual(val_bad.returncode, 1)
        bad_data = json.loads(val_bad.stdout)
        self.assertEqual(bad_data["issues"][0]["type"], "UNWHITELISTED_MARKDOWN")
        (self.proj / "RANDOM_NOTES.md").unlink()

        # 4. Scaffold task via init_task.py; finish WITHOUT doc-sync confirmation MUST block and keep drafts
        plan_init = run_py(INIT_TASK_SCRIPT, "--task-id", "feat-theme", "--title", "Unified Theme", cwd=self.proj)
        self.assertEqual(plan_init.returncode, 0, plan_init.stderr)
        self.assertTrue((self.proj / ".dev" / "tasks" / "feat-theme" / "plan.md").is_file())

        fin_blocked = run_py(GOVERN_SCRIPT, "finish", "--task-id", "feat-theme", cwd=self.proj)
        self.assertEqual(fin_blocked.returncode, 1, fin_blocked.stdout)
        blocked_payload = json.loads(fin_blocked.stdout)
        self.assertFalse(blocked_payload["ok"])
        self.assertFalse(blocked_payload["drafts_removed"])
        self.assertEqual(blocked_payload["blocking_reasons"][0]["type"], "DOC_SYNC_REQUIRED")
        self.assertTrue((self.proj / ".dev" / "tasks" / "feat-theme").is_dir())

        fin = run_py(
            GOVERN_SCRIPT,
            "finish",
            "--task-id",
            "feat-theme",
            "--no-doc-impact",
            "No external behavior or documentation impact.",
            cwd=self.proj,
        )
        self.assertEqual(fin.returncode, 0, fin.stdout)
        self.assertFalse((self.proj / ".dev" / "tasks" / "feat-theme").exists())

    def test_govern_sync_check_and_finish_block_stale_docs_and_lazy_bypass(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        (self.proj / "src").mkdir(parents=True)
        (self.proj / "docs").mkdir(parents=True)
        (self.proj / "src" / "old_auth.py").write_text("def old_login():\n    return True\n", encoding="utf-8")
        (self.proj / "src" / "utils.py").write_text(
            "def keep_fn():\n    return 1\n\ndef legacyTokenHelper():\n    return 2\n",
            encoding="utf-8",
        )
        (self.proj / "docs" / "guide.md").write_text("# Guide\nSee `src/utils.py`.\n", encoding="utf-8")
        (self.proj / "README.md").write_text(
            "# Demo\n"
            "Auth entrypoint: `src/old_auth.py`.\n"
            "Token helper: `legacyTokenHelper`.\n"
            "See [Guide](docs/guide.md) and [Old Spec](docs/missing_spec.md).\n",
            encoding="utf-8",
        )
        (self.proj / "CHANGELOG.md").write_text(
            "# Changelog\n- Historical note mentioning `src/old_auth.py` and `legacyTokenHelper`.\n",
            encoding="utf-8",
        )
        (self.proj / ".agents" / "project-registry.yaml").write_text(
            'assets:\n'
            '  style_tokens: []\n'
            '  config_centers: []\n'
            '  shared_modules:\n'
            '    - "src/utils.py"\n'
            'docs_whitelist:\n'
            '  - "README.md"\n'
            '  - "AGENTS.md"\n'
            '  - "CHANGELOG.md"\n'
            '  - "docs/guide.md"\n'
            'governance:\n'
            '  agents_md_max_lines: 120\n',
            encoding="utf-8",
        )
        git(self.proj, "add", ".")
        git(self.proj, "commit", "-m", "initial")

        # Create plan with cleanup_targets, then apply code changes (without updating docs yet)
        run_py(INIT_TASK_SCRIPT, "--task-id", "auth-v2", "--title", "Auth V2", cwd=self.proj)
        plan_md = self.proj / ".dev" / "tasks" / "auth-v2" / "plan.md"
        plan_md.write_text(
            '---\n'
            'task_id: "auth-v2"\n'
            'title: "Auth V2"\n'
            'allowed_files:\n'
            '  - "src/new_auth.py"\n'
            '  - "src/utils.py"\n'
            'must_reuse: []\n'
            'cleanup_targets:\n'
            '  - "file:src/old_auth.py"\n'
            '  - "symbol:src/utils.py::legacyTokenHelper"\n'
            'fast_checks: []\n'
            '---\n\n# Plan\n',
            encoding="utf-8",
        )
        (self.proj / "src" / "old_auth.py").unlink()
        (self.proj / "src" / "new_auth.py").write_text("def new_login():\n    return True\n", encoding="utf-8")
        (self.proj / "src" / "utils.py").write_text("def keep_fn():\n    return 1\n", encoding="utf-8")

        # 1. sync-check must catch stale cleanup references + broken link in README.md, while ignoring CHANGELOG.md
        sync_bad = run_py(GOVERN_SCRIPT, "sync-check", "--task-id", "auth-v2", cwd=self.proj)
        self.assertEqual(sync_bad.returncode, 1, sync_bad.stdout)
        sync_data = json.loads(sync_bad.stdout)
        self.assertFalse(sync_data["ok"])
        issue_types = {i["type"] for i in sync_data["stale_doc_issues"]}
        self.assertIn("STALE_CLEANUP_REFERENCE", issue_types)
        self.assertIn("BROKEN_DOC_LINK", issue_types)
        stale_refs = {i.get("stale_ref") for i in sync_data["stale_doc_issues"] if i["type"] == "STALE_CLEANUP_REFERENCE"}
        self.assertIn("src/old_auth.py", stale_refs)
        self.assertIn("legacyTokenHelper", stale_refs)
        self.assertFalse(any(i.get("path") == "CHANGELOG.md" for i in sync_data["stale_doc_issues"]))
        guide_entry = next(d for d in sync_data["whitelisted_docs"] if d["path"] == "docs/guide.md")
        self.assertIn("src/utils.py", guide_entry["mentions_changed_files"])

        # 2. finish with --no-doc-impact MUST still be hard-blocked when stale refs / broken links exist, keeping drafts!
        fin_stale = run_py(
            GOVERN_SCRIPT,
            "finish",
            "--task-id",
            "auth-v2",
            "--no-doc-impact",
            "Attempt bypass while docs are stale",
            cwd=self.proj,
        )
        self.assertEqual(fin_stale.returncode, 1, fin_stale.stdout)
        stale_fin_data = json.loads(fin_stale.stdout)
        self.assertFalse(stale_fin_data["drafts_removed"])
        self.assertIn("STALE_DOC_REFERENCES", {b["type"] for b in stale_fin_data["blocking_reasons"]})
        self.assertTrue((self.proj / ".dev" / "tasks" / "auth-v2" / "plan.md").is_file())

        # 3. Clean stale refs in README.md, commit README only so working tree has code changes but zero modified docs,
        #    then verify --docs-synced blocks lazy claim (NO_DOC_EDITS_DETECTED).
        (self.proj / "README.md").write_text(
            "# Demo\nAuth entrypoint: `src/new_auth.py`.\nSee [Guide](docs/guide.md).\n",
            encoding="utf-8",
        )
        git(self.proj, "add", "README.md")
        git(self.proj, "commit", "-m", "clean docs separately")

        fin_lazy = run_py(GOVERN_SCRIPT, "finish", "--task-id", "auth-v2", "--docs-synced", cwd=self.proj)
        self.assertEqual(fin_lazy.returncode, 1, fin_lazy.stdout)
        lazy_data = json.loads(fin_lazy.stdout)
        self.assertFalse(lazy_data["drafts_removed"])
        self.assertIn("NO_DOC_EDITS_DETECTED", {b["type"] for b in lazy_data["blocking_reasons"]})
        self.assertTrue((self.proj / ".dev" / "tasks" / "auth-v2").is_dir())

        # 4. Passing --base-ref HEAD~1 sees the committed README.md update, OR updating README.md in working tree passes!
        fin_with_base = run_py(
            GOVERN_SCRIPT,
            "finish",
            "--task-id",
            "auth-v2",
            "--docs-synced",
            "--base-ref",
            "HEAD~1",
            cwd=self.proj,
        )
        self.assertEqual(fin_with_base.returncode, 0, fin_with_base.stdout)
        ok_data = json.loads(fin_with_base.stdout)
        self.assertTrue(ok_data["ok"])
        self.assertTrue(ok_data["drafts_removed"])
        self.assertEqual(ok_data["doc_sync_mode"], "docs_synced")
        self.assertIn("README.md", ok_data["modified_docs"])
        self.assertFalse((self.proj / ".dev" / "tasks" / "auth-v2").exists())

    def test_verify_gate_enforces_scope_cleanup_docs_and_hardcode_rules(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        # Setup initial tracked files
        (self.proj / "src" / "styles").mkdir(parents=True)
        (self.proj / "src" / "components").mkdir(parents=True)
        (self.proj / "src" / "styles" / "tokens.css").write_text(":root { --brand: #112233; }\n", encoding="utf-8")
        (self.proj / "src" / "components" / "OldBtn.tsx").write_text("export const OldBtn = () => null;\n", encoding="utf-8")
        (self.proj / "src" / "components" / "utils.ts").write_text(
            "export function keepMe() { return 1; }\nexport function legacyHelper() { return 2; }\n",
            encoding="utf-8",
        )
        (self.proj / "README.md").write_text("# Demo\n", encoding="utf-8")

        # Register tokens.css as official style_tokens
        (self.proj / ".agents" / "project-registry.yaml").write_text(
            'assets:\n'
            '  style_tokens:\n'
            '    - "src/styles/tokens.css"\n'
            '  config_centers: []\n'
            '  shared_modules:\n'
            '    - "src/components/utils.ts"\n'
            'docs_whitelist:\n'
            '  - "README.md"\n'
            '  - "AGENTS.md"\n'
            'anti_hardcode:\n'
            '  enable_builtin_rules: true\n',
            encoding="utf-8",
        )
        git(self.proj, "add", ".")
        git(self.proj, "commit", "-m", "initial")

        # Create task plan contract
        run_py(INIT_TASK_SCRIPT, "--task-id", "btn-upgrade", cwd=self.proj)
        plan_md = self.proj / ".dev" / "tasks" / "btn-upgrade" / "plan.md"
        plan_md.write_text(
            '---\n'
            'task_id: "btn-upgrade"\n'
            'title: "Upgrade Button"\n'
            'allowed_files:\n'
            '  - "src/styles/tokens.css"\n'
            '  - "src/components/NewBtn.tsx"\n'
            '  - "src/components/utils.ts"\n'
            'must_reuse:\n'
            '  - "src/styles/tokens.css#--brand-accent"\n'
            'cleanup_targets:\n'
            '  - "file:src/components/OldBtn.tsx"\n'
            '  - "symbol:src/components/utils.ts::legacyHelper"\n'
            'fast_checks:\n'
            '  - "echo ok"\n'
            '---\n\n# Plan\n',
            encoding="utf-8",
        )

        # Case A: Violations present (hardcoded hex in component, OldBtn & legacyHelper not deleted, out-of-scope file, unauthorized .md)
        (self.proj / "src" / "components" / "NewBtn.tsx").write_text(
            'export const NewBtn = () => <button style={{ color: "#ff00aa" }} />;\n',
            encoding="utf-8",
        )
        (self.proj / "src" / "sneaky.ts").write_text("export const x = 1;\n", encoding="utf-8")
        (self.proj / "MIGRATION_SUMMARY.md").write_text("# Summary\n", encoding="utf-8")

        bad_gate = run_py(VERIFY_GATE_SCRIPT, "--task-id", "btn-upgrade", cwd=self.proj)
        self.assertEqual(bad_gate.returncode, 1)
        bad_report = json.loads(bad_gate.stdout)
        v_types = {v["type"] for v in bad_report["violations"]}
        self.assertIn("OUT_OF_SCOPE_FILE", v_types)
        self.assertIn("UNAUTHORIZED_MARKDOWN_FILE", v_types)
        self.assertIn("LEFTOVER_CLEANUP_FILE", v_types)
        self.assertIn("LEFTOVER_CLEANUP_SYMBOL", v_types)
        self.assertIn("HARDCODE_VIOLATION", v_types)

        # Case B: Fix all violations (hex color inside tokens.css is allowed, component uses CSS var, cleanup targets removed)
        (self.proj / "src" / "sneaky.ts").unlink()
        (self.proj / "MIGRATION_SUMMARY.md").unlink()
        (self.proj / "src" / "components" / "OldBtn.tsx").unlink()
        (self.proj / "src" / "components" / "utils.ts").write_text(
            "export function keepMe() { return 1; }\n",
            encoding="utf-8",
        )
        (self.proj / "src" / "styles" / "tokens.css").write_text(
            ":root { --brand: #112233; --brand-accent: #ff00aa; }\n",
            encoding="utf-8",
        )
        (self.proj / "src" / "components" / "NewBtn.tsx").write_text(
            'export const NewBtn = () => <button className="btn-accent" />;\n',
            encoding="utf-8",
        )

        good_gate = run_py(VERIFY_GATE_SCRIPT, "--task-id", "btn-upgrade", cwd=self.proj)
        self.assertEqual(good_gate.returncode, 0, good_gate.stdout)
        good_report = json.loads(good_gate.stdout)
        self.assertTrue(good_report["ok"])
        self.assertEqual(good_report["violation_count"], 0)

    def _write_plan(self, task_id, **overrides):
        task = self.proj / ".dev" / "tasks" / task_id
        task.mkdir(parents=True, exist_ok=True)
        fields = {
            "contract_version": 2,
            "task_id": task_id,
            "status": "ready",
            "allowed_files": ["src/api/*", "src/components/*", "tests/*"],
            "acceptance": ["Replay the empty request and expect an empty result."],
            "must_reuse": [],
            "cleanup_targets": [],
            "fast_checks": [],
        }
        fields.update(overrides)
        (task / "plan.md").write_text("---\n" + json.dumps(fields) + "\n---\n", encoding="utf-8")

    def _mock_env(self):
        return {
            "CODEX_BIN": str(self._create_mock_codex()),
            "CODEX_HOME": str(Path(self.tmp.name) / "empty-home"),
            "HOME": self.tmp.name,
            "MOCK_CODEX_LOG": str(Path(self.tmp.name) / "calls.json"),
            "MOCK_CODEX_REPLY": "Done.\nSTATUS: COMPLETED",
        }

    def test_local_preflight_then_review_without_codex(self):
        env = {"CODEX_BIN": "no-such-program"}
        init = run_py(INIT_TASK_SCRIPT, "--task-id", "local", "--title", 'Check "orders"', cwd=self.proj, env=env)
        self.assertEqual(init.returncode, 0, init.stderr)

        def gate(*args):
            result = run_py(VERIFY_GATE_SCRIPT, "--task-id", "local", *args, cwd=self.proj, env=env)
            return json.loads(result.stdout)

        draft = gate("--preflight")
        self.assertFalse(draft["ok"])
        (self.proj / "old.py").write_text("legacy = 1")
        self._write_plan(
            "local",
            allowed_files=["订单.py"],
            cleanup_targets=["file:old.py"],
            fast_checks=["touch SHOULD_NOT_RUN"],
        )
        self.assertTrue(gate("--preflight")["ok"])
        self.assertFalse((self.proj / "SHOULD_NOT_RUN").exists())
        self.assertFalse(gate()["ok"])
        (self.proj / "old.py").unlink()
        (self.proj / "订单.py").write_text("orders = []")
        final = gate()
        self.assertTrue(final["ok"], final)
        self.assertEqual(final["changed_files"], ["订单.py"])
        self.assertFalse((self.proj / "SHOULD_NOT_RUN").exists())

    def test_invalid_contract_never_launches_implementation(self):
        run_py(GOVERN_SCRIPT, "init", "--whitelist", cwd=self.proj)
        env = self._mock_env()
        for bad in (
            None,
            {"allowed_files": "../escape"},
            {"allowed_files": ["../escape"]},
            {"status": "draft"},
            {"acceptance": []},
            {"allowed_files": ["new.md"]},
            {"cleanup_targets": ["file:../important"]},
            {"must_reuse": ["missing.py#f"]},
        ):
            with self.subTest(plan=bad):
                if bad is not None:
                    self._write_plan("invalid", **bad)
                res = run_py(
                    DISPATCH_SCRIPT,
                    "run",
                    "--role",
                    "implement",
                    "--task-id",
                    "invalid",
                    "--prompt",
                    "apply",
                    cwd=self.proj,
                    env=env,
                )
                self.assertEqual(res.returncode, 2, res.stdout)
                self.assertFalse(Path(env["MOCK_CODEX_LOG"]).exists())

    def test_optional_cli_needs_no_profiles_and_enforces_role_results(self):
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        env = self._mock_env()
        report = run_py(DISPATCH_SCRIPT, "doctor", cwd=self.proj, env=env)
        self.assertTrue(json.loads(report.stdout)["ok"], report.stdout)
        for reply, exit_code in [
            ("VERDICT: PASS", 0),
            ("VERDICT: PASS\nmore", 0),
            ("", 0),
            ("STATUS: COMPLETED", 0),
            ("VERDICT: PASS", 1),
        ]:
            with self.subTest(reply=reply, exit_code=exit_code):
                result = run_py(
                    DISPATCH_SCRIPT,
                    "run",
                    "--role",
                    "review",
                    "--task-id",
                    "r",
                    "--prompt",
                    "check",
                    cwd=self.proj,
                    env={**env, "MOCK_CODEX_REPLY": reply, "MOCK_EXIT": str(exit_code)},
                )
                passed = reply == "VERDICT: PASS" and exit_code == 0
                payload = json.loads(result.stdout)
                self.assertEqual(result.returncode == 0, passed, payload)
                self.assertEqual(payload["ok"], passed)
                self.assertEqual(payload["verdict"], "PASS" if passed else None)
                state = json.loads((self.proj / ".dev/tasks/r/state.json").read_text())
                self.assertEqual(state["last_review_verdict"], payload["verdict"])
        for record in json.loads(Path(env["MOCK_CODEX_LOG"]).read_text()):
            self.assertNotIn("--profile", record["args"])
            self.assertNotIn("--model", record["args"])
            self.assertIn("read-only", record["args"])
            self.assertNotIn("resume", record["args"])

    def test_quick_requires_a_bound_and_local_gate_rechecks_diff(self):
        env = self._mock_env()
        for args in ([], ["--allowed-files", "../outside"], ["--resume"], ["--allowed-files", "*"]):
            result = run_py(
                DISPATCH_SCRIPT, "run", "--role", "quick", "--prompt", "change", *args, cwd=self.proj, env=env
            )
            self.assertEqual(result.returncode, 2, result.stdout)
        self.assertFalse(Path(env["MOCK_CODEX_LOG"]).exists())
        (self.proj / "a.py").write_text("x = 1")
        git(self.proj, "add", "a.py")
        local = run_py(VERIFY_GATE_SCRIPT, "--allowed-files", "a.py", cwd=self.proj)
        self.assertEqual(local.returncode, 0, local.stdout)
        (self.proj / "b.py").write_text("y = 2")
        breach = run_py(VERIFY_GATE_SCRIPT, "--allowed-files", "a.py", cwd=self.proj)
        self.assertEqual(breach.returncode, 1)
        self.assertEqual(json.loads(breach.stdout)["violations"][0]["file"], "b.py")

    def test_shards_require_a_plan_subset_before_launch(self):
        self._write_plan("bounded", allowed_files=["src/api/*"])
        env = self._mock_env()
        for extra in ([], ["--shard-files", "src/private.py"], ["--shard-files", "src/*"]):
            res = run_py(
                DISPATCH_SCRIPT,
                "run",
                "--role",
                "implement",
                "--task-id",
                "bounded",
                "--shard",
                "api",
                "--prompt",
                "run",
                *extra,
                cwd=self.proj,
                env=env,
            )
            self.assertEqual(res.returncode, 2, res.stdout)
        self.assertFalse(Path(env["MOCK_CODEX_LOG"]).exists())

    def test_preflight_and_review_on_real_template_with_no_optional_yaml(self):
        run_py(INIT_TASK_SCRIPT, "--task-id", "test", "--title", 'Export "orders"', cwd=self.proj)
        plan = self.proj / ".dev/tasks/test/plan.md"
        raw = (
            plan.read_text()
            .replace("status: draft", "status: ready")
            .replace("allowed_files: []", 'allowed_files: ["src.py"]')
            .replace("acceptance: []", 'acceptance: ["No missing rows"]')
        )
        plan.write_text(raw)
        staged = self.proj / "src.py"
        staged.write_text('api = "http://127.0.0.1:8080"')
        git(self.proj, "add", "src.py")

        def gate(*args):
            result = subprocess.run(
                [sys.executable, "-S", str(VERIFY_GATE_SCRIPT), "--task-id", "test", *args],
                capture_output=True,
                cwd=self.proj,
                text=True,
                check=False,
            )
            return json.loads(result.stdout)

        self.assertEqual(gate("--preflight")["acceptance"], ["No missing rows"])
        self.assertEqual(gate()["violations"][0]["type"], "HARDCODE_VIOLATION")
        staged.write_text("from config import api")
        git(self.proj, "add", "src.py")
        self.assertTrue(gate()["ok"])

    def test_codex_dispatch_sandboxing_session_isolation_and_circuit_breaker(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        mock_codex = self._create_mock_codex()
        call_log = Path(self.tmp.name) / "codex_calls.json"
        codex_home = Path(self.tmp.name) / "codex-home"
        codex_home.mkdir()
        (codex_home / "astra.config.toml").write_text('model = "gpt-6.3-astra"\n', encoding="utf-8")
        (codex_home / "sol.config.toml").write_text('model = "sol"\n', encoding="utf-8")

        base_env = {
            "CODEX_BIN": str(mock_codex),
            "CODEX_HOME": str(codex_home),
            "MOCK_CODEX_LOG": str(call_log),
        }

        # An existing project's mappings must still take precedence over CLI defaults.
        (self.proj / ".agents/delegate.yaml").write_text(
            "agents:\n  astra:\n    profile: astra\n  sol:\n    profile: sol\n"
            "roles:\n  critique:\n    agent: astra\n  review:\n    agent: astra\n  implement:\n    agent: sol\n"
        )
        self._write_plan("t1")
        # 1. Doctor should pass cleanly and detect standalone *.config.toml profiles
        doc = run_py(DISPATCH_SCRIPT, "doctor", cwd=self.proj, env=base_env)
        self.assertEqual(doc.returncode, 0, doc.stdout)
        doc_json = json.loads(doc.stdout)
        self.assertTrue(doc_json["ok"])
        self.assertEqual(doc_json["discovered_codex_profiles"], ["astra", "sol"])

        # Legacy inline [profiles.*] in config.toml should emit an explicit migration warning
        (codex_home / "config.toml").write_text("[profiles.astra]\n", encoding="utf-8")
        doc_legacy = json.loads(run_py(DISPATCH_SCRIPT, "doctor", cwd=self.proj, env=base_env).stdout)
        self.assertFalse(doc_legacy["ok"])
        self.assertTrue(any("Deprecated inline `[profiles.*]`" in w for w in doc_legacy["warnings"]))
        (codex_home / "config.toml").unlink()

        # 2. Critique role -> uses profile `astra` and `--sandbox read-only`
        crit = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "critique",
            "--prompt",
            "Check plan",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Looks solid.\nVERDICT: APPROVED"},
        )
        self.assertEqual(crit.returncode, 0, crit.stdout)
        crit_json = json.loads(crit.stdout)
        self.assertEqual(crit_json["sandbox"], "read-only")
        self.assertEqual(crit_json["verdict"], "APPROVED")
        self.assertFalse(crit_json["escalate_to_human"])

        # 3. Initial implement -> uses profile `sol` and `--sandbox workspace-write`
        imp1 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "implement",
            "--prompt",
            "Implement plan",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Implemented.\nSTATUS: COMPLETED"},
        )
        self.assertEqual(imp1.returncode, 0)
        sol_thread = json.loads(imp1.stdout)["thread_id"]
        self.assertEqual(sol_thread, "thread-sol-2")

        # 4. Review Round 1 -> `CHANGES_REQUESTED` (astra runs fresh read-only, thread-astra-3)
        rev1 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "review",
            "--prompt",
            "Review diff",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Fix edge case.\nVERDICT: CHANGES_REQUESTED"},
        )
        self.assertEqual(rev1.returncode, 0)
        self.assertFalse(json.loads(rev1.stdout)["escalate_to_human"])

        # 5. Rework #1 (`--resume`) -> MUST resume `thread-sol-2` (NOT astra's thread-astra-3!)
        imp2 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "implement",
            "--resume",
            "--prompt",
            "Fix round 1",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Fixed 1.\nSTATUS: COMPLETED"},
        )
        self.assertEqual(imp2.returncode, 0)
        records = json.loads(call_log.read_text(encoding="utf-8"))
        resume_args = records[-1]["args"]
        self.assertIn("sol", resume_args[:resume_args.index("resume")])
        self.assertIn("workspace-write", resume_args[:resume_args.index("resume")])
        self.assertEqual(resume_args[resume_args.index("resume") + 1], "thread-sol-2")
        self.assertEqual(json.loads(imp2.stdout)["rework_count"], 1)

        # 6. Review Round 2 (`CHANGES_REQUESTED`) -> Rework #2 -> Review Round 3 (`CHANGES_REQUESTED`) => CIRCUIT BREAKER!
        run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "review",
            "--prompt",
            "Review diff 2",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Still broken.\nVERDICT: CHANGES_REQUESTED"},
        )
        imp3 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "implement",
            "--resume",
            "--prompt",
            "Fix round 2",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Fixed 2.\nSTATUS: COMPLETED"},
        )
        self.assertEqual(json.loads(imp3.stdout)["rework_count"], 2)

        rev3 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "review",
            "--prompt",
            "Review diff 3",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Still failing.\nVERDICT: CHANGES_REQUESTED"},
        )
        self.assertEqual(rev3.returncode, 3)
        rev3_json = json.loads(rev3.stdout)
        self.assertTrue(rev3_json["escalate_to_human"])

        # A later failed review must not clear the pending changes or reset the budget.
        invalid = run_py(
            DISPATCH_SCRIPT, "run", "--task-id", "t1", "--role", "review", "--prompt", "Check again",
            cwd=self.proj, env={**base_env, "MOCK_CODEX_REPLY": "No conclusion."},
        )
        self.assertNotEqual(invalid.returncode, 0)
        before_rework = call_log.read_bytes()

        # Attempting a 3rd rework without --human-override is hard-blocked before calling codex!
        blocked_rework = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "t1",
            "--role",
            "implement",
            "--resume",
            "--prompt",
            "Try 3rd rework",
            cwd=self.proj,
            env=base_env,
        )
        self.assertEqual(blocked_rework.returncode, 3)
        self.assertEqual(call_log.read_bytes(), before_rework)
        self.assertTrue(json.loads(blocked_rework.stdout)["escalate_to_human"])

    def test_parallel_shards_concurrent_execution_and_thread_isolation(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        mock_codex = self._create_mock_codex()
        call_log = Path(self.tmp.name) / "parallel_calls.json"
        codex_home = Path(self.tmp.name) / "codex-home-par"
        codex_home.mkdir()
        (codex_home / "astra.config.toml").write_text('model = "gpt-6.3-astra"\n', encoding="utf-8")
        (codex_home / "sol.config.toml").write_text('model = "sol"\nmodel_reasoning_effort = "medium"\n', encoding="utf-8")

        env_sol = {
            "CODEX_BIN": str(mock_codex),
            "CODEX_HOME": str(codex_home),
            "MOCK_CODEX_LOG": str(call_log),
            "MOCK_CODEX_REPLY": "Shard done.\nSTATUS: COMPLETED",
        }

        self._write_plan("par-task")
        shard_specs = [
            ("api", "src/api/*"),
            ("ui", "src/components/*"),
            ("tests", "tests/*"),
        ]

        def launch_shard(spec: tuple[str, str]) -> subprocess.CompletedProcess:
            s_name, s_files = spec
            return run_py(
                DISPATCH_SCRIPT,
                "run",
                "--task-id",
                "par-task",
                "--role",
                "implement",
                "--shard",
                s_name,
                "--shard-files",
                s_files,
                "--prompt",
                f"Implement shard {s_name}",
                cwd=self.proj,
                env=env_sol,
            )

        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(launch_shard, shard_specs))

        for res in results:
            self.assertEqual(res.returncode, 0, res.stderr or res.stdout)
            payload = json.loads(res.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["verdict"], "COMPLETED")

        state = json.loads((self.proj / ".dev" / "tasks" / "par-task" / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["implement_runs"], 3)
        self.assertEqual(set(state["shards"].keys()), {"api", "ui", "tests"})
        # Each shard gets a distinct output file and distinct thread_id
        ui_thread = state["threads"]["implement:ui"]
        api_thread = state["threads"]["implement:api"]
        self.assertNotEqual(ui_thread, api_thread)
        self.assertTrue((self.proj / ".dev" / "tasks" / "par-task" / "implement-shard-ui-run-1.md").is_file())
        self.assertTrue((self.proj / ".dev" / "tasks" / "par-task" / "implement-shard-api-run-1.md").is_file())

        # Single review round requests changes -> concurrent rework of 2 shards counts as 1 rework wave
        rev1 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "par-task",
            "--role",
            "review",
            "--prompt",
            "Audit combined diff",
            cwd=self.proj,
            env={**env_sol, "MOCK_CODEX_REPLY": "Fix UI & API.\nVERDICT: CHANGES_REQUESTED"},
        )
        self.assertEqual(rev1.returncode, 0)

        def rework_shard(s_name: str) -> subprocess.CompletedProcess:
            return run_py(
                DISPATCH_SCRIPT,
                "run",
                "--task-id",
                "par-task",
                "--role",
                "implement",
                "--shard",
                s_name,
                "--resume",
                "--prompt",
                f"Rework {s_name}",
                cwd=self.proj,
                env=env_sol,
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            rw_results = list(pool.map(rework_shard, ["ui", "api"]))

        for rw in rw_results:
            self.assertEqual(rw.returncode, 0, rw.stderr or rw.stdout)

        state_after = json.loads((self.proj / ".dev" / "tasks" / "par-task" / "state.json").read_text(encoding="utf-8"))
        # 2 shards fixed in parallel during review round 1 must count as 1 rework wave, NOT 2!
        self.assertEqual(state_after["rework_count"], 1)
        # Verify --shard ui --resume resumed ui_thread specifically
        ui_rework_hist = [
            h for h in state_after["history"] if h.get("shard") == "ui" and h.get("resumed_from") is not None
        ]
        self.assertEqual(len(ui_rework_hist), 1)
        self.assertEqual(ui_rework_hist[0]["resumed_from"], ui_thread)

    def test_explore_and_quick_roles_auto_task_id_allowed_files_and_resume(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        mock_codex = self._create_mock_codex()
        call_log = Path(self.tmp.name) / "superagent_calls.json"
        codex_home = Path(self.tmp.name) / "codex-home-super"
        codex_home.mkdir()
        (codex_home / "astra.config.toml").write_text('model = "review-model"\n', encoding="utf-8")
        (codex_home / "sol.config.toml").write_text('model = "coding-model"\n', encoding="utf-8")

        base_env = {
            "CODEX_BIN": str(mock_codex),
            "CODEX_HOME": str(codex_home),
            "MOCK_CODEX_LOG": str(call_log),
        }

        # 1. `explore` without --task-id auto-generates task_id and enforces read-only sandbox
        exp = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--role",
            "explore",
            "--prompt",
            "Trace auth token refresh call chain",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Found src/auth.ts:42.\nSTATUS: COMPLETED"},
        )
        self.assertEqual(exp.returncode, 0, exp.stderr or exp.stdout)
        exp_json = json.loads(exp.stdout)
        self.assertTrue(exp_json["ok"])
        self.assertTrue(exp_json["task_id"].startswith("explore-"))
        self.assertEqual(exp_json["sandbox"], "read-only")
        self.assertEqual(exp_json["verdict"], "COMPLETED")
        self.assertTrue((self.proj / exp_json["output_file"]).is_file())

        # 2. `quick` without --task-id auto-generates task_id and injects --allowed-files into prompt
        q_auto = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--role",
            "quick",
            "--allowed-files",
            "src/utils/date.ts,tests/date.test.ts",
            "--prompt",
            "Fix UTC+8 date shift",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Fixed date helper.\nSTATUS: COMPLETED"},
        )
        self.assertEqual(q_auto.returncode, 0, q_auto.stderr or q_auto.stdout)
        q_auto_json = json.loads(q_auto.stdout)
        self.assertTrue(q_auto_json["task_id"].startswith("quick-"))
        self.assertEqual(q_auto_json["sandbox"], "workspace-write")
        records = json.loads(call_log.read_text(encoding="utf-8"))
        self.assertIn("`src/utils/date.ts`", records[-1]["stdin"])
        self.assertIn("`tests/date.test.ts`", records[-1]["stdin"])

        # 3. `quick` with explicit --task-id supports --resume and escalates on BLOCKED_SCOPE_BREACH
        q1 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "quick-fix-1",
            "--role",
            "quick",
            "--allowed-files",
            "src/a.ts",
            "--prompt",
            "Patch src/a.ts",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Patched.\nSTATUS: COMPLETED"},
        )
        self.assertEqual(q1.returncode, 0)
        q1_thread = json.loads(q1.stdout)["thread_id"]

        q2 = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--task-id",
            "quick-fix-1",
            "--role",
            "quick",
            "--resume",
            "--prompt",
            "Need to also change global router",
            cwd=self.proj,
            env={**base_env, "MOCK_CODEX_REPLY": "Requires editing src/router.ts.\nSTATUS: BLOCKED_SCOPE_BREACH"},
        )
        self.assertEqual(q2.returncode, 3)
        q2_json = json.loads(q2.stdout)
        self.assertTrue(q2_json["escalate_to_human"])
        records = json.loads(call_log.read_text(encoding="utf-8"))
        self.assertEqual(records[-1]["args"][records[-1]["args"].index("resume") + 1], q1_thread)
        self.assertIn("`src/a.ts`", records[-1]["stdin"])

        # 4. `implement` still strictly requires --task-id
        imp_missing = run_py(
            DISPATCH_SCRIPT,
            "run",
            "--role",
            "implement",
            "--prompt",
            "Should fail without task id",
            cwd=self.proj,
            env=base_env,
        )
        self.assertEqual(imp_missing.returncode, 2)


if __name__ == "__main__":
    unittest.main()
