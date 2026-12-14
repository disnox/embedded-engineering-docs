# 独立 SVG 精密工程图规范（控制闭环 / 位时序 / 帧结构 / 寄存器 / 内存布局）

当图示需要精确的位宽比例、字段边界、正交控制反馈回路或内存偏移对齐时，禁止用 Mermaid 或 ASCII 字符画硬凑，必须生成独立的矢量文件落盘至文档同级 `assets/<slug>.svg` 并相对引用。

## 1. 适用范围

- **控制闭环 / 信号流框图**：含正负求和点、前馈注入、传递函数模块与正交长反馈回路的控制系统框图。
- **协议帧结构图**：各字段位宽、起止位、仲裁段/数据段/校验段切分。
- **位时序与采样点示意图**：同步段、传播段、相位缓冲段与采样点百分比标尺。
- **寄存器位域图**：Bit 31..0 位编号、字段名、访问属性（R/W/RO/W1C）与复位值。
- **Flash / SRAM / DMA 内存映射图**：分区用途、大小、对齐边界与偏移标注（未锁定具体芯片时只标相对偏移或符号宏，不编造绝对地址）。
- **精密硬件接口框图**：需要清晰表现电源隔离域、差分线对、上下拉/终端电阻与测试探头接入点的拓扑。

## 2. 视觉与结构硬标准

1. **高对比浅底设计**：使用显式白色背景 `<rect width="100%" height="100%" fill="#FFFFFF"/>`，确保在深色模式 IDE、浅色网页与导出 PDF 中均可清晰阅读。
2. **显式 `viewBox` 与无溢出文字**：根元素 `<svg>` 必须设置 `xmlns="http://www.w3.org/2000/svg"`、`viewBox="0 0 W H"` 与 `role="img"`；所有文本与图框之间保留足够内边距，严禁文字压线、截断或重叠。
3. **正交布线与统一箭头**：信号连线采用横平竖直的 `<path>` / `<line>`，统一通过 `<defs><marker id="arrow">...</marker></defs>` 绘制利落箭头，求和点用半径 14–16 px 的圆并在入口旁标注 `+` / `-`。
4. **字体与字号**：优先使用通用无衬线与等宽字体栈（`PingFang SC, Microsoft YaHei, sans-serif` / `monospace`），主标题 14–15 px、模块标签 12–13 px、信号标注与位编号不小于 10–11 px。
5. **Style B-Blueprint 工程配色与确定性生成**：优先用 `scripts/render_diagram.py` 从 JSON 规范生成（自动对齐 `assets/style_b_tokens.json` 默认蓝图令牌）：主墨 `#1A1A1A` / `#374151`，辅助线 `#CBD5E1`，核心主干深钢蓝 `#1B4F72`（淡底 `#EEF4F8`），安全红线砖红 `#B03A2E`（淡底 `#FBF2F1`），保留位使用 45° 斜灰线填充纹理，数学量采用真实 SVG `<tspan>` 上下标。
6. **概念声明**：在 SVG 图内角标或 Markdown 图题中明确标注“概念示意图”或“基于已核对平台 X”，绝不伪装成实测示波器截屏。

## 3. 骨架模板 A：寄存器位域 / 帧结构示意

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 180" role="img" aria-label="示例帧结构示意图">
  <rect width="720" height="180" fill="#FFFFFF"/>
  <text x="20" y="28" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="14" font-weight="700" fill="#0F172A">协议帧字段结构示意图（概念示意）</text>
  <!-- 字段框：按比例排列并标明位宽 -->
  <rect x="20" y="52" width="100" height="56" rx="4" fill="#EFF6FF" stroke="#1D4ED8" stroke-width="1.5"/>
  <text x="70" y="84" text-anchor="middle" font-family="monospace" font-size="13" fill="#0F172A">SOF (1b)</text>
  <rect x="120" y="52" width="220" height="56" rx="4" fill="#F8FAFC" stroke="#0F172A" stroke-width="1.5"/>
  <text x="230" y="84" text-anchor="middle" font-family="monospace" font-size="13" fill="#0F172A">ID / Arbitration</text>
  <rect x="340" y="52" width="220" height="56" rx="4" fill="#F0FDFA" stroke="#0F766E" stroke-width="1.5"/>
  <text x="450" y="84" text-anchor="middle" font-family="monospace" font-size="13" fill="#0F172A">Payload (0..N B)</text>
  <rect x="560" y="52" width="140" height="56" rx="4" fill="#FFFBEB" stroke="#B45309" stroke-width="1.5"/>
  <text x="630" y="84" text-anchor="middle" font-family="monospace" font-size="13" fill="#0F172A">CRC + EOF</text>
  <text x="20" y="142" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="11" fill="#475569">注：本图为字段逻辑划分示意图，具体位宽与采样点以目标协议规范为准。</text>
