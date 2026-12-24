"""Exercise all three CLI protocols with synthetic workers and no network."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/team-orchestrator/scripts"
FAKE = r"""
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
provider = Path(sys.argv[0]).name
if args == ["--version"]:
    print(provider, "1.0")
    sys.exit()
stdin = sys.stdin.read()
assert "Synthetic" not in str(args)
prompt = stdin
if provider == "agy":
    assert "--sandbox" in args
    rules = json.loads(args[args.index("--settings")+1])["permissions"]["deny"]
    assert "command(*)" in rules and "--dangerously-skip-permissions" not in args
    prompt = json.loads(stdin)["message"]["content"]
elif provider == "claude":
    assert "--safe-mode" in args and "--strict-mcp-config" in args
    assert "Bash" not in str(args)
if provider != "codex":
    assert not Path("private.txt").exists()
Path(os.environ["TRACE"]).write_text(json.dumps([provider, args, prompt]))
mode = os.environ.get("MODE","")
if mode == "change":
    assert Path("input").read_text() == "sample"
    Path("result").write_text("candidate")
if mode == "extra":
    Path("result").write_text("candidate")
    Path("unapproved").write_text("extra")
if mode == "stale":
    Path("result").write_text("candidate")
    Path(os.environ["CONCURRENT"]).write_text("user update")
if mode == "late":
    Path("result.txt").write_text("candidate")
    p = Path(os.environ["BOARD"])
    board = json.loads(p.read_text())
    board["jobs"]["item"]["attempt"] += 1
    p.write_text(json.dumps(board))
if mode == "tamper":
    Path("input").write_text("bad")
reply = "Synthetic\n" + os.environ.get("LAST", "STATUS: COMPLETED")
if mode == "links":
    uri = Path("sample file.py").resolve().as_uri()
    reply = f"[line]({uri}#L4) [file]({uri}) [other]({uri}.bak)\n" + reply
if provider == "claude":
    print(json.dumps(dict(type="result",subtype="success",is_error=mode=="error",result=reply,
        session_id="session01",modelUsage={"observed":{}}, permission_denials=["read"] if mode=="deny" else [])))
elif provider == "agy":
    print(json.dumps(dict(event="init",conversation_id="session01")))
    if mode == "deny":
        print(json.dumps(dict(event="step_update",step_update=dict(tool_info=dict(error={"type":"DENIED"})))))
    event = dict(event="result",result=dict(status="ERROR" if mode=="error" else "SUCCESS",
        response=reply,conversation_id="session01"))
    print(json.dumps(event))
    if mode == "two":
        print(json.dumps(event))
else:
    print(json.dumps(dict(type="thread.started",thread_id="session01")))
    print(json.dumps(dict(type="item.completed",item=dict(type="agent_message",text=reply))))
