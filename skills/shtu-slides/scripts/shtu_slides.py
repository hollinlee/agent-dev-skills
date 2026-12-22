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
import signal
import subprocess
import sys
import tempfile
import zlib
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
    if lang == "zh":
        title_comment = "填入报告标题和报告人。"
        frames = [
            ("问题", "说明研究对象与需要解决的问题。"),
            ("方法", "用图或文字说明方法的关键步骤。"),
            ("实验", "交代实验设置、对照条件和指标，再给出结果。"),
            ("结论", "根据报告中的证据归纳结论。"),
        ]
    else:
        title_comment = "Enter the talk title and presenter."
        frames = [
            ("Problem", "Introduce the research question and its setting."),
            ("Method", "Describe the essential steps of the method."),
            ("Evaluation", "State the setup, comparison conditions, and metrics before presenting results."),
            ("Conclusion", "Summarize what the evidence supports."),
        ]

    if "]" in short_title:
        short_title = f"{{{short_title}}}"
    title_opt = f"[{short_title}]" if short_title else ""
    title_line = f"\\setTitle{title_opt}{{{title}}}\n"
    subtitle_line = f"\\setSubtitle{{{subtitle}}}\n" if subtitle else ""
    date_line = f"\\setDate{{{date_str}}}\n" if date_str else ""
    body = "".join(
        f"\\section{{{name}}}\n"
        f"\\begin{{frame}}{{{name}}}\n"
        f"  % {comment}\n"
        f"\\end{{frame}}\n\n"
        for name, comment in frames
    )

    return (
        f"\\documentclass{aspect_opt}{{beamer}}\n"
        f"{ctex_line}"
        f"\\usepackage{{shanghaitech}}\n"
        f"\\disableSectionFrames\n\n"
        f"% {title_comment}\n"
        f"{title_line}"
        f"{subtitle_line}"
        f"\\setAuthorName{{{author}}}\n"
        f"\\setAuthorEmail{{{email}}}\n"
        f"\\setInstituteName{{{institute}}}\n"
        f"{date_line}\n"
        f"\\begin{{document}}\n\n"
        f"\\begin{{frame}}\n"
        f"  \\titlepage\n"
        f"\\end{{frame}}\n\n"
        f"{body}"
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
        email = _escape_tex_basic(args.email.strip())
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


def _inspect_png_bit_depth(path: Path) -> Optional[int]:
    """Read PNG IHDR bit_depth (byte 24). Returns None if not a valid PNG."""
    try:
        header = path.read_bytes()[:26]
    except OSError:
        return None
    if len(header) >= 25 and header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
        return int(header[24])
    return None


def _estimate_visible_text_len(frame_lines: List[str]) -> int:
    """Estimate visible text density inside a Beamer frame (ignoring LaTeX macros/env tags)."""
    text = "\n".join(frame_lines)
    # Remove begin/end environment markers and common layout commands
    text = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])?", " ", text)
    text = re.sub(r"\\(?:includegraphics|vspace|hspace|centering|renewcommand|setlength|label|cite|ref)(?:\[[^\]]*\])?(?:\{[^}]*\})*", " ", text)
    text = re.sub(r"\\[a-zA-Z@]+\*?", " ", text)
    text = re.sub(r"[{}\[\]$&~_^\s]+", "", text)
    return len(text)


