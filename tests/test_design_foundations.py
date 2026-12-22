import json
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills"
BASE = ROOT / "design-foundations"
measure = runpy.run_path(str(BASE / "scripts/check_layout.py"))["measure"]


class LayoutTest(unittest.TestCase):
    def setUp(self):
        self.b = {"a": [0, 0, 10, 10], "b": [1, 13, 10, 25], "c": [0, 35, 10, 50]}

    def test_example_is_executable(self):
        doc = (BASE / "references/measure.md").read_text(encoding="utf-8")
        example = json.loads(doc.split("```json")[1].split("```")[0])
        self.assertTrue(all(x["ok"] for x in measure(example)))

    def test_proximity_changes_when_text_wraps(self):
        spec = dict(boxes=self.b, checks=[["group-y", 5, "a", "b", "c"]])
        self.assertTrue(measure(spec)[0]["ok"])
        self.b["b"][3] += 6
        self.assertFalse(measure(spec)[0]["ok"])

    def test_alignment_and_collisions(self):
        checks = [["left", 1, "a", "b", "c"], ["right", 0, "a", "b", "c"],
                  ["gaps-y", 2, "a", "b", "c"], ["separate", 0, "a", "b"]]
        self.assertEqual([x["ok"] for x in measure(dict(boxes=self.b, checks=checks))],
                         [True, True, False, True])
        self.b["b"][1] = 9
        self.assertFalse(measure(dict(boxes=self.b, checks=checks))[-1]["ok"])

    def test_horizontal_and_invalid(self):
        boxes = {n:[b[1],b[0],b[3],b[2]] for n,b in self.b.items()}
        self.assertTrue(measure(dict(boxes=boxes, checks=[["group-x", 5, "a", "b", "c"]]))[0]["ok"])
        for bad in [["gaps-y", 1, "a", "b"], ["top", -1, "a", "c"], ["right", 1, "b", "d"]]:
            with self.assertRaises(ValueError):
                measure(dict(boxes=boxes, checks=[bad]))

    def test_routes_resolve_in_sibling_installation(self):
        import re
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for name in ("dev-ui", "shtu-slides", "figure-designer", BASE.name):
                shutil.copytree(ROOT / name, path / name)
            for name in ("dev-ui", "shtu-slides", "figure-designer", BASE.name):
                doc = path / name / "SKILL.md"
                paths = re.findall(r'\]\(([^)]+\.md)\)', doc.read_text(encoding="utf-8"))
                links = [(doc.parent / link).resolve() for link in paths if "://" not in link]
                if name != BASE.name:
                    self.assertIn((path / BASE.name / "SKILL.md").resolve(), links)
                self.assertTrue(all(link.is_file() for link in links), links)
