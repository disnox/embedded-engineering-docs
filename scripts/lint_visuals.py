#!/usr/bin/env python3
"""Zero-dependency static visual gate for SVG diagrams and self-contained HTML engineering reports."""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

if __package__:
    from . import data_chart
else:
    import data_chart


EXTERNAL_URL_RE = re.compile(r"^(?:https?:)?//", re.I)
FONT_SIZE_RE = re.compile(r"font-size\s*:\s*([0-9.]+)\s*(?:px|pt)?", re.I)
FILL_STYLE_RE = re.compile(r"(?:^|;)\s*fill\s*:\s*([^;]+)", re.I)
HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}\b")
MERMAID_FENCE_RE = re.compile(r"```mermaid\s*\n(.*?)\n```", re.S)

TOKENS_PATH = Path(__file__).resolve().parent.parent / "assets" / "style_b_tokens.json"

# Mermaid default purple/yellow or neon Web colors that clash with Style B-Blueprint
BANNED_NEON_HEXES = {"#ECECFF", "#9370DB", "#FFFFDE", "#AAAA33", "#2563EB", "#7C3AED", "#EC4899"}


def _allowed_theme_colors(theme_name: str) -> set[str]:
    if not TOKENS_PATH.exists():
        return set()
    raw = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    theme = raw.get("themes", {}).get(theme_name)
    if not theme:
        raise ValueError(f"unknown theme: {theme_name}")
    colors: set[str] = set()
    for val in raw.get("waveform_palette", {}).values():
        if isinstance(val, str) and val.startswith("#"):
            colors.add(val.upper())

    def _collect(obj):
        if isinstance(obj, str):
            for hx in HEX_COLOR_RE.findall(obj):
                colors.add(hx.upper())
        elif isinstance(obj, dict):
            for v in obj.values():
                _collect(v)
        elif isinstance(obj, list):
            for v in obj:
                _collect(v)

    _collect(theme)
    return colors


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _parse_font_size(elem: ET.Element) -> float | None:
    raw = elem.attrib.get("font-size")
    if raw:
        m = re.match(r"^\s*([0-9.]+)", raw)
        if m:
            return float(m.group(1))
    style = elem.attrib.get("style", "")
    sm = FONT_SIZE_RE.search(style)
    return float(sm.group(1)) if sm else None


def lint_svg_text(svg_text: str, label: str = "<inline-svg>", *, theme: str | None = None, scales=None) -> list[dict]:
    issues: list[dict] = []
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        return [{"severity": "error", "rule": "svg-invalid-xml", "target": label, "message": f"SVG XML 解析失败：{exc}"}]

    if _local_tag(root.tag) != "svg":
        issues.append({"severity": "error", "rule": "svg-root-tag", "target": label, "message": "根节点必须为 <svg>"})
        return issues

    vb = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    if not vb:
        issues.append({"severity": "error", "rule": "svg-missing-viewbox", "target": label, "message": "缺少 viewBox 属性，缩放易失真"})
    else:
        parts = re.split(r"[\s,]+", vb.strip())
        try:
            nums = [float(p) for p in parts]
            if len(nums) != 4 or nums[2] <= 0 or nums[3] <= 0:
                raise ValueError("invalid viewBox")
        except ValueError:
            issues.append({"severity": "error", "rule": "svg-invalid-viewbox", "target": label, "message": f"viewBox 非法：{vb}"})

    # Only an exact, validated render may use the independent scientific palette.
    managed = False
    if data_chart.MARKER in root.attrib or any(data_chart.MARKER in m.attrib for m in root.findall(data_chart.METADATA)):
        try:
            data_chart.verify(root, scales if scales is not None else {})
            managed = True
        except (ValueError, RecursionError) as exc:
            issues.append({'severity': 'error', 'rule': 'data-chart-invalid', 'target': label, 'message': str(exc)})
    allowed_hex = _allowed_theme_colors(theme) if theme and not managed else set()
    off_palette: set[str] = set()
    has_white_bg = False

    for elem in root.iter():
        tag = _local_tag(elem.tag)
        if tag == "script":
            issues.append({"severity": "error", "rule": "svg-banned-script", "target": label, "message": "SVG 禁止包含 <script>"})
        if tag == "foreignobject":
            issues.append({"severity": "error", "rule": "svg-banned-foreignobject", "target": label, "message": "SVG 禁止使用 <foreignObject>（跨端渲染易失真）"})
        if tag == "rect" and elem.attrib.get("fill", "").strip().upper() == "#FFFFFF":
            has_white_bg = True
        for attr_name in elem.attrib:
            if attr_name.lower().startswith("on"):
                issues.append({"severity": "error", "rule": "svg-banned-event-attr", "target": label, "message": f"SVG 禁止事件属性 {attr_name}"})
            if attr_name.lower().endswith("href") and EXTERNAL_URL_RE.match(elem.attrib[attr_name].strip()):
                issues.append({"severity": "error", "rule": "svg-external-ref", "target": label, "message": f"SVG 禁止外部网络引用 {elem.attrib[attr_name]}"})
            if theme and not managed and attr_name.lower() in ("fill", "stroke", "style"):
                for hx in HEX_COLOR_RE.findall(elem.attrib[attr_name]):
                    u = hx.upper()
                    if u in BANNED_NEON_HEXES or (allowed_hex and u not in allowed_hex):
                        off_palette.add(u)

        if tag == "text":
            has_fill = bool(elem.attrib.get("fill")) or bool(FILL_STYLE_RE.search(elem.attrib.get("style", "")))
            if not has_fill:
                issues.append({"severity": "warning", "rule": "svg-text-missing-fill", "target": label, "message": "建议为 <text> 显式指定 fill 颜色，防止暗色主题隐身"})
            fsize = _parse_font_size(elem)
            if fsize is not None and fsize < 10.0:
                issues.append({"severity": "warning", "rule": "svg-font-too-small", "target": label, "message": f"字号 {fsize}px 小于工程底线 10px"})

    if theme:
        if not has_white_bg:
            issues.append({"severity": "warning", "rule": "svg-missing-white-bg", "target": label, "message": f"主题 {theme} 建议显式包含 #FFFFFF 背景 <rect>，防止暗色 IDE 下透明失真"})
        if off_palette:
            issues.append({"severity": "warning", "rule": "svg-off-palette", "target": label, "message": f"检测到超出 Style B-{theme} 色板的颜色：{', '.join(sorted(off_palette))}"})
    return issues


