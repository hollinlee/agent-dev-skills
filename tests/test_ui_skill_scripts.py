#!/usr/bin/env python3
"""Unit tests for dev-ui scripts (build_explorer.py and ui_audit.py)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
BUILD_EXPLORER_SCRIPT = REPO_ROOT / "skills" / "dev-ui" / "scripts" / "build_explorer.py"
UI_AUDIT_SCRIPT = REPO_ROOT / "skills" / "dev-ui" / "scripts" / "ui_audit.py"
GOVERN_SCRIPT = REPO_ROOT / "skills" / "dev-govern" / "scripts" / "govern.py"


def run_py(script: Path, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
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


class DevUiScriptsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self.tmp.name) / "ui-demo"
        self.proj.mkdir(parents=True)
        git(self.proj, "init")
        git(self.proj, "config", "user.email", "test@example.com")
        git(self.proj, "config", "user.name", "Tester")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_build_explorer_compiles_manifest_and_blocks_path_traversal(self) -> None:
        exp_dir = self.proj / ".dev" / "tasks" / "feat-landing" / "ui-explorer"
        exp_dir.mkdir(parents=True)
        (exp_dir / "direction-a.html").write_text(
            "<!doctype html><html><head><title>Precision Ledger</title></head><body><h1>Invoices</h1></body></html>",
            encoding="utf-8",
        )
        (exp_dir / "direction-b.html").write_text(
            "<!doctype html><html><head><title>Editorial Paper</title></head><body><h1>Statement</h1></body></html>",
            encoding="utf-8",
        )
        (exp_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "title": "Billing UI Exploration",
                    "north_star_question": "Ledger density vs. editorial calm?",
                    "candidates": [
                        {
                            "id": "ledger",
                            "name": "A · Daylight Ledger",
                            "file": "direction-a.html",
                            "north_star": "Hairline financial table",
                            "palette": ["#FFFFFF", "#0F172A"],
                            "typography": "Inter + Tabular Mono",
                        },
                        {
                            "id": "editorial",
                            "name": "B · Archival Statement",
                            "file": "direction-b.html",
                            "north_star": "Warm paper monthly brief",
                            "palette": ["#FAF8F5", "#1C1B19"],
                            "typography": "Serif + Sans",
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )

        res = run_py(BUILD_EXPLORER_SCRIPT, str(exp_dir), cwd=self.proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        payload = json.loads(res.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["candidate_count"], 2)

        hub_html = (exp_dir / "style-explorer.html").read_text(encoding="utf-8")
        self.assertIn("Billing UI Exploration", hub_html)
        self.assertIn("A · Daylight Ledger", hub_html)
        self.assertIn("桌面端 1440 (D)", hub_html)
        self.assertIn("移动端 390 (M)", hub_html)
        self.assertIn("srcdoc=", hub_html)

        # Path traversal outside explorer_dir must be rejected
        (exp_dir / "manifest.json").write_text(
            json.dumps({"candidates": [{"id": "evil", "file": "../../../../etc/passwd"}]}),
            encoding="utf-8",
        )
        bad = run_py(BUILD_EXPLORER_SCRIPT, str(exp_dir), cwd=self.proj)
        self.assertNotEqual(bad.returncode, 0)

    def test_init_design_does_not_enable_optional_whitelist(self) -> None:
        run_py(GOVERN_SCRIPT, "init", "--registry", cwd=self.proj)
        registry = self.proj / ".agents/project-registry.yaml"
        original = registry.read_bytes()
        result = run_py(UI_AUDIT_SCRIPT, "init-design", cwd=self.proj)
        self.assertFalse(json.loads(result.stdout)["registry_whitelist_updated"])
        self.assertEqual(registry.read_bytes(), original)
        self.assertEqual(run_py(GOVERN_SCRIPT, "validate", cwd=self.proj).returncode, 0)

    def test_init_design_integrates_cleanly_with_govern_validate(self) -> None:
        self.assertEqual(run_py(GOVERN_SCRIPT, "init", "--whitelist", cwd=self.proj).returncode, 0)

        init_des = run_py(UI_AUDIT_SCRIPT, "init-design", cwd=self.proj)
        self.assertEqual(init_des.returncode, 0, init_des.stderr)
        init_json = json.loads(init_des.stdout)
        self.assertTrue(init_json["ok"])
        self.assertTrue(init_json["created_or_overwritten"])
        self.assertTrue(init_json["registry_whitelist_updated"])
        self.assertTrue((self.proj / "DESIGN.md").is_file())

        # govern.py validate must pass because DESIGN.md was auto-added to docs_whitelist
        val = run_py(GOVERN_SCRIPT, "validate", cwd=self.proj)
        self.assertEqual(val.returncode, 0, val.stdout)

    def test_ui_audit_discovers_renamed_and_untracked_ui_files(self) -> None:
        git(self.proj, "config", "core.quotePath", "true")
        old = self.proj / "Original.html"
        old.write_text("<p>Lorem ipsum</p>", encoding="utf-8")
        git(self.proj, "add", old.name)
        git(self.proj, "commit", "-qm", "fixture")
        git(self.proj, "mv", old.name, "订单.html")
        untracked = "from -> to.html" if os.name != "nt" else "from to.html"
        (self.proj / untracked).write_text("<p>已保存</p>", encoding="utf-8")

        result = run_py(UI_AUDIT_SCRIPT, "audit", cwd=self.proj)
        report = json.loads(result.stdout)
        self.assertCountEqual(report["scanned_files"], ["订单.html", untracked])
        self.assertEqual(result.returncode, 1)
        findings = [(f["file"], f["rule_id"]) for f in report["findings"]]
        self.assertEqual(findings, [("订单.html", "PLACEHOLDER_SLOP")])

    def test_ui_audit_distinguishes_unavailable_git_from_clean_tree(self) -> None:
        clean = run_py(UI_AUDIT_SCRIPT, "audit", cwd=self.proj)
        self.assertEqual(clean.returncode, 0)
        self.assertEqual(json.loads(clean.stdout)["scanned_files"], [])

        outside = Path(self.tmp.name)
        unavailable = run_py(UI_AUDIT_SCRIPT, "--repo-root", str(outside), "audit", cwd=outside)
        self.assertEqual(unavailable.returncode, 2)
        self.assertFalse(json.loads(unavailable.stdout)["ok"])
        (outside / "sample.html").write_text("<p>已保存</p>", encoding="utf-8")
        explicit = run_py(UI_AUDIT_SCRIPT, "audit", "sample.html", cwd=outside)
        self.assertEqual(json.loads(explicit.stdout)["scanned_files"], ["sample.html"])

    def test_project_only_skips_style_heuristics_and_keeps_token_checks(self) -> None:
        init = run_py(UI_AUDIT_SCRIPT, "init-design", cwd=self.proj)
        self.assertEqual(init.returncode, 0)
        self.assertNotIn("AI 味", (self.proj / "DESIGN.md").read_text(encoding="utf-8"))
        page = self.proj / "delete.html"
        content = (
            '<span class="badge">正式环境</span><h2>删除项目</h2>'
            '<p class="description">删除后所有项目数据和访问记录将永久丢失，无法恢复。请先备份数据。</p>'
        )
        page.write_text(content, encoding="utf-8")
        args = ("audit", "--project-only", "--strict", page.name)
        result = run_py(UI_AUDIT_SCRIPT, *args, cwd=self.proj)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(json.loads(result.stdout)["scanned_files"], [page.name])
        page.write_text(content + '<button style="color: #123456">删除</button>', encoding="utf-8")
        result = run_py(UI_AUDIT_SCRIPT, *args, cwd=self.proj)
        self.assertEqual(result.returncode, 1)
        self.assertEqual([f["rule_id"] for f in json.loads(result.stdout)["findings"]], ["RAW_STYLE_DRIFT"])

    def test_ui_audit_catches_ai_slop_and_passes_clean_craft_ui(self) -> None:
        run_py(GOVERN_SCRIPT, "init", cwd=self.proj)
        run_py(UI_AUDIT_SCRIPT, "init-design", cwd=self.proj)

        src_dir = self.proj / "src" / "components"
        src_dir.mkdir(parents=True)

        # 1. Classic AI-slop component: eyebrow pill + heading + self-narrating subtitle,
        #    3-level nested rounded bordered boxes, default purple gradient, fake metrics & John Doe
        slop_tsx = src_dir / "SlopDashboard.tsx"
        slop_tsx.write_text(
            """
