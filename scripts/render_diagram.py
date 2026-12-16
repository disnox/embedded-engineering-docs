#!/usr/bin/env python3
"""Deterministic engineering SVG diagram renderer & Mermaid theme synchronizer.

Zero external dependencies (pure Python stdlib).
Visual tokens are loaded from assets/publication.json.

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
TOKENS_PATH = SKILL_ROOT / "assets" / "publication.json"

MATH_TOKEN_RE = re.compile(r"([A-Za-z\u0370-\u03ff])_([A-Za-z0-9\u0370-\u03ff]+)(\*)?")
MERMAID_FENCE_RE = re.compile(r"(```mermaid\s*\n)(.*?)(\n```)", re.S)


def load_tokens() -> tuple[dict, dict]:
    raw = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    return raw["fonts"], raw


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
      <rect width="7" height="7" fill="{theme['bg']}"/>
      <line x1="0" y1="0" x2="0" y2="7" stroke="{theme['guide']}" stroke-width="0.85"/>
    </pattern>
  </defs>"""


def _svg_header(title: str, subtitle: str, width: float, fonts: dict, theme: dict) -> tuple[str, float]:
    if not subtitle:
        return f"  <title>{escape(title)}</title>" if title else "", 16.0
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
    badge: str = "",
    math_sub: bool = False,
    boundary: bool = True,
    focal: bool = False,
) -> str:
    r = theme["roles"].get(role, theme["roles"]["regular"])
    sw = theme["stroke_focus_w"] if role in ("primary", "gate", "alert") else theme["stroke_w"]
    ink = theme["ink"]
    fill = theme["bg"]
    if role in ("primary", "alert"):
        ink = r["stroke"]
    out = []
    if focal:
        fill = theme['roles']['alert']['stroke'] if role == 'alert' else theme['line_focus']
        r = dict(r, sub=theme['bg'], stroke=fill)
        ink = theme['bg']
    if boundary or focal:
        out.append(f'  <rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}" stroke="{r["stroke"]}" stroke-width="{sw:g}"/>')
    cx = x + w / 2
    t_str = f"{badge} {title}".strip() if badge else title
    if sub:
        sub_svg = format_math_tspans(sub, 10.0) if math_sub else escape(sub)
        out.append(
            f'  <text x="{cx:g}" y="{y + h * 0.43:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="12.5" font-weight="700" fill="{ink}">{escape(t_str)}</text>'
        )
        out.append(
            f'  <text x="{cx:g}" y="{y + h * 0.77:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="10.8" fill="{r["sub"]}">{sub_svg}</text>'
        )
    else:
        out.append(
            f'  <text x="{cx:g}" y="{y + h * 0.57:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="12.5" font-weight="700" fill="{ink}">{escape(t_str)}</text>'
        )
    return "\n".join(out)


