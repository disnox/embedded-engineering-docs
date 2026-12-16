# 数据曲线、方案对比与瞬态测量

新画或审阅 MATLAB、Matplotlib 的波形、折线、阶跃响应与方案对比图时执行本规范。它是本技能的出版约定。结构框图沿用[工程图规范](editorial-html-and-svg.md)。用颜色表示连续数值的热力图、偏差图和相位图按[科学数据图](scientific-charts.md)选色标。

先确认来源、采样率、触发定义、单位、时基和缺样。只有截图时保留原图、编号与出处，不从像素补采样。深度润色或校对时保留原图。授权重绘时保留输入和处理记录，明确区分实测、理论、仿真与教学示例。

## 一、按身份锁色

[共用配置](../../assets/publication.json)中的 `waveform` 和 `waveform_layout` 是两端唯一参数源。白底 `#FFFFFF`。同一方案在全文、局部图和不同工况保持同色，先登记角色，再绘制。MATLAB 直接读十六进制值，下表 RGB 为三位小数近似。

| 角色与层次（从底到顶） | 十六进制 | MATLAB RGB | 线宽 / pt | 默认画法 |
|---|---|---|---|---|
| 参考、给定、物理边界 | `#595959` | `[0.350 0.350 0.350]` | 1.0–1.1 | 长虚线，次级竖事件线用 `:` |
| 退景、历史、非焦点 | `#94A3B8` | `[0.580 0.639 0.722]` | 1.0–1.1 | 实测用实线 |
| 第三方案，松针绿 | `#2E7D4F` | `[0.180 0.490 0.310]` | 1.2–1.4 | 三线比较用 `-.` |
| 对照，酒红 | `#A2142F` | `[0.635 0.078 0.184]` | 1.3–1.5 | 实测用实线，大段重合时用 `-.` |
| 主角，蓝 | `#0072BD` | `[0.000 0.447 0.741]` | 1.6–1.8 | 实测用实线，最后画在最上层 |

第四、第五备选依次为赭橙 `#C86D1F` `[0.784 0.427 0.122]`、烟紫 `#6B4C9A` `[0.420 0.298 0.604]`。优先拆子图，每格至多三条策略。禁止使用浅黄 `#EDB120`、浅青 `#4DBEEE`、荧光玫红、亮紫及其他杂色。

按 sRGB 线性化后的相对亮度计算，蓝、酒红、绿对白底的对比度分别约 5.07∶1、7.84∶1、5.05∶1。蓝绿明度接近，酒红较暗。赭橙约 3.71∶1，不能承担要求 5∶1 的主线。冷灰只作退景。灰度下还要能用线型、分面或名称区分对象。

## 二、由数据来源决定线型

1. 实线只画真实实验和采集数据。给定、物理边界、理论、仿真和预测用长虚线 `--`。同一方案的实验和仿真同色，图例写“实测”“仿真”。数字跳变、保持值用 `stairs` 或 `step(..., where='post')`，不要画斜坡。
2. 点划线 `-.` 仅用于大段遮挡或三线中区分红绿。红绿同框必须同时有线型差异。若对照已用点划线，绿色另分面。`:` 只用于主网格与次级竖事件线，高频数据禁用点线。
3. 四边闭框，刻度向内。框、刻度、文字 `#262626`，框和刻度 0.8 pt。主网格 `#E5E7EB`、0.5 pt、点线、不透明，置于所有数据下。参考比边框粗，对照比参考粗，主角最粗。区间或误差带用无边浅灰 `#E5E7EB` 低不透明度填充，图注交代区间定义。
4. 仅在同时展示单拍与多次平均时，单拍与均值同色，单拍在底层用 0.85 pt、`alpha=0.25`，实测均值用顶层不透明粗实线。纯教学或手机阅读优先只画均值，在图注写平均次数。滑动平均与多次重复实验分开说明。
5. 三条及以上只有一两条焦点时，其余历史记录退到冷灰。多通道分行并对齐触发时刻，禁止双 Y 轴。见[电源与负载](../../assets/figures/37.svg)、[三相电流](../../assets/figures/32.svg)和[温度对比](../../assets/figures/43.svg)。

## 三、先数点，再决定能否连线

单个模拟量边沿从触发后第一次有效跃迁开始，按初值加阶跃幅度的 10% 和 90% 定阈值，含端点。按原始采样时间数点，排除插值点、重采样点及振铃反复穿越的点。全窗取该通道可见的有效样本数。模拟量缺样跨过关键阈值时无法确认边沿，回到原始记录或改表。

| 关键边沿点数 | 全窗点数 | 表达方式 |
|---|---|---|
| ≥10 | ≥80 | 连续折线，保持来源线型，不加圆点 |
| 5–9 | 任意有效窗口 | 原样本间连线，加同色 3 pt 实心小圆点，图注注明采样率 |
| <5 | 任意 | 舍弃该响应曲线，列原始值表或重新采集 |
| ≥10 | <80 | 本技能保守采用原始散点或表格，图注注明采样率 |

给定序列和数字时序按实际跳变画阶梯，无需套用模拟上升沿判据。离散采样教学可直接展示原始样点。仿真只计模型输出的原始点，不标为实采。严禁插点伪造平滑。阈值时间可根据相邻样本插值估算，另报首个满足条件的真实样本时刻。缺值保留 `NaN` 断线，整行丢失按时间戳断开全部相关通道，见[图 30](../../assets/figures/30.svg)。

## 四、按有效数据定轴，精确指标移到图外

