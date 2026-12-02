"""Offline safeguards for the matched Sol versus Luna development comparison."""
import json
import unittest
from pathlib import Path
from tools.run_luna_effort_dev30 import native_request as luna_request
from tools.run_sol_effort_dev30 import native_request as sol_request


class SolPairedDesignTests(unittest.TestCase):
    def test_only_requested_model_differs_from_luna_at_each_effort(self):
        record={'call_id':'fixture','conversation':[{'role':'user','turn_index':0,'content':'Do you have Medicare?'}]}
        reference={'topics':{'medicare':{}},'confirmed_organizations':[]}
        profile={'requested_info_labels':['age'],'rules':[],'aliases':{'subcategory':{},'requested_info':{}}}
        for effort in ['medium','high']:
            luna=luna_request(record,reference,profile,'context',effort)
            sol=sol_request(record,reference,profile,'context',effort)
            self.assertEqual(luna.pop('model'),'openai/gpt6_luna')
            self.assertEqual(sol.pop('model'),'openai/gpt6_sol')
            self.assertEqual(luna,sol)
    def test_public_luna_sample_matches_frozen_local_sol_sample(self):
        root=Path(__file__).resolve().parents[1]
        public=json.loads((root/'deliverables/luna_dev30_v2/sample.json').read_text())
        path=root/'runs/agent/sol_effort_dev30_20261201/sample.json'
        if not path.exists():path=root/'deliverables/sol_dev30_v3/sample.json'
        sol=json.loads(path.read_text())
        self.assertEqual(sol['calls'],public['calls'])
        self.assertEqual(sol['input_hashes'],public['input_hashes'])


if __name__=='__main__':unittest.main()
