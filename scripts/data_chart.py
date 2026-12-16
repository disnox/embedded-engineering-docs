#!/usr/bin/env python3
"""Render small, auditable engineering comparison charts using only the standard library."""
from __future__ import annotations

import argparse
from html import escape
import json
import math
from pathlib import Path
import sys
import unicodedata
import xml.etree.ElementTree as ET

if __package__:
    from .waveform_style import COLORS, WIDTH, check_label, check_title
else:
    from waveform_style import COLORS, WIDTH, check_label, check_title

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
PALETTES = json.loads((ASSETS / 'data_palettes.json').read_text(encoding='utf-8'))
MARKER = 'data-engineering-chart'
VERSION = 'v2'
METADATA = '{http://www.w3.org/2000/svg}metadata'
STYLE = json.loads((ASSETS / 'publication.json').read_text(encoding='utf-8'))
INK, MUTED = STYLE['ink'], STYLE['ink_sub']
PALETTES['categorical']['colors'] = [COLORS[k] for k in PALETTES['categorical']['roles']]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_keys(items):
    obj = {}
    for key, value in items:
        require(key not in obj, f'重复字段 {key}')
        obj[key] = value
    return obj


def load_json(text):
    return json.loads(text, object_pairs_hook=unique_keys)


def number(x):
    return type(x) in (int, float) and abs(x) <= sys.float_info.max and math.isfinite(x)


def interval(pair, name):
    require(isinstance(pair, list) and len(pair) == 2 and all(map(number, pair))
            and pair[0] < pair[1] and number(pair[1] - pair[0]), f'{name} 需要两个有限且递增的端点')
    return pair


def valid_label(value):
    return (isinstance(value, str) and value.strip() == value and bool(value)
            and all(c.isprintable() and ord(c) not in (0xfffe, 0xffff) for c in value))


def labels(values, name):
    require(isinstance(values, list) and values and all(map(valid_label, values))
            and len(values) == len(set(values)), f'{name} 需要不重复的非空标签')


def validate(spec):
    require(isinstance(spec, dict), '每幅图需要一个 JSON 对象')
    kind = spec.get('kind')
    require(isinstance(kind, str) and kind in PALETTES, 'kind 应为 categorical、sequential、diverging 或 cyclic')
    allowed = {'title', 'metric', 'source', 'unit', 'domain', 'kind', 'rows', 'values', 'compare', 'palette'}
    allowed.update({'categorical': {'focus'}, 'sequential': {'columns', 'limits'},
                    'diverging': {'columns', 'limits', 'center'}, 'cyclic': {'columns', 'period'}}[kind])
    require(not set(spec) - allowed, f'本图不支持字段 {sorted(set(spec) - allowed)}')
    for key in ('title', 'metric', 'source', 'unit', 'compare'):
        if key != 'compare' or key in spec:
            require(valid_label(spec.get(key)), f'{key} 需要单行非空文字')
    palette = PALETTES[kind]
    require(spec.get('palette', palette['name']) == palette['name'], f"{kind} 使用 {palette['name']}")
    lo, hi = interval(spec.get('domain'), 'domain')
    rows, data = spec.get('rows'), spec.get('values')
    labels(rows, 'rows')
    require(isinstance(data, list) and len(data) == len(rows), '行数与 values 不匹配')
    if kind == 'categorical':
        check_title(spec['title'])
        require(lo == 0, '分组横条以 0 为起点')
        require(len(rows) <= len(palette['colors']), '单格最多三组方案，请按同一横轴范围分面')
        require('focus' not in spec or spec['focus'] in rows, 'focus 必须对应一个组名')
        data = [[x] for x in data]
    else:
        labels(spec.get('columns'), 'columns')
        require(all(isinstance(r, list) and len(r) == len(spec['columns']) for r in data), '列数与 values 不匹配')
    if kind == 'diverging':
        center = spec.get('center')
        require(number(center) and lo < center < hi and math.isclose(center - lo, hi - center), 'domain 应关于 center 对称')
    if kind == 'cyclic':
        period = spec.get('period')
        require(number(period) and period > 0 and math.isclose(hi - lo, period), 'domain 应覆盖一个 period')
        standard = {'°': 360, 'deg': 360, 'rad': math.tau}.get(spec['unit'])
        require(standard is None or math.isclose(period, standard), '周期与角度单位不符')
    if 'limits' in spec:
        interval(spec['limits'], 'limits')
    for i, row in enumerate(data):
        for j, x in enumerate(row):
            require(x is None or (number(x) and lo <= x <= hi), f'第 {i+1} 行第 {j+1} 列非有限数或超出 domain，不能裁剪')


