# Mermaid 工程框图视觉美学、布局与范式规范

本规范提供高可读、克制且跨渲染器（VS Code、Typora、GitHub、Obsidian、Canvas、PDF 导出）一致美观的嵌入式 Mermaid 绘图标准。重点根治“默认紫黄配色丑、巨型菱形撑爆画布、3 行公式塞满方框、LR+子图回边布局坍塌、斜穿直线打架、时序图嵌套 alt 重叠”六类真实渲染痛点。

## 1. 统一 Style B-Blueprint 视觉主题与语义配色

中大型流程图（节点数 >= 6 或包含 `subgraph`）**禁止裸用 Mermaid 默认紫黄配色**。统一与 `assets/style_b_tokens.json`（默认 `blueprint` 主题）及 Style B 波形图保持同源，可用 `python3 scripts/render_diagram.py mermaid-theme --sync <doc.md> --in-place` 自动注入或同步标准 `%%{init}%%` 头部；连线统一使用 `'curve': 'basis'`（多分支流水线）或 `'curve': 'stepAfter'`（正交闭环），**禁止在多分支/含子图流程中使用 `'curve': 'linear'`**。

```mermaid
%%{init: {
  'theme': 'base',
  'themeVariables': {
    'fontFamily': 'Microsoft YaHei, PingFang SC, Segoe UI, sans-serif',
    'fontSize': '13px',
    'primaryColor': '#FFFFFF',
    'primaryTextColor': '#1A1A1A',
    'primaryBorderColor': '#374151',
    'lineColor': '#475569',
    'secondaryColor': '#F1F5F9',
    'tertiaryColor': '#FFFFFF',
    'clusterBkg': '#F8FAFC',
    'clusterBorder': '#94A3B8',
    'edgeLabelBackground': '#FFFFFF'
  },
  'flowchart': { 'curve': 'basis', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 16 }
}}%%
```

标准 `classDef` 蓝图色板（与 Style B 波形图同色系，黑白打印亦清晰区分）：

| 语义角色 | class 名 | 推荐样式（Style B-Blueprint 默认） | 适用节点 |
| :--- | :--- | :--- | :--- |
| **核心主干 / 主控软件** | `sw` / `focus` | `fill:#EEF4F8,stroke:#1B4F72,color:#1A1A1A,stroke-width:1.5px` | 核心控制链路、主任务层、关键算法节点 |
| **常规模块 / 硬件实时** | `hw` | `fill:#FFFFFF,stroke:#374151,color:#1A1A1A,stroke-width:1.15px` | 固件实时环路、外设驱动、执行模块 |
| **数据 / 寄存器 / 缓存** | `data` | `fill:#F1F5F9,stroke:#64748B,color:#1A1A1A,stroke-width:1.15px` | 参数表、缓冲区、采集通道、输入输出 |
| **门禁判断 / 模式开关** | `gate` | `fill:#FFFFFF,stroke:#1B4F72,color:#1A1A1A,stroke-width:1.5px` | 资格门禁、阈值判定、模式选择器（配 `◆` 标记） |
| **异常 / 保护 / 红线** | `err` | `fill:#FBF2F1,stroke:#B03A2E,color:#922B21,stroke-width:1.5px` | 校验阻断、硬件保护锁死、故障终态（配 `×` 标记） |
| **求和点 / 信号节点** | `node` | `fill:#FFFFFF,stroke:#1A1A1A,color:#1A1A1A,stroke-width:1.35px` | 闭环加减求和节点、分叉汇合点 |

## 2. 节点排版、形状语义与 7 条细节打磨铁律

### 2.1 节点微文案硬边界
- **严格最多 2 行（最多 1 个 `<br/>`）**：采用“**加粗模块名** + `<br/>` + 简短参数/动作”结构；**严禁出现 3 行文本，严禁把完整代码表达式或长数学公式塞进方框**（例如不要把 `k = (h*a+trunc(NF6))%512` 塞进节点，只写 `正弦查表计算<br/>Float32 乘法`）。
- **单行宽度红线**：每行不超过 **12–14 个汉字**（或 **24 个半角字符**）。
- **菱形极简原则**：Mermaid 菱形 `{...}` 面积随字数平方膨胀，**菱形内严禁换行，且不超过 6 个汉字 / 12 个半角字符**（例如写 `{"空桶?"}`、`{"γ ≥ 10?"}`、`{"h ≤ 12?"}`，绝不写 2 行中文长问句）。
- **六边形慎用**：六边形 `{{...}}` 两端尖角极占宽度，仅允许放 ≤ 6 字的单行短标签（如 `{{"MODE"}}`），否则改用圆角矩形。
- **边标签精简**：箭头文字不超过 **6–8 个汉字**，紧贴求和点 `(("+"))` 的输入边标签不超过 6 个半角字符（如 `|"u_cmd"`、`|"u_ff"`），避免与小圆节点文字重叠。
- **双引号保护**：节点文本只要包含 `()`、`:`、`/`、`[]`、`<>`、逗号或 HTML 标签，一律用双引号包裹。

