---
name: embedded-engineering-docs
description: 编写、改写、校对与审阅嵌入式工程文档（需求规格、架构说明、详细设计、开发与集成指南、教学教程、测试计划/用例/报告、模块技术说明、产品使用说明、算法分析与应用笔记、故障根因诊断）。适用于固件、驱动、硬件接口、电机控制、DSP、协议栈和板级系统的中文技术写作、去 AI 味润色与审阅，也用于绘制架构图、控制框图、位域图、时序图、MATLAB 与 Matplotlib 数据曲线、阶跃响应、版本对比图、工况热力图、误差分布和相位图，以及采样和色标核查。支持 Markdown、SVG、Mermaid、自包含 HTML、实验证据包和零依赖 Python 校验。不用于非技术类通用文章润色。
---

# embedded-engineering-docs

为嵌入式项目编写可核查的中文工程文档。仓库交付使用 Markdown 和相对路径 SVG，单文件评审使用自包含静态 HTML。绘图统一采用工程出版风格，按读者需要核对的接口、时间、位置或数值选图。表格把单位放在表头，数值右对齐。只读使用上游实验证据，交付前运行标准库脚本并按文档家族审阅。

## 适用场景

收到 `embedded-exp-v2` 实验目录时，用 `scripts/trial_report.py` 核查验证/回归结论并自动生成报告与 `claims.json`。见[多轮复测报告](references/trial-report.md)。

- 撰写（Write）：基于需求、芯片手册、源码头文件、实验证据包或实测记录起草 12 类嵌入式工程文档。初稿完成后默认深度润色，再交付终稿。
- 改写（Rewrite）：按授权重构草稿，或只对成稿做深度润色。保留技术事实、约束与证据状态。
- 校对（Proofread）：在不改动技术语义与符号保护区的前提下，统一弯引号、排版、表格对齐、术语与图示引用。
- 审阅（Review）：按严重级别独立诊断事实风险、硬维度遗漏、证据越级、AI 味套话与图文矛盾，不越权重写原文。

用户提供成稿并要求“深度润色”“只去 AI 味”或“保留结构与推导”时，选用 `references/modes/write-and-rewrite.md` 的“深度润色”小节。以原章节和图表为交付骨架。该小节优先于流程中默认的重排章节、加速览、补图和改表要求。

## 5 级规则冲突优先级

多条规则冲突时，严格按以下顺序裁决：

1. **事实、逻辑、限制与安全**：严禁编造芯片参数、寄存器地址、API 签名、实测结论或伪实测波形。
2. **用户明确指令与项目覆盖**：先读取目标仓库根目录的 `AGENTS.md`，再读取 `project-overrides.md`。
3. **技术术语与机器可读保护区**：代码块、LaTeX 公式、寄存器名、十六进制数、引脚号、物理单位与原样日志零误改。
4. **视觉清晰度、去 AI 味与可扫读性**：限制前置且长文档配 15 秒核心结论速览与指标条，清理八股标签体、规章官腔与反引号滥用，不为口语化降格技术精度。
5. **标点与排版细节**：默认弯引号“”（嵌套‘’）、中西文间 1 个半角空格、表格单位上提与数值右对齐、一段一行不硬换行。

## 三轴按需加载路由

每次执行只加载当前任务必需的最小规则子集，避免一次性全量读取稀释注意力。

### 轴一：任务模式（必选 1 份）

| 任务模式 | 加载文件 | 核心边界 |
| :--- | :--- | :--- |
| 撰写 / 改写 | `references/modes/write-and-rewrite.md` | 先画不可改边界；保留源稿真实图链；限制前置不复读 |
| 校对 / 审阅 | `references/modes/proofread-and-review.md` | 校对零误改保护区；审阅分级诊断不越权重写 |

### 轴二：文档家族与场景裁剪卡（必选 1 份）

