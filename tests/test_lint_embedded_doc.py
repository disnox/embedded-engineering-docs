#!/usr/bin/env python3
"""Unit tests and 4-mode cross-family regression checks for embedded-engineering-docs."""

from __future__ import annotations

import json

import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

import lint_embedded_doc as linter  # noqa: E402
import unwrap_md_paragraphs as unwrapper  # noqa: E402


class TestLintEmbeddedDoc(unittest.TestCase):
    def _rules(
        self,
        text: str,
        doc_path: Path | None = None,
        *,
        asset_root: Path | None = None,
        warn_missing_assets: bool = False,
    ) -> list[tuple[str, str]]:
        return [
            (f.severity, f.rule)
            for f in linter.lint_markdown(
                text,
                doc_path=doc_path,
                asset_root=asset_root,
                warn_missing_assets=warn_missing_assets,
            )
        ]

    def test_unclosed_code_fence_is_error(self) -> None:
        doc = "# 标题\n\n```c\nint x = 0;\n"
        self.assertIn(("error", "unclosed-code-fence"), self._rules(doc))

    def test_table_column_mismatch_is_error(self) -> None:
        doc = "| A | B |\n| :--- | :--- |\n| 1 | 2 | 3 |\n"
        self.assertIn(("error", "table-column-mismatch"), self._rules(doc))

    def test_undeclared_placeholder_is_error_but_allowed_in_gap_section(self) -> None:
        bad = "# 设计\n\n最大电流为 TBD。\n"
        self.assertIn(("error", "undeclared-placeholder"), self._rules(bad))

        ok_gap = "## 资料缺口与待核实清单\n\n| 缺失项 | 说明 |\n| :--- | :--- |\n| 时钟树 | 待补充 |\n"
        self.assertNotIn(("error", "undeclared-placeholder"), self._rules(ok_gap))

    def test_broken_local_asset_and_warn_missing_assets_and_asset_root(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            assets = root / "assets"
            assets.mkdir()
            (assets / "wave.svg").write_text("<svg/>", encoding="utf-8")
            doc_path = root / "report.md"

            doc = (
                "# 测试报告\n\n"
                "如图 1 和图 2 所示。\n\n"
                "![图 1：示波器实测波形](assets/wave.svg)\n"
                "![图 2：缺失框图](assets/missing.svg)\n"
            )
            rules = self._rules(doc, doc_path=doc_path)
            self.assertIn(("error", "broken-local-asset"), rules)
            self.assertIn(("warning", "concept-as-measured"), rules)

            # Offline rewrite mode downgrades broken-local-asset to warning
            warn_rules = self._rules(doc, doc_path=doc_path, warn_missing_assets=True)
            self.assertIn(("warning", "broken-local-asset"), warn_rules)
            self.assertNotIn(("error", "broken-local-asset"), warn_rules)

            # Custom asset_root resolves assets in another directory
            other_dir = root / "elsewhere"
            other_dir.mkdir()
            (other_dir / "assets").mkdir()
            (other_dir / "assets" / "wave.svg").write_text("<svg/>", encoding="utf-8")
            (other_dir / "assets" / "missing.svg").write_text("<svg/>", encoding="utf-8")
            root_rules = self._rules(doc, doc_path=doc_path, asset_root=other_dir)
            self.assertNotIn(("error", "broken-local-asset"), root_rules)

    def test_unbacked_measured_pass_section_scoped(self) -> None:
        bad = "# 测试报告\n\n所有功能均已实测通过。\n"
        self.assertIn(("error", "unbacked-measured-pass"), self._rules(bad))

        # Mentioning 版本号 in an unrelated section should NOT silently exempt another section
        unrelated = (
            "# 模块说明\n\n"
            "## 1. 背景\n\n协议版本号定义见头字节。\n\n"
            "## 2. 结论\n\n全部功能已实测通过。\n"
        )
        self.assertIn(("error", "unbacked-measured-pass"), self._rules(unrelated))

        # Locking firmware version in a baseline/environment section validates downstream results
        good_baseline = (
            "# 测试报告\n\n"
            "## 1. 目标平台与版本基线\n\n固件版本：`v1.2.0`（Commit `a1b2c3d`），测试条件：25 °C。\n\n"
            "## 2. 实机结果\n\n满载收发 10 万帧实测通过。\n"
        )
        self.assertNotIn(("error", "unbacked-measured-pass"), self._rules(good_baseline))

    def test_mermaid_unescaped_label_and_unquoted_node_counting(self) -> None:
        bad = "```mermaid\nflowchart LR\n  A[DMA 控制器 (Ch0)] --> B[FIFO]\n```\n"
        self.assertIn(("warning", "mermaid-unescaped-label"), self._rules(bad))

        good = '```mermaid\nflowchart LR\n  A["DMA 控制器 (Ch0)"] --> B["FIFO"]\n```\n'
        self.assertNotIn(("warning", "mermaid-unescaped-label"), self._rules(good))

        # Unquoted flowchart with 16 nodes must still trigger too-many-nodes and unstyled
        unquoted_edges = "\n".join(f"  N{i}[Node{i}] --> N{i + 1}[Node{i + 1}]" for i in range(1, 16))
        unquoted = f"```mermaid\nflowchart LR\n{unquoted_edges}\n```\n"
        u_rules = set(self._rules(unquoted))
        self.assertIn(("warning", "mermaid-too-many-nodes"), u_rules)
        self.assertIn(("style", "mermaid-unstyled-flowchart"), u_rules)

    def test_mermaid_aesthetics_and_complexity_checks(self) -> None:
        nodes = "\n".join(f'  N{i}["节点 {i}"] --> N{i + 1}["节点 {i + 1}"]' for i in range(1, 16))
        ugly = (
            "```mermaid\nflowchart TD\n"
            '  N0["这是一个非常非常长没有换行的节点标签会撑爆整个画布宽度"] --> N1\n'
            f"{nodes}\n"
            '  N1 -->|"这是一个过长的箭头说明文字应该精简"| N2\n'
            "```\n"
        )
        rules = set(self._rules(ugly))
        self.assertIn(("warning", "mermaid-too-many-nodes"), rules)
        self.assertIn(("style", "mermaid-long-node-label"), rules)
        self.assertIn(("style", "mermaid-long-edge-label"), rules)
        self.assertIn(("style", "mermaid-unstyled-flowchart"), rules)

        pretty = (
            "```mermaid\n"
            "%%{init: {'theme': 'base'}}%%\n"
            "flowchart TB\n"
            '  A("<b>输入校验</b><br/>双通道对齐") -->|"通过"| B("<b>核心计算</b><br/>输出参数")\n'
            "  classDef sw fill:#EFF6FF,stroke:#1D4ED8\n"
            "  class A,B sw\n"
            "```\n"
        )
        self.assertEqual(self._rules(pretty), [])

    def test_orphan_figure_detection(self) -> None:
        orphan = (
            "# 架构\n\n"
            "```mermaid\nflowchart LR\n  A[\"输入\"] --> B[\"输出\"]\n```\n\n"
            "*图 1：未被引用的框图（示意图）*\n"
        )
        self.assertIn(("warning", "orphan-figure"), self._rules(orphan))

        cited = (
            "# 架构\n\n"
            "系统架构如图 1 所示。\n\n"
            "```mermaid\nflowchart LR\n  A[\"输入\"] --> B[\"输出\"]\n```\n\n"
            "*图 1：被引用的框图（示意图）*\n"
        )
        self.assertNotIn(("warning", "orphan-figure"), self._rules(cited))

    def test_latex_math_protection_and_numeric_backticks_and_unit_spacing(self) -> None:
        math_doc = (
            "# 算法推导\n\n"
            "在区间 $0 \\le k < 512$ 内，误差定义为：\n\n"
            "$$\n"
            "A_2 = \\frac{2}{256} \\left| \\sum_{i=0}^{255} v_i \\right|\n"
            "$$\n"
        )
        self.assertEqual(self._rules(math_doc), [])

        noisy_table = (
            "| 速度 | 降低 | 变化 |\n"
            "| ---: | ---: | ---: |\n"
            "| `10000` | `47.80%` | `+20.94%` |\n"
        )
        self.assertIn(("style", "numeric-backtick-overuse"), self._rules(noisy_table))

        glued_unit = "# 采样\n\n本轮采用 7ms 间隔采集 10000count/s 工况。\n"
        self.assertIn(("style", "unit-spacing"), self._rules(glued_unit))

    def test_ai_label_list_smell_and_internal_meta_leak(self) -> None:
        doc = (
            "## 1.1 基线（L3 实现层锁定）\n\n"
            "本文覆盖主机复现（证据等级 E2）。\n\n"
            "- **采集与学习禁区**：必须采集通道 6。\n"
            "- **生效判定禁区**：不能用通道 204 判断。\n"
            "- **物理含义边界**：不能唯一分离磁齿槽。\n"
        )
        rules = set(self._rules(doc))
        self.assertIn(("style", "ai-label-list-smell"), rules)
        self.assertIn(("style", "internal-meta-leak"), rules)

    def test_ai_flavor_and_quote_style_and_inline_disable(self) -> None:
        doc = (
            "值得一提的是，系统不仅稳定，更能赋能业务。\n"
            '这里用了"直引号"和「直角引号」，采样点为 87.5 %。\n'
            "值得一提的是，这一行被豁免。 <!-- doc-lint-disable-line -->\n"
        )
        findings = linter.lint_markdown(doc)
        ai_lines = [f.line for f in findings if f.rule == "ai-flavor-phrase"]
        self.assertIn(1, ai_lines)
        self.assertNotIn(3, ai_lines)
        rules = {(f.severity, f.rule) for f in findings}
        self.assertIn(("style", "quote-style-consistency"), rules)
        self.assertIn(("style", "percent-spacing"), rules)

    def test_protected_code_zones_not_flagged(self) -> None:
        doc = (
            "# 模块技术说明\n\n"
            "调用 `drv_set_mode(\"AUTO\")` 时，采样点应保持 87.5%，并检查 `CTRL_REG1[3:0]`。\n\n"
            "```c\n"
            "// TODO: internal vendor macro\n"
            'const char *msg = "值得一提的是";\n'
            "```\n"
        )
        findings = linter.lint_markdown(doc)
        self.assertEqual(findings, [])

    def test_unwrap_md_paragraphs_preserves_structures(self) -> None:
        src = (
            "# 标题\n\n"
            "这是一段被硬换行的\n"
            "中文工程说明。\n\n"
            "- 列表项一\n"
            "- 列表项二\n\n"
            "```c\n"
            "int a = 1;\n"
            "int b = 2;\n"
            "```\n"
        )
        expected = (
            "# 标题\n\n"
            "这是一段被硬换行的中文工程说明。\n\n"
            "- 列表项一\n"
            "- 列表项二\n\n"
            "```c\n"
            "int a = 1;\n"
            "int b = 2;\n"
            "```\n"
        )
        self.assertEqual(unwrapper.unwrap_markdown(src), expected)

    def test_four_mode_cross_family_regression(self) -> None:
        """Verify 4 cross-family adversarial fixtures (Write / Rewrite / Proofread / Review)."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            assets = root / "assets"
            assets.mkdir()
            (assets / "mem-map.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40"/>',
                encoding="utf-8",
            )

            # 1. Write (Architecture spec): clean doc passes with zero findings
            arch_doc = (
                "# 通信中间件架构说明\n\n"
                "## 限制与前提\n\n"
                "当前版本不支持热插拔与多核并发访问同一通道；ISR 上下文仅允许调用非阻塞入队接口。\n\n"
                "## 分层架构\n\n"
                "如图 1 所示，驱动层与硬件抽象层通过统一回调接口解耦；共享内存布局见图 2。\n\n"
                "```mermaid\n"
                "flowchart TB\n"
                '  A["应用层 (Task)"] --> B["驱动层 (RingBuf)"]\n'
                '  B --> C["HAL 接口"]\n'
                "```\n\n"
                "*图 1：通信中间件分层架构（示意图）*\n\n"
                "![图 2：共享内存分区示意图](assets/mem-map.svg)\n"
            )
            arch_path = root / "arch.md"
            self.assertEqual(linter.lint_markdown(arch_doc, doc_path=arch_path), [])

            # 2. Rewrite (AI-flavored draft): catches AI cliches & ASCII box
            ai_draft = (
                "# 驱动说明\n\n"
                "随着物联网快速发展，值得一提的是该模块不仅可靠，更能赋能上层应用。\n\n"
                "```\n"
                "+-------+    +-------+\n"
                "|  MCU  |--->|  PHY  |\n"
                "+-------+    +-------+\n"
                "```\n"
            )
            ai_rules = {r for _, r in self._rules(ai_draft)}
            self.assertIn("ai-flavor-phrase", ai_rules)
            self.assertIn("ascii-box-diagram", ai_rules)

            # 3. Proofread (Reference manual): catches quote & percent spacing, preserves register symbols
            ref_doc = (
                "# 模块技术说明\n\n"
                '寄存器 `CTRL_REG1[3:0]` 控制「自动重传」模式，占空比上限为 90 %。\n'
            )
            ref_rules = {r for _, r in self._rules(ref_doc)}
            self.assertIn("quote-style-consistency", ref_rules)
            self.assertIn("percent-spacing", ref_rules)

            # 4. Review (Flawed test report): blocks unbacked pass + broken asset + SVG fake waveform
            flawed_report = (
                "# 通讯压力测试报告\n\n"
                "全部用例均已实测通过，待测细节 TBD。\n\n"
                "![图 1：示波器实测波形](assets/mem-map.svg)\n"
                "![图 2：台架实拍](assets/not-exist.png)\n"
            )
            rep_rules = set(self._rules(flawed_report, doc_path=root / "rep.md"))
            self.assertIn(("error", "unbacked-measured-pass"), rep_rules)
            self.assertIn(("error", "undeclared-placeholder"), rep_rules)
            self.assertIn(("error", "broken-local-asset"), rep_rules)
            self.assertIn(("warning", "concept-as-measured"), rep_rules)



    def test_mermaid_detail_rules_multiline_diamond_nested_alt_linear_curve(self) -> None:
        bad_flow = (
            "```mermaid\n"
            "%%{init: {'theme': 'base', 'flowchart': {'curve': 'linear'}}}%%\n"
            "flowchart TB\n"
            "  subgraph S[\"阶段\"]\n"
            '    A("<b>三行节点</b><br/>第二行<br/>第三行公式") --> B{"这是一个过长的<br/>两行菱形判断？"}\n'
            "  end\n"
            "```\n"
        )
        rules = set(self._rules(bad_flow))
        self.assertIn(("style", "mermaid-multiline-node"), rules)
        self.assertIn(("style", "mermaid-bloated-diamond"), rules)
        self.assertIn(("style", "mermaid-linear-curve"), rules)

        bad_seq = (
            "```mermaid\n"
            "sequenceDiagram\n"
            "  A->>B: 请求\n"
            "  alt 正常\n"
            "    A->>B: 写入\n"
            "    alt 失败\n"
            "      A->>B: 回退\n"
            "    end\n"
            "  end\n"
            "```\n"
        )
        self.assertIn(("warning", "mermaid-nested-alt"), self._rules(bad_seq))



    def test_evidence_bundle_consistency_and_offline_escalation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ev_dir = Path(tmp) / "EXP-20261128-001"
            (ev_dir / "waveforms").mkdir(parents=True)
            (ev_dir / "waveforms" / "step_resp.png").write_bytes(b"PNG")
            (ev_dir / "experiment.json").write_text(
                json.dumps(
                    {
                        "format": "embedded-exp-v2",
                        "version": 2,
                        "experiment_id": "EXP-20261128-001",
                        "kind": "verification",
                        "level": "simulation",
                        "baseline": {"firmware_commit": "a1b2c3d4e5f6"},
                        "conditions": {},
                        "remaining_validation": ["实板测试"],
                        "fault_episode_ids": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (ev_dir / "triage.json").write_text(
                json.dumps(
                    {
                        "observations": ["速度跌落 120 rpm"],
                        "hypotheses": ["热降额触发转矩限幅"],
                        "next_checks": ["核查母线电流与温度通道"],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            bad_doc = "# 测试报告\n\n本次离线实验已实板通过，且证明无漏采。\n"
            findings = linter.lint_markdown(bad_doc, evidence_dir=ev_dir)
            rules = {f.rule for f in findings}
            self.assertIn("evidence-missing-experiment-id", rules)
            self.assertIn("evidence-missing-firmware-commit", rules)
            self.assertIn("evidence-level-escalation", rules)
            self.assertIn("evidence-empty-fault-episode-overclaim", rules)
            self.assertIn("evidence-missing-triage-sections", rules)
            self.assertIn("evidence-unreferenced-waveform", rules)

            good_doc = (
                "# 离线分析与故障 RCA 报告\n\n"
                "实验编号 `EXP-20261128-001`，固件版本 `a1b2c3d4`，当前属于离线仿真验证（未实板测量）。\n\n"
                "## 现象观察\n\n速度出现跌落，如图 1 所示。\n\n"
                "![图 1：阶跃响应波形](waveforms/step_resp.png)\n\n"
                "## 候选原因\n\n疑似热降额触发限幅。\n\n"
                "## 下一步排查\n\n核查电流与温度通道。\n"
            )
            good_findings = linter.lint_markdown(
                good_doc,
                asset_root=ev_dir,
                evidence_dir=ev_dir,
            )
            good_ev_rules = {f.rule for f in good_findings if f.rule.startswith("evidence-")}
            self.assertEqual(good_ev_rules, set())


if __name__ == "__main__":
    unittest.main()
