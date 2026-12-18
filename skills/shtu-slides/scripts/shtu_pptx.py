#!/usr/bin/env python3
"""Zero-dependency ShanghaiTech University PPTX Slide Master template builder & auditor.

Generates a 100% ECMA-376 / OpenXML-compliant 16:9 `.pptx` deck with a real
Slide Master (`slideMaster1.xml`), ShanghaiTech Crimson Theme (`theme1.xml`),
and 10 reusable academic Slide Layouts, plus 11 ready-to-edit starter slides
featuring:
  - 3-column vertical swimlane Technical Roadmap (研究框架 ↓ | 研究内容虚线框 | 研究方法)
  - Scientific Problem slide (left trade-off figure + right analysis with superscripts + bottom problem box)
  - Related Work summary table with native slide-jump hyperlinks to post-Thank-You Appendix detail slides
  - Dedicated References slide and native superscript citations (`baseline="30000"`)
  - Three-Part Research Content layout (Top Approach | Middle Visuals | Bottom Outcome)

Uses Python 3 standard library only (zero third-party dependencies).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape


# --- 16:9 Widescreen Canvas (13.333 in x 7.5 in in EMU; 1 in = 914400 EMU) ---
SLIDE_W = 12192000
SLIDE_H = 6858000

TOP_BAR_H = 342900       # 0.375 in
FOOT_BAR_H = 329184      # 0.360 in
FOOT_BAR_Y = SLIDE_H - FOOT_BAR_H  # 6528816

FOOT_LEFT_W = 3413760    # 28%
FOOT_MID_W = 5120640     # 42%
FOOT_RIGHT_W = SLIDE_W - FOOT_LEFT_W - FOOT_MID_W  # 30% = 3657600

# --- ShanghaiTech Crimson Palette (matching shanghaitech.sty) ---
C_DEEP = "820002"        # Footer left (Author) / deep accent
C_PRIMARY = "A60003"     # SHTU signature crimson (Header, Title, Footer center)
C_MID = "BA1C20"         # Footer right (Institute + Page)
C_ORANGE = "E67E22"      # Level-2 bullet triangle
C_DARK = "1A1A1A"        # Body text
C_GRAY = "404040"        # Secondary text
C_LIGHT = "F4F4F4"       # Light neutral block surface
C_WHITE = "FFFFFF"
C_MUTED_WHITE = "E8B3B4" # Softly dimmed section text on #A60003 bar
C_TINT = "FAF2F2"        # Subtle warm rose tint for problem/summary bars
C_BORDER = "D9B2B3"      # Hairline crimson-tinted border
C_GRAY_BORDER = "C8C8C8" # Hairline neutral border
C_DASH_BORDER = "999999" # Dashed grouping box border for Technical Roadmap

FONT_LATIN = "Calibri"
FONT_EA = "Microsoft YaHei"
FONT_MONO = "Consolas"
FONT_MATH = "Cambria Math"

LAYOUT_SPECS: List[Tuple[int, str, str]] = [
    (1, "封面页 (Title Slide)", "title"),
    (2, "目录页 (Outline)", "obj"),
    (3, "章节过渡页 (Section Divider)", "secHead"),
    (4, "正文单栏 (Single Column)", "obj"),
    (5, "正文双栏 (Two Columns)", "twoObj"),
    (6, "科学问题与目标 (Scientific Problem)", "twoObj"),
    (7, "研究现状总览 (Related Work Table)", "obj"),
    (8, "技术路线 (Technical Roadmap)", "obj"),
    (9, "研究内容·三段论 (Three-Part Research)", "twoObj"),
    (10, "致谢页 (Thank You)", "secHead"),
]

XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def _x(text: str) -> str:
    return escape(text, {'"': "&quot;", "'": "&apos;"})


def _font_xml(latin: str = FONT_LATIN, ea: str = FONT_EA) -> str:
    return f'<a:latin typeface="{_x(latin)}"/><a:ea typeface="{_x(ea)}"/><a:cs typeface="{_x(latin)}"/>'


def _shadow_xml() -> str:
    return (
        '<a:effectLst>'
        '<a:outerShdw blurRad="63500" dist="38100" dir="5400000" algn="tl" rotWithShape="0">'
        '<a:srgbClr val="000000"><a:alpha val="32000"/></a:srgbClr>'
        '</a:outerShdw>'
        '</a:effectLst>'
    )


def _rect_shape_xml(
    sp_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    fill_hex: Optional[str],
    text: str = "",
    *,
    border_hex: Optional[str] = None,
    dashed: bool = False,
    text_hex: str = C_WHITE,
    font_pt: int = 10,
    bold: bool = False,
    align: str = "ctr",
    prst: str = "rect",
    shadow: bool = False,
    hlink_rid: Optional[str] = None,
) -> str:
    av_lst = '<a:avLst><a:gd name="adj" fmla="val 6000"/></a:avLst>' if prst == "roundRect" else '<a:avLst/>'
    fill = f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>' if fill_hex else '<a:noFill/>'
    dash_xml = '<a:prstDash val="dash"/>' if dashed else ""
    ln = (
        f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill>{dash_xml}</a:ln>'
        if border_hex
        else '<a:ln><a:noFill/></a:ln>'
    )
    b_attr = ' b="1"' if bold else ""
    effect = _shadow_xml() if shadow else ""
    hlink = f'<a:hlinkClick r:id="{hlink_rid}" action="ppaction://hlinksldjump"/>' if hlink_rid else ""
    body_para = (
        f'<a:p><a:pPr algn="{align}"/>'
        f'<a:r><a:rPr lang="zh-CN" sz="{font_pt * 100}"{b_attr} dirty="0">'
        f'<a:solidFill><a:srgbClr val="{text_hex}"/></a:solidFill>'
        f'{_font_xml()}{hlink}</a:rPr><a:t>{_x(text)}</a:t></a:r></a:p>'
        if text
        else '<a:p><a:endParaRPr lang="zh-CN" sz="1000"/></a:p>'
    )
    return (
        f'<p:sp>'
        f'<p:nvSpPr><p:cNvPr id="{sp_id}" name="{_x(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr>'
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="{prst}">{av_lst}</a:prstGeom>'
        f'{fill}{ln}{effect}'
        f'</p:spPr>'
        f'<p:txBody><a:bodyPr anchor="ctr" lIns="45720" rIns="45720" tIns="18288" bIns="18288"/>'
        f'<a:lstStyle/>{body_para}</p:txBody>'
        f'</p:sp>'
    )


def _top_section_bar_xml(
    sections: List[str],
    active_idx: Optional[int] = None,
    start_id: int = 20,
    blank: bool = False,
) -> str:
    """Build the top crimson bar, evenly dividing full width by section count."""
    shapes = [
        _rect_shape_xml(
            sp_id=start_id,
            name="Top Crimson Bar",
            x=0,
            y=0,
            cx=SLIDE_W,
            cy=TOP_BAR_H,
            fill_hex=C_PRIMARY,
            text="",
        )
    ]
    if blank or not sections:
        return "".join(shapes)

    slot_w = SLIDE_W // len(sections)
    for idx, sec in enumerate(sections):
        is_active = active_idx is not None and idx == active_idx
        x = idx * slot_w
        cx = slot_w if idx < len(sections) - 1 else (SLIDE_W - x)
        shapes.append(
            _rect_shape_xml(
                sp_id=start_id + 1 + idx,
                name=f"Top Section {idx + 1}",
                x=x,
                y=0,
                cx=cx,
                cy=TOP_BAR_H,
                fill_hex=C_PRIMARY,
                text=sec,
                text_hex=C_WHITE if is_active else C_MUTED_WHITE,
                font_pt=10,
                bold=is_active,
                align="ctr",
            )
        )
    return "".join(shapes)


def _master_footer_xml(author: str, short_title: str, institute: str) -> str:
    """3-step crimson footer centered on SHTU signature red (#820002 | #A60003 | #BA1C20) + auto slide number."""
    left_box = _rect_shape_xml(
        sp_id=10,
        name="Footer Author",
        x=0,
        y=FOOT_BAR_Y,
        cx=FOOT_LEFT_W,
        cy=FOOT_BAR_H,
        fill_hex=C_DEEP,
        text=author,
        text_hex=C_WHITE,
        font_pt=10,
        align="ctr",
    )
    mid_box = _rect_shape_xml(
        sp_id=11,
        name="Footer Short Title",
        x=FOOT_LEFT_W,
        y=FOOT_BAR_Y,
        cx=FOOT_MID_W,
        cy=FOOT_BAR_H,
        fill_hex=C_PRIMARY,
        text=short_title,
        text_hex=C_WHITE,
        font_pt=10,
        align="ctr",
    )
    right_box = _rect_shape_xml(
        sp_id=12,
        name="Footer Institute",
        x=FOOT_LEFT_W + FOOT_MID_W,
        y=FOOT_BAR_Y,
        cx=FOOT_RIGHT_W,
        cy=FOOT_BAR_H,
        fill_hex=C_MID,
        text=institute,
        text_hex=C_WHITE,
        font_pt=10,
        align="ctr",
    )
    sld_num = (
        f'<p:sp>'
        f'<p:nvSpPr><p:cNvPr id="13" name="Slide Number"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr>'
        f'<a:xfrm><a:off x="{SLIDE_W - 640080}" y="{FOOT_BAR_Y}"/><a:ext cx="548640" cy="{FOOT_BAR_H}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln>'
        f'</p:spPr>'
        f'<p:txBody><a:bodyPr anchor="ctr" lIns="0" rIns="45720" tIns="18288" bIns="18288"/><a:lstStyle/>'
        f'<a:p><a:pPr algn="r"/>'
        f'<a:fld id="{{B6F15528-F159-4107-2D43-8F34A2A5C001}}" type="slidenum">'
        f'<a:rPr lang="zh-CN" sz="1000" smtClean="0"><a:solidFill><a:srgbClr val="{C_WHITE}"/></a:solidFill>{_font_xml()}</a:rPr>'
        f'<a:t>‹#›</a:t>'
        f'</a:fld>'
        f'<a:endParaRPr lang="zh-CN" sz="1000"/>'
        f'</a:p></p:txBody>'
        f'</p:sp>'
    )
    return left_box + mid_box + right_box + sld_num


def _placeholder_xml(
    sp_id: int,
    name: str,
    ph_type: str,
    ph_idx: Optional[int],
    x: int,
    y: int,
    cx: int,
    cy: int,
    prompt_text: str,
    *,
    fill_hex: Optional[str] = None,
    border_hex: Optional[str] = None,
    dashed: bool = False,
    text_hex: str = C_DARK,
    font_pt: int = 18,
    bold: bool = False,
    align: str = "l",
    anchor: str = "t",
    rounded: bool = False,
    shadow: bool = False,
    no_bullet: bool = False,
) -> str:
    ph_attrs = f' type="{ph_type}"' if ph_type else ""
    if ph_idx is not None:
        ph_attrs += f' idx="{ph_idx}"'
    prst = "roundRect" if rounded else "rect"
    av_lst = '<a:avLst><a:gd name="adj" fmla="val 6500"/></a:avLst>' if rounded else "<a:avLst/>"
    fill = f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>' if fill_hex else "<a:noFill/>"
    dash_xml = '<a:prstDash val="dash"/>' if dashed else ""
    ln = (
        f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill>{dash_xml}</a:ln>'
        if border_hex
        else "<a:ln><a:noFill/></a:ln>"
    )
    effect = _shadow_xml() if shadow else ""
    b_attr = ' b="1"' if bold else ""
    bu_none = "<a:buNone/>" if no_bullet else ""
    l_ins = "140000" if (fill_hex or border_hex) else "91440"
    t_ins = "80000" if (fill_hex or border_hex) else "45720"
    return (
        f'<p:sp>'
        f'<p:nvSpPr><p:cNvPr id="{sp_id}" name="{_x(name)}"/>'
        f'<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
        f'<p:nvPr><p:ph{ph_attrs}/></p:nvPr></p:nvSpPr>'
        f'<p:spPr>'
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="{prst}">{av_lst}</a:prstGeom>{fill}{ln}{effect}'
        f'</p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" anchor="{anchor}" lIns="{l_ins}" rIns="{l_ins}" tIns="{t_ins}" bIns="{t_ins}"/>'
        f'<a:lstStyle/>'
        f'<a:p><a:pPr algn="{align}">{bu_none}</a:pPr>'
        f'<a:r><a:rPr lang="zh-CN" sz="{font_pt * 100}"{b_attr} dirty="0">'
        f'<a:solidFill><a:srgbClr val="{text_hex}"/></a:solidFill>{_font_xml()}</a:rPr>'
        f'<a:t>{_x(prompt_text)}</a:t></a:r></a:p>'
        f'</p:txBody>'
        f'</p:sp>'
    )


def _build_theme_xml() -> str:
    return XML_DECL + f"""<a:theme xmlns:a="{NS_A}" name="ShanghaiTech Crimson">
  <a:themeElements>
    <a:clrScheme name="ShanghaiTech">
      <a:dk1><a:srgbClr val="{C_DARK}"/></a:dk1>
      <a:lt1><a:srgbClr val="{C_WHITE}"/></a:lt1>
      <a:dk2><a:srgbClr val="{C_GRAY}"/></a:dk2>
      <a:lt2><a:srgbClr val="{C_LIGHT}"/></a:lt2>
      <a:accent1><a:srgbClr val="{C_PRIMARY}"/></a:accent1>
      <a:accent2><a:srgbClr val="{C_DEEP}"/></a:accent2>
      <a:accent3><a:srgbClr val="{C_MID}"/></a:accent3>
      <a:accent4><a:srgbClr val="{C_ORANGE}"/></a:accent4>
      <a:accent5><a:srgbClr val="{C_GRAY}"/></a:accent5>
      <a:accent6><a:srgbClr val="{C_LIGHT}"/></a:accent6>
      <a:hlink><a:srgbClr val="{C_PRIMARY}"/></a:hlink>
      <a:folHlink><a:srgbClr val="{C_DEEP}"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="ShanghaiTech">
      <a:majorFont>
        <a:latin typeface="{FONT_LATIN}"/>
        <a:ea typeface="{FONT_EA}"/>
        <a:cs typeface="{FONT_LATIN}"/>
      </a:majorFont>
      <a:minorFont>
        <a:latin typeface="{FONT_LATIN}"/>
        <a:ea typeface="{FONT_EA}"/>
        <a:cs typeface="{FONT_LATIN}"/>
      </a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="ShanghaiTech">
      <a:fillStyleLst>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
      </a:fillStyleLst>
      <a:lnStyleLst>
        <a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>
        <a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>
        <a:ln w="25400"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>
      </a:lnStyleLst>
      <a:effectStyleLst>
        <a:effectStyle><a:effectLst/></a:effectStyle>
        <a:effectStyle><a:effectLst/></a:effectStyle>
        <a:effectStyle>{_shadow_xml()}</a:effectStyle>
      </a:effectStyleLst>
      <a:bgFillStyleLst>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
      </a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
  <a:objectDefaults/>
  <a:extraClrSchemeLst/>
</a:theme>
"""


def _build_slide_master_xml(author: str, short_title: str, institute: str) -> str:
    layout_id_list = "\n".join(
        f'    <p:sldLayoutId id="{2147483649 + idx}" r:id="rId{idx + 1}"/>'
        for idx in range(len(LAYOUT_SPECS))
    )
    footer_shapes = _master_footer_xml(author, short_title, institute)
    return XML_DECL + f"""<p:sldMaster xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}">
  <p:cSld>
    <p:bg>
      <p:bgPr>
        <a:solidFill><a:srgbClr val="{C_WHITE}"/></a:solidFill>
        <a:effectLst/>
      </p:bgPr>
    </p:bg>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>
      </p:grpSpPr>
      {footer_shapes}
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst>
{layout_id_list}
  </p:sldLayoutIdLst>
  <p:txStyles>
    <p:titleStyle>
      <a:lvl1pPr algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" latinLnBrk="0" hangingPunct="1">
        <a:buNone/>
        <a:defRPr sz="2400" b="1" kern="1200">
          <a:solidFill><a:srgbClr val="{C_PRIMARY}"/></a:solidFill>
          {_font_xml()}
        </a:defRPr>
      </a:lvl1pPr>
    </p:titleStyle>
    <p:bodyStyle>
      <a:lvl1pPr marL="342900" indent="-228600" algn="l" defTabSz="914400" eaLnBrk="1" hangingPunct="1">
        <a:lnSpc><a:spcPct val="125000"/></a:lnSpc>
        <a:spcBef><a:spcPts val="800"/></a:spcBef>
        <a:buClr><a:srgbClr val="{C_PRIMARY}"/></a:buClr>
        <a:buSzPct val="85000"/>
        <a:buFont typeface="{FONT_EA}"/>
        <a:buChar char="■"/>
        <a:defRPr sz="1600" kern="1200">
          <a:solidFill><a:srgbClr val="{C_DARK}"/></a:solidFill>
          {_font_xml()}
        </a:defRPr>
      </a:lvl1pPr>
      <a:lvl2pPr marL="742950" indent="-228600" algn="l" defTabSz="914400" eaLnBrk="1" hangingPunct="1">
        <a:lnSpc><a:spcPct val="120000"/></a:lnSpc>
        <a:spcBef><a:spcPts val="500"/></a:spcBef>
        <a:buClr><a:srgbClr val="{C_ORANGE}"/></a:buClr>
        <a:buSzPct val="85000"/>
        <a:buFont typeface="{FONT_EA}"/>
        <a:buChar char="▶"/>
        <a:defRPr sz="1400" kern="1200">
          <a:solidFill><a:srgbClr val="{C_GRAY}"/></a:solidFill>
          {_font_xml()}
        </a:defRPr>
      </a:lvl2pPr>
      <a:lvl3pPr marL="1143000" indent="-228600" algn="l" defTabSz="914400" eaLnBrk="1" hangingPunct="1">
        <a:buClr><a:srgbClr val="{C_GRAY}"/></a:buClr>
        <a:buChar char="•"/>
        <a:defRPr sz="1300">
          <a:solidFill><a:srgbClr val="{C_GRAY}"/></a:solidFill>
          {_font_xml()}
        </a:defRPr>
      </a:lvl3pPr>
    </p:bodyStyle>
    <p:otherStyle>
      <a:defPPr><a:defRPr lang="zh-CN" sz="1400"><a:solidFill><a:srgbClr val="{C_DARK}"/></a:solidFill>{_font_xml()}</a:defRPr></a:defPPr>
    </p:otherStyle>
  </p:txStyles>
</p:sldMaster>
"""


def _build_slide_layout_xml(layout_num: int, name: str, layout_type: str, sections: List[str]) -> str:
    shapes: List[str] = []

    if layout_num == 1:
        # Layout 1: Title Slide (blank top crimson bar, shadowed rounded crimson banner, centered metadata, NO logo)
        shapes.append(_top_section_bar_xml(sections, blank=True))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Title Banner", ph_type="ctrTitle", ph_idx=None,
                x=685800, y=1371600, cx=10820400, cy=1645920,
                prompt_text="单击此处编辑主标题",
                fill_hex=C_PRIMARY, text_hex=C_WHITE, font_pt=26, bold=True,
                align="ctr", anchor="ctr", rounded=True, shadow=True, no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=3, name="Cover Metadata", ph_type="subTitle", ph_idx=1,
                x=2057400, y=3474720, cx=8077200, cy=2377440,
                prompt_text="作者姓名 / 邮箱 / ShanghaiTech University / 日期",
                text_hex=C_DARK, font_pt=16, align="ctr", anchor="t", no_bullet=True,
            )
        )
    elif layout_num == 2:
        # Layout 2: TOC / Outline
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Slide Title", ph_type="title", ph_idx=None,
                x=411480, y=411480, cx=11369040, cy=594360,
                prompt_text="目录", text_hex=C_PRIMARY, font_pt=24, bold=True,
                align="l", anchor="ctr", no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=3, name="TOC Content", ph_type="body", ph_idx=1,
                x=685800, y=1234440, cx=10820400, cy=4937760,
                prompt_text="单击此处编辑目录章节", text_hex=C_DARK, font_pt=18,
            )
        )
    elif layout_num in (3, 10):
        # Layout 3 (Section Divider) & Layout 10 (Thank You)
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        prompt = "单击此处编辑章节标题" if layout_num == 3 else "感谢聆听"
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Center Banner", ph_type="title", ph_idx=None,
                x=685800, y=2514600, cx=10820400, cy=1280160,
                prompt_text=prompt, fill_hex=C_PRIMARY, text_hex=C_WHITE,
                font_pt=26 if layout_num == 3 else 28, bold=True,
                align="ctr", anchor="ctr", rounded=True, shadow=True, no_bullet=True,
            )
        )
    elif layout_num == 4:
        # Layout 4: Single Column Content (also used for References)
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Slide Title", ph_type="title", ph_idx=None,
                x=411480, y=411480, cx=11369040, cy=594360,
                prompt_text="单击此处编辑单行主标题", text_hex=C_PRIMARY, font_pt=24, bold=True,
                align="l", anchor="ctr", no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=3, name="Main Content", ph_type="body", ph_idx=1,
                x=548640, y=1188720, cx=11094720, cy=5029200,
                prompt_text="单击此处编辑正文要点", text_hex=C_DARK, font_pt=17,
            )
        )
    elif layout_num == 5:
        # Layout 5: Two Columns (also used for Appendix Related Work detail slides)
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Slide Title", ph_type="title", ph_idx=None,
                x=411480, y=411480, cx=11369040, cy=594360,
                prompt_text="单击此处编辑单行主标题", text_hex=C_PRIMARY, font_pt=24, bold=True,
                align="l", anchor="ctr", no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=3, name="Left Column", ph_type="body", ph_idx=1,
                x=548640, y=1188720, cx=5486400, cy=5029200,
                prompt_text="左栏：插入示意图、论文原图或图表", text_hex=C_DARK, font_pt=15,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=4, name="Right Column", ph_type="body", ph_idx=2,
                x=6309360, y=1188720, cx=5334000, cy=5029200,
                prompt_text="右栏：核心思路与局限剖析", text_hex=C_DARK, font_pt=16,
            )
        )
    elif layout_num == 6:
        # Layout 6: Scientific Problem & Objectives (unified with Three-Part Research style:
        # Left trade-off/mechanism figure + Right sharp analysis with superscripts + Bottom crimson problem box)
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Slide Title", ph_type="title", ph_idx=None,
                x=411480, y=411480, cx=11369040, cy=548640,
                prompt_text="核心科学问题：一句话点明核心矛盾与权衡",
                text_hex=C_PRIMARY, font_pt=24, bold=True, align="l", anchor="ctr", no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=3, name="Problem Figure Zone", ph_type="body", ph_idx=1,
                x=457200, y=1143000, cx=5486400, cy=4023360,
                prompt_text="左区：插入帕累托权衡图、机理冲突图或预实验数据图",
                fill_hex=C_WHITE, border_hex=C_GRAY_BORDER, text_hex=C_GRAY, font_pt=14,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=4, name="Problem Analysis Zone", ph_type="body", ph_idx=2,
                x=6248400, y=1143000, cx=5486400, cy=4023360,
                prompt_text="右区：2–3 条核心痛点与科学假说剖析（支持上标引用 [1,2]）",
                text_hex=C_DARK, font_pt=16,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=5, name="Core Scientific Problem Box", ph_type="body", ph_idx=3,
                x=457200, y=5349240, cx=11277600, cy=960120,
                prompt_text="【拟解决的核心科学问题】正常黑字 + 少量上科大红高亮核心矛盾（满足国自然五特征）",
                fill_hex=C_TINT, border_hex=C_PRIMARY, text_hex=C_DARK, font_pt=15, bold=True,
                align="l", anchor="ctr", no_bullet=True,
            )
        )
    elif layout_num == 7:
        # Layout 7: Related Work Summary Table (with hyperlink jumps to Appendix detail slides)
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Slide Title", ph_type="title", ph_idx=None,
                x=411480, y=411480, cx=11369040, cy=548640,
                prompt_text="国内外研究现状总览（点击方案名可跳转附录详述）",
                text_hex=C_PRIMARY, font_pt=24, bold=True, align="l", anchor="ctr", no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=3, name="Related Work Table Area", ph_type="body", ph_idx=1,
                x=457200, y=1143000, cx=11277600, cy=4206240,
                prompt_text="在此放置研究现状对比总表（支持超链接跳转至感谢页后的附录详述页）",
                text_hex=C_DARK, font_pt=15,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=4, name="Research Gap Summary", ph_type="body", ph_idx=2,
                x=457200, y=5532120, cx=11277600, cy=777240,
                prompt_text="【现有工作共性局限】一句话总结研究空白，自然引出本文方案",
                fill_hex=C_TINT, border_hex=C_BORDER, text_hex=C_DARK, font_pt=15, bold=True,
                align="ctr", anchor="ctr", no_bullet=True,
            )
        )
    elif layout_num == 8:
        # Layout 8: Technical Roadmap — 3-Column Vertical Swimlane Topology (matching 640.jpg!)
        # Left Column (研究框架 ↓) | Center Column (研究内容 dashed horizontal boxes) | Right Column (研究方法)
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Slide Title", ph_type="title", ph_idx=None,
                x=411480, y=384048, cx=11369040, cy=502920,
                prompt_text="总体技术路线",
                text_hex=C_PRIMARY, font_pt=23, bold=True, align="l", anchor="ctr", no_bullet=True,
            )
        )
        # 3 Swimlane Column Headers
        col_x = [411480, 2331720, 9555480]
        col_w = [1737360, 7040880, 2225040]
        col_titles = ["研究框架", "研究内容", "研究方法"]
        for c_idx in range(3):
            shapes.append(
                _rect_shape_xml(
                    sp_id=30 + c_idx,
                    name=f"Swimlane Header {c_idx + 1}",
                    x=col_x[c_idx],
                    y=932688,
                    cx=col_w[c_idx],
                    cy=384048,
                    fill_hex=C_PRIMARY if c_idx == 1 else C_DEEP,
                    text=col_titles[c_idx],
                    text_hex=C_WHITE,
                    font_pt=13,
                    bold=True,
                    align="ctr",
                    prst="roundRect",
                )
            )
        # 4 Vertical Rows aligned strictly across the 3 swimlanes
        row_labels = ["提出问题", "分析问题", "解决问题", "验证总结"]
        row_y0 = 1417320
        row_h = 1097280
        row_gap = 146304
        ph_counter = 1
        sp_counter = 3
        for r_idx, r_label in enumerate(row_labels):
            ry = row_y0 + r_idx * (row_h + row_gap)
            # Left swimlane: framework stage node (chevron/rounded badge) + downward arrow to next row
            shapes.append(
                _rect_shape_xml(
                    sp_id=40 + r_idx,
                    name=f"Framework Stage {r_idx + 1}",
                    x=col_x[0],
                    y=ry + 182880,
                    cx=col_w[0],
                    cy=731520,
                    fill_hex=C_PRIMARY if r_idx in (0, 2) else C_MID,
                    text=r_label,
                    text_hex=C_WHITE,
                    font_pt=13,
                    bold=True,
                    align="ctr",
                    prst="roundRect",
                )
            )
            if r_idx < len(row_labels) - 1:
                shapes.append(
                    _rect_shape_xml(
                        sp_id=50 + r_idx,
                        name=f"Framework Arrow {r_idx + 1}",
                        x=col_x[0] + (col_w[0] - 228600) // 2,
                        y=ry + 932688,
                        cx=228600,
                        cy=274320,
                        fill_hex=C_DEEP,
                        text="",
                        prst="downArrow",
                    )
                )
            # Center swimlane: dashed grouping box placeholder for Research Content module
            shapes.append(
                _placeholder_xml(
                    sp_id=sp_counter,
                    name=f"Roadmap Content Row {r_idx + 1}",
                    ph_type="body",
                    ph_idx=ph_counter,
                    x=col_x[1],
                    y=ry,
                    cx=col_w[1],
                    cy=row_h,
                    prompt_text=f"研究内容模块 {r_idx + 1}（横向细分要点 / 箭头流向）",
                    fill_hex=C_WHITE if r_idx % 2 == 0 else C_LIGHT,
                    border_hex=C_DASH_BORDER,
                    dashed=True,
                    text_hex=C_DARK,
                    font_pt=13,
                    align="l",
                    anchor="ctr",
                    rounded=True,
                    no_bullet=True,
                )
            )
            sp_counter += 1
            ph_counter += 1
            # Right swimlane: corresponding Research Methods card
            shapes.append(
                _placeholder_xml(
                    sp_id=sp_counter,
                    name=f"Roadmap Method Row {r_idx + 1}",
                    ph_type="body",
                    ph_idx=ph_counter,
                    x=col_x[2],
                    y=ry,
                    cx=col_w[2],
                    cy=row_h,
                    prompt_text=f"对应研究方法 {r_idx + 1}",
                    fill_hex=C_TINT,
                    border_hex=C_BORDER,
                    text_hex=C_DARK,
                    font_pt=12,
                    align="ctr",
                    anchor="ctr",
                    rounded=True,
                    no_bullet=True,
                )
            )
            sp_counter += 1
            ph_counter += 1
    elif layout_num == 9:
        # Layout 9: Three-Part Research Content (Top Approach Theme -> Middle Dual Visuals -> Bottom Outcome Bar)
        shapes.append(_top_section_bar_xml(sections, active_idx=None))
        shapes.append(
            _placeholder_xml(
                sp_id=2, name="Slide Title", ph_type="title", ph_idx=None,
                x=411480, y=411480, cx=11369040, cy=548640,
                prompt_text="研究内容 N：一句话概括本页核心突破",
                text_hex=C_PRIMARY, font_pt=24, bold=True, align="l", anchor="ctr", no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=3, name="Top Approach Statement", ph_type="body", ph_idx=1,
                x=457200, y=1024128, cx=11277600, cy=777240,
                prompt_text="【具体怎么做（主题句）】正常黑字陈述核心思路，少量上科大红加粗高亮关键词",
                fill_hex=C_WHITE, border_hex=C_GRAY_BORDER, text_hex=C_DARK,
                font_pt=15, bold=True, align="l", anchor="ctr", no_bullet=True,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=4, name="Middle Left Showcase", ph_type="body", ph_idx=2,
                x=457200, y=1920240, cx=5486400, cy=3520440,
                prompt_text="中左展示区：插入指标三线表、架构图或算法流程图",
                text_hex=C_DARK, font_pt=15,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=5, name="Middle Right Showcase", ph_type="body", ph_idx=3,
                x=6248400, y=1920240, cx=5486400, cy=3520440,
                prompt_text="中右展示区：插入对比图表、实物截图或关键公式",
                text_hex=C_DARK, font_pt=15,
            )
        )
        shapes.append(
            _placeholder_xml(
                sp_id=6, name="Bottom Summary Bar", ph_type="body", ph_idx=4,
                x=457200, y=5568696, cx=11277600, cy=731520,
                prompt_text="【预期效果 / 创新性 / 国内外水平】简短拔高总结句，核心指标用上科大红加粗",
                fill_hex=C_TINT, border_hex=C_BORDER, text_hex=C_DARK,
                font_pt=15, bold=True, align="ctr", anchor="ctr", no_bullet=True,
            )
        )

    return XML_DECL + f"""<p:sldLayout xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}" type="{layout_type}" preserve="1">
  <p:cSld name="{_x(name)}">
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>
      </p:grpSpPr>
      {"".join(shapes)}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>
"""