### 2.2 布局防错乱 7 条细则
1. **单图精炼**：理想 **6–11 个节点**，硬上限 **15 个节点**；子图标题不超过 **10 个汉字**。
2. **避免 `LR` 外层 + `TB` 子图 + 反向回边**：Mermaid 的 Dagre 引擎在“外层 `LR` + 子图 `direction TB` + 右侧子图回指左侧子图”时会忽略内部方向导致乱线。双域闭环交互优先改用 **外层 `flowchart TB`（上层子图 `direction LR`，下层子图 `direction LR`）**，主链路清晰，回传虚线顺边路返回。
3. **并行子图节点数平衡**：左右并排的两个 `subgraph` 节点数差尽量 <= 2；若一侧很短、一侧极长，将共用的异常/校验出口精简或分图绘制，杜绝一侧大片留白。
4. **视图单一原则**：禁止把“固件模式逻辑”和“控制传递函数闭环”塞进同一张图。
5. **时序图严禁嵌套 `alt`**：`sequenceDiagram` 最多 1 层 `alt` / `opt`；遇到多阶段失败回退时，用平铺的 `opt 异常条件` 或 `rect` 分阶段，彻底消除双层虚线框叠字。
6. **长回边虚线降噪**：反馈回路或录波回传用虚线 `-.->` 与主数据流 `-->` 区分。
7. **留白充足**：`nodeSpacing >= 38`、`rankSpacing >= 46`、`padding >= 14`，让箭头与文字有呼吸感。

## 3. 五类标准工程范式

### 3.1 双域分层交互架构图（外层 `TB` + 子图内 `LR`，杜绝回边坍塌）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, Segoe UI, sans-serif', 'fontSize': '13px', 'primaryColor': '#FFFFFF', 'primaryTextColor': '#1A1A1A', 'primaryBorderColor': '#374151', 'lineColor': '#475569', 'secondaryColor': '#F1F5F9', 'tertiaryColor': '#FFFFFF', 'clusterBkg': '#F8FAFC', 'clusterBorder': '#94A3B8', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'basis', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 16}}}%%
flowchart TB
    subgraph HOST["主机离线侧"]
        direction LR
        H1("<b>采集审核</b><br/>双通道对齐") --> H2("<b>离线辨识</b><br/>分段滤波")
        H2 --> H3("<b>参数生成</b><br/>查表 / 谐波")
        H3 --> H4("<b>范围与读回</b><br/>安全下发")
    end

    subgraph DRIVE["驱动器实时侧"]
        direction LR
        D1("<b>位置 / 速度环</b><br/>控制器前馈") -->|"u_ctrl"| D2(("+"))
        D4[("<b>反馈源</b><br/>传感输入")] --> D5("<b>前馈补偿</b><br/>模式切换")
        D5 -->|"u_ff"| D2
        D2 -->|"u_sum"| D3("<b>电流环与电机</b><br/>PWM 执行")
    end

    H4 -->|"写参校验"| D5
    D3 -.->|"录波回传"| H1

    classDef sw fill:#EEF4F8,stroke:#1B4F72,color:#1A1A1A,stroke-width:1.5px
    classDef hw fill:#FFFFFF,stroke:#374151,color:#1A1A1A,stroke-width:1.15px
    classDef data fill:#F1F5F9,stroke:#64748B,color:#1A1A1A,stroke-width:1.15px
    classDef node fill:#FFFFFF,stroke:#1A1A1A,color:#1A1A1A,stroke-width:1.35px
    class H1,H2,H3,H4 sw
    class D1,D3,D5 hw
    class D4 data
    class D2 node
```

### 3.2 分阶段与平衡双路径算法流水线（短菱形 + 均衡子图）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, Segoe UI, sans-serif', 'fontSize': '13px', 'primaryColor': '#FFFFFF', 'primaryTextColor': '#1A1A1A', 'primaryBorderColor': '#374151', 'lineColor': '#475569', 'secondaryColor': '#F1F5F9', 'tertiaryColor': '#FFFFFF', 'clusterBkg': '#F8FAFC', 'clusterBorder': '#94A3B8', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'basis', 'nodeSpacing': 38, 'rankSpacing': 44, 'padding': 16}}}%%
flowchart TB
    IN(["<b>双向采样</b><br/>基准与反馈"]) --> P1

    subgraph PRE["阶段 1：共用预处理"]
        direction LR
        P1("<b>裁边分桶</b><br/>512 角桶") --> P2{"◆ 空桶?"}
        P2 -->|"锚点不足"| E1(["<b>× 学习失败</b><br/>保留旧参"])
        P2 -->|"完整/插值"| P3("<b>半和去 DC</b><br/>平滑滤波")
    end

    subgraph PATH_A["阶段 2A：表式路径"]
        direction TB
        A1("<b>两点合并</b><br/>512 -> 256 项") --> A2("<b>标尺舍入</b><br/>RoundEven 5 位")
        A2 --> A3[("<b>下发查表</b><br/>Float32 读回")]
    end

    subgraph PATH_B["阶段 2B：正弦路径"]
        direction TB
        B1("<b>频谱分析</b><br/>1..255 阶选频") --> B2{"◆ γ ≥ 10?"}
        B2 -->|"否"| E2(["<b>× 终止拟合</b><br/>保持原参"])
        B2 -->|"是"| B3("<b>谐波拟合</b><br/>幅值与相移")
        B3 --> B4[("<b>范围校验下发</b><br/>参数边界核对")]
    end

    P3 --> A1
    P3 --> B1

    classDef data fill:#F1F5F9,stroke:#64748B,color:#1A1A1A,stroke-width:1.15px
    classDef sw fill:#EEF4F8,stroke:#1B4F72,color:#1A1A1A,stroke-width:1.5px
    classDef hw fill:#FFFFFF,stroke:#374151,color:#1A1A1A,stroke-width:1.15px
    classDef gate fill:#FFFFFF,stroke:#1B4F72,color:#1A1A1A,stroke-width:1.5px
    classDef err fill:#FBF2F1,stroke:#B03A2E,color:#922B21,stroke-width:1.5px
    class IN,A3,B4 data
    class P1,P3,B1,B3 sw
    class A1,A2 hw
    class P2,B2 gate
    class E1,E2 err
```