def record_scale(spec, scales):
    """Only explicitly linked panels share a scale. Panel names and readings may differ."""
    group = spec.get('compare')
    if group:
        fields = ['kind', 'metric', 'unit', 'domain', 'limits', 'center', 'period']
        if spec['kind'] == 'categorical':
            fields.extend(['rows', 'focus'])
        signature = {k: spec.get(k) for k in fields}
        previous = scales.setdefault(group, signature)
        mismatches = sorted(k for k in previous.keys() | signature.keys() if previous.get(k) != signature.get(k))
        require(not mismatches, f"同组 {group} 的 {', '.join(mismatches)} 不一致")


def rgb(value):
    return tuple(int(value[i:i+2], 16) for i in (1, 3, 5))


def ramp(kind, fraction):
    colors = PALETTES[kind]['colors']
    # Use the same 101 monotone steps for cells and the printed scale. Arbitrary
    # 8-bit RGB rounding can otherwise introduce small local reversals.
    if kind == 'sequential':
        fraction = round(fraction * 100) / 100
    pos = fraction * (len(colors) - 1)
    i = min(int(pos), len(colors) - 2)
    pairs = zip(rgb(colors[i]), rgb(colors[i+1]))
    return '#' + ''.join(f'{round(a + (b-a)*(pos-i)):02X}' for a, b in pairs)


def luminance(color):
    def linear(v):
        v /= 255
        return v / 12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
    return sum(a * linear(v) for a, v in zip((.2126, .7152, .0722), rgb(color)))


def fmt(x):
    return str(x) if x else '0'


def width(text, size=15):
    return math.ceil(sum(1 if unicodedata.east_asian_width(c) in 'WFA' else .76 for c in text) * size)


