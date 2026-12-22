#!/usr/bin/env python3
"""Zero-dependency ShanghaiTech University PPTX Slide Master template builder & auditor.

Builds an editable 16:9 deck with ten ShanghaiTech layouts. Use Page and
Figure for authored decks, init for outlines and example for the sample talk.

Uses Python 3 standard library only (zero third-party dependencies).
"""

from __future__ import annotations

import argparse
from copy import deepcopy
import datetime as dt
import json
import posixpath
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple, Union
from urllib.parse import unquote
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
C_GRAY_BORDER = "CBD5E1"
C_ROSE, C_ROSE_BORDER = "FDF2F2", "D8A0A2"
FIGURES = Path(__file__).resolve().parents[1] / "assets" / "figures"
DEFAULT_SECTIONS = ("问题", "方法", "实验", "结论")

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
    (6, "主图与条件 (Figure and Notes)", "twoObj"),
    (7, "对比表 (Comparison Table)", "obj"),
    (8, "通栏流程图 (Process Diagram)", "obj"),
    (9, "时序与结果 (Results)", "obj"),
    (10, "致谢页 (Thank You)", "secHead"),
]

LAYOUT_AREAS = {
    4: [("正文", 457200, 1143000, 11277600, 5090000)],
    5: [("左栏", 457200, 1143000, 5486400, 5090000),
        ("右栏", 6248400, 1143000, 5486400, 5090000)],
    6: [("主图", 457200, 1143000, 6858000, 5090000),
        ("条件", 7620000, 1143000, 4114800, 5090000)],
    7: [("对比表", 457200, 1143000, 11277600, 4150000),
        ("表注", 457200, 5640000, 11277600, 560000)],
    8: [("流程图", 457200, 1143000, 11277600, 5090000)],
    9: [("实验条件", 457200, 970000, 11277600, 440000),
        ("时序图", 457200, 1600000, 11277600, 3650000),
        ("结果", 457200, 5640000, 11277600, 560000)],
}


class Figure(NamedTuple):
    """An entire plot or equation, fitted to its layout slot without cropping."""
    png: Path
    name: str
    svg: Optional[Path] = None


class Page(NamedTuple):
    """One authored page. Section is zero-based, slots follow LAYOUT_AREAS order."""
    title: str
    section: Optional[int]
    layout: int = 4
    slots: Tuple[Union[str, Tuple[str, ...], Figure, None], ...] = ()
    content_xml: str = ""
    links: Tuple[Tuple[str, str], ...] = ()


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
    paragraphs: str = "",
    left_inset: int = 45720,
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
        f'<p:txBody><a:bodyPr anchor="ctr" lIns="{left_inset}" rIns="45720" tIns="18288" bIns="18288"/>'
        f'<a:lstStyle/>{paragraphs or body_para}</p:txBody>'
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
                x=780000, y=1060000, cx=10600000, cy=5050000,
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
    else:
        # All content layouts align to the same left edge and title baseline.
        shapes.append(_top_section_bar_xml(sections))
        shapes.append(_placeholder_xml(
            2, "Slide Title", "title", None, 411480, 411480, 11369040, 594360,
            "标题", text_hex=C_PRIMARY, font_pt=24, bold=True, anchor="ctr", no_bullet=True,
        ))
        # Empty placeholders are editing targets, never printed instructions.
        for idx, (label, x, y, w, h) in enumerate(LAYOUT_AREAS[layout_num], 1):
            style = {}
            if label == "实验条件":
                style = dict(fill_hex=C_WHITE, border_hex=C_GRAY_BORDER, anchor="ctr")
            elif label == "结果":
                style = dict(fill_hex=C_ROSE, border_hex=C_ROSE_BORDER, anchor="ctr", align="ctr")
            shapes.append(_placeholder_xml(
                idx + 2, label, "body", idx, x, y, w, h, label,
                font_pt=14 if style else 16, no_bullet=layout_num in (7, 8, 9), **style,
            ))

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


def _cite(numbers: str, rid: str = "rId3") -> str:
    return _run_xml(f" [{numbers}]", font_pt=14, color_hex=C_PRIMARY,
                    superscript=True, hlink_rid=rid)


def _policy_table() -> str:
    """The example uses a single native table for the policy comparison."""
    headers = ["策略", "如何选择下一个作业", "何时交出 CPU"]
    rows = [
        ["先来先服务 FIFO", "取队首作业", "作业完成"],
        ["短作业优先 SJF", "选择运行时间最短的作业", "作业完成"],
        ["时间片轮转 RR", "取队首作业", "作业完成或时间片用尽"],
    ]
    widths = [3200400, 4206240, 3870960]
    return _table_xml(headers, rows, widths, 16, 1005840, example_links=True)


