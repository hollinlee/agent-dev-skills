import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, Optional


REPO_ROOT = Path(__file__).resolve().parent.parent
SLIDES_SCRIPT = REPO_ROOT / "skills" / "shtu-slides" / "scripts" / "shtu_slides.py"
PPTX_SCRIPT = REPO_ROOT / "skills" / "shtu-slides" / "scripts" / "shtu_pptx.py"
PPTX_ASSET = REPO_ROOT / "skills" / "shtu-slides" / "assets" / "shtu-template.pptx"


def run_py(
    script: Path,
    *args: str,
    cwd: Path,
    env: Optional[Dict[str, str]] = None,
) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        env=merged_env,
        capture_output=True,
        text=True,
        check=False,
    )


class ShtuSlidesSkillTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_init_scaffolds_zh_169_and_en_43_decks_that_pass_audit(self) -> None:
        zh_dir = self.root / "deck-zh"
        res_zh = run_py(
            SLIDES_SCRIPT,
            "init",
            str(zh_dir),
            "--title",
            "多智能体系统安全研究",
            "--short-title",
            "MAS 安全研究",
            "--subtitle",
            "组会进展汇报",
            "--author",
            "Hollin",
            "--email",
            "hollin@shanghaitech.edu.cn",
            cwd=self.root,
        )
        self.assertEqual(res_zh.returncode, 0, res_zh.stderr or res_zh.stdout)
        init_zh = json.loads(res_zh.stdout)
        self.assertTrue(init_zh["ok"])
        self.assertTrue((zh_dir / "shanghaitech.sty").is_file())
        self.assertTrue((zh_dir / "img" / "logo.png").is_file())
        self.assertTrue((zh_dir / "Makefile").is_file())
        self.assertTrue((zh_dir / ".gitignore").is_file())

        tex_zh = (zh_dir / "main.tex").read_text(encoding="utf-8")
        self.assertIn(r"\documentclass[aspectratio=169]{beamer}", tex_zh)
        self.assertIn(r"\usepackage[UTF8]{ctex}", tex_zh)
        self.assertIn(r"\setTitle[MAS 安全研究]{多智能体系统安全研究}", tex_zh)
        self.assertIn(r"\setInstituteName{ShanghaiTech University}", tex_zh)

        sty_text = (zh_dir / "shanghaitech.sty").read_text(encoding="utf-8")
        self.assertIn("linkcolor=.", sty_text)
        self.assertNotIn("linkcolor=shanghaitech", sty_text)
        self.assertIn("shadow=false", sty_text)
        self.assertIn(r"\shtucontentlogofalse", sty_text)
        self.assertIn(r"\def\shtu@thankyou@opt#1[#2]", sty_text)

        audit_zh = run_py(SLIDES_SCRIPT, "audit", str(zh_dir / "main.tex"), cwd=self.root)
        self.assertEqual(audit_zh.returncode, 0, audit_zh.stdout)
        audit_zh_json = json.loads(audit_zh.stdout)
        self.assertTrue(audit_zh_json["ok"])
        self.assertEqual(audit_zh_json["error_count"], 0)
        self.assertEqual(audit_zh_json["warning_count"], 0)

        # English 4:3 deck should omit ctex and use aspectratio=43
        en_dir = self.root / "deck-en"
        res_en = run_py(
            SLIDES_SCRIPT,
            "init",
            str(en_dir),
            "--title",
            "Efficient Systems for AI",
            "--author",
            "Hollin",
            "--aspect",
            "43",
            "--lang",
            "en",
            cwd=self.root,
        )
        self.assertEqual(res_en.returncode, 0, res_en.stderr or res_en.stdout)
        tex_en = (en_dir / "main.tex").read_text(encoding="utf-8")
        self.assertIn(r"\documentclass[aspectratio=43]{beamer}", tex_en)
        self.assertNotIn("ctex", tex_en)

        audit_en = run_py(SLIDES_SCRIPT, "audit", str(en_dir / "main.tex"), cwd=self.root)
        self.assertEqual(audit_en.returncode, 0, audit_en.stdout)

    def test_audit_catches_missing_fragile_missing_image_unclosed_frame_and_warnings(self) -> None:
        deck = self.root / "broken-deck"
        run_py(SLIDES_SCRIPT, "init", str(deck), "--title", "Broken Deck", cwd=self.root)
        # Create a 16-bit PNG header (IHDR byte 24 = 16) + companion SVG with relative width="100%"
        png_16bit_header = (
            b"\x89PNG\r\n\x1a\n"
            + b"\x00\x00\x00\x0d"
            + b"IHDR"
            + b"\x00\x00\x00\x10"
            + b"\x00\x00\x00\x10"
            + b"\x10\x02\x00\x00\x00"
        )
        (deck / "img" / "fig1.png").write_bytes(png_16bit_header)
        (deck / "img" / "fig1.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%"></svg>', encoding="utf-8")

        dense_text = "这是一段非常冗长且未精简的学术背景介绍文字。" * 25
        bad_tex = deck / "main.tex"
        bad_tex.write_text(
            "\n".join(
                [
                    r"\documentclass[aspectratio=169]{beamer}",
                    r"\usepackage[UTF8]{ctexcap}",
                    r"\usepackage{shanghaitech}",
                    r"\hypersetup{linkcolor=shanghaitech}",
                    r"\begin{document}",
                    r"\begin{frame}{Code Without Fragile}",
                    r"\begin{lstlisting}",
                    r"print('hi')",
                    r"\end{lstlisting}",
                    r"\includegraphics{img/does-not-exist.png}",
                    r"\includegraphics{img/fig1.png}",
                    r"\end{frame}",
                    r"\begin{frame}{Overcrowded And Two Blocks}{Unnecessary Subtitle}",
                    r"TODO: replace this later",
                    r"\begin{block}{Box 1}",
                    dense_text,
                    r"\end{block}",
                    r"\begin{alertblock}{Box 2}",
                    r"\begin{itemize}",
                    *[f"\\item Bullet {i}" for i in range(1, 8)],
                    r"\end{itemize}",
                    r"\end{alertblock}",
                    r"\end{frame}",
                    r"\begin{frame}{Unclosed}",
                    r"Oops",
                    r"\end{document}",
                ]
            ),
            encoding="utf-8",
        )
        # Simulate an outdated shanghaitech.sty with the buggy thank-you macro
        sty_broken = deck / "shanghaitech.sty"
        sty_broken.write_text(
            sty_broken.read_text(encoding="utf-8") + "\n\\@ifnextchar[{\\shtu@thankyou{#1}}{}\n",
            encoding="utf-8",
        )

        res = run_py(SLIDES_SCRIPT, "audit", str(bad_tex), cwd=self.root)
        self.assertEqual(res.returncode, 1)
        report = json.loads(res.stdout)
        self.assertFalse(report["ok"])
        err_codes = {e["code"] for e in report["errors"]}
        warn_codes = {w["code"] for w in report["warnings"]}
        self.assertIn("UNSAFE_LINKCOLOR", err_codes)
        self.assertIn("OUTDATED_THANKYOU_MACRO", err_codes)
        self.assertIn("PNG_16BIT_XDVIPDFMX", err_codes)
        self.assertIn("MISSING_FRAGILE_OPTION", err_codes)
        self.assertIn("MISSING_IMAGE", err_codes)
        self.assertIn("UNCLOSED_FRAME", err_codes)
        self.assertIn("DEPRECATED_CTEXCAP", warn_codes)
        self.assertIn("PLACEHOLDER_TEXT", warn_codes)
        self.assertIn("OVERCROWDED_FRAME", warn_codes)
        self.assertIn("TOO_MANY_BLOCKS", warn_codes)
        self.assertIn("DENSE_FRAME_TEXT", warn_codes)
        self.assertIn("SVG_RELATIVE_SIZE", warn_codes)
        self.assertIn("FRAME_SUBTITLE_USED", warn_codes)

    def test_build_succeeds_with_mock_xelatex_and_handles_missing_tex_gracefully(self) -> None:
        deck = self.root / "build-deck"
        run_py(SLIDES_SCRIPT, "init", str(deck), "--title", "Build Test", cwd=self.root)

        # Mock xelatex script that writes main.pdf
        mock_tex = self.root / "mock-xelatex"
        mock_tex.write_text(
            "#!/usr/bin/env python3\n"
            "import sys\n"
            "from pathlib import Path\n"
            "tex = Path(sys.argv[-1])\n"
            "tex.with_suffix('.pdf').write_bytes(b'%PDF-1.4 mock')\n",
            encoding="utf-8",
        )
        mock_tex.chmod(mock_tex.stat().st_mode | stat.S_IEXEC)

        ok_res = run_py(
            SLIDES_SCRIPT,
            "build",
            str(deck / "main.tex"),
            cwd=self.root,
            env={"SHTU_TEX_BIN": str(mock_tex)},
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stdout)
        ok_json = json.loads(ok_res.stdout)
        self.assertTrue(ok_json["ok"])
        self.assertTrue(Path(ok_json["pdf_file"]).is_file())

        # When PATH has no TeX binary, return exit code 2 with Overleaf hint
        no_tex_res = run_py(
            SLIDES_SCRIPT,
            "build",
            str(deck / "main.tex"),
            cwd=self.root,
            env={"PATH": "", "SHTU_TEX_BIN": ""},
        )
        self.assertEqual(no_tex_res.returncode, 2)
        no_tex_json = json.loads(no_tex_res.stdout)
        self.assertFalse(no_tex_json["ok"])
        self.assertIn("Overleaf", no_tex_json["overleaf_hint"])

    def test_pptx_master_init_and_audit(self) -> None:
        # Built-in asset template must pass OOXML + Slide Master audit cleanly
        asset_audit = run_py(PPTX_SCRIPT, "audit", str(PPTX_ASSET), cwd=self.root)
        self.assertEqual(asset_audit.returncode, 0, asset_audit.stdout)
        asset_json = json.loads(asset_audit.stdout)
        self.assertTrue(asset_json["ok"])
        self.assertEqual(asset_json["layout_count"], 10)
        self.assertEqual(asset_json["slide_count"], 11)
        self.assertGreaterEqual(asset_json["internal_hyperlink_count"], 5)
        self.assertGreaterEqual(asset_json["superscript_citation_count"], 4)

        # Custom generation with user metadata and 3 sections
        custom_pptx = self.root / "custom-deck.pptx"
        gen = run_py(
            PPTX_SCRIPT,
            "init",
            str(custom_pptx),
            "--title",
            "OrbitRecover 容错推理",
            "--short-title",
            "OrbitRecover",
            "--author",
            "Hollin",
            "--sections",
            "背景,方法,实验",
            cwd=self.root,
        )
        self.assertEqual(gen.returncode, 0, gen.stderr or gen.stdout)
        gen_json = json.loads(gen.stdout)
        self.assertTrue(gen_json["ok"])
        self.assertEqual(gen_json["sections"], ["背景", "方法", "实验"])
        self.assertTrue(custom_pptx.is_file())

        audit_res = run_py(PPTX_SCRIPT, "audit", str(custom_pptx), cwd=self.root)
        self.assertEqual(audit_res.returncode, 0, audit_res.stdout)
        audit_json = json.loads(audit_res.stdout)
        self.assertTrue(audit_json["ok"])
        self.assertEqual(audit_json["error_count"], 0)
        self.assertEqual(audit_json["warning_count"], 0)

        # Invalid file should fail audit with INVALID_ZIP
        bad_file = self.root / "not-a-pptx.pptx"
        bad_file.write_text("not a zip", encoding="utf-8")
        bad_res = run_py(PPTX_SCRIPT, "audit", str(bad_file), cwd=self.root)
        self.assertEqual(bad_res.returncode, 1)
        self.assertEqual(json.loads(bad_res.stdout)["errors"][0]["code"], "INVALID_ZIP")

        # embed-png should preserve exact aspect ratio (400x100 => 4:1) and pass audit
        eq_png = self.root / "eq_sample.png"
        eq_png.write_bytes(
            b"\x89PNG\r\n\x1a\n"
            + b"\x00\x00\x00\x0d"
            + b"IHDR"
            + (400).to_bytes(4, "big")
            + (100).to_bytes(4, "big")
            + b"\x08\x06\x00\x00\x00"
        )
        embed_res = run_py(
            PPTX_SCRIPT,
            "embed-png",
            str(custom_pptx),
            "--slide",
            "4",
            "--png",
            str(eq_png),
            "--y-cm",
            "10.0",
            "--height-cm",
            "2.0",
            cwd=self.root,
        )
        self.assertEqual(embed_res.returncode, 0, embed_res.stdout)
        embed_json = json.loads(embed_res.stdout)
        self.assertTrue(embed_json["ok"])
        self.assertEqual(embed_json["png_pixels"], [400, 100])
        self.assertEqual(embed_json["position_emu"]["cy"], 720000)
        self.assertEqual(embed_json["position_emu"]["cx"], 2880000)

        post_embed_audit = run_py(PPTX_SCRIPT, "audit", str(custom_pptx), cwd=self.root)
        self.assertEqual(post_embed_audit.returncode, 0, post_embed_audit.stdout)

        # Injecting <a14:m> OMML into a slide must be blocked by audit (WPS blank-formula bug)
        import zipfile

        omml_pptx = self.root / "omml-broken.pptx"
        with zipfile.ZipFile(custom_pptx, "r") as zin, zipfile.ZipFile(omml_pptx, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "ppt/slides/slide4.xml":
                    txt = data.decode("utf-8").replace(
                        "</p:spTree>",
                        '<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
                        '<mc:Choice Requires="a14"><a14:m xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main"/></mc:Choice>'
                        "</mc:AlternateContent></p:spTree>",
                    )
                    data = txt.encode("utf-8")
                zout.writestr(item, data)

        omml_audit = run_py(PPTX_SCRIPT, "audit", str(omml_pptx), cwd=self.root)
        self.assertEqual(omml_audit.returncode, 1)
        omml_codes = {e["code"] for e in json.loads(omml_audit.stdout)["errors"]}
        self.assertIn("OMML_A14_UNSUPPORTED_IN_WPS", omml_codes)


if __name__ == "__main__":
    unittest.main()
