#!/usr/bin/env python3
"""Deterministic Style B-Blueprint SVG diagram renderer & Mermaid theme synchronizer.

Zero external dependencies (pure Python stdlib).
Visual tokens are loaded from assets/style_b_tokens.json (default theme: 'blueprint' / C++).

Subcommands:
  mindmap       Render horizontal numbered mindmap SVG from JSON spec
  architecture  Render layered swimlane architecture SVG from JSON spec
  pipeline      Render gated workflow / pipeline SVG from JSON spec
  bitfield      Render register bitfield / frame layout SVG from JSON spec
  control-loop  Render feedback control loop SVG with true math subscripts
  mermaid-theme Emit canonical Mermaid theme snippet or sync Markdown Mermaid blocks
"""

from __future__ import annotations

import argparse
from html import escape
import json
from pathlib import Path
import re
import sys

SKILL_ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = SKILL_ROOT / "assets" / "style_b_tokens.json"

MATH_TOKEN_RE = re.compile(r"([A-Za-z\u0370-\u03ff])_([A-Za-z0-9\u0370-\u03ff]+)(\*)?")
MERMAID_FENCE_RE = re.compile(r"(```mermaid\s*\n)(.*?)(\n```)", re.S)


def load_tokens(theme_name: str | None = None) -> tuple[dict, dict]:
    raw = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    chosen = theme_name or raw["default_theme"]
    if chosen not in raw["themes"]:
        raise ValueError(f"unknown theme {chosen!r}; choose from {sorted(raw['themes'])}")
    return raw["fonts"], raw["themes"][chosen]


def estimate_text_px(text: str, font_size: float = 12.0) -> float:
    """Estimate rendered width in px with safe margin across Windows/macOS/Linux sans fonts."""
    width = 0.0
    for ch in text:
        if ord(ch) > 127:
            width += font_size * 1.02
        elif ch in "ilI1.,:;|! ":
            width += font_size * 0.42
        elif ch.isupper() or ch in "mwMW@#%":
            width += font_size * 0.72
        else:
            width += font_size * 0.58
    return width


def format_math_tspans(text: str, sub_size: float = 10.0) -> str:
    """Convert simple 'x_sub' or 'x_sub*' tokens into true SVG <tspan> subscripts/superscripts."""
    out: list[str] = []
    pos = 0
    for m in MATH_TOKEN_RE.finditer(text):
        if m.start() > pos:
            out.append(escape(text[pos : m.start()]))
        var, sub, star = m.group(1), m.group(2), m.group(3)
        out.append(escape(var))
        out.append(f'<tspan dy="2.5" font-size="{sub_size:g}">{escape(sub)}</tspan>')
        if star:
            out.append(f'<tspan dy="-5" font-size="{sub_size:g}">*</tspan><tspan dy="2.5">&#8203;</tspan>')
        else:
            out.append('<tspan dy="-2.5">&#8203;</tspan>')
        pos = m.end()
    if pos < len(text):
        out.append(escape(text[pos:]))
    return "".join(out)


def _svg_defs(theme: dict, pid: str = "sb") -> str:
    return f"""  <defs>
    <marker id="{pid}_arr" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{theme['line']}"/>
    </marker>
    <marker id="{pid}_arr_f" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{theme['line_focus']}"/>
    </marker>
    <marker id="{pid}_arr_a" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{theme['roles']['alert']['stroke']}"/>
    </marker>
    <pattern id="{pid}_hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="7" height="7" fill="#F8FAFC"/>
      <line x1="0" y1="0" x2="0" y2="7" stroke="#CBD5E1" stroke-width="1.2"/>
    </pattern>
  </defs>"""


def _svg_header(title: str, subtitle: str, width: float, fonts: dict, theme: dict) -> tuple[str, float]:
    if not title and not subtitle:
        return "", 16.0
    parts = []
    y = 28.0
    if title:
        parts.append(
            f'  <text x="20" y="{y:g}" font-family="{fonts["sans"]}" font-size="14.5" font-weight="700" fill="{theme["ink"]}">{escape(title)}</text>'
        )
    if subtitle:
        parts.append(
            f'  <text x="{width - 20:g}" y="{y:g}" text-anchor="end" font-family="{fonts["mono"]}" font-size="10.5" fill="{theme["ink_muted"]}">{escape(subtitle)}</text>'
        )
    parts.append(
        f'  <line x1="20" y1="{y + 11:g}" x2="{width - 20:g}" y2="{y + 11:g}" stroke="{theme["panel_border"]}" stroke-width="0.85"/>'
    )
    return "\n".join(parts), y + 24.0


def _draw_box(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    sub: str,
    role: str,
    fonts: dict,
    theme: dict,
    *,
    rx_override: float | None = None,
    badge: str = "",
    math_sub: bool = False,
) -> str:
    r = theme["roles"].get(role, theme["roles"]["regular"])
    rx = theme["rx"] if rx_override is None else rx_override
    sw = theme["stroke_focus_w"] if role in ("primary", "gate", "alert") else theme["stroke_w"]
    out = [
        f'  <rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" fill="{r["fill"]}" stroke="{r["stroke"]}" stroke-width="{sw:g}"/>'
    ]
    cx = x + w / 2
    t_str = f"{badge} {title}".strip() if badge else title
    if sub:
        sub_svg = format_math_tspans(sub, 10.0) if math_sub else escape(sub)
        out.append(
            f'  <text x="{cx:g}" y="{y + h * 0.43:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="12.5" font-weight="700" fill="{theme["ink"]}">{escape(t_str)}</text>'
        )
        out.append(
            f'  <text x="{cx:g}" y="{y + h * 0.77:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="10.8" fill="{r["sub"]}">{sub_svg}</text>'
        )
    else:
        out.append(
            f'  <text x="{cx:g}" y="{y + h * 0.57:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="12.5" font-weight="700" fill="{theme["ink"]}">{escape(t_str)}</text>'
        )
    return "\n".join(out)