def _run_xml(
    text: str,
    *,
    font_pt: Optional[int] = None,
    bold: bool = False,
    italic: bool = False,
    color_hex: Optional[str] = None,
    latin: str = FONT_LATIN,
    superscript: bool = False,
    subscript: bool = False,
    hlink_rid: Optional[str] = None,
) -> str:
    sz = f' sz="{font_pt * 100}"' if font_pt is not None else ""
    b = ' b="1"' if bold else ""
    i = ' i="1"' if italic else ""
    base = ' baseline="30000"' if superscript else (' baseline="-25000"' if subscript else "")
    clr = f'<a:solidFill><a:srgbClr val="{color_hex}"/></a:solidFill>' if color_hex else ""
    hlink = f'<a:hlinkClick r:id="{hlink_rid}" action="ppaction://hlinksldjump"/>' if hlink_rid else ""
    return f'<a:r><a:rPr lang="zh-CN"{sz}{b}{i}{base} dirty="0">{clr}{_font_xml(latin=latin)}{hlink}</a:rPr><a:t>{_x(text)}</a:t></a:r>'


def _paragraph_xml(
    text: str,
    *,
    level: int = 0,
    font_pt: Optional[int] = None,
    bold: bool = False,
    color_hex: Optional[str] = None,
    align: Optional[str] = None,
    no_bullet: bool = False,
    latin: str = FONT_LATIN,
    space_before_pt: Optional[int] = None,
    runs_xml: Optional[str] = None,
) -> str:
    lvl_attr = f' lvl="{level}"' if level > 0 else ""
    algn_attr = f' algn="{align}"' if align else ""
    spc = f'<a:spcBef><a:spcPts val="{space_before_pt * 100}"/></a:spcBef>' if space_before_pt is not None else ""
    bu = "<a:buNone/>" if no_bullet else ""
    content = runs_xml if runs_xml is not None else _run_xml(
        text, font_pt=font_pt, bold=bold, color_hex=color_hex, latin=latin
    )
    return f'<a:p><a:pPr{lvl_attr}{algn_attr}>{spc}{bu}</a:pPr>{content}</a:p>'


