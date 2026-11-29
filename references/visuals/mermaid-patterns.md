# Mermaid 工程框图视觉美学、布局与范式规范

本规范提供高可读、克制且跨渲染器（VS Code、Typora、GitHub、Obsidian、Canvas、PDF 导出）一致美观的嵌入式 Mermaid 绘图标准。重点根治“默认紫黄配色丑、巨型菱形撑爆画布、3 行公式塞满方框、LR+子图回边布局坍塌、斜穿直线打架、时序图嵌套 alt 重叠”六类真实渲染痛点。

## 1. 统一工程视觉主题与语义配色

中大型流程图（节点数 >= 6 或包含 `subgraph`）**禁止裸用 Mermaid 默认紫黄配色**。必须在图表顶部声明统一 `base` 工程主题，连线统一使用 `'curve': 'basis'`（柔和绕行，适合多分支流水线）或 `'curve': 'stepAfter'`（正交直角，适合控制闭环与双域架构）——**禁止在多分支/含子图流程中使用 `'curve': 'linear'`**（会产生斜穿节点的锯齿直线）：

```mermaid
%%{init: {
  'theme': 'base',
  'themeVariables': {
    'fontFamily': 'PingFang SC, Microsoft YaHei, Segoe UI, sans-serif',
    'fontSize': '13px',
    'primaryColor': '#F8FAFC',
    'primaryTextColor': '#0F172A',
    'primaryBorderColor': '#64748B',
    'lineColor': '#475569',
    'secondaryColor': '#F1F5F9',
    'tertiaryColor': '#FFFFFF',
    'clusterBkg': '#F8FAFC',
    'clusterBorder': '#CBD5E1',
    'edgeLabelBackground': '#FFFFFF'
  },
  'flowchart': { 'curve': 'basis', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 16 }
}}%%
```

标准 `classDef` 语义色板（按需引入，单图最多使用 3–4 种强调色，其余节点保持中性灰白，全图描边统一 `1.5px`）：

| 语义角色 | class 名 | 推荐样式（浅底高对比，深浅主题与打印均清晰） | 适用节点 |
| :--- | :--- | :--- | :--- |
| **主机 / 应用 / 软件层** | `sw` | `fill:#EFF6FF,stroke:#1D4ED8,color:#0F172A,stroke-width:1.5px` | 上位机、任务层、核心算法节点 |
| **驱动 / 实时 / 硬件层** | `hw` | `fill:#F0FDFA,stroke:#0F766E,color:#0F172A,stroke-width:1.5px` | 固件实时环路、外设控制器、DMA、物理执行层 |
| **数据 / 寄存器 / 表存储** | `data` | `fill:#F8FAFC,stroke:#475569,color:#0F172A,stroke-width:1.5px` | 参数表、缓冲区、采集通道、输入输出 |
| **分支判断 / 模式开关** | `gate` | `fill:#FFFBEB,stroke:#B45309,color:#0F172A,stroke-width:1.5px` | 资格门禁、阈值判定、模式选择器 |
| **异常 / 失败 / 禁发终态** | `err` | `fill:#FEF2F2,stroke:#B91C1C,color:#7F1D1D,stroke-width:1.5px` | 学习失败、校验异常、硬件保护锁死 |
| **求和点 / 信号节点** | `node` | `fill:#FFFFFF,stroke:#0F172A,color:#0F172A,stroke-width:1.5px` | 闭环加减求和节点、分叉汇合点 |

## 2. 节点排版、形状语义与 7 条细节打磨铁律

