---
name: embedded-engineering-docs
description: 编写、改写、校对与审阅嵌入式工程文档（需求规格、架构说明、详细设计、开发与集成指南、教学教程、测试计划/用例/报告、模块技术说明、产品使用说明、算法分析与应用笔记、故障根因诊断）。采用三轴按需路由、高清矢量 SVG 与工程配色 Mermaid 视觉体系、可选自包含精排版 HTML 输出、结构化实验证据包对接、弯引号规范、结构级去 AI 味及零依赖 Python 双重门禁。凡涉及嵌入式固件、驱动、外设、硬件接口、电机控制/DSP 算法、协议栈或板级系统的中文技术文档写作、重构、润色、校对或质量评审时触发，不用于非技术类的通用文章去 AI 味润色。
---

# embedded-engineering-docs

平台中立的嵌入式工程文档生产与质量治理独立技能。默认支持 Markdown 仓库交付（配合独立 `assets/*.svg` 与精修 Mermaid）以及面向单文件评审汇报的自包含精排版静态 HTML 交付（开放画布 + 内联高清矢量 SVG）；表格遵循单位上提与数值右对齐排版，中文引号默认采用弯引号“”（嵌套用‘’），支持只读对接上游实验证据包（`experiment.yaml`、`metrics.json`、`triage.json`），并在交付前执行零依赖 Python 确定性校验与家族审阅清单双重门禁。

## 适用场景

- 撰写（Write）：基于需求、芯片手册、源码头文件、实验证据包或实测记录起草 12 类嵌入式工程文档。
- 改写（Rewrite）：重构结构凌乱、充满 AI 腔或代码翻译腔的草稿，补齐清晰美观的矢量框图与整洁表格，保留全部技术边界与原有实测图链接。
- 校对（Proofread）：在不改动技术语义与符号保护区的前提下，统一弯引号、排版、表格对齐、术语与图示引用。
- 审阅（Review）：按严重级别独立诊断事实风险、硬维度遗漏、证据越级、AI 味套话与图文矛盾，不越权重写原文。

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
- 结构化实验证据包对接：`references/core/evidence-bundle-contract.md`（输入含 `experiment.yaml` / `triage.json` / `waveforms/` 证据目录时必读）。
- 项目覆盖模板：`references/core/project-overrides-tpl.md`（仅在需要为项目初始化覆盖配置时读取）。
- 图示选型与真伪隔离：`references/visuals/diagram-selection.md`（含图任务必读）。
- 精排版开放画布与高清矢量框图：`references/visuals/editorial-html-and-svg.md`（输出精排版 HTML、整体思维导图或现代架构矢量图时必读）。
- Mermaid 逻辑框图与视觉范式：`references/visuals/mermaid-patterns.md`（在 Markdown 中绘制基础架构/时序/状态机时读取）。
- 独立 SVG 精密绘图规范：`references/visuals/svg-precision-guide.md`（绘制帧结构/位时序/控制闭环/寄存器/内存布局时读取）。

## 五步执行流水线

1. **识别定位**：确认任务模式、文档家族、交付形态（仓库 Markdown 或精排版静态 HTML）与目标读者；若存在目标仓库，优先读取 `AGENTS.md`、`project-overrides.md` 及关联的实验证据包目录。
2. **事实核查与画边界**：阅读已有源码、手册、接口定义或证据包；改写或校对前先列出不可改动保护区与真实实测图链接；缺失关键参数时记录缺口，严禁臆测补全。
3. **图先于文（载体防退化）**：先确定核心框图与视觉载体。遇到思维导图、双域多闭环架构或需要高颜值单文件评审时，优先采用内联高清矢量 SVG（自包含 HTML）或独立 `assets/<slug>.svg`，避免复杂 Mermaid 在预览器中退化为裸代码；确保图内符号与正文 100% 同源、图题陈述结论且正文显式引用。
4. **规范产出**：按家族骨架撰写或修订，执行限制前置（长文档配 15 秒核心结论速览与指标条）、按相关性回答硬维度、整洁表格排版与结构级去 AI 味；不在正文中泄漏内部规则标签。
5. **双重门禁验收**：Markdown 交付前运行确定性 Python 校验脚本（关联证据包时加 `--evidence-dir`），清零 `error` 并逐条复核当前家族专属审阅清单。

## 双重门禁与脚本用法

在交付 Markdown 文档前，运行零依赖 Python 校验脚本：

```bash
python3 scripts/lint_embedded_doc.py <target.md>
python3 scripts/lint_embedded_doc.py <target.md> --evidence-dir <experiments/EXP-xxx>
```

- 脱机单文件改写暂缺本地图片时，加 `--warn-missing-assets`（或用 `--asset-root <repo_dir>` 指定根目录），严禁为通过校验而删除真实实测图链接。
- 传入 `--evidence-dir` 时，脚本自动校验 `experiment_id` 与 `firmware_commit` 引用完整性、拦截离线仿真层次越级宣称“实板通过”、核查 `triage.json` 三段覆盖与 `waveforms/` 真实图片引用。
- 退出码为 `1` 表示存在 `error` 级阻断项，必须全部清零后再交付；确需豁免单行时在行末添加 `<!-- doc-lint-disable-line -->`。
- 批量修复中文段落硬换行（自动保护代码块、表格、列表与图片行）：

```bash
python3 scripts/unwrap_md_paragraphs.py <target.md> --in-place
```

## 常见误区与红线

- **绝不伪造实测图与越级结论**：无真实波形或板级日志时只写“预期现象（未实板测量）”并记录缺口；证据包标注离线仿真时严禁宣称实板通过。
- **绝不把单芯片特性当通则**：任何依赖具体 MCU 时钟、引脚或外设版本的参数，必须标明适用平台或归入 `project-overrides.md`。
- **绝不交付退化成裸代码的丑框图**：复杂思维导图与双域架构优先用高清矢量 SVG，严禁出现未渲染的裸 Mermaid 代码、重叠压字或默认紫黄大杂烩。
- **绝不制造八股标签体与代码味表格**：删掉空转强调词与连续抽象分类头；普通数字与物理测量值不套反引号，保持版面开阔易扫读。
