"""Read-only v2 evidence integration and regression tests."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lint_embedded_doc as lint  # noqa: E402


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.meta = dict(
            format="embedded-exp-v2",
            version=2,
            experiment_id="EXP-1",
            kind="verification",
            level="simulation",
            baseline=dict(git_head="0123456789"),
            conditions={},
            remaining_validation=["实板验证"],
        )
        self.result = dict(
            case_id="freshness",
            status="fail",
            actual="stuck value",
            reason="stuck",
            evidence=[
                {"observations": ["sequence"]},
                {"observations": ["frame-counter"]},
            ],
        )
        self.claim = dict(case_id="freshness", level="simulation", status="fail", observations=["frame-counter"])
        self.results = dict(version=2, experiment_id="EXP-1", level="simulation", cases=[self.result])
        self.claims = dict(version=2, experiment_id="EXP-1", cases=[self.claim])

    def save(self, name, data):
        (self.root / name).write_text(json.dumps(data, indent=2), encoding="utf-8")

    def save_v2(self, claims=True):
        self.save("experiment.json", self.meta)
        self.save("results.json", self.results)
        if claims:
            self.save("claims.json", self.claims)

    def errors(self, text="实验 `EXP-1`，固件版本 `0123456`。"):
        return {f.rule for f in lint.lint_markdown(text, evidence_dir=self.root) if f.severity == "error"}

    def test_json_metadata_tracks_fields_and_faults(self):
        self.save("experiment.json", dict(self.meta, fault_episode_ids=[]))
        findings = lint.lint_markdown("实板通过，证明无漏采。", evidence_dir=self.root)
        self.assertEqual(
            {f.rule for f in findings},
            {
                "evidence-missing-experiment-id",
                "evidence-missing-firmware-commit",
                "evidence-empty-fault-episode-overclaim",
                "evidence-level-escalation",
            },
        )
        self.assertFalse(self.errors("EXP-1，固件版本 `0123456`。"))

    def test_offline_levels_and_board(self):
        for level in ("host", "simulation"):
            with self.subTest(level=level):
                self.save("experiment.json", dict(self.meta, level=level))
                self.assertEqual(self.errors("EXP-1，固件版本 `0123456`，已通过实板验证。"), {"evidence-level-escalation"})
        self.save("experiment.json", dict(self.meta, level="board"))
        self.assertFalse(self.errors("EXP-1，固件版本 `0123456`，实板测试通过。"))

    def test_local_negation_does_not_hide_another_claim(self):
        self.save("experiment.json", dict(self.meta, fault_episode_ids=[]))
        for line in (
            "尚未实板通过。",
            "不代表实机验证通过。",
            "不能据此宣称“上板验证通过”。",
            "无法证明实板测试通过。",
            "不等同于实板通过。",
            "“实板通过”的结论不成立。",
            "不应写成已通过实板验证。",
            "并不能证明无漏采。",
        ):
            with self.subTest(line=line):
                self.assertFalse(lint.lint_markdown("EXP-1，固件版本 `0123456`，" + line, evidence_dir=self.root))
        self.assertEqual(
            self.errors("EXP-1，固件版本 `0123456`，不代表实板通过，但本次真机通过。"),
            {"evidence-level-escalation"},
        )

    def test_matching_v2_subset_and_inconclusive(self):
        self.results["cases"].append(dict(case_id="frame", status="inconclusive", reason="gap", evidence=[]))
        self.claims["cases"].insert(0, dict(case_id="frame", status="inconclusive", level="simulation", observations=[]))
        self.save_v2()
        self.assertFalse(
            self.errors("实验 `EXP-1`，版本 `0123456`，用例 `freshness`，结果 `fail`。用例 `frame`，结果 `inconclusive`。")
        )

    def test_claim_conflicts(self):
        for key, value, rule in [
            ("case_id", "unknown", "id"),
            ("status", "pass", "status"),
            ("level", "board", "level"),
            ("observations", ["voltage"], "observations"),
            ("observations", "sequence", "observations"),
        ]:
            with self.subTest(key=key, value=value):
                self.claims["cases"] = [dict(self.claim, **{key: value})]
                self.save_v2()
                self.assertEqual(self.errors(), {"evidence-case-" + rule})

    def test_ids_and_duplicate_cases(self):
        for data in (self.results, self.claims, self.meta):
            data["experiment_id"] = "other"
            self.save_v2()
            self.assertIn("evidence-experiment-id-mismatch", self.errors())
            data["experiment_id"] = "EXP-1"
        for data in (self.results, self.claims):
            data["cases"].append(data["cases"][0])
            self.save_v2()
            self.assertIn("evidence-case-id", self.errors())
            data["cases"].pop()

    def test_board_allowed_observations_scope(self):
        self.meta.update(level="board", allowed_observations=["frame-counter"])
        self.results["level"] = "board"
        self.claim.update(level="board")
        self.save_v2()
        self.assertEqual(self.errors(), {"evidence-case-observations"})
        self.meta["allowed_observations"].append("sequence")
        self.save_v2()
        self.assertFalse(self.errors())

    def test_optional_claims_and_explicit_report_status(self):
        self.save_v2(claims=False)
        text = (
            "实验 `EXP-1`，提交 `0123456`，用例 `freshness`，结果 `fail`。\n"
            "```text\n用例 `freshness`，结果 `pass`。实板通过。\n```\n"
            "用例 `freshness`，结果 `pass`。 <!-- doc-lint-disable-line -->\n"
            "不能写成“用例 `freshness`，结果 `pass`”。\n"
        )
        self.assertFalse(self.errors(text))
        reports = lint.lint_markdown(text + "用例 `freshness`，结果 `pass`。", evidence_dir=self.root)
        self.assertEqual([(f.line, f.rule) for f in reports if f.severity == "error"], [(7, "evidence-report-status")])

    def test_malformed_claims_are_reported_without_a_traceback(self):
        self.save_v2(claims=False)
        (self.root / "claims.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.errors(), {"evidence-read-error"})

    def test_cli_json_and_exit_code_without_writing_evidence(self):
        self.save_v2()
        doc = self.root / "report.md"
        doc.write_text("实验 `EXP-1`，提交 `0123456`，用例 `freshness`，结果 `pass`。", encoding="utf-8")
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        with redirect_stdout(io.StringIO()) as output:
            code = lint.main([str(doc), "--json", "--evidence-dir", str(self.root)])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(output.getvalue())[str(doc)][0]["rule"], "evidence-report-status")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})


if __name__ == "__main__":
    unittest.main()
