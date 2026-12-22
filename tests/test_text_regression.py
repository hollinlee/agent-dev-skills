"""Cross-check reader-facing templates against their source of truth."""

import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


class ResearchTextRegression(unittest.TestCase):
    def test_mindset_lookup_matches_library_ids_and_names(self):
        folder = SKILLS / "rebuttal-guidance/references"
        library = (folder / "mindset-library.md").read_text()
        lookup = (folder / "mindset-matching-heuristics.md").read_text()
        clusters = re.findall(r"^## Cluster (\d+): ([^（\n]+)（", library, re.M)
        rows = re.findall(r"^\| (\d+) \| ([^|]+?) \|", lookup, re.M)
        self.assertEqual(len(clusters), 6)
        self.assertCountEqual(rows, clusters)

    def test_technical_template_declares_its_number_of_steps(self):
        skill = (SKILLS / "tech-paper-template/SKILL.md").read_text()
        block = re.search(r"Fill the (\w+) cells:\n\n((?:\d+\. [^\n]+\n)+)", skill)
        self.assertIsNotNone(block)
        count = {"six": 6, "seven": 7}[block[1]]
        self.assertEqual([int(n) for n in re.findall(r"^(\d+)\.", block[2], re.M)], list(range(1, count + 1)))

    def test_standalone_skills_keep_shared_references_in_sync(self):
        for source, target, titles in (
            (
                "paper-polish",
                "paper-writer",
                ("academic-phrasebank", "section-conventions", "ai-tone-guardrails"),
            ),
            ("paper-writer", "intro-drafter", ("prose-delivery", "evidence-discipline")),
        ):
            for title in titles:
                with self.subTest(title=title):

                    def body(skill):
                        text = (SKILLS / skill / "references" / f"{title}.md").read_text(encoding="utf-8")
                        return re.sub(r"^<!--.*?-->\s*", "", text, count=1, flags=re.S)

                    self.assertEqual(body(target), body(source))

    def test_research_skill_prompts_invoke_the_owning_skill(self):
        for skill in SKILLS.iterdir():
            if skill.name.startswith("dev-") or skill.name == "pre-submission-reviewer" or not skill.is_dir():
                continue
            with self.subTest(skill=skill.name):
                ui = (skill / "agents/openai.yaml").read_text(encoding="utf-8")
                prompt = re.search(r"^  default_prompt: (.+)$", ui, re.M)
                self.assertIsNotNone(prompt)
                self.assertEqual(re.findall(r"\$([a-z0-9-]+)", prompt[1]), [skill.name])
