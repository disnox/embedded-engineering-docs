#!/usr/bin/env python3
"""Unwrap hard-wrapped Markdown prose paragraphs into one-paragraph-per-line.

Strictly preserves fenced code blocks, tables, headings, lists, blockquotes,
HTML blocks/comments, and image lines.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Sequence

CJK_EDGE_RE = re.compile(r"[\u4e00-\u9fff，。；：？！、“”‘’（）【】《》]")
LIST_ITEM_RE = re.compile(r"^\s*([-*+]|\d+\.)\s+")
HR_RE = re.compile(r"^\s*([-*_]\s*){3,}$")


def _is_structural_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if s.startswith(("#", ">", "|", "<", "![", "```", "~~~")):
        return True
    if LIST_ITEM_RE.match(line) or HR_RE.match(s):
        return True
    return False


def _join_prose(prev: str, nxt: str) -> str:
    left = prev.rstrip()
    right = nxt.lstrip()
    if not left:
        return right
    if not right:
        return left
    if CJK_EDGE_RE.match(left[-1]) or CJK_EDGE_RE.match(right[0]):
        return left + right
    return left + " " + right


def unwrap_markdown(text: str) -> str:
    lines = text.splitlines()
    out: List[str] = []
    para_buf: List[str] = []

    in_fence = False
    fence_char = ""
    in_math = False
    in_comment = False

    def flush_para() -> None:
        if not para_buf:
            return
        merged = para_buf[0]
        for seg in para_buf[1:]:
            merged = _join_prose(merged, seg)
        out.append(merged)
        para_buf.clear()

    for line in lines:
        stripped = line.strip()
        fence_match = re.match(r"^(```+|~~~+)", stripped)
        if fence_match and not in_math and not in_comment:
            flush_para()
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
            elif marker[0] == fence_char:
                in_fence = False
                fence_char = ""
            out.append(line)
            continue

        if in_fence:
            out.append(line)
            continue

        if stripped.startswith("$$") and not in_comment:
            flush_para()
            out.append(line)
            if stripped == "$$" or stripped.count("$$") == 1:
                in_math = not in_math
            continue

        if in_math:
            out.append(line)
            continue

        if "<!--" in stripped and "-->" not in stripped:
            flush_para()
            in_comment = True
            out.append(line)
            continue

        if in_comment:
            out.append(line)
            if "-->" in stripped:
                in_comment = False
            continue

        if _is_structural_line(line):
            flush_para()
            out.append(line)
        else:
            para_buf.append(line)

    flush_para()
    trailing_nl = "\n" if text.endswith("\n") else ""
    return "\n".join(out) + trailing_nl


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Unwrap hard-wrapped prose paragraphs in Markdown files."
    )
    parser.add_argument("files", nargs="+", type=Path, help="Markdown file(s) to process.")
    parser.add_argument(
        "--in-place", action="store_true", help="Overwrite files in place."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit with code 1 if any file would be modified.",
    )
    args = parser.parse_args(argv)

    changed_any = False
    for path in args.files:
        original = path.read_text(encoding="utf-8")
        updated = unwrap_markdown(original)
        if updated != original:
            changed_any = True
            if args.in_place:
                path.write_text(updated, encoding="utf-8")
                print(f"UPDATED: {path}")
            elif not args.check:
                sys.stdout.write(updated)
        elif not args.in_place and not args.check:
            sys.stdout.write(original)

    if args.check and changed_any:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