def _slide_placeholder_content_xml(
    sp_id: int,
    name: str,
    ph_type: str,
    ph_idx: Optional[int],
    paragraphs_xml: str,
) -> str:
    ph_attrs = f' type="{ph_type}"' if ph_type else ""
    if ph_idx is not None:
        ph_attrs += f' idx="{ph_idx}"'
    return (
        f'<p:sp>'
        f'<p:nvSpPr><p:cNvPr id="{sp_id}" name="{_x(name)}"/>'
        f'<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
        f'<p:nvPr><p:ph{ph_attrs}/></p:nvPr></p:nvSpPr>'
        f'<p:spPr/>'
        f'<p:txBody><a:bodyPr/><a:lstStyle/>{paragraphs_xml}</p:txBody>'
        f'</p:sp>'
    )


def _table_cell_xml(
    runs_xml: str,
    *,
    fill_hex: Optional[str] = None,
    top_border: Optional[Tuple[int, str]] = None,
    bottom_border: Optional[Tuple[int, str]] = None,
    align: str = "l",
) -> str:
    fill = f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>' if fill_hex else '<a:noFill/>'
    ln_t = (
        f'<a:lnT w="{top_border[0]}"><a:solidFill><a:srgbClr val="{top_border[1]}"/></a:solidFill></a:lnT>'
        if top_border
        else '<a:lnT><a:noFill/></a:lnT>'
    )
    ln_b = (
        f'<a:lnB w="{bottom_border[0]}"><a:solidFill><a:srgbClr val="{bottom_border[1]}"/></a:solidFill></a:lnB>'
        if bottom_border
        else '<a:lnB><a:noFill/></a:lnB>'
    )
    return (
        f'<a:tc>'
        f'<a:txBody><a:bodyPr anchor="ctr" lIns="91440" rIns="91440" tIns="54864" bIns="54864"/><a:lstStyle/>'
        f'<a:p><a:pPr algn="{align}"><a:buNone/></a:pPr>{runs_xml}</a:p></a:txBody>'
        f'<a:tcPr anchor="ctr"><a:lnL><a:noFill/></a:lnL><a:lnR><a:noFill/></a:lnR>{ln_t}{ln_b}{fill}</a:tcPr>'
        f'</a:tc>'
    )


