"""Read-only evidence integration and regression tests."""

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
        self.meta = dict(experiment_id='EXP-1', verification_level='SIL_OFFLINE')
        self.result = dict(case_id='freshness', status='fail', evidence=[
            {'observations': ['sequence']}, {'observations': ['frame-counter']},
        ])
        self.claim = dict(case_id='freshness', level='simulation', status='fail', observations=['frame-counter'])
        self.results = dict(version=1, experiment_id='EXP-1', cases=[self.result])
        self.claims = dict(experiment_id='EXP-1', cases=[self.claim])

    def save(self, name, data):
        (self.root / name).write_text(json.dumps(data, indent=2), encoding='utf-8-sig')

    def save_v1(self, claims=True):
        self.save('experiment.yaml', self.meta)
        self.save('results.json', self.results)
        if claims:
            self.save('claims.json', self.claims)

    def errors(self, text='实验 `EXP-1`。'):
        return {f.rule for f in lint.lint_markdown(text, evidence_dir=self.root) if f.severity == 'error'}

    def test_json_metadata_tracks_fields_and_faults(self):
        self.save('experiment.yaml', dict(self.meta, firmware_commit='0123456789', fault_episode_ids=[]))
        findings = lint.lint_markdown('实板通过，证明无漏采。', evidence_dir=self.root)
        self.assertEqual({f.rule for f in findings}, {
            'evidence-missing-experiment-id', 'evidence-missing-firmware-commit',
            'evidence-empty-fault-episode-overclaim', 'evidence-level-escalation',
        })
        self.assertFalse(self.errors('EXP-1，固件版本 `0123456`。'))

    def test_flat_yaml_quotes_comments_and_nested_keys(self):
        (self.root / 'experiment.yaml').write_text(
            "experiment_id: 'EXP#1' # ignore\nfirmware_commit: 01234567\n"
            'verification_level: "host" # offline\nplatform:\n  verification_level: board\n',
            encoding='utf-8-sig')
        self.assertEqual(self.errors('EXP#1，固件版本 `0123456`，真机通过。'), {'evidence-level-escalation'})
        self.assertIn('evidence-missing-experiment-id', self.errors('EXP，固件版本 `0123456`。'))

    def test_offline_levels_and_board(self):
        for level in ('host', 'OFFLINE_HOST_AND_CROSS_BUILD', 'simulation', 'SIL_OFFLINE',
                      'offline', 'SIL', 'MIL', 'synthetic', 'MOCK'):
            with self.subTest(level=level):
                self.save('experiment.yaml', dict(self.meta, verification_level=level))
                self.assertEqual(self.errors('EXP-1，固件版本已锁定，已通过实板验证。'), {'evidence-level-escalation'})
        self.save('experiment.yaml', dict(self.meta, verification_level='board'))
        self.assertFalse(self.errors('EXP-1，固件版本已锁定，实板测试通过。'))

    def test_local_negation_does_not_hide_another_claim(self):
        self.save('experiment.yaml', dict(self.meta, fault_episode_ids=[]))
        for line in ('尚未实板通过。', '不代表实机验证通过。', '不能据此宣称“上板验证通过”。',
                     '无法证明实板测试通过。', '不等同于实板通过。', '“实板通过”的结论不成立。',
                     '不应写成已通过实板验证。', '并不能证明无漏采。'):
            with self.subTest(line=line):
                self.assertFalse(lint.lint_markdown('EXP-1，' + line, evidence_dir=self.root))
        self.assertEqual(self.errors('EXP-1，不代表实板通过，但本次真机通过。'), {'evidence-level-escalation'})

    def test_legacy_results_and_plain_docs_need_no_new_fields(self):
        self.assertFalse(lint.lint_markdown('普通文档。'))
        self.save('claims.json', {'cases': []})
        for old in ({'cases': [{'status': 'ok'}]}, {'version': 1, 'results': []},
                    {'version': True, 'cases': []}, {'version': '1', 'cases': []},
                    {'version': 2, 'cases': []}, [{'status': 'ok'}]):
            with self.subTest(old=old):
                self.save('results.json', old)
                self.assertFalse(lint.lint_markdown('用例 `freshness`，结果 `pass`。', evidence_dir=self.root))

    def test_matching_v1_subset_and_case_order(self):
        self.results['cases'].append(dict(case_id='frame', status='not_run', evidence=[]))
        self.claims['cases'].insert(0, dict(case_id='frame', status='not_run', level='simulation', observations=[]))
        self.save_v1()
        self.assertFalse(self.errors('实验 `EXP-1`，用例 `freshness`，结果 `fail`。用例 `frame`，结果 `not_run`。'))

    def test_claim_conflicts(self):
        for key, value, rule in [('case_id', 'unknown', 'id'), ('status', 'pass', 'status'), ('level', 'board', 'level'),
                                 ('observations', ['voltage'], 'observations'), ('observations', 'sequence', 'observations')]:
            with self.subTest(key=key, value=value):
                self.claims['cases'] = [dict(self.claim, **{key: value})]
                self.save_v1()
                self.assertEqual(self.errors(), {'evidence-case-' + rule})

    def test_ids_and_duplicate_cases(self):
        for data in (self.results, self.claims, self.meta):
            data['experiment_id'] = 'other'
            self.save_v1()
            self.assertIn('evidence-experiment-id-mismatch', self.errors())
            data['experiment_id'] = 'EXP-1'
        for data in (self.results, self.claims):
            data['cases'].append(data['cases'][0])
            self.save_v1()
            self.assertIn('evidence-case-id', self.errors())
            data['cases'].pop()

    def test_board_internal_observation_scope(self):
        self.meta.update(verification_level='BOARD_INTERNAL', allowed_observations=['frame-counter'])
        self.claim.update(level='board')
        self.save_v1()
        self.assertEqual(self.errors(), {'evidence-case-observations'})
        self.meta['allowed_observations'].append('sequence')
        self.save_v1()
        self.assertFalse(self.errors())

    def test_optional_claims_and_explicit_report_status(self):
        self.save_v1(claims=False)
        text = ('实验 `EXP-1`，用例 `freshness`，结果 `fail`。\n'
                '```text\n用例 `freshness`，结果 `pass`。实板通过。\n```\n'
                '用例 `freshness`，结果 `pass`。 <!-- doc-lint-disable-line -->\n'
                '不能写成“用例 `freshness`，结果 `pass`”。\n')
        self.assertFalse(self.errors(text))
        reports = lint.lint_markdown(text + '用例 `freshness`，结果 `pass`。', evidence_dir=self.root)
        self.assertEqual([(f.line, f.rule) for f in reports if f.severity == 'error'], [(7, 'evidence-report-status')])

    def test_malformed_claims_are_reported_without_a_traceback(self):
        self.save_v1(claims=False)
        (self.root / 'claims.json').write_text('{', encoding='utf-8')
        self.assertEqual(self.errors(), {'evidence-read-error'})

    def test_cli_json_and_exit_code_without_writing_evidence(self):
        self.save_v1()
        doc = self.root / 'report.md'
        doc.write_text('实验 `EXP-1`，用例 `freshness`，结果 `pass`。', encoding='utf-8')
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        with redirect_stdout(io.StringIO()) as output:
            code = lint.main([str(doc), '--json', '--evidence-dir', str(self.root)])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(output.getvalue())[str(doc)][0]['rule'], 'evidence-report-status')
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})


if __name__ == '__main__':
    unittest.main()
