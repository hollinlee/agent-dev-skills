import json
import os
import signal
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/shtu-slides"


def valid_pdf() -> bytes:
    data = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(
        [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 20 20] /Resources << >> >>",
        ],
        1,
    ):
        offsets.append(len(data))
        data.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(data)
    data.extend(b"xref\n0 4\n0000000000 65535 f \n")
    for offset in offsets:
        data.extend(f"{offset:010d} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(data)


def valid_png() -> bytes:
    def chunk(kind, payload):
        return (
            struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\0\0"))
        + chunk(b"IEND", b"")
    )


class SlidesRegression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.deck = Path(tmp.name)
        self.tex = self.deck / "main.tex"
        self.tex.write_text("test")
        self.pdf = self.tex.with_suffix(".pdf")
        self.compiler = self.deck / "compiler"
        self.converter = self.deck / "pdftoppm"

    def fake(self, path, script):
        if path == self.compiler:
            script = (
                "import os, sys\n"
                "outdir, = [a.split('=', 1)[1] for a in sys.argv if a.startswith('-output-directory=')]\n"
                "os.chdir(outdir)\n"
            ) + script
        path.write_text(f"#!{sys.executable}\n" + script)
        path.chmod(0o755)

    def cli(self, script, *args):
        result = subprocess.run(
            [sys.executable, str(SKILL / "scripts" / script), *args],
            env={
                **os.environ,
                "SHTU_TEX_BIN": str(self.compiler),
                "PATH": str(self.deck),
            },
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        report = json.loads(result.stdout)
        self.assertEqual(result.returncode == 0, report["ok"])
        return report

    def build(self, *args, timeout="5"):
        return self.cli("shtu_slides.py", "build", str(self.tex), "--timeout", timeout, *args)

    def test_failed_compile_restores_previous_pdf(self):
        self.pdf.write_bytes(b"previous")
        for script, diagnostic in [
            ("pass", "PDF header"),
            ("open('main.pdf','wb').write(b'%PDF-1.4\\nstartxref\\n0\\n%%EOF\\n')", "PDF header"),
            (f"open('main.pdf','wb').write({valid_pdf()[:-8]!r})", "PDF header"),
            ("open('main.pdf','wb').write(b'invalid')", "PDF header"),
            ("open('main.pdf','wb').close()", "PDF header"),
            ("import time; time.sleep(3)", "timed out"),
            (
                "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)",
                "err",
            ),
        ]:
            with self.subTest(script=script):
                self.fake(self.compiler, script)
                report = self.build(timeout="1" if "sleep" in script else "5")
                self.assertFalse(report["ok"])
                self.assertIn(diagnostic, report["error"] + report["log_tail"])
                self.assertEqual(self.pdf.read_bytes(), b"previous")

    @unittest.skipUnless(os.name == "posix", "Requires POSIX SIGTERM semantics")
    def test_sigterm_preserves_previous_pdf(self):
        self.pdf.write_bytes(b"previous")
        self.fake(
            self.compiler,
            "import signal; open('main.pdf','wb').write(b'partial'); os.kill(os.getppid(), signal.SIGTERM)",
        )
        result = subprocess.run(
            [sys.executable, str(SKILL / "scripts/shtu_slides.py"), "build", str(self.tex)],
            env={**os.environ, "SHTU_TEX_BIN": str(self.compiler), "PATH": str(self.deck)},
            capture_output=True,
            check=False,
            timeout=10,
        )
        self.assertEqual(result.returncode, -signal.SIGTERM)
        self.assertEqual(self.pdf.read_bytes(), b"previous")

    def test_preview_published_only_after_success(self):
        self.fake(self.compiler, f"open('main.pdf','wb').write({valid_pdf()!r})")
        preview = self.deck / "preview"
        preview.mkdir()
        old = preview / "slide-99.png"
        old.write_bytes(b"previous")
        notes = preview / "slide-notes.png"
        notes.write_bytes(b"notes")
        signature = valid_png()
        image = f"import sys; open(sys.argv[-1]+'-1.png','wb').write({signature!r})"
        for script in [
            "pass",
            image.replace(repr(signature), "b'invalid'"),
            image.replace(repr(signature), repr(signature[:-4])),
            image + "; sys.exit(1)",
            "import time; time.sleep(3)",
        ]:
            self.fake(self.converter, script)
            self.assertFalse(self.build("--preview-png", timeout="1" if "sleep" in script else "5")["ok"])
            self.assertEqual(old.read_bytes(), b"previous")
            self.assertFalse((preview / "slide-1.png").exists())
        conflict = preview / "slide-2.png"
        conflict.mkdir()
        self.fake(self.converter, image + "\n" + image.replace("-1.png", "-2.png"))
        self.assertFalse(self.build("--preview-png")["ok"])
        self.assertEqual(old.read_bytes(), b"previous")
        self.assertFalse((preview / "slide-1.png").exists())
        conflict.rmdir()
        self.fake(self.converter, image)
        self.assertTrue(self.build("--preview-png")["ok"])
        self.assertEqual((preview / "slide-1.png").read_bytes(), signature)
        self.assertEqual(notes.read_bytes(), b"notes")
        self.assertFalse(old.exists())

    def test_xref_stream_pdf(self):
        body = valid_pdf().split(b"xref\n", 1)[0].replace(b"%PDF-1.4", b"%PDF-1.5")
        offset = len(body)
        entries = b"\0\0\0\xff\xff"
        for location in [body.index(f"{i} 0 obj".encode()) for i in range(1, 4)] + [offset]:
            entries += b"\1" + location.to_bytes(2, "big") + b"\0\0"
        pdf = (
            body
            + b"4 0 obj\n<< /Type /XRef /Size 5 /Root 1 0 R /W [1 2 2] /Length 25 >>\nstream\n"
            + entries
            + f"\nendstream\nendobj\nstartxref\n{offset}\n%%EOF\n".encode()
        )
        self.fake(self.compiler, f"open('main.pdf','wb').write({pdf!r})")
        self.assertTrue(self.build()["ok"])

    @unittest.skipUnless(hasattr(signal, "pthread_sigmask"), "requires POSIX signal masking")
    def test_sigterm_during_preview_publication(self):
        stage = self.deck / "stage"
        stage.mkdir()
        for number in range(1, 4):
            (self.deck / f"slide-{number}.png").write_bytes(b"old")
        for number in range(1, 3):
            (stage / f"slide-{number}.png").write_bytes(b"new")
        script = """
import os, runpy, signal, sys
from pathlib import Path
module = runpy.run_path(sys.argv[1])
stage = Path(sys.argv[2])
replace = Path.replace
def interrupt(source, dest):
    if source.name == 'slide-1.png':
        assert dest.read_bytes() == b'old'
        os.kill(os.getpid(), signal.SIGTERM)
    return replace(source, dest)
Path.replace = interrupt
module['publish_previews'](sorted(stage.glob('*.png')), stage.parent)
"""
        result = subprocess.run(
            [sys.executable, "-c", script, str(SKILL / "scripts/shtu_slides.py"), str(stage)],
            check=False,
            timeout=10,
        )
        self.assertEqual(result.returncode, -signal.SIGTERM)
        self.assertEqual([p.read_bytes() for p in sorted(self.deck.glob("slide-*.png"))], [b"new", b"new"])

    def test_package_relationships(self):
        asset = SKILL / "assets/shtu-template.pptx"
        changed = self.deck / "test.pptx"
        with zipfile.ZipFile(asset) as source:
            parts = {name: source.read(name) for name in source.namelist()}
        rels = "_rels/.rels"
        for part, update, valid in [
            ("ppt/slides/slide1.xml", lambda data: None, False),
            (
                "ppt/presentation.xml",
                lambda data: data.replace(b"<p:sldId ", b"<p:unused "),
                False,
            ),
            (
                "ppt/presentation.xml",
                lambda data: data.replace(b'r:id="rId6"', b'r:id="missing"'),
                False,
            ),
            (
                rels,
                lambda data: data.replace(
                    b"</Relationships>",
                    b'<Relationship Id="outside" Type="link" Target="https://example.org" TargetMode="External"/></Relationships>',
                ),
                True,
            ),
        ]:
            with self.subTest(part=part, valid=valid):
                with zipfile.ZipFile(changed, "w") as archive:
                    for name, data in parts.items():
                        value = update(data) if name == part else data
                        if value is not None:
                            archive.writestr(name, value)
                self.assertEqual(self.cli("shtu_pptx.py", "audit", str(changed))["ok"], valid)