def _related_work_table_xml(sp_id: int, appendix_rid: str, refs_rid: str) -> str:
    """Native PowerPoint booktabs-style 3-line Related Work summary table with subtle text hyperlinks."""
    col_widths = [2926080, 4023360, 4328160]  # total 11277600 (3 clean columns, no loud action column)
    grid = "".join(f'<a:gridCol w="{w}"/>' for w in col_widths)

    headers = ["代表工作", "核心思路", "目标场景局限"]
    header_cells = "".join(
        _table_cell_xml(
            _run_xml(h, font_pt=14, bold=True, color_hex=C_WHITE),
            fill_hex=C_PRIMARY,
            top_border=(19050, C_PRIMARY),
            bottom_border=(12700, C_PRIMARY),
            align="l",
        )
        for h in headers
    )

    rows_data = [
        ("代表方案 A (Venue'24)", "[1]", "简述该类方法的核心技术路线与设计思想", "指出其在目标场景下的关键瓶颈或适用前提局限", True),
        ("代表方案 B (Venue'23)", "[2]", "简述第二类主流基线方法的主要机制", "指出其在开销、精度或扩展性方面的核心短板", False),
        ("传统基线方法 C", "[3]", "简述经典传统方案的基本实现方式", "指出其在复杂工况或大规模任务下的性能退化", False),
    ]

    row_xmls = [f'<a:tr h="548640">{header_cells}</a:tr>']
    for r_idx, (name, cite, idea, limit, has_appendix) in enumerate(rows_data):
        bg = C_LIGHT if r_idx % 2 == 1 else C_WHITE
        bot = (19050, C_PRIMARY) if r_idx == len(rows_data) - 1 else (6350, C_GRAY_BORDER)
        if has_appendix:
            name_runs = (
                _run_xml(name, font_pt=13, bold=True, color_hex=C_DARK, hlink_rid=appendix_rid)
                + _run_xml(" ↗", font_pt=10, color_hex=C_GRAY, hlink_rid=appendix_rid)
                + _run_xml(f" {cite}", font_pt=11, color_hex=C_PRIMARY, superscript=True, hlink_rid=refs_rid)
            )
        else:
            name_runs = (
                _run_xml(name, font_pt=13, bold=True, color_hex=C_DARK)
                + _run_xml(f" {cite}", font_pt=11, color_hex=C_PRIMARY, superscript=True, hlink_rid=refs_rid)
            )
        cells = (
            _table_cell_xml(name_runs, fill_hex=bg, bottom_border=bot, align="l")
            + _table_cell_xml(_run_xml(idea, font_pt=13, color_hex=C_DARK), fill_hex=bg, bottom_border=bot, align="l")
            + _table_cell_xml(_run_xml(limit, font_pt=13, color_hex=C_DARK), fill_hex=bg, bottom_border=bot, align="l")
        )
        row_xmls.append(f'<a:tr h="914400">{cells}</a:tr>')

    return (
        f'<p:graphicFrame>'
        f'<p:nvGraphicFramePr><p:cNvPr id="{sp_id}" name="Related Work Summary Table"/>'
        f'<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="457200" y="1234440"/><a:ext cx="11277600" cy="3474720"/></p:xfrm>'
        f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid}</a:tblGrid>{"".join(row_xmls)}</a:tbl>'
        f'</a:graphicData></a:graphic>'
        f'</p:graphicFrame>'
    )