def comparison_table(headers: List[str], rows: List[List[str]], weights: List[int], font_pt: int = 15) -> str:
    """Editable full-width comparison for layout 7. Weights set relative column widths."""
    if (not rows or not weights or min(weights) <= 0 or len(weights) != len(headers)
            or any(len(row) != len(headers) for row in rows)):
        raise ValueError("Provide data rows and one positive width per column.")
    widths = [round(11277600 * weight / sum(weights)) for weight in weights]
    row_height = min(1005840, (4150000 - 640080) // len(rows))
    if row_height < font_pt * 12700 + 109728:
        raise ValueError("Too many rows for layout 7. Split the table across slides.")
    return _table_xml(headers, rows, widths, font_pt, row_height)


def _table_xml(headers, rows, widths, font_pt, row_height, *, example_links=False):
    grid = "".join(f'<a:gridCol w="{width}"/>' for width in widths)
    xml = []
    for i, row in enumerate([headers] + rows):
        bg = C_PRIMARY if i == 0 else (C_LIGHT if i % 2 == 0 else C_WHITE)
        cells = []
        for j, value in enumerate(row):
            link = example_links and i == 3 and j == 0
            runs = _run_xml(value + (" ↗" if link else ""), font_pt=font_pt, bold=not i or not j,
                            color_hex=C_WHITE if not i else C_DARK, hlink_rid="rId2" if link else None)
            if example_links and i and j == 0:
                runs += _cite(("1,2", "2,3", "1,4")[i - 1])
            cells.append(_table_cell_xml(runs, fill_hex=bg,
                         bottom_border=(19050, C_PRIMARY) if i == len(rows) else None))
        height = 640080 if not i else row_height
        xml.append(f'<a:tr h="{height}">{"".join(cells)}</a:tr>')
    top = 1333500
    total = 640080 + len(rows) * row_height
    return (
        '<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="10" name="Comparison"/>'
        '<p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="457200" y="{top}"/><a:ext cx="{sum(widths)}" cy="{total}"/></p:xfrm>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        f'<a:tbl><a:tblPr firstRow="1"/><a:tblGrid>{grid}</a:tblGrid>{"".join(xml)}</a:tbl>'
        '</a:graphicData></a:graphic></p:graphicFrame>'
    )


def figure_notes(heading: str, pairs: List[Tuple[str, str]]) -> str:
    """Editable right-hand notes for a layout 6 figure."""
    content = _paragraph_xml(heading, font_pt=17, bold=True, color_hex=C_PRIMARY, no_bullet=True)
    for term, detail in pairs:
        content += _paragraph_xml("", no_bullet=True, space_before_pt=17, runs_xml=(
            _run_xml("■ ", color_hex=C_PRIMARY, font_pt=12)
            + _run_xml(term, bold=True, color_hex=C_DARK, font_pt=15)
            + _run_xml(detail, color_hex=C_DARK, font_pt=15)))
    return _rect_shape_xml(17, "Figure notes", 7570000, 1460000, 4150000, 3770000,
                           None, paragraphs=content)


def _outline(sections: List[str], topics: List[str], start: int) -> str:
    """Separate the hierarchy from the section text so it stays editable."""
    paragraphs = []
    for i, name in enumerate(sections):
        paragraphs.append(_paragraph_xml("", no_bullet=True, space_before_pt=12 if i else 0,
            runs_xml=_run_xml("■ ", font_pt=16, color_hex=C_PRIMARY)
            + _run_xml(f"{start+i+1}.  {name}", font_pt=18, bold=True, color_hex=C_DARK)))
        if topics and topics[i].strip():
            paragraphs.append(_paragraph_xml("", no_bullet=True, space_before_pt=2,
                runs_xml=_run_xml("    ▶ ", font_pt=12, color_hex=C_ORANGE)
                + _run_xml(topics[i].strip(), font_pt=13, color_hex="505562")))
    return _slide_placeholder_content_xml(3, "Outline Body", "body", 1, "".join(paragraphs))


def _callout(before: str, focus: str, after: str, *, bottom: bool, cite: str = "") -> str:
    # Same horizontal grid for experimental conditions, diagrams and findings.
    runs = "".join(_run_xml(value, font_pt=14, bold=True, color_hex=color)
                   for value, color in [(before, C_DARK), (focus, C_PRIMARY), (after, C_DARK)] if value)
    if cite:
        runs += _cite(cite)
    return _rect_shape_xml(
        51 if bottom else 50, "Takeaway" if bottom else "Conditions",
        457200, 5640000 if bottom else 970000, 11277600, 560000 if bottom else 440000,
        C_ROSE if bottom else C_WHITE, border_hex=C_ROSE_BORDER if bottom else C_GRAY_BORDER,
        paragraphs=_paragraph_xml("", align="ctr" if bottom else "l", no_bullet=True, runs_xml=runs))


def _references(entries: List[str], starts: Optional[List[int]] = None) -> List[Tuple[int, str]]:
    """Render references and optionally record the first page index for each entry."""
    import unicodedata

    # Match the body placeholders on layouts 4 and 5, allowing for their
    # text insets and a margin for differences between installed fonts.
    widths = {4: 850, 5: 395}  # points
    height = 375  # points
    gap = 12

    def glyph_width(char: str) -> float:
        if unicodedata.combining(char):
            return 0
        if unicodedata.east_asian_width(char) in ("F", "W"):
            return 1
        if char in " ilI.,:;!’'|":
            return 0.3
        if char in "mMwW@":
            return 0.9
        return 0.63 if char.isupper() else 0.55

    def lines(text: str, width: int, font: int) -> List[str]:
        result = []
        for paragraph in text.split("\n"):
            line = []
            used = 0.0
            limit = width / font
            for word in re.findall(r"[\x00-\x7f\u00a0-\u024f]+|[^\x00-\x7f\u00a0-\u024f]", paragraph):
                for token in re.findall(r"\s+|\S+", word):
                    size = sum(map(glyph_width, token))
                    if line and used + size > limit:
                        result.append("".join(line).rstrip())
                        line, used = [], 0.0
                    if not line and token.isspace():
                        continue
                    for char in token:
                        size = glyph_width(char)
                        if line and used + size > limit:
                            result.append("".join(line).rstrip())
                            line, used = [], 0.0
                        line.append(char)
                        used += size
            result.append("".join(line).rstrip())
        return result

    def render(columns: List[List[str]], layout: int, font: int) -> Tuple[int, str]:
        shapes = []
        for col, items in enumerate(columns, 1):
            paragraphs = "".join(
                _paragraph_xml("", no_bullet=True, space_before_pt=gap if i else 0,
                               runs_xml="<a:br/>".join(
                                   _run_xml(line, font_pt=font, color_hex=C_DARK)
                                   for line in item.split("\n")
                               ))
                for i, item in enumerate(items)
            )
            shapes.append(_slide_placeholder_content_xml(2 + col, f"References {col}",
                                                          "body", col, paragraphs))
        return layout, "".join(shapes)

    def fit(items: List[str]) -> Optional[Tuple[int, str]]:
        for layout, font in ((4, 18), (4, 16), (5, 18), (5, 16), (4, 14), (5, 14)):
            if layout == 5 and len(items) < 2:
                continue
            heights = [0.0]
            for item in items:
                heights.append(heights[-1] + len(lines(item, widths[layout], font)) * font * 1.25 + gap)
            total = heights[-1]
            if layout == 4:
                if total - gap <= height:
                    return render([items], layout, font)
            else:
                split = min(range(1, len(items)), key=lambda i: abs(total - 2 * heights[i]))
                if max(heights[split], total - heights[split]) - gap <= height:
                    return render([items[:split], items[split:]], layout, font)
        return None

    pages = []
    current = []
    fitted = None
    for number, entry in enumerate(entries, 1):
        item = f"[{number}]  {entry}"
        candidate = fit(current + [item])
        if candidate is None and fitted is not None:
            pages.append(fitted)
            current = []
            candidate = fit([item])
        if starts is not None:
            starts.append(len(pages))
        if candidate is None:
            # An unusually long citation can also continue onto another page.
            wrapped = lines(item, widths[4], 16)
            per_page = int(height / (16 * 1.25))
            for offset in range(0, len(wrapped), per_page):
                chunk = "\n".join(wrapped[offset:offset + per_page])
                pages.append(render([[chunk]], 4, 16))
            current, fitted = [], None
        else:
            current.append(item)
            fitted = candidate
    if fitted is not None:
        pages.append(fitted)
    return pages


def _link_references(slides, first_body: int, references: Dict[str, str]):
    """Resolve [@key] markers in reading order after the outline has been laid out."""
    marker = re.compile(r"\[@([\w.:-]+)\]")
    numbers = {}
    pending = []
    for i in range(first_body, len(slides)):
        layout, xml, links = slides[i]
        if "[@" not in xml:
            continue
        root = ET.fromstring(xml)
        used = {rid for rid, _ in links}
        for paragraph in root.iter(f"{{{NS_A}}}p"):
            for run in list(paragraph.findall(f"{{{NS_A}}}r")):
                value = run.findtext(f"{{{NS_A}}}t", "")
                fields = marker.split(value)
                if any("[@" in field for field in fields[::2]):
                    raise ValueError(f"Slide {i+1}: invalid citation marker in {value!r}.")
                if len(fields) == 1:
                    continue
                at = list(paragraph).index(run)
                paragraph.remove(run)
                for j, field in enumerate(fields):
                    if not field:
                        continue
                    if j % 2:
                        if not references.get(field, "").strip():
                            raise ValueError(f"Slide {i+1}: unknown or empty reference [@{field}].")
                        number = numbers.setdefault(field, len(numbers) + 1)
                        rid = f"ref{number}"
                        while rid in used:
                            rid += "_"
                        used.add(rid)
                        pending.append((links, rid, number))
                        node = ET.fromstring(f'<root xmlns:a="{NS_A}" xmlns:r="{NS_R}">'
                                             f'{_cite(str(number), rid)}</root>')[0]
                    else:
                        node = deepcopy(run)
                        node.find(f"{{{NS_A}}}t").text = field
                    paragraph.insert(at, node)
                    at += 1
        for prefix, ns in (("p", NS_P), ("a", NS_A), ("r", NS_R)):
            ET.register_namespace(prefix, ns)
        slides[i] = (layout, XML_DECL + ET.tostring(root, encoding="unicode"), links)
    starts = []
    bibliography = _references([references[k] for k in numbers], starts)
    for links, rid, number in pending:
        links.append((rid, f"slide{len(slides) + 1 + starts[number - 1]}.xml"))
    return bibliography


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
    example: bool,
    toc: bool,
    topics: List[str],
    pages: Optional[List[Page]] = None,
    references: Optional[Dict[str, str]] = None,
) -> List[Tuple[int, str, List[Tuple[str, str]]]]:
    """Return list of (layout_num, slide_xml, extra_slide_jump_rels[(rid, target_slide)])."""
    slides: List[Tuple[int, str, List[Tuple[str, str]]]] = []
    # Slide 1: Cover (Layout 1)
    title_paras = _paragraph_xml(title, font_pt=26, bold=True, color_hex=C_WHITE, align="ctr", no_bullet=True)
    if subtitle:
        title_paras += _paragraph_xml(subtitle, font_pt=16, color_hex=C_WHITE, align="ctr", no_bullet=True, space_before_pt=10)
    meta_paras = _paragraph_xml(author, font_pt=18, bold=True, color_hex=C_DARK, align="ctr", no_bullet=True) if author else ""
    if email:
        meta_paras += _paragraph_xml(email, font_pt=14, color_hex=C_GRAY, align="ctr", no_bullet=True, latin=FONT_MONO, space_before_pt=6)
    meta_paras += _paragraph_xml(institute, font_pt=14, color_hex=C_DARK, align="ctr", no_bullet=True, space_before_pt=14)
    if date_str:
        meta_paras += _paragraph_xml(date_str, font_pt=15, color_hex=C_DARK, align="ctr", no_bullet=True, space_before_pt=14)
    slides.append((
        1,
        _wrap_slide_xml(
            _slide_placeholder_content_xml(2, "Title Banner", "ctrTitle", None, title_paras)
            + _slide_placeholder_content_xml(3, "Cover Metadata", "subTitle", 1, meta_paras)
        ),
        [],
    ))

    def add(layout: int, heading: str, section: Optional[int], content: str,
            links: Tuple[Tuple[str, str], ...] = ()) -> None:
        nav = _top_section_bar_xml(sections, active_idx=section, start_id=60) if section is not None else ""
        heading_xml = _slide_placeholder_content_xml(
            2, "Slide Title", "title", None, _paragraph_xml(heading, no_bullet=True)
        )
        slides.append((layout, _wrap_slide_xml(nav + heading_xml + content), list(links)))

    def body(index: int, *lines: str) -> str:
        paragraphs = "".join(
            _paragraph_xml(line, font_pt=17, no_bullet=True, space_before_pt=14 if i else 0)
            for i, line in enumerate(lines)
        )
        return _slide_placeholder_content_xml(2 + index, "Content", "body", index, paragraphs or "<a:p/>")

    if example:
        topics = ["单核调度模型  ·  响应时间与周转时间",
                  "先来先服务  ·  短作业优先  ·  时间片轮转  ·  作业执行时序",
                  "时间片长度  ·  各作业耗时与均值"]
    if toc or topics:
        # Keep the reference deck’s type sizes when the outline needs more than one page.
        per_page = 5 if topics else 9
        for start in range(0, len(sections), per_page):
            end = start + per_page
            add(2, "目录", None, _outline(sections[start:end], topics[start:end], start))
    if pages is not None:
        for page in pages:
            if not page.title.strip() or page.layout not in range(3, 11):
                raise ValueError("An authored page needs a title and layout 3–10.")
            if page.section is not None and not 0 <= page.section < len(sections):
                raise ValueError(f"Unknown section on {page.title}.")
            areas = LAYOUT_AREAS.get(page.layout, [])
            if len(page.slots) > len(areas) or isinstance(page.slots, str):
                raise ValueError(f"Invalid slot list for layout {page.layout} on {page.title}.")
            content = page.content_xml
            for idx, slot in enumerate(page.slots, 1):
                if slot is None or isinstance(slot, Figure):
                    continue
                lines = (slot,) if isinstance(slot, str) else slot
                if not any(line.strip() for line in lines):
                    continue
                if page.layout == 9 and idx in (1, 3):
                    content += _callout(" ".join(lines), "", "", bottom=idx == 3)
                else:
                    content += body(idx, *lines)
            if not content.strip() and not any(isinstance(slot, Figure) for slot in page.slots) and areas:
                raise ValueError(f"No content on {page.title}.")
            add(page.layout, page.title, page.section, content, page.links)
        if references is not None or any("[@" in xml for _, xml, _ in slides[-len(pages):]):
            for layout, content in _link_references(slides, len(slides) - len(pages), references or {}):
                add(layout, "参考文献", None, content)
        return slides
    if not example:
        for i, section in enumerate(sections):
            add(4, section, i, body(1))
        return slides

    add(6, "单核调度模型", 0, figure_notes("作业与队列", [
        ("初始状态  ", "A、B、C 同时到达，按字母顺序入队。"),
        ("处理器  ", "同一时刻只运行一个作业，不计切换开销。"),
        ("时间片轮转  ", "作业用完时间片后，若尚未完成，就回到队尾。"),
    ]))
    definition = _paragraph_xml("", no_bullet=True, runs_xml=(
        _run_xml("计时定义", font_pt=14, bold=True, color_hex=C_PRIMARY) + _cite("1")))
    add(8, "响应时间与周转时间", 0,
        _rect_shape_xml(14, "Metric definitions", 457200, 1060000, 11277600, 1590000,
                        "FAFAFB", border_hex=C_GRAY_BORDER, prst="roundRect")
        + _rect_shape_xml(15, "Definitions", 560000, 1090000, 10300000, 400000,
                          None, paragraphs=definition)
        + _rect_shape_xml(16, "Time origin", 550000, 2210000, 11000000, 370000,
                          None, "两者都从到达时刻算起。响应时间计至首次运行，周转时间计至作业完成。",
                          font_pt=13, text_hex=C_GRAY)
        + _rect_shape_xml(18, "Worked example", 457200, 2850000, 11000000, 390000, None,
                          "先来先服务下的作业 B", font_pt=15, text_hex=C_DARK, bold=True, align="l"),
        (("rId3", "slide9.xml"),))
    add(7, "调度策略", 1, _policy_table()
        + body(2, "本例假设调度器已知各作业所需的 CPU 时间。短作业优先采用非抢占方式。"),
        (("rId2", "slide11.xml"), ("rId3", "slide9.xml")))
    add(9, "作业执行时序", 1,
        _callout("时间片为 ", "1 ms", "。圆点标出 B 首次运行的时刻，菱形标出 B 完成的时刻。", bottom=False)
        + _callout("B 在 SJF 和 RR 下都从 1 ms 开始运行，但在 RR 下晚 ", "2 ms", " 完成。", bottom=True))
    add(6, "时间片长度与调度时延", 2,
        _callout("采用时间片轮转，保持初始队列不变。时间片从 ", "1 ms", " 逐步增加到 6 ms。", bottom=False)
        + figure_notes("队首作业 A", [
            ("时间片为 5 ms  ", "A 剩余 1 ms，需等 B、C 结束后再运行。"),
            ("时间片为 6 ms  ", "A 一次运行完毕，三个作业的执行顺序与 FIFO 相同。"),
        ])
        + _callout("时间片从 5 ms 增至 6 ms，平均周转时间由 8.00 ms 降至 ", "7.67 ms", "。", bottom=True))
    add(8, "三种策略的时延对比", 2,
        _callout("时间片为 1 ms 时，RR 的平均响应时间最短（1.00 ms），",
                 "SJF 的平均周转时间最短", "（4.33 ms）。", bottom=True))
    # The sample bibliography occupies slide 9, the target of its fixed citation links.
    (reference_page,) = _references([
        'R. H. Arpaci-Dusseau and A. C. Arpaci-Dusseau, “Scheduling: Introduction,” Operating Systems: Three Easy Pieces, ch. 7.',
        'A. Silberschatz, P. B. Galvin, and G. Gagne, Operating System Concepts, 10th ed., ch. 5, Wiley, 2018.',
        'J. T. Bell, “CPU Scheduling,” Operating Systems Course Notes, University of Illinois Chicago, sec. 5.3.2.',
        'J. Kubiatowicz, “Deadlock (cont’d), Thread Scheduling,” CS 162: Operating Systems and Systems Programming, UC Berkeley, lecture 10, Fall 2007.',
    ])
    add(reference_page[0], "参考文献", 2, reference_page[1])
    slides.append((10, _wrap_slide_xml(_slide_placeholder_content_xml(
        2, "Center Banner", "title", None,
        _paragraph_xml("感谢聆听", font_pt=28, bold=True, color_hex=C_WHITE, align="ctr", no_bullet=True)
    )), []))
    code = [
        "from collections import deque",
        'queue = deque([("A", 6), ("B", 2), ("C", 1)])',
        "quantum, trace = 1, []",
        "while queue:",
        "    job, left = queue.popleft()",
        "    run = min(quantum, left)",
        "    trace.extend([job] * run)",
        "    if left > run:",
        "        queue.append((job, left - run))",
    ]
    listing = "".join(_paragraph_xml(line, font_pt=14, no_bullet=True, latin="Menlo",
                                    color_hex=C_DARK, space_before_pt=4) for line in code)
    add(6, "时间片轮转算法", None,
        _rect_shape_xml(80, "Back to policies", 11100000, 457200, 610000, 440000,
                        None, "↩", text_hex=C_PRIMARY, font_pt=16, hlink_rid="rId2")
        + _rect_shape_xml(18, "Python", 457200, 1670000, 6860000, 3550000,
                          "FAFAFB", border_hex=C_GRAY_BORDER, paragraphs=listing, left_inset=310000)
        + figure_notes("第一次调度", [
            ("取队首  ", "A 需要 6 ms，本轮分配 1 ms。"),
            ("更新队列  ", "A 剩余 5 ms，排在 B 和 C 之后。"),
            ("运行记录  ", "每个字母对应 1 ms。完整序列为 ABCABAAAA。"),
        ])
        + _callout("每轮从队首取一个作业，", "未完成的作业", "重新排到队尾。", bottom=False, cite="4"),
        (("rId2", "slide5.xml"), ("rId3", "slide9.xml")))
    return slides


