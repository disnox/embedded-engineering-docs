"""Publication curves. Matplotlib is optional until a figure is created."""
from __future__ import annotations

import json
import math
from pathlib import Path
from numbers import Integral
import re
import warnings


_style = json.loads((Path(__file__).resolve().parents[1] / 'assets' / 'publication.json').read_text('utf-8'))
COLORS = _style['waveform']
LAYOUT = _style['waveform_layout']
WIDTH = LAYOUT['width_pt']
SAMPLING = LAYOUT['sampling']
SIZES = LAYOUT['size_cm']
ORDER = {'reference': 2, 'context': 3, 'tertiary': 4, 'secondary': 5, 'primary': 6}


def limits(*channels):
    """Use visible data (including visible references), not axis ticks or hidden tails."""
    low, high = math.inf, -math.inf
    for series in channels:
        for value in series:
            if math.isfinite(value):
                low, high = min(low, float(value)), max(high, float(value))
    if low > high:
        raise ValueError('没有可见的有效样本')
    span = high - low or abs(low) or 1.0
    bottom, top = LAYOUT['padding']
    return low - bottom * span, high + top * span


def edge_count(samples, initial, target):
    """Count original points inside the first 10–90% transition, in either direction.

    Supply one event starting at the command. Never count ringing or interpolated points.
    """
    if not all(map(math.isfinite, (initial, target))) or target == initial:
        raise ValueError('阶跃初值和目标必须有限且不同')
    low, high = (initial + (target-initial)*p for p in (.1, .9))
    direction = 1 if target > initial else -1
    count = 0
    for value in samples:
        if not math.isfinite(value):
            raise ValueError('边沿有缺样，改用表格')
        if direction * (value-low) < 0 and not math.isclose(value, low, rel_tol=1e-14):
            count = 0
            continue
        if math.isclose(value, high, rel_tol=1e-14):
            return count + 1
        if direction * (value-high) > 0:
            return count
        count += 1
    raise ValueError('记录中没有完整边沿')


def density(edge, window):
    if not all(isinstance(n, Integral) and not isinstance(n, bool) for n in (edge, window)) or not 0 <= edge <= window:
        raise ValueError('边沿点数或全窗点数无效')
    if edge < SAMPLING['sparse_edge']:
        raise ValueError('关键边沿不足 5 点，请列原始值表')
    if edge < SAMPLING['dense_edge']:
        return 'marked'
    return 'line' if window >= SAMPLING['dense_window'] else 'points'


def step_window(trigger, settled):
    """Suggested single-step window (12%, 35%, 53%). Do not extrapolate missing samples."""
    if not math.isfinite(settled-trigger) or settled <= trigger:
        raise ValueError('需要有效的阶跃和调节时刻')
    span = (settled-trigger) / .35
    return trigger - .12*span, settled + .53*span


def check_title(title):
    if len(title) > 20 or re.search(r'[=＝→←↔⇒⇐↑↓↗↘%％\n]|->|<-', title):
        raise ValueError('图题仅写对象和工况，结果放入正文或表格')


def check_label(label):
    if not re.fullmatch(r'[^()（）^\n]+ / [^()（）^\n]+', label.strip()) or label.strip().endswith(' / 1'):
        raise ValueError('轴标用“物理量 / 单位”，无量纲需写明')


def style():
    """Matplotlib rcParams for a local plt.rc_context around creation and export."""
    return {
        'font.family': 'sans-serif', 'font.sans-serif': [
            'Source Han Sans CN', 'Source Han Sans SC', 'Noto Sans CJK SC', 'Microsoft YaHei',
            'PingFang SC', 'Hiragino Sans GB', 'STHeiti', 'DejaVu Sans'],
        'font.size': 10, 'font.weight': 'normal', 'text.color': COLORS['text'],
        'axes.labelweight': 'normal', 'axes.titleweight': 'normal', 'axes.titlesize': 11,
        'figure.facecolor': 'white', 'axes.facecolor': 'white', 'axes.unicode_minus': False,
        'axes.labelcolor': COLORS['text'], 'axes.edgecolor': COLORS['axis'],
        'axes.linewidth': WIDTH['axis'], 'axes.axisbelow': True, 'axes.grid': True,
        'axes.spines.top': True, 'axes.spines.bottom': True, 'axes.spines.left': True,
        'axes.spines.right': True, 'xtick.top': True, 'ytick.right': True,
        'xtick.direction': 'in', 'ytick.direction': 'in', 'xtick.color': COLORS['axis'],
        'ytick.color': COLORS['axis'], 'xtick.major.width': WIDTH['axis'],
        'ytick.major.width': WIDTH['axis'], 'axes.formatter.useoffset': False,
        'grid.color': COLORS['grid'], 'grid.linewidth': WIDTH['grid'],
        'grid.linestyle': ':', 'grid.alpha': 1, 'path.simplify': False,
        'lines.scale_dashes': False, 'lines.dashed_pattern': [5, 2.8],
        'lines.dashdot_pattern': [5, 2, 1.2, 2], 'savefig.bbox': None,
        'savefig.transparent': False, 'savefig.facecolor': 'white', 'svg.fonttype': 'path',
    }