export function SlopDashboard() {
  return (
    <section className="rounded-3xl border border-slate-800 p-8 bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500">
      <span className="badge rounded-full uppercase tracking-widest">CORE OVERVIEW</span>
      <h2>系统数据洞察中心</h2>
      <p className="text-slate-400 description">在这里您可以轻松查看、追踪并管理所有关键业务指标与实时运行状态。</p>
      <div className="rounded-2xl border border-slate-700 shadow-lg p-6">
        <div className="rounded-xl border border-slate-600 p-4" style={{ color: "#ff33aa" }}>
          <p>John Doe — Acme Corp</p>
          <span>+24.8% vs last month</span>
          <span>99.99% Uptime</span>
        </div>
      </div>
    </section>
  );
}
""".strip()
            + "\n",
            encoding="utf-8",
        )

        bad_audit = run_py(UI_AUDIT_SCRIPT, "audit", "--strict", cwd=self.proj)
        self.assertEqual(bad_audit.returncode, 1, bad_audit.stdout)
        report = json.loads(bad_audit.stdout)
        self.assertFalse(report["ok"])
        rule_ids = {f["rule_id"] for f in report["findings"]}
        self.assertIn("PLACEHOLDER_SLOP", rule_ids)
        self.assertIn("SELF_NARRATING_COPY", rule_ids)
        self.assertIn("EYEBROW_SUBTITLE_STACK", rule_ids)
        self.assertIn("NESTED_ROUNDED_BOXES", rule_ids)
        self.assertIn("UNMOTIVATED_AI_GRADIENT", rule_ids)
        self.assertIn("RAW_STYLE_DRIFT", rule_ids)

        # 2. Replace with high-craft, token-driven, flat-hierarchy component -> audit passes cleanly
        slop_tsx.unlink()
        clean_tsx = src_dir / "DeploymentsList.tsx"
        clean_tsx.write_text(
            """
