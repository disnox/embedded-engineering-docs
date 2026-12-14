"""Build a traceable Markdown report and optional claims.json from a verified embedded-exp-v2 directory."""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path
import re

if __package__:
    from . import contract_v2 as c
else:
    import contract_v2 as c


TERMS = {
    "pass": "通过",
    "fail": "未通过",
    "inconclusive": "证据不足",
    "blocked": "前置阻塞",
    "not_run": "未运行",
}
LAYERS = {"simulation": "仿真", "host": "主机", "board": "实板"}


def text(value) -> str:
    return re.sub(r"([\\`*{}\[\]()|_#!])", r"\\\1", escape(" ".join(str(value).split()), quote=False))


def fmt_num(value) -> str:
    return format(value, ".8g") if c.is_number(value) else "—"


def generate_claims(root: Path) -> dict:
    """Deterministically derive claims.json directly from verified v2 results.json."""
    root = Path(root).resolve(strict=True)
    meta = c.check_experiment_meta(c.load_json(c.local_file(root, "experiment.json")))
    results = c.load_json(c.local_file(root, "results.json"))
    c.require(results.get("experiment_id") == meta["experiment_id"], "experiment_id mismatch")
    cases = []
    for item in results.get("cases", []):
        obs = sorted({o for ref in item.get("evidence", []) for o in ref.get("observations", [])})
        cases.append(
            {
                "case_id": item["case_id"],
                "level": meta["level"],
                "status": item["status"],
                "observations": obs,
            }
        )
    return {"version": c.SCHEMA_VERSION, "experiment_id": meta["experiment_id"], "cases": cases}


def _report_regression(root: Path) -> tuple[str, dict[str, str], str]:
    spec, hashes = c.verify_regression(root, through="testing")
    results = c.load_json(root / "results.json")
    findings = c.load_json(root / "findings.json")["runs"]
    runs = spec["comparison"]["runs"]
    comparisons = c.load_json(root / "analysis/comparisons.json")["results"]
    c.require(results["verdict"] == c.aggregate_verdict(r["verdict"] for r in results["runs"]), "incorrect final verdict")
    c.require(
        len(results["runs"]) == len(findings) == len(runs) - 1 and results["level"] == spec["level"],
        "inconsistent regression report inputs",
    )

    base = spec["baseline"]
    lines = [
        f"# {text(spec['experiment_id'])} 回归记录",
        "",
        "## 限制与结论速览",
        "",
        f"本次{LAYERS[spec['level']]}回归的验收结论为**{TERMS[results['verdict']]}**，结论仅适用于下列已核对工况与指标，不代表未测工况或更高验证层次通过。",
        "",
        f"基准构建为 `{runs[0]['build']}`，本轮变更为{text(base.get('change', '未声明'))}，回退方法为{text(base.get('rollback', '未声明'))}。",
        "",
    ]
    if base.get("firmware_commit") or base.get("git_head"):
        lines.append(f"基线提交为 `{base.get('firmware_commit') or base.get('git_head')}`。")
        lines.append("")

    for i, run in enumerate(runs):
        conds = "、".join(f"{text(k)} = {text(v)}" for k, v in run["condition"].items())
        lines.append(f"- [第 {i} 轮原始测量副本](raw/run-{i}/samples.csv)：工况 {conds}。")
        if run.get("elf_sha256"):
            lines.append(f"  ELF SHA-256：`{run['elf_sha256']}`。")
    lines.append("")

    for i, (r, h) in enumerate(zip(results["runs"], findings), 1):
        c.require(r["run"] == h["run"] == i and [v["criterion"] for v in r["criteria"]] == spec["criteria"],
                  "wrong run or criteria")
        pair = comparisons[i - 1]
        c.require(r["verdict"] == c.aggregate_verdict(v["status"] for v in r["criteria"]), "incorrect run verdict")
        lines += [
            f"## 候选构建 `{runs[i]['build']}`（{TERMS[r['verdict']]}）",
            "",
            "| 用例 | 指标与字段 | 基准值 | 候选值 | 允许区间 | 实测值（单位） | 判定 |",
            "| :--- | :--- | ---: | ---: | :--- | ---: | :--- |",
        ]
        notes = []
        for v in r["criteria"]:
            rule = v["criterion"]
            group, key = rule["metric"]
            raw = pair.get("metrics", {}).get(group, {}).get(key, {})
            c.require(v["id"] == rule["id"], "criterion ID mismatch")
            low = rule.get("min")
            high = rule.get("max")
            if v["status"] != "inconclusive":
                actual = raw[rule["field"]]
                c.require(pair["comparable"] and c.is_number(actual) and v["value"] == actual,
                          "result differs from observation")
                accepted = (low is None or low <= actual) and (high is None or actual <= high)
                c.require(v["status"] == ("pass" if accepted else "fail"), "criterion verdict mismatch")
            bounds = f"[{fmt_num(low)}, {fmt_num(high)}]"
            val_str = f"{fmt_num(v.get('value'))} {rule['unit']}" if "value" in v else "—"
            row = [
                text(v["id"]),
                text(".".join(rule["metric"]) + " " + rule["field"]),
                fmt_num(raw.get("before")),
                fmt_num(raw.get("after")),
                text(bounds),
                text(val_str),
                TERMS[v["status"]],
            ]
            lines.append("| " + " | ".join(row) + " |")
            if v.get("reason"):
                notes.append(f"- `{v['id']}` 缺少有效结果：{text(v['reason'])}。")
        lines += ["", *notes, ""]
        if h["state"] != "incomparable":
            lines.append(f"[查看第 {i} 轮逐点配对数据](analysis/pair-{i}/aligned.csv)")
            lines.append("")
        labels = {
            "insufficient": "证据不足",
            "supported": "符合观测条件",
            "mixed": "证据不一致",
            "symptom_cleared": "本轮未再观察到该症状",
            "counterevidence": "有反证",
        }
        for item in h.get("hypotheses", []):
            lines.append(f"- {text(item['hypothesis'])}：{labels[item['state']]}。{text(item['discriminator'])}")
        if h.get("missing"):
            lines += ["", f"建议补采：{text('、'.join(h['missing']))}。"]
        lines.append("")

    lines += ["## 核查依据", "", "各项假设仍需独立验证，指标变化仅反映上述受控试验的观测结果。", ""]
    for name, digest in hashes.items():
        lines.append(f"- [{name}]({name}) 的 SHA-256 为 `{digest}`。")
    return "\n".join(lines) + "\n", hashes, results["verdict"]