def render_mindmap(spec: dict) -> str:
    fonts, theme = load_tokens()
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
    id_width = max(estimate_text_px(str(b.get("id", "00")), 11) for b in branches)
    width = max(680.0, round(x_leaf + max_leaf_w + id_width + 50.0))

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
    ]
    trunk = x_root + rw + 26
    parts.append(f'  <rect x="{x_root:g}" y="{y_root:g}" width="{rw:g}" height="{rh:g}" fill="{theme["line_focus"]}"/>')
    parts.append(f'  <path d="M{x_root+rw:g} {root_cy:g} H{trunk:g} M{trunk:g} {branch_centers[0]:g} V{branch_centers[-1]:g}" fill="none" stroke="{theme["ink"]}"/>')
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
        is_focal = bool(b.get("focal"))
        role = str(b.get("role", "primary" if is_focal else "regular"))
        r = theme["roles"].get(role, theme["roles"]["regular"])
        stroke = r["stroke"]
        parts.append(f'  <path d="M{trunk:g} {cy:g} H{x_branch:g}" stroke="{theme["line_dash"]}"/>')
        parts.append(f'  <circle cx="{trunk:g}" cy="{cy:g}" r="2.6" fill="{theme["ink"]}"/>')
        parts.append(f'  <text x="{x_branch+12:g}" y="{cy+4.5:g}" font-family="{fonts["sans"]}" font-size="13" font-weight="600" fill="{stroke}">{escape(str(b["label"]))}</text>')
        parts.append(f'  <text x="{width-14:g}" y="{cy+4:g}" text-anchor="end" font-family="{fonts["mono"]}" font-size="11" fill="{theme["ink_sub"]}">{escape(num)}</text>')
        if lys:
            fork = x_leaf - 26
            parts.append(f'  <path d="M{x_branch+bw:g} {cy:g} H{fork:g} M{fork:g} {lys[0]:g} V{lys[-1]:g}" stroke="{theme["band_border"]}" fill="none"/>')
            for leaf, ly in zip(b["leaves"], lys):
                parts.append(f'  <path d="M{fork:g} {ly:g} H{x_leaf:g}" stroke="{theme["band_border"]}"/>')
                parts.append(f'  <circle cx="{x_leaf:g}" cy="{ly:g}" r="2.1" fill="{stroke}"/>')
                parts.append(f'  <text x="{x_leaf+10:g}" y="{ly+4:g}" font-family="{fonts["sans"]}" font-size="11.8" fill="{theme["ink"]}">{escape(str(leaf))}</text>')

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def render_architecture(spec: dict) -> str:
    fonts, theme = load_tokens()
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
    focal_node = next((n for layer in layers for n in layer.get('nodes') or [] if n.get('focal')), None)
    for li, layer in enumerate(layers):
        by = top_y + 6.0 + li * (band_h + band_gap)
        badge = str(layer.get("badge", f"L{li + 1}"))
        bw_badge = max(66.0, estimate_text_px(badge, 10.2) + 18.0)
        parts.append(f'  <path d="M{pad_x+bw_badge+16:g} {by:g} H{width-pad_x:g}" stroke="{theme["panel_border"]}"/>')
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
            nbadge = str(nd.get("badge", ""))
            parts.append(
                _draw_box(nx, ny, max_node_w, node_h, str(nd["title"]), str(nd.get("sub", "")), role, fonts, theme,
                          badge=nbadge, boundary=False, focal=nd is focal_node)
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
                lx += pw / 2 if lx + pw < width else -pw / 2
                if abs(cx1 - cx2) >= 1:
                    lx = (cx1 + cx2) / 2
                    gap_y -= 11
                parts.append(
                    f'  <text x="{lx:g}" y="{gap_y + 3.5:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="10.2" fill="{theme["ink_sub"]}">{escape(label)}</text>'
                )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def render_pipeline(spec: dict) -> str:
    """Keep forward moves, retries and rejected inputs on distinct tracks."""
    fonts, theme = load_tokens()
    steps = spec.get("steps") or []
    if not steps:
        raise ValueError("pipeline requires at least one step")
    indices = {str(step["id"]): i for i, step in enumerate(steps)}
    if len(indices) != len(steps):
        raise ValueError("pipeline step ids must be unique")
    ink, blue, red = theme["ink"], theme["line_focus"], theme["roles"]["alert"]["stroke"]
    labels = [f'{s.get("badge", "")} {s["title"]}'.strip() for s in steps]
    gates = [bool(s.get("gate") or s.get("reject") or s.get("role") == "gate") for s in steps]
    # Use a single solid decision, even when a workflow has several tests.
    focus = next((i for i, s in enumerate(steps) if s.get("focal")),
                 next((i for i, gate in enumerate(gates) if gate), None))
    widths, heights = [], []
    for i, (s, caption) in enumerate(zip(steps, labels)):
        sub = str(s.get("sub", ""))
        text_width = max(estimate_text_px(caption, 17), estimate_text_px(sub, 13))
        if gates[i]:
            # Allow for the sloping sides at the outer corners of each line of text.
            widths.append(max(144, round(text_width * (1.9 if sub else 1.5) + 24)))
            heights.append(116 if sub else 86)
        else:
            widths.append(max(108, round(text_width + 30)))
            heights.append(64 if sub else 46)
    rejects = [(i, s["reject"]) for i, s in enumerate(steps) if s.get("reject")]
    gaps = []
    for i, step in enumerate(steps[:-1]):
        note_width = estimate_text_px(str(step.get("pass_label", "")), 14)
        reject_label = (step.get("reject") or {}).get("label", "")
        gaps.append(max((widths[i]+widths[i+1])/2 + max(40, note_width+24),
                        estimate_text_px(str(reject_label), 15) + 36))

    loops = []
    for loop in spec.get("loops") or []:
        src, dst = str(loop["from"]), str(loop["to"])
        if src not in indices or dst not in indices:
            raise ValueError(f"pipeline loop references unknown step: {loop}")
        a, b = indices[src], indices[dst]
        caption = str(loop.get("label", ""))
        if a != b:
            start, end = sorted((a, b))
            # Long notes must fit over their span without running into the next return.
            gaps[start] += max(0, estimate_text_px(caption, 15)+36 - sum(gaps[start:end]))
        else:
            widths[a] = max(widths[a], estimate_text_px(caption, 15))
        loops.append((a, b, caption))
    loops.sort(key=lambda item: abs(item[0]-item[1]))
    left, right = widths[0]/2+18, widths[-1]/2+18
    title = str(spec.get("title", "Pipeline"))
    subtitle = str(spec.get("subtitle", ""))
    header_width = estimate_text_px(title, 15) + estimate_text_px(subtitle, 11) + 72 if subtitle else 0
    width = max(800 if len(steps) >= 5 else 0, round(left + sum(gaps) + right), round(header_width))
    extra = (width-left-sum(gaps)-right) / max(1, len(gaps))
    centers = [left if gaps else width/2]
    for gap in gaps:
        centers.append(centers[-1]+gap+extra)

    # Reserve the right margin for the longest branch. A single right-edge
    # rejection may turn left, where there are no other stems to cross.
    branches = []
    for i, reject in reversed(rejects):
        cx = centers[i]
        text_width = max(estimate_text_px(str(reject['title']), 17),
                         estimate_text_px(str(reject.get('sub', '')), 13))
        space = max(text_width + 80, estimate_text_px(str(reject.get('label', '')), 15) + 36)
        direction = -1 if len(rejects) == 1 and width-cx < space <= cx else 1
        if direction == 1:
            width = max(width, round(cx + space))
        branches.append((i, reject, direction, text_width))
    header, top = _svg_header(title, subtitle, width, fonts, theme)
    half_h = max(heights)/2
    axis = top + half_h + (44*len(loops)+8 if loops else 8)
    height = round(axis + half_h + (90+54*(len(rejects)-1) if rejects else 24))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" role="img" aria-label="{escape(title)}" font-family="{fonts["sans"]}">',
        _svg_defs(theme, "pl"),
        f'  <rect width="{width:g}" height="{height:g}" fill="{theme["bg"]}"/>', header,
    ]

    def label(x, y, value, color, size, anchor="middle", weight=500):
        if value:
            parts.append(f'  <text x="{x:g}" y="{y:g}" text-anchor="{anchor}" font-size="{size:g}" font-weight="{weight}" fill="{color}">{escape(str(value))}</text>')

    def edge(d, kind, color, stroke):
        parts.append(f'  <path d="{d}" fill="none" stroke="{color}" stroke-width="{stroke:g}" marker-end="url(#pl_arr{kind})"/>')

    for i, (s, cx) in enumerate(zip(steps, centers)):
        color = red if s.get("role") == "alert" else blue if gates[i] or s.get("role") == "primary" or i == focus else ink
        fill = color if i == focus else theme["bg"]
        x, y = cx-widths[i]/2, axis-heights[i]/2
        if gates[i]:
            points = f'{x:g},{axis:g} {cx:g},{y:g} {x+widths[i]:g},{axis:g} {cx:g},{axis+heights[i]/2:g}'
            parts.append(f'  <polygon points="{points}" fill="{fill}" stroke="{color}" stroke-width="1.6"/>')
        else:
            parts.append(f'  <rect x="{x:g}" y="{y:g}" width="{widths[i]}" height="{heights[i]}" fill="{fill}" stroke="{color}" stroke-width="1.4"/>')
        label(cx, axis-3 if s.get('sub') else axis+6, labels[i], theme['bg'] if i == focus else color,
              17, weight=700 if i == focus else 500)
        label(cx, axis+17, s.get('sub'), theme['bg'] if i == focus else theme['ink_sub'], 13)
        if i < len(gaps):
            start, end = cx+widths[i]/2, centers[i+1]-widths[i+1]/2
            edge(f'M{start:g} {axis:g}H{end-2:g}', '', ink, 1.75)
            label((start+end)/2, axis-12, s.get("pass_label"), blue, 14, weight=600)

    # A retry starts and ends on the corresponding outlines, not on free text.
    for j, (a, b, caption) in enumerate(loops):
        x1, x2 = centers[a], centers[b]
        y1, y2 = axis-heights[a]/2, axis-heights[b]/2
        if a == b:
            x1, x2 = x1+22, x2-22
            if gates[a]:
                y1 = y2 = y1+22*heights[a]/widths[a]
        y = axis-half_h-27-j*44
        edge(f'M{x1:g} {y1:g}V{y:g}H{x2:g}V{y2-2:g}', '_f', blue, 1.85)
        label((x1+x2)/2, y-11, caption, blue, 15)

    for j, (i, reject, direction, text_width) in enumerate(branches):
        cx = centers[i]
        y = axis+half_h+54+54*j
        start = axis+heights[i]/2
        available = (width-cx if direction == 1 else cx) - text_width - 22
        tx = cx+direction*min(122, available)
        anchor = 'start' if direction == 1 else 'end'
        edge(f'M{cx:g} {start:g}V{y:g}H{tx-direction*12:g}', '_a', red, 2)
        label(cx+direction*12, axis+half_h+32, reject.get('label'), red, 15, anchor, 600)
        label(tx, y+6, reject['title'], red, 17, anchor, 700)
        label(tx, y+26, reject.get('sub'), theme['ink_sub'], 13, anchor)
    parts.append('</svg>')
    return '\n'.join(part for part in parts if part)+'\n'


