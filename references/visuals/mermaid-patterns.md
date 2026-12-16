# Markdown 中的 Mermaid 图

只在仓库预览器支持的情况下，用 Mermaid 表达消息顺序、状态和简单逻辑。位宽、指针位置、硬件测点和带时间比例的图用独立 SVG。通过 `python scripts/render_diagram.py mermaid-theme --sync guide.md --in-place` 同步样式头。样式头不改变节点文案和边的条件，手写的 classDef 需另外核对。

一条连线表达一种关系，条件写在边上。状态机标出触发事件与恢复路径，握手用同一层级的 opt 或 alt 表示超时和错误。跨域回边拥挤时拆成两图。同一张图只保留一个需要突出的路径或事件。

## 图例

### 1 双域分层交互架构图（外层 `TB` + 子图内 `LR`，杜绝回边坍塌）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, sans-serif', 'fontSize': '14px', 'primaryColor': '#FFFFFF', 'primaryTextColor': '#17222A', 'primaryBorderColor': '#4E6069', 'lineColor': '#17222A', 'secondaryColor': '#FFFFFF', 'tertiaryColor': '#FFFFFF', 'clusterBkg': '#FFFFFF', 'clusterBorder': '#66717A', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'stepAfter', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 12}}}%%
flowchart TB
    subgraph HOST["主机离线侧"]
        direction LR
        H1("采集审核<br/>双通道对齐") --> H2("离线辨识<br/>分段滤波")
        H2 --> H3("参数生成<br/>查表 / 谐波")
        H3 --> H4("范围与读回<br/>安全下发")
    end

    subgraph DRIVE["驱动器实时侧"]
        direction LR
        D1("位置 / 速度环<br/>控制器前馈") -->|"u_ctrl"| D2(("+"))
        D4[("反馈源<br/>传感输入")] --> D5("前馈补偿<br/>模式切换")
        D5 -->|"u_ff"| D2
        D2 -->|"u_sum"| D3("电流环与电机<br/>PWM 执行")
    end

    H4 -->|"写参校验"| D5
    D3 -.->|"录波回传"| H1

    classDef sw fill:#FFFFFF,stroke:#4E6069,color:#17222A,stroke-width:1.15px
    classDef hw fill:#FFFFFF,stroke:#4E6069,color:#17222A,stroke-width:1.15px
    classDef data fill:#FFFFFF,stroke:#4E6069,color:#17222A
    classDef focus fill:#003366,stroke:#003366,color:#FFFFFF,stroke-width:1.5px
    class H1,H2,H3,H4 sw
    class D1,D3,D5 hw
    class D4 data
    class D2 focus
```

### 2 分阶段与平衡双路径算法流水线（短菱形 + 均衡子图）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, sans-serif', 'fontSize': '14px', 'primaryColor': '#FFFFFF', 'primaryTextColor': '#17222A', 'primaryBorderColor': '#4E6069', 'lineColor': '#17222A', 'secondaryColor': '#FFFFFF', 'tertiaryColor': '#FFFFFF', 'clusterBkg': '#FFFFFF', 'clusterBorder': '#66717A', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'stepAfter', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 12}}}%%
flowchart TB
    IN(["双向采样<br/>基准与反馈"]) --> P1

    subgraph PRE["阶段 1：共用预处理"]
        direction LR
        P1("裁边分桶<br/>512 角桶") --> P2{"空桶?"}
        P2 -->|"锚点不足"| E1(["学习失败<br/>保留旧参"])
        P2 -->|"完整/插值"| P3("半和去 DC<br/>平滑滤波")
    end

    subgraph PATH_A["阶段 2A：表式路径"]
        direction TB
        A1("两点合并<br/>512 -> 256 项") --> A2("标尺舍入<br/>RoundEven 5 位")
        A2 --> A3[("下发查表<br/>Float32 读回")]
    end

    subgraph PATH_B["阶段 2B：正弦路径"]
        direction TB
        B1("频谱分析<br/>1..255 阶选频") --> B2{"γ ≥ 10?"}
        B2 -->|"否"| E2(["终止拟合<br/>保持原参"])
        B2 -->|"是"| B3("谐波拟合<br/>幅值与相移")
        B3 --> B4[("范围校验下发<br/>参数边界核对")]
    end

    P3 --> A1
    P3 --> B1

    classDef data fill:#FFFFFF,stroke:#4E6069,color:#17222A
    classDef sw fill:#FFFFFF,stroke:#4E6069,color:#17222A,stroke-width:1.15px
    classDef hw fill:#FFFFFF,stroke:#4E6069,color:#17222A,stroke-width:1.15px
    classDef gate fill:#FFFFFF,stroke:#003366,color:#17222A
    classDef focus fill:#003366,stroke:#003366,color:#FFFFFF,stroke-width:1.5px
    classDef err fill:#FFFFFF,stroke:#8B171C,color:#8B171C
    class IN,A3,B4 data
    class P1,P3,B1,B3 sw
    class A1,A2 hw
    class P2 focus
    class B2 gate
    class E1,E2 err
```