"""


class ProviderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.task = self.root / ".dev/tasks/demo"
        self.trace = self.root / "trace"
        self.env = dict(
            os.environ,
            HOME=str(self.root),
            TRACE=str(self.trace),
            CONCURRENT=str(self.root / "result"),
            BOARD=str(self.task / "team.json"),
        )
        for provider in ("codex", "claude", "agy"):
            file = self.root / provider
            file.write_text(f"#!{sys.executable}\n" + FAKE)
            file.chmod(0o700)
            self.env[provider.upper() + "_BIN"] = str(file)
        (self.root / "input").write_text("sample")
        (self.root / "private.txt").write_text("excluded")

    def invoke(self, script, *args, code=0, **env):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / script), *args],
            cwd=self.root,
            env={**self.env, **env},
            text=True,
            capture_output=True,
            timeout=12,
            check=False,
        )
        self.assertEqual(proc.returncode, code, (args, proc.stderr, proc.stdout[:400]))
        return proc.stderr if code == 2 else json.loads(proc.stdout)

    def run_cli(self, provider, role, *args, **kw):
        return self.invoke(
            "dispatch.py",
            "run",
            "--role",
            role,
            "--provider",
            provider,
            "--task-id",
            "demo",
            "--prompt",
            "Synthetic",
            *args,
            **kw,
        )

    def board(self, *args, **kw):
        return self.invoke("supervise.py", "--task-id", "demo", *args, **kw)

    def test_copy_links_survive_cleanup_and_keep_line_numbers(self):
        (self.root / "sample file.py").write_text("sample")
        result = self.run_cli("agy", "explore", "--input-file", "sample file.py", MODE="links")
        report = (self.root / result["output_file"]).read_text()
        self.assertIn("[line](../../../sample%20file.py#L4) [file](../../../sample%20file.py)", report)
        self.assertIn("[other](file://", report)

    def test_doctor_and_legacy_profile_do_not_leak(self):
        cfg = self.root / ".agents/delegate.json"
        cfg.parent.mkdir()
        cfg.write_text(
            json.dumps(
                {
                    "agents": {
                        "default": {"model": "legacy", "profile": "old"},
                        "reader": {"provider": "claude", "model": "requested"},
                    }
                }
            )
        )
        self.assertEqual(set(self.invoke("dispatch.py", "doctor", "--provider", "agy")["providers"]), {"agy"})
        out = self.run_cli("antigravity", "explore")
        self.assertIsNone(out["actual_model"])
        self.assertNotIn("legacy", self.trace.read_text())
        self.assertIn("write_file(*)", self.trace.read_text())
        out = self.run_cli("claude", "explore", "--agent", "reader")
        self.assertEqual((out["model"], out["actual_model"]), ("requested", "observed"))
        self.assertIn("Conflicting", self.run_cli("agy", "explore", "--agent", "reader", code=2))

    def test_across_channels_self_review_and_resume(self):
        self.run_cli("codex", "quick", "--allowed-files", "result", "--member", "A", "--coauthors", "B")
        for person in ("a", "B"):
            self.assertIn("author", self.run_cli("claude", "review", "--member", person, code=2))
        self.assertIn("fresh", self.run_cli("agy", "quick", "--member", "A", "--resume", code=2))
        self.run_cli("claude", "review", "--member", "C", LAST="VERDICT: PASS")
        self.assertIn("different members", self.run_cli("agy", "trial", "--member", "c", code=2))
        self.run_cli("codex", "trial", "--member", "D", LAST="VERDICT: PASS")
        self.assertEqual(
            [h["provider"] for h in json.loads((self.task / "state.json").read_text())["history"]],
            ["codex", "claude", "codex"],
        )

    def test_failure_closed_and_no_automatic_fallback(self):
        for provider in ("claude", "agy"):
            for mode in ("deny", "error", "tamper"):
                with self.subTest(provider=provider, mode=mode):
                    result = self.run_cli(
                        provider, "review", "--input-file", "input", code=1, MODE=mode, LAST="VERDICT: PASS"
                    )
                    self.assertIsNone(result["verdict"])
                    self.assertEqual(json.loads(self.trace.read_text())[0], provider)
                    self.assertEqual((self.root / "input").read_text(), "sample")
        self.run_cli("agy", "explore", code=1, MODE="two")
        self.run_cli("agy", "explore", code=127, AGY_BIN="missing-agy-tool")

    def test_file_transfer_and_stale_inputs(self):
        for provider in ("agy", "claude"):
            flags = ("--input-file", "input", "--allowed-files", "result")
            (self.root / "result").write_text("original")
            self.run_cli(provider, "quick", *flags, MODE="extra", code=1)
            self.assertEqual((self.root / "result").read_text(), "original")
            self.run_cli(provider, "quick", *flags, MODE="stale", code=1)
            self.assertEqual((self.root / "result").read_text(), "user update")
            self.assertEqual(self.run_cli(provider, "quick", *flags, MODE="change")["imported"], ["result"])
            self.assertEqual((self.root / "result").read_text(), "candidate")
        (self.root / "alias").symlink_to("input")
        for bad in ("alias", "../file", ".env", "*"):
            self.run_cli("agy", "explore", "--input-file", bad, code=2)

    def init(self, role="explore"):
        spec = {
            "id": "item",
            "member": "author",
            "coauthors": ["co"],
            "role": role,
            "goal": "Synthetic",
            "accept": "reproduce",
            "criteria": {"source": "verify input", "value": "compare output"},
            "reads": ["input"],
            "writes": ["result.txt"] if role == "docs" else [],
            "resources": [],
            "depends_on": [],
        }
        (self.root / "jobs.json").write_text(json.dumps([spec]))
        self.board("init", "jobs.json", "--owner", "chief")

    def test_managed_handoff_and_independent_acceptance(self):
        self.init()
        old = ("--owner", "chief", "--epoch", "1")
        self.board("pause", *old, "--note", "idle")
        self.assertIn("stale", self.board("reserve", "item", *old, code=2))
        self.board("transfer", "--owner", "chief", "--epoch", "2", "--to", "new", "--note", "confirmed")
        self.board("resume", "--owner", "new", "--epoch", "3", "--note", "verified")
        owner = ("--owner", "new", "--epoch", "4")
        self.board("reserve", "item", *owner)
        flags = ("item", *owner, "--attempt", "1", "--note", "checked")
        self.board("execute", *flags, "--provider", "agy")
        self.assertFalse((self.task / "state.json").exists())
        self.assertIn("assessment", self.board("accept", *flags, code=2))
        for person in ("author", "CO"):
            self.assertIn("author", self.board("assign-review", *flags, "--reviewer", person, code=2))
        flags2 = (*flags, "--reviewer", "other")
        self.board("assign-review", *flags2)
        item = {"reason": "recomputed", "result": "pass", "evidence": "input"}
        report = {"reviewer": "other", "attempt": 1, "items": {"source": item}}
        path = self.root / "review.json"
        path.write_text(json.dumps(report))
        self.board("assess", *flags2, "--report", "review.json", code=2)
        report["items"]["value"] = item
        path.write_text(json.dumps(report))
        self.board("assess", *flags2, "--report", "review.json")
        self.board("assess", *flags2, "--report", "review.json", code=2)
        (self.root / "input").write_text("changed")
        self.assertIn("changed", self.board("accept", *flags, code=2))
        (self.root / "input").write_text("sample")
        self.assertTrue(self.board("accept", *flags)["complete"])
        self.board("revise", *flags)
        self.board("reserve", "item", *owner)
        self.board("execute", "item", *owner, "--attempt", "2", "--provider", "claude")
        self.assertIsNone(self.board("status")["jobs"]["item"]["assessment"])

    def test_stale_cli_cannot_publish(self):
        self.init("docs")
        flags = ("--owner", "chief", "--epoch", "1")
        self.board("reserve", "item", *flags)
        self.assertIn(
            "Stale CLI",
            self.board("execute", "item", *flags, "--attempt", "1", "--provider", "agy", MODE="late", code=2),
        )
        self.assertFalse((self.root / "result.txt").exists())

    def test_unknown_blocks_acceptance(self):
        self.init()
        owner = ("--owner", "chief", "--epoch", "1")
        self.board("reserve", "item", *owner)
        flags = ("item", *owner, "--attempt", "1", "--note", "requested")
        self.board("execute", *flags, "--provider", "codex")
        self.board("assign-review", *flags, "--reviewer", "other")
        item = {"result": "unknown", "reason": "missing measurement"}
        report = {"reviewer": "other", "attempt": 1, "items": {"source": item, "value": item}}
        (self.root / "report.json").write_text(json.dumps(report))
        self.board("assess", *flags, "--reviewer", "other", "--report", "report.json")
        self.board("accept", *flags, code=2)

    def test_file_only_trial_cannot_pass(self):
        for provider in ("claude", "agy"):
            out = self.run_cli(provider, "trial", LAST="VERDICT: PASS", code=1)
            self.assertEqual(out["verdict"], "BLOCKED")
