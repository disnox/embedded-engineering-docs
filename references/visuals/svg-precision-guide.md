# 精密工程 SVG

需要按比例画位宽、时间、容量或反馈路径时，使用独立 SVG 或离线 HTML 中的内联 SVG。核对项目输入，参考[工程图例](../../assets/figures/README.md)的结构和标注方法。以下示例均用于说明表示方法。

## 寄存器、协议和内存

用 `python scripts/render_diagram.py bitfield fields.json --out assets/fields.svg` 从 `bits` 和 `fields` 生成位域。字段提供 `msb`、`lsb`、`name`、`access`，可加 `desc`。先核对位序、保留位、写入语义和复位条件。宽度取 `(msb - lsb + 1) / bits` 乘以可用绘图宽度。保留位用斜纹。窄字段的全称和访问方式放在引线端或图外字段表。

[图 04](../../assets/figures/04.svg)标访问语义，[图 18](../../assets/figures/18.svg)标字节偏移，[图 19](../../assets/figures/19.svg)以时间份额定位采样点，[图 20](../../assets/figures/20.svg)按各自地址空间对齐起点。未确定平台时只用相对偏移。下图的 8 位字段是 3 位与 5 位的示例。

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 98" role="img" aria-label="八位字段示例，高三位为类型，低五位为长度">
  <rect width="360" height="98" fill="#FFFFFF"/>
  <path d="M20 34H340V76H20Z M140 34V76" stroke="#17222A" fill="none"/>
  <text x="20" y="24" fill="#4E6069" font-size="13">7</text>
  <text x="128" y="24" fill="#4E6069" font-size="13">5</text>
  <text x="145" y="24" fill="#4E6069" font-size="13">4</text>
  <text x="332" y="24" fill="#4E6069" font-size="13">0</text>
  <text x="80" y="60" text-anchor="middle" fill="#17222A" font-size="15">TYPE</text>
  <text x="240" y="60" text-anchor="middle" fill="#15556B" font-size="15">LENGTH</text>
</svg>
```

## 控制回路与信号流

用 `python scripts/render_diagram.py control-loop loop.json --out assets/loop.svg` 绘制控制链。`input` 和 `output` 提供 `symbol`，`blocks` 按运行顺序给出 `title`、`sub` 和 `in_label`。需要时加 `feedforward` 与 `feedback`。变量 `i_q` 会排成下标。标清求和点极性、注入位置、传递函数与单位。反馈引出点用实心点，分支沿外侧返回。完整例见[图 05](../../assets/figures/05.svg)。

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 126" role="img" aria-label="单位负反馈示意，输出沿下方返回求和点">
  <rect width="360" height="126" fill="#FFFFFF"/>
  <defs><marker id="loop-tip" orient="auto" markerWidth="7" markerHeight="7" refX="6" refY="3"><path d="M0 0L6 3L0 6Z" fill="#17222A"/></marker></defs>
  <circle cx="80" cy="44" r="13" stroke="#17222A" fill="none"/>
  <rect x="145" y="23" width="100" height="42" stroke="#17222A" fill="none"/>
  <g stroke="#17222A" fill="none" marker-end="url(#loop-tip)">
    <path d="M20 44H67"/><path d="M93 44H145"/><path d="M245 44H340"/><path d="M283 44V100H80V57"/>
  </g>
  <circle cx="283" cy="44" r="3" fill="#17222A"/>
  <text x="54" y="34" fill="#17222A" font-size="15">+</text>
  <text x="88" y="74" fill="#17222A" font-size="15">−</text>
  <text x="195" y="49" text-anchor="middle" fill="#15556B" font-size="16">G(s)</text>
  <text x="25" y="33" fill="#17222A" font-size="14">r</text>
  <text x="315" y="33" fill="#17222A" font-size="14">y</text>
</svg>
```

## 接口和测量

按[图 15](../../assets/figures/15.svg)至[图 17](../../assets/figures/17.svg)区分总线、接线和台架。画出实际引脚、端接、连接点和参考端，跨线处留桥或断口。线条与文字保持间隙，灰度下能辨别交叉与连接。运行 `python scripts/lint_visuals.py assets/fields.svg assets/loop.svg`，再核对箭头、比例和来源。