def create_shtu_pptx(
    output_path: Path,
    *,
    title: str = "学术汇报",
    short_title: str = "",
    subtitle: str = "",
    author: str = "",
    email: str = "",
    institute: str = "ShanghaiTech University",
    date_str: str = "",
    sections: Optional[List[str]] = None,
    example: bool = False,
    toc: bool = False,
    topics: Optional[List[str]] = None,
    pages: Optional[List[Page]] = None,
    references: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Build an outline, authored pages or the bundled example."""
    if pages is not None and (not pages or example):
        raise ValueError("Pass a nonempty list of pages without example=True.")
    if references is not None and pages is None:
        raise ValueError("References require authored pages.")
    if example:
        title, short_title = "单核调度中的响应时间与周转时间", "单核作业调度"
        subtitle, author, email, date_str = "三个作业的调度算例", "", "", ""
        sections = ["作业与指标", "调度策略", "结果比较"]
    elif not date_str and pages is None:
        today = dt.date.today()
        date_str = f"{today.year} 年 {today.month} 月 {today.day} 日"
    sec_list = [s.strip() for s in sections or [] if s.strip()] or list(DEFAULT_SECTIONS)
    if topics and len(topics) != len(sec_list):
        raise ValueError("Provide one --topic per section.")
    if not short_title and len(title) <= 18:
        short_title = title

    starter_slides = _build_starter_slides(
        title=title,
        subtitle=subtitle,
        author=author,
        email=email,
        institute=institute,
        date_str=date_str,
        sections=sec_list,
        example=example,
        toc=toc,
        topics=topics or [],
        pages=pages,
        references=references,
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

    # Publish only when every SVG and fallback has been validated and embedded.
    with tempfile.TemporaryDirectory(dir=output_path.parent) as scratch:
        draft = Path(scratch) / "draft.pptx"
        with zipfile.ZipFile(draft, "w", compression=zipfile.ZIP_DEFLATED) as zf:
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

        if pages:
            # Only the cover (1) and generated outline (2) precede authored pages.
            first_page = next(i for i, (layout, _, _) in enumerate(starter_slides, 1) if layout not in (1, 2))
            for number, page in enumerate(pages, first_page):
                for slot, (_, x, y, w, h) in zip(page.slots, LAYOUT_AREAS.get(page.layout, [])):
                    if isinstance(slot, Figure):
                        px, py = _read_png_dimensions(slot.png.read_bytes())
                        width = min(w, h * px / py)
                        height = width * py / px
                        embed_png_into_slide(
                            draft, number, slot.png, svg_path=slot.svg, name=slot.name,
                            x_cm=(x + (w - width) / 2) / 360000, y_cm=(y + (h - height) / 2) / 360000,
                            width_cm=width / 360000,
                        )
        if example:
            for page, stem, x, y, width, alt in [
                (3, "model", 1.35, 4.0, 18.4, "三个作业所需的 CPU 时间和队列调度路径"),
                (4, "metrics", None, 4.28, 22, "Rᵢ = Sᵢ − Aᵢ，Tᵢ = Fᵢ − Aᵢ"),
                (4, "events", None, 9.55, 29.8, "作业 B 的到达、首次运行与完成时刻"),
                (6, "timeline", None, 4.19, 29.9, "三种策略下的执行顺序和作业 B 的起止时刻"),
                (7, "quantum", 2.35, 4.44, 15.6, "轮转时间片从 1 ms 增至 6 ms 时的平均时延"),
                (8, "outcomes", None, 2.91, 28.7, "按作业和策略比较响应时间、周转时间及均值"),
            ]:
                embed_png_into_slide(draft, page, FIGURES / f"{stem}.png",
                                     svg_path=FIGURES / f"{stem}.svg", x_cm=x, y_cm=y,
                                     width_cm=width, name=alt)

        if pages:
            report = audit_pptx_file(draft)
            if not report["ok"]:
                raise ValueError(report["errors"][0]["message"])
        draft.replace(output_path)

    return {
        "ok": True,
        "output_file": str(output_path.resolve()),
        "slide_count": len(starter_slides),
        "layout_count": len(LAYOUT_SPECS),
        "layouts": [name for _, name, _ in LAYOUT_SPECS],
        "sections": sec_list,
    }


def _canvas(presentation: ET.Element) -> Tuple[int, int]:
    size = presentation.find(f"{{{NS_P}}}sldSz")
    if size is None:
        return SLIDE_W, SLIDE_H
    return int(size.get("cx", "0")), int(size.get("cy", "0"))


def _fits(canvas: Tuple[int, int], x: int, y: int, cx: int, cy: int) -> bool:
    return x >= 0 and y >= 0 and cx > 0 and cy > 0 and x + cx <= canvas[0] and y + cy <= canvas[1]


def _picture_warnings(slide: ET.Element, page: int, canvas: Tuple[int, int]):
    # Only unrotated pictures in slide coordinates. Groups have local transforms.
    for pic in slide.findall(f"./{{{NS_P}}}cSld/{{{NS_P}}}spTree/{{{NS_P}}}pic"):
        transform = pic.find(f"./{{{NS_P}}}spPr/{{{NS_A}}}xfrm")
        if transform is None or transform.get("rot", "0") != "0":
            continue
        off, ext = transform.find(f"{{{NS_A}}}off"), transform.find(f"{{{NS_A}}}ext")
        if off is None or ext is None:
            continue
        label = pic.find(f"./{{{NS_P}}}nvPicPr/{{{NS_P}}}cNvPr")
        name = label.get("name") if label is not None else "Picture"
        try:
            box = (int(off.attrib["x"]), int(off.attrib["y"]), int(ext.attrib["cx"]), int(ext.attrib["cy"]))
        except (KeyError, ValueError):
            yield {"code": "INVALID_PICTURE_BOX", "message": f"Slide {page}: {name}"}
            continue
        if not _fits(canvas, *box):
            yield {"code": "PICTURE_OUTSIDE_SLIDE", "message": f"Slide {page}: check cropping of {name}."}


def _audit_citations(slides, jumps, warnings):
    """Check numeric superscripts against numbered entries in the actual slide order."""
    locations = {}
    citations = []
    for page, (part, root) in enumerate(slides, 1):
        titles = []
        for shape in root.findall(f".//{{{NS_P}}}sp"):
            ph = shape.find(f".//{{{NS_P}}}ph")
            if ph is not None and ph.get("type") in ("title", "ctrTitle"):
                titles.append("".join(t.text or "" for t in shape.iter(f"{{{NS_A}}}t")))
        if any(re.match(r"\s*(参考文献|参考资料|references\b|bibliography\b)", t, re.I) for t in titles):
            for paragraph in root.iter(f"{{{NS_A}}}p"):
                text = "".join(t.text or "" for t in paragraph.iter(f"{{{NS_A}}}t"))
                match = re.match(r"\s*\[(\d+)\]", text)
                if match:
                    key = int(match[1])
                    if key in locations:
                        warnings.append({"code": "DUPLICATE_REFERENCE", "message": f"Slide {page}: repeated [{key}]."})
                    locations[key] = part
            continue
        for run in root.iter(f"{{{NS_A}}}r"):
            props = run.find(f"{{{NS_A}}}rPr")
            if props is None or not re.fullmatch(r"[1-9]\d*%?", props.get("baseline", "")):
                continue
            label = run.findtext(f"{{{NS_A}}}t", "").strip()
            if not re.fullmatch(r"\[\d+(?:\s*[,，–-]\s*\d+)*\]", label):
                continue
            link = props.find(f"{{{NS_A}}}hlinkClick")
            rid = link.get(f"{{{NS_R}}}id") if link is not None else None
            citations.append((page, label, jumps.get((part, rid))))
    for page, label, target in citations:
        note = f"Slide {page}: {label}"
        if not target:
            warnings.append({"code": "CITATION_NO_JUMP", "message": f"{note} has no internal slide link."})
        for group in re.split("[,，]", label[1:-1]):
            ends = [int(v) for v in re.split("[–-]", group)]
            lo, hi = ends[0], ends[-1]
            if (len(ends) > 2 or hi < lo or hi - lo >= len(locations)
                    or any(n not in locations for n in range(lo, hi + 1))):
                warnings.append({"code": "MISSING_REFERENCE", "message": f"{note} has no matching reference."})
                break
            if target and any(locations[n] != target for n in range(lo, hi + 1)):
                warnings.append({"code": "CITATION_WRONG_PAGE", "message": f"{note} points to {target}."})
                break
    return len(citations)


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

        slide_ids = []
        slide_targets = {}
        slide_roots = {}
        jumps = {}
        canvas = (SLIDE_W, SLIDE_H)
        for part in sorted(names):
            if part.endswith(".xml") or part.endswith(".rels"):
                raw = zf.read(part)
                try:
                    root = ET.fromstring(raw)
                except ET.ParseError as exc:
                    errors.append({"code": "MALFORMED_XML", "message": f"{part}: {exc}"})
                    continue
                if root.tag == f"{{{NS_P}}}sld":
                    slide_roots[part] = root
                if part == "ppt/presentation.xml":
                    try:
                        canvas = _canvas(root)
                    except ValueError:
                        canvas = (0, 0)
                    if min(canvas) <= 0:
                        errors.append({"code": "INVALID_SLIDE_SIZE", "message": "Invalid p:sldSz dimensions."})
                    slide_ids = [
                        item.get(f"{{{NS_R}}}id") for item in root.findall(f"{{{NS_P}}}sldIdLst/{{{NS_P}}}sldId")
                    ]
                if part.endswith(".rels"):
                    base = posixpath.dirname(posixpath.dirname(part))
                    for rel in root.findall(f"{{{NS_REL}}}Relationship"):
                        if rel.get("TargetMode") == "External":
                            continue
                        target = unquote(rel.get("Target", "").split("#", 1)[0])
                        resolved = posixpath.normpath(posixpath.join(base, target)).lstrip("/")
                        if resolved not in names:
                            errors.append({"code": "MISSING_RELATIONSHIP_TARGET", "message": f"{part}: {target}"})
                        if (
                            part == "ppt/_rels/presentation.xml.rels"
                            and rel.get("Id")
                            and rel.get("Type") == f"{NS_R}/slide"
                        ):
                            slide_targets[rel.get("Id")] = resolved
                        elif part.startswith("ppt/slides/_rels/") and rel.get("Type") == f"{NS_R}/slide":
                            source = posixpath.join(base, posixpath.basename(part)[:-5])
                            jumps[source, rel.get("Id")] = resolved
                if part.startswith("ppt/slides/slide") and part.endswith(".xml"):
                    txt = raw.decode("utf-8", errors="ignore")
                    hyperlink_count += txt.count("ppaction://hlinksldjump")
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

        layout_parts = sorted(
            n for n in names if n.startswith("ppt/slideLayouts/slideLayout") and n.endswith(".xml")
        )
        slide_parts = sorted(n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml"))

        if not slide_ids:
            errors.append({"code": "NO_SLIDES", "message": "Presentation has no slide IDs."})
        for page, rid in enumerate(slide_ids, 1):
            if slide_targets.get(rid) not in slide_roots:
                errors.append(
                    {"code": "UNRESOLVED_SLIDE_ID", "message": f"Invalid presentation slide reference: {rid}"}
                )
            elif min(canvas) > 0:
                warnings.extend(_picture_warnings(slide_roots[slide_targets[rid]], page, canvas))

        ordered = [(slide_targets[rid], slide_roots[slide_targets[rid]]) for rid in slide_ids
                   if slide_targets.get(rid) in slide_roots]
        superscript_count = _audit_citations(ordered, jumps, warnings)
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
    svg_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Place an optional vector master and PNG fallback in one locked-aspect picture."""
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

    with zipfile.ZipFile(pptx_path, "r") as zin:
        entries = {info.filename: zin.read(info.filename) for info in zin.infolist()}

    presentation = ET.fromstring(entries["ppt/presentation.xml"])
    canvas = _canvas(presentation)
    x_emu = round((canvas[0] - cx) / 2) if x_cm is None else round(x_cm * EMU_PER_CM)
    y_emu = round(y_cm * EMU_PER_CM)
    if not _fits(canvas, x_emu, y_emu, cx, cy):
        raise ValueError(f"Slide {slide_num}: {name} must have positive dimensions and fit inside "
                         f"the {canvas[0]/EMU_PER_CM:.2f} × {canvas[1]/EMU_PER_CM:.2f} cm canvas.")

    # PowerPoint retains part names when the user changes presentation order.
    order = presentation.findall(f"{{{NS_P}}}sldIdLst/{{{NS_P}}}sldId")
    if not 1 <= slide_num <= len(order):
        raise ValueError(f"Slide {slide_num} does not exist in {pptx_path.name}.")
    rid = order[slide_num - 1].get(f"{{{NS_R}}}id")
    rels = ET.fromstring(entries["ppt/_rels/presentation.xml.rels"])
    target = next((r.get("Target") for r in rels if r.get("Id") == rid
                   and r.get("Type") == f"{NS_R}/slide" and r.get("TargetMode") != "External"), None)
    slide_part = posixpath.normpath(posixpath.join("ppt", unquote(target or ""))).lstrip("/")
    if slide_part not in entries or posixpath.dirname(slide_part) != "ppt/slides":
        raise ValueError(f"Cannot resolve slide {slide_num} in {pptx_path.name}.")
    rels_part = f"ppt/slides/_rels/{posixpath.basename(slide_part)}.rels"

    # A single DrawingML picture must have the same aspect ratio in both renderers.
    svg_bytes = svg_path.read_bytes() if svg_path else None
    if svg_bytes is not None:
        svg = ET.fromstring(svg_bytes)
        box = svg.get("viewBox", "").replace(",", " ").split()
        if svg.tag != "{http://www.w3.org/2000/svg}svg" or len(box) != 4:
            raise ValueError("Expected an SVG with a viewBox.")
        _, _, w, h = map(float, box)
        if not (w > 0 and h > 0 and abs((w / h) / (px_w / px_h) - 1) < 0.01):
            raise ValueError("SVG and fallback PNG aspect ratios differ.")

    ct_text = entries["[Content_Types].xml"].decode("utf-8")
    formats = {"png": "image/png"}
    if svg_bytes is not None:
        formats["svg"] = "image/svg+xml"
    for ext, mime in formats.items():
        if f'Extension="{ext}"' not in ct_text:
            ct_text = ct_text.replace("</Types>", f'<Default Extension="{ext}" ContentType="{mime}"/></Types>')
    entries["[Content_Types].xml"] = ct_text.encode("utf-8")

    # Choose unique media filename
    media_idx = 1
    while any(f"ppt/media/eq_{media_idx}.{ext}" in entries for ext in formats):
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
    vector = ""
    if svg_bytes is not None:
        svg_rid = f"rId{max(existing_rids, default=0) + 2}"
        entries[f"ppt/media/eq_{media_idx}.svg"] = svg_bytes
        new_rel += (f'<Relationship Id="{svg_rid}" Type="{NS_R}/image" '
                    f'Target="../media/eq_{media_idx}.svg"/>\n')
        vector = (
            '<a:extLst><a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
            '<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" '
            f'r:embed="{svg_rid}"/></a:ext></a:extLst>'
        )
    rels_text = rels_text.replace("</Relationships>", new_rel + "</Relationships>", 1)
    entries[rels_part] = rels_text.encode("utf-8")

    # Choose next shape id in slide XML
    slide_text = entries[slide_part].decode("utf-8")
    existing_ids = [int(m) for m in _re.findall(r'<p:cNvPr id="(\d+)"', slide_text)]
    next_sp_id = (max(existing_ids) if existing_ids else 100) + 1

    pic_xml = (
        f'<p:pic>'
        f'<p:nvPicPr><p:cNvPr id="{next_sp_id}" name="{_x(name)}" descr="{_x(name)}"/>'
        f'<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
        f'<p:blipFill><a:blip r:embed="{next_rid}">{vector}</a:blip><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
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
    init_p.add_argument("--title", default="学术汇报", help="Presentation main title.")
    init_p.add_argument("--short-title", default="", help="Short title in footer center.")
    init_p.add_argument("--subtitle", default="", help="Optional subtitle on cover.")
    init_p.add_argument("--author", default="", help="Author name in footer left and cover.")
    init_p.add_argument("--email", default="", help="Author email on cover.")
    init_p.add_argument("--institute", default="ShanghaiTech University", help="Institute name in footer right.")
    init_p.add_argument("--date", default="", help="Custom cover date string.")
    init_p.add_argument(
        "--sections",
        default=",".join(DEFAULT_SECTIONS),
        help="Comma-separated top-bar section names (evenly divided across header).",
    )
    init_p.add_argument("--toc", action="store_true", help="Include a numbered table of contents.")
    init_p.add_argument("--topic", action="append", help="One subtitle per section, in order. Implies --toc.")
    init_p.set_defaults(func=cmd_init)

    example_p = sub.add_parser("example", help="Build the bundled scheduling example with editable tables and timelines.")
    example_p.add_argument("output_file", help="Output .pptx file path.")
    example_p.set_defaults(func=cmd_example)

    audit_p = sub.add_parser("audit", help="Validate OOXML integrity and Slide Master structure of a .pptx file.")
    audit_p.add_argument("pptx_file", help="Path to .pptx file.")
    audit_p.set_defaults(func=cmd_audit)

    embed_p = sub.add_parser("embed-png", help="Embed a high-DPI transparent PNG (e.g. MathJax formula) into a slide.")
    embed_p.add_argument("pptx_file", help="Target .pptx file to update in-place.")
    embed_p.add_argument("--slide", type=int, required=True, help="1-based slide index.")
    embed_p.add_argument("--png", required=True, help="Path to PNG image (e.g. rendered by render_eq.js).")
    embed_p.add_argument("--svg", help="Matching SVG master with viewBox. PNG remains the fallback.")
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
        toc=args.toc,
        topics=args.topic,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def cmd_example(args: argparse.Namespace) -> int:
    res = create_shtu_pptx(Path(args.output_file), example=True)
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
            svg_path=Path(args.svg) if args.svg else None,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False))
        return 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
