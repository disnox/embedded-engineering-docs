# 嵌入式工程文档 Skill

用中文撰写、改写、校对和审阅嵌入式工程文档。它把芯片手册、源码、接口定义和实验记录整理成工程师能直接使用的规格、指南与报告，同时保留原有的数值、限制条件和证据出处。

例如，给它一份电机控制算法草稿和离线仿真记录，可以要求它重排推导、画出控制闭环，并列出还需上板测量的指标。给它一份驱动接入指南，也可以只做校对，保留寄存器名、初始化顺序和日志原文。

## 使用

收到五个 Skill 的联合复测结果时，按[多轮复测报告](references/trial-report.md)核对数据并生成可追溯的 Markdown 报告。

要使用当前主分支，下载 [main 源码包](https://github.com/disnox/embedded-engineering-docs/archive/refs/heads/main.zip)，解压后将顶层文件夹改名为 `embedded-engineering-docs`，放入所用工具的技能目录。入口为 [SKILL.md](SKILL.md)。需要固定版本时可选 [Releases](https://github.com/disnox/embedded-engineering-docs/releases)。

撰写新文档时，技能会在初稿完成后做一轮深度润色，保留章节、公式、数据、图表和证据状态，默认只交付终稿。已有稿件可以用“深度润色，保留结构和推导”启动同样的文字整理。

调用时给出原始资料、目标读者和希望得到的文档。下面是一条驱动指南的改写请求。

> 用 embedded-engineering-docs 把这份 UART 驱动草稿改成新同事能照做的接入指南。保留接口名和原始日志，把缓冲区所有权和超时恢复写清楚，交付 Markdown。

覆盖设计规格、集成教程、测试验证、技术参考和应用分析五个家族，共 12 类文档。仓库文档可使用 Markdown、Mermaid 和独立 SVG，单文件评审稿可使用带内联 SVG 的静态 HTML。测试报告和故障分析可引用上游实验编号、固件版本、指标和真实波形。

## 浏览工程图和模拟波形

打开 [48 张 SVG 与逐图说明](assets/figures/README.md)，或下载[离线工程图册](assets/atlas.html)后用浏览器查看。图册支持按图号跳转、放大、灰度预览及打印，附八份参考资料的具体图号。图 21 至 44 使用模拟波形，全部定量示例均不代表实板结果。

所有新图使用同一套[工程出版规范](references/visuals/diagram-selection.md)。图 11 展示缓冲区的读写位置，图 12 将处理时间与覆盖时刻对齐，图 39 用两条竖线对齐采样和中断上升沿。绘制项目文档时换用项目自己的定义和数据。

[MATLAB 与 Matplotlib 绘图示例](references/visuals/waveforms.md)使用同一份采样记录和[出版配置](assets/publication.json)。先核对边沿点数，再选折线、带点折线或表格。图 27 比较两套阶跃参数，[图 37](assets/figures/37.svg)用上下两幅图对齐电压和电流。仅在绘图时需要相应环境，静态校验仍只用 Python 标准库。

![图 12　双缓冲算例中，读完 A 区后还剩 0.28 ms](assets/figures/12.svg)

用以下命令试画流程。绘图器还支持 `mindmap`、`architecture`、`bitfield`、`control-loop` 和 Mermaid 样式同步。

```sh
python scripts/render_diagram.py pipeline assets/example_pipeline.json --out flow.svg
python scripts/lint_visuals.py flow.svg
```

## 对比版本和工况

> 按反馈转速减目标转速绘制误差热图。两版固件共用色标，缺测单独标出。保留正负号，超过 ±50 r/min 的格子另加标记。给我一份可打印的离线 HTML。

在技能根目录可以用[构造数据](assets/data_charts.json)生成四张示例图，切换灰度和绿色盲模拟检查组名、方向、超差和缺测。只需 Python 3.10 或更高版本。

```sh
python scripts/data_chart.py assets/data_charts.json --out preview.html
python scripts/data_chart.py assets/data_charts.json --check preview.html
python scripts/lint_visuals.py preview.html
```

单个 JSON 对象也能输出独立 SVG。输入字段、原始证据保护和人工复核项见[科学数据图](references/visuals/scientific-charts.md)。分享前核对图内嵌入的数值和来源是否适合公开。

## 检查 Markdown

在仓库根目录用 Python 运行以下命令，将路径换成实际文档和实验目录。脚本仅使用 Python 标准库。

```sh
python scripts/lint_embedded_doc.py path/to/guide.md
python scripts/lint_embedded_doc.py path/to/report.md --evidence-dir path/to/experiment
```

## 参与改进

遇到风格问题，可以在 [Issues](https://github.com/disnox/embedded-engineering-docs/issues) 贴出可公开的短样例、实际输出和你希望的写法。修改规则时，欢迎在合并请求中用同一份输入展示改前和改后的效果。

在仓库根目录运行已有的回归测试。

```sh
python -m unittest discover -s tests -v
```

本项目采用 [MIT 许可证](LICENSE)。
