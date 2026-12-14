"""Tests for deterministic Style B-Blueprint diagram renderer and visual theme linting."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lint_visuals  # noqa: E402
import render_diagram as rd  # noqa: E402


class RenderDiagramTests(unittest.TestCase):
    def test_tokens_default_blueprint_and_waveform_alignment(self):
        fonts, bp = rd.load_tokens("blueprint")
        self.assertIn("Microsoft YaHei", fonts["sans"])
        self.assertEqual(bp["line_focus"], "#1B4F72")
        self.assertEqual(bp["roles"]["alert"]["stroke"], "#B03A2E")
        self.assertEqual(bp["rx"], 2.5)
        _, sem = rd.load_tokens("semantic")
        self.assertEqual(sem["roles"]["hardware"]["stroke"], "#1E8449")
        with self.assertRaises(ValueError):
            rd.load_tokens("nonexistent-theme")

    def test_all_five_diagram_types_render_and_pass_blueprint_visual_gate(self):
        specs = {
            "mindmap": {
                "title": "嵌入式 AI 五 Skill 体系",
                "root": {"title": "嵌入式研发体系", "sub": "embedded-exp-v2"},
                "branches": [
                    {"id": "01", "label": "需求与开发", "focal": True, "leaves": ["架构拆解", "长任务恢复"]},
                    {"id": "02", "label": "调试与采集", "leaves": ["ELF/DWARF 解析", "SWD 封存"]},
                    {"id": "03", "label": "测试与回归", "leaves": ["用例矩阵", "多版本复测"]},
                ],
            },
            "architecture": {
                "title": "三域分层架构",
                "layers": [
                    {
                        "badge": "L1 HOST",
                        "nodes": [
                            {"id": "dev", "title": "开发入口", "sub": "development", "role": "primary"},
                            {"id": "ana", "title": "信号分析", "sub": "signal-analysis"},
                        ],
                    },
                    {
                        "badge": "L2 BENCH",
                        "nodes": [
                            {"id": "tst", "title": "测试编排", "sub": "vibe-testing"},
                            {"id": "dbg", "title": "探针采集", "sub": "probe-debug", "role": "primary"},
                        ],
                    },
                    {
                        "badge": "L3 MCU RT",
                        "nodes": [
                            {"id": "isr", "title": "控制 ISR", "sub": "20 kHz"},
                            {"id": "ocp", "title": "过流保护", "sub": "OV / OC", "role": "alert"},
                        ],
                    },
                ],
                "links": [
                    {"from": "dev", "to": "ana"},
                    {"from": "dev", "to": "tst", "label": "下发测试", "focus": True},
                    {"from": "dbg", "to": "isr", "label": "只读 SWD", "dashed": True, "focus": True},
                    {"from": "isr", "to": "ocp"},
                ],
            },
            "pipeline": {
                "title": "实板采集门禁流水线",
                "steps": [
                    {"id": "elf", "title": "ELF 解析", "sub": "DWARF", "role": "primary"},
                    {
                        "id": "flash",
                        "title": "Flash 匹配?",
                        "sub": "verify-flash",
                        "gate": True,
                        "pass_label": "通过",
                        "reject": {"title": "拒绝读取 RAM", "sub": "错配阻断", "label": "不一致"},
                    },
                    {"id": "cap", "title": "SWD 采集", "sub": "100 Hz"},
                    {"id": "ana", "title": "信号分析", "sub": "scope.py", "role": "primary"},
                ],
                "loops": [{"from": "ana", "to": "cap", "label": "缺样补采"}],
            },
            "bitfield": {
                "title": "REC_CTRL (32-bit)",
                "offset": "+0x04",
                "reset": "0x0000_0000",
                "bits": 32,
                "fields": [
                    {"msb": 31, "lsb": 24, "name": "DIV_CNT", "access": "R/W", "role": "neutral", "desc": "分频系数"},
                    {"msb": 23, "lsb": 16, "name": "PRE_TRIG", "access": "R/W", "role": "primary", "desc": "预触发深度"},
                    {"msb": 15, "lsb": 4, "name": "RESERVED", "access": "RO", "role": "reserved", "desc": "保留位"},
                    {"msb": 3, "lsb": 2, "name": "ERR_LATCH", "access": "W1C", "role": "alert", "desc": "故障锁存"},
                    {"msb": 1, "lsb": 0, "name": "MODE_EN", "access": "R/W", "role": "regular", "desc": "使能"},
                ],
            },
            "control-loop": {
                "title": "Q 轴电流闭环",
                "input": {"label": "给定电流", "symbol": "i_q* (A)"},
                "blocks": [
                    {"title": "PI 控制器", "sub": "K_p + K_i/s", "role": "primary", "in_label": "e_iq"},
                    {"title": "SVPWM", "sub": "PWM A/B/C", "role": "primary", "in_label": "u_q*"},
                    {"title": "永磁电机", "sub": "1/(L_q s + R_s)", "role": "regular", "in_label": "d_abc"},
                ],
                "feedforward": {"after_block": 0, "in_label": "u_pi", "label": "解耦前馈 ω_e(L_d i_d + ψ_f)"},
                "output": {"symbol": "i_q (A)"},
                "feedback": {"title": "ADC 同步采样", "sub": "20 kHz", "label": "实测反馈 i_q"},
            },
        }
        dispatch = {
            "mindmap": rd.render_mindmap,
            "architecture": rd.render_architecture,
            "pipeline": rd.render_pipeline,
            "bitfield": rd.render_bitfield,
            "control-loop": rd.render_control_loop,
        }
        for kind, spec in specs.items():
            for theme in ("blueprint", "semantic"):
                svg = dispatch[kind](spec, theme)
                issues = lint_visuals.lint_svg_text(svg, label=f"{kind}-{theme}", theme=theme)
                self.assertEqual(issues, [], f"{kind} ({theme}) failed visual lint: {issues}")
                if kind == "bitfield":
                    self.assertIn("url(#bf_hatch)", svg)
                if kind == "pipeline":
                    self.assertIn("◆ Flash 匹配?", svg)
                    self.assertIn("× 拒绝读取 RAM", svg)
                if kind == "control-loop":
                    self.assertIn("<tspan", svg)

    def test_mermaid_theme_sync_and_lint_catches_bare_and_neon(self):
        bare_md = "# 架构\n\n```mermaid\nflowchart LR\n    A --> B\n```\n"
        # Lint flags missing %%{init:...}%%
        pre_issues = lint_visuals.lint_markdown_mermaid(bare_md, label="doc.md", theme="blueprint")
        self.assertTrue(any(i["rule"] == "mermaid-missing-theme-init" for i in pre_issues))

        # Sync adds Style B-Blueprint theme header idempotently
        synced1, c1 = rd.sync_mermaid_markdown(bare_md, "blueprint")
        self.assertEqual(c1, 1)
        self.assertIn("%%{init:", synced1)
        synced2, c2 = rd.sync_mermaid_markdown(synced1, "blueprint")
        self.assertEqual(c2, 0)
        self.assertEqual(synced1, synced2)

        post_issues = lint_visuals.lint_markdown_mermaid(synced1, label="doc.md", theme="blueprint")
        self.assertEqual(post_issues, [])

        # Counterexample: off-palette neon SVG is caught when --theme blueprint is enabled
        neon_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect width="200" height="100" fill="#FFFFFF"/><rect x="10" y="10" width="80" height="40" fill="#9370DB"/></svg>'
        neon_issues = lint_visuals.lint_svg_text(neon_svg, label="bad.svg", theme="blueprint")
        self.assertTrue(any(i["rule"] == "svg-off-palette" for i in neon_issues))

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_path = root / "bf.json"
            out_svg = root / "bf.svg"
            spec_path.write_text(
                json.dumps(
                    {
                        "title": "CTRL",
                        "bits": 16,
                        "fields": [
                            {"msb": 15, "lsb": 8, "name": "CFG", "access": "R/W", "role": "primary"},
                            {"msb": 7, "lsb": 0, "name": "RES", "access": "RO", "role": "reserved"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rc = rd.main(["bitfield", str(spec_path), "--out", str(out_svg)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_svg.exists())
            self.assertEqual(lint_visuals.main(["--theme", "blueprint", str(out_svg)]), 0)

    def test_waveform_layout_contract_locked_in_tokens(self):
        raw = json.loads(rd.TOKENS_PATH.read_text(encoding="utf-8"))
        wf = raw["waveform_layout"]
        self.assertEqual(wf["style"], "pure-ieee-style-b")
        self.assertEqual(wf["title_align"], "center")
        self.assertEqual(wf["legend_default"], "per-panel-centered-frameless")
        self.assertFalse(wf["single_series_legend"])
        self.assertEqual(wf["wrap_default"], "vertical")
        self.assertEqual(wf["gap_rendering"], "clean-break-no-shading")

    def test_reference_visual_templates_comply_with_blueprint_palette(self):
        skill_root = Path(__file__).resolve().parents[1]
        svg_guide = (skill_root / "references" / "visuals" / "svg-precision-guide.md").read_text(encoding="utf-8")
        svgs = re.findall(r"```xml\s*\n(<svg\b.*?</svg>)\s*\n```", svg_guide, re.S)
        self.assertGreaterEqual(len(svgs), 2)
        for idx, svg in enumerate(svgs, 1):
            issues = lint_visuals.lint_svg_text(svg, label=f"svg-guide#{idx}", theme="blueprint")
            self.assertEqual(issues, [], f"svg-precision-guide template #{idx} failed blueprint lint: {issues}")

        mermaid_guide = (skill_root / "references" / "visuals" / "mermaid-patterns.md").read_text(encoding="utf-8")
        m_issues = lint_visuals.lint_markdown_mermaid(mermaid_guide, label="mermaid-patterns.md", theme="blueprint")
        self.assertEqual(m_issues, [], f"mermaid-patterns.md failed blueprint lint: {m_issues}")
        for legacy in ("#1D4ED8", "#0F766E", "#EFF6FF", "#F0FDFA", "#FFFBEB"):
            self.assertNotIn(legacy, mermaid_guide)
            self.assertNotIn(legacy, svg_guide)


if __name__ == "__main__":
    unittest.main()
