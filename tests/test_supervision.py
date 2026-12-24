"""Exercise the public supervisor commands in a project with no real workers."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
BASE = SKILLS / "team-orchestrator"
BOARD = BASE / "scripts/supervise.py"
CREW = BASE / "scripts/crew.py"
GOVERN = SKILLS / "dev-govern/scripts/govern.py"


def job(key, role="explore", deps=(), **options):
    return {
        "id": key,
        "role": role,
        "goal": "one output",
        "accept": "one observable test",
        "depends_on": list(deps),
        "reads": [],
        "writes": [],
        "resources": [],
        **options,
    }


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.task = self.root / ".dev/tasks/demo"
        self.path = self.task / "team.json"

    def invoke(self, script, *args, code=0):
        result = subprocess.run(
            [sys.executable, str(script), *map(str, args)],
            cwd=self.root,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, code, (args, result.stderr, result.stdout[:400]))
        return result.stderr if code == 2 else json.loads(result.stdout)

    def board(self, *args, **kwargs):
        return self.invoke(BOARD, "--task-id", "demo", *args, **kwargs)

    def init(self, jobs, **kwargs):
        spec = self.root / "jobs.json"
        spec.write_text(json.dumps(jobs))
        return self.board("init", spec, **kwargs)

    def start(self, key, handle):
        result = self.board("reserve", key)
        self.assertEqual(set(result), {"assignment"})
        self.board("bind", key, "--handle", handle, "--attempt", result["assignment"]["attempt"])
        return result["assignment"]

    def submit(self, key, handle, attempt=1, verdict=None, code=0):
        flags = ["--verdict", verdict] if verdict else []
        return self.board(
            "submit", key, "--handle", handle, "--attempt", attempt, "--note", "evidence", *flags, code=code
        )

    def accept(self, key, attempt=1, code=0):
        return self.board("accept", key, "--attempt", attempt, "--note", "checked against fixture", code=code)

    def test_export_named_roles_and_reserve_frontier(self):
        roster = self.invoke(CREW)
        self.assertEqual([r for r in roster if roster[r]["tier"] == "frontier"], ["solve"])
        self.assertEqual(roster["quick"], roster["implement"])
        self.assertEqual(roster["design"]["name"], "Mira")
        args = ["--export", "agents", "--light", "small", "--standard", "regular", "--frontier"]
        self.assertIn("Reserve", self.invoke(CREW, *args, "regular", code=2))
        paths = self.invoke(CREW, *args, "best")
        self.assertEqual(len(paths), 9)
        for path in paths:
            content = (self.root / path).read_text()
            self.assertEqual('model = "best"' in content, Path(path).stem == "sage")
            if sys.version_info >= (3, 11):
                import tomllib

                spec = tomllib.loads(content)
                self.assertEqual(spec["name"], Path(path).stem)
                self.assertIn("不派下级", spec["developer_instructions"])
        self.assertIn("overwrite", self.invoke(CREW, *args, "best", code=2))

    def test_orders_only_independent_work_and_check_in(self):
        result = self.board("init", BASE / "references/team.example.json")
        self.assertEqual(result["next_batch"], ["page", "csv"])
        first = self.start("page", "h1")
        self.assertEqual(first["check_in_seconds"], 120)
        self.assertIn("不派下级", first["instructions"])
        self.start("csv", "h2")
        data = json.loads(self.path.read_text())
        data["jobs"]["page"]["updated"] = 0
        self.path.write_text(json.dumps(data))
        self.assertEqual(self.board("status")["check_in_due"], ["page"])
        response = self.board("progress", "page", "--handle", "h1", "--attempt", 1, "--note", "fixture ready")
        self.assertEqual(response["check_in_due"], [])
        self.submit("csv", "h2")
        self.accept("csv")
        self.submit("page", "h1")
        self.assertIn("acceptance", self.board("reserve", "contract", code=2))
        self.assertEqual(self.accept("page")["next_batch"], ["contract"])

    def test_persistent_members_and_temporary_workers(self):
        result = self.board("init", BASE / "references/members.example.json")
        self.assertEqual(result["next_batch"], ["interaction"])
        for key, member in (("interaction", "design-lead"), ("drafts", "engineer")):
            assignment = self.start(key, f"host-{key}")
            self.assertEqual(assignment["member"], member)
            self.assertIn(member, assignment["instructions"])
            self.assertEqual(assignment["skills"], ["dev-ui"])
            self.submit(key, f"host-{key}")
            result = self.accept(key)
        self.assertEqual(result["next_batch"], ["inspect", "try"])
        self.assertIsNone(result["jobs"]["try"]["member"])

    def test_same_member_can_change_roles_but_cannot_work_twice_at_once(self):
        result = self.init([
            job("papers", member="investigator", parallel="research", skills=["deep-research"]),
            job("proposal", "plan", member="Investigator", parallel="research"),
            job("replicate", member="replicator", parallel="research"),
        ])
        self.assertEqual(result["next_batch"], ["papers", "replicate"])
        self.start("papers", "worker")
        self.assertIn("Member busy", self.board("reserve", "proposal", code=2))
        self.submit("papers", "worker")
        self.assertIn("proposal", self.accept("papers")["next_batch"])
        self.board("reserve", "proposal")
        self.assertIn("fresh", self.board("bind", "proposal", "--attempt", 1, "--handle", "worker", code=2))
        status = self.board("bind", "proposal", "--attempt", 1, "--handle", "new-run")
        self.assertEqual(status["jobs"]["proposal"]["member"], "Investigator")

    def test_identity_is_independent_of_session_and_role(self):
        for member in ("Author", "helper"):
            jobs = [
                job("source", member="author", coauthors=["Helper"]),
                job("synthesis", deps=["source"]),
                job("audit", "review", ["synthesis"], member=member),
            ]
            self.assertIn("author", self.init(jobs, code=2))
        jobs = [job("inspect", "review", member="A"), job("use", "trial", member="a")]
        self.assertIn("different members", self.init(jobs, code=2))
        for invalid in ({"member": ""}, {"skills": "dev-plan"}, {"coauthors": ["a/b"]}):
            self.assertIn("Invalid", self.init([job("source", **invalid)], code=2))

    def test_member_handoff_retains_prior_authorship(self):
        self.init([job("work", member="A"), job("audit", "review", ["work"], member="B")])
        self.start("work", "initial")
        replace = ("--attempt", 1, "--stopped", "--note", "retain existing analysis", "--member")
        before = self.path.read_bytes()
        self.assertIn("author", self.board("replace", "work", *replace, "B", code=2))
        self.assertEqual(before, self.path.read_bytes())
        self.board("replace", "work", *replace, "C")
        assignment = self.start("work", "new")
        self.assertEqual(assignment["coauthors"], ["A"])
        self.assertEqual(assignment["member"], "C")
        self.submit("work", "new", 2)
        self.accept("work", 2)
        self.start("audit", "independent")
        self.assertIn("author", self.board("replace", "audit", *replace, "A", code=2))

    def test_former_reviewer_cannot_take_over_black_box_trial(self):
        self.init([job("inspect", "review", member="A", parallel="p"),
                   job("use", "trial", member="B", parallel="p")])
        self.start("inspect", "r")
        self.start("use", "t")
        flags = ("--attempt", 1, "--note", "handoff", "--stopped", "--member")
        self.board("replace", "inspect", *flags, "C")
        self.assertIn("different members", self.board("replace", "use", *flags, "A", code=2))

    def test_incompatible_jobs_and_submitted_scope(self):
        result = self.init(
            [
                job("build", "quick", writes=["lib/*.py"], parallel="g", resources=["db"]),
                job("read", reads=["lib/src/a.py"], parallel="g"),
                job("other", resources=["db"], parallel="g"),
                job("serial"),
                job("use", "trial", ["build"]),
            ]
        )
        self.assertEqual(result["next_batch"], ["build"])
        self.start("build", "writer")
        self.submit("build", "writer")
        for key, reason in (("read", "overlap"), ("other", "shared resource"), ("serial", "Serial")):
            self.assertIn(reason, self.board("reserve", key, code=2))
        self.assertEqual(self.accept("build")["next_batch"], ["read", "other"])

    def test_rework_rejects_stale_attempt_then_requires_new_worker(self):
        self.init([job("facts")])
        self.start("facts", "first")
        self.submit("facts", "first")
        self.board("revise", "facts", "--attempt", 1, "--note", "include exact input")
        task = self.start("facts", "first")
        self.assertEqual(task["feedback"], "include exact input")
        self.assertIn("attempt", self.submit("facts", "first", code=2))
        self.submit("facts", "first", 2)
        self.assertIn("Replace", self.board("revise", "facts", "--attempt", 2, "--note", "missing again", code=2))
        self.assertIn("stopped", self.board("replace", "facts", "--attempt", 2, "--note", "handoff", code=2))
        self.board("replace", "facts", "--attempt", 2, "--note", "missing input", "--stopped")
        task = self.board("reserve", "facts")["assignment"]
        self.assertEqual((task["name"], task["attempt"]), ("Iris-facts-2", 3))
        self.assertIn("fresh", self.board("bind", "facts", "--attempt", 3, "--handle", "first", code=2))
        self.board("bind", "facts", "--attempt", 3, "--handle", "second")
        self.assertIn("stale", self.submit("facts", "first", 3, code=2))
        self.submit("facts", "second", 3)
        self.assertTrue(self.accept("facts", 3)["complete"])

    def test_delayed_supervisor_decision_cannot_apply_to_a_new_delivery(self):
        self.init([job("facts")])
        self.start("facts", "iris")
        self.submit("facts", "iris")
        self.board("revise", "facts", "--attempt", 1, "--note", "show the original input")
        self.board("reserve", "facts")
        self.assertIn("stale", self.board("bind", "facts", "--handle", "iris", "--attempt", 1, code=2))
        self.board("bind", "facts", "--handle", "iris", "--attempt", 2)
        self.submit("facts", "iris", 2)
        original = self.path.read_bytes()
        for action in ("accept", "revise", "replace"):
            for flags in ([], ["--attempt", 1]):
                error = self.board(action, "facts", "--note", "stale", "--stopped", *flags, code=2)
                self.assertIn("attempt", error)
                self.assertEqual(original, self.path.read_bytes())
        self.assertTrue(self.accept("facts", 2)["complete"])

    def test_failures_and_product_changes_require_fresh_checks(self):
        self.init(
            [
                job("build", "implement", writes=["src/a"]),
                job("review", "review", ["build"], parallel="verify"),
                job("use", "trial", ["build"], parallel="verify"),
            ]
        )
        self.start("build", "maker")
        self.submit("build", "maker")
        self.accept("build")
        self.start("review", "auditor")
        self.submit("review", "auditor", verdict="pass")
        self.accept("review")
        assignment = self.board("reserve", "use")["assignment"]
        self.assertNotIn("evidence", str(assignment))
        for handle in ("auditor", "maker"):
            self.assertIn("fresh", self.board("bind", "use", "--attempt", 1, "--handle", handle, code=2))
        self.board("bind", "use", "--attempt", 1, "--handle", "tester")
        self.assertIn("dependent", self.board("revise", "build", "--attempt", 1, "--note", "bug", code=2))
        self.assertIn("verdict", self.submit("use", "tester", code=2))
        self.submit("use", "tester", verdict="fail")
        self.assertIn("failure", self.accept("use", code=2))
        updated = self.board("revise", "build", "--attempt", 1, "--note", "fix reported ordering")
        for key in ("review", "use"):
            self.assertIsNone(updated["jobs"][key]["verdict"])
            self.assertIsNone(updated["jobs"][key]["handle"])
            self.assertEqual(updated["jobs"][key]["state"], "waiting")
        self.start("build", "maker")
        self.submit("build", "maker", 2)
        self.assertEqual(self.accept("build", 2)["next_batch"], ["review", "use"])
        self.start("use", "tester2")
        self.submit("use", "tester2", 2, "blocked")
        self.assertIn("failure", self.accept("use", 2, code=2))

    def test_invalid_job_graphs(self):
        for jobs, message in [
            ([job("a", deps=["b"])], "Missing dependency"),
            ([job("a", deps=["a"])], "cycle"),
            ([job("a", "solve")], "reason"),
            ([job("a", "quick", writes=["x"]), job("test", "trial")], "trial"),
            ([job("a", "quick", writes=["x"]), job("test", "trial", ["a"]), job("early", "review")], "review"),
            ([job("a", "trial", writes=["x"])], "scope"),
            ([job("a", "docs", writes=["x.py"])], "document"),
        ]:
            with self.subTest(message=message):
                self.assertIn(message, self.init(jobs, code=2))
                self.assertFalse(self.path.exists())

    def test_finish_keeps_pending_records(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.invoke(GOVERN, "init")
        finish = ["finish", "--task-id", "demo", "--no-doc-impact", "research only"]
        self.init([job("facts")])
        self.assertEqual(self.invoke(GOVERN, "status")["tasks"][0]["team"], {"facts": "waiting"})
        reasons = self.invoke(GOVERN, *finish, code=1)["blocking_reasons"]
        self.assertIn("TEAM_PENDING", [r["type"] for r in reasons])
        self.start("facts", "iris")
        self.submit("facts", "iris")
        self.accept("facts")
        self.assertTrue(self.invoke(GOVERN, *finish)["drafts_removed"])
        self.task.mkdir()
        state = self.task / "state.json"
        state.write_text(json.dumps({"active_runs": {"q": {}}, "requires_trial": True, "review_round": 1}))
        reasons = self.invoke(GOVERN, *finish, code=1)["blocking_reasons"]
        self.assertEqual({r["type"] for r in reasons}, {"WORKERS_ACTIVE", "TRIAL_PENDING", "REVIEW_PENDING"})
        self.assertTrue(state.exists())
        self.assertIn("CLI dispatch", self.init([job("facts")], code=2))
