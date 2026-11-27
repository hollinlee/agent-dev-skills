#!/usr/bin/env python3
"""Compile multiple UI direction mockups into a self-contained side-by-side comparison hub (style-explorer.html)."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List


TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def extract_html_title(content: str, fallback: str) -> str:
    match = TITLE_RE.search(content)
    if not match:
        return fallback
    cleaned = re.sub(r"\s+", " ", html.unescape(match.group(1))).strip()
    return cleaned or fallback


def resolve_safe_child(base_dir: Path, rel_file: str) -> Path:
    candidate = (base_dir / rel_file).resolve()
    base_resolved = base_dir.resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        raise ValueError(f"Candidate file '{rel_file}' escapes explorer directory '{base_dir}'.")
    return candidate


def load_candidates(explorer_dir: Path, manifest_override: Path | None, output_name: str) -> tuple[str, str, List[Dict[str, Any]]]:
    manifest_path = manifest_override or (explorer_dir / "manifest.json")
    hub_title = "UI 视觉方向对比台"
    question = "切换桌面端与移动端视口，对比不同方向的版式结构、字体层级与克制质感。"
    raw_items: List[Dict[str, Any]] = []

    if manifest_path.is_file():
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            hub_title = str(data.get("title") or hub_title)
            question = str(data.get("north_star_question") or question)
            raw_list = data.get("candidates") or []
            if isinstance(raw_list, list):
                raw_items = [x for x in raw_list if isinstance(x, dict)]

    if not raw_items:
        html_files = sorted(
            p for p in explorer_dir.glob("*.html") if p.is_file() and p.name != output_name
        )
        for idx, fpath in enumerate(html_files):
            label_letter = chr(ord("A") + idx) if idx < 26 else str(idx + 1)
            text = fpath.read_text(encoding="utf-8")
            raw_items.append(
                {
                    "id": fpath.stem,
                    "name": f"{label_letter} · {extract_html_title(text, fpath.stem)}",
                    "file": fpath.name,
                    "north_star": "",
                    "palette": [],
                    "typography": "",
                }
            )

    candidates: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_items):
        cid = str(item.get("id") or f"dir-{idx + 1}")
        rel_file = str(item.get("file") or "").strip()
        live_url = str(item.get("url") or "").strip()
        srcdoc = ""
        source_label = live_url or rel_file

        if rel_file:
            target = resolve_safe_child(explorer_dir, rel_file)
            if not target.is_file():
                raise FileNotFoundError(f"Candidate HTML file not found: {target}")
            srcdoc = target.read_text(encoding="utf-8")
            name = str(item.get("name") or extract_html_title(srcdoc, target.stem))
        elif live_url:
            name = str(item.get("name") or cid)
        else:
            raise ValueError(f"Candidate '{cid}' must specify either 'file' or 'url'.")

        palette = [str(c) for c in (item.get("palette") or []) if str(c).strip()]
        candidates.append(
            {
                "index": idx + 1,
                "id": cid,
                "name": name,
                "file": rel_file,
                "url": live_url,
                "source_label": source_label,
                "north_star": str(item.get("north_star") or ""),
                "palette": palette,
                "typography": str(item.get("typography") or ""),
                "srcdoc": srcdoc,
            }
        )

    if not candidates:
        raise ValueError(
            f"No candidate HTML files or manifest entries found in '{explorer_dir}'. "
            "Create e.g. direction-a.html, direction-b.html, direction-c.html first."
        )
    return hub_title, question, candidates


def render_explorer_html(hub_title: str, question: str, candidates: List[Dict[str, Any]]) -> str:
    cards_html: List[str] = []
    focus_tabs_html: List[str] = []

    for cand in candidates:
        idx = cand["index"]
        cid_esc = html.escape(cand["id"])
        name_esc = html.escape(cand["name"])
        ns_esc = html.escape(cand["north_star"])
        typo_esc = html.escape(cand["typography"])
        src_label_esc = html.escape(cand["source_label"])

        swatches = "".join(
            f'<span class="swatch" style="background:{html.escape(color)}" title="{html.escape(color)}"></span>'
            for color in cand["palette"]
        )
        meta_parts: List[str] = []
        if typo_esc:
            meta_parts.append(f'<span class="meta-item">{typo_esc}</span>')
        if src_label_esc:
            meta_parts.append(f'<code class="meta-code">{src_label_esc}</code>')
        meta_line = "".join(meta_parts)

        if cand["srcdoc"]:
            iframe_attr = f'srcdoc="{html.escape(cand["srcdoc"], quote=True)}"'
        else:
            iframe_attr = f'src="{html.escape(cand["url"], quote=True)}"'

        selection_payload = (
            f"已选定 UI 视觉方向：{cand['name']}（id: {cand['id']}, 文件: {cand['source_label']}）。"
            + (f"视觉北极星：{cand['north_star']} " if cand["north_star"] else "")
            + "请将该方向固化到 DESIGN.md 并继续推进正式代码实现。"
        )

        focus_tabs_html.append(
            f'<button type="button" class="tab-btn" data-focus-idx="{idx}" onclick="setMode(\'focus\', {idx})">'
            f"{idx}. {name_esc}</button>"
        )

        north_star_block = f'<p class="north-star">{ns_esc}</p>' if ns_esc else ""
        cards_html.append(
            f"""
      <section class="candidate-pane" data-idx="{idx}" data-id="{cid_esc}">
        <header class="pane-header">
          <div class="pane-title-row">
            <h2>{name_esc}</h2>
            <div class="pane-actions">
              <div class="swatches">{swatches}</div>
              <button type="button" class="select-btn" data-copy="{html.escape(selection_payload, quote=True)}" onclick="copySelection(this)">
                选定此方向
              </button>
            </div>
          </div>
          {north_star_block}
          <div class="pane-meta">{meta_line}</div>
        </header>
        <div class="frame-stage">
          <div class="frame-viewport">
            <iframe title="{name_esc}" sandbox="allow-scripts allow-same-origin" {iframe_attr}></iframe>
          </div>
        </div>
      </section>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(hub_title)}</title>
  <style>
    :root {{
      --bg-canvas: #0d0f12;
      --bg-surface: #14171c;
      --bg-subtle: #1c2027;
      --fg-primary: #f3f4f6;
      --fg-secondary: #9ca3af;
      --fg-muted: #6b7280;
      --border-subtle: rgba(255, 255, 255, 0.09);
      --accent: #f3f4f6;
      --accent-fg: #0d0f12;
      --frame-w: 1440px;
      --frame-h: 900px;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg-canvas);
      color: var(--fg-primary);
      font-family: -apple-system, BlinkMacSystemFont, "Inter", "PingFang SC", "Noto Sans SC", sans-serif;
      font-size: 13px;
      line-height: 1.5;
      min-height: 100vh;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 20;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px 20px;
      padding: 12px 20px;
      background: rgba(13, 15, 18, 0.92);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border-subtle);
    }}
    .topbar-left {{ display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; }}
    .topbar h1 {{ font-size: 15px; font-weight: 600; letter-spacing: -0.01em; }}
    .topbar-note {{ color: var(--fg-secondary); font-size: 12px; }}
    .controls {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .seg-group {{
      display: inline-flex;
      border: 1px solid var(--border-subtle);
      border-radius: 6px;
      overflow: hidden;
      background: var(--bg-surface);
    }}
    .seg-btn, .tab-btn {{
      appearance: none;
      background: transparent;
      color: var(--fg-secondary);
      border: 0;
      border-right: 1px solid var(--border-subtle);
      padding: 5px 10px;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      transition: background 120ms ease, color 120ms ease;
    }}
    .seg-btn:last-child, .tab-btn:last-child {{ border-right: 0; }}
    .seg-btn:hover, .tab-btn:hover {{ color: var(--fg-primary); background: var(--bg-subtle); }}
    .seg-btn.active, .tab-btn.active {{
      background: var(--accent);
      color: var(--accent-fg);
    }}
    .workspace {{
      padding: 20px;
      display: grid;
      gap: 20px;
      grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
    }}
    body[data-mode="focus"] .workspace {{
      grid-template-columns: 1fr;
      max-width: 1520px;
      margin: 0 auto;
    }}
    body[data-mode="focus"] .candidate-pane {{ display: none; }}
    body[data-mode="focus"] .candidate-pane.focused {{ display: flex; }}
    .candidate-pane {{
      display: flex;
      flex-direction: column;
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      background: var(--bg-surface);
      overflow: hidden;
    }}
    .pane-header {{
      padding: 14px 16px;
      border-bottom: 1px solid var(--border-subtle);
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .pane-title-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .pane-title-row h2 {{ font-size: 14px; font-weight: 600; }}
    .pane-actions {{ display: flex; align-items: center; gap: 10px; }}
    .swatches {{ display: inline-flex; gap: 4px; }}
    .swatch {{
      width: 12px;
      height: 12px;
      border-radius: 3px;
      border: 1px solid rgba(255, 255, 255, 0.22);
    }}
    .select-btn {{
      appearance: none;
      border: 1px solid var(--border-subtle);
      background: var(--bg-subtle);
      color: var(--fg-primary);
      padding: 4px 10px;
      border-radius: 5px;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
    }}
    .select-btn:hover {{ background: var(--accent); color: var(--accent-fg); }}
    .north-star {{ color: var(--fg-secondary); font-size: 12px; }}
    .pane-meta {{ display: flex; gap: 10px; align-items: center; color: var(--fg-muted); font-size: 11px; }}
    .meta-code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      color: var(--fg-secondary);
    }}
    .frame-stage {{
      background: #090a0d;
      padding: 12px;
      display: flex;
      justify-content: center;
      overflow: auto;
    }}
    .frame-viewport {{
      width: 100%;
      height: 620px;
      position: relative;
      overflow: hidden;
      border-radius: 4px;
      border: 1px solid var(--border-subtle);
      background: #ffffff;
    }}
    body[data-mode="focus"] .frame-viewport {{ height: 780px; }}
    body[data-vp="mobile"] .frame-viewport {{ max-width: 390px; }}
    body[data-vp="tablet"] .frame-viewport {{ max-width: 768px; }}
    body[data-vp="desktop"] .frame-viewport {{ max-width: 1440px; }}
    iframe {{
      width: 100%;
      height: 100%;
      border: 0;
      display: block;
      background: #ffffff;
    }}
    .toast {{
      position: fixed;
      bottom: 20px;
      right: 20px;
      background: var(--fg-primary);
      color: var(--bg-canvas);
      padding: 8px 14px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 500;
      opacity: 0;
      pointer-events: none;
      transform: translateY(6px);
      transition: opacity 150ms ease, transform 150ms ease;
    }}
    .toast.visible {{ opacity: 1; transform: translateY(0); }}
  </style>
</head>
<body data-mode="grid" data-vp="desktop">
  <header class="topbar">
    <div class="topbar-left">
      <h1>{html.escape(hub_title)}</h1>
      <span class="topbar-note">{html.escape(question)}</span>
    </div>
    <div class="controls">
      <div class="seg-group" role="group" aria-label="视图模式">
        <button type="button" class="seg-btn active" id="btn-grid" onclick="setMode('grid', 1)">并排对比 (G)</button>
        {"".join(focus_tabs_html)}
      </div>
      <div class="seg-group" role="group" aria-label="视口尺寸">
        <button type="button" class="seg-btn active" data-vp-btn="desktop" onclick="setViewport('desktop')">桌面端 1440 (D)</button>
        <button type="button" class="seg-btn" data-vp-btn="tablet" onclick="setViewport('tablet')">平板 768 (T)</button>
        <button type="button" class="seg-btn" data-vp-btn="mobile" onclick="setViewport('mobile')">移动端 390 (M)</button>
      </div>
    </div>
  </header>

  <main class="workspace">
    {"".join(cards_html)}
  </main>

  <div id="toast" class="toast" role="status" aria-live="polite">已复制选定指令</div>

  <script>
    function setMode(mode, focusIdx) {{
      document.body.setAttribute('data-mode', mode);
      document.getElementById('btn-grid').classList.toggle('active', mode === 'grid');
      document.querySelectorAll('.tab-btn').forEach((btn) => {{
        btn.classList.toggle('active', mode === 'focus' && Number(btn.dataset.focusIdx) === focusIdx);
      }});
      document.querySelectorAll('.candidate-pane').forEach((pane) => {{
        pane.classList.toggle('focused', Number(pane.dataset.idx) === focusIdx);
      }});
    }}

    function setViewport(vp) {{
      document.body.setAttribute('data-vp', vp);
      document.querySelectorAll('[data-vp-btn]').forEach((btn) => {{
        btn.classList.toggle('active', btn.dataset.vpBtn === vp);
      }});
    }}

    function copySelection(btn) {{
      const payload = btn.getAttribute('data-copy') || '';
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(payload);
      }}
      const toast = document.getElementById('toast');
      toast.textContent = '已复制方向确认口令 —— 直接粘贴回主会话即可';
      toast.classList.add('visible');
      setTimeout(() => toast.classList.remove('visible'), 2200);
    }}

    window.addEventListener('keydown', (e) => {{
      if (e.target && ['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
      const k = e.key.toLowerCase();
      if (k === 'g') setMode('grid', 1);
      else if (k === 'd') setViewport('desktop');
      else if (k === 't') setViewport('tablet');
      else if (k === 'm') setViewport('mobile');
      else if (k >= '1' && k <= '9') {{
        const idx = Number(k);
        const exists = document.querySelector(`.candidate-pane[data-idx="${{idx}}"]`);
        if (exists) setMode('focus', idx);
      }}
    }});
  </script>
</body>
</html>
"""


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a side-by-side HTML comparison hub (style-explorer.html) for UI visual directions."
    )
    parser.add_argument(
        "explorer_dir",
        help="Directory containing candidate *.html files and optional manifest.json (e.g. .dev/tasks/<id>/ui-explorer).",
    )
    parser.add_argument("--manifest", help="Explicit path to manifest.json.")
    parser.add_argument("--output", help="Output HTML path (defaults to <explorer_dir>/style-explorer.html).")
    parser.add_argument("--title", help="Override comparison hub title.")
    args = parser.parse_args(argv)

    exp_dir = Path(args.explorer_dir).resolve()
    if not exp_dir.is_dir():
        print(
            json.dumps({"ok": False, "error": f"Explorer directory not found: {exp_dir}"}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 2

    out_path = Path(args.output).resolve() if args.output else (exp_dir / "style-explorer.html")
    manifest_override = Path(args.manifest).resolve() if args.manifest else None

    try:
        hub_title, question, candidates = load_candidates(exp_dir, manifest_override, out_path.name)
        if args.title:
            hub_title = args.title.strip()
        rendered = render_explorer_html(hub_title, question, candidates)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "ok": True,
                "output_file": str(out_path),
                "candidate_count": len(candidates),
                "candidates": [
                    {"index": c["index"], "id": c["id"], "name": c["name"], "source": c["source_label"]}
                    for c in candidates
                ],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
