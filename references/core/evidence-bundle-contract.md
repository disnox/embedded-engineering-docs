# 结构化实验证据包对接规范（D2 契约）

本规范定义 `embedded-engineering-docs` 作为独立文档技能，如何以只读方式承接上游台架、仿真或故障分诊流程产出的标准实验证据包，在不引入特定芯片或业务硬编码的前提下，保证测试报告、算法分析与故障根因诊断（RCA）的事实一致性与防越级门禁。

## 1. 标准证据包输入目录

当上游工具或独立 Skill 按实验编号落盘目录（例如 `experiments/EXP-YYYYMMDD-NNN/`）时，文档技能按以下映射直接提取事实与素材，严禁凭聊天记录二次转述：

| 证据包文件 | 角色定位 | 映射到文档的目标章节 | 关键防越级规则 |
| :--- | :--- | :--- | :--- |
| `experiment.yaml` | 版本、环境、参数、验证层次与剩余验证项 | 环境与版本锁定表、测试范围与未测边界 | 引用已有的 `experiment_id` 和 `firmware_commit`。离线层次严禁写成“实板通过” |
| `results.json`、`claims.json` | v1 用例结果与可选的结构化结论 | 单项结果、观测和未测范围 | 按实验与用例编号核对层次、状态和观测范围 |
| `metrics.json` | 确定性脚本计算的客观指标与硬约束判定 | 验证指标对比表、优化取舍说明 | 保留原始物理指标与测试条件，违反硬约束项不得隐藏 |
| `triage.json` | 故障分诊结论（`observations`、`hypotheses`、`next_checks`） | 故障 RCA 的现象观察、候选原因排序与下一步排查 | 三段结构完整映射；不把 `first_observed` 直接写为根因，不编造未校准概率 |
| `waveforms/*` | 真实示波器截图、逻辑分析仪抓包或导出曲线图 | 实测证据图注区 | 优先引用真实图片并附测试条件；若目录非空而正文零引用，门禁发出提醒 |

## 2. 最小追溯字段约定（`experiment.yaml`）

`experiment.yaml` 支持 JSON 对象和每行一个顶层键的扁平 YAML。数组写成单行 JSON。嵌套 YAML、锚点和多行标量需另行核对。下面是常见字段。

```yaml
experiment_id: EXP-20261128-001
board_id: "BOARD-REV-B"
hardware_revision: "B1"
firmware_commit: "a1b2c3d4"
diagram_revision: "v1.2"
diagram_sha256: "9f86d081..."
fault_catalog_version: "1.2.0"
protection_policy_version: "1.0.0"
fault_episode_ids: []
verification_level: "SIL_OFFLINE"
remaining_validation: ["目标机时序预算核验", "实机满载阶跃回归"]
```

- `host` 和 `OFFLINE_HOST_AND_CROSS_BUILD` 表示主机，`simulation` 和 `SIL_OFFLINE` 表示仿真。`OFFLINE`、`SIL`、`MIL`、`SYNTHETIC`、`MOCK` 也按离线层次检查。离线结果不能支撑实板或实机验证结论。
- **空故障集合边界**：当 `fault_episode_ids` 为空数组 `[]` 时，仅代表本次未关联到故障过程编号，不等同于“证明无漏采或零故障”，报告中不得据此作出绝对化保证。

## 3. 按需核对 v1 用例

普通文档无需证据目录。仅当 `results.json` 声明整数 `version` 为 1 并含 `cases` 时才核对用例。旧格式无需补字段。`claims.json` 可省略。

按 `experiment_id` 核对实验，按唯一的 `case_id` 对应结果和声明。两份用例清单应一致，顺序不限。声明的 `level` 应与实验层次一致，`status` 原样保留 `pass`、`fail`、`blocked` 或 `not_run`。声明的 `observations` 只能取自该用例各条 `evidence[].observations` 的并集。`BOARD_INTERNAL` 归入 `board`，观测还受 `allowed_observations` 限制。

脚本能比对“用例 `freshness`，结果 `pass`”这类带反引号的固定写法。它只排除部分明确的否定句。表格、转述、条件句和其他自由表述仍需人工核对。脚本不校验文件哈希、采样时窗或业务判据。

## 4. 分诊结果映射规则（`triage.json`）

撰写故障根因诊断（RCA）或异常分析报告时，读取 `triage.json` 并保持三段硬隔离：

1. **`observations`（现象观察）**：逐条对应到时间戳、通道信号或故障事件记录，只陈述可复核事实。
2. **`hypotheses`（候选原因）**：按证据强弱列出候选假设及支持/排除依据，避免使用无统计校准的精确百分比。
3. **`next_checks`（下一步排查）**：列出最小区分实验、复测前提与安全回退条件，不将诊断结论直接写成自动复位授权。

## 5. 确定性门禁命令

在交付关联了实验证据包的 Markdown 文档前，使用 `--evidence-dir` 启动证据一致性联合校验：

```bash
python3 scripts/lint_embedded_doc.py <target.md> --evidence-dir <experiments/EXP-xxx>
```

校验脚本全部采用 Python 标准库实现，零外部依赖；当出现 `evidence-missing-experiment-id`、`evidence-missing-firmware-commit` 或 `evidence-level-escalation` 阻断错误时，必须补齐引用或降格表述后重新校验直至退出码为 0。
