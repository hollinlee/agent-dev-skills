#!/usr/bin/env python3
"""End-to-end unit tests for agent-dev-skills scripts (zero external dependencies)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DISPATCH_SCRIPT = REPO_ROOT / "skills" / "dev-delegate" / "scripts" / "codex_dispatch.py"
INIT_TASK_SCRIPT = REPO_ROOT / "skills" / "dev-plan" / "scripts" / "init_task.py"
VERIFY_GATE_SCRIPT = REPO_ROOT / "skills" / "dev-review" / "scripts" / "verify_gate.py"
GOVERN_SCRIPT = REPO_ROOT / "skills" / "dev-govern" / "scripts" / "govern.py"


def run_py(script: Path, *args: str, cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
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

is_resume = len(args) >= 2 and args[0] == "exec" and args[1] == "resume"
if is_resume:
    thread_id = args[2]
else:
    profile = args[args.index("--profile") + 1] if "--profile" in args else "default"
    thread_id = f"thread-{profile}-{seq}"

reply = os.environ.get("MOCK_CODEX_REPLY", "All good.\\nVERDICT: APPROVED")
print(json.dumps({"type": "thread.started", "thread_id": thread_id}))
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": reply}}))
if out_path:
    out_path.write_text(reply + "\\n")
"""
        codex_path.write_text(script_code, encoding="utf-8")
        codex_path.chmod(codex_path.stat().st_mode | stat.S_IEXEC)
        return codex_path

    def test_govern_init_validate_and_finish_lifecycle(self) -> None:
        # 1. Init repository governance
        res = run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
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

        # 4. Scaffold task via init_task.py, then finish via govern.py -> drafts deleted
        plan_init = run_py(INIT_TASK_SCRIPT, "--task-id", "feat-theme", "--title", "Unified Theme", cwd=self.proj)
        self.assertEqual(plan_init.returncode, 0, plan_init.stderr)
        self.assertTrue((self.proj / ".dev" / "tasks" / "feat-theme" / "plan.md").is_file())

        fin = run_py(GOVERN_SCRIPT, "finish", "--task-id", "feat-theme", cwd=self.proj)
        self.assertEqual(fin.returncode, 0, fin.stdout)
        self.assertFalse((self.proj / ".dev" / "tasks" / "feat-theme").exists())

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

    def test_codex_dispatch_sandboxing_session_isolation_and_circuit_breaker(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        mock_codex = self._create_mock_codex()
        call_log = Path(self.tmp.name) / "codex_calls.json"
        codex_home = Path(self.tmp.name) / "codex-home"
        codex_home.mkdir()
        (codex_home / "astra.config.toml").write_text('model = "gpt-astra"\n', encoding="utf-8")
        (codex_home / "sol.config.toml").write_text('model = "sol"\n', encoding="utf-8")

        base_env = {
            "CODEX_BIN": str(mock_codex),
            "CODEX_HOME": str(codex_home),
            "MOCK_CODEX_LOG": str(call_log),
        }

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
        self.assertEqual(records[-1]["args"][:3], ["exec", "resume", "thread-sol-2"])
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
        self.assertTrue(json.loads(blocked_rework.stdout)["escalate_to_human"])

    def test_parallel_shards_concurrent_execution_and_thread_isolation(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        mock_codex = self._create_mock_codex()
        call_log = Path(self.tmp.name) / "parallel_calls.json"
        codex_home = Path(self.tmp.name) / "codex-home-par"
        codex_home.mkdir()
        (codex_home / "astra.config.toml").write_text('model = "gpt-astra"\n', encoding="utf-8")
        (codex_home / "sol.config.toml").write_text('model = "sol"\nmodel_reasoning_effort = "medium"\n', encoding="utf-8")

        env_sol = {
            "CODEX_BIN": str(mock_codex),
            "CODEX_HOME": str(codex_home),
            "MOCK_CODEX_LOG": str(call_log),
            "MOCK_CODEX_REPLY": "Shard done.\nSTATUS: COMPLETED",
        }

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


if __name__ == "__main__":
    unittest.main()