def _report_verification(root: Path) -> tuple[str, dict[str, str], str]:
    summary, _ = c.verify_verification(root)
    meta = c.load_json(root / "experiment.json")
    results = c.load_json(root / "results.json")
    hashes = dict(results["evidence"])
    hashes["results.json"] = c.sha256_file(root / "results.json")
    base = meta["baseline"]
    commit = base.get("firmware_commit") or base.get("git_head") or base.get("build") or "未声明"
    verdict = summary["verdict"]

    lines = [
        f"# {text(meta['experiment_id'])} 验证报告",
        "",
        "## 限制与结论速览",
        "",
        f"本次{LAYERS[meta['level']]}验证结论为**{TERMS[verdict]}**（实验编号 `{meta['experiment_id']}`，基线 `{commit}`）。当前验证层次为 `{meta['level']}`，不得据此宣称更高层次或未测工况通过。",
        "",
    ]
    if meta.get("retest_of"):
        lines.append(
            f"本轮为 `{meta['retest_of']}` 的第 {meta.get('retest_attempt', 1)} 次复测，触发原因：{text(meta.get('retest_reason', '未说明'))}。"
        )
        lines.append("")
    if meta.get("remaining_validation"):
        lines.append("剩余待验证项：" + "、".join(text(x) for x in meta["remaining_validation"]) + "。")
        lines.append("")

    lines += [
        "## 用例执行汇总",
        "",
        "| 用例 | 状态 | 覆盖 | 实际观察 / 原因 |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for item in results["cases"]:
        cov = next((x["coverage"] for x in summary["cases"] if x["case_id"] == item["case_id"]), None) or "—"
        detail = item.get("actual") or item.get("reason") or "—"
        lines.append(f"| `{item['case_id']}` | {TERMS[item['status']]} | {text(cov)} | {text(detail)} |")
    lines.append("")

    for item in results["cases"]:
        lines.append(f"- 用例 `{item['case_id']}`，结果 `{item['status']}`。")
        for advice in item.get("recapture_advice", []):
            lines.append(f"  补采建议：{text(advice.get('reason', ''))}（缺失：{text('、'.join(advice.get('missing', [])))}）。")
    lines += ["", "## 核查依据", ""]
    for name, digest in hashes.items():
        lines.append(f"- [{name}]({name}) 的 SHA-256 为 `{digest}`。")
    return "\n".join(lines) + "\n", hashes, verdict


def report(root: Path) -> tuple[str, dict[str, str], str]:
    root = Path(root).resolve(strict=True)
    meta = c.check_experiment_meta(c.load_json(c.local_file(root, "experiment.json")))
    if meta["kind"] == "regression":
        return _report_regression(root)
    return _report_verification(root)


def write(root: Path, *, with_claims: bool = False) -> dict:
    root = Path(root).resolve(strict=True)
    meta = c.load_json(root / "experiment.json")
    body, evidence, verdict = report(root)
    md_path = root / "report.md"
    with md_path.open("x", encoding="utf-8", newline="\n") as out:
        out.write(body)
    payload = {
        "version": c.SCHEMA_VERSION,
        "experiment_id": meta["experiment_id"],
        "verdict": verdict,
        "evidence": evidence,
        "markdown_sha256": c.sha256_file(md_path),
    }
    c.save_json(root / "report.json", payload)
    if with_claims and meta["kind"] == "verification" and not (root / "claims.json").exists():
        c.save_json(root / "claims.json", generate_claims(root))
    return payload


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("experiment", type=Path)
    cli.add_argument("--with-claims", action="store_true", help="also generate claims.json for verification bundles")
    a = cli.parse_args()
    try:
        write(a.experiment, with_claims=a.with_claims)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        cli.error(str(exc))