def audit_tex_file(
    tex_path: Path,
    max_items_per_frame: int = 6,
    max_blocks_per_frame: int = 1,
    max_chars_per_frame: int = 360,
) -> Dict[str, Any]:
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

    # 1. Theme & asset presence + red-on-red linkcolor guard
    uses_shtu = bool(re.search(r"\\usepackage(?:\[[^\]]*\])?\{shanghaitech\}", full_clean))
    sty_path = base_dir / "shanghaitech.sty"
    if uses_shtu and not sty_path.is_file():
        errors.append(
            {
                "code": "MISSING_THEME_STY",
                "line": 1,
                "message": "Document uses `shanghaitech` package, but `shanghaitech.sty` was not found next to the .tex file.",
            }
        )
    elif uses_shtu and sty_path.is_file():
        sty_clean = "\n".join(_strip_tex_comment(ln) for ln in sty_path.read_text(encoding="utf-8").splitlines())
        if re.search(r"linkcolor\s*=\s*shanghaitech\b", sty_clean):
            errors.append(
                {
                    "code": "UNSAFE_LINKCOLOR",
                    "line": 1,
                    "message": "`shanghaitech.sty` sets `linkcolor=shanghaitech`, causing invisible red-on-red text in top nav bar. Use `linkcolor=.` instead.",
                }
            )
        if r"\@ifnextchar[{\shtu@thankyou{#1}}" in sty_clean:
            errors.append(
                {
                    "code": "OUTDATED_THANKYOU_MACRO",
                    "line": 1,
                    "message": "`shanghaitech.sty` has the buggy `\\makeThankYouPage` optional-arg macro that splits `[subtitle]` onto an extra blank slide. Update `shanghaitech.sty` from skill assets.",
                }
            )

    for idx, line in enumerate(clean_lines, start=1):
        if re.search(r"linkcolor\s*=\s*shanghaitech\b", line):
            errors.append(
                {
                    "code": "UNSAFE_LINKCOLOR",
                    "line": idx,
                    "message": "`linkcolor=shanghaitech` causes invisible red-on-red text in the crimson top navigation bar. Use `linkcolor=.` instead.",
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

    # 4. Referenced image & companion SVG percentage-width checks
    img_re = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
    checked_svgs: set[Path] = set()
    for idx, line in enumerate(clean_lines, start=1):
        for m in img_re.finditer(line):
            ref = m.group(1).strip()
            if ref.startswith("\\"):  # Macro reference like \shtulogopath
                continue
            resolved_img = _resolve_image_path(base_dir, ref)
            if resolved_img is None:
                errors.append(
                    {
                        "code": "MISSING_IMAGE",
                        "line": idx,
                        "message": f"Referenced image `{ref}` does not exist under `{base_dir}`.",
                    }
                )
            else:
                if resolved_img.suffix.lower() == ".png":
                    bit_depth = _inspect_png_bit_depth(resolved_img)
                    if bit_depth is not None and bit_depth > 8:
                        errors.append(
                            {
                                "code": "PNG_16BIT_XDVIPDFMX",
                                "line": idx,
                                "message": (
                                    f"Image `{ref}` is a {bit_depth}-bit PNG, which silently renders blank under "
                                    "XeLaTeX / tectonic (xdvipdfmx). Convert to 8-bit PNG: "
                                    "`convert in.svg -depth 8 -background white -alpha remove PNG24:out.png`."
                                ),
                            }
                        )
                companion_svg = resolved_img.with_suffix(".svg")
                if companion_svg.is_file() and companion_svg not in checked_svgs:
                    checked_svgs.add(companion_svg)
                    svg_head = companion_svg.read_text(encoding="utf-8", errors="ignore")[:1000]
                    if re.search(r"<svg\b[^>]*(?:width|height)\s*=\s*['\"]\s*100%\s*['\"]", svg_head, re.IGNORECASE):
                        warnings.append(
                            {
                                "code": "SVG_RELATIVE_SIZE",
                                "line": idx,
                                "message": (
                                    f"Companion SVG `{companion_svg.name}` uses percentage width/height (`100%`), "
                                    "which often rasterizes to a blank white PNG under ImageMagick `convert`. "
                                    "Use fixed pixel width/height or draw natively in TikZ."
                                ),
                            }
                        )

    # 5. Frame structure, fragile check, block count, subtitle check, and density check
    begin_frame_re = re.compile(r"\\begin\{frame\}(\[[^\]]*\])?")
    frame_subtitle_re = re.compile(r"\\begin\{frame\}(?:\[[^\]]*\])?\{[^}]+\}\s*\{[^}]+\}")
    end_frame_re = re.compile(r"\\end\{frame\}")
    fragile_env_re = re.compile(r"\\begin\{(" + "|".join(FRAGILE_REQUIRED_ENVS) + r")\}")
    block_env_re = re.compile(r"\\begin\{(?:block|alertblock|exampleblock)\}")

    in_frame = False
    frame_start_line = 0
    frame_is_fragile = False
    frame_items = 0
    frame_blocks = 0
    frame_nonempty_lines = 0
    frame_body_lines: List[str] = []
    frame_count = 0

    for idx, line in enumerate(clean_lines, start=1):
        bm = begin_frame_re.search(line)
        if bm:
            if frame_subtitle_re.search(line):
                warnings.append(
                    {
                        "code": "FRAME_SUBTITLE_USED",
                        "line": idx,
                        "message": "Avoid secondary `\\begin{frame}{Title}{Subtitle}` explanatory subtitles; use one crisp single-line frame title.",
                    }
                )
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
            frame_blocks = 0
            frame_nonempty_lines = 0
            frame_body_lines = []

        if in_frame:
            frame_body_lines.append(line)
            if line.strip():
                frame_nonempty_lines += 1
            frame_items += len(re.findall(r"\\item\b", line))
            frame_blocks += len(block_env_re.findall(line))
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
                if frame_blocks > max_blocks_per_frame:
                    warnings.append(
                        {
                            "code": "TOO_MANY_BLOCKS",
                            "line": frame_start_line,
                            "message": (
                                f"Frame starting at line {frame_start_line} uses {frame_blocks} shaded block boxes "
                                f"(recommended <= {max_blocks_per_frame}); place secondary content on clean white background or replace with a TikZ diagram."
                            ),
                        }
                    )
                visible_chars = _estimate_visible_text_len(frame_body_lines)
                if visible_chars > max_chars_per_frame:
                    warnings.append(
                        {
                            "code": "DENSE_FRAME_TEXT",
                            "line": frame_start_line,
                            "message": (
                                f"Frame starting at line {frame_start_line} has ~{visible_chars} visible characters "
                                f"(recommended <= {max_chars_per_frame}); trim prose or split across slides to prevent footer overflow."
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
    report = audit_tex_file(
        Path(args.tex_file).resolve(),
        max_items_per_frame=args.max_items,
        max_blocks_per_frame=args.max_blocks,
        max_chars_per_frame=args.max_chars,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


def _detect_tex_engine(preferred: str, uses_ctex: bool) -> Tuple[Optional[str], Optional[str]]:
    """Return (tool_kind, resolved_binary_path). tool_kind is 'tectonic', 'latexmk', or engine name."""
    engine = preferred or "xelatex"
    if os.environ.get("SHTU_TEX_BIN"):
        custom = Path(os.environ["SHTU_TEX_BIN"])
        if custom.is_file():
            return engine, str(custom)
    if preferred == "tectonic":
        tec = shutil.which("tectonic")
        return ("tectonic", tec) if tec else (None, None)
    latexmk = shutil.which("latexmk")
    eng_bin = shutil.which(engine)
    if latexmk and eng_bin:
        return "latexmk", latexmk
    if eng_bin:
        return engine, eng_bin
    if not preferred:
        tec = shutil.which("tectonic")
        if tec:
            return "tectonic", tec
        if not uses_ctex:
            pdflatex = shutil.which("pdflatex")
            if pdflatex:
                return "pdflatex", pdflatex
    return None, None


def valid_pdf_file(path: Path) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        if not re.fullmatch(rb"%PDF-[0-9]\.[0-9]", stream.read(8)):
            return False
        size = stream.seek(0, os.SEEK_END)
        stream.seek(max(0, size - 1024))
        trailer = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*\Z", stream.read())
        if not trailer or int(trailer[1]) >= size:
            return False
        stream.seek(int(trailer[1]))
        prefix = stream.read(65536)
        if re.match(rb"xref\s+\d+\s+[1-9]\d*\s+\d{10} \d{5} [nf]\b", prefix):
            return True
        obj = re.match(rb"\d+\s+\d+\s+obj\s*<<(.*?)>>\s*stream(?:\r\n|\n)", prefix.split(b"endobj", 1)[0], re.S)
        if not obj:
            return False
        dictionary = obj[1]
        return all(
            re.search(pattern, dictionary)
            for pattern in (
                rb"/Type\s*/XRef\b",
                rb"/Size\s+[1-9]\d*\b",
                rb"/W\s*\[\s*\d+\s+\d+\s+\d+\s*\]",
                rb"/Length\s+\d+\b",
            )
        )


def valid_png_file(path: Path) -> bool:
    with path.open("rb") as stream:
        if stream.read(8) != b"\x89PNG\r\n\x1a\n":
            return False
        first = True
        has_data = False
        while header := stream.read(8):
            if len(header) != 8:
                return False
            length = int.from_bytes(header[:4], "big")
            kind = header[4:]
            if first != (kind == b"IHDR") or (first and length != 13):
                return False
            first = False
            crc = zlib.crc32(kind)
            remaining = length
            while remaining:
                block = stream.read(min(remaining, 65536))
                if not block:
                    return False
                crc = zlib.crc32(block, crc)
                remaining -= len(block)
            if stream.read(4) != crc.to_bytes(4, "big"):
                return False
            if kind == b"IDAT" and length:
                has_data = True
            if kind == b"IEND":
                return length == 0 and has_data and not stream.read(1)
    return False


def publish_previews(images: List[Path], directory: Path) -> List[str]:
    destinations = [directory / image.name for image in images]
    for dest in destinations:
        if dest.is_symlink() or (dest.exists() and not dest.is_file()):
            raise ValueError(f"Cannot replace preview path: {dest}")
    backup = images[0].parent / "previous"
    backup.mkdir()
    previous = set(preview_images(directory))
    for old in previous:
        shutil.copy2(old, backup / old.name)
    stale = previous.difference(destinations)
    published = []
    removed = []
    old_mask = None
    if hasattr(signal, "pthread_sigmask"):
        old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
    try:
        for image, dest in zip(images, destinations):
            image.replace(dest)
            published.append(dest)
        for old in stale:
            old.unlink()
            removed.append(old)
    except BaseException:
        for dest in published + removed:
            if dest in previous:
                (backup / dest.name).replace(dest)
            else:
                dest.unlink(missing_ok=True)
        raise
    finally:
        if old_mask is not None:
            signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)
    return [str(dest) for dest in destinations]


def preview_images(directory: Path) -> List[Path]:
    return sorted(
        p
        for p in directory.glob("slide-*.png")
        if re.fullmatch(r"slide-[0-9]+\.png", p.name) and not p.is_symlink() and p.is_file()
    )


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
    pdf_path = tex_path.with_suffix(".pdf")
    with tempfile.TemporaryDirectory(dir=cwd) as tmp:
        if tool_kind == "tectonic":
            cmd = [resolved, "--outdir", tmp, tex_path.name]
            runs = [cmd]
            engine = "tectonic"
        elif tool_kind == "latexmk":
            cmd = [
                resolved,
                f"-outdir={tmp}",
                f"-{engine}",
                "-interaction=nonstopmode",
                "-halt-on-error",
                tex_path.name,
            ]
            runs = [cmd]
        else:
            cmd = [
                resolved,
                f"-output-directory={tmp}",
                "-interaction=nonstopmode",
                "-halt-on-error",
                tex_path.name,
            ]
            runs = [cmd, cmd]  # Two passes for TOC & total page count
        staged = Path(tmp) / pdf_path.name
        try:
            for cmd_run in runs:
                last_proc = subprocess.run(
                    cmd_run,
                    cwd=cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    errors="replace",
                    timeout=args.timeout,
                    check=True,
                )
            if not valid_pdf_file(staged):
                raise ValueError("Compiler produced no valid PDF header or trailer.")
            log_file = staged.with_suffix(".log")
            combined_log = last_proc.stdout or ""
            if log_file.is_file():
                combined_log += "\n" + log_file.read_text(encoding="utf-8", errors="ignore")
            staged.replace(pdf_path)
        except (
            KeyboardInterrupt,
            OSError,
            ValueError,
            subprocess.SubprocessError,
        ) as exc:
            output = getattr(exc, "output", "") or ""
            if isinstance(output, bytes):
                output = output.decode(errors="replace")
            status = getattr(exc, "returncode", 1)
            print(
                json.dumps(
                    {
                        "ok": False,
                        "engine": engine,
                        "tex_file": str(tex_path),
                        "exit_code": status,
                        "error": str(exc) or type(exc).__name__,
                        "log_tail": "\n".join(output.splitlines()[-25:]),
                    }
                )
            )
            return status
    overfull_warnings = sorted(
        {ln.strip() for ln in combined_log.splitlines() if "Overfull \\vbox" in ln or "Overfull \\hbox" in ln}
    )

    preview_files: List[str] = []
    preview_warning: Optional[str] = None
    if pdf_path.is_file() and getattr(args, "preview_png", False):
        pdftoppm = shutil.which("pdftoppm")
        if pdftoppm:
            preview_dir = cwd / "preview"
            preview_dir.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=preview_dir) as tmp:
                try:
                    subprocess.run(
                        [
                            pdftoppm,
                            "-png",
                            "-r",
                            "150",
                            str(pdf_path),
                            str(Path(tmp) / "slide"),
                        ],
                        cwd=cwd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        errors="replace",
                        timeout=args.timeout,
                        check=True,
                    )
                    images = preview_images(Path(tmp))
                    if not images or any(not valid_png_file(p) for p in images):
                        raise ValueError("Converter produced no complete PNG previews.")
                    preview_files = publish_previews(images, preview_dir)
                except (
                    KeyboardInterrupt,
                    OSError,
                    ValueError,
                    subprocess.SubprocessError,
                ) as exc:
                    print(
                        json.dumps(
                            {
                                "ok": False,
                                "error": str(exc) or type(exc).__name__,
                                "pdf_file": str(pdf_path),
                                "preview_error": str(getattr(exc, "output", "") or exc),
                            }
                        )
                    )
                    return 1
        else:
            preview_warning = "`pdftoppm` not found in PATH; skipped PNG slide preview rendering."

    result_payload: Dict[str, Any] = {
        "ok": pdf_path.is_file(),
        "engine": engine,
        "tex_file": str(tex_path),
        "pdf_file": str(pdf_path),
        "overfull_count": len(overfull_warnings),
        "overfull_warnings": overfull_warnings,
    }
    if getattr(args, "preview_png", False):
        result_payload["preview_pngs"] = preview_files
        if preview_warning:
            result_payload["preview_warning"] = preview_warning

    print(json.dumps(result_payload, indent=2, ensure_ascii=False))
    return 0 if pdf_path.is_file() else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ShanghaiTech University Beamer slides toolkit.")
    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="Scaffold a new SHTU-Beamer slide deck directory.")
    init_p.add_argument("target_dir", help="Output directory for the slide deck.")
    init_p.add_argument("--title", default="", help="Presentation full title.")
    init_p.add_argument("--short-title", default="", help="Short title shown in footer (defaults to --title).")
    init_p.add_argument("--subtitle", default="", help="Optional presentation subtitle.")
    init_p.add_argument("--author", default="", help="Presenter name.")
    init_p.add_argument("--email", default="", help="Presenter email (e.g. name@shanghaitech.edu.cn).")
    init_p.add_argument("--institute", default="ShanghaiTech University", help="Institute/School name.")
    init_p.add_argument("--date", default="", help="Custom date string (defaults to \\today).")
    init_p.add_argument("--aspect", choices=["169", "43"], default="169", help="Slide aspect ratio (169=16:9, 43=4:3).")
    init_p.add_argument("--lang", choices=["zh", "en"], default="zh", help="Primary language (zh enables ctex).")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing files in target directory.")
    init_p.set_defaults(func=cmd_init)

    audit_p = sub.add_parser("audit", help="Run static quality and syntax checks on a Beamer .tex file.")
    audit_p.add_argument("tex_file", help="Path to main.tex.")
    audit_p.add_argument("--max-items", type=int, default=6, help="Warn if a single frame exceeds this many \\item bullets.")
    audit_p.add_argument("--max-blocks", type=int, default=1, help="Warn if a single frame exceeds this many shaded block boxes.")
    audit_p.add_argument("--max-chars", type=int, default=360, help="Warn if a single frame exceeds this many visible characters.")
    audit_p.set_defaults(func=cmd_audit)

    build_p = sub.add_parser("build", help="Compile a Beamer .tex file to PDF using xelatex/latexmk.")
    build_p.add_argument("tex_file", help="Path to main.tex.")
    build_p.add_argument("--engine", choices=["xelatex", "lualatex", "pdflatex", "tectonic"], default="", help="Override TeX engine.")
    build_p.add_argument("--timeout", type=int, default=180, help="Compile timeout in seconds.")
    build_p.add_argument("--preview-png", action="store_true", help="Also render slides to preview/slide-*.png via pdftoppm for visual QA.")
    build_p.set_defaults(func=cmd_build)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
