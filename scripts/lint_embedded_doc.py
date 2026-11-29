#!/usr/bin/env python3
"""Zero-dependency linter for embedded engineering Markdown documents.

Severity levels:
  - error:   Hard blockers that must be resolved before delivery (exit code 1).
  - warning: Context, diagram, and engineering-rigor risks.
  - style:   De-AI-flavor, diagram/table aesthetics, and locked Chinese typography suggestions.

Inline exemption: append `<!-- doc-lint-disable-line -->` to any line to skip
line-level checks on that line.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

DISABLE_MARKER = "<!-- doc-lint-disable-line -->"

INLINE_CODE_RE = re.compile(r"`([^`\n]*)`")
INLINE_MATH_RE = re.compile(r"(?<!\\)\$(?!\$)[^$\n]+(?<!\\)\$")
MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
HTML_TAG_RE = re.compile(r"<[^>]+>")
MD_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")
PLACEHOLDER_RE = re.compile(
    r"(?<![A-Za-z0-9_])(TBD|TODO|FIXME|XXX)(?![A-Za-z0-9_])|\[待补充\]|\[待确认\]|\[待填写\]"
)
MEASURED_PASS_RE = re.compile(
    r"(实测通过|实板测试通过|上板验证通过|实测结果[:：]\s*通过|已通过实板验证)"
)
EVIDENCE_HINT_RE = re.compile(
    r"(Commit|commit|版本号|固件版本|板卡版本|执行日志|测试日志|测试条件|编译选项)"
)
BASELINE_HEADING_RE = re.compile(r"(环境|基线|版本|平台|配置|台架|验证|范围|元信息)")
MERMAID_UNESCAPED_NODE_RE = re.compile(
    r"""(?<!")\b[A-Za-z0-9_]+\[([^"\]]*[():/][^"\]]*)\]"""
)
MERMAID_FLOWCHART_HEADER_RE = re.compile(r"^(flowchart|graph)\s+(TB|TD|BT|RL|LR)\b", re.IGNORECASE)
MERMAID_NODE_DEF_RE = re.compile(
    r"""\b([A-Za-z][A-Za-z0-9_]*)\s*(?:\(\(\s*"([^"]*)"\s*\)\)|\(\[\s*"([^"]*)"\s*\]\)|\[\(\s*"([^"]*)"\s*\)\]|\{\{\s*"([^"]*)"\s*\}\}|\[\s*"([^"]*)"\s*\]|\(\s*"([^"]*)"\s*\)|\{\s*"([^"]*)"\s*\})"""
)
MERMAID_UNQUOTED_NODE_RE = re.compile(
    r"""\b([A-Za-z][A-Za-z0-9_]*)\s*(?:\(\([^)"]+\)\)|\(\[[^)"]+\]\)|\[\([^)"]+\)\]|\{\{[^)"]+\}\}|\[[^"\]]+\]|\([^)"]+\)|\{[^)"]+\})"""
)
MERMAID_EDGE_LABEL_RE = re.compile(r"""\|"([^"]+)"\|""")
MERMAID_KEYWORDS = {
    "subgraph", "classdef", "class", "style", "linkstyle", "click",
    "direction", "end", "flowchart", "graph", "tb", "td", "bt", "rl", "lr",
}
CONCEPT_MEASURED_ALT_RE = re.compile(r"(实测波形|示波器实测|实板波形|逻辑分析仪实测)")
ASCII_BOX_RE = re.compile(r"([┌┐└┘├┤┬┴┼─│]{3,}|\+[-=]{3,}\+)")
PERCENT_SPACE_RE = re.compile(r"\d\s+%")
UNIT_GLUE_RE = re.compile(
    r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?(?:ms|us|μs|ns|kHz|MHz|GHz|Mbps|kbps|count)(?![A-Za-z0-9_])"
)
PURE_NUMERIC_CODE_RE = re.compile(
    r"^[+\-−]?\d+(?:\.\d+)?(?:\s*[~～-]\s*[+\-−]?\d+(?:\.\d+)?)?(?:\s*(?:%|ms|us|μs|ns|s|Hz|kHz|MHz|GHz|A|mA|V|mV|Ω|kΩ|°C|count(?:/s|·s⁻¹)?|A²|点|项|桶|阶))?$"
)
CORNER_QUOTE_RE = re.compile(r"[「」『』]")
STRAIGHT_QUOTE_CJK_RE = re.compile(r'"[^"\n]*[\u4e00-\u9fff][^"\n]*"')
LATE_LIMIT_RE = re.compile(r"(不支持|严禁|禁止|警告|限制|不兼容)")
EARLY_LIMIT_RE = re.compile(r"(不支持|限制|前提|警告|严禁|不兼容|边界|范围)")
AI_ABSTRACT_LABEL_BULLET_RE = re.compile(
    r"^\s*[-*+]\s+\*\*[^*\n]{2,12}(边界|禁区|策略|能力|特征|维度|机制|原则)\*\*\s*[：:]"
)
INTERNAL_META_LEAK_RE = re.compile(
    r"(证据等级\s*E[1-5]|（L[1-3]\s*[\u4e00-\u9fff]{2,8}）|\(L[1-3]\s*[\u4e00-\u9fff]{2,8}\)|（前置）)"
)
FIGURE_CAPTION_LINE_RE = re.compile(r"^\s*\*?图\s*(\d+)\s*[：:]")
FIGURE_ALT_RE = re.compile(r"图\s*(\d+)\s*[：:]")
FIGURE_REF_RE = re.compile(r"图\s*(\d+)")