- 对每个视窗，取所有可见曲线、参考和误差带的有限极值 `lo, hi`。用原始跨度 `s = hi - lo` 算纵轴 `[lo - 0.10s, hi + 0.18s]`。常值取绝对值作跨度，全零时取 1，全空则停止出图。严禁写死 `ylim` 裁切数据。同比分面共用全组极值，平面轨迹两轴等比例。
- 单阶跃全景中，跳变前占 10%–15%，暂态占 25%–45%，稳态占 45%–60%。可先用 12%、35%、53% 试排。原记录不够时说明缺少哪个区段，不外推。多事件概览保留全过程，另截取同源局部图，见[图 25](../../assets/figures/25.svg)和[图 26](../../assets/figures/26.svg)。毫秒级时间换算为 ms，消除轴角的 ×10⁻³。
- 中文标题不超过 20 字，只写对象和工况，例如“电流环阶跃响应”。禁等号、箭头和结果数值。轴标用“时间 / ms”“转速 / r/min”“调制比 / 无量纲”，禁括号单位和 `^`。不在图框内写长说明、彩色标注框或成串数字。峰值、时刻、超调、误差及计算条件放在图外正文、图注或表格。
- 图例在框内空白四角，直角白底，`#D1D5DB` 边框 0.6 pt。至多三种策略，含参考至多四项。中文短名称保持主语一致，不在名称后附具体指标。单对象可省略图例。四角均遮线时缩短名称或拆图，不能让图例盖住数据。

## 五、导出与校样

| 画幅 | 单图 `single` | 上下双图 `stacked` | 左右双图 `paired` | 四联 `quad` |
|---|---|---|---|---|
| 宽 × 高 / cm | 16 × 9 | 16 × 13.5 | 22 × 9 | 22 × 13.5 |

在技能根目录运行 [MATLAB 阶跃算例](../../scripts/current_step_demo.m)。[坐标样式](../../scripts/waveform_style.m)对指定坐标轴设置 `box on`、`TickDir='in'`、`GridAlpha=1.0`、`TitleFontWeight='normal'`。优先用思源黑体、微软雅黑或苹方。用 [waveform_limits](../../scripts/waveform_limits.m) 计算可见量程，用 [waveform_marker](../../scripts/waveform_marker.m) 判断是否标点。[导出函数](../../scripts/export_waveform.m)设置 `PaperSize`，按 `print(...,'-dpng','-r300')` 输出。

```matlab
addpath('scripts')
[fig, samples, stats] = current_step_demo();
export_waveform(fig,'current-step.png','quad');
writetable(samples,'current-step.csv');
writetable(struct2table(stats),'current-step-metrics.csv');
```

配套图注可写“电流环独立仿真，采样率 20 kHz，全窗 51 点，上升沿含 7 个原始样本。峰值局部图取同源 0.50 至 1.45 ms 数据。”阶跃从 1 A 升至 5 A，10% 和 90% 为 1.4 A 与 4.6 A。超调和 ±2% 带均按阶跃幅度 4 A 计算。末次入带插值约 856 µs，此后持续在带内的首个样本是 900 µs。记录末端超差或缺样时，不可断言已稳定。

[Matplotlib 模板](../../scripts/waveform_style.py)只在绘图时需要 Matplotlib。下例读取上面的仿真 CSV，用同一组样本绘制单图。字体回退保证 `PingFang SC`、`Hiragino Sans GB`、`STHeiti` 在 `DejaVu Sans` 之前。常规字重、`axes.unicode_minus=False` 只在样式上下文中生效。

```python
import csv
import matplotlib.pyplot as plt
from scripts import waveform_style as wf

with open('current-step.csv', encoding='utf-8-sig', newline='') as stream:
    rows = list(csv.DictReader(stream))
t = [1000 * float(r['time_s']) for r in rows]
y = [float(r['id_A']) for r in rows]
ref = [float(r['command_A']) for r in rows]
n = wf.edge_count([v for x, v in zip(t, y) if x >= 0], ref[0], ref[-1])
with plt.rc_context(wf.style()):
    fig = plt.figure(**wf.figure_options('single'))
    ax = fig.subplots()
    wf.trace(ax, t, y, source='simulation', label='仿真', edge=n)
    wf.trace(ax, t, ref, source='reference', role='reference', label='给定', stairs=True)
    ax.set(title='电流环阶跃响应', xlabel='时间 / ms', ylabel='电流 / A', ylim=wf.limits(y, ref))
    ax.margins(x=0.01)
    wf.corner_legend(ax, columns=2)
    wf.export_png(fig, 'current-step-python.png')
    plt.close(fig)
```

交付前按最终尺寸以 **300 DPI 导出并逐张打开 PNG**。检查框线、单位、缺字、图例项数、图例内数值、曲线遮挡、断点和裁切。切换灰度和色觉模拟复核各组身份。发现问题后重排并重看，不用自动校验替代目检。需要 SVG 时同时保留矢量图，根元素写 `data-figure-kind="waveform"`，运行 `scripts/lint_visuals.py` 核对色板。

测量定义可查 MathWorks 的[阶跃响应特征](https://www.mathworks.com/help/control/ug/view-system-characteristics-on-response-plots.html)、[脉冲跃迁](https://www.mathworks.com/help/signal/ug/measurement-of-pulse-and-transition-characteristics.html)和[横轴联动](https://www.mathworks.com/help/matlab/ref/linkaxes.html)。颜色、点数、画幅按上述项目约定执行。
