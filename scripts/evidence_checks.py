"""Compare report statements against in-memory v2 experiment evidence. No filesystem access."""

from __future__ import annotations

import re
from typing import Iterator

if __package__:
    from .evidence_io import EvidenceBundle
else:
    from evidence_io import EvidenceBundle


Issue = tuple[str, str, int, str]  # severity, rule, report line, message
LEVELS = ("host", "simulation", "board")
VERDICTS = ("pass", "fail", "inconclusive", "blocked", "not_run")
PLACEHOLDER = re.compile(r"^(?:<.*>|待填写.*|待分配.*|TBD|TODO|N/A|none|null|)$", re.I)
BOARD_PASS = re.compile(
    r"(?:实板|实机|上板|真机)\s*(?:验证|测试|实测)?\s*(?:已|均)?通过|通过(?:实板|实机|上板|真机)(?:验证|测试)"
)
FAULT_OVERCLAIM = re.compile(r"证明(?:无|零)漏采|确认无任何漏采|证明(?:无|零)故障")
NEGATED = re.compile(
    r"(?:未|没有|并非|不足以|无法|禁止|严禁|无证据|没有证据|缺乏证据|"
    r"不(?:是|等同?于|意味着?|代表|能|应|可|得|表示|支持|构成))"
    r"(?:能|够|据此|直接|将其|已|已在|就|任何|作出|得出|认定为?|确认|证明|说明|支撑|"
    r"表明|断言|宣称|声称|写成|写为|称为|判定?为?|视为|推断|代表|等同于|意味着|支持|保证|表示|报告)*[\s“‘\"`*]*$"
)
REPORT_CASE = re.compile(
    r"(?:^\s*(?:[-*+]\s+)?|[，,。；;]\s*)用例\s*`([^`]+)`\s*[，,]\s*结果\s*`(pass|fail|inconclusive|blocked|not_run)`"
    r"(?=\s*(?:$|[，,。；;！!]))"
)


def asserts(line: str, pattern: re.Pattern[str]) -> bool:
    """Negation applies to a particular match, never to the whole line."""
    for match in pattern.finditer(line):
        if NEGATED.search(line[max(0, match.start() - 32):match.start()]):
            continue
        if re.match(r"[”’\"`*\s]*(?:的说法|的结论)?(?:不成立|有误|错误|尚无依据)", line[match.end():]):
            continue
        return True
    return False


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _index(data: dict, name: str) -> dict[str, dict]:
    rows = data.get("cases")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{name} 缺少有效的 cases 数组。")
    cases = {}
    for row in rows:
        cid = row.get("case_id") if isinstance(row, dict) else None
        if not _text(cid) or cid in cases:
            raise ValueError(f"{name} 的 case_id 缺失或重复，无法逐项核对。")
        cases[cid] = row
    return cases


def _observations(items) -> set[str]:
    if not isinstance(items, list) or not all(_text(item) for item in items):
        raise ValueError("观测项应为非空字符串组成的数组。")
    return set(items)


def _check_observations(meta: dict, result: dict, claim: dict | None) -> None:
    refs = result.get("evidence")
    if not isinstance(refs, list) or not all(isinstance(ref, dict) for ref in refs):
        raise ValueError("缺少有效的 evidence 数组。")
    observed = set()
    for ref in refs:
        observed.update(_observations(ref.get("observations")))
    if "allowed_observations" in meta:
        allowed = _observations(meta.get("allowed_observations"))
        if not observed <= allowed:
            raise ValueError("观测项超出实验允许的范围。")
    if claim is not None:
        missing = _observations(claim.get("observations")) - observed
        if missing:
            raise ValueError("声明缺少对应观测记录，涉及 " + "、".join(sorted(missing)) + "。")


