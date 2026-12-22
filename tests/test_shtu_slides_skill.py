import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, Optional

if __package__:
    from .test_slides_regression import valid_pdf
else:
    from test_slides_regression import valid_pdf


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
        projected = "\n".join(line for line in tex_zh.splitlines() if not line.lstrip().startswith("%"))
        self.assertNotIn("在此填写", projected)
        self.assertNotIn("核心背景要点", projected)
        self.assertNotIn(r"\begin{equation}", projected)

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
        self.assertNotRegex(tex_en, r"[\u4e00-\u9fff]")
        self.assertNotIn("your-name@", tex_en)
        self.assertNotIn("&", tex_en)

        audit_en = run_py(SLIDES_SCRIPT, "audit", str(en_dir / "main.tex"), cwd=self.root)
        self.assertEqual(audit_en.returncode, 0, audit_en.stdout)

    def test_pptx_outline_keeps_authoring_prompts_and_demo_out_of_the_slides(self):
        deck = self.root / "outline.pptx"
        result = run_py(PPTX_SCRIPT, "init", str(deck), "--title", "A & B",
                        "--sections", "输入条件,输出差异", cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["slide_count"], 3)
        with zipfile.ZipFile(deck) as pkg:
            slides = [ET.fromstring(pkg.read(f"ppt/slides/slide{i}.xml")) for i in range(1, 4)]
            cover = [t.text for t in slides[0].iterfind(".//{*}t")]
            self.assertEqual(cover[:2], ["A & B", "ShanghaiTech University"])
            self.assertEqual(len(cover), 3)  # title, institute, date
            for slide, heading in zip(slides[1:], ["输入条件", "输出差异"]):
                self.assertEqual([t.text for t in slide.iterfind(".//{*}t")],
                                 ["输入条件", "输出差异", heading])
                self.assertIsNotNone(slide.find(".//{*}ph[@type='body']"))

    def test_example_rebuild_matches_asset_and_timeline_data(self):
        deck = self.root / "example.pptx"
        result = run_py(PPTX_SCRIPT, "example", str(deck), cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(deck) as pkg, zipfile.ZipFile(PPTX_ASSET) as asset:
            self.assertEqual(set(pkg.namelist()), set(asset.namelist()))
            for name in pkg.namelist():
                self.assertEqual(pkg.read(name), asset.read(name), name)
            slides = {n: ET.fromstring(pkg.read(f"ppt/slides/slide{n}.xml")) for n in range(1, 12)}
            self.assertEqual([n for n, root in slides.items() if root.find(".//{*}tbl") is not None], [5])
            expected = ["单核调度模型", "响应时间与周转时间", "调度策略", "作业执行时序",
                        "时间片长度与调度时延", "三种策略的时延对比", "参考文献", "感谢聆听", "时间片轮转算法"]
            for n, title in enumerate(expected, 3):
                self.assertEqual(slides[n].find(".//{*}ph[@type='title']/../../../{*}txBody//{*}t").text, title)
            figures = PPTX_ASSET.parent / "figures"
            traces = json.loads((figures / "schedules.json").read_text())
            pages = {3: ["model"], 4: ["metrics", "events"], 6: ["timeline"],
                     7: ["quantum"], 8: ["outcomes"]}
            for page, stems in pages.items():
                rels = ET.fromstring(pkg.read(f"ppt/slides/_rels/slide{page}.xml.rels"))
                targets = {rel.get("Id"): rel.get("Target") for rel in rels}
                pics = slides[page].findall(".//{*}pic")
                self.assertEqual(len(pics), len(stems))
                for stem, pic in zip(stems, pics):
                    for tag, suffix in [("blip", ".png"), ("svgBlip", ".svg")]:
                        rel_id = pic.find(f".//{{*}}{tag}").get(
                            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
                        path = targets[rel_id].replace("../", "ppt/")
                        self.assertEqual(pkg.read(path), (figures / (stem + suffix)).read_bytes())
                    svg = ET.fromstring(pkg.read(path))
                    self.assertIsNotNone(svg.find(".//{*}path"))
                    self.assertIsNone(svg.find(".//{*}image"))
                    if stem == "metrics":
                        continue
                    data = json.loads(svg.find(".//{*}description").text)
                    self.assertEqual(data.get("traces", data), traces)
                    if stem == "outcomes":
                        for policy, sequence in traces.items():
                            self.assertEqual(sorted(sequence), sorted("AAAAAABBC"))
                            response = sum(sequence.index(job) for job in "ABC") / 3
                            turnaround = sum(sequence.rindex(job) + 1 for job in "ABC") / 3
                            self.assertEqual(data["means"][policy], [response, turnaround])
                    if stem == "quantum":
                        self.assertEqual(data["means"]["1"], [1, 17/3])
                        self.assertEqual(data["means"]["5"], [4, 8])
                        self.assertEqual(data["means"]["6"], [14/3, 23/3])

    def test_toc_uses_supplied_topics_and_keeps_every_section(self):
        deck = self.root / "topics.pptx"
        args = ["init", str(deck), "--sections", "输入,输出", "--topic", "A & B"]
        self.assertNotEqual(run_py(PPTX_SCRIPT, *args, cwd=self.root).returncode, 0)
        self.assertFalse(deck.exists())
        result = run_py(PPTX_SCRIPT, *args, "--topic", "时间 · 大小", cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["slide_count"], 4)
        with zipfile.ZipFile(deck) as pkg:
            toc = ET.fromstring(pkg.read("ppt/slides/slide2.xml"))
            labels = [t.text.strip() for t in toc.findall(".//{*}t")]
            self.assertEqual(labels, ["目录", "■", "1.  输入", "▶", "A & B",
                                      "■", "2.  输出", "▶", "时间 · 大小"])

    def test_citations_link_to_numbered_references_and_callouts_are_selective(self):
        with zipfile.ZipFile(PPTX_ASSET) as pkg:
            def slide(n):
                return ET.fromstring(pkg.read(f"ppt/slides/slide{n}.xml"))

            columns = slide(9).findall(".//{*}sp")
            references = [[t.text for t in sp.findall(".//{*}t") if t.text.startswith("[")]
                          for sp in columns]
            self.assertEqual([[t[:3] for t in col] for col in references if col],
                             [["[1]", "[2]", "[3]", "[4]"]])
            cited = set()
            for page in (4, 5, 11):
                rels = ET.fromstring(pkg.read(f"ppt/slides/_rels/slide{page}.xml.rels"))
                targets = {r.get("Id"): r.get("Target") for r in rels}
                for run in slide(page).findall(".//{*}r"):
                    if run.find("{*}rPr").get("baseline") != "30000":
                        continue
                    link = run.find(".//{*}hlinkClick")
                    rid = link.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                    self.assertEqual(targets[rid], "slide9.xml")
                    cited.update(run.find("{*}t").text.strip(" []").split(","))
            self.assertEqual(cited, {"1", "2", "3", "4"})
            for page in (6, 7):
                colors = {node.get("val") for node in slide(page).findall(".//{*}srgbClr")}
                self.assertTrue({"CBD5E1", "FDF2F2", "D8A0A2"} <= colors)
            self.assertNotIn(b"FDF2F2", pkg.read("ppt/slides/slide3.xml"))

    def test_reference_layout_fits_dense_and_overlong_bibliographies(self):
        from runpy import run_path

        references = run_path(str(PPTX_SCRIPT))["_references"]
        dense = ["Scheduling in modern operating systems"] * 24
        pages = references(dense)
        self.assertEqual([layout for layout, _ in pages], [5])
        self.assertLess(pages[0][1].index("[12]"), pages[0][1].index("References 2"))
        self.assertGreater(pages[0][1].index("[13]"), pages[0][1].index("References 2"))

        pages = references(dense * 3)
        self.assertGreater(len(pages), 1)
        self.assertIn("[72]", pages[-1][1])

        pages = references(["计算机系统的进程调度" * 200])
        self.assertGreater(len(pages), 1)
        self.assertTrue(all(layout == 4 for layout, _ in pages))
        self.assertEqual(sum(content.count("[1]") for _, content in pages), 1)

    def test_authoring_guide_builds_native_content_and_vector_figures(self):
        skill = PPTX_SCRIPT.parents[1]
        docs = (skill / "references/authoring.md").read_text(encoding="utf-8")
        script = self.root / "guide.py"
        example = docs.split("```python\n", 1)[1].split("```", 1)[0]
        script.write_text(example.replace('Path("skills/shtu-slides")', f"Path({str(skill)!r})"))
        result = run_py(script, cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(self.root / "talk.pptx") as pkg:
            def slide(n):
                return ET.fromstring(pkg.read(f"ppt/slides/slide{n}.xml"))
            self.assertEqual(len(slide(2).findall(".//{*}pic")), 0)
            self.assertIn("作业与队列", "".join(slide(3).itertext()))
            for n, area in [(3, (457200, 1143000, 6858000, 5090000)),
                            (4, (457200, 1600000, 11277600, 3650000))]:
                pic = slide(n).find(".//{*}pic")
                self.assertIsNotNone(pic.find(".//{*}svgBlip"))
                off = pic.find(".//{*}xfrm/{*}off")
                ext = pic.find(".//{*}xfrm/{*}ext")
                for axis, origin, size in zip(("x", "y"), area[:2], area[2:]):
                    left, width = int(off.get(axis)), int(ext.get("c" + axis))
                    self.assertGreaterEqual(left, origin)
                    self.assertLessEqual(left + width, origin + size + 1)
                    self.assertAlmostEqual(left + width / 2, origin + size / 2, delta=1)
            self.assertEqual(len(slide(5).findall(".//{*}tbl/{*}tr")), 4)

    def test_authored_pages_after_paged_outline_and_failed_rebuild(self):
        import runpy
        api = runpy.run_path(str(PPTX_SCRIPT))
        deck = self.root / "draft.pptx"
        create, page, figure = (api[k] for k in ("create_shtu_pptx", "Page", "Figure"))
        art = PPTX_ASSET.parent / "figures"
        plot = figure(art / "timeline.png", "Trajectory", art / "timeline.svg")
        headings = list("abcdef")
        create(deck, sections=headings, topics=headings, pages=[page("Time", 5, 8, (plot,))])
        original = deck.read_bytes()
        with zipfile.ZipFile(deck) as pkg:
            self.assertNotIn(b"Trajectory", pkg.read("ppt/slides/slide3.xml"))
            self.assertIn(b"Trajectory", pkg.read("ppt/slides/slide4.xml"))
        for item in [page("Blank", 0), page("Wrong chapter", 8, 3), page("Too many", 0, 4, ("A", "B")),
                     page("Mismatch", 0, 8, (plot._replace(svg=art / "model.svg"),)),
                     page("Bad XML", 0, content_xml="<p:sp>")]:
            with self.subTest(item=item.title), self.assertRaises(ValueError):
                create(deck, sections=headings, pages=[item])
            self.assertEqual(deck.read_bytes(), original)
        for rows in [[["A"]], [["A", "B"]] * 22]:
            with self.assertRaises(ValueError):
                api["comparison_table"](["X", "Y"], rows, [1, 1])

    def test_no_template_or_images_needed_for_authored_citations(self):
        import runpy
        standalone = self.root / "scripts" / PPTX_SCRIPT.name
        standalone.parent.mkdir()
        standalone.write_bytes(PPTX_SCRIPT.read_bytes())
        api = runpy.run_path(str(standalone))
        deck = self.root / "observations.pptx"
        page = api["Page"]
        create = api["create_shtu_pptx"]
        pages = [
            page("样本", 0, 6, content_xml=api["figure_notes"]("原始观测", [
                ("地点", "A & B[@field]。"), ("数据", "版本二[@data]。")])),
            page("分层", 1, 4, ("同一批记录[@field]。",)),
        ]
        sources = {"data": "数据集", "field": "原始论文", "unused": "未引用"}
        result = create(deck, sections=["数据", "分层"], topics=["地点", "组别"],
                        pages=pages, references=sources)
        self.assertEqual(result["slide_count"], 5)
        report = api["audit_pptx_file"](deck)
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["superscript_citation_count"], 3)
        with zipfile.ZipFile(deck) as pkg:
            def labels(n):
                return [a.text.strip() for a in ET.fromstring(pkg.read(f"ppt/slides/slide{n}.xml"))
                        .iterfind(".//{*}t") if a.text]
            self.assertEqual(labels(1), ["学术汇报", "ShanghaiTech University"])
            self.assertIn("A & B", labels(3))
            self.assertIn("[1]", labels(4))
            self.assertEqual(labels(5), ["参考文献", "[1]  原始论文", "[2]  数据集"])
        before = deck.read_bytes()
        with self.assertRaisesRegex(ValueError, "field"):
            create(deck, pages=pages, references={"data": "数据集"})
        self.assertEqual(deck.read_bytes(), before)

    def test_reference_pagination_preserves_figure_positions_and_link_targets(self):
        import runpy
        api = runpy.run_path(str(PPTX_SCRIPT))
        page, figure = api["Page"], api["Figure"]
        deck = self.root / "paged-cites.pptx"
        plot = figure(PPTX_ASSET.parent / "figures" / "model.png", "TestFigure")
        sources = {f"p{i}": f"Study {i}. " + "测量与验证" * 15 for i in range(30)}
        pages = [page("图件", 0, 6, (plot, "依据[@p0]"))]
        pages.extend(page(f"报告 {i}", 0, 4, (f"数据[@p{i}]",)) for i in range(1, 30))
        api["create_shtu_pptx"](deck, sections=list("ABCDEF"), topics=list("abcdef"),
                                pages=pages, references=sources)
        audit = api["audit_pptx_file"](deck)
        self.assertEqual(audit["warnings"], [])
        self.assertGreater(audit["slide_count"], 34)
        with zipfile.ZipFile(deck) as pkg:
            parts = {name: pkg.read(name) for name in pkg.namelist()}
        self.assertIn(b"TestFigure", parts["ppt/slides/slide4.xml"])
        self.assertIn(b"slide34.xml", parts["ppt/slides/_rels/slide4.xml.rels"])
        self.assertNotIn(b"slide34.xml", parts["ppt/slides/_rels/slide33.xml.rels"])
        for part, original, replacement, code in [
            ("ppt/slides/slide4.xml", b"[1]", b"[999]", "MISSING_REFERENCE"),
            ("ppt/slides/slide4.xml", b'r:id="ref1"', b'r:id="lost"', "CITATION_NO_JUMP"),
            ("ppt/slides/_rels/slide4.xml.rels", b"slide34.xml", b"slide5.xml", "CITATION_WRONG_PAGE"),
        ]:
            with self.subTest(code=code):
                with zipfile.ZipFile(deck, "w") as pkg:
                    for name, data in parts.items():
                        pkg.writestr(name, data.replace(original, replacement) if name == part else data)
                self.assertIn(code, [w["code"] for w in api["audit_pptx_file"](deck)["warnings"]])

    def test_figures_follow_presentation_order_and_actual_canvas(self):
        deck = self.root / "reordered.pptx"
        with zipfile.ZipFile(PPTX_ASSET) as source:
            parts = {name: source.read(name) for name in source.namelist()}

        def save():
            with zipfile.ZipFile(deck, "w") as pkg:
                for name, body in parts.items():
                    pkg.writestr(name, body)

        pres = "ppt/presentation.xml"
        parts[pres] = (parts[pres].replace(b'r:id="rId6"', b'r:id="swap"')
                       .replace(b'r:id="rId7"', b'r:id="rId6"')
                       .replace(b'r:id="swap"', b'r:id="rId7"')
                       .replace(b'cx="12192000"', b'cx="10800000"'))
        save()
        png = PPTX_ASSET.parent / "figures" / "model.png"
        args = ("embed-png", str(deck), "--slide", "1", "--png", str(png), "--name", "NewFigure")
        original = deck.read_bytes()
        for option, value in [("--width-cm", "31"), ("--height-cm", "0"), ("--y-cm", "18"),
                              ("--x-cm", "-0.1"), ("--slide", "0")]:
            self.assertNotEqual(run_py(PPTX_SCRIPT, *args, option, value, cwd=self.root).returncode, 0)
            self.assertEqual(deck.read_bytes(), original)
        result = run_py(PPTX_SCRIPT, *args, "--width-cm", "10", cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(json.loads(result.stdout)["position_emu"]["x"], 3600000)
        with zipfile.ZipFile(deck) as source:
            parts = {name: source.read(name) for name in source.namelist()}
        slide = "ppt/slides/slide2.xml"
        self.assertNotIn(b"NewFigure", parts["ppt/slides/slide1.xml"])
        self.assertIn(b"NewFigure", parts[slide])
        parts[slide] = parts[slide].replace(b'x="3600000"', b'x="-360000"')
        save()
        result = run_py(PPTX_SCRIPT, "audit", str(deck), cwd=self.root)
        self.assertTrue(any(w["code"] == "PICTURE_OUTSIDE_SLIDE" and "Slide 1:" in w["message"]
                            and "NewFigure" in w["message"] for w in json.loads(result.stdout)["warnings"]))

    def test_mismatched_vector_does_not_replace_pptx(self):
        deck = self.root / "demo.pptx"
        deck.write_bytes(PPTX_ASSET.read_bytes())
        figures = PPTX_ASSET.parent / "figures"
        result = run_py(PPTX_SCRIPT, "embed-png", str(deck), "--slide", "3",
                        "--svg", str(figures / "metrics.svg"),
                        "--png", str(figures / "timeline.png"), cwd=self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("aspect ratios differ", result.stdout)
        self.assertEqual(PPTX_ASSET.read_bytes(), deck.read_bytes())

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
            "out = Path(next(a.split('=', 1)[1] for a in sys.argv if a.startswith('-output-directory=')))\n"
            f"(out / tex.with_suffix('.pdf').name).write_bytes({valid_pdf()!r})\n",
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