def render_svg(spec):
    validate(spec)
    kind = spec['kind']
    bars = kind == 'categorical'
    lo, hi = spec['domain']
    cols = spec.get('columns', [])
    rows = spec['rows']
    data = [[v] for v in spec['values']] if bars else spec['values']
    palette = PALETTES[kind]
    limits = spec.get('limits')

    def reading(x):
        if x is None:
            return '缺测'
        sign = '+' if kind == 'diverging' and x > 0 else ''
        flag = ' !' if limits and not limits[0] <= x <= limits[1] else ''
        return sign + fmt(x) + flag

    title = spec['title']
    subtitle = f"{spec['metric']} ({spec['unit']})   /   {palette['name']}"
    if bars:
        unit = '无量纲' if spec['unit'] == '1' else spec['unit']
        subtitle = f"{spec['metric']} / {unit}"
        check_label(subtitle)
    if kind == 'sequential':
        subtitle += '    低值深，高值亮'
    note = '来源  ' + spec['source']
    if limits:
        subtitle += f"    ! 超出 [{fmt(limits[0])}, {fmt(limits[1])}] {spec['unit']}"
    if kind == 'cyclic':
        subtitle += '    首尾同相'
    if kind == 'diverging':
        subtitle += f"    中心 {fmt(spec['center'])}，蓝低红高"
    left = max(width(t) for t in rows) + 48
    size = max([width('缺测')] + [width(reading(v)) for row in data for v in row])
    cell = max([size+28, 88] + [width(c)+24 for c in cols])
    right = size+36 if bars else 24
    scale_labels = [fmt(lo), fmt(hi)]
    if kind == 'diverging':
        scale_labels.insert(1, fmt(spec['center']))
    area = max(480, sum(map(width, scale_labels))*2, cell*len(cols),
               48 + max(width(title, 21), width(subtitle), width(note)) - left - right)
    w = left + area + right
    top = 92 if bars else 122
    bottom = top + 46*len(rows)
    h = bottom + 103
    root = ET.Element('svg', {'xmlns': 'http://www.w3.org/2000/svg', 'viewBox': f'0 0 {w} {h}',
                             'role': 'img', 'aria-label': title, MARKER: VERSION,
                             'font-family': 'Microsoft YaHei, PingFang SC, sans-serif'})
    ET.SubElement(root, 'title').text = title
    ET.SubElement(root, 'metadata', {MARKER: VERSION}).text = json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

    def rect(x, y, dx, dy, fill):
        ET.SubElement(root, 'rect', dict(x=str(x), y=str(y), width=str(dx), height=str(dy), fill=fill))

    def text(x, y, label, color=INK, anchor='start', font=15, weight=400):
        if bars:
            color, weight = COLORS['text'], 400
        ET.SubElement(root, 'text', {'x': str(x), 'y': str(y), 'fill': color, 'text-anchor': anchor,
                                     'font-size': str(font), 'font-weight': str(weight)}).text = label

    rect(0, 0, w, h, '#FFFFFF')
    text(24, 43, title, font=21, weight=700)
    text(24, 70, subtitle, MUTED, font=14)
    if bars:
        # The scale and ticks stay behind every group, including missing values.
        for k in (1, 2, 3):
            x = left + k*area/4
            ET.SubElement(root, 'path', {'d': f'M{x} {top} V{bottom}', 'stroke': COLORS['grid'],
                                         'stroke-width': f"{WIDTH['grid']}pt", 'stroke-dasharray': '1 3'})
            tick = hi * (k/4)
            text(x, bottom+39, fmt(int(tick) if tick.is_integer() else tick), anchor='middle', font=14)
    step = area / max(1, len(cols))
    for j, label in enumerate(cols):
        text(left + (j+.5)*step, top-12, label, MUTED, 'middle', 14)
    for i, (label, values) in enumerate(zip(rows, data)):
        y = top + 46*i
        text(left-16, y+26, label, INK, 'end', weight=700 if spec.get('focus') == label else 400)
        for j, value in enumerate(values):
            x = left + j*step
            if value is None:
                rect(x, y, step-2, 43, '#FFFFFF' if bars else '#F1F4F5')
                for k in range(0, int(step)-23, 10):
                    ET.SubElement(root, 'path', {'d': f'M{x+k} {y+43} l20 -43', 'fill': 'none', 'stroke': COLORS['grid'] if bars else '#CBD5D8'})
                text(x+step/2, y+26, '缺测', INK, 'middle', weight=700)
                continue
            frac = (value-lo)/(hi-lo)
            if bars:
                if 'focus' in spec:
                    fill = COLORS['primary'] if label == spec['focus'] else COLORS['context']
                else:
                    fill = palette['colors'][i]
                rect(x, y+10, area*frac, 22, fill)
            else:
                fill = ramp(kind, frac)
                rect(x, y, step-2, 43, fill)
                text(x+step/2, y+26, reading(value), '#000000' if luminance(fill) > .179 else '#FFFFFF', 'middle', weight=600)
    if bars:
        frame = {'fill': 'none', 'stroke': COLORS['axis'], 'stroke-width': f"{WIDTH['axis']}pt"}
        ET.SubElement(root, 'rect', dict(frame, x=str(left), y=str(top), width=str(area), height=str(bottom-top)))
        for k in (1, 2, 3):
            x = left + k*area/4
            ET.SubElement(root, 'path', dict(frame, d=f'M{x} {top} v5 M{x} {bottom} v-5'))
    else:
        for k in range(101):
            rect(left+round(k*area/101), bottom+6, round((k+1)*area/101)-round(k*area/101), 10, ramp(kind, k/100))
    text(left, bottom+39, scale_labels[0], MUTED, font=14)
    text(left+area, bottom+39, scale_labels[-1], MUTED, 'end', 14)
    if len(scale_labels) == 3:
        text(left+area/2, bottom+39, scale_labels[1], MUTED, 'middle', 14)
    rect(24, bottom+54, w-48, 1, COLORS['grid'] if bars else '#CBD5D8')
    text(24, bottom+80, note, MUTED, font=14)
    return ET.tostring(root, encoding='unicode')