| 文档家族 | 涵盖子类（12 类） | 加载文件 |
| :--- | :--- | :--- |
| 设计规格家族 | 需求规格、架构说明、详细设计 | `references/families/design-specs.md` |
| 集成教程家族 | 开发与集成指南、教学教程 | `references/families/guides-tutorials.md` |
| 测试验证家族 | 测试计划、测试用例与步骤、测试报告 | `references/families/verification-qa.md` |
| 技术参考家族 | 模块技术说明、产品使用说明 | `references/families/reference-manuals.md` |
| 应用笔记与分析家族 | 算法分析与验证报告、故障根因诊断（RCA） | `references/families/app-notes-and-analysis.md` |

### 轴三：底座规范、证据契约与视觉载体（按需加载）

- 基础写作、表格美学与排版：`references/core/writing-and-ste.md`（撰写、改写、校对必读）。
- 去 AI 味与一线工程语感：`references/core/de-ai-and-voice.md`（撰写、改写、审阅必读）。
- 证据分层与缺口声明：`references/core/evidence-and-layers.md`（涉及平台参数、实测结论或资料缺失时必读）。
- 收到实验证据包时读 `references/core/evidence-bundle-contract.md`，按需核对元数据、用例结果、结论、分诊和波形。
- 核对实验后决定是否写报告、增加文档类型或图表、分析代码变更影响时读 `references/extensions.md`。普通文档可独立离线处理。
- 与测试和调试环节交接实验时，先核对[公共交接摘要](references/interop.md)中的验证层次、结论和观测范围。
- 项目覆盖模板：`references/core/project-overrides-tpl.md`（仅在需要为项目初始化覆盖配置时读取）。
- 文档含图时读[图示选型与证据规则](references/visuals/diagram-selection.md)。先确定读者要核对的判断、信号或区间，再让它成为图中最醒目的对象。结构图白底深线，条件就近写在分支旁，灰度下仍能追踪路径。
- 新画或审阅数据曲线、波形和方案对比图时必读[曲线与瞬态测量](references/visuals/waveforms.md)。MATLAB 和 Matplotlib 共用[出版配置](assets/publication.json)。同方案锁色，实测实线，仿真与给定虚线。先核对边沿和全窗点数，禁止插值补点、双 Y 轴和固定量程裁切。新图导出 300 DPI PNG，逐张打开检查单位、缺字、曲线、图例与边界。
- 绘制新图时从 [48 张 SVG 与图注](assets/figures/README.md) 中按编号选最接近的范例。结构图用工程符号，调度图用共同时间轴。先用项目输入重新计算，再排图。用户挑选样式时提供[离线图册](assets/atlas.html)，其中所有波形和统计结果均为模拟数据。
- 比较版本、绘制或审阅热力图、参数扫描图、偏差图、相位图时读[科学数据图](references/visuals/scientific-charts.md)。先判断读者要区分组别、大小、方向还是周期。核对同组色标、缺测、超差与离群点。原始波形保留来源和原图，深度润色、校对和审阅不擅自重绘。
- 精排版开放画布与高清矢量框图：`references/visuals/editorial-html-and-svg.md`（输出精排版 HTML、整体思维导图或现代架构矢量图时必读）。
- Mermaid 逻辑框图与视觉范式：`references/visuals/mermaid-patterns.md`（在 Markdown 中绘制基础架构/时序/状态机时读取）。
- 独立 SVG 精密绘图规范：`references/visuals/svg-precision-guide.md`（绘制帧结构/位时序/控制闭环/寄存器/内存布局时读取）。

## 五步执行流水线

