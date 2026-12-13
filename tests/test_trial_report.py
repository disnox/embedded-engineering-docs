from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import trial_report as doc


class ReportTest(unittest.TestCase):
    def test_prevent_false_pass(self):
        with patch.object(doc.t,'check',return_value=({'comparison':{'runs':[]}},{})), \
             patch.object(doc.t,'load',side_effect=[dict(verdict='pass',runs=[dict(verdict='fail')]),
                                                    dict(runs=[]),dict(results=[])]):
            with self.assertRaisesRegex(ValueError,'incorrect final verdict'):
                doc.report(Path('.'))

    def test_escape(self):
        self.assertNotIn('<',doc.text('<img src=x>'))
        self.assertNotIn('\n',doc.text('condition\n# override'))
        self.assertIn(r'\|',doc.text('a|b'))