def render_bitfield(spec: dict) -> str:
    fonts, theme = load_tokens()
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
            f'  <line x1="{x_left:.1f}" y1="{y_box - 17:g}" x2="{x_left:.1f}" y2="{y_box:g}" stroke="{theme["guide"]}" stroke-width="0.8"/>'
        )
        parts.append(
            f'  <text x="{x_left + 3.5:.1f}" y="{y_box - 6:g}" font-family="{fonts["mono"]}" font-size="10" fill="{theme["ink_muted"]}">{msb}</text>'
        )
        if lsb != msb:
            parts.append(
                f'  <text x="{x_right - 3.5:.1f}" y="{y_box - 6:g}" text-anchor="end" font-family="{fonts["mono"]}" font-size="10" fill="{theme["ink_muted"]}">{lsb}</text>'
            )
    parts.append(
        f'  <line x1="{x0 + total_w:.1f}" y1="{y_box - 17:g}" x2="{x0 + total_w:.1f}" y2="{y_box:g}" stroke="{theme["guide"]}" stroke-width="0.8"/>'
    )

    # The access type remains visible even in a monochrome printout.
    focus = next((f for f in fields if f.get("focal")),
                 next((f for f in fields if f.get("role") == "alert"), None))
    for f in fields:
        msb, lsb = int(f["msb"]), int(f["lsb"])
        name = str(f["name"])
        access = str(f.get("access", "R/W"))
        role = str(f.get("role", "reserved" if name.upper().startswith("RES") else "regular"))
        x_left = x0 + (total_bits - 1 - msb) * bw
        w = (msb - lsb + 1) * bw
        if role == "reserved":
            stroke, fill, sub_col, sw = theme["band_border"], "url(#bf_hatch)", theme["ink_sub"], 1.05
        else:
            r = theme["roles"].get(role, theme["roles"]["regular"])
            stroke, fill, sub_col = r["stroke"], r["fill"], r["sub"]
            sw = theme["stroke_focus_w"] if role in ("primary", "alert") else theme["stroke_w"]
        name_color = theme["ink"]
        if f is focus and role != "reserved":
            fill, name_color, sub_col = stroke, theme["bg"], theme["bg"]
        parts.append(
            f'  <rect x="{x_left:.1f}" y="{y_box:g}" width="{w:.1f}" height="{h_box:g}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}"/>'
        )
        cx = x_left + w / 2.0
        bit_cnt = msb - lsb + 1
        meta_full = f"{bit_cnt}b · {access}"
        short_name = name if estimate_text_px(name, 11.0) + 10 <= w else name.split("_")[0]
        short_meta = meta_full if estimate_text_px(meta_full, 10.0) + 8 <= w else access
        fsize = 11.2 if w >= 72 else 10.0
        if role == "reserved":
            # Leave a white window behind the label in the dark reserved-bit hatch.
            window = min(w-4, max(estimate_text_px(short_name, fsize), estimate_text_px(short_meta, 10)) + 12)
            parts.append(f'  <rect x="{cx-window/2:.1f}" y="{y_box+9:g}" width="{window:.1f}" height="37" fill="{theme["bg"]}"/>')
        parts.append(
            f'  <text x="{cx:.1f}" y="{y_box + 24:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="{fsize:g}" font-weight="700" fill="{name_color}">{escape(short_name)}</text>'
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
                f'  <rect x="{tx:g}" y="{ty - 9.5:g}" width="9" height="9" fill="url(#bf_hatch)" stroke="{theme["band_border"]}" stroke-width="0.8"/>'
            )
        else:
            r = theme["roles"].get(role, theme["roles"]["regular"])
            parts.append(f'  <rect x="{tx:g}" y="{ty - 9.5:g}" width="9" height="9" fill="{r["stroke"]}"/>')
        parts.append(
            f'  <text x="{tx + 15:g}" y="{ty - 1:g}" font-family="{fonts["mono"]}" font-size="10.8" font-weight="700" fill="{theme["ink"]}">[{f["msb"]}:{f["lsb"]}] {escape(name)}</text>'
        )
        parts.append(
            f'  <text x="{tx + 152:g}" y="{ty - 1:g}" font-family="{fonts["sans"]}" font-size="11.2" fill="{theme["ink_sub"]}">{escape(str(f.get("desc", "")))}</text>'
        )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def render_control_loop(spec: dict) -> str:
    fonts, theme = load_tokens()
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
    if ff and not 0 <= ff_idx < len(blocks):
        raise ValueError("feedforward.after_block must refer to a forward block")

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
        f'  <line x1="94" y1="{y_mid:g}" x2="{sum1_cx - 17:g}" y2="{y_mid:g}" stroke="{theme["line"]}" stroke-width="1.4" marker-end="url(#cl_arr)"/>'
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
            f'  <text x="{sum1_cx + 10:g}" y="{y_mid + 30:g}" font-family="{fonts["mono"]}" font-size="13" font-weight="700" fill="{theme["ink"]}">−</text>'
        )

    # Forward blocks & connectors
    prev_x = sum1_cx + 15.0
    for idx, (b, bx, bw) in enumerate(zip(blocks, block_xs, block_ws)):
        in_lab = str(b.get("in_label", ""))
        after_sum = bool(ff) and idx == ff_idx + 1
        st, sw, marker = ((theme["line_focus"], 2, "cl_arr_f") if after_sum
                          else (theme["line"], 1.45, "cl_arr"))
        parts.append(
            f'  <line x1="{prev_x:g}" y1="{y_mid:g}" x2="{bx - 2:g}" y2="{y_mid:g}" stroke="{st}" stroke-width="{sw:g}" marker-end="url(#{marker})"/>'
        )
        if in_lab:
            parts.append(
                f'  <text x="{(prev_x + bx)/2:g}" y="{y_mid - 8:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="11" fill="{theme["ink_sub"]}">{format_math_tspans(in_lab)}</text>'
            )
        role = str(b.get("role", "primary" if idx == 0 else "regular"))
        badge = str(b.get("badge", ""))
        parts.append(
            _draw_box(bx, y_mid - 28.0, bw, 56.0, str(b["title"]), str(b.get("sub", "")), role, fonts, theme, badge=badge, math_sub=True)
        )
        prev_x = bx + bw

        if idx == ff_idx and ff_cx is not None:
            parts.append(
                f'  <line x1="{prev_x:g}" y1="{y_mid:g}" x2="{ff_cx - 17:g}" y2="{y_mid:g}" stroke="{theme["line"]}" stroke-width="1.45" marker-end="url(#cl_arr)"/>'
            )
            ff_in = str(ff.get("in_label", ""))
            if ff_in:
                parts.append(
                    f'  <text x="{(prev_x + ff_cx - 15)/2:g}" y="{y_mid - 8:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="11" fill="{theme["ink_sub"]}">{format_math_tspans(ff_in)}</text>'
                )
            parts.append(
                f'  <circle cx="{ff_cx:g}" cy="{y_mid:g}" r="15" fill="{theme["line_focus"]}" stroke="{theme["line_focus"]}" stroke-width="1.35"/>'
            )
            parts.append(
                f'  <text x="{ff_cx:g}" y="{y_mid + 6:g}" text-anchor="middle" font-family="{fonts["mono"]}" font-size="19" font-weight="700" fill="{theme["bg"]}">+</text>'
            )
            parts.append(
                f'  <line x1="{ff_cx:g}" y1="{y_mid - 46:g}" x2="{ff_cx:g}" y2="{y_mid - 17:g}" stroke="{theme["line_focus"]}" stroke-width="2" marker-end="url(#cl_arr_f)"/>'
            )
            parts.append(
                f'  <text x="{ff_cx:g}" y="{y_mid - 55:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="13" font-weight="600" fill="{theme["line_focus"]}">{format_math_tspans(str(ff.get("label", "前馈")))}</text>'
            )
            prev_x = ff_cx + 15.0

    # The output can itself be the result of a final feedforward summation.
    final_sum = ff_idx == len(blocks)-1
    st, sw, marker = ((theme["line_focus"], 2, "cl_arr_f") if final_sum
                      else (theme["line"], 1.35, "cl_arr"))
    parts.append(
        f'  <line x1="{prev_x:g}" y1="{y_mid:g}" x2="{end_x - 2:g}" y2="{y_mid:g}" stroke="{st}" stroke-width="{sw:g}" marker-end="url(#{marker})"/>'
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
            f'  <path d="M {tap_x:g} {y_mid:g} L {tap_x:g} {fb_y:g} L {fb_x + fb_w + 2:g} {fb_y:g}" fill="none" stroke="{theme["line_focus"]}" stroke-width="1.45" stroke-dasharray="6 4" marker-end="url(#cl_arr_f)"/>'
        )
        parts.append(
            _draw_box(fb_x, fb_y - 21.0, fb_w, 42.0, fb_title, fb_sub, "neutral", fonts, theme)
        )
        parts.append(
            f'  <path d="M {fb_x:g} {fb_y:g} L {sum1_cx:g} {fb_y:g} L {sum1_cx:g} {y_mid + 17:g}" fill="none" stroke="{theme["line_focus"]}" stroke-width="1.45" stroke-dasharray="6 4" marker-end="url(#cl_arr_f)"/>'
        )
        fb_lab = str(fb.get("label", ""))
        if fb_lab:
            lx = (sum1_cx + fb_x) / 2.0
            parts.append(
                f'  <text x="{lx:g}" y="{fb_y - 8:g}" text-anchor="middle" font-family="{fonts["sans"]}" font-size="10.2" fill="{theme["ink_sub"]}">{format_math_tspans(fb_lab)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(p for p in parts if p) + "\n"


def sync_mermaid_markdown(md_text: str) -> tuple[str, int]:
    """Set the selected theme on flowcharts and sequence diagrams."""
    _, theme = load_tokens()
    mcfg = theme["mermaid"]
    updated = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal updated
        prefix, body, suffix = match.group(1), match.group(2), match.group(3)
        # Strip existing %%{init:...}%% header if present
        body_no_init = re.sub(r"^\s*%%\{init:.*?\}%%\s*\n?", "", body, count=1, flags=re.S)
        first_line = body_no_init.lstrip().splitlines()[0] if body_no_init.strip() else ""
        if first_line.startswith("sequenceDiagram"):
            init_line = mcfg["sequence_init"]
        elif first_line.startswith(("flowchart", "graph", "stateDiagram-v2")):
            init_line = mcfg["init"]
        else:
            return match.group(0)
        new_body = f"{init_line}\n{body_no_init.lstrip()}"
        if new_body != body:
            updated += 1
        return f"{prefix}{new_body}{suffix}"

    new_text = MERMAID_FENCE_RE.sub(_replace, md_text)
    return new_text, updated


def mermaid_snippet() -> str:
    _, theme = load_tokens()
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
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("mindmap", "architecture", "pipeline", "bitfield", "control-loop"):
        sp = sub.add_parser(name)
        sp.add_argument("spec", type=Path, help="Input JSON specification")
        sp.add_argument("--out", required=True, type=Path, help="Output SVG path")

    mp = sub.add_parser("mermaid-theme")
    mp.add_argument("--sync", type=Path, default=None, help="Sync Mermaid blocks inside a Markdown file")
    mp.add_argument("--in-place", action="store_true", help="Write synchronized Markdown back in place")

    args = parser.parse_args(argv)
    if args.cmd == "mermaid-theme":
        if args.sync is None:
            print(mermaid_snippet())
            return 0
        raw = args.sync.read_text(encoding="utf-8")
        new_text, count = sync_mermaid_markdown(raw)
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
    svg = dispatch[args.cmd](spec)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(svg, encoding="utf-8")
    print(str(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