def _wrap_slide_xml(shapes_xml: str) -> str:
    return XML_DECL + f"""<p:sld xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>
      </p:grpSpPr>
      {shapes_xml}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>
"""


def _build_starter_slides(
    *,
    title: str,
    subtitle: str,
    author: str,
    email: str,
    institute: str,
    date_str: str,
    sections: List[str],
) -> List[Tuple[int, str, List[Tuple[str, str]]]]:
    """Return list of (layout_num, slide_xml, extra_slide_jump_rels[(rid, target_slide)])."""
    slides: List[Tuple[int, str, List[Tuple[str, str]]]] = []
    sec2_idx = 1 if len(sections) > 1 else 0
    sec3_idx = 2 if len(sections) > 2 else sec2_idx
    last_idx = len(sections) - 1 if sections else None

    # Slide 1: Cover (Layout 1)
    title_paras = _paragraph_xml(title, font_pt=26, bold=True, color_hex=C_WHITE, align="ctr", no_bullet=True)
    if subtitle:
        title_paras += _paragraph_xml(subtitle, font_pt=16, color_hex=C_WHITE, align="ctr", no_bullet=True, space_before_pt=10)
    meta_paras = _paragraph_xml(author, font_pt=18, bold=True, color_hex=C_DARK, align="ctr", no_bullet=True)
    if email:
        meta_paras += _paragraph_xml(email, font_pt=14, color_hex=C_GRAY, align="ctr", no_bullet=True, latin=FONT_MONO, space_before_pt=6)
    meta_paras += _paragraph_xml(institute, font_pt=14, color_hex=C_DARK, align="ctr", no_bullet=True, space_before_pt=14)
    meta_paras += _paragraph_xml(date_str, font_pt=15, color_hex=C_DARK, align="ctr", no_bullet=True, space_before_pt=14)
    slides.append((
        1,
        _wrap_slide_xml(
            _slide_placeholder_content_xml(2, "Title Banner", "ctrTitle", None, title_paras)
            + _slide_placeholder_content_xml(3, "Cover Metadata", "subTitle", 1, meta_paras)
        ),
        [],
    ))

    # Slide 2: TOC (Layout 2)
    toc_paras = ""
    for idx, sec in enumerate(sections, start=1):
        toc_paras += _paragraph_xml(f"{idx}.  {sec}", level=0, font_pt=19, bold=True, color_hex=C_DARK, space_before_pt=10)
        toc_paras += _paragraph_xml("子主题占位（按需修改或删除）", level=1, font_pt=14, color_hex=C_GRAY, space_before_pt=3)
    slides.append((
        2,
        _wrap_slide_xml(
            _slide_placeholder_content_xml(2, "Slide Title", "title", None, _paragraph_xml("目录", no_bullet=True))
            + _slide_placeholder_content_xml(3, "TOC Content", "body", 1, toc_paras)
        ),
        [],
    ))

    # Slide 3: Section Divider (Layout 3)
    first_sec = sections[0] if sections else "研究背景与科学问题"
    slides.append((
        3,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=0, start_id=60)
            + _slide_placeholder_content_xml(
                2, "Center Banner", "title", None,
                _paragraph_xml(first_sec, font_pt=28, bold=True, color_hex=C_WHITE, align="ctr", no_bullet=True),
            )
        ),
        [],
    ))

    # Slide 4: Scientific Problem (Layout 6 — generic academic example)
    s4_fig = (
        _paragraph_xml("【左区：权衡曲线 / 机理冲突图 / 预实验数据图】", font_pt=14, bold=True, color_hex=C_PRIMARY, align="ctr", no_bullet=True, space_before_pt=24)
        + _paragraph_xml("可视化展示现有方案的性能边界与本文拟突破的目标区间。", font_pt=13, color_hex=C_GRAY, align="ctr", no_bullet=True, space_before_pt=10)
    )
    s4_right = (
        _paragraph_xml(
            "", level=0,
            runs_xml=(
                _run_xml("关键现象与瓶颈：", font_pt=16, bold=True, color_hex=C_DARK)
                + _run_xml("概括目标场景下的核心制约因素与现有缺陷", font_pt=16, color_hex=C_DARK)
                + _run_xml("[1,2]", font_pt=12, color_hex=C_PRIMARY, superscript=True, hlink_rid="rId2")
                + _run_xml("。", font_pt=16, color_hex=C_DARK)
            ),
        )
        + _paragraph_xml(
            "", level=0, space_before_pt=12,
            runs_xml=(
                _run_xml("核心权衡矛盾：", font_pt=16, bold=True, color_hex=C_DARK)
                + _run_xml("说明指标 A（如开销/复杂度）与指标 B（如精度/时延）之间难以兼顾的根源。", font_pt=16, color_hex=C_DARK)
            ),
        )
        + _paragraph_xml(
            "", level=0, space_before_pt=12,
            runs_xml=(
                _run_xml("预实验支撑：", font_pt=16, bold=True, color_hex=C_DARK)
                + _run_xml("结合自身预实验结果与国内外现状，推导出拟验证的科学假说。", font_pt=16, color_hex=C_DARK)
            ),
        )
    )
    s4_bottom = _paragraph_xml(
        "", no_bullet=True,
        runs_xml=(
            _run_xml("核心科学问题：", font_pt=15, bold=True, color_hex=C_PRIMARY)
            + _run_xml("如何在", font_pt=15, bold=True, color_hex=C_DARK)
            + _run_xml("关键约束条件", font_pt=15, bold=True, color_hex=C_PRIMARY)
            + _run_xml("下，解耦核心矛盾并实现面向复杂工况的高效精准求解？", font_pt=15, bold=True, color_hex=C_DARK)
        ),
    )
    slides.append((
        6,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=0, start_id=60)
            + _slide_placeholder_content_xml(2, "Slide Title", "title", None, _paragraph_xml("核心科学问题与研究目标", no_bullet=True))
            + _slide_placeholder_content_xml(3, "Problem Figure Zone", "body", 1, s4_fig)
            + _slide_placeholder_content_xml(4, "Problem Analysis Zone", "body", 2, s4_right)
            + _slide_placeholder_content_xml(5, "Core Scientific Problem Box", "body", 3, s4_bottom)
        ),
        [("rId2", "slide9.xml")],
    ))

    # Slide 5: Related Work Summary Table (Layout 7 — subtle text hyperlinks to Appendix & References)
    s5_gap = _paragraph_xml(
        "", align="ctr", no_bullet=True,
        runs_xml=(
            _run_xml("研究现状小结：现有工作难以同时满足", font_pt=15, bold=True, color_hex=C_DARK)
            + _run_xml("关键需求一、关键需求二与关键需求三", font_pt=15, bold=True, color_hex=C_PRIMARY)
            + _run_xml("，亟需提出新机制。", font_pt=15, bold=True, color_hex=C_DARK)
        ),
    )
    slides.append((
        7,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=sec2_idx, start_id=60)
            + _slide_placeholder_content_xml(2, "Slide Title", "title", None, _paragraph_xml("国内外研究现状总览", no_bullet=True))
            + _related_work_table_xml(sp_id=70, appendix_rid="rId2", refs_rid="rId3")
            + _slide_placeholder_content_xml(4, "Research Gap Summary", "body", 2, s5_gap)
        ),
        [("rId2", "slide11.xml"), ("rId3", "slide9.xml")],
    ))

    # Slide 6: Technical Roadmap (Layout 8 — 3-Column Vertical Swimlane Topology)
    roadmap_contents = [
        ("现状剖析与问题凝练", "文献调研与差距分析  →  预实验规律发现  →  核心科学问题提出"),
        ("研究内容一：理论建模与机理分析", "约束条件刻画  →  理论边界推导  →  核心模型构建"),
        ("研究内容二：关键算法与机制设计", "创新机制设计  →  高效求解算法  →  协同优化策略"),
        ("实验验证与综合评估", "基准平台搭建  →  对比与消融实验  →  原型应用与成果产出"),
    ]
    roadmap_methods = [
        "文献计量分析\n预实验剖析\n需求建模",
        "理论分析方法\n数学建模\n复杂度分析",
        "核心算法设计\n系统架构优化\n自适应调度",
        "对比评测实验\n消融与鲁棒性\n原型系统验证",
    ]
    rm_shapes = [
        _top_section_bar_xml(sections, active_idx=sec2_idx, start_id=60),
        _slide_placeholder_content_xml(2, "Slide Title", "title", None, _paragraph_xml("总体技术路线", no_bullet=True)),
    ]
    ph_id = 1
    sp_id = 3
    for r_idx in range(4):
        c_title, c_flow = roadmap_contents[r_idx]
        c_paras = (
            _paragraph_xml(c_title, font_pt=13, bold=True, color_hex=C_PRIMARY, no_bullet=True)
            + _paragraph_xml(c_flow, font_pt=12, color_hex=C_DARK, no_bullet=True, space_before_pt=4)
        )
        rm_shapes.append(_slide_placeholder_content_xml(sp_id, f"Roadmap Content Row {r_idx + 1}", "body", ph_id, c_paras))
        sp_id += 1
        ph_id += 1

        m_paras = "".join(
            _paragraph_xml(line, font_pt=12, color_hex=C_DARK, align="ctr", no_bullet=True, space_before_pt=2 if i > 0 else 0)
            for i, line in enumerate(roadmap_methods[r_idx].splitlines())
        )
        rm_shapes.append(_slide_placeholder_content_xml(sp_id, f"Roadmap Method Row {r_idx + 1}", "body", ph_id, m_paras))
        sp_id += 1
        ph_id += 1
    slides.append((8, _wrap_slide_xml("".join(rm_shapes)), []))

    # Slide 7: Three-Part Research Content (Layout 9 — generic template text)
    s7_top = _paragraph_xml(
        "", no_bullet=True,
        runs_xml=(
            _run_xml("研究思路：针对上述核心瓶颈，提出", font_pt=15, bold=True, color_hex=C_DARK)
            + _run_xml("核心方法 / 机制名称", font_pt=15, bold=True, color_hex=C_PRIMARY)
            + _run_xml("，在不牺牲关键约束的前提下完成原理性突破（详细内容可在后 2–3 页展开）。", font_pt=15, bold=True, color_hex=C_DARK)
        ),
    )
    s7_left = (
        _paragraph_xml("【中左展示区：关键指标表 / 架构图】", font_pt=15, bold=True, color_hex=C_PRIMARY, no_bullet=True)
        + _paragraph_xml("• 放置核心性能对比表或架构示意图", font_pt=14, color_hex=C_DARK, no_bullet=True, space_before_pt=8)
        + _paragraph_xml("• 全文字体与字号严格统一", font_pt=14, color_hex=C_GRAY, no_bullet=True, space_before_pt=6)
    )
    s7_right = (
        _paragraph_xml("【中右展示区：实验图 / 原理拆解】", font_pt=15, bold=True, color_hex=C_PRIMARY, no_bullet=True)
        + _paragraph_xml("• 放置高清实验曲线、时序图或公式", font_pt=14, color_hex=C_DARK, no_bullet=True, space_before_pt=8)
        + _paragraph_xml("• 突出与主流基线的直观对比", font_pt=14, color_hex=C_GRAY, no_bullet=True, space_before_pt=6)
    )
    s7_bottom = _paragraph_xml(
        "", align="ctr", no_bullet=True,
        runs_xml=(
            _run_xml("预期效果与水平：相比主流基线实现", font_pt=15, bold=True, color_hex=C_DARK)
            + _run_xml("核心指标显著提升与开销大幅下降", font_pt=15, bold=True, color_hex=C_PRIMARY)
            + _run_xml("，达到领域先进水平。", font_pt=15, bold=True, color_hex=C_DARK)
        ),
    )
    slides.append((
        9,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=sec3_idx, start_id=60)
            + _slide_placeholder_content_xml(2, "Slide Title", "title", None, _paragraph_xml("研究内容一：核心方法总览（三段论示例）", no_bullet=True))
            + _slide_placeholder_content_xml(3, "Top Approach Statement", "body", 1, s7_top)
            + _slide_placeholder_content_xml(4, "Middle Left Showcase", "body", 2, s7_left)
            + _slide_placeholder_content_xml(5, "Middle Right Showcase", "body", 3, s7_right)
            + _slide_placeholder_content_xml(6, "Bottom Summary Bar", "body", 4, s7_bottom)
        ),
        [],
    ))

    # Slide 8: Work Plan / Experiment Detail (Layout 5)
    s8_left = (
        _paragraph_xml("【左栏：实验曲线 / 工作计划甘特图】", font_pt=15, bold=True, color_hex=C_PRIMARY, no_bullet=True)
        + _paragraph_xml("可直接插入主实验结果图、消融实验图或阶段进度甘特图。", font_pt=14, color_hex=C_GRAY, no_bullet=True, space_before_pt=8)
    )
    s8_right = (
        _paragraph_xml("阶段一：完成理论建模与预实验验证", level=0)
        + _paragraph_xml("阶段二：完成核心算法实现与基准评测", level=0)
        + _paragraph_xml("阶段三：完成系统集成、论文撰写与成果总结", level=0)
    )
    slides.append((
        5,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=last_idx, start_id=60)
            + _slide_placeholder_content_xml(2, "Slide Title", "title", None, _paragraph_xml("工作计划与预期成果", no_bullet=True))
            + _slide_placeholder_content_xml(3, "Left Column", "body", 1, s8_left)
            + _slide_placeholder_content_xml(4, "Right Column", "body", 2, s8_right)
        ),
        [],
    ))

    # Slide 9: References (Layout 4 — generic academic citation format)
    refs_paras = (
        _paragraph_xml("[1]  Author A et al., \"Representative Paper Title A,\" Conference / Journal, 2024.", font_pt=14, color_hex=C_DARK, no_bullet=True, space_before_pt=6)
        + _paragraph_xml("[2]  Author B et al., \"Representative Paper Title B,\" Conference / Journal, 2023.", font_pt=14, color_hex=C_DARK, no_bullet=True, space_before_pt=10)
        + _paragraph_xml("[3]  Author C et al., \"Foundational Baseline Method C,\" Conference / Journal, 2022.", font_pt=14, color_hex=C_DARK, no_bullet=True, space_before_pt=10)
    )
    slides.append((
        4,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=last_idx, start_id=60)
            + _slide_placeholder_content_xml(2, "Slide Title", "title", None, _paragraph_xml("参考文献", no_bullet=True))
            + _slide_placeholder_content_xml(3, "Main Content", "body", 1, refs_paras)
        ),
        [],
    ))

    # Slide 10: Thank You (Layout 10)
    slides.append((
        10,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=last_idx, start_id=60)
            + _slide_placeholder_content_xml(
                2, "Center Banner", "title", None,
                _paragraph_xml("感谢聆听", font_pt=28, bold=True, color_hex=C_WHITE, align="ctr", no_bullet=True),
            )
        ),
        [],
    ))

    # Slide 11: Appendix — Related Work Detail Slide (subtle icon-only return link, generic text)
    s11_title = _paragraph_xml(
        "", no_bullet=True,
        runs_xml=(
            _run_xml("附录 1：代表方案 A 原理与局限详述", font_pt=22, bold=True, color_hex=C_PRIMARY)
            + _run_xml("[1]", font_pt=14, bold=True, color_hex=C_PRIMARY, superscript=True, hlink_rid="rId3")
        ),
    )
    s11_left = (
        _paragraph_xml("【此处插入该文献的系统架构原图】", font_pt=15, bold=True, color_hex=C_PRIMARY, align="ctr", no_bullet=True, space_before_pt=36)
        + _paragraph_xml("Author A et al. (Venue'24) Fig. X", font_pt=12, color_hex=C_GRAY, align="ctr", no_bullet=True, space_before_pt=16)
    )
    s11_right = (
        _paragraph_xml("核心思路", font_pt=16, bold=True, color_hex=C_DEEP, no_bullet=True)
        + _paragraph_xml("要点一：概括该代表工作的核心技术机制与创新点。", level=0, font_pt=15)
        + _paragraph_xml("要点二：说明其依赖的前提假设与运行条件。", level=0, font_pt=15)
        + _paragraph_xml("为何在目标场景不适用", font_pt=16, bold=True, color_hex=C_PRIMARY, no_bullet=True, space_before_pt=16)
        + _paragraph_xml("局限一：说明其核心假设在本文场景下失效的原因。", level=0, font_pt=15)
        + _paragraph_xml("局限二：指出其开销、精度或资源约束方面的不足。", level=0, font_pt=15)
    )
    # Subtle borderless return icon in top-right (non-intrusive)
    back_icon = _rect_shape_xml(
        sp_id=80,
        name="Back To Related Work Icon",
        x=11200000,
        y=457200,
        cx=548640,
        cy=411480,
        fill_hex=None,
        border_hex=None,
        text="↩",
        text_hex=C_GRAY,
        font_pt=14,
        bold=False,
        align="r",
        prst="rect",
        hlink_rid="rId2",
    )
    slides.append((
        5,
        _wrap_slide_xml(
            _top_section_bar_xml(sections, active_idx=None, start_id=60)
            + _slide_placeholder_content_xml(2, "Slide Title", "title", None, s11_title)
            + back_icon
            + _slide_placeholder_content_xml(3, "Left Column", "body", 1, s11_left)
            + _slide_placeholder_content_xml(4, "Right Column", "body", 2, s11_right)
        ),
        [("rId2", "slide5.xml"), ("rId3", "slide9.xml")],
    ))

    return slides