1. **识别定位**：确认任务模式、文档家族、交付形态（仓库 Markdown 或精排版静态 HTML）与目标读者；若存在目标仓库，优先读取 `AGENTS.md`、`project-overrides.md` 及关联的实验证据包目录。
2. **事实核查与画边界**：阅读已有源码、手册、接口定义或证据包；改写或校对前先列出不可改动保护区与真实实测图链接；缺失关键参数时记录缺口，严禁臆测补全。
3. 深度润色时保留原图表、题注和位置。需要新图时先确定核心框图与视觉载体。思维导图、双域多闭环架构和精排版 HTML 优先使用内联高清矢量 SVG 或独立 `assets/<slug>.svg`，避免预览退化为裸 Mermaid。图内符号与正文保持一致，正文显式引用。曲线与对比图用不超过 20 字的对象与工况短题，结论和精确指标放在图外。
4. 撰写或结构改写按家族骨架、限制前置、速览和表格规范执行，并按相关性回答嵌入式硬维度。撰写完成后，默认按 `references/modes/write-and-rewrite.md` 做一轮深度润色，再进入验收并交付终稿。深度润色沿用初稿或原稿的章节和论证链。正文直接写具体技术内容，避免内部规则标签。
5. Markdown 交付前对终稿运行确定性 Python 校验脚本（关联证据包时加 `--evidence-dir`），逐条复核当前家族适用的审阅项。深度润色另与润色前的稿件核对结构、推导及保护区。

## 双重门禁与脚本用法

在交付文档前，按需运行零依赖 Python 门禁与文风体检脚本：

```bash
# 1. Markdown 结构、去 AI 味与 v2 证据一致性门禁
python3 scripts/lint_embedded_doc.py <target.md> --evidence-dir <experiments/EXP-xxx>

# 2. 量化文风体检（先出 A/B/C 分级报告再精准清理，改后运行保真复测）
python3 scripts/style_checkup.py checkup <target.md>
python3 scripts/style_checkup.py compare <before.md> <after.md>

# 3. 从项目 JSON 生成工程图，绘图与校验共用 assets/publication.json
python3 scripts/render_diagram.py <mindmap|architecture|pipeline|bitfield|control-loop> <spec.json> --out <assets/diagram.svg>
python3 scripts/render_diagram.py mermaid-theme --sync <target.md> --in-place

# 4. 矢量 SVG、自包含 HTML 与 Markdown Mermaid 风格门禁
python3 scripts/lint_visuals.py <diagram.svg> <report.html> <target.md>

# 需要新数据图时，从已核对的输入生成。将要直接比较的独立图放在同一次检查里。
python3 scripts/data_chart.py <charts.json> --out <report.html>
python3 scripts/data_chart.py <charts.json> --check <report.html>
python3 scripts/lint_visuals.py <report.html>

# 5. 代码头文件变更影响分析与受管章节幂等更新
python3 scripts/doc_sync.py impact --before <old_src> --after <new_src> --docs <docs_dir>
python3 scripts/doc_sync.py update-section <target.md> --section summary --content <snippet.md> --in-place
```

- 脱机单文件改写暂缺本地图片时，加 `--warn-missing-assets`（或用 `--asset-root <repo_dir>` 指定根目录），严禁为通过校验而删除真实实测图链接。
- 传入 `--evidence-dir` 时，脚本核对已有的实验编号、固件版本、分诊段落和波形引用，拦截把主机或仿真结果写成实板通过的表述。遇到 v1 用例结果时，另核对可选声明和明确写出的用例状态。
- 退出码为 `1` 表示存在 `error` 级阻断项。修复本模式授权范围内的问题。深度润色遇到受保护原文里的阻断项时，列出位置并明确文档发布门禁未通过。其他模式确需豁免单行时，可使用行末标记 `<!-- doc-lint-disable-line -->`。
- 批量修复中文段落硬换行（自动保护代码块、表格、列表与图片行）：

```bash
python3 scripts/unwrap_md_paragraphs.py <target.md> --in-place
```

## 常见误区与红线

- **绝不伪造实测图与越级结论**：无真实波形或板级日志时只写“预期现象（未实板测量）”并记录缺口；证据包标注离线仿真时严禁宣称实板通过。
- **绝不把单芯片特性当通则**：任何依赖具体 MCU 时钟、引脚或外设版本的参数，必须标明适用平台或归入 `project-overrides.md`。
- **绝不交付退化成裸代码的丑框图**：复杂思维导图与双域架构优先用高清矢量 SVG，严禁出现未渲染的裸 Mermaid 代码、重叠压字或默认紫黄大杂烩。
- **绝不制造八股标签体与代码味表格**：删掉空转强调词与连续抽象分类头；普通数字与物理测量值不套反引号，保持版面开阔易扫读。