### 3 扁平化时序图（`sequenceDiagram` + `autonumber`，禁嵌套 `alt`）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, sans-serif', 'fontSize': '14px', 'actorBkg': '#FFFFFF', 'actorBorder': '#4E6069', 'actorTextColor': '#17222A', 'signalColor': '#17222A', 'noteBkgColor': '#FFFFFF', 'noteBorderColor': '#66717A', 'noteTextColor': '#17222A'}}}%%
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

### 4 状态机（`stateDiagram-v2`）

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, sans-serif', 'fontSize': '14px', 'primaryColor': '#FFFFFF', 'primaryTextColor': '#17222A', 'primaryBorderColor': '#4E6069', 'lineColor': '#17222A', 'secondaryColor': '#FFFFFF', 'tertiaryColor': '#FFFFFF', 'clusterBkg': '#FFFFFF', 'clusterBorder': '#66717A', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'stepAfter', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 12}}}%%
stateDiagram-v2
    [*] --> Idle: 上电复位
    Idle --> Running: 初始化完成且使能外设
    Running --> ErrorWarning: 错误计数达告警阈值
    ErrorWarning --> Running: 连续成功且计数回落
    ErrorWarning --> FaultLocked: 超限或硬件保护触发
    FaultLocked --> Idle: 满足前提后执行软复位
```

### 5 内联控制闭环与前馈注入框图（仅简要逻辑）

用于单文件交付场景，确保打开 `.md` 即可直接看到清晰的控制闭环图（使用 `stepAfter` 正交折线 + 独立圆形求和点 + 虚线反馈回路）：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'Microsoft YaHei, PingFang SC, sans-serif', 'fontSize': '14px', 'primaryColor': '#FFFFFF', 'primaryTextColor': '#17222A', 'primaryBorderColor': '#4E6069', 'lineColor': '#17222A', 'secondaryColor': '#FFFFFF', 'tertiaryColor': '#FFFFFF', 'clusterBkg': '#FFFFFF', 'clusterBorder': '#66717A', 'edgeLabelBackground': '#FFFFFF'}, 'flowchart': {'curve': 'stepAfter', 'nodeSpacing': 40, 'rankSpacing': 48, 'padding': 12}}}%%
flowchart LR
    REF(["速度参考<br/>ω*"]) -->|"+"| SUM1(("+ / -"))
    SUM1 --> CTRL("反馈控制器 C<br/>输出: A")
    CTRL -->|"u_c"| SUM2(("+"))
    COMP(["补偿前馈 c<br/>前馈注入"]) -->|"+"| SUM2
    SUM2 -->|"u_c + c"| PLANT("被控对象 P<br/>输入: A")
    PLANT --> SUM3(("+"))
    DIST(["机械扰动<br/>D · τ_d"]) -->|"+"| SUM3
    SUM3 --> OUT(["实际速度<br/>ω"])
    OUT -.->|"速度负反馈 (-)"| SUM1

    classDef data fill:#FFFFFF,stroke:#4E6069,color:#17222A
    classDef sw fill:#FFFFFF,stroke:#4E6069,color:#17222A,stroke-width:1.15px
    classDef hw fill:#FFFFFF,stroke:#4E6069,color:#17222A,stroke-width:1.15px
    classDef gate fill:#FFFFFF,stroke:#003366,color:#17222A
    classDef node fill:#FFFFFF,stroke:#17222A,color:#17222A
    class REF,DIST,OUT data
    class CTRL sw
    class PLANT hw
    class COMP gate
    class SUM1,SUM2,SUM3 node
```
