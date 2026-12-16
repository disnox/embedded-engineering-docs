"""Data and publication checks also run without the optional plotting backend."""

import importlib.util
import io
import math
from pathlib import Path
import re
import struct
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import lint_visuals as lint
import waveform_style as wf


class WaveformTests(unittest.TestCase):
    def test_window_and_joint_limits(self):
        self.assertEqual(wf.limits([math.nan, -5, 1], [5, math.inf]), (-6, 6.8))
        self.assertEqual(wf.limits([0, 0]), (-.1, .18))
        self.assertEqual(wf.limits([-10, -10]), (-11, -8.2))
        for y in ([], [math.nan], [-math.inf, math.nan]):
            with self.assertRaises(ValueError):
                wf.limits(y)
        self.assertEqual(wf.step_window(12, 47), (0, 100))

    def test_edge_includes_endpoints_stops_at_first_transition(self):
        for y, start, stop in ((range(11), 0, 10), (range(10, -1, -1), 10, 0)):
            self.assertEqual(wf.edge_count([*y, 6, 5], start, stop), 9)
        self.assertEqual(wf.edge_count([1, 1.4, 4.6, 5], 1, 5), 2)
        self.assertEqual(wf.edge_count([0, 10], 0, 10), 0)
        for y in ([], [0, 1, math.nan, 10], [0, 3, 6]):
            with self.assertRaises(ValueError):
                wf.edge_count(y, 0, 10)

    def test_sampling_boundaries(self):
        for edge, window in ((0, 9), (4, 1000), (5, 4), (6.5, 80)):
            with self.assertRaises(ValueError):
                wf.density(edge, window)
        self.assertEqual(wf.density(5, 50), 'marked')
        self.assertEqual(wf.density(9, 100), 'marked')
        self.assertEqual(wf.density(10, 79), 'points')
        self.assertEqual(wf.density(10, 80), 'line')

    def test_role_and_source(self):
        measured = wf.line_options('primary', 'measured')
        model = wf.line_options('primary', 'simulation')
        trial = wf.line_options('primary', 'measured', trial=True)
        self.assertEqual((measured['linestyle'], model['linestyle']), ('-', '--'))
        self.assertEqual(measured['color'], model['color'])
        self.assertEqual((trial['color'], trial['linewidth'], trial['alpha']), (measured['color'], .85, .25))
        self.assertLess(trial['zorder'], measured['zorder'])
        self.assertEqual(wf.line_options('tertiary', 'measured')['linestyle'], '-.')
        self.assertEqual(wf.line_options('secondary', 'measured', overlap=True)['linestyle'], '-.')
        self.assertEqual(wf.line_options('reference', 'reference')['linestyle'], '--')
        for role, source in [('context', 'reference'), ('fourth', 'measured'), ('primary', 'unknown')]:
            with self.assertRaises(ValueError):
                wf.line_options(role, source)

    def test_labels_and_palette(self):
        for label in ('电流 (A)', '电流（A）', '加速度 / m/s^2', '比例 / 1', '时间'):
            with self.assertRaises(ValueError):
                wf.check_label(label)
        for label in ('时间 / ms', '调制比 / 无量纲', '转速 / r/min'):
            wf.check_label(label)
        for title in ('测试' * 11, '温升=5', '电流→峰值', '超调率 2%'):
            with self.assertRaises(ValueError):
                wf.check_title(title)
        for color in ('#EDB120', '#4DBEEE', '#003E80', '#941D24'):
            svg = f'<svg viewBox="0 0 20 20" data-figure-kind="waveform"><rect fill="#FFFFFF"/><path stroke="{color}"/></svg>'
            self.assertIn(('error', 'svg-off-palette'), [(i['severity'], i['rule']) for i in lint.lint_svg_text(svg)])

    def test_gallery_contract(self):
        assets = ROOT / 'assets'
        html = (assets / 'atlas.html').read_text('utf8')
        for n in [6, *range(21, 46)]:
            root = ET.parse(assets / 'figures' / f'{n:02}.svg').getroot()
            wf.check_title(root.findtext('{*}title'))
            self.assertEqual(root.get('data-figure-kind'), 'waveform')
            cm = [float(root.get(k).removesuffix('pt'))*2.54/72 for k in ('width', 'height')]
            self.assertTrue(any(max(abs(a-b) for a,b in zip(cm, size)) < .01 for size in wf.SIZES.values()))
            block = re.search(fr'<article id="f{n:02}">.*?</article>', html)[0]
            self.assertNotIn('<h3>', block)
            if n == 37:
                axes = [g for g in root.iter('{http://www.w3.org/2000/svg}g') if '_axes_' in g.get('id', '')]
                self.assertEqual(len(axes), 2)
                self.assertNotIn('双纵轴', block)


@unittest.skipUnless(importlib.util.find_spec('matplotlib'), 'optional Matplotlib rendering')
class PlotTests(unittest.TestCase):
    def test_red_green_require_different_patterns(self):
        from matplotlib.figure import Figure
        ax = Figure().subplots()
        wf.trace(ax, [0, 1], [2, 1], role='secondary', source='measured', overlap=True)
        with self.assertRaisesRegex(ValueError, '不同线型'):
            wf.trace(ax, [0, 1], [3, 2], role='tertiary', source='measured')
        self.assertEqual(len(ax.lines), 1)

    def test_figure_and_samples(self):
        from matplotlib import rc_context
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        with rc_context(wf.style()):
            fig = Figure(**wf.figure_options())
            FigureCanvasAgg(fig)
            ax = fig.subplots()
            x = range(51)
            line = wf.trace(ax, x, x, source='simulation', label='test', edge=7)
            self.assertEqual((line.get_marker(), line.get_markersize()), ('o', 3))
            self.assertEqual(len(line.get_xdata()), 51)
            self.assertEqual(wf.corner_legend(ax).get_frame().get_linewidth(), .6)
            buf = io.BytesIO()
            wf.export_png(fig, buf)
            self.assertEqual(struct.unpack('!II', buf.getvalue()[16:24]), (1890, 1063))
            line.set_label('rise 5 ms')
            with self.assertRaisesRegex(ValueError, '数值'):
                wf.corner_legend(ax)
            ax.twinx()
            with self.assertRaisesRegex(ValueError, '双纵轴'):
                wf.export_png(fig, buf)

    def test_refuse_obscured_corners(self):
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        fig = Figure(**wf.figure_options('paired'))
        FigureCanvasAgg(fig)
        ax = fig.subplots()
        wf.trace(ax, [0, 1, 1, 0, 0], [0, 0, 1, 1, 0], source='measured', label='trace')
        ax.margins(.03)
        with self.assertRaisesRegex(ValueError, '遮挡'):
            wf.corner_legend(ax)
        self.assertIsNone(ax.get_legend())

    def test_distinct_panels_can_share_time(self):
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        fig = Figure(**wf.figure_options('stacked'))
        FigureCanvasAgg(fig)
        top, bottom = fig.subplots(2, sharex=True)
        wf.trace(top, [0, 1], [1, 2], source='simulation')
        wf.trace(bottom, [0, 1], [1, 0], source='reference', role='reference', stairs=True)
        wf.export_png(fig, io.BytesIO())
