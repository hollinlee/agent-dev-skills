"""Unit tests for task compatibility declarations."""

import importlib.util
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

SCRIPT = Path(__file__).resolve().parents[1] / "skills/team-orchestrator/scripts/parallel_guard.py"
SPEC = importlib.util.spec_from_file_location("parallel_guard", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
conflict = MODULE.conflict


def task(task_id, **fields):
    return {"id": task_id, "reads": [], "writes": [], "resources": [], **fields}


class ParallelGuardTest(unittest.TestCase):
    def test_reads_can_overlap(self):
        self.assertIsNone(conflict(task("a", reads=["src"]), task("b", reads=["src/x"])))

    def test_overlap_in_each_write_direction(self):
        for a_field, b_field in (("writes", "writes"), ("reads", "writes"), ("writes", "reads")):
            with self.subTest(a_field=a_field, b_field=b_field):
                self.assertIsNotNone(
                    conflict(
                        task("a", **{a_field: ["./src//api/"]}),
                        task("b", **{b_field: ["src/api/v1/handler.py"]}),
                    )
                )
        self.assertIsNone(conflict(task("a", writes=["src/api"]), task("b", reads=["src/apiary"])))

    def test_globs(self):
        cases = (
            ("src/api/*", "src/ui/*", False),
            ("src/api/*.py", "src/api/handler.py/cache", True),
            ("src/api/*.py", "src/api/handler.md", True),
            ("src/*.ts", "src/ui/view.ts", True),
            ("src/*.ts", "src/ui/*.ts", True),
            ("*", "src/ui/view.ts", True),
            ("src/Foo", "SRC/foo/bar", True),
            ("src/[AB]/*", "src/a/View.ts", True),
            ("src/api/*a", "src/api/b*", True),
            ("src/api/a*", "src/api/b*", False),
            ("src/**/config?.py", "src/api/v1/config1.py", True),
            ("src/**/config?.py", "src/config1.py", True),
            ("src/[ab]/views", "src/b/views", True),
        )
        for left, right, expected in cases:
            with self.subTest(left=left, right=right):
                self.assertEqual(
                    conflict(task("a", writes=[left]), task("b", reads=[right])) is not None, expected
                )

    def test_same_id_and_exclusive_resource(self):
        self.assertIn("id", conflict(task("a"), task("a")))
        self.assertIn("db:stage", conflict(task("a", resources=["db:stage"]), task("b", resources=["db:stage"])))
        self.assertIsNone(conflict(task("a", resources=["db:stage"]), task("b", resources=["db:local"])))

    def test_invalid_tasks_fail_even_when_ids_are_equal(self):
        cases = (
            {},
            task(""),
            task("a", reads="src"),
            task("a", reads=[1]),
            task("a", writes=[""]),
            task("a", writes=["src/../x"]),
            task("a", reads=["/src"]),
            task("a", reads=["C:/src"]),
            task("a", resources=[None]),
        )
        for invalid in cases:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                conflict(task("a"), invalid)

    def test_resolve_literal_symlink_prefixes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "real").mkdir()
            (root / "aliases").mkdir()
            (root / "aliases/api").symlink_to("../real", target_is_directory=True)
            self.assertIsNotNone(
                conflict(
                    task("a", writes=["aliases/*/handler.py"]), task("b", reads=["real/handler.py"]), root=root
                )
            )
            (root / "alias").symlink_to("real", target_is_directory=True)
            (root / "escape").symlink_to(root.parent, target_is_directory=True)
            self.assertIsNotNone(
                conflict(task("a", writes=["alias/*.py"]), task("b", reads=["real/x.py"]), root=root)
            )
            with self.assertRaises(ValueError):
                conflict(task("a", reads=["escape/*"]), task("b"), root=root)
            with self.assertRaises(ValueError):
                conflict(task("a"), task("b"), root=root / "missing")


if __name__ == "__main__":
    unittest.main()