def figure_options(layout='single'):
    """Keyword arguments for pyplot.figure, rounded to whole output pixels."""
    dpi = LAYOUT['dpi']
    inches = [round(v/2.54*dpi)/dpi for v in SIZES[layout]]
    return dict(figsize=inches, dpi=dpi, layout='constrained')


def line_options(role, source, *, overlap=False, trial=False):
    if role not in ORDER or source not in ('measured', 'simulation', 'theory', 'reference'):
        raise ValueError('请明确曲线角色和数据来源')
    if (role == 'reference') != (source == 'reference'):
        raise ValueError('给定、阈值和零线用 reference，模型沿用对应方案的颜色')
    ls = '--' if source != 'measured' else '-'
    if role == 'tertiary' or (overlap and role == 'secondary'):
        ls = '-.'
    if trial and role == 'reference':
        raise ValueError('参考线不能用作单拍记录')
    return dict(color=COLORS[role], linestyle=ls, linewidth=WIDTH['trial' if trial else role],
                zorder=2.5 if trial else ORDER[role], alpha=.25 if trial else 1)


def trace(ax, x, y, *, source, role='primary', label=None, edge=None, overlap=False,
          trial=False, stairs=False, points=False):
    """Pass the original visible samples. For a step response, pass the count from edge_count."""
    if len(x) != len(y):
        raise ValueError('横纵坐标长度不一致')
    count = sum(math.isfinite(t) and math.isfinite(v) for t, v in zip(x, y))
    if not count:
        raise ValueError('当前窗口无有效样本')
    mode = density(edge, count) if edge is not None else 'line'
    opts = line_options(role, source, overlap=overlap, trial=trial)
    if points or mode != 'line':
        opts.update(marker='o', markersize=SAMPLING['marker_pt'], markeredgewidth=0,
                    markerfacecolor=opts['color'])
    if points or mode == 'points':
        opts['linestyle'] = 'none'
    if stairs:
        opts['drawstyle'] = 'steps-post'
    if role in ('secondary', 'tertiary') and not points and mode != 'points':
        other = COLORS['tertiary' if role == 'secondary' else 'secondary']
        if any(line.get_visible() and line.get_color() == other and line.get_linestyle() == opts['linestyle']
               for line in ax.lines):
            raise ValueError('红绿同框需要不同线型，请将第三方案分面或取消对照的点划线')
    return ax.plot(x, y, label=label, **opts)[0]


def corner_legend(ax, *, columns=1, fontsize=9):
    """Try all four inside corners. Fail closed if any line or sample would be hidden."""
    handles, labels = ax.get_legend_handles_labels()
    if not labels:
        return
    if len(labels) > 4 or sum(h.get_color() != COLORS['reference'] for h in handles) > 3:
        raise ValueError('图例超过三组数据和一项参照，请拆图')
    if any(re.search(r'[=＝%％\n]|\d+\s*(?:µs|μs|us|ms|s|dB|r/min|mV|mA|°C|V|A|Hz)|\d+\.\d+', s) for s in labels):
        raise ValueError('图例只写对象，数值归正文或表格')
    fig = ax.figure
    for loc in ('lower right', 'upper right', 'lower left', 'upper left'):
        legend = ax.legend(handles, labels, loc=loc, ncols=columns, fontsize=fontsize,
                           fancybox=False, facecolor='white', frameon=True, framealpha=1,
                           edgecolor=COLORS['legend'], handlelength=2.2, borderpad=.25, borderaxespad=.4,
                           columnspacing=.9, handletextpad=.45)
        legend.set_zorder(10)
        legend.set_in_layout(False)
        legend.get_frame().set_linewidth(WIDTH['legend'])
        fig.canvas.draw()
        box = legend.get_window_extent().padded(fig.dpi*2/72)
        if (ax.bbox.contains(*box.min) and ax.bbox.contains(*box.max)
                and not any(line.get_path().transformed(line.get_transform()).intersects_bbox(box, filled=False)
                            or box.count_contains(line.get_transform().transform(line.get_xydata()))
                            for line in ax.lines if line.get_visible())):
            return legend
    legend.remove()
    raise ValueError('四角均遮挡数据，请拆分通道或缩短图例')


def export_png(fig, path):
    """Check fixed physical size, text and axes before publishing. Inspect the PNG too."""
    for i, ax in enumerate(fig.axes):
        for other in fig.axes[:i]:
            same_panel = ax.get_subplotspec() is not None and ax.get_subplotspec() == other.get_subplotspec()
            if (same_panel and ax.get_shared_x_axes().joined(ax, other)) or (
                    ax.get_position().bounds == other.get_position().bounds):
                raise ValueError('禁止双纵轴，请分面')
        check_title(ax.get_title())
        for label in (ax.get_xlabel(), ax.get_ylabel()):
            if label:
                check_label(label)
    size = tuple(round(v*LAYOUT['dpi']) for v in fig.get_size_inches())
    if size not in [tuple(round(v*LAYOUT['dpi']/2.54) for v in dims) for dims in SIZES.values()]:
        raise ValueError('请使用规定的物理画幅')
    with warnings.catch_warnings():
        warnings.filterwarnings('error', message=r'Glyph .* missing from font.*')
        fig.canvas.draw()
        fig.savefig(path, dpi=LAYOUT['dpi'], format='png', bbox_inches=None, facecolor='white')
