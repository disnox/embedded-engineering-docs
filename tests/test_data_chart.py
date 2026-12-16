"""End-to-end checks for data encoding, comparison groups and legacy visuals."""
import contextlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import data_chart as dc
import lint_visuals as lint


def texts(svg):
    return [n.text for n in ET.fromstring(svg).findall('{*}text')]


class ChartTests(unittest.TestCase):
    def setUp(self):
        self.sample = ROOT / 'assets' / 'data_charts.json'
        self.specs = dc.load_json(self.sample.read_text(encoding='utf-8'))
        self.groups, self.magnitude, self.delta, self.phase = self.specs

    def test_reproducible_publication_charts(self):
        for spec in self.specs:
            svg = dc.render_svg(spec)
            self.assertEqual(svg, dc.render_svg(dict(reversed(list(spec.items())))))
            self.assertEqual(json.loads(ET.fromstring(svg).findtext(dc.METADATA)), spec)
            self.assertEqual(lint.lint_svg_text(svg), [])
        html = dc.render_html(self.specs)
        self.assertIn('灰度预览', html)
        self.assertIn('绿色盲模拟', html)
        self.assertNotIn('<script', html)
        self.assertEqual(lint.lint_html_text(html), [])

    def test_categorical_focus_and_equal_groups(self):
        svg = dc.render_svg(self.groups)
        self.assertEqual(svg.count('fill="#94A3B8"'), 2)
        self.assertIn('平均绝对误差 / r/min', svg)
        self.assertNotIn('42', texts(svg))
        self.assertIn('<td>42</td>', dc.render_html([self.groups]))
        self.assertIn('stroke-width="0.8pt"', svg)
        with self.assertRaisesRegex(ValueError, '单位'):
            dc.render_svg(dict(self.groups, unit='(r/min)'))
        with self.assertRaisesRegex(ValueError, '分面'):
            dc.render_svg(dict(self.groups, rows=[*self.groups['rows'], '再版'], values=[*self.groups['values'], 43]))
        self.assertIn('候选版', texts(svg))
        del self.groups['focus']
        for color in dc.PALETTES['categorical']['colors'][:3]:
            self.assertIn(color, dc.render_svg(self.groups))
        self.assertEqual(dc.render_svg(self.groups).count('fill="#94A3B8"'), 0)
        for kwargs in ({'focus': '未登记'}, {'domain': [1, 100]}, {'rows': list('abcdefghi'), 'values': [9]*9}):
            with self.assertRaises(ValueError):
                dc.render_svg(dict(self.groups, **kwargs))

    def test_gray_order_and_cyclic_wrap(self):
        light = [dc.luminance(dc.ramp('sequential', i/100)) for i in range(101)]
        self.assertTrue(all(a < b for a, b in zip(light, light[1:])))
        self.assertLess(light[66], light[100])
        for count in (255, 360, 1000):
            quantized = [dc.luminance(dc.ramp('sequential', i/count)) for i in range(count+1)]
            self.assertEqual(quantized, sorted(quantized))
        self.assertEqual(dc.ramp('cyclic', 0), dc.ramp('cyclic', 1))
        self.assertEqual(dc.ramp('diverging', .5), '#F7F7F7')
        for edge in ('0', '359', '360'):
            self.assertIn(edge, texts(dc.render_svg(self.phase)))
        self.assertNotIn('缺测', texts(dc.render_svg(self.phase)))

    def test_direction_tolerance_and_missing_are_independent(self):
        self.delta['values'][0] = [-51, -50, None, 0, 50, 51]
        svg = dc.render_svg(self.delta)
        for s in ('-51 !', '-50', '缺测', '0', '+50', '+51 !'):
            self.assertIn(s, texts(svg))
        self.assertIn('l20 -43', svg)
        del self.delta['limits']
        self.assertNotIn('!', dc.render_svg(self.delta))
        self.assertIn('+51', texts(dc.render_svg(self.delta)))

    def test_nonzero_center_and_radians(self):
        self.delta.update(domain=[-100, 200], center=50)
        self.assertIn('中心 50', dc.render_svg(self.delta))
        self.phase.update(domain=[-math.pi, math.pi], unit='rad', period=math.tau,
                          values=[[math.pi]*6, [-math.pi]*6])
        self.assertIn('首尾同相', dc.render_svg(self.phase))

    def test_invalid_scale_and_missing_provenance(self):
        for changes in ({'center': None}, {'center': 1}, {'domain': [-50, 100]}, {'limits': [4, 4]},
                        {'limits': [True, 20]}, {'domain': [0, float('inf')]}, {'source': ''},
                        {'title': 'a\nb'}, {'metric': ' '}, {'unit': None}, {'compare': []},
                        {'rows': ['a', 'a']}, {'columns': ['z']}, {'values': [[], []]},
                        {'palette': 'jet'}, {'norm': 'log'}, {'kind': []}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                dc.render_svg(dict(self.delta, **changes))
        for period in (None, -360, 180, 720):
            with self.assertRaises(ValueError):
                dc.render_svg(dict(self.phase, period=period))
        with self.assertRaises(ValueError):
            dc.render_svg(dict(self.phase, unit='rad'))
        with self.assertRaises(ValueError):
            dc.load_json('{"source":"a","source":"b"}')

    def test_no_clipping_or_silent_coercion(self):
        for x in (101, -101, '17', True, float('nan'), float('-inf'), [], {}, 10**500):
            self.delta['values'][0][1] = x
            with self.assertRaisesRegex(ValueError, '第 1 行第 2 列'):
                dc.render_svg(self.delta)

    def test_text_is_literal(self):
        special = '原型 <script>速度</script> & 频率 > 1'
        svg = dc.render_svg(dict(self.delta, title=special))
        self.assertNotIn('<script>', svg)
        self.assertIn(special, texts(svg))
        self.assertEqual(lint.lint_svg_text(svg), [])

    def test_detect_tampering_even_with_valid_theme_colors(self):
        svg = dc.render_svg(self.delta)
        for before, after in [('>缺测<', '>0<'), ('>-66 !<', '>+66<'), ('#053061', '#15556B'),
                              ('"center":0', '"center":3'), ('"values":', '"bogus":'),
                              ('data-engineering-chart="v2"', ''), ('</svg>', '<rect width="600" height="300"/></svg>')]:
            self.assertIn(before, svg)
            broken = svg.replace(before, after, 1)
            self.assertIn('data-chart-invalid', {i['rule'] for i in lint.lint_svg_text(broken)})

    def test_unmanaged_graphics_keep_their_original_rules(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><metadata>{"domain":1}</metadata><rect fill="#440154"/></svg>'
        rules = {i['rule'] for i in lint.lint_svg_text(svg)}
        self.assertIn('svg-off-palette', rules)
        self.assertNotIn('data-chart-invalid', rules)
        forged = svg.replace('<svg ', '<svg data-engineering-chart="v2" ')
        self.assertTrue({'svg-off-palette', 'data-chart-invalid'} <= {i['rule'] for i in lint.lint_svg_text(forged)})

    def test_shared_scale_and_unrelated_panels(self):
        self.delta['compare'] = 'D'
        for edits in ({'unit': 'Hz'}, {'domain': [-200, 200]}, {'metric': '速度变化'}, {'limits': [-30, 30]}):
            other = dict(self.delta, **edits)
            with self.assertRaisesRegex(ValueError, '同组'):
                dc.render_html([self.delta, other])
            both = dc.render_svg(self.delta) + dc.render_svg(other)
            self.assertIn('同组', lint.lint_html_text(both)[0]['message'])
            self.assertEqual(lint.lint_html_text(dc.render_html([self.delta, dict(other, compare='E')])), [])
        self.groups['compare'] = '版本'
        with self.assertRaisesRegex(ValueError, 'focus'):
            dc.render_html([self.groups, dict(self.groups, focus='历史版')])
        self.assertEqual(lint.lint_html_text(dc.render_html([self.delta, dict(self.delta, title='不同工况')])), [])

    def test_whole_output_replay_finds_missing_panel_and_source_drift(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            output = Path(tmp) / 'report.html'
            args = [str(self.sample), '--check', str(output)]
            self.assertEqual(dc.main([str(self.sample), '--out', str(output)]), 0)
            self.assertEqual(dc.main(args), 0)
            for changed in (self.specs[1:], [dict(self.groups, values=[1, 2, 3]), *self.specs[1:]]):
                output.write_text(dc.render_html(changed), encoding='utf-8')
                previous = output.read_bytes()
                self.assertEqual(dc.main(args), 1)
                self.assertEqual(output.read_bytes(), previous)

    def test_batch_and_bad_input_do_not_overwrite(self):
        with tempfile.TemporaryDirectory(prefix='热图 ') as tmp, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            root = Path(tmp)
            source = root / '示例.json'
            paths = []
            for n in (100, 200):
                target = root / f'{n}.svg'
                source.write_text(json.dumps(dict(self.delta, compare='差值', domain=[-n,n])), encoding='utf-8-sig')
                self.assertEqual(dc.main([str(source), '--out', str(target)]), 0)
                self.assertEqual(lint.main([str(target)]), 0)
                paths.append(str(target))
            self.assertEqual(lint.main(['--json', *paths]), 1)
            before = target.read_bytes()
            self.assertEqual(dc.main([str(self.sample), '--out', str(target)]), 1)
            self.assertEqual(target.read_bytes(), before)
            self.assertEqual(dc.main([str(source), '--out', str(source)]), 1)
            page = str(root / '稿件.html')
            self.assertEqual(dc.main([str(self.sample), '--out', page]), 0)
            self.assertEqual(lint.main([page]), 0)


if __name__ == '__main__':
    unittest.main()