### 2.1 节点微文案硬边界
- **严格最多 2 行（最多 1 个 `<br/>`）**：采用“**加粗模块名** + `<br/>` + 简短参数/动作”结构；**严禁出现 3 行文本，严禁把完整代码表达式或长数学公式塞进方框**（例如不要把 `k = (h*a+trunc(NF6))%512` 塞进节点，只写 `正弦查表计算<br/>Float32 乘法`）。
- **单行宽度红线**：每行不超过 **12–14 个汉字**（或 **24 个半角字符**）。
- **菱形极简原则**：Mermaid 菱形 `{...}` 面积随字数平方膨胀，**菱形内严禁换行，且不超过 6 个汉字 / 12 个半角字符**（例如写 `{"空桶?"}`、`{"γ ≥ 10?"}`、`{"h ≤ 12?"}`，绝不写 2 行中文长问句）。
- **六边形慎用**：六边形 `{{...}}` 两端尖角极占宽度，仅允许放 ≤ 6 字的单行短标签（如 `{{"NF[3]"}}`），否则改用圆角矩形。
- **边标签精简**：箭头文字不超过 **6–8 个汉字**，紧贴求和点 `(("+"))` 的输入边标签不超过 6 个半角字符（如 `|"u6"`、`|"c204"`），避免与小圆节点文字重叠。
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
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'PingFang SC, Microsoft YaHei, sans-serif', 'fontSize': '13px', 'lineColor': '#475569', 'clusterBkg': '#F8FAFC', 'clusterBorder': '#CBD5E1', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'basis', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 16}}}%%
flowchart TB
    subgraph HOST["主机离线侧"]
        direction LR
        H1("<b>采集审核</b><br/>Ch 9 / Ch 6") --> H2("<b>共用学习</b><br/>512 桶 + Smooth")
        H2 --> H3("<b>参数生成</b><br/>NT 表 / NF 正弦")
        H3 --> H4("<b>范围与读回</b><br/>安全下发")
    end

    subgraph DRIVE["驱动器实时侧"]
        direction LR
        D1("<b>位置 / 速度环</b><br/>控制器前馈") -->|"u6"| D2(("+"))
        D4[("<b>电角度</b><br/>Ch 9")] --> D5("<b>补偿引擎</b><br/>NF[3] 切换")
        D5 -->|"c204"| D2
        D2 -->|"u111"| D3("<b>电流环与电机</b><br/>PWM 执行")
    end

    H4 -->|"写参校验"| D5
    D3 -.->|"录波回传"| H1

    classDef sw fill:#EFF6FF,stroke:#1D4ED8,color:#0F172A,stroke-width:1.5px
    classDef hw fill:#F0FDFA,stroke:#0F766E,color:#0F172A,stroke-width:1.5px
    classDef data fill:#F8FAFC,stroke:#475569,color:#0F172A,stroke-width:1.5px
    classDef node fill:#FFFFFF,stroke:#0F172A,color:#0F172A,stroke-width:1.5px
    class H1,H2,H3,H4 sw
    class D1,D3,D5 hw
    class D4 data
    class D2 node
```

### 3.2 分阶段与平衡双路径算法流水线（短菱形 + 均衡子图）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'PingFang SC, Microsoft YaHei, sans-serif', 'fontSize': '13px', 'lineColor': '#475569', 'clusterBkg': '#F8FAFC', 'clusterBorder': '#CBD5E1', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'basis', 'nodeSpacing': 38, 'rankSpacing': 44, 'padding': 16}}}%%
flowchart TB
    IN(["<b>正反向录波</b><br/>Ch 9 / Ch 6"]) --> P1

    subgraph PRE["阶段 1：共用预处理"]
        direction LR
        P1("<b>裁边分桶</b><br/>512 角桶") --> P2{"空桶?"}
        P2 -->|"锚点不足"| E1(["<b>学习失败</b><br/>保留旧参"])
        P2 -->|"完整/插值"| P3("<b>半和去 DC</b><br/>原版 Smooth")
    end

    subgraph PATH_A["阶段 2A：表式路径"]
        direction TB
        A1("<b>两点合并</b><br/>512 -> 256 项") --> A2("<b>标尺舍入</b><br/>RoundEven 5 位")
        A2 --> A3[("<b>下发 NT 表</b><br/>Float32 读回")]
    end

    subgraph PATH_B["阶段 2B：正弦路径"]
        direction TB
        B1("<b>原版 FFT</b><br/>1..255 阶选频") --> B2{"γ ≥ 10?"}
        B2 -->|"否"| E2(["<b>终止拟合</b><br/>保持原参"])
        B2 -->|"是"| B3("<b>A33 拟合</b><br/>幅值与相移")
        B3 --> B4[("<b>范围校验下发</b><br/>NF[5] ∈ 0..12")]
    end

    P3 --> A1
    P3 --> B1

    classDef io fill:#F8FAFC,stroke:#475569,color:#0F172A,stroke-width:1.5px
    classDef sw fill:#EFF6FF,stroke:#1D4ED8,color:#0F172A,stroke-width:1.5px
    classDef hw fill:#F0FDFA,stroke:#0F766E,color:#0F172A,stroke-width:1.5px
    classDef gate fill:#FFFBEB,stroke:#B45309,color:#0F172A,stroke-width:1.5px
    classDef err fill:#FEF2F2,stroke:#B91C1C,color:#7F1D1D,stroke-width:1.5px
    class IN,A3,B4 io
    class P1,P3,B1,B3 sw
    class A1,A2 hw
    class P2,B2 gate
    class E1,E2 err
```