export function DeploymentsList({ items }: { items: Array<{ id: string; env: string; durationMs: number }> }) {
  return (
    <section className="py-6">
      <header className="flex items-baseline justify-between pb-3 border-b border-[var(--border-subtle)]">
        <h2 className="text-base font-semibold text-[var(--fg-primary)]">最近部署</h2>
        <button type="button" className="rounded-md bg-[var(--accent-primary)] px-3 py-1.5 text-sm text-[var(--accent-foreground)]">
          触发部署
        </button>
      </header>
      <ul className="divide-y divide-[var(--border-subtle)]">
        {items.map((row) => (
          <li key={row.id} className="flex justify-between py-2.5 text-sm">
            <span className="font-mono text-[var(--fg-primary)]">{row.id}</span>
            <span className="tabular-nums text-[var(--fg-muted)]">{row.durationMs} ms</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
""".strip()
            + "\n",
            encoding="utf-8",
        )

        good_audit = run_py(UI_AUDIT_SCRIPT, "audit", "--strict", cwd=self.proj)
        self.assertEqual(good_audit.returncode, 0, good_audit.stdout)
        good_report = json.loads(good_audit.stdout)
        self.assertTrue(good_report["ok"])
        self.assertEqual(good_report["error_count"], 0)
        self.assertEqual(good_report["warning_count"], 0)


if __name__ == "__main__":
    unittest.main()
