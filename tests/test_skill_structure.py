#!/usr/bin/env python3
"""Structural integrity, routing completeness, and platform-neutrality tests for the skill."""

from __future__ import annotations

import ast
import re
import sys
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_ROOT / "SKILL.md"

VENDOR_CHIP_RE = re.compile(
    r"\b(STM32[A-Z0-9]+|ESP32[-A-Z0-9]*|GD32[A-Z0-9]+|NRF52[0-9]+|LPC[0-9]{4}|IMXRT[0-9]+)\b",
    re.IGNORECASE,
)


class TestSkillStructure(unittest.TestCase):
    def test_skill_md_frontmatter_and_length(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 200, "SKILL.md must stay <= 200 lines.")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must start with YAML frontmatter.")
        parts = text.split("---\n", 2)
        self.assertEqual(len(parts), 3, "YAML frontmatter must be properly closed.")
        frontmatter = parts[1]
        self.assertIn("name: embedded-engineering-docs", frontmatter)
        desc_match = re.search(r"^description:\s*(.+)$", frontmatter, re.MULTILINE)
        self.assertIsNotNone(desc_match, "description field is required.")
        self.assertLess(len(desc_match.group(1)), 1024)
        # No em-dashes or en-dashes in SKILL.md
        self.assertNotIn("—", text)
        self.assertNotIn("–", text)

    def test_all_routed_files_exist(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        backtick_refs = re.findall(r"`((?:references|scripts)/[A-Za-z0-9_./-]+)`", text)
        link_refs = re.findall(r"\]\(((?:references|scripts)/[A-Za-z0-9_./-]+)(?:#[^)]+)?\)", text)
        referenced = sorted(set(backtick_refs) | set(link_refs))
        self.assertGreaterEqual(len(referenced), 15)
        for rel in referenced:
            target = SKILL_ROOT / rel
            self.assertTrue(target.exists(), f"Routed file missing: {rel}")

    def test_platform_neutrality_across_skill_docs(self) -> None:
        md_files = [SKILL_MD] + list((SKILL_ROOT / "references").rglob("*.md"))
        for path in md_files:
            content = path.read_text(encoding="utf-8")
            match = VENDOR_CHIP_RE.search(content)
            self.assertIsNone(
                match,
                f"Skill core/references must remain platform-neutral, found {match} in {path}",
            )

    def test_scripts_use_only_stdlib(self) -> None:
        scripts = list((SKILL_ROOT / "scripts").glob("*.py"))
        # Local modules are scanned by this same test, including their imports.
        allowed = sys.stdlib_module_names | {script.stem for script in scripts}
        for script in scripts:
            tree = ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertIn(top, allowed, f"External import {top} in {script.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    self.assertIn(top, allowed, f"External import {top} in {script.name}")


if __name__ == "__main__":
    unittest.main()