### 3.3 扁平化时序图（`sequenceDiagram` + `autonumber`，禁嵌套 `alt`）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'PingFang SC, Microsoft YaHei, sans-serif', 'fontSize': '13px', 'actorBkg': '#EFF6FF', 'actorBorder': '#1D4ED8', 'actorTextColor': '#0F172A', 'signalColor': '#334155', 'noteBkgColor': '#FFFBEB', 'noteBorderColor': '#D97706', 'noteTextColor': '#0F172A'}}}%%
sequenceDiagram
    autonumber
    participant Exec as 主机执行器
    participant Alg as 算法模块
    participant Drv as 驱动器

    Exec->>Drv: 备份原参数并写 NF[3] = 0 关闭注入
    Exec->>Drv: 正反向运动采集 Ch 9 / Ch 6
    Exec->>Alg: 数据审核后调用 learn_table / learn_sine
    Alg-->>Exec: 返回数值意图、命令文本与范围检查

    opt 学习失败或 NF[5] 越界
        Exec->>Drv: 保持关闭并恢复原备份（终止流程）
    end

    Exec->>Drv: 逐项写入 NT / NF 并读回核对 Float32
    opt 任意项写入或读回异常
        Exec->>Drv: 写 NF[3] = 0 并用原命令文本回退
    end

    Exec->>Drv: 写 NF[3] = 6 或 5 启用补偿并执行 Verify
```

### 3.4 状态机（`stateDiagram-v2`）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'PingFang SC, Microsoft YaHei, sans-serif', 'fontSize': '13px', 'primaryColor': '#EFF6FF', 'primaryBorderColor': '#1D4ED8', 'primaryTextColor': '#0F172A', 'lineColor': '#475569'}}}%%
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
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'PingFang SC, Microsoft YaHei, sans-serif', 'fontSize': '13px', 'lineColor': '#475569', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'stepAfter', 'nodeSpacing': 42, 'rankSpacing': 48, 'padding': 16}}}%%
flowchart LR
    REF(["<b>速度参考</b><br/>ω*"]) -->|"+"| SUM1(("+ / -"))
    SUM1 --> CTRL("<b>反馈控制器 C</b><br/>输出: A")
    CTRL -->|"u_c"| SUM2(("+"))
    COMP(["<b>补偿前馈 c</b><br/>Ch 204"]) -->|"+"| SUM2
    SUM2 -->|"u_c + c"| PLANT("<b>被控对象 P</b><br/>输入: A")
    PLANT --> SUM3(("+"))
    DIST(["<b>机械扰动</b><br/>D · τ_d"]) -->|"+"| SUM3
    SUM3 --> OUT(["<b>实际速度</b><br/>ω"])
    OUT -.->|"速度负反馈 (-)"| SUM1

    classDef io fill:#F8FAFC,stroke:#475569,color:#0F172A,stroke-width:1.5px
    classDef sw fill:#EFF6FF,stroke:#1D4ED8,color:#0F172A,stroke-width:1.5px
    classDef hw fill:#F0FDFA,stroke:#0F766E,color:#0F172A,stroke-width:1.5px
    classDef comp fill:#FFFBEB,stroke:#B45309,color:#0F172A,stroke-width:1.5px
    classDef node fill:#FFFFFF,stroke:#0F172A,color:#0F172A,stroke-width:1.5px
    class REF,DIST,OUT io
    class CTRL sw
    class PLANT hw
    class COMP comp
    class SUM1,SUM2,SUM3 node
```