### 3.3 扁平化时序图（`sequenceDiagram` + `autonumber`，禁嵌套 `alt`）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, Segoe UI, sans-serif', 'fontSize': '13px', 'actorBkg': '#EEF4F8', 'actorBorder': '#1B4F72', 'actorTextColor': '#1A1A1A', 'signalColor': '#374151', 'noteBkgColor': '#F8FAFC', 'noteBorderColor': '#94A3B8', 'noteTextColor': '#1A1A1A'}}}%%
sequenceDiagram
    autonumber
    participant Exec as 主机执行器
    participant Alg as 算法模块
    participant Drv as 驱动器

    Exec->>Drv: 备份原参数并关闭补偿注入
    Exec->>Drv: 执行双工况同步采集
    Exec->>Alg: 数据审核后调用 learn_table / learn_sine
    Alg-->>Exec: 返回数值意图、命令文本与范围检查

    opt 辨识失败或参数越界
        Exec->>Drv: 保持关闭并恢复原备份（终止流程）
    end

    Exec->>Drv: 逐项写入参数表并读回核对 Float32
    opt 任意项写入或读回异常
        Exec->>Drv: 关闭注入并按原参数回退
    end

    Exec->>Drv: 启用目标补偿模式并执行 Verify
```

### 3.4 状态机（`stateDiagram-v2`）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, Segoe UI, sans-serif', 'fontSize': '13px', 'primaryColor': '#EEF4F8', 'primaryBorderColor': '#1B4F72', 'primaryTextColor': '#1A1A1A', 'lineColor': '#475569'}}}%%
stateDiagram-v2
    [*] --> Idle: 上电复位
    Idle --> Running: 初始化完成且使能外设
    Running --> ErrorWarning: 错误计数达告警阈值
    ErrorWarning --> Running: 连续成功且计数回落
    ErrorWarning --> FaultLocked: 超限或硬件保护触发
    FaultLocked --> Idle: 满足前提后执行软复位
```

### 3.5 内联控制闭环与前馈注入框图（单文件 Markdown 必用）

用于单文件交付场景，确保打开 `.md` 即可直接看到清晰的控制闭环图（使用 `stepAfter` 正交折线 + 独立圆形求和点 + 虚线反馈回路）：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, Segoe UI, sans-serif', 'fontSize': '13px', 'primaryColor': '#FFFFFF', 'primaryTextColor': '#1A1A1A', 'primaryBorderColor': '#374151', 'lineColor': '#475569', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'stepAfter', 'nodeSpacing': 42, 'rankSpacing': 48, 'padding': 16}}}%%
flowchart LR
    REF(["<b>速度参考</b><br/>ω*"]) -->|"+"| SUM1(("+ / -"))
    SUM1 --> CTRL("<b>反馈控制器 C</b><br/>输出: A")
    CTRL -->|"u_c"| SUM2(("+"))
    COMP(["<b>补偿前馈 c</b><br/>前馈注入"]) -->|"+"| SUM2
    SUM2 -->|"u_c + c"| PLANT("<b>被控对象 P</b><br/>输入: A")
    PLANT --> SUM3(("+"))
    DIST(["<b>机械扰动</b><br/>D · τ_d"]) -->|"+"| SUM3
    SUM3 --> OUT(["<b>实际速度</b><br/>ω"])
    OUT -.->|"速度负反馈 (-)"| SUM1

    classDef data fill:#F1F5F9,stroke:#64748B,color:#1A1A1A,stroke-width:1.15px
    classDef sw fill:#EEF4F8,stroke:#1B4F72,color:#1A1A1A,stroke-width:1.5px
    classDef hw fill:#FFFFFF,stroke:#374151,color:#1A1A1A,stroke-width:1.15px
    classDef gate fill:#FFFFFF,stroke:#1B4F72,color:#1A1A1A,stroke-width:1.5px
    classDef node fill:#FFFFFF,stroke:#1A1A1A,color:#1A1A1A,stroke-width:1.35px
    class REF,DIST,OUT data
    class CTRL sw
    class PLANT hw
    class COMP gate
    class SUM1,SUM2,SUM3 node
```
