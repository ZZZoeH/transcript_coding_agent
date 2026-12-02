"""Prevent biased partial reporting and publication of an incomplete test batch."""
import unittest
from unittest.mock import patch
from tools import summarize_medium_test as summary
from tools import export_medium_test as export
from tools import update_medium_test_docs as docs


class CompleteBatchGateTests(unittest.TestCase):
    def test_incomplete_batch_cannot_score_source_labels(self):
        with patch.object(summary,'design',return_value={}),patch.object(summary,'read',return_value={'status':'running'}),patch.object(summary,'load_records') as records:
            with self.assertRaisesRegex(ValueError,'must complete'):summary.main()
            records.assert_not_called()
    def test_incomplete_batch_cannot_publish_prediction_bundle(self):
        with patch.object(export,'read',return_value={'status':'running'}),patch.object(export,'write_json') as write:
            with self.assertRaisesRegex(ValueError,'incomplete'):export.main()
            write.assert_not_called()
    def test_incomplete_batch_cannot_update_completed_result_docs(self):
        with patch.object(docs,'read',return_value={'status':'running'}):
            with self.assertRaisesRegex(ValueError,'partial'):docs.main()


if __name__=='__main__':unittest.main()