def verify(root, scales):
    require(root.get(MARKER) == VERSION, '未知数据图版本')
    spec = load_json(root.findtext(METADATA) or '{}')
    expected = ET.fromstring(render_svg(spec))
    require(ET.tostring(root) == ET.tostring(expected), '图形或文字与嵌入数据不符，请从原始输入重新生成')
    record_scale(spec, scales)


def render_html(specs):
    require(isinstance(specs, list) and specs, '需要至少一幅图')
    panels, scales = [], {}
    for spec in specs:
        svg = render_svg(spec)
        record_scale(spec, scales)
        panel_width = int(ET.fromstring(svg).get('viewBox').split()[2])
        table = ''
        if spec['kind'] == 'categorical':
            unit = '无量纲' if spec['unit'] == '1' else escape(spec['unit'])
            rows = ''.join(f'<tr><th scope="row">{escape(label)}</th><td>{value if value is not None else "缺测"}</td></tr>'
                           for label, value in zip(spec['rows'], spec['values']))
            table = (f'<table><thead><tr><th>方案</th><th>{escape(spec["metric"])} / {unit}</th></tr></thead>'
                     f'<tbody>{rows}</tbody></table>')
        panels.append(f'<figure><div style="min-width:{math.ceil(panel_width * .9)}px">{svg}</div>{table}</figure>')
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>工程数据图</title>
<style>body{margin:0;color:#17222a;font:16px/1.6 "Microsoft YaHei",sans-serif}
main{max-width:900px;margin:auto;padding:20px 12px}h1{font-size:22px;color:#15556b}
figure{margin:22px 0;overflow-x:auto;break-inside:avoid}figure svg{display:block;width:100%}label{margin-right:12px}
table{width:100%;border-collapse:collapse;color:#262626}th,td{font-weight:400;text-align:right;border-bottom:1px solid #e5e7eb;padding:4px 12px}th:first-child{text-align:left}
#gray:checked~figure{filter:grayscale(1)}#deutan:checked~figure{filter:url(#green-weak)}
@media print{label,input{display:none}figure>div{min-width:0!important}figure{overflow:visible}}</style>
<main><h1>工程数据图</h1>
<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" viewBox="0 0 1 1" aria-hidden="true">
<defs><filter id="green-weak" color-interpolation-filters="linearRGB">
<feColorMatrix type="matrix" values="0.367322 0.860646 -0.227968 0 0 0.280085 0.672501 0.047413 0 0 -0.011820 0.042940 0.968881 0 0 0 0 0 1 0"/>
</filter></defs><rect width="1" height="1" fill="#FFFFFF"/></svg>
<input type="radio" name="mode" id="full" checked><label for="full">原色</label>
<input type="radio" name="mode" id="gray"><label for="gray">灰度预览</label>
<input type="radio" name="mode" id="deutan"><label for="deutan">绿色盲模拟</label>
''' + '\n'.join(panels) + '\n</main></html>'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--out', type=Path, help='生成 SVG 或 HTML')
    mode.add_argument('--check', type=Path, help='只读核对由同一份 JSON 生成的完整输出')
    args = parser.parse_args(argv)
    try:
        target = args.check or args.out
        require(not target.exists() or not target.samefile(args.spec), '请勿覆盖输入')
        item = load_json(args.spec.read_text(encoding='utf-8-sig'))
        suffix = target.suffix.lower()
        require(suffix in ('.html', '.svg'), '输出扩展名应为 .svg 或 .html')
        result = render_svg(item) if suffix == '.svg' else render_html(item if isinstance(item, list) else [item])
        if args.check:
            require(target.read_text(encoding='utf-8-sig').rstrip('\n') == result,
                    '成品与源 JSON 重绘结果不同，请复核图表、数据、色标和样式')
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(result + '\n', encoding='utf-8', newline='\n')
    except (OSError, ValueError, RecursionError) as exc:
        print(f'数据图生成失败，{exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
