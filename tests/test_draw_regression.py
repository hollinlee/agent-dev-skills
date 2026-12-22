import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "drawio-reconstruction" / "scripts"
BLANK_MODEL = '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel>'
PNG = (
    "89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c02"
    "0000000b4944415478da6364f80f00010501012718e3660000000049454e44ae426082"
)


class DrawRegressionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def run_script(self, script, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / script), *map(str, args)],
            text=True,
            check=False,
            capture_output=True,
        )

    def test_manifest_reserves_source_images_and_batch_outputs_even_with_overwrite(self):
        nested = self.root / "nested"
        nested.mkdir()
        images = [self.root / "chart.png", self.root / "chart.jpg", nested / "chart.png"]
        for path in images:
            path.write_bytes(b"reference")
        (self.root / "chart-v2.drawio").write_text("existing")

        for options, first_name in [((), "chart-v3.drawio"), (("--overwrite",), "chart-v2.drawio")]:
            with self.subTest(options=options):
                result = self.run_script("batch_manifest.py", self.root, "--recursive", "--write", *options)
                self.assertEqual(result.returncode, 0, result.stderr)
                entries = json.loads((self.root / "drawio_batch_manifest.json").read_text())["entries"]
                self.assertEqual(len(entries), len(images))
                self.assertEqual(Path(entries[0]["drawio"]).name, first_name)
                outputs = {Path(entry[key]) for entry in entries for key in ("drawio", "preview", "audit")}
                self.assertEqual(len(outputs), 3 * len(images))
                self.assertTrue(outputs.isdisjoint(path.resolve() for path in images))
                self.assertTrue(all(path.read_bytes() == b"reference" for path in images))

        result = self.run_script("batch_manifest.py", self.root, "--write", "--manifest", images[0])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(images[0].read_bytes(), b"reference")

    def test_manifest_reserves_audit_paths_with_the_rest_of_each_output(self):
        (self.root / "chart.jpg").write_bytes(b"reference")
        old_audit = self.root / "chart.audit.md"
        old_audit.write_text("existing audit")

        result = self.run_script("batch_manifest.py", self.root, "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = self.root / "drawio_batch_manifest.json"
        entry = json.loads(manifest.read_text())["entries"][0]
        self.assertEqual(Path(entry["drawio"]).name, "chart-v2.drawio")
        self.assertEqual(Path(entry["preview"]).name, "chart-v2.png")
        self.assertEqual(Path(entry["audit"]).name, "chart-v2.audit.md")

        for path in (old_audit, Path(entry["audit"])):
            with self.subTest(path=path):
                result = self.run_script("batch_manifest.py", self.root, "--write", "--manifest", path)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("manifest path conflicts", result.stderr)
        self.assertEqual(old_audit.read_text(), "existing audit")
        self.assertFalse(Path(entry["audit"]).exists())

        result = self.run_script("batch_manifest.py", self.root, "--write", "--overwrite")
        self.assertEqual(result.returncode, 0, result.stderr)
        entry = json.loads(manifest.read_text())["entries"][0]
        self.assertEqual(Path(entry["audit"]), old_audit.resolve())

    def test_checker_help_exits_successfully_without_a_diagram(self):
        result = self.run_script("check_drawio.py", "--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: check_drawio.py", result.stdout)
        self.assertIn("Path to the .drawio file", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_non_drawio_xml_fails_direct_and_batch_checks(self):
        diagram = self.root / "file.drawio"
        for content in ("<junk/>", "<mxfile/>", "<mxfile><diagram><junk/></diagram></mxfile>"):
            with self.subTest(content=content):
                diagram.write_text(content)
                direct = self.run_script("check_drawio.py", diagram)
                self.assertNotEqual(direct.returncode, 0)
                self.assertIn("invalid Draw.io", direct.stderr)
                batch = self.run_script("batch_verify.py", diagram, "--no-export")
                self.assertNotEqual(batch.returncode, 0)
                self.assertIn("passed=0 failed=1", batch.stdout)

    def test_checks_each_uncompressed_page_independently(self):
        diagram = self.root / "file.drawio"
        diagram.write_text('<?xml version="1.0" encoding="UTF-16"?>' + BLANK_MODEL, encoding="utf-16")
        result = self.run_script("check_drawio.py", diagram)
        self.assertEqual(result.returncode, 0, result.stderr)

        panel = '<mxCell id="why_box" vertex="1"><mxGeometry width="20" height="20"/></mxCell>'
        item = '<mxCell id="why_bullet1" vertex="1"><mxGeometry x="30" width="10" height="10"/></mxCell>'
        first = BLANK_MODEL.replace("</root>", panel + "</root>")
        second = BLANK_MODEL.replace("</root>", item + "</root>")
        diagram.write_text(
            f'<mxfile><diagram name="First">{first}</diagram><diagram name="Second">{second}</diagram></mxfile>'
        )
        result = self.run_script("batch_verify.py", diagram, "--no-export")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("page: 2 (Second)", result.stdout)

        diagram.write_text(
            f'<mxfile><diagram>{first}</diagram><diagram name="Second">'
            f"{second.replace('</root>', panel + '</root>')}</diagram></mxfile>"
        )
        result = self.run_script("check_drawio.py", diagram)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("why_bullet1 is outside why_box", result.stdout)

        diagram.write_text(f"<mxfile><diagram>{first}</diagram><diagram>encoded</diagram></mxfile>")
        result = self.run_script("check_drawio.py", diagram)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("page 2: unsupported diagram payload", result.stderr)

    def test_export_requires_fresh_png_and_preserves_preview_on_failure(self):
        diagram = self.root / "input.drawio"
        diagram.write_text(BLANK_MODEL)
        preview = self.root / "output.png"
        cli = self.root / "fake drawio"
        for body in (
            "pass",
            "target.write_bytes(b'not png')",
            f"target.write_bytes(bytes.fromhex({PNG[:32]!r}))",
            f"target.write_bytes(bytes.fromhex({PNG!r}))\nraise SystemExit(7)",
        ):
            with self.subTest(body=body):
                preview.write_bytes(b"old preview")
                cli.write_text(
                    "#!/usr/bin/env python3\nimport sys\nfrom pathlib import Path\n"
                    "target = Path(sys.argv[sys.argv.index('-o') + 1])\n" + body + "\n"
                )
                cli.chmod(0o755)
                result = self.run_script("export_drawio.py", diagram, preview, "--drawio-path", cli)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(preview.read_bytes(), b"old preview")

        cli.write_text(cli.read_text().replace("raise SystemExit(7)\n", ""))
        result = self.run_script("export_drawio.py", diagram, preview, "--drawio-path", cli)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(preview.read_bytes(), bytes.fromhex(PNG))
        self.assertEqual(
            sorted(path.name for path in self.root.iterdir()), ["fake drawio", "input.drawio", "output.png"]
        )
