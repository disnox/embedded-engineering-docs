#!/usr/bin/env python3
"""Code-change impact analyzer for embedded C/H headers and idempotent managed-section Markdown updater.

Zero external dependencies (pure Python stdlib).
  - impact: compare before/after C/H source trees (or single files). Only public header (.h) API/struct/enum/macro
    changes trigger impacted Markdown sections; internal-only .c changes produce zero impacted public API sections.
  - update-section: replace content strictly inside <!-- auto-section: NAME --> ... <!-- /auto-section: NAME -->,
    preserving 100% of human-written prose and producing zero diff on identical inputs.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

MACRO_RE = re.compile(r"^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\b(.*)$")
TYPEDEF_RE = re.compile(r"\btypedef\s+(?:struct|enum|union)\b[^{;]*\{[^}]*\}\s*([A-Za-z_][A-Za-z0-9_]*)\s*;", re.S)
FUNC_PROTO_RE = re.compile(
    r"^\s*(?:extern\s+)?([A-Za-z_][A-Za-z0-9_\s\*]+?)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^;{}]*)\)\s*;",
    re.M,
)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def extract_header_symbols(header_text: str) -> dict[str, str]:
    """Extract normalized public symbols (macros, typedefs, function prototypes) from a C header."""
    cleaned = re.sub(r"/\*.*?\*/", "", header_text, flags=re.S)
    cleaned = re.sub(r"//[^\n]*", "", cleaned)
    symbols: dict[str, str] = {}
    for line in cleaned.splitlines():
        m = MACRO_RE.match(line)
        if m:
            name = m.group(1)
            if name.endswith("_H") or name.endswith("_H__") or name.startswith("__"):
                continue
            symbols[name] = f"#define {name} {' '.join(m.group(2).split())}".strip()
    for m in TYPEDEF_RE.finditer(cleaned):
        name = m.group(1)
        symbols[name] = " ".join(m.group(0).split())
    for m in FUNC_PROTO_RE.finditer(cleaned):
        ret, name, params = " ".join(m.group(1).split()), m.group(2), " ".join(m.group(3).split())
        if ret in ("return", "else", "typedef"):
            continue
        symbols[name] = f"{ret} {name}({params});"
    return symbols


def _collect_headers(root: Path) -> dict[str, dict[str, str]]:
    if root.is_file():
        return {root.name: extract_header_symbols(root.read_text(encoding="utf-8", errors="replace"))} if root.suffix.lower() in (".h", ".hpp") else {}
    out: dict[str, dict[str, str]] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in (".h", ".hpp"):
            rel = p.relative_to(root).as_posix()
            out[rel] = extract_header_symbols(p.read_text(encoding="utf-8", errors="replace"))
    return out


def analyze_impact(before_src: Path, after_src: Path, docs_dir: Path) -> dict:
    """Compare public headers between before_src and after_src and find affected Markdown sections."""
    before_hdrs = _collect_headers(before_src)
    after_hdrs = _collect_headers(after_src)

    changed_symbols: list[dict] = []
    for rel in sorted(set(before_hdrs) | set(after_hdrs)):
        b_syms = before_hdrs.get(rel, {})
        a_syms = after_hdrs.get(rel, {})
        for sym in sorted(set(b_syms) | set(a_syms)):
            if sym not in b_syms:
                changed_symbols.append({"file": rel, "symbol": sym, "change": "added", "after": a_syms[sym]})
            elif sym not in a_syms:
                changed_symbols.append({"file": rel, "symbol": sym, "change": "removed", "before": b_syms[sym]})
            elif b_syms[sym] != a_syms[sym]:
                changed_symbols.append({"file": rel, "symbol": sym, "change": "modified", "before": b_syms[sym], "after": a_syms[sym]})

    symbol_names = {item["symbol"] for item in changed_symbols}
    impacted_sections: list[dict] = []

    if symbol_names:
        md_files = [docs_dir] if docs_dir.is_file() else sorted(docs_dir.rglob("*.md"))
        for md in md_files:
            rel_md = md.name if docs_dir.is_file() else md.relative_to(docs_dir).as_posix()
            current_heading = "(文档顶部)"
            section_hits: dict[str, set[str]] = {}
            for line in md.read_text(encoding="utf-8-sig").splitlines():
                hm = HEADING_RE.match(line)
                if hm:
                    current_heading = hm.group(2).strip()
                    continue
                for sym in symbol_names:
                    if re.search(rf"(?<![A-Za-z0-9_]){re.escape(sym)}(?![A-Za-z0-9_])", line):
                        section_hits.setdefault(current_heading, set()).add(sym)
            for heading, syms in section_hits.items():
                impacted_sections.append({"doc": rel_md, "section": heading, "symbols": sorted(syms)})

    return {
        "public_api_changed": bool(changed_symbols),
        "changed_symbols": changed_symbols,
        "impacted_sections": impacted_sections,
    }


def update_managed_section(doc_text: str, section_id: str, new_body: str) -> tuple[str, bool]:
    """Idempotently replace text inside <!-- auto-section: ID --> ... <!-- /auto-section: ID -->."""
    start_tag = f"<!-- auto-section: {section_id} -->"
    end_tag = f"<!-- /auto-section: {section_id} -->"
    pattern = re.compile(rf"({re.escape(start_tag)}\r?\n)(.*?)(\r?\n{re.escape(end_tag)})", re.S)
    match = pattern.search(doc_text)
    if not match:
        raise ValueError(f"managed section markers not found for {section_id!r}")
    normalized_body = new_body.strip("\r\n")
    updated = doc_text[: match.start(2)] + normalized_body + doc_text[match.end(2) :]
    return updated, updated != doc_text


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)

    imp = sub.add_parser("impact")
    imp.add_argument("--before", type=Path, required=True)
    imp.add_argument("--after", type=Path, required=True)
    imp.add_argument("--docs", type=Path, required=True)

    upd = sub.add_parser("update-section")
    upd.add_argument("doc", type=Path)
    upd.add_argument("--section", required=True)
    upd.add_argument("--content", type=Path, required=True)
    upd.add_argument("--in-place", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.action == "impact":
            res = analyze_impact(args.before, args.after, args.docs)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        original = args.doc.read_text(encoding="utf-8-sig")
        body = args.content.read_text(encoding="utf-8-sig")
        updated, changed = update_managed_section(original, args.section, body)
        if args.in_place and changed:
            args.doc.write_text(updated, encoding="utf-8", newline="\n")
        print(json.dumps({"doc": str(args.doc), "section": args.section, "changed": changed}, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
