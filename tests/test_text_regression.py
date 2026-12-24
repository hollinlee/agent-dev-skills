"""Cross-check reader-facing templates against their source of truth."""

import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


class ResearchTextRegression(unittest.TestCase):
    def test_skill_references_are_reachable(self):
        for name in (
            "team-orchestrator", "dev-optimize", "dev-plan", "dev-review",
            "idea-evaluator", "deep-research", "paper-writer",
            "figure-designer", "pre-submission-reviewer", "rebuttal-guidance", "shtu-slides",
        ):
            with self.subTest(skill=name):
                folder = SKILLS / name
                pending = [folder / "SKILL.md"]
                visited = set()
                while pending:
                    doc = pending.pop()
                    if doc in visited:
                        continue
                    visited.add(doc)
                    for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", doc.read_text()):
                        if "://" not in link:
                            target = (doc.parent / link).resolve()
                            self.assertTrue(target.is_file(), f"{doc}: broken link {link}")
                            if target.suffix == ".md" and folder in target.parents:
                                pending.append(target)
                self.assertFalse(set((folder / "references").glob("*.md")) - visited)

    def test_research_catalog_matches_installed_skills(self):
        readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| \[`([\w-]+)`\]\((skills/[^)]+/SKILL.md)\) \|", readme, re.MULTILINE)
        installed = {
            p.parent.name for p in SKILLS.glob("*/SKILL.md")
            if not p.parent.name.startswith("dev-") and p.parent.name not in {"design-foundations", "team-orchestrator"}
        }
        self.assertCountEqual(rows, [(name, f"skills/{name}/SKILL.md") for name in installed])
        for path in re.findall(r"\]\((skills/[^)#]+)", readme):
            self.assertTrue((SKILLS.parent / path).is_file(), path)

    def test_skill_prompts_invoke_the_owning_skill(self):
        for skill in SKILLS.iterdir():
            if not skill.is_dir():
                continue
            with self.subTest(skill=skill.name):
                ui = (skill / "agents/openai.yaml").read_text(encoding="utf-8")
                prompt = re.search(r"^  default_prompt: (.+)$", ui, re.MULTILINE)
                self.assertIsNotNone(prompt)
                self.assertEqual(re.findall(r"\$([a-z0-9-]+)", prompt[1]), [skill.name])