</svg>
```

## 4. 骨架模板 B：控制闭环 / 前馈注入信号流框图

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 240" role="img" aria-label="控制闭环与前馈注入示意图">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
    </marker>
  </defs>
  <rect width="780" height="240" fill="#FFFFFF"/>
  <text x="24" y="28" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="14" font-weight="700" fill="#0F172A">局部线性闭环与前馈补偿信号流（示意图）</text>

  <!-- 主前向通路 -->
  <text x="24" y="106" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="12" fill="#0F172A">参考 ω*</text>
  <line x1="76" y1="102" x2="122" y2="102" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <circle cx="140" cy="102" r="15" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.5"/>
  <text x="140" y="106" text-anchor="middle" font-family="monospace" font-size="13" fill="#0F172A">Σ</text>
  <text x="116" y="94" font-family="monospace" font-size="12" fill="#0F172A">+</text>
  <text x="148" y="130" font-family="monospace" font-size="12" fill="#B91C1C">-</text>

  <line x1="155" y1="102" x2="196" y2="102" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <rect x="200" y="76" width="116" height="52" rx="6" fill="#EFF6FF" stroke="#1D4ED8" stroke-width="1.5"/>
  <text x="258" y="99" text-anchor="middle" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="700" fill="#0F172A">反馈控制器</text>
  <text x="258" y="117" text-anchor="middle" font-family="monospace" font-size="11" fill="#475569">C (输出: A)</text>

  <line x1="316" y1="102" x2="366" y2="102" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <text x="341" y="93" text-anchor="middle" font-family="monospace" font-size="11" fill="#334155">u_c</text>

  <!-- 补偿注入求和点 -->
  <circle cx="384" cy="102" r="15" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.5"/>
  <text x="384" y="106" text-anchor="middle" font-family="monospace" font-size="13" fill="#0F172A">+</text>
  <line x1="384" y1="48" x2="384" y2="83" stroke="#B45309" stroke-width="1.5" marker-end="url(#arrow)"/>
  <text x="394" y="62" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="11" fill="#B45309">补偿前馈 c</text>

  <line x1="399" y1="102" x2="450" y2="102" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <rect x="454" y="76" width="116" height="52" rx="6" fill="#F0FDFA" stroke="#0F766E" stroke-width="1.5"/>
  <text x="512" y="99" text-anchor="middle" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="700" fill="#0F172A">被控对象</text>
  <text x="512" y="117" text-anchor="middle" font-family="monospace" font-size="11" fill="#475569">P (输入: A)</text>

  <!-- 扰动求和点与输出 -->
  <line x1="570" y1="102" x2="616" y2="102" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <circle cx="634" cy="102" r="15" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.5"/>
  <text x="634" y="106" text-anchor="middle" font-family="monospace" font-size="13" fill="#0F172A">+</text>
  <line x1="634" y1="48" x2="634" y2="83" stroke="#64748B" stroke-width="1.5" marker-end="url(#arrow)"/>
  <text x="644" y="62" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="11" fill="#475569">扰动 D·τ_d</text>

  <line x1="649" y1="102" x2="720" y2="102" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>
  <text x="730" y="106" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="12" font-weight="700" fill="#0F172A">输出 ω</text>

  <!-- 正交负反馈回路 -->
  <circle cx="688" cy="102" r="3" fill="#334155"/>
  <path d="M 688 102 L 688 184 L 140 184 L 140 121" fill="none" stroke="#334155" stroke-width="1.5" stroke-dasharray="5,4" marker-end="url(#arrow)"/>
  <text x="414" y="176" text-anchor="middle" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="11" fill="#475569">速度反馈回路</text>
</svg>
```