class _HtmlInspector(HTMLParser):
    def __init__(self, label: str):
        super().__init__()
        self.label = label
        self.issues: list[dict] = []
        self.external_refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs}
        if t == "script" and attr_map.get("src") and EXTERNAL_URL_RE.match(attr_map["src"]):
            self.issues.append({"severity": "error", "rule": "html-external-script", "target": self.label, "message": f"自包含 HTML 禁止外部脚本：{attr_map['src']}"})
        if t == "link" and attr_map.get("href") and EXTERNAL_URL_RE.match(attr_map["href"]):
            self.issues.append({"severity": "error", "rule": "html-external-stylesheet", "target": self.label, "message": f"自包含 HTML 禁止外部样式/字体：{attr_map['href']}"})
        if t == "img" and attr_map.get("src") and EXTERNAL_URL_RE.match(attr_map["src"]):
            self.issues.append({"severity": "warning", "rule": "html-external-image", "target": self.label, "message": f"HTML 引用外部图片链接：{attr_map['src']}"})


def lint_html_text(html_text: str, label: str = "<html-doc>", *, theme: str | None = None, scales=None) -> list[dict]:
    inspector = _HtmlInspector(label)
    inspector.feed(html_text)
    issues = list(inspector.issues)
    if scales is None:
        scales = {}
    for idx, match in enumerate(re.finditer(r"<svg\b[^>]*>.*?</svg>", html_text, re.I | re.S), 1):
        issues.extend(lint_svg_text(match.group(0), label=f"{label}#svg-{idx}", theme=theme, scales=scales))
    return issues


def lint_markdown_mermaid(md_text: str, label: str = "<markdown>", *, theme: str | None = None) -> list[dict]:
    issues: list[dict] = []
    for idx, match in enumerate(MERMAID_FENCE_RE.finditer(md_text), 1):
        body = match.group(1)
        first_non_init = re.sub(r"^\s*%%\{init:.*?\}%%\s*\n?", "", body, count=1, flags=re.S).lstrip()
        if first_non_init.startswith(("flowchart", "graph", "sequenceDiagram")):
            if "%%{init:" not in body:
                issues.append({
                    "severity": "warning",
                    "rule": "mermaid-missing-theme-init",
                    "target": f"{label}#mermaid-{idx}",
                    "message": "Mermaid 框图缺少 Style B 主题声明 %%{init:...}%%（易退化为默认紫黄配色），可用 render_diagram.py mermaid-theme --sync 修复",
                })
        for hx in HEX_COLOR_RE.findall(body):
            if hx.upper() in BANNED_NEON_HEXES:
                issues.append({
                    "severity": "warning",
                    "rule": "mermaid-banned-color",
                    "target": f"{label}#mermaid-{idx}",
                    "message": f"Mermaid 框图包含非 Style B 紫黄/高饱和色值：{hx}",
                })
    return issues


def lint_file(path: Path, *, theme: str | None = None, scales=None) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    suffix = path.suffix.lower()
    if suffix == ".svg":
        return lint_svg_text(text, label=str(path), theme=theme, scales=scales)
    if suffix in (".html", ".htm"):
        return lint_html_text(text, label=str(path), theme=theme, scales=scales)
    if suffix in (".md", ".markdown"):
        return lint_markdown_mermaid(text, label=str(path), theme=theme)
    raise ValueError(f"unsupported visual file type: {path.suffix}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--theme", choices=("blueprint", "semantic"), default=None, help="Verify Style B palette consistency")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    all_issues: dict[str, list[dict]] = {}
    scales = {}
    has_error = False
    try:
        for f in args.files:
            issues = lint_file(f, theme=args.theme, scales=scales)
            all_issues[str(f)] = issues
            if any(i["severity"] == "error" for i in issues):
                has_error = True
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(all_issues, ensure_ascii=False, indent=2))
    else:
        for fname, items in all_issues.items():
            print(f"=== {fname} ===")
            if not items:
                print("PASS: 未发现视觉/自包含门禁问题。")
            for item in items:
                print(f"[{item['severity'].upper()}] ({item['rule']}) {item['message']}")
    return 1 if has_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