def create_shtu_pptx(
    output_path: Path,
    *,
    title: str = "上海科技大学学术汇报标题",
    short_title: str = "SHTU Academic Talk",
    subtitle: str = "副标题或研究方向简述",
    author: str = "Author Name",
    email: str = "name@shanghaitech.edu.cn",
    institute: str = "ShanghaiTech University",
    date_str: str = "",
    sections: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Generate a complete `.pptx` with SHTU Slide Master, 10 Slide Layouts, and 11 starter slides."""
    sec_list = [
        s.strip()
        for s in (sections or ["研究背景与科学问题", "研究现状与技术路线", "研究内容与实验", "工作计划与总结"])
        if s.strip()
    ]
    if not date_str:
        today = dt.date.today()
        date_str = f"{today.year} 年 {today.month} 月 {today.day} 日"

    starter_slides = _build_starter_slides(
        title=title,
        subtitle=subtitle,
        author=author,
        email=email,
        institute=institute,
        date_str=date_str,
        sections=sec_list,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    ct_overrides = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>',
        '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>',
        '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
    ]
    for layout_num, _, _ in LAYOUT_SPECS:
        ct_overrides.append(
            f'<Override PartName="/ppt/slideLayouts/slideLayout{layout_num}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        )
    for idx in range(1, len(starter_slides) + 1):
        ct_overrides.append(
            f'<Override PartName="/ppt/slides/slide{idx}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )

    content_types_xml = XML_DECL + (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="xml" ContentType="application/xml"/>\n'
        + "\n".join(f"  {item}" for item in ct_overrides)
        + "\n</Types>\n"
    )

    root_rels_xml = XML_DECL + f"""<Relationships xmlns="{NS_REL}">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>
"""

    pres_rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/presProps" Target="presProps.xml"/>',
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/viewProps" Target="viewProps.xml"/>',
        '<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>',
        '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/tableStyles" Target="tableStyles.xml"/>',
    ]
    sld_id_entries = []
    for idx in range(1, len(starter_slides) + 1):
        rid = f"rId{5 + idx}"
        pres_rels.append(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{idx}.xml"/>'
        )
        sld_id_entries.append(f'    <p:sldId id="{255 + idx}" r:id="{rid}"/>')

    pres_rels_xml = XML_DECL + f'<Relationships xmlns="{NS_REL}">\n' + "\n".join(f"  {r}" for r in pres_rels) + "\n</Relationships>\n"

    presentation_xml = XML_DECL + f"""<p:presentation xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}" saveSubsetFonts="1">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
{chr(10).join(sld_id_entries)}
  </p:sldIdLst>
  <p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/>
  <p:notesSz cx="{SLIDE_H}" cy="{SLIDE_W}"/>