AI_FLAVOR_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("宏大背景开场", re.compile(r"(随着.{1,20}(快速发展|飞速发展|不断普及|持续演进)|在.{1,24}日益复杂的背景下)")),
    ("空转强调词", re.compile(r"(值得一提的是|不可否认|众所周知|本质上来说|显而易见)")),
    ("对称拔高句式", re.compile(r"(不是[^，。；\n]{1,18}，而是|不仅[^，。；\n]{1,18}，更)")),
    ("无主语空洞动词", re.compile(r"(赋能|助力|形成闭环|全面提升|有效保障)")),
)


@dataclasses.dataclass(frozen=True)
class Finding:
    severity: str  # error | warning | style
    rule: str
    line: int
    message: str

    def format_text(self) -> str:
        return f"[{self.severity.upper()}] L{self.line} ({self.rule}): {self.message}"


def _strip_protected_inline(line: str) -> str:
    """Remove inline code, LaTeX inline math, HTML tags, and URLs so style rules never touch protected zones."""
    cleaned = INLINE_CODE_RE.sub("", line)
    cleaned = INLINE_MATH_RE.sub("", cleaned)
    cleaned = MD_IMAGE_RE.sub(lambda m: m.group(1), cleaned)
    cleaned = MD_LINK_RE.sub(lambda m: m.group(1), cleaned)
    cleaned = HTML_TAG_RE.sub("", cleaned)
    return cleaned


def _count_table_cols(line: str) -> int:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return len(stripped.split("|"))


def _is_table_separator(line: str) -> bool:
    stripped = line.strip()
    if "|" not in stripped:
        return False
    cells = [c.strip() for c in stripped.strip("|").split("|")]
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c) is not None for c in cells)


def _is_prose_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if s.startswith(("#", ">", "-", "*", "+", "|", "<", "![", "```", "~~~", "$$")):
        return False
    if re.match(r"^\d+\.\s", s):
        return False
    return bool(re.search(r"[\u4e00-\u9fff]", s))


def _visual_width(text: str) -> int:
    """Estimate visual character width (CJK = 2, ASCII = 1), stripping basic HTML tags."""
    plain = HTML_TAG_RE.sub("", text)
    width = 0
    for ch in plain:
        width += 2 if ord(ch) > 127 else 1
    return width


