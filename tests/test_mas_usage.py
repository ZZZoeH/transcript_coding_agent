"""Offline billing-accounting tests for saved response replays."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import audit_mas_usage as audit


class UsageAuditTests(unittest.TestCase):
    def response(self,query_id='fixture_query'):
        meta={'usage_metric':{'total_token_cost':.02,'total_token_count':100}}
        if query_id is not None:meta['query_id']=query_id
        return {'response':{'response':{'fixture':True},'metadata':meta}}
    def run_fixture(self,rows):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'test_run/calls/fixture/a';folder.mkdir(parents=True)
            for i,row in enumerate(rows):(folder/f'response_{i:03d}.json').write_text(json.dumps(row))
            with patch.object(audit,'EXPERIMENT',root):return audit.unique_usage(root/'test_run')
    def test_replayed_provider_query_charged_once(self):
        row=self.response();result,dups=self.run_fixture([row,copy.deepcopy(row)])
        self.assertEqual(result['recorded_responses'],1);self.assertEqual(result['recorded_usd'],.02)
        self.assertEqual(result['raw_saved_response_files'],2);self.assertEqual(len(dups),1)
    def test_distinct_provider_queries_are_not_deduplicated(self):
        result,dups=self.run_fixture([self.response('first'),self.response('second')])
        self.assertEqual(result['recorded_usd'],.04);self.assertFalse(dups)
    def test_missing_provider_ids_do_not_hide_cost(self):
        result,dups=self.run_fixture([self.response(None),self.response(None)])
        self.assertEqual(result['recorded_usd'],.04);self.assertFalse(dups)
    def test_conflicting_envelopes_fail_closed(self):
        a=self.response();b=copy.deepcopy(a);b['response']['response']['fixture']=False
        with self.assertRaises(ValueError):self.run_fixture([a,b])


if __name__=='__main__':unittest.main()
