#!/usr/bin/env python3
"""Integrity tests for all bundled skills (frontmatter, reference links, scripts)."""

from __future__ import annotations

import py_compile
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"

EXPECTED_RESEARCH_SKILLS = [
    "idea-evaluator",
    "deep-research",
    "paper-writer",
    "pre-submission-reviewer",
    "figure-designer",
    "drawio-reconstruction",
    "rebuttal-guidance",
    "shtu-slides",
]


def parse_frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.DOTALL)
    if not match:
        return {}
    block = match.group(1)
    fields: dict[str, str] = {}
    current_key: str | None = None
    for line in block.splitlines():
        if re.match(r"^[A-Za-z0-9_-]+\s*:", line):
            k, v = line.split(":", 1)
            current_key = k.strip()
            fields[current_key] = v.strip()
        elif current_key and (line.startswith("  ") or line.startswith("\t")):
            fields[current_key] = (fields[current_key] + " " + line.strip()).strip()
    return fields


class ResearchSkillsIntegrityTest(unittest.TestCase):
    def test_all_skills_have_valid_frontmatter(self) -> None:
        skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
        expected = set(EXPECTED_RESEARCH_SKILLS) | {
            "design-foundations", "team-orchestrator", "dev-docs", "dev-govern",
            "dev-plan", "dev-review", "dev-ui", "dev-optimize",
        }
        self.assertFalse(expected - {p.name for p in skill_dirs})
        for skill_dir in skill_dirs:
            skill_md = skill_dir / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing SKILL.md in {skill_dir.name}")
            fm = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            self.assertEqual(fm.get("name"), skill_dir.name, f"Frontmatter name mismatch in {skill_dir.name}")
            self.assertTrue(fm.get("description"), f"Empty description in {skill_dir.name}")

    def test_research_skills_references_and_localization(self) -> None:
        ref_pattern = re.compile(r"references/[A-Za-z0-9._-]+\.md")
        for skill_name in EXPECTED_RESEARCH_SKILLS:
            skill_dir = SKILLS_DIR / skill_name
            skill_md = skill_dir / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing {skill_name}/SKILL.md")
            text = skill_md.read_text(encoding="utf-8")
            self.assertNotIn("(separate plugin)", text, f"Stale plugin wording in {skill_name}")
            for ref in set(ref_pattern.findall(text)):
                self.assertTrue(
                    (skill_dir / ref).is_file(),
                    f"Broken reference '{ref}' in {skill_name}/SKILL.md",
                )

    def test_drawio_reconstruction_scripts_compile(self) -> None:
        scripts_dir = SKILLS_DIR / "drawio-reconstruction" / "scripts"
        py_files = sorted(scripts_dir.glob("*.py"))
        self.assertEqual(len(py_files), 5)
        for script in py_files:
            py_compile.compile(str(script), doraise=True)


if __name__ == "__main__":
    unittest.main()