def _analyze_mermaid_block(
    block_lines: List[Tuple[int, str]], start_line: int
) -> List[Finding]:
    """Check Mermaid flowchart & sequence aesthetics: node count, label length, diamonds, nesting, and styling."""
    findings: List[Finding] = []
    is_flowchart = False
    is_sequence = False
    has_style = False
    has_subgraph = False
    uses_linear_curve = False
    linear_curve_line = start_line
    alt_depth = 0
    node_ids: Set[str] = set()

    for line_no, raw in block_lines:
        stripped = raw.strip()
        if DISABLE_MARKER in raw:
            continue
        if MERMAID_FLOWCHART_HEADER_RE.match(stripped):
            is_flowchart = True
            continue
        if stripped.lower().startswith("sequencediagram"):
            is_sequence = True
            continue
        if stripped.startswith("%%{init:") or stripped.startswith("classDef ") or stripped.startswith("style "):
            has_style = True
            if re.search(r"['\"]curve['\"]\s*:\s*['\"]linear['\"]", stripped):
                uses_linear_curve = True
                linear_curve_line = line_no
        if is_sequence:
            low = stripped.lower()
            if low.startswith(("alt ", "opt ", "loop ", "par ", "critical ", "break ")):
                if low.startswith("alt "):
                    alt_depth += 1
                    if alt_depth >= 2:
                        findings.append(
                            Finding(
                                "warning",
                                "mermaid-nested-alt",
                                line_no,
                                "Mermaid 时序图存在嵌套 alt 块，易导致双层虚线框重叠压字；建议改用平铺 opt 分段表达异常回退。",
                            )
                        )
                else:
                    # track block nesting only for alt
                    pass
            elif low == "end" and alt_depth > 0:
                alt_depth -= 1
            continue
        if stripped.startswith("subgraph "):
            has_subgraph = True
            continue
        if stripped in ("end",) or stripped.startswith(("classDef ", "class ", "style ", "direction ", "%%")):
            continue

        for match in MERMAID_NODE_DEF_RE.finditer(raw):
            node_id = match.group(1)
            if node_id.lower() in MERMAID_KEYWORDS:
                continue
            node_ids.add(node_id)
            label = next((g for g in match.groups()[1:] if g is not None), "")
            if label:
                segments = re.split(r"<br\s*/?>", label, flags=re.IGNORECASE)
                if len(segments) > 2:
                    findings.append(
                        Finding(
                            "style",
                            "mermaid-multiline-node",
                            line_no,
                            f"Mermaid 节点 {node_id} 包含 {len(segments)} 行文本（上限 2 行），请将长公式或细节移入正文。",
                        )
                    )
                if match.group(8) is not None:  # diamond { "..." }
                    if len(segments) > 1 or _visual_width(segments[0].strip()) > 16:
                        findings.append(
                            Finding(
                                "style",
                                "mermaid-bloated-diamond",
                                line_no,
                                f"Mermaid 菱形节点 {node_id} 文字过长或换行，易渲染为巨型菱形撑爆画布；建议精简为单行 <= 6 汉字（如“γ ≥ 10?”）。",
                            )
                        )
                max_seg_width = max(_visual_width(seg.strip()) for seg in segments)
                if max_seg_width > 30:
                    findings.append(
                        Finding(
                            "style",
                            "mermaid-long-node-label",
                            line_no,
                            f"Mermaid 节点 {node_id} 单行文本过长（等效宽 {max_seg_width}），建议用 <br/> 折行并精简至 14 汉字以内。",
                        )
                    )

        # Also count unquoted nodes (strip quoted strings first so inner Round()/NF[5] don't false-match)
        unquoted_scan = re.sub(r'"[^"]*"', '""', raw)
        for match in MERMAID_UNQUOTED_NODE_RE.finditer(unquoted_scan):
            node_id = match.group(1)
            if node_id.lower() not in MERMAID_KEYWORDS:
                node_ids.add(node_id)

        for edge_match in MERMAID_EDGE_LABEL_RE.finditer(raw):
            edge_text = edge_match.group(1)
            segments = re.split(r"<br\s*/?>", edge_text, flags=re.IGNORECASE)
            max_edge_width = max(_visual_width(seg.strip()) for seg in segments)
            if max_edge_width > 20:
                findings.append(
                    Finding(
                        "style",
                        "mermaid-long-edge-label",
                        line_no,
                        f"Mermaid 边标签过长（“{edge_text}”），建议精简至 8 汉字以内或移入正文。",
                    )
                )

    if is_flowchart:
        if len(node_ids) > 15:
            findings.append(
                Finding(
                    "warning",
                    "mermaid-too-many-nodes",
                    start_line,
                    f"Mermaid 流程图包含 {len(node_ids)} 个节点（上限 15 个），建议拆分为总览图与子图或精简合并。",
                )
            )
        if (len(node_ids) >= 6 or has_subgraph) and not has_style:
            findings.append(
                Finding(
                    "style",
                    "mermaid-unstyled-flowchart",
                    start_line,
                    "复杂 Mermaid 流程图未使用工程主题（%%{init:...}%%）或 classDef 语义配色，易渲染为默认紫黄杂乱样式。",
                )
            )
        if uses_linear_curve and (has_subgraph or len(node_ids) >= 6):
            findings.append(
                Finding(
                    "style",
                    "mermaid-linear-curve",
                    linear_curve_line,
                    "复杂流程图使用 curve: 'linear' 易产生斜穿锯齿直线，建议改用 'basis'（平滑）或 'stepAfter'（正交）。",
                )
            )

    return findings




