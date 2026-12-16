# 波形与瞬态测量

保留原始记录、单位、时基和通道定义。收到截图时可评价版式并引用清晰可辨的标注，重算性能指标需要时序数据。下文算例独立生成，仅说明绘图方法。

## 按任务选图

- 要读峰值时，在曲线上标出极值样本，必要时用短投影线连接时刻或幅值。全程和放大图来自同一记录，见[图 25](../../assets/figures/25.svg)和[图 26](../../assets/figures/26.svg)。样点过密时保留折线，只给关键点加标记。要展示离散采样时用[散点](../../assets/figures/22.svg)或[局部点线图](../../assets/figures/23.svg)。
- 要判断通道先后时，用同一触发时刻和横轴范围。不同量纲独立设纵轴。标出量程、单位和零位，缩放同步的横轴。小量可换算为 mA 或 mV。同比例比较工况时，各工况保持相同纵轴范围。见[数字时序](../../assets/figures/39.svg)和[同尺度比较](../../assets/figures/43.svg)。
- 要判断离限值还有多远时，保留包含限值的全量程视图。若需看微小波动，另加局部图，并明确范围。核对局部图两端、峰值、正负号以及是否发生截断。缺样与跨周期断点见[图 30](../../assets/figures/30.svg)和[图 34](../../assets/figures/34.svg)。

## 曲线与标记

[出版配置](../../assets/publication.json)中 `waveform` 与 `waveform_layout.width_pt` 给出本技能的绘图起点。使用白色背景和四边内向刻度。轴文字清晰，图例不挡数据，网格退到曲线下方。需要读数时用细主网格，特征线足够时可省略网格。

| 对象 | 默认样式 | 核对方式 |
|---|---|---|
| 主响应 | 深蓝 `#003E80`，实线 1.9 pt | 缩至正文宽度后仍能跟踪斜率和极值 |
| 给定或基准 | 深灰 `#303B47`，虚线 1.2 pt | 阶跃给定用阶梯线，交叉处能辨别两条曲线 |
| 关键点或对照 | 深红 `#941D24`，实心点或 1.5 pt 破折线 | 颜色之外再用点形、线型或直接标注区分 |
| 辅助线 | 深灰蓝 `#526473`，约 1 pt | 只延伸到需要读数的位置 |
| 主网格 | `#BBC5CC`，约 0.5 pt | 比坐标框和参考线更细，不能压过数据 |

密集纹波、多相交叠和局部放大要根据最终版面调整线宽。过粗会吞掉纹波间隙。不要通过平滑曲线消除拥挤。先试用局部窗口，或将通道拆成上下两幅。在灰度下检查实线、虚线、点划线以及空心和实心标记。

## MATLAB 算例

在技能根目录运行以下命令。交互绘图使用 MATLAB，其他文档检查仍只需 Python 标准库。

```matlab
addpath('scripts')
[fig, samples, stats] = current_step_demo();
exportgraphics(fig,'current-step.pdf','ContentType','vector','BackgroundColor','white');
```

[阶跃算例](../../scripts/current_step_demo.m)以 20 kHz 采样独立生成的二阶响应、简化 RL 电压需求和示意耦合信号。调制比以直流母线电压除以 √3 为归一化基准，局部纵轴显示 0 至 0.25。q 轴用 mA。三个通道共用横轴，右侧放大图单独设时间窗口。

阶跃从 1 A 升至 5 A，幅度为 4 A。10% 和 90% 对应 1.4 A 与 4.6 A，在相邻样本间线性插值。超调量按峰值超过 5 A 的部分除以 4 A。±2% 带为 4.92 至 5.08 A。末次入带插值约 856 µs，之后持续在带内的首个样本为 900 µs。按项目定义选择口径，注明观察窗口。记录末尾仍超差或缺样时不可断言已稳定。

在已有数据上复用[坐标与线宽设置](../../scripts/waveform_style.m)时，先核对数据来源与列名。以下片段使用上面返回的 `samples`，不修改全局绘图默认值。

```matlab
figure('Color','w'); ax = axes; hold(ax,'on');
[c,w] = waveform_style(ax);
stairs(ax,samples.time_s*1000,samples.command_A,'--','Color',c.reference,'LineWidth',w.reference);
plot(ax,samples.time_s*1000,samples.id_A,'Color',c.primary,'LineWidth',w.primary);
xlabel(ax,'时间 (ms)'); ylabel(ax,'电流 (A)');
```

## MathWorks 官方示例

- [阶跃响应特征](https://www.mathworks.com/help/control/ug/view-system-characteristics-on-response-plots.html)展示峰值标记和横纵投影。
- [脉冲与跃迁测量](https://www.mathworks.com/help/signal/ug/measurement-of-pulse-and-transition-characteristics.html)展示状态电平、参考阈值及其交点。
- [linkaxes](https://www.mathworks.com/help/matlab/ref/linkaxes.html)展示如何仅联动横轴，保留不同的纵轴范围。

以上示例用于核对测量标注和轴组织。具体颜色、线宽和版面由本技能选定。
