from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import contract_v2 as c  # noqa: E402
import lint_embedded_doc as lint  # noqa: E402
import trial_report as doc  # noqa: E402


class ReportTest(unittest.TestCase):
    def test_prevent_false_pass(self):
        spec = {"experiment_id": "E1", "kind": "regression", "level": "simulation", "baseline": {"build": "b0"},
                "comparison": {"runs": []}, "criteria": []}
        with patch.object(doc.c, "verify_regression", return_value=(spec, {})), \
             patch.object(doc.c, "load_json", side_effect=[
                 dict(verdict="pass", level="simulation", runs=[dict(verdict="fail")]),
                 dict(runs=[]),
                 dict(results=[]),
             ]):
            with self.assertRaisesRegex(ValueError, "incorrect final verdict"):
                doc._report_regression(Path("."))

    def test_escape_and_null_bound(self):
        self.assertNotIn("<", doc.text("<img src=x>"))
        self.assertNotIn("\n", doc.text("condition\n# override"))
        self.assertIn(r"\|", doc.text("a|b"))
        self.assertEqual(doc.fmt_num(None), "—")

    def test_verification_report_and_lint_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "EXP-V2"
            root.mkdir()
            (root / "raw").mkdir()
            ev_file = root / "raw/log.txt"
            ev_file.write_text("ok\n", encoding="utf-8")
            ev_sha = c.sha256_file(ev_file)
            exp = {
                "format": "embedded-exp-v2",
                "version": 2,
                "experiment_id": "EXP-V2",
                "kind": "verification",
                "level": "host",
                "baseline": {"git_head": "abcdef123456"},
                "conditions": {"rate_hz": 100},
                "remaining_validation": ["实板串口长稳测试"],
            }
            plan = {
                "version": 2,
                "profile_id": "host-test",
                "profile": {"level": "host", "capabilities": ["run-host-tests"]},
                "cases": [
                    {
                        "case_id": "frame-smoke",
                        "status": "eligible",
                        "missing_capabilities": [],
                        "level_matches": True,
                        "definition": {
                            "level": "host",
                            "requires": ["run-host-tests"],
                            "observations": ["frame-seq"],
                            "expected": ["zero drops"],
                        },
                    }
                ],
            }
            exp_sha = c.save_json(root / "experiment.json", exp)
            plan_sha = c.save_json(root / "plan.json", plan)
            results = {
                "version": 2,
                "experiment_id": "EXP-V2",
                "profile_id": "host-test",
                "level": "host",
                "verdict": "pass",
                "evidence": {"experiment.json": exp_sha, "plan.json": plan_sha},
                "cases": [
                    {
                        "case_id": "frame-smoke",
                        "status": "pass",
                        "actual": "0 dropped frames",
                        "evidence": [{"path": "raw/log.txt", "sha256": ev_sha, "observations": ["frame-seq"]}],
                    }
                ],
            }
            c.save_json(root / "results.json", results)
            payload = doc.write(root, with_claims=True)
            self.assertEqual(payload["verdict"], "pass")
            self.assertTrue((root / "claims.json").is_file())
            body = (root / "report.md").read_text(encoding="utf-8")
            errs = [f for f in lint.lint_markdown(body, evidence_dir=root) if f.severity == "error"]
            self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