</p:presentation>
"""

    pres_props_xml = XML_DECL + f'<p:presentationPr xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}"/>\n'
    view_props_xml = XML_DECL + f'<p:viewPr xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}" lastView="sldView"><p:normalViewPr><p:restoredLeft sz="15620"/><p:restoredTop sz="94660"/></p:normalViewPr></p:viewPr>\n'
    table_styles_xml = XML_DECL + f'<a:tblStyleLst xmlns:a="{NS_A}" def="{{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}}"/>\n'

    master_rels = [
        f'<Relationship Id="rId{idx + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout{layout_num}.xml"/>'
        for idx, (layout_num, _, _) in enumerate(LAYOUT_SPECS)
    ]
    master_rels.append(
        f'<Relationship Id="rId{len(LAYOUT_SPECS) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
    )
    master_rels_xml = XML_DECL + f'<Relationships xmlns="{NS_REL}">\n' + "\n".join(f"  {r}" for r in master_rels) + "\n</Relationships>\n"

    layout_rels_xml = XML_DECL + f"""<Relationships xmlns="{NS_REL}">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>
"""

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels_xml)
        zf.writestr("ppt/presProps.xml", pres_props_xml)
        zf.writestr("ppt/viewProps.xml", view_props_xml)
        zf.writestr("ppt/tableStyles.xml", table_styles_xml)
        zf.writestr("ppt/theme/theme1.xml", _build_theme_xml())
        zf.writestr("ppt/slideMasters/slideMaster1.xml", _build_slide_master_xml(author, short_title, institute))
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels_xml)

        for layout_num, layout_name, layout_type in LAYOUT_SPECS:
            zf.writestr(
                f"ppt/slideLayouts/slideLayout{layout_num}.xml",
                _build_slide_layout_xml(layout_num, layout_name, layout_type, sec_list),
            )
            zf.writestr(f"ppt/slideLayouts/_rels/slideLayout{layout_num}.xml.rels", layout_rels_xml)

        for idx, (layout_num, slide_xml, extra_rels) in enumerate(starter_slides, start=1):
            zf.writestr(f"ppt/slides/slide{idx}.xml", slide_xml)
            rel_lines = [
                f'  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout{layout_num}.xml"/>'
            ]
            for rid, target_slide in extra_rels:
                rel_lines.append(
                    f'  <Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="{target_slide}"/>'
                )
            slide_rels = XML_DECL + f'<Relationships xmlns="{NS_REL}">\n' + "\n".join(rel_lines) + "\n</Relationships>\n"
            zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", slide_rels)

    return {
        "ok": True,
        "output_file": str(output_path.resolve()),
        "slide_count": len(starter_slides),
        "layout_count": len(LAYOUT_SPECS),
        "layouts": [name for _, name, _ in LAYOUT_SPECS],
        "sections": sec_list,
    }


def audit_pptx_file(pptx_path: Path) -> Dict[str, Any]:
    """Validate OOXML package integrity, XML well-formedness, Slide Master, Layouts, and internal slide jumps."""
    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    if not pptx_path.is_file():
        return {
            "ok": False,
            "file": str(pptx_path),
            "error_count": 1,
            "warning_count": 0,
            "errors": [{"code": "FILE_NOT_FOUND", "message": f"PPTX file not found: {pptx_path}"}],
            "warnings": [],
        }

    if not zipfile.is_zipfile(pptx_path):
        return {
            "ok": False,
            "file": str(pptx_path),
            "error_count": 1,
            "warning_count": 0,
            "errors": [{"code": "INVALID_ZIP", "message": "File is not a valid ZIP/OOXML package."}],
            "warnings": [],
        }

    hyperlink_count = 0
    superscript_count = 0

    with zipfile.ZipFile(pptx_path, "r") as zf:
        names = set(zf.namelist())
        required_parts = [
            "[Content_Types].xml",
            "_rels/.rels",
            "ppt/presentation.xml",
            "ppt/_rels/presentation.xml.rels",
            "ppt/slideMasters/slideMaster1.xml",
            "ppt/theme/theme1.xml",
        ]
        for req in required_parts:
            if req not in names:
                errors.append({"code": "MISSING_REQUIRED_PART", "message": f"Missing required OOXML part: {req}"})

        for part in sorted(names):
            if part.endswith(".xml") or part.endswith(".rels"):
                raw = zf.read(part)
                try:
                    ET.fromstring(raw)
                except ET.ParseError as exc:
                    errors.append({"code": "MALFORMED_XML", "message": f"{part}: {exc}"})
                if part.startswith("ppt/slides/slide") and part.endswith(".xml"):
                    txt = raw.decode("utf-8", errors="ignore")
                    hyperlink_count += txt.count("ppaction://hlinksldjump")
                    superscript_count += txt.count('baseline="30000"')
                    if "<a14:m" in txt or 'Requires="a14"' in txt:
                        errors.append(
                            {
                                "code": "OMML_A14_UNSUPPORTED_IN_WPS",
                                "message": (
                                    f"{part} uses DrawingML <a14:m> (OMML), which silently renders blank in WPS Office. "
                                    "Render display equations via `render_eq.js` (MathJax + resvg PNG) and embed with `embed-png`, "
                                    "or use Cambria Math `<a:r>` with native baseline super/subscripts for inline symbols."
                                ),
                            }
                        )

        layout_parts = sorted(n for n in names if n.startswith("ppt/slideLayouts/slideLayout") and n.endswith(".xml"))
        slide_parts = sorted(n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml"))

        if not layout_parts:
            errors.append({"code": "NO_SLIDE_LAYOUTS", "message": "Presentation has no slide layouts defined."})

        if "ppt/theme/theme1.xml" in names:
            theme_text = zf.read("ppt/theme/theme1.xml").decode("utf-8", errors="ignore")
            if C_PRIMARY not in theme_text:
                warnings.append({"code": "MISSING_SHTU_PRIMARY_COLOR", "message": f"Theme does not contain SHTU primary color #{C_PRIMARY}."})

        if "ppt/slideMasters/slideMaster1.xml" in names:
            master_text = zf.read("ppt/slideMasters/slideMaster1.xml").decode("utf-8", errors="ignore")
            if 'type="slidenum"' not in master_text:
                warnings.append({"code": "MISSING_AUTO_SLIDENUM", "message": "Slide master does not contain an automatic slide number field."})

    return {
        "ok": len(errors) == 0,
        "file": str(pptx_path.resolve()),
        "layout_count": len(layout_parts),
        "slide_count": len(slide_parts),
        "internal_hyperlink_count": hyperlink_count,
        "superscript_citation_count": superscript_count,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


def _read_png_dimensions(png_bytes: bytes) -> Tuple[int, int]:
    """Read width and height from PNG IHDR chunk (bytes 16..23)."""
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n" or png_bytes[12:16] != b"IHDR":
        raise ValueError("Input file is not a valid PNG image.")
    w = int.from_bytes(png_bytes[16:20], "big")
    h = int.from_bytes(png_bytes[20:24], "big")
    if w <= 0 or h <= 0:
        raise ValueError(f"Invalid PNG dimensions: {w}x{h}")
    return w, h


def embed_png_into_slide(
    pptx_path: Path,
    slide_num: int,
    png_path: Path,
    *,
    x_cm: Optional[float] = None,
    y_cm: float = 9.0,
    height_cm: Optional[float] = 1.6,
    width_cm: Optional[float] = None,
    name: str = "Equation",
) -> Dict[str, Any]:
    """Embed a transparent high-DPI PNG (e.g. MathJax equation) into an existing PPTX slide preserving aspect ratio."""
    import re as _re

    if not pptx_path.is_file():
        raise FileNotFoundError(f"PPTX not found: {pptx_path}")
    if not png_path.is_file():
        raise FileNotFoundError(f"PNG not found: {png_path}")

    png_bytes = png_path.read_bytes()
    px_w, px_h = _read_png_dimensions(png_bytes)

    EMU_PER_CM = 360000
    if width_cm is not None:
        cx = int(round(width_cm * EMU_PER_CM))
        cy = int(round(cx * px_h / px_w))
    else:
        h_cm = height_cm if height_cm is not None else 1.6
        cy = int(round(h_cm * EMU_PER_CM))
        cx = int(round(cy * px_w / px_h))

    x_emu = int(round((SLIDE_W - cx) / 2)) if x_cm is None else int(round(x_cm * EMU_PER_CM))
    y_emu = int(round(y_cm * EMU_PER_CM))

    slide_part = f"ppt/slides/slide{slide_num}.xml"
    rels_part = f"ppt/slides/_rels/slide{slide_num}.xml.rels"

    with zipfile.ZipFile(pptx_path, "r") as zin:
        entries = {info.filename: zin.read(info.filename) for info in zin.infolist()}

    if slide_part not in entries:
        raise ValueError(f"Slide {slide_num} does not exist in {pptx_path.name}.")

    # Ensure [Content_Types].xml declares png default
    ct_text = entries["[Content_Types].xml"].decode("utf-8")
    if 'Extension="png"' not in ct_text:
        ct_text = ct_text.replace(
            '<Default Extension="xml" ContentType="application/xml"/>',
            '<Default Extension="xml" ContentType="application/xml"/>\n  <Default Extension="png" ContentType="image/png"/>',
            1,
        )
        entries["[Content_Types].xml"] = ct_text.encode("utf-8")

    # Choose unique media filename
    media_idx = 1
    while f"ppt/media/eq_{media_idx}.png" in entries:
        media_idx += 1
    media_part = f"ppt/media/eq_{media_idx}.png"
    entries[media_part] = png_bytes

    # Choose next rId in slide rels
    rels_text = entries.get(
        rels_part,
        (XML_DECL + f'<Relationships xmlns="{NS_REL}">\n</Relationships>\n').encode("utf-8"),
    ).decode("utf-8")
    existing_rids = [int(m) for m in _re.findall(r'Id="rId(\d+)"', rels_text)]
    next_rid = f"rId{(max(existing_rids) if existing_rids else 0) + 1}"
    new_rel = (
        f'  <Relationship Id="{next_rid}" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
        f'Target="../media/eq_{media_idx}.png"/>\n'
    )
    rels_text = rels_text.replace("</Relationships>", new_rel + "</Relationships>", 1)
    entries[rels_part] = rels_text.encode("utf-8")

    # Choose next shape id in slide XML
    slide_text = entries[slide_part].decode("utf-8")
    existing_ids = [int(m) for m in _re.findall(r'<p:cNvPr id="(\d+)"', slide_text)]
    next_sp_id = (max(existing_ids) if existing_ids else 100) + 1

    pic_xml = (
        f'<p:pic>'
        f'<p:nvPicPr><p:cNvPr id="{next_sp_id}" name="{_x(name)}"/>'
        f'<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
        f'<p:blipFill><a:blip r:embed="{next_rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
        f'<p:spPr><a:xfrm><a:off x="{x_emu}" y="{y_emu}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        f'</p:pic>'
    )
    slide_text = slide_text.replace("</p:spTree>", pic_xml + "\n    </p:spTree>", 1)
    entries[slide_part] = slide_text.encode("utf-8")

    tmp_path = pptx_path.with_suffix(".pptx.tmp")
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for fname, data in entries.items():
            zout.writestr(fname, data)
    tmp_path.replace(pptx_path)

    return {
        "ok": True,
        "pptx_file": str(pptx_path.resolve()),
        "slide": slide_num,
        "media_part": media_part,
        "png_pixels": [px_w, px_h],
        "position_emu": {"x": x_emu, "y": y_emu, "cx": cx, "cy": cy},
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ShanghaiTech University PPTX Slide Master toolkit.")
    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="Generate a customized SHTU Slide Master .pptx template.")
    init_p.add_argument("output_file", help="Output .pptx file path.")
    init_p.add_argument("--title", default="上海科技大学学术汇报标题", help="Presentation main title.")
    init_p.add_argument("--short-title", default="SHTU Academic Talk", help="Short title in footer center.")
    init_p.add_argument("--subtitle", default="副标题或研究方向简述", help="Optional subtitle on cover.")
    init_p.add_argument("--author", default="Author Name", help="Author name in footer left and cover.")
    init_p.add_argument("--email", default="name@shanghaitech.edu.cn", help="Author email on cover.")
    init_p.add_argument("--institute", default="ShanghaiTech University", help="Institute name in footer right.")
    init_p.add_argument("--date", default="", help="Custom cover date string.")
    init_p.add_argument(
        "--sections",
        default="研究背景与科学问题,研究现状与技术路线,研究内容与实验,工作计划与总结",
        help="Comma-separated top-bar section names (evenly divided across header).",
    )
    init_p.set_defaults(func=cmd_init)

    audit_p = sub.add_parser("audit", help="Validate OOXML integrity and Slide Master structure of a .pptx file.")
    audit_p.add_argument("pptx_file", help="Path to .pptx file.")
    audit_p.set_defaults(func=cmd_audit)

    embed_p = sub.add_parser("embed-png", help="Embed a high-DPI transparent PNG (e.g. MathJax formula) into a slide.")
    embed_p.add_argument("pptx_file", help="Target .pptx file to update in-place.")
    embed_p.add_argument("--slide", type=int, required=True, help="1-based slide index.")
    embed_p.add_argument("--png", required=True, help="Path to PNG image (e.g. rendered by render_eq.js).")
    embed_p.add_argument("--x-cm", type=float, default=None, help="Left offset in cm (omit to center horizontally).")
    embed_p.add_argument("--y-cm", type=float, default=9.0, help="Top offset in cm (16:9 slide height is 19.05 cm).")
    embed_p.add_argument("--height-cm", type=float, default=1.6, help="Target height in cm (width auto-computed).")
    embed_p.add_argument("--width-cm", type=float, default=None, help="Optional target width in cm (overrides --height-cm).")
    embed_p.add_argument("--name", default="Equation", help="Shape name in slide.")
    embed_p.set_defaults(func=cmd_embed_png)

    return parser


def cmd_init(args: argparse.Namespace) -> int:
    sections = [s.strip() for s in args.sections.split(",") if s.strip()]
    res = create_shtu_pptx(
        Path(args.output_file),
        title=args.title,
        short_title=args.short_title,
        subtitle=args.subtitle,
        author=args.author,
        email=args.email,
        institute=args.institute,
        date_str=args.date,
        sections=sections,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    res = audit_pptx_file(Path(args.pptx_file))
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


def cmd_embed_png(args: argparse.Namespace) -> int:
    try:
        res = embed_png_into_slide(
            Path(args.pptx_file),
            args.slide,
            Path(args.png),
            x_cm=args.x_cm,
            y_cm=args.y_cm,
            height_cm=args.height_cm,
            width_cm=args.width_cm,
            name=args.name,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False))
        return 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
