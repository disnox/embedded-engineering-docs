"""Publication diagrams, layout semantics and visual checks."""

from __future__ import annotations

import json
import base64
import io
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lint_visuals  # noqa: E402
import render_diagram as rd  # noqa: E402


class RenderDiagramTests(unittest.TestCase):
    def test_publication_is_the_only_style(self):
        fonts, style = rd.load_tokens()
        self.assertIn("Microsoft YaHei", fonts["sans"])
        self.assertEqual(style["line_focus"], "#003366")
        self.assertEqual(style["roles"]["alert"]["stroke"], "#8B171C")
        self.assertEqual(style["waveform"]["primary"], "#0072BD")
        self.assertEqual(style["waveform"]["secondary"], "#A2142F")
        self.assertEqual(style["waveform"]["tertiary"], "#2E7D4F")
        self.assertNotIn("themes", style)
        for entry, args in ((rd.main, ["mermaid-theme"]), (lint_visuals.main, ["flow.svg"])):
            with self.assertRaises(SystemExit) as err, redirect_stderr(io.StringIO()):
                entry([*args, "--theme", "other"])
            self.assertEqual(err.exception.code, 2)

    def test_structural_palette_and_waveform_isolation(self):
        def contrast(hex_color):
            rgb = [int(hex_color[i:i+2], 16)/255 for i in (1, 3, 5)]
            linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
            return 1.05/(.05+sum(c*w for c,w in zip(linear, (.2126, .7152, .0722))))

        for color in lint_visuals.PUBLICATION - {"#FFFFFF"}:
            self.assertGreaterEqual(contrast(color), 4.5, color)
        self.assertGreaterEqual(contrast(rd.load_tokens()[1]['line_focus']), 9)
        self.assertGreaterEqual(contrast(rd.load_tokens()[1]['roles']['alert']['stroke']), 9)
        colors = rd.load_tokens()[1]['waveform']
        for role in ('primary', 'secondary', 'tertiary', 'reference', 'text', 'axis', 'fifth'):
            self.assertGreaterEqual(contrast(colors[role]), 5, role)
        self.assertAlmostEqual(contrast(colors['fourth']), 3.71, places=2)
        self.assertLess(contrast(colors['grid']), 2)
        self.assertNotIn(colors['grid'], lint_visuals.PUBLICATION)
        for color in ("#C2CBD0", "#E1EEF2", "#FAEEE9", "#9CABB0"):
            sample = f'<svg viewBox="0 0 10 10"><rect fill="#FFFFFF"/><path stroke="{color}"/></svg>'
            self.assertIn('svg-off-palette', {i['rule'] for i in lint_visuals.lint_svg_text(sample)})

    def test_pipeline_gallery_and_routing(self):
        assets = rd.TOKENS_PATH.parent
        spec = json.loads((assets / 'example_pipeline.json').read_text(encoding='utf-8'))
        svg = rd.render_pipeline(spec)
        self.assertEqual(svg, (assets / 'figures' / '03.svg').read_text(encoding='utf-8'))
        root = ET.fromstring(svg)
        nodes = [e for e in root.findall('{*}rect') if e.get('x') is not None]
        self.assertEqual(len(nodes), 4)
        gate, = root.findall('{*}polygon')
        self.assertEqual(gate.get('fill'), '#003366')
        gate_x, gate_y = gate.get('points').split()[-1].split(',')
        calc, review = nodes[1:3]
        def center(node):
            return float(node.get('x')) + float(node.get('width'))/2
        edges = {e.get('stroke'): e for e in root.findall('{*}path')}
        bottom = edges['#8B171C']
        top = edges['#003366']
        self.assertEqual(top.get('marker-end'), 'url(#pl_arr_f)')
        self.assertEqual(bottom.get('marker-end'), 'url(#pl_arr_a)')
        self.assertTrue(top.get('d').endswith(f"H{center(calc):g}V{float(calc.get('y'))-2:g}"))
        self.assertTrue(top.get('d').startswith(f"M{center(review):g} {review.get('y')}V"))
        self.assertTrue(bottom.get('d').startswith(f'M{gate_x} {gate_y}V'))
        titles = {e.text: float(e.get('y')) for e in root.findall('{*}text')}
        self.assertLess(titles['核对后重算'], titles['计算偏差'])
        self.assertLess(titles['一致'], titles['核对条件'])
        self.assertGreater(titles['不一致'], float(gate_y))
        self.assertGreater(titles['停止比较，重新采集'], titles['不一致'])

    def test_multiple_retries_and_rejections_keep_their_own_lanes(self):
        spec = {
            'steps': [
                {'id': 'a', 'title': '采集', 'reject': {'label': '未能在规定时间内完成首轮采集', 'title': '检查通道'}},
                {'id': 'b', 'title': '复核', 'sub': '检查采集结果'},
                {'id': 'c', 'title': '存档', 'reject': {'label': '写入异常', 'title': '停止写入并保留采样记录'}},
            ],
            'loops': [{'from': 'c', 'to': 'a', 'label': '重新采集'},
                      {'from': 'c', 'to': 'b', 'label': '只复核末次采集的结果'}],
        }
        root = ET.fromstring(rd.render_pipeline(spec))
        gates = root.findall('{*}polygon')
        self.assertEqual([g.get('fill') for g in gates], ['#003366', '#FFFFFF'])
        spec['steps'][-1]['focal'] = True
        selected = ET.fromstring(rd.render_pipeline(spec))
        self.assertEqual([g.get('fill') for g in selected.findall('{*}polygon')], ['#FFFFFF', '#003366'])
        width = float(root.get('viewBox').split()[2])
        labels = {e.text: e for e in root.findall('{*}text')}
        for text, element in labels.items():
            size = rd.estimate_text_px(text, float(element.get('font-size')))
            x = float(element.get('x'))
            left = x - {'start': 0, 'middle': size/2, 'end': size}[element.get('text-anchor')]
            self.assertGreater(left, 0, text)
            self.assertLess(left+size, width, text)
        for marker in ('pl_arr_a', 'pl_arr_f'):
            paths = [e.get('d') for e in root.findall('{*}path') if e.get('marker-end') == f'url(#{marker})']
            self.assertEqual(len({d.split('V')[1].split('H')[0] for d in paths}), 2)
        del spec['steps'][0]['reject']
        root = ET.fromstring(rd.render_pipeline(spec))
        self.assertEqual(next(e for e in root.findall('{*}text') if e.text == '写入异常').get('text-anchor'), 'end')

    def test_forward_emphasis_follows_the_actual_summing_point(self):
        spec = {'blocks': [{'title': '调节'}, {'title': '限幅'}, {'title': '对象'}],
                'feedforward': {'after_block': 1, 'label': '前馈'}}
        svg = ET.fromstring(rd.render_control_loop(spec))
        focus, = [e for e in svg.findall('{*}circle') if e.get('fill') == '#003366']
        fx = float(focus.get('cx'))
        lines = [e for e in svg.findall('{*}line') if e.get('stroke') == '#003366']
        self.assertEqual([float(line.get('x1')) for line in lines], [fx, fx+15])
        spec['feedforward']['after_block'] = 2
        output = ET.fromstring(rd.render_control_loop(spec)).findall('{*}line')[-1]
        self.assertEqual(output.get('marker-end'), 'url(#cl_arr_f)')
        spec['feedforward']['after_block'] = 3
        with self.assertRaisesRegex(ValueError, 'after_block'):
            rd.render_control_loop(spec)

    def test_time_margin_on_the_same_scale_as_the_dma_window(self):
        root = ET.parse(rd.TOKENS_PATH.parent / 'figures' / '12.svg').getroot()
        ticks = {e.text: float(e.get('x')) for e in root.findall('{*}text')}
        margin, = [e for e in root.findall('{*}rect') if e.get('fill') == '#003366']
        self.assertEqual(float(margin.get('x')), ticks['1.00'])
        self.assertEqual(float(margin.get('x'))+float(margin.get('width')), ticks['1.28'])
        self.assertAlmostEqual(float(margin.get('width'))/(ticks['1.28']-ticks['0']), .28/1.28)
        self.assertIn('0.28 ms', ticks)

    def test_all_five_diagram_types_render_and_pass_visual_gate(self):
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
                            {"id": "dbg", "title": "探针采集", "sub": "probe-debug", "role": "primary", "focal": True},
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
            with self.subTest(kind=kind):
                svg = dispatch[kind](spec)
                issues = lint_visuals.lint_svg_text(svg, label=kind)
                self.assertEqual(issues, [])
                self.assertNotIn(' rx="', svg)
                if kind in ("architecture", "mindmap"):
                    root = ET.fromstring(svg)
                    focal, = [e for e in root.findall('{*}rect') if e.get('x')]
                    self.assertEqual(focal.get('fill'), '#003366')
                    self.assertEqual(sum(e.get('fill')=='#FFFFFF' for e in root.findall('{*}text')), 2)
                if kind == "bitfield":
                    self.assertIn("url(#bf_hatch)", svg)
                    err = next(e for e in ET.fromstring(svg).findall('{*}text') if e.text == 'W1C')
                    self.assertEqual(err.get('fill'), '#FFFFFF')
                if kind == "pipeline":
                    self.assertIn(">Flash 匹配?<", svg)
                    self.assertIn(">拒绝读取 RAM<", svg)
                    self.assertEqual(svg.count('<polygon '), 1)
                    self.assertEqual(svg.count('<rect x='), len(spec['steps'])-1)
                if kind == "control-loop":
                    self.assertIn("<tspan", svg)

    def test_mermaid_theme_sync_and_lint_catches_bare_and_neon(self):
        bare_md = "# 架构\n\n```mermaid\nflowchart LR\n    A --> B\n```\n"
        # Lint flags missing %%{init:...}%%
        pre_issues = lint_visuals.lint_markdown_mermaid(bare_md, label="doc.md")
        self.assertTrue(any(i["rule"] == "mermaid-missing-theme-init" for i in pre_issues))

        synced1, c1 = rd.sync_mermaid_markdown(bare_md)
        self.assertEqual(c1, 1)
        self.assertIn("%%{init:", synced1)
        synced2, c2 = rd.sync_mermaid_markdown(synced1)
        self.assertEqual(c2, 0)
        self.assertEqual(synced1, synced2)

        post_issues = lint_visuals.lint_markdown_mermaid(synced1, label="doc.md")
        self.assertEqual(post_issues, [])

        # Off-palette colors are detected without an extra option.
        neon_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect width="200" height="100" fill="#FFFFFF"/><rect x="10" y="10" width="80" height="40" fill="#9370DB"/></svg>'
        neon_issues = lint_visuals.lint_svg_text(neon_svg, label="bad.svg")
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
            self.assertEqual(lint_visuals.main([str(out_svg)]), 0)

    def test_waveform_layout_contract_locked_in_tokens(self):
        raw = json.loads(rd.TOKENS_PATH.read_text(encoding="utf-8"))
        wf = raw["waveform_layout"]
        self.assertEqual(wf["frame"], "four-sided-inward-ticks")
        self.assertEqual(wf["label"], "quantity / unit")
        self.assertEqual(wf["legend"], "inside-clear-corner")
        self.assertFalse(wf["single_series_legend"])
        self.assertEqual(wf["wrap"], "explicit-per-plot")
        self.assertEqual(wf["gap_rendering"], "clean-break-no-shading")
        self.assertEqual(wf['time_channels'], 'linked-x-independent-y')
        self.assertEqual(wf['markers'], 'sample-density')
        self.assertEqual(wf['padding'], [.10, .18])
        self.assertEqual(wf['dpi'], 300)
        stroke = wf['width_pt']
        self.assertGreater(stroke['primary'], stroke['secondary'])
        self.assertGreater(stroke['secondary'], stroke['reference'])
        self.assertGreater(stroke['reference'], stroke['axis'])
        self.assertGreater(stroke['axis'], stroke['grid'])
        self.assertGreaterEqual(stroke['primary'], 3*stroke['grid'])

    def test_waveform_role_and_grid_are_scoped(self):
        for index in range(21, 45):
            svg = (rd.TOKENS_PATH.parent / 'figures' / f'{index}.svg').read_text('utf-8')
            self.assertEqual(ET.fromstring(svg).get('data-figure-kind'), 'waveform')
            # A scatter-only trace uses marker fill without a line stroke.
            self.assertTrue(re.search(r'(?:stroke|fill): #0072bd', svg.lower()), index)
            self.assertTrue('stroke: #e5e7eb' in svg.lower(), index)
        grid = rd.load_tokens()[1]['waveform']['grid']
        svg = f'<svg viewBox="0 0 100 100"><rect fill="#FFFFFF"/><path stroke="{grid}"/></svg>'
        self.assertIn('svg-off-palette', {i['rule'] for i in lint_visuals.lint_svg_text(svg)})
        self.assertEqual(lint_visuals.lint_svg_text(svg.replace('<svg ', '<svg data-figure-kind="waveform" ')), [])

    def test_atlas_contains_only_the_48_published_examples(self):
        assets = rd.TOKENS_PATH.parent
        atlas = (assets / 'atlas.html').read_text(encoding='utf-8')
        examples = sorted((assets / 'figures').glob('*.svg'))
        self.assertEqual(len(examples), 48)
        self.assertEqual(atlas.count('<figcaption>'), 48)
        self.assertEqual(atlas.count('<img '), 96)
        self.assertNotIn('<script', atlas)
        blobs = re.findall(r'src="data:image/svg\+xml;base64,([^"]+)"', atlas)
        self.assertEqual(len(blobs), 96)
        self.assertEqual(blobs[:48], blobs[48:])
        for n, path in enumerate(examples, 1):
            svg = path.read_text(encoding='utf-8')
            self.assertEqual(path.name, f'{n:02}.svg')
            self.assertEqual(base64.b64decode(blobs[n-1], validate=True).decode(), svg)
            self.assertIn(f'id="f{n:02}"', atlas)
            issues = lint_visuals.lint_svg_text(svg)
            if n in (7, 8, 9, 46, 47):
                # The static quantitative plates have their own continuous color scales.
                issues = [i for i in issues if i['rule'] != 'svg-off-palette']
            self.assertEqual(issues, [], path.name)

    def test_reference_visual_templates_comply_with_palette(self):
        skill_root = Path(__file__).resolve().parents[1]
        svg_guide = (skill_root / "references" / "visuals" / "svg-precision-guide.md").read_text(encoding="utf-8")
        svgs = re.findall(r"```xml\s*\n(<svg\b.*?</svg>)\s*\n```", svg_guide, re.S)
        self.assertGreaterEqual(len(svgs), 2)
        for idx, svg in enumerate(svgs, 1):
            issues = lint_visuals.lint_svg_text(svg, label=f"svg-guide#{idx}")
            self.assertEqual(issues, [], f"template #{idx}: {issues}")

        mermaid_guide = (skill_root / "references" / "visuals" / "mermaid-patterns.md").read_text(encoding="utf-8")
        m_issues = lint_visuals.lint_markdown_mermaid(mermaid_guide, label="mermaid-patterns.md")
        self.assertEqual(m_issues, [], f"Mermaid patterns failed publication lint: {m_issues}")
        for legacy in ("#1D4ED8", "#0F766E", "#EFF6FF", "#F0FDFA", "#FFFBEB"):
            self.assertNotIn(legacy, mermaid_guide)
            self.assertNotIn(legacy, svg_guide)


if __name__ == "__main__":
    unittest.main()