OFFLINE_LEVEL_RE = re.compile(
    r"\b(OFFLINE|SIL|MIL|SIMULATION|SYNTHETIC|MOCK|SIL_OFFLINE)\b", re.IGNORECASE
)
REAL_BOARD_PASS_RE = re.compile(
    r"(实板(?:验证)?通过|实机(?:验证)?通过|上板(?:验证)?通过|真机(?:验证)?通过)"
)
EMPTY_FAULT_OVERCLAIM_RE = re.compile(
    r"(证明(?:无|零)漏采|确认无任何漏采|证明(?:无|零)故障)"
)
PLACEHOLDER_VAL_RE = re.compile(r"^(?:<.*>|待填写.*|待分配.*|TBD|TODO|N/A|none|null|)$", re.IGNORECASE)


def _parse_simple_yaml_kv(yaml_path: Path) -> dict[str, str]:
    """Minimal stdlib-only parser for top-level key: value lines in experiment.yaml."""
    data: dict[str, str] = {}
    for raw in yaml_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or raw.startswith((" ", "\t", "-")):
            continue
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.split("#", 1)[0].strip()
        if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
            val = val[1:-1].strip()
        data[key] = val
    return data


def _check_evidence_bundle(
    text: str,
    evidence_dir: Path,
    findings: List[Finding],
) -> None:
    """Validate Markdown report consistency against a structured experiment evidence directory."""
    if not evidence_dir.exists() or not evidence_dir.is_dir():
        findings.append(
            Finding(
                "error",
                "evidence-dir-missing",
                1,
                f"指定的实验证据包目录不存在：{evidence_dir}",
            )
        )
        return

    exp_yaml = evidence_dir / "experiment.yaml"
    if exp_yaml.exists():
        kv = _parse_simple_yaml_kv(exp_yaml)
        exp_id = kv.get("experiment_id", "")
        if exp_id and not PLACEHOLDER_VAL_RE.match(exp_id):
            if exp_id not in text:
                findings.append(
                    Finding(
                        "error",
                        "evidence-missing-experiment-id",
                        1,
                        f"文档未引用证据包 experiment.yaml 中的实验编号 `{exp_id}`，无法建立追溯链。",
                    )
                )

        commit = kv.get("firmware_commit", "")
        if commit and not PLACEHOLDER_VAL_RE.match(commit):
            short_commit = commit[:7] if len(commit) >= 7 else commit
            if commit not in text and short_commit not in text:
                findings.append(
                    Finding(
                        "error",
                        "evidence-missing-firmware-commit",
                        1,
                        f"文档环境锁定区未引用证据包中的固件 Commit `{commit}`。",
                    )
                )

        vlevel = kv.get("verification_level", "")
        if vlevel and OFFLINE_LEVEL_RE.search(vlevel):
            for idx, line in enumerate(text.splitlines(), 1):
                if "doc-lint-disable-line" in line:
                    continue
                if REAL_BOARD_PASS_RE.search(line):
                    findings.append(
                        Finding(
                            "error",
                            "evidence-level-escalation",
                            idx,
                            f"证据包 verification_level 为离线层次（`{vlevel}`），严禁在正文宣称“实板/实机通过”。",
                        )
                    )

        fault_ids = kv.get("fault_episode_ids", "")
        if fault_ids.replace(" ", "") == "[]":
            for idx, line in enumerate(text.splitlines(), 1):
                if "doc-lint-disable-line" in line:
                    continue
                if EMPTY_FAULT_OVERCLAIM_RE.search(line):
                    findings.append(
                        Finding(
                            "warning",
                            "evidence-empty-fault-episode-overclaim",
                            idx,
                            "证据包 fault_episode_ids 为空集合，不等同于“证明无漏采或零故障”，建议保留采样覆盖边界。",
                        )
                    )

    triage_json = evidence_dir / "triage.json"
    if triage_json.exists():
        try:
            triage = json.loads(triage_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            triage = {}
        if isinstance(triage, dict):
            missing_parts = []
            if triage.get("observations") and not re.search(r"(现象观察|observations|客观现象)", text, re.I):
                missing_parts.append("observations（现象观察）")
            if triage.get("hypotheses") and not re.search(r"(候选原因|假设|hypotheses|根因)", text, re.I):
                missing_parts.append("hypotheses（候选原因）")
            if triage.get("next_checks") and not re.search(r"(下一步排查|排查步骤|next_checks|区分实验)", text, re.I):
                missing_parts.append("next_checks（下一步排查）")
            if missing_parts:
                findings.append(
                    Finding(
                        "warning",
                        "evidence-missing-triage-sections",
                        1,
                        "证据包含 triage.json，但文档缺少对应分诊段落：" + "、".join(missing_parts) + "。",
                    )
                )

    waveforms_dir = evidence_dir / "waveforms"
    if waveforms_dir.exists() and waveforms_dir.is_dir():
        real_imgs = [
            p for p in waveforms_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg"}
        ]
        if real_imgs and not re.search(r"!\[[^\]]*\]\([^)]+\)", text):
            findings.append(
                Finding(
                    "warning",
                    "evidence-unreferenced-waveform",
                    1,
                    f"证据包 waveforms/ 目录包含 {len(real_imgs)} 个真实素材，但文档未引用任何实测图片。",
                )
            )


def lint_markdown(
    text: str,
    doc_path: Path | None = None,
    *,
    asset_root: Path | None = None,
    warn_missing_assets: bool = False,
    evidence_dir: Path | None = None,
) -> List[Finding]:
    findings: List[Finding] = []
    lines = text.splitlines()

    in_fence = False
    in_math_block = False
    fence_char = ""
    fence_lang = ""
    fence_start_line = 0
    mermaid_buf: List[Tuple[int, str]] = []

    total_lines = len(lines)
    early_cutoff = max(1, int(total_lines * 0.4))
    late_cutoff = int(total_lines * 0.8)
    has_early_limit = False
    late_limit_lines: List[int] = []

    table_expected_cols: int | None = None
    in_gap_section = False
    abstract_label_run: List[int] = []

    # Section-scoped evidence tracking for unbacked-measured-pass
    current_section_id = 0
    current_section_is_baseline = False
    section_has_evidence: Dict[int, bool] = {0: False}
    has_baseline_evidence = False
    measured_pass_claims: List[Tuple[int, int]] = []  # (line_no, section_id)

    # Orphan figure tracking
    declared_figures: Dict[int, int] = {}  # fig_num -> caption_line
    referenced_figures: Dict[int, Set[int]] = {}  # fig_num -> set of prose line_nos

    def _flush_abstract_label_run() -> None:
        nonlocal abstract_label_run
        if len(abstract_label_run) >= 3:
            findings.append(
                Finding(
                    "style",
                    "ai-label-list-smell",
                    abstract_label_run[0],
                    f"检测到连续 {len(abstract_label_run)} 条“**XX边界/禁区/策略**：”式抽象标签列表，AI 味较重；建议去掉抽象分类头，直接以具体对象作主语写短句或改用紧凑表格。",
                )
            )
        abstract_label_run = []

    base_asset_dir = asset_root if asset_root is not None else (doc_path.parent if doc_path is not None else None)

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        line_disabled = DISABLE_MARKER in raw_line

        # Track fenced code blocks
        fence_match = re.match(r"^(```+|~~~+)\s*([A-Za-z0-9_-]*)", stripped)
        if fence_match:
            _flush_abstract_label_run()
            marker = fence_match.group(1)
            lang = fence_match.group(2).lower()
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_lang = lang
                fence_start_line = idx
                mermaid_buf = []
                table_expected_cols = None
            elif marker[0] == fence_char:
                if fence_lang == "mermaid":
                    findings.extend(_analyze_mermaid_block(mermaid_buf, fence_start_line))
                in_fence = False
                fence_char = ""
                fence_lang = ""
                mermaid_buf = []
            continue

        if in_fence:
            if fence_lang == "mermaid":
                mermaid_buf.append((idx, raw_line))
                if not line_disabled and MERMAID_UNESCAPED_NODE_RE.search(raw_line):
                    findings.append(
                        Finding(
                            "warning",
                            "mermaid-unescaped-label",
                            idx,
                            "Mermaid 节点标签包含括号/冒号/斜杠但未用双引号包裹，存在解析失败风险。",
                        )
                    )
            elif not line_disabled and fence_lang in ("", "text", "txt", "ascii"):
                if ASCII_BOX_RE.search(raw_line):
                    findings.append(
                        Finding(
                            "style",
                            "ascii-box-diagram",
                            idx,
                            "检测到 ASCII 盒绘字符图，建议改用 Mermaid 或独立 assets/*.svg。",
                        )
                    )
            continue

        # Track LaTeX display math blocks ($$...$$)
        if stripped.startswith("$$"):
            _flush_abstract_label_run()
            table_expected_cols = None
            if in_math_block:
                in_math_block = False
            elif not (len(stripped) > 2 and stripped.endswith("$$")):
                in_math_block = True
            continue

        if in_math_block:
            if stripped.endswith("$$"):
                in_math_block = False
            continue

        # Track consecutive AI abstract-label bullets
        if not line_disabled and AI_ABSTRACT_LABEL_BULLET_RE.match(raw_line):
            abstract_label_run.append(idx)
        elif stripped != "":
            _flush_abstract_label_run()

        # Track headings & section context
        if stripped.startswith("#"):
            in_gap_section = bool(re.search(r"(资料缺口|待核实|缺失项)", stripped))
            table_expected_cols = None
            if stripped.startswith("## ") or stripped.startswith("# "):
                current_section_id += 1
                section_has_evidence[current_section_id] = False
                current_section_is_baseline = bool(BASELINE_HEADING_RE.search(stripped))
            elif BASELINE_HEADING_RE.search(stripped):
                current_section_is_baseline = True

        # Track section evidence hints (excluding image markdown)
        line_no_imgs = MD_IMAGE_RE.sub("", raw_line)
        if EVIDENCE_HINT_RE.search(line_no_imgs):
            section_has_evidence[current_section_id] = True
            if current_section_is_baseline:
                has_baseline_evidence = True

        # Track table column consistency
        if stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2:
            cols = _count_table_cols(stripped)
            if table_expected_cols is None:
                if idx < total_lines and _is_table_separator(lines[idx]):
                    table_expected_cols = cols
            else:
                if not line_disabled and cols != table_expected_cols:
                    findings.append(
                        Finding(
                            "error",
                            "table-column-mismatch",
                            idx,
                            f"表格列数不匹配：当前 {cols} 列，表头为 {table_expected_cols} 列。",
                        )
                    )
        else:
            table_expected_cols = None

        # Track early vs late limitation/warning placement
        if idx <= early_cutoff and EARLY_LIMIT_RE.search(stripped):
            has_early_limit = True
        elif idx >= late_cutoff and LATE_LIMIT_RE.search(stripped):
            late_limit_lines.append(idx)

        # Track figure captions & prose references
        is_caption_line = False
        cap_match = FIGURE_CAPTION_LINE_RE.match(raw_line)
        if cap_match:
            fig_num = int(cap_match.group(1))
            if not line_disabled:
                declared_figures.setdefault(fig_num, idx)
            is_caption_line = True

        for alt_text, _ in MD_IMAGE_RE.findall(raw_line):
            alt_fig = FIGURE_ALT_RE.search(alt_text)
            if alt_fig:
                fig_num = int(alt_fig.group(1))
                if not line_disabled:
                    declared_figures.setdefault(fig_num, idx)
                is_caption_line = True

        if not is_caption_line:
            for ref_match in FIGURE_REF_RE.finditer(line_no_imgs):
                fig_num = int(ref_match.group(1))
                referenced_figures.setdefault(fig_num, set()).add(idx)

        if line_disabled:
            continue

        # Image / SVG link checks
        for alt_text, raw_target in MD_IMAGE_RE.findall(raw_line):
            target = raw_target.strip().split()[0]
            if not target.startswith(("http://", "https://", "data:")):
                if base_asset_dir is not None:
                    resolved = (base_asset_dir / target).resolve()
                    if not resolved.exists():
                        sev = "warning" if warn_missing_assets else "error"
                        findings.append(
                            Finding(
                                sev,
                                "broken-local-asset",
                                idx,
                                f"本地图示或素材路径不存在：{target}",
                            )
                        )
                if target.lower().endswith(".svg") and CONCEPT_MEASURED_ALT_RE.search(alt_text):
                    findings.append(
                        Finding(
                            "warning",
                            "concept-as-measured",
                            idx,
                            f"SVG 概念图（{target}）图题包含“{alt_text}”，疑似将概念示意图冒充实测波形。",
                        )
                    )

        # Style: numeric backtick overuse in tables/prose
        pure_num_codes = [
            m.group(1).strip()
            for m in INLINE_CODE_RE.finditer(raw_line)
            if PURE_NUMERIC_CODE_RE.fullmatch(m.group(1).strip())
        ]
        if len(pure_num_codes) >= 3:
            findings.append(
                Finding(
                    "style",
                    "numeric-backtick-overuse",
                    idx,
                    f"单行存在 {len(pure_num_codes)} 处普通数值/百分比套反引号（如 `{pure_num_codes[0]}`），建议去掉反引号保持正文与表格清爽。",
                )
            )

        protected_stripped = _strip_protected_inline(raw_line)

        # Error: undeclared placeholder outside gap disclosure section
        if not in_gap_section and PLACEHOLDER_RE.search(protected_stripped):
            findings.append(
                Finding(
                    "error",
                    "undeclared-placeholder",
                    idx,
                    "检测到未声明占位符（如 TBD/TODO/待补充），请补全事实或移入标准资料缺口清单。",
                )
            )

        # Record "measured pass" claims for section-scoped verification
        if MEASURED_PASS_RE.search(protected_stripped):
            measured_pass_claims.append((idx, current_section_id))

        # Style: AI-flavor phrases
        for label, pattern in AI_FLAVOR_PATTERNS:
            match = pattern.search(protected_stripped)
            if match:
                findings.append(
                    Finding(
                        "style",
                        "ai-flavor-phrase",
                        idx,
                        f"检测到疑似 AI 味表达（{label}）：“{match.group(0)}”，建议直陈工程事实或因果。",
                    )
                )

        # Style: internal skill meta-label leakage
        meta_match = INTERNAL_META_LEAK_RE.search(protected_stripped)
        if meta_match:
            findings.append(
                Finding(
                    "style",
                    "internal-meta-leak",
                    idx,
                    f"检测到技能内部元标签“{meta_match.group(0)}”，建议替换为具体的版本号、源码文件或自然工程表述。",
                )
            )

        # Style: quote style consistency (locked to curly quotes “” / ‘’)
        if CORNER_QUOTE_RE.search(protected_stripped):
            findings.append(
                Finding(
                    "style",
                    "quote-style-consistency",
                    idx,
                    "检测到直角引号（「」/『』），本规范默认使用弯引号“”（嵌套用‘’）。",
                )
            )
        if STRAIGHT_QUOTE_CJK_RE.search(protected_stripped):
            findings.append(
                Finding(
                    "style",
                    "quote-style-consistency",
                    idx,
                    "检测到中文文本使用英文直引号 \"\"，建议统一为中文弯引号“”。",
                )
            )

        # Style: space before percent sign
        if PERCENT_SPACE_RE.search(protected_stripped):
            findings.append(
                Finding(
                    "style",
                    "percent-spacing",
                    idx,
                    "数字与 % 之间不应留空格（例如应写 87.5%）。",
                )
            )

        # Style: missing space between number and physical unit
        unit_match = UNIT_GLUE_RE.search(protected_stripped)
        if unit_match:
            findings.append(
                Finding(
                    "style",
                    "unit-spacing",
                    idx,
                    f"数字与物理单位“{unit_match.group(0)}”之间缺少半角空格（例如应写 7 ms、100 μs）。",
                )
            )

        # Style: ASCII box outside fenced block
        if ASCII_BOX_RE.search(protected_stripped):
            findings.append(
                Finding(
                    "style",
                    "ascii-box-diagram",
                    idx,
                    "正文检测到 ASCII 盒绘字符画，建议改用 Mermaid 或独立 assets/*.svg。",
                )
            )

        # Style: hard-wrapped Chinese paragraph
        if (
            idx < total_lines
            and _is_prose_line(raw_line)
            and _is_prose_line(lines[idx])
            and not re.search(r"[。！？：；:!?]$", stripped)
        ):
            findings.append(
                Finding(
                    "style",
                    "hard-wrapped-paragraph",
                    idx,
                    "检测到中文段落硬换行，建议保持“一段一行不硬换行”（可用 unwrap_md_paragraphs.py 还原）。",
                )
            )

    _flush_abstract_label_run()

    # Finalize section-scoped measured-pass checks
    for line_no, sec_id in measured_pass_claims:
        if not (section_has_evidence.get(sec_id, False) or has_baseline_evidence):
            findings.append(
                Finding(
                    "error",
                    "unbacked-measured-pass",
                    line_no,
                    "宣称“实测/上板通过”但当前章节及版本基线区缺少固件版本、测试条件、仪器或日志依据。",
                )
            )

    # Finalize orphan figure checks
    for fig_num, cap_line in sorted(declared_figures.items()):
        refs = referenced_figures.get(fig_num, set()) - {cap_line}
        if not refs:
            findings.append(
                Finding(
                    "warning",
                    "orphan-figure",
                    cap_line,
                    f"检测到孤儿图“图 {fig_num}”：有图题但正文未显式引用（如“如图 {fig_num} 所示”）。",
                )
            )

    if in_fence:
        findings.append(
            Finding(
                "error",
                "unclosed-code-fence",
                fence_start_line,
                f"第 {fence_start_line} 行开启的代码块未闭合。",
            )
        )

    if total_lines >= 25 and late_limit_lines and not has_early_limit:
        findings.append(
            Finding(
                "warning",
                "late-warning-placement",
                late_limit_lines[0],
                "限制/不支持/风险提示仅出现在文末，建议遵循“限制前置”原则移至文档开头。",
            )
        )

    if evidence_dir is not None:
        _check_evidence_bundle(text, evidence_dir, findings)

    findings.sort(key=lambda f: (f.line, f.severity, f.rule))
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint embedded engineering Markdown documentation."
    )
    parser.add_argument("files", nargs="+", type=Path, help="Markdown file(s) to check.")
    parser.add_argument(
        "--asset-root",
        type=Path,
        default=None,
        help="Optional root directory for resolving relative image/SVG links.",
    )
    parser.add_argument(
        "--warn-missing-assets",
        action="store_true",
        help="Downgrade missing local asset links from error to warning (for standalone offline rewrites).",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=None,
        help="Optional experiment evidence directory (experiment.yaml, triage.json, waveforms/) to validate against.",
    )
    parser.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit findings as JSON."
    )
    args = parser.parse_args(argv)

    has_error = False
    all_results = {}

    for path in args.files:
        if not path.exists():
            print(f"[ERROR] 文件不存在：{path}", file=sys.stderr)
            return 2
        text = path.read_text(encoding="utf-8")
        findings = lint_markdown(
            text,
            doc_path=path,
            asset_root=args.asset_root,
            warn_missing_assets=args.warn_missing_assets,
            evidence_dir=args.evidence_dir,
        )
        if any(f.severity == "error" for f in findings):
            has_error = True
        all_results[str(path)] = [dataclasses.asdict(f) for f in findings]

        if not args.as_json:
            print(f"=== {path} ===")
            if not findings:
                print("PASS: 未发现 error / warning / style 问题。")
            else:
                for f in findings:
                    print(f.format_text())
                counts = {
                    sev: sum(1 for f in findings if f.severity == sev)
                    for sev in ("error", "warning", "style")
                }
                print(
                    f"Summary: {counts['error']} error(s), "
                    f"{counts['warning']} warning(s), {counts['style']} style(s)"
                )

    if args.as_json:
        print(json.dumps(all_results, ensure_ascii=False, indent=2))

    return 1 if has_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
