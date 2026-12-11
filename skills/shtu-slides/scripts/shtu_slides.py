#!/usr/bin/env python3
"""ShanghaiTech University Beamer slides scaffold, static auditor, and build helper.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"

GITIGNORE_CONTENT = """# LaTeX build artifacts
*.aux
*.log
*.toc
*.nav
*.snm
*.out
*.vrb
*.fls
*.fdb_latexmk
*.synctex.gz
*.bbl
*.blg
*.dvi
*.ps
*.idx
*.ilg
*.ind
"""

PLACEHOLDER_PATTERNS = [
    (re.compile(r"\b(TODO|TBD|FIXME)\b"), "Leftover TODO/TBD placeholder text"),
    (re.compile(r"Lorem\s+ipsum", re.IGNORECASE), "Leftover Lorem ipsum placeholder text"),
    (re.compile(r"your-name@shanghaitech\.edu\.cn", re.IGNORECASE), "Default placeholder email still present"),
]

FRAGILE_REQUIRED_ENVS = ("lstlisting", "verbatim", "minted", "Verbatim")
IMAGE_EXTS = ("", ".png", ".pdf", ".jpg", ".jpeg", ".eps")


def _strip_tex_comment(line: str) -> str:
    """Remove unescaped LaTeX comments starting with `%`."""
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "%":
            return line[:idx]
    return line


def _escape_tex_basic(text: str) -> str:
    """Light escaping for CLI metadata strings without mangling intentional LaTeX commands."""
    return text.replace("&", r"\&").replace("%", r"\%").replace("#", r"\#")


def _render_main_tex(
    *,
    title: str,
    short_title: str,
    subtitle: str,
    author: str,
    email: str,
    institute: str,
    date_str: str,
    aspect: str,
    lang: str,
) -> str:
    aspect_opt = f"[aspectratio={aspect}]" if aspect else ""
    ctex_line = "\\usepackage[UTF8]{ctex}\n" if lang == "zh" else ""
    toc_title = "目录" if lang == "zh" else "Overview"
    s1_title = "研究背景与动机" if lang == "zh" else "Background & Motivation"
    s1_frame = "问题定义" if lang == "zh" else "Problem Statement"
    s1_sub = "为什么这个问题值得关注" if lang == "zh" else "Why this problem matters"
    s2_title = "核心方法与实验" if lang == "zh" else "Method & Evaluation"
    s2_frame = "方法概览" if lang == "zh" else "Proposed Approach"
    s3_title = "总结与展望" if lang == "zh" else "Conclusion"
    s3_frame = "主要结论" if lang == "zh" else "Key Takeaways"
    thanks_cmd = (
        r"\makeThankYouPage[感谢聆听][欢迎各位老师同学批评指正]"
        if lang == "zh"
        else r"\makeThankYouPage[Thank You!][Questions \& Discussion]"
    )
    subtitle_line = f"\\setSubtitle{{{subtitle}}}\n" if subtitle else ""
    date_line = f"\\setDate{{{date_str}}}\n" if date_str else ""

    return (
        f"\\documentclass{aspect_opt}{{beamer}}\n"
        f"{ctex_line}"
        f"\\usepackage{{shanghaitech}}\n\n"
        f"\\setTitle[{short_title}]{{{title}}}\n"
        f"{subtitle_line}"
        f"\\setAuthorName{{{author}}}\n"
        f"\\setAuthorEmail{{{email}}}\n"
        f"\\setInstituteName{{{institute}}}\n"
        f"{date_line}\n"
        f"\\begin{{document}}\n\n"
        f"\\makeTitlePage[{toc_title}]\n\n"
        f"\\section{{{s1_title}}}\n\n"
        f"\\begin{{frame}}{{{s1_frame}}}{{{s1_sub}}}\n"
        f"  \\begin{{itemize}}\n"
        f"    \\item 核心背景要点一\n"
        f"    \\item 核心背景要点二\n"
        f"      \\begin{{itemize}}\n"
        f"        \\item 补充支撑事实或指标\n"
        f"      \\end{{itemize}}\n"
        f"    \\item 本次汇报要解决的关键挑战\n"
        f"  \\end{{itemize}}\n"
        f"\\end{{frame}}\n\n"
        f"\\section{{{s2_title}}}\n\n"
        f"\\begin{{frame}}{{{s2_frame}}}\n"
        f"  \\begin{{block}}{{核心公式 / 关键结论}}\n"
        f"    在此填写核心定义、定理或方法论摘要。\n"
        f"    \\begin{{equation}}\n"
        f"      \\mathcal{{L}}(\\theta) = \\frac{{1}}{{N}} \\sum_{{i=1}}^{{N}} \\ell\\bigl(f_\\theta(x_i), y_i\\bigr)\n"
        f"    \\end{{equation}}\n"
        f"  \\end{{block}}\n"
        f"\\end{{frame}}\n\n"
        f"\\section{{{s3_title}}}\n\n"
        f"\\begin{{frame}}{{{s3_frame}}}\n"
        f"  \\begin{{itemize}}\n"
        f"    \\item 结论一：一句话概括最核心的成果\n"
        f"    \\item 结论二：量化收益或关键实验发现\n"
        f"    \\item 下一步工作：明确后续演进方向\n"
        f"  \\end{{itemize}}\n"
        f"\\end{{frame}}\n\n"
        f"{thanks_cmd}\n\n"
        f"\\end{{document}}\n"
    )


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    target.mkdir(parents=True, exist_ok=True)
    img_dir = target / "img"
    img_dir.mkdir(parents=True, exist_ok=True)

    created: List[str] = []
    skipped: List[str] = []

    def copy_asset(src: Path, dst: Path) -> None:
        if dst.exists() and not args.force:
            skipped.append(str(dst.relative_to(target)))
            return
        shutil.copy2(src, dst)
        created.append(str(dst.relative_to(target)))

    copy_asset(ASSETS_DIR / "shanghaitech.sty", target / "shanghaitech.sty")
    copy_asset(ASSETS_DIR / "img" / "logo.png", img_dir / "logo.png")
    copy_asset(ASSETS_DIR / "Makefile", target / "Makefile")

    gitignore_path = target / ".gitignore"
    if not gitignore_path.exists() or args.force:
        gitignore_path.write_text(GITIGNORE_CONTENT, encoding="utf-8")
        created.append(".gitignore")
    else:
        skipped.append(".gitignore")

    main_tex_path = target / "main.tex"
    if not main_tex_path.exists() or args.force:
        title = _escape_tex_basic(args.title)
        short_title = _escape_tex_basic(args.short_title or args.title)
        subtitle = _escape_tex_basic(args.subtitle) if args.subtitle else ""
        author = _escape_tex_basic(args.author)
        email = args.email.strip()
        institute = _escape_tex_basic(args.institute)
        date_str = _escape_tex_basic(args.date) if args.date else ""

        tex = _render_main_tex(
            title=title,
            short_title=short_title,
            subtitle=subtitle,
            author=author,
            email=email,
            institute=institute,
            date_str=date_str,
            aspect=args.aspect,
            lang=args.lang,
        )
        main_tex_path.write_text(tex, encoding="utf-8")
        created.append("main.tex")
    else:
        skipped.append("main.tex")

    result = {
        "ok": True,
        "target_dir": str(target),
        "aspect": args.aspect,
        "lang": args.lang,
        "created": created,
        "skipped": skipped,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _resolve_image_path(base_dir: Path, raw_ref: str) -> Optional[Path]:
    ref = raw_ref.strip()
    if not ref:
        return None
    for ext in IMAGE_EXTS:
        candidate = (base_dir / f"{ref}{ext}").resolve()
        if candidate.is_file():
            return candidate
    return None


def audit_tex_file(tex_path: Path, max_items_per_frame: int = 8) -> Dict[str, Any]:
    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    if not tex_path.is_file():
        return {
            "ok": False,
            "file": str(tex_path),
            "error_count": 1,
            "warning_count": 0,
            "frame_count": 0,
            "errors": [{"code": "FILE_NOT_FOUND", "line": 0, "message": f"TeX file not found: {tex_path}"}],
            "warnings": [],
        }

    base_dir = tex_path.parent
    raw_lines = tex_path.read_text(encoding="utf-8").splitlines()
    clean_lines = [_strip_tex_comment(ln) for ln in raw_lines]
    full_clean = "\n".join(clean_lines)

    # 1. Theme & asset presence
    uses_shtu = bool(re.search(r"\\usepackage(?:\[[^\]]*\])?\{shanghaitech\}", full_clean))
    if uses_shtu and not (base_dir / "shanghaitech.sty").is_file():
        errors.append(
            {
                "code": "MISSING_THEME_STY",
                "line": 1,
                "message": "Document uses `shanghaitech` package, but `shanghaitech.sty` was not found next to the .tex file.",
            }
        )

    logo_match = re.search(r"\\setLogoPath\{([^}]+)\}", full_clean)
    logo_rel = logo_match.group(1).strip() if logo_match else "img/logo.png"
    if uses_shtu and not (base_dir / logo_rel).is_file():
        warnings.append(
            {
                "code": "MISSING_LOGO",
                "line": 1,
                "message": f"Expected SHTU logo `{logo_rel}` was not found relative to `{base_dir}`.",
            }
        )

    # 2. Deprecated ctexcap check
    for idx, line in enumerate(clean_lines, start=1):
        if re.search(r"\\usepackage(?:\[[^\]]*\])?\{ctexcap\}", line):
            warnings.append(
                {
                    "code": "DEPRECATED_CTEXCAP",
                    "line": idx,
                    "message": "`ctexcap` is deprecated in modern TeX Live / Overleaf; use `\\usepackage[UTF8]{ctex}` instead.",
                }
            )

    # 3. Placeholder checks
    for idx, line in enumerate(clean_lines, start=1):
        for pat, desc in PLACEHOLDER_PATTERNS:
            if pat.search(line):
                warnings.append({"code": "PLACEHOLDER_TEXT", "line": idx, "message": f"{desc}: `{line.strip()}`"})

    # 4. Referenced image checks
    img_re = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
    for idx, line in enumerate(clean_lines, start=1):
        for m in img_re.finditer(line):
            ref = m.group(1).strip()
            if ref.startswith("\\"):  # Macro reference like \shtulogopath
                continue
            if _resolve_image_path(base_dir, ref) is None:
                errors.append(
                    {
                        "code": "MISSING_IMAGE",
                        "line": idx,
                        "message": f"Referenced image `{ref}` does not exist under `{base_dir}`.",
                    }
                )

    # 5. Frame structure, fragile check, and density check
    begin_frame_re = re.compile(r"\\begin\{frame\}(\[[^\]]*\])?")
    end_frame_re = re.compile(r"\\end\{frame\}")
    fragile_env_re = re.compile(r"\\begin\{(" + "|".join(FRAGILE_REQUIRED_ENVS) + r")\}")

    in_frame = False
    frame_start_line = 0
    frame_is_fragile = False
    frame_items = 0
    frame_nonempty_lines = 0
    frame_count = 0

    for idx, line in enumerate(clean_lines, start=1):
        bm = begin_frame_re.search(line)
        if bm:
            if in_frame:
                errors.append(
                    {
                        "code": "NESTED_OR_UNCLOSED_FRAME",
                        "line": idx,
                        "message": f"New `\\begin{{frame}}` started before closing frame opened at line {frame_start_line}.",
                    }
                )
            in_frame = True
            frame_count += 1
            frame_start_line = idx
            opts = bm.group(1) or ""
            frame_is_fragile = "fragile" in opts
            frame_items = 0
            frame_nonempty_lines = 0

        if in_frame:
            if line.strip():
                frame_nonempty_lines += 1
            frame_items += len(re.findall(r"\\item\b", line))
            fm = fragile_env_re.search(line)
            if fm and not frame_is_fragile:
                errors.append(
                    {
                        "code": "MISSING_FRAGILE_OPTION",
                        "line": idx,
                        "message": (
                            f"Environment `{fm.group(1)}` inside frame (started at line {frame_start_line}) "
                            "requires `\\begin{frame}[fragile]`."
                        ),
                    }
                )

        if end_frame_re.search(line):
            if not in_frame:
                errors.append(
                    {
                        "code": "UNMATCHED_END_FRAME",
                        "line": idx,
                        "message": "Found `\\end{frame}` without a matching `\\begin{frame}`.",
                    }
                )
            else:
                if frame_items > max_items_per_frame:
                    warnings.append(
                        {
                            "code": "OVERCROWDED_FRAME",
                            "line": frame_start_line,
                            "message": (
                                f"Frame starting at line {frame_start_line} has {frame_items} `\\item` entries "
                                f"(recommended <= {max_items_per_frame}); consider splitting into two slides."
                            ),
                        }
                    )
                elif frame_nonempty_lines > 38:
                    warnings.append(
                        {
                            "code": "LONG_FRAME",
                            "line": frame_start_line,
                            "message": (
                                f"Frame starting at line {frame_start_line} spans {frame_nonempty_lines} non-empty lines; "
                                "verify it does not overflow vertically."
                            ),
                        }
                    )
                in_frame = False

    if in_frame:
        errors.append(
            {
                "code": "UNCLOSED_FRAME",
                "line": frame_start_line,
                "message": f"Frame opened at line {frame_start_line} is never closed with `\\end{{frame}}`.",
            }
        )

    return {
        "ok": len(errors) == 0,
        "file": str(tex_path),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "frame_count": frame_count,
        "errors": errors,
        "warnings": warnings,
    }


def cmd_audit(args: argparse.Namespace) -> int:
    report = audit_tex_file(Path(args.tex_file).resolve(), max_items_per_frame=args.max_items)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


def _detect_tex_engine(preferred: str, uses_ctex: bool) -> Tuple[Optional[str], Optional[str]]:
    """Return (tool_kind, resolved_binary_path). tool_kind is 'latexmk' or engine name."""
    engine = preferred or ("xelatex" if uses_ctex else "xelatex")
    if os.environ.get("SHTU_TEX_BIN"):
        custom = Path(os.environ["SHTU_TEX_BIN"])
        if custom.is_file():
            return engine, str(custom)
    latexmk = shutil.which("latexmk")
    eng_bin = shutil.which(engine)
    if latexmk and eng_bin:
        return "latexmk", latexmk
    if eng_bin:
        return engine, eng_bin
    if not uses_ctex and not preferred:
        pdflatex = shutil.which("pdflatex")
        if pdflatex:
            return "pdflatex", pdflatex
    return None, None


def cmd_build(args: argparse.Namespace) -> int:
    tex_path = Path(args.tex_file).resolve()
    if not tex_path.is_file():
        print(json.dumps({"ok": False, "error": f"TeX file not found: {tex_path}"}, indent=2, ensure_ascii=False))
        return 1

    text = tex_path.read_text(encoding="utf-8")
    uses_ctex = bool(re.search(r"\\usepackage(?:\[[^\]]*\])?\{ctex", text))
    engine = args.engine or ("xelatex" if uses_ctex else "xelatex")
    tool_kind, resolved = _detect_tex_engine(args.engine, uses_ctex)

    if not resolved:
        report = {
            "ok": False,
            "error": f"LaTeX compiler (`{engine}`) is not installed on this machine.",
            "tex_file": str(tex_path),
            "overleaf_hint": (
                "Upload the deck directory (main.tex, shanghaitech.sty, img/logo.png) to Overleaf "
                "and set Menu -> Compiler to XeLaTeX."
            ),
            "local_install_hint": "macOS: `brew install --cask mactex-no-gui` or BasicTeX; Ubuntu/Debian: `sudo apt install texlive-xetex texlive-lang-chinese`.",
        }
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 2

    cwd = tex_path.parent
    if tool_kind == "latexmk":
        cmd = [resolved, f"-{engine}", "-interaction=nonstopmode", "-halt-on-error", tex_path.name]
        runs = [cmd]
    else:
        cmd = [resolved, "-interaction=nonstopmode", "-halt-on-error", tex_path.name]
        runs = [cmd, cmd]  # Two passes for TOC & total page count

    last_proc: Optional[subprocess.CompletedProcess[str]] = None
    for cmd_run in runs:
        last_proc = subprocess.run(
            cmd_run,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=args.timeout,
            check=False,
        )
        if last_proc.returncode != 0:
            tail = "\n".join((last_proc.stdout or last_proc.stderr or "").splitlines()[-25:])
            print(
                json.dumps(
                    {
                        "ok": False,
                        "engine": engine,
                        "exit_code": last_proc.returncode,
                        "tex_file": str(tex_path),
                        "log_tail": tail,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return last_proc.returncode

    pdf_path = tex_path.with_suffix(".pdf")
    print(
        json.dumps(
            {
                "ok": pdf_path.is_file(),
                "engine": engine,
                "tex_file": str(tex_path),
                "pdf_file": str(pdf_path),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if pdf_path.is_file() else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ShanghaiTech University Beamer slides toolkit.")
    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="Scaffold a new SHTU-Beamer slide deck directory.")
    init_p.add_argument("target_dir", help="Output directory for the slide deck.")
    init_p.add_argument("--title", default="学术汇报标题", help="Presentation full title.")
    init_p.add_argument("--short-title", default="", help="Short title shown in footer (defaults to --title).")
    init_p.add_argument("--subtitle", default="", help="Optional presentation subtitle.")
    init_p.add_argument("--author", default="Author Name", help="Presenter name.")
    init_p.add_argument("--email", default="", help="Presenter email (e.g. name@shanghaitech.edu.cn).")
    init_p.add_argument("--institute", default="ShanghaiTech University", help="Institute/School name.")
    init_p.add_argument("--date", default="", help="Custom date string (defaults to \\today).")
    init_p.add_argument("--aspect", choices=["169", "43"], default="169", help="Slide aspect ratio (169=16:9, 43=4:3).")
    init_p.add_argument("--lang", choices=["zh", "en"], default="zh", help="Primary language (zh enables ctex).")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing files in target directory.")
    init_p.set_defaults(func=cmd_init)

    audit_p = sub.add_parser("audit", help="Run static quality and syntax checks on a Beamer .tex file.")
    audit_p.add_argument("tex_file", help="Path to main.tex.")
    audit_p.add_argument("--max-items", type=int, default=8, help="Warn if a single frame exceeds this many \\item bullets.")
    audit_p.set_defaults(func=cmd_audit)

    build_p = sub.add_parser("build", help="Compile a Beamer .tex file to PDF using xelatex/latexmk.")
    build_p.add_argument("tex_file", help="Path to main.tex.")
    build_p.add_argument("--engine", choices=["xelatex", "lualatex", "pdflatex"], default="", help="Override TeX engine.")
    build_p.add_argument("--timeout", type=int, default=180, help="Compile timeout in seconds.")
    build_p.set_defaults(func=cmd_build)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
