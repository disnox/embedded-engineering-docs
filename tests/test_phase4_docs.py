"""Phase 4 tests: quantitative style checkup, polish fidelity, visual SVG/HTML gate, code-doc sync, and $$ unwrap."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import doc_sync  # noqa: E402
import lint_visuals  # noqa: E402
import style_checkup  # noqa: E402
import unwrap_md_paragraphs as unwrapper  # noqa: E402


class Phase4DocsTests(unittest.TestCase):
    def test_style_checkup_layers_and_fidelity_gate(self):
        before = (
            "# 驱动设计说明\n\n"
            "## 架构概述\n\n"
            "值得一提的是，本模块不是简单的队列，而是高度可靠的环形缓存。我们进行了中断优先级的优化，实现了零丢帧的功能。\n\n"
            "在大多数情况下，系统在某种意义上可以一定程度上保持稳定。\n\n"
            "- **采集边界**：仅限单生产者。\n"
            "- **性能策略**：采用零拷贝。\n"
            "- **异常机制**：满时丢弃新帧。\n\n"
            "| 通道 | 周期（ms） |\n"
            "| :--- | ---: |\n"
            "| UART4 | 10 |\n\n"
            "公式 $f_s = 100$ Hz。\n\n"
            "```c\n"
            "// 值得一提的是，代码块内必须完全免疫\n"
            "int x = 1;\n"
            "```\n\n"
            "![图 1：架构](assets/arch.svg)\n"
        )
        rep = style_checkup.checkup(before)
        self.assertGreaterEqual(rep["layer_a"]["antithesis-crutch"]["raw_hits"], 1)
        self.assertGreaterEqual(rep["layer_a"]["ai-opener-cliche"]["raw_hits"], 1)
        self.assertGreaterEqual(rep["layer_a"]["abstract-verb-padding"]["raw_hits"], 2)
        self.assertEqual(rep["layer_a"]["bold-colon-list-smell"]["raw_hits"], 1)
        self.assertGreaterEqual(rep["layer_b"]["hedge-clustering"]["raw_hits"], 3)
        self.assertGreater(rep["layer_c"]["sentence_count"], 0)
        md = style_checkup.render_checkup_markdown(rep)
        self.assertIn("A 级本地高置信命中", md)
        self.assertIn("C 级整篇节奏分布", md)

        # Clean polished draft preserving all invariants
        after_good = (
            "# 驱动设计说明\n\n"
            "## 架构概述\n\n"
            "本模块采用单生产者无锁环形缓存，通过提升 UART4 DMA 中断优先级保证 100 Hz 下零丢帧。\n\n"
            "当缓冲满时丢弃新帧并递增溢出计数。\n\n"
            "| 通道 | 周期（ms） |\n"
            "| :--- | ---: |\n"
            "| UART4 | 10 |\n\n"
            "公式 $f_s = 100$ Hz。\n\n"
            "```c\n"
            "// 值得一提的是，代码块内必须完全免疫\n"
            "int x = 1;\n"
            "```\n\n"
            "![图 1：架构](assets/arch.svg)\n"
        )
        diff = style_checkup.compare_reports(before, after_good)
        self.assertTrue(diff["fidelity"]["passed"])
        self.assertLess(diff["after_totals"]["layer_a_hits"], diff["before_totals"]["layer_a_hits"])

        # Counterexample: polishing accidentally alters a table number or drops an image
        after_bad = after_good.replace("| UART4 | 10 |", "| UART4 | 20 |").replace("![图 1：架构](assets/arch.svg)", "")
        fid_bad = style_checkup.verify_polish_fidelity(before, after_bad)
        self.assertFalse(fid_bad["passed"])
        checks = {i["check"] for i in fid_bad["issues"]}
        self.assertIn("table_numbers", checks)
        self.assertIn("images", checks)

    def test_lint_visuals_svg_and_self_contained_html(self):
        good_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 120"><rect width="320" height="120" fill="#FFFFFF"/><text x="10" y="24" fill="#17222A" font-size="14">UART DMA</text></svg>'
        self.assertEqual(lint_visuals.lint_svg_text(good_svg), [])

        bad_svg = '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><foreignObject/><text font-size="8">tiny</text></svg>'
        rules = {i["rule"] for i in lint_visuals.lint_svg_text(bad_svg)}
        self.assertTrue({"svg-missing-viewbox", "svg-banned-script", "svg-banned-foreignobject", "svg-text-missing-fill", "svg-font-too-small"} <= rules)

        bad_html = f'<html><head><link rel="stylesheet" href="https://cdn.example.com/a.css"><script src="https://cdn.example.com/a.js"></script></head><body>{bad_svg}</body></html>'
        hrules = {i["rule"] for i in lint_visuals.lint_html_text(bad_html)}
        self.assertIn("html-external-stylesheet", hrules)
        self.assertIn("html-external-script", hrules)
        self.assertIn("svg-banned-script", hrules)

    def test_doc_sync_public_api_vs_internal_only_and_idempotent_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            b_src, a_src, docs = root / "before", root / "after", root / "docs"
            for d in (b_src, a_src, docs):
                d.mkdir()
            (b_src / "uart.h").write_text("#define UART_BAUD 115200\nint uart_send(const void *buf, int len);\n", encoding="utf-8")
            (b_src / "uart.c").write_text("int uart_send(const void *buf, int len) { return len; }\n", encoding="utf-8")
            (docs / "api.md").write_text("# 驱动说明\n\n## 发送接口\n\n调用 `uart_send` 发送字节流。\n", encoding="utf-8")

            # Case 1: Only internal .c changes -> ZERO impacted public API sections
            (a_src / "uart.h").write_text((b_src / "uart.h").read_text(encoding="utf-8"), encoding="utf-8")
            (a_src / "uart.c").write_text("int uart_send(const void *buf, int len) { return len + 0; }\n", encoding="utf-8")
            res_internal = doc_sync.analyze_impact(b_src, a_src, docs)
            self.assertFalse(res_internal["public_api_changed"])
            self.assertEqual(res_internal["impacted_sections"], [])

            # Case 2: Public header signature changes -> accurately flags "发送接口"
            (a_src / "uart.h").write_text("#define UART_BAUD 115200\nint uart_send(int port, const void *buf, int len);\n", encoding="utf-8")
            res_pub = doc_sync.analyze_impact(b_src, a_src, docs)
            self.assertTrue(res_pub["public_api_changed"])
            self.assertEqual(res_pub["impacted_sections"][0]["section"], "发送接口")

            # Case 3: Idempotent managed section update preserves human prose
            doc_txt = "# 报告\n\n人工背景说明必须保留。\n\n<!-- auto-section: summary -->\n旧表\n<!-- /auto-section: summary -->\n\n人工结尾说明。\n"
            updated1, ch1 = doc_sync.update_managed_section(doc_txt, "summary", "| 用例 | 结果 |\n| :--- | :--- |\n| c1 | 通过 |")
            self.assertTrue(ch1)
            self.assertIn("人工背景说明必须保留。", updated1)
            self.assertIn("人工结尾说明。", updated1)
            updated2, ch2 = doc_sync.update_managed_section(updated1, "summary", "| 用例 | 结果 |\n| :--- | :--- |\n| c1 | 通过 |")
            self.assertFalse(ch2)
            self.assertEqual(updated1, updated2)

    def test_unwrap_preserves_multiline_math_and_comments(self):
        src = (
            "硬换行的\n"
            "第一段。\n\n"
            "$$\n"
            "a = b + c\n"
            "d = e + f\n"
            "$$\n\n"
            "<!--\n"
            "多行注释\n"
            "不合并\n"
            "-->\n"
        )
        out = unwrapper.unwrap_markdown(src)
        self.assertIn("硬换行的第一段。", out)
        self.assertIn("$$\na = b + c\nd = e + f\n$$", out)
        self.assertIn("<!--\n多行注释\n不合并\n-->", out)


if __name__ == "__main__":
    unittest.main()