def _check_v2_cases(bundle: EvidenceBundle, lines: list[tuple[int, str]]) -> Iterator[Issue]:
    results, claims = bundle.results, bundle.claims
    if results is None:
        return
    eid = _text(results.get("experiment_id"))
    meta_id = _text(bundle.metadata.get("experiment_id"))
    if (meta_id and meta_id != eid) or (claims is not None and (not eid or claims.get("experiment_id") != eid)):
        yield "error", "evidence-experiment-id-mismatch", 1, "实验元数据、结果或声明中的 experiment_id 不一致。"
    if claims is not None and (type(claims.get("version")) is not int or claims.get("version") != 2):
        yield "error", "evidence-version-mismatch", 1, "claims.json 的版本不是 v2。"
        return
    try:
        by_id = _index(results, "results.json")
        published = _index(claims, "claims.json") if claims is not None else {}
    except ValueError as exc:
        yield "error", "evidence-case-id", 1, str(exc)
        return
    if claims is not None and published.keys() != by_id.keys():
        diff = "、".join(sorted(published.keys() ^ by_id.keys()))
        yield "error", "evidence-case-id", 1, f"结果与声明的用例列表不一致，涉及 {diff}。"

    level = _text(bundle.metadata.get("level") or results.get("level")).lower()
    for cid, result in by_id.items():
        claim = published.get(cid)
        status = result.get("status")
        if status not in VERDICTS or (claim and claim.get("status") != status):
            yield "error", "evidence-case-status", 1, f"用例 `{cid}` 的状态无效或与结果 `{status}` 不一致。"
        if claim and (level not in LEVELS or _text(claim.get("level")).lower() != level):
            yield "error", "evidence-case-level", 1, f"用例 `{cid}` 的声明层次与实验层次 `{level}` 不符。"
        try:
            _check_observations(bundle.metadata, result, claim)
        except ValueError as exc:
            yield "error", "evidence-case-observations", 1, f"核对用例 `{cid}` 时发现问题。{exc}"

    for number, line in lines:
        for match in REPORT_CASE.finditer(line):
            cid, reported = match.groups()
            actual = by_id.get(cid, {}).get("status")
            if cid not in by_id:
                yield "error", "evidence-case-id", number, f"结果中没有报告列出的用例 `{cid}`。"
            elif reported != actual:
                yield "error", "evidence-report-status", number, f"报告把用例 `{cid}` 写成 `{reported}`，记录为 `{actual}`。"


def check_bundle(text: str, lines: list[tuple[int, str]], bundle: EvidenceBundle) -> Iterator[Issue]:
    for name, error in bundle.read_errors.items():
        severity = "error" if name in ("experiment.json", "claims.json", "results.json") else "warning"
        yield severity, "evidence-read-error", 1, f"无法读取 {name}。{error}"

    meta = bundle.metadata
    eid = _text(meta.get("experiment_id"))
    if not PLACEHOLDER.match(eid) and eid not in text:
        yield "error", "evidence-missing-experiment-id", 1, f"文档未引用证据包中的实验编号 `{eid}`。"

    baseline = meta.get("baseline") if isinstance(meta.get("baseline"), dict) else {}
    commit = _text(baseline.get("firmware_commit") or baseline.get("git_head"))
    if not PLACEHOLDER.match(commit) and commit[:7] not in text:
        yield "error", "evidence-missing-firmware-commit", 1, f"文档未引用证据包中的固件 Commit `{commit}`。"

    level = _text(meta.get("level")).lower()
    offline = level in ("host", "simulation")
    faults = meta.get("fault_episode_ids")
    empty_faults = faults == [] or _text(faults).replace(" ", "") == "[]"
    for number, line in lines:
        if offline and asserts(line, BOARD_PASS):
            yield "error", "evidence-level-escalation", number, f"离线层次 `{level}` 无法支撑实板或实机通过的结论。"
        if empty_faults and asserts(line, FAULT_OVERCLAIM):
            yield "warning", "evidence-empty-fault-episode-overclaim", number, "空 fault_episode_ids 无法证明无漏采或零故障。"

    missing = []
    for key, pattern, label in (
        ("observations", r"现象观察|observations|客观现象", "现象观察"),
        ("hypotheses", r"候选原因|假设|hypotheses|根因", "候选原因"),
        ("next_checks", r"下一步排查|排查步骤|next_checks|区分实验", "下一步排查"),
    ):
        if bundle.triage.get(key) and not re.search(pattern, text, re.I):
            missing.append(f"{key}（{label}）")
    if missing:
        yield "warning", "evidence-missing-triage-sections", 1, "文档缺少分诊段落 " + "、".join(missing) + "。"
    if bundle.waveform_count and not re.search(r"!\[[^\]]*\]\([^)]+\)", text):
        yield "warning", "evidence-unreferenced-waveform", 1, f"证据包中有 {bundle.waveform_count} 个波形素材，文档未引用图片。"
    yield from _check_v2_cases(bundle, lines)
