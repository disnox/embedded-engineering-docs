#!/usr/bin/env python3
"""Quantitative style checkup and polish-fidelity verifier for Chinese embedded engineering Markdown.

Zero external dependencies (pure Python stdlib).
Methodology (original embedded-adapted implementation):
  1. Diagnose first: produce a stratified A/B/C checkup report with per-1000-CJK-char density,
     exact line numbers, and excerpts while protecting code, LaTeX, tables, and URLs.
  2. Never fake whole-document distribution metrics (C-layer sentence/paragraph rhythm) as single-line typos.
  3. Preserve raw hits in JSON without silent deletion, then run before/after quantitative comparison
     plus a Polish Fidelity Gate ensuring headings, code blocks, LaTeX formulas, image links,
     and numeric table values stay intact.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import statistics
import sys

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
INLINE_MATH_RE = re.compile(r"(?<!\\)\$(?!\$)[^$\n]+(?<!\\)\$")
MD_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]+\)")
HTML_TAG_RE = re.compile(r"<[^>]+>")
URL_RE = re.compile(r"https?://\S+")
IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
NUM_RE = re.compile(r"(?<![A-Za-z0-9_])[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?%?(?![A-Za-z0-9_])")

# A-layer: high-precision local AI-tone hits (default candidates for rewrite)
A_RULES: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "antithesis-crutch",
        "“不是/并非……而是……”对举拐杖（可直述判断并保留限定信息）",
        re.compile(r"(?:不是|并非)[^。！？\n]{2,28}[，,]?\s*而是[^。！？\n]{2,28}"),
    ),
    (
        "ai-opener-cliche",
        "空转开头或总结套话",
        re.compile(r"(?:值得一提的是|综上所述|总而言之|总体而言|需要指出的是|不可否认的是|从本质上讲|随着[^，。\n]{1,16}快速发展)"),
    ),
    (
        "abstract-verb-padding",
        "冗余名物化或官腔修饰",
        re.compile(r"(?:进行了[^，。\n]{1,12}(?:处理|操作|配置|优化)|实现了[^，。\n]{1,12}(?:功能|能力)|具(?:备|有)[^，。\n]{1,12}(?:特性|优势)|赋能|抓手|深度沉淀|闭环赋能)"),
    ),
    (
        "internal-meta-leak",
        "内部规则或元标签泄漏到正文",
        re.compile(r"(?:证据等级\s*E[1-5]|（L[1-3][^）\n]{0,12}）|（前置）)"),
    ),
]

# B-layer: structural & density signals
B_HEDGE_RE = re.compile(r"(?:一定程度上|相对而言|某种意义上|通常情况下|在大多数情况下|一般来说|在一定范围内)")
B_BOLD_LABEL_LIST_RE = re.compile(r"^\s*[-*+]\s+\*\*[^*\n]{2,18}(?:边界|禁区|策略|原则|机制|优势|价值|场景|定位|核心|要点|维度)\*\*\s*[:：]")
B_OPENER_RE = re.compile(r"^(?:此外|同时|另外|其次|最后|值得注意的是|需要注意的是|进一步地)[，,、\s]")
B_COLON_CONCL_RE = re.compile(r"^[^：:\n]{4,28}：[^：:\n]{8,}")


def _clean_prose_line(line: str) -> str:
    s = INLINE_CODE_RE.sub(" ", line)
    s = INLINE_MATH_RE.sub(" ", s)
    s = MD_LINK_RE.sub(r"\1", s)
    s = HTML_TAG_RE.sub(" ", s)
    s = URL_RE.sub(" ", s)
    return s.strip()


def _extract_prose_lines(text: str) -> tuple[list[tuple[int, str, bool]], list[str]]:
    """Return [(line_no, cleaned_prose, is_list_item)] and list of raw prose paragraphs."""
    in_fence = False
    in_math = False
    in_comment = False
    prose_lines: list[tuple[int, str, bool]] = []
    paragraphs: list[str] = []
    buf: list[str] = []

    def flush():
        if buf:
            paragraphs.append("".join(buf))
            buf.clear()

    for idx, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped.startswith("$$"):
            flush()
            if stripped == "$$" or stripped.count("$$") == 1:
                in_math = not in_math
            continue
        if in_math:
            continue
        if "<!--" in stripped and "-->" not in stripped:
            flush()
            in_comment = True
            continue
        if in_comment:
            if "-->" in stripped:
                in_comment = False
            continue
        if not stripped or stripped.startswith(("#", "|", ">", "---", "***", "![")) or stripped.startswith("<!--"):
            flush()
            continue
        is_list = bool(re.match(r"^\s*(?:[-*+]|\d+\.)\s+", raw))
        cleaned = _clean_prose_line(raw)
        if not cleaned:
            flush()
            continue
        prose_lines.append((idx, cleaned, is_list))
        if is_list:
            flush()
        else:
            buf.append(cleaned)
    flush()
    return prose_lines, paragraphs


def checkup(text: str) -> dict:
    """Run deterministic A/B/C style checkup on Markdown text."""
    prose_lines, paragraphs = _extract_prose_lines(text)
    raw_lines = text.splitlines()
    cjk_count = sum(len(CJK_RE.findall(line)) for _, line, _ in prose_lines)
    kchars = max(cjk_count / 1000.0, 0.001)

    a_hits: dict[str, list[dict]] = {rule_id: [] for rule_id, _, _ in A_RULES}
    a_hits["bold-colon-list-smell"] = []
    b_hits: dict[str, list[dict]] = {
        "hedge-clustering": [],
        "repeated-opener": [],
        "colon-conclusion": [],
        "em-dash-overuse": [],
    }

    # Scan A-layer & B-layer line hits
    consec_label = 0
    consec_opener_lines: list[tuple[int, str]] = []
    for line_no, cleaned, is_list in prose_lines:
        raw_line = raw_lines[line_no - 1]
        for rule_id, _, pattern in A_RULES:
            for m in pattern.finditer(cleaned):
                a_hits[rule_id].append({"line": line_no, "match": m.group(0), "excerpt": cleaned[:80]})

        if B_BOLD_LABEL_LIST_RE.match(raw_line):
            consec_label += 1
            if consec_label == 3:
                a_hits["bold-colon-list-smell"].append({"line": line_no, "match": "连续>=3条加粗标签体列表", "excerpt": cleaned[:80]})
        else:
            consec_label = 0

        for m in B_HEDGE_RE.finditer(cleaned):
            b_hits["hedge-clustering"].append({"line": line_no, "match": m.group(0), "excerpt": cleaned[:80]})

        if not is_list and B_COLON_CONCL_RE.match(cleaned):
            b_hits["colon-conclusion"].append({"line": line_no, "match": cleaned.split("：", 1)[0] + "：", "excerpt": cleaned[:80]})

        if "——" in cleaned:
            b_hits["em-dash-overuse"].append({"line": line_no, "match": "——", "excerpt": cleaned[:80]})

        if not is_list and B_OPENER_RE.match(cleaned):
            consec_opener_lines.append((line_no, cleaned[:30]))
        elif not is_list:
            if len(consec_opener_lines) >= 3:
                b_hits["repeated-opener"].append(
                    {
                        "line": consec_opener_lines[0][0],
                        "match": f"连续 {len(consec_opener_lines)} 段套话过渡开头",
                        "excerpt": " / ".join(x[1] for x in consec_opener_lines[:3]),
                    }
                )
            consec_opener_lines.clear()
    if len(consec_opener_lines) >= 3:
        b_hits["repeated-opener"].append(
            {
                "line": consec_opener_lines[0][0],
                "match": f"连续 {len(consec_opener_lines)} 段套话过渡开头",
                "excerpt": " / ".join(x[1] for x in consec_opener_lines[:3]),
            }
        )

    # C-layer: whole-document rhythm & distribution (never faked as single-line typos)
    sentences = [
        len(CJK_RE.findall(s))
        for p in paragraphs
        for s in re.split(r"[。！？!?；;]+", p)
        if len(CJK_RE.findall(s)) >= 4
    ]
    para_lens = [len(CJK_RE.findall(p)) for p in paragraphs if len(CJK_RE.findall(p)) > 0]
    list_lines = sum(1 for _, _, is_list in prose_lines if is_list)
    non_list_lines = len(prose_lines) - list_lines

    sent_mean = round(statistics.fmean(sentences), 2) if sentences else 0.0
    sent_std = round(statistics.pstdev(sentences), 2) if len(sentences) >= 2 else 0.0
    sent_cv = round(sent_std / sent_mean, 3) if sent_mean > 0 else 0.0

    def summarize(bucket: dict[str, list[dict]]) -> dict[str, dict]:
        return {
            k: {
                "raw_hits": len(v),
                "per_kchar": round(len(v) / kchars, 3) if cjk_count else 0.0,
                "samples": v[:8],
            }
            for k, v in bucket.items()
        }

    a_summary = summarize(a_hits)
    b_summary = summarize(b_hits)
    total_a = sum(item["raw_hits"] for item in a_summary.values())
    total_b = sum(item["raw_hits"] for item in b_summary.values())

    return {
        "cjk_chars": cjk_count,
        "prose_paragraphs": len(paragraphs),
        "prose_lines": non_list_lines,
        "list_lines": list_lines,
        "layer_a": a_summary,
        "layer_b": b_summary,
        "layer_c": {
            "sentence_count": len(sentences),
            "sentence_len_mean": sent_mean,
            "sentence_len_std": sent_std,
            "sentence_len_cv": sent_cv,
            "paragraph_len_mean": round(statistics.fmean(para_lens), 1) if para_lens else 0.0,
            "paragraph_len_max": max(para_lens) if para_lens else 0,
            "list_line_ratio": round(list_lines / len(prose_lines), 3) if prose_lines else 0.0,
        },
        "totals": {
            "layer_a_hits": total_a,
            "layer_b_hits": total_b,
            "layer_a_per_kchar": round(total_a / kchars, 3) if cjk_count else 0.0,
        },
    }


def _extract_fidelity_signature(text: str) -> dict:
    """Extract structural & technical invariants that deep polishing must preserve."""
    headings: list[tuple[int, str]] = []
    code_blocks: list[str] = []
    math_blocks: list[str] = []
    inline_maths: list[str] = []
    images: list[str] = []
    table_numbers: list[str] = []

    in_fence = False
    fence_buf: list[str] = []
    in_math = False
    math_buf: list[str] = []

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            if in_fence:
                code_blocks.append("\n".join(fence_buf))
                fence_buf.clear()
                in_fence = False
            else:
                in_fence = True
            continue
        if in_fence:
            fence_buf.append(line)
            continue
        if stripped.startswith("$$"):
            if in_math:
                math_blocks.append("\n".join(math_buf))
                math_buf.clear()
                in_math = False
            elif stripped == "$$" or stripped.count("$$") == 1:
                in_math = True
            else:
                math_blocks.append(stripped)
            continue
        if in_math:
            math_buf.append(line)
            continue

        hm = HEADING_RE.match(line)
        if hm:
            headings.append((len(hm.group(1)), hm.group(2).strip()))
            continue
        for im in IMG_RE.finditer(line):
            images.append(im.group(1).strip())
        for mm in INLINE_MATH_RE.finditer(line):
            inline_maths.append(mm.group(0).strip())
        if stripped.startswith("|") and not re.match(r"^\|\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$", stripped):
            table_numbers.extend(NUM_RE.findall(stripped))

    return {
        "headings": headings,
        "code_blocks": code_blocks,
        "math_blocks": math_blocks,
        "inline_maths": inline_maths,
        "images": images,
        "table_numbers": table_numbers,
    }


def verify_polish_fidelity(before_text: str, after_text: str) -> dict:
    """Verify deep polishing preserved headings, code blocks, math, image links, and table numbers."""
    b = _extract_fidelity_signature(before_text)
    a = _extract_fidelity_signature(after_text)
    issues = []
    if [lvl for lvl, _ in b["headings"]] != [lvl for lvl, _ in a["headings"]]:
        issues.append({"check": "headings", "detail": f"heading skeleton changed: {len(b['headings'])} -> {len(a['headings'])}"})
    if b["code_blocks"] != a["code_blocks"]:
        issues.append({"check": "code_blocks", "detail": f"code block content changed ({len(b['code_blocks'])} vs {len(a['code_blocks'])})"})
    if b["math_blocks"] != a["math_blocks"] or b["inline_maths"] != a["inline_maths"]:
        issues.append({"check": "latex_math", "detail": "LaTeX math expressions changed during polish"})
    if b["images"] != a["images"]:
        issues.append({"check": "images", "detail": f"image links changed: {b['images']} -> {a['images']}"})
    if b["table_numbers"] != a["table_numbers"]:
        issues.append({"check": "table_numbers", "detail": f"table numeric tokens changed ({len(b['table_numbers'])} vs {len(a['table_numbers'])})"})
    return {"passed": not issues, "issues": issues}


def render_checkup_markdown(report: dict, title: str = "文档文风体检报告") -> str:
    lines = [
        f"# {title}",
        "",
        f"正文统计：中文字数 {report['cjk_chars']} 字，散文段落 {report['prose_paragraphs']} 段，列表行占比 {report['layer_c']['list_line_ratio']:.1%}。",
        "",
        "## A 级本地高置信命中（默认拟改）",
        "",
        "| 规则 | 原始命中 | 密度（次/千字） | 代表位置与摘录 |",
        "| :--- | ---: | ---: | :--- |",
    ]
    for rule_id, info in report["layer_a"].items():
        sample = f"L{info['samples'][0]['line']}：{info['samples'][0]['match']}" if info["samples"] else "—"
        lines.append(f"| `{rule_id}` | {info['raw_hits']} | {info['per_kchar']} | {sample} |")

    lines += [
        "",
        "## B 级结构与密度信号（按语境复核）",
        "",
        "| 规则 | 原始命中 | 密度（次/千字） | 代表位置 |",
        "| :--- | ---: | ---: | :--- |",
    ]
    for rule_id, info in report["layer_b"].items():
        sample = f"L{info['samples'][0]['line']}：{info['samples'][0]['match']}" if info["samples"] else "—"
        lines.append(f"| `{rule_id}` | {info['raw_hits']} | {info['per_kchar']} | {sample} |")

    c_layer = report["layer_c"]
    lines += [
        "",
        "## C 级整篇节奏分布（只报告实测值，不强造单句错误）",
        "",
        f"- 中文句长：均值 {c_layer['sentence_len_mean']} 字，标准差 {c_layer['sentence_len_std']} 字，变异系数 CV = {c_layer['sentence_len_cv']}（共 {c_layer['sentence_count']} 句）。",
        f"- 段落长度：均值 {c_layer['paragraph_len_mean']} 字，最长 {c_layer['paragraph_len_max']} 字。",
        "",
    ]
    return "\n".join(lines)


def compare_reports(before_text: str, after_text: str) -> dict:
    before = checkup(before_text)
    after = checkup(after_text)
    fidelity = verify_polish_fidelity(before_text, after_text)
    delta_a = {
        k: {
            "before": before["layer_a"][k]["raw_hits"],
            "after": after["layer_a"][k]["raw_hits"],
            "delta": after["layer_a"][k]["raw_hits"] - before["layer_a"][k]["raw_hits"],
        }
        for k in before["layer_a"]
    }
    return {
        "before_totals": before["totals"],
        "after_totals": after["totals"],
        "layer_a_diff": delta_a,
        "fidelity": fidelity,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)

    diag = sub.add_parser("checkup")
    diag.add_argument("target", type=Path)
    diag.add_argument("--json", action="store_true", dest="as_json")

    cmp_cmd = sub.add_parser("compare")
    cmp_cmd.add_argument("before", type=Path)
    cmp_cmd.add_argument("after", type=Path)
    cmp_cmd.add_argument("--json", action="store_true", dest="as_json")

    args = parser.parse_args(argv)
    try:
        if args.action == "checkup":
            rep = checkup(args.target.read_text(encoding="utf-8-sig"))
            if args.as_json:
                print(json.dumps(rep, ensure_ascii=False, indent=2))
            else:
                print(render_checkup_markdown(rep))
            return 0
        diff = compare_reports(
            args.before.read_text(encoding="utf-8-sig"),
            args.after.read_text(encoding="utf-8-sig"),
        )
        print(json.dumps(diff, ensure_ascii=False, indent=2))
        return 0 if diff["fidelity"]["passed"] else 1
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