def render_mindmap(spec: dict, theme_name: str | None = None) -> str:
    fonts, theme = load_tokens(theme_name)
    root = spec.get("root") or {}
    root_title = str(root.get("title", spec.get("title", "System")))
    root_sub = str(root.get("sub", ""))
    branches = spec.get("branches") or []
    if not branches:
        raise ValueError("mindmap requires at least one branch")

    rw = max(136.0, estimate_text_px(root_title, 13.0) + 34.0, estimate_text_px(root_sub, 10.5) + 30.0)
    rh = 52.0 if root_sub else 40.0
    bw = max(144.0, *(estimate_text_px(str(b["label"]), 12.2) + 56.0 for b in branches))
    bh = 34.0
    max_leaf_w = max(
        (estimate_text_px(str(lf), 11.8) for b in branches for lf in (b.get("leaves") or [""])),
        default=120.0,
    )

    x_root = 26.0
    x_branch = x_root + rw + 54.0
    x_leaf = x_branch + bw + 54.0
    width = max(680.0, round(x_leaf + max_leaf_w + 46.0))

    header_svg, top_y = _svg_header(str(spec.get("title", "")), str(spec.get("subtitle", "")), width, fonts, theme)

    # Calculate per-branch block height cleanly so leaves never collide
    leaf_step = 26.0
    branch_gap = 20.0
    branch_centers: list[float] = []
    leaf_positions: list[list[float]] = []
    cur_y = top_y + 12.0
    for b in branches:
        leaves = list(b.get("leaves") or [])
        n = max(1, len(leaves))
        block_h = max(bh, (n - 1) * leaf_step + 24.0)
        cy = cur_y + block_h / 2.0
        branch_centers.append(cy)
        if leaves:
            start_ly = cy - ((len(leaves) - 1) * leaf_step) / 2.0
            leaf_positions.append([start_ly + i * leaf_step for i in range(len(leaves))])
        else:
            leaf_positions.append([])
        cur_y += block_h + branch_gap

    height = round(cur_y + 8.0)
    root_cy = (branch_centers[0] + branch_centers[-1]) / 2.0
    y_root = root_cy - rh / 2.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" role="img" aria-label="{escape(root_title)}">',
        _svg_defs(theme, "mm"),
        f'  <rect width="{width:g}" height="{height:g}" fill="{theme["bg"]}"/>',
        header_svg,
        f'  <rect x="{x_root:g}" y="{y_root:g}" width="{rw:g}" height="{rh:g}" rx="3" fill="{theme["root_fill"]}"/>',
    ]
    if root_sub:
        parts.append(
            f'  <text x="{x_root + rw/2:g}" y="{y_root + 23:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="12.8" font-weight="700" fill="{theme["root_text"]}">{escape(root_title)}</text>'
        )
        parts.append(
            f'  <text x="{x_root + rw/2:g}" y="{y_root + 40:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="10.2" fill="{theme["root_sub"]}">{escape(root_sub)}</text>'
        )
    else:
        parts.append(
            f'  <text x="{x_root + rw/2:g}" y="{root_cy + 4.5:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="13" font-weight="700" fill="{theme["root_text"]}">{escape(root_title)}</text>'
        )

    for idx, (b, cy, lys) in enumerate(zip(branches, branch_centers, leaf_positions), 1):
        num = str(b.get("id", f"{idx:02d}"))
        is_focal = bool(b.get("focal", idx == 1))
        role = str(b.get("role", "primary" if is_focal else "regular"))
        r = theme["roles"].get(role, theme["roles"]["regular"])
        stroke = r["stroke"]
        fill = r["fill"]
        sw = theme["stroke_focus_w"] if is_focal or role in ("primary", "alert") else theme["stroke_w"]
        mx = (x_root + rw + x_branch) / 2.0
        parts.append(
            f'  <path d="M {x_root + rw:g} {root_cy:g} C {mx:g} {root_cy:g}, {mx:g} {cy:g}, {x_branch:g} {cy:g}" fill="none" stroke="{stroke}" stroke-width="{1.5 if is_focal else 1.2:g}"/>'
        )
        by = cy - bh / 2.0
        parts.append(
            f'  <rect x="{x_branch:g}" y="{by:g}" width="{bw:g}" height="{bh:g}" rx="{theme["rx"]:g}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}"/>'
        )
        parts.append(
            f'  <rect x="{x_branch + 5:g}" y="{by + 6:g}" width="24" height="22" rx="1.5" fill="{stroke}" fill-opacity="0.12"/>'
        )
        parts.append(
            f'  <text x="{x_branch + 17:g}" y="{cy + 4:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="10.2" font-weight="700" fill="{stroke}">{escape(num)}</text>'
        )
        parts.append(
            f'  <text x="{x_branch + 37:g}" y="{cy + 4.5:g}" font-family="{fonts["sans"]}" font-size="12" font-weight="700" fill="{theme["ink"]}">{escape(str(b["label"]))}</text>'
        )
        for leaf, ly in zip(b.get("leaves") or [], lys):
            pmx = (x_branch + bw + x_leaf) / 2.0
            parts.append(
                f'  <path d="M {x_branch + bw:g} {cy:g} C {pmx:g} {cy:g}, {pmx:g} {ly:g}, {x_leaf:g} {ly:g}" fill="none" stroke="{theme["line_dash"]}" stroke-width="1.0"/>'
            )
            parts.append(f'  <rect x="{x_leaf - 2.2:g}" y="{ly - 2.2:g}" width="4.4" height="4.4" rx="1" fill="{stroke}"/>')
            parts.append(
                f'  <text x="{x_leaf + 10:g}" y="{ly + 4:g}" font-family="{fonts["sans"]}" font-size="11.8" fill="{theme["ink_sub"]}">{escape(str(leaf))}</text>'
            )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def render_architecture(spec: dict, theme_name: str | None = None) -> str:
    fonts, theme = load_tokens(theme_name)
    layers = spec.get("layers") or []
    if not layers:
        raise ValueError("architecture requires at least one layer")

    max_cols = max(len(layer.get("nodes") or []) for layer in layers)
    if max_cols == 0:
        raise ValueError("architecture layers must contain nodes")

    max_node_w = 156.0
    for layer in layers:
        for nd in layer.get("nodes") or []:
            max_node_w = max(
                max_node_w,
                estimate_text_px(str(nd.get("title", "")), 12.5) + 34.0,
                estimate_text_px(str(nd.get("sub", "")), 10.8) + 28.0,
            )
    col_gap = 34.0
    pad_x = 22.0
    inner_w = max_cols * max_node_w + (max_cols - 1) * col_gap + 40.0
    width = max(680.0, round(inner_w + pad_x * 2))

    header_svg, top_y = _svg_header(str(spec.get("title", "")), str(spec.get("subtitle", "")), width, fonts, theme)

    band_h = 80.0
    band_gap = 28.0
    node_h = 50.0
    height = round(top_y + len(layers) * band_h + (len(layers) - 1) * band_gap + 24.0)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" role="img" aria-label="{escape(str(spec.get("title", "Architecture")))}">',
        _svg_defs(theme, "ar"),
        f'  <rect width="{width:g}" height="{height:g}" fill="{theme["bg"]}"/>',
        header_svg,
    ]

    node_geom: dict[str, tuple[float, float, float, float, int]] = {}
    band_w = width - pad_x * 2
    for li, layer in enumerate(layers):
        by = top_y + 6.0 + li * (band_h + band_gap)
        badge = str(layer.get("badge", f"L{li + 1}"))
        parts.append(
            f'  <rect x="{pad_x:g}" y="{by:g}" width="{band_w:g}" height="{band_h:g}" rx="{theme["rx"]:g}" fill="{theme["band_bg"]}" stroke="{theme["band_border"]}" stroke-width="0.9" stroke-dasharray="4 3"/>'
        )
        bw_badge = max(66.0, estimate_text_px(badge, 10.2) + 18.0)
        parts.append(
            f'  <rect x="{pad_x + 8:g}" y="{by - 8:g}" width="{bw_badge:g}" height="16" rx="1.5" fill="#FFFFFF" stroke="{theme["band_border"]}" stroke-width="0.8"/>'
        )
        parts.append(
            f'  <text x="{pad_x + 8 + bw_badge/2:g}" y="{by + 3.5:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="10" font-weight="700" fill="{theme["ink_sub"]}">{escape(badge)}</text>'
        )

        nodes = layer.get("nodes") or []
        row_total = len(nodes) * max_node_w + (len(nodes) - 1) * col_gap
        start_x = pad_x + (band_w - row_total) / 2.0
        ny = by + (band_h - node_h) / 2.0 + 3.0
        for ni, nd in enumerate(nodes):
            nx = start_x + ni * (max_node_w + col_gap)
            role = str(nd.get("role", "regular"))
            nbadge = str(nd.get("badge", "×" if role == "alert" else ""))
            parts.append(
                _draw_box(nx, ny, max_node_w, node_h, str(nd["title"]), str(nd.get("sub", "")), role, fonts, theme, badge=nbadge)
            )
            node_geom[str(nd["id"])] = (nx, ny, max_node_w, node_h, li)

    # Render links (same-layer horizontal or cross-layer vertical)
    for lk in spec.get("links") or []:
        src = node_geom.get(str(lk["from"]))
        dst = node_geom.get(str(lk["to"]))
        if not src or not dst:
            raise ValueError(f"architecture link references unknown node: {lk}")
        sx, sy, sw, sh, sli = src
        dx, dy, dw, dh, dli = dst
        focus = bool(lk.get("focus", False))
        dashed = bool(lk.get("dashed", False))
        st = theme["line_focus"] if focus else theme["line"]
        lw = theme["stroke_focus_w"] if focus else 1.2
        mk = "url(#ar_arr_f)" if focus else "url(#ar_arr)"
        dash_attr = ' stroke-dasharray="4 3"' if dashed else ""
        label = str(lk.get("label", ""))

        if sli == dli:
            y_mid = sy + sh / 2.0
            if dx >= sx:
                x1, x2 = sx + sw, dx - 2.0
            else:
                x1, x2 = sx, dx + dw + 2.0
            parts.append(
                f'  <line x1="{x1:g}" y1="{y_mid:g}" x2="{x2:g}" y2="{y_mid:g}" stroke="{st}" stroke-width="{lw:g}"{dash_attr} marker-end="{mk}"/>'
            )
            if label:
                lx = (x1 + x2) / 2.0
                parts.append(
                    f'  <text x="{lx:g}" y="{y_mid - 7:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="10.2" fill="{theme["ink_sub"]}">{escape(label)}</text>'
                )
        else:
            cx1, cx2 = sx + sw / 2.0, dx + dw / 2.0
            if dli > sli:
                y1, y2 = sy + sh, dy - 2.0
                gap_y = sy + sh + (dy - (sy + sh)) / 2.0
            else:
                y1, y2 = sy, dy + dh + 2.0
                gap_y = dy + dh + (sy - (dy + dh)) / 2.0
            if abs(cx1 - cx2) < 1.0:
                parts.append(
                    f'  <line x1="{cx1:g}" y1="{y1:g}" x2="{cx2:g}" y2="{y2:g}" stroke="{st}" stroke-width="{lw:g}"{dash_attr} marker-end="{mk}"/>'
                )
            else:
                parts.append(
                    f'  <path d="M {cx1:g} {y1:g} L {cx1:g} {gap_y:g} L {cx2:g} {gap_y:g} L {cx2:g} {y2:g}" fill="none" stroke="{st}" stroke-width="{lw:g}"{dash_attr} marker-end="{mk}"/>'
                )
            if label:
                lx = (cx1 + cx2) / 2.0
                pw = max(56.0, estimate_text_px(label, 10.2) + 16.0)
                parts.append(
                    f'  <rect x="{lx - pw/2:g}" y="{gap_y - 8.5:g}" width="{pw:g}" height="17" rx="8.5" fill="#FFFFFF" stroke="{theme["panel_border"]}" stroke-width="0.8"/>'
                )
                parts.append(
                    f'  <text x="{lx:g}" y="{gap_y + 3.5:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="10.2" fill="{theme["ink_sub"]}">{escape(label)}</text>'
                )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def render_pipeline(spec: dict, theme_name: str | None = None) -> str:
    fonts, theme = load_tokens(theme_name)
    steps = spec.get("steps") or []
    if not steps:
        raise ValueError("pipeline requires at least one step")

    step_ws: list[float] = []
    for st in steps:
        is_gate = bool(st.get("gate", st.get("role") == "gate"))
        extra = 42.0 if is_gate else 32.0
        w = max(92.0, estimate_text_px(str(st["title"]), 12.5) + extra, estimate_text_px(str(st.get("sub", "")), 10.8) + 26.0)
        step_ws.append(round(w))

    gaps = [max(32.0, estimate_text_px(str(st.get("pass_label", "")), 10.2) + 18.0) for st in steps[:-1]]
    total_row_w = sum(step_ws) + sum(gaps)
    width = max(680.0, round(total_row_w + 48.0))
    has_reject = any(st.get("reject") for st in steps)
    has_loops = bool(spec.get("loops"))

    header_svg, top_y = _svg_header(str(spec.get("title", "")), str(spec.get("subtitle", "")), width, fonts, theme)
    row_y = top_y + 18.0
    row_h = 50.0
    height = round(row_y + row_h + (122.0 if (has_reject or has_loops) else 32.0))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" role="img" aria-label="{escape(str(spec.get("title", "Pipeline")))}">',
        _svg_defs(theme, "pl"),
        f'  <rect width="{width:g}" height="{height:g}" fill="{theme["bg"]}"/>',
        header_svg,
    ]

    geom: dict[str, tuple[float, float, float, float]] = {}
    cur_x = (width - total_row_w) / 2.0
    for i, (st, w) in enumerate(zip(steps, step_ws)):
        is_gate = bool(st.get("gate", st.get("role") == "gate"))
        role = str(st.get("role", "gate" if is_gate else "regular"))
        badge = str(st.get("badge", "◆" if is_gate else ("×" if role == "alert" else "")))
        h = 46.0 if is_gate else row_h
        y = row_y + (row_h - h) / 2.0
        parts.append(
            _draw_box(
                cur_x, y, w, h, str(st["title"]), str(st.get("sub", "")), role, fonts, theme,
                rx_override=theme["pill_rx"] if is_gate else None, badge=badge
            )
        )
        geom[str(st["id"])] = (cur_x, y, w, h)

        if i < len(steps) - 1:
            g = gaps[i]
            x1, x2 = cur_x + w, cur_x + w + g - 2.0
            ym = row_y + row_h / 2.0
            focus = role in ("primary", "gate")
            col = theme["line_focus"] if focus else theme["line"]
            mk = "url(#pl_arr_f)" if focus else "url(#pl_arr)"
            parts.append(
                f'  <line x1="{x1:g}" y1="{ym:g}" x2="{x2:g}" y2="{ym:g}" stroke="{col}" stroke-width="{theme["stroke_focus_w"] if focus else 1.2:g}" marker-end="{mk}"/>'
            )
            plab = str(st.get("pass_label", ""))
            if plab:
                parts.append(
                    f'  <text x="{(x1 + x2)/2:g}" y="{ym - 8:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="10.2" font-weight="700" fill="{theme["line_focus"]}">{escape(plab)}</text>'
                )

        rej = st.get("reject")
        if rej:
            rw = max(132.0, estimate_text_px(str(rej["title"]), 12.2) + 38.0, estimate_text_px(str(rej.get("sub", "")), 10.8) + 26.0)
            cx = cur_x + w / 2.0
            rx_box = max(20.0, min(width - rw - 20.0, cx - rw / 2.0))
            ry_box = row_y + row_h + 52.0
            parts.append(
                f'  <line x1="{cx:g}" y1="{y + h:g}" x2="{cx:g}" y2="{ry_box - 2:g}" stroke="{theme["roles"]["alert"]["stroke"]}" stroke-width="1.4" marker-end="url(#pl_arr_a)"/>'
            )
            rlab = str(rej.get("label", ""))
            if rlab:
                parts.append(
                    f'  <text x="{cx + 8:g}" y="{y + h + (ry_box - (y + h))/2 + 3:g}" font-family="{fonts["sans"]}" font-size="10.2" font-weight="700" fill="{theme["roles"]["alert"]["stroke"]}">{escape(rlab)}</text>'
                )
            parts.append(
                _draw_box(rx_box, ry_box, rw, 46.0, str(rej["title"]), str(rej.get("sub", "")), "alert", fonts, theme, badge="×")
            )

        cur_x += w + (gaps[i] if i < len(gaps) else 0.0)

    for li, lp in enumerate(spec.get("loops") or []):
        src = geom.get(str(lp["from"]))
        dst = geom.get(str(lp["to"]))
        if not src or not dst:
            raise ValueError(f"pipeline loop references unknown step: {lp}")
        sx = src[0] + src[2] / 2.0
        sy = src[1] + src[3]
        dx = dst[0] + dst[2] / 2.0
        dy = dst[1] + dst[3]
        loop_y = row_y + row_h + 74.0 + li * 26.0
        parts.append(
            f'  <path d="M {sx:g} {sy:g} L {sx:g} {loop_y:g} L {dx:g} {loop_y:g} L {dx:g} {dy + 2:g}" fill="none" stroke="{theme["line_dash"]}" stroke-width="1.2" stroke-dasharray="5 4" marker-end="url(#pl_arr)"/>'
        )
        llab = str(lp.get("label", ""))
        if llab:
            lw = max(84.0, estimate_text_px(llab, 10.2) + 18.0)
            lx = (sx + dx) / 2.0
            parts.append(
                f'  <rect x="{lx - lw/2:g}" y="{loop_y - 10:g}" width="{lw:g}" height="20" rx="10" fill="#FFFFFF" stroke="{theme["panel_border"]}" stroke-width="0.8"/>'
            )
            parts.append(
                f'  <text x="{lx:g}" y="{loop_y + 3.5:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="10.2" fill="{theme["ink_sub"]}">{escape(llab)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def render_bitfield(spec: dict, theme_name: str | None = None) -> str:
    fonts, theme = load_tokens(theme_name)
    total_bits = int(spec.get("bits", 32))
    fields = spec.get("fields") or []
    if total_bits <= 0 or not fields:
        raise ValueError("bitfield requires positive bits and at least one field")

    width = 700.0
    meta_parts = []
    if spec.get("offset"):
        meta_parts.append(f"Offset: {spec['offset']}")
    if spec.get("reset"):
        meta_parts.append(f"Reset: {spec['reset']}")
    subtitle = "  |  ".join(meta_parts)

    header_svg, top_y = _svg_header(str(spec.get("title", f"Register ({total_bits}-bit)")), subtitle, width, fonts, theme)

    x0 = 24.0
    total_w = width - 48.0
    bw = total_w / total_bits
    y_box = top_y + 24.0
    h_box = 54.0

    rows = (len(fields) + 1) // 2
    legend_y0 = y_box + h_box + 30.0
    height = round(legend_y0 + rows * 26.0 + 12.0)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" role="img" aria-label="{escape(str(spec.get("title", "Bitfield")))}">',
        _svg_defs(theme, "bf"),
        f'  <rect width="{width:g}" height="{height:g}" fill="{theme["bg"]}"/>',
        header_svg,
    ]

    for f in fields:
        msb, lsb = int(f["msb"]), int(f["lsb"])
        if not (0 <= lsb <= msb < total_bits):
            raise ValueError(f"bitfield range out of bounds: [{msb}:{lsb}] for {total_bits}-bit register")
        x_left = x0 + (total_bits - 1 - msb) * bw
        x_right = x0 + (total_bits - lsb) * bw
        parts.append(
            f'  <line x1="{x_left:.1f}" y1="{y_box - 17:g}" x2="{x_left:.1f}" y2="{y_box:g}" stroke="#CBD5E1" stroke-width="0.8"/>'
        )
        parts.append(
            f'  <text x="{x_left + 3.5:.1f}" y="{y_box - 6:g}" font-family="{fonts["mono"]}" font-size="10" fill="{theme["ink_muted"]}">{msb}</text>'
        )
        if lsb != msb:
            parts.append(
                f'  <text x="{x_right - 3.5:.1f}" y="{y_box - 6:g}" text-anchor="end" font-family="{fonts["mono"]}" font-size="10" fill="{theme["ink_muted"]}">{lsb}</text>'
            )
    parts.append(
        f'  <line x1="{x0 + total_w:.1f}" y1="{y_box - 17:g}" x2="{x0 + total_w:.1f}" y2="{y_box:g}" stroke="#CBD5E1" stroke-width="0.8"/>'
    )

    for f in fields:
        msb, lsb = int(f["msb"]), int(f["lsb"])
        name = str(f["name"])
        access = str(f.get("access", "R/W"))
        role = str(f.get("role", "reserved" if name.upper().startswith("RES") else "regular"))
        x_left = x0 + (total_bits - 1 - msb) * bw
        w = (msb - lsb + 1) * bw
        if role == "reserved":
            stroke, fill, sub_col, sw = "#94A3B8", "url(#bf_hatch)", "#64748B", 1.05
        else:
            r = theme["roles"].get(role, theme["roles"]["regular"])
            stroke, fill, sub_col = r["stroke"], r["fill"], r["sub"]
            sw = theme["stroke_focus_w"] if role in ("primary", "alert") else theme["stroke_w"]
        parts.append(
            f'  <rect x="{x_left:.1f}" y="{y_box:g}" width="{w:.1f}" height="{h_box:g}" rx="1.5" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}"/>'
        )
        cx = x_left + w / 2.0
        bit_cnt = msb - lsb + 1
        meta_full = f"{bit_cnt}b · {access}"
        short_name = name if estimate_text_px(name, 11.0) + 10 <= w else name.split("_")[0]
        short_meta = meta_full if estimate_text_px(meta_full, 10.0) + 8 <= w else access
        fsize = 11.2 if w >= 72 else 10.0
        parts.append(
            f'  <text x="{cx:.1f}" y="{y_box + 24:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="{fsize:g}" font-weight="700" fill="{theme["ink"]}">{escape(short_name)}</text>'
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{y_box + 42:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="10" fill="{sub_col}">{escape(short_meta)}</text>'
        )

    for idx, f in enumerate(fields):
        col, row = idx // rows, idx % rows
        tx, ty = 24.0 + col * 328.0, legend_y0 + row * 26.0
        name = str(f["name"])
        role = str(f.get("role", "reserved" if name.upper().startswith("RES") else "regular"))
        if role == "reserved":
            parts.append(
                f'  <rect x="{tx:g}" y="{ty - 9.5:g}" width="9" height="9" rx="1.5" fill="url(#bf_hatch)" stroke="#94A3B8" stroke-width="0.8"/>'
            )
        else:
            r = theme["roles"].get(role, theme["roles"]["regular"])
            parts.append(f'  <rect x="{tx:g}" y="{ty - 9.5:g}" width="9" height="9" rx="1.5" fill="{r["stroke"]}"/>')
        parts.append(
            f'  <text x="{tx + 15:g}" y="{ty - 1:g}" font-family="{fonts["mono"]}" font-size="10.8" font-weight="700" fill="{theme["ink"]}">[{f["msb"]}:{f["lsb"]}] {escape(name)}</text>'
        )
        parts.append(
            f'  <text x="{tx + 152:g}" y="{ty - 1:g}" font-family="{fonts["sans"]}" font-size="11.2" fill="{theme["ink_sub"]}">{escape(str(f.get("desc", "")))}</text>'
        )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def render_control_loop(spec: dict, theme_name: str | None = None) -> str:
    fonts, theme = load_tokens(theme_name)
    blocks = spec.get("blocks") or []
    if not blocks:
        raise ValueError("control-loop requires at least one forward block")

    ff = spec.get("feedforward")
    fb = spec.get("feedback")
    inp = spec.get("input") or {"label": "参考", "symbol": "r"}
    outp = spec.get("output") or {"symbol": "y"}

    block_ws = [
        max(146.0, estimate_text_px(str(b["title"]), 12.5) + 34.0, estimate_text_px(str(b.get("sub", "")), 10.8) + 26.0)
        for b in blocks
    ]
    arrow_gap = 64.0
    ff_idx = int(ff.get("after_block", 0)) if ff else -1

    # Layout x positions
    cur_x = 112.0
    sum1_cx = cur_x + 56.0
    cur_x = sum1_cx + 15.0 + arrow_gap
    block_xs: list[float] = []
    ff_cx: float | None = None
    for idx, bw in enumerate(block_ws):
        block_xs.append(cur_x)
        cur_x += bw
        if idx == ff_idx:
            ff_cx = cur_x + arrow_gap
            cur_x = ff_cx + 15.0 + arrow_gap
        elif idx < len(block_ws) - 1:
            cur_x += arrow_gap

    tap_x = cur_x + 48.0
    end_x = tap_x + 62.0
    width = max(780.0, round(end_x + 30.0))

    header_svg, top_y = _svg_header(str(spec.get("title", "Control Loop")), str(spec.get("subtitle", "")), width, fonts, theme)
    y_mid = top_y + (64.0 if ff else 46.0)
    fb_y = y_mid + 74.0
    height = round(fb_y + (44.0 if fb else 26.0))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" role="img" aria-label="{escape(str(spec.get("title", "Control Loop")))}">',
        _svg_defs(theme, "cl"),
        f'  <rect width="{width:g}" height="{height:g}" fill="{theme["bg"]}"/>',
        header_svg,
    ]

    # Input label + arrow into summing junction
    parts.append(
        f'  <text x="26" y="{y_mid - 10:g}" font-family="{fonts["sans"]}" font-size="11.5" font-weight="700" fill="{theme["ink"]}">{escape(str(inp.get("label", "参考")))}</text>'
    )
    parts.append(
        f'  <text x="26" y="{y_mid + 14:g}" font-family="{fonts["mono"]}" font-size="11.5" fill="{theme["ink_muted"]}">{format_math_tspans(str(inp.get("symbol", "r")))}</text>'
    )
    parts.append(
        f'  <line x1="94" y1="{y_mid:g}" x2="{sum1_cx - 17:g}" y2="{y_mid:g}" stroke="{theme["line_focus"]}" stroke-width="{theme["stroke_focus_w"]:g}" marker-end="url(#cl_arr_f)"/>'
    )
    parts.append(
        f'  <circle cx="{sum1_cx:g}" cy="{y_mid:g}" r="15" fill="#FFFFFF" stroke="{theme["ink"]}" stroke-width="1.35"/>'
    )
    parts.append(
        f'  <text x="{sum1_cx:g}" y="{y_mid + 4.5:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="13" font-weight="700" fill="{theme["ink"]}">Σ</text>'
    )
    parts.append(f'  <text x="{sum1_cx - 24:g}" y="{y_mid - 8:g}" font-family="{fonts["mono"]}" font-size="12" fill="{theme["ink"]}">+</text>')
    if fb:
        parts.append(
            f'  <text x="{sum1_cx + 10:g}" y="{y_mid + 30:g}" font-family="{fonts["mono"]}" font-size="13" font-weight="700" fill="{theme["roles"]["alert"]["stroke"]}">−</text>'
        )

    # Forward blocks & connectors
    prev_x = sum1_cx + 15.0
    for idx, (b, bx, bw) in enumerate(zip(blocks, block_xs, block_ws)):
        in_lab = str(b.get("in_label", ""))
        parts.append(
            f'  <line x1="{prev_x:g}" y1="{y_mid:g}" x2="{bx - 2:g}" y2="{y_mid:g}" stroke="{theme["line_focus"] if idx <= 1 else theme["line"]}" stroke-width="{theme["stroke_focus_w"] if idx <= 1 else 1.3:g}" marker-end="{"url(#cl_arr_f)" if idx <= 1 else "url(#cl_arr)"}"/>'
        )
        if in_lab:
            parts.append(
                f'  <text x="{(prev_x + bx)/2:g}" y="{y_mid - 8:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="11" fill="{theme["ink_sub"]}">{format_math_tspans(in_lab)}</text>'
            )
        role = str(b.get("role", "primary" if idx == 0 else "regular"))
        badge = str(b.get("badge", "×" if role == "alert" else ""))
        parts.append(
            _draw_box(bx, y_mid - 28.0, bw, 56.0, str(b["title"]), str(b.get("sub", "")), role, fonts, theme, badge=badge, math_sub=True)
        )
        prev_x = bx + bw

        if idx == ff_idx and ff_cx is not None:
            parts.append(
                f'  <line x1="{prev_x:g}" y1="{y_mid:g}" x2="{ff_cx - 17:g}" y2="{y_mid:g}" stroke="{theme["line_focus"]}" stroke-width="{theme["stroke_focus_w"]:g}" marker-end="url(#cl_arr_f)"/>'
            )
            ff_in = str(ff.get("in_label", ""))
            if ff_in:
                parts.append(
                    f'  <text x="{(prev_x + ff_cx - 15)/2:g}" y="{y_mid - 8:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="11" fill="{theme["ink_sub"]}">{format_math_tspans(ff_in)}</text>'
                )
            parts.append(
                f'  <circle cx="{ff_cx:g}" cy="{y_mid:g}" r="15" fill="#FFFFFF" stroke="{theme["ink"]}" stroke-width="1.35"/>'
            )
            parts.append(
                f'  <text x="{ff_cx:g}" y="{y_mid + 4.5:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="13" font-weight="700" fill="{theme["ink"]}">+</text>'
            )
            parts.append(
                f'  <line x1="{ff_cx:g}" y1="{y_mid - 46:g}" x2="{ff_cx:g}" y2="{y_mid - 17:g}" stroke="{theme["line_focus"]}" stroke-width="1.3" marker-end="url(#cl_arr_f)"/>'
            )
            parts.append(
                f'  <text x="{ff_cx:g}" y="{y_mid - 53:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="11" fill="{theme["line_focus"]}">{format_math_tspans(str(ff.get("label", "前馈")))}</text>'
            )
            prev_x = ff_cx + 15.0

    # Output arrow
    parts.append(
        f'  <line x1="{prev_x:g}" y1="{y_mid:g}" x2="{end_x - 2:g}" y2="{y_mid:g}" stroke="{theme["line"]}" stroke-width="1.35" marker-end="url(#cl_arr)"/>'
    )
    parts.append(
        f'  <text x="{tap_x:g}" y="{y_mid - 9:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="11.2" font-weight="700" fill="{theme["ink"]}">{format_math_tspans(str(outp.get("symbol", "y")))}</text>'
    )

    if fb:
        parts.append(f'  <circle cx="{tap_x:g}" cy="{y_mid:g}" r="3.0" fill="{theme["ink"]}"/>')
        fb_title = str(fb.get("title", "反馈采样"))
        fb_sub = str(fb.get("sub", ""))
        fb_w = max(154.0, estimate_text_px(fb_title, 12.2) + 32.0, estimate_text_px(fb_sub, 10.6) + 24.0)
        fb_x = (sum1_cx + tap_x) / 2.0 - fb_w / 2.0
        parts.append(
            f'  <path d="M {tap_x:g} {y_mid:g} L {tap_x:g} {fb_y:g} L {fb_x + fb_w + 2:g} {fb_y:g}" fill="none" stroke="{theme["line_dash"]}" stroke-width="1.25" stroke-dasharray="5 4" marker-end="url(#cl_arr)"/>'
        )
        parts.append(
            _draw_box(fb_x, fb_y - 21.0, fb_w, 42.0, fb_title, fb_sub, "neutral", fonts, theme)
        )
        parts.append(
            f'  <path d="M {fb_x:g} {fb_y:g} L {sum1_cx:g} {fb_y:g} L {sum1_cx:g} {y_mid + 17:g}" fill="none" stroke="{theme["line_dash"]}" stroke-width="1.25" stroke-dasharray="5 4" marker-end="url(#cl_arr_a)"/>'
        )
        fb_lab = str(fb.get("label", ""))
        if fb_lab:
            lw = max(84.0, estimate_text_px(fb_lab, 10.2) + 18.0)
            lx = (sum1_cx + fb_x) / 2.0
            parts.append(
                f'  <rect x="{lx - lw/2:g}" y="{fb_y - 10:g}" width="{lw:g}" height="20" rx="10" fill="#FFFFFF" stroke="{theme["panel_border"]}" stroke-width="0.8"/>'
            )
            parts.append(
                f'  <text x="{lx:g}" y="{fb_y + 3.5:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="10.2" fill="{theme["ink_sub"]}">{format_math_tspans(fb_lab)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def sync_mermaid_markdown(md_text: str, theme_name: str | None = None) -> tuple[str, int]:
    """Ensure every flowchart/graph/sequenceDiagram Mermaid block carries the Style B theme header."""
    _, theme = load_tokens(theme_name)
    mcfg = theme["mermaid"]
    updated = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal updated
        prefix, body, suffix = match.group(1), match.group(2), match.group(3)
        stripped = body.lstrip()
        # Strip existing %%{init:...}%% header if present
        body_no_init = re.sub(r"^\s*%%\{init:.*?\}%%\s*\n?", "", body, count=1, flags=re.S)
        first_line = body_no_init.lstrip().splitlines()[0] if body_no_init.strip() else ""
        if first_line.startswith("sequenceDiagram"):
            init_line = mcfg["sequence_init"]
        elif first_line.startswith(("flowchart", "graph")):
            init_line = mcfg["init"]
        else:
            return match.group(0)
        new_body = f"{init_line}\n{body_no_init.lstrip()}"
        if new_body != body:
            updated += 1
        return f"{prefix}{new_body}{suffix}"

    new_text = MERMAID_FENCE_RE.sub(_replace, md_text)
    return new_text, updated


def mermaid_snippet(theme_name: str | None = None) -> str:
    _, theme = load_tokens(theme_name)
    mcfg = theme["mermaid"]
    return "\n".join(
        [
            f"# {theme['label']} — Flowchart Init",
            mcfg["init"],
            "",
            f"# {theme['label']} — SequenceDiagram Init",
            mcfg["sequence_init"],
            "",
            "# Standard classDef",
            *mcfg["class_defs"],
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Style B-Blueprint SVG diagram renderer.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("mindmap", "architecture", "pipeline", "bitfield", "control-loop"):
        sp = sub.add_parser(name)
        sp.add_argument("spec", type=Path, help="Input JSON specification")
        sp.add_argument("--out", required=True, type=Path, help="Output SVG path")
        sp.add_argument("--theme", choices=("blueprint", "semantic"), default=None)

    mp = sub.add_parser("mermaid-theme")
    mp.add_argument("--theme", choices=("blueprint", "semantic"), default=None)
    mp.add_argument("--sync", type=Path, default=None, help="Sync Mermaid blocks inside a Markdown file")
    mp.add_argument("--in-place", action="store_true", help="Write synchronized Markdown back in place")

    args = parser.parse_args(argv)
    if args.cmd == "mermaid-theme":
        if args.sync is None:
            print(mermaid_snippet(args.theme))
            return 0
        raw = args.sync.read_text(encoding="utf-8")
        new_text, count = sync_mermaid_markdown(raw, args.theme)
        if args.in_place and count:
            args.sync.write_text(new_text, encoding="utf-8")
        print(json.dumps({"file": str(args.sync), "blocks_updated": count, "in_place": args.in_place}, ensure_ascii=False))
        return 0

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    dispatch = {
        "mindmap": render_mindmap,
        "architecture": render_architecture,
        "pipeline": render_pipeline,
        "bitfield": render_bitfield,
        "control-loop": render_control_loop,
    }
    svg = dispatch[args.cmd](spec, args.theme)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(svg, encoding="utf-8")
    print(str(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
