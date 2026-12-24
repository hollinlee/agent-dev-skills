"""Regression checks for the optional dispatcher's team coordination."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from threading import Event
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "team-orchestrator" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import codex_dispatch as dispatch


class CliTeamTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.task_dir = self.root / ".dev" / "tasks" / "team"
        config = patch.object(dispatch.Path, "home", return_value=self.root)
        binary = patch.object(dispatch.shutil, "which", return_value="/fake/codex")
        for monkeypatch in (config, binary):
            monkeypatch.start()
            self.addCleanup(monkeypatch.stop)

    def args(self, role, *extra):
        return dispatch.build_parser().parse_args(
            ["run", "--task-id", "team", "--role", role, "--prompt", "Verify the user flow", *extra]
        )

    def state(self):
        return dispatch.load_task_state(self.task_dir, "team")

    def reply(self, command, *, input, **kwargs):
        verdict = "VERDICT: PASS" if "Echo" in input else "STATUS: COMPLETED"
        thread = {"type": "thread.started", "thread_id": "test-thread"}
        message = {"type": "item.completed", "item": {"type": "agent_message", "text": verdict}}
        return subprocess.CompletedProcess(command, 0, "\n".join(map(json.dumps, (thread, message))), "")

    def test_trial_starts_fresh_and_write_invalidates_trial(self):
        with patch.object(dispatch.subprocess, "run", side_effect=self.reply) as worker:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(dispatch.cmd_run(self.args("trial"), self.root), 0)
                self.assertEqual(dispatch.cmd_run(self.args("trial"), self.root), 0)
            self.assertEqual(self.state()["last_trial_verdict"], "PASS")
            for call in worker.call_args_list:
                self.assertNotIn("resume", call.args[0])
                self.assertIn("read-only", call.args[0])
                self.assertIn("Echo", call.kwargs["input"])
                self.assertIn("黑盒", call.kwargs["input"])
                self.assertNotIn("DESIGN.md", call.kwargs["input"])
            with self.assertRaisesRegex(ValueError, "requires --task-id and an implement or quick role"):
                dispatch.cmd_run(self.args("trial", "--resume"), self.root)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(dispatch.cmd_run(self.args("quick", "--allowed-files", "src/a.py"), self.root), 0)
            self.assertIsNone(self.state()["last_trial_verdict"])
            self.assertEqual(len(self.state()["history"]), 3)
            self.assertEqual(self.state()["active_runs"], {})

    def test_active_shard_blocks_overlap_and_unsharded_gates(self):
        started = Event()
        finish = Event()

        def worker(command, **kwargs):
            started.set()
            if not finish.wait(5):
                raise RuntimeError("test failed to release the active shard")
            return self.reply(command, **kwargs)

        with (
            patch.object(dispatch.subprocess, "run", side_effect=worker),
            redirect_stdout(io.StringIO()),
            ThreadPoolExecutor(max_workers=1) as pool,
        ):
            active = pool.submit(
                dispatch.cmd_run, self.args("quick", "--shard", "api", "--shard-files", "src/**"), self.root
            )
            try:
                self.assertTrue(started.wait(5))
                (record,) = self.state()["active_runs"].values()
                self.assertEqual(record["name"], "Kai-api")
                self.assertTrue(record["started_at"])
                with self.assertRaisesRegex(ValueError, "overlap"):
                    dispatch.cmd_run(
                        self.args("explore", "--shard", "inspect", "--shard-files", "src/a.py"), self.root
                    )
                for role in ("review", "trial"):
                    with self.assertRaisesRegex(ValueError, "active run"):
                        dispatch.cmd_run(self.args(role), self.root)
            finally:
                finish.set()
            self.assertEqual(active.result(), 0)
        self.assertEqual(self.state()["active_runs"], {})

    def test_timeout_and_launch_error_release_active_run(self):
        args = self.args("explore")
        with (
            patch.object(dispatch.subprocess, "run", side_effect=subprocess.TimeoutExpired("codex", 1)),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(dispatch.cmd_run(args, self.root), 124)
        self.assertEqual(self.state()["active_runs"], {})
        with (
            patch.object(dispatch.subprocess, "run", side_effect=OSError("unavailable")),
            self.assertRaisesRegex(OSError, "unavailable"),
        ):
            dispatch.cmd_run(args, self.root)
        self.assertEqual(self.state()["active_runs"], {})

    def test_solve_requires_a_difficulty(self):
        with self.assertRaisesRegex(ValueError, "--reason"):
            dispatch.cmd_run(self.args("solve"), self.root)

    def test_role_and_command_overrides_take_precedence_over_tier_routing(self):
        config_path = self.root / ".agents" / "delegate.json"
        config_path.parent.mkdir()
        config_path.write_text(
            json.dumps(
                {
                    "agents": {name: {"profile": name} for name in ("light-worker", "role-worker", "cli-worker")},
                    "roles": {"docs": {"agent": "role-worker"}},
                    "tiers": {"light": {"agent": "light-worker"}},
                }
            )
        )
        with patch.object(dispatch.subprocess, "run", side_effect=self.reply) as worker:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(dispatch.cmd_run(self.args("explore"), self.root), 0)
                self.assertEqual(dispatch.cmd_run(self.args("docs", "--allowed-files", "README.md"), self.root), 0)
                self.assertEqual(dispatch.cmd_run(self.args("explore", "--agent", "cli-worker"), self.root), 0)
            commands = [call.args[0] for call in worker.call_args_list]
            profiles = [cmd[cmd.index("--profile") + 1] for cmd in commands]
            self.assertEqual(profiles, ["light-worker", "role-worker", "cli-worker"])

    def test_resume_rejects_model_and_profile_switches(self):
        with patch.object(dispatch.subprocess, "run", side_effect=self.reply):
            with redirect_stdout(io.StringIO()):
                first = self.args(
                    "quick", "--model", "standard", "--profile", "staff", "--allowed-files", "src/a.py"
                )
                self.assertEqual(dispatch.cmd_run(first, self.root), 0)
            for setting, profile, model in (("model", "staff", "other"), ("profile", "other", "standard")):
                resumed = self.args("quick", "--resume", "--profile", profile, "--model", model)
                with self.assertRaisesRegex(ValueError, f"different {setting}"):
                    dispatch.cmd_run(resumed, self.root)

    def test_frontier_is_reserved_even_with_command_override(self):
        config_path = self.root / ".agents" / "delegate.json"
        config_path.parent.mkdir()
        config_path.write_text(
            json.dumps(
                {
                    "agents": {"expert": {"model": "top"}},
                    "tiers": {"frontier": {"agent": "expert"}},
                }
            )
        )
        for flag, value in (("--agent", "expert"), ("--model", "top")):
            with self.assertRaisesRegex(ValueError, "reserved for solve"):
                dispatch.cmd_run(self.args("explore", flag, value), self.root)
        with patch.object(dispatch.subprocess, "run", side_effect=self.reply) as worker:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    dispatch.cmd_run(self.args("solve", "--reason", "inconsistent trace"), self.root), 0
                )
            self.assertIn("top", worker.call_args.args[0])
            self.assertIn("inconsistent trace", worker.call_args.kwargs["input"])

    def test_replacement_uses_a_distinct_instance_and_resume_preserves_it(self):
        with patch.object(dispatch.subprocess, "run", side_effect=self.reply), redirect_stdout(io.StringIO()):
            for flags in (("--allowed-files", "a.py"), ("--resume",), ("--allowed-files", "a.py")):
                self.assertEqual(dispatch.cmd_run(self.args("quick", *flags), self.root), 0)
        first, resumed, replacement = [h["instance"] for h in self.state()["history"]]
        self.assertEqual(first, resumed)
        self.assertNotEqual(first, replacement)
        self.assertTrue(self.state()["requires_trial"])

    def test_failed_replacement_cannot_resume_the_retired_worker(self):
        args = self.args("quick", "--allowed-files", "a.py")
        with patch.object(dispatch.subprocess, "run", side_effect=self.reply), redirect_stdout(io.StringIO()):
            self.assertEqual(dispatch.cmd_run(args, self.root), 0)
        self.assertIn("quick", self.state()["threads"])
        with (
            patch.object(dispatch.subprocess, "run", side_effect=subprocess.TimeoutExpired("codex", 1)),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(dispatch.cmd_run(args, self.root), 124)
        with self.assertRaisesRegex(ValueError, "No previous"):
            dispatch.cmd_run(self.args("quick", "--resume"), self.root)

    def test_blocked_trial_cannot_pass_and_dispatch_respects_native_board(self):
        failure = subprocess.CompletedProcess([], 0, json.dumps({"message": "VERDICT: BLOCKED"}), "")
        with (
            patch.object(dispatch.subprocess, "run", return_value=failure),
            redirect_stdout(io.StringIO()) as report,
        ):
            self.assertEqual(dispatch.cmd_run(self.args("trial"), self.root), 1)
        self.assertFalse(json.loads(report.getvalue())["ok"])
        self.assertEqual(self.state()["last_trial_verdict"], "BLOCKED")
        (self.task_dir / "team.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "native supervision"):
            dispatch.cmd_run(self.args("explore"), self.root)
        with self.assertRaisesRegex(ValueError, "document"):
            dispatch.cmd_run(self.args("docs", "--allowed-files", "src.py"), self.root)
